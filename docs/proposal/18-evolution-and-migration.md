# 18 — Evolution and Migration

## The problem

Frameworks change. A new required field is introduced, a path convention shifts, a relationship is renamed, a type is deprecated, OKF publishes v0.2. In an ungoverned corpus, each change produces a permanent stratum: documents written under the old rules, documents under the new, and no reliable way to tell which is which. After three changes the standard exists only in the most recent documents, and "consistent with the corpus" becomes meaningless.

The requirement is explicit: **determining which documents became non-compliant must not depend on a human discovering them.**

---

## The mechanism: computed, not discovered

The answer is a single architectural property.

> **The validator hard-codes nothing. Every rule reads its parameters from `profile.yaml`.**

Therefore:

```
affected set  =  validate(corpus, new_profile)  −  validate(corpus, old_profile)
```

Change the profile, run the validator twice, diff the violation sets. The affected documents are **computed**. No audit, no memory, no grep. This is the entire justification for the data-driven validator design in [14-validation.md](14-validation.md), and it is the reason `profile.yaml` is described as the keystone.

Everything below is procedure around that one property.

---

## Profile versioning

`profile_version` in `.docmeta/profile.yaml` and mirrored in `docs/index.md`. Semantic:

| Bump | Meaning | Migration required |
|---|---|---|
| **Patch** (1.0.0 → 1.0.1) | Wording, a new tag *value*, threshold tuning | No |
| **Minor** (1.0.0 → 1.1.0) | New optional field, new type, relaxed constraint | Yes, but auto-applicable |
| **Major** (1.0.0 → 2.0.0) | New required field, renamed field, removed type, tightened constraint | Yes, may need manual work |

Minor and major bumps **must** ship with a migration file. `validate.py` errors if `profile_version` moved without a corresponding `.docmeta/migrations/` entry — the framework validating its own change process.

---

## Migration files

`.docmeta/migrations/NNNN-<slug>.md`. Numbered, ordered, never deleted.

````markdown
---
migration: "0003"
title: Require `owner` on Interface and Runbook documents
profile_from: "1.1.0"
profile_to: "2.0.0"
created: 2026-09-01
status: complete          # pending | in-progress | complete
---

## Rationale

Interface and Runbook documents decay silently. When D6/D7 fires there is
nobody to route it to, so the warning is ignored. `owner` gives drift
reports a destination.

## Profile change

```diff
  Interface:
-   required_fields: [id, status, authored_by, tags, timestamp, code]
+   required_fields: [id, status, authored_by, tags, timestamp, code, owner]
  Runbook:
-   required_fields: [id, status, authored_by, tags, timestamp]
+   required_fields: [id, status, authored_by, tags, timestamp, owner]
```

## Selector

Documents where `type ∈ {Interface, Runbook}` and `owner` is unset.

## Transform

**Class: MANUAL.** Ownership cannot be derived. Proposed default is the
last non-trivial committer per `git log`, but a human confirms each —
guessing an owner is worse than none, because a wrong owner means drift
reports are routed into a void that looks like it is being handled.

## Verification

`validate.py --all` reports zero V011 violations for these two types.

## Exempt

(none)
````

Four required sections: **Selector** (how the affected set is identified — always a validator expression, never prose), **Transform** (AUTO or MANUAL, and the operation), **Verification** (the validator command proving completion), **Exempt** (documents deliberately deferred, each with a reason and an owner).

**`Exempt` must be empty for `status: complete`.** A migration with permanent exemptions has forked the standard, which is the outcome the whole mechanism exists to prevent.

---

## AUTO versus MANUAL

The classification is the migration author's most consequential decision.

**AUTO** — the transform is total and information-preserving. Renaming a field. Adding a field whose value is derivable from existing content. Reformatting a timestamp. Rewriting relative links to bundle-relative. These are applied in bulk in one commit.

**MANUAL** — the transform requires information not present in the document. Choosing an owner. Assigning a tag from a new vocabulary. Splitting `related` into two typed relationships. Deciding which of two new types an existing document belongs to.

**When uncertain, classify MANUAL.** An AUTO migration that guesses produces confidently wrong metadata across the whole corpus in one commit, and the wrongness is invisible because everything validates. Fifteen manual decisions are cheap; fifteen wrong ones are not.

