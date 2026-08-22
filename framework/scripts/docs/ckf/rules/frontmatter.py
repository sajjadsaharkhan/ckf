"""V01x — frontmatter shape.

Entirely profile-driven: field catalogue, per-type requirements, tag
vocabulary, and status/provenance enumerations all come from
``profile.yaml``. Changing a ``required_fields`` entry changes this
module's output with no code change, which is the property the whole
evolution mechanism rests on.
"""

from __future__ import annotations

import re

from ..gitutil import parse_iso
from ..profile import AUTHORED_BY_VALUES, STATUS_VALUES
from . import ERROR, INFO, WARN, rule

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_CONJUNCTION_RE = re.compile(r"(?:\band\b|\bplus\b|;| & )", re.IGNORECASE)


def _typed(doc, ctx):
    """Skip reserved files and anything whose type is unusable."""
    if doc.is_reserved or doc.parse_error or not doc.type:
        return None
    return ctx.type_config(doc)


@rule("V010", INFO, description="Frontmatter field order matches the canonical order")
def v010_field_order(doc, ctx):
    if _typed(doc, ctx) is None or doc.is_generated:
        return None
    canonical = [key for key in ctx.profile.field_order if key in doc.frontmatter]
    actual = [key for key in doc.frontmatter_key_order() if key in canonical]
    if actual == canonical:
        return None
    return ctx.violation(
        "V010", INFO, doc.rel_path,
        "frontmatter fields are not in the canonical order",
        "Run `validate.py --fix` on this file. Canonical order: " + ", ".join(canonical),
        line=doc.frontmatter_start + 1,
        auto_fixable=True,
    )


@rule("V011", ERROR, description="All required fields for the type are present")
def v011_required_fields(doc, ctx):
    config = _typed(doc, ctx)
    if config is None:
        return None
    required = (
        ctx.profile.generated_required_fields() if doc.is_generated
        else config.required_fields
    )
    out = []
    for field in required:
        value = doc.frontmatter.get(field)
        empty = value is None or (isinstance(value, (str, list, dict)) and len(value) == 0)
        if field not in doc.frontmatter or empty:
            out.append(
                ctx.violation(
                    "V011", ERROR, doc.rel_path,
                    f"`{field}` is required for type {doc.type} and is missing or empty",
                    _fix_for_field(field, doc, ctx),
                    line=doc.frontmatter_start + 1,
                )
            )
    return out


def _fix_for_field(field: str, doc, ctx) -> str:
    hints = {
        "id": "Add a stable `id`. Tests and commits reference it, and unlike the path it never moves.",
        "status": "Add `status: active` (or draft/deprecated/superseded).",
        "authored_by": "Add `authored_by:` — human, agent, or generated.",
        "timestamp": "Add `timestamp:` as an ISO 8601 UTC instant of the last significant change.",
        "tags": "Add `tags: [<context>]` using the closed vocabulary in profile.yaml.",
        "paths": "Add `paths:` globs so this Rule loads exactly when relevant.",
        "code": "Add `code:` pointing at the most stable source path that is still specific.",
        "verified_by": "Add `verified_by:` naming the test that asserts this document's claims.",
        "owner": "Add `owner:` — a decayed document with no owner has no escalation target.",
        "source_of_truth": "Add `source_of_truth:` naming the command that produces this file.",
        "description": "Add a one-sentence `description` with no conjunctions.",
        "title": "Add a human-readable `title`.",
    }
    return hints.get(field, f"Add `{field}` to the frontmatter.")


@rule("V012", ERROR, description="No field outside the declared catalogue")
def v012_unknown_fields(doc, ctx):
    config = _typed(doc, ctx)
    if config is None:
        return None
    out = []
    allowed = set(ctx.profile.known_fields)
    forbidden = set(config.forbidden_fields)
    for field in doc.frontmatter:
        if field in forbidden:
            out.append(
                ctx.violation(
                    "V012", ERROR, doc.rel_path,
                    f"`{field}` is not permitted on type {doc.type}",
                    f"Remove `{field}`. The per-type field matrix in profile.yaml marks it "
                    "as not applicable to this type.",
                    line=doc.frontmatter_line(field),
                )
            )
        elif field not in allowed:
            out.append(
                ctx.violation(
                    "V012", ERROR, doc.rel_path,
                    f"unknown frontmatter field `{field}`",
                    "Remove it, or add it to `extensions` in profile.yaml with a stated "
                    "reason and a migration. A field with no consumer is metadata bloat.",
                    line=doc.frontmatter_line(field),
                )
            )
        elif field in ctx.profile.deprecated_fields:
            out.append(
                ctx.violation(
                    "V012", WARN, doc.rel_path,
                    f"`{field}` is deprecated in profile {ctx.profile.profile_version}",
                    "Migrate to the replacement field named in the active migration.",
                    line=doc.frontmatter_line(field),
                )
            )
    return out


