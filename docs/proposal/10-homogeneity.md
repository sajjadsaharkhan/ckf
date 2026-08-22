# 10 — Homogeneity and Exemplars

## The problem with asking "is this good?"

Unanchored quality judgment does not survive contact with a corpus that grows over a year. The same model asked the same question about the same document gives different verdicts across invocations. Across hundreds of documents, whatever direction the model's outputs happen to drift becomes the house style, and nobody notices until the corpus has two incompatible halves.

CKF replaces the question entirely. Instead of *"is this document good?"* the system asks:

> **Does this document match its category's exemplar on the dimensions we have declared matter?**

That question has one answer, a script produces most of it, and the answer is stable across a year because the exemplar is a fixed point.

---

## The exemplar

One document per type, named in `.docmeta/exemplars.yaml` and mirrored into each category's `index.md` so it is visible at the point of use.

```yaml
# .docmeta/exemplars.yaml
exemplars:
  Decision:
    concept: "decisions/0007-lazy-expiry"
    selected: 2026-08-17
    selected_by: sajjad
    rationale: "Two real alternatives with the losing reason stated concretely; Revisit-when is falsifiable."
  Rule:
    concept: "rules/persistence"
    selected: 2026-08-17
    rationale: "Seven bullets, all modal; wrong/right pairs are real code from a real incident."
  Domain:
    concept: "domain/credit/org-credit-account"
  Flow:
    concept: "flows/authorize-spend"
  Term:
    concept: "language/allocation"
  Interface:
    concept: "interfaces/paypal"
  Runbook:
    concept: "operations/cycle-close-stuck"
  Charter:
    concept: "charter"
```

An exemplar is a **real, live document in the corpus**, not a template and not a synthetic sample. This is a deliberate choice with three consequences worth understanding:

1. It cannot be aspirational. If no document in a category is good enough to be the exemplar, that is information — fix a real document first.
2. It stays true. A template is written once and diverges from practice; an exemplar is maintained because it is load-bearing documentation someone actually reads.
3. It is falsifiable. "Match the exemplar" can be checked; "match the template" tends to mean "has the same headings," which the validator already checks.

The templates in `.docmeta/templates/` and the exemplars serve different stages: templates seed a draft with the right skeleton, exemplars judge the finished thing. Both exist; neither replaces the other.

---

## The seven dimensions

Four mechanical, three judged. Only the mechanical ones can block.

### Mechanical — checked by `validate.py`

**H1 — Heading set and order.**
The document's `##` headings must equal the type's `required_headings` from `profile.yaml`, in order. Extra headings after the required set are permitted; missing or reordered are ERROR.

Why this is first: heading structure is what makes a corpus feel consistent to a human skimming it, and what lets an agent jump to `## Invariants` without parsing prose. It is also completely unambiguous.

