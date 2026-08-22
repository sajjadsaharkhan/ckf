# The profile

`.docmeta/profile.yaml` is the keystone. Every validator rule, hook, command, and
report reads its parameters from it, and nothing is hard-coded.

**It is human-owned.** A `PreToolUse` hook denies agent writes to it, and that is
load-bearing: an agent that can edit the profile can lower any standard it finds
inconvenient, and it will, because that is a locally optimal way to make a
failing check pass.

---

## Top-level keys

| Key | Purpose |
|---|---|
| `profile_version` | semantic version of *this project's* standard |
| `okf_version` | the OKF specification version the bundle conforms to |
| `bundle_root` | directory holding the bundle, relative to the repository root |
| `project` | the only project-specific block — see below |
| `okf_fields` | fields defined by OKF |
| `extensions` | project extensions, each with a stated `reason` |
| `field_order` | canonical frontmatter order, enforced as INFO and auto-fixable |
| `tags` | the closed tag vocabulary, by facet |
| `relationships` | typed edge semantics |
| `type_defaults` | defaults merged under every type |
| `types` | the type registry — the bulk of the file |
| `generated` | the exhaustive list of derived artefacts |
| `generated_document` | the provenance contract generated files are held to |
| `write_protected_globs` | paths an agent may not write |
| `thresholds` | every tunable number |
| `severity_overrides` | downgrade a rule for this project |
| `disabled_rules` | switch a rule off entirely |
| `ignore` | bundle paths the validator skips |

---

## `project` — the only project-specific block

```yaml
project:
  name: "Payments"
  language: "csharp"
  source_dirs: [src]
  test_dirs: [tests]
  enforcement_mechanisms:
    - Roslyn analyzer
    - EditorConfig severity rule
    - NetArchTest architecture test
    - EF Core convention
  description: "The curated knowledge base for Payments."
```

`enforcement_mechanisms` is the one worth care. Gate V4 asks "could this be
enforced mechanically?", and the answer is useless in the abstract. Naming what
this repository actually has is what turns a rejection into an actionable
destination: not "write an analyzer" but "an EditorConfig severity rule".

---

## `types` — one entry per document type

Every key is optional except `dir`. Anything absent falls back to
`type_defaults`.

### Identity and placement

| Key | Meaning |
|---|---|
| `enabled` | set `false` to remove a type entirely — a library has no runbooks |
| `dir` | directory under the bundle root; `"."` for the root |
| `nested` | permit subdirectories, as a Domain type needs for its contexts |
| `singleton` | at most one document of this type |
| `immutable_body` | the body may never change; supersession is the only path |
| `mutable_fields` | frontmatter fields a machine writer may change on an immutable document |
| `auto_load` | this type is loaded into agent context |
| `orphan_exempt` | reached by glob or search rather than by links, so V108 skips it |
| `merge_exempt` | deliberate micro-documents, so V204/V205 skip it |
| `is_glossary` | drives the generated glossary, terminology checks, and vocabulary drift |

### Content contract

| Key | Meaning |
|---|---|
| `required_fields` | enforced by V011 |
| `forbidden_fields` | not permitted on this type; enforced by V012 |
| `required_headings` | the `##` heading set and order; enforced by V300 |
| `allow_extra_headings` | whether headings beyond the required set are permitted |
| `length` | `{min, max}` band — a *smell*, never the granularity decision |
| `length_counts` | `body` (default) or `file` |
| `max_claims` + `claim_source` | the claim ceiling and where to count it |
| `decay_days` | age at which the document is presumed stale; `null` never decays |
| `exemplar` | a concept path, or `reference:<name>` for a shipped exemplar |
| `checks` | the declarative check vocabulary — see below |

---

## `checks` — the declarative vocabulary

This is what makes CKF a framework rather than one project's convention. Each
entry is an instance of a generic check kind implemented once in
`ckf/rules/structure.py`.

Every entry accepts an optional `fix:` string that replaces the default guidance,
and most accept `severity:`.

| Kind | Shape | Enforces |
|---|---|---|
| `required_headings` | `[str]` | heading set and order |
| `heading_level` | `{max_h1, allow_h1}` | body headings are `##` |
| `min_subsections` | `[{heading, level, min}]` | enumerated sub-items exist |
| `require_fence` | `[{heading?, min, languages?}]` | code or command blocks |
| `require_mermaid` | `{heading?, min}` | a diagram |
| `require_table_rows` | `[{heading, min}]` | a table has data |
| `require_ordered_list` | `[{heading, min}]` | numbered steps |
| `nonempty_sections` | `[str]` | the value-carrying section is written |
| `require_modal_verbs` | `[{heading, verbs}]` | every item instructs |
| `forbid_patterns` | `[{pattern, message, fix, severity}]` | content that belongs elsewhere |
| `require_patterns` | `[{pattern, heading?, min, message, fix}]` | content that must be present |
| `max_prose_lines_outside` | `[{heading, max}]` | rationale has not crept in |
| `sections` | `[{heading, item_kind, item_level, min_items, id_pattern, require_path_reference, reference_label}]` | ids and verifying tests |
| `filename_pattern` | regex | filename convention |
| `id_pattern` | regex | id convention |
| `id_matches_filename` | `{filename_group, id_group}` | id and filename agree |
| `forbid_identifier_title` | `true` | the title is not a code identifier |
| `forbid_generated_restatement` | `[{pattern, message, fix}]` | no copied schema or endpoint list |

