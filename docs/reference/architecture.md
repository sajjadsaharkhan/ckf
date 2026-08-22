# Architecture

How CKF is put together, and where to change it.

---

## Two repositories' worth of code

CKF is a **source repository** that installs a **runtime** into other
repositories.

```
CKF/                              this repository
├── bootstrap.sh                  entry point
├── install/                      installer — runs here, never ships
│   ├── detect.py                 language, layout, CI, candidate contexts
│   ├── manifest.py               what lands where, in which phase
│   ├── state.py                  hashes of everything CKF wrote
│   └── installer.py              plan, confirm, execute, report
├── framework/                    everything that gets copied
│   ├── scripts/docs/             the vendored runtime
│   ├── docmeta/                  profile template, templates, reference exemplars
│   ├── claude/                   commands, skills, agent, hooks, settings
│   ├── ci/                       GitHub and GitLab configs
│   └── bundle/                   bundle skeleton
├── docs/                         this documentation
└── tests/                        the test suite
```

The runtime is **vendored** into the target repository rather than installed as a
package. CI then runs with no install step and no network, and a repository that
adopted CKF two years ago keeps working when this repository moves on.

The cost is that upgrades must be explicit. `install/state.py` records a SHA-256
of every file CKF writes, so re-running the installer can distinguish *unchanged
since we wrote it* (safe to refresh), *locally modified* (never clobbered — the
new version lands as `.ckf-new`), and *absent*.

---

## The runtime

```
scripts/docs/
├── ckf/
│   ├── yamlcompat.py      PyYAML when available, bundled subset parser otherwise
│   ├── profile.py         the profile object; the only source of parameters
│   ├── document.py        frontmatter, headings, sections, fences, links
│   ├── corpus.py          discovery, id/type indexes, the link graph
│   ├── gitutil.py         git access that degrades instead of crashing
│   ├── similarity.py      TF-IDF cosine, optional embedding backend
│   ├── report.py          violations, severities, text and JSON rendering
│   ├── fixes.py           the provably safe auto-fixes
│   ├── cli.py             shared argument handling and exit codes
│   └── rules/
│       ├── __init__.py    the registry and the engine
│       ├── okf.py         V0xx  conformance floor
│       ├── frontmatter.py V01x  field shape
│       ├── structure.py   V3xx  the declarative check vocabulary
│       ├── relationships.py V1xx the typed graph
│       ├── granularity.py V2xx  smells that trigger a claim count
│       ├── homogeneity.py V30x  exemplar comparison
│       └── generated.py   V4xx  provenance and write protection
├── validate.py    genindex.py    drift.py
├── audit.py       migrate.py     supersede.py    source_of_truth.py
```

**Stdlib only.** PyYAML is used when importable; otherwise `yamlcompat` parses
the subset CKF itself defines and uses — block mappings and sequences, flow
collections including multi-line ones, quoted scalars, block scalars, and
comments. Anchors, aliases, and multiple documents are deliberately unsupported
and produce a clear error rather than a guess.

### The rule engine

A rule is a function with a stable id, a default severity, a scope, and a group:

```python
@rule("V316", ERROR, description="Every item in a section opens with a modal verb")
def v316_modal_verbs(doc, ctx):
    config, spec = _checks(doc, ctx, "require_modal_verbs")
    if spec is None:
        return None
    ...
```

- **scope** `document` runs once per selected document; `corpus` runs once per
  invocation and sees the whole bundle.
- **group** `core` always runs; `graph`, `similarity`, and `regen` are enabled by
  the caller. `similarity` is O(n²) and reserved for `--all` and `--homogeneity`.

The engine resolves severity through the profile, skips disabled rules, and
isolates failures: a rule that raises becomes a WARN naming itself rather than
taking the whole run down. A validator that dies on one malformed document
reports nothing about the other hundred.

### Why the check vocabulary exists

The proposal specifies rules per type — V03x for Decision, V05x for Domain, V06x
for Flow. Implementing that literally would put eight type names into the
validator, and the moment a project renames a type or adds one, the code changes.
That breaks the property everything else rests on:

```
affected_set = validate(corpus, new_profile) − validate(corpus, old_profile)
```

So each proposal-level rule became an **instance of a generic check kind**,
configured in the profile. `structure.py` implements ~18 kinds and knows no type
names. Adding a type is a profile edit. Adding a genuinely new *shape* of
assertion is a function here plus a `CHECK_KINDS` entry.

The trade is that rule ids are per-kind rather than per-type: one V300 for every
type's heading check, not V021/V031/V051. Violation messages name the type, and
`docs/validator-rules.md` maps the two schemes.

---

## Where each proposal concept lives

