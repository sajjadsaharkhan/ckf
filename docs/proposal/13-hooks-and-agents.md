# 13 — Hooks and Subagents

## The blocking rule

A hook may block **only** when the condition is deterministic *and* mechanically resolvable by editing a file. Everything else warns, injects context, or reports ([P7](01-principles.md#p7--deterministic-checks-over-model-judgment)).

This is not conservatism for its own sake. A blocking gate that an agent cannot satisfy produces one of two outcomes: an infinite loop, or a human who disables hooks. Both are worse than no gate.

| Control | Mechanism | Blocks? | Why that mechanism |
|---|---|---|---|
| Generated-file protection | `PreToolUse` command | **Yes** | Deterministic path match; resolvable by editing the source instead |
| Decision immutability | `PreToolUse` command | **Yes** | Deterministic; resolvable by creating a superseding Decision |
| Per-file doc validation | `PostToolUse` command | No (visible) | Immediate feedback; the write already happened |
| Source-file tracking | `PostToolUse` command, async | No | Pure bookkeeping |
| Doc-drift suggestion | `Stop` agent | No | Judgment — must never block |
| Session doc validation | `Stop` command | **Yes**, guarded | Deterministic ERRORs only, loop-guarded |
| Staleness briefing | `SessionStart` command | No | Context injection |
| Fresh review | subagent | No | Judgment |
| Full conformance | CI | **Yes** | The unconditional gate |

---

## `.claude/settings.json`

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|resume",
        "hooks": [
          {
            "type": "command",
            "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/doc-brief.sh",
            "args": [],
            "timeout": 20,
            "statusMessage": "Checking documentation health..."
          }
        ]
      }
    ],

    "PreToolUse": [
      {
        "matcher": "Edit|Write|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "if": "Edit(docs/generated/**)",
            "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/deny-generated.sh",
            "args": []
          },
          {
            "type": "command",
            "if": "Edit(docs/language/index.md)",
            "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/deny-generated.sh",
            "args": []
          },
          {
            "type": "command",
            "if": "Edit(docs/decisions/*.md)",
            "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/deny-decision-edit.sh",
            "args": []
          }
        ]
      }
    ],

    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "if": "Edit(docs/**)",
            "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/validate-one.sh",
            "args": [],
            "timeout": 30,
            "statusMessage": "Validating document..."
          },
          {
            "type": "command",
            "if": "Edit(src/**)",
            "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/track-touched.sh",
            "args": [],
            "async": true
          }
        ]
      }
    ],

    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/validate-session-docs.sh",
            "args": [],
            "timeout": 60,
            "statusMessage": "Validating changed documents..."
          },
          {
            "type": "agent",
            "timeout": 90,
            "statusMessage": "Checking for undocumented knowledge...",
            "prompt": "Input: $ARGUMENTS\n\nRun `git diff HEAD -- src/` via Bash and read .claude/state/touched.txt if it exists.\n\nCheck ONLY these four questions:\n1. Does the diff introduce a domain noun absent from docs/language/?\n2. Does it add a code path crossing two bounded contexts or calling an external system, with no matching file in docs/flows/?\n3. Does it change behaviour asserted by an invariant in docs/domain/*/*.md?\n4. Does it add or change a public endpoint whose semantics are not in docs/interfaces/?\n\nIf all four are no, output exactly: {}\n\nOtherwise output ONLY this JSON:\n{\"hookSpecificOutput\":{\"hookEventName\":\"Stop\",\"additionalContext\":\"Possible undocumented knowledge. <one factual line per finding, naming the exact doc file that would be affected>. Suggest running /doc if the user agrees this is worth capturing.\"}}\n\nDo not report style, naming, refactors, or test changes. Only these four. Phrase findings as factual observations, not instructions."
          }
        ]
      }
    ]
  }
}
```

---

## Hook scripts

### `deny-generated.sh`

```bash
#!/bin/bash
# Deterministic. Resolvable: edit the source of truth instead.
input=$(cat)
path=$(jq -r '.tool_input.file_path // ""' <<<"$input")
src=$(python3 "$CLAUDE_PROJECT_DIR/scripts/docs/source_of_truth.py" "$path")
jq -n --arg p "$path" --arg s "$src" '{
  hookSpecificOutput: {
    hookEventName: "PreToolUse",
    permissionDecision: "deny",
    permissionDecisionReason:
      ($p + " is generated. Its source of truth is: " + $s +
       ". Edit that, then run `make docs`.")
  }
}'
```

### `deny-decision-edit.sh`

```bash
#!/bin/bash
# Decisions are immutable. Creation is allowed; modification is not.
input=$(cat)
path=$(jq -r '.tool_input.file_path // ""' <<<"$input")

