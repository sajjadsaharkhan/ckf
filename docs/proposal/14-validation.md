# 14 — Validation

## The validator is data-driven

`scripts/docs/validate.py` hard-codes **no** type names, field names, heading sets, or length bands. Every parameter comes from `.docmeta/profile.yaml`.

This is the design decision that makes framework evolution tractable ([18-evolution-and-migration.md](18-evolution-and-migration.md)). When a new required field appears, you change the profile and run the validator; the non-compliant set is *computed*. Nobody has to discover it. A validator with hard-coded rules would require a code change and a manual audit for every framework change, and the manual audit is the step that never happens.

```
python scripts/docs/validate.py [--all | --file PATH...]
                                [--severity error|warn|info]
                                [--homogeneity]
                                [--format text|json]
                                [--profile .docmeta/profile.yaml]
                                [--fix]                 # safe fixes only
                                [--baseline FILE]       # grandfathering
```

Exit codes: `0` clean at the requested severity · `1` violations found · `2` the validator itself failed (unparseable profile, missing dependency). CI must distinguish 1 from 2 — a broken validator that silently passes is worse than no validator.

---

## Severity

| Level | Meaning | Blocks commit | Blocks CI |
|---|---|---|---|
| **ERROR** | Deterministic, mechanically fixable, unambiguous | Yes | Yes |
| **WARN** | Deterministic but the fix requires judgment | No | No (advisory job) |
| **INFO** | Heuristic; a smell that triggers a human question | No | No |

The dividing line between ERROR and WARN is **not** severity of consequence. It is whether a machine can state the fix. "Missing required heading" is ERROR because the fix is "add the heading." "Description is 0.85 similar to a sibling" is WARN because the fix might be merge, might be rewrite, might be nothing.

---

## Rule catalogue

### V0xx — OKF conformance (the floor)

| ID | Check | Sev | Fix |
|---|---|---|---|
| V001 | Non-reserved `.md` has parseable YAML frontmatter | ERROR | — |
| V002 | Frontmatter has non-empty `type` | ERROR | — |
| V003 | `index.md` has no frontmatter, except bundle root | ERROR | auto |
| V004 | Root `index.md` declares `okf_version` | ERROR | auto |
| V005 | `log.md` date headings are ISO `YYYY-MM-DD`, newest first | ERROR | auto |
| V006 | Bundle contains no non-`.md` files | WARN | — |
| V007 | File is UTF-8 | ERROR | — |
| V008 | External claims present ⇒ `# Citations` section exists | WARN | — |

Failing V001–V005 means the bundle is not valid OKF, and third-party tooling will misread it. These are non-negotiable.

### V01x — Frontmatter shape

| ID | Check | Sev | Fix |
|---|---|---|---|
| V010 | Field order matches the canonical order | INFO | **auto** |
| V011 | All `required_fields` for the type present | ERROR | — |
| V012 | No field outside `okf_fields` ∪ `extensions` | ERROR | — |
| V013 | `timestamp` is ISO 8601 with a timezone | ERROR | auto |
| V014 | `status` ∈ {draft, active, deprecated, superseded} | ERROR | — |
| V015 | `authored_by` ∈ {human, agent, generated} | ERROR | — |
| V016 | `id` matches the type's pattern and is unique in the bundle | ERROR | — |
| V017 | `description` is one sentence, no `and`/`plus`/`;` | WARN | — |
| V018 | `tags` all in the closed vocabulary | ERROR | — |
| V019 | Exactly one `context` tag | ERROR | — |

