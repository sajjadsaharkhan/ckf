# 17 — Quality Governance

## The question this answers

Not "is our documentation good?" — unanswerable — but:

> **Is the documentation system getting worse?**

That is a question about trends, and trends are measurable. Every metric below has a threshold, a direction, and a named action. A metric with no action attached is dashboard decoration and is not included.

---

## The seven health metrics

Computed by `scripts/docs/audit.py`, surfaced by `/doc-audit`, written to `.docmeta/reports/health.json`.

### M1 — Admission rejection rate

**Definition.** REJECT outcomes ÷ total `/doc` invocations, last 30.
**Healthy.** 0.50–0.85.
**Direction of concern.** Falling.

Below 0.50, the gate is leaking — either people have learned to pre-filter and only bring winners (benign, and visible as a low absolute invocation count), or the gates are being applied loosely (harmful). Distinguish by checking the per-gate distribution: a healthy gate has V1 and V5 doing most of the work.

Above 0.85 with a falling invocation count means people have stopped bringing candidates because the answer is always no. That is the failure mode where the framework technically works and has become irrelevant.

**Action if breached.** Read the last ten admitted documents and ask which two you would now reject. That number is the calibration signal; the metric only tells you when to look.

### M2 — Corpus growth vs code growth

**Definition.** Documents added per month ÷ thousands of lines of source changed per month.
**Healthy.** Stable or falling after the first six months.
**Direction of concern.** Rising.

Documentation should grow *sublinearly* with code. Early on, a project documents its foundational decisions and the ratio is high. As the architecture settles, most new code is an application of existing decisions and needs no new documents. A ratio that keeps rising means new code is generating new decisions, which means the architecture is not settling — a signal about the system, not just the docs.

### M3 — Fragmentation ratio

**Definition.** CREATE ÷ MERGE over the last 30 admissions.
**Healthy.** Below 1.0.
**Direction of concern.** Rising.

Most admitted knowledge should deepen an existing document. Above 1.0 the corpus is spreading rather than deepening. The usual cause is not a taxonomy problem — it is that stage 5 of `/doc` (existing-document search) is failing to find relevant documents, which is a search quality problem and is fixed by improving `description` fields.

Paired with **mean typed-edge degree** (healthy: 2–4). Rising document count with falling degree is the definitive fragmentation signature.

### M4 — Staleness distribution

**Definition.** Share of active documents past their type's `decay_days`.
**Healthy.** Below 0.15.
**Direction of concern.** Rising, and — more importantly — *concentration*.

The distribution matters more than the mean. 15% stale spread evenly is maintenance debt. 15% concentrated in `operations/` means the runbooks are abandoned, which is an operational risk, not a documentation one.