`/doc-migrate` refuses to batch MANUAL items — one at a time, with approval each ([12-commands.md](12-commands.md#doc-migrate)).

---

## The five change categories

### New required field

Minor or major depending on derivability. Add to `profile.yaml` `required_fields`; the validator's V011 immediately produces the affected set. AUTO if derivable, MANUAL otherwise.

### Renamed field

Two-phase, and it must be two-phase:

1. Add the new field as optional; mark the old `deprecated: true`. Validator warns on the old name. **Both are accepted.**
2. Once the migration reports zero remaining, make the new field required and remove the old from the field catalogue.

A single-phase rename breaks every document at once, including on branches in flight — the worst possible merge conflict.

### Path convention change

The most expensive category, because **paths are OKF concept IDs**. Moving `docs/language/` to `docs/glossary/` invalidates every inbound prose link and every typed relationship targeting those paths.

Procedure: move files with `git mv` (preserving history), rewrite links via `migrate.py --rewrite-links`, regenerate indexes and the graph, then verify V100 and V107 are clean. AUTO for the mechanics; **the decision to change a path convention should be MANUAL and rare**. The cheapest path convention is the one you never change.

### Type added, renamed, or deprecated

- **Added.** Minor. Requires a new routing question (R-something) that cannot be simultaneously true with any earlier one ([04-document-taxonomy.md](04-document-taxonomy.md#the-type-set-as-a-whole)), a template, and an exemplar — which must be a *real document*, so adding a type means writing one first.
- **Renamed.** Major, two-phase, same as a field rename.
- **Deprecated.** Major. Existing documents of that type get `status: deprecated` and a re-routing plan. Each is re-routed individually — MANUAL, always. This is what happened conceptually when `Invariant Set` was dissolved into `Domain`.

### OKF version bumps

CKF depends on OKF v0.1. The specification versions as `<major>.<minor>`: minor bumps add backward-compatible optional fields and conventional headings; major bumps may rename required fields or change reserved filenames.

**Minor bump.** Review the additions. If any duplicates a CKF extension, migrate onto the standard field and retire ours. The likeliest candidate is typed link attributes — the spec's own design commentary anticipates optional link attributes in a future version, which would let us retire the `derived_from`/`supersedes` extensions in favour of the standard form. That is the desired direction: fewer extensions, more standard.

**Major bump.** Treated as a major profile change. Update `okf_version` in `docs/index.md`, adjust reserved-filename handling, run the migration. The spec requires consumers that do not understand a declared version to attempt best-effort consumption rather than refusing the bundle, so a version mismatch degrades rather than breaks.

---

## `migrate.py`

```
python scripts/docs/migrate.py --migration NNNN [--dry-run | --apply]
                               [--only auto|manual]
                               [--rewrite-links]
                               [--format text|json]
```

```
$ python scripts/docs/migrate.py --migration 0003 --dry-run

Migration 0003 — Require `owner` on Interface and Runbook
profile 1.1.0 → 2.0.0

Affected (computed by validating against the new profile): 7

  MANUAL  docs/interfaces/paypal.md          last committer: sajjad
  MANUAL  docs/interfaces/core-basket.md     last committer: sajjad
  MANUAL  docs/operations/cycle-close-stuck.md   last committer: reza
  ... 4 more

AUTO: 0    MANUAL: 7
Run with --apply --only manual to work through them one at a time.
```

The line that matters is **"computed by validating against the new profile."** Nothing was discovered, remembered, or grepped for.

---

## Migrating during adoption

Adopting CKF against an existing corpus is migration `0001`, and it is the largest one you will run. Use the baseline mechanism rather than trying to fix everything first ([14-validation.md](14-validation.md#grandfathering)):

1. Write `profile.yaml` describing the standard you want.
2. Capture a baseline of every current violation.
3. Turn the gate on. New and edited documents meet the full standard; untouched ones are grandfathered.
4. Track M7 (baseline size) weekly. It must fall.
5. Migration `0001` completes when the baseline reaches zero.

Fixing everything before turning the gate on is the approach that never finishes, because the corpus keeps growing while you work.

---

## What evolution must not do

**Never change a rule without a migration.** A silently tightened profile produces a validator that fails on documents nobody was told about, and the team's response is to weaken the rule again. Every tightening ships with the migration that fixes the existing corpus.

**Never let `Exempt` become permanent.** An exemption is a deferral with an owner and a reason. An exemption without both is a fork.

**Never migrate more than one thing at a time.** A migration that changes three fields cannot be partially rolled back, and its diff is unreviewable. One change, one migration, one number.

**Never lower a standard to clear a backlog.** If a rule is producing too many violations, either the rule is wrong — remove it deliberately, with a migration and a rationale — or the corpus needs work. Quietly relaxing a threshold to make CI green is how the standard dies, and it dies invisibly.
