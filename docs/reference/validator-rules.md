# Validator rule catalogue

`python scripts/docs/validate.py --list-rules` prints this from the running
code. This page adds the reasoning.

```
python scripts/docs/validate.py [--all | --file PATH...]
                                [--severity error|warn|info]
                                [--homogeneity]
                                [--format text|json]
                                [--fix]
                                [--baseline FILE]
                                [--out FILE]
                                [--list-rules]
```

Exit codes: `0` clean at the requested severity · `1` violations found · `2` the
validator itself failed. **CI must distinguish 1 from 2** — a broken validator
that silently passes is worse than no validator.

---

## Severity

| Level | Meaning | Blocks |
|---|---|---|
| **ERROR** | deterministic, mechanically fixable, unambiguous | yes |
| **WARN** | deterministic, but the fix requires judgment | no |
| **INFO** | heuristic; a smell that prompts a human question | no |

The line between ERROR and WARN is **not** severity of consequence. It is whether
a machine can state the fix. "Missing required heading" is an ERROR because the
fix is "add the heading". "Description is 0.85 similar to a sibling" is a WARN
because the fix might be merge, might be rewrite, might be nothing.

Every violation carries a `fix` string. That is not decoration: it is what an
agent acts on, and it is the reason blocking hooks are safe. **A violation whose
fix cannot be stated must not be an ERROR.**

Downgrade any rule for your project with `severity_overrides` in the profile;
disable one with `disabled_rules`. Both are reported by `audit.py`, because a
quiet override is how a standard dies invisibly.

---

## V0xx — OKF conformance

The floor. Failing V001–V005 means the bundle is not valid OKF and third-party
tooling will misread it.

| ID | Check | Sev | Auto-fix |
|---|---|---|---|
| V001 | non-reserved `.md` has parseable YAML frontmatter | ERROR | — |
| V002 | frontmatter declares a non-empty, registered, enabled `type` | ERROR | — |
| V003 | a non-root `index.md` carries no frontmatter | ERROR | yes |
| V004 | the root `index.md` declares `okf_version` and a matching `profile_version` | ERROR | yes |
| V005 | `log.md` headings are ISO dates, newest first | ERROR | yes |
| V006 | the bundle contains no non-markdown files | WARN | — |
| V007 | the file is valid UTF-8 | ERROR | — |
| V008 | external claims are backed by a `# Citations` section | WARN | — |
| V009 | cross-directory prose links use the bundle-relative absolute form | INFO | yes |

**V009 fires only on links that traverse directories.** A sibling link inside one
directory is idiomatic and survives a move of the directory as a whole; warning
about it would train people to ignore the rule.

---

## V01x — Frontmatter shape

Entirely profile-driven: the field catalogue, the per-type requirements, the tag
vocabulary, and the enumerations all come from `profile.yaml`.

| ID | Check | Sev | Auto-fix |
|---|---|---|---|
| V010 | field order matches `field_order` | INFO | yes |
| V011 | every `required_fields` entry for the type is present and non-empty | ERROR | — |
| V012 | no field outside `okf_fields ∪ extensions`; deprecated fields warn | ERROR | — |
| V013 | `timestamp` is ISO 8601 with a timezone | ERROR | yes |
| V014 | `status ∈ {draft, active, deprecated, superseded}` | ERROR | — |
| V015 | `authored_by ∈ {human, agent, generated}` | ERROR | — |
| V016 | `id` matches the type pattern and is unique in the bundle | ERROR | — |
| V017 | `description` is one sentence with no conjunction | WARN | — |
| V018 | every tag is in the closed vocabulary | ERROR | — |
| V019 | exactly one tag from the required facet | ERROR | — |
| V01A | the document sits in the directory its type declares | ERROR | — |
| V01B | a `draft` is younger than `max_draft_days` | WARN | — |

**V017 is a WARN, not an ERROR.** A conjunction is a strong split signal but not
proof — "credit and cycle boundaries" may legitimately be one subject. The fix
needs judgment, so it warns.

