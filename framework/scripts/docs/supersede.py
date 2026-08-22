#!/usr/bin/env python3
"""The only writer to an immutable document's frontmatter.

Superseding is the one mechanical mutation CKF permits on a document whose
body is immutable. It is never done by hand and never by an agent, because
a half-applied supersession leaves the graph containing a lie.

    python scripts/docs/supersede.py --new ADR-0011 --supersedes ADR-0003
    python scripts/docs/supersede.py --new 0011 --supersedes 0003 --dry-run

Four operations, in order:

1. Verify the new document exists, is active, and already lists the old one
   in its ``supersedes`` field. The authored direction comes first; this
   script only materialises the inverse.
2. Set ``status`` and ``superseded_by`` in the OLD document's frontmatter.
   The body is not touched, and the script refuses if the body differs from
   HEAD — that would mean someone had already edited an immutable document.
3. Append an entry to the bundle log.
4. Emit the review list: every document derived from the superseded one.

Step 4 is the point of the whole mechanism. Superseding a decision without
reviewing what was derived from it is how a corpus ends up instructing code
to follow a policy that was reversed eighteen months ago.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ckf import cli  # noqa: E402
from ckf.corpus import discover  # noqa: E402
from ckf.document import Document, read_document  # noqa: E402
from ckf.gitutil import Git, iso_now  # noqa: E402
from ckf.profile import Profile  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="supersede.py",
        description="Mark a document superseded by another, and list what needs review.",
    )
    cli.add_common_arguments(parser)
    parser.add_argument("--new", required=True, metavar="ID", help="the superseding document")
    parser.add_argument(
        "--supersedes", required=True, nargs="+", metavar="ID", help="the document(s) it replaces"
    )
    parser.add_argument("--dry-run", action="store_true", help="report without writing")
    parser.add_argument(
        "--force-body-mismatch",
        action="store_true",
        help="proceed even if a target's body differs from HEAD (needs a human decision)",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    profile = cli.resolve_profile(args)
    corpus = discover(profile)
    git = Git(profile.repo_root)

    new_doc = _resolve(corpus, args.new)
    if new_doc is None:
        cli.fail(f"{args.new} is not in the bundle")

    if new_doc.status != "active":
        cli.fail(f"{args.new} has status `{new_doc.status}`; only an active document may supersede")

    declared = set(new_doc.list_field("supersedes"))
    targets: List[Document] = []
    for reference in args.supersedes:
        target = _resolve(corpus, reference)
        if target is None:
            cli.fail(f"{reference} is not in the bundle")
        if target.type != new_doc.type:
            cli.fail(
                f"{reference} is a {target.type} but {args.new} is a {new_doc.type}; "
                "supersession is within a type"
            )
        if target.id not in declared and reference not in declared:
            cli.fail(
                f"{args.new} does not list {reference} in its `supersedes` field.\n"
                "       Author that edge first — this script only materialises the inverse, "
                "which is what keeps the graph from containing a half-updated pair."
            )
        targets.append(target)

    changed: List[str] = []
    for target in targets:
        problem = _body_matches_head(profile, git, target)
        if problem and not args.force_body_mismatch:
            cli.fail(
                f"{target.rel_path} {problem}.\n"
                "       Refusing to touch it. An immutable document that already differs "
                "from HEAD needs a person to decide what happened."
            )
        if args.dry_run:
            print(f"would mark {target.rel_path} superseded by {new_doc.id}")
        else:
            _apply(target, new_doc)
            changed.append(target.rel_path)
            print(f"marked {target.rel_path} superseded by {new_doc.id}")

    if not args.dry_run and changed:
        _append_log(profile, new_doc, targets)

    _report_derived(profile, corpus, targets)
    return cli.EXIT_OK


def _resolve(corpus, reference: str) -> Optional[Document]:
    doc = corpus.resolve(reference)
    if doc is not None:
        return doc
    # Accept a bare number for numbered types: `--supersedes 0003`.
    if re.fullmatch(r"\d+", str(reference)):
        padded = str(reference).zfill(4)
        for candidate in corpus.concepts:
            if candidate.id and candidate.id.endswith(padded):
                return candidate
            if candidate.filename.startswith(padded + "-"):
                return candidate
    return None


def _body_matches_head(profile: Profile, git: Git, doc: Document) -> Optional[str]:
    if not git.available:
        return None
    repo_rel = os.path.relpath(doc.path, profile.repo_root).replace(os.sep, "/")
    head = git.show_at_head(repo_rel)
    if head is None:
        return None
    head_doc = Document(doc.path, doc.bundle_root, head)
    left = "\n".join(line.rstrip() for line in head_doc.body_lines).strip()
    right = "\n".join(line.rstrip() for line in doc.body_lines).strip()
    if left != right:
        return "has a body that differs from HEAD"
    return None


def _apply(target: Document, new_doc: Document) -> None:
    """Rewrite frontmatter lines in place. The body is never touched."""
    lines = list(target.all_lines)
    block = list(target.frontmatter_raw)
    spans = target.frontmatter_spans()

    block = _set_field(block, spans, "status", "superseded")
    spans = _respan(block)
    block = _set_field(block, spans, "superseded_by", f"[{new_doc.id}]")

    rebuilt = (
        lines[: target.frontmatter_start + 1] + block + lines[target.frontmatter_end:]
    )
    text = "\n".join(rebuilt)
    if not text.endswith("\n"):
        text += "\n"
    with open(target.path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _respan(block: List[str]):
    spans = {}
    current = None
    start = 0
    for index, line in enumerate(block):
        if line and not line.startswith((" ", "\t")):
            match = re.match(r"^([A-Za-z_][\w.-]*)\s*:", line)
            if match:
                if current is not None:
                    spans[current] = (start, index)
                current = match.group(1)
                start = index
    if current is not None:
        spans[current] = (start, len(block))
    return spans


def _set_field(block: List[str], spans, key: str, value: str) -> List[str]:
    if key in spans:
        start, end = spans[key]
        return block[:start] + [f"{key}: {value}"] + block[end:]
    return block + [f"{key}: {value}"]


def _append_log(profile: Profile, new_doc: Document, targets: List[Document]) -> None:
    log_path = os.path.join(profile.bundle_root, "log.md")
    today = iso_now()[:10]
    names = ", ".join(f"{t.id}" for t in targets)
    entry = f"- {new_doc.id} ({new_doc.title}) supersedes {names}."

    if not os.path.exists(log_path):
        content = f"# Change history\n\n## {today}\n\n{entry}\n"
        with open(log_path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return

    with open(log_path, "r", encoding="utf-8") as handle:
        lines = handle.read().split("\n")

    heading = f"## {today}"
    if heading in lines:
        index = lines.index(heading) + 1
        while index < len(lines) and not lines[index].strip():
            index += 1
        lines.insert(index, entry)
    else:
        insert_at = 0
        for index, line in enumerate(lines):
            if line.startswith("## "):
                insert_at = index
                break
        else:
            insert_at = len(lines)
        lines[insert_at:insert_at] = [heading, "", entry, ""]

    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))


def _report_derived(profile: Profile, corpus, targets: List[Document]) -> None:
    fields = [
        name for name, config in profile.relationships.items()
        if config.get("review_on_target_superseded")
    ]
    affected = []
    for doc in corpus.authored:
        for field in fields:
            for reference in doc.list_field(field):
                resolved = corpus.resolve(reference)
                if resolved in targets:
                    affected.append((doc.rel_path, field, reference))

    print()
    if not affected:
        print("Nothing is derived from the superseded document(s). No review needed.")
        return
    print("REVIEW REQUIRED — these documents are derived from what you just superseded:")
    for path, field, reference in affected:
        print(f"  {path}  ({field}: {reference})")
    print()
    print(
        "Read each against the new decision, then update or deprecate it. This list is\n"
        "the point of running this script rather than editing frontmatter by hand."
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:  # pragma: no cover
        sys.exit(130)
