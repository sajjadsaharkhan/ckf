#!/usr/bin/env python3
"""Regenerate every derived artefact in the bundle.

Index regeneration is a BUILD STEP, not a lifecycle stage and not a command
a person remembers to run. CI regenerates and diffs; a non-empty diff fails
the build. That is the layer that actually guarantees the committed indexes
are current, because it catches edits made outside the agent entirely.

    python scripts/docs/genindex.py --write     # regenerate in place
    python scripts/docs/genindex.py --check     # regenerate and diff (CI)

Produced artefacts
    <bundle>/index.md                 bundle map, okf_version, profile_version
    <bundle>/<category>/index.md      category index, preserving manual blocks
    <bundle>/language/index.md        the single-page glossary
    <bundle>/generated/invariants.md  flat cross-aggregate invariant register
    <bundle>/generated/graph.md       adjacency listing with derived inverses

Category indexes carry one hand-maintained block between CKF:MANUAL markers,
holding that category's admission criteria and exemplar pointer. That block
is preserved verbatim; everything around it is regenerated. It lives there
because it is the file an agent reads when browsing the category, so the
standard arrives exactly when it is needed.
"""

from __future__ import annotations

import argparse
import difflib
import os
import sys
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ckf import cli  # noqa: E402
from ckf.corpus import discover  # noqa: E402
import datetime as _dt  # noqa: E402

from ckf.gitutil import iso_now, parse_iso  # noqa: E402
from ckf.profile import Profile  # noqa: E402

MANUAL_OPEN = "<!-- CKF:MANUAL -->"
MANUAL_CLOSE = "<!-- /CKF:MANUAL -->"
GENERATED_BANNER = "<!-- GENERATED FILE — DO NOT EDIT. Source: scripts/docs/genindex.py -->"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="genindex.py", description="Regenerate CKF derived artefacts."
    )
    cli.add_common_arguments(parser)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="write regenerated files in place")
    mode.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and fail if the committed files differ",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress per-file output")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if not args.write and not args.check:
        args.check = True

    profile = cli.resolve_profile(args)
    cli.check_profile_integrity(profile)
    corpus = discover(profile)

    artefacts = generate_all(profile, corpus)

    stale: List[str] = []
    written: List[str] = []
    for rel_path, content in artefacts.items():
        full = os.path.join(profile.bundle_root, rel_path)
        existing = _read(full)
        if existing == content:
            continue
        if args.write:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as handle:
                handle.write(content)
            written.append(rel_path)
        else:
            stale.append(rel_path)
            if not args.quiet:
                _print_diff(rel_path, existing or "", content)

    if args.write:
        if not args.quiet:
            for rel_path in written:
                print(f"wrote {profile.bundle_dir}/{rel_path}")
            if not written:
                print("all derived artefacts already current")
        return cli.EXIT_OK

    if stale:
        sys.stderr.write(
            "\n"
            + f"{len(stale)} derived artefact(s) differ from freshly generated output:\n"
        )
        for rel_path in stale:
            sys.stderr.write(f"  {profile.bundle_dir}/{rel_path}\n")
        sys.stderr.write("\nRun `python scripts/docs/genindex.py --write` and commit the result.\n")
        return cli.EXIT_VIOLATIONS

    if not args.quiet:
        print(f"{len(artefacts)} derived artefact(s) current")
    return cli.EXIT_OK


def _read(path: str) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return None


def _print_diff(rel_path: str, before: str, after: str) -> None:
    diff = difflib.unified_diff(
        before.splitlines(True),
        after.splitlines(True),
        fromfile=f"a/{rel_path}",
        tofile=f"b/{rel_path}",
        n=2,
    )
    sys.stdout.writelines(diff)


# --------------------------------------------------------------------------
# generation
# --------------------------------------------------------------------------

