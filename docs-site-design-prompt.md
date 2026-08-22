# CKF Documentation Site — Design Prompt

This file has two parts:

1. **About CKF** — the context pulled from the repo, so whoever (or whatever) designs the
   site understands the product deeply, not just its nav structure.
2. **The design prompt** — a ready-to-paste brief for a design agent (v0, Claude, Framer AI,
   a Figma brief, a human designer) to design a modern, unique documentation site that
   **replaces MkDocs**.

---

## Part 1 — About CKF (context)

### What it is, in one line

CKF (Curated Knowledge Framework) is a **documentation standard** for AI-first,
human-led software projects — it does not just decide *whether* a document gets
written, it specifies **what belongs in the corpus, which of eight shapes it must
take, how big it may be, how it must be structured and worded, when it must split or
merge with something else, how it relates to every other document, and how it ages
and dies.** Admission control (the "gate") is the first stage of that standard, not
the whole of it — the parts that come after admission (routing, granularity,
homogeneity, relationships, lifecycle) are what make the corpus stay coherent for
years instead of degrading into either a wiki (over-split, unreadable) or a manual
(under-split, unretrievable) the moment growth starts.

Concretely, CKF governs, as one connected system:

1. **What should be documented at all** — the Value Gate (5 tests).
2. **What shape it takes** — deterministic routing into one of 8 document types.
3. **How big a document should be, and when to split or merge it** — granularity
   governance (§ below).
4. **How it must be structured and worded** — homogeneity against a real exemplar,
   per type (§ below).
5. **How it connects to everything else** — a typed relationship graph with generated
   inverses.
6. **How it is born, matures, and is retired** — an explicit document lifecycle state
   machine (§ below).
7. **Where, physically, each type of document lives** — a fixed repository structure
   and naming convention (§ below), so location itself carries meaning.

It then enforces (5) and (6) mechanically — a validator, path-scoped rules the coding
agent reads automatically, deterministic hooks, a fresh-context review subagent, and a
CI gate — so the standard isn't a wiki page nobody follows, it's checked on every
commit.

### The problem it solves

Documentation fails in two directions:

- **Starvation** (the familiar failure) — nobody writes anything down, every decision
  gets re-derived, every invariant is rediscovered by breaking it.
- **Flooding** (the failure AI-assisted development introduces, and the one CKF exists
  for) — an agent can write a plausible document in nine seconds, so given any capture
  mechanism at all it produces hundreds of them. The corpus grows faster than anyone
  can read it, signal-to-noise collapses, people route *around* the docs, and the agent
  then retrieves its own low-value output as authoritative context — the noise
  compounds itself.

CKF's thesis: the bottleneck in an AI-first codebase is not writing capacity, it's
**admission control**. On a healthy project, 60–80% of candidate knowledge is rejected,
and the single most common outcome of running the capture command is *"this belongs in
a commit message."*

### Core philosophy (8 principles)

1. **Default REJECT** — burden of proof is on the candidate.
2. **Value before routing** — never ask "what type of document is this?" before
   establishing it should exist at all.
3. **"Nothing" is a first-class outcome** — a code comment, test name, commit message,
   or analyzer is a *destination*, not a failure.
4. **Executable enforcement beats prose** — if an analyzer/architecture test/schema
   constraint can enforce a rule, build that instead of writing about it.
5. **One document, one thing you can be wrong about** — granularity is governed by
   falsifiable claims, not length.
6. **Homogeneity by exemplar, not by adjective** — "is this good quality?" is
   unanswerable; "does this match the exemplar's structure, length, and verb mood?" is
   mechanically checkable.
7. **Deterministic checks over LLM judgment** — judgment is used only where a script
   provably cannot decide, and its output is always a proposal, never a commit.
8. **Humans hold final authority** — agents propose; humans admit.

### The pipeline (the shape of the whole system)

