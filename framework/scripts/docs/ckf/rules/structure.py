"""V3xx — per-type structural checks, composed from the profile.

This module is the reason CKF is a framework rather than one project's
convention. The proposal specifies per-type rules (V03x Decision, V05x
Domain, V06x Flow …); implementing those literally would hard-code eight
type names into the validator and break the property that makes migration
a computation.

Instead each proposal-level rule is expressed as an instance of a generic
*check kind*, declared under ``types.<Type>.checks`` in ``profile.yaml``.
Adding a type costs a profile edit. Adding a check *kind* — a genuinely new
shape of assertion — costs a function here.

Kind → rule ID
--------------
``min_subsections``        V310    ``forbid_patterns``          V320
``require_fence``          V311    ``require_patterns``         V321
``require_mermaid``        V312    ``max_claims``               V322
``require_table_rows``     V313    ``max_prose_lines_outside``  V323
``require_ordered_list``   V314    ``sections``                 V324/V325
``nonempty_sections``      V315    ``filename_pattern``         V326
``require_modal_verbs``    V316    ``id_matches_filename``      V327
``heading_level``          V317    ``singleton``                V328
``forbid_identifier_title`` V330   ``immutable_body``           V329
"""

from __future__ import annotations

import hashlib
import os
import re
from typing import Any, Dict, List, Optional

from ..document import normalise_heading
from . import ERROR, INFO, WARN, rule

_MODAL_DEFAULT = ["MUST NOT", "MUST", "SHOULD NOT", "SHOULD", "MAY"]
_PATH_TOKEN_RE = re.compile(r"(?<![\w/.])((?:[\w.-]+/)+[\w.-]+\.[A-Za-z0-9]+)(?:::([\w.<>\[\]-]+))?")
_IDENTIFIER_TITLE_RE = re.compile(r"^(?:[A-Z][a-z0-9]*){2,}$|^[a-z]+(?:[A-Z][a-z0-9]*)+$|[_<>]")


def _config(doc, ctx):
    # Generated artefacts are validated by the regeneration diff, not by the
    # structure of the type they happen to carry. The generator is reviewed;
    # its output is not authored.
    if doc.is_reserved or doc.parse_error or not doc.type or doc.is_generated:
        return None
    return ctx.type_config(doc)


def _checks(doc, ctx, kind: str):
    config = _config(doc, ctx)
    if config is None:
        return None, None
    value = config.check(kind)
    if value in (None, {}, [], False):
        return config, None
    return config, value


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _section_or_violation(doc, ctx, rule_id, heading, severity=ERROR):
    section = doc.section(heading)
    if section is not None:
        return section, None
    return None, ctx.violation(
        rule_id, severity, doc.rel_path,
        f"required section `## {heading}` is missing",
        f"Add a `## {heading}` heading. It is required for type {doc.type}.",
    )


# --------------------------------------------------------------------------
# V310–V317 — the value-carrying section of each type must actually carry value
# --------------------------------------------------------------------------

@rule("V310", ERROR, description="A section has at least N subsections")
def v310_min_subsections(doc, ctx):
    config, spec = _checks(doc, ctx, "min_subsections")
    if spec is None:
        return None
    out = []
    for entry in _as_list(spec):
        heading = entry.get("heading")
        minimum = int(entry.get("min", 1))
        level = int(entry.get("level", 3))
        section, missing = _section_or_violation(doc, ctx, "V310", heading)
        if missing:
            out.append(missing)
            continue
        found = doc.subsections(heading, level)
        if len(found) < minimum:
            out.append(
                ctx.violation(
                    "V310", ERROR, doc.rel_path,
                    f"`## {heading}` has {len(found)} `{'#' * level}` subsection(s), "
                    f"minimum {minimum}",
                    entry.get("fix")
                    or f"Add at least {minimum} `{'#' * level}` subsections under "
                       f"`## {heading}`.",
                    line=section.heading.line,
                )
            )
    return out


