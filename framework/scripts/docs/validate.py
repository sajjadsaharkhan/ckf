#!/usr/bin/env python3
"""CKF validator — profile-driven conformance checking for an OKF bundle.

Nothing in the rule engine hard-codes a type, field, heading, band, or
threshold: every parameter is read from ``.docmeta/profile.yaml``. Change
the profile and the set of non-compliant documents is *computed*, which is
what makes framework migration tractable.

    python scripts/docs/validate.py --all --severity error
    python scripts/docs/validate.py --file docs/rules/persistence.md --homogeneity
    python scripts/docs/validate.py --all --fix
    python scripts/docs/validate.py --all --baseline .docmeta/baseline.json

Exit codes
    0  clean at the requested severity
    1  violations found
    2  the validator itself failed — a broken profile, an unreadable bundle

CI must distinguish 1 from 2. A broken validator that silently passes is
worse than no validator at all.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ckf import cli  # noqa: E402
from ckf.corpus import discover  # noqa: E402
from ckf.document import normalise_heading  # noqa: E402
from ckf.fixes import fix_paths  # noqa: E402
from ckf.gitutil import Git  # noqa: E402
from ckf.report import ERROR, INFO, SEVERITY_ORDER, WARN, load_baseline  # noqa: E402
from ckf.rules import Context, run  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="validate.py",
        description="Validate a CKF knowledge bundle against its profile.",
    )
    cli.add_common_arguments(parser)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true", help="validate the whole bundle")
    scope.add_argument("--file", nargs="+", metavar="PATH", help="validate specific files")
    parser.add_argument(
        "--severity",
        choices=("error", "warn", "info"),
        default="info",
        help="minimum severity to report and to base the exit code on (default: info)",
    )
    parser.add_argument(
        "--homogeneity",
        action="store_true",
        help="include corpus-wide similarity checks and print the exemplar comparison",
    )
    parser.add_argument("--fix", action="store_true", help="apply safe auto-fixes, then re-validate")
    parser.add_argument("--baseline", metavar="FILE", help="suppress violations present in a baseline")
    parser.add_argument("--out", metavar="FILE", help="also write the report to a file")
    parser.add_argument(
        "--list-rules", action="store_true", help="print the rule catalogue and exit"
    )
    parser.add_argument(
        "--stale-generated",
        nargs="*",
        default=None,
        help=argparse.SUPPRESS,  # used by genindex.py --check to feed V402
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_rules:
        return _print_rules()

    profile = cli.resolve_profile(args)
    cli.check_profile_integrity(profile)

    if not os.path.isdir(profile.bundle_root):
        cli.fail(
            f"bundle root {profile.bundle_root} does not exist. "
            "Run the CKF bootstrap, or fix `bundle_root` in profile.yaml."
        )

    targets = cli.expand_paths(profile, args.file) if args.file else None
    if not targets and not args.all and not args.file:
        args.all = True

    if args.fix:
        fix_targets = targets or _all_markdown(profile)
        results = fix_paths(fix_targets, profile)
        for result in results:
            print(f"fixed {result.path}: {', '.join(result.applied)}")
        if not results:
            print("no auto-fixable violations")

    corpus = discover(profile, targets)
    selected = getattr(corpus, "selected", corpus.documents)

    groups = ["core", "graph"]
    if args.homogeneity or args.all:
        groups.append("similarity")
    if args.stale_generated is not None:
        groups.append("regen")

    context = Context(
        profile,
        corpus,
        Git(profile.repo_root),
        {"homogeneity": args.homogeneity, "stale_generated": args.stale_generated or []},
    )
    report = run(context, selected, groups)

    if targets:
        # Corpus-scoped rules see the whole bundle for context but must report
        # only on what was asked about. A PostToolUse hook validating one file
        # that prints findings for four others trains people to ignore it.
        wanted = {doc.rel_path for doc in selected}
        report.violations = [v for v in report.violations if v.path in wanted]

    if args.baseline:
        keys = load_baseline(args.baseline)
        if keys:
            kept = [v for v in report.violations if v.key not in keys]
            report.suppressed = len(report.violations) - len(kept)
            report.violations = kept
            if report.suppressed:
                report.note(
                    f"{report.suppressed} violation(s) suppressed by {args.baseline}. "
                    "A baseline that is not shrinking is a disabled gate with extra steps."
                )

    output = report.render(args.format, args.severity)
    print(output)
    cli.write_report(args.out, report.to_json(INFO))

    if args.homogeneity and args.format == "text":
        for doc in selected:
            block = homogeneity_report(doc, context, report)
            if block:
                print()
                print(block)

    floor = SEVERITY_ORDER[args.severity]
    breaching = [v for v in report.violations if SEVERITY_ORDER.get(v.severity, 0) >= floor]
    return cli.EXIT_VIOLATIONS if breaching else cli.EXIT_OK


def _all_markdown(profile) -> list:
    out = []
    for dirpath, dirnames, filenames in os.walk(profile.bundle_root):
        dirnames[:] = [name for name in dirnames if not name.startswith(".")]
        for filename in sorted(filenames):
            if filename.endswith(".md"):
                out.append(os.path.join(dirpath, filename))
    return out


# --------------------------------------------------------------------------
# the homogeneity report
# --------------------------------------------------------------------------

_DIMENSIONS = (
    ("H1 headings", ("V300",)),
    ("H2 length", ("V200", "V201")),
    ("H3 mood", ("V301",)),
    ("H4 examples", ("V310", "V311", "V312", "V313", "V314", "V315", "V316")),
    ("H5 abstraction", ()),
    ("H6 terminology", ("V304",)),
    ("H7 reasoning", ()),
)

_DEFERRED = {
    "H5 abstraction": "deferred to doc-reviewer",
    "H7 reasoning": "deferred to doc-reviewer",
}


def homogeneity_report(doc, context, report) -> str:
    """Render the exemplar comparison shown by /doc before asking for approval."""
    if doc.is_reserved or not doc.type:
        return ""
    profile = context.profile
    config = profile.type_config(doc.type)
    if config is None:
        return ""

    exemplar = config.exemplar or "(none declared)"
    if str(exemplar).startswith("reference:"):
        exemplar_label = f"{exemplar[len('reference:'):]} (reference exemplar — not yet a live document)"
    else:
        exemplar_label = f"docs/{exemplar}.md"

    mine = [v for v in report.violations if v.path == doc.rel_path]
    lines = [f"{doc.rel_path}  vs exemplar {exemplar_label}", ""]

    errors = warns = 0
    for label, rule_ids in _DIMENSIONS:
        if label in _DEFERRED and not rule_ids:
            lines.append(f"{label:<17} —      {_DEFERRED[label]}")
            continue
        hits = [v for v in mine if v.rule in rule_ids]
        if not hits:
            lines.append(f"{label:<17} ok     {_ok_detail(label, doc, context)}")
            continue
        worst = max(hits, key=lambda v: SEVERITY_ORDER.get(v.severity, 0))
        status = "FAIL" if worst.severity == ERROR else worst.severity.upper()
        errors += sum(1 for v in hits if v.severity == ERROR)
        warns += sum(1 for v in hits if v.severity == WARN)
        detail = worst.message
        if len(hits) > 1:
            detail += f" (+{len(hits) - 1} more)"
        lines.append(f"{label:<17} {status:<6} {detail}")

    lines.append("")
    if errors:
        lines.append(
            f"{errors} ERROR, {warns} WARN — blocks commit; every ERROR is mechanically fixable."
        )
    elif warns:
        lines.append(f"0 ERROR, {warns} WARN — advisory only.")
    else:
        lines.append("clean on every mechanical dimension.")
    return "\n".join(lines)


def _ok_detail(label: str, doc, context) -> str:
    config = context.profile.type_config(doc.type)
    if label == "H2 length" and config is not None:
        length = doc.length(config.length_counts)
        median = context.corpus.category_median_length(doc.type)
        band = config.length or {}
        if median:
            return (
                f"{length} lines (category median {median:.0f}, "
                f"band {band.get('min', '?')}–{band.get('max', '?')})"
            )
        return f"{length} lines (band {band.get('min', '?')}–{band.get('max', '?')})"
    if label == "H1 headings" and config is not None:
        return f"{len(config.required_headings)} required heading(s) present, in order"
    return ""


def _print_rules() -> int:
    from ckf.rules import registered

    print(f"{'ID':<6} {'SEV':<6} {'SCOPE':<9} {'GROUP':<11} DESCRIPTION")
    for spec in registered():
        description = (spec.description or "").strip().split("\n")[0]
        print(f"{spec.id:<6} {spec.severity:<6} {spec.scope:<9} {spec.group:<11} {description}")
    return cli.EXIT_OK


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:  # pragma: no cover
        sys.exit(130)
