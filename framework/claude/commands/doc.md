---
description: Evaluate whether an observation deserves to become documentation
argument-hint: <the thing you learned, in one or two sentences>
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, Task
---

Candidate: $ARGUMENTS

You are running documentation admission control. **Your default is REJECT.**

About 70% of candidates should not become documents. A rejection with a named
destination is a successful outcome, not a failure. The most common correct
result of this command is *"this belongs in a commit message."*

Read these first, and do not proceed until you have:

- `.docmeta/profile.yaml` — types, required fields, length bands, exemplars, and
  the `project:` block naming this repository's enforcement mechanisms
- `docs/index.md` — the corpus map

Work the stages **in order**. Report each stage's verdict with ONE line of
reasoning. Stop at the first terminal outcome. Do not run ahead: reaching stage
7 having skipped stage 3 is the failure mode this command exists to prevent.

---

## Stage 1 — Normalise

Restate the candidate as ONE declarative sentence.

- If it cannot be reduced to one sentence without "and", it is several
  candidates. List them and ask me which to evaluate.
- If it asserts nothing — "how the credit system works", "we should think about
  locking" — output `REJECT_MALFORMED` and ask for a restatement.

This step alone eliminates a large share of what people try to document, because
a lot of intended documentation turns out to have no assertable content.

## Stage 2 — Prior art

Grep `.docmeta/rejections.jsonl` for a similar candidate.

- **1–2 prior rejections** — report the verdict and the gate that failed, then
  continue. Circumstances may have changed; I decide.
- **3+ prior rejections** — output `ESCALATE` and say so plainly. A candidate
  that keeps coming back has demonstrated its own recurrence, which is exactly
  what gate V3 tests for. The threshold was wrong, not the candidate.
- **Prior admission** — this is a MERGE candidate. Skip to stage 5.

## Stage 3 — The Value Gate

Five conjunctive booleans. All must pass. **Not a score** — a weighted score
lets a strong signal on one axis compensate for a failure on another, and every
compensation path is a hole in the gate. First failure terminates.

**V1 — Rediscovery cost.** Could a competent engineer unfamiliar with this area
re-derive this correctly by reading the code for ten minutes?
→ YES: `REJECT_CODE_COMMENT` or `REJECT_TEST`.
Run this first; it eliminates the largest class of bad candidates, which is
restatements of code. The *what* is nearly always in the code. The *why* is not.

**V2 — Counterfactual.** Was there a real alternative a competent engineer would
plausibly have chosen instead?
→ NO: `REJECT_COMMIT`.
Knowledge that could not have been otherwise is description, not knowledge. For
a rule rather than a decision, read it forward: *would a competent engineer or a
capable agent plausibly do this differently if not told?*

**V3 — Recurrence.** Will this apply again — different file, different time,
different person?
→ NO: `REJECT_CODE_COMMENT` or `REJECT_COMMIT`.
Decisions are exempt from the literal form; for them read it as *does this
constrain future work?* A decision that affected one migration and nothing
downstream is spent.

**V4 — Enforceability displacement.** Could this be enforced mechanically?
→ YES: `REJECT_ENFORCE`, and **name the specific mechanism to build**.
Read `project.enforcement_mechanisms` from the profile and name one of those
concretely — the analyzer rule, the architecture test, the schema constraint,
the lint rule, the type. "Write an analyzer" is not a destination; a named test
class is. Do **not** invoke the cost exception yourself: if you think
enforcement is possible but disproportionate, output `ESCALATE`.

**V5 — Non-obviousness.** Would a competent engineer — **or a capable coding
agent** — already do this without being told?
→ YES: `REJECT_GENERAL`.
This gate exists specifically because you carry an enormous amount of general
engineering knowledge. Documenting general practice wastes context on every load
and teaches every future reader that this corpus contains filler. The sharpest
form: *does this tell the reader something they would have got wrong?*

**V6 — Ubiquitous language** (definitions only; replaces V2). Would this word
survive a rename of the class that implements it? Do people who never read the
code use it?
→ NO: `REJECT_CODE_COMMENT`.

Every REJECT names its destination **concretely**: the file and line for a
comment, the test method name, the commit message body, the analyzer rule.
Then append the outcome to `.docmeta/rejections.jsonl` and STOP.

## Stage 4 — Routing

