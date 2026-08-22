"""V30x — homogeneity against the category exemplar.

CKF never asks a model whether a document is "good". It asks whether the
document matches its category's exemplar on dimensions that have one
answer. Four dimensions are mechanical and live here; three (abstraction
altitude, terminology judgment, reasoning quality) are the reviewer
subagent's territory and never block.

H1 heading set and order   V300   H2 length band           V200/V201
H3 verb mood               V301   H6 terminology           V304
H4 example density         V310–V316 (see rules/structure.py)
"""

from __future__ import annotations

import re
from typing import List, Optional

from ..document import normalise_heading
from ..similarity import contains_term
from . import ERROR, INFO, WARN, rule

_IMPERATIVE_HINT_RE = re.compile(r"^(?:[A-Z][a-z]+)\b")
_PAST_TENSE_RE = re.compile(
    r"\b(?:chose|selected|adopted|rejected|decided|kept|moved|replaced|split|"
    r"was|were|had|used|went|took|made|built|accepted|settled|picked)\b",
    re.IGNORECASE,
)
_MODAL_RE = re.compile(r"\b(?:MUST NOT|MUST|SHOULD NOT|SHOULD|MAY)\b")


def _skip(doc) -> bool:
    return doc.is_reserved or bool(doc.parse_error) or not doc.type or doc.is_generated


@rule("V300", ERROR, description="H1 — heading set and order match the type")
def v300_headings(doc, ctx):
    if _skip(doc):
        return None
    config = ctx.type_config(doc)
    if config is None:
        return None
    required = config.required_headings
    if not required:
        return None

    actual = [normalise_heading(text) for text in doc.heading_texts(2)]
    wanted = [normalise_heading(text) for text in required]

    out: List = []
    missing = [
        original for original, key in zip(required, wanted) if key not in actual
    ]
    if missing:
        out.append(
            ctx.violation(
                "V300", ERROR, doc.rel_path,
                "missing required heading(s): " + ", ".join(f"`## {name}`" for name in missing),
                "Add them, in the order the type declares: "
                + " → ".join(f"`## {name}`" for name in required),
            )
        )

    present = [key for key in actual if key in wanted]
    expected_order = [key for key in wanted if key in actual]
    if present != expected_order and not missing:
        out.append(
            ctx.violation(
                "V300", ERROR, doc.rel_path,
                "required headings are out of order",
                "Reorder to: " + " → ".join(f"`## {name}`" for name in required)
                + ". Heading structure is what lets a reader skim and an agent jump "
                "straight to the section it needs.",
                line=doc.headings_at(2)[0].line if doc.headings_at(2) else None,
            )
        )

    if not config.allow_extra_headings:
        extras = [text for text in doc.heading_texts(2) if normalise_heading(text) not in wanted]
        for extra in extras:
            out.append(
                ctx.violation(
                    "V300", ERROR, doc.rel_path,
                    f"`## {extra}` is not a permitted heading for type {doc.type}",
                    "Fold the content into a required section, or move it to the type "
                    "that owns it.",
                )
            )
    return out


@rule("V301", WARN, description="H3 — verb mood matches the type")
def v301_mood(doc, ctx):
    config, spec = _mood_spec(doc, ctx)
    if spec is None:
        return None
    out = []
    for entry in spec if isinstance(spec, list) else [spec]:
        heading = entry.get("heading")
        kind = str(entry.get("kind", "declarative"))
        severity = entry.get("severity", WARN)
        section = doc.section(heading) if heading else None
        if heading and section is None:
            continue
        text = section.text if section else doc.body_content()
        finding = _check_mood(kind, text, section)
        if finding:
            out.append(
                ctx.violation(
                    "V301", severity, doc.rel_path,
                    f"`## {heading}` {finding['message']}" if heading else finding["message"],
                    entry.get("fix") or finding["fix"],
                    line=section.heading.line if section else None,
                )
            )
    return out


def _mood_spec(doc, ctx):
    if _skip(doc):
        return None, None
    config = ctx.type_config(doc)
    if config is None:
        return None, None
    return config, config.check("mood")