def generate_all(profile: Profile, corpus) -> "Dict[str, str]":
    artefacts: Dict[str, str] = {}
    artefacts["index.md"] = render_root_index(profile, corpus)

    for type_name, config in profile.enabled_types.items():
        directory = config.dir
        if not directory:
            continue
        if directory == "language" or config.get("is_glossary"):
            continue
        rel = f"{directory}/index.md"
        artefacts[rel] = render_category_index(profile, corpus, type_name, directory)

    glossary_types = [
        name for name, config in profile.enabled_types.items() if config.get("is_glossary")
    ]
    for type_name in glossary_types:
        directory = profile.enabled_types[type_name].dir
        artefacts[f"{directory}/index.md"] = render_glossary(profile, corpus, type_name, directory)

    declared = set(profile.generated_paths())
    if "generated/invariants.md" in declared:
        artefacts["generated/invariants.md"] = render_invariants(profile, corpus)
    if "generated/graph.md" in declared:
        artefacts["generated/graph.md"] = render_graph(profile, corpus)
    if any(path.startswith("generated/") for path in declared):
        artefacts["generated/index.md"] = render_generated_index(profile, corpus)

    return artefacts


def _manual_block(path: str, default: str) -> str:
    existing = _read(path)
    if existing and MANUAL_OPEN in existing and MANUAL_CLOSE in existing:
        start = existing.index(MANUAL_OPEN)
        end = existing.index(MANUAL_CLOSE) + len(MANUAL_CLOSE)
        return existing[start:end]
    return default


def _entry(doc) -> str:
    name = doc.title or doc.concept_id.rsplit("/", 1)[-1]
    href = os.path.basename(doc.rel_path)
    marker = ""
    if doc.status == "deprecated":
        marker = " *(deprecated)*"
    elif doc.status == "superseded":
        replacement = ", ".join(doc.list_field("superseded_by"))
        marker = f" *(superseded by {replacement})*" if replacement else " *(superseded)*"
    elif doc.status == "draft":
        marker = " *(draft)*"
    description = doc.description.strip()
    suffix = f" — {description}" if description else ""
    return f"* [{name}]({href}){marker}{suffix}"


def _nested_entry(doc, base_dir: str) -> str:
    name = doc.title or doc.concept_id.rsplit("/", 1)[-1]
    href = doc.rel_path[len(base_dir) + 1:] if base_dir else doc.rel_path
    description = doc.description.strip()
    suffix = f" — {description}" if description else ""
    return f"* [{name}]({href}){suffix}"


def render_root_index(profile: Profile, corpus) -> str:
    manual_default = (
        f"{MANUAL_OPEN}\n"
        f"{profile.project_value('description', 'The curated knowledge base for this repository.')}\n"
        "\n"
        "This bundle holds WHY and invariants. Tests own exact behaviour; code owns HOW.\n"
        "Nothing enters it without passing the admission gate — run `/doc`.\n"
        f"{MANUAL_CLOSE}"
    )
    manual = _manual_block(os.path.join(profile.bundle_root, "index.md"), manual_default)

    lines = [
        "---",
        f'okf_version: "{profile.okf_version}"',
        f'profile_version: "{profile.profile_version}"',
        "---",
        "",
        f"# {profile.project_value('name', 'Knowledge bundle')}",
        "",
        manual,
        "",
        "## Categories",
        "",
    ]

    for type_name, config in profile.enabled_types.items():
        directory = config.dir
        docs = [d for d in corpus.authored_of_type(type_name) if d.status != "superseded"]
        if config.singleton:
            target = corpus.authored_of_type(type_name)
            if target:
                lines.append(_entry(target[0]))
            continue
        if not directory:
            continue
        count = len(docs)
        label = type_name if count == 1 else f"{type_name}s"
        lines.append(f"* [{label}]({directory}/index.md) — {count} document(s)")

    lines.extend(["", "## Log", "", "* [Change history](log.md)", ""])
    return "\n".join(lines)


