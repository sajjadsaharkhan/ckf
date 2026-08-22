# Installation

CKF installs itself into another repository. It is not a dependency you add to a
project — it is a framework you copy in, so that the repository keeps working
whether or not CKF is ever updated again.

## Requirements

**Python 3.9 or newer, and nothing else.** No pip install, no network access at
runtime, no service. The runtime that lands in your repository is stdlib-only by
design; PyYAML is used when it happens to be importable and a bundled parser covers
the supported subset otherwise.

Git is recommended but optional. Without it, immutability enforcement and the
history-based drift classes are skipped rather than guessed at, and the tools say so.

## Install

```bash
git clone https://github.com/sajjadsaharkhan/ckf && cd ckf

./bootstrap.sh ../my-service --dry-run    # detect and print the plan
./bootstrap.sh ../my-service              # install, with a confirmation
./bootstrap.sh ../my-service --yes        # accept every detected default
```

The installer detects your language, source and test layout, CI provider, and a
candidate bounded-context vocabulary; prints everything it inferred; shows exactly
what it will write; and then writes it. Nothing is created before you have seen the
plan.

## Options

| Flag | Effect |
|---|---|
| `--dry-run` | Print the plan and write nothing |
| `--phase N` | Install one phase only; repeatable |
| `--contexts a,b,c` | Set the closed context-tag vocabulary |
| `--types Charter,Decision,Rule` | Enable a subset of the eight types |
| `--bundle-root knowledge` | Put the bundle somewhere other than `docs/` |
| `--ci github\|gitlab\|none` | Override CI detection |
| `--upgrade` | Refresh CKF-owned files, keeping local edits |
| `--force` | Overwrite locally modified files |
| `--yes` | Do not prompt |

!!! tip "Set the contexts yourself"
    The installer guesses your bounded contexts from the source layout, and on a
    layered codebase it will guess *layers* (`application`, `infrastructure`) rather
    than contexts. The context vocabulary is closed and every document carries
    exactly one, so it is the one setting genuinely expensive to change later. Pass
    `--contexts` and get it right on the first run.

## What lands in your repository

```text
docs/                       the OKF bundle — nothing else lives here
├── index.md  log.md  charter.md
├── decisions/  rules/  domain/  flows/  language/  interfaces/  operations/
└── generated/              machine-written, agent-write-denied

.docmeta/                   framework machinery, deliberately OUTSIDE the bundle
├── profile.yaml            the keystone — types, fields, bands, thresholds
├── templates/              one skeleton per type
├── reference/              reference exemplars, in a neutral domain
├── migrations/             one file per framework change
├── rejections.jsonl        append-only admission log (committed)
└── baseline.json           grandfathering, while adopting

.claude/
├── commands/               /doc  /doc-review  /doc-audit  /doc-migrate
├── skills/                 ckf · ckf-authoring · ckf-governance
├── agents/doc-reviewer.md  the fresh-context reviewer
├── hooks/                  deny · validate · brief · track
└── rules -> ../docs/rules  path-scoped rule loading

scripts/docs/               vendored runtime: validate, genindex, drift,
                            audit, migrate, supersede
```

`.docmeta/` sits outside the bundle on purpose. The Open Knowledge Format requires
every non-reserved markdown file in a bundle to carry frontmatter with a non-empty
`type`, and templates and migrations never will. The tempting fix — an exclusion
list — is a silent deviation from the standard, and silent deviations are what this
framework exists to prevent. One extra top-level directory buys strict conformance,
which means any third-party OKF tool works against `docs/` unmodified.

## Re-running is an upgrade

CKF records a SHA-256 of every file it writes into `.docmeta/.ckf-install.json`, so a
second run can tell three cases apart:

- **unchanged** since CKF wrote it — safe to refresh
- **locally modified** — never overwritten; the new version lands beside it as
  `.ckf-new` and you are told
- **absent** — newly added by this version

`CLAUDE.md` and `.claude/settings.json` are merged rather than replaced: CKF owns
only its own marked block and its own hook entries, and leaves everything else alone.
See [CLAUDE.md example](../reference/claude-md.md) for the exact text and why each
line is there.

## Verify the install

```bash
cd ../my-service
python scripts/docs/validate.py --all
python scripts/docs/genindex.py --write
```

Then confirm the one property everything else depends on. Change a `required_fields`
entry in `.docmeta/profile.yaml` and re-run the validator: the output must change
with no code change. That is what makes migration a computation rather than an audit,
and if it does not hold, stop and fix it before going further.

## Adopting an existing corpus

If the installer found pre-existing documentation it captured
`.docmeta/baseline.json` automatically, and the gate is already green:

```bash
python scripts/docs/validate.py --all --baseline .docmeta/baseline.json
```

New and edited documents meet the full standard; untouched ones are suppressed.
Track the baseline size weekly — **it must fall.** A flat baseline is a disabled gate
wearing a disguise.

Next: [Adopting CKF](adopting.md) walks the six phases with acceptance criteria.