def _check_mood(kind: str, text: str, section) -> Optional[dict]:
    stripped = text.strip()
    if not stripped:
        return None
    if kind == "past":
        if _PAST_TENSE_RE.search(stripped):
            return None
        if _MODAL_RE.search(stripped):
            return {
                "message": "reads as an instruction rather than a record of a choice",
                "fix": "State what was chosen, in the past tense. Instructions for future "
                       "code belong in a Rule that links back here via `derived_from`.",
            }
        return {
            "message": "does not read as past tense",
            "fix": "Write it as a record: `we chose X over Y because …`.",
        }
    if kind == "imperative":
        first = next((line.strip() for line in stripped.split("\n") if line.strip()), "")
        cleaned = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s*", "", first).lstrip("*_`")
        if _MODAL_RE.match(cleaned) or _IMPERATIVE_HINT_RE.match(cleaned):
            return None
        return {
            "message": "does not open with an imperative",
            "fix": "Open each step with a verb the reader performs.",
        }
    if kind == "declarative":
        if _MODAL_RE.search(stripped):
            return {
                "message": "contains a modal verb, so it is instructing rather than defining",
                "fix": "A definition states what something is. Move the instruction to a Rule.",
            }
        return None
    return None


@rule("V304", WARN, scope="corpus", group="similarity",
      description="H6 — defined terms are used rather than synonyms")
def v304_terminology(ctx):
    term_types = [
        name for name, config in ctx.profile.enabled_types.items()
        if config.get("is_glossary", False)
    ]
    if not term_types:
        return None

    terms = []
    for type_name in term_types:
        for doc in ctx.corpus.active_of_type(type_name):
            canonical = (doc.title or "").strip()
            if not canonical:
                continue
            # A word the term document itself distinguishes under
            # `Not to be confused with` is a near-miss, not a synonym. Flagging
            # it would train people to ignore this rule.
            distinguished = ""
            for section in doc.sections:
                if "confused" in section.heading.text.lower():
                    distinguished = section.text.lower()
                    break
            synonyms = [
                str(value).strip()
                for value in doc.list_field("synonyms")
                if str(value).strip() and str(value).strip().lower() not in distinguished
            ]
            if not synonyms:
                continue
            terms.append((doc, canonical, synonyms))
    if not terms:
        return None

    out = []
    for doc in ctx.corpus.concepts:
        if _skip(doc) or doc.status != "active":
            continue
        body = doc.body_content()
        for term_doc, canonical, synonyms in terms:
            if term_doc.rel_path == doc.rel_path:
                continue
            if contains_term(body, canonical):
                continue
            used = [word for word in synonyms if contains_term(body, word)]
            if not used:
                continue
            out.append(
                ctx.violation(
                    "V304", WARN, doc.rel_path,
                    f"uses `{used[0]}` where `{canonical}` is the defined term",
                    f"Use `{canonical}`, or — if the two genuinely differ — say so under "
                    f"`## Not to be confused with` in /{term_doc.rel_path}. Vocabulary "
                    "drift is often the code being wrong, not the glossary.",
                )
            )
    return out


@rule("V305", WARN, scope="corpus", description="Each enabled type has a usable exemplar")
def v305_exemplar_exists(ctx):
    out = []
    for name, config in ctx.profile.enabled_types.items():
        exemplar = config.exemplar
        if not exemplar:
            out.append(
                ctx.violation(
                    "V305", WARN, "(corpus)",
                    f"type {name} declares no exemplar",
                    "Name one in profile.yaml. Without a fixed point, consistency drifts "
                    "in whatever direction the last few documents happened to go.",
                )
            )
            continue
        if str(exemplar).startswith("reference:"):
            continue
        if ctx.corpus.resolve(str(exemplar)) is None:
            out.append(
                ctx.violation(
                    "V305", WARN, "(corpus)",
                    f"type {name} names exemplar `{exemplar}`, which is not in the bundle",
                    "Point at a real, live document. An exemplar that does not exist "
                    "cannot be compared against, and an aspirational one is a template "
                    "under another name.",
                )
            )
    return out
