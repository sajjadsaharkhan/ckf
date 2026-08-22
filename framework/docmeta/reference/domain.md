---
type: Domain
id: DOM-tenant-capacity
title: Tenant capacity account
description: The consistency boundary that governs how much capacity a tenant may hold at once.
status: active
authored_by: human
tags: [core, data-model]
timestamp: 2026-01-14T00:00:00Z
code: [src/domain/capacity/]
related: []
---

<!--
CKF REFERENCE EXEMPLAR — Domain.

Read it for four things:
  1. `Model` lists the fields that carry MEANING, not the schema. Column types,
     nullability, and indexes belong to the schema and its generated reference;
     a hand-copied column list is a time bomb.
  2. `Lifecycle` states which transitions are legal, which is the thing reading
     an entity class will not tell you.
  3. Every invariant has a stable id and a live test. An invariant with neither
     is a wish.
  4. It covers ONE aggregate. A document covering four is four documents.

Invariants live here rather than in their own document type because an
invariant cannot be understood without the aggregate it constrains — splitting
them produces two documents that are always read together, which is the
definition of over-splitting. The generated register at generated/invariants.md
gives the flat cross-aggregate view when someone wants it.
-->

## Purpose

A tenant may hold capacity through many concurrent [reservations](/language/reservation.md), and the total
must never exceed what the tenant is entitled to. That total is the thing that
must be consistent, so the account — not the individual reservation — is the
aggregate root and the unit of locking.

Grouping them this way means a reservation can never be created without the
account observing it, which is what makes the ceiling enforceable under
concurrency rather than merely usually true.

## Model

| Field | Meaning |
|---|---|
| `tenant_id` | Identity of the holder. Immutable for the account's lifetime. |
| `ceiling` | Maximum capacity the tenant may hold at once. Changed only by an explicit entitlement change, never as a side effect of usage. |
| `held` | Sum of capacity across live reservations ([term](/language/reservation.md)). Derived state, but stored, because recomputing it on every authorisation would require reading every reservation under lock. |
| `state` | Lifecycle position. See below. |
| `entitlement_version` | Incremented whenever `ceiling` changes. Lets an in-flight authorisation detect that it read a stale ceiling. |

`available` is deliberately not stored. It is `ceiling - held`, and storing it
would create a third number that can disagree with the other two.

## Lifecycle

```mermaid
stateDiagram-v2
    [*] --> provisioning
    provisioning --> active: entitlement confirmed
    provisioning --> rejected: entitlement denied
    active --> suspended: administrative action
    suspended --> active: reinstated
    active --> closing: closure requested
    suspended --> closing: closure requested
    closing --> closed: held reaches zero
    closed --> [*]
```

The transition worth understanding is `closing → closed`. Closure does not
cancel live reservations; it stops new ones and waits. An account therefore
sits in `closing` for as long as its longest outstanding operation, and code
that treats `closing` as terminal will release capacity that is still in use.

## Invariants

### INV-CAP-01 — Held capacity never exceeds the ceiling

At the end of any transaction, `held <= ceiling`. This holds across concurrent
authorisations, which is the case that matters: two requests each seeing
sufficient headroom must not both succeed when only one fits.

`verified_by`: tests/domain/capacity/test_ceiling.py::test_concurrent_authorisations_respect_ceiling

### INV-CAP-02 — Held capacity is never negative

Releasing capacity that was never held is a bug in the caller, and the
aggregate rejects it rather than absorbing it into a negative balance that
later looks like free headroom.

`verified_by`: tests/domain/capacity/test_ceiling.py::test_release_beyond_held_is_rejected

### INV-CAP-03 — Held capacity equals the sum of live reservations

The stored aggregate and the reservations it summarises cannot disagree. This
is the invariant that lazy expiry puts under the most pressure, since an
expired reservation is no longer live but its row still exists.

`verified_by`: tests/domain/capacity/test_reconciliation.py::test_held_matches_live_reservations

### INV-CAP-04 — A closed account holds nothing

`state == closed` implies `held == 0`. An account that closes while holding
capacity has leaked it, and nothing downstream will ever release it.

`verified_by`: tests/domain/capacity/test_lifecycle.py::test_closed_account_holds_nothing
