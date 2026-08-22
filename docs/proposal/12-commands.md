# 12 — Claude Code Commands

Four commands. Each has a distinct trigger, and none of them writes to the corpus without showing a diff first.

| Command | Trigger | Frequency |
|---|---|---|
| `/doc <candidate>` | A human notices something worth capturing | Several times a week |
| `/doc-review [path]` | Before opening a PR that touches `docs/` | Per PR |
| `/doc-audit [--category X]` | Weekly, or when something feels off | Weekly |
| `/doc-migrate <NNNN>` | After a `profile.yaml` change | Rarely |

---

## Why not `/rule`, `/adr`, and `/term`

Our earlier design had one command per document type. It is wrong, and the reason is [P2](01-principles.md#p2--value-before-routing).

Typing `/adr` **is a routing decision made before any value assessment**. The human has already asserted "this is an architectural decision," and every downstream step inherits that assumption. The command cannot then honestly ask "should this exist at all?" — it was invoked to create an ADR. In practice a `/adr` command creates an ADR essentially every time, and the Value Gate degrades into a formality that produces a paragraph of justification for a foregone conclusion.

One command, `/doc`, takes an unclassified candidate and runs value before routing. That is the whole argument.

**The escape hatch, and its price.** For the rare case where the human is genuinely certain, `/doc --as=Decision` skips routing but **not** the Value Gate. Every use is recorded with `routing_override: true` in the rejection log, and `/doc-audit` reports the override rate. An override rate above 20% means either the router is bad or people are bypassing the gate, and both need investigating. The friction of a flag plus a logged override is enough to make the override deliberate rather than habitual — which is the entire design intent.

---

## `/doc`

`.claude/commands/doc.md`:

```markdown
---
description: Evaluate whether an observation deserves to become documentation
argument-hint: <the thing you learned, in one or two sentences>
---

Candidate: $ARGUMENTS

You are running documentation admission control. Your DEFAULT IS REJECT.
About 70% of candidates should not become documents. A rejection with a
named destination is a successful outcome, not a failure.

Read first:
- .docmeta/profile.yaml   (types, required fields, length bands, exemplars)
- docs/index.md           (corpus map)

Work these stages IN ORDER. Report each stage's verdict with ONE line of
reasoning. Stop at the first terminal outcome.

## Stage 1 — Normalise
Restate the candidate as ONE declarative sentence. If it cannot be reduced
to one sentence without "and", it is several candidates: list them and ask
me which to evaluate. If it asserts nothing, output REJECT_MALFORMED.

## Stage 2 — Prior art
Grep .docmeta/rejections.jsonl for a similar candidate.
- 1–2 prior rejections: report the verdict and gate, then continue.
- 3+ prior rejections: output ESCALATE. Repeated recurrence is evidence
  the threshold is wrong. Say so.
- Prior admission: this is a MERGE candidate. Skip to Stage 5.

## Stage 3 — Value Gate (all five must pass; first failure terminates)
V1 Rediscovery Cost — could a competent engineer re-derive this by reading
   the code for ten minutes? YES → REJECT_CODE_COMMENT or REJECT_TEST.
V2 Counterfactual — was there a real alternative a competent engineer would
   plausibly have chosen? NO → REJECT_COMMIT.
V3 Recurrence — will this apply again, elsewhere, later? NO →
   REJECT_CODE_COMMENT or REJECT_COMMIT. (For decisions, read as: does it
   constrain future work?)
V4 Enforceability — could an analyzer, architecture test, schema constraint,
   linter, or type enforce this? YES → REJECT_ENFORCE and NAME the specific
   mechanism to build. Do not invoke the cost exception yourself; if you
   think enforcement is disproportionate, output ESCALATE.
V5 Non-Obviousness — would a competent engineer OR a capable coding agent
   already do this without being told? YES → REJECT_GENERAL.
V6 (definitions only, replaces V2) — would this word survive a rename of the
   class implementing it? Do non-engineers use it? NO → REJECT_CODE_COMMENT.

Every REJECT must name its destination concretely: the file and line for a
comment, the test method name, the commit message body, the analyzer rule.
Then append to .docmeta/rejections.jsonl and STOP.

## Stage 4 — Routing (only if all gates passed)
Apply R1–R9 from docs conventions, in order, stopping at the first yes:
R1 definition of a noun outsiders use            → Term
R2 property that must always hold about state    → Invariant (section in a Domain doc)
R3 why a choice was made among real alternatives → Decision
R4 imperative instruction for future code        → Rule
R5 ordered sequence crossing a boundary          → Flow
R6 semantics of a contract we don't control      → Interface
R7 what a human should DO when something breaks  → Runbook
R8 structure/lifecycle of an aggregate we own    → Domain
R9 the system's purpose or scope boundary        → Charter
none → ESCALATE. Do not invent a type.

Note explicitly if this candidate produces BOTH a Decision and a Rule.
That is correct and expected; evaluate them as two candidates.

## Stage 5 — Existing-document search
Search in this order and SHOW WHAT YOU SEARCHED:
1. Documents of the target type sharing the candidate's context tag
2. Grep the candidate's content nouns against `description:` fields
3. Read the target category's index.md descriptions

Output one of:
- MERGE  → the concept ID that already covers this
- SPLIT  → the existing document that would gain a second claim-set
- CREATE → nothing covers it
- ESCALATE → this is a fragment of a document that does not exist yet.
  Do NOT create a stub.

Prefer MERGE. Report the CREATE:MERGE ratio of the last 30 log entries.

## Stage 6 — Granularity
For CREATE: does the candidate alone constitute a complete claim-set for
its type? State the falsification test result: "if this document is wrong,
what is wrong?" — in one sentence, no conjunctions.
For MERGE: would the target then hold two independent claim-sets? If yes,
propose splitting the TARGET.

## Stage 7 — Draft
Copy .docmeta/templates/<type>.md. Write frontmatter FIRST — a
conjunction-free one-sentence `description` before any body text.
Then read the exemplar named in .docmeta/exemplars.yaml for this type and
match its section structure, altitude, and example density.

## Stage 8 — Self-validate
Run: python scripts/docs/validate.py --file <path> --homogeneity
Fix every ERROR. Iterate until clean. Show me the final report.

## Stage 9 — Fresh review
Spawn the doc-reviewer subagent with ONLY the draft path and the exemplar
path. Do not summarise your reasoning to it. Relay its verdict verbatim
without arguing with it.

## Stage 10 — Show me
Present: candidate → five gate verdicts → route → search result →
granularity verdict → the diff → homogeneity report → subagent verdict.

DO NOT COMMIT. DO NOT write to docs/ until I approve.
Append the outcome to .docmeta/rejections.jsonl either way.
```

**Two design details that matter.** Stage 5 requires showing what was searched, because a search that reports "nothing found" without evidence is usually a search that did not run. And Stage 9 forbids summarising the reasoning to the subagent — the whole value of fresh context is destroyed by a helpful summary.

---

## `/doc-review`

Runs the fresh-context review over documentation changes on the current branch. Used before opening a PR, and by CI in a non-blocking advisory mode.

```markdown
---
description: Fresh-context review of documentation changes on this branch
argument-hint: [path] (default: all changed docs on the branch)
---

Determine the changed documentation:
  git diff --name-only origin/main...HEAD -- docs/
(or use $ARGUMENTS if a path was given)

For EACH changed document, spawn a SEPARATE doc-reviewer subagent. Do not
review them in one pass — a shared context makes the second document look
consistent with the first rather than with the exemplar.

Give each subagent exactly: the document path, its type's exemplar path,
and .docmeta/profile.yaml. Nothing else. No session history, no rationale.

Collect the verdicts into one table:

| Document | Value (cold) | H1–H4 | H5–H7 | Granularity | Verdict |

For any document the reviewer would reject on VALUE, put it first and quote
the reviewer's reasoning verbatim. That is the finding that matters — the
others are fixable, that one means the document should not exist.

Do not defend the documents. Do not fix them. Report.
```

The one-subagent-per-document rule is not fussiness. Reviewing four documents in one context produces the same drift the whole exemplar system exists to prevent: the reviewer anchors on the first document rather than on the exemplar.

---

## `/doc-audit`

Corpus health. Run weekly; also on a schedule in CI producing an issue.

```markdown
---
description: Corpus health report — drift, fragmentation, staleness, gate calibration
argument-hint: [--category <type>] [--since <date>]
---

Run and report, in this order (worst news first):

## 1. Gate calibration  (.docmeta/rejections.jsonl)
- Rejection rate over the last 30 admissions. BELOW 0.50 → the gate is
  leaking; say so prominently.
- Per-gate failure distribution. A gate that never fires is either
  redundant or not being applied.
- Routing override rate (`--as=` uses). Above 0.20 → investigate.
- Candidates rejected 2+ times: list them. These are threshold errors.

## 2. Enforcement debt
Count REJECT_ENFORCE outcomes in the log. For each, check whether the named
analyzer or architecture test now exists. Report the gap. A growing gap
means V4 has become a way to discard knowledge rather than to enforce it.

## 3. Drift        (python scripts/docs/drift.py --json)
Group by severity. P1 first. Name an owner for each.

## 4. Fragmentation
- F1 CREATE:MERGE ratio (target < 1.0)
- F2 mean typed-edge degree (target 2–4)
- F3 within-directory description-similarity distribution
- F4 share of documents in the top decile of their length band

## 5. Staleness and lifecycle
- Documents past their type's decay_days
- Drafts older than 14 days
- Deprecated documents older than 2 quarters → propose deletion
- Terms with zero `mentioned_by` → propose archival

## 6. Exemplar fitness
For each type, is there a document that beats the current exemplar on all
four mechanical dimensions AND is more recent? Propose it. Do NOT change
exemplars — a human confirms every replacement.

## 7. The one thing
End with a single recommended action for this week. Not a list. One thing.

Write the full report to .docmeta/reports/health.json and summarise inline.
```

Stage 7 is deliberate. A twelve-item health report gets skimmed and nothing happens. One recommendation gets done.

---

## `/doc-migrate`

Applies a framework change to the existing corpus. The mechanism that keeps evolution from fragmenting the standard — see [18-evolution-and-migration.md](18-evolution-and-migration.md).

```markdown
---
description: Apply a documentation framework migration to the corpus
argument-hint: <migration-number, e.g. 0003>
---

Read .docmeta/migrations/$ARGUMENTS-*.md. It defines: the profile change,
a SELECTOR identifying affected documents, a TRANSFORM, and acceptance
criteria.

## 1. Compute the affected set
Run: python scripts/docs/migrate.py --migration $ARGUMENTS --dry-run
This runs the validator against the NEW profile and lists every
non-compliant document. Report the count and the list.

Do not discover affected documents by reading files. The validator computes
the set from the profile. If the count looks wrong, the SELECTOR is wrong —
fix the migration, not the documents.

## 2. Partition
- AUTO: the transform is purely mechanical (rename a field, add a field
  with a derivable value, reformat). Apply with --apply.
- MANUAL: the transform needs judgment (splitting a field into two typed
  ones, choosing a tag). List these; do NOT guess.

## 3. Apply the AUTO set
Run --apply, then the validator. Show the diff. One commit for the whole
AUTO set, message referencing the migration number.

## 4. Handle the MANUAL set
Work through them ONE AT A TIME with me. Propose, wait for approval, apply.
Never batch these.

## 5. Verify
Run the validator against the new profile over the whole bundle. Report
remaining non-compliance. Update the migration file's `exempt:` list to
reflect what is genuinely deferred, with a reason for each.

The migration is complete only when `exempt:` is empty or every entry has
a written reason and an owner.
```

---

## Commands considered and rejected

**`/doc-new <type>`** — a routing-first command by construction. Same objection as `/adr`. Use `/doc --as=<type>`, which at least logs the override.

**`/doc-index`** — index regeneration is a build step run by CI and diffed ([05-repository-structure.md](05-repository-structure.md)). A command implies it is optional, and optional regeneration means the committed indexes are sometimes stale.

**`/doc-search`** — Claude already has Grep and Glob. A command that wraps them adds a name to remember and no capability.

**`/doc-fix`** — auto-fixing validation failures without review is exactly the automation [P8](01-principles.md#p8--agents-propose-humans-admit) prohibits. Safe auto-fixes belong in `validate.py --fix` for mechanical formatting only (field ordering, timestamp format), invoked by CI, never by a command.

**`/term`, `/rule`, `/adr`** — see [above](#why-not-rule-adr-and-term).

Five commands were proposed and four survive. That ratio is the framework applied to itself.
