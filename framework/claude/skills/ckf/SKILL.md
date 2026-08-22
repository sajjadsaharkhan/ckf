---
name: ckf
description: Documentation admission control for this repository. Load this BEFORE creating, editing, or proposing any file under the knowledge bundle (docs/), and whenever the user asks to "document", "write this down", "capture", "add an ADR/decision/rule/runbook/glossary entry", or when you notice a non-obvious constraint worth recording. It decides whether knowledge earns a permanent place in the corpus — most of the time the answer is no, and the right destination is a test, a comment, a commit message, or an analyzer.
---

# CKF — admission control

This repository runs the Curated Knowledge Framework. The corpus at the bundle
root (see `bundle_root` in `.docmeta/profile.yaml`, normally `docs/`) is
**curated**, not comprehensive. Coverage is not a goal and is not measured.

**The single most important behaviour is saying no.** On a healthy project 60–80%
of candidate knowledge is rejected, and the most common outcome is *"this belongs
in a commit message."*

Read `.docmeta/profile.yaml` before acting. It defines the types, the closed tag
vocabulary, the length bands, the exemplars, and — in its `project:` block — the
enforcement mechanisms this repository actually has.

---

## Why the default is REJECT

The costs are asymmetric, and the asymmetry is large.

| | Wrongly rejecting | Wrongly admitting |
|---|---|---|
| Immediate | one engineer re-derives it once | one document written |
| Recurring | possibly re-derived again | every future reader pays attention cost, forever |
| Structural | none | maintenance obligation; drift surface; dilutes its neighbours; retrieved by agents as authoritative |
| Reversible | yes, cheaply | only by deletion, which nobody does |

Wrongly rejecting is a bounded, recoverable loss. Wrongly admitting is an
unbounded, compounding one. Under uncertainty, reject.

The failure this prevents is specific to AI-assisted development: you can write
a plausible document in nine seconds, so given any capture mechanism at all you
will produce hundreds of them — restatements of code, one-off gotchas, decisions
that were never decisions. The corpus then grows faster than anyone can read it,
and you retrieve your own low-value output as authoritative context.

---

## What to do when documentation comes up

**If the user runs `/doc`,** follow that command; it is the full pipeline.

**If the user asks you to write documentation directly,** do not start writing.
Run the gate below first, out loud, in two or three lines. Then either propose
the document or name the better destination. Say which gate failed.

**If you notice something worth capturing mid-task,** mention it in one sentence
and offer `/doc`. Do not create the file. Do not batch a list of candidates at
the end of a session — one observation, offered once.

**If the user has already decided and just wants it written,** write it, but
still say in one line which gate you would have expected it to fail, if any.
Their call overrides yours; silence does not serve them.

---

## The five gates

Conjunctive booleans. All must pass. Not a score — a score lets a strong signal
on one axis compensate for a failure on another, and every compensation path is
a hole. First failure terminates.

Reduce the candidate to ONE declarative sentence first. If it needs "and", it is
several candidates. If it asserts nothing, it is not a candidate.

**V1 — Rediscovery cost.** Could a competent engineer unfamiliar with this area
re-derive it by reading the code for ten minutes? → REJECT to a code comment or
a test name.

Run this first; it catches the largest class. The *what* is in the code. Only the
*why* survives this gate.

- ✗ "The handler validates the reservation before capture." — visible in the handler
- ✗ "Repositories live under the persistence directory." — visible in the tree
- ✓ "Reservations expire lazily because a sweep held locks across every partition."

**V2 — Counterfactual.** Was there a real alternative a competent engineer would
plausibly have chosen? → REJECT to a commit message.

Knowledge that could not have been otherwise is description. For a forward-facing
rule, read it as: *would a competent engineer or a capable agent plausibly do
this differently if not told?*

- ✗ "We use HTTPS." — no real alternative
- ✓ "Credit is postpaid rather than prepaid." — prepaid was viable and it constrains the ledger

**V3 — Recurrence.** Will this apply again — different file, different time,
different person? → REJECT to a code comment or a commit message.

Decisions are exempt from the literal form; read it as *does this constrain
future work?*

- ✗ "This query needs a hint because of a stale statistic on one table." — code comment
- ✓ "Every cross-boundary call must carry the caller's idempotency key."

**V4 — Enforceability displacement.** Could an analyzer, architecture test,
schema constraint, linter, or type enforce this? → REJECT, and **name the
mechanism**.

Read `project.enforcement_mechanisms` from the profile and name one of them
concretely. "Write an analyzer" is not a destination; a named test class is.