Generated documents are held to a **provenance contract** instead of a type
contract: `generated_document.required_fields` in the profile, plus V4xx. Their
correctness is guaranteed by the regeneration diff, not by their headings.

---

## V1xx — Relationships

Semantics come from the `relationships` block, so a project can retire or add an
edge type without touching the code.

| ID | Check | Sev |
|---|---|---|
| V100 | every typed relationship target exists in the bundle | ERROR |
| V101 | the endpoints' types are permitted for that relationship | ERROR |
| V102 | relationships marked `acyclic` form no cycle | ERROR |
| V103 | capped relationships stay within their cap | ERROR |
| V104 | `targets: path` anchors exist | ERROR |
| V105 | `targets: test` files exist and contain the named symbol | ERROR |
| V106 | a derived status field agrees with the lifecycle state | ERROR |
| V107 | prose link targets exist | **WARN** |
| V108 | a non-exempt document has at least one inbound edge | WARN |
| V109 | a document derived from a superseded parent | WARN |

**The asymmetry between V100 and V107 is deliberate.** Prose may reference a
document that does not exist yet — a forward reference is legitimate knowledge
not yet written. The graph may not, because tooling acts on the graph, and a lie
in a machine-readable graph is worse than a missing edge.

**V105 is the strongest edge in the system.** It is the only one that fails on
its own: a renamed test breaks the link, and a failing test says the documented
claim is now false. It is how prose stays honest.

**V108 exempts** any type with `orphan_exempt: true` — rules are reached by glob,
runbooks by symptom search, the charter is the root. An orphaned Domain, Flow, or
Term is a real signal.

---

## V2xx — Granularity

**Every rule here is INFO or WARN by construction.** Granularity never blocks,
because the fix always needs judgment. These rules exist to *trigger a claim
count*, not to make the decision.

| ID | Check | Sev |
|---|---|---|
| V200 | length is within the type's band | INFO |
| V201 | length is within 0.5×–2× the category median | INFO |
| V203 | `description` is a near-duplicate of a sibling's | WARN |
| V204 | the document is under the type minimum | WARN |
| V205 | nothing references it and it points at exactly one sibling | WARN |
| V206 | `code` spans disjoint subtrees | INFO |
| V207 | non-required sections share almost no vocabulary | INFO |

`granularity_exception` in frontmatter downgrades V200 and prints the stated
reason — that is how "one document, one thing you can be wrong about" outranks a
mechanical band.

**V207 ignores required headings.** A type's required sections cover different
*aspects* of one subject by design, so low overlap between them is correct. The
check targets accretion: extra sections that turned out to be a second subject.

**V203** uses a dependency-free TF-IDF cosine by default. Descriptions are one
sentence, which makes a lexical measure unusually reliable — there is little text
to dilute the signal. Set `thresholds.similarity_backend: embedding` to upgrade
it; if the backend is requested but unavailable, the fallback is used and **says
so in the report** rather than silently passing.

---

## V3xx — Structure and homogeneity

This is where CKF differs most from a naive implementation of the proposal.

The proposal specifies per-type rules — V03x Decision, V05x Domain, V06x Flow.
Implementing those literally would hard-code eight type names into the validator
and destroy the property that makes migration a computation. Instead each is an
instance of a generic **check kind** declared under `types.<Type>.checks`.

**Adding a type costs a profile edit. Adding a check kind costs a function.**

