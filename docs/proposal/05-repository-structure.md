# 05 — Repository Structure

## Design constraint that shapes everything below

`docs/` **is** the OKF bundle, and nothing that is not an OKF concept may live inside it.

OKF conformance requires that every non-reserved `.md` file in the bundle tree carries parseable frontmatter with a non-empty `type`. Templates, migration notes, and the profile do not satisfy that and never will. The tempting fix — underscore-prefixed directories the validator skips — is a silent deviation from the standard, and silent deviations are what the framework exists to prevent.

So framework machinery lives **outside** the bundle, in `.docmeta/`. This costs one extra top-level directory and buys strict conformance with no exclusion list, which means any off-the-shelf OKF validator or visualiser works against `docs/` unmodified.

---

## Complete tree

```
<repo-root>/
├── CLAUDE.md                          # router into docs/; ~30 lines, not a manual
├── src/                               # application code
├── tests/                             # tests; targets of verified_by
│
├── docs/                              # ═══ THE OKF BUNDLE ═══
│   ├── index.md                       # reserved. okf_version + profile_version
│   ├── log.md                         # reserved. curated change history
│   ├── charter.md                      # type: Charter (singleton)
│   │
│   ├── decisions/
│   │   ├── index.md
│   │   └── 0001-postpaid-model.md     # NNNN-slug.md, immutable
│   │
│   ├── rules/                         # symlinked as .claude/rules
│   │   ├── index.md
│   │   └── persistence.md             # <concern>.md
│   │
│   ├── domain/
│   │   ├── index.md                   # the context map lives here
│   │   ├── credit/
│   │   │   ├── index.md
│   │   │   ├── org-credit-account.md  # one aggregate per file
│   │   │   └── credit-ledger.md
│   │   ├── cycle/
│   │   ├── spend/
│   │   ├── billing/
│   │   └── identity/
│   │
│   ├── flows/
│   │   ├── index.md
│   │   └── authorize-spend.md         # <verb>-<object>.md
│   │
│   ├── language/
│   │   ├── index.md                   # GENERATED full glossary view
│   │   └── allocation.md              # <term>.md, one noun per file
│   │
│   ├── interfaces/
│   │   ├── index.md
│   │   └── paypal.md                  # <system>.md
│   │
│   ├── operations/
│   │   ├── index.md
│   │   └── cycle-close-stuck.md       # <symptom>.md
│   │
│   └── generated/                     # AGENT-WRITE-DENIED
│       ├── index.md
│       ├── api-reference.md
│       ├── schema.md
│       ├── invariants.md              # flat register across aggregates
│       └── graph.md                   # derived back-links
│
├── .docmeta/                          # ═══ FRAMEWORK MACHINERY (not OKF) ═══
│   ├── profile.yaml                   # THE KEYSTONE — types, fields, bands, exemplars
│   ├── templates/
│   │   ├── decision.md
│   │   ├── rule.md
│   │   ├── domain.md
│   │   ├── flow.md
│   │   ├── term.md
│   │   ├── interface.md
│   │   └── runbook.md
│   ├── exemplars.yaml                 # type → exemplar concept ID + selection date
│   ├── migrations/
│   │   └── 0001-initial-profile.md
│   ├── rejections.jsonl               # append-only admission log
│   └── reports/                       # GENERATED, gitignored
│       ├── validation.json
│       ├── drift.json
│       └── health.json
│
├── .claude/
│   ├── rules -> ../docs/rules         # symlink
│   ├── settings.json
│   ├── commands/{doc,doc-review,doc-audit,doc-migrate}.md
│   ├── agents/doc-reviewer.md
│   ├── hooks/*.sh
│   └── state/                         # gitignored session scratch
│
└── scripts/docs/
    ├── validate.py                    # profile-driven validator
    ├── drift.py                       # drift detector
    ├── genindex.py                    # index.md + generated/ regeneration
    ├── migrate.py                     # migration runner
    ├── audit.py                       # health metrics
    └── supersede.py                   # the only writer to decisions/ frontmatter
```

---

## Per-directory contract

### `docs/` (bundle root)

| | |
|---|---|
| Purpose | The complete curated knowledge base. The unit of distribution. |
| Belongs | `index.md`, `log.md`, `charter.md`, and the eight category directories |
| Does not belong | Templates, scripts, reports, configuration, anything without a `type` |
| Naming | lowercase-kebab, `.md` only |
| Auto-loaded | `charter.md` only, via `CLAUDE.md` |
| CI validates | Yes — full validator, every file |

`index.md` is the only place frontmatter is permitted in a reserved file, and it carries `okf_version` and the project extension `profile_version`.

### `docs/decisions/`

| | |
|---|---|
| Purpose | Immutable record of choices among real alternatives |
| Belongs | `type: Decision` only |
| Does not belong | Instructions (→ Rule), status updates, anything with no counterfactual |
| Naming | `NNNN-kebab-slug.md`, zero-padded, monotonic, **never renumbered** |
| Auto-loaded | No |
| Consumers | Human + agent, on demand |
| CI validates | Yes, plus immutability: a modified body on an existing file is an ERROR |

Numbering is permanent even when a Decision is superseded. Gaps are fine. Renumbering breaks every inbound `derived_from`.

### `docs/rules/`

| | |
|---|---|
| Purpose | Imperative instruction for future code, path-scoped |
| Belongs | `type: Rule` only |
| Does not belong | Rationale beyond one sentence, enforceable constraints (V4), general practice (V5) |
| Naming | `<concern>.md` — `persistence.md`, `concurrency.md`, `api-contract.md` |
| Auto-loaded | **Yes**, path-scoped via the `paths` frontmatter field |
| Consumers | Claude Code primarily |
| CI validates | Yes, plus: every non-heading bullet carries a MUST/MUST NOT/SHOULD/MAY verb |

