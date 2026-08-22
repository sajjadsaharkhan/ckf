# Term — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Term
id: TERM-allocation
title: Allocation
description: A time-limited grant of spending capacity from an organisation's ceiling to one of its users, valid within a single billing cycle.
status: active
authored_by: human
tags: [credit]
timestamp: 2026-06-11T00:00:00Z
related: [/language/ceiling.md, /language/reservation.md]
```

## Definition

An allocation is permission for one user to spend up to a stated amount, on
behalf of their organisation, before a stated expiry. It is granted from the
organisation's ceiling and returns to that ceiling unspent at expiry.

An organisation admin creates allocations. Users do not request them and cannot
transfer them.

## Not to be confused with

**A wallet balance.** An allocation is not money held on the user's behalf. It
expires, it does not roll over between cycles, and the organisation is not
charged for the unspent portion — only for what is actually captured.

**A ceiling.** The ceiling is the organisation's total outstanding limit.
Allocations are drawn from it and their sum may not exceed it.
