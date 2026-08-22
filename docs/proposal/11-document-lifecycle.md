# 11 — Document Lifecycle

## The workflow, and what changed from the naive version

The obvious pipeline is *observe → candidate → admit → route → search → granularity → draft → homogeneity → OKF validate → human review → commit → index → relationship validate*. Three changes make it actually work:

1. **Existing-document search moves before granularity analysis and is given real weight.** In the naive ordering, search is a formality after the type is fixed. In practice it is where MERGE is discovered, and MERGE should outnumber CREATE. A weak search step is the single biggest cause of fragmentation.
2. **Review happens twice, in different contexts.** The drafting agent reviews its own work (cheap, catches mechanics) and a fresh-context subagent reviews it cold (catches what the drafting context makes invisible). One review is not enough, and two reviews in the same context are the same review.
3. **Index and graph regeneration is not a lifecycle stage.** It is a build step run by CI and diffed. Making it a stage means it gets skipped.

---

## Stages

### 0 — Observe

A candidate surfaces: a human notices something during a session, an agent hits a non-obvious constraint, a `Stop` hook flags a possible gap, or `/doc-audit` reports a hole.

**Nothing is written.** The output is a sentence.

*Claude:* may surface candidates. *Human:* may invoke `/doc`. *Hook:* may suggest via `additionalContext`, never acts.

### 1 — Candidate normalisation