```
observation ──► ADMISSION (5 mandatory value gates) ──► REJECT (~70%)
                        │ pass                              → comment / test /
                        ▼                                     commit / analyzer
                  ROUTING (deterministic table)
                        │ one of 8 types
                        ▼
                  GRANULARITY (create / merge / split)
                        │
                        ▼
                  DRAFT → HOMOGENEITY → VALIDATOR
                        │
                        ▼
                  FRESH-CONTEXT REVIEW (subagent)
                        │
                        ▼
                  HUMAN APPROVAL → PR → CI GATE
```

### The five admission-gate tests (Value Gate — all conjunctive, not scored)

| Gate | Question | Reject if |
|---|---|---|
| V1 — Rediscovery cost | Could a competent engineer re-derive this from the code in ~10 minutes? | Yes |
| V2 — Counterfactual | Was there a real alternative a competent engineer would plausibly have chosen? | No |
| V3 — Recurrence | Will this apply again, elsewhere, to someone else? | No |
| V4 — Enforceability displacement | Could an analyzer/architecture test/linter enforce this instead? | Yes (names the mechanism to build) |
| V5 — Non-obviousness | Would a competent engineer *or capable coding agent* already do this unprompted? | Yes |
| V6 — Ubiquitous language (Terms only) | Would this word survive a class rename? Do non-engineers use it? | No |

Deliberately **not a score** — a weighted score lets a strong signal on one axis
compensate for a failure on another, and every compensation path is a hole in the gate.
Every rejection is logged with a named destination in an append-only
`.docmeta/rejections.jsonl`, which both stops relitigation (grepped before the gate
runs again) and calibrates the gate over time (rejection rate is a governance metric).

### The eight document types

Each has a distinct mutability, audience, and update trigger — that distinctiveness is
a first-class design signal, not incidental metadata.

| Type | Immutable | Auto-loaded by agent | Primary consumer | Typical count | Natural update trigger |
|---|---|---|---|---|---|
| **Charter** | no | yes | human + agent | 1 (singleton) | scope change |
| **Decision** | **yes** | no | human + agent | 10–40 | never — superseded, not edited |
| **Rule** | no | **yes, path-scoped** | agent | 8–15 | instruction changes |
| **Domain** | no | no | agent + human | 5–15 (1/aggregate) | model changes |
| **Flow** | no | no | agent + human | 5–10 | sequence changes |
| **Term** | no | no | human + agent | 15–40 | definition changes |
| **Interface** | no | no | agent + human | 3–8 | decay review (90 days) |
| **Runbook** | no | no | human (on-call) | 3–10 | decay review (90 days) |

Expected corpus size for a mid-size service: **45–140 documents total.** North of 200
means the gate is leaking; under 25 after six months means the gate is too tight or
nobody is using the capture command.

Each type's document carries structured frontmatter (YAML) plus required headings
enforced by the validator — e.g. a **Decision** must have `Context`, `Decision`,
`Alternatives considered` (≥2 subsections), `Consequences`, `Revisit when`, and its body
is immutable once written; a **Rule** must have `Rules` (MUST/MUST NOT/SHOULD bullets,
capped at 7 claims) and `Examples` (a labeled `Wrong:` and `Right:` pair); a **Runbook**
must have `Symptom`, `Confirm`, `Procedure` (imperative, numbered, exact commands),
`Escalate when`, `Do not`.

Status lifecycle per document: `active` / `draft` / `deprecated` / `superseded` — a
superseded Decision is retired but never deleted, and its frontmatter records
`superseded_by`, pointing forward to what replaced it.

### Where documents live — repository structure as part of the standard

`docs/` **is** the knowledge bundle, and nothing that isn't a typed concept lives
inside it — framework machinery (profile, templates, migrations, the append-only
rejection log) lives outside it, in `.docmeta/`. Location and naming are not
incidental; they're part of what makes a document's meaning legible before it's even
opened:

