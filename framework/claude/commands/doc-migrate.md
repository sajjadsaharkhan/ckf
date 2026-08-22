---
description: Apply a documentation framework migration to the corpus
argument-hint: <migration number, e.g. 0003>
allowed-tools: Read, Grep, Glob, Bash, Edit
---

Apply migration `$ARGUMENTS`.

Read `.docmeta/migrations/$ARGUMENTS-*.md` first. It declares four things: the
profile change, a **Selector** identifying the affected documents, a
**Transform**, and **Verification**.

---

## 1. Compute the affected set

```bash
python scripts/docs/migrate.py --migration $ARGUMENTS --dry-run
```

Report the count and the list.

**Do not discover affected documents by reading files.** The validator computes
the set by running against the new profile and diffing against the old one:

```
affected = validate(corpus, new_profile) − validate(corpus, old_profile)
```

If the count looks wrong, the SELECTOR is wrong. Fix the migration, not the
documents.

## 2. Partition

- **AUTO** — the transform is total and information-preserving: renaming a
  field, adding a field whose value is derivable from existing content,
  reformatting a timestamp, rewriting relative links.
- **MANUAL** — the transform needs information that is not in the document:
  choosing an owner, assigning a tag from a new vocabulary, splitting one field
  into two typed ones, deciding which of two new types a document belongs to.

**When uncertain, classify MANUAL.** An AUTO migration that guesses produces
confidently wrong metadata across the whole corpus in a single commit, and the
wrongness is invisible because everything validates. Fifteen manual decisions
are cheap; fifteen wrong ones are not.

## 3. Apply the AUTO set

```bash
python scripts/docs/migrate.py --migration $ARGUMENTS --apply --only auto
python scripts/docs/validate.py --all
```

Show me the diff. One commit for the whole AUTO set, message referencing the
migration number.

## 4. Handle the MANUAL set

Work through them **one at a time** with me. Propose, wait for approval, apply.
Never batch these — a batched manual migration cannot be partially rolled back
and its diff is unreviewable.

## 5. Verify

Run the migration's stated verification command over the whole bundle. Report
what remains non-compliant.

Then update the migration file's `## Exempt` section to reflect what is
genuinely deferred, **with a reason and an owner for each entry**.

The migration is complete only when `Exempt` is empty, or when every entry has
both a written reason and a named owner. An exemption without both is not a
deferral — it is a fork of the standard, which is the exact outcome this
mechanism exists to prevent.

---

**If the profile version moved without a migration file**, stop and say so.
`validate.py` treats that as an error on purpose: it is the framework validating
its own change process.
