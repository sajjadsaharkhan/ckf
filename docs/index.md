# CKF — Curated Knowledge Framework

**Documentation admission control for AI-first, human-led software projects.**
{ .ckf-tagline }

```bash
git clone https://github.com/sajjadsaharkhan/ckf && cd ckf
./bootstrap.sh /path/to/your/repo
```

[Get started](guide/install.md){ .md-button .md-button--primary }
[Read the design rationale](proposal/index.md){ .md-button }

---

## What is CKF?

CKF is a documentation framework **and** a governance system. It gives a
repository a curated knowledge bundle at `docs/` — decisions, rules, domain
models, flows, glossary terms, external contracts, runbooks — and then governs
what is allowed into it: a data-driven validator, an admission command, path-scoped
rules the coding agent actually reads, deterministic hooks, a fresh-context review
subagent, and a CI gate. One command installs the whole thing into any repository,
in any language, with no dependencies beyond Python 3.9.

The bundle is **curated, not comprehensive**. Coverage is explicitly not a goal and
is never measured. CKF's most important behaviour is saying *no*: on a healthy
project 60–80% of candidate knowledge is rejected, and the single most common
outcome of running the capture command is *"this belongs in a commit message."*

## What does it solve?

Documentation fails in two directions. The familiar one is **starvation** — nobody
writes anything down, every decision is re-derived, every invariant is rediscovered
by breaking it, and an agent working in the repository has no access to intent. Most
teams recognise this failure and try to fix it by making documentation easier to
write.

The second failure is what AI-assisted development introduces, and it is worse.
**Flooding.** An agent can write a plausible document in nine seconds, so given any
capture mechanism at all it will produce hundreds of them — restatements of code,
one-off gotchas, decisions that were never decisions, glossary terms that are really
variable names. The corpus grows faster than anyone can read it, the signal-to-noise
ratio collapses, and people start routing *around* the documentation. Then the agent
retrieves its own low-value output as authoritative context, and the noise compounds.
The bottleneck in an AI-first codebase is not writing capacity. It is **admission
control**.

## How does it solve it?

Every candidate passes through five **conjunctive gates** before anyone asks what
kind of document it might be. Could a competent engineer re-derive this from the code
in ten minutes? Was there a real alternative? Does it recur? Could an analyzer enforce
it instead? Would a capable agent already do this without being told? All five must
pass — it is deliberately not a score, because a score lets a strong signal on one
axis compensate for a failure on another, and every compensation path is a hole in the
gate. Roughly 70% of candidates stop here, and each rejection names a concrete
destination: a test, a code comment, a commit message, or a specific analyzer to build.
Nothing is lost; a behavioural fact is *better* held by a test than by prose, because
the test fails when it stops being true.

What survives is routed deterministically into one of eight types, checked against a
real exemplar document on mechanically verifiable dimensions, validated by 67 rules
that each carry a stated fix, reviewed cold by a subagent that never saw the drafting
session, and only then admitted — by a human.

```text
                    ┌──────────────────────────────────────┐
   observation ───► │  ADMISSION  (5 mandatory value gates)│──► REJECT (~70%)
                    └──────────────┬───────────────────────┘    → comment / test /
                                   │ pass                          commit / analyzer
                    ┌──────────────▼───────────────────────┐
                    │  ROUTING   (deterministic table)     │
                    └──────────────┬───────────────────────┘
                                   │ one of 8 types
                    ┌──────────────▼───────────────────────┐
                    │  GRANULARITY (create / merge / split)│
                    └──────────────┬───────────────────────┘
                    ┌──────────────▼───────────────────────┐
                    │  DRAFT  →  HOMOGENEITY  →  VALIDATOR │
                    └──────────────┬───────────────────────┘
                    ┌──────────────▼───────────────────────┐
                    │  FRESH-CONTEXT REVIEW (subagent)     │
                    └──────────────┬───────────────────────┘
                    ┌──────────────▼───────────────────────┐
                    │  HUMAN APPROVAL  →  PR  →  CI GATE   │
                    └──────────────────────────────────────┘
```

## Features

| | |
|---|---|
| **Admission gates** | Five conjunctive tests run before any question of document type. Rejections name a destination, and every outcome is logged so the gate can be calibrated. |
| **Eight document types** | Each with a distinct mutability, audience, and natural update trigger. Disable any your project does not need — a library has no runbooks. |
| **A data-driven profile** | Every rule, band, field, and threshold lives in one `profile.yaml`. Nothing is hard-coded, so `affected = validate(new) − validate(old)` makes migration a *computation* rather than an audit. |
| **67 validator rules** | Every violation carries a stated fix — which is what makes it safe for an agent to act on, and safe to block a commit with. |
| **Deterministic blocking only** | A hook may block solely when the condition is deterministic *and* mechanically fixable. Model judgment warns and proposes; it never gates. |
| **A typed knowledge graph** | Five authored relationships; every inverse is generated. Nothing is maintained in two directions, so the graph never contains a half-updated lie. |
| **Ten drift classes** | Validation asks whether a document is well-formed. Drift asks whether it is still *true*. Drift never blocks a commit. |
| **Seven health metrics** | Rejection rate, fragmentation, staleness, enforcement debt, and more — every audit ends in exactly one recommended action, because a twelve-item report produces none. |
| **One-command install** | Detects your language, layout, CI, and available enforcement tools; grandfathers an existing corpus so the gate can go on immediately. |

## Why it helps AI-driven development

**The bottleneck moved, and CKF is built for where it moved to.** When writing was
expensive, the useful tools made writing cheaper. Writing is now free, so the scarce
resource is a reader's attention and an agent's context window — and the only lever
that protects both is refusing to admit things. CKF is the first documentation system
whose primary output is a *rejection with a named destination*.

**Rules reach the agent at the moment it writes the code.** A convention in a wiki is
a convention nobody applies. CKF's Rule type is path-scoped: the file carries a `paths`
glob, and the agent loads it exactly when editing a matching file and never otherwise.
That is also why rules are capped at seven bullets and 150 lines — an auto-loaded
document is a permanent context cost on every single edit, so its length is a real
budget rather than a style preference.

**The gates are safe to automate because they are deterministic.** An agent can satisfy
"add the missing `## Consequences` heading"; it cannot satisfy "make this clearer." CKF
blocks only on the first kind, which is what keeps the gate from becoming an obstacle
that someone disables. Everything requiring judgment — abstraction altitude, reasoning
quality, whether a document should be split — is advisory, and is deliberately assigned
to a **fresh-context reviewer**: an agent that just spent twenty minutes writing a
document has the whole thing in its head, so it coheres to *itself* and it cannot see
whether the document should exist at all. A reviewer that never saw the reasoning can.

**And the discipline applies by default.** CKF ships skills that load whenever
documentation comes up — not only when someone remembers to type a command — so the
default behaviour of an agent in a CKF repository is to run the gate and propose a
rejection, rather than to helpfully generate another file.

---

## Next

<div class="grid cards" markdown>

-   **[Install](guide/install.md)**

    One command, any repository. What gets written and what it detects.

-   **[Adopt](guide/adopting.md)**

    Six phases with acceptance criteria. Phase 1 is worth doing alone.

-   **[Reference](reference/profile.md)**

    The profile, the rule catalogue, and how the runtime fits together.

-   **[Design rationale](proposal/index.md)**

    Why every decision was made — and what was rejected, with reasons.

</div>