| Directory | Holds | Naming | Notable rule |
|---|---|---|---|
| `docs/charter.md` | the one Charter | fixed path | singleton, root of the graph |
| `docs/decisions/` | Decisions | `NNNN-slug.md`, zero-padded, **never renumbered** | immutable body; only `supersede.py` may touch frontmatter |
| `docs/rules/` | Rules | `<concern>.md` | symlinked to `.claude/rules` — this is *how* auto-loading works |
| `docs/domain/<context>/` | Domain docs | `<context>/<aggregate>.md` | one aggregate per file, grouped by bounded context |
| `docs/flows/` | Flows | `<verb>-<object>.md` | e.g. `authorize-spend.md` |
| `docs/language/` | Terms | `<term>.md`, singular noun | `index.md` here is **generated**, hand-edits denied |
| `docs/interfaces/` | Interfaces | `<system>.md` | |
| `docs/operations/` | Runbooks | `<symptom>.md`, named by symptom not cause | e.g. `cycle-close-stuck.md` |
| `docs/generated/` | derived artefacts (glossary, invariant register, graph, API/schema reference) | `<artefact>.md` | **write-denied to the agent**; only `genindex.py` in CI may write here |

**Paths are the concept IDs.** A moved file is a broken concept ID and breaks every
inbound link — moving a document is treated as a migration, not a refactor.

Deliberately absent, on purpose: `docs/architecture/` (dissolved into Decision +
Domain + generated diagrams — a standing architecture doc has no owner and no
falsifiable claim), `docs/guides/`/`docs/how-to/` (tutorial content fails the
rediscovery-cost gate — the interface is the source of truth), per-directory `log.md`
files (git log already answers the granular question), and status-encoded directories
like `draft/`/`approved/` (status is frontmatter, not a file's address, so promotion
never requires a move that breaks links).

### Granularity — deciding how big a document should be

The operating principle: **"one document, one thing you can be wrong about."**
Concretely, a document holds one *claim-set* — a group of falsifiable assertions that
stand or fall together. The operational test:

> Imagine this document is wrong. Can you state what's wrong in one sentence, without
> using "and"? Yes → granularity is correct. Needs two sentences → **SPLIT**. The
> sentence would be "wrong, but you'd have to read the sibling to know why" → **MERGE**.

Length bands in `profile.yaml` (e.g. Rule 20–150 lines, Domain 60–250, Term 5–30) are
explicitly **not** the granularity decision — they're a cheap proxy that triggers a
claim count when a document falls outside its band. A 260-line Domain document about
one genuinely large aggregate is correct; a 90-line Rule file covering three unrelated
concerns is wrong despite being in-band. When the mechanical proxy and the
falsification test disagree, the falsification test wins.

**Split triggers (S1–S7)** — e.g. the document's one-sentence `description` needs a
conjunction to be accurate (the cheapest, highest-yield check — a regex on the
description forces the split decision *before a line of body is written*); claim count
exceeds the type's maximum; two `##` sections share no vocabulary; two sections have
different natural update triggers (guarantees permanent partial staleness); two
sections anchor to disjoint `code` paths.

**Merge triggers (M1–M6)** — e.g. the document can't be understood without opening a
specific sibling (this single rule is *why CKF has no standalone "Invariant" type* —
an invariant is meaningless without its aggregate, so it lives inside the Domain
document instead); its description is ≥0.82 cosine-similar to a sibling's (the
duplicate detector, run corpus-wide in CI); it's below the type's minimum length and
isn't a Term; it has zero inbound edges and its only outbound edge is to one sibling.

**Terms are the deliberate exception** — 5–30 lines, one noun, hundreds possible —
because a Term is the one type where the retrieval unit and the claim unit coincide
exactly: a query about "allocation" wants one definition, not forty entries in a
shared glossary file. The cost (many small files) is paid off by a *generated*
`language/index.md` that renders the full glossary from each file's description.

