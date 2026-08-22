# 01 — Principles

Eight principles. Every rule elsewhere in this proposal traces to one of them. When a situation is not covered by a specific rule, resolve it by applying these in order — earlier principles win.

---

## P1 — Default REJECT

**Statement.** A candidate piece of knowledge is not admitted unless it passes every mandatory gate. Ambiguity resolves to rejection.

**Why.** The costs are asymmetric and the asymmetry is large.

| | Cost of wrongly rejecting | Cost of wrongly admitting |
|---|---|---|
| Immediate | One engineer re-derives it once | One document written |
| Recurring | Possibly re-derived again | Every reader pays attention cost, forever |
| Structural | None | Maintenance obligation; drift surface; dilutes neighbours; retrieved by agents as authoritative |
| Reversible | Yes — write it later, cheaply | Only by deletion, which nobody does |

Wrongly rejecting is a bounded, recoverable loss. Wrongly admitting is an unbounded, compounding one. Under uncertainty, reject.

**Failure mode prevented.** Corpus flooding. Left ungated, an AI-assisted project produces documentation faster than it produces code, and the documentation becomes the least trustworthy artefact in the repository.

**Consequence.** A rejection rate below 50% is a defect in the gate, not a sign of a knowledge-rich project. See [17-quality-governance.md](17-quality-governance.md#m1--admission-rejection-rate).

---

## P2 — Value before routing

**Statement.** Establish that knowledge deserves documentation before asking what kind of document it should be.

**Why.** Routing-first is how corpora flood. The question "is this an ADR or a Rule?" presupposes it is one of them. Every candidate can be forced into some type, so a router with no gate in front of it has a 100% admission rate.

**Consequence.** This principle kills the `/rule`, `/adr`, `/term` command design. Typing `/adr` *is* a routing decision made before any value assessment. CKF replaces them with a single `/doc` command that runs the Value Gate first. See [12-commands.md](12-commands.md#why-not-rule-adr-and-term).

---

## P3 — "Nothing" is a first-class outcome

**Statement.** REJECT is not a failure. It is a routing decision to a *non-documentation destination*, and the destination must be named.

Valid destinations: a code comment, a test name, a commit message, a static analyzer or architecture test, an existing document's edit, a chat message, or the wastebasket (genuinely temporary knowledge).

**Why.** "Reject" without a destination feels like knowledge loss, and people route around systems that feel lossy. Naming the destination reframes it: the knowledge is preserved, in the artefact best suited to hold it. A behavioural fact is *better* held by a test than by prose, because the test fails when it becomes untrue.

**Consequence.** Every rejection emits a destination. The rejection log records it. See [02-knowledge-admission.md](02-knowledge-admission.md#outcomes).

---

## P4 — Executable enforcement displaces prose

**Statement.** If a rule can be enforced by a Roslyn analyzer, an EF Core convention, an architecture test, a linter, a schema constraint, or a CI check, build that instead of documenting it.

**Why.** Three reasons, in order of importance.

1. **Prose does not fail.** An analyzer fails the build when violated. A document is silently ignored.
2. **Prose drifts against enforcement.** Once both exist, they diverge, and readers cannot tell which is authoritative.
3. **Enforcement scales to agents for free.** A failing build is unambiguous feedback an agent acts on immediately; a document is context that may or may not be loaded.

**Exception.** When enforcement is possible but disproportionate — a one-line rule that would need a bespoke analyzer costing two days — the rule may be documented, and the document must state that enforcement was considered and rejected on cost. This keeps the decision visible and revisitable.

**Consequence.** `/doc` proposes analyzer implementations as a rejection destination, and the rejection log tracks how many were actually built. A rising count of "REJECT — analyzer" with no analyzers built means the escape hatch has become a way to discard knowledge. See [17-quality-governance.md](17-quality-governance.md#m5--enforcement-debt).

---

## P5 — One document, one thing you can be wrong about

**Statement.** A document holds exactly one falsifiable claim-set that stands or falls together. If a reviewer would have to cite "section 3 of X" as evidence for a point, X should have been two documents.

**Why.** This is the only granularity principle that works in both directions. Length-based rules ("keep documents under 200 lines") cause fragmentation of coherent material. Topic-based rules ("one topic per document") are unfalsifiable, since topic scope is arbitrary. Falsifiability is testable: *if this document is wrong, is it wrong about one thing or two?*

It also aligns granularity with retrieval. An agent retrieving a document should get a unit it can act on whole, not a fragment that requires a sibling, and not a bundle where 80% is irrelevant to the query.

**Consequence.** Split and merge triggers derive from claim counting, not line counting. Line bands exist as *smells* that prompt a claim count, never as the decision itself. See [09-granularity.md](09-granularity.md).

---

## P6 — Homogeneity by exemplar, not by adjective

**Statement.** Consistency is enforced by comparison against a named reference document per category, on mechanically checkable dimensions. It is never enforced by asking a model whether a document is "good," "clear," or "high quality."

**Why.** Unanchored quality judgments drift. Two invocations of the same model on the same document give different verdicts; the same model across a year of documents ratchets in whatever direction its outputs happen to trend. An exemplar is a fixed point. "Does this have the same section headings in the same order as `exemplars/decision.md`?" has one answer, and a script can produce it.

**Consequence.** Each type declares an exemplar in `profile.yaml`. Four dimensions are checked mechanically (heading set and order, length band, verb mood, example density). Only the residual — is the reasoning sound — goes to a model, and its output is advisory. See [10-homogeneity.md](10-homogeneity.md).

---

## P7 — Deterministic checks over model judgment

**Statement.** For any check, prefer in order: (a) a script, (b) a script plus a model that only proposes, (c) a model that decides. Level (c) requires explicit justification in this proposal and is subject to human review of every output.

**Why.** Determinism is what makes the system trustworthy enough to block on. A blocking gate must be reproducible and mechanically resolvable, or it becomes an obstacle that people disable. Model judgment is neither, so it may warn and propose but must not block.

**Consequence.** The hook design in [13-hooks-and-agents.md](13-hooks-and-agents.md) blocks only on deterministic, mechanically fixable conditions. The `Stop` agent hook that detects undocumented knowledge injects advisory context and never blocks. The `doc-reviewer` subagent produces a verdict a human reads, not a merge gate.

**Where this principle is knowingly bent.** Claim counting for granularity, and "is this reasoning sound" for homogeneity, cannot be scripted. Both are level (c). Both are advisory. See [20-design-review.md](20-design-review.md#r3--residual-llm-judgment-in-granularity-and-homogeneity).

---

## P8 — Agents propose, humans admit

**Statement.** An agent may draft, validate, restructure, and review documentation. It may not admit a new durable document to the corpus without human approval, and it may not modify an immutable one.

**Why.** Admission is the act with unbounded downside (P1), and it is the act where the human has information the agent lacks: whether this knowledge will still matter in a year, whether the team already relitigated it, whether the decision is actually settled. Delegating the reversible work and reserving the irreversible judgment is the whole content of "AI-first, human-led."

**Consequence.** `/doc` shows a diff and stops. Hooks deny agent writes to `docs/decisions/` and `docs/generated/`. Every new document enters through a pull request reviewed by a person.

---

## Applying the principles to conflicts

When two rules in this proposal appear to conflict, resolve by principle order. Worked examples:

**"The validator says this Rule doc is 210 lines, over the band. But splitting it would create two documents that don't make sense apart."**
P5 beats the length band, because the band is a smell and P5 is the principle. Keep it whole; record a `granularity-exception` note in the document. The validator downgrades the length violation to INFO when such a note is present.

**"The subagent says this ADR's reasoning is weak, but it passes every deterministic check."**
P7: the subagent is advisory. It goes to the human reviewer as a comment; it does not block. If weak-reasoning ADRs become common, that is a signal to strengthen the *Counterfactual* test in the Value Gate, not to give the subagent blocking power.

**"An agent identified a genuine invariant during a session, and there's no human around to approve it."**
P8 holds. The agent writes the candidate to the rejection log with outcome `ESCALATE`, and `/doc-audit` surfaces it in the next session. Knowledge is not lost; admission is deferred.