@rule("V311", ERROR, description="Document contains at least N fenced blocks")
def v311_require_fence(doc, ctx):
    config, spec = _checks(doc, ctx, "require_fence")
    if spec is None:
        return None
    out = []
    for entry in _as_list(spec):
        minimum = int(entry.get("min", 1))
        heading = entry.get("heading")
        languages = [str(item).lower() for item in _as_list(entry.get("languages"))]

        if heading:
            section, missing = _section_or_violation(doc, ctx, "V311", heading)
            if missing:
                out.append(missing)
                continue
            fences = [
                fence for fence in doc.fences
                if section.start_line <= fence.line <= section.end_line
            ]
            location = f"`## {heading}`"
            line = section.heading.line
        else:
            fences = list(doc.fences)
            location = "the document"
            line = None

        if languages:
            fences = [fence for fence in fences if (fence.language or "").lower() in languages]
        if len(fences) < minimum:
            label = f" tagged {'/'.join(languages)}" if languages else ""
            out.append(
                ctx.violation(
                    "V311", ERROR, doc.rel_path,
                    f"{location} has {len(fences)} fenced block(s){label}, minimum {minimum}",
                    entry.get("fix") or _fence_fix(doc.type, languages),
                    line=line,
                )
            )
    return out


def _fence_fix(type_name: str, languages: List[str]) -> str:
    if "mermaid" in languages:
        return "Add a mermaid diagram."
    return (
        "Add a fenced, language-tagged block. For a Runbook this must be the exact "
        "command an on-call engineer runs; for a Rule, real wrong/right code."
    )


@rule("V312", ERROR, description="Document contains a mermaid diagram")
def v312_require_mermaid(doc, ctx):
    config, spec = _checks(doc, ctx, "require_mermaid")
    if spec is None:
        return None
    minimum = int(spec.get("min", 1)) if isinstance(spec, dict) else int(spec)
    heading = spec.get("heading") if isinstance(spec, dict) else None
    fences = [fence for fence in doc.fences if (fence.language or "").lower() == "mermaid"]
    if heading:
        section = doc.section(heading)
        if section is not None:
            fences = [f for f in fences if section.start_line <= f.line <= section.end_line]
    if len(fences) >= minimum:
        return None
    where = f" under `## {heading}`" if heading else ""
    return ctx.violation(
        "V312", ERROR, doc.rel_path,
        f"{len(fences)} mermaid diagram(s){where}, minimum {minimum}",
        "Add a ```mermaid block. A sequence that crosses a boundary is the one thing "
        "prose reconstructs badly.",
    )


@rule("V313", ERROR, description="A section's table has at least N data rows")
def v313_require_table_rows(doc, ctx):
    config, spec = _checks(doc, ctx, "require_table_rows")
    if spec is None:
        return None
    out = []
    for entry in _as_list(spec):
        heading = entry.get("heading")
        minimum = int(entry.get("min", 1))
        section, missing = _section_or_violation(doc, ctx, "V313", heading)
        if missing:
            out.append(missing)
            continue
        rows = section.table_rows()
        if len(rows) < minimum:
            out.append(
                ctx.violation(
                    "V313", ERROR, doc.rel_path,
                    f"`## {heading}` has {len(rows)} table row(s), minimum {minimum}",
                    entry.get("fix")
                    or f"Add at least {minimum} row(s) to the table under `## {heading}`.",
                    line=section.heading.line,
                )
            )
    return out


@rule("V314", ERROR, description="A section is an ordered list")
def v314_require_ordered_list(doc, ctx):
    config, spec = _checks(doc, ctx, "require_ordered_list")
    if spec is None:
        return None
    out = []
    for entry in _as_list(spec):
        heading = entry.get("heading") if isinstance(entry, dict) else str(entry)
        minimum = int(entry.get("min", 1)) if isinstance(entry, dict) else 1
        section, missing = _section_or_violation(doc, ctx, "V314", heading)
        if missing:
            out.append(missing)
            continue
        ordered = [
            line for line in section.lines
            if re.match(r"^\s{0,3}\d+[.)]\s+\S", line)
        ]
        if len(ordered) < minimum:
            out.append(
                ctx.violation(
                    "V314", ERROR, doc.rel_path,
                    f"`## {heading}` is not an ordered list ({len(ordered)} numbered "
                    f"step(s), minimum {minimum})",
                    "Number the steps. A reader under stress follows a sequence, not prose.",
                    line=section.heading.line,
                )
            )
    return out


@rule("V315", ERROR, description="Named sections are not empty")
def v315_nonempty_sections(doc, ctx):
    config, spec = _checks(doc, ctx, "nonempty_sections")
    if spec is None:
        return None
    out = []
    for entry in _as_list(spec):
        heading = entry if isinstance(entry, str) else entry.get("heading")
        section, missing = _section_or_violation(doc, ctx, "V315", heading)
        if missing:
            out.append(missing)
            continue
        if section.is_empty:
            out.append(
                ctx.violation(
                    "V315", ERROR, doc.rel_path,
                    f"`## {heading}` is empty",
                    f"Write it. `{heading}` is the section that carries this type's value; "
                    "an empty one means the document has not done its job.",
                    line=section.heading.line,
                )
            )
    return out