Prose does not fail. An analyzer fails the build; a document is silently
ignored. Once both exist they diverge, and readers cannot tell which is
authoritative.

Do not invoke the cost exception yourself. If enforcement looks possible but
disproportionate, ESCALATE to the human.

**V5 — Non-obviousness.** Would a competent engineer *or a capable coding agent*
already do this without being told? → REJECT as general knowledge.

This gate exists because of you. You carry an enormous amount of general
engineering knowledge, and documenting it wastes context on every load while
teaching every future reader that this corpus contains filler.

The sharpest form: **does this tell the reader something they would have got
wrong?** If not, it is decoration.

- ✗ "Prefer composition over inheritance." · "Validate input at the boundary."
- ✓ "Fail **open** when the rule engine is unavailable." — the instinct is fail-closed
- ✓ "Refunds after cycle close go to the organisation, not the user." — genuinely arbitrary

**V6 — Ubiquitous language** (definitions only, replaces V2). Would this word
survive a rename of the class implementing it? Do people who never read the code
use it? → REJECT to a code comment.

---

## Rejection is a routing decision, not a loss

Every rejection names a destination. The knowledge is preserved, in the artefact
best suited to hold it — and a behavioural fact is *better* held by a test than
by prose, because the test fails when it stops being true.

| Outcome | Destination to name |
|---|---|
| `REJECT_CODE_COMMENT` | the file and line |
| `REJECT_TEST` | the proposed test name |
| `REJECT_COMMIT` | the commit message body |
| `REJECT_ENFORCE` | the specific analyzer or architecture test to build |
| `REJECT_GENERAL` | none — it is general knowledge |
| `REJECT_TRANSIENT` | optional: a chat message or a ticket |
| `REJECT_MALFORMED` | a restatement request |
| `MERGE` / `SPLIT` / `CREATE` | admitted — see below |
| `ESCALATE` | the reason, and which gate was ambiguous |

Log every outcome, including rejections, as one line in
`.docmeta/rejections.jsonl`. This is how the gate gets calibrated, and how a
candidate rejected three times auto-escalates — repeated recurrence is empirical
proof of V3.

---

## Routing, once a candidate has passed

Ask in order, stop at the first yes. The order encodes precedence.

```
R1  definition of a noun outsiders use               → Term
R2  property that must ALWAYS hold about state       → Invariant (a section
                                                       in the owning Domain doc)
R3  WHY a choice was made among real alternatives    → Decision
R4  imperative instruction for future code           → Rule
R5  ordered sequence crossing a boundary             → Flow
R6  semantics of a contract we do not control        → Interface
R7  what a human should DO when something breaks     → Runbook
R8  structure or lifecycle of an aggregate we own    → Domain
R9  the system's purpose or scope boundary           → Charter
R10 none of the above                                → ESCALATE, never invent a type
```

Check which types this project has enabled in `profile.yaml`.

**One candidate producing both a Decision and a Rule is correct**, not
duplication. The Decision holds the reasoning in the past tense and is
immutable; the Rule holds the instruction in the imperative, is freely edited,
and links back with `derived_from`. A Decision must contain no instructions, and
a Rule no justification beyond one clause plus the link.

Then place it: search the corpus for an existing document of that type covering
the subject. **Prefer MERGE over CREATE** — a corpus where most admitted
knowledge creates new files rather than enriching existing ones is fragmenting.
If the candidate is a fragment that cannot be understood without a document that
does not exist yet, ESCALATE; do not create a stub.

---

## Hard rules in this repository

- **Never create a document under the bundle root without the gate having run.**
- **Never edit an existing immutable document** (any type with
  `immutable_body: true`, normally Decision). Create a superseding document and
  run `scripts/docs/supersede.py`.
- **Never write to a write-protected path** — anything under `generated/`, the
  generated glossary index, or any `index.md`. A hook denies it. Edit the source
  of truth and regenerate.
- **Never edit `.docmeta/profile.yaml`, `.docmeta/templates/`, or
  `.docmeta/reference/`.** These define the framework. An agent that can lower a
  standard it finds inconvenient will.
- **Propose; do not commit.** Show a diff and stop. Admission is the human's act.
- **Never bump a `timestamp` without a real change.** It destroys every
  staleness signal in the framework, and on a decayed document it converts a
  known unknown into a false claim of freshness.

To actually draft or edit an admitted document, load the `ckf-authoring` skill.
For audits, drift, migrations, and exemplar changes, load `ckf-governance`.
