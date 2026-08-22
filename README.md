# CKF — Curated Knowledge Framework

**Documentation admission control for AI-first, human-led software projects.**

[![Tests](https://github.com/sajjadsaharkhan/ckf/actions/workflows/tests.yml/badge.svg)](https://github.com/sajjadsaharkhan/ckf/actions/workflows/tests.yml)
[![Docs](https://github.com/sajjadsaharkhan/ckf/actions/workflows/pages.yml/badge.svg)](https://github.com/sajjadsaharkhan/ckf/actions/workflows/pages.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

📖 **[Documentation](https://sajjadsaharkhan.github.io/ckf/)** · [Install](https://sajjadsaharkhan.github.io/ckf/guide/install/) · [Adopting](https://sajjadsaharkhan.github.io/ckf/guide/adopting/) · [Design rationale](https://sajjadsaharkhan.github.io/ckf/proposal/)

---

```bash
git clone https://github.com/sajjadsaharkhan/ckf && cd ckf
./bootstrap.sh /path/to/your/repo
```

Requires Python 3.9. Nothing else — no pip install, no network, no service.

## What it is

CKF gives a repository a curated knowledge bundle at `docs/` — decisions, rules,
domain models, flows, glossary terms, external contracts, runbooks — and then
governs what is allowed into it: a data-driven validator, an admission command,
path-scoped rules the coding agent actually reads, deterministic hooks, a
fresh-context review subagent, and a CI gate.

The bundle is **curated, not comprehensive**. Coverage is not a goal and is never
measured. CKF's most important behaviour is saying *no*: on a healthy project
60–80% of candidate knowledge is rejected, and the most common outcome of running
the capture command is *"this belongs in a commit message."*

## What it solves

Documentation fails in two directions. The familiar one is **starvation** — nobody
writes anything down, and every decision is re-derived. The one AI-assisted
development introduces is **flooding**, and it is worse: an agent writes a plausible
document in nine seconds, so given any capture mechanism it produces hundreds of
them. The corpus grows faster than anyone can read it, people route *around* the
documentation, and the agent then retrieves its own low-value output as
authoritative context.

The bottleneck in an AI-first codebase is not writing capacity. It is **admission
control** — and that is the whole of what CKF does.

## Features

| | |
|---|---|
| **Admission gates** | Five conjunctive tests run before any question of document type. Every rejection names a concrete destination: a test, a comment, a commit message, or a specific analyzer to build. |
| **Eight document types** | Each with a distinct mutability, audience, and natural update trigger. Disable any your project does not need. |
| **A data-driven profile** | Every rule, band, field, and threshold lives in one `profile.yaml`. Nothing is hard-coded, so migration becomes a computation rather than an audit. |
| **67 validator rules** | Every violation carries a stated fix — which is what makes it safe for an agent to act on, and safe to block a commit with. |
| **Deterministic blocking only** | A hook blocks solely when the condition is deterministic *and* mechanically fixable. Model judgment warns and proposes; it never gates. |
| **A typed knowledge graph** | Five authored relationships; every inverse is generated, so the graph never contains a half-updated lie. |
| **Drift detection** | Validation asks whether a document is well-formed. Drift asks whether it is still *true*. Drift never blocks a commit. |
| **Health metrics** | Every audit ends in exactly one recommended action, because a twelve-item report produces none. |

## Repository layout

| Path | What |
|---|---|
| `bootstrap.sh` / `bootstrap.cmd` | the installer entry point |
| `install/` | detection, manifest, install state, installer |
| `framework/` | everything that gets copied into a target repository |
| `framework/scripts/docs/ckf/` | the validator engine |
| `framework/docmeta/reference/` | the eight reference exemplars |
| `docs/` | the documentation site content |
| `docs/proposal/` | the full design rationale, including what was rejected |
| `docs_site/` | the static-site generator that builds `docs/` into the published site |
| `tests/` | the test suite |

## Testing

```bash
python3 tests/test_ckf.py     # no dependencies
```

Verifies that the reference exemplars pass their own validator, that generation is
idempotent, that installation never clobbers a local edit, and that changing the
profile changes the validator's output with no code change.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[MIT](LICENSE)