**Corpus-level fragmentation signals**, computed weekly: fragmentation ratio
(CREATE:MERGE over the last 30 admissions — healthy is below 1.0, since most admitted
knowledge should deepen an existing document rather than spawn a new one), mean
document degree (average inbound + outbound typed edges — falling degree with rising
document count is textbook fragmentation), sibling similarity drift within a
directory, and band-ceiling clustering (documents piling up at the top of their length
band signals accretion rather than proper splitting — usually seen in `rules/`).

### Homogeneity — the standard for *how* a document must read

CKF deliberately never asks "is this document good?" — that question doesn't survive
a corpus that grows over a year; the same model asked twice gives different verdicts,
and drift compounds silently. It asks instead:

> **Does this document match its category's exemplar on the dimensions we've declared
> matter?**

**The exemplar is a real, live document already in the corpus** — never a synthetic
template — named per-type in `.docmeta/exemplars.yaml` with a human-written rationale
for why it was picked. This has three deliberate consequences: it can't be
aspirational (if nothing in a category is good enough to be the exemplar, that's a
signal to go fix a real document first); it stays true (a template is written once and
drifts from practice — a live exemplar is maintained because someone actually reads
it); and it's falsifiable in a way "matches the template" never quite is.

Seven dimensions, four mechanical (block the commit) and three judged (advisory-only,
surfaced as PR comments — never block, per the "judgment never gates" principle):

| # | Dimension | Kind | What it checks |
|---|---|---|---|
| H1 | Heading set & order | mechanical | `##` headings equal the type's required set, in order |
| H2 | Length band | mechanical | 0.5×–2.0× the category's *median* (not the exemplar's own length) |
| H3 | Verb mood | mechanical | e.g. Rule bullets open with MUST/SHOULD; Decision body has no MUST; Runbook steps are imperative |
| H4 | Example density | mechanical | e.g. a Rule needs ≥1 wrong/right pair; a Decision needs ≥2 alternatives; a Flow needs a Mermaid diagram + a failure-mode row |
| H5 | Abstraction level | judged | does it sit at the same altitude as the exemplar — not a level too deep, not a level too abstract |
| H6 | Terminology | judged | uses the corpus's defined Terms rather than inventing synonyms |
| H7 | Reasoning quality | judged | Decisions/Interfaces only — does "alternatives considered" state a *concrete* reason each lost, or just list them |

A homogeneity report reads like a structured diff against the exemplar (headings
missing, mood violations by line number, example counts) — this is a natural
candidate for a distinctive UI treatment on the reference/validator-rules pages, since
it's the artifact an author actually stares at while fixing a document.

Exemplars are reviewed quarterly and can be replaced when a better candidate emerges
on all four mechanical dimensions — but a human must confirm every replacement, since
swapping the exemplar silently re-baselines the whole category. Existing documents are
never retro-flagged against a new exemplar; convergence happens through normal
editing, not a cleanup backlog nobody clears.

### Lifecycle — how a document is born, matures, and is retired

Getting a document *into* the corpus is a 14-stage pipeline, not a single gate check:
Observe (a candidate surfaces — nothing written yet) → Candidate normalization (reduce
to one falsifiable sentence) → Prior-art check (grep the append-only rejection log —
three rejections of the same idea auto-escalates, since repeated recurrence is
empirical proof the threshold was wrong) → Value Gate (the 5 tests) → Routing →
**Existing-document search** (three passes, cheapest first — this is the step that
discovers MERGE, and a weak search here is the single biggest cause of corpus
fragmentation) → Granularity analysis → Draft (frontmatter and its one-sentence
description *first*, forcing the split decision before the body exists) →
Self-validation → **Fresh-context review** (a subagent that never saw the drafting
session re-runs the Value Gate cold, because the agent that just wrote a document is
the worst judge of whether it should exist) → **Human approval** (the only stage that
can actually admit a document) → Commit → build-time index/graph regeneration (a build
step, not a lifecycle stage — making it a stage means it gets skipped) → CI gate.

