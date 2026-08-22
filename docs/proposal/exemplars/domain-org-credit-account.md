# Domain — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Domain
id: DOM-org-credit-account
title: Organisation credit account
description: The consistency boundary for an organisation's ceiling and its outstanding credit position.
status: active
authored_by: human
tags: [credit, money]
timestamp: 2026-07-30T00:00:00Z
code:
  - src/Credit/Domain/OrganizationCreditAccount.cs
  - src/Credit/Persistence/CreditLedgerEntry.cs
related: [/domain/credit/allocation.md, /language/ceiling.md]
```

## Purpose

The organisation credit account is the consistency boundary for everything that
affects how much an organisation may still spend. It exists as a single
aggregate because the ceiling check must be serialisable: two concurrent
captures in different baskets must not both succeed against the last remaining
credit.

All state changes go through the append-only credit ledger. The account row
itself holds only the ceiling and a cached consumed total, and the cached total
is always derivable from the ledger — it exists to avoid summing the ledger on
every read, not as an independent source of truth.

## Model

| Field | Meaning |
|---|---|
| `OrganizationId` | Identity, and the lock target for all credit mutations |
| `CeilingAmount` | Maximum outstanding unpaid credit, in minor units |
| `ConsumedAmount` | Cached sum of the ledger; never authoritative |
| `Status` | `Active`, `Suspended`, `Closed` |
| `SuspendedReason` | Set only when `Status = Suspended` |

Column-level detail is in `/generated/schema.md`. Do not
restate it here.

## Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Active: onboarding complete
    Active --> Suspended: ceiling breach or manual action
    Suspended --> Active: cleared by finance
    Active --> Closed: contract ends
    Suspended --> Closed: contract ends
    Closed --> [*]
```

A `Suspended` account rejects new allocations and new captures but still
accepts returns and corrections — otherwise expiring allocations could not
release their unspent portion.

## Invariants

### INV-CREDIT-01 — Ceiling is never exceeded

The sum of captured spend plus outstanding allocations never exceeds
`CeilingAmount`, including under concurrent capture across separate baskets.

`verified_by`: `tests/Credit/CeilingTests.cs::CannotExceedCeilingUnderConcurrency`

### INV-CREDIT-02 — Cached total agrees with the ledger

`ConsumedAmount` equals the signed sum of the credit ledger for this
organisation at every transaction boundary.

`verified_by`: `tests/Credit/LedgerReconciliationTests.cs::CachedTotalMatchesLedger`

### INV-CREDIT-03 — Ledger entries are never mutated

No entry's `Amount`, `Direction`, or `OrganizationId` changes after insert.
Corrections are new entries referencing the original via `CorrectsEntryId`.

`verified_by`: `tests/Credit/LedgerImmutabilityTests.cs::EntriesAreAppendOnly`

### INV-CREDIT-04 — Closed accounts have a zero position

An account in `Closed` reconciles to zero outstanding credit. Closing with a
non-zero position is rejected.

`verified_by`: `tests/Credit/AccountLifecycleTests.cs::CannotCloseWithOutstandingCredit`
