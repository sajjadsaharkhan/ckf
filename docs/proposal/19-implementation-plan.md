# 19 — Implementation Plan

Six phases. Each delivers value independently; each is reversible until the next begins. Total effort roughly **8–10 working days**, spread over three to four weeks so that real usage informs later phases.

**Do not implement phases out of order.** Phase 3 (`/doc`) without Phase 1 (the validator) produces an agent writing documentation with nothing to check it against, which is worse than no framework — it manufactures plausible documents at speed with no gate.

---

## Phase 0 — Baseline audit

**Objective.** Know what you have before changing anything. Half a day, no code.

**Steps**

1. Inventory every existing document. For each: which of the eight types is it, or is it none?
2. Run the Value Gate manually on ten existing documents chosen at random. Record which would be rejected today.
3. Identify which existing documents are candidate exemplars per type.
4. List documents that are clearly generated-in-spirit (hand-maintained API lists, ERDs, schema copies).

**Human decisions required**

- Are the eight types right for this project, or does it need a ninth? (Adding one costs a routing question, a template, and a real exemplar.)
- Which bounded contexts exist, and what is the closed context-tag vocabulary?

**Acceptance**

- A table: existing document → proposed type → keep / rewrite / delete / generate.
- The rejection count from step 2 is written down. If it is above 50%, expect Phase 2 to be a rewrite rather than a migration, and plan accordingly.

---

## Phase 1 — Bundle, profile, validator, CI gate

**Objective.** A strictly conformant bundle and a working data-driven validator. **This is the highest-leverage phase and is worth doing alone.**

**Files to create**

```
docs/index.md                       okf_version, profile_version, bundle map
docs/log.md
docs/{decisions,rules,domain,flows,language,interfaces,operations,generated}/
.docmeta/profile.yaml               from 06-okf-profile.md, project values filled in
.docmeta/templates/*.md             seven templates from 07-document-templates.md
scripts/docs/validate.py
scripts/docs/genindex.py
.gitlab-ci.yml                      docs:validate (blocking) + docs:advisory
```

**Validator build order** — do not build the catalogue in numeric order; build by leverage:

1. V001–V008 (OKF conformance) — small, and makes the bundle standard-compliant immediately
2. V010–V019 (frontmatter shape) — profile-driven, the core loop
3. V300–V302 (headings, mood, example density) — the homogeneity backbone
4. V100–V106 (relationships)
5. V02x–V09x (per-type structure)
6. V200–V206 (granularity, all INFO/WARN)
7. V400–V403 (generated protection)

Stop after step 3 if time is short. Steps 1–3 catch most of what matters.

**Human decisions required**

- Length bands per type — start from the values in `profile.yaml` here and tune after Phase 2.
- The closed tag vocabulary.
- Blocking versus advisory split in CI.

**Acceptance**

- `validate.py --all` runs clean on the empty skeleton.
- Changing a `required_fields` entry in `profile.yaml` changes the validator's output with no code change. **Test this explicitly** — it is the property the entire evolution mechanism depends on.
- CI fails on a deliberately malformed document and passes when it is fixed.
- `genindex.py --write` produces indexes; `--check` exits non-zero after a hand edit.

---

## Phase 2 — Exemplars, migration, symlink

**Objective.** Populate the bundle with real documents and pick the exemplars everything else is judged against.

**Steps**

1. Write or rewrite **one document per type**, to the standard you want. These become the exemplars. Do not designate a mediocre document as an exemplar — every subsequent document inherits its flaws.
2. Record them in `.docmeta/exemplars.yaml` with a written rationale each.
3. Migrate existing documents per the Phase 0 table. Existing ADRs become `docs/decisions/NNNN-*.md` with frontmatter added; **do not renumber**.
4. Delete or replace anything marked "generate" with a real generator.
5. Capture the baseline: `validate.py --all --format json > .docmeta/baseline.json`.
6. Symlink: `ln -s ../docs/rules .claude/rules`. Add `paths` frontmatter to every Rule.
7. Write `.docmeta/migrations/0001-adopt-ckf.md` with the baseline as its exempt set.
8. Add the `<!-- CKF:MANUAL -->` admission-criteria block to each category `index.md`.

**Human decisions required**

- Exemplar selection — the single most consequential decision in the whole implementation.
- Which existing documents to delete outright. Be aggressive: a document that fails the Value Gate today will not improve by being migrated.

**Acceptance**

- Eight exemplars exist, each passing `validate.py --homogeneity` cleanly.
- `/memory` in Claude Code shows the Rule files loading when a matching source path is opened. If they do not appear, the `paths` glob is not matching.
- Baseline is captured and its size recorded as the Phase-2 M7 starting value.

---

## Phase 3 — The `/doc` command and rejection log

**Objective.** Admission control in daily use.

**Files to create**

```
.claude/commands/doc.md             full prompt from 12-commands.md
.docmeta/rejections.jsonl           empty, gitignored? NO — committed
CLAUDE.md                           the documentation contract block
```

`rejections.jsonl` is committed. It is a shared asset — prior verdicts must be visible to everyone, and the calibration metrics depend on the whole team's history.

**`CLAUDE.md` block** (keep it to roughly this length; specificity and concision drive adherence):

```markdown
## Documentation contract

- docs/ owns WHY and invariants. Tests own exact behaviour. Code owns HOW.
- Before implementing in a bounded context, read docs/domain/<context>/index.md.
- Never restate a rule from docs/rules/ in a code comment. Link the concept ID.
- Do not create documentation directly. Run /doc — it evaluates first, and
  most candidates correctly become a test, a comment, or an analyzer.
- Never edit docs/generated/** or an existing docs/decisions/*.md.
- Propose doc diffs; never commit them without approval.
```

