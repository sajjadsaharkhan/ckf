<!-- CKF template. Fill every <angle-bracket> placeholder and delete this comment.
     Reference exemplar: .docmeta/reference/decision.md — match its structure and altitude. -->

---
type: Decision
id: ADR-<NNNN>
title: <Short noun phrase naming the choice>
description: <One sentence. What was chosen, over what.>
status: active
authored_by: human
tags: [<context>, <concern>]
timestamp: {{TIMESTAMP}}
supersedes: []
related: []
---

## Context

<What forced a choice. The constraints that were real AT THE TIME. No solution
 language, no instructions. One or two paragraphs.>

## Decision

<What was chosen, in the past tense. One to three sentences.>

## Alternatives considered

### <Alternative A>

<Why it was genuinely viable, and the SPECIFIC reason it lost. "It was slower"
 is not a reason; "p99 rose from 11ms to 340ms under the sweep window" is.>

### <Alternative B>

<Same. Fewer than two alternatives means gate V2 was never tested.>

## Consequences

<What this costs. What it forecloses. What now becomes harder — including the
 ugly part. "Consequences: none" is always false.>

## Revisit when

<A falsifiable condition. Someone must be able to tell whether it has happened.>