_DEFAULT_ADMISSION = {
    "Charter": "The charter states what this system is responsible for and — more "
               "importantly — what it is not. Edited on genuine scope change only.",
    "Decision": "A Decision is admitted only when a real alternative existed, the choice "
                "still constrains future work, and the reasoning is not recoverable from "
                "the code. It is immutable: to change it, supersede it.",
    "Rule": "A Rule is admitted only if it recurs across files, no analyzer can enforce "
            "it, and it can be stated as one imperative sentence with a wrong/right pair. "
            "Rejected candidates usually belong in an analyzer, a test name, or a Decision "
            "if the interesting part is why.",
    "Domain": "One aggregate per document: its purpose, the fields that carry meaning, its "
              "lifecycle, and invariants with stable ids and live tests. Not the schema — "
              "that is generated.",
    "Flow": "One trigger per document, and only for sequences that cross a boundary "
            "between contexts or systems. Single-context CRUD is a bullet list in a Domain "
            "document. The failure section is the reason the type exists.",
    "Interface": "One external system per document, covering the semantics no schema "
                 "captures: idempotency, retry behaviour, which errors are transient, and "
                 "what a 200 actually means.",
    "Runbook": "One symptom per document, written for a reader under stress at 3am. Exact "
               "commands, or it is not a runbook. `Troubleshooting` as a document is the "
               "anti-pattern this type exists to prevent.",
    "Term": "One noun per document, and only words that outsiders use and that survive a "
            "rename of the class implementing them.",
}


def _admission_default(profile: Profile, type_name: str, config) -> str:
    exemplar = config.exemplar or ""
    if str(exemplar).startswith("reference:"):
        pointer = (
            f"**Exemplar:** none promoted yet — comparing against the CKF reference "
            f"exemplar `.docmeta/reference/{exemplar[len('reference:'):]}.md`. "
            "Promote a real document here as soon as one is good enough."
        )
    elif exemplar:
        concept = str(exemplar)
        directory = config.dir
        href = concept[len(directory) + 1:] if directory and concept.startswith(directory + "/") else concept
        pointer = f"**Exemplar:** [{href.rsplit('/', 1)[-1]}]({href}.md)"
    else:
        pointer = "**Exemplar:** not declared."

    criteria = _DEFAULT_ADMISSION.get(type_name, "")
    body = f"{MANUAL_OPEN}\n{pointer}\n"
    if criteria:
        body += f"\n**Admission criteria.** {criteria}\n"
    body += MANUAL_CLOSE
    return body


def render_category_index(profile: Profile, corpus, type_name: str, directory: str) -> str:
    config = profile.enabled_types[type_name]
    path = os.path.join(profile.bundle_root, directory, "index.md")
    manual = _manual_block(path, _admission_default(profile, type_name, config))

    docs = sorted(corpus.authored_of_type(type_name), key=lambda d: d.rel_path)
    active = [d for d in docs if d.status not in ("superseded",)]
    retired = [d for d in docs if d.status == "superseded"]

    title = type_name if config.singleton else f"{type_name}s"
    lines = [f"# {title}", "", manual, "", "## Concepts", ""]

    if config.nested:
        groups: Dict[str, List] = defaultdict(list)
        for doc in active:
            relative = doc.rel_path[len(directory) + 1:] if directory else doc.rel_path
            group = relative.split("/")[0] if "/" in relative else ""
            groups[group].append(doc)
        for group in sorted(groups):
            if group:
                lines.append(f"### {group}")
                lines.append("")
            for doc in groups[group]:
                lines.append(_nested_entry(doc, directory))
            lines.append("")
        if not groups:
            lines.append("*No documents yet.*")
            lines.append("")
    else:
        for doc in active:
            lines.append(_entry(doc))
        if not active:
            lines.append("*No documents yet.*")
        lines.append("")

    if retired:
        lines.extend(["## Superseded", ""])
        for doc in retired:
            lines.append(_entry(doc))
        lines.append("")

    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n"


