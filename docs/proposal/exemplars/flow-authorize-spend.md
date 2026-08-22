# Flow — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Flow
id: FLOW-authorize-spend
title: Authorize spend
description: How a basket checkout draws down a user's allocation and becomes a captured ledger entry.
status: active
authored_by: human
tags: [cross-context, money]
timestamp: 2026-08-02T00:00:00Z
code:
  - src/Spend/Handlers/AuthorizeSpendHandler.cs
  - src/Spend/Handlers/CaptureSpendHandler.cs
  - src/Spend/Reservations/RedisReservationStore.cs
verified_by:
  - tests/Integration/AuthorizeSpendTests.cs
derived_from: [ADR-0009]
related: [/operations/redis-reservation-leak.md]
```

## Trigger

Core emits a basket checkout event for a user whose organisation has an active
credit account.

## Participants

| Participant | Role |
|---|---|
| Core/Basket | Emits checkout; later confirms or abandons the order |
| Spend API | Authorises, reserves, and captures |
| Redis | Holds the reservation with a TTL |
| MySQL | Holds the allocation and the credit ledger |
| Rule engine | Advises on spend eligibility; fail-open |

## Sequence

```mermaid
sequenceDiagram
    participant Core
    participant Spend
    participant Rules as Rule engine
    participant Redis
    participant DB as MySQL

    Core->>Spend: checkout(basketId, userId, amount, idempotencyKey)
    Spend->>Rules: eligible(userId, amount)
    Rules-->>Spend: allow | deny | timeout→allow
    Spend->>DB: SELECT allocation FOR UPDATE
    Note over Spend,DB: lazy expiry check here (ADR-0007)
    Spend->>Redis: SET reservation TTL=15m
    Spend-->>Core: authorised(reservationId)
    Core->>Spend: confirm(reservationId, idempotencyKey)
    Spend->>DB: INSERT ledger entry (capture)
    Spend->>Redis: DEL reservation
    Spend-->>Core: captured
```

1. Core sends checkout with the caller's idempotency key.
2. Spend consults the rule engine. A timeout is treated as allow (ADR-0011).
3. Spend locks the allocation row, applying lazy expiry if due.
4. Spend writes a reservation to Redis with a 15-minute TTL. **The reservation
   is not a ledger entry.** Reserved credit is deducted from availability by
   reading Redis alongside the ledger.
5. Core confirms. Spend writes the capture entry and deletes the reservation.

## Failure modes

| Step fails | State left behind | Recovery |
|---|---|---|
| Rule engine timeout | None | Fail open; proceed as allowed |
| Lock acquisition times out | None | Return 503; Core retries with the same key |
| Redis unavailable at step 4 | None | Reject the checkout. Availability cannot be computed without reservations, and proceeding risks breaching INV-CREDIT-01 |
| Core never confirms | Reservation held until TTL | TTL releases it; no ledger entry ever existed |
| Crash between capture insert and Redis delete | Orphaned reservation, credit double-counted as unavailable | TTL clears within 15 minutes. See the runbook `/operations/redis-reservation-leak.md` |
| Duplicate confirm with the same key | None | Idempotency key makes the second insert a no-op |

The crash-between-capture-and-delete window is the reason this document exists.
It is invisible in any single file and understates available credit for up to
fifteen minutes.

## Acceptance criteria

- **AC-authorize-spend-01** — A capture never pushes the organisation past its
  ceiling, including under concurrent baskets ·
  `tests/Integration/AuthorizeSpendTests.cs::ConcurrentCapturesRespectCeiling`
- **AC-authorize-spend-02** — A rule-engine timeout results in an authorised
  checkout · `...::RuleEngineTimeoutFailsOpen`
- **AC-authorize-spend-03** — Confirming twice with the same idempotency key
  produces exactly one ledger entry · `...::DuplicateConfirmIsIdempotent`
- **AC-authorize-spend-04** — An expired allocation rejects capture even when a
  live reservation exists · `...::ExpiredAllocationRejectsCapture`