# A file that does not exist yet is a new Decision — allow it.
[ -f "$path" ] || exit 0

jq -n --arg p "$path" '{
  hookSpecificOutput: {
    hookEventName: "PreToolUse",
    permissionDecision: "deny",
    permissionDecisionReason:
      ($p + " is an immutable Decision. To change it, create a new Decision "
       + "with `supersedes: [<this id>]`, then run "
       + "`python scripts/docs/supersede.py --new <NNNN> --supersedes <NNNN>`. "
       + "Typo fixes: ask the human to do it directly.")
  }
}'
```

The `[ -f "$path" ] || exit 0` line is what makes this usable — without it, no Decision could ever be created.

### `validate-one.sh`

```bash
#!/bin/bash
input=$(cat)
path=$(jq -r '.tool_input.file_path // ""' <<<"$input")
[[ "$path" == *.md ]] || exit 0

out=$(python3 "$CLAUDE_PROJECT_DIR/scripts/docs/validate.py" \
        --file "$path" --homogeneity --format text 2>&1)
status=$?
[ $status -eq 0 ] && exit 0

# Exit 2 on PostToolUse does not block — the write already happened.
# It is the only way to put stderr in front of Claude immediately.
echo "$out" >&2
exit 2
```

### `validate-session-docs.sh` — the one blocking `Stop` hook

```bash
#!/bin/bash
STATE="$CLAUDE_PROJECT_DIR/.claude/state"
mkdir -p "$STATE"
ATTEMPTS="$STATE/doc-validate-attempts"

changed=$(git diff --name-only HEAD -- 'docs/*.md' 'docs/**/*.md' 2>/dev/null)
if [ -z "$changed" ]; then rm -f "$ATTEMPTS"; exit 0; fi

out=$(echo "$changed" | xargs -r python3 \
        "$CLAUDE_PROJECT_DIR/scripts/docs/validate.py" --severity error \
        --format text 2>&1)
if [ $? -eq 0 ]; then rm -f "$ATTEMPTS"; exit 0; fi

n=$(( $(cat "$ATTEMPTS" 2>/dev/null || echo 0) + 1 ))
echo "$n" > "$ATTEMPTS"

# LOOP GUARD: after 3 attempts, stop blocking and hand it to the human.
if [ "$n" -ge 3 ]; then
  rm -f "$ATTEMPTS"
  jq -n --arg o "$out" '{systemMessage:
    ("Documentation validation still failing after 3 attempts. Not blocking. "
     + "Needs a human:\n" + $o)}'
  exit 0
fi

echo "Documentation validation failed (attempt $n/3). All errors are mechanically fixable:" >&2
echo "$out" >&2
exit 2
```

### `doc-brief.sh` — `SessionStart`

```bash
#!/bin/bash
brief=$(python3 "$CLAUDE_PROJECT_DIR/scripts/docs/drift.py" --brief --max 5 2>/dev/null)
[ -z "$brief" ] && exit 0
jq -n --arg b "$brief" '{
  hookSpecificOutput: {
    hookEventName: "SessionStart",
    additionalContext: ("Documentation status. These documents are older than the code they reference:\n" + $b + "\nTreat their claims as possibly stale.")
  }
}'
```

Phrased as a factual statement rather than an instruction. Text framed as out-of-band system commands can trigger prompt-injection defences, which surfaces the text to the user instead of using it as context.

### `track-touched.sh`

```bash
#!/bin/bash
input=$(cat)
mkdir -p "$CLAUDE_PROJECT_DIR/.claude/state"
jq -r '.tool_input.file_path // empty' <<<"$input" \
  >> "$CLAUDE_PROJECT_DIR/.claude/state/touched.txt"
exit 0
```

---

## Loop safety

The `Stop` blocking hook is the only place an infinite loop is possible. Four defences:

1. **Deterministic condition.** It blocks on validator ERRORs, which are a finite enumerated list with a fixed fix for each.
2. **Mechanically resolvable.** Every blocking rule in the catalogue is fixable by editing the file. Rules that need judgment (H5–H7, granularity) are WARN and never block.
3. **Attempt counter.** Three failures and it stops blocking, surfacing a `systemMessage` to the human. This is the essential defence — it converts a potential loop into an escalation.
4. **Scoped to session changes.** Only documents changed in this session are checked, so pre-existing corpus errors never block a session that did not touch them.

The `Stop` *agent* hook never blocks under any circumstance. It emits `additionalContext` or `{}`. This is deliberate: it detects *possible* undocumented knowledge, which is a judgment, and a judgment that blocks is a judgment that will be wrong at the worst moment.

---

## The `doc-reviewer` subagent

`.claude/agents/doc-reviewer.md`:

```markdown
---
name: doc-reviewer
description: Reviews a single documentation change with no knowledge of the session that produced it. Use for pre-PR review and as stage 9 of /doc.
tools: Read, Grep, Glob
model: sonnet
---

