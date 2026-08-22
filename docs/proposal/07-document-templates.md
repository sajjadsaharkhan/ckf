# 07 — Document Templates

Templates live at `.docmeta/templates/<type>.md` and are copied by `/doc` at draft time. This file specifies each one plus its type-specific validation.

**Complete worked reference documents are in [`exemplars/`](exemplars/index.md).** They are not duplicated here — the exemplars *are* the "excellent document" examples, they are the files `profile.yaml` points at, and duplicating them would violate the framework's own single-source-of-truth rule. This file gives the skeleton, the minimal valid form, an invalid form, and the validation rules.

---

## Field requirement matrix

`R` required · `O` optional · `—` not permitted · `M` machine-written only

| Field | Charter | Decision | Rule | Domain | Flow | Term | Interface | Runbook |
|---|---|---|---|---|---|---|---|---|
| `type` | R | R | R | R | R | R | R | R |
| `id` | R | R | R | R | R | R | R | R |
| `title` | R | R | R | R | R | R | R | R |
| `description` | R | R | R | R | R | R | R | R |
| `status` | R | R | R | R | R | R | R | R |
| `authored_by` | R | R | R | R | R | R | R | R |
| `tags` | R | R | R | R | R | R | R | R |
| `timestamp` | R | R | R | R | R | R | R | R |
| `paths` | — | — | **R** | — | — | — | — | — |
| `code` | O | O | R | R | R | — | R | O |
| `verified_by` | — | — | O | R¹ | **R** | — | O | — |
| `supersedes` | — | O | — | — | — | — | — | — |
| `superseded_by` | — | M | — | — | — | — | — | — |
| `derived_from` | — | — | O | O | O | — | O | O |
| `related` | O | O | O | O | O | O | O | O |
| `owner` | O | — | — | — | — | — | **R** | **R** |
| `resource` | O | O | — | — | — | — | O | — |
| `enforcement` | — | — | O² | — | — | — | — | — |
| `granularity_exception` | O | — | O | O | O | — | O | O |

¹ At the invariant level, not document level — every `INV-*` must name a test.
² Required when the V4 cost exception was invoked.

---

## Decision

```markdown
---
type: Decision
id: ADR-0007
title: <Short noun phrase naming the choice>
description: <One sentence. What was chosen, over what.>
status: active
authored_by: human
tags: [<context>, <concern>]
timestamp: 2026-08-17T00:00:00Z
supersedes: []
related: []
---

## Context

<What forced a choice. The constraints that were real at the time.
 No solution language. 1–2 paragraphs.>

## Decision

<What was chosen, in the past tense. 1–3 sentences.>

## Alternatives considered

### `<Alternative A>`
<Why it was viable, and the specific reason it lost.>

### `<Alternative B>`
<Same.>

## Consequences

<What this costs us. What it forecloses. What now becomes harder.>

## Revisit when

<The concrete condition under which this should be reconsidered.>
```

**Minimal valid.** All frontmatter fields, all five headings, two alternatives with one sentence each. Roughly 40 lines.

**Invalid — and why:**

```markdown
---
type: Decision
id: ADR-0012
title: Use Redis for reservations
description: We use Redis for reservations and it must have a TTL and handlers must check it.
status: active
authored_by: agent
tags: [spend]
timestamp: 2026-08-17T00:00:00Z
---
## Decision
Use Redis. It's faster.
## Consequences
None.
```

Six violations: `description` has two conjunctions (SPLIT signal, and it smuggles a Rule in); missing `Context`, `Alternatives considered`, `Revisit when`; zero alternatives, so V2 was never tested; "must check it" is an instruction, which belongs in a derived Rule; "Consequences: None" is always false — a decision with no consequences was not a decision.

**Validation:** `V30` five headings present in order · `V31` ≥2 subsections under Alternatives · `V32` no `MUST`/`MUST NOT` in the body · `V33` filename matches `^\d{4}-[a-z0-9-]+\.md$` · `V34` `id` matches the filename number · `V35` body byte-identical to `HEAD` unless the commit also creates a superseding Decision · `V36` `supersedes` targets exist and are Decisions.

