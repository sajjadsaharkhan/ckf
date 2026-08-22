---
migration: "0001"
title: Adopt CKF against the existing corpus
profile_from: "0.0.0"
profile_to: "1.0.0"
created: {{INSTALL_DATE}}
status: in-progress
---

## Rationale

This is the largest migration this project will run, and the only one where the
corpus predates the standard.

Fixing every violation before turning the gate on is the approach that never
finishes, because the corpus keeps growing while you work. So the gate goes on
now, and a baseline grandfathers what already exists: new and edited documents
meet the full standard, untouched ones are suppressed.

## Profile change

```diff
+ .docmeta/profile.yaml   (new — profile_version 1.0.0)
```

## Selector

Every violation reported by `python scripts/docs/validate.py --all` at the
moment the baseline was captured.

The set is COMPUTED, not discovered. That is the property the whole evolution
mechanism rests on, and this migration is the first test of it.

## Transform

**Class: MANUAL.**

Migrating an existing document is a judgment call per document, and the honest
default is to be aggressive about deletion: a document that fails the Value Gate
today will not improve by being migrated. Run each existing document through the
gate before deciding.

For each pre-existing document, decide one of:

- **keep** — it passes the gate. Add frontmatter, place it in the right category,
  match the type's required headings.
- **rewrite** — the knowledge is worth keeping but the document is not. Extract
  the claim, run `/doc` on it, discard the original.
- **delete** — it fails the gate. Most restatements of code, most "architecture
  overview" documents, and every hand-maintained reference belong here.
- **generate** — it is a reference that should be derived from source. Write the
  generator and delete the hand-maintained copy.

## Verification

`python scripts/docs/validate.py --all --severity error` reports zero
violations without a baseline, and `python scripts/docs/audit.py` reports M7
(baseline size) at zero.

## Exempt

<!-- One bullet per document deliberately deferred, each with a REASON and an
     OWNER. An exemption without both is not a deferral — it is a fork of the
     standard, which is the outcome this mechanism exists to prevent.

     This migration is complete only when this list is empty. -->

- (none yet — populate from the Phase 0 inventory)