@rule("V316", ERROR, description="Every item in a section opens with a modal verb")
def v316_modal_verbs(doc, ctx):
    config, spec = _checks(doc, ctx, "require_modal_verbs")
    if spec is None:
        return None
    entries = _as_list(spec)
    out = []
    for entry in entries:
        heading = entry.get("heading") if isinstance(entry, dict) else str(entry)
        verbs = [str(v) for v in _as_list(entry.get("verbs"))] if isinstance(entry, dict) else []
        verbs = verbs or _MODAL_DEFAULT
        section, missing = _section_or_violation(doc, ctx, "V316", heading)
        if missing:
            out.append(missing)
            continue
        pattern = re.compile(
            r"^(?:\*\*)?(?:" + "|".join(re.escape(verb) for verb in verbs) + r")\b",
            re.IGNORECASE if entry.get("case_insensitive") else 0,
        ) if isinstance(entry, dict) else re.compile(
            r"^(?:\*\*)?(?:" + "|".join(re.escape(verb) for verb in verbs) + r")\b"
        )
        for line, text in section.bullets():
            stripped = re.sub(r"^\[[ xX]\]\s*", "", text).lstrip("*_` ")
            if not pattern.match(stripped):
                out.append(
                    ctx.violation(
                        "V316", ERROR, doc.rel_path,
                        f"bullet under `## {heading}` does not open with a modal verb: "
                        f"{text[:70]!r}",
                        "Start with " + " / ".join(verbs) + ". A bullet without a modal "
                        "verb is a description, and descriptions belong in another type.",
                        line=line,
                    )
                )
    return out


@rule("V317", WARN, description="Heading levels follow the corpus convention")
def v317_heading_level(doc, ctx):
    config, spec = _checks(doc, ctx, "heading_level")
    if spec is None:
        config = _config(doc, ctx)
        if config is None:
            return None
        spec = {"max_h1": 0, "allow_h1": ["Citations"]}
    allowed_h1 = {normalise_heading(item) for item in _as_list(spec.get("allow_h1"))}
    max_h1 = int(spec.get("max_h1", 0))
    out = []
    h1s = [h for h in doc.headings_at(1) if normalise_heading(h.text) not in allowed_h1]
    if len(h1s) > max_h1:
        for heading in h1s[max_h1:]:
            out.append(
                ctx.violation(
                    "V317", WARN, doc.rel_path,
                    f"`# {heading.text}` uses a level-1 heading",
                    "Body headings are `##`. The document title lives in frontmatter, and "
                    "`# Citations` is the only permitted level-1 heading.",
                    line=heading.line,
                )
            )
    return out


# --------------------------------------------------------------------------
# V320–V323 — content constraints
# --------------------------------------------------------------------------

@rule("V320", ERROR, description="Body does not contain forbidden patterns")
def v320_forbid_patterns(doc, ctx):
    config, spec = _checks(doc, ctx, "forbid_patterns")
    if spec is None:
        return None
    body = doc.body_content()
    body_lines = body.split("\n")
    out = []
    for entry in _as_list(spec):
        if isinstance(entry, str):
            pattern, message, fix, severity = entry, None, None, ERROR
        else:
            pattern = entry.get("pattern")
            message = entry.get("message")
            fix = entry.get("fix")
            severity = entry.get("severity", ERROR)
        if not pattern:
            continue
        try:
            compiled = re.compile(str(pattern))
        except re.error:
            continue
        for offset, line in enumerate(body_lines):
            match = compiled.search(line)
            if match:
                out.append(
                    ctx.violation(
                        "V320", severity, doc.rel_path,
                        message or f"body matches forbidden pattern {pattern} "
                                   f"({match.group(0)!r})",
                        fix or "Remove it, or move the content to the type that owns it.",
                        line=_body_line_number(doc, line, offset),
                    )
                )
                break
    return out


def _body_line_number(doc, needle: str, fallback_offset: int) -> Optional[int]:
    for offset, line in enumerate(doc.body_lines):
        if line == needle:
            return doc.body_start + offset + 1
    return doc.body_start + fallback_offset + 1


