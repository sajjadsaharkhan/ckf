---
type: Decision
id: ADR-0007
title: Lazy expiry over a scheduled sweep
description: Reservations expire on read rather than being cleared by a background job.
status: active
authored_by: human
tags: [core, concurrency]
timestamp: 2026-01-14T00:00:00Z
supersedes: []
related: []
---

<!--
CKF REFERENCE EXEMPLAR — Decision.

This is a complete, realistic document in a deliberately neutral domain. It is
what the validator and the doc-reviewer compare a draft against until this
project promotes one of its own documents to be the exemplar.

Read it for four things:
  1. `Context` states the forces, with no solution language.
  2. Each alternative names the SPECIFIC reason it lost, not a general one.
  3. `Consequences` records what this costs, including the ugly part.
  4. `Revisit when` is falsifiable — you could tell whether it has happened.

Nothing here instructs future code. The instruction that came out of this
decision lives in a Rule that links back with `derived_from: [ADR-0007]`.
-->

## Context

[Reservations](/language/reservation.md) hold capacity for an in-flight operation and must be released if
that operation never completes. At the time of this decision roughly 4% of
reservations were abandoned, and the abandoned rows accumulated until something
removed them.

Two forces constrained the choice. Reads of the reservation table happen on
every request in the hot path, so anything that adds contention there is
expensive. And the table is partitioned by tenant, so any operation that scans
it globally touches every partition at once.

## Decision

We chose to expire reservations lazily. A read that encounters a reservation
past its expiry treats it as absent and deletes it opportunistically in the
same transaction. No scheduled job runs.

## Alternatives considered

### A scheduled sweep job

The obvious approach, and the one we started with. A job would run every minute
and delete expired rows in batches.

It lost on lock contention. The sweep acquires row locks across every tenant
partition, and during the sweep window the p99 of the hot-path read rose from
11ms to 340ms in load testing. Batching narrowed the window but did not remove
it, because the contention is with the read, not with the batch size. Making
the sweep tenant-scoped would have meant one job per tenant, which does not
scale past a few hundred tenants.

### Database-level TTL

The storage engine supports row expiry natively, which would have cost us no
code at all.

It lost on observability. Native expiry deletes rows without emitting anything
we can subscribe to, and we need the release event to credit the capacity back
to the tenant's available pool. Reconstructing that from a periodic diff of the
table is exactly the sweep we were trying to avoid.

## Consequences

Expired rows persist until something reads them. A tenant whose traffic stops
leaves rows behind indefinitely, so the table is larger than the live set — in
practice about 6% larger, which we accept.

Anything that counts reservations must filter by expiry itself. This is a real
sharp edge: a query that forgets the filter silently over-counts, and it will
not fail, it will just be wrong. That is why the derived Rule exists and why
the repository exposes no unfiltered accessor.

Reporting queries that read the table directly see rows the application
considers gone. Analytics consumes a projection rather than the table for this
reason.

## Revisit when

Reservation rows exceed 20% of the live set, or a storage engine we are already
on gains a TTL that emits a change event we can subscribe to.
