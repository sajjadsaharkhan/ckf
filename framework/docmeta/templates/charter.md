<!-- CKF template. Fill every <angle-bracket> placeholder and delete this comment.
     Reference exemplar: .docmeta/reference/charter.md — match its structure and altitude. -->

---
type: Charter
id: CHARTER
title: <System name>
description: <One sentence. What this system is for. No conjunctions.>
status: active
authored_by: human
tags: [{{DEFAULT_CONTEXT}}]
timestamp: {{TIMESTAMP}}
---

## Purpose

<Why this system exists as a separate thing. What question it answers that
 nothing else answers. Two paragraphs at most.>

## Owned responsibilities

| Bounded context | Responsibility |
|---|---|
| <context> | <what it owns> |

## Not our responsibility

| Excluded | Owned by |
|---|---|
| <responsibility people assume is ours> | <the system that actually owns it> |

<A charter that excludes nothing has not done its job. Name the arguments that
 recur, and settle them here.>

## Integration points

<Inbound, outbound, emitted. Top level only — the semantics of each contract
 belong in an Interface document.>