**V017 is WARN, not ERROR.** A conjunction is a strong SPLIT signal ([09-granularity.md](09-granularity.md#split-triggers)) but not proof — "credit and cycle boundaries" may legitimately be one subject. The fix requires judgment, so it warns.

### V02x–V09x — Per-type structure

Specified per type in [07-document-templates.md](07-document-templates.md). Summary:

| Range | Type | Key checks |
|---|---|---|
| V02x | Charter | singleton; four headings; exclusions non-empty; no roadmap language |
| V03x | Decision | five headings; ≥2 alternatives; no MUST; filename/id agreement; **body immutability** |
| V04x | Rule | modal verb per bullet; ≤3 rationale lines; ≥1 example pair; `paths` glob matches ≥1 file; ≤7 bullets |
| V05x | Domain | four headings; invariant ID pattern; every invariant has `verified_by`; no schema dumps |
| V06x | Flow | five headings; ≥1 mermaid; ≥2 participants; `verified_by` non-empty; AC IDs name tests |
| V07x | Term | two headings; ≤30 lines; title not a code identifier |
| V08x | Interface | four headings; no schema blocks; `owner` set; decay |
| V09x | Runbook | five headings; ≥1 command block; ordered procedure; `owner` set; decay |

**V035 — Decision immutability**, the most consequential rule:

```python
def v035_decision_immutable(doc, git):
    if doc.type != "Decision" or not git.exists_at_head(doc.path):
        return None
    head_body = body_of(git.show_at_head(doc.path))
    if sha256(head_body) == sha256(doc.body):
        return None
    # The only legal body change: a Decision superseding this one is
    # created in the same commit (typo corrections go through a human).
    if git.staged_creates_superseding_decision(doc.id):
        return None
    return Violation("V035", ERROR,
        f"{doc.path} body modified. Decisions are immutable. "
        f"Create a superseding Decision instead.")
```

Deterministic, and resolvable in one action, so it may block.

### V1xx — Relationships

Specified in [08-relationships.md](08-relationships.md#validation). V100–V109.

### V2xx — Granularity

| ID | Check | Sev |
|---|---|---|
| V200 | Length within the type band | INFO |
| V201 | Length within 0.5×–2.0× the category median (≥5 docs) | INFO |
| V202 | Claim count ≤ the type maximum | WARN |
| V203 | `description` cosine similarity ≥ 0.82 with a sibling | WARN |
| V204 | Below the type minimum and not a Term | WARN |
| V205 | Zero inbound edges, one outbound, not exempt | WARN |
| V206 | `code` lists ≥2 disjoint subtrees | INFO |

All INFO or WARN by construction — granularity never blocks, because the fix always needs judgment. `granularity_exception` downgrades V200/V201 to INFO with the reason printed.

### V3xx — Homogeneity

| ID | Check | Sev |
|---|---|---|
| V300 | H1 heading set and order match `required_headings` | ERROR |
| V301 | H3 verb mood per the type's rule | ERROR |
| V302 | H4 example density per the type's rule | ERROR |
| V303 | H2 length band | INFO |
| V304 | H6 uses a known synonym where a Term exists | WARN |

H5 and H7 are absent — they are subagent territory ([10-homogeneity.md](10-homogeneity.md)).

### V4xx — Generated artefacts

| ID | Check | Sev |
|---|---|---|
| V400 | File under a `write_protected_glob` has `authored_by: generated` | ERROR |
| V401 | Generated file has `source_of_truth` | ERROR |
| V402 | Regenerating produces no diff | ERROR |
| V403 | A file with `authored_by: generated` sits outside a protected glob | ERROR |

V402 runs only in CI (`genindex.py --check`), since regeneration is too slow for a hook.

### V5xx — Drift

Implemented in `drift.py`, reported through the same channel. See [15-drift-detection.md](15-drift-detection.md).

---

## Auto-fix

`--fix` applies only transformations that are **provably intent-preserving**:

| Rule | Fix |
|---|---|
| V010 | Reorder frontmatter fields |
| V013 | Normalise timestamp format (never the value) |
| V003 | Strip frontmatter from a non-root `index.md` |
| V005 | Reorder `log.md` date headings |
| V107 | Rewrite a relative prose link to bundle-relative absolute |

**Nothing else is auto-fixable, ever.** Adding a missing heading means inventing content. Adding a missing `verified_by` means guessing a test. Both are the sort of plausible-but-wrong output that erodes trust in the whole system. `--fix` is run by CI on formatting only, never by a command ([12-commands.md](12-commands.md#commands-considered-and-rejected)).

---

## Output

```json
{
  "profile_version": "1.0.0",
  "okf_version": "0.1",
  "documents": 63,
  "violations": [
    {
      "rule": "V052",
      "severity": "error",
      "path": "docs/domain/credit/credit-ledger.md",
      "line": 47,
      "message": "INV-CREDIT-03 has no verified_by",
      "fix": "Add `verified_by:` naming the test that asserts this invariant, or explain in the body why it cannot be tested.",
      "auto_fixable": false
    }
  ],
  "summary": {"error": 1, "warn": 4, "info": 9}
}
```

Every violation carries a `fix` string. This is not decoration: it is what a coding agent acts on, and it is the reason blocking hooks are safe. A violation without a stated fix must not be an ERROR.

---

## Grandfathering

Adopting CKF against an existing corpus produces hundreds of violations at once. Fixing them all before the gate turns on never happens; leaving the gate off means it never turns on.

```bash
python scripts/docs/validate.py --all --format json > .docmeta/baseline.json
```

`--baseline` suppresses violations present in the baseline for documents unchanged since it was taken. New and edited documents are held to the full standard. The baseline shrinks as documents are touched, and `/doc-audit` reports its size.

**A baseline that is not shrinking is a warning sign**, and it is reported as one. Grandfathering that becomes permanent is just a disabled gate with extra steps.

---

## Performance

The corpus is 45–140 documents. A full run parses every file, computes description embeddings for V203, and shells out to git for V035.

| Mode | Budget | Used by |
|---|---|---|
| `--file` single | < 300ms | `PostToolUse` hook |
| `--file` session set | < 2s | `Stop` hook |
| `--all` | < 15s | CI |
| `--all --homogeneity` | < 30s | CI advisory |

Embeddings for V203 are cached in `.docmeta/reports/embeddings.json`, keyed by a hash of each `description`, so only changed descriptions are recomputed. If a local embedding model is unavailable, V203 degrades to a token-overlap heuristic and says so in its output rather than silently passing.
