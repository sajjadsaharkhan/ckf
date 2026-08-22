"""V0xx — OKF conformance.

The floor. Failing any of V001–V005 means the bundle is not valid OKF and
third-party tooling will misread it, so these are non-negotiable and are
the only rules that apply regardless of what the profile says about types.
"""

from __future__ import annotations

import os
import re

from ..corpus import list_bundle_files
from ..gitutil import parse_iso
from . import ERROR, INFO, WARN, rule

_DATE_HEADING_RE = re.compile(r"^##\s+(\d{4})-(\d{2})-(\d{2})\s*$")


@rule("V001", ERROR, description="Non-reserved .md has parseable YAML frontmatter")
def v001_frontmatter_parses(doc, ctx):
    if doc.is_reserved:
        return None
    if not doc.has_frontmatter:
        return ctx.violation(
            "V001",
            ERROR,
            doc.rel_path,
            "no YAML frontmatter",
            "Add a `---` delimited frontmatter block. OKF requires one on every "
            "non-reserved document.",
            line=1,
        )
    if doc.parse_error:
        return ctx.violation(
            "V001", ERROR, doc.rel_path, doc.parse_error,
            "Fix the YAML. Common causes: an unquoted colon in a value, or "
            "inconsistent indentation.",
            line=doc.frontmatter_start + 1,
        )
    return None


@rule("V002", ERROR, description="Frontmatter declares a non-empty type")
def v002_type_present(doc, ctx):
    if doc.is_reserved or not doc.has_frontmatter or doc.parse_error:
        return None
    if not doc.type:
        return ctx.violation(
            "V002", ERROR, doc.rel_path,
            "frontmatter has no non-empty `type`",
            "Add `type:` with one of: " + ", ".join(sorted(ctx.profile.enabled_types)),
            line=doc.frontmatter_start + 1,
        )
    if doc.type not in ctx.profile.types:
        return ctx.violation(
            "V002", ERROR, doc.rel_path,
            f"unknown type `{doc.type}`",
            "Use a registered type (" + ", ".join(sorted(ctx.profile.enabled_types))
            + "), or add the type to profile.yaml with a migration.",
            line=doc.frontmatter_line("type"),
        )
    if doc.type in ctx.profile.types and not ctx.profile.types[doc.type].enabled:
        return ctx.violation(
            "V002", ERROR, doc.rel_path,
            f"type `{doc.type}` is disabled in this project's profile",
            "Re-route this document to an enabled type, or enable the type in "
            "profile.yaml with a migration.",
            line=doc.frontmatter_line("type"),
        )
    return None


@rule("V003", ERROR, description="index.md carries no frontmatter, except at the bundle root")
def v003_index_frontmatter(doc, ctx):
    if doc.filename != "index.md" or doc.is_bundle_root_index:
        return None
    if doc.has_frontmatter:
        return ctx.violation(
            "V003", ERROR, doc.rel_path,
            "a non-root index.md must not carry frontmatter",
            "Remove the frontmatter block. Index files are reserved navigational "
            "documents in OKF.",
            line=doc.frontmatter_start + 1,
            auto_fixable=True,
        )
    return None


@rule("V004", ERROR, description="Bundle root index.md declares okf_version")
def v004_root_index_versions(doc, ctx):
    if not doc.is_bundle_root_index:
        return None
    out = []
    if not doc.has_frontmatter or not doc.frontmatter.get("okf_version"):
        out.append(
            ctx.violation(
                "V004", ERROR, doc.rel_path,
                "bundle root index.md does not declare `okf_version`",
                f"Add `okf_version: \"{ctx.profile.okf_version}\"` to its frontmatter.",
                line=1,
                auto_fixable=True,
            )
        )
    declared = str(doc.frontmatter.get("profile_version", "")) if doc.has_frontmatter else ""
    if declared and declared != ctx.profile.profile_version:
        out.append(
            ctx.violation(
                "V004", ERROR, doc.rel_path,
                f"index.md declares profile_version {declared}, profile.yaml says "
                f"{ctx.profile.profile_version}",
                "Bump the value in docs/index.md to match .docmeta/profile.yaml.",
                line=doc.frontmatter_line("profile_version"),
                auto_fixable=True,
            )
        )
    return out


