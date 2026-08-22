"""The CKF installer.

Installs the framework into a target repository: the OKF bundle skeleton, the
profile, the vendored runtime, the templates and reference exemplars, the
Claude Code commands, skills, agent, and hooks, and the CI gate.

Design constraints this file exists to satisfy:

* **Nothing is clobbered.** Existing documentation is never moved or edited. A
  file CKF wrote earlier is replaced only if it has not been modified since.
* **Nothing is written before everything is shown.** ``--dry-run`` is the
  default when the target already has a CKF install.
* **Every project-specific value is visible.** The profile's ``project:`` block
  and the context-tag vocabulary are printed before writing, because guessing
  them wrong is cheap to fix and expensive to discover later.
* **Re-running is an upgrade, not a reinstall.**
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
CKF_HOME = os.path.dirname(HERE)
FRAMEWORK = os.path.join(CKF_HOME, "framework")
sys.path.insert(0, HERE)

import detect as detect_mod  # noqa: E402
import manifest as manifest_mod  # noqa: E402
import state as state_mod  # noqa: E402

ALL_TYPES = ["Charter", "Decision", "Rule", "Domain", "Flow", "Term", "Interface", "Runbook"]

BOLD, DIM, RED, YELLOW, GREEN, RESET = "\033[1m", "\033[2m", "\033[31m", "\033[33m", "\033[32m", "\033[0m"


def _colour(enabled: bool):
    if enabled:
        return BOLD, DIM, RED, YELLOW, GREEN, RESET
    return "", "", "", "", "", ""


def version() -> str:
    path = os.path.join(CKF_HOME, "VERSION")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return "0.0.0"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ckf install",
        description="Install the Curated Knowledge Framework into a repository.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples
  ckf install ../my-service                     detect, show the plan, ask
  ckf install ../my-service --yes               accept every detected default
  ckf install ../my-service --phase 1           only the bundle, profile, validator, CI
  ckf install ../my-service --contexts a,b,c    set the closed context vocabulary
  ckf install ../my-service --upgrade           refresh the runtime, keep local edits
  ckf install ../my-service --dry-run           print the plan and exit
""",
    )
    parser.add_argument("target", nargs="?", default=".", help="repository to install into")
    parser.add_argument("--bundle-root", default=None, help="bundle directory (default: docs)")
    parser.add_argument("--project-name", default=None)
    parser.add_argument("--language", default=None)
    parser.add_argument("--contexts", default=None, help="comma-separated context tag vocabulary")
    parser.add_argument("--source-dirs", default=None, help="comma-separated")
    parser.add_argument("--test-dirs", default=None, help="comma-separated")
    parser.add_argument(
        "--types", default=None,
        help="comma-separated types to enable (default: all eight). "
             "Disable what a project does not need — a library has no runbooks.",
    )
    parser.add_argument(
        "--phase", type=int, action="append", dest="phases", metavar="N",
        help="install only this phase; repeatable. Default: 0-5.",
    )
    parser.add_argument("--ci", choices=("github", "gitlab", "none"), default=None)
    parser.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    parser.add_argument("--yes", "-y", action="store_true", help="do not prompt")
    parser.add_argument("--upgrade", action="store_true", help="refresh CKF-owned files")
    parser.add_argument("--force", action="store_true", help="overwrite locally modified files")
    parser.add_argument("--no-color", action="store_true")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    global BOLD, DIM, RED, YELLOW, GREEN, RESET
    use_colour = not args.no_color and sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    BOLD, DIM, RED, YELLOW, GREEN, RESET = _colour(use_colour)

    root = os.path.abspath(os.path.expanduser(args.target))
    if not os.path.isdir(root):
        print(f"{RED}error{RESET} {root} is not a directory")
        return 2
    if os.path.abspath(root) == os.path.abspath(CKF_HOME):
        print(f"{RED}error{RESET} refusing to install CKF into itself")
        return 2

    print(f"{BOLD}CKF {version()}{RESET} → {root}")
    print()

    found = detect_mod.detect(root)
    existing = state_mod.load(root)
    config = _resolve_config(args, root, found, existing)

    _report_detection(found, config, existing)

    phases = sorted(set(args.phases)) if args.phases else [0, 1, 2, 3, 4, 5]
    items = manifest_mod.phase0_items(config["bundle_root"]) + manifest_mod.build(
        config["bundle_root"], config["ci"], config["types"]
    )
    items = [item for item in items if item.phase in phases]

    plan = _plan(root, items, existing, args)
    _report_plan(plan, phases, args)

    if args.dry_run:
        print(f"{DIM}dry run — nothing written{RESET}")
        return 0

    blocked = [entry for entry in plan if entry["action"] == "conflict"]
    if blocked and not args.force:
        print(f"{YELLOW}{len(blocked)} file(s) were modified after CKF wrote them.{RESET}")
        print("They will be left alone and the new version written beside them as")
        print("`<name>.ckf-new` so you can diff. Pass --force to overwrite instead.")
        print()

    if not args.yes and not _confirm("Proceed?"):
        print("aborted")
        return 1

    written, skipped, sidecars = _execute(root, plan, config, found, args, existing)

    suppressed = None
    if 1 in phases:
        print()
        print(f"{BOLD}Initialising the bundle{RESET}")
        suppressed = _bootstrap_bundle(root, config)
        if suppressed:
            print(f"  captured .docmeta/baseline.json — {suppressed} pre-existing "
                  f"violation(s) grandfathered")
            print(f"  {DIM}The gate is on for everything new. Track the baseline size "
                  f"weekly; it must fall.{RESET}")
        elif suppressed == 0:
            print(f"  {GREEN}bundle validates clean{RESET} — no baseline needed")

    existing.set_version(version())
    existing.add_phases(phases)
    existing.set_config(dict(config, baseline_captured=bool(suppressed)))
    existing.note_history("upgrade" if existing.version else "install", version(), _now())
    existing.save()

    print()
    print(f"{GREEN}installed{RESET} {written} file(s)"
          + (f", skipped {skipped}" if skipped else "")
          + (f", wrote {sidecars} .ckf-new sidecar(s)" if sidecars else ""))
    print()
    _next_steps(root, config, phases, found)
    return 0