@rule("V321", ERROR, description="Body contains required patterns")
def v321_require_patterns(doc, ctx):
    config, spec = _checks(doc, ctx, "require_patterns")
    if spec is None:
        return None
    body = doc.body_content()
    out = []
    for entry in _as_list(spec):
        pattern = entry.get("pattern") if isinstance(entry, dict) else str(entry)
        minimum = int(entry.get("min", 1)) if isinstance(entry, dict) else 1
        heading = entry.get("heading") if isinstance(entry, dict) else None
        severity = entry.get("severity", ERROR) if isinstance(entry, dict) else ERROR
        if not pattern:
            continue
        haystack = body
        if heading:
            section = doc.section(heading)
            haystack = section.text if section else ""
        try:
            found = len(re.findall(str(pattern), haystack))
        except re.error:
            continue
        if found < minimum:
            where = f" under `## {heading}`" if heading else ""
            out.append(
                ctx.violation(
                    "V321", severity, doc.rel_path,
                    (entry.get("message") if isinstance(entry, dict) else None)
                    or f"expected at least {minimum} match(es) of {pattern}{where}, found {found}",
                    (entry.get("fix") if isinstance(entry, dict) else None)
                    or f"Add content matching {pattern}.",
                )
            )
    return out


@rule("V322", WARN, description="Claim count is within the type maximum")
def v322_max_claims(doc, ctx):
    config = _config(doc, ctx)
    if config is None or config.max_claims is None:
        return None
    source = config.claim_source or {}
    heading = source.get("heading")
    kind = str(source.get("kind", "bullets"))

    if kind == "bullets":
        if not heading:
            return None
        section = doc.section(heading)
        count = len(section.bullets()) if section else 0
        unit = "bullet"
    elif kind == "subsections":
        count = len(doc.subsections(heading, int(source.get("level", 3)))) if heading else 0
        unit = "subsection"
    elif kind == "sections":
        required = {normalise_heading(item) for item in config.required_headings}
        count = len([h for h in doc.headings_at(2) if normalise_heading(h.text) not in required])
        unit = "extra section"
    else:
        return None

    if count <= config.max_claims:
        return None
    return ctx.violation(
        "V322", WARN, doc.rel_path,
        f"{count} {unit}s, maximum {config.max_claims} for type {doc.type}",
        "Split the document. Run the falsification test: if this document is wrong, "
        "can you say what is wrong in one sentence without `and`?",
        line=doc.section(heading).heading.line if heading and doc.section(heading) else None,
    )


@rule("V323", ERROR, description="Prose outside list items is bounded")
def v323_max_prose(doc, ctx):
    config, spec = _checks(doc, ctx, "max_prose_lines_outside")
    if spec is None:
        return None
    out = []
    for entry in _as_list(spec):
        heading = entry.get("heading")
        maximum = int(entry.get("max", 3))
        section = doc.section(heading)
        if section is None:
            continue
        prose = section.prose_lines()
        if len(prose) > maximum:
            out.append(
                ctx.violation(
                    "V323", ERROR, doc.rel_path,
                    f"`## {heading}` has {len(prose)} lines of prose outside its list "
                    f"items, maximum {maximum}",
                    entry.get("fix")
                    or "Justification belongs in a Decision, linked via `derived_from`. "
                       "A Rule carrying paragraphs of rationale is a Decision wearing a "
                       "Rule's clothes.",
                    line=prose[maximum][0],
                )
            )
    return out


# --------------------------------------------------------------------------
# V324/V325 — enumerated items with stable ids (invariants, acceptance criteria)
# --------------------------------------------------------------------------

@rule("V324", ERROR, description="Enumerated section items carry well-formed stable ids")
def v324_section_ids(doc, ctx):
    config, spec = _checks(doc, ctx, "sections")
    if spec is None:
        return None
    out = []
    for entry in _as_list(spec):
        heading = entry.get("heading")
        section, missing = _section_or_violation(doc, ctx, "V324", heading)
        if missing:
            out.append(missing)
            continue
        items = _section_items(doc, entry, heading)
        minimum = int(entry.get("min_items", 0))
        if len(items) < minimum:
            out.append(
                ctx.violation(
                    "V324", ERROR, doc.rel_path,
                    f"`## {heading}` has {len(items)} item(s), minimum {minimum}",
                    entry.get("fix") or f"Add at least {minimum} item under `## {heading}`.",
                    line=section.heading.line,
                )
            )
            continue
        pattern = entry.get("id_pattern")
        if not pattern:
            continue
        compiled = re.compile(str(pattern))
        for line, text in items:
            if not compiled.search(text):
                out.append(
                    ctx.violation(
                        "V324", ERROR, doc.rel_path,
                        f"item under `## {heading}` has no id matching {pattern}: {text[:60]!r}",
                        entry.get("id_fix")
                        or f"Give it a stable id matching {pattern}. Ids are how tests, "
                           "commits, and other documents address this item individually.",
                        line=line,
                    )
                )
    return out


