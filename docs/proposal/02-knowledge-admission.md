# 02 — Knowledge Admission

The Value Gate. This runs **before** any question about document type ([P2](01-principles.md#p2--value-before-routing)).

Input: a candidate — one piece of knowledge, stated in one or two sentences.
Output: exactly one outcome from the [outcomes table](#outcomes), with a named destination.

---

## The candidate statement

Before any test runs, the candidate must be reduced to a single declarative sentence. If it cannot be, it is not one candidate; split it and evaluate each part separately.

**Well-formed candidates**
- "Allocations expire lazily at read time rather than by a background sweep."
- "Money columns must be `decimal(18,0)`, because MySQL's bare `decimal` silently becomes `decimal(10,0)`."
- "An organisation can never spend beyond its guaranteed ceiling, even across concurrent baskets."

**Malformed candidates** (reject as malformed; ask for restatement)
- "How the credit system works." — not a claim.
- "We should think about locking." — not a claim.
- "Locking, idempotency, and refunds." — three candidates.

This step alone eliminates a large share of what people try to document, because a lot of intended documentation turns out to have no assertable content.

---

## The five mandatory tests

All five must pass. They are conjunctive booleans, **not a score** — see [Why not scoring](#why-not-scoring).

### V1 — Rediscovery Cost

> Could a competent engineer unfamiliar with this area re-derive this correctly by reading the code for ten minutes?

**If yes → REJECT.**

This is the highest-yield test and should be run first, because it eliminates the largest class of bad candidates: restatements of code.

| Candidate | Verdict |
|---|---|
| "The `AuthorizeSpendHandler` validates the allocation before capture." | FAIL — visible in the handler |
| "Repositories live under `src/*/Persistence`." | FAIL — visible in the tree |
| "Allocations expire lazily because a sweep would hold org-wide locks." | PASS — the *because* is not in the code |
| "The `direction` column exists because signed integers made the reconciliation query unindexable." | PASS — the code shows what, not why |

**Calibration note.** "Ten minutes" is deliberate. A five-minute bar admits too much; an hour admits almost anything in a complex system. If your codebase is unusually opaque, fix the codebase — do not lower the bar and document around it.

### V2 — Counterfactual

> Was there a real alternative that a competent engineer would plausibly have chosen instead?

**If no → REJECT.**

This test protects the Decision category specifically, but it applies to all candidates: knowledge that could not have been otherwise is not knowledge, it is description.

| Candidate | Verdict |
|---|---|
| "We use MySQL 8." | FAIL unless Postgres/SQL Server were genuinely evaluated and the reasons still constrain future work |
| "We use HTTPS." | FAIL — no real alternative |
| "Credit is postpaid rather than prepaid." | PASS — prepaid was viable and the choice constrains the ledger design |
| "Reservations live in Redis with TTL rather than in the ledger." | PASS — ledger-based reservation was the obvious alternative |

**The forward-looking form.** For a Rule rather than a Decision, restate as: *would a competent engineer or a capable agent plausibly do this differently if not told?* If everyone would naturally do it this way, there is nothing to say.

### V3 — Recurrence

> Will this apply again — in a different file, at a different time, to a different person?

**If no → REJECT.**

One-off knowledge belongs in the artefact local to its occurrence: a code comment, or a commit message.

| Candidate | Verdict |
|---|---|
| "This particular query needs a hint because of a stale statistic on one table." | FAIL — code comment |
| "We had to bump the timeout for the Friday migration." | FAIL — commit message |
| "Every cross-boundary call must carry the idempotency key." | PASS — recurs everywhere |

**The exception that matters.** Decisions are exempt from V3 in its literal form. A decision happens once by definition. For Decisions, read V3 as: *will this decision constrain future work?* If the decision is fully spent — it affected one migration and nothing downstream — it fails.

### V4 — Enforceability Displacement

> Could this be enforced by an analyzer, architecture test, schema constraint, linter, or type?

**If yes → REJECT, and name the enforcement to build.** ([P4](01-principles.md#p4--executable-enforcement-displaces-prose))

| Candidate | Displacement |
|---|---|
| "Controllers must return `ApiResult<T>`." | Architecture test over controller return types |
| "Money columns must be `decimal(18,0)`." | EF Core convention + a schema assertion test |
| "Domain projects must not reference Infrastructure." | NetArchTest / ArchUnit rule |
| "Never `.Result` on a Task." | Existing analyzer rule; enable it |
| "Prefer pessimistic locking when a read-modify-write crosses a network boundary." | **No displacement possible** — requires judgment about which reads matter. PASS |

**Cost exception.** If enforcement is possible but disproportionate, the candidate passes V4 with a required note: `enforcement: considered — <mechanism>, rejected on cost: <reason>`. This note is a validated field ([14-validation.md](14-validation.md)) precisely so the escape hatch stays visible and countable.

### V5 — Non-Obviousness to the Reader

> Would a competent engineer — **or a capable coding agent** — already do this without being told?

**If yes → REJECT.**

This test is new relative to the earlier four-test design, and it is specifically necessary for AI-first projects. Models carry an enormous amount of general engineering knowledge. Documenting general practice wastes context on every load and, worse, teaches the reader that this corpus contains filler.

| Candidate | Verdict |
|---|---|
| "Prefer composition over inheritance." | FAIL — general knowledge |
| "Write tests for edge cases." | FAIL — general knowledge |
| "Use meaningful variable names." | FAIL — general knowledge |
| "Validate input at the boundary." | FAIL — general practice, unless *our* boundary definition is unusual |
| "Fail **open** when the rule engine is unavailable." | PASS — the default instinct is fail-closed; this is project-specific and counter-intuitive |
| "Refunds after cycle close go to the organisation, not the user allocation." | PASS — genuinely arbitrary; nobody would guess |

**The sharpest form of this test:** *does the document tell the reader something they would have got wrong?* If not, it is decoration.

### V6 — Ubiquitous Language (Terms only)

Applies only when the candidate is a definition. It replaces V2 for that case.

> Would this word survive a rename of the class that implements it? Do people who never read the code use this word?

**If no → REJECT.**

| Candidate | Verdict |
|---|---|
| "`SpendAuthorizationContext`" | FAIL — dies with the class |
| "Handler" | FAIL — implementation vocabulary |
| "Allocation" | PASS — org admins say it; survives any rename |
| "Billing cycle" | PASS — finance says it |
| "Ceiling" | PASS — appears in the contract with the customer |

---

## Why not scoring

The prompt for this framework suggested a scoring model. It is rejected, deliberately.

A weighted score lets a strong signal on one axis compensate for a failure on another. A candidate that scores 9/10 on rediscovery cost but is fully enforceable by an analyzer would pass a threshold model — and it should not, because the analyzer is strictly better. Every compensation path is a hole in the gate, and thresholds drift upward under social pressure ("it's a 6.5, close enough").

Conjunctive booleans have the property that matters: **they cannot be argued into a yes.** Each failure is specific, nameable, and comes with a destination.

Scoring *is* used, but only for prioritisation of things already admitted — see [optional signals](#optional-signals-for-prioritisation-only).

---

## Outcomes

Exactly one of these, always with a destination.

| Outcome | Meaning | Destination recorded |
|---|---|---|
| `REJECT_CODE_COMMENT` | Locally true, non-recurring | File and line |
| `REJECT_TEST` | A behavioural fact | Proposed test name |
| `REJECT_COMMIT` | Explains one change | Suggested commit message body |
| `REJECT_ENFORCE` | Mechanically enforceable | Enforcement mechanism to build |
| `REJECT_GENERAL` | General engineering knowledge (V5) | none |
| `REJECT_TRANSIENT` | True today, expires soon | Optional: chat, ticket |
| `REJECT_MALFORMED` | Not a single assertable claim | Restatement request |
| `MERGE` | Admitted; belongs in an existing document | Target concept ID |
| `SPLIT` | Admitted; requires 2+ documents | Proposed type + slug for each |
| `CREATE` | Admitted; new document | Type + proposed path |
| `ESCALATE` | Gates are genuinely ambiguous, or no human is available to approve | Reason, and which gate was ambiguous |

`MERGE` should be more common than `CREATE`. A corpus where most admitted knowledge creates new files rather than enriching existing ones is fragmenting — see [09-granularity.md](09-granularity.md).

---

## Escalation criteria

`ESCALATE` rather than guess when any of these hold:

1. **V1 and V5 disagree in an unusual way** — the knowledge is not derivable from code (V1 pass) *and* feels like general practice (V5 fail). This combination usually means the codebase does something non-standard, which is exactly the high-value case, and it needs a human to confirm.
2. **The V4 cost exception is being invoked.** An agent must not decide unilaterally that building an analyzer is too expensive.
3. **The candidate would supersede an existing Decision.** Superseding is a human act.
4. **The candidate contradicts an existing document.** Contradiction is either a drift signal or a genuine change of mind; both need a person.
5. **Three or more rejections of the same candidate already exist in the log** — see below.

---

## Rejection tracking

Every outcome, including rejections, appends one line to `.docmeta/rejections.jsonl`:

```json
{"ts":"2026-08-17T09:14:02Z","candidate":"Reservations live in Redis with TTL, not the ledger","outcome":"CREATE","gate":null,"destination":"docs/decisions/0009-reservation-storage.md","session":"abc123","actor":"claude"}
{"ts":"2026-08-17T09:31:44Z","candidate":"Controllers must return ApiResult<T>","outcome":"REJECT_ENFORCE","gate":"V4","destination":"architecture test: ControllerReturnTypeTests","session":"abc123","actor":"claude"}
```

Three purposes, in ascending order of importance:

1. **Stop relitigation.** `/doc` greps the log for a similar candidate before running the gates and reports prior verdicts.
2. **Calibrate the gate.** The rejection rate and per-gate failure distribution are the primary health metrics ([17-quality-governance.md](17-quality-governance.md)).
3. **Detect a mis-set threshold.** If the same candidate is rejected a third time, that is *empirical proof of recurrence* — which is precisely what V3 tests for. The third rejection auto-escalates. A candidate that keeps coming back has demonstrated its own value, and the framework should notice that without a human remembering.

The log is append-only, machine-written, and never edited by hand. It is not part of the OKF bundle ([05-repository-structure.md](05-repository-structure.md)).

---

## Optional signals (for prioritisation only)

These never affect admission. They are recorded on admitted documents to order review queues and audits.

| Signal | Use |
|---|---|
| Blast radius — how many bounded contexts the knowledge touches | Orders the audit queue; high-radius documents get reviewed first |
| Cost of being wrong — does violating this lose money, corrupt the ledger, or just annoy someone | Sets drift severity ([15-drift-detection.md](15-drift-detection.md)) |
| Volatility — how often the underlying code changes | Sets the decay period for staleness warnings |

Volatility and cost-of-being-wrong are stored per *type* in `profile.yaml`, not per document, to avoid metadata bloat ([06-okf-profile.md](06-okf-profile.md#fields-deliberately-rejected)).

---

## Worked examples end to end

**Candidate: "We chose pessimistic locking over optimistic concurrency for credit deduction."**
V1 pass (the *why* is not in code) · V2 pass (optimistic was viable) · V3 pass (constrains all future ledger work) · V4 pass (not enforceable — it is a design choice) · V5 pass (non-obvious; optimistic is the more common default) → **CREATE, Decision**.

**Candidate: "Handlers must not call `DbContext` directly."**
V1 pass · V2 pass · V3 pass · **V4 FAIL** — NetArchTest can assert this → **REJECT_ENFORCE**, destination: architecture test `HandlersDoNotReferenceDbContext`.

**Candidate: "The cycle-close job takes about 40 seconds in staging."**
V1 pass · V2 fail (no alternative was chosen) · V3 fail (it will change) → **REJECT_TRANSIENT**. If it matters operationally, the destination is a Runbook threshold, not a standalone document.

**Candidate: "`CycleSnapshot` holds the frozen allocation state at close."**
V6 fail — it dies with the class → **REJECT_CODE_COMMENT** on the class, or a `## Model` line in the Credit domain document if the aggregate is already documented → likely **MERGE**.