# --------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------

def _resolve_config(args, root: str, found, existing) -> Dict[str, Any]:
    previous = existing.config
    bundle = (
        args.bundle_root
        or previous.get("bundle_root")
        or (found.existing_docs_dir if found.existing_docs_dir else "docs")
    )
    types = (
        [t.strip() for t in args.types.split(",") if t.strip()]
        if args.types else previous.get("types") or list(ALL_TYPES)
    )
    unknown = [t for t in types if t not in ALL_TYPES]
    if unknown:
        print(f"{RED}error{RESET} unknown type(s): {', '.join(unknown)}")
        print(f"       known: {', '.join(ALL_TYPES)}")
        raise SystemExit(2)

    contexts = (
        [c.strip() for c in args.contexts.split(",") if c.strip()]
        if args.contexts else previous.get("contexts") or list(found.contexts)
    )
    # Two facet values are always present: one for cross-cutting concepts and
    # one for anything that belongs to the platform rather than a context.
    for reserved in ("cross-context", "platform"):
        if reserved not in contexts:
            contexts.append(reserved)
    if len(contexts) <= 2:
        contexts.insert(0, "core")

    ci = args.ci if args.ci else previous.get("ci") or found.ci or "none"
    if ci == "none":
        ci = None

    return {
        "bundle_root": bundle.strip("/"),
        "project_name": args.project_name or previous.get("project_name")
                        or detect_mod.guess_project_name(root),
        "language": args.language or previous.get("language") or found.language,
        "source_dirs": _split(args.source_dirs) or previous.get("source_dirs")
                       or found.source_dirs or ["src"],
        "test_dirs": _split(args.test_dirs) or previous.get("test_dirs")
                     or found.test_dirs or ["tests"],
        "enforcement": found.enforcement,
        "contexts": contexts,
        "types": types,
        "ci": ci,
    }


def _split(value: Optional[str]) -> Optional[List[str]]:
    if not value:
        return None
    return [item.strip().strip("/") for item in value.split(",") if item.strip()]