def render_glossary(profile: Profile, corpus, type_name: str, directory: str) -> str:
    docs = sorted(
        (d for d in corpus.authored_of_type(type_name) if d.status != "superseded"),
        key=lambda d: (d.title or d.concept_id).lower(),
    )
    lines = [
        GENERATED_BANNER,
        "",
        "# Glossary",
        "",
        "Every defined term, rendered from each concept's `description`. Edit the "
        "individual term documents, not this file.",
        "",
    ]
    if not docs:
        lines.append("*No terms defined yet.*")
    else:
        current_letter = ""
        for doc in docs:
            name = (doc.title or doc.concept_id.rsplit("/", 1)[-1]).strip()
            letter = name[:1].upper()
            if letter != current_letter:
                current_letter = letter
                lines.extend([f"## {letter}", ""])
            href = os.path.basename(doc.rel_path)
            marker = " *(deprecated)*" if doc.status == "deprecated" else ""
            lines.append(f"**[{name}]({href})**{marker} — {doc.description.strip()}")
            lines.append("")
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n"


def render_invariants(profile: Profile, corpus) -> str:
    """Flat cross-aggregate register. The per-aggregate documents remain the source."""
    import re

    rows: List[Tuple[str, str, str, str]] = []
    for type_name, config in profile.enabled_types.items():
        spec = config.check("sections") or []
        specs = spec if isinstance(spec, list) else [spec]
        for entry in specs:
            heading = entry.get("heading")
            pattern = entry.get("id_pattern")
            if not heading or not pattern:
                continue
            compiled = re.compile(str(pattern))
            for doc in corpus.authored_of_type(type_name):
                if doc.status == "superseded":
                    continue
                level = int(entry.get("item_level", 3))
                if entry.get("item_kind", "subsection") == "subsection":
                    items = [
                        (section.heading.text, section.text)
                        for section in doc.subsections(heading, level)
                    ]
                else:
                    section = doc.section(heading)
                    items = [(text, text) for _, text in section.bullets()] if section else []
                for title, body in items:
                    match = compiled.search(title)
                    if not match:
                        continue
                    identifier = match.group(1) if match.groups() else match.group(0)
                    statement = title[match.end():].strip(" —-–:")
                    reference = _first_path(body)
                    rows.append((identifier, statement, doc.rel_path, reference))

    rows.sort(key=lambda row: row[0])
    lines = [
        "---",
        "type: Domain",
        "id: GEN-invariants",
        "title: Invariant register",
        "description: Generated flat register of every invariant across the corpus.",
        "status: active",
        "authored_by: generated",
        "tags: [{}]".format(_default_context(profile)),
        f"timestamp: {_stable_timestamp(corpus)}",
        'source_of_truth: "scripts/docs/genindex.py"',
        "---",
        "",
        GENERATED_BANNER,
        "",
        "# Invariant register",
        "",
        "Every invariant in the corpus, flattened for cross-cutting review. The owning "
        "document remains the source of truth; this file exists so nobody has to open "
        "every aggregate to answer a question about all of them.",
        "",
    ]
    if not rows:
        lines.append("*No invariants declared yet.*")
    else:
        lines.extend(["| ID | Invariant | Owner | Verified by |", "|---|---|---|---|"])
        for identifier, statement, owner, reference in rows:
            lines.append(
                f"| `{identifier}` | {statement or '—'} | [/{owner}](/{owner}) | "
                f"{'`' + reference + '`' if reference else '**none**'} |"
            )
    lines.append("")
    return "\n".join(lines)


def _first_path(text: str) -> str:
    import re

    match = re.search(r"(?<![\w/.])((?:[\w.-]+/)+[\w.-]+\.[A-Za-z0-9]+(?:::[\w.<>\[\]-]+)?)", text)
    return match.group(1) if match else ""


