"""The rule registry and the engine that runs it.

A rule is a small function registered with a stable ID, a default
severity, and a scope. The engine resolves severity through the profile
(so a project may downgrade a rule without forking CKF), skips disabled
rules, and collects violations into a :class:`~ckf.report.Report`.

Scopes
------
``document``  run once per selected document
``corpus``    run once per invocation, over the whole bundle
"""

from __future__ import annotations

import importlib
from typing import Any, Callable, Dict, Iterable, List, Optional

from ..corpus import Corpus
from ..document import Document
from ..gitutil import Git
from ..profile import Profile
from ..report import ERROR, INFO, WARN, Report, Violation

RULE_MODULES = (
    "okf",
    "frontmatter",
    "structure",
    "relationships",
    "granularity",
    "homogeneity",
    "generated",
)

#: Groups a caller may enable or disable. ``core`` is always on.
GROUPS = ("core", "graph", "similarity", "regen")


class RuleSpec:
    __slots__ = ("id", "severity", "scope", "group", "func", "description")

    def __init__(self, rule_id, severity, scope, group, func, description):
        self.id = rule_id
        self.severity = severity
        self.scope = scope
        self.group = group
        self.func = func
        self.description = description

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<RuleSpec {self.id} {self.severity} {self.scope}>"


REGISTRY: Dict[str, RuleSpec] = {}
_ORDER: List[str] = []


def rule(
    rule_id: str,
    severity: str = ERROR,
    scope: str = "document",
    group: str = "core",
    description: str = "",
) -> Callable:
    """Register a rule implementation under a stable ID."""

    def decorator(func: Callable) -> Callable:
        if rule_id in REGISTRY:
            raise RuntimeError(f"duplicate rule id {rule_id}")
        REGISTRY[rule_id] = RuleSpec(rule_id, severity, scope, group, func, description or func.__doc__ or "")
        _ORDER.append(rule_id)
        return func

    return decorator


def load_rules() -> None:
    for module in RULE_MODULES:
        importlib.import_module(f".{module}", __name__)


def registered() -> List[RuleSpec]:
    load_rules()
    return [REGISTRY[rule_id] for rule_id in _ORDER]


class Context:
    """Everything a rule may read. Rules never touch the filesystem directly."""

    def __init__(
        self,
        profile: Profile,
        corpus: Corpus,
        git: Optional[Git] = None,
        options: Optional[Dict[str, Any]] = None,
    ):
        self.profile = profile
        self.corpus = corpus
        self.git = git or Git(profile.repo_root)
        self.options: Dict[str, Any] = options or {}
        self.notes: List[str] = []
        self._cache: Dict[str, Any] = {}

    def option(self, name: str, default: Any = None) -> Any:
        value = self.options.get(name, default)
        return default if value is None else value

    def note(self, text: str) -> None:
        if text not in self.notes:
            self.notes.append(text)

    def cached(self, key: str, factory: Callable[[], Any]) -> Any:
        if key not in self._cache:
            self._cache[key] = factory()
        return self._cache[key]

    def type_config(self, doc: Document):
        return self.profile.type_config(doc.type)

    def severity(self, rule_id: str, default: str) -> str:
        return self.profile.severity_for(rule_id, default)

    def violation(
        self,
        rule_id: str,
        default_severity: str,
        path: str,
        message: str,
        fix: str = "",
        line: Optional[int] = None,
        auto_fixable: bool = False,
        **extra: Any,
    ) -> Violation:
        return Violation(
            rule_id,
            self.severity(rule_id, default_severity),
            path,
            message,
            fix,
            line,
            auto_fixable,
            **extra,
        )


def run(
    context: Context,
    documents: Optional[Iterable[Document]] = None,
    groups: Optional[Iterable[str]] = None,
) -> Report:
    """Execute every enabled rule and return a populated report."""
    load_rules()
    profile = context.profile
    enabled_groups = set(groups or ("core", "graph"))
    enabled_groups.add("core")

    selected = list(documents if documents is not None else context.corpus.documents)
    report = Report(profile.profile_version, profile.okf_version)
    report.document_count = len(selected)

    for rule_id in _ORDER:
        spec = REGISTRY[rule_id]
        if spec.group not in enabled_groups:
            continue
        if not profile.rule_enabled(rule_id):
            continue
        if spec.scope == "corpus":
            report.extend(_invoke(spec, context, None))
        else:
            for doc in selected:
                report.extend(_invoke(spec, context, doc))

    for note in context.notes:
        report.note(note)
    return report


def _invoke(spec: RuleSpec, context: Context, doc: Optional[Document]) -> List[Violation]:
    try:
        result = spec.func(context) if doc is None else spec.func(doc, context)
    except Exception as exc:  # a broken rule must not hide every other finding
        target = doc.rel_path if doc is not None else "(corpus)"
        return [
            Violation(
                spec.id,
                WARN,
                target,
                f"rule {spec.id} raised {type(exc).__name__}: {exc}",
                "This is a CKF defect. Report it with the document that triggered it.",
            )
        ]
    if result is None:
        return []
    if isinstance(result, Violation):
        return [result]
    return [item for item in result if item is not None]


__all__ = [
    "Context",
    "GROUPS",
    "REGISTRY",
    "RuleSpec",
    "ERROR",
    "INFO",
    "WARN",
    "load_rules",
    "registered",
    "rule",
    "run",
]
