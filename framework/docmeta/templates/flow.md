<!-- CKF template. Fill every <angle-bracket> placeholder and delete this comment.
     Reference exemplar: .docmeta/reference/flow.md — match its structure and altitude. -->

---
type: Flow
id: FLOW-<verb>-<object>
title: <Verb the object>
description: <One sentence. The trigger and the outcome. No conjunctions.>
status: active
authored_by: human
tags: [cross-context, <concern>]
timestamp: {{TIMESTAMP}}
code: [<entry point>]
verified_by: [<integration test>]
derived_from: []
---

## Trigger

<The single event that starts this. One sentence. Two triggers means two
 documents, even when the steps overlap.>

## Participants

| Participant | Role |
|---|---|
| <name> | <what it is responsible for in this sequence> |

## Sequence

```mermaid
sequenceDiagram
    participant A as <participant>
    participant B as <participant>
    A->>B: <message>
```

1. <Step, mirroring the diagram.>

## Failure modes

| Step fails | State left behind | Recovery |
|---|---|---|
| <step> | <what is inconsistent afterwards> | <what fixes it> |

<This is the section the document exists for. A Flow without it is a diagram of
 the happy path.>

## Acceptance criteria

- **AC-<flow-slug>-01** — <falsifiable statement> · `<path/to/test>::<SymbolName>`
