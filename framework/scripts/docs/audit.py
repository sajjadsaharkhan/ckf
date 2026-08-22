#!/usr/bin/env python3
"""Corpus health metrics.

The question this answers is not "is our documentation good?" — that is
unanswerable — but "is the documentation system getting worse?" That is a
question about trends, and trends are measurable.

Every metric has a threshold, a direction of concern, and a named action. A
metric with no action attached is dashboard decoration and is not included.

    python scripts/docs/audit.py
    python scripts/docs/audit.py --format json --out .docmeta/reports/health.json

The report ends with ONE recommended action, deliberately. A twelve-item
health report gets skimmed and nothing happens; one recommendation gets done.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ckf import cli  # noqa: E402
from ckf.corpus import discover  # noqa: E402
from ckf.gitutil import Git, days_between, parse_iso  # noqa: E402
from ckf.profile import Profile  # noqa: E402
from ckf.report import load_baseline  # noqa: E402

REJECTIONS_RELPATH = os.path.join(".docmeta", "rejections.jsonl")
BASELINE_RELPATH = os.path.join(".docmeta", "baseline.json")


class Metric:
    def __init__(self, key, name, value, healthy, verdict, action, detail=""):
        self.key = key
        self.name = name
        self.value = value
        self.healthy = healthy
        self.verdict = verdict          # ok | concern | breach | n/a
        self.action = action
        self.detail = detail

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "name": self.name,
            "value": self.value,
            "healthy": self.healthy,
            "verdict": self.verdict,
            "action": self.action,
            "detail": self.detail,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="audit.py", description="CKF corpus health report.")
    cli.add_common_arguments(parser)
    parser.add_argument("--out", metavar="FILE", help="write the JSON report here")
    parser.add_argument("--window", type=int, default=0, help="admissions to consider")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    profile = cli.resolve_profile(args)
    cli.check_profile_integrity(profile, strict=False)

    corpus = discover(profile)
    git = Git(profile.repo_root)
    window = args.window or int(profile.threshold("audit_window", 30))
    entries = read_rejections(profile)

    metrics = [
        m1_rejection_rate(profile, entries, window),
        m2_growth(profile, corpus, git),
        m3_fragmentation(profile, corpus, entries, window),
        m4_staleness(profile, corpus),
        m5_enforcement_debt(profile, entries),
        m6_agent_authorship(profile, corpus),
        m7_baseline(profile),
    ]
    extras = {
        "gate_distribution": gate_distribution(entries, window),
        "routing_override_rate": routing_override_rate(entries, window),
        "repeated_candidates": repeated_candidates(entries),
        "reference_exemplars": reference_exemplars(profile),
        "severity_overrides": sorted(profile.severity_overrides),
        "disabled_rules": sorted(profile.disabled_rules),
        "corpus_size": len(corpus.authored),
    }

    payload = {
        "profile_version": profile.profile_version,
        "window": window,
        "metrics": [m.to_dict() for m in metrics],
        **extras,
        "recommendation": recommend(metrics, extras),
    }

    if args.out:
        cli.write_report(args.out, json.dumps(payload, indent=2))
    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render(metrics, extras, payload["recommendation"], profile))

    breached = [m for m in metrics if m.verdict == "breach"]
    return cli.EXIT_VIOLATIONS if breached else cli.EXIT_OK


# --------------------------------------------------------------------------
# the admission log
# --------------------------------------------------------------------------

def read_rejections(profile: Profile) -> List[Dict[str, Any]]:
    path = os.path.join(profile.repo_root, REJECTIONS_RELPATH)
    entries: List[Dict[str, Any]] = []
    if not os.path.isfile(path):
        return entries
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
    return entries


def _recent(entries: List[Dict[str, Any]], window: int) -> List[Dict[str, Any]]:
    return entries[-window:] if window else entries


# --------------------------------------------------------------------------
# metrics
# --------------------------------------------------------------------------

def m1_rejection_rate(profile, entries, window) -> Metric:
    recent = _recent(entries, window)
    if not recent:
        return Metric("M1", "Admission rejection rate", None, "0.50–0.85", "n/a",
                      "No admissions logged yet. Run /doc on ten real candidates and "
                      "check the rate — that is the calibration signal.")
    rejects = sum(1 for e in recent if str(e.get("outcome", "")).startswith("REJECT"))
    rate = rejects / len(recent)
    low = float(profile.threshold("min_rejection_rate", 0.50))
    high = float(profile.threshold("max_rejection_rate", 0.85))

    if rate < low:
        return Metric("M1", "Admission rejection rate", round(rate, 2), f"{low}–{high}", "breach",
                      "The gate is leaking. Read the last ten admitted documents and ask "
                      "which two you would now reject. Usually V5 (non-obviousness) is "
                      "being applied weakly.",
                      f"{rejects}/{len(recent)} rejected")
    if rate > high and len(recent) < window / 2:
        return Metric("M1", "Admission rejection rate", round(rate, 2), f"{low}–{high}", "concern",
                      "High rejection with low volume means people have stopped bringing "
                      "candidates because the answer is always no. The framework works and "
                      "has become irrelevant.",
                      f"{rejects}/{len(recent)} rejected")
    return Metric("M1", "Admission rejection rate", round(rate, 2), f"{low}–{high}", "ok",
                  "None.", f"{rejects}/{len(recent)} rejected")


def m2_growth(profile, corpus, git) -> Metric:
    count = len(corpus.authored)
    return Metric("M2", "Corpus size", count, "45–140 for a mid-size service",
                  "concern" if count > 200 else "ok",
                  "Documentation should grow sublinearly with code. Past 200 documents the "
                  "gate is leaking; under 25 after six months either the gate is too tight "
                  "or nobody is running /doc."
                  if count > 200 or count < 25 else "None.",
                  f"{count} authored documents")


def m3_fragmentation(profile, corpus, entries, window) -> Metric:
    recent = _recent(entries, window)
    creates = sum(1 for e in recent if e.get("outcome") == "CREATE")
    merges = sum(1 for e in recent if e.get("outcome") == "MERGE")

    degrees = [corpus.degree(doc) for doc in corpus.authored]
    mean_degree = round(sum(degrees) / len(degrees), 2) if degrees else 0.0
    low = float(profile.threshold("target_degree_min", 2))

    if not recent:
        verdict = "concern" if degrees and mean_degree < low else "n/a"
        return Metric("M3", "Fragmentation", None, "CREATE:MERGE below 1.0", verdict,
                      "No admissions logged yet."
                      if verdict == "n/a" else
                      "Mean typed-edge degree is low. Rising document count with falling "
                      "degree is the definitive fragmentation signature.",
                      f"mean degree {mean_degree}")

    ratio = creates / merges if merges else float(creates)
    cap = float(profile.threshold("max_fragmentation_ratio", 1.0))
    verdict = "breach" if ratio > cap else "ok"
    return Metric("M3", "Fragmentation", round(ratio, 2), f"below {cap}", verdict,
                  "The corpus is spreading rather than deepening. The usual cause is not "
                  "the taxonomy — it is that the existing-document search in /doc is "
                  "failing to find relevant documents, which is fixed by improving "
                  "`description` fields."
                  if verdict == "breach" else "None.",
                  f"{creates} CREATE : {merges} MERGE · mean degree {mean_degree}")


def m4_staleness(profile, corpus) -> Metric:
    active = [d for d in corpus.authored if d.status == "active"]
    if not active:
        return Metric("M4", "Staleness", None, "below 0.15", "n/a", "No active documents.")
    stale = []
    for doc in active:
        config = profile.type_config(doc.type)
        if config is None or not config.decay_days:
            continue
        raw = doc.frontmatter.get("timestamp")
        stamp = parse_iso(raw.isoformat() if hasattr(raw, "isoformat") else str(raw or ""))
        if stamp and days_between(stamp) > config.decay_days:
            stale.append(doc)

    share = len(stale) / len(active)
    cap = float(profile.threshold("max_stale_share", 0.15))
    by_dir = Counter(doc.dirname or "." for doc in stale)
    concentration = by_dir.most_common(1)[0] if by_dir else None
    detail = f"{len(stale)}/{len(active)} past decay"
    if concentration and concentration[1] > 1:
        detail += f" · concentrated in {concentration[0]}/ ({concentration[1]})"
    return Metric("M4", "Staleness", round(share, 2), f"below {cap}",
                  "breach" if share > cap else "ok",
                  "The distribution matters more than the mean: stale spread evenly is "
                  "maintenance debt, stale concentrated in one directory is an abandoned "
                  "category. Verify before bumping any timestamp."
                  if share > cap else "None.",
                  detail)


def m5_enforcement_debt(profile, entries) -> Metric:
    pending = [
        e for e in entries
        if e.get("outcome") == "REJECT_ENFORCE" and not e.get("enforcement_built")
    ]
    cap = int(profile.threshold("max_enforcement_debt", 5))
    return Metric("M5", "Enforcement debt", len(pending), f"below {cap}",
                  "breach" if len(pending) > cap else "ok",
                  "Either build the backlog, or revisit those rejections and admit the "
                  "ones whose enforcement is genuinely disproportionate, recording why in "
                  "the `enforcement` field. A growing gap means gate V4 has become a way "
                  "to DISCARD knowledge while feeling principled about it."
                  if len(pending) > cap else "None.",
                  "; ".join(str(e.get("destination", ""))[:60] for e in pending[:3]))


def m6_agent_authorship(profile, corpus) -> Metric:
    docs = corpus.authored
    if not docs:
        return Metric("M6", "Agent authorship share", None, "no target", "n/a", "Empty corpus.")
    agent = sum(1 for d in docs if d.field("authored_by") == "agent")
    share = agent / len(docs)
    return Metric("M6", "Agent authorship share", round(share, 2), "watch the trend", "ok",
                  "Agent-drafted documentation is not a problem. Agent-drafted "
                  "documentation nobody reads carefully is. Watch this rising together "
                  "with the reviewer's ACCEPT rate approaching 100% — a doc-reviewer that "
                  "never rejects is not a working reviewer.",
                  f"{agent}/{len(docs)} drafted by an agent")


def m7_baseline(profile) -> Metric:
    path = os.path.join(profile.repo_root, BASELINE_RELPATH)
    if not os.path.isfile(path):
        return Metric("M7", "Grandfathering baseline", 0, "falling to zero", "ok",
                      "None — no baseline in use.")
    size = len(load_baseline(path))
    return Metric("M7", "Grandfathering baseline", size, "falling to zero",
                  "concern" if size else "ok",
                  "Track this weekly; it must fall. A flat baseline is a disabled gate "
                  "wearing a disguise."
                  if size else "None — the baseline is empty and can be deleted.",
                  f"{size} suppressed violation(s)")


# --------------------------------------------------------------------------
# supporting signals
# --------------------------------------------------------------------------

def gate_distribution(entries, window) -> Dict[str, int]:
    return dict(Counter(str(e.get("gate")) for e in _recent(entries, window) if e.get("gate")))


def routing_override_rate(entries, window) -> Optional[float]:
    recent = _recent(entries, window)
    if not recent:
        return None
    overrides = sum(1 for e in recent if e.get("routing_override"))
    return round(overrides / len(recent), 2)


def repeated_candidates(entries) -> List[Dict[str, Any]]:
    counts: Dict[str, int] = defaultdict(int)
    for entry in entries:
        if str(entry.get("outcome", "")).startswith("REJECT"):
            counts[_normalise(entry.get("candidate", ""))] += 1
    return [
        {"candidate": candidate, "rejections": count}
        for candidate, count in sorted(counts.items(), key=lambda kv: -kv[1])
        if count >= 2
    ][:10]


def _normalise(text: str) -> str:
    return re.sub(r"\W+", " ", str(text)).strip().lower()


def reference_exemplars(profile: Profile) -> List[str]:
    return [
        name for name, config in profile.enabled_types.items()
        if str(config.exemplar or "").startswith("reference:")
    ]


# --------------------------------------------------------------------------
# the one recommendation
# --------------------------------------------------------------------------

def recommend(metrics: List[Metric], extras: Dict[str, Any]) -> str:
    for metric in metrics:
        if metric.verdict == "breach":
            return f"{metric.key} — {metric.name} is out of range ({metric.value}). {metric.action}"

    repeated = extras.get("repeated_candidates") or []
    triple = [r for r in repeated if r["rejections"] >= 3]
    if triple:
        return (
            f"A candidate has been rejected {triple[0]['rejections']} times: "
            f"\"{triple[0]['candidate'][:70]}\". Repeated recurrence is empirical proof of "
            "gate V3, which means the threshold was wrong. Admit it or write down why not."
        )

    override = extras.get("routing_override_rate")
    if override is not None and override > 0.2:
        return (
            f"The routing override rate is {override}. Either the router is bad or people "
            "are bypassing the gate; both need investigating."
        )

    pending = extras.get("reference_exemplars") or []
    if pending:
        return (
            f"{len(pending)} type(s) still compare against CKF's reference exemplars "
            f"({', '.join(pending)}). Promote a real document from this project — every "
            "subsequent document inherits the exemplar's flaws, so this is the highest-"
            "leverage hour available."
        )

    for metric in metrics:
        if metric.verdict == "concern":
            return f"{metric.key} — {metric.name}. {metric.action}"

    return (
        "Nothing is breached. Spend the hour on the quarterly calibration instead: read "
        "the last ten admitted documents and ask how many you would now reject. Zero means "
        "the gate is too tight; three or more means too loose; one or two is calibrated."
    )


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

_SYMBOL = {"ok": "ok    ", "concern": "WATCH ", "breach": "BREACH", "n/a": "—     "}


def render(metrics, extras, recommendation, profile) -> str:
    lines = [
        f"CKF corpus health · profile {profile.profile_version} · "
        f"{extras['corpus_size']} authored documents",
        "",
    ]
    for metric in metrics:
        value = "—" if metric.value is None else metric.value
        lines.append(f"{_SYMBOL[metric.verdict]} {metric.key}  {metric.name}: {value}  "
                     f"(healthy: {metric.healthy})")
        if metric.detail:
            lines.append(f"          {metric.detail}")
        if metric.verdict in ("breach", "concern"):
            lines.append(f"          → {metric.action}")
    lines.append("")

    if extras["gate_distribution"]:
        pairs = ", ".join(f"{gate}={count}" for gate, count in sorted(extras["gate_distribution"].items()))
        lines.append(f"Gate failure distribution: {pairs}")
        lines.append("  A gate that never fires is either redundant or not being applied.")
    if extras["routing_override_rate"] is not None:
        lines.append(f"Routing override rate: {extras['routing_override_rate']}")
    if extras["repeated_candidates"]:
        lines.append("Repeatedly rejected candidates:")
        for item in extras["repeated_candidates"]:
            lines.append(f"  {item['rejections']}×  {item['candidate'][:70]}")
    if extras["reference_exemplars"]:
        lines.append(
            "Types still on CKF reference exemplars: "
            + ", ".join(extras["reference_exemplars"])
        )
    if extras["severity_overrides"] or extras["disabled_rules"]:
        lines.append(
            "Local rule adjustments: "
            + ", ".join(extras["severity_overrides"] + extras["disabled_rules"])
        )
        lines.append("  A quiet override is how a standard dies invisibly. Confirm each is wanted.")

    lines.extend(["", "THE ONE THING", "", recommendation])
    return "\n".join(lines)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:  # pragma: no cover
        sys.exit(130)
