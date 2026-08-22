# 03 — Routing

Routing runs **only on candidates that passed all five value gates** in [02-knowledge-admission.md](02-knowledge-admission.md). Rejected candidates were already routed to their non-documentation destination and never reach this stage.

The routing decision is deterministic. Given the same candidate and the same corpus state, it produces the same type. Where genuine ambiguity exists, the tie-breaks below resolve it; where they cannot, the outcome is `ESCALATE`.

---

## The routing questions, in order

Ask these in sequence. **Stop at the first yes.** Order is load-bearing — it encodes precedence when a candidate could arguably be two types.

```
R1. Is the candidate a definition of a single noun that outsiders use?
    └─ yes → Term

R2. Does the candidate assert a property that must ALWAYS hold about
    domain state, such that violating it means the system is corrupt?
    └─ yes → Invariant, written as a section inside the owning Domain document
             (NOT a separate file — see 04-document-taxonomy.md)

R3. Does the candidate explain WHY a choice was made among real
    alternatives, in the past tense?
    └─ yes → Decision

R4. Does the candidate instruct future code, in the imperative,
    recurring across files?
    └─ yes → Rule

R5. Does the candidate describe an ordered sequence that crosses a
    boundary between two bounded contexts or an external system?
    └─ yes → Flow

R6. Does the candidate describe the semantics of a contract with a
    system we do not control?
    └─ yes → Interface

R7. Does the candidate describe what a human should DO when something
    is broken or a scheduled operation must run?
    └─ yes → Runbook

R8. Does the candidate describe the structure or lifecycle of an
    aggregate we own?
    └─ yes → Domain

R9. Does the candidate define the product's purpose or the boundary of
    what this system is responsible for?
    └─ yes → Charter (singleton — always a MERGE into docs/charter.md)

R10. None of the above
    └─ ESCALATE. Do not invent a type.
```

---

## Precedence, and why this order

The order resolves the four collisions that actually occur in practice.

**Decision before Rule (R3 before R4).** A candidate phrased as an instruction often has a decision hiding behind it. "Use Redis for reservations" is a Rule shape, but the valuable content is the counterfactual — the ledger was the alternative. Route the reasoning to a Decision; the instruction, if it recurs, becomes a *separate* Rule with `derived_from: [ADR-0009]`. **One candidate producing both a Decision and a Rule is correct and expected, not duplication.** They differ in mood, mutability, and audience:

| | Decision | Rule |
|---|---|---|
| Mood | past tense, "we chose X over Y because" | imperative, "MUST acquire the lock before reading" |
| Contains | reasoning, alternatives, consequences | instruction, wrong/right examples |
| Mutability | immutable; superseded, never edited | edited freely |
| Loaded by agent | no — read on demand | yes — auto-loaded via `paths` |
| Dies when | superseded | the instruction stops applying |

The hard constraint: **a Decision must contain no instructions, and a Rule must contain no justification beyond one sentence and a link to its Decision.** The validator checks the second half mechanically ([14-validation.md](14-validation.md)).

**Invariant before Decision (R2 before R3).** "Org credit must never go negative" reads like a decision, but it is a property of the domain, not a choice among alternatives — the choice was *how to guarantee it*, which is a separate Decision. Invariants are what tests assert against; putting them behind a Decision buries them.

**Term before everything (R1).** A definition dressed up as a rule ("always call it an allocation, not a grant") is a Term with a naming note, not a Rule. Otherwise every naming convention becomes a Rule and the Rule category floods.

**Flow before Domain (R5 before R8).** A cross-boundary sequence touches several aggregates. It belongs with the sequence, not split across the aggregates it passes through.

---

## The routing table (reference form)

| Signal in the candidate | Type | Directory |
|---|---|---|
| A noun outsiders use | Term | `docs/language/` |
| "must always" / "can never" about state | Invariant (section) | `docs/domain/<ctx>/<aggregate>.md` |
| "we chose … over … because" | Decision | `docs/decisions/` |
| "MUST" / "MUST NOT" about future code | Rule | `docs/rules/` |
| "first … then … then", crossing a boundary | Flow | `docs/flows/` |
| "their API returns … and retries mean …" | Interface | `docs/interfaces/` |
| "when X alerts, do Y" | Runbook | `docs/operations/` |
| "this aggregate holds … and transitions …" | Domain | `docs/domain/<ctx>/` |
| "this system is/is not responsible for …" | Charter | `docs/charter.md` |

