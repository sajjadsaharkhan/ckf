<!-- CKF template. Fill every <angle-bracket> placeholder and delete this comment.
     Reference exemplar: .docmeta/reference/rule.md — match its structure and altitude. -->

---
type: Rule
id: RULE-<concern>
title: <Concern> conventions
description: <One sentence naming the concern. No conjunctions.>
status: active
authored_by: human
tags: [<context>, <concern>]
timestamp: {{TIMESTAMP}}
paths:
  - <glob that matches exactly the files this applies to>
code: [<the most stable anchor that is still specific>]
derived_from: []
---

## Rules

- <MUST|MUST NOT|SHOULD|SHOULD NOT|MAY> <instruction>; <at most one clause of rationale>.

<Seven bullets is the ceiling. Beyond that the file is two concerns.
 Justification longer than one clause belongs in a Decision, linked above.>

## Examples

### <Which rule this illustrates>

Wrong — <what actually went wrong, from a real incident or review>:

```<language>
<the mistake>
```

Right:

```<language>
<the fix>
```