@rule("V013", ERROR, description="timestamp is ISO 8601 with a timezone")
def v013_timestamp(doc, ctx):
    if _typed(doc, ctx) is None or "timestamp" not in doc.frontmatter:
        return None
    raw = doc.frontmatter.get("timestamp")
    text = raw.isoformat() if hasattr(raw, "isoformat") else str(raw)
    parsed = parse_iso(text)
    if parsed is None:
        return ctx.violation(
            "V013", ERROR, doc.rel_path,
            f"`timestamp: {text}` is not a parseable ISO 8601 instant",
            "Use the form 2026-08-17T00:00:00Z.",
            line=doc.frontmatter_line("timestamp"),
        )
    if not re.search(r"(?:Z|[+-]\d{2}:?\d{2})$", text.strip()):
        return ctx.violation(
            "V013", ERROR, doc.rel_path,
            f"`timestamp: {text}` has no timezone",
            "Append `Z` for UTC, e.g. 2026-08-17T00:00:00Z.",
            line=doc.frontmatter_line("timestamp"),
            auto_fixable=True,
        )
    return None


@rule("V014", ERROR, description="status is a known lifecycle state")
def v014_status(doc, ctx):
    if _typed(doc, ctx) is None or "status" not in doc.frontmatter:
        return None
    if doc.status in STATUS_VALUES:
        return None
    return ctx.violation(
        "V014", ERROR, doc.rel_path,
        f"`status: {doc.status}` is not a lifecycle state",
        "Use one of: " + ", ".join(STATUS_VALUES),
        line=doc.frontmatter_line("status"),
    )


@rule("V015", ERROR, description="authored_by is a known provenance value")
def v015_authored_by(doc, ctx):
    if _typed(doc, ctx) is None or "authored_by" not in doc.frontmatter:
        return None
    value = doc.frontmatter.get("authored_by")
    if value in AUTHORED_BY_VALUES:
        return None
    return ctx.violation(
        "V015", ERROR, doc.rel_path,
        f"`authored_by: {value}` is not a provenance value",
        "Use one of: " + ", ".join(AUTHORED_BY_VALUES),
        line=doc.frontmatter_line("authored_by"),
    )


@rule("V016", ERROR, scope="corpus", description="id matches the type pattern and is unique")
def v016_id_unique(ctx):
    out = []
    for doc in ctx.corpus.concepts:
        if doc.parse_error or not doc.type or not doc.id or doc.is_generated:
            continue
        config = ctx.profile.type_config(doc.type)
        pattern = config.check("id_pattern") if config else None
        if pattern and not re.match(str(pattern), doc.id):
            out.append(
                ctx.violation(
                    "V016", ERROR, doc.rel_path,
                    f"`id: {doc.id}` does not match the {doc.type} id pattern {pattern}",
                    f"Rename the id to match {pattern}. Ids are referenced from tests and "
                    "commits, so pick it once and keep it.",
                    line=doc.frontmatter_line("id"),
                )
            )

    for identifier, docs in ctx.corpus.by_id.items():
        if len(docs) > 1:
            paths = ", ".join(sorted(item.rel_path for item in docs))
            for doc in docs:
                out.append(
                    ctx.violation(
                        "V016", ERROR, doc.rel_path,
                        f"`id: {identifier}` is used by {len(docs)} documents ({paths})",
                        "Ids must be unique across the bundle; typed relationships resolve "
                        "through them.",
                        line=doc.frontmatter_line("id"),
                    )
                )
    return out