| Concept | Implementation |
|---|---|
| The five value gates | `.claude/commands/doc.md`, `.claude/skills/ckf/SKILL.md`, `.claude/agents/doc-reviewer.md` — judgment, so it lives in prompts, never in code |
| Routing R1–R10 | same three files |
| Type registry | `profile.yaml → types` |
| Field catalogue | `profile.yaml → okf_fields`, `extensions` |
| Per-type structure | `profile.yaml → types.*.checks` + `rules/structure.py` |
| Granularity triggers S1–S7, M1–M6 | mechanical ones in `rules/granularity.py`; judgment ones in the reviewer agent |
| Homogeneity H1–H4 | `rules/homogeneity.py` + `rules/structure.py` |
| Homogeneity H5–H7 | the reviewer agent — advisory, never blocking |
| Relationship model | `profile.yaml → relationships` + `rules/relationships.py` |
| Derived inverses | `genindex.py → render_graph` |
| Drift D1–D10 | `drift.py` |
| Health M1–M7 | `audit.py` |
| Write protection | three layers: `hooks/ckf-deny-*.sh`, `rules/generated.py`, `genindex.py --check` |
| Migration | `migrate.py` + `.docmeta/migrations/` |
| Supersession | `supersede.py` — the only writer to an immutable document's frontmatter |

The split is deliberate and follows the principle that deterministic checks beat
model judgment: **anything a script can decide is in Python; anything requiring
judgment is in a prompt and cannot block.**

---

## What blocks, and why

| Control | Mechanism | Blocks | Why that mechanism |
|---|---|---|---|
| Generated-file protection | `PreToolUse` | **yes** | deterministic path match; resolvable by editing the source |
| Immutability | `PreToolUse` | **yes** | deterministic; resolvable by creating a superseding document |
| Framework protection | `PreToolUse` | **yes** | deterministic; the profile is human-owned |
| Per-file validation | `PostToolUse` | no | the write already happened; exit 2 surfaces it immediately |
| Source tracking | `PostToolUse` async | no | bookkeeping |
| Undocumented-knowledge detection | `Stop` agent | no | judgment — a judgment that blocks will be wrong at the worst moment |
| Session validation | `Stop` command | **yes**, guarded | deterministic errors only, with a loop guard |
| Staleness briefing | `SessionStart` | no | context injection |
| Cold review | subagent | no | judgment |
| Full conformance | CI | **yes** | the unconditional gate |

A hook may block **only** when the condition is deterministic *and* mechanically
resolvable by editing a file. A blocking gate an agent cannot satisfy produces
either an infinite loop or a human who disables hooks, and both are worse than no
gate.

The `Stop` hook has four defences: the condition is a finite enumerated list of
errors; every one is fixable by editing the file; an attempt counter escalates to
the human after three failures; and only documents changed in this session are
checked, so a pre-existing corpus error never blocks a session that did not touch
it.

---

## Extending it

**Add a validator rule.** Write a function in the appropriate `rules/` module
with a fresh id, register it with `@rule`, give it a severity that respects the
ERROR/WARN line (can a machine state the fix?), and add it to
`docs/validator-rules.md`. Prefer a new *check kind* over a hard-coded rule — a
kind is reusable by every type and configurable per project.

**Add a check kind.** Implement it in `rules/structure.py`, add the name to
`CHECK_KINDS` in `profile.py` so the profile self-check accepts it, and document
its shape in `docs/profile.md`.

**Add a drift class.** Add a detector to `drift.py` returning `Drift` objects.
Pick the severity honestly: P1 means *provably wrong right now*. A class that
fires on every refactor must be P2, because a flood of P1s means nobody reads
P1s.

**Add a language.** Extend `LANGUAGE_MARKERS` in `install/detect.py` with the
marker file and the enforcement mechanisms that language actually offers. That
list is what gate V4 rejects *to*.

**Change the reference exemplars.** They are deliberately in a neutral domain so
nothing gets copied by accident. Whatever you change must still pass
`python3 tests/test_ckf.py`, which validates them against the shipped profile —
an exemplar that fails validation is teaching every future document to be wrong.

---

## Known limits

**The bundled YAML parser is a subset.** Anchors, aliases, tags, and multi-document
streams are unsupported. Install PyYAML for full fidelity; the profile stays
inside the subset by design.

**Immutability and history-based drift need git.** Without a git checkout, V329
and drift classes D3 and D10 are skipped rather than guessed at, and the tools
say so.

**Similarity is lexical by default.** Good enough for one-sentence descriptions,
where there is little text to dilute the signal. The embedding backend is
optional and reports when it is unavailable rather than silently degrading.

**A silently reversed decision is not detectable.** If someone implements the
alternative a decision rejected, no check fires: the paths exist, the timestamps
are fine, the validator is green. Detecting it requires understanding intent. The
partial defences are the derived rule that reaches the agent at the point of
coding, and the `Stop` agent hook — which will miss most cases. This is the
framework's largest acknowledged blind spot, and the response if it happens twice
is architecture tests asserting the *structural consequences* of high-value
decisions.

**The gates themselves are judgment.** V1 and V5 do most of the rejecting and
neither can be scripted. The defence is that the *aggregate* is measurable even
when individual judgments are not: three independent passes (drafting agent, cold
reviewer, human), plus metric M1 making systematic generosity visible, plus the
quarterly calibration as the correction.
