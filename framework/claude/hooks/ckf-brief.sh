#!/usr/bin/env bash
# CKF SessionStart — inject a factual documentation status note.
#
# Phrased as an observation, not an instruction. Text framed as an out-of-band
# system command can trip prompt-injection defences, which surfaces it to the
# user instead of using it as context.
set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
[ -f "$ROOT/.docmeta/profile.yaml" ] || exit 0

brief=$(python3 "$ROOT/scripts/docs/drift.py" --severity p2 --brief --max 5 2>/dev/null)
[ -z "$brief" ] && exit 0

python3 - "$brief" <<'PY'
import json, sys
print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": (
            "Documentation status from CKF. The following documents are older than "
            "the code or contracts they describe, so their claims may no longer hold:\n"
            + sys.argv[1]
            + "\nThis is background context. Do not act on it unless the current task "
              "touches these documents."
        ),
    }
}))
PY
exit 0