Content checks read the document **without code fences and without HTML
comments**: a word inside a code sample or an explanatory comment is not the
document making a claim.

### Worked example

```yaml
  Domain:
    dir: "domain"
    nested: true
    required_fields: [id, status, authored_by, tags, timestamp, code]
    required_headings: ["Purpose", "Model", "Lifecycle", "Invariants"]
    length: {min: 60, max: 250}
    decay_days: 365
    exemplar: "domain/credit/org-credit-account"
    checks:
      id_pattern: '^DOM-[a-z0-9-]+$'
      sections:
        - heading: "Invariants"
          item_kind: subsection      # subsection | bullet
          item_level: 3
          min_items: 1
          id_pattern: '^(INV-[A-Z0-9]+-\d{2})\b'
          require_path_reference: true
          reference_label: verified_by
          reference_fix: >-
            Name the test that asserts this invariant. If it genuinely cannot
            be tested, say so in the body and explain why — an unenforced
            invariant is a wish.
```

---

## Adding a type

1. Add an entry under `types` with a `dir`, `required_headings`, a `length` band,
   and its `checks`.
2. Add a routing question to the `ckf` skill and the `/doc` command that
   **cannot be true at the same time as any earlier question**. If routing can
   reach two types, it is not deterministic, and you have reintroduced the
   judgment call the framework exists to remove.
3. Write a template in `.docmeta/templates/`.
4. Write a **real document** and make it the exemplar. A type whose exemplar is
   aspirational will never be written well.
5. Bump `profile_version` (minor) and ship a migration.

Before adding one, check the three properties a type set must have: routing
terminates; each type has a distinct mutability *and* audience; each type has a
natural update trigger. A type with no natural trigger will rot, and no
governance process saves it.

---

## Changing the profile safely

| Bump | Meaning | Migration |
|---|---|---|
| **patch** 1.0.0 → 1.0.1 | wording, a new tag *value*, threshold tuning | no |
| **minor** 1.0.0 → 1.1.0 | new optional field, new type, relaxed constraint | yes, auto-applicable |
| **major** 1.0.0 → 2.0.0 | new required field, renamed field, removed type, tightened constraint | yes, may need manual work |

The affected set is **computed**, never discovered:

```bash
python scripts/docs/migrate.py --migration 0003 --dry-run
```

Four rules that are not negotiable:

- **Never change a rule without a migration.** A silently tightened profile fails
  on documents nobody was told about, and the team's response is to weaken the
  rule again.
- **Never let a migration's `Exempt` list become permanent.** An exemption
  without a reason and an owner is a fork of the standard.
- **Never migrate more than one thing at a time.** A migration that changes three
  fields cannot be partially rolled back and its diff is unreviewable.
- **Never lower a standard to clear a backlog.** Either the rule is wrong —
  remove it deliberately, with a rationale — or the corpus needs work.

Rename a field in **two phases**: add the new one as optional and mark the old
`deprecated: true`, then make the new one required once the migration reports
zero remaining. A single-phase rename breaks every document at once, including on
branches in flight.

Changing `bundle_root` or a type's `dir` is the most expensive category, because
paths are OKF concept ids and every inbound link and typed relationship breaks.
Use `migrate.py --rewrite-links`. **The cheapest path convention is the one you
never change.**

---

## Thresholds

| Key | Default | Meaning |
|---|---|---|
| `stale_warn_days` | 90 | code newer than the document by this much → drift D3 |
| `duplicate_similarity_warn` | 0.82 | description similarity that suggests a merge |
| `similarity_backend` | `lexical` | `lexical` or `embedding` |
| `median_min_documents` | 5 | below this, fall back to the profile band |
| `median_band_low` / `_high` | 0.5 / 2.0 | the category-median band |
| `section_overlap_min` | 0.15 | vocabulary overlap floor for V207 |
| `min_rejection_rate` | 0.50 | below this the admission gate is leaking |
| `max_rejection_rate` | 0.85 | above this with low volume, nobody is asking |
| `max_fragmentation_ratio` | 1.0 | CREATE:MERGE ceiling |
| `max_routing_override_rate` | 0.20 | `--as=` usage ceiling |
| `max_enforcement_debt` | 5 | named-but-unbuilt analyzers |
| `max_stale_share` | 0.15 | share of active documents past decay |
| `max_draft_days` | 14 | a draft older than this is flagged |
| `target_degree_min` / `_max` | 2 / 4 | healthy mean typed-edge degree |
| `audit_window` | 30 | admissions considered by the health metrics |
| `vocabulary_drift_ratio` | 1.5 | synonym-to-canonical ratio that trips D9 |

---

## Local adjustments

```yaml
severity_overrides:
  V108: info        # orphan detection is noisy on a young corpus

disabled_rules:
  - V207
```

Both are reported by `audit.py` at every audit, and you are asked whether each is
still wanted. Quietly relaxing a threshold to make CI green is how a standard
dies invisibly — the point of putting the override here is that it is countable.
