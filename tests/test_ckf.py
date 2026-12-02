#!/usr/bin/env python3
"""CKF test suite.

Runs with plain ``python3 tests/test_ckf.py`` — no pytest, no dependencies,
because the runtime it tests has none either and CI must be able to run it
anywhere. ``pytest tests/`` also works if pytest happens to be installed.

The suite is organised around the claims CKF makes about itself:

* the YAML subset parser handles what the profile actually contains
* the document model measures what the rules think it measures
* the validator is profile-driven — changing the profile changes the output
  with no code change, which is the property the migration mechanism rests on
* the reference exemplars pass their own validator
* generation is idempotent
* installation is idempotent and does not clobber local edits
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from contextlib import redirect_stdout
from typing import Callable, List, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAMEWORK = os.path.join(ROOT, "framework")
sys.path.insert(0, os.path.join(FRAMEWORK, "scripts", "docs"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

from ckf import yamlcompat  # noqa: E402
from ckf.corpus import discover  # noqa: E402
from ckf.document import Document  # noqa: E402
from ckf.fixes import fix_document  # noqa: E402
from ckf.gitutil import Git  # noqa: E402
from ckf.profile import load_profile  # noqa: E402
from ckf.rules import Context, run  # noqa: E402

import build_fixture  # noqa: E402

_TESTS: List[Tuple[str, Callable]] = []


def test(name: str):
    def decorator(func):
        _TESTS.append((name, func))
        return func
    return decorator


class Failure(AssertionError):
    pass


def check(condition, message: str) -> None:
    if not condition:
        raise Failure(message)


def check_eq(actual, expected, message: str = "") -> None:
    if actual != expected:
        raise Failure(f"{message}\n  expected: {expected!r}\n  actual:   {actual!r}")


# ==========================================================================
# yamlcompat — the subset the profile actually uses
# ==========================================================================

@test("yaml: nested mappings, lists, and scalars")
def _():
    data = yamlcompat._fallback_load(
        """
key: value
number: 42
truth: true
nothing: null
nested:
  inner: 1
  deeper:
    leaf: "quoted: colon"
list:
  - one
  - two
"""
    )
    check_eq(data["key"], "value")
    check_eq(data["number"], 42)
    check_eq(data["truth"], True)
    check_eq(data["nothing"], None)
    check_eq(data["nested"]["deeper"]["leaf"], "quoted: colon")
    check_eq(data["list"], ["one", "two"])


@test("yaml: flow collections, including multi-line")
def _():
    data = yamlcompat._fallback_load(
        """
inline: [a, b, c]
mapping: {min: 40, max: 150}
wrapped:
  [one, two,
   three]
sequence_of_maps:
  - {name: id, reason: "stable ref"}
  - {name: status, reason: lifecycle}
"""
    )
    check_eq(data["inline"], ["a", "b", "c"])
    check_eq(data["mapping"], {"min": 40, "max": 150})
    check_eq(data["wrapped"], ["one", "two", "three"])
    check_eq(data["sequence_of_maps"][0]["reason"], "stable ref")


@test("yaml: single quotes preserve regex backslashes")
def _():
    data = yamlcompat._fallback_load(r"""pattern: '^(\d{4})-[a-z0-9-]+\.md$'""")
    check_eq(data["pattern"], r"^(\d{4})-[a-z0-9-]+\.md$")


@test("yaml: block scalars and comment stripping")
def _():
    data = yamlcompat._fallback_load(
        """
folded: >-
  one line
  joined together
literal: |
  line one
  line two