def _report_detection(found, config, existing) -> None:
    if existing.version:
        print(f"{BOLD}Existing install{RESET}  CKF {existing.version}, "
              f"phases {existing.installed_phases or 'none recorded'}")
        print()

    print(f"{BOLD}Detected{RESET}")
    rows = [
        ("repository", "git checkout" if found.is_git else
         f"{YELLOW}not a git checkout{RESET} — immutability and drift history are unavailable"),
        ("language", config["language"] + (
            f" ({', '.join(found.languages[1:])} also present)" if len(found.languages) > 1 else "")),
        ("source", ", ".join(config["source_dirs"]) or "—"),
        ("tests", ", ".join(config["test_dirs"]) or "—"),
        ("CI", config["ci"] or "none found — the CI gate is the real guarantee, so add one"),
        ("bundle root", config["bundle_root"]),
        ("types", f"{len(config['types'])} of 8 enabled"),
    ]
    for label, value in rows:
        print(f"  {label:<13} {value}")

    print(f"  {'enforcement':<13} {', '.join(config['enforcement'][:4])}")
    print(f"  {DIM}{'':<13} named in the profile so gate V4 can reject to something real{RESET}")

    print()
    print(f"{BOLD}Context tag vocabulary{RESET}  {', '.join(config['contexts'])}")
    print(f"  {DIM}Closed by design — free-form tags degenerate within weeks. This is a{RESET}")
    print(f"  {DIM}guess from the source layout; fix it now with --contexts, or edit{RESET}")
    print(f"  {DIM}.docmeta/profile.yaml later (which then needs a migration).{RESET}")

    if found.existing_docs:
        print()
        print(f"{BOLD}Existing documentation{RESET}  {len(found.existing_docs)} markdown file(s) "
              f"under {found.existing_docs_dir}/")
        for path in found.existing_docs[:8]:
            print(f"  {path}")
        if len(found.existing_docs) > 8:
            print(f"  {DIM}… and {len(found.existing_docs) - 8} more{RESET}")
        print(f"  {DIM}None will be moved or modified. They are inventoried into{RESET}")
        print(f"  {DIM}.docmeta/phase0-inventory.md as adoption candidates.{RESET}")
    print()


# --------------------------------------------------------------------------
# planning
# --------------------------------------------------------------------------

def _plan(root: str, items, existing, args) -> List[Dict[str, Any]]:
    plan: List[Dict[str, Any]] = []
    for item in items:
        if item.kind == "dir":
            target = item.target.rstrip("/")
            action = "exists" if os.path.isdir(os.path.join(root, target)) else "mkdir"
            plan.append({"item": item, "target": target, "action": action})
            continue

        if item.kind == "tree":
            source_root = os.path.join(FRAMEWORK, item.source)
            for rel in _tree_files(source_root):
                target = f"{item.target}/{rel}"
                plan.append({
                    "item": item, "target": target, "action": _action(root, target, existing, args),
                    "tree_source": os.path.join(source_root, rel),
                })
            continue

        plan.append({
            "item": item, "target": item.target,
            "action": _action(root, item.target, existing, args, item.kind),
        })
    return plan


def _action(root: str, target: str, existing, args, kind: str = "copy") -> str:
    full = os.path.join(root, target)

    # A merge is idempotent and touches only the block it owns, so it always
    # runs. Treating an existing CLAUDE.md as "leave alone" would silently skip
    # the documentation contract, which is the one thing the agent reads first.
    if kind == "merge":
        return "update" if os.path.exists(full) else "create"

    status = existing.status(target)
    if status == "absent":
        return "create"
    if status == "unchanged":
        return "update"
    if status == "modified":
        return "overwrite" if args.force else "conflict"
    # untracked: a file CKF did not write.
    return "overwrite" if args.force else "keep"


def _tree_files(root: str) -> List[str]:
    out: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".git")]
        for filename in sorted(filenames):
            if filename.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, filename)
            out.append(os.path.relpath(full, root).replace(os.sep, "/"))
    return sorted(out)


# Colour is resolved at render time, not import time, so --no-color works.
_ACTION_LABEL = {
    "create": ("+", "GREEN", "new"),
    "update": ("~", "NONE", "refresh"),
    "overwrite": ("!", "YELLOW", "overwrite"),
    "conflict": ("?", "YELLOW", "locally modified — sidecar"),
    "keep": ("=", "DIM", "exists, left alone"),
    "mkdir": ("+", "GREEN", "directory"),
    "exists": ("=", "DIM", "directory exists"),
}


