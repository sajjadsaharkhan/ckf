---
type: Rule
id: RULE-persistence
title: Persistence conventions
description: Required practice for code that touches persistent state.
status: active
authored_by: human
tags: [core, data-model]
timestamp: 2026-01-14T00:00:00Z
paths:
  - src/**/persistence/**
  - src/**/repositories/**
code: [src/persistence/]
derived_from: [ADR-0007]
---

<!--
CKF REFERENCE EXEMPLAR — Rule.

Read it for four things:
  1. Every bullet opens with a modal verb. No bullet describes; each instructs.
  2. Rationale is at most one clause. The reasoning lives in ADR-0007, one hop
     away via `derived_from` — a Rule carrying paragraphs is a Decision wearing
     a Rule's clothes, and it costs context on every single edit.
  3. Examples are REAL code from a REAL mistake, one wrong and one right.
  4. `paths` scopes the load, so this file reaches the agent exactly when it is
     editing persistence code and never otherwise.

Note what is NOT here: nothing an analyzer could enforce. "Repositories must not
reference the HTTP layer" is absent because an architecture test asserts it, and
prose that duplicates executable enforcement rots into contradiction with it.
-->

## Rules

- MUST filter [reservations](/language/reservation.md) by expiry in every query that counts or lists them;
  expiry is lazy, so the storage layer still holds expired rows.
- MUST NOT add an accessor that returns reservations without the expiry filter,
  including for reporting.
- MUST declare monetary columns with explicit precision and scale; the default
  numeric type silently truncates to a lower scale on this engine.
- MUST perform read-modify-write on capacity under a row lock taken in the same
  transaction as the write.
- MUST NOT acquire the tenant lock while holding a reservation lock; the
  established order is tenant, then reservation.
- SHOULD express a multi-row state change as one statement rather than a loop of
  single-row writes.
- MAY read through a replica for queries that tolerate staleness, provided the
  handler is annotated as such.

## Examples

### Expiry filtering

Wrong — this counted rows the application considers gone, and reported tenants
as being over capacity when they were not:

```python
def count_active(self, tenant_id):
    return self.session.query(Reservation).filter(
        Reservation.tenant_id == tenant_id
    ).count()
```

Right:

```python
def count_active(self, tenant_id, *, now):
    return self.session.query(Reservation).filter(
        Reservation.tenant_id == tenant_id,
        Reservation.expires_at > now,
    ).count()
```

### Lock ordering

Wrong — this deadlocked against the capacity-release path, which takes the
locks in the opposite order:

```python
with lock_reservation(reservation_id):
    with lock_tenant(tenant_id):
        release(reservation_id)
```

Right:

```python
with lock_tenant(tenant_id):
    with lock_reservation(reservation_id):
        release(reservation_id)
```