---

## Rule

````markdown
---
type: Rule
id: RULE-<concern>
title: <Concern> conventions
description: <One sentence naming the concern.>
status: active
authored_by: human
tags: [<context>, <concern>]
timestamp: 2026-08-17T00:00:00Z
paths:
  - src/**/<glob>
code: [src/<anchor>/]
derived_from: [ADR-00NN]
---

## Rules

- <MUST|MUST NOT|SHOULD|MAY> <instruction>. <At most one clause of rationale.>
- ...

## Examples

### `<Rule ref>`

Wrong:
```csharp
<real code from a real mistake>
```

Right:
```csharp
<the fix>
```
````

**Minimal valid.** Frontmatter, one modal bullet, one wrong/right pair. About 20 lines.

**Invalid — and why:** a file titled "Backend conventions" containing naming, logging, DI, and error handling. Four independent concerns → SPLIT. And "Prefer meaningful names" carries no modal verb and fails V5 anyway.

**Validation:** `V40` every bullet under `## Rules` starts with a modal verb · `V41` prose outside bullets ≤3 lines (rationale belongs in the Decision) · `V42` ≥1 wrong/right pair · `V43` every `paths` glob matches ≥1 real file · `V44` `derived_from` targets exist · `V45` ≤7 bullets.

---

## Domain

```markdown
---
type: Domain
id: DOM-<aggregate>
title: <Aggregate name>
description: <One sentence. What this aggregate is responsible for.>
status: active
authored_by: human
tags: [<context>, data-model]
timestamp: 2026-08-17T00:00:00Z
code: [src/<Context>/Domain/<Aggregate>.cs]
---

## Purpose

<Why this aggregate exists as a consistency boundary. 1 paragraph.>

## Model

<Fields that carry meaning. NOT the schema — link to /generated/schema.md.>

| Field | Meaning |
|---|---|

## Lifecycle

<States and legal transitions. Mermaid stateDiagram if non-trivial.>

## Invariants

### `INV-<CTX>-01` — <short name>
<The property, stated so it can be falsified.>
`verified_by`: tests/<Context>/<Test>.cs::<Method>

### `INV-<CTX>-02` — ...
```

**Validation:** `V50` four headings present · `V51` every `### INV-*` matches the ID pattern · `V52` every invariant has a `verified_by` line and the test file exists · `V53` invariant IDs unique across the bundle · `V54` no `CREATE TABLE` or full column lists (schema belongs to the generated document).

---

## Flow

````markdown
---
type: Flow
id: FLOW-<verb>-<object>
title: <Verb object>
description: <One sentence. The trigger and the outcome.>
status: active
authored_by: human
tags: [cross-context, <concern>]
timestamp: 2026-08-17T00:00:00Z
code: [src/<entrypoint>]
verified_by: [tests/Integration/<Flow>Tests.cs]
derived_from: []
---

## Trigger

<The single event that starts this. One sentence.>

## Participants

| Participant | Role |
|---|---|

## Sequence

```mermaid
sequenceDiagram
```

<Numbered prose steps mirroring the diagram.>

## Failure modes

| Step fails | State left behind | Recovery |
|---|---|---|

## Acceptance criteria

- **AC-<flow>-01** — <falsifiable statement> · `tests/...::<Method>`
````

**Validation:** `V60` five headings · `V61` ≥1 mermaid block · `V62` ≥2 participants (one participant is not a Flow) · `V63` `verified_by` non-empty and files exist · `V64` every AC ID matches the pattern and names a test · `V65` `## Failure modes` has ≥1 table row.

---

## Term

