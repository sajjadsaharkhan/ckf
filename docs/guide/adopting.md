# Adopting CKF

Six phases. Each delivers value independently, and each is reversible until the
next begins. Roughly **8–10 working days**, spread over three to four weeks so
that real usage informs the later phases.

**Do not run phases out of order.** Phase 3 (the admission command) without
Phase 1 (the validator) is worse than installing nothing: it produces an agent
manufacturing plausible documents at speed with nothing to check them against.

**One phase per session.** Each has acceptance criteria that are checkable before
the next begins, and running two phases in one context loses the checkpoint that
keeps the implementation honest.

---

## Phase 0 — Baseline audit

**Objective.** Know what you have before changing anything. Half a day, no code.

The installer writes `.docmeta/phase0-inventory.md` listing every pre-existing
markdown file it found. Nothing was moved or modified.

**Do this**

1. For each inventoried file, run the Value Gate on the **knowledge it contains**,
   not on the document. Record: keep / rewrite / delete / generate.
2. Run the gate manually on ten of them and write down how many you would reject.
3. Identify which existing documents are candidate exemplars per type.
4. List anything that is generated-in-spirit — hand-maintained API lists, ERDs,
   schema copies. Those become generators, or nothing.

**Decisions only you can make**

- Are the eight types right for this project, or does it need fewer? Disabling a
  type costs nothing; adding one costs a routing question, a template, and a real
  exemplar.
- What are the bounded contexts? This is the closed context-tag vocabulary and it
  is the one thing that is genuinely expensive to change later, because every
  document carries exactly one.

**Acceptance**

- A decision recorded for every inventoried document.
- The rejection count from step 2 written down. **If it is above 50%, expect
  adoption to be a rewrite rather than a migration** and plan accordingly. That
  is a normal and healthy finding, not a failure.

**Be aggressive about deletion.** A document that fails the gate today will not
improve by being migrated, and migrating it spends real effort making the corpus
worse.

---

## Phase 1 — Bundle, profile, validator, CI gate

**Objective.** A strictly conformant bundle and a working data-driven validator.

**This is the highest-leverage phase and is worth doing alone.** A validator with
a CI gate makes every later addition cheap.

```bash
./bootstrap.sh /path/to/repo --phase 0 --phase 1
```

**Then, by hand**

- Fill in the `project:` block of `.docmeta/profile.yaml` if detection guessed
  wrong — especially `enforcement_mechanisms`, which is what lets gate V4 reject
  a candidate *to something real* instead of to "write an analyzer".
- Set the context-tag vocabulary.
- Decide the blocking-versus-advisory split in CI. The installed config already
  separates them; do not merge them. One flaky heuristic blocking every merge is
  how a documentation gate gets deleted.

**Acceptance**

- `python scripts/docs/validate.py --all` runs clean on the skeleton.
- **Test the profile-driven property explicitly.** Change a `required_fields`
  entry in the profile and confirm the validator's output changes with no code
  change. This is the property the entire evolution mechanism depends on; if it
  does not work, stop and fix it rather than shipping.
- CI fails on a deliberately malformed document and passes when it is fixed.
- `genindex.py --write` produces indexes; `--check` exits non-zero after a hand
  edit.

---

## Phase 2 — Exemplars and migration

**Objective.** Populate the bundle with real documents, and pick the exemplars
everything else will be judged against.

A fresh install points every type at CKF's shipped reference exemplar
(`exemplar: reference:<type>`). Those are complete, realistic documents in a
deliberately neutral domain, carrying commentary that explains what to copy.
They exist so that Phase 1 is usable on day one — but they are not *your*
project.

**Do this**

1. Write or rewrite **one document per type**, to the standard you want.
2. Point `exemplar:` at each in `.docmeta/profile.yaml`.
3. Migrate existing documents per the Phase 0 decisions. Existing ADRs become
   numbered decision files with frontmatter added; **do not renumber** — that
   breaks every inbound reference.
4. Delete or replace anything marked "generate" with a real generator.
5. Add `paths` frontmatter to every Rule and confirm they load: open a file the
   glob matches and check the rule appears in context.
6. Fill in the `## Exempt` list of `.docmeta/migrations/0001-adopt-ckf.md`.

**Decisions only you can make**

**Exemplar selection is the single most consequential decision in the whole
adoption.** Every subsequent document in a category inherits the exemplar's
qualities. Do not designate a mediocre document. If no document in a category is
good enough, that is information — write one properly first, and it becomes the
exemplar.

**Acceptance**

- One exemplar per enabled type, each passing `validate.py --homogeneity`
  cleanly.
- No type still points at `reference:` — or, if one does, a written reason why.
- The baseline size is recorded as the starting value for metric M7.

---

## Phase 3 — Admission

**Objective.** Admission control in daily use.