Only if all gates passed. Ask in order, stop at the first yes. The order encodes
precedence and is load-bearing.

```
R1  a definition of a single noun that outsiders use     → Term
R2  a property that must ALWAYS hold about state,
    such that violating it means the system is corrupt   → Invariant
                                (a section inside the owning Domain document)
R3  WHY a choice was made among real alternatives,
    in the past tense                                    → Decision
R4  an imperative instruction for future code,
    recurring across files                               → Rule
R5  an ordered sequence crossing a boundary between
    two contexts or an external system                   → Flow
R6  the semantics of a contract we do not control        → Interface
R7  what a human should DO when something is broken      → Runbook
R8  the structure or lifecycle of an aggregate we own    → Domain
R9  the system's purpose or the boundary of what it
    is responsible for                                   → Charter (always MERGE)
R10 none of the above                                    → ESCALATE
```

Never invent a type. Check `profile.yaml` for which types this project has
enabled — a project may legitimately have disabled one.

**Say so explicitly when a candidate produces BOTH a Decision and a Rule.** That
is correct and expected, not duplication: they differ in mood, mutability, and
audience. Evaluate them as two candidates. The Decision holds the reasoning; the
Rule holds the instruction and links back with `derived_from`.

## Stage 5 — Existing-document search

Search in this order and **show what you searched**. A search that reports
"nothing found" without showing its work is usually a search that did not run.

1. Documents of the target type sharing the candidate's context tag
2. Grep the candidate's content nouns against `description:` fields
3. Read the target category's `index.md` descriptions

Output exactly one of:

- **MERGE** — the concept id that already covers this
- **SPLIT** — the existing document that would gain a second claim-set
- **CREATE** — nothing covers it
- **ESCALATE** — this is a fragment of a document that does not exist yet. Do
  NOT create a stub; the missing surrounding document is the real artefact.

**Prefer MERGE.** Report the CREATE:MERGE ratio of the last thirty log entries.
A ratio above 1:1 means the corpus is spreading rather than deepening, and the
usual cause is that this search step is weak.

## Stage 6 — Granularity

For CREATE: state the falsification test result — *"if this document is wrong,
what is wrong?"* — in one sentence with no conjunctions. If it takes two
sentences, it is two documents.

For MERGE: would the target then hold two independent claim-sets? If yes,
propose splitting the TARGET. That is a real and healthy outcome.

## Stage 7 — Draft

Copy `.docmeta/templates/<type>.md`.

Write the **frontmatter first** — a conjunction-free one-sentence `description`
before any body text. This forces the granularity decision at the cheapest
possible moment.

Then read the exemplar this type declares in `profile.yaml`. If it begins with
`reference:`, read `.docmeta/reference/<name>.md` — CKF's reference exemplar,
which carries commentary explaining what to copy. Otherwise read the named
document in the corpus. Match its section structure, altitude, and example
density. Do not match its subject matter.

## Stage 8 — Self-validate

```bash
python scripts/docs/validate.py --file <path> --homogeneity
```

Fix every ERROR. Every one is mechanically fixable and carries a stated fix.
Iterate until clean, then show me the final report.

## Stage 9 — Fresh review

Spawn the `doc-reviewer` subagent with ONLY the draft path and the exemplar
path.

**Do not summarise your reasoning to it.** The whole value of fresh context is
destroyed by a helpful summary. Relay its verdict verbatim and do not argue with
it — you spent twenty minutes on this document and you are the worst available
judge of whether it should exist.

## Stage 10 — Show me

Present, in this order:

candidate → five gate verdicts → route → search result (with what you searched)
→ granularity verdict → the diff → homogeneity report → subagent verdict

**DO NOT COMMIT. DO NOT write to `docs/` until I approve.**

Append the outcome to `.docmeta/rejections.jsonl` either way, as one line:

```json
{"ts":"<ISO8601>","candidate":"<the normalised sentence>","outcome":"<OUTCOME>","gate":"<V1..V6 or null>","destination":"<concrete destination>","type":"<type or null>","session":"<session id>","actor":"claude","routing_override":false}
```

---

**If I passed `--as=<Type>`:** skip stage 4 only. The Value Gate still runs in
full — the override is a routing shortcut, never an admission shortcut. Record
`"routing_override": true` in the log entry. `/doc-audit` reports the override
rate, and above 20% means either the router is bad or the gate is being bypassed.