---

## Non-documentation destinations (recap)

These were assigned by the Value Gate, not here. Listed for completeness because the routing table is the natural place people look for "where does this go."

| Knowledge shape | Destination | Assigned by |
|---|---|---|
| A behavioural fact about one path | Test name + assertion | V1/V3 |
| Why one line looks odd | Code comment | V3 |
| Why this change was made | Commit message | V3 |
| A mechanically checkable constraint | Analyzer / architecture test | V4 |
| General engineering practice | Nothing | V5 |
| An implementation class name | Nothing, or a `## Model` line | V6 |

---

## Second stage: CREATE, MERGE, or SPLIT

Type is not the whole routing decision. Once the type is known, the candidate must be placed.

```
1. Search the corpus for existing documents of the same type whose
   `description` covers the candidate's subject.
   Search order: exact tag match → title/description grep → semantic scan
   of the type's index.md descriptions.

2. If a document exists whose single falsifiable claim-set already
   contains this candidate  →  MERGE (edit that document).

3. If a document exists and adding this candidate would give it TWO
   independent claim-sets  →  SPLIT (see 09-granularity.md).

4. If no document covers it, and the candidate alone constitutes a
   complete claim-set for its type  →  CREATE.

5. If no document covers it and the candidate is a fragment — it cannot
   be understood without a document that does not yet exist  →  ESCALATE.
   Do not create a stub.
```

Step 5 matters. A candidate that needs surrounding context that has not been written is a signal that the *surrounding* document is the real missing artefact. Creating the fragment first produces an orphan that nobody can situate.

**Default bias:** MERGE over CREATE. `/doc` reports the CREATE:MERGE ratio for the last thirty admissions; a ratio above 1:1 is a fragmentation warning ([17-quality-governance.md](17-quality-governance.md#m3--fragmentation-ratio)).

---

## Routing worked examples

**"Fail open when the rule engine is unavailable."**
R1 no · R2 no (it is behaviour, not a state property) · R3 — is there a counterfactual? Yes, fail-closed. But is the candidate phrased as reasoning or instruction? It passed V2, so a real decision exists. → **Decision** `ADR-00NN-rule-engine-failure-mode`, plus a derived **Rule** in `docs/rules/resilience.md` because it recurs at every call site.

**"An organisation can never spend beyond its guaranteed ceiling, even across concurrent baskets."**
R1 no · R2 **yes** → Invariant `INV-CREDIT-01`, section inside `docs/domain/credit/org-credit-account.md`. `verified_by` links the concurrency test. No separate file.

**"Allocation"**
R1 yes → **Term** `docs/language/allocation.md`.

**"Basket checkout calls Spend, which reserves in Redis, then Core captures, then Billing records."**
R1–R4 no · R5 yes, crosses Spend/Billing/Core → **Flow** `docs/flows/authorize-spend.md`.

**"PayPal returns 200 with a body-level error code, so status-code-only handling silently loses failures."**
R1–R5 no · R6 yes → **Interface** `docs/interfaces/paypal.md`. Note this *also* generates a Rule candidate ("MUST inspect the body error code"), which runs the Value Gate separately and will likely fail V4 — a response-handling wrapper enforces it better than prose.

**"The credit ledger is append-only."**
Ambiguous by design, and a good test of the order. R2 asks: is it a property of domain state? It is a property of the *storage model*, and violating it means corruption → **Invariant** on the ledger aggregate. The choice to make it append-only is a separate **Decision**. The instruction "never write an UPDATE against ledger tables" is a separate **Rule** candidate that fails V4 — a repository base class or a DB permission enforces it. Three artefacts considered, one Invariant admitted, one Decision admitted, one rejected to enforcement. This is the framework working correctly.
