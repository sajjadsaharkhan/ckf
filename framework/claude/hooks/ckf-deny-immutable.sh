#!/usr/bin/env bash
# CKF PreToolUse — deny modification of an immutable document.
#
# Creation is allowed; modification is not. The `[ -f ]` test below is what
# makes this usable at all — without it no new Decision could ever be written.
set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
input=$(cat)

path=$(printf '%s' "$input" | "$ROOT/.claude/hooks/ckf-jsonpath.sh" tool_input.file_path)
[ -z "$path" ] && exit 0

# A file that does not exist yet is a new document. Allow it.
[ -f "$path" ] || exit 0

id=$(sed -n 's/^id:[[:space:]]*//p' "$path" 2>/dev/null | head -1)
[ -z "$id" ] && id="<its id>"

reason="$path is an immutable record and must not be modified. To change it, create a NEW document with \`supersedes: [$id]\`, then run \`python scripts/docs/supersede.py --new <new-id> --supersedes $id\`. That script is the only permitted writer to this file's frontmatter. For a genuine typo, ask the human to edit it directly."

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
