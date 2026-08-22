---
description: Fresh-context review of documentation changes on this branch
argument-hint: [path] (default: all changed docs on the branch)
allowed-tools: Read, Grep, Glob, Bash, Task
---

Determine which documents changed:

```bash
git diff --name-only origin/HEAD...HEAD -- docs/ 2>/dev/null \
  || git diff --name-only HEAD -- docs/
```

Use `$ARGUMENTS` instead if a path was given.

If nothing changed, say so and stop.

---

## How to run the review

For EACH changed document, spawn a **separate** `doc-reviewer` subagent.

Do not review them in one pass. This is not fussiness: reviewing four documents
in one context produces exactly the drift the exemplar system exists to prevent
— the reviewer anchors on the first document it read rather than on the
exemplar, and by the fourth it is measuring consistency with your session
instead of consistency with the corpus.

Give each subagent exactly three things:

1. the document path
2. its type's exemplar path, from `.docmeta/profile.yaml` (an `exemplar:` value
   beginning `reference:` means `.docmeta/reference/<name>.md`)
3. `.docmeta/profile.yaml`

**Nothing else.** No session history, no rationale, no explanation of why the
document was written. That absence is the entire mechanism.

---

## How to report

Collect the verdicts into one table:

| Document | Value (cold) | H1–H4 | H5–H7 | Granularity | Verdict |
|---|---|---|---|---|---|

Then, for any document the reviewer would reject **on value**, put it first and
quote the reviewer's reasoning verbatim. That is the finding that matters. The
others are fixable; that one means the document should not exist, and a
well-written document that should not exist is worse than a badly written one
because it is more likely to be kept.

Also run the mechanical pass, so the human sees both:

```bash
python scripts/docs/validate.py --file <each changed doc> --homogeneity
```

**Do not defend the documents. Do not fix them. Report.**

If every verdict is ACCEPT, say so — but note it. A `doc-reviewer` that never
rejects is not a working reviewer, and that is a signal about the review, not a
compliment to the corpus.
