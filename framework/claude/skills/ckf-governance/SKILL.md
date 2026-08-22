---
name: ckf-governance
description: Maintaining the CKF knowledge corpus over time — health metrics, drift remediation, deprecation and archival, changing the profile, running migrations, and replacing exemplars. Load when asked about documentation health or staleness, when a validator rule needs changing, when the profile or the type set must change, or when a decision is being superseded.
---

# CKF — governance

The question governance answers is not "is our documentation good?" — that is
unanswerable — but **"is the documentation system getting worse?"** That is a
question about trends, and trends are measurable.

```bash
python scripts/docs/audit.py                  # health metrics + one recommendation
python scripts/docs/drift.py --severity p2    # is it still true?
python scripts/docs/validate.py --all         # is it well-formed?
python scripts/docs/migrate.py --list         # migration status
```

Validation asks whether a document is well-formed. Drift asks whether it is
still true. A perfectly valid document can be completely wrong.

---

## Drift never blocks

Blocking a code change because a document is stale punishes the person fixing
the code for a state they did not create, and it is not mechanically resolvable
— the right fix might be a `/doc` session, a supersession, or a deletion. Report
it; do not gate on it.

The one exception is the regeneration diff, which is not really drift: it is a
build artefact out of sync with its source, deterministically detectable and
fixed by one command.

### Remediation by class

| Class | What it means | Default action |
|---|---|---|
| D1 | a path the document names does not exist | update the anchor, or delete the document if the thing is gone |
| D2 | a named test is gone | update the reference, or write the missing test |
| D3 | code changed and the document did not | read the diff; confirm the document still holds and bump `timestamp`, or run `/doc` on what changed |
| D5 | the parent decision was superseded | review against the new decision; update or deprecate |
| D6 | past its decay period | verify the contract or procedure still works, **then** bump `timestamp` |
| D8 | a term nothing references and nothing uses | propose archival |
| D9 | a synonym is beating the canonical term in the source | decide which is wrong — code or glossary — and fix that one |
| D10 | the tests guarding a claim are older than the code | check the assertions still cover current behaviour |

**The D6 note is the important one.** The temptation with a decay warning is to
bump the timestamp to silence it. That is the single most corrosive action
available in this framework: it destroys the only signal that a runbook might
not work, and the discovery then happens at 3am. `audit.py` reports
timestamp-bumped-with-no-body-change as its own finding.

**D9 is even-handed on purpose.** Vocabulary drift is often the *code* being
wrong. Phrasing it as "the document is stale" trains people to fix the wrong
artefact.

---

## The seven health metrics

Each has a threshold, a direction of concern, and a named action. Read
`audit.py` output rather than recomputing.

- **M1 rejection rate** — healthy 0.50–0.85. Below: the gate is leaking; check
  the per-gate distribution, since a healthy gate has V1 and V5 doing most of
  the rejecting. High with falling volume: people have stopped bringing
  candidates because the answer is always no, and the framework has become
  irrelevant while technically working.
- **M2 corpus size** — should grow sublinearly with code. Past 200 the gate is
  leaking; under 25 after six months either the gate is too tight or nobody is
  using `/doc`.
- **M3 fragmentation** — CREATE:MERGE below 1.0, mean typed-edge degree 2–4.
  Rising count with falling degree is the definitive signature. The cause is
  almost never the taxonomy; it is that the existing-document search is failing,
  which is fixed by improving `description` fields.
- **M4 staleness** — below 0.15, and watch *concentration*. Stale spread evenly
  is maintenance debt; stale concentrated in one directory is an abandoned
  category and an operational risk.
- **M5 enforcement debt** — named-but-unbuilt analyzers, below 5 and falling.
  This keeps gate V4 honest. A growing gap means V4 has become a way to
  *discard* knowledge while feeling principled about it.
- **M6 agent authorship share** — no target. Watch it rising *together with* the
  reviewer's ACCEPT rate approaching 100%. A `doc-reviewer` that never rejects
  is not a working reviewer.
- **M7 baseline size** — must fall to zero. A flat baseline is a disabled gate
  wearing a disguise.

Also check `severity_overrides` and `disabled_rules` in the profile at every
audit. Quietly relaxing a threshold to make CI green is how a standard dies
invisibly.

---

## The quarterly calibration

The one governance activity that cannot be automated, and the most important.
Everything else in the framework operates *at* a threshold; only this decides
*where* the threshold sits.

1. **Read the last ten admitted documents.** How many would you now reject? Zero
   means the gate is too tight. Three or more means too loose. One or two is
   calibrated.
2. **Read the last twenty rejections.** How many do you now wish you had?
   Anything rejected twice is a threshold error; three times has already
   auto-escalated.
3. **Check the enforcement backlog.** Build it, or admit those candidates with
   an `enforcement` field recording why enforcement was disproportionate.
4. **Review exemplars.** Propose replacements; a human confirms each.
5. **Sweep deprecations.** Anything deprecated for two quarters gets deleted.