| ID | Check kind | Sev | What it enforces |
|---|---|---|---|
| V300 | `required_headings` | ERROR | H1 — heading set and order |
| V301 | `mood` | WARN | H3 — past / imperative / declarative |
| V304 | (terminology) | WARN | H6 — defined terms over synonyms |
| V305 | (exemplar) | WARN | each enabled type has a usable exemplar |
| V310 | `min_subsections` | ERROR | e.g. ≥2 alternatives under a decision |
| V311 | `require_fence` | ERROR | e.g. wrong/right code, exact commands |
| V312 | `require_mermaid` | ERROR | a diagram where a sequence is the point |
| V313 | `require_table_rows` | ERROR | e.g. ≥1 excluded responsibility, ≥1 failure mode |
| V314 | `require_ordered_list` | ERROR | a procedure is numbered |
| V315 | `nonempty_sections` | ERROR | the value-carrying section is not blank |
| V316 | `require_modal_verbs` | ERROR | every rule bullet instructs |
| V317 | `heading_level` | WARN | body headings are `##` |
| V320 | `forbid_patterns` | ERROR | e.g. no instructions in an immutable record |
| V321 | `require_patterns` | ERROR | e.g. a `Wrong:` and a `Right:` label |
| V322 | `max_claims` + `claim_source` | WARN | claim ceiling per type |
| V323 | `max_prose_lines_outside` | ERROR | rationale has not crept into a rule |
| V324 | `sections` → `id_pattern` | ERROR | invariants and criteria have stable ids |
| V325 | `sections` → `require_path_reference` | ERROR | each names a real verifying test |
| V326 | `filename_pattern` | ERROR | filename convention |
| V327 | `id_matches_filename` | ERROR | the id and the filename are the same document |
| V328 | `singleton` | ERROR | at most one document of a singleton type |
| V329 | `immutable_body` | ERROR | an immutable record was not edited |
| V330 | `forbid_identifier_title` | ERROR | a term is not a class name |

V310–V316 together implement H4 (example density): each is the section that
carries its type's actual value. A rule with no examples is ignored, a decision
with no alternatives never tested gate V2, a runbook with no commands is useless
at 3am.

**V329** compares the body hash against `HEAD`, permits the frontmatter fields
named in `mutable_fields`, and allows the edit when a superseding document is new
in the working tree. Without git it is skipped rather than guessed at.

H5 (abstraction altitude) and H7 (reasoning quality) are absent here on purpose.
They cannot be scripted, so they belong to the reviewer subagent and never block.

---

## V4xx — Generated artefacts

| ID | Check | Sev |
|---|---|---|
| V400 | a write-protected file declares `authored_by: generated` | ERROR |
| V401 | a generated document names its `source_of_truth` | ERROR |
| V402 | regenerating produces no diff (via `genindex.py --check`) | ERROR |
| V403 | `authored_by: generated` outside a protected path | ERROR |
| V404 | every declared generated artefact exists | ERROR |
| V405 | an authored document does not restate generated content | WARN |

**V403 catches the inverse mistake** — marking a hand-written file as generated
to dodge review. That is the more damaging direction.

Three layers defend generated files: a `PreToolUse` deny at runtime, V400–V405 at
commit time, and the regeneration diff in CI. Layers one and two are convenience
and fast feedback. **Layer three is the guarantee**, because it catches edits made
outside the agent entirely — a person with an editor, a bad merge, a script.

---

## Auto-fix

`--fix` applies only transformations that are **provably intent-preserving**:
field reordering, timestamp normalisation to UTC, stripping frontmatter from a
non-root index, reordering log headings, and absolutising cross-directory links.

Fixes rewrite raw frontmatter *lines* rather than parsing and re-serialising, so
comments, quoting style, and list formatting survive untouched.

**Nothing else is auto-fixable, ever.** Adding a missing heading means inventing
content; adding a missing `verified_by` means guessing a test. Both produce the
plausible-but-wrong output that erodes trust in the whole system.

---

## Performance

A corpus of 45–140 documents.

| Mode | Budget | Used by |
|---|---|---|
| `--file` single | < 300ms | the `PostToolUse` hook |
| `--file` session set | < 2s | the `Stop` hook |
| `--all` | < 15s | CI blocking job |
| `--all --homogeneity` | < 30s | CI advisory job |

Single-file mode loads the whole bundle for cross-document context but reports
**only** on the requested files. A hook that validates one file and prints
findings for four others trains people to ignore it.
