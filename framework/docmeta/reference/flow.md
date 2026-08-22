---
type: Flow
id: FLOW-authorize-request
title: Authorize a capacity request
description: The sequence from a client requesting capacity to that capacity being committed.
status: active
authored_by: human
tags: [cross-context, concurrency]
timestamp: 2026-01-14T00:00:00Z
code: [src/api/handlers/authorize.py]
verified_by: [tests/integration/test_authorize_flow.py]
derived_from: [ADR-0007]
---

<!--
CKF REFERENCE EXEMPLAR — Flow.

Read it for four things:
  1. ONE trigger. Two triggers means two documents, even when the steps overlap.
  2. The diagram and the prose steps mirror each other exactly.
  3. `Failure modes` states what is LEFT BEHIND at each step, not just that the
     step can fail. That section is the reason this document type exists.
  4. Every acceptance criterion has a stable id and names a real test.

The threshold for writing a Flow at all: two or more separate participants, or
ordering that is load-bearing. Single-context CRUD is a bullet list inside a
Domain document. A Flow per endpoint means nobody reads any of them.
-->

## Trigger

A client calls `POST /capacity/authorizations` with a tenant, an amount, and an
idempotency key.

## Participants

| Participant | Role |
|---|---|
| API handler | Validates the request and owns the transaction boundary |
| Capacity account | [Aggregate](/domain/capacity/tenant-capacity.md) that enforces the ceiling under lock |
| Reservation store | Holds the in-flight claim with an expiry |
| Entitlement service | External system that owns what the tenant is allowed — see [its contract](/interfaces/entitlement-service.md) |
| Event log | Records the committed outcome for downstream consumers |

## Sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API handler
    participant E as Entitlement service
    participant K as Capacity account
    participant R as Reservation store
    participant L as Event log

    C->>A: POST /capacity/authorizations
    A->>A: reject duplicate idempotency key
    A->>E: fetch entitlement (cached, 60s)
    E-->>A: ceiling, entitlement_version
    A->>K: lock account, read held
    alt held + amount <= ceiling
        K->>R: create reservation (expires in 90s)
        R-->>K: reservation id
        K->>K: held += amount
        A->>L: append authorized
        A-->>C: 201 with reservation id
    else insufficient headroom
        A-->>C: 409 with available amount
    end
```

1. The handler rejects the request if the idempotency key has been seen, returning the original outcome rather than re-authorising.
2. It fetches the tenant's [entitlement](/interfaces/entitlement-service.md), from a 60-second cache.
3. It takes the account lock, in the established order: tenant, then reservation.
4. If there is headroom, it creates a [reservation](/language/reservation.md) with a 90-second expiry, increments `held`, and appends an event.
5. It responds. The reservation is committed but not yet consumed; a later capture converts it, and expiry releases it if capture never comes.

## Failure modes

| Step fails | State left behind | Recovery |
|---|---|---|
| Entitlement service unreachable | Nothing written | Serve from the cache if it is under 10 minutes old, otherwise fail closed with 503. Failing open here would let a revoked tenant spend. |
| Lock acquisition times out | Nothing written | Return 503. The client retries with the same idempotency key, which is why the key is checked before anything else. |
| Reservation written, `held` update fails | Orphaned reservation, `held` understated | Both are in one transaction, so this cannot persist. If it is ever observed, INV-CAP-03 has been violated and reconciliation is the recovery. |
| Event append fails after commit | Capacity held, downstream unaware | The append is outside the transaction by design; the outbox retries. Downstream consumers must tolerate late events. |
| Client never captures | Capacity held until expiry | Lazy expiry releases it on the next read of that reservation. Nothing runs on a timer — see ADR-0007. |

## Acceptance criteria

- **AC-authorize-request-01** — Two concurrent authorisations that each fit individually but not together result in exactly one success · `tests/integration/test_authorize_flow.py::test_concurrent_partial_headroom`
- **AC-authorize-request-02** — Replaying an idempotency key returns the original outcome and does not hold capacity twice · `tests/integration/test_authorize_flow.py::test_idempotent_replay`
- **AC-authorize-request-03** — An entitlement service outage with a stale cache returns 503 rather than authorising · `tests/integration/test_authorize_flow.py::test_entitlement_outage_fails_closed`
- **AC-authorize-request-04** — An uncaptured reservation stops counting against the ceiling once expired · `tests/integration/test_authorize_flow.py::test_expired_reservation_frees_capacity`