@rule("V017", WARN, description="description is one conjunction-free sentence")
def v017_description(doc, ctx):
    if _typed(doc, ctx) is None or doc.is_generated:
        return None
    description = doc.description.strip()
    if not description:
        return None
    out = []
    sentences = [part for part in _SENTENCE_SPLIT_RE.split(description) if part.strip()]
    if len(sentences) > 1:
        out.append(
            ctx.violation(
                "V017", WARN, doc.rel_path,
                f"`description` contains {len(sentences)} sentences",
                "Reduce it to one sentence. The description is what index generation "
                "renders and what the existing-document search reads.",
                line=doc.frontmatter_line("description"),
            )
        )
    if _CONJUNCTION_RE.search(description):
        out.append(
            ctx.violation(
                "V017", WARN, doc.rel_path,
                "`description` uses a conjunction, which is a SPLIT signal",
                "Either the document holds two claim-sets and should be split, or the "
                "description is describing more than the document does. Rewrite it "
                "without `and`/`plus`/`;`, then check which was true.",
                line=doc.frontmatter_line("description"),
            )
        )
    return out


@rule("V018", ERROR, description="tags come from the closed vocabulary")
def v018_tag_vocabulary(doc, ctx):
    if _typed(doc, ctx) is None or not ctx.profile.tag_vocabulary:
        return None
    out = []
    for tag in doc.list_field("tags"):
        if tag not in ctx.profile.tag_vocabulary:
            out.append(
                ctx.violation(
                    "V018", ERROR, doc.rel_path,
                    f"unknown tag `{tag}`",
                    "Use a value from the closed vocabulary in profile.yaml, or add the "
                    "value there with a migration. Free-form tags degenerate within weeks. "
                    "Known: " + ", ".join(sorted(ctx.profile.tag_vocabulary)),
                    line=doc.frontmatter_line("tags"),
                )
            )
    return out


@rule("V019", ERROR, description="Exactly one tag from the required facet")
def v019_required_facet(doc, ctx):
    if _typed(doc, ctx) is None:
        return None
    facet = ctx.profile.tag_require_exactly_one
    if not facet:
        return None
    values = set(ctx.profile.tag_facets.get(facet, []))
    if not values:
        return None
    present = [tag for tag in doc.list_field("tags") if tag in values]
    if len(present) == 1:
        return None
    detail = "none" if not present else ", ".join(present)
    return ctx.violation(
        "V019", ERROR, doc.rel_path,
        f"expected exactly one `{facet}` tag, found {len(present)} ({detail})",
        f"Add exactly one of: " + ", ".join(sorted(values)),
        line=doc.frontmatter_line("tags"),
    )


@rule("V01A", ERROR, description="Document lives in the directory its type declares")
def v01a_directory(doc, ctx):
    config = _typed(doc, ctx)
    if config is None or doc.is_generated:
        return None
    expected = config.dir
    actual_dir = doc.dirname
    if config.nested:
        ok = actual_dir == expected or actual_dir.startswith(expected + "/")
    elif expected == "":
        ok = actual_dir == ""
    else:
        ok = actual_dir == expected
    if ok:
        return None
    target = expected or "the bundle root"
    return ctx.violation(
        "V01A", ERROR, doc.rel_path,
        f"type {doc.type} belongs in `{target}` but the file is in `{actual_dir or '.'}`",
        f"Move the file to {target}/, or change its type. Note that paths are concept "
        "ids: moving a document is a migration, not a refactor.",
    )


@rule("V01B", WARN, description="draft documents are short-lived")
def v01b_stale_draft(doc, ctx):
    if _typed(doc, ctx) is None or doc.status != "draft":
        return None
    raw = doc.frontmatter.get("timestamp")
    parsed = parse_iso(raw.isoformat() if hasattr(raw, "isoformat") else str(raw or ""))
    if parsed is None:
        return None
    from ..gitutil import days_between

    limit = int(ctx.profile.threshold("max_draft_days", 14))
    age = days_between(parsed)
    if age <= limit:
        return None
    return ctx.violation(
        "V01B", WARN, doc.rel_path,
        f"draft is {age} days old (limit {limit})",
        "Admit it, or delete it. Stale drafts are the beginning of a parallel "
        "unreviewed corpus.",
        line=doc.frontmatter_line("status"),
    )
