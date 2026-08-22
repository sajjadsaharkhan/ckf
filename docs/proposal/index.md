# Curated Knowledge Framework (CKF)

A documentation framework and governance system for AI-first, human-led software projects.

**Status:** Proposal, v1.0
**Target substrate:** an OKF v0.1 knowledge bundle at `docs/`, governed by Claude Code commands, hooks, subagents, and CI.

---

## The problem this solves

Documentation systems fail in one of two directions.

**Direction A — starvation.** Nobody writes anything down. Every decision is re-derived, every invariant is rediscovered by breaking it, and an AI agent working in the repository has no access to intent. This is the failure mode most teams recognise.

**Direction B — flooding.** This is the failure mode AI-assisted development introduces, and it is worse. An agent can write a plausible document in nine seconds. Given any capture mechanism at all, it will produce hundreds of them: restatements of code, one-off gotchas, decisions that were never decisions, terms that are variable names. The corpus grows faster than anyone can read it, the signal-to-noise ratio collapses, and the documentation becomes something people route *around*. Worse, the agent then retrieves its own low-value output as authoritative context and the noise compounds.

CKF exists because the second failure is now the likely one. The bottleneck in an AI-first codebase is not writing capacity. It is **admission control**: deciding what earns a permanent place in the corpus, and refusing everything else.

The framework's single most important behaviour is saying **no**. On a healthy project running CKF, 60–80% of candidate knowledge is rejected, and the most common outcome of the capture command is *"this belongs in a commit message."*

## Core philosophy

1. **Default REJECT.** The burden of proof is on the candidate. A missing document costs one rediscovery. A bad document costs every future reader's attention, forever, plus a permanent maintenance obligation, plus dilution of the documents around it.
2. **Value before routing.** Never ask "what type of document is this?" before establishing that it should exist at all. Asking the type question first silently assumes the answer is yes.
3. **"Nothing" is a first-class outcome.** Code comments, test names, commit messages, and static analyzers are *destinations*, not failures.
4. **Executable enforcement beats prose.** If an analyzer, architecture test, or EF convention can enforce a rule, build that instead. Prose that duplicates executable enforcement rots into contradiction with it.
5. **One document, one thing you can be wrong about.** Granularity is governed by falsifiable claims, not by length.
6. **Homogeneity by exemplar, not by adjective.** "Is this good quality?" is unanswerable. "Does this match the section structure, length band, and verb mood of the category exemplar?" is mechanically checkable.
7. **Deterministic checks over LLM judgment.** LLM judgment is used only where a script provably cannot decide, and its output is always a proposal for a human, never a commit.
8. **Humans hold the final authority over durable knowledge.** Agents propose; humans admit.

## Architecture at a glance

```
                    ┌──────────────────────────────────────┐
   observation ───► │  ADMISSION  (5 mandatory value gates)│──► REJECT (~70%)
                    └──────────────┬───────────────────────┘    → comment / test /
                                   │ pass                          commit / analyzer /
                    ┌──────────────▼───────────────────────┐       discard
                    │  ROUTING   (deterministic table)     │
                    └──────────────┬───────────────────────┘
                                   │ one of 8 types
                    ┌──────────────▼───────────────────────┐
                    │  GRANULARITY (create / merge / split)│
                    └──────────────┬───────────────────────┘
                                   │
                    ┌──────────────▼───────────────────────┐
                    │  DRAFT  →  HOMOGENEITY  →  VALIDATOR │
                    └──────────────┬───────────────────────┘
                                   │
                    ┌──────────────▼───────────────────────┐
                    │  FRESH-CONTEXT REVIEW (subagent)     │
                    └──────────────┬───────────────────────┘
                                   │
                    ┌──────────────▼───────────────────────┐
                    │  HUMAN APPROVAL  →  PR  →  CI GATE   │
                    └──────────────────────────────────────┘
```

Three artefacts hold the system together:

| Artefact | Location | Role |
|---|---|---|
| **The bundle** | `docs/` | A strictly OKF-conformant knowledge bundle. Nothing else lives here. |
| **The profile** | `.docmeta/profile.yaml` | Machine-readable definition of types, required fields, length bands, exemplars, decay periods. **The validator is data-driven from this file**, which is what makes framework evolution tractable. |
| **The harness** | `.claude/`, `scripts/docs/` | Commands, hooks, subagent, validator, drift detector, index generator, migrator. |