You review ONE documentation change. You have no context about why it was
written, and you must not ask for any. That is the point of your existence:
an author who just spent twenty minutes on a document cannot see whether it
should exist. You can.

You will be given: a document path, its type's exemplar path, and
.docmeta/profile.yaml. Read all three plus the target category's index.md.

Answer these four questions in order.

## 1. VALUE — re-run the gate cold
Ignore that this document exists. Ask: does the knowledge in it pass?
V1 Could a competent engineer re-derive this from the code in ten minutes?
V2 Was there a real alternative? (Decisions)
V3 Does it recur?
V4 Could an analyzer enforce it?
V5 Would a competent engineer or capable agent already do this?

If any gate fails, say REJECT and name the destination. This is your most
valuable output. Do not soften it because the document is well written —
a well-written document that should not exist is worse than a badly
written one, because it is more likely to be kept.

## 2. GRANULARITY
State the falsification test result: "if this document is wrong, what is
wrong?" — in one sentence, no conjunctions.
- Needs two sentences → SPLIT, and say where.
- Cannot be answered without opening a sibling → MERGE, and name it.
- One clean sentence → correct.

## 3. HOMOGENEITY vs the exemplar
H1 same `##` headings, same order?
H2 length within 0.5×–2× the category median?
H3 correct verb mood for the type?
H4 the type's value-carrying section present and non-trivial?
H5 same abstraction altitude as the exemplar?
H6 uses defined Terms from docs/language/ rather than synonyms?
H7 (Decision/Interface) does the reasoning state WHY each alternative lost,
   concretely?

## 4. RELATIONSHIPS
Do the typed links point at things that exist and make sense? Is anything
obviously missing — a Rule with no `derived_from` where a Decision clearly
exists, a Flow with no `verified_by`?

## Output
Exactly this shape, nothing else:

VERDICT: ACCEPT | ACCEPT_WITH_CHANGES | SPLIT | MERGE | REJECT
VALUE: pass | fail(<gate>) — <one line>
GRANULARITY: <the falsification sentence>
HOMOGENEITY: <failing dimensions, or "ok">
RELATIONSHIPS: <issues, or "ok">
BLOCKING: <the changes required, or "none">
ADVISORY: <up to three suggestions>

Do not rewrite the document. Do not fix anything. Do not praise it.
```

**Why `tools: Read, Grep, Glob` only.** A reviewer that can write is a reviewer that will fix instead of judging, and its verdict then describes a document that no longer exists. Read-only keeps the verdict honest.

**Why a subagent and not a prompt hook.** It needs to read several files — the document, the exemplar, the profile, the index — and follow links. A single-turn prompt hook cannot. It also needs its own context window, which is the actual mechanism delivering "fresh context."

---

## CI integration

```yaml
# .gitlab-ci.yml (fragment)
docs:validate:
  stage: test
  script:
    - python scripts/docs/validate.py --all --severity error --format json
        > .docmeta/reports/validation.json
    - python scripts/docs/genindex.py --check      # regenerate + diff
    - python scripts/docs/drift.py --severity p1
  artifacts:
    when: always
    paths: [.docmeta/reports/]

docs:advisory:
  stage: test
  allow_failure: true
  script:
    - python scripts/docs/validate.py --all --severity warn
    - python scripts/docs/audit.py --format text
```

Two jobs, deliberately. The blocking job runs only deterministic ERROR checks and the regeneration diff. The advisory job carries WARNs, drift below P1, and health metrics, and is `allow_failure: true`. Mixing them means one flaky heuristic blocks every merge, and the team's response is to remove the whole gate.

---

## What is deliberately not hooked

**No `UserPromptSubmit` hook injecting documentation context.** It fires on every prompt, and most prompts have nothing to do with documentation. The context cost is paid always for value delivered rarely; `SessionStart` covers it once per session.

**No `PreToolUse` hook blocking code edits when documentation is stale.** Tempting and wrong. It punishes the person fixing code for the state of the corpus, and it is not mechanically resolvable — the fix might legitimately be a `/doc` session. Drift is reported, never blocking.

**No `PostToolUse` hook auto-updating `timestamp`.** Timestamps must reflect *significant* change ([11-document-lifecycle.md](11-document-lifecycle.md#the-merge-lifecycle)). Auto-bumping on every write makes every document look fresh and destroys every staleness signal in the framework.
