# 15 — Drift Detection

## What drift is, and why it is separate from validation

Validation asks: *is this document well-formed?* Drift asks: *is this document still true?*

A perfectly valid document can be completely wrong. Validation is a property of the file; drift is a property of the relationship between the file and the world. They are separate scripts, separate severities, and — critically — **drift never blocks a commit**. Blocking a code change because a document is stale punishes the person fixing the code for a state they did not create, and it is not mechanically resolvable: the correct fix might be a `/doc` session, a supersession, or a deletion.

`scripts/docs/drift.py` produces a report. Humans and `/doc-audit` act on it.

---

## The ten drift classes

| ID | Class | Detection | Severity | Owner |
|---|---|---|---|---|
| D1 | Referenced path deleted | `code`/`verified_by` path missing at HEAD | **P1** | doc `owner` or last editor |
| D2 | Test deleted or renamed | `verified_by` file exists, `::Method` absent | **P1** | last editor |
| D3 | Code changed, doc did not | last commit to any `code` path newer than `timestamp` by > `stale_warn_days` | P2 | last editor |
| D4 | Generated artefact mismatch | regeneration produces a diff | **P1** | CI, automatic |
| D5 | Superseded parent | `derived_from` targets a Decision now `superseded` | P2 | doc `owner` |
| D6 | Interface decay | `timestamp` older than `decay_days` (90) | P2 | `owner` |
| D7 | Runbook decay | `timestamp` older than `decay_days` (90) | P2 | `owner` |
| D8 | Orphan Term | zero `mentioned_by`, and the term string absent from `src/` | P3 | audit |
| D9 | Vocabulary drift | a Term's synonym appears in `src/` more often than the Term itself | P3 | audit |
| D10 | Invariant unverified | `INV-*` whose `verified_by` test does not assert anything matching | P2 | last editor |

### Severity, and what each means operationally

**P1 — the document is provably wrong.** A path it names does not exist. Not "possibly stale" — the claim is false right now. Appears at the top of the `SessionStart` brief, fails the advisory CI job, and is the only class that produces a per-document alert.

**P2 — the document is probably stale.** A signal, not proof. Code moved and the document did not; the parent decision was reversed. Weekly report.

**P3 — the corpus is drifting.** Vocabulary and usage patterns diverging from what is documented. Monthly, and usually actioned in batches.

### Why D3 is P2 and not P1

D3 fires whenever code changes and a document does not — which includes every refactor, rename, and formatting pass. Making it P1 produces a flood, and a flood of P1s means nobody reads P1s.

