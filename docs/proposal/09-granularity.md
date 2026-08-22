# 09 — Granularity Governance

## The principle, made operational

> One document, one thing you can be wrong about.

A document holds exactly one **claim-set**: a group of falsifiable assertions that stand or fall together. If the document turns out to be wrong, it should be wrong about one thing.

The operational form is the **falsification test**:

> Imagine this document is wrong. Can you state what is wrong in one sentence without using "and"?
> - Yes → granularity is correct.
> - No, it takes two sentences → SPLIT.
> - The sentence would be "it's wrong but you'd have to read the sibling to know why" → MERGE.

Everything below is a mechanical proxy for this test. **When a proxy and the falsification test disagree, the falsification test wins** ([P5](01-principles.md#p5--one-document-one-thing-you-can-be-wrong-about)), and the disagreement is recorded in `granularity_exception`.

---

## Why length is a smell, not a rule

Length bands exist in `profile.yaml` and the validator checks them. They are **not** the granularity decision. A 260-line Domain document about one genuinely large aggregate is correct; a 90-line Rule file covering three unrelated concerns is wrong despite being inside its band.

The band's job is to **trigger a claim count**, nothing more. Out-of-band → the validator emits INFO and `/doc` runs the falsification test. In-band → nothing happens, which means in-band documents can still be badly split and only the reviewer will catch it.

| Type | Band (lines) | Max claims | Notes |
|---|---|---|---|
| Charter | 40–120 | n/a | Singleton, never split |
| Decision | 40–150 | **exactly 1** | Never split, never merge |
| Rule | 20–150 | 7 rules, 1 concern | The type most prone to accretion |
| Domain | 60–250 | 1 aggregate | Widest band; aggregates genuinely differ |
| Flow | 40–200 | 1 trigger | |
| Term | 5–30 | 1 noun | Deliberate micro-document |
| Interface | 30–180 | 1 external system | |
| Runbook | 30–150 | 1 symptom | |

---

## SPLIT triggers

Any one of these fires a split proposal. The first three are mechanical; the rest need judgment.

| # | Trigger | Detection | Confidence |
|---|---|---|---|
| S1 | `description` requires a conjunction to be accurate | Regex for ` and `/` plus `/`;` in `description` | Mechanical |
| S2 | Claim count exceeds the type maximum | Count `##`-level assertive sections, or `## Rules` bullets | Mechanical |
| S3 | Two or more `##` sections share no vocabulary with each other | Token overlap between sections < 15% | Mechanical, heuristic |
| S4 | Two independent "why"s — the document justifies two separate choices | LLM, cross-checked by a human | Judgment |
| S5 | The document would be cited as "section N of X" as evidence | Review question | Judgment |
| S6 | Different sections have different natural update triggers | Review question | Judgment |
| S7 | Different sections have different `code` anchors with no overlap | Mechanical when `code` lists >1 disjoint subtree | Mechanical |

**S1 is the highest-yield and cheapest.** A one-sentence, conjunction-free `description` is the single best granularity constraint in the framework, because writing it forces the split decision at authoring time rather than at review time. `description: "EF Core conventions and error handling policy"` is a split, detected by a regex.

**S6 deserves emphasis.** A Rule file where half updates when the ORM changes and half updates when the API contract changes will *always* be half-stale. Divergent update triggers guarantee partial staleness, and partial staleness is worse than full staleness because readers cannot tell which half to trust.

### What a split produces

Never a parent stub plus children. Splitting `rules/backend.md` into `rules/persistence.md` and `rules/api-contract.md` deletes the original and updates inbound links; it does not leave a `backend.md` saying "see also." Stub documents are pure overhead and become permanently stale.

Decisions are exempt from S1–S7 entirely: one decision, one document, no splitting. If a Decision appears to contain two decisions, it was mis-admitted, and the fix is to supersede it with two.

---

## MERGE triggers

Over-splitting is the failure mode nobody watches for, and it is common in AI-assisted corpora because generating a new file is easier than finding the right place to add three lines.

| # | Trigger | Detection | Confidence |
|---|---|---|---|
| M1 | The document cannot be understood without opening a specific sibling | Review question | Judgment |
| M2 | Its `description` is ≥ 0.82 cosine similarity with a sibling's | Embedding comparison in CI | Mechanical |
| M3 | Below the type's minimum length and not a Term | Line count | Mechanical |
| M4 | Zero inbound edges and the only outbound edge is to one sibling | Graph analysis | Mechanical |
| M5 | Every reader who opens one always opens the other | Judgment | Judgment |
| M6 | Both share the same `code` anchor and the same claim subject | Mechanical | Mechanical |

**M1 is the trigger that eliminated the standalone `Invariant Set` type** ([04-document-taxonomy.md](04-document-taxonomy.md#invariants-live-here-not-in-their-own-type)). An invariant document cannot be understood without its aggregate document. That is over-splitting by the framework's own rule, and the framework applied it to itself.

**M2 is the duplicate detector.** Descriptions are one sentence, which makes embedding comparison unusually reliable — there is little text to dilute the signal. Above 0.82 → WARN with both concept IDs. This runs in CI over the whole corpus, so duplicates introduced months apart are still caught.

---

## The Term exception

Terms violate M3 by design: 5–30 lines, one claim, hundreds of them possible.

The exception is justified because Terms are the one type where the **retrieval unit and the claim unit coincide exactly**. A query about "allocation" wants one definition, not forty. Every other type would suffer from per-claim files, because their claims are interdependent; a Term's claims are not.

The cost — dozens of small files — is offset by the generated `docs/language/index.md`, which renders every term's `description` into one page. Humans get the glossary; machines get the concepts. This is precisely the use case OKF's progressive-disclosure `index.md` convention exists for.

Terms are exempt from M3 and M4 and are never merge candidates.

---

## Detecting fragmentation across the corpus

Individual documents can each look fine while the corpus as a whole fragments. Three corpus-level indicators, computed by `scripts/docs/audit.py`:

**F1 — Fragmentation ratio.** CREATE:MERGE over the last thirty admissions, from `rejections.jsonl`. Healthy is below 1.0 — most admitted knowledge should enrich existing documents. Above 1.0 means the corpus is growing outward rather than deepening, and the usual cause is that the existing-document search in `/doc` is failing.

**F2 — Mean document degree.** Average inbound + outbound typed edges. Falling degree with rising document count is textbook fragmentation: more files, less connection. A stable corpus sits around 2–4.

**F3 — Sibling similarity distribution.** If the mean pairwise `description` similarity within a directory is rising, that directory is splitting hairs. Watch `rules/` and `flows/` especially.

And the inverse — over-compression:

**F4 — Band ceiling clustering.** If more than a third of documents in a category sit in the top 10% of the length band, the category is accreting rather than splitting. Usually `rules/`: it is easier to append a bullet than to create a new concern file.

---

## Where granularity is decided in the workflow

| Stage | Who | What |
|---|---|---|
| Routing, second stage | `/doc` | CREATE vs MERGE vs SPLIT for the incoming candidate ([03-routing.md](03-routing.md#second-stage-create-merge-or-split)) |
| Draft | `/doc` | S1 self-check on the `description` before writing a line of body |
| Post-draft validation | `validate.py` | S1, S2, S3, S7, M2, M3, M4, M6 mechanically |
| Fresh-context review | `doc-reviewer` subagent | S4, S5, S6, M1, M5 — the judgment triggers, seen cold |
| PR review | human | Final call; may override any trigger by adding `granularity_exception` |
| Weekly audit | `audit.py` | F1–F4 corpus-level indicators |

The judgment triggers are deliberately assigned to the fresh-context subagent rather than to the drafting agent. An agent that just spent twenty minutes writing a document is the worst possible judge of whether it should be two documents — it has the whole thing in context and it coheres to *it*. See [13-hooks-and-agents.md](13-hooks-and-agents.md#the-doc-reviewer-subagent).

---

## The optimal middle ground, stated concretely

For a service the size of B2BCredit:

- **45–140 documents total.**
- **Median document 80–120 lines.**
- **Fragmentation ratio below 1.0.**
- **Mean degree 2–4.**
- **No document over 250 lines without a `granularity_exception`.**
- **No non-Term document under its type's minimum.**

If you are at 300 documents averaging 40 lines, you have a wiki, and nobody reads wikis. If you are at 12 documents averaging 400 lines, you have a manual, and agents retrieve from it badly — a query hits a document where 90% of the content is irrelevant to it, which is the retrieval failure that makes large documents actively harmful in an AI-first setup.
