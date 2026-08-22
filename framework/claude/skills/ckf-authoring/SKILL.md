---
name: ckf-authoring
description: How to write or edit a document in this repository's curated knowledge bundle once admission has been decided. Load after the ckf skill has produced a CREATE, MERGE, or SPLIT outcome, or when editing any existing document under the bundle root. Covers the eight types, what belongs in each, the exemplar-matching procedure, and the validation loop.
---

# CKF — authoring

Admission is settled. This skill is about producing a document that belongs in
the corpus rather than one that merely validates.

Before writing a line:

1. Read `.docmeta/profile.yaml` for the type's `required_headings`, `length`
   band, `required_fields`, and `checks`.
2. Read the type's exemplar. If `exemplar:` begins with `reference:`, read
   `.docmeta/reference/<name>.md` — CKF's shipped reference exemplar, which
   carries commentary explaining what to copy. Otherwise read the named document
   in the corpus.
3. Copy `.docmeta/templates/<type>.md`.

**Match the exemplar's structure, altitude, and example density. Do not match
its subject matter** — a reference exemplar is deliberately about an unrelated
domain so that nothing is copied by accident.

---

## Write the frontmatter first

Specifically, write the `description` before any body text.

It must be **one sentence with no conjunctions**. This is not a style
preference: it is the cheapest granularity constraint in the framework. A
description that needs "and" means the document holds two claim-sets, and
discovering that now costs nothing whereas discovering it after the body is
written costs a rewrite.

The `description` is also load-bearing downstream: index generation renders it
verbatim, the existing-document search reads it, and the duplicate detector
compares it. A lazy description produces a visibly useless glossary line and a
document nobody can find.

Field order is canonical — see `field_order` in the profile. `validate.py --fix`
repairs it.

---

## The eight types: what earns a place in each

### Charter — one document, the boundary of the system

Belongs: the purpose in two paragraphs; the contexts this system owns; an
explicit "not ours" list naming the owning system for each exclusion.

Does not belong: roadmap, metrics, team structure, architecture detail. If a
sentence would be false in six months, it is not charter material.

The exclusions section is what earns the document. A charter that excludes
nothing has not done its job.

### Decision — immutable record of a choice among real alternatives

Belongs: the constraints that were real at the time; what was chosen, in the
past tense; each alternative with the **specific** reason it lost; the
consequences accepted, including the ugly one; a falsifiable revisit condition.

Does not belong: instructions for future code — those become a derived Rule.
Implementation detail. Anything with no counterfactual.

Immutable. When it changes, write a new one that supersedes it. "It was slower"
is not a reason an alternative lost; a measured number is.

### Rule — imperative instruction for future code, path-scoped

Belongs: bullets opening with MUST / MUST NOT / SHOULD / SHOULD NOT / MAY; one
wrong and one right example from a real mistake; a `paths` glob so it loads
exactly when relevant.

Does not belong: justification beyond one clause plus a `derived_from` link;
anything an analyzer could enforce; general practice.

This is the only type whose primary consumer is the machine, and it is
auto-loaded — so its length is a permanent context cost on every matching edit.
Seven bullets is the ceiling. A Rule accumulating paragraphs of rationale is a
Decision wearing a Rule's clothes.

### Domain — one aggregate, its model, lifecycle, and invariants

Belongs: why it is a consistency boundary; the fields that carry **meaning**;
the legal state transitions; invariants with stable ids and live tests.

Does not belong: the schema (generated), query patterns, handler mechanics,
cross-boundary sequences.

Invariants live here rather than in their own type because an invariant cannot
be understood without the aggregate it constrains. Give each a stable id and a
`verified_by` naming a real test — an unenforced invariant is a wish.

State each invariant so it can be falsified, and say which case matters. Usually
the concurrent one.

### Flow — one trigger, crossing a boundary

Belongs: the single trigger; participants; the ordered steps with a mermaid
diagram; **what state is left behind when each step fails**; acceptance criteria
with stable ids naming real tests.

Does not belong: single-context CRUD, anything with one participant,
per-endpoint documentation.

The threshold: two or more separate participants, or ordering that is
load-bearing. A Flow per endpoint means nobody reads any of them. The failure
section is the reason the type exists — without it you have drawn the happy path.

### Term — one noun that outsiders use

Belongs: the definition in one or two sentences, written for someone who does
not read code; the near-miss it gets confused with and why the distinction
matters.

Does not belong: class names, implementation vocabulary, anything needing
paragraphs.

`## Not to be confused with` does the real work. If nothing is confusable with
the word, it is probably too obvious to need defining. Use `synonyms:` for
genuine synonyms — words the codebase might drift toward — not for near-misses,
which belong in the prose section.

### Interface — one external system, the semantics no schema captures

Belongs: consistency and ordering guarantees; the error taxonomy with which
errors are **retryable**; the retry and timeout policy and *why those numbers*;
known deviations from their documentation.

Does not belong: endpoint lists, request/response schemas, field tables. All
generated. An authored document restating a schema is guaranteed drift.

`## Known deviations` is the highest-value section — it holds what was learned
during an incident and exists nowhere else. Cite every external claim; an
assertion about a third party should be traceable to a source rather than to a
hallucination.

### Runbook — one symptom, for a reader under stress

Belongs: the symptom as the on-call engineer sees it; how to confirm it is real
*before* acting; numbered steps with exact commands; when and to whom to
escalate; the tempting action that makes it worse.

Does not belong: explanation of why the system works this way; multiple
symptoms; anything not actionable at 3am.

Name the document after the symptom, not the cause. `## Do not` is the section
that saves the incident. A step without an exact command is not a step.

---

## Editing an existing document (the MERGE case)

The common case, and it has two hard constraints.

**Bump `timestamp` only for a significant change.** Adding a rule bullet is
significant; fixing a typo is not. Drift detection compares document timestamps
to code commit dates, so bumping on typos destroys every staleness signal in the
framework.

**If the edit pushes the document out of its length band, re-check granularity
before proposing it**, not after. Ask the falsification test: if this document
is now wrong, can you say what is wrong in one sentence without "and"? If not,
propose splitting the target — that is a healthy outcome, not a failure.

---

## Validate, then hand it over

```bash
python scripts/docs/validate.py --file <path> --homogeneity
```

Fix every ERROR. Each one is mechanically fixable and carries a stated fix — act
on the `fix:` line rather than guessing. WARN and INFO need judgment; read them,
address what is real, and say why you left the rest.

Then spawn the `doc-reviewer` subagent with only the document path and the
exemplar path. **Do not summarise your reasoning to it** — fresh context is the
entire mechanism, and a helpful summary destroys it. Relay its verdict verbatim.

Finally: show a diff and stop. Do not commit. Admission belongs to the human.

---

## Never

- Write to `generated/`, a generated glossary index, or any `index.md` — all
  generated; edit the source of truth and run
  `python scripts/docs/genindex.py --write`.
- Modify a document whose type is `immutable_body` — supersede it instead.
- Restate generated content in an authored document. Structure is generated,
  meaning is authored. A hand-copied column list is a time bomb.
- Edit `.docmeta/profile.yaml`, `.docmeta/templates/`, or `.docmeta/reference/`.
- Add a frontmatter field that is not in the profile's catalogue, or a tag that
  is not in the closed vocabulary.
