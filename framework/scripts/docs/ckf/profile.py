"""The profile: CKF's single source of configuration.

Nothing in ``ckf.rules`` hard-codes a type name, field name, heading set,
length band, or threshold. Every parameter is read from
``.docmeta/profile.yaml`` through this module, which is what makes
``affected_set = validate(corpus, new_profile) - validate(corpus, old_profile)``
a computation rather than an audit.

The profile is also self-validating: :meth:`Profile.self_check` reports
structural problems in the profile itself, so a malformed profile fails
loudly instead of silently disabling checks.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

from . import yamlcompat

PROFILE_RELPATH = os.path.join(".docmeta", "profile.yaml")

STATUS_VALUES = ("draft", "active", "deprecated", "superseded")
AUTHORED_BY_VALUES = ("human", "agent", "generated")

#: Check kinds the rule engine understands. A type may declare any subset.
#: Adding a kind means adding a rule implementation; adding a *type* means
#: only editing the profile.
CHECK_KINDS = (
    "required_headings",
    "allow_extra_headings",
    "heading_level",
    "length",
    "length_counts",
    "max_claims",
    "claim_source",
    "require_modal_verbs",
    "forbid_patterns",
    "require_patterns",
    "min_subsections",
    "require_fence",
    "require_mermaid",
    "require_table_rows",
    "require_ordered_list",
    "max_prose_lines_outside",
    "sections",
    "mood",
    "forbid_identifier_title",
    "forbid_generated_restatement",
    "filename_pattern",
    "id_pattern",
    "id_matches_filename",
    "singleton",
    "immutable_body",
    "nonempty_sections",
)


class ProfileError(ValueError):
    """Raised when the profile cannot be loaded or is structurally invalid."""


class TypeConfig:
    """Resolved configuration for one document type."""

    def __init__(self, name: str, raw: Dict[str, Any], defaults: Dict[str, Any]):
        self.name = name
        self.raw = raw or {}
        merged: Dict[str, Any] = dict(defaults or {})
        merged.update(self.raw)
        self.config = merged

    # -- identity ----------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return bool(self.config.get("enabled", True))

    @property
    def dir(self) -> str:
        value = self.config.get("dir", "")
        return "" if value in (".", None) else str(value)

    @property
    def nested(self) -> bool:
        return bool(self.config.get("nested", False))

    @property
    def singleton(self) -> bool:
        return bool(self.config.get("singleton", False))

    @property
    def immutable_body(self) -> bool:
        return bool(self.config.get("immutable_body", False))

    @property
    def mutable_fields(self) -> List[str]:
        return list(self.config.get("mutable_fields", []) or [])

    @property
    def auto_load(self) -> bool:
        return bool(self.config.get("auto_load", False))

    @property
    def required_fields(self) -> List[str]:
        return list(self.config.get("required_fields", []) or [])

    @property
    def optional_fields(self) -> List[str]:
        return list(self.config.get("optional_fields", []) or [])

    @property
    def forbidden_fields(self) -> List[str]:
        return list(self.config.get("forbidden_fields", []) or [])

    @property
    def required_headings(self) -> List[str]:
        return list(self.config.get("required_headings", []) or [])

    @property
    def allow_extra_headings(self) -> bool:
        return bool(self.config.get("allow_extra_headings", True))

    @property
    def length(self) -> Dict[str, Any]:
        return dict(self.config.get("length", {}) or {})

    @property
    def length_counts(self) -> str:
        return str(self.config.get("length_counts", "body"))

    @property
    def decay_days(self) -> Optional[int]:
        value = self.config.get("decay_days")
        return None if value in (None, "", False) else int(value)

    @property
    def exemplar(self) -> Optional[str]:
        value = self.config.get("exemplar")
        return str(value) if value else None

    @property
    def max_claims(self) -> Optional[int]:
        value = self.config.get("max_claims")
        return None if value in (None, "") else int(value)

    @property
    def claim_source(self) -> Dict[str, Any]:
        return dict(self.config.get("claim_source", {}) or {})

    @property
    def checks(self) -> Dict[str, Any]:
        return dict(self.config.get("checks", {}) or {})

    def check(self, kind: str, default: Any = None) -> Any:
        return self.checks.get(kind, default)

    def get(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<TypeConfig {self.name}>"


class Profile:
    """Parsed ``profile.yaml`` with convenience accessors."""

    def __init__(self, data: Dict[str, Any], path: str, repo_root: str):
        if not isinstance(data, dict):
            raise ProfileError("profile.yaml must be a mapping at the top level")
        self.data = data
        self.path = path
        self.repo_root = repo_root

        self.profile_version = str(data.get("profile_version", "0.0.0"))
        self.okf_version = str(data.get("okf_version", "0.1"))
        self.bundle_dir = str(data.get("bundle_root", "docs")).strip("/")
        self.bundle_root = os.path.join(repo_root, self.bundle_dir)

        self.project: Dict[str, Any] = dict(data.get("project", {}) or {})

        self.okf_fields: List[str] = list(data.get("okf_fields", []) or [])
        self.extensions: List[Dict[str, Any]] = [
            entry if isinstance(entry, dict) else {"name": str(entry)}
            for entry in (data.get("extensions", []) or [])
        ]
        self.extension_names: List[str] = [
            str(entry.get("name")) for entry in self.extensions if entry.get("name")
        ]
        self.deprecated_fields: List[str] = [
            str(entry.get("name"))
            for entry in self.extensions
            if entry.get("deprecated") and entry.get("name")
        ]
        self.known_fields: List[str] = list(dict.fromkeys(self.okf_fields + self.extension_names))

        self.field_order: List[str] = list(
            data.get("field_order", []) or (self.okf_fields + self.extension_names)
        )

        tags = data.get("tags", {}) or {}
        self.tag_facets: Dict[str, List[str]] = {
            str(name): [str(item) for item in (values or [])]
            for name, values in tags.items()
            if isinstance(values, (list, tuple))
        }
        self.tag_require_exactly_one: Optional[str] = (
            str(tags.get("require_exactly_one")) if tags.get("require_exactly_one") else None
        )
        self.tag_vocabulary: List[str] = [
            value for values in self.tag_facets.values() for value in values
        ]

        self.type_defaults: Dict[str, Any] = dict(data.get("type_defaults", {}) or {})
        raw_types = data.get("types", {}) or {}
        if not isinstance(raw_types, dict) or not raw_types:
            raise ProfileError("profile.yaml declares no `types`")
        self.types: Dict[str, TypeConfig] = {
            str(name): TypeConfig(str(name), config or {}, self.type_defaults)
            for name, config in raw_types.items()
        }
        self.enabled_types: Dict[str, TypeConfig] = {
            name: config for name, config in self.types.items() if config.enabled
        }

        self.relationships: Dict[str, Dict[str, Any]] = {
            str(name): dict(config or {})
            for name, config in (data.get("relationships", {}) or {}).items()
        }

        self.generated_document: Dict[str, Any] = dict(data.get("generated_document", {}) or {})

        self.generated: List[Dict[str, Any]] = [
            dict(entry) for entry in (data.get("generated", []) or []) if isinstance(entry, dict)
        ]
        self.write_protected_globs: List[str] = [
            str(item) for item in (data.get("write_protected_globs", []) or [])
        ]

        self.thresholds: Dict[str, Any] = dict(data.get("thresholds", {}) or {})
        self.ignore_globs: List[str] = [str(item) for item in (data.get("ignore", []) or [])]
        self.severity_overrides: Dict[str, str] = {
            str(rule): str(level)
            for rule, level in (data.get("severity_overrides", {}) or {}).items()
        }
        self.disabled_rules: List[str] = [str(item) for item in (data.get("disabled_rules", []) or [])]

    # -- lookups -----------------------------------------------------------

    def type_config(self, name: Optional[str]) -> Optional[TypeConfig]:
        if not name:
            return None
        return self.types.get(name)

    def threshold(self, name: str, default: Any = None) -> Any:
        value = self.thresholds.get(name, default)
        return default if value is None else value

    def project_value(self, name: str, default: Any = None) -> Any:
        value = self.project.get(name, default)
        return default if value is None else value

    def dir_for_type(self, name: str) -> str:
        config = self.types.get(name)
        return config.dir if config else ""

    def type_for_path(self, rel_path: str) -> Optional[str]:
        """Best-effort reverse lookup of the type that owns a bundle-relative path."""
        best: Optional[str] = None
        best_len = -1
        for name, config in self.types.items():
            directory = config.dir
            if directory == "":
                if "/" not in rel_path and len(directory) > best_len:
                    best, best_len = name, len(directory)
                continue
            if rel_path == directory or rel_path.startswith(directory + "/"):
                if len(directory) > best_len:
                    best, best_len = name, len(directory)
        return best

    def generated_required_fields(self) -> List[str]:
        """Fields a generated artefact must carry, regardless of its type.

        A generated document is validated by the regeneration diff, not by
        the structure of the type it happens to declare, so it is held to a
        provenance contract instead of a type contract.
        """
        declared = self.generated_document.get("required_fields")
        if declared:
            return [str(item) for item in declared]
        return ["id", "title", "description", "status", "authored_by", "timestamp",
                "source_of_truth"]

    def generated_paths(self) -> List[str]:
        return [str(entry.get("path")) for entry in self.generated if entry.get("path")]

    def source_of_truth(self, rel_path: str) -> Optional[str]:
        for entry in self.generated:
            if str(entry.get("path")) == rel_path:
                value = entry.get("source_of_truth")
                return str(value) if value else None
        return None

    def is_write_protected(self, rel_path: str) -> bool:
        import fnmatch

        candidate = f"{self.bundle_dir}/{rel_path}"
        for pattern in self.write_protected_globs:
            if fnmatch.fnmatch(candidate, pattern) or fnmatch.fnmatch(rel_path, pattern):
                return True
            if pattern.endswith("/**"):
                prefix = pattern[:-3]
                if candidate.startswith(prefix + "/") or rel_path.startswith(prefix + "/"):
                    return True
        return False

    def severity_for(self, rule_id: str, default: str) -> str:
        return self.severity_overrides.get(rule_id, default)

    def rule_enabled(self, rule_id: str) -> bool:
        return rule_id not in self.disabled_rules

    # -- integrity ---------------------------------------------------------

    def self_check(self) -> List[str]:
        """Structural problems in the profile itself, as human-readable strings."""
        problems: List[str] = []

        if not self.okf_fields:
            problems.append("`okf_fields` is empty; OKF requires at least `type`")
        if "type" not in self.okf_fields:
            problems.append("`okf_fields` must include `type`")

        unknown_order = [key for key in self.field_order if key not in self.known_fields]
        if unknown_order:
            problems.append(
                "`field_order` names fields absent from okf_fields/extensions: "
                + ", ".join(unknown_order)
            )

        if self.tag_require_exactly_one and self.tag_require_exactly_one not in self.tag_facets:
            problems.append(
                f"`tags.require_exactly_one: {self.tag_require_exactly_one}` names no declared facet"
            )

        for name, config in self.types.items():
            if not re.match(r"^[A-Z][A-Za-z0-9]*$", name):
                problems.append(f"type `{name}` is not PascalCase singular")
            unknown_fields = [
                field
                for field in config.required_fields + config.optional_fields
                if field not in self.known_fields
            ]
            if unknown_fields:
                problems.append(
                    f"type `{name}` requires fields absent from the catalogue: "
                    + ", ".join(sorted(set(unknown_fields)))
                )
            unknown_checks = [kind for kind in config.checks if kind not in CHECK_KINDS]
            if unknown_checks:
                problems.append(
                    f"type `{name}` declares unknown checks: " + ", ".join(sorted(unknown_checks))
                )
            band = config.length
            if band and band.get("min") is not None and band.get("max") is not None:
                if int(band["min"]) > int(band["max"]):
                    problems.append(f"type `{name}` has length.min greater than length.max")
            for pattern_key in ("filename_pattern", "id_pattern"):
                pattern = config.check(pattern_key)
                if pattern:
                    try:
                        re.compile(str(pattern))
                    except re.error as exc:
                        problems.append(f"type `{name}` {pattern_key} is not a valid regex: {exc}")

        for name, config in self.relationships.items():
            targets = config.get("target_types") or []
            unknown_targets = [
                target for target in targets if target not in self.types and target != "*"
            ]
            if unknown_targets:
                problems.append(
                    f"relationship `{name}` targets unknown types: " + ", ".join(unknown_targets)
                )

        for entry in self.generated:
            if not entry.get("path"):
                problems.append("a `generated` entry has no `path`")
            elif not entry.get("source_of_truth"):
                problems.append(f"generated `{entry['path']}` has no `source_of_truth`")

        return problems


# --------------------------------------------------------------------------
# loading
# --------------------------------------------------------------------------

def find_repo_root(start: Optional[str] = None) -> str:
    """Walk upward looking for ``.docmeta/profile.yaml``, then for ``.git``."""
    current = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(current, PROFILE_RELPATH)):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent

    current = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(current, ".git")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return os.path.abspath(start or os.getcwd())
        current = parent


def load_profile(path: Optional[str] = None, repo_root: Optional[str] = None) -> Profile:
    if path:
        profile_path = os.path.abspath(path)
        root = repo_root or os.path.dirname(os.path.dirname(profile_path))
    else:
        root = repo_root or find_repo_root()
        profile_path = os.path.join(root, PROFILE_RELPATH)

    if not os.path.isfile(profile_path):
        raise ProfileError(
            f"no profile at {profile_path}. Run the CKF bootstrap, or pass --profile."
        )
    try:
        data = yamlcompat.load_file(profile_path)
    except yamlcompat.YamlError as exc:
        raise ProfileError(f"{profile_path}: {exc}") from exc
    return Profile(data or {}, profile_path, os.path.abspath(root))