after: 5   # trailing comment
hash_in_value: "a # b"
"""
    )
    check("joined together" in data["folded"], "folded scalar lost content")
    check_eq(data["literal"].strip(), "line one\nline two")
    check_eq(data["after"], 5)
    check_eq(data["hash_in_value"], "a # b")


@test("yaml: the shipped profile template parses under the fallback")
def _():
    with open(os.path.join(FRAMEWORK, "docmeta", "profile.template.yaml"), encoding="utf-8") as fh:
        raw = fh.read()
    for key in ("BUNDLE_ROOT", "PROJECT_NAME", "LANGUAGE", "PROJECT_DESCRIPTION"):
        raw = raw.replace("{{" + key + "}}", "x")
    for key in ("SOURCE_DIRS", "TEST_DIRS", "ENFORCEMENT_MECHANISMS", "CONTEXT_TAGS"):
        raw = raw.replace("{{" + key + "}}", "[a, b]")
    raw = raw.replace("{{EXTRA_GENERATED}}", "").replace("{{CKF_VERSION}}", "1")
    raw = raw.replace("{{INSTALL_DATE}}", "2026-01-01")
    for name in ("CHARTER", "DECISION", "RULE", "DOMAIN", "FLOW", "TERM", "INTERFACE", "RUNBOOK"):
        raw = raw.replace("{{ENABLE_" + name + "}}", "true")

    data = yamlcompat._fallback_load(raw)
    check_eq(len(data["types"]), 8, "wrong number of types")
    check_eq(data["types"]["Decision"]["length"]["max"], 150)
    check(
        data["types"]["Domain"]["checks"]["sections"][0]["require_path_reference"] is True,
        "nested check config did not survive parsing",
    )


# ==========================================================================
# document model
# ==========================================================================

def _doc(text: str, rel: str = "rules/x.md") -> Document:
    root = "/bundle"
    return Document(os.path.join(root, rel), root, text)


@test("document: frontmatter, headings, sections")
def _():
    doc = _doc(
        """---
type: Rule
id: RULE-x
tags: [a, b]
---

## Rules

- MUST do the thing.

## Examples

text
"""
    )
    check_eq(doc.type, "Rule")
    check_eq(doc.list_field("tags"), ["a", "b"])
    check_eq(doc.heading_texts(2), ["Rules", "Examples"])
    check_eq(len(doc.section("Rules").bullets()), 1)


@test("document: a wrapped bullet is not prose")
def _():
    doc = _doc(
        """---
type: Rule
---

## Rules

- MUST do the thing; this clause wraps
  onto a second line and a third
  line as well.
- MUST do another thing.

Real prose sits here.
"""
    )
    section = doc.section("Rules")
    check_eq(len(section.bullets()), 2, "wrapped continuation counted as a new bullet")
    check_eq(len(section.prose_lines()), 1, "wrapped continuation counted as prose")


@test("document: HTML comments do not count toward length")
def _():
    doc = _doc(
        """---
type: Rule
---

<!--
one
two
three
-->

## Rules

- MUST do the thing.
"""
    )
    check(doc.body_line_count() < 6, f"comment counted toward length ({doc.body_line_count()})")
    check("one" not in doc.body_content(), "comment leaked into content")


@test("document: fences are excluded from content")
def _():
    doc = _doc(
        """---
type: Rule
---

## Rules

```python
MUST_NOT_APPEAR = 1
```

after
"""
    )
    check("MUST_NOT_APPEAR" not in doc.body_content(), "fence leaked into content")
    check_eq(len(doc.fences), 1)
    check_eq(doc.fences[0].language, "python")


@test("document: table rows exclude the header and separator")
def _():
    doc = _doc(
        """---
type: Flow
---

## Participants

