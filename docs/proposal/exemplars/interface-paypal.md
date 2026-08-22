# Interface — exemplar

The frontmatter below is part of the lesson: it shows the exact field
usage this type requires. In the real bundle this file lives at its
canonical path and the block is true YAML frontmatter.

```yaml
type: Interface
id: IFACE-paypal
title: PayPal payment service
description: Settlement contract with the internal payment service that executes transfers on invoice issue.
status: active
authored_by: human
tags: [integration, billing]
timestamp: 2026-08-05T00:00:00Z
code: [src/Integration/PayPal/]
owner: sajjad
resource: https://internal.example/paypal/docs
related: [/flows/close-cycle-and-invoice.md]
```

## Contract semantics

PayPal executes transfers; it does not hold state on our behalf. A settlement
request is a request to move money, and its acceptance is not confirmation that
money moved. Confirmation arrives on a separate callback, which may precede our
own response handling under load.

Requests are keyed by our `settlementReference`. PayPal treats that key as
unique for 24 hours and will reject a reuse after that window with a
successful-looking response — see Known deviations.

## Error taxonomy

| Signal | Meaning | Retryable |
|---|---|---|
| HTTP 5xx | Their infrastructure | Yes, with backoff |
| HTTP 429 | Rate limited | Yes, honour `Retry-After` |
| HTTP 200, `body.code = ACCEPTED` | Queued for execution | n/a |
| HTTP 200, `body.code = REJECTED_*` | Business rejection | **No** |
| HTTP 200, `body.code = DUPLICATE` | Key already used | No — treat as success only after verifying via lookup |
| HTTP 400 | Malformed; our bug | No |

## Retry and idempotency

Their retry is **not** idempotent without our `settlementReference`. A retried
request without the key executes a second transfer.

Our policy: 3 attempts, exponential backoff from 2s, 8-second per-attempt
timeout. The 8 seconds is deliberate — observed p99 is about 4s, and during the
March 2026 incident a 2-second timeout produced a retry storm that made their
queue depth worse and extended the outage by roughly 20 minutes.

## Known deviations

- **200 with a body-level error.** The most important item on this page. Status
  code alone does not indicate success. Code that checks only
  `response.IsSuccessStatusCode` silently loses every business rejection.
- **`DUPLICATE` after 24 hours.** Reusing a `settlementReference` more than 24
  hours later returns `DUPLICATE`, but the original transfer may not exist in
  their system any more. Always confirm via lookup before treating `DUPLICATE`
  as success.
- **Callback ordering.** The confirmation callback can arrive before our
  synchronous response is processed. Handlers must be order-independent.
- **Their documentation states callbacks are at-most-once.** Observed behaviour
  is at-least-once; we have seen duplicates twice since January.

# Citations

[1] Internal payment service integration guide, revision 2026-04
[2] Incident review INC-2026-0311, retry storm during settlement
