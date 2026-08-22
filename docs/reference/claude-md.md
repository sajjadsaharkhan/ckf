# CLAUDE.md example

What the installer writes into your project's `CLAUDE.md`, and why each line
is there.

---

## Where it comes from

The block is not something you author. It lives at
[`framework/claude-md-block.md`](https://github.com/sajjadsaharkhan/ckf/blob/main/framework/claude-md-block.md)
in this repository and is copied — with `{{BUNDLE_ROOT}}` resolved to your
bundle's actual location — by Phase 3 of the installer (`manifest.py`'s
`claude-md-block.md → CLAUDE.md` entry, kind `merge`).

It always lands at the **target repository's root**, alongside whatever
`CLAUDE.md` you already had. Nothing else in the file is touched: the
installer looks for `<!-- CKF:BEGIN -->` / `<!-- CKF:END -->` markers, replaces
only the text between them, and appends the block if the markers aren't
present yet. Re-running the installer (`--upgrade`) is therefore safe — your
own notes above and below the block survive every future CKF version.

## The full example

For a project that installed with the default `--bundle-root docs`, the block
resolves to exactly this:

```markdown
<!-- CKF:BEGIN — managed by the CKF installer. Edit above or below, not inside. -->
## Documentation contract (CKF)

- `docs/` owns WHY and invariants. Tests own exact behaviour. Code owns HOW.
- Before implementing in a bounded context, read `docs/domain/<context>/index.md`.
- **Do not create documentation directly. Run `/doc`** — it evaluates value before
  type, and most candidates correctly become a test, a comment, a commit message,
  or an analyzer. A rejection with a named destination is the expected outcome.
- Never restate a rule from `docs/rules/` in a code comment. Reference its id.
- Never edit `docs/generated/**`, any `index.md`, or an existing
  `docs/decisions/*.md`. All are machine-owned.
- Never edit `.docmeta/profile.yaml`, `.docmeta/templates/`, or `.docmeta/reference/`.
  They define the framework; if a standard is wrong, say so rather than changing it.
- Propose documentation diffs. Never commit them without approval.
- Bump a document's `timestamp` only for a significant change — never for a typo,
  and never to silence a decay warning without verifying the content first.

Commands: `/doc` (admit) · `/doc-review` (cold review) · `/doc-audit` (health) ·
`/doc-migrate` (framework change).
<!-- CKF:END -->
```

If a project passes `--bundle-root knowledge`, every `docs/` above becomes
`knowledge/` instead — the block is templated on that one variable and nothing
else, which is what keeps it identical across every project CKF touches.

## Why each line is there

| Line | Principle it enforces |
|---|---|
| `docs/` owns WHY, tests own behaviour, code owns HOW | keeps the agent from writing prose that duplicates what a test or the code already proves — see [01 · Principles](../proposal/01-principles.md) |
| read the context's `index.md` before implementing | routes the agent to admitted domain knowledge instead of re-deriving it, without dumping the whole bundle into context |
| **run `/doc`, don't create documentation directly** | the single most important behaviour in the framework — [02 · Knowledge admission](../proposal/02-knowledge-admission.md) rejects 60–80% of candidates, and a coding agent left to its own judgment skips the gate entirely |
| never restate a rule, reference its id | prose that duplicates an enforced rule rots into contradiction with it — principle 4 |
| never edit `generated/**`, `index.md`, decisions | these are machine-owned or immutable-once-admitted; see [16 · Generated documentation](../proposal/16-generated-documentation.md) |
| never edit the profile, templates, or reference exemplars | the profile is the keystone the validator reads from — an agent that can edit it can lower any standard it finds inconvenient |
| propose diffs, never commit without approval | principle 8 — humans hold final authority over durable knowledge; agents propose |
| bump `timestamp` only for real changes | a timestamp bumped to silence a decay warning is worse than the warning — see [15 · Drift detection](../proposal/15-drift-detection.md) |

## What it deliberately does not say

The block does not restate the eight document types, the routing table, or the
granularity rules — an agent reads those from `.docmeta/profile.yaml` and the
templates it points at when it actually runs `/doc`, not from `CLAUDE.md` on
every turn. Putting the whole framework in `CLAUDE.md` would load it into every
context window whether or not documentation is in play; the block only carries
the few rules that must be active at all times — the ones that stop bad writes
before a command is even invoked.

## Writing your own preamble

Everything **outside** the markers is yours. A typical project adds its own
`CLAUDE.md` content above the block — build commands, test invocation, code
style — none of which CKF touches on upgrade:

```markdown
# My Service

Run tests with `make test`. Use the internal HTTP client, never raw `fetch`.

<!-- CKF:BEGIN — managed by the CKF installer. Edit above or below, not inside. -->
...
<!-- CKF:END -->
```
