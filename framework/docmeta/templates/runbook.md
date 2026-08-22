<!-- CKF template. Fill every <angle-bracket> placeholder and delete this comment.
     Reference exemplar: .docmeta/reference/runbook.md — match its structure and altitude. -->

---
type: Runbook
id: RUN-<symptom>
title: <Symptom, as an on-call engineer would name it>
description: <One sentence. What is broken, observably.>
status: active
authored_by: human
tags: [<context>, lifecycle]
timestamp: {{TIMESTAMP}}
related: []
owner: <person or team who gets the decay warning>
---

## Symptom

<What the engineer is looking at right now: the alert name, the log line, the
 dashboard panel. Name the document after this, not after the cause.>

## Confirm

<How to verify it is real before acting. Exact commands. Half of all pages are
 something else.>

```<language>
<command>
```

## Procedure

1. <Step, with the exact command.>

   ```<language>
   <command>
   ```

## Escalate when

<The condition, and to whom. Be specific about what "worse" looks like.>

## Do not

**Do not <tempting action>.** <Why it makes things worse, and what it destroys —
 usually the evidence needed to find the real cause.>