@rule("V325", ERROR, description="Enumerated section items name a verifying artefact")
def v325_section_references(doc, ctx):
    config, spec = _checks(doc, ctx, "sections")
    if spec is None:
        return None
    repo_root = ctx.profile.repo_root
    out = []
    for entry in _as_list(spec):
        if not entry.get("require_path_reference"):
            continue
        heading = entry.get("heading")
        section = doc.section(heading)
        if section is None:
            continue
        field = str(entry.get("reference_label", "verified_by"))
        check_exists = bool(entry.get("reference_must_exist", True))
        for line, text, block in _section_item_blocks(doc, entry, heading):
            references = _PATH_TOKEN_RE.findall(block)
            if not references:
                out.append(
                    ctx.violation(
                        "V325", ERROR, doc.rel_path,
                        f"item under `## {heading}` names no `{field}` artefact: {text[:60]!r}",
                        entry.get("reference_fix")
                        or f"Add a `{field}` line naming the test that asserts this, or "
                           "state in the body why it cannot be mechanically verified. An "
                           "unverified invariant is a wish.",
                        line=line,
                    )
                )
                continue
            if not check_exists:
                continue
            for path, symbol in references:
                problem = _reference_problem(repo_root, path, symbol)
                if problem:
                    out.append(
                        ctx.violation(
                            "V325", ERROR, doc.rel_path,
                            f"item under `## {heading}` references {path}"
                            + (f"::{symbol}" if symbol else "")
                            + f" — {problem}",
                            "Point at a test that exists. This edge is the only one in the "
                            "graph that fails on its own, which is what keeps prose honest.",
                            line=line,
                        )
                    )
    return out


def _reference_problem(repo_root: str, path: str, symbol: str) -> Optional[str]:
    full = os.path.join(repo_root, path)
    if not os.path.exists(full):
        return "the file does not exist"
    if symbol:
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError:
            return None
        if not re.search(r"\b" + re.escape(symbol) + r"\b", content):
            return f"`{symbol}` does not appear in it"
    return None


def _section_items(doc, entry: Dict[str, Any], heading: str):
    kind = str(entry.get("item_kind", "subsection"))
    if kind == "subsection":
        level = int(entry.get("item_level", 3))
        return [(sec.heading.line, sec.heading.text) for sec in doc.subsections(heading, level)]
    section = doc.section(heading)
    return section.bullets() if section else []


def _section_item_blocks(doc, entry: Dict[str, Any], heading: str):
    """Yield ``(line, title, full_text)`` for each enumerated item."""
    kind = str(entry.get("item_kind", "subsection"))
    if kind == "subsection":
        level = int(entry.get("item_level", 3))
        for sec in doc.subsections(heading, level):
            yield sec.heading.line, sec.heading.text, sec.heading.text + "\n" + sec.text
        return
    section = doc.section(heading)
    if section is None:
        return
    for line, text in section.bullets():
        yield line, text, text


# --------------------------------------------------------------------------
# V326–V330 — identity and immutability
# --------------------------------------------------------------------------

@rule("V326", ERROR, description="Filename matches the type's pattern")
def v326_filename(doc, ctx):
    config, spec = _checks(doc, ctx, "filename_pattern")
    if spec is None:
        return None
    if re.match(str(spec), doc.filename):
        return None
    return ctx.violation(
        "V326", ERROR, doc.rel_path,
        f"filename does not match the {doc.type} pattern {spec}",
        "Rename the file. Note that paths are OKF concept ids, so a rename breaks every "
        "inbound link — do it before the document is referenced, or as a migration.",
    )


@rule("V327", ERROR, description="id agrees with the filename")
def v327_id_matches_filename(doc, ctx):
    config, spec = _checks(doc, ctx, "id_matches_filename")
    if spec is None or not doc.id:
        return None
    file_group = str(spec.get("filename_group", 1))
    id_group = str(spec.get("id_group", 1))
    file_pattern = spec.get("filename_pattern") or config.check("filename_pattern")
    id_pattern = spec.get("id_pattern") or config.check("id_pattern")
    if not file_pattern or not id_pattern:
        return None
    file_match = re.match(str(file_pattern), doc.filename)
    id_match = re.match(str(id_pattern), doc.id)
    if not file_match or not id_match:
        return None
    try:
        left = file_match.group(int(file_group))
        right = id_match.group(int(id_group))
    except (IndexError, re.error):
        return None
    if not left or not right:
        return None
    if left.lstrip("0") == right.lstrip("0"):
        return None
    return ctx.violation(
        "V327", ERROR, doc.rel_path,
        f"`id: {doc.id}` does not agree with the filename ({left} vs {right})",
        "Make the id's number match the filename's. Commits and tests reference the id; "
        "humans reference the filename, and they must be the same document.",
        line=doc.frontmatter_line("id"),
    )