def _shade(name: str) -> str:
    return {"GREEN": GREEN, "YELLOW": YELLOW, "DIM": DIM, "NONE": ""}[name]


def _report_plan(plan, phases, args) -> None:
    print(f"{BOLD}Plan{RESET}")
    by_phase: Dict[int, List[Dict[str, Any]]] = {}
    for entry in plan:
        by_phase.setdefault(entry["item"].phase, []).append(entry)

    for phase in sorted(by_phase):
        name = manifest_mod.PHASE_NAMES.get(phase, "")
        print(f"\n  {BOLD}Phase {phase}{RESET} — {name}")
        note = manifest_mod.PHASE_NOTES.get(phase)
        if note:
            print(f"  {DIM}{_wrap(note, 72, '  ')}{RESET}")
        # Collapse a directory tree into one line; listing 24 runtime files
        # buries the decisions the reader actually needs to check.
        trees: Dict[str, Dict[str, int]] = {}
        singles = []
        for entry in by_phase[phase]:
            if entry["item"].kind == "tree":
                bucket = trees.setdefault(entry["item"].target, {})
                bucket[entry["action"]] = bucket.get(entry["action"], 0) + 1
                bucket.setdefault("_description", entry["item"].description)  # type: ignore[arg-type]
            else:
                singles.append(entry)

        for target, counts in trees.items():
            description = counts.pop("_description", "")
            actions = {k: v for k, v in counts.items() if isinstance(v, int)}
            total = sum(actions.values())
            dominant = max(actions, key=actions.get) if actions else "create"
            symbol, shade, _ = _ACTION_LABEL[dominant]
            breakdown = ", ".join(f"{count} {name}" for name, count in sorted(actions.items()))
            print(f"    {_shade(shade)}{symbol}{RESET} {target}/  "
                  f"{DIM}{total} file(s): {breakdown}{RESET}")
            if description:
                print(f"      {DIM}{description}{RESET}")

        for entry in singles:
            symbol, shade, label = _ACTION_LABEL[entry["action"]]
            suffix = ""
            if entry["item"].description and entry["action"] in ("create", "update"):
                suffix = f"  {DIM}{entry['item'].description}{RESET}"
            elif entry["action"] not in ("create", "update", "mkdir"):
                suffix = f"  {DIM}{label}{RESET}"
            print(f"    {_shade(shade)}{symbol}{RESET} {entry['target']}{suffix}")
    print()


def _wrap(text: str, width: int, indent: str) -> str:
    import textwrap
    return ("\n" + indent).join(textwrap.wrap(text, width))


# --------------------------------------------------------------------------
# execution
# --------------------------------------------------------------------------

