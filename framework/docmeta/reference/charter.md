---
type: Charter
id: CHARTER
title: Capacity Service
description: The system that decides whether a tenant may hold more of a shared resource.
status: active
authored_by: human
tags: [platform]
timestamp: 2026-01-14T00:00:00Z
---

<!--
CKF REFERENCE EXEMPLAR — Charter.

Read it for four things:
  1. `Not our responsibility` is the section that earns the document. A charter
     that excludes nothing has not done its job.
  2. Every exclusion names the system that DOES own it, so the reader has
     somewhere to go.
  3. No roadmap. If a sentence would be false in six months, it is not charter
     material.
  4. It fits on one screen. This is the cheapest high-value context in the
     corpus and it is loaded on every session, so length is a real cost.

Expect two or three edits a year. More than that means it has absorbed content
belonging to another type — usually architecture detail, which belongs in
Decisions and Domain documents.
-->

## Purpose

The Capacity Service answers one question: may this tenant hold this much of
the shared resource, right now? It enforces the answer under concurrency, which
is the part that cannot be done correctly by each caller independently.

It exists as a separate system because the enforcement point must be single. A
ceiling checked in three services is a ceiling that three services can each
satisfy simultaneously, and the resulting over-commitment is invisible until
the resource runs out.

## Owned responsibilities

| Bounded context | Responsibility |
|---|---|
| Capacity | The [account aggregate](/domain/capacity/tenant-capacity.md): ceilings, held totals, and the invariant that one never exceeds the other |
| Reservation | [Time-limited claims](/language/reservation.md), their expiry, and the release path |
| Reconciliation | Detecting and repairing divergence between held totals and live claims |

## Not our responsibility

| Excluded | Owned by |
|---|---|
| What a tenant is entitled to hold | Entitlement service — we read ceilings, we never set them |
| Billing or metering of consumed capacity | Metering pipeline, which consumes our events |
| Provisioning the underlying resource | Infrastructure platform |
| Tenant identity, authentication, and roles | Identity service |
| Retrying a caller's failed operation | The calling service; we return a definite answer and do not queue |
| Long-term storage of authorisation history | Event log, beyond our 30-day operational window |

The first row is the one that gets argued about. Requests to "just let us bump
the ceiling here" arrive regularly and are always refused: a ceiling changed in
two places diverges, and the next entitlement sync silently reverts whichever
copy is ours.

## Integration points

Inbound: a synchronous HTTP API used by any service that needs to hold
capacity. One endpoint family, deliberately narrow.

Outbound: entitlement reads, cached for 60 seconds. See the [entitlement
interface](/interfaces/entitlement-service.md) document for the semantics that matter.

Emitted: authorisation, capture, and release events to the event log,
at-least-once with no cross-tenant ordering guarantee. Consumers must be
idempotent; we do not deduplicate on their behalf.
