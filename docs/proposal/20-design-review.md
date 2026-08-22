# 20 — Design Review

An adversarial pass over this proposal, written as a skeptical Staff engineer would. Findings that led to changes are marked **APPLIED** and the change is already reflected in the other files. Findings that could not be resolved are recorded as residual risks with their mitigation and the trigger for revisiting.

---

## Changes applied during design

### C1 — `Invariant Set` as a document type — **APPLIED: dissolved into Domain**

The earlier design had `Invariant Set` as a peer type. It fails this framework's own MERGE trigger M1: an invariant document cannot be understood without opening its aggregate document, because an invariant is a property *of* an aggregate.

Preserving separation would have meant the framework violating a rule it enforces on everyone else. Invariants are now sections inside Domain documents with stable IDs (`INV-CREDIT-01`) and mandatory `verified_by`. The retrievability argument is answered by the generated flat register at `docs/generated/invariants.md`.

### C2 — `/rule`, `/adr`, `/term` — **APPLIED: replaced by `/doc`**

Type-named commands route before they evaluate, which is exactly [P2](01-principles.md#p2--value-before-routing) inverted. `/adr` cannot honestly ask "should this exist?" because it was invoked to make an ADR. In practice these commands would have a ~100% admission rate with a Value Gate performing as decoration.

One command, `/doc`, plus `--as=<type>` as a *logged* override with a reported rate.

### C3 — Bidirectional relationships — **APPLIED: authored one way, derived the other**

The brief's examples (`Term → used_by`, `Invariant → enforced_by`) are all inverses of edges authored elsewhere. Authoring both directions doubles the maintenance surface for zero information, and guarantees half-updated pairs. Now: five authored relationships, all inverses generated.

### C4 — Architecture documentation — **APPLIED: rejected as a type**

No falsifiable claim, no natural update trigger, no owner. It is the most reliably stale document in every corpus that has one. Dissolved into Decision (why), Domain (what), generated diagrams (current state).

### C5 — Scoring the Value Gate — **APPLIED: rejected in favour of conjunctive booleans**

A weighted score lets a strong signal compensate for a failed one — a candidate that is hard to rediscover but fully analyzer-enforceable would pass a threshold and should not. Every compensation path is a hole. Booleans cannot be argued into a yes.

### C6 — `docs/_meta/` inside the bundle — **APPLIED: moved to `.docmeta/` outside**

Templates and migrations cannot carry `type` frontmatter, so keeping them in `docs/` would require an exclusion list, which is a silent deviation from OKF conformance. Moving them out costs one directory and buys strict conformance with no exclusions, so any third-party OKF tool works unmodified.

### C7 — Per-document `review_by` — **APPLIED: replaced by per-type `decay_days`**

A date on every document is a large maintenance surface expressing a policy with eight distinct values. Moved to `profile.yaml`. Five other proposed fields (`version`, `confidence`, `audience`, `priority`, `aliases`) were cut for having no consumer.

### C8 — Per-directory `log.md` — **APPLIED: root only**

OKF permits it at any level. Per-directory logs are the most reliably abandoned artefact in any documentation system, and `git log` already answers the granular question.

---

## Residual risks

Risks that could not be designed away. Each has a mitigation and a trigger for revisiting.

### R1 — The Value Gate depends on LLM judgment at its most important point

V1 ("could a competent engineer re-derive this in ten minutes?") and V5 ("would a capable agent already do this?") are judgments, and they are the two gates doing most of the rejecting. A model that is systematically generous on either lets the corpus flood.

**Mitigation.** Three independent checks on the same judgment: the drafting agent, the fresh-context `doc-reviewer` re-running the gate cold, and the human at stage 10. Plus M1 (rejection rate) making systematic generosity visible in aggregate, and the quarterly calibration ritual as the correction.

**Honest assessment.** This is not eliminated, only monitored. The framework's defence is that the *aggregate* is measurable even when individual judgments are not.

**Revisit if.** M1 drifts below 0.50 for two consecutive months despite calibration. The fix would be a hard cap on admissions per month, forcing explicit prioritisation.

### R2 — Silently reversed decisions

If someone implements optimistic concurrency despite a Decision choosing pessimistic, no drift class fires. Paths exist, timestamps are fine, the validator is green. The corpus now contains a confident lie.

**Mitigation.** Partial only. The `Stop` agent hook may notice a contradiction; it will miss most. `derived_from` means a Rule exists at the point of coding, path-scoped, saying what to do.

**Honest assessment.** **This is the framework's largest blind spot.** Detecting it requires understanding intent, which no deterministic check can do.

**Revisit if.** It happens twice. The response would be architecture tests asserting the *structural consequences* of high-value Decisions — testing that no optimistic-concurrency attribute appears in the credit assembly, rather than testing the decision itself.

### R3 — Residual LLM judgment in granularity and homogeneity

S4–S6, M1, M5, H5–H7 cannot be scripted.

**Mitigation.** All are WARN or advisory; none blocks. Mechanical proxies (S1 description conjunctions, S2 claim counts, H1 headings, H4 example density) carry most of the load and are deterministic.

**Honest assessment.** Acceptable. The judgment dimensions add value when they fire and cost nothing when they are wrong, because they cannot block.

### R4 — Sixteen frontmatter fields is a lot

Six OKF plus fourteen extensions, of which no single document carries more than eight.

**Mitigation.** Every field has a named consumer in `profile.yaml`; five candidates were cut for lacking one. The per-type requirement matrix keeps individual documents manageable.

**Honest assessment.** The count is defensible but near the limit. `related`, `granularity_exception`, and `enforcement` are the weakest — each is optional and each has a real consumer, but if the corpus reaches a year with `granularity_exception` unused on any document, cut it.

**Revisit if.** Any optional field is unused across the whole corpus after two quarters.

### R5 — Unlinked Rules

`derived_from` is optional, so a Rule may have no link to the Decision that produced it. When that Decision is superseded, D5 does not fire and the Rule keeps instructing the agent to follow a reversed policy.

**Mitigation.** `/doc` proposes `derived_from` whenever it routes a candidate that produced both a Decision and a Rule. `doc-reviewer` flags a Rule with no `derived_from` where a plausible Decision exists.

**Honest assessment.** Genuinely unresolved. Making it mandatory is worse — it would generate ceremonial ADRs for conventions nobody decided, which is precisely the flooding the framework prevents. The asymmetry favours accepting the gap.

### R6 — The framework has more specification than the corpus it governs

Twenty-one files here; 45–140 documents there. That ratio invites the obvious objection.

**Honest assessment.** Partly fair, and it is why this proposal is **not** intended to live in `docs/`. It is scaffolding: read during implementation, then reduced to `profile.yaml` (the machine-readable part), the templates, the eight category `index.md` admission blocks, and the command prompts. Those are the artefacts that persist. This directory can be archived after Phase 5.

**What to actually watch for.** If the framework needs a second round of specification files to explain the first, it has failed. One round is scaffolding; two is a bureaucracy.

### R7 — Terms may still flood

Term is the one type permitting hundreds of micro-documents, exempt from M3 and M4. V6 is the only gate holding the line, and it is a judgment.

**Mitigation.** D8 (orphan Terms with zero usage) proposes archival. The expected count is 15–40.

**Revisit if.** Terms exceed 60. Consider a hard cap, or requiring that a Term appear in at least two other documents within a quarter of admission.

---

## Consistency check

Deliberate cross-checks against internal contradiction.

| Potential contradiction | Resolution |
|---|---|
| P5 (claims, not length) vs length bands in `profile.yaml` | Bands are INFO smells that trigger a claim count; `granularity_exception` records the override. Stated in [09](09-granularity.md#why-length-is-a-smell-not-a-rule). |
| Decisions immutable vs `superseded_by` written into them | Body immutable, frontmatter status pair machine-written by `supersede.py`. The one exception, with a mechanical writer and a body-hash check. |
| P7 (deterministic over LLM) vs an agent hook on `Stop` | The agent hook cannot block. It injects `additionalContext` only. |
| P8 (humans admit) vs auto-fix | `--fix` handles only provably intent-preserving formatting. Never content. Never invoked by a command. |
| "Prefer MERGE" vs "one document one claim-set" | MERGE that would create a second claim-set becomes a SPLIT of the target. Explicit in [03](03-routing.md#second-stage-create-merge-or-split) and [11](11-document-lifecycle.md). |
| Rules auto-load vs Rules ≤150 lines vs ≤7 bullets | Mutually reinforcing. The auto-load cost is what justifies the limits. |
| OKF permissiveness vs our strictness | Two layers, explicitly separated. We never violate OKF; we are stricter. Stated in [06](06-okf-profile.md#where-ckf-knowingly-diverges-from-okfs-spirit). |
| Immutable Decisions vs exemplar improvement | Acknowledged: the Decision exemplar can only be replaced, not improved. Expect it to change more often. |

### Circular dependencies checked

- **profile → validator → profile.** Not circular: the validator *reads* the profile. `profile.yaml` is hand-written and human-only.
- **exemplar → validation → exemplar.** The exemplar is a normal document validated by the same rules. If an exemplar fails validation, that is a real finding — fix the exemplar.
- **`/doc` → rejections.jsonl → `/doc`.** Append-only, read for prior art. No cycle.
- **Domain ↔ Flow references.** Prose links, untyped, cycles permitted and harmless. Only `supersedes` is checked for acyclicity, and only Decisions participate.

---

## What a skeptical reviewer would still push back on

Three objections I would raise if handed this, with the honest answer.

**"Eight document types is still too many. Could this be four?"**
Plausibly. The weakest are Charter (one document — does it need a type?) and Interface (arguably a Domain document for external systems). The argument for keeping them is that both have distinct required headings and distinct decay behaviour, and collapsing them would put type-specific validation into conditional logic inside another type. But if after a year Charter is one file and Interface is three, collapsing to six is a reasonable simplification.

**"The quarterly calibration ritual is the whole framework, and it is the one thing you cannot automate."**
Correct, and stated as such in [17](17-quality-governance.md#the-quarterly-calibration-ritual). Everything else operates *at* a threshold; only that hour decides *where* the threshold sits. If that hour does not happen, the framework runs at whatever calibration it was born with and slowly diverges from what the project needs. This is the single largest adoption risk and it is organisational, not technical.

**"You have specified a validator you have not written."**
True. The rule catalogue is specified to the level of ID, check, severity, and fix string, which is enough for implementation but not the same as working code. Phase 1's acceptance criteria are deliberately concrete for this reason — particularly the profile-driven test, which is the property everything else depends on. If that test cannot be made to pass, the evolution mechanism in [18](18-evolution-and-migration.md) does not work, and the framework should be reconsidered rather than shipped with a hard-coded validator.