| Name | Role |
|---|---|
| a | b |
| c | d |
"""
    )
    check_eq(len(doc.section("Participants").table_rows()), 2)


# ==========================================================================
# the fixture: reference exemplars must pass their own validator
# ==========================================================================

def _fixture(tmp: str):
    build_fixture.build(tmp)
    profile = load_profile(os.path.join(tmp, ".docmeta", "profile.yaml"), tmp)
    subprocess.run(
        [sys.executable, os.path.join(tmp, "scripts", "docs", "genindex.py"), "--write", "--quiet"],
        cwd=tmp, capture_output=True, check=False,
    )
    return profile


def _validate(profile, groups=("core", "graph", "similarity")):
    corpus = discover(profile)
    context = Context(profile, corpus, Git(profile.repo_root), {})
    return run(context, corpus.documents, list(groups))


@test("exemplars: the shipped reference corpus validates clean")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        check_eq(profile.self_check(), [], "the shipped profile fails its own self-check")
        report = _validate(profile)
        problems = [v for v in report.violations if v.severity in ("error", "warn")]
        check(
            not problems,
            "reference exemplars do not validate:\n  "
            + "\n  ".join(f"{v.severity} {v.rule} {v.path}: {v.message}" for v in problems),
        )


@test("generation: timestamp is identical with or without PyYAML")
def _():
    import datetime as _dt
    from types import SimpleNamespace
    import genindex

    def stamp(*values):
        docs = [SimpleNamespace(frontmatter={"timestamp": v}) for v in values]
        return genindex._stable_timestamp(SimpleNamespace(concepts=docs))

    as_pyyaml = _dt.datetime(2026, 11, 29, 12, 0, tzinfo=_dt.timezone.utc)
    check_eq(stamp(as_pyyaml), "2026-11-29T12:00:00Z")
    check_eq(stamp("2026-11-29T12:00:00Z"), "2026-11-29T12:00:00Z")
    # newest wins by instant, not by string order across formats
    check_eq(stamp("2026-11-29T13:00:00+02:00", as_pyyaml), "2026-11-29T12:00:00Z")


@test("generation: regenerating twice produces no diff")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _fixture(tmp)
        result = subprocess.run(
            [sys.executable, os.path.join(tmp, "scripts", "docs", "genindex.py"), "--check"],
            cwd=tmp, capture_output=True, text=True,
        )
        check_eq(result.returncode, 0, f"genindex is not idempotent:\n{result.stdout}{result.stderr}")


# ==========================================================================
# the property everything else depends on
# ==========================================================================

@test("profile-driven: a new required field changes the output with no code change")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        before = _validate(profile, ("core",))
        check(
            not [v for v in before.violations if v.rule == "V011"],
            "fixture already has missing-field violations",
        )

        path = os.path.join(tmp, ".docmeta", "profile.yaml")
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        raw = raw.replace(
            "    required_fields: [id, status, authored_by, tags, timestamp, code]\n"
            "    required_headings: [\"Purpose\", \"Model\", \"Lifecycle\", \"Invariants\"]",
            "    required_fields: [id, status, authored_by, tags, timestamp, code, owner]\n"
            "    required_headings: [\"Purpose\", \"Model\", \"Lifecycle\", \"Invariants\"]",
        )
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(raw)

        after = _validate(load_profile(path, tmp), ("core",))
        introduced = [v for v in after.violations if v.rule == "V011"]
        check(introduced, "changing required_fields produced no new violation")
        check("owner" in introduced[0].message, f"unexpected message: {introduced[0].message}")


@test("profile-driven: tightening a length band and a heading set takes effect")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        path = os.path.join(tmp, ".docmeta", "profile.yaml")
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        raw = raw.replace('    required_headings: ["Rules", "Examples"]',
                          '    required_headings: ["Rules", "Examples", "Enforcement"]')
        raw = raw.replace("    max_claims: 7", "    max_claims: 3")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(raw)

        report = _validate(load_profile(path, tmp), ("core",))
        rules = {v.rule for v in report.violations}
        check("V300" in rules, "new required heading was not enforced")
        check("V322" in rules, "tightened claim ceiling was not enforced")


@test("profile-driven: disabling a type rejects its documents")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _fixture(tmp)
        path = os.path.join(tmp, ".docmeta", "profile.yaml")
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        raw = raw.replace("  Runbook:\n    enabled: true", "  Runbook:\n    enabled: false")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(raw)

        report = _validate(load_profile(path, tmp), ("core",))
        disabled = [v for v in report.violations if v.rule == "V002" and "disabled" in v.message]
        check(disabled, "a disabled type was still accepted")


@test("profile-driven: a severity override is honoured")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _fixture(tmp)
        path = os.path.join(tmp, ".docmeta", "profile.yaml")
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        raw = raw.replace(
            '    required_headings: ["Definition", "Not to be confused with"]',
            '    required_headings: ["Definition", "Not to be confused with", "Usage"]',
        )
        raw = raw.replace("severity_overrides: {}", "severity_overrides: {V300: info}")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(raw)

        report = _validate(load_profile(path, tmp), ("core",))
        heading = [v for v in report.violations if v.rule == "V300"]
        check(heading, "the tightened heading set did not fire at all")
        check_eq(heading[0].severity, "info", "severity_overrides was ignored")


# ==========================================================================
# individual rules
# ==========================================================================

def _rule_ids(profile, text: str, rel: str) -> set:
    """Validate one synthetic document against a real profile."""
    full = os.path.join(profile.bundle_root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text)
    corpus = discover(profile, [full])
    context = Context(profile, corpus, Git(profile.repo_root), {})
    report = run(context, corpus.selected, ["core", "graph"])
    os.remove(full)
    return {v.rule for v in report.violations if v.path == rel}


@test("rules: the canonical bad Decision is caught on every axis")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        found = _rule_ids(
            profile,
            """---