def render_graph(profile: Profile, corpus) -> str:
    authored = {
        name: config
        for name, config in profile.relationships.items()
        if config.get("targets", "document") == "document" and not config.get("derived")
    }
    inverse_names = {
        "supersedes": "superseded_by",
        "derived_from": "derives",
        "related": "related",
    }

    inverse: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for doc in corpus.authored:
        for field in authored:
            for reference in doc.list_field(field):
                target = corpus.resolve(reference)
                if target is not None:
                    inverse[target.rel_path].append((inverse_names.get(field, field), doc.rel_path))

    mentions: Dict[str, List[str]] = defaultdict(list)
    for doc in corpus.authored:
        for link in doc.links:
            resolved = corpus.resolve_link(doc, link.target)
            if resolved and resolved in corpus.by_path and resolved != doc.rel_path:
                if doc.rel_path not in mentions[resolved]:
                    mentions[resolved].append(doc.rel_path)

    lines = [
        "---",
        "type: Domain",
        "id: GEN-graph",
        "title: Knowledge graph",
        "description: Generated adjacency listing with every derived inverse materialised.",
        "status: active",
        "authored_by: generated",
        "tags: [{}]".format(_default_context(profile)),
        f"timestamp: {_stable_timestamp(corpus)}",
        'source_of_truth: "scripts/docs/genindex.py"',
        "---",
        "",
        GENERATED_BANNER,
        "",
        "# Knowledge graph",
        "",
        "Authored edges appear in each document's frontmatter; every inverse below is "
        "derived. Nothing here is hand-maintained, which is what keeps the graph from "
        "containing a half-updated lie.",
        "",
    ]

    for doc in sorted(corpus.authored, key=lambda d: d.rel_path):
        if doc.status == "draft":
            continue
        edges: List[str] = []
        for field in authored:
            values = doc.list_field(field)
            if values:
                edges.append(f"{field}: " + ", ".join(f"`{v}`" for v in values))
        for name, source in sorted(inverse.get(doc.rel_path, [])):
            warning = ""
            if name == "derives" and doc.status == "superseded":
                warning = "  ⚠ review: parent superseded"
            edges.append(f"{name}: [/{source}](/{source}){warning}")
        mentioned = mentions.get(doc.rel_path, [])
        if mentioned:
            edges.append("mentioned_by: " + ", ".join(f"[/{m}](/{m})" for m in sorted(mentioned)))
        if not edges:
            continue
        header = f"## {doc.id or doc.concept_id} — {doc.title or doc.concept_id}"
        lines.append(header)
        lines.append("")
        lines.append(f"[/{doc.rel_path}](/{doc.rel_path}) · status: {doc.status}")
        lines.append("")
        for edge in edges:
            lines.append(f"* {edge}")
        lines.append("")

    if len(lines) <= 18:
        lines.append("*No typed relationships declared yet.*")
        lines.append("")
    return "\n".join(lines)


def render_generated_index(profile: Profile, corpus) -> str:
    lines = [
        "# Generated",
        "",
        MANUAL_OPEN,
        "**Do not edit anything in this directory.** Every file here is derived from a "
        "source of truth named in its frontmatter. A `PreToolUse` hook denies agent "
        "writes, the validator checks provenance, and CI regenerates and diffs — that "
        "last layer is the actual guarantee.",
        MANUAL_CLOSE,
        "",
        "## Concepts",
        "",
    ]
    entries = []
    for record in profile.generated:
        rel = str(record.get("path", ""))
        if not rel.startswith("generated/"):
            continue
        name = str(record.get("title") or rel.rsplit("/", 1)[-1])
        source = record.get("source_of_truth", "")
        entries.append(f"* [{name}]({rel.split('/', 1)[1]}) — regenerated by `{source}`")
    lines.extend(entries or ["*Nothing generated yet.*"])
    lines.append("")
    return "\n".join(lines)


def _default_context(profile: Profile) -> str:
    contexts = profile.tag_facets.get("context", [])
    for preferred in ("platform", "cross-context", "core"):
        if preferred in contexts:
            return preferred
    return contexts[0] if contexts else "platform"


def _stable_timestamp(corpus) -> str:
    """Derive from the newest source document, never from the run time.

    Otherwise every regeneration makes every artefact look fresh and the
    staleness signal loses its meaning.
    """
    # PyYAML hands back datetimes, the fallback parser strings; compare parsed
    # values and emit one canonical form so output is identical either way.
    newest = None
    for doc in corpus.concepts:
        raw = doc.frontmatter.get("timestamp")
        parsed = parse_iso(raw.isoformat() if hasattr(raw, "isoformat") else str(raw or ""))
        if parsed and (newest is None or parsed > newest):
            newest = parsed
    if newest is None:
        return iso_now()
    return newest.astimezone(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:  # pragma: no cover
        sys.exit(130)