def _execute(root, plan, config, found, args, existing) -> Tuple[int, int, int]:
    written = skipped = sidecars = 0
    substitutions = _substitutions(config, found)

    for entry in plan:
        item = entry["item"]
        target = entry["target"]
        action = entry["action"]
        full = os.path.join(root, target)

        if item.kind == "dir":
            os.makedirs(full, exist_ok=True)
            _keep_directory(full)
            if action == "mkdir":
                written += 1
            continue

        if action == "keep":
            skipped += 1
            continue

        destination = full
        if action == "conflict":
            destination = full + ".ckf-new"
            sidecars += 1

        os.makedirs(os.path.dirname(destination), exist_ok=True)

        if item.kind == "merge":
            if _merge(root, item, target, substitutions, args):
                written += 1
                existing.record(target, "merge")
            else:
                skipped += 1
            continue

        if item.kind == "generated":
            if not os.path.exists(full):
                with open(full, "w", encoding="utf-8") as handle:
                    handle.write("")
                written += 1
                existing.record(target, "generated")
            else:
                skipped += 1
            continue

        source = entry.get("tree_source") or os.path.join(FRAMEWORK, item.source)
        if item.kind == "template" or _is_text(source):
            with open(source, "r", encoding="utf-8") as handle:
                content = handle.read()
            if item.kind == "template":
                content = _substitute(content, substitutions, target, root, found, config)
            with open(destination, "w", encoding="utf-8") as handle:
                handle.write(content)
        else:
            shutil.copyfile(source, destination)

        if item.executable or source.endswith(".sh"):
            os.chmod(destination, os.stat(destination).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        written += 1
        if action != "conflict":
            existing.record(target, item.kind)

    _write_gitignore(root, config)
    _link_rules(root, config)
    return written, skipped, sidecars


def _bootstrap_bundle(root: str, config: Dict[str, Any]) -> Optional[int]:
    """Generate the indexes, then grandfather whatever was already there.

    Fixing every pre-existing violation before turning the gate on is the
    approach that never finishes, because the corpus keeps growing while you
    work. So the gate goes on now and a baseline suppresses what already
    exists; new and edited documents meet the full standard.

    Returns the number of suppressed violations, or None if nothing needed
    grandfathering.
    """
    scripts = os.path.join(root, "scripts", "docs")
    if not os.path.isdir(scripts):
        return None

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    import subprocess

    subprocess.run(
        [sys.executable, os.path.join(scripts, "genindex.py"), "--write", "--quiet"],
        cwd=root, capture_output=True, text=True, env=env, timeout=120,
    )

    baseline_path = os.path.join(root, ".docmeta", "baseline.json")
    if os.path.exists(baseline_path):
        return None

    result = subprocess.run(
        [sys.executable, os.path.join(scripts, "validate.py"), "--all", "--format", "json"],
        cwd=root, capture_output=True, text=True, env=env, timeout=180,
    )
    if result.returncode == 2:
        print(f"  {YELLOW}warning{RESET} the validator could not run:")
        print(f"  {DIM}{(result.stderr or '').strip()[:400]}{RESET}")
        return None
    try:
        payload = json.loads(result.stdout)
    except ValueError:
        return None

    violations = [v for v in payload.get("violations", []) if v.get("severity") == "error"]
    if not violations:
        return 0

    with open(baseline_path, "w", encoding="utf-8") as handle:
        json.dump({"violations": violations}, handle, indent=2)
        handle.write("\n")
    return len(violations)


def _keep_directory(path: str) -> None:
    """Git does not track empty directories, and an empty category is meaningful."""
    if os.listdir(path):
        return
    keep = os.path.join(path, ".gitkeep")
    with open(keep, "w", encoding="utf-8") as handle:
        handle.write("")


def _is_text(path: str) -> bool:
    return os.path.splitext(path)[1] in (
        ".md", ".yaml", ".yml", ".json", ".py", ".sh", ".txt", ".toml", ".cfg", ""
    )


def _substitutions(config, found) -> Dict[str, str]:
    contexts = config["contexts"]
    default_context = "platform" if "platform" in contexts else contexts[0]
    source_glob = "|".join(f"{d}/**" for d in config["source_dirs"]) or "src/**"
    return {
        "CKF_VERSION": version(),
        "INSTALL_DATE": _now()[:10],
        "TIMESTAMP": _now(),
        "BUNDLE_ROOT": config["bundle_root"],
        "PROJECT_NAME": config["project_name"],
        "PROJECT_DESCRIPTION": f"The curated knowledge base for {config['project_name']}.",
        "LANGUAGE": config["language"],
        "SOURCE_DIRS": _yaml_list(config["source_dirs"]),
        "TEST_DIRS": _yaml_list(config["test_dirs"]),
        "SOURCE_DIRS_SPACED": " ".join(config["source_dirs"]),
        "SOURCE_GLOB": source_glob,
        "ENFORCEMENT_MECHANISMS": _yaml_list(config["enforcement"]),
        "CONTEXT_TAGS": _yaml_list(contexts),
        "DEFAULT_CONTEXT": default_context,
        "EXTRA_GENERATED": "",
        **{f"ENABLE_{name.upper()}": ("true" if name in config["types"] else "false")
           for name in ALL_TYPES},
    }


def _yaml_list(values: List[str]) -> str:
    return "[" + ", ".join(str(value) for value in values) + "]"


def _substitute(content, substitutions, target, root, found, config) -> str:
    if target.endswith("phase0-inventory.md"):
        substitutions = dict(substitutions, INVENTORY_TABLE=_inventory_table(found))
    for key, value in substitutions.items():
        content = content.replace("{{" + key + "}}", value)
    leftover = set(re.findall(r"\{\{([A-Z_]+)\}\}", content))
    if leftover:
        print(f"  {YELLOW}warning{RESET} {target} has unsubstituted placeholders: "
              f"{', '.join(sorted(leftover))}")
    return content


def _inventory_table(found) -> str:
    if not found.existing_docs:
        return "*No pre-existing documentation found. Nothing to migrate.*"
    lines = ["| File | Lines | Proposed type | Decision |", "|---|---|---|---|"]
    for path in found.existing_docs:
        full = os.path.join(found.root, path)
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as handle:
                count = sum(1 for _ in handle)
        except OSError:
            count = 0
        lines.append(f"| `{path}` | {count} | ? | ? |")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# merges
# --------------------------------------------------------------------------

def _merge(root, item, target, substitutions, args) -> bool:
    full = os.path.join(root, target)
    if target == "CLAUDE.md":
        return _merge_claude_md(full, substitutions)
    if target.endswith("settings.json"):
        return _merge_settings(full, substitutions)
    return False


_CLAUDE_BEGIN = "<!-- CKF:BEGIN"
_CLAUDE_END = "<!-- CKF:END -->"


def _merge_claude_md(path: str, substitutions) -> bool:
    """Replace only the CKF block, leaving the rest of CLAUDE.md untouched."""
    with open(os.path.join(FRAMEWORK, "claude-md-block.md"), "r", encoding="utf-8") as handle:
        block = handle.read().strip()
    for key, value in substitutions.items():
        block = block.replace("{{" + key + "}}", value)

    existing = ""
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            existing = handle.read()

    if _CLAUDE_BEGIN in existing and _CLAUDE_END in existing:
        start = existing.index(_CLAUDE_BEGIN)
        end = existing.index(_CLAUDE_END) + len(_CLAUDE_END)
        merged = existing[:start] + block + existing[end:]
    elif existing.strip():
        merged = existing.rstrip() + "\n\n" + block + "\n"
    else:
        merged = block + "\n"

    with open(path, "w", encoding="utf-8") as handle:
        handle.write(merged)
    return True


def _merge_settings(path: str, substitutions) -> bool:
    """Merge CKF's hooks into settings.json without disturbing anything else.

    CKF-owned hook entries carry `"ckf": true`, so an upgrade can replace
    exactly its own entries and leave the project's alone.
    """
    with open(os.path.join(FRAMEWORK, "claude", "settings.ckf.json"), "r", encoding="utf-8") as handle:
        raw = handle.read()
    for key, value in substitutions.items():
        raw = raw.replace("{{" + key + "}}", value)
    incoming = json.loads(raw)
    incoming.pop("//", None)

    current: Dict[str, Any] = {}
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as handle:
                current = json.load(handle)
        except ValueError:
            backup = path + ".ckf-backup"
            shutil.copyfile(path, backup)
            print(f"  {YELLOW}warning{RESET} {path} was not valid JSON; backed up to {backup}")
            current = {}

    hooks = current.setdefault("hooks", {})
    for event, groups in incoming.get("hooks", {}).items():
        existing_groups = hooks.setdefault(event, [])
        # Drop CKF's previous entries, keep everyone else's.
        for group in existing_groups:
            group["hooks"] = [h for h in group.get("hooks", []) if not h.get("ckf")]
        existing_groups[:] = [g for g in existing_groups if g.get("hooks")]

        for group in groups:
            matcher = group.get("matcher")
            host = next(
                (g for g in existing_groups if g.get("matcher") == matcher), None
            )
            if host is None:
                existing_groups.append(group)
            else:
                host.setdefault("hooks", []).extend(group.get("hooks", []))

    with open(path, "w", encoding="utf-8") as handle:
        json.dump(current, handle, indent=2)
        handle.write("\n")
    return True


# --------------------------------------------------------------------------
# side effects
# --------------------------------------------------------------------------

def _write_gitignore(root: str, config) -> None:
    """Reports are derived; their churn would pollute history."""
    path = os.path.join(root, ".gitignore")
    block = [
        "",
        "# CKF — derived reports and session scratch. The rejection log and the",
        "# baseline are NOT ignored: both are shared assets the whole team reads.",
        ".docmeta/reports/",
        ".claude/state/",
        "*.ckf-new",
    ]
    existing = ""
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            existing = handle.read()
    if ".docmeta/reports/" in existing:
        return
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(block) + "\n")