The profile is the keystone. Because every check reads its parameters from `profile.yaml` rather than hard-coding them, the question *"which existing documents became non-compliant when we changed the framework?"* reduces to *"bump the profile and run the validator."* No human has to discover the affected set.

## How this proposal is organised

Read in order for the first pass. Each file owns exactly one topic and cross-references the others.

| File | Topic |
|---|---|
| [01-principles.md](01-principles.md) | The eight principles, their justification, and the failure modes each prevents |
| [02-knowledge-admission.md](02-knowledge-admission.md) | The Value Gate: five mandatory tests, outcomes, escalation, rejection tracking |
| [03-routing.md](03-routing.md) | Deterministic routing from admitted knowledge to artefact type |
| [04-document-taxonomy.md](04-document-taxonomy.md) | The eight document types, and the types deliberately **rejected** |
| [05-repository-structure.md](05-repository-structure.md) | Full directory tree; per-directory contract |
| [06-okf-profile.md](06-okf-profile.md) | OKF conformance, the field catalogue, and every project extension with its justification |
| [07-document-templates.md](07-document-templates.md) | Template + validation rules for each type |
| [08-relationships.md](08-relationships.md) | The authored/derived relationship model and the knowledge graph |
| [09-granularity.md](09-granularity.md) | SPLIT and MERGE triggers, per-type size bands |
| [10-homogeneity.md](10-homogeneity.md) | The exemplar system and mechanical conformance checks |
| [11-document-lifecycle.md](11-document-lifecycle.md) | End-to-end workflow with responsibility assignment |
| [12-commands.md](12-commands.md) | Claude Code commands, with full prompt bodies |
| [13-hooks-and-agents.md](13-hooks-and-agents.md) | Hook configuration, the reviewer subagent, loop-safety analysis |
| [14-validation.md](14-validation.md) | The validator: complete rule catalogue with IDs, severities, auto-fixes |
| [15-drift-detection.md](15-drift-detection.md) | Ten drift classes, detection, severity, remediation |
| [16-generated-documentation.md](16-generated-documentation.md) | Provenance model, write protection, source-of-truth rules |
| [17-quality-governance.md](17-quality-governance.md) | Health metrics, audits, deprecation, archival |
| [18-evolution-and-migration.md](18-evolution-and-migration.md) | How the framework changes without fragmenting the corpus |
| [19-implementation-plan.md](19-implementation-plan.md) | Five phases with acceptance criteria |
| [20-design-review.md](20-design-review.md) | Adversarial self-review; what was cut and why; residual risks |
| [exemplars/](exemplars/index.md) | Real, complete reference documents — one per type |

**Fast paths.** To decide whether to adopt: README → 01 → 02 → 20. To implement: 19, following its file-by-file order. To understand a single decision: 20 first, it lists what was challenged and rejected.

## Recommended implementation order

Do not implement everything at once. The phases in [19-implementation-plan.md](19-implementation-plan.md) are ordered so that each delivers value alone and the early ones are reversible.

| Phase | Delivers | Effort |
|---|---|---|
| 0 | Baseline audit of existing docs against the taxonomy | 0.5 day |
| 1 | Bundle skeleton, `profile.yaml`, validator, CI gate | 2 days |
| 2 | Exemplars, templates, migration of existing docs | 2–3 days |
| 3 | `/doc` admission command + rejection log | 1 day |
| 4 | Hooks, `doc-reviewer` subagent, drift detection | 2 days |
| 5 | Governance: audit command, metrics, deprecation policy | 1 day |

**Phase 1 is the highest-leverage and is worth doing even if you adopt nothing else.** A data-driven validator with a CI gate makes every later addition cheap. Phase 3 without Phase 1 is not worth doing: an admission command with nothing to validate its output against degrades into an LLM writing whatever it likes.

## What this framework does not do

- It does not attempt to document the codebase comprehensively. Coverage is not a goal and is not measured.
- It does not replace tests. Tests own exact behaviour; documentation owns intent and invariants.
- It does not generate documentation from code automatically, except for the four derived artefacts listed in [16-generated-documentation.md](16-generated-documentation.md).
- It does not make quality judgments the framework cannot defend mechanically. Where LLM judgment is unavoidable, [20-design-review.md](20-design-review.md) names it explicitly as residual risk.
