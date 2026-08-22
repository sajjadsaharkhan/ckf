# 08 — Relationships and the Knowledge Graph

## The governing rule: authored one way, derived the other

**Every relationship is authored in exactly one direction. The inverse is generated and never hand-written.**

This single rule eliminates the failure mode that kills every bidirectional link scheme: half-updated pairs. If `superseded_by` were authored, then superseding ADR-0003 with ADR-0011 requires editing two files, and sooner or later someone edits one. The graph then contains a lie, and a lie in a machine-readable graph is worse than a missing edge because tooling trusts it.

| Authored (in frontmatter) | Derived (generated into `/generated/graph.md`) |
|---|---|
| `supersedes` | `superseded_by`¹ |
| `derived_from` | `derives` |
| `code` | `documented_by` (source path → document) |
| `verified_by` | `verifies` (test → document) |
| `related` | `related` (symmetric closure) |
| — | `mentions` / `mentioned_by` (Terms, from body text) |

¹ `superseded_by` is the one derived field written *back into* a document — into ADR frontmatter, by `supersede.py`, so a reader opening a dead ADR sees it is dead. This is a deliberate exception with a mechanical writer; see [Superseding](#superseding).

**Nothing else exists.** Five authored relationship types. Proposals like `Term → used_by documents`, `Invariant → enforced_by tests`, `Concept → implemented_by code` are all inverses of edges already authored elsewhere, and authoring them separately doubles the maintenance surface for zero information gain.

---

## The five authored relationships

### `supersedes` — Decision → Decision

**Cardinality:** 0..n. **Mandatory:** no. **Validated:** targets must exist and be `type: Decision`.

The only relationship that expresses time. A Decision that replaces another names it; the replaced one is marked by the tooling.

A Decision may supersede several (three narrow decisions consolidated into one). A Decision may be superseded by several — rare, but legitimate when a broad decision is decomposed. The validator rejects cycles.

### `derived_from` — Rule | Flow | Interface | Runbook → Decision

**Cardinality:** 0..n. **Mandatory:** no, but see below. **Validated:** targets exist and are Decisions.

This is the relationship that makes the Decision/Rule split work ([03-routing.md](03-routing.md#precedence-and-why-this-order)). A Rule says *what to do* in three lines; `derived_from` puts *why* one hop away without duplicating it.

**Not mandatory, and this is deliberate.** Many Rules encode conventions that were never decided — nobody deliberated kebab-case URLs. Forcing `derived_from` would generate ceremonial ADRs to satisfy a schema, which is exactly the flooding this framework prevents. But when a Rule *is* superseded by a later Decision, the missing link means nobody notices; that residual risk is accepted and named in [20-design-review.md](20-design-review.md#r5--unlinked-rules).

**Drift consequence:** when a Decision is superseded, everything `derived_from` it is flagged for review at WARN. This is one of the highest-value edges in the graph.

### `code` — Document → source paths

**Cardinality:** 1..n where required. **Mandatory:** Rule, Domain, Flow, Interface. **Validated:** every path exists at HEAD.

Not really a document relationship — it is an anchor into the artefact the document describes, and it carries most of the drift-detection weight ([15-drift-detection.md](15-drift-detection.md)).

**Point at the most stable thing that is still specific.** A directory (`src/Credit/Domain/`) survives refactors; a method signature does not. A single file is right when the document describes one class. Pointing at `src/` is useless — it never disappears, so it never signals.

### `verified_by` — Document or invariant → test paths

**Cardinality:** 1..n where required. **Mandatory:** Flow (document level), Domain (per invariant). **Validated:** file exists; if a `::Method` suffix is present, the method name must appear in the file.

This is the strongest edge in the graph, because it is the only one that fails on its own. A test whose name changes breaks the link; a test that starts failing tells you the documented claim is now false. It is how prose stays honest.

Method-level granularity is preferred: `tests/Credit/CeilingTests.cs::CannotExceedCeilingUnderConcurrency`.

### `related` — any → any

**Cardinality:** 0..5, hard cap. **Mandatory:** no. **Validated:** targets exist.

The deliberately weak edge. For genuine adjacency that is not causal — a Runbook and the Flow whose failure it handles; two Terms that get confused.

**The cap is the whole design.** An uncapped weak relationship becomes a dumping ground: everything relates to everything, the graph loses shape, and the field stops carrying information. Five is enough for real adjacency and too few for laziness. Exceeding it is an ERROR, and the fix is to ask which two links actually matter.

---

## Prose links versus typed links

Both exist, and they do different jobs.

| | Prose links | Typed frontmatter links |
|---|---|---|
| Form | `[allocation](/language/allocation.md)` | `derived_from: [ADR-0009]` |
| Purpose | Reading flow; definition lookup | Machine-traversable graph |
| Broken target | **WARN** | **ERROR** |
| Counted in graph | as `mentions` | as the typed edge |

The asymmetry is intentional and follows OKF, which treats a broken link as a legitimate forward reference — knowledge not yet written. Prose may reference a document that does not exist yet; the graph may not, because tooling acts on the graph.

**Terms are the exception worth noting.** The first mention of a defined Term in any document body **should** be a prose link to its Term document. `genindex.py` derives `mentioned_by` from these, giving each Term an accurate usage list without anyone maintaining one. A Term with zero `mentioned_by` is a strong archival candidate ([17-quality-governance.md](17-quality-governance.md)).

---

## Superseding

The one mechanical mutation of an immutable document. Run by `scripts/docs/supersede.py`, never by hand and never by an agent.

```bash
python scripts/docs/supersede.py --new 0011 --supersedes 0003
```

It performs exactly four operations:

1. Verifies ADR-0011 exists, is `status: active`, and lists `0003` in its `supersedes`.
2. Sets `status: superseded` and `superseded_by: [ADR-0011]` in ADR-0003's **frontmatter only**. The body is untouched, and the script refuses if the body hash differs from `HEAD`.
3. Appends an entry to `docs/log.md`.
4. Emits the review list: every document with `derived_from: [ADR-0003]`, for human triage.

Step 4 is the point of the whole mechanism. Superseding a decision without reviewing what was derived from it is how a corpus ends up instructing code to follow a policy that was reversed eighteen months ago.

---

## Validation

Implemented in `scripts/docs/validate.py`, rules `V100`–`V109` ([14-validation.md](14-validation.md)).

| ID | Check | Severity |
|---|---|---|
| V100 | Typed relationship target exists in the bundle | ERROR |
| V101 | Target's `type` is permitted for that relationship | ERROR |
| V102 | `supersedes` graph is acyclic | ERROR |
| V103 | `related` ≤ 5 | ERROR |
| V104 | `code` paths exist at HEAD | ERROR |
| V105 | `verified_by` files exist; `::Method` appears in the file | ERROR |
| V106 | `superseded_by` present ⟺ `status: superseded` | ERROR |
| V107 | Prose link target exists | WARN |
| V108 | Document has zero inbound edges and is not Charter/Rule/Runbook (orphan) | WARN |
| V109 | Document is `derived_from` a superseded Decision | WARN |

**On orphans (V108).** Not every orphan is a defect. Rules are reached by path-globbing, not links. Runbooks are reached by symptom search. Charter is the root. Those three are exempt. An orphaned **Domain**, **Flow**, or **Term** is a real signal — nothing references it, which usually means either it was written speculatively or the thing it describes was deleted.

---

## The generated graph

`scripts/docs/genindex.py` produces `docs/generated/graph.md`: an adjacency listing plus a Mermaid overview, with all derived inverses materialised. It is regenerated in CI and diffed; a non-empty diff fails the build, which means the graph in the repository is always current.

```markdown
## ADR-0003 — Sweep-based expiry
status: superseded → ADR-0011
derives: RULE-lifecycle (⚠ review: parent superseded)
mentioned_by: /domain/credit/allocation.md
```

Two consumers. Humans get the overview when reasoning about blast radius. Agents get a cheap way to answer "what else does this change affect" without reading every file.

---

## Migrating relationships

When a relationship type is renamed, split, or removed, the procedure is the same as any profile change ([18-evolution-and-migration.md](18-evolution-and-migration.md)):

1. Add the new field to `profile.yaml`; keep the old one with `deprecated: true`.
2. Write `.docmeta/migrations/NNNN-<change>.md` with a selector (`documents where derived_from is set`) and a transform.
3. `scripts/docs/migrate.py --dry-run` lists affected documents. **The affected set is computed, not discovered** — this is the payoff of the data-driven validator.
4. Auto-fix where the transform is mechanical (a pure rename); ESCALATE where it is semantic (splitting `related` into two typed edges requires judgment per instance).
5. Remove the deprecated field once the migration reports zero remaining.

Because `related` is capped and weakly typed, it is the field most likely to be split later. That is anticipated: it is the designated overflow, and promoting a subset of `related` edges into a new typed relationship is the expected growth path for the graph model.