@rule("V328", ERROR, scope="corpus", description="Singleton types have exactly one document")
def v328_singleton(ctx):
    out = []
    for name, config in ctx.profile.enabled_types.items():
        if not config.singleton:
            continue
        docs = ctx.corpus.of_type(name)
        if len(docs) <= 1:
            continue
        for doc in docs:
            out.append(
                ctx.violation(
                    "V328", ERROR, doc.rel_path,
                    f"type {name} is a singleton but {len(docs)} documents declare it",
                    "Merge them into one. " + ", ".join(sorted(d.rel_path for d in docs)),
                )
            )
    return out


@rule("V329", ERROR, description="Immutable documents are not modified")
def v329_immutable_body(doc, ctx):
    config = _config(doc, ctx)
    if config is None or not config.immutable_body:
        return None
    git = ctx.git
    if not git.available:
        return None

    repo_rel = os.path.relpath(doc.path, ctx.profile.repo_root).replace(os.sep, "/")
    head = git.show_at_head(repo_rel)
    if head is None:
        return None  # a new document; creation is always allowed

    from ..document import Document as _Doc

    head_doc = _Doc(doc.path, doc.bundle_root, head)
    if _body_hash(head_doc) == _body_hash(doc):
        return _frontmatter_mutation(doc, head_doc, config, ctx)

    if _supersession_in_flight(doc, ctx):
        return None

    return ctx.violation(
        "V329", ERROR, doc.rel_path,
        f"body of an immutable {doc.type} was modified",
        f"A {doc.type} is a record of a moment. Create a new one with "
        f"`supersedes: [{doc.id or '<id>'}]`, then run "
        "`python scripts/docs/supersede.py`. For a genuine typo, a human edits it "
        "directly and says so in the commit message.",
    )


def _body_hash(doc) -> str:
    normalised = "\n".join(line.rstrip() for line in doc.body_lines).strip()
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()


def _frontmatter_mutation(doc, head_doc, config, ctx):
    """Only the fields the profile names as machine-mutable may change."""
    allowed = set(config.mutable_fields)
    changed = [
        key
        for key in set(doc.frontmatter) | set(head_doc.frontmatter)
        if doc.frontmatter.get(key) != head_doc.frontmatter.get(key)
    ]
    illegal = sorted(key for key in changed if key not in allowed)
    if not illegal:
        return None
    return ctx.violation(
        "V329", ERROR, doc.rel_path,
        f"immutable {doc.type} had frontmatter field(s) changed: " + ", ".join(illegal),
        "Only " + (", ".join(sorted(allowed)) or "no fields") + " may change, and only "
        "via scripts/docs/supersede.py.",
        line=doc.frontmatter_start + 1,
    )


def _supersession_in_flight(doc, ctx) -> bool:
    """True when a document superseding this one is new in the working tree."""
    if not doc.id:
        return False
    git = ctx.git
    for other in ctx.corpus.of_type(doc.type):
        if other.rel_path == doc.rel_path:
            continue
        if doc.id not in other.list_field("supersedes"):
            continue
        repo_rel = os.path.relpath(other.path, ctx.profile.repo_root).replace(os.sep, "/")
        if not git.exists_at_head(repo_rel):
            return True
    return False


@rule("V330", ERROR, description="Title is not a code identifier")
def v330_identifier_title(doc, ctx):
    config, spec = _checks(doc, ctx, "forbid_identifier_title")
    if spec is None or not doc.title:
        return None
    title = doc.title.strip().strip("`")
    if " " in title:
        return None
    if not _IDENTIFIER_TITLE_RE.search(title):
        return None
    return ctx.violation(
        "V330", ERROR, doc.rel_path,
        f"`title: {doc.title}` looks like a code identifier",
        "A term must survive a rename of the class that implements it, and people who "
        "never read the code must use the word. If neither holds, this is a code comment, "
        "not a Term.",
        line=doc.frontmatter_line("title"),
    )