**Sub-metric: bump-without-change rate.** Documents whose `timestamp` advanced with no body diff, on a document that was decayed. This is the corrosive pattern from [15-drift-detection.md](15-drift-detection.md#remediation) — silencing a decay warning without verifying anything. It should be near zero, and a nonzero value is worth naming a person about.

### M5 — Enforcement debt

**Definition.** `REJECT_ENFORCE` outcomes whose named analyzer or architecture test does not yet exist.
**Healthy.** Below 5, and falling.
**Direction of concern.** Rising.

This is the metric that keeps [P4](01-principles.md#p4--executable-enforcement-displaces-prose) honest. "Reject — an analyzer should enforce this" is a legitimate outcome only if the analyzer gets built. If it does not, V4 has quietly become a way to *discard* knowledge while feeling principled about it, and the corpus is missing rules it should have.

**Action if breached.** Either build the backlog, or revisit those rejections and admit the ones whose enforcement is genuinely disproportionate — using the `enforcement` field to record why.

### M6 — Agent authorship share

**Definition.** Documents with `authored_by: agent` ÷ total.
**Healthy.** No target. Watch the trend and the review evidence.
**Direction of concern.** Rising *together with* falling review time.

Agent-drafted documentation is not a problem. Agent-drafted documentation that nobody reads carefully is. The signal to watch is the pair: if agent authorship rises while the fresh-context reviewer's `ACCEPT` rate approaches 100%, review has become a rubber stamp.

A `doc-reviewer` that never rejects is not a working reviewer.

### M7 — Baseline size

**Definition.** Violations suppressed by `--baseline` ([14-validation.md](14-validation.md#grandfathering)).
**Healthy.** Monotonically falling; zero within two quarters of adoption.
**Direction of concern.** Flat.

A flat baseline is a disabled gate wearing a disguise. Report it every week until it reaches zero.

---

## Audit cadence

| Cadence | Mechanism | Scope | Output |
|---|---|---|---|
| Per commit | CI blocking job | Validation ERRORs, D4, regeneration diff | Pass/fail |
| Per PR | `/doc-review` + CI advisory | Changed documents, cold review | PR comments |
| Weekly | Scheduled CI → issue | M1–M7, drift P1/P2 | One issue, updated in place |
| Monthly | `/doc-audit` with a human | Full report, one recommended action | A decision |
| Quarterly | Exemplar review + calibration | Exemplar fitness, gate calibration, deprecation sweep | Profile changes |

**The weekly issue is updated, not recreated.** A new issue every week trains people to close them unread. One long-lived issue whose content changes is read, because its history shows whether things are improving.

**The monthly audit ends with one action, not a list** ([12-commands.md](12-commands.md#doc-audit)). A twelve-item report produces zero actions.

---

## The quarterly calibration ritual

The one governance activity that cannot be automated, and the most important one.

1. **Read the last ten admitted documents.** How many would you now reject? Zero means the gate is too tight — you are rejecting things you should keep. Three or more means it is too loose. One or two is calibrated.
2. **Read the last twenty rejections.** How many do you now wish you had? Any candidate rejected twice is a threshold error; any rejected three times has already auto-escalated.
3. **Check the enforcement backlog (M5).** Build or admit.
4. **Review exemplars.** Does a better document exist for any category? Confirm or decline the tool's proposal.
5. **Sweep deprecations.** Anything deprecated for two quarters gets deleted.

Steps 1 and 2 are the entire calibration mechanism. Everything else in this framework is machinery that operates *at* a threshold; only this decides *where* the threshold is. It takes about an hour and it is the highest-leverage hour in the quarter.

---

## Deprecation and archival

**Deprecating.** Set `status: deprecated`, add one line under a `## Deprecated` heading stating what replaced it or why it no longer applies, bump `timestamp`. For a Rule, `genindex.py` removes it from the auto-loaded set — a deprecated Rule that still loads keeps instructing the agent, which is the worst of all outcomes.

**Archiving.** After two quarters deprecated, `/doc-audit` proposes deletion. A human confirms and it is **deleted**, not moved.

No `archive/` directory. Archived documents in a searchable tree are found by grep and by agents, and are mistaken for current guidance. Git has the history; anyone who needs a deleted document can find it, and the effort of doing so is a useful signal that they probably do not need it.

**Decisions are never deleted.** `superseded` is their terminal state. A superseded Decision is still the correct record of what was decided and why, and deleting it destroys the reasoning that the superseding Decision responds to.

---

## Failure modes this governance is designed to catch

Stated as symptoms, since that is how they present.

| Symptom | Metric | Underlying cause |
|---|---|---|
| "Nobody reads the docs" | M2 rising, M3 rising | Corpus flooded; signal diluted |
| "The docs are always wrong" | M4 rising | No `verified_by` discipline; timestamps bumped without verification |
| "We keep having the same argument" | M1 too high | Gate rejecting things that should be Decisions |
| "The agent ignores our conventions" | Rule count high, M6 rising | Rules too long, too many, or not path-scoped |
| "Every PR has doc changes and none are reviewed" | M6 rising, reviewer ACCEPT ≈ 100% | Review is a rubber stamp |
| "CI documentation checks are always red" | M7 flat | Baseline never shrank; gate effectively off |
| "We documented it but it still happened" | M5 rising | The knowledge needed enforcement, not prose |

The last row is the most important and the least obvious. When a documented rule is violated in production, the correct response is usually not "write it more clearly." It is "this needed to be an analyzer" — which means the V4 gate was applied wrongly, and the fix is to build the enforcement and *delete the document*.
