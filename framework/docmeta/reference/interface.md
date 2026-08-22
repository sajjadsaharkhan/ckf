---
type: Interface
id: IFACE-entitlement-service
title: Entitlement service
description: The upstream system that owns what each tenant is allowed to hold.
status: active
authored_by: human
tags: [core, integration]
timestamp: 2026-01-14T00:00:00Z
code: [src/integration/entitlement/]
related: []
owner: platform-team
resource: https://internal.example.invalid/entitlement/docs
---

<!--
CKF REFERENCE EXEMPLAR — Interface.

Read it for four things:
  1. It contains NO endpoint list and NO request/response schemas. Those are
     generated from the contract. This document owns what no schema captures.
  2. `Error taxonomy` says which errors are RETRYABLE, which is the fact that
     is only ever learned during an incident.
  3. `Known deviations` is the highest-value section: where reality differs
     from their documentation.
  4. Every external claim is cited. An agent asserting "their timeout is 8s"
     should be traceable to a source rather than to a hallucination.

This type decays on a 90-day clock because external contracts change without
telling us. Bumping the timestamp without re-verifying is the single most
corrosive action available in this framework: it converts a known unknown into
a false claim of freshness.
-->

## Contract semantics

The entitlement service is the source of truth for a tenant's ceiling. We cache
its answer for 60 seconds and treat the cached value as authoritative within
that window.

A response carries an `entitlement_version` that increments on every change.
The version is what makes a stale read detectable: an authorisation that
committed against version 4 can be identified after the fact if the tenant is
now on version 5. We do not attempt to prevent the stale read, only to detect
it, because preventing it would mean a synchronous call inside the lock.

The service is strongly consistent for reads of a single tenant and eventually
consistent across tenants. Nothing we do depends on cross-tenant ordering.

## Error taxonomy

| Signal | Meaning | Retryable |
|---|---|---|
| `404` | Tenant is unknown to entitlement, not "has no entitlement" | No — treat as a hard denial |
| `409 stale_version` | The version we sent has been superseded | Yes, after re-reading |
| `429` | Rate limited; `Retry-After` is present and accurate | Yes, honouring the header |
| `503` | Dependency of theirs is down | Yes, with backoff and a cap of 3 |
| `200` with `status: "pending"` | Entitlement is being recalculated | Yes — see deviations below |

The `200` row is the one that matters. A status-code-only client treats it as
success and reads a ceiling of zero, which denies every request for that tenant
until the recalculation finishes.

## Retry and idempotency

Reads are safe to retry unconditionally. There are no writes on this contract.

Our timeout is 2 seconds against an observed p99 of 340ms. The gap is
deliberate and larger than it looks like it needs to be: during their monthly
recalculation window the p99 rises to roughly 1.4 seconds, and a tighter
timeout turned a slow window into an outage for us in the incident on
2025-11-03 [2].

We retry at most three times with exponential backoff starting at 100ms, and
never retry inside a held lock — the retry happens before the account lock is
taken, which is why the sequence in the authorisation flow fetches entitlement
first.

## Known deviations

Their documentation states that a pending recalculation returns `202` [1]. It
returns `200` with a body-level `status` field. This has been true since at
least March 2025 and was confirmed with their team in the thread linked from
the incident review [2]. Treat the body as authoritative and the status code as
advisory.

Their `Retry-After` header is in seconds despite being documented as
milliseconds [1]. Honouring the documented unit produces a 1000× shorter delay
and a retry storm.

Rate limits are documented as per-tenant but are enforced per-caller. Our
observed ceiling is roughly 600 requests per minute across all tenants, which
is why the 60-second cache exists at all.

# Citations

[1] Entitlement service API reference, retrieved 2026-01-12 — https://internal.example.invalid/entitlement/docs
[2] Incident review 2025-11-03, entitlement timeout cascade — internal incident tracker INC-2211
