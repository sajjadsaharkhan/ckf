---
type: Term
id: TERM-reservation
title: Reservation
description: A time-limited claim on a tenant's capacity, held while an operation is in flight.
status: active
authored_by: human
tags: [core]
timestamp: 2026-01-14T00:00:00Z
related: []
synonyms: [hold, capacity-hold, allocation]
---

<!--
CKF REFERENCE EXEMPLAR — Term.

Read it for three things:
  1. The `description` IS the glossary entry. The generated glossary renders it
     verbatim, so a lazy description produces a visibly useless index line.
  2. `Not to be confused with` does the real work. If nothing is confusable
     with the word, it is probably too obvious to need a definition.
  3. `synonyms` feeds vocabulary-drift detection: when the codebase starts
     saying "hold" more often than "reservation", something is wrong — and it
     may well be the glossary rather than the code.

The gate a Term must pass is not "is this word used here" but "does this word
survive a rename of the class implementing it, and do people who never read the
code use it?" `ReservationContext` fails both. `Reservation` passes both.

Terms are the one type where micro-documents are correct, because the retrieval
unit and the claim unit coincide: a query about one word wants one definition,
not forty.
-->

## Definition

A reservation is a claim on a tenant's capacity that is held for a bounded
period while an operation completes. It counts against the tenant's ceiling
from the moment it is created, and stops counting when it is captured,
released, or expires.

Reservations are how the system stays correct without holding a lock for the
duration of a slow operation: the capacity is committed immediately, the work
happens outside the lock, and the claim resolves one way or another.

## Not to be confused with

**Capacity.** Capacity is the resource; a reservation is a temporary claim on
it. A tenant has capacity whether or not any reservations exist.

**Capture.** Capture is the act of converting a reservation into permanent
consumption. An uncaptured reservation eventually disappears; captured capacity
does not.

**Lock.** A lock is a concurrency primitive held for microseconds inside a
transaction. A reservation is domain state held for up to 90 seconds and
visible to other requests. Code that treats them as interchangeable will either
hold locks far too long or fail to serialise correctly.