Two stages carry the real weight: **human approval** is the only admission point, and
**the CI gate** is the only unconditional enforcement — everything between those two
is negotiable machinery.

Once admitted, a document moves through an explicit **status state machine**:

```
  draft ──────────► active ──────────► deprecated ──────► (archived, then deleted)
                       │
                       └──────► superseded ────────────────► (terminal — Decisions only)
```

- `draft` — proposed, not yet approved; not indexed; not loaded by the agent; expected
  to be rare and short-lived (a draft older than 14 days is flagged — stale drafts are
  the start of a parallel, unreviewed corpus).
- `active` — the normal state; fully validated, indexed, and loaded where applicable.
- `deprecated` — still true, no longer current guidance. A **deprecated Rule stops
  auto-loading** — the validator errors if a deprecated Rule still carries a `paths`
  glob, because a deprecated rule that keeps auto-loading keeps silently instructing
  the agent.
- `superseded` — the terminal state for Decisions specifically, set only by a script
  (`supersede.py`), never by hand or by an agent, and it forward-links to the Decision
  that replaced it.
- Archival is **deletion**, not a move to an `archive/` folder — git already holds the
  history, and an archive directory is where old documents go to be mistaken for
  current guidance by search.

Two lifecycle details worth surfacing in the UI: a document's `timestamp` is bumped
**only for a materially significant edit** (a typo fix must not bump it — doing so
destroys the staleness signal drift-detection depends on), and editing an existing
document (the MERGE path, which should be the *common* case, not document creation)
runs a shorter, lightweight version of the same pipeline.

### The relationship model (the knowledge graph) — the most distinctive part of the product

**Governing rule: every relationship is authored in exactly one direction; its inverse
is always generated, never hand-written.** This eliminates half-updated pairs — a lie
in a machine-readable graph is worse than a missing edge, because tooling trusts it.

| Authored (frontmatter) | Generated inverse | Cardinality | Meaning |
|---|---|---|---|
| `supersedes` (Decision → Decision) | `superseded_by` | 0..n | the only relationship that expresses time |
| `derived_from` (Rule/Flow/Interface/Runbook/Domain → Decision) | `derives` | 0..n | puts *why* one hop from *what to do*, without duplicating it |
| `code` (Document → source paths) | `documented_by` | 1..n where required | anchor into the artefact described; drift-detection weight |
| `verified_by` (Document/invariant → test paths) | `verifies` | 1..n where required | the strongest edge — a renamed/failing test breaks the link |
| `related` (any → any) | `related` (symmetric) | 0..5, **hard cap** | deliberately weak adjacency; the cap is the whole design |
| — | `mentions` / `mentioned_by` | — | derived from prose links to Term documents |

There's also a distinction between **prose links** (`[allocation](...)`, broken target =
WARN, forward reference is legitimate — "knowledge not yet written") and **typed
frontmatter links** (`derived_from: [ADR-0009]`, broken target = **ERROR**, because
tooling acts on the graph).

A generator (`genindex.py`) produces `docs/generated/graph.md`: an adjacency listing
plus a Mermaid overview, regenerated and diffed in CI — the graph in the repo is always
current. Example rendering today:

```
## ADR-0003 — Sweep-based expiry
status: superseded → ADR-0011
derives: RULE-lifecycle (⚠ review: parent superseded)
mentioned_by: /domain/credit/allocation.md
```

This is the single feature a generic docs theme cannot express and where a purpose-
built site should visibly differentiate: **every document page should show its typed
neighborhood**, not just inline hyperlinks.

### Validation, drift, and governance (why the docs feel alive, not static)

- **67 validator rules** (`V0xx`–`V4xx`), each carrying a stated fix — safe for an agent
  to act on, safe to block a commit with. Fully **data-driven from one `profile.yaml`**:
  every rule, band, field, and threshold lives there, so `affected_set =
  validate(new_profile) − validate(old_profile)` — migration is a computation, not an
  audit.
