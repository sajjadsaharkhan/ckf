# 06 — OKF Conformance and the Project Profile

## Two layers, kept separate

**Layer 1 — OKF conformance (the floor).** Defined by the Open Knowledge Format v0.1 specification. Deliberately minimal: a bundle is conformant if every non-reserved `.md` file has parseable YAML frontmatter, that frontmatter has a non-empty `type`, and reserved filenames follow their conventions. The spec is explicit that consumers must *not* reject a bundle for missing optional fields, unknown types, unknown keys, broken cross-links, or missing indexes.

**Layer 2 — the CKF profile (our ceiling).** A strictly narrower set of requirements, declared in `.docmeta/profile.yaml` and enforced by our validator in CI.

Keeping these separate matters. Any third-party OKF tool — validator, visualiser, search index — works against `docs/` because we never violate layer 1. Our stricter rules are ours, versioned separately, and a document rejected by our validator is still a valid OKF concept. We never make our extensions look like the standard.

The proposal declares `okf_version: "0.1"` in `docs/index.md`. If OKF publishes a later version, bumping it is a framework migration ([18-evolution-and-migration.md](18-evolution-and-migration.md#okf-version-bumps)).

---

## OKF-defined fields — how we use them

| Field | OKF status | CKF status | Semantics as we apply them |
|---|---|---|---|
| `type` | **required** | required, from a closed registry | One of the eight types. OKF leaves values to the producer and warns that ungoverned type values drift between teams; the registry in `profile.yaml` is our governance answer. |
| `title` | recommended | required | Human-readable name. Rendered into index files. |
| `description` | recommended | required | **One sentence, no conjunctions.** Load-bearing: it is what index generation renders, what routing searches, and what the granularity check reads. A `description` needing "and" is a SPLIT signal ([09-granularity.md](09-granularity.md)). |
| `resource` | recommended | optional, Interface and generated only | A URI for the underlying asset. The spec notes this field is underspecified; we constrain it to `https://` URLs or `file://` repo-relative paths, and only where a real external asset exists. Absent for abstract concepts — which is most of our corpus. |
| `tags` | recommended | required, from a closed vocabulary | See [tag vocabulary](#tag-vocabulary). |
| `timestamp` | recommended | required, ISO 8601 UTC | Last *significant* change. Not touched by typo fixes. The basis of every staleness check. |

**Reserved filenames.** `index.md` and `log.md`, per spec. Index files carry no frontmatter — with the single exception the spec permits, the bundle root's `index.md`, where `okf_version` may be declared. We add `profile_version` there too, and nowhere else.

**Links.** Bundle-relative absolute form, `/decisions/0007-lazy-expiry.md`, per the spec's recommendation that this form stays stable when documents move within a subdirectory. Relative links are permitted but discouraged; the validator warns.

**Citations.** OKF requires external claims to be listed under a `# Citations` heading, numbered. We apply this to Interface documents citing partner documentation and to Decisions citing benchmarks or incident reports. The spec calls citations the most underrated part of the format for exactly the reason that matters here: an agent asserting "PayPal's timeout is 8s" should be traceable to a source rather than to a hallucination.

**Broken links.** OKF says consumers must tolerate them — a link to a document not yet written is a legitimate forward reference. We split the difference: broken links are WARN, not ERROR, *except* in typed relationship fields, which are ERROR ([08-relationships.md](08-relationships.md)). Prose may reference the future; the graph may not.

---

## Project extensions

Every field below is **not** part of OKF. Each is labelled as an extension in `profile.yaml` under `extensions:`, and each must justify its existence — a field with no consumer is metadata bloat.

| Field | Applies to | Required? | Why it must exist |
|---|---|---|---|
| `id` | all | required | Stable identifier independent of path. Tests reference `INV-CREDIT-01`; commits reference `ADR-0007`. Concept IDs are paths, and paths move; these do not. |
| `status` | all | required | `draft` / `active` / `deprecated` / `superseded`. Lifecycle is not expressible in OKF. Drives index rendering and excludes dead documents from drift reports. |
| `authored_by` | all | required | `human` / `agent` / `generated`. Drives write protection ([16-generated-documentation.md](16-generated-documentation.md)) and lets audits measure how much of the corpus an agent wrote unreviewed. |
| `paths` | Rule | required | Glob list consumed by **Claude Code's rules loader** for path-scoped loading. This is not our invention; it is the host tool's field, and co-locating it with `type` is what lets one file serve both OKF and Claude Code. |
| `code` | Domain, Flow, Rule, Interface | required where listed | Source paths this document describes. The primary drift signal: if a path vanishes, the document is provably stale. |
| `verified_by` | Flow (required), Domain invariants (required), Rule (optional) | see left | Test paths that assert this document's claims. Binds prose to executable truth and is the mechanism by which behavioural claims stay honest. |
| `supersedes` | Decision | optional | Decision IDs this replaces. Authored. |
| `superseded_by` | Decision | machine-written only | Populated by `supersede.py`. The one permitted mutation of an immutable document. |
| `derived_from` | Rule, Flow | optional | Decision IDs that produced this. Keeps a Rule's rationale one hop away without duplicating it. |
| `related` | all | optional, max 5 | Weak typed link for genuine adjacency. Capped because an uncapped field becomes a dumping ground. |
| `owner` | Runbook, Interface | required for those two | Escalation target. Required only where a stale document creates operational risk. |
| `source_of_truth` | generated only | required | The command or file that produces this artefact. Without it, a generated document is indistinguishable from an abandoned one. |
| `enforcement` | Rule | conditional | Present only when the V4 cost exception was invoked. Free text: mechanism considered and why it was rejected. Makes the escape hatch countable ([17-quality-governance.md](17-quality-governance.md#m5--enforcement-debt)). |
| `granularity_exception` | all | optional | Free text. Suppresses a length-band violation to INFO when [P5](01-principles.md#p5--one-document-one-thing-you-can-be-wrong-about) genuinely outranks the band. |

That is fourteen extensions, but no document carries more than eight. The per-type requirement matrix is in [07-document-templates.md](07-document-templates.md#field-requirement-matrix).

### Fields deliberately rejected

Metadata bloat is a real failure mode; these were considered and cut.

- **`review_by`** (per-document review date) — replaced by a per-*type* `decay_days` in `profile.yaml`. A date on every document is fourteen hundred characters of maintenance to express a policy that has eight values.
- **`version`** (per-document) — git provides this. A hand-maintained version field is always wrong.
- **`confidence`** — unfalsifiable, and a low-confidence document should have been rejected.
- **`audience`** — derivable from `type`; the taxonomy already fixes the consumer.
- **`priority` / `importance`** — no consumer. Nothing reads it, so nothing keeps it honest.
- **`aliases`** for terms — the `## Not to be confused with` section covers the real need in prose, where the distinction can be explained.

---

## Type registry

`type` values are PascalCase singular. The complete registry:

`Charter` · `Decision` · `Rule` · `Domain` · `Flow` · `Term` · `Interface` · `Runbook`

An unknown `type` is an ERROR in our validator, though it remains valid OKF. Adding a type requires a profile migration.

---

## Tag vocabulary

Free-form tags degenerate within weeks. The vocabulary is closed and lives in `profile.yaml`; unknown tags are an ERROR.

Three orthogonal facets, and every document carries **exactly one context tag** plus zero or more others:

| Facet | Values | Purpose |
|---|---|---|
| Context | `credit`, `cycle`, `spend`, `billing`, `identity`, `cross-context`, `platform` | Which bounded context. Drives audit grouping and blast-radius scoring. |
| Concern | `money`, `concurrency`, `security`, `data-model`, `integration`, `lifecycle` | Cross-cutting. Drives drift severity — a `money` document that drifts is a P1. |
| Risk | `high-blast-radius` | Applied sparingly. Forces earlier audit review. |

Adding a tag value is a profile change with a migration. That friction is deliberate.

---

## `profile.yaml` — the keystone

Every validator, hook, and command reads its parameters from this file. Nothing is hard-coded. This is what makes framework evolution tractable: change the profile, run the validator, and the non-compliant set is computed rather than discovered.

```yaml
# .docmeta/profile.yaml
profile_version: "1.0.0"
okf_version: "0.1"
bundle_root: "docs"

# ── Field catalogue ────────────────────────────────────────────────
okf_fields: [type, title, description, resource, tags, timestamp]
extensions:
  - {name: id,                    reason: "stable ref from tests/commits"}
  - {name: status,                reason: "lifecycle; OKF has none"}
  - {name: authored_by,           reason: "write protection + audit"}
  - {name: paths,                 reason: "Claude Code path-scoped loading"}
  - {name: code,                  reason: "drift detection anchor"}
  - {name: verified_by,           reason: "binds claims to tests"}
  - {name: supersedes,            reason: "decision graph"}
  - {name: superseded_by,         reason: "derived; machine-written"}
  - {name: derived_from,          reason: "rule → decision provenance"}
  - {name: related,               reason: "weak adjacency, capped at 5"}
  - {name: owner,                 reason: "escalation for decaying types"}
  - {name: source_of_truth,       reason: "generated artefact provenance"}
  - {name: enforcement,           reason: "makes V4 cost-exception countable"}
  - {name: granularity_exception, reason: "P5 outranks length band"}

tags:
  context: [credit, cycle, spend, billing, identity, cross-context, platform]
  concern: [money, concurrency, security, data-model, integration, lifecycle]
  risk:    [high-blast-radius]
  require_exactly_one: context

# ── Type definitions ───────────────────────────────────────────────
types:
  Charter:
    dir: "."
    singleton: true
    mutable: true
    auto_load: true
    required_fields: [id, status, authored_by, tags, timestamp]
    required_headings: ["Purpose", "Owned responsibilities", "Not our responsibility", "Integration points"]
    length: {min: 40, max: 120}
    decay_days: 365
    exemplar: "charter"

  Decision:
    dir: "decisions"
    filename: '^\d{4}-[a-z0-9-]+\.md$'
    immutable_body: true
    mutable_fields: [status, superseded_by]     # supersede.py only
    auto_load: false
    required_fields: [id, status, authored_by, tags, timestamp]
    required_headings: ["Context", "Decision", "Alternatives considered", "Consequences", "Revisit when"]
    min_alternatives: 2
    length: {min: 40, max: 150}
    mood: past
    forbid_patterns: ['\bMUST\b', '\bMUST NOT\b']   # instructions belong in a Rule
    decay_days: null                                 # decisions do not decay
    exemplar: "decisions/0007-lazy-expiry"

  Rule:
    dir: "rules"
    auto_load: true
    required_fields: [id, status, authored_by, tags, timestamp, paths, code]
    required_headings: ["Rules", "Examples"]
    length: {min: 20, max: 150}
    max_claims: 7
    mood: imperative
    require_modal_verbs: true            # every rule bullet: MUST|MUST NOT|SHOULD|MAY
    min_example_pairs: 1
    max_rationale_lines: 3
    decay_days: 180
    exemplar: "rules/persistence"

  Domain:
    dir: "domain"
    nested: true
    required_fields: [id, status, authored_by, tags, timestamp, code]
    required_headings: ["Purpose", "Model", "Lifecycle", "Invariants"]
    invariant_id_pattern: '^INV-[A-Z]+-\d{2}$'
    invariant_requires_verified_by: true
    length: {min: 60, max: 250}
    decay_days: 365
    exemplar: "domain/credit/org-credit-account"

  Flow:
    dir: "flows"
    required_fields: [id, status, authored_by, tags, timestamp, code, verified_by]
    required_headings: ["Trigger", "Participants", "Sequence", "Failure modes", "Acceptance criteria"]
    require_mermaid: true
    ac_id_pattern: '^AC-[a-z0-9-]+-\d{2}$'
    length: {min: 40, max: 200}
    decay_days: 180
    exemplar: "flows/authorize-spend"

  Term:
    dir: "language"
    required_fields: [id, status, authored_by, tags, timestamp]
    required_headings: ["Definition", "Not to be confused with"]
    length: {min: 5, max: 30}
    decay_days: 365
    exemplar: "language/allocation"

  Interface:
    dir: "interfaces"
    required_fields: [id, status, authored_by, tags, timestamp, code, owner]
    required_headings: ["Contract semantics", "Error taxonomy", "Retry and idempotency", "Known deviations"]
    length: {min: 30, max: 180}
    decay_days: 90
    exemplar: "interfaces/paypal"

  Runbook:
    dir: "operations"
    required_fields: [id, status, authored_by, tags, timestamp, owner]
    required_headings: ["Symptom", "Confirm", "Procedure", "Escalate when", "Do not"]
    require_command_block: true
    length: {min: 30, max: 150}
    decay_days: 90
    exemplar: "operations/cycle-close-stuck"

# ── Generated artefacts ────────────────────────────────────────────
generated:
  - {path: "generated/api-reference.md", source_of_truth: "make openapi"}
  - {path: "generated/schema.md",        source_of_truth: "make erd"}
  - {path: "generated/invariants.md",    source_of_truth: "scripts/docs/genindex.py"}
  - {path: "generated/graph.md",         source_of_truth: "scripts/docs/genindex.py"}
  - {path: "language/index.md",          source_of_truth: "scripts/docs/genindex.py"}

write_protected_globs:
  - "docs/generated/**"
  - "docs/language/index.md"
  - "docs/decisions/*.md"      # existing files; creation is allowed

# ── Thresholds ─────────────────────────────────────────────────────
thresholds:
  stale_warn_days: 90               # doc timestamp older than referenced code commit
  stale_error_days: 365
  max_related: 5
  min_rejection_rate: 0.50          # below this, the gate is leaking
  max_fragmentation_ratio: 1.0      # CREATE:MERGE over last 30 admissions
  duplicate_similarity_warn: 0.82   # description cosine similarity
```

---

## Where CKF knowingly diverges from OKF's spirit

Two places, both stated openly rather than quietly.

**We are strict where OKF is permissive.** The spec's permissive conformance model is intentional — bundles get partially generated, refactored, and grown, and strict validation would break constantly. That reasoning is sound for an *interchange* format. It is wrong for a *curated* corpus, where permissiveness is exactly the property that lets quality decay. We enforce strictly in CI while remaining conformant to the standard, so both properties hold.

**We use typed relationships in frontmatter.** OKF models links as untyped markdown edges, and the spec's own design commentary flags this as limiting — you cannot query "show me everything that joins to X" without parsing prose. Our typed relationship fields are a project extension addressing precisely that, and the spec anticipates a future version adding optional link attributes. If that lands, we migrate to it and retire our extension.