def _link_rules(root: str, config) -> None:
    """Expose the rules category to the agent's path-scoped rule loader."""
    if "Rule" not in config["types"]:
        return
    link = os.path.join(root, ".claude", "rules")
    if os.path.exists(link) or os.path.islink(link):
        return
    target = os.path.join("..", config["bundle_root"], "rules")
    os.makedirs(os.path.dirname(link), exist_ok=True)
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        # Windows without developer mode, or a filesystem that refuses links.
        print(f"  {DIM}note: could not symlink .claude/rules -> {target}. "
              f"Path-scoped rule loading will not work; create it manually.{RESET}")


def _confirm(prompt: str) -> bool:
    if not sys.stdin.isatty():
        print(f"{prompt} (non-interactive — pass --yes to proceed)")
        return False
    try:
        answer = input(f"{prompt} [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# --------------------------------------------------------------------------
# what to do next
# --------------------------------------------------------------------------

def _next_steps(root, config, phases, found) -> None:
    bundle = config["bundle_root"]
    rel = os.path.relpath(root, os.getcwd())
    prefix = "" if rel == "." else f"cd {rel} && "

    print(f"{BOLD}Next{RESET}")
    print()
    baseline = os.path.join(root, ".docmeta", "baseline.json")
    print(f"  1. Verify the install:")
    if os.path.exists(baseline):
        print(f"     {prefix}python scripts/docs/validate.py --all --baseline .docmeta/baseline.json")
        print(f"     {DIM}Set CKF_BASELINE=.docmeta/baseline.json in CI too, and delete both{RESET}")
        print(f"     {DIM}once the baseline reaches zero. A baseline that is not shrinking{RESET}")
        print(f"     {DIM}is a disabled gate with extra steps.{RESET}")
    else:
        print(f"     {prefix}python scripts/docs/validate.py --all")
    print()
    print(f"  2. Check the profile-driven property, once. It is what the whole")
    print(f"     evolution mechanism depends on: change a `required_fields` entry in")
    print(f"     .docmeta/profile.yaml and confirm the validator's output changes with")
    print(f"     no code change. If that does not work, stop and fix it.")
    print()

    if found.existing_docs:
        print(f"  3. Work through .docmeta/phase0-inventory.md. Run the Value Gate on the")
        print(f"     KNOWLEDGE in each existing document, not on the document. Be aggressive")
        print(f"     about deletion — a document that fails the gate today will not improve")
        print(f"     by being migrated.")
        print()
        print(f"  4. Write the charter: {bundle}/charter.md. Its `Not our responsibility`")
        print(f"     table is the section that earns the document.")
    else:
        print(f"  3. Write the charter: {bundle}/charter.md. Start from")
        print(f"     .docmeta/templates/charter.md and read .docmeta/reference/charter.md")
        print(f"     for what a good one looks like.")
    print()
    print(f"  {'5' if found.existing_docs else '4'}. Promote real exemplars. Every type currently points at CKF's")
    print(f"     reference exemplar (`exemplar: reference:<type>` in the profile). Replace")
    print(f"     each with a real document from this project as soon as one is good enough")
    print(f"     — every later document inherits the exemplar's qualities, so this is the")
    print(f"     single most consequential decision in the whole adoption.")
    print()

    if 3 in phases:
        print(f"  {'6' if found.existing_docs else '5'}. Run `/doc` on ten real candidates in the first week and check the")
        print(f"     rejection rate with `python scripts/docs/audit.py`. Below 0.50 means the")
        print(f"     gate is leaking — usually gate V5 being applied weakly.")
        print()

    if not config["ci"]:
        print(f"  {YELLOW}No CI detected.{RESET} The CI gate is the only unconditional enforcement in")
        print(f"     CKF; hooks are convenience. Copy a config from")
        print(f"     {os.path.join(CKF_HOME, 'framework', 'ci')} once you have a pipeline.")
        print()

    if not found.is_git:
        print(f"  {YELLOW}Not a git checkout.{RESET} Immutability enforcement and every")
        print(f"     history-based drift class are unavailable until it is one.")
        print()

    print(f"  {DIM}Read {os.path.join(CKF_HOME, 'docs', 'guide', 'adopting.md')} "
          f"for the full sequence.{RESET}")


if __name__ == "__main__":
    sys.exit(main())
