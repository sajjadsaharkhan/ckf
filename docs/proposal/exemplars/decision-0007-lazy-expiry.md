# Decision — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Decision
id: ADR-0007
title: Lazy allocation expiry at read time
description: Allocations expire on read rather than by a scheduled sweep job.
status: active
authored_by: human
tags: [credit, lifecycle]
timestamp: 2026-05-04T00:00:00Z
supersedes: []
related: [/domain/credit/allocation.md]
```

## Context

Allocations carry an expiry timestamp tied to the billing cycle. Once expired,
the unspent portion must return to the organisation's available ceiling, and no
capture may draw against them.

At the point of this decision we had roughly 40,000 active allocations across
900 organisations, with the largest organisation holding about 3,000. Expiry
clusters heavily at cycle boundaries — most allocations in an organisation
expire within the same minute.

## Decision

Allocations are evaluated for expiry at read time. Any read path that loads an
allocation checks its expiry, and the first read after expiry performs the
return-to-ceiling ledger entry under the organisation's row lock. No scheduled
job sweeps for expired allocations.

## Alternatives considered

### Scheduled sweep job in CronService

The obvious approach, and it was implemented first in a spike. It failed on
lock contention. Because expiry clusters at cycle boundaries, the sweep
acquires the organisation-level row lock for every allocation in a burst — for
the largest organisation, roughly 3,000 lock acquisitions in a few seconds
against the same row. During the spike this blocked live capture attempts for
that organisation for 11 seconds, which is a customer-visible checkout failure.
Batching the returns into one ledger entry per organisation would fix the
contention but loses the per-allocation audit trail that Finance requires for
invoice reconciliation.

### Expiry as a computed column with no ledger entry

Treat expiry as derived — never write a return entry, and compute available
credit as `ceiling - sum(unexpired allocations)`. This is clean and has no
contention at all. It lost because it makes the ledger no longer the sole
source of truth for available credit: two code paths would compute
availability, one from the ledger and one from allocation state, and they would
disagree the first time a clock skewed. The append-only ledger being the single
authority is a property we were not willing to trade for this.

## Consequences

- Every allocation read path must handle the expiry-and-return case, including
  paths that only intended to read. This is a real complexity cost paid at
  roughly a dozen call sites.
- An allocation that is never read again never produces its return entry. The
  organisation's available credit is understated until something reads it. We
  accept this: cycle close reads every allocation, so the error cannot survive
  a cycle boundary.
- Return entries are written under the same lock as capture, so the ordering
  in the ledger stays meaningful for reconciliation.
- Load is spread across normal traffic rather than concentrated at cycle
  boundaries.

## Revisit when

An organisation exceeds roughly 20,000 concurrent allocations, at which point
cycle-close reads become their own burst and the contention we avoided
reappears at the boundary we moved work to.