Two refinements keep the signal usable. The comparison is against `timestamp`, which is bumped only on *significant* change ([11-document-lifecycle.md](11-document-lifecycle.md#the-merge-lifecycle)), so cosmetic doc edits do not reset the clock. And the threshold is per-type from `decay_days`, so an Interface (90 days) is more sensitive than a Domain document (365).

### D9 in detail — the drift class that is easy to miss

A Term exists, is correct, and is quietly being replaced in the codebase by a synonym.

```python
def d9_vocabulary_drift(term, src_index):
    canonical = count_occurrences(term.title, src_index)
    for synonym in probable_synonyms(term):     # from `related` + stemming
        if count_occurrences(synonym, src_index) > canonical * 1.5:
            yield Drift("D9", P3, term.path,
                f"'{synonym}' appears {n} times in src/ vs "
                f"'{term.title}' {canonical}. Either the code is wrong "
                f"or the Term is.")
```

The message is deliberately even-handed. Vocabulary drift is often the *code* being wrong, and phrasing it as "the document is stale" trains people to fix the wrong artefact.

---

## Where drift is reported

| Channel | Content | Blocking |
|---|---|---|
| `SessionStart` hook | Top 5 P1+P2 affecting documents relevant to the working directory | No |
| `PostToolUse` on `src/**` | Nothing — deliberately silent | No |
| `Stop` agent hook | Possible *new* undocumented knowledge (not drift in existing docs) | No |
| CI advisory job | Full report; P1 count in the job summary | No (`allow_failure: true`) |
| CI blocking job | **D4 only** — generated mismatch | **Yes** |
| `/doc-audit` | Everything, grouped by severity, with owners | No |
| Weekly scheduled CI | Opens/updates one issue with the P1 and P2 list | No |

**D4 is the sole blocking drift class**, and only because it is not really drift — it is a build artefact out of sync with its source, deterministically detectable and fixed by running one command.

The `PostToolUse` silence on `src/**` is deliberate. Interrupting an agent mid-implementation with "by the way, a document is stale" derails the task for information that is not actionable in that moment. Tracked silently; surfaced at `Stop`.

---

## Remediation

Each class has one default action. `/doc-audit` proposes it; a human confirms.

| Class | Default remediation |
|---|---|
| D1 | Update `code`/`verified_by`, **or** delete the document if the thing it describes is gone |
| D2 | Update the `::Method` reference, or write the missing test |
| D3 | Read the diff; either bump `timestamp` after confirming the document still holds, or `/doc` the change |
| D4 | `make docs` and commit |
| D5 | Review the derived document against the new Decision; update or deprecate |
| D6/D7 | Verify the procedure or contract still works, then bump `timestamp`. **Bumping without verifying is worse than leaving it stale** — it converts a known-unknown into a false claim of freshness |
| D8 | Propose archival |
| D9 | Decide which is correct — the code or the Term — and fix that one |
| D10 | Strengthen the test, or state in the body why the invariant is not mechanically testable |

The D6/D7 note is the important one. The temptation with a decay warning is to bump the timestamp to silence it. That is the single most corrosive action available in this framework: it destroys the only signal that a runbook might not work, and the discovery then happens at 3am. `/doc-audit` reports "timestamp bumped with no body change on a decayed document" as its own finding.

---

## `drift.py`

```
python scripts/docs/drift.py [--severity p1|p2|p3]
                             [--brief --max N]        # SessionStart
                             [--format text|json]
                             [--scope <path>]         # limit to a subtree
                             [--owner <name>]
```

Inputs: `docs/**`, `profile.yaml`, git history, the source tree, and the test tree. No network, no LLM. Fully deterministic and reproducible — which is what makes it safe to put in front of an agent at session start.

```
P1  docs/flows/authorize-spend.md
    D1  code path src/Spend/Handlers/AuthorizeSpendHandler.cs does not exist
    fix: update `code`, or delete this Flow if the sequence was removed

P2  docs/interfaces/paypal.md
    D6  timestamp 2026-04-02, decay 90d, 137 days old
    fix: verify the contract still holds, THEN bump timestamp
    owner: sajjad

P2  docs/rules/lifecycle.md
    D5  derived_from ADR-0003, superseded by ADR-0011 on 2026-07-14
    fix: review this Rule against ADR-0011
```

---

## What drift detection cannot do

Stated plainly, because a detector that appears complete is more dangerous than one with known gaps.

**It cannot tell whether prose is still true.** D3 tells you code changed near a document. It cannot tell you whether the change invalidated the document's claim. That judgment is human, always. The framework's answer is not better detection — it is `verified_by`, which makes claims fail on their own.

**It cannot detect a Decision that was silently reversed in code.** If someone implements optimistic concurrency despite ADR-0004 choosing pessimistic, no drift class fires: the paths still exist, the timestamps are fine. Detecting this requires understanding intent, and the only real defence is the `Stop` agent hook noticing a contradiction — which it will miss most of the time. **This is the framework's largest acknowledged blind spot**, recorded in [20-design-review.md](20-design-review.md#r2--silently-reversed-decisions).

**It cannot detect knowledge that was never captured.** A drift detector inspects what exists. The `Stop` agent hook covers a narrow slice of this (four closed questions) and is deliberately narrow — an open-ended "is anything undocumented?" fires constantly and gets disabled within a week.