This directory is symlinked to `.claude/rules`. One consequence to accept: `index.md` has no frontmatter (OKF reserved), so Claude Code loads it unconditionally on every session. Keep it short — it is a category index plus admission criteria, roughly 30 lines, which is an acceptable permanent context cost.

### `docs/domain/`

| | |
|---|---|
| Purpose | Aggregates, their models, lifecycles, and invariants |
| Belongs | `type: Domain`, one aggregate per file, grouped by bounded context |
| Does not belong | Full schemas (generated), query patterns, cross-boundary sequences (→ Flow) |
| Naming | `<context>/<aggregate-kebab>.md` |
| Auto-loaded | No; `CLAUDE.md` instructs reading `<context>/index.md` before implementing |
| CI validates | Yes, plus: `## Invariants` present, each invariant has an ID and `verified_by` |

`docs/domain/index.md` carries the context map — the relationships between contexts — as an index body rather than a concept, because it is navigational rather than assertive.

### `docs/flows/`

| | |
|---|---|
| Purpose | Ordered sequences crossing context or system boundaries |
| Belongs | `type: Flow`, one trigger per file |
| Does not belong | Single-context CRUD, per-endpoint documentation |
| Naming | `<verb>-<object>.md` |
| Auto-loaded | No |
| CI validates | Yes, plus: `verified_by` non-empty (mandatory for this type), `## Failure modes` present |

### `docs/language/`

| | |
|---|---|
| Purpose | Ubiquitous language |
| Belongs | `type: Term`, one noun per file |
| Does not belong | Implementation vocabulary, class names, anything failing V6 |
| Naming | `<term-kebab>.md`, singular noun |
| Auto-loaded | No; the generated index may be referenced from `CLAUDE.md` |
| CI validates | Yes, plus: length ≤ 30 lines, `## Not to be confused with` present |

`index.md` here is **generated** by `genindex.py` from each term's `description`, producing the single-page glossary humans want. Hand edits are overwritten; the hook denies them.

### `docs/interfaces/`

| | |
|---|---|
| Purpose | Semantics of contracts with systems we do not control |
| Belongs | `type: Interface`, one external system per file |
| Does not belong | Endpoint lists, schemas, field tables (all generated) |
| Naming | `<system-kebab>.md` |
| Auto-loaded | No |
| CI validates | Yes, plus decay: `timestamp` older than the type's decay period is a WARN |

### `docs/operations/`

| | |
|---|---|
| Purpose | Actionable procedures for a reader under stress |
| Belongs | `type: Runbook`, one symptom or scheduled operation per file |
| Does not belong | Explanation, architecture, multi-symptom guides |
| Naming | `<symptom-kebab>.md` |
| Auto-loaded | No |
| CI validates | Yes, plus decay, plus: at least one fenced command block |

### `docs/generated/`

| | |
|---|---|
| Purpose | Derived artefacts with a single machine source of truth |
| Belongs | Only files listed in `profile.yaml → generated`, each with `authored_by: generated` and `source_of_truth` |
| Does not belong | Anything hand-written or agent-written |
| Naming | `<artefact>.md` |
| Auto-loaded | No |
| Write access | **Denied to the agent by a `PreToolUse` hook**; written only by `scripts/docs/genindex.py` in CI |
| CI validates | Yes, plus: regenerate and diff — a non-empty diff fails the build |

### `.docmeta/`

Outside the bundle by design. Human- and script-owned. `profile.yaml` is the only file here a human edits regularly, and every edit to it is a framework change that must be accompanied by a migration ([18-evolution-and-migration.md](18-evolution-and-migration.md)). `reports/` is gitignored — reports are derived and their churn would pollute history.

---

## Naming conventions, consolidated

| Element | Convention | Rationale |
|---|---|---|
| Files | lowercase-kebab, `.md` | Stable across filesystems; OKF concept IDs are paths |
| Decisions | `NNNN-slug.md` | Sortable, permanently addressable, never renumbered |
| Terms | singular noun | "allocation", not "allocations" |
| Flows | `verb-object` | "authorize-spend"; makes the trigger explicit |
| Runbooks | symptom, not cause | "cycle-close-stuck" — the on-call engineer knows the symptom |
| Directories | lowercase, plural except `domain/` and `language/` | Both are mass nouns |
| Invariant IDs | `INV-<CONTEXT>-NN` | Referenced from test names |
| Acceptance IDs | `AC-<flow-slug>-NN` | Mirrored in integration test names |
| `type` values | PascalCase singular | OKF leaves this to the producer; the registry is `profile.yaml` |

**Paths are the concept IDs.** A moved file is a broken concept ID and breaks every inbound link. Moving a document is a migration, not a refactor — see [18-evolution-and-migration.md](18-evolution-and-migration.md#path-convention-change).

---

## What is deliberately absent

**No `docs/architecture/`** — dissolved ([04-document-taxonomy.md](04-document-taxonomy.md#rejected-types)).

**No `docs/guides/` or `docs/how-to/`** — tutorial content has no admission gate that works. Every tutorial fails V1: if it teaches how to use the system, the system's interface is the source of truth and the tutorial duplicates it. Onboarding material, if needed, is a README in `src/`, outside the bundle.

**No per-directory `log.md`** — OKF permits it at any level. Rejected: per-directory logs are the most reliably abandoned artefact in any documentation system, and `git log` already answers the granular question. One curated `docs/log.md` at the root, updated on admission and migration only.

**No `docs/adr/`** — the acronym is jargon. `decisions/` is what the directory holds.

**No status directories** (`draft/`, `approved/`) — status is frontmatter. Directory-encoded status means every promotion is a file move, and every move breaks concept IDs.