```markdown
---
type: Term
id: TERM-<term>
title: <Term>
description: <The definition, one sentence. This IS the glossary entry.>
status: active
authored_by: human
tags: [<context>]
timestamp: 2026-08-17T00:00:00Z
related: []
---

## Definition

<1–2 sentences. Written for someone who does not read code.>

## Not to be confused with

<The near-miss, and the distinguishing property.>
```

**Invalid:** `title: SpendAuthorizationContext` — fails V6, dies with a rename. Also: a Term with a `## Not to be confused with` reading "N/A" — if nothing is confusable with it, the term is probably too obvious to need a definition (V5).

**Validation:** `V70` two headings · `V71` ≤30 lines · `V72` `title` is a singular noun phrase, no PascalCase identifier · `V73` `description` is a complete definition, not a pointer · `V74` `related` targets are Terms.

---

## Interface

```markdown
---
type: Interface
id: IFACE-<system>
title: <System>
description: <One sentence. What we exchange with them.>
status: active
authored_by: human
tags: [integration, <context>]
timestamp: 2026-08-17T00:00:00Z
code: [src/Integration/<System>/]
owner: <name>
resource: <partner docs URL>
---

## Contract semantics

<What the contract means beyond its shape.>

## Error taxonomy

| Signal | Meaning | Retryable |
|---|---|---|

## Retry and idempotency

<Guarantees, our policy, and why those numbers.>

## Known deviations

<Where reality differs from their documentation. The highest-value section.>

# Citations

[1] <partner documentation>
```

**Validation:** `V80` four headings · `V81` no request/response schema blocks (generated) · `V82` `## Known deviations` present, "none observed" is acceptable · `V83` `owner` set · `V84` `timestamp` within `decay_days` (90) or WARN · `V85` if external claims appear, `# Citations` present.

---

## Runbook

```markdown
---
type: Runbook
id: RUN-<symptom>
title: <Symptom as an on-call engineer would name it>
description: <One sentence. What is broken.>
status: active
authored_by: human
tags: [<context>, lifecycle]
timestamp: 2026-08-17T00:00:00Z
owner: <name>
related: [/flows/<flow>.md]
---

## Symptom

<What the engineer is looking at. Alert name, log line, dashboard.>

## Confirm

<How to verify it is real before acting. Exact commands.>

## Procedure

1. <Step with the exact command.>

## Escalate when

<The condition, and to whom.>

## Do not

<The tempting action that makes it worse.>
```

**Validation:** `V90` five headings · `V91` ≥1 fenced command block · `V92` `## Do not` non-empty · `V93` `owner` set · `V94` decay 90 days → WARN · `V95` `## Procedure` steps are an ordered list.

---

## Charter

```markdown
---
type: Charter
id: CHARTER
title: <System name>
description: <One sentence. What this system is for.>
status: active
authored_by: human
tags: [platform]
timestamp: 2026-08-17T00:00:00Z
---

## Purpose

## Owned responsibilities

| Bounded context | Responsibility |
|---|---|

## Not our responsibility

| Excluded | Owned by |
|---|---|

## Integration points
```

**Validation:** `V20` exactly one Charter in the bundle · `V21` four headings · `V22` `## Not our responsibility` has ≥1 row — a Charter that excludes nothing has not done its job · `V23` no roadmap language (`will`, `Q1`–`Q4`, `planned`) → WARN.

---

## Cross-template consistency rules

These hold for every type and are what makes the corpus feel like one thing.

1. **Frontmatter field order is fixed:** `type, id, title, description, status, authored_by, tags, timestamp`, then relationships, then type-specific. Enforced by `V10`; auto-fixable.
2. **Headings are `##`.** `###` only for enumerated sub-items (alternatives, invariants). No `#` in a body — the title lives in frontmatter.
3. **One sentence per `description`, no conjunctions.**
4. **Tables over prose lists** wherever the content is tabular.
5. **Code fences are language-tagged.**
6. **Links are bundle-relative absolute** (`/decisions/0007-….md`).
7. **`# Citations` is the only `#`-level heading permitted**, per OKF convention, and appears last.
