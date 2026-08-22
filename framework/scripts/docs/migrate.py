#!/usr/bin/env python3
"""Apply a framework change to the existing corpus.

The requirement this satisfies is explicit: **determining which documents
became non-compliant must not depend on a human discovering them.**

Because the validator hard-codes nothing, that reduces to arithmetic::

    affected = validate(corpus, new_profile) - validate(corpus, old_profile)

Everything here is procedure around that one property.

    python scripts/docs/migrate.py --migration 0003 --dry-run
    python scripts/docs/migrate.py --migration 0003 --apply --only auto
    python scripts/docs/migrate.py --migration 0003 --apply --only manual
    python scripts/docs/migrate.py --rewrite-links --from language --to glossary

A migration file declares four things: a SELECTOR (always a validator
expression, never prose), a TRANSFORM (auto or manual), a VERIFICATION
command, and an EXEMPT list. ``Exempt`` must be empty for a migration to be
complete — a migration with permanent exemptions has forked the standard,
which is the outcome this mechanism exists to prevent.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Set, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ckf import cli  # noqa: E402
from ckf.corpus import discover  # noqa: E402
from ckf.document import Document, read_document  # noqa: E402
from ckf.gitutil import Git  # noqa: E402
from ckf.profile import Profile, load_profile  # noqa: E402
from ckf.report import ERROR, WARN  # noqa: E402
from ckf.rules import Context, run  # noqa: E402

MIGRATIONS_DIR = os.path.join(".docmeta", "migrations")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="migrate.py", description="Apply a CKF profile migration to the corpus."
    )
    cli.add_common_arguments(parser)
    parser.add_argument("--migration", metavar="NNNN", help="migration number")
    parser.add_argument("--dry-run", action="store_true", help="compute and report only")
    parser.add_argument("--apply", action="store_true", help="apply the AUTO transforms")
    parser.add_argument("--only", choices=("auto", "manual"), help="restrict to one class")
    parser.add_argument(
        "--against",
        metavar="FILE",
        help="compare the corpus against this OLD profile to compute the affected set "
             "(default: the profile at git HEAD)",
    )
    parser.add_argument("--rewrite-links", action="store_true", help="rewrite links after a move")
    parser.add_argument("--from", dest="from_dir", metavar="DIR")
    parser.add_argument("--to", dest="to_dir", metavar="DIR")
    parser.add_argument("--list", action="store_true", help="list migrations and their status")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    profile = cli.resolve_profile(args)

    if args.list:
        return _list(profile)

    if args.rewrite_links:
        if not args.from_dir or not args.to_dir:
            cli.fail("--rewrite-links needs --from and --to")
        return _rewrite_links(profile, args.from_dir, args.to_dir, apply=args.apply)

    if not args.migration:
        cli.fail("pass --migration NNNN, --list, or --rewrite-links")

    spec = _load_migration(profile, args.migration)
    print(f"Migration {spec['migration']} — {spec.get('title', '(untitled)')}")
    print(f"profile {spec.get('profile_from', '?')} → {spec.get('profile_to', '?')}")
    print()

    affected, note = compute_affected(profile, args.against)
    if note:
        print(note)
        print()

    if not affected:
        print("Affected (computed by validating against the new profile): 0")
        print()
        print("Nothing to migrate. If that looks wrong, the SELECTOR is wrong — fix the")
        print("migration, not the documents.")
        return cli.EXIT_OK

    classification = spec.get("transform_class", "manual").strip().lower()
    auto_rules = set(str(r) for r in (spec.get("auto_rules") or []))

    auto: List[Tuple[str, str]] = []
    manual: List[Tuple[str, str]] = []
    for path, message, rule_id in affected:
        target = auto if (classification == "auto" or rule_id in auto_rules) else manual
        target.append((path, f"{rule_id}  {message}"))

    print(f"Affected (computed by validating against the new profile): {len(affected)}")
    print()
    for path, detail in manual:
        print(f"  MANUAL  {path}\n          {detail}")
    for path, detail in auto:
        print(f"  AUTO    {path}\n          {detail}")
    print()
    print(f"AUTO: {len(auto)}    MANUAL: {len(manual)}")

    if not args.apply:
        print()
        print("Run with --apply --only auto to apply the mechanical set in one commit,")
        print("then --apply --only manual to work through the rest one at a time.")
        return cli.EXIT_OK

    if args.only == "manual" or (args.only is None and manual and not auto):
        print()
        print("MANUAL transforms are not batched. Each needs information that is not in")
        print("the document, and an AUTO migration that guesses produces confidently wrong")
        print("metadata across the whole corpus in one commit — invisible, because")
        print("everything validates. Work through this list with a person:")
        for path, detail in manual:
            print(f"  {path}")
        return cli.EXIT_VIOLATIONS

    applied = _apply_auto(profile, [path for path, _ in auto], spec)
    print()
    print(f"applied to {applied} document(s)")
    print(f"verify with: {spec.get('verification', 'python scripts/docs/validate.py --all')}")
    return cli.EXIT_OK


# --------------------------------------------------------------------------
# the computed affected set
# --------------------------------------------------------------------------

def compute_affected(
    profile: Profile, against: Optional[str] = None
) -> Tuple[List[Tuple[str, str, str]], Optional[str]]:
    """Return violations present under the new profile but not the old one."""
    new_violations = _violations(profile)

    old_profile_text = None
    note = None
    if against:
        with open(against, "r", encoding="utf-8") as handle:
            old_profile_text = handle.read()
    else:
        git = Git(profile.repo_root)
        rel = os.path.relpath(profile.path, profile.repo_root).replace(os.sep, "/")
        old_profile_text = git.show_at_head(rel)
        if old_profile_text is None:
            note = (
                "No previous profile available (not a git checkout, or the profile is new).\n"
                "Reporting every current violation as affected."
            )

    if old_profile_text is None:
        return sorted(new_violations), note

    with tempfile.TemporaryDirectory() as tmp:
        old_path = os.path.join(tmp, "profile.yaml")
        with open(old_path, "w", encoding="utf-8") as handle:
            handle.write(old_profile_text)
        try:
            old_profile = load_profile(old_path, profile.repo_root)
            old_violations = _violations(old_profile)
        except Exception as exc:  # a broken old profile must not stop the migration
            return sorted(new_violations), f"could not evaluate the previous profile: {exc}"

    old_keys = {(path, message, rule) for path, message, rule in old_violations}
    return sorted(v for v in new_violations if v not in old_keys), note


def _violations(profile: Profile) -> Set[Tuple[str, str, str]]:
    corpus = discover(profile)
    context = Context(profile, corpus, Git(profile.repo_root), {})
    report = run(context, corpus.documents, ["core", "graph"])
    return {
        (v.path, v.message, v.rule)
        for v in report.violations
        if v.severity in (ERROR, WARN)
    }


# --------------------------------------------------------------------------
# migration files
# --------------------------------------------------------------------------

def _load_migration(profile: Profile, number: str) -> Dict[str, Any]:
    directory = os.path.join(profile.repo_root, MIGRATIONS_DIR)
    matches = sorted(glob.glob(os.path.join(directory, f"{number}-*.md")))
    if not matches:
        cli.fail(f"no migration file matching {number}-*.md in {MIGRATIONS_DIR}/")
    doc = read_document(matches[0], directory)
    spec = dict(doc.frontmatter)
    spec.setdefault("migration", number)

    section = doc.section("Transform")
    if section is not None:
        text = section.text
        if re.search(r"\bclass\s*:?\s*\**auto\b", text, re.IGNORECASE):
            spec.setdefault("transform_class", "auto")
        elif re.search(r"\bclass\s*:?\s*\**manual\b", text, re.IGNORECASE):
            spec.setdefault("transform_class", "manual")

    verification = doc.section("Verification")
    if verification is not None:
        match = re.search(r"`([^`]+)`", verification.text)
        if match:
            spec.setdefault("verification", match.group(1))

    for required in ("Selector", "Transform", "Verification", "Exempt"):
        if doc.section(required) is None:
            cli.fail(
                f"{os.path.basename(matches[0])} has no `## {required}` section. A migration "
                "needs all four: Selector, Transform, Verification, Exempt."
            )

    exempt = doc.section("Exempt")
    entries = [text for _, text in exempt.bullets()] if exempt else []
    spec["exempt"] = entries
    spec["path"] = matches[0]
    return spec


def _list(profile: Profile) -> int:
    directory = os.path.join(profile.repo_root, MIGRATIONS_DIR)
    files = sorted(glob.glob(os.path.join(directory, "*.md")))
    if not files:
        print("no migrations")
        return cli.EXIT_OK
    for path in files:
        doc = read_document(path, directory)
        status = doc.field("status", "unknown")
        exempt = doc.section("Exempt")
        count = len(exempt.bullets()) if exempt else 0
        flag = ""
        if status == "complete" and count:
            flag = "  ⚠ complete with a non-empty Exempt list — the standard has forked"
        print(f"{doc.field('migration', '????'):<6} {status:<12} {doc.field('title', '')}{flag}")
    return cli.EXIT_OK


# --------------------------------------------------------------------------
# transforms
# --------------------------------------------------------------------------

def _apply_auto(profile: Profile, paths: List[str], spec: Dict[str, Any]) -> int:
    """Apply the mechanical transforms a migration declares.

    Only two shapes are supported, both provably information-preserving:
    renaming a frontmatter field, and setting a field to a constant. Anything
    else is MANUAL by construction.
    """
    renames = spec.get("rename_fields") or {}
    constants = spec.get("set_fields") or {}
    removals = spec.get("remove_fields") or []
    if not renames and not constants and not removals:
        cli.fail(
            "this migration declares no mechanical transform. Add `rename_fields`, "
            "`set_fields`, or `remove_fields` to its frontmatter, or handle it as MANUAL."
        )

    changed = 0
    for rel_path in paths:
        full = os.path.join(profile.bundle_root, rel_path)
        if not os.path.isfile(full):
            continue
        doc = read_document(full, profile.bundle_root)
        if not doc.has_frontmatter or doc.parse_error:
            continue
        block = list(doc.frontmatter_raw)
        touched = False

        for old, new in renames.items():
            for index, line in enumerate(block):
                match = re.match(rf"^{re.escape(str(old))}(\s*:.*)$", line)
                if match:
                    block[index] = f"{new}{match.group(1)}"
                    touched = True

        for field in removals:
            spans = _spans(block)
            if str(field) in spans:
                start, end = spans[str(field)]
                block = block[:start] + block[end:]
                touched = True

        for field, value in constants.items():
            spans = _spans(block)
            rendered = f"{field}: {value}"
            if str(field) in spans:
                start, end = spans[str(field)]
                if block[start:end] != [rendered]:
                    block = block[:start] + [rendered] + block[end:]
                    touched = True
            else:
                block.append(rendered)
                touched = True

        if not touched:
            continue
        rebuilt = (
            doc.all_lines[: doc.frontmatter_start + 1] + block + doc.all_lines[doc.frontmatter_end:]
        )
        text = "\n".join(rebuilt)
        if not text.endswith("\n"):
            text += "\n"
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
        changed += 1
        print(f"  updated {rel_path}")
    return changed


def _spans(block: List[str]) -> Dict[str, Tuple[int, int]]:
    spans: Dict[str, Tuple[int, int]] = {}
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


def _rewrite_links(profile: Profile, from_dir: str, to_dir: str, apply: bool) -> int:
    """Rewrite every inbound link after a path-convention change.

    Paths are OKF concept ids, so this is the most expensive category of
    migration. The cheapest path convention is the one you never change.
    """
    old = from_dir.strip("/")
    new = to_dir.strip("/")
    patterns = [
        (re.compile(rf"(\]\()/{re.escape(old)}/"), rf"\g<1>/{new}/"),
        (re.compile(rf"(:\s*\[?)/{re.escape(old)}/"), rf"\g<1>/{new}/"),
        (re.compile(rf"(?<![\w/]){re.escape(old)}/"), f"{new}/"),
    ]
    touched = 0
    for dirpath, dirnames, filenames in os.walk(profile.bundle_root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for filename in sorted(filenames):
            if not filename.endswith(".md"):
                continue
            full = os.path.join(dirpath, filename)
            with open(full, "r", encoding="utf-8") as handle:
                before = handle.read()
            after = before
            for pattern, replacement in patterns[:2]:
                after = pattern.sub(replacement, after)
            if after == before:
                continue
            touched += 1
            rel = os.path.relpath(full, profile.bundle_root).replace(os.sep, "/")
            print(f"  {'rewrote' if apply else 'would rewrite'} {rel}")
            if apply:
                with open(full, "w", encoding="utf-8") as handle:
                    handle.write(after)
    print()
    print(f"{touched} file(s) reference /{old}/")
    if apply:
        print("Now: git mv the directory, regenerate indexes, and check V100 and V107 are clean.")
    return cli.EXIT_OK


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:  # pragma: no cover
        sys.exit(130)