**Human decisions required**

- Run `/doc` on ten real candidates during week one and check the rejection rate. Below 50% means the prompt is too permissive — usually V5 being applied weakly.

**Acceptance**

- Ten `/doc` invocations logged, rejection rate 0.5–0.85.
- At least one `REJECT_ENFORCE` outcome whose analyzer actually gets built. Until this happens once, the V4 escape hatch is unproven.
- At least one MERGE outcome. If everything is CREATE, stage 5 search is not working.

---

## Phase 4 — Hooks, subagent, drift

**Objective.** Continuous enforcement and detection.

**Files to create**

```
.claude/settings.json               from 13-hooks-and-agents.md
.claude/hooks/deny-generated.sh
.claude/hooks/deny-decision-edit.sh
.claude/hooks/validate-one.sh
.claude/hooks/validate-session-docs.sh
.claude/hooks/doc-brief.sh
.claude/hooks/track-touched.sh
.claude/agents/doc-reviewer.md
.claude/commands/doc-review.md
scripts/docs/drift.py
scripts/docs/supersede.py
scripts/docs/source_of_truth.py
```

**Build order.** Deny hooks first — they are pure guardrails and cannot loop. Then `validate-one` (non-blocking). Then `drift.py` and `doc-brief`. Then the `doc-reviewer` subagent. **The blocking `Stop` hook last**, and only after the validator has been stable for a week.

**Loop-safety verification** — do this deliberately, not by hoping:

1. Create a document with a deliberate ERROR.
2. Confirm the `Stop` hook blocks and Claude fixes it.
3. Create one with an *unfixable* error (a `verified_by` pointing at a test that cannot exist).
4. Confirm the attempt counter reaches 3 and the hook escalates to a `systemMessage` instead of looping.

Step 4 is the one that matters. Skip it and you will discover the loop during a demo.

**Human decisions required**

- Whether the blocking `Stop` hook is wanted at all. It is optional; the CI gate is the real guarantee. Teams that find it intrusive should drop it and keep `validate-one`.

**Acceptance**

- Agent cannot write to `docs/generated/**` or modify an existing Decision.
- Agent *can* create a new Decision.
- Loop guard verified per step 4 above.
- `doc-reviewer` rejects at least one document during the first week. A reviewer that only accepts is not working.

---

## Phase 5 — Governance

**Objective.** Make degradation visible.

**Files to create**

```
scripts/docs/audit.py
scripts/docs/migrate.py
.claude/commands/doc-audit.md
.claude/commands/doc-migrate.md
.gitlab-ci.yml                      scheduled weekly job → issue
```

**Human decisions required**

- Thresholds for M1–M7. Start with the values in [17-quality-governance.md](17-quality-governance.md) and adjust after a quarter of real data.
- Who owns the weekly issue. An unowned metrics issue is not read.
- Calendar the quarterly calibration ritual. **If it is not in a calendar, it will not happen**, and it is the only part of this framework that decides where the thresholds sit.

**Acceptance**

- `/doc-audit` produces a report ending in exactly one recommended action.
- The weekly CI job updates a single long-lived issue rather than opening new ones.
- One migration has been authored and applied end to end — even a trivial one — proving the mechanism works before you need it under pressure.

---

## File manifest

Everything the framework requires, in one place.

| Path | Phase | Author |
|---|---|---|
| `docs/index.md`, `docs/log.md` | 1 | generated / human |
| `docs/**/index.md` | 1 | generated + manual block |
| `.docmeta/profile.yaml` | 1 | **human only** |
| `.docmeta/templates/*.md` (7) | 1 | human |
| `.docmeta/exemplars.yaml` | 2 | **human only** |
| `.docmeta/baseline.json` | 2 | generated |
| `.docmeta/migrations/0001-adopt-ckf.md` | 2 | human |
| `.docmeta/rejections.jsonl` | 3 | machine, append-only |
| `scripts/docs/validate.py` | 1 | — |
| `scripts/docs/genindex.py` | 1 | — |
| `scripts/docs/drift.py` | 4 | — |
| `scripts/docs/supersede.py` | 4 | — |
| `scripts/docs/source_of_truth.py` | 4 | — |
| `scripts/docs/audit.py` | 5 | — |
| `scripts/docs/migrate.py` | 5 | — |
| `.claude/commands/doc.md` | 3 | — |
| `.claude/commands/doc-review.md` | 4 | — |
| `.claude/commands/{doc-audit,doc-migrate}.md` | 5 | — |
| `.claude/agents/doc-reviewer.md` | 4 | — |
| `.claude/hooks/*.sh` (6) | 4 | — |
| `.claude/settings.json` | 4 | — |
| `.claude/rules → ../docs/rules` | 2 | symlink |
| `CLAUDE.md` documentation block | 3 | human |
| CI jobs | 1, 5 | — |

---

## Giving this to Claude Code

Copy this proposal directory into the repository, then:

> Implement Phase 1 of `documentation-framework-proposal/19-implementation-plan.md`.
> The authoritative specifications are `06-okf-profile.md` for the field
> catalogue and `profile.yaml` contents, `07-document-templates.md` for the
> templates, and `14-validation.md` for the validator rule catalogue.
> Build validator rules in the leverage order given in Phase 1, not numeric
> order. Stop after the acceptance criteria are met and show me the results
> of the profile-driven test — change a `required_fields` entry and
> demonstrate the validator's output changes with no code change.

Then Phase 2, and so on. **One phase per session.** Each phase has acceptance criteria that are checkable before the next begins, and running two phases in one context loses the checkpoint that keeps the implementation honest.
