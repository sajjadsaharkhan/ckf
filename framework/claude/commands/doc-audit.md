---
description: Corpus health — gate calibration, drift, fragmentation, staleness
argument-hint: [--category <type>] [--since <date>]
allowed-tools: Read, Grep, Glob, Bash
---

Report on the health of the knowledge corpus. Worst news first.

Run the machinery, then interpret it. The scripts produce numbers; your job is
to say what they mean and what to do about it.

```bash
python scripts/docs/audit.py --format text --out .docmeta/reports/health.json
python scripts/docs/drift.py --severity p2
python scripts/docs/validate.py --all --severity warn
```

---

## 1. Gate calibration

From the audit output and `.docmeta/rejections.jsonl`.

- **Rejection rate** over the recent window. Below 0.50 → say prominently that
  the gate is leaking. Distinguish the two causes: people pre-filtering and only
  bringing winners (benign — visible as a low absolute invocation count) from
  gates being applied loosely (harmful). The per-gate distribution tells you
  which: a healthy gate has V1 and V5 doing most of the rejecting.
- **Per-gate failure distribution.** A gate that never fires is either redundant
  or is not being applied.
- **Routing override rate** (`--as=` uses). Above 0.20 → investigate.
- **Candidates rejected twice or more.** List them. These are threshold errors,
  and a third rejection auto-escalates.

## 2. Enforcement debt

Count `REJECT_ENFORCE` outcomes in the log. For each, check whether the named
analyzer or architecture test now exists in the repository. Report the gap.

A growing gap means gate V4 has quietly become a way to *discard* knowledge
while feeling principled about it, and the corpus is missing rules it should
have. The fix is to build the backlog, or to admit the ones whose enforcement is
genuinely disproportionate — recording why in the `enforcement` field.

## 3. Drift

Group by severity, P1 first. Name an owner for each. P1 means the document is
provably wrong right now, not that it might be stale.

Flag any document whose `timestamp` advanced with no body change while it was
past its decay period. That is the most corrosive available action: it silences
the only signal that a runbook might not work, and the discovery then happens at
3am.

## 4. Fragmentation

- CREATE:MERGE ratio (target below 1.0)
- mean typed-edge degree (target 2–4)
- rising document count with falling degree is the definitive signature

If fragmentation is rising, the cause is usually not the taxonomy. It is that
stage 5 of `/doc` — the existing-document search — is failing to find relevant
documents, which is a search-quality problem fixed by improving `description`
fields.

## 5. Staleness and lifecycle

- Documents past their type's `decay_days`
- Drafts older than the profile's `max_draft_days`
- Deprecated documents older than two quarters → propose deletion
- Terms with zero inbound references and no occurrence in the source → propose
  archival

Report the *distribution*, not just the mean. Stale spread evenly is maintenance
debt; stale concentrated in one directory is an abandoned category, which is an
operational risk rather than a documentation one.

## 6. Exemplar fitness

For each enabled type: is there a document that beats the current exemplar on
all four mechanical dimensions AND is more recent? Propose it.

**Do not change any exemplar.** A human confirms every replacement, because
replacing an exemplar silently re-baselines the whole category and can ratchet
standards in either direction without anyone deciding to.

Call out any type still pointing at a `reference:` exemplar. Those are CKF's
shipped examples, not this project's. Promoting a real document is usually the
highest-leverage action available.

## 7. Local adjustments

List every entry in `severity_overrides` and `disabled_rules` from
`profile.yaml`, and ask whether each is still wanted. Quietly relaxing a
threshold to make CI green is how a standard dies invisibly.

## 8. The one thing

End with a **single** recommended action for this week. Not a list. One thing.

A twelve-item health report gets skimmed and nothing happens. One recommendation
gets done.
