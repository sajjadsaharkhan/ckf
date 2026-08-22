# Charter — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Charter
id: CHARTER
title: B2BCredit
description: Postpaid credit allocation and per-cycle invoicing for organisations on the food delivery platform.
status: active
authored_by: human
tags: [platform]
timestamp: 2026-08-17T00:00:00Z
```

## Purpose

B2BCredit lets an organisation hold a credit ceiling, distribute time-limited
spending allocations to its users, and receive one invoice per billing cycle
based on actual spend. It is postpaid: users spend against an allocation first
and the organisation is billed afterwards.

The system exists because organisational spending has a different shape from
consumer spending. An organisation needs a ceiling it cannot exceed, delegation
to named users with expiry, and a single reconcilable invoice per period. None
of those three properties fit a consumer wallet.

## Owned responsibilities

| Bounded context | Responsibility |
|---|---|
| Identity | Organisations, members, and the roles that govern allocation |
| Credit | The organisation's ceiling and the append-only credit ledger |
| Cycle | Billing periods, their boundaries, and cycle close |
| Spend | Reservation and capture of user spend against an allocation |
| Billing | Immutable per-cycle invoices derived from captured spend |

## Not our responsibility

| Excluded | Owned by |
|---|---|
| Executing payments and settlement | PayPal (internal payment service) |
| Consumer wallet balances and top-ups | Wallet |
| Basket, catalogue, and order lifecycle | Core (legacy PHP monolith) |
| Pricing and promotion rules | Rule-engine service |
| Dunning and collections after invoice issue | Finance systems |
| Tax calculation | Finance systems |

This table is the reason the Charter exists. When someone proposes that
B2BCredit "just handle" a refund to a card, the answer is in this table, not in
a meeting.

## Integration points

- **Core/Basket** — emits basket events; B2BCredit authorises spend against them.
- **PayPal** — invoked at settlement; B2BCredit never holds funds.
- **Rule engine** — consulted for spend eligibility; failure is fail-open.
- **Reporting/BI** — reads invoices; no write path into B2BCredit.