Steps 1 and 2 *are* the calibration mechanism. It takes about an hour and it is
the highest-leverage hour in the quarter. If it is not in a calendar it will not
happen, and the framework will run at whatever calibration it was born with.

---

## Superseding a decision

```bash
python scripts/docs/supersede.py --new ADR-0011 --supersedes ADR-0003
```

Author the `supersedes` edge in the new document first; the script materialises
only the inverse. It refuses if the target's body differs from HEAD, because an
immutable document that has already been edited needs a person to work out what
happened.

The output that matters is the last thing it prints: **every document derived
from what you just superseded.** Superseding a decision without reviewing what
was derived from it is how a corpus ends up instructing code to follow a policy
that was reversed eighteen months ago.

---

## Deprecation and archival

**Deprecate:** set `status: deprecated`, add one line saying what replaced it or
why it no longer applies, bump `timestamp`. For an auto-loaded type this matters
more than it sounds — a deprecated rule that still loads keeps instructing the
agent, which is the worst of all outcomes.

**Archive:** after two quarters deprecated, delete it. **Deleted, not moved.**
There is no archive directory, deliberately: archived documents in a searchable
tree get found by grep and by agents and are mistaken for current guidance. Git
holds the history, and the effort of retrieving it is a useful signal that you
probably do not need it.

Immutable types are never deleted. `superseded` is their terminal state, and the
superseding document responds to reasoning that would be destroyed.

---

## Changing the profile

The profile is the framework. Every rule reads its parameters from it, which is
why the affected set of any change is computed rather than discovered:

```
affected = validate(corpus, new_profile) − validate(corpus, old_profile)
```

Version it semantically:

- **patch** — wording, a new tag *value*, threshold tuning. No migration.
- **minor** — a new optional field, a new type, a relaxed constraint. Migration
  required, auto-applicable.
- **major** — a new required field, a renamed field, a removed type, a tightened
  constraint. Migration required, may need manual work.

`validate.py` errors if `profile_version` moved without a corresponding file in
`.docmeta/migrations/`. That is the framework validating its own change process.

A migration file declares four sections, all required: **Selector** (always a
validator expression, never prose), **Transform** (AUTO or MANUAL),
**Verification** (the command that proves completion), **Exempt** (deferred
documents, each with a reason and an owner).

**Classify MANUAL when uncertain.** An AUTO migration that guesses produces
confidently wrong metadata across the whole corpus in one commit, and the
wrongness is invisible because everything validates. Fifteen manual decisions
are cheap; fifteen wrong ones are not.

Rename a field in **two phases** — add the new one as optional and mark the old
deprecated, then make the new one required once the migration reports zero
remaining. A single-phase rename breaks every document at once, including on
branches in flight.

Changing a path convention is the most expensive category, because paths are
concept ids and every inbound link and typed relationship breaks. Use
`migrate.py --rewrite-links`. The cheapest path convention is the one you never
change.

### What evolution must not do

- Never change a rule without a migration. A silently tightened profile fails on
  documents nobody was told about, and the team's response is to weaken the rule
  again.
- Never let `Exempt` become permanent. An exemption without a reason and an owner
  is a fork of the standard.
- Never migrate more than one thing at a time. A migration that changes three
  fields cannot be partially rolled back and its diff is unreviewable.
- Never lower a standard to clear a backlog. Either the rule is wrong — remove
  it deliberately, with a rationale and a migration — or the corpus needs work.

---

## Replacing an exemplar

An exemplar is a **real, live document in the corpus**, not a template and not
a synthetic sample. It cannot be aspirational: if no document in a category is
good enough, that is information — fix a real document first, and it becomes the
exemplar.

A fresh CKF install points every type at a shipped reference exemplar
(`exemplar: reference:<type>`). Promoting a real document from this project is
usually the highest-leverage governance action available, because every
subsequent document in that category inherits the exemplar's qualities.

`audit.py` proposes replacements. **A human confirms every one**, because
replacing an exemplar silently re-baselines the whole category and can ratchet
standards in either direction without anyone deciding to.

Existing documents are **not** retro-flagged when an exemplar changes.
Retro-flagging fifty documents produces a backlog nobody clears, which trains
people to ignore the report. Convergence happens through normal editing.

An immutable type's exemplar can only be replaced, never improved. Expect it to
change more often than the others, and treat that as normal.

---

## Grandfathering an existing corpus

Adopting CKF against an existing corpus produces hundreds of violations at once.
Fixing them all before turning the gate on never finishes, because the corpus
keeps growing while you work.

```bash
python scripts/docs/validate.py --all --format json > .docmeta/baseline.json
python scripts/docs/validate.py --all --baseline .docmeta/baseline.json
```

New and edited documents meet the full standard; untouched ones are suppressed.
Track M7 weekly — it must fall. The adoption migration is complete when the
baseline reaches zero and the file is deleted.