- **Validation ≠ drift.** Validation asks "is this document well-formed?" Drift asks
  "is it still *true*?" — ten drift classes, never blocking a commit, surfaced instead
  as a staleness briefing and audit signal.
- **Deterministic blocking only.** A hook may block *only* when the condition is
  deterministic *and* mechanically fixable by editing a file (e.g. a missing required
  heading). Anything requiring judgment (abstraction altitude, whether a document
  should be split) is advisory and routed to a **fresh-context review subagent** — an
  agent that just spent 20 minutes drafting a document coheres to itself and can't see
  whether it should exist at all; a reviewer that never saw the reasoning can.
- **Seven health metrics** (`M1`–`M7`): rejection rate, fragmentation
  (CREATE:MERGE ratio), staleness share, enforcement debt (named-but-unbuilt
  analyzers), routing-override rate, mean graph degree, baseline size during
  grandfathering. Every audit ends in **exactly one** recommended action — a
  twelve-item report produces none.

### Adoption model (six phases, ~8–10 working days)

Phase 0 baseline audit → **Phase 1 bundle/profile/validator/CI gate (the highest-
leverage phase, worth doing alone)** → Phase 2 exemplars + migration → Phase 3
admission command in daily use → Phase 4 hooks/reviewer/drift → Phase 5 governance.
Each phase has hard acceptance criteria (e.g. "change a `required_fields` entry in the
profile and confirm the validator's output changes with no code change" — proving the
data-driven property before shipping).

### Architecture (how it's built — relevant to the "no API, no DB" constraint)

CKF is a **source repository that installs a runtime into other repositories**. The
runtime is **vendored** (copied), not installed as a package — no install step, no
network, stdlib-only Python (PyYAML used if present, a bundled subset parser
otherwise). Three artefacts hold everything together:

| Artefact | Location | Role |
|---|---|---|
| **The bundle** | `docs/` (in the *target* repo) | a strictly OKF-conformant knowledge bundle — nothing else lives here |
| **The profile** | `.docmeta/profile.yaml` | machine-readable type/field/threshold definitions; the validator is entirely data-driven from this file |
| **The harness** | `.claude/`, `scripts/docs/` | commands, hooks, subagent, validator, drift detector, index generator, migrator |

This "no network, no service, everything derived from files at build/check time"
philosophy is exactly why **the documentation site itself must be static and load
content directly from the repo's Markdown + frontmatter** — a live API or database
would contradict the product's own design principle.

### The current documentation site (what's being replaced)

Built with MkDocs Material today, `mkdocs.yml` nav:

- **Home** (`index.md`) — pitch, problem, pipeline diagram, features table, "why it
  helps AI-driven development," next-steps cards.
- **Guide** — `Installation`, `Adopting CKF` (the six-phase walkthrough above).
- **Reference** — `The profile`, `Validator rules`, `Architecture`.
- **Design rationale** — `Overview` + **20 sequential numbered chapters**
  (01-principles → 20-design-review, meant to be read in order, each owning exactly
  one topic and cross-referencing the others) + an **Exemplars** subsection with one
  real reference document per type (Charter, Decision, Domain, Flow, Interface, Rule,
  Runbook, Term).

Content details worth preserving in the new design: GitHub-flavored slugified anchors
used for ~51 cross-links in the proposal (e.g. `#p2--value-before-routing`), Mermaid
sequence/flow diagrams embedded via fenced code blocks, ASCII-art box diagrams (83 of
them) that must not be mangled by "smart" typography substitutions, light/dark palette
toggle, "edit this page on GitHub," and search.

---

## Part 2 — The design prompt (paste this to a design agent)