Reduce to one declarative sentence ([02-knowledge-admission.md](02-knowledge-admission.md#the-candidate-statement)). If it will not reduce, it is several candidates or it is not a claim.

*Claude:* normalises. *Human:* confirms the restatement is what they meant.

### 2 — Prior-art check

`/doc` greps `.docmeta/rejections.jsonl` for a similar candidate. If a matching prior verdict exists, report it before doing anything else.

- Previously **rejected once or twice** → report the verdict and gate; the human decides whether circumstances changed.
- Previously **rejected three times** → auto-`ESCALATE`. Repeated recurrence is empirical proof of V3, and the threshold was wrong.
- Previously **admitted** → this is a MERGE candidate, not a new document.

*Claude:* greps and reports. *Human:* decides on override.

### 3 — Value Gate

The five mandatory tests, in order, each with a verdict line. First failure terminates.

Roughly 70% of candidates end here with a REJECT and a named destination.

*Claude:* runs the gates and reports each verdict with reasoning. *Human:* may override a rejection — recorded as `actor: human, override: true` in the log, which is how gate calibration errors become visible.

### 4 — Routing

R1–R9 ([03-routing.md](03-routing.md)). Deterministic. Terminates in one type or `ESCALATE`.

*Claude:* routes. *Human:* only on ESCALATE.

### 5 — Existing-document search

Three passes, cheapest first:

1. Tag match — documents of the target type sharing the candidate's context tag.
2. Description grep — the candidate's content nouns against `description` fields.
3. Semantic scan — read the type's `index.md` descriptions and judge coverage.

Output is one of: covering document found (→ MERGE), adjacent document found (→ granularity analysis), nothing found (→ CREATE), or the candidate is a fragment of a document that does not exist (→ ESCALATE, do not create a stub).

*Claude:* searches, reports what it found and what it looked at. The "what it looked at" matters — a search that reports nothing without showing its work is usually a search that did not happen.

### 6 — Granularity analysis

Apply S1–S7 and M1–M6 ([09-granularity.md](09-granularity.md)) to decide CREATE / MERGE / SPLIT. If MERGE into a document that would then hold two claim-sets, the outcome is SPLIT of the *existing* document — a real and healthy outcome that agents will not propose unless told to.

*Claude:* analyses mechanically. *Subagent:* judgment triggers deferred to stage 9.

### 7 — Draft

Copy `.docmeta/templates/<type>.md`. Fill frontmatter first — writing a conjunction-free `description` before any body forces the granularity decision at the cheapest moment. Then the body, following the exemplar's structure.

*Claude:* drafts. *Human:* not yet involved.

### 8 — Self-validation

Run `validate.py` on the draft and the homogeneity report (H1–H4). Fix every ERROR. Iterate until clean.

*Claude:* iterates. *PostToolUse hook:* runs the validator on each write and surfaces failures immediately.

### 9 — Fresh-context review

Spawn `doc-reviewer` ([13-hooks-and-agents.md](13-hooks-and-agents.md#the-doc-reviewer-subagent)) with the draft, the exemplar, and `profile.yaml` — **not** the session that produced it.

Checks the judgment dimensions (H5–H7, S4–S6, M1, M5) and, most importantly, **re-runs the Value Gate cold**. An author who just spent twenty minutes on a document is the worst judge of whether it should exist; a reviewer that never saw the reasoning is a good one.

*Subagent:* verdict + comments. *Claude:* relays without arguing with it.

### 10 — Human approval

The human sees: the candidate, the five gate verdicts, the routing decision, the search results, the draft diff, the homogeneity report, and the subagent verdict.

The human decides. **This is the only stage that can admit a document.** ([P8](01-principles.md#p8--agents-propose-humans-admit))

### 11 — Commit

Document written, `docs/log.md` appended, `rejections.jsonl` appended with the final outcome.

Constraint: a documentation commit either accompanies the code change it describes or is standalone. Never batch several unrelated document admissions into one commit — it makes the `derived_from` and drift history unreadable.

### 12 — Build-time regeneration

CI runs `genindex.py`, regenerating category indexes, the glossary, the invariant register, and the graph, then diffs. Non-empty diff → the build fails and the developer commits the regenerated output.

Not a human stage. Not an agent stage. A build step.

### 13 — CI gate

Full validator over the whole bundle, plus drift detection. ERROR fails the build.

---

## Responsibility matrix

| Stage | Human | Claude | Command | Hook | Subagent | CI |
|---|---|---|---|---|---|---|
| 0 Observe | trigger | surface | — | suggest | — | suggest |
| 1 Normalise | confirm | do | `/doc` | — | — | — |
| 2 Prior art | decide override | do | `/doc` | — | — | — |
| 3 Value Gate | override only | do | `/doc` | — | — | — |
| 4 Routing | ESCALATE only | do | `/doc` | — | — | — |
| 5 Search | — | do | `/doc` | — | — | — |
| 6 Granularity | — | mechanical | `/doc` | — | judgment | audit |
| 7 Draft | — | do | `/doc` | — | — | — |
| 8 Self-validate | — | iterate | — | PostToolUse | — | — |
| 9 Fresh review | read | relay | `/doc-review` | Stop | **do** | — |
| 10 **Approve** | **do** | — | — | — | — | — |
| 11 Commit | do | prepare | — | PreToolUse guards | — | — |
| 12 Regenerate | — | — | — | — | — | **do** |
| 13 Gate | fix | — | — | — | — | **do** |

Two rows carry the weight. **Row 10** is the only admission point, and it belongs to a person. **Row 13** is the only unconditional enforcement, and it belongs to a machine. Everything between is negotiable; those two are not.

---

## Lifecycle states

`status` transitions. Every transition except the first is human-initiated.

```
        (admission)
             │
             ▼
   draft ──────────► active ──────────► deprecated ──────► (archived)
     │                 │                                        ▲
     │                 └──────► superseded ─────────────────────┘
     │                            (Decisions only, via supersede.py)
     ▼
  (discarded — no artefact remains)
```

| State | Meaning | Validator | Indexes | Agent loads it |
|---|---|---|---|---|
| `draft` | Proposed, not approved | Structure only; relationships exempt | No | No |
| `active` | Admitted | Full | Yes | Yes |
| `deprecated` | Still true, no longer the guidance | Full, relaxed decay | Yes, marked | Rules: **no** |
| `superseded` | Replaced by a named Decision | Immutability only | Yes, marked | No |

**`draft` should be rare and short-lived.** It exists for the case where a human wants to think overnight. A draft older than fourteen days is flagged by `/doc-audit` — stale drafts are the beginning of a parallel unreviewed corpus.

**`deprecated` Rules stop loading.** This matters more than it sounds: a deprecated Rule that still auto-loads keeps instructing the agent. `genindex.py` strips deprecated Rules from the symlinked set, and the validator errors if a deprecated Rule still carries `paths`.

**Archival.** After two quarters in `deprecated`, `/doc-audit` proposes deletion. Deleted, not moved to an `archive/` directory — git holds the history, and an archive directory is a place documents go to be found by search and mistaken for current guidance. Decisions are never deleted; superseded is their terminal state.

---

## The MERGE lifecycle

Editing an existing document is the common case and has a shorter path: stages 0–6, then edit, then stage 8, then a **lightweight** stage 9 (the subagent sees only the diff and asks one question — does this addition give the document a second claim-set?), then human approval.

Two constraints:

- **`timestamp` is bumped only for a significant change.** Adding a rule bullet is significant. Fixing a typo is not. Bumping on typos destroys every staleness signal in the framework, since drift detection compares document timestamps to code commit dates.
- **A merge that pushes the document out of its length band triggers a granularity re-check** before approval, not after.
