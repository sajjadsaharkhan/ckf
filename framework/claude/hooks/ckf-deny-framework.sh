#!/usr/bin/env bash
# CKF PreToolUse — deny agent writes to the framework definition.
#
# profile.yaml being human-only is load-bearing. An agent that can edit the
# profile can lower any standard it finds inconvenient, and it will, because
# that is a locally optimal way to make a failing check pass.
set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
input=$(cat)

path=$(printf '%s' "$input" | "$ROOT/.claude/hooks/ckf-jsonpath.sh" tool_input.file_path)
[ -z "$path" ] && exit 0

reason="$path defines the documentation framework and is human-owned. If a standard here is wrong, say so and explain why — do not change it. Changing the profile is a framework change and requires a migration in .docmeta/migrations/."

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
