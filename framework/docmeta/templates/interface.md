<!-- CKF template. Fill every <angle-bracket> placeholder and delete this comment.
     Reference exemplar: .docmeta/reference/interface.md — match its structure and altitude. -->

---
type: Interface
id: IFACE-<system>
title: <System>
description: <One sentence. What we exchange with them.>
status: active
authored_by: human
tags: [<context>, integration]
timestamp: {{TIMESTAMP}}
code: [<our client implementation>]
related: []
owner: <person or team who gets the decay warning>
resource: <their documentation URL>
---

## Contract semantics

<What the contract MEANS beyond its shape: consistency guarantees, ordering,
 what a success response actually implies. Never the endpoint list or the
 schemas — those are generated.>

## Error taxonomy

| Signal | Meaning | Retryable |
|---|---|---|
| `<code>` | <what it actually indicates, which may differ from the name> | <yes/no + condition> |

## Retry and idempotency

<Their guarantees, our policy, and WHY those numbers. A timeout with no
 reasoning behind it gets tuned by whoever is on call next.>

## Known deviations

<Where reality differs from their documentation. The highest-value section.
 "None observed" is an acceptable answer; silence is not.>

# Citations

[1] <source for every external claim above>