> Design a modern, distinctive documentation website for **CKF (Curated Knowledge
> Framework)** — a tool that installs a governed, typed knowledge-graph of Markdown
> documents into a codebase and controls what's allowed into it. This is *not* a
> generic docs theme reskin: the site should visually embody the product's core idea —
> **curation and structure over sprawling content**, the way Stripe's docs embody
> clarity or Linear's embody speed. Replace MkDocs entirely.
>
> **What CKF is (for tone/voice reference).** CKF is a **documentation standard** for
> AI-first, human-led projects — not only a gate. It specifies what belongs in a
> knowledge corpus, which of eight strongly-typed shapes it must take, how big it may
> get before it must split (or how small before it must merge with a sibling), how it
> must be structured and worded to match a real in-corpus exemplar, how it's typed and
> linked to everything else, and how it ages from `draft` through `active` to
> `deprecated`/`superseded`. Admission (the "gate," ~60–80% rejected on purpose, always
> with a named destination) is the entry stage of that standard, not the whole of it —
> give granularity, homogeneity, and lifecycle equal visual weight to admission in the
> site, not just a footnote after the pipeline diagram. The product's voice is precise,
> declarative, and unapologetic about saying no — the site's design should feel
> considered and restrained, not decorative.
>
> **Content & data model (hard constraint).** Fully static site generator (e.g. Astro,
> Next.js static export, or similar) that reads content directly from the repo's
> Markdown + YAML frontmatter at build time. No API, no database, no client-side fetch
> to a backend — ever; this mirrors CKF's own no-network, everything-derived-from-files
> philosophy. Parse frontmatter fields: `type`, `id`, `title`, `description`, `status`,
> `tags`, `timestamp`, `supersedes`, `superseded_by`, `derived_from`, `code`,
> `verified_by`, `related`, `paths`, `owner`. Resolve the relationship graph (authored
> edges + generated inverses) at build time and bake it into static pages/JSON — no
> runtime graph computation. Support Mermaid diagrams, ASCII-art code fences (must
> render literally, no smart-typography mangling), copy-to-clipboard code blocks,
> admonitions, footnotes, tabbed content, and GitHub-compatible heading anchors.
>
> **Information architecture.** Four top-level sections, in this order:
> - **Home** — pitch, the problem (starvation vs. flooding), the pipeline diagram,
>   features, "why it helps AI-driven development."
> - **Guide** — Installation, Adopting CKF (six phases: baseline audit → bundle/
>   validator/CI → exemplars/migration → admission in daily use → hooks/reviewer/drift
>   → governance).
> - **Reference** — The profile (field catalogue, thresholds), Validator rules (67
>   rules, IDs + severities + fixes), Architecture (two-repository model, rule engine,
>   what blocks and why).
> - **Design rationale** — a 20-chapter sequential proposal (principles → knowledge
>   admission → routing → taxonomy → repo structure → OKF profile → templates →
>   relationships → granularity → homogeneity → lifecycle → commands → hooks/agents →
>   validation → drift → generated docs → quality governance → evolution/migration →
>   implementation plan → design review) plus an **Exemplars** set (one real reference
>   document per type). Give this section a distinct **reading mode**: chapter
>   progress indicator, prev/next navigation, and treat it as a book, not flat
>   reference material — readers are meant to go in order on a first pass.
>
> **The differentiating feature: make relationships visible, not just linked.** This
> product's core value is a typed knowledge graph, so the site must show it, not just
> hyperlink through it:
> - Every document page gets a **relationships panel**: typed outbound edges (e.g.
>   `derived_from → ADR-0009`) and derived inbound edges (e.g. `derives ← RULE-
>   lifecycle`), each labeled by relationship type — never rendered as generic
>   "related links." Distinguish the five relationship kinds visually: `supersedes` /
>   `superseded_by` (temporal — show as a lineage/timeline element), `derived_from` /
>   `derives` (provenance), `code` / `documented_by` (anchor into source, could link to
>   GitHub), `verified_by` / `verifies` (the strongest edge — consider a distinct
>   "test-backed" indicator), `related` (weak adjacency, capped at 5 — render as
>   lightweight chips, not a heavy graph).
> - A **document-type badge system**: each of the 8 types (Charter, Decision, Rule,
>   Domain, Flow, Term, Interface, Runbook) gets a consistent color/icon used
>   everywhere the type appears (nav, cards, badges, graph nodes). Consider encoding
>   mutability visually too — Decisions are immutable-once-written, Rules are freely
>   mutable, and that distinction is meaningful to a reader deciding whether to trust
>   or challenge what they're reading.
> - A **status indicator** (`active` / `draft` / `deprecated` / `superseded`) — a
>   superseded Decision should look visibly retired, with a forward link to its
>   replacement (rendered as succession, not just a broken/dead link).
> - Consider a lightweight **interactive graph view**, at minimum for the proposal
>   chapters + exemplars, or as a per-document neighborhood view: nodes colored by
>   type, edges labeled by relationship kind. The current baseline is a static Mermaid
>   dump generated into one file — the new site should do meaningfully better than
>   that without becoming a heavyweight graph-explorer app.
>
> **Give the rest of the standard its own visual language, not just the gate.**
> Granularity, homogeneity, and lifecycle are as central to CKF as admission, and the
> reference/proposal sections covering them deserve dedicated treatment, not generic
> prose pages:
> - **Granularity** — the split/merge triggers (S1–S7, M1–M6) read naturally as a
>   decision checklist or flowchart, not a wall of table rows; consider surfacing the
>   one-sentence "falsification test" as a pull-quote or interactive prompt, since it's
>   the single idea everything else in that chapter is a proxy for.
> - **Homogeneity** — the exemplar-comparison report (heading/length/mood/example
>   checks against a real document) is a concrete, structured artifact worth designing
>   as its own component — a diff-like panel — reusable both in the Reference section
>   and inline wherever a document type is introduced.
> - **Lifecycle** — the `draft → active → deprecated/superseded → archived` state
>   machine is small enough to render as an actual state diagram (not just Mermaid
>   text), and the 14-stage admission pipeline benefits from a step-tracker treatment
>   distinguishing what's human-decided vs. agent-executed vs. CI-enforced.
>
> **UX requirements.**
> - Fast full-text search (build-time index — e.g. Pagefind/FlexSearch — no server).
> - Light/dark mode, respecting system preference by default.
> - Copy-to-clipboard on code blocks; anchored, shareable headings (preserve existing
>   GitHub-slug anchor scheme so external links don't break).
> - "Edit this page" link to GitHub.
> - Responsive and fast — the audience is technical and will judge load time and
>   keyboard navigability.
> - Accessible: correct heading hierarchy, visible focus states, sufficient contrast
>   in both themes.
>
> **Visual direction.** Modern and unique — not a Material Design or Docusaurus
> lookalike. Take a cue from the product's own gate/admission metaphor: strong,
> confident typographic hierarchy for long-form proposal chapters (this is closer to a
> research paper or an RFC than a marketing site); a tighter, denser, table-heavy
> layout for reference/validator-rule content; and a restrained, almost austere
> palette that reserves color for meaning (type badges, status, relationship kinds)
> rather than decoration — reflecting a system whose whole purpose is separating
> signal from noise.
>
> **Out of scope.** No comments, no user accounts, no analytics dashboards, no CMS —
> content ownership stays in the Markdown files in the repo, exactly as CKF's own
> philosophy requires.

---

*Generated for the CKF repository, 2026-08-22. Source context pulled from `README.md`,
`mkdocs.yml`, `docs/index.md`,
`docs/proposal/{01,02,04,05,08,09,10,11}-*.md`, `docs/proposal/index.md`,
`docs/guide/adopting.md`, `docs/reference/architecture.md`,
`framework/docmeta/profile.template.yaml`, and
`docs/proposal/exemplars/decision-0007-lazy-expiry.md`.*