```bash
./bootstrap.sh /path/to/repo --phase 3
```

`.docmeta/rejections.jsonl` is **committed, not gitignored**. Prior verdicts must
be visible to everyone, and the calibration metrics depend on the whole team's
history.

**Do this**

Run `/doc` on ten real candidates during week one, then check the rate:

```bash
python scripts/docs/audit.py
```

**Acceptance**

- Ten `/doc` invocations logged, rejection rate between 0.50 and 0.85. Below 0.50
  means the prompt is too permissive — usually gate V5 being applied weakly.
- **At least one `REJECT_ENFORCE` whose analyzer actually gets built.** Until that
  happens once, the V4 escape hatch is unproven, and an unproven escape hatch is
  indistinguishable from a way to discard knowledge.
- At least one MERGE outcome. If everything is CREATE, the existing-document
  search is not working, and that is the single biggest cause of fragmentation.

---

## Phase 4 — Hooks, reviewer, drift

**Objective.** Continuous enforcement and detection.

```bash
./bootstrap.sh /path/to/repo --phase 4
```

**Build order matters.** The deny hooks are pure guardrails and cannot loop, so
they go first. Then the non-blocking per-file validator. Then drift and the
session brief. Then the reviewer subagent. **The blocking `Stop` hook last**, and
only after the validator has been stable for a week.

**Verify loop safety deliberately, not by hoping**

1. Create a document with a deliberate ERROR. Confirm the `Stop` hook blocks and
   the agent fixes it.
2. Create one with an **unfixable** error — a `verified_by` pointing at a test
   that cannot exist.
3. Confirm the attempt counter reaches 3 and the hook escalates with a
   `systemMessage` instead of looping.

Step 3 is the one that matters. Skip it and you will discover the loop during a
demo.

**Decisions only you can make**

Whether you want the blocking `Stop` hook at all. It is optional; **CI is the
real guarantee.** Teams that find it intrusive should keep `ckf-validate-one.sh`
and remove the rest.

**Acceptance**

- The agent cannot write to `docs/generated/**` or modify an existing decision.
- The agent *can* create a new decision.
- Loop guard verified per step 3.
- **The reviewer rejects at least one document in the first week.** A reviewer
  that only ever accepts is not a working reviewer.

---

## Phase 5 — Governance

**Objective.** Make degradation visible.

```bash
./bootstrap.sh /path/to/repo --phase 5
```

**Decisions only you can make**

- Thresholds for M1–M7. Start with the shipped values and adjust after a quarter
  of real data.
- Who owns the weekly health report. An unowned metrics issue is not read.
- **Put the quarterly calibration in a calendar.** Everything else in this
  framework operates *at* a threshold; only that hour decides *where* the
  threshold sits. If it is not scheduled it will not happen, and the framework
  will run forever at whatever calibration it was born with.

**Acceptance**

- `/doc-audit` produces a report ending in exactly one recommended action.
- The weekly job updates **one long-lived issue** rather than opening new ones. A
  new issue every week trains people to close them unread.
- One migration authored and applied end to end — even a trivial one — proving
  the mechanism works before you need it under pressure.

---

## Grandfathering an existing corpus

If the installer found pre-existing documentation it captured
`.docmeta/baseline.json` automatically and the gate is already green.

```bash
python scripts/docs/validate.py --all --baseline .docmeta/baseline.json
```

Set `CKF_BASELINE=.docmeta/baseline.json` in CI. New and edited documents meet
the full standard; untouched ones are suppressed.

**Track the baseline size weekly. It must fall.** A flat baseline is a disabled
gate wearing a disguise, and `audit.py` reports it as metric M7 for exactly that
reason. Adoption is complete when the baseline reaches zero and you delete both
the file and the CI variable.

---

## What adoption failure looks like

Stated as symptoms, because that is how they present.

| Symptom | Metric | Underlying cause |
|---|---|---|
| "Nobody reads the docs" | M2, M3 rising | corpus flooded; signal diluted |
| "The docs are always wrong" | M4 rising | no `verified_by` discipline; timestamps bumped without verification |
| "We keep having the same argument" | M1 too high | the gate is rejecting things that should be decisions |
| "The agent ignores our conventions" | rule count high | rules too long, too many, or not path-scoped |
| "Every PR has doc changes and none are reviewed" | M6 rising, reviewer accepts everything | review has become a rubber stamp |
| "CI documentation checks are always red" | M7 flat | the baseline never shrank; the gate is effectively off |
| "We documented it and it still happened" | M5 rising | the knowledge needed enforcement, not prose |

The last row is the most important and the least obvious. When a documented rule
is violated in production, the right response is usually **not** "write it more
clearly". It is "this needed to be an analyzer" — which means gate V4 was applied
wrongly, and the fix is to build the enforcement **and delete the document**.