**H2 — Length band.**
Within 0.5× to 2.0× the **median of the category** (not the exemplar's own length — one document is a bad estimator). Falls back to the `profile.yaml` band until a category has five documents.

Out of band → INFO, and it triggers a claim count ([09-granularity.md](09-granularity.md#why-length-is-a-smell-not-a-rule)). Never blocks on its own.

**H3 — Verb mood.**
Per type, from `profile.yaml`:

| Type | Requirement | Check |
|---|---|---|
| Rule | Every `## Rules` bullet opens with MUST / MUST NOT / SHOULD / MAY | Regex, ERROR |
| Decision | Body must not contain MUST / MUST NOT | Regex, ERROR — instructions belong in a Rule |
| Decision | `## Decision` section in past tense | Heuristic: leading verb not in imperative form, WARN |
| Runbook | `## Procedure` steps are an ordered list with imperative openers | Regex, ERROR |
| Flow | `## Sequence` steps are ordered | Regex, ERROR |
| Term | `## Definition` is declarative, no modal verbs | Regex, WARN |

Mood is what makes types feel distinct rather than interchangeable, and it is the dimension that decays fastest without enforcement — a Rule slowly acquiring paragraphs of justification is a Rule turning into a Decision.

**H4 — Example density.**
| Type | Requirement |
|---|---|
| Rule | ≥1 wrong/right code pair per file; ERROR if zero |
| Decision | ≥2 subsections under `## Alternatives considered`; ERROR if fewer |
| Flow | ≥1 Mermaid block, ≥1 failure-mode row; ERROR if zero |
| Domain | ≥1 invariant with `verified_by`; ERROR if zero |
| Runbook | ≥1 fenced command block; ERROR if zero |
| Interface | `## Known deviations` present; ERROR if absent |
| Term | `## Not to be confused with` present; ERROR if absent |

Each is the section that carries the type's actual value. A Rule with no examples is ignored. A Decision with no alternatives never tested V2. A Runbook with no commands is useless at 3am. H4 is a proxy for "did this document do its job."

### Judged — assessed by the `doc-reviewer` subagent, advisory only

**H5 — Abstraction level.** Does the document sit at the same altitude as the exemplar? A Domain document describing method bodies has dropped a level; a Rule saying "be careful with money" has risen one.

**H6 — Terminology.** Does it use the corpus's defined Terms rather than synonyms? Partly mechanical — the reviewer greps candidate synonyms against `docs/language/` — but confirming a word is a *synonym* rather than a distinct concept needs judgment.

**H7 — Reasoning quality.** Decisions and Interfaces only. Does `## Alternatives considered` state *why* each lost, concretely, or does it list them and move on? This is the residual that cannot be scripted and is the one place LLM judgment genuinely earns its place.

H5–H7 produce comments on a pull request. They never block ([P7](01-principles.md#p7--deterministic-checks-over-model-judgment)).

---

## The homogeneity report

`validate.py --homogeneity <path>` emits, and `/doc` shows it before asking for approval:

```
docs/rules/concurrency.md  vs exemplar docs/rules/persistence.md

H1 headings      FAIL   missing '## Examples'
H2 length        ok     94 lines (category median 88, band 44–176)
H3 mood          FAIL   2 bullets without a modal verb (L23, L31)
H4 examples      FAIL   0 wrong/right pairs (min 1)
H5 abstraction   —      deferred to doc-reviewer
H6 terminology   WARN   'grant' used; 'allocation' is the defined Term
H7 reasoning     n/a    (Rule)

3 ERROR, 1 WARN — blocks commit; all mechanically fixable.
```

Every ERROR here is deterministic and resolvable by editing the file, which is what makes it safe to block on ([13-hooks-and-agents.md](13-hooks-and-agents.md#loop-safety)).

---

## Selecting and updating exemplars

**Initial selection.** During Phase 2 ([19-implementation-plan.md](19-implementation-plan.md)), a human picks one document per type and writes the `rationale`. If no existing document qualifies, write one properly first — that document then becomes the exemplar. Do not designate a mediocre exemplar; every subsequent document inherits its flaws.

**Replacement.** Reviewed quarterly by `/doc-audit`, which proposes a replacement when a candidate beats the incumbent on all four mechanical dimensions and is more recent. **A human confirms every change**, because replacing an exemplar silently re-baselines the whole category and can ratchet standards in either direction without anyone deciding to.

**Immutable-type caveat.** Decisions cannot be edited, so an exemplar Decision cannot be improved — only replaced. Expect the Decision exemplar to change more often than others, and treat that as normal.

**Grandfathering.** When an exemplar is replaced, existing documents are **not** retro-flagged. The new exemplar applies to documents created or substantially edited after `selected`. Retro-flagging fifty documents produces a backlog nobody clears, which trains people to ignore the report. Convergence happens through normal editing.

---

## Where homogeneity checking sits

| Stage | Dimensions | Blocks? |
|---|---|---|
| `/doc` draft | H1–H4, self-check before showing the diff | n/a |
| `PostToolUse` hook on `docs/**` | H1, H3, H4 on the edited file | No — stderr to Claude, exit 2 for visibility |
| `Stop` hook | H1–H4 on all documents changed this session | **Yes**, ERROR only, loop-guarded |
| `doc-reviewer` subagent | H5–H7, plus H1–H4 re-run cold | No — PR comment |
| CI | H1–H4 corpus-wide | **Yes**, ERROR only |
| `/doc-audit` | Category-level distributions, exemplar fitness | No — report |

---

## What homogeneity deliberately does not enforce

**Writing style, voice, sentence length.** Not checked, not scored. Style consistency has no demonstrated effect on retrievability or correctness, and enforcing it burns review attention on the least valuable dimension. Documents may read differently as long as they are structured identically.

**Length uniformity.** H2 is a band, not a target. Forcing documents toward a mean pads short ones and truncates long ones — both worse outcomes than variance.

**Section content templates beyond headings.** The heading is required; what goes under it is the author's problem, subject to H3 and H4. Prescribing sub-structure produces documents that satisfy a shape without saying anything, which is the failure mode of every corporate documentation standard.
