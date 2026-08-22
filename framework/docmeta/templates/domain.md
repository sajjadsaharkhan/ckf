<!-- CKF template. Fill every <angle-bracket> placeholder and delete this comment.
     Reference exemplar: .docmeta/reference/domain.md — match its structure and altitude. -->

---
type: Domain
id: DOM-<aggregate>
title: <Aggregate name>
description: <One sentence. What consistency this aggregate is responsible for.>
status: active
authored_by: human
tags: [<context>, data-model]
timestamp: {{TIMESTAMP}}
code: [<path to the aggregate root>]
related: []
---

## Purpose

<Why this is a consistency boundary — what must be true together, and why that
 forces these things into one aggregate. One paragraph.>

## Model

<Fields that carry MEANING. Not the schema; link to the generated reference for
 column-level truth.>

| Field | Meaning |
|---|---|
| `<field>` | <what it means, and what it must never be used for> |

## Lifecycle

<States and the legal transitions between them. Add a mermaid stateDiagram if
 it is non-trivial. Call out the transition people get wrong.>

## Invariants

### INV-<CTX>-01 — <short name>

<The property, stated so it can be falsified. Say WHICH case matters — usually
 the concurrent one.>

`verified_by`: <path/to/test>::<SymbolName>
