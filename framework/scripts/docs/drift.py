#!/usr/bin/env python3
"""Drift detection — is this document still TRUE?

Validation asks whether a document is well-formed. Drift asks whether it is
still true. A perfectly valid document can be completely wrong, so these are
separate scripts with separate severities.

**Drift never blocks a commit.** Blocking a code change because a document
is stale punishes the person fixing the code for a state they did not
create, and it is not mechanically resolvable — the right fix might be a
`/doc` session, a supersession, or a deletion. The one exception is D4,
which is not really drift: it is a build artefact out of sync with its
source, deterministically detectable and fixed by one command.

    python scripts/docs/drift.py                      # everything
    python scripts/docs/drift.py --severity p1        # provably wrong only
    python scripts/docs/drift.py --brief --max 5      # SessionStart hook
    python scripts/docs/drift.py --owner alice

Severity
    P1  the document is provably wrong — a path it names does not exist
    P2  the document is probably stale — a signal, not proof
    P3  the corpus is drifting — vocabulary and usage diverging
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Dict, Iterable, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ckf import cli  # noqa: E402
from ckf.corpus import discover  # noqa: E402
from ckf.document import Document  # noqa: E402
from ckf.gitutil import Git, days_between, now_utc, parse_iso  # noqa: E402
from ckf.profile import Profile  # noqa: E402
from ckf.similarity import count_occurrences  # noqa: E402

P1, P2, P3 = "p1", "p2", "p3"
_ORDER = {P1: 3, P2: 2, P3: 1}


class Drift:
    __slots__ = ("cls", "severity", "path", "message", "fix", "owner", "line")

    def __init__(self, cls, severity, path, message, fix, owner=None, line=None):
        self.cls = cls
        self.severity = severity
        self.path = path
        self.message = message
        self.fix = fix
        self.owner = owner
        self.line = line

    def to_dict(self) -> Dict:
        return {
            "class": self.cls,
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
            "fix": self.fix,
            "owner": self.owner,
            "line": self.line,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="drift.py", description="Detect documentation drift.")
    cli.add_common_arguments(parser)
    parser.add_argument("--severity", choices=(P1, P2, P3), default=P3)
    parser.add_argument("--brief", action="store_true", help="compact form for a session briefing")
    parser.add_argument("--max", type=int, default=0, help="limit the number of findings shown")
    parser.add_argument("--scope", metavar="PATH", help="limit to a bundle subtree")
    parser.add_argument("--owner", metavar="NAME", help="limit to one owner")
    parser.add_argument("--out", metavar="FILE", help="also write a JSON report here")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    profile = cli.resolve_profile(args)
    cli.check_profile_integrity(profile, strict=False)

    corpus = discover(profile)
    git = Git(profile.repo_root)
    findings = detect(profile, corpus, git)

    floor = _ORDER[args.severity]
    findings = [f for f in findings if _ORDER[f.severity] >= floor]
    if args.scope:
        prefix = args.scope.strip("/")
        findings = [f for f in findings if f.path.startswith(prefix)]
    if args.owner:
        findings = [f for f in findings if f.owner == args.owner]

    findings.sort(key=lambda f: (-_ORDER[f.severity], f.path, f.cls))
    if args.max:
        findings = findings[: args.max]

    if args.out:
        cli.write_report(args.out, json.dumps({"findings": [f.to_dict() for f in findings]}, indent=2))

    if args.format == "json":
        print(json.dumps({"findings": [f.to_dict() for f in findings]}, indent=2))
    elif args.brief:
        print(render_brief(findings))
    else:
        print(render_text(findings, git))

    return cli.EXIT_VIOLATIONS if findings else cli.EXIT_OK


# --------------------------------------------------------------------------
# detection
# --------------------------------------------------------------------------

def detect(profile: Profile, corpus, git: Git) -> List[Drift]:
    findings: List[Drift] = []
    docs = [d for d in corpus.authored if d.type and d.status in ("active", "draft")]

    for doc in docs:
        findings.extend(_d1_missing_paths(profile, doc))
        findings.extend(_d2_missing_tests(profile, doc))
        findings.extend(_d3_code_moved_on(profile, doc, git))
        findings.extend(_d5_superseded_parent(profile, corpus, doc))
        findings.extend(_d6_decay(profile, doc))
        findings.extend(_d10_unverified_invariant(profile, doc, git))

    findings.extend(_d8_orphan_terms(profile, corpus))
    findings.extend(_d9_vocabulary(profile, corpus))
    return findings


def _owner(doc: Document) -> Optional[str]:
    value = doc.field("owner")
    return str(value) if value else None


def _path_fields(profile: Profile, kind: str) -> List[str]:
    return [
        name
        for name, config in profile.relationships.items()
        if config.get("targets") == kind
    ]


def _d1_missing_paths(profile: Profile, doc: Document) -> Iterable[Drift]:
    for field in _path_fields(profile, "path"):
        for reference in doc.list_field(field):
            target = str(reference).split("::", 1)[0]
            if not target or target.startswith(("http://", "https://")):
                continue
            if os.path.exists(os.path.join(profile.repo_root, target)):
                continue
            yield Drift(
                "D1", P1, doc.rel_path,
                f"`{field}` names {target}, which does not exist",
                f"Update `{field}`, or delete this document if the thing it describes "
                "is gone.",
                _owner(doc),
            )


def _d2_missing_tests(profile: Profile, doc: Document) -> Iterable[Drift]:
    for field in _path_fields(profile, "test"):
        for reference in doc.list_field(field):
            path, _, symbol = str(reference).partition("::")
            full = os.path.join(profile.repo_root, path)
            if not os.path.exists(full):
                yield Drift(
                    "D2", P1, doc.rel_path,
                    f"`{field}` names {path}, which does not exist",
                    "The test was moved or deleted. Update the reference, or write the "
                    "test — a documented claim with no live test is unchecked.",
                    _owner(doc),
                )
                continue
            if not symbol:
                continue
            try:
                with open(full, "r", encoding="utf-8", errors="replace") as handle:
                    content = handle.read()
            except OSError:
                continue
            if not re.search(r"\b" + re.escape(symbol) + r"\b", content):
                yield Drift(
                    "D2", P1, doc.rel_path,
                    f"`{field}` names {path}::{symbol} but that symbol is gone",
                    "Restore the assertion or update the reference.",
                    _owner(doc),
                )


def _d3_code_moved_on(profile: Profile, doc: Document, git: Git) -> Iterable[Drift]:
    """Code changed and the document did not.

    P2, never P1. D3 fires on every refactor, rename, and formatting pass;
    making it P1 produces a flood, and a flood of P1s means nobody reads P1s.
    """
    if not git.available:
        return
    stamp = _timestamp(doc)
    if stamp is None:
        return
    anchors = [str(p).split("::", 1)[0] for p in doc.list_field("code")]
    anchors = [p for p in anchors if p and not p.startswith(("http://", "https://"))]
    if not anchors:
        return
    newest = git.newest_commit_date(anchors)
    if newest is None or newest <= stamp:
        return

    config = profile.type_config(doc.type)
    window = config.decay_days if config and config.decay_days else int(
        profile.threshold("stale_warn_days", 90)
    )
    gap = days_between(stamp, newest)
    if gap < window:
        return
    yield Drift(
        "D3", P2, doc.rel_path,
        f"code under {', '.join(anchors)} changed {gap} days after this document's "
        f"timestamp (window {window}d)",
        "Read the diff. Either confirm the document still holds and bump `timestamp`, "
        "or run /doc on what changed.",
        _owner(doc),
    )


def _d5_superseded_parent(profile: Profile, corpus, doc: Document) -> Iterable[Drift]:
    fields = [
        name for name, config in profile.relationships.items()
        if config.get("review_on_target_superseded")
    ]
    for field in fields:
        for reference in doc.list_field(field):
            target = corpus.resolve(reference)
            if target is None or target.status != "superseded":
                continue
            replacement = ", ".join(target.list_field("superseded_by")) or "an unnamed document"
            yield Drift(
                "D5", P2, doc.rel_path,
                f"`{field}` points at {reference}, superseded by {replacement}",
                "Review this document against the new decision, then update or deprecate "
                "it. Instructing code to follow a reversed policy is worse than silence.",
                _owner(doc),
            )


def _d6_decay(profile: Profile, doc: Document) -> Iterable[Drift]:
    config = profile.type_config(doc.type)
    if config is None or not config.decay_days:
        return
    stamp = _timestamp(doc)
    if stamp is None:
        return
    age = days_between(stamp)
    if age <= config.decay_days:
        return
    yield Drift(
        "D6", P2, doc.rel_path,
        f"last verified {age} days ago; {doc.type} decays at {config.decay_days} days",
        "Verify the contract or procedure still works, THEN bump `timestamp`. Bumping "
        "without verifying is worse than leaving it stale — it converts a known unknown "
        "into a false claim of freshness, and the discovery then happens at 3am.",
        _owner(doc),
    )


def _d8_orphan_terms(profile: Profile, corpus) -> Iterable[Drift]:
    glossary_types = [
        name for name, config in profile.enabled_types.items() if config.get("is_glossary")
    ]
    if not glossary_types:
        return
    source_text = _source_corpus(profile)
    for type_name in glossary_types:
        for doc in corpus.authored_of_type(type_name):
            if doc.status != "active":
                continue
            if corpus.inbound(doc):
                continue
            title = (doc.title or "").strip()
            if title and source_text and count_occurrences(source_text, title) > 0:
                continue
            yield Drift(
                "D8", P3, doc.rel_path,
                f"`{title}` is referenced by no document and appears nowhere in the source",
                "Propose archival. A term nobody uses is vocabulary the project does not "
                "actually have.",
                _owner(doc),
            )


def _d9_vocabulary(profile: Profile, corpus) -> Iterable[Drift]:
    glossary_types = [
        name for name, config in profile.enabled_types.items() if config.get("is_glossary")
    ]
    if not glossary_types:
        return
    source_text = _source_corpus(profile)
    if not source_text:
        return
    ratio = float(profile.threshold("vocabulary_drift_ratio", 1.5))
    for type_name in glossary_types:
        for doc in corpus.authored_of_type(type_name):
            if doc.status != "active":
                continue
            canonical = (doc.title or "").strip()
            if not canonical:
                continue
            base = count_occurrences(source_text, canonical)
            for synonym in doc.list_field("synonyms"):
                found = count_occurrences(source_text, synonym)
                if found > max(base, 1) * ratio:
                    yield Drift(
                        "D9", P3, doc.rel_path,
                        f"'{synonym}' appears {found} times in the source against "
                        f"'{canonical}' {base} times",
                        "Decide which is correct — the code or the term — and fix that "
                        "one. Vocabulary drift is often the code being wrong, and "
                        "phrasing it as a stale document trains people to fix the wrong "
                        "artefact.",
                        _owner(doc),
                    )


def _d10_unverified_invariant(profile: Profile, doc: Document, git: Git) -> Iterable[Drift]:
    """An anchored behaviour changed but the test asserting it did not.

    Not proof of anything. It is the cheapest available signal that a claim
    may have quietly stopped being asserted.
    """
    if not git.available:
        return
    config = profile.type_config(doc.type)
    if config is None:
        return
    specs = config.check("sections") or []
    specs = specs if isinstance(specs, list) else [specs]
    if not specs:
        return
    anchors = [str(p).split("::", 1)[0] for p in doc.list_field("code")]
    anchors = [p for p in anchors if p]
    if not anchors:
        return
    code_date = git.newest_commit_date(anchors)
    if code_date is None:
        return

    for spec in specs:
        heading = spec.get("heading")
        if not heading or not spec.get("require_path_reference"):
            continue
        section = doc.section(heading)
        if section is None:
            continue
        tests = sorted({
            match.group(1)
            for match in re.finditer(
                r"(?<![\w/.])((?:[\w.-]+/)+[\w.-]+\.[A-Za-z0-9]+)", section.text
            )
        })
        if not tests:
            continue
        test_date = git.newest_commit_date(tests)
        if test_date is None or test_date >= code_date:
            continue
        gap = days_between(test_date, code_date)
        if gap < int(profile.threshold("stale_warn_days", 90)):
            continue
        yield Drift(
            "D10", P2, doc.rel_path,
            f"`{heading}` names tests last touched {gap} days before the code they guard",
            "Check that the assertions still cover the current behaviour. A test that "
            "compiles is not a test that still means something.",
            _owner(doc),
        )


def _timestamp(doc: Document):
    raw = doc.frontmatter.get("timestamp")
    return parse_iso(raw.isoformat() if hasattr(raw, "isoformat") else str(raw or ""))


_SOURCE_CACHE: Dict[str, str] = {}


def _source_corpus(profile: Profile) -> str:
    """Concatenate the project's source files once, for vocabulary counting."""
    key = profile.repo_root
    if key in _SOURCE_CACHE:
        return _SOURCE_CACHE[key]
    dirs = profile.project_value("source_dirs", []) or []
    chunks: List[str] = []
    budget = 4_000_000
    for directory in dirs:
        root = os.path.join(profile.repo_root, str(directory))
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in
                           ("node_modules", "bin", "obj", "dist", "build", "__pycache__")]
            for filename in filenames:
                if filename.startswith("."):
                    continue
                full = os.path.join(dirpath, filename)
                try:
                    if os.path.getsize(full) > 512_000:
                        continue
                    with open(full, "r", encoding="utf-8", errors="ignore") as handle:
                        chunk = handle.read()
                except OSError:
                    continue
                chunks.append(chunk)
                budget -= len(chunk)
                if budget <= 0:
                    break
            if budget <= 0:
                break
        if budget <= 0:
            break
    text = "\n".join(chunks)
    _SOURCE_CACHE[key] = text
    return text


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def render_text(findings: List[Drift], git: Git) -> str:
    if not findings:
        return "no drift detected"
    lines: List[str] = []
    for finding in findings:
        lines.append(f"{finding.severity.upper():<3} {finding.path}")
        lines.append(f"    {finding.cls}  {finding.message}")
        lines.append(f"    fix: {finding.fix}")
        if finding.owner:
            lines.append(f"    owner: {finding.owner}")
        lines.append("")
    counts: Dict[str, int] = {}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    summary = " · ".join(f"{count} {sev.upper()}" for sev, count in sorted(counts.items()))
    lines.append(summary)
    if not git.available:
        lines.append("note: not a git checkout — history-based classes (D3, D10) were skipped")
    return "\n".join(lines)


def render_brief(findings: List[Drift]) -> str:
    """Compact, factual form injected at session start.

    Phrased as observation rather than instruction: text framed as an
    out-of-band command can trip prompt-injection defences and end up shown
    to the user instead of used as context.
    """
    if not findings:
        return ""
    return "\n".join(
        f"- {f.path}: {f.message}" for f in findings
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:  # pragma: no cover
        sys.exit(130)
