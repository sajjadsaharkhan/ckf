#!/usr/bin/env bash
# CKF PreToolUse — deny writes to generated and index files.
#
# Deterministic path match, and resolvable by editing the source instead, which
# is what makes it safe to block on. The denial NAMES the source of truth: a
# denial that only says "no" produces an agent that tries three variations,
# while one that says "here instead" produces an agent that does the right thing.
set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
input=$(cat)

path=$(printf '%s' "$input" | "$ROOT/.claude/hooks/ckf-jsonpath.sh" tool_input.file_path)
[ -z "$path" ] && exit 0

src=$(python3 "$ROOT/scripts/docs/source_of_truth.py" "$path" 2>/dev/null \
      || echo "scripts/docs/genindex.py")

reason="$path is generated. Its source of truth is: $src. Edit that, then run \`python scripts/docs/genindex.py --write\` (or \`make docs\`). Do not try a different tool or a different path — the file is regenerated and diffed in CI, so any hand edit fails the build."

python3 - "$reason" <<'PY'
import json, sys
print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": sys.argv[1],
    }
}))
PY
exit 0