@rule("V005", ERROR, description="log.md date headings are ISO and newest first")
def v005_log_ordering(doc, ctx):
    if doc.filename != "log.md":
        return None
    dates = []
    out = []
    for heading in doc.headings_at(2):
        match = _DATE_HEADING_RE.match(f"## {heading.text}")
        if not match:
            out.append(
                ctx.violation(
                    "V005", ERROR, doc.rel_path,
                    f"log heading `{heading.text}` is not an ISO date",
                    "Use `## YYYY-MM-DD`.",
                    line=heading.line,
                )
            )
            continue
        dates.append((heading.text, heading.line))
    for index in range(1, len(dates)):
        if dates[index][0] > dates[index - 1][0]:
            out.append(
                ctx.violation(
                    "V005", ERROR, doc.rel_path,
                    f"log entry {dates[index][0]} appears after {dates[index-1][0]}; "
                    "newest must come first",
                    "Reorder the date headings, newest first.",
                    line=dates[index][1],
                    auto_fixable=True,
                )
            )
            break
    return out


@rule("V006", WARN, scope="corpus", description="Bundle contains no non-markdown files")
def v006_no_foreign_files(ctx):
    out = []
    for rel in list_bundle_files(ctx.profile):
        if rel.endswith(".md"):
            continue
        out.append(
            ctx.violation(
                "V006", WARN, rel,
                "non-markdown file inside the OKF bundle",
                "Move it outside the bundle. `docs/` holds knowledge concepts only; "
                "assets and machinery live elsewhere in the repository.",
            )
        )
    return out


@rule("V007", ERROR, description="File is valid UTF-8")
def v007_utf8(doc, ctx):
    try:
        with open(doc.path, "rb") as handle:
            handle.read().decode("utf-8")
    except UnicodeDecodeError as exc:
        return ctx.violation(
            "V007", ERROR, doc.rel_path,
            f"file is not valid UTF-8 ({exc.reason} at byte {exc.start})",
            "Re-save the file as UTF-8 without a BOM.",
        )
    except OSError:
        return None
    return None


@rule("V008", WARN, description="External claims are backed by a Citations section")
def v008_citations(doc, ctx):
    if doc.is_reserved or not doc.type:
        return None
    config = ctx.type_config(doc)
    if config is None or not config.get("require_citations_for_external_claims", False):
        return None
    body = doc.body_without_fences()
    has_external = bool(re.search(r"https?://", body)) or bool(
        re.search(r"\b(?:their|vendor|partner|upstream)\s+documentation\b", body, re.IGNORECASE)
    )
    if not has_external:
        return None
    if any(h.level == 1 and h.text.strip().lower() == "citations" for h in doc.headings):
        return None
    return ctx.violation(
        "V008", WARN, doc.rel_path,
        "document makes external claims but has no `# Citations` section",
        "Add a `# Citations` heading at the end listing numbered sources. An agent "
        "asserting a third-party fact should be traceable to a source.",
    )


@rule("V009", INFO, description="Prose links use the bundle-relative absolute form")
def v009_link_form(doc, ctx):
    # A sibling link inside one directory is idiomatic and survives a move of
    # the directory as a whole. Only links that traverse directories are worth
    # rewriting, and generated indexes are the generator's business.
    if doc.is_reserved or doc.is_generated:
        return None
    out = []
    for link in doc.links:
        target = link.target
        if target.startswith(("http://", "https://", "mailto:", "#", "/")):
            continue
        if "/" not in target:
            continue
        if not target.endswith(".md") and ".md#" not in target:
            continue
        resolved = ctx.corpus.resolve_link(doc, target)
        if resolved is None:
            continue
        out.append(
            ctx.violation(
                "V009", INFO, doc.rel_path,
                f"relative link `{target}`",
                f"Use the bundle-relative absolute form `/{resolved}`; it stays valid "
                "when either document moves within a subdirectory.",
                line=link.line,
                auto_fixable=True,
            )
        )
    return out