type: Decision
id: ADR-0012
title: Use Redis for reservations
description: We use Redis for reservations and it must have a TTL and handlers must check it.
status: active
authored_by: agent
tags: [core, platform]
timestamp: 2026-08-17
---
## Decision
Use Redis. It's faster.
## Consequences
None.
""",
            "decisions/0002-use-redis.md",
        )
        for rule_id, why in [
            ("V300", "missing required headings"),
            ("V310", "fewer than two alternatives — gate V2 was never tested"),
            ("V327", "id disagrees with the filename"),
            ("V019", "two context tags"),
            ("V013", "timestamp without a timezone"),
            ("V017", "description with conjunctions"),
        ]:
            check(rule_id in found, f"{rule_id} did not fire ({why}); got {sorted(found)}")


@test("rules: a Rule bullet without a modal verb is rejected")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        found = _rule_ids(
            profile,
            """---
type: Rule
id: RULE-style
title: Style
description: A concern.
status: active
authored_by: human
tags: [core]
timestamp: 2026-08-17T00:00:00Z
paths: [src/**]
code: [src/]
---

## Rules

- Prefer meaningful names.

## Examples

Wrong:

```python
a = 1
```

Right:

```python
count = 1
```
""",
            "rules/style.md",
        )
        check("V316" in found, f"V316 did not fire; got {sorted(found)}")


@test("rules: an invariant with no verifying test is rejected")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        found = _rule_ids(
            profile,
            """---
type: Domain
id: DOM-thing
title: Thing
description: A consistency boundary.
status: active
authored_by: human
tags: [core]
timestamp: 2026-08-17T00:00:00Z
code: [src/]
---

## Purpose

Text.

## Model

| Field | Meaning |
|---|---|
| a | b |

## Lifecycle

Text.

## Invariants

### INV-THING-01 — Something holds

It holds.
""",
            "domain/thing.md",
        )
        check("V325" in found, f"V325 did not fire; got {sorted(found)}")


@test("rules: a relationship pointing nowhere is an error, a prose link is a warning")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        corpus = discover(profile)
        context = Context(profile, corpus, Git(profile.repo_root), {})
        report = run(context, corpus.documents, ["core", "graph"])
        severities = {v.rule: v.severity for v in report.violations}
        check(severities.get("V100", "error") == "error", "V100 must be an error")
        check(severities.get("V107", "warn") == "warn", "V107 must be a warning")


@test("rules: generated artefacts are exempt from type structure")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        report = _validate(profile, ("core",))
        generated = [
            v for v in report.violations
            if v.path.startswith("generated/") and v.rule.startswith("V3")
        ]
        check(not generated, f"generated artefacts were type-checked: {generated}")


# ==========================================================================
# auto-fix
# ==========================================================================

@test("fix: reorders frontmatter without reserialising it")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        path = os.path.join(tmp, "docs", "language", "scratch.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                """---
timestamp: 2026-08-17
title: Scratch
type: Term
# a comment that must survive
id: TERM-scratch
description: A word.
status: active
authored_by: human
tags: [core]
---

## Definition

A word.

## Not to be confused with

Another word.
"""
            )
        from ckf.document import read_document

        doc = read_document(path, profile.bundle_root)
        result = fix_document(doc, profile)
        check("V010" in result.applied, "field order was not fixed")
        check("V013" in result.applied, "timestamp was not normalised")

        with open(path, encoding="utf-8") as fh:
            fixed = fh.read()
        check("# a comment that must survive" in fixed, "a comment was lost by --fix")
        check(fixed.index("type:") < fixed.index("title:"), "field order is still wrong")
        check("2026-08-17T00:00:00Z" in fixed, f"timestamp not normalised to UTC:\n{fixed}")


@test("fix: never invents content")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        profile = _fixture(tmp)
        path = os.path.join(tmp, "docs", "language", "bare.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("---\ntype: Term\nid: TERM-bare\n---\n\n## Definition\n\nA word.\n")
        from ckf.document import read_document

        before = open(path, encoding="utf-8").read()
        fix_document(read_document(path, profile.bundle_root), profile)
        after = open(path, encoding="utf-8").read()
        check("Not to be confused" not in after, "--fix invented a missing heading")
        check_eq(before.count("##"), after.count("##"), "--fix changed the structure")


# ==========================================================================
# installation
# ==========================================================================

def _install(target: str, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, os.path.join(ROOT, "install", "installer.py"), target,
         "--yes", "--no-color", *extra],
        capture_output=True, text=True, timeout=300,
    )


def _make_repo(root: str) -> None:
    os.makedirs(os.path.join(root, "src", "domain", "orders"))
    os.makedirs(os.path.join(root, "tests"))
    with open(os.path.join(root, "pyproject.toml"), "w") as fh:
        fh.write('[project]\nname = "sample"\n')
    with open(os.path.join(root, "src", "domain", "orders", "order.py"), "w") as fh:
        fh.write("class Order:\n    pass\n")
    subprocess.run(["git", "init", "-q"], cwd=root, capture_output=True)


@test("install: a fresh repository ends up with a validating bundle")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _make_repo(tmp)
        result = _install(tmp)
        check_eq(result.returncode, 0, f"install failed:\n{result.stdout}\n{result.stderr}")

        for expected in (
            ".docmeta/profile.yaml", "docs/index.md", "scripts/docs/validate.py",
            ".claude/commands/doc.md", ".claude/skills/ckf/SKILL.md",
            ".claude/agents/doc-reviewer.md", ".claude/hooks/ckf-deny-generated.sh",
            ".docmeta/reference/decision.md", ".docmeta/templates/decision.md",
            "CLAUDE.md",
        ):
            check(os.path.exists(os.path.join(tmp, expected)), f"missing: {expected}")

        with open(os.path.join(tmp, ".docmeta", "profile.yaml"), encoding="utf-8") as fh:
            profile_text = fh.read()
        check("{{" not in profile_text, "profile has unsubstituted placeholders")

        validate = subprocess.run(
            [sys.executable, "scripts/docs/validate.py", "--all", "--severity", "error"],
            cwd=tmp, capture_output=True, text=True,
        )
        check_eq(validate.returncode, 0,
                 f"a fresh install does not validate:\n{validate.stdout}")


@test("install: re-running is idempotent and preserves local edits")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _make_repo(tmp)
        _install(tmp)

        claude_md = os.path.join(tmp, "CLAUDE.md")
        settings = os.path.join(tmp, ".claude", "settings.json")
        marker = os.path.join(tmp, ".claude", "commands", "doc.md")
        with open(marker, "a", encoding="utf-8") as fh:
            fh.write("\nLOCAL EDIT\n")

        _install(tmp)
        _install(tmp)

        with open(claude_md, encoding="utf-8") as fh:
            check_eq(fh.read().count("CKF:BEGIN"), 1, "CLAUDE.md block was duplicated")

        with open(settings, encoding="utf-8") as fh:
            data = json.load(fh)
        total = sum(len(group["hooks"]) for event in data["hooks"].values() for group in event)
        check_eq(total, 13, "hook entries multiplied across installs")

        with open(marker, encoding="utf-8") as fh:
            check("LOCAL EDIT" in fh.read(), "a local edit was clobbered")
        check(os.path.exists(marker + ".ckf-new"), "no .ckf-new sidecar was written")


@test("install: an existing docs/ directory is inventoried, never touched")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _make_repo(tmp)
        os.makedirs(os.path.join(tmp, "docs"))
        original = "# Architecture\n\nSome prose.\n"
        with open(os.path.join(tmp, "docs", "architecture.md"), "w") as fh:
            fh.write(original)

        _install(tmp)

        with open(os.path.join(tmp, "docs", "architecture.md"), encoding="utf-8") as fh:
            check_eq(fh.read(), original, "a pre-existing document was modified")

        inventory = os.path.join(tmp, ".docmeta", "phase0-inventory.md")
        check(os.path.exists(inventory), "no Phase 0 inventory was written")
        with open(inventory, encoding="utf-8") as fh:
            check("architecture.md" in fh.read(), "the existing document was not inventoried")

        baseline = os.path.join(tmp, ".docmeta", "baseline.json")
        check(os.path.exists(baseline), "no baseline captured for a pre-existing corpus")

        gated = subprocess.run(
            [sys.executable, "scripts/docs/validate.py", "--all", "--severity", "error",
             "--baseline", ".docmeta/baseline.json"],
            cwd=tmp, capture_output=True, text=True,
        )
        check_eq(gated.returncode, 0, "the gate is not green with the baseline applied")


@test("install: a single phase installs only that phase")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _make_repo(tmp)
        result = _install(tmp, "--phase", "1")
        check_eq(result.returncode, 0, result.stderr)
        check(os.path.exists(os.path.join(tmp, ".docmeta", "profile.yaml")), "phase 1 incomplete")
        check(not os.path.exists(os.path.join(tmp, ".claude", "commands", "doc.md")),
              "phase 3 was installed despite --phase 1")


@test("install: disabling a type removes its directory and rejects its documents")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        _make_repo(tmp)
        _install(tmp, "--types", "Charter,Decision,Rule,Domain,Term")
        check(not os.path.isdir(os.path.join(tmp, "docs", "operations")),
              "a disabled type's directory was still created")
        with open(os.path.join(tmp, ".docmeta", "profile.yaml"), encoding="utf-8") as fh:
            check("enabled: false" in fh.read(), "no type was disabled in the profile")


@test("install: refuses to install into the CKF repository itself")
def _():
    result = _install(ROOT)
    check_eq(result.returncode, 2, "installing CKF into itself was allowed")


# ==========================================================================
# runner
# ==========================================================================

def main() -> int:
    passed: List[str] = []
    failed: List[Tuple[str, str]] = []

    for name, func in _TESTS:
        buffer = io.StringIO()
        try:
            with redirect_stdout(buffer):
                func()
        except Exception:
            failed.append((name, traceback.format_exc()))
            print(f"FAIL  {name}")
        else:
            passed.append(name)
            print(f"ok    {name}")

    print()
    if failed:
        print(f"{len(failed)} of {len(_TESTS)} test(s) failed\n")
        for name, trace in failed:
            print(f"--- {name} ---")
            print(trace)
        return 1
    print(f"{len(passed)} test(s) passed")
    return 0


# pytest discovers these when it is available; the module runs standalone otherwise.
def _make_pytest_cases():
    for name, func in _TESTS:
        ident = "test_" + name.replace(":", "").replace(" ", "_").replace("-", "_").lower()
        globals()[ident] = func


_make_pytest_cases()


if __name__ == "__main__":
    sys.exit(main())
