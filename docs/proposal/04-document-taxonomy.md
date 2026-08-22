# 04 — Document Taxonomy

Eight types. The source brief proposed seventeen candidates; nine were rejected or dissolved, and the reasoning is in [Rejected types](#rejected-types) — read that section before disputing an omission.

The design bias is explicit: **a small number of strong types beats a large taxonomy with overlapping responsibilities.** Overlapping types are worse than missing ones, because overlap makes routing non-deterministic, which reintroduces the judgment call the framework exists to remove.

| Type | Immutable | Auto-loaded by Claude | Primary consumer | Typical count for a mid-size service |
|---|---|---|---|---|
| Charter | no | yes | human + agent | 1 |
| Decision | **yes** | no | human + agent | 10–40 |
| Rule | no | **yes, path-scoped** | agent | 8–15 |
| Domain | no | no | agent + human | 1 per aggregate, 5–15 |
| Flow | no | no | agent + human | 5–10 |
| Term | no | no | human + agent | 15–40 |
| Interface | no | no | agent + human | 1 per external system, 3–8 |
| Runbook | no | no | human (on-call) | 3–10 |

Total expected corpus: **45–140 documents.** If you are heading past 200, the gate is leaking. If you are under 25 after six months, the gate is too tight or nobody is using `/doc`.

---

## Charter

**Why it exists.** Every other document assumes a scope. Without one authoritative statement of what the system is and — more importantly — what it is *not* responsible for, scope arguments recur forever and agents cheerfully implement features that belong to another service.

**Problem it solves.** Boundary drift. The most common expensive mistake in a multi-service estate is a team quietly absorbing responsibility that belongs elsewhere.

**Belongs here.** The product's purpose in two paragraphs. The bounded contexts this system owns. An explicit "not ours" list naming the owning system for each excluded responsibility. The top-level integration points.

**Does not belong here.** Roadmap. Metrics. Team structure. Architecture detail. Anything that changes quarterly. If a sentence would be false in six months, it is not Charter material.

**Lifecycle.** Mutable, but rarely. Edited on genuine scope change, which is itself usually a Decision. Expect two or three edits a year; more than that means it has absorbed content belonging to another type.

**Granularity.** Exactly one document, always at `docs/charter.md`. Never split.

**Length.** 40–120 lines.

**Consumers.** New engineers on day one; agents at session start; anyone arguing about scope.

**Auto-loaded.** Yes — referenced from `CLAUDE.md`. It is the cheapest high-value context in the corpus.

**Relationships.** Root of the graph. Linked *to* by `docs/index.md`. Links *out* to Domain indexes and Interface documents.

*Good:* "B2BCredit owns credit ceilings, allocation, and per-cycle invoicing. It does not own payment execution — that is PayPal — or consumer wallets — that is Wallet." · "Credit is postpaid: organisations spend first and are invoiced per cycle." · An explicit table of excluded responsibilities with owning systems.

*Bad:* "Our mission is to delight customers." (unfalsifiable) · "The system uses ASP.NET Core, MySQL, and Redis." (belongs nowhere; derivable) · "Q3 will add multi-currency." (roadmap).

---

## Decision

**Why it exists.** Code records what was built. Nothing records what was considered and discarded, and that is the knowledge with the highest rediscovery cost — you cannot recover a rejected alternative by reading the artefact that beat it.

**Problem it solves.** Relitigation, and its more expensive sibling: silently reversing a decision without knowing it was made deliberately.

**Belongs here.** One choice among real alternatives. The alternatives actually considered and why each lost. The consequences accepted. The constraints that would justify revisiting.

**Does not belong here.** Instructions for future code — those become a derived Rule. Implementation detail. Anything with no counterfactual. Status updates.

**Lifecycle.** **Immutable.** A Decision is a record of a moment. When it changes, write a new one that `supersedes` the old. The single permitted mutation is the machine-written status pair (`status: superseded`, `superseded_by:`), applied by `scripts/docs/supersede.py` and never by hand or by an agent — see [16-generated-documentation.md](16-generated-documentation.md#write-protection).

**Granularity.** Exactly one decision per document. Never split, never merge. A document containing two decisions is two documents; that is not a judgment call.

**Length.** 40–150 lines.

**Consumers.** Anyone about to change the thing decided; agents asked to reconsider an approach; new architects.

**Auto-loaded.** No. There are too many, and any given one is relevant rarely. Retrieved on demand, discoverable via `docs/decisions/index.md` and via `derived_from` back-links from Rules.

**Relationships.** `supersedes` (→ Decision). Is the target of `derived_from` from Rules and Flows. Links to Domain documents for the concepts involved.

*Good:* "Postpaid over prepaid" with the prepaid model's cash-flow implications spelled out. · "Lazy expiry over a sweep job" naming the org-wide lock contention that killed the sweep. · "Separate B2BCredit from Wallet" with the entity-model incompatibility as the deciding factor.

*Bad:* "Use dependency injection." (no counterfactual) · "Coding standards" (that is a Rule, and probably an analyzer) · "Architecture overview" (not a decision at all) · A Decision that has been edited four times — it should have been superseded three times.

---

## Rule

**Why it exists.** Agents need instruction at the moment of writing code, scoped to the file they are touching. This is the only type whose primary consumer is the machine.

**Problem it solves.** Recurring mistakes that no analyzer can catch, and the context-window cost of loading everything all the time.

**Belongs here.** Imperative statements with MUST / MUST NOT / SHOULD / MAY. One wrong example and one right example per non-obvious rule. A `paths` glob so it loads exactly when relevant.

**Does not belong here.** Justification beyond one sentence plus a link to the Decision. Anything enforceable by a tool (V4). General engineering practice (V5). Anything longer than 150 lines — that is a smell that mechanics have crept in.

**Lifecycle.** Freely mutable. Rules are edited constantly and that is correct. A Rule dies when its instruction stops applying; deletion is normal and healthy.

**Granularity.** One concern per document. Up to about seven rules per file. Two unrelated concerns → split.

**Length.** 20–150 lines. Hard: the file must stay well under the point where auto-loaded context degrades adherence.

**Consumers.** Claude Code, on every edit to a matching path. Humans during review.

**Auto-loaded.** **Yes** — this is the type that justifies the whole `docs/rules/` ↔ `.claude/rules/` symlink ([05-repository-structure.md](05-repository-structure.md#docsrules)).

**Relationships.** `derived_from` (→ Decision). `paths` (→ source globs). Optionally `verified_by` when a partial test exists.

*Good:* "Money columns MUST be `decimal(18,0)` with `HasPrecision(18, 0)`; MySQL's bare `decimal` silently becomes `decimal(10,0)`." with the wrong/right pair. · "Cross-boundary calls MUST carry the caller's idempotency key unchanged; MUST NOT generate a new one." · "Fail open on rule-engine timeout. MUST NOT block the order."

*Bad:* "Write clean code." (V5) · "Controllers must return `ApiResult<T>`." (V4 — architecture test) · A 300-line file titled "Backend conventions" covering naming, logging, DI, and error handling (four concerns) · A rule with three paragraphs of rationale (that is a Decision wearing a Rule's clothes).

---

## Domain

**Why it exists.** The model — aggregates, their state, their lifecycle, and the properties that must always hold — is the knowledge with the longest half-life in any business system. It outlives frameworks, storage engines, and rewrites.

**Problem it solves.** Aggregate boundaries and invariants are invisible in code that has been optimised for other concerns. Reading an EF entity tells you the columns, not which combinations are legal.

**Belongs here.** One aggregate per document: its purpose, the model (fields that carry meaning, not the full schema), the lifecycle/state transitions, and — critically — a `## Invariants` section with stable IDs.

**Does not belong here.** The full schema (generated). Query patterns. Handler mechanics. Cross-boundary sequences (that is a Flow).

**Lifecycle.** Mutable, but slowly. Domain documents change when the model changes, which is a significant event.

**Granularity.** One aggregate per document. A bounded context with one aggregate gets one document, and its `index.md` carries the context-level framing.

**Length.** 60–250 lines. The widest band of any type, because aggregates genuinely differ in size.

**Consumers.** Agents implementing in the context; engineers new to the domain; anyone writing tests against invariants.

**Auto-loaded.** No, but `CLAUDE.md` instructs the agent to read the relevant `docs/domain/<ctx>/index.md` before implementing in a context.

**Relationships.** `code` (→ aggregate root and entity sources). Invariants carry `verified_by` (→ tests). Referenced by Flows and Terms.

### Invariants live here, not in their own type

The earlier design in our discussion had `Invariant Set` as a separate document type. **That is rejected**, on the framework's own granularity rules.

An Invariant Set file fails the MERGE trigger in [09-granularity.md](09-granularity.md#merge-triggers): it cannot be understood without opening its sibling aggregate document, because an invariant is a property *of* an aggregate and is meaningless without the model it constrains. Splitting them produces two documents that are always read together — the definition of over-splitting.

The retrievability argument for separation is real but is answered more cheaply: invariants get **stable IDs** (`INV-CREDIT-01`) and a mandatory `## Invariants` heading, so they are individually addressable from tests, commits, and other documents without being individually filed. The generated invariant register at `docs/generated/invariants.md` gives the flat cross-aggregate view when someone wants it.

*Good:* `org-credit-account.md` — purpose, the ceiling/consumed/available model, the lifecycle, and four invariants with test links. · `credit-ledger.md` — the append-only entry model, the `direction` semantics, and the invariant that entries are never updated.

*Bad:* A "Credit domain" document covering four aggregates (split) · A document that reproduces `schema.sql` (generated; and it will drift) · An invariant with no `verified_by` and no explanation of why it is impossible to test (an unenforced invariant is a wish).

---

## Flow

**Why it exists.** The single hardest thing to reconstruct from a codebase is a sequence that crosses process, service, or context boundaries. No single file contains it, and the call graph passes through queues, HTTP clients, and schedulers.

**Problem it solves.** "What actually happens when a user checks out?" — currently answerable only by an engineer who has traced it once and remembers.

**Belongs here.** One trigger. The ordered steps with participants named. A Mermaid sequence diagram. Failure modes and what is left inconsistent at each step. Acceptance criteria with stable IDs, mirrored in test names.

**Does not belong here.** Single-context CRUD. Anything with one participant. Per-endpoint documentation. Implementation detail inside a step.

**Lifecycle.** Mutable. Changes when the sequence changes, which is exactly when it must be updated — the highest-drift-risk type in the corpus, and the reason `verified_by` is mandatory here.

**Granularity.** One trigger per document. Two triggers → two documents, even if the steps overlap substantially.

**Length.** 40–200 lines.

**Consumers.** Agents implementing changes that touch the sequence; on-call engineers reasoning about partial failure; anyone onboarding.

**Auto-loaded.** No.

**Relationships.** `code` (→ entry point and each participant's handler). `verified_by` (→ integration tests, **mandatory**). References Domain documents and Terms. `derived_from` when a Decision shaped the sequence.

**Expected count is low.** A service like B2BCredit needs five to eight Flows total, not one per endpoint. The threshold: two or more of {API, CronService, MySQL, Redis, external system} participate, or ordering is load-bearing. Everything else is a bullet list in a Domain document.

*Good:* "Authorize spend" — basket → reservation → capture, with the Redis TTL failure window called out. · "Close cycle and invoice" — the CronService path, including what happens when it dies mid-cycle. · "Reserve and capture" with the compensating action for an abandoned reservation.

*Bad:* "Get organisation by ID" (one participant) · "Create user" (CRUD) · A Flow per endpoint (twenty-one Flows means nobody reads any of them) · A Flow with no failure section (the failure section is the reason the document exists).

---

## Term

**Why it exists.** Ubiquitous language only works if it is written down. Without a glossary, the same concept acquires three names across the codebase and a fourth in conversations with the business.

**Problem it solves.** Vocabulary drift, and the specific AI-first failure where an agent invents a plausible synonym and it propagates through generated code.

**Belongs here.** One noun. Its definition in one or two sentences. What it is *not* — the near-miss it gets confused with. The canonical spelling and casing.

**Does not belong here.** Class names. Implementation vocabulary. Anything failing V6. Definitions requiring paragraphs — that is a Domain concept.

**Lifecycle.** Mutable, rarely. A Term whose definition changes materially is a domain event that probably needs a Decision.

**Granularity.** One term per file. This is the deliberate exception to the "no micro-documents" rule, justified below.

**Length.** 5–30 lines.

**Consumers.** Everyone, including non-engineers. Agents, for naming.

**Auto-loaded.** No — but the *generated glossary index* is small enough that `CLAUDE.md` may reference it directly.

**Relationships.** `related` to near-miss terms. Referenced by everything. The `used_by` back-link is derived, never authored ([08-relationships.md](08-relationships.md)).

### Why one file per term

A single `glossary.md` is the intuitive choice and is wrong for three reasons. It is the canonical under-splitting failure — one document holding forty independent claims, any one of which can be wrong without the others. It cannot carry per-term relationships or timestamps, so per-term drift detection is impossible. And it retrieves badly: an agent asking about "allocation" gets forty definitions.

The cost — many small files — is paid off by a generated `docs/language/index.md` that renders the complete glossary from each file's `description` field, giving humans the single-page view without giving up per-concept structure. This is exactly the pattern OKF's `index.md` progressive-disclosure convention exists for.

*Good:* "Allocation — a time-limited grant of spending capacity from an organisation's ceiling to a user, valid within one billing cycle. Not a wallet balance: it expires and does not roll over." · "Ceiling — the maximum outstanding credit an organisation may hold unpaid." · "Cycle — the billing period over which spend accumulates into one invoice."

*Bad:* "Handler" (implementation vocabulary) · "`SpendAuthorizationContext`" (dies with a rename) · "Service" (means nothing) · "Repository" (general knowledge, V5).

---

## Interface

**Why it exists.** Contracts with systems we do not control have semantics that no schema captures: retry behaviour, idempotency guarantees, which errors are transient, what a 200 actually means.

**Problem it solves.** The generated OpenAPI or proto tells you the shape. It does not tell you that the provider returns 200 with a body-level error, or that their retry is not idempotent, and that knowledge is only acquired through an incident.

**Belongs here.** The semantics: idempotency guarantees, error taxonomy and which errors are retryable, timeout and retry policy and why, rate limits, ordering guarantees, known deviations from the documented contract.

**Does not belong here.** Endpoint lists, request/response schemas, field tables. All generated from OpenAPI. Authored Interface documents that restate schemas are guaranteed to drift.

**Lifecycle.** Mutable. Reviewed on a decay period (90 days by default in `profile.yaml`) because external contracts change without notifying us — the silent-decay problem that justifies per-type decay periods.

**Granularity.** One external system per document. Our own public API gets one Interface document covering its *contract semantics*, distinct from the generated endpoint reference.

**Length.** 30–180 lines.

**Consumers.** Agents writing integration code; on-call during a partner incident.

**Auto-loaded.** No.

**Relationships.** `resource` (→ the OpenAPI URL or the partner's docs). `code` (→ our client implementation). Referenced by Flows and Runbooks.

*Good:* "PayPal — returns 200 with a body-level error code; status-code-only handling loses failures silently. Retries are **not** idempotent without our key. Observed p99 is 4s; our timeout is 8s because their retry storm at 2s made things worse in the March incident." · "Core/Basket — the legacy PHP monolith emits basket events at-least-once with no ordering guarantee."

*Bad:* A table of twenty-one endpoints (generated) · Request/response JSON schemas (generated) · "The API is RESTful and returns JSON" (V5).

---

## Runbook

**Why it exists.** At 3am, an engineer needs a procedure, not an explanation. This is the only type optimised for a reader under stress.

**Problem it solves.** Operational knowledge living in one person's head, or in a Slack thread from eight months ago.

**Belongs here.** One symptom or one scheduled operation. The trigger. Numbered steps with exact commands. The decision points. When to escalate and to whom. What *not* to do.

**Does not belong here.** Explanation of why the system works this way (link to Decision or Domain). Multiple unrelated symptoms. Anything not actionable at 3am.

**Lifecycle.** Mutable. Decay period of 90 days: a runbook nobody has verified in three months is a liability, because the commands in it silently stop working.

**Granularity.** One symptom per document. This is strict — "Troubleshooting" as a document is the anti-pattern this type exists to prevent.

**Length.** 30–150 lines.

**Consumers.** On-call humans, primarily. Agents secondarily, when asked to diagnose.

**Auto-loaded.** No.

**Relationships.** `related` (→ Flow that the symptom occurs within). Links to Interface documents for partner-side failures.

*Good:* "Cycle close stuck — symptom, the exact query to identify stuck cycles, the safe re-run command, the point at which manual invoice correction is required." · "Redis reservation leak — how to identify orphaned reservations and the TTL sweep to run." · "Ceiling breach alert — how to confirm it is real before waking anyone."

*Bad:* "Troubleshooting guide" (many symptoms) · "How the billing system works" (that is Domain) · A runbook whose first step is "understand the architecture" (not actionable) · Steps with no exact commands.

---

## Rejected types

Each of these was proposed and is deliberately absent. Omitting them is a design decision, not an oversight.

**Invariant (as a standalone type)** — dissolved into Domain. Fails the framework's own MERGE trigger; an invariant cannot be understood without its aggregate. Retrievability preserved via stable IDs and a generated register. See [above](#invariants-live-here-not-in-their-own-type).

**Architecture documentation** — dissolved into Decision (why the architecture is this way), Domain (what the pieces are), and generated diagrams (what it currently looks like). A standing `architecture.md` has no owner, no falsifiable claim, and no natural update trigger. It is the single most reliably stale document in every corpus that has one.

**Concept documentation** — rejected as unroutable. "Concept" has no test that distinguishes it from Domain or Term, so R1–R9 could never terminate deterministically. A type that cannot be routed to is a type that absorbs everything that failed to route elsewhere.

**Reference documentation** — generated, not authored. Endpoint references, schema references, and configuration references are derived from source ([16-generated-documentation.md](16-generated-documentation.md)). Hand-authored reference material is guaranteed drift.

**Troubleshooting documentation** — merged into Runbook. The distinction between "troubleshooting" and "runbook" in practice is that troubleshooting documents accumulate unrelated symptoms. One symptom per Runbook is the whole value.

**Product / business concepts** — split between Charter (scope and purpose, one document) and Term (vocabulary). No third home is needed, and a `product/` tree invites roadmap content.

**Operational documentation (as distinct from Runbook)** — the residue after Runbooks is deployment topology and environment configuration, both of which are derivable from Kubernetes manifests and CI configuration. Generated, or nothing.

**Generated documentation (as a type)** — this is a **provenance attribute**, not a type. A generated endpoint reference is still an Interface-shaped concept; what differs is who may write it. Modelling it as a type would mean every real type needs a generated twin. Modelled instead as `authored_by: generated` plus directory-level write protection.

**Decision documentation (as distinct from ADR)** — the same thing under two names. One type: Decision.

---

## The type set as a whole

Three properties worth verifying if you extend this taxonomy:

1. **Routing terminates.** Every admitted candidate reaches exactly one type via R1–R9, or escalates. Adding a type means adding a routing question with a test that cannot be true simultaneously with an earlier one.
2. **Each type has a distinct mutability and audience.** If a proposed type shares both with an existing type, it is the same type.
3. **Each type has a natural update trigger.** Charter: scope change. Decision: never (supersede). Rule: instruction changes. Domain: model changes. Flow: sequence changes. Term: definition changes. Interface: decay review. Runbook: decay review. A type with no natural trigger — like `architecture.md` — will rot, and no governance process saves it.
