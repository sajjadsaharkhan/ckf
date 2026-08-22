#!/usr/bin/env bash
# CKF Stop — validate every document changed in this session.
#
# The ONLY blocking hook, and the only place an infinite loop is possible. Four
# defences: the condition is deterministic; every blocking rule is mechanically
# fixable by editing the file; an attempt counter converts a potential loop into
# an escalation; and only documents changed in this session are checked, so a
# pre-existing corpus error never blocks a session that did not touch it.
set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
STATE="$ROOT/.claude/state"
ATTEMPTS="$STATE/ckf-validate-attempts"
MAX_ATTEMPTS=3
mkdir -p "$STATE"

BUNDLE=$(python3 - "$ROOT" <<'PY' 2>/dev/null || echo docs
import os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "scripts", "docs"))
try:
    from ckf.profile import load_profile
    print(load_profile().bundle_dir)
except Exception:
    print("docs")
PY
)

cd "$ROOT" || exit 0
changed=$(git diff --name-only HEAD -- "$BUNDLE" 2>/dev/null; \
          git ls-files --others --exclude-standard -- "$BUNDLE" 2>/dev/null)
changed=$(printf '%s\n' "$changed" | grep -E '\.md$' | sort -u)

if [ -z "$changed" ]; then
  rm -f "$ATTEMPTS"
  exit 0
fi

out=$(printf '%s\n' "$changed" | xargs -r python3 "$ROOT/scripts/docs/validate.py" \
        --severity error --format text 2>&1)
status=$?

if [ "$status" -eq 0 ]; then
  rm -f "$ATTEMPTS"
  exit 0
fi

n=$(( $(cat "$ATTEMPTS" 2>/dev/null || echo 0) + 1 ))
echo "$n" > "$ATTEMPTS"

# LOOP GUARD. After MAX_ATTEMPTS, stop blocking and hand it to the human. This
# is the essential defence: it converts a potential loop into an escalation.
if [ "$n" -ge "$MAX_ATTEMPTS" ]; then
  rm -f "$ATTEMPTS"
  python3 - "$out" <<'PY'
import json, sys
print(json.dumps({"systemMessage":
    "CKF documentation validation is still failing after 3 attempts. Not blocking "
    "any further — this needs a human:\n\n" + sys.argv[1]}))
PY
  exit 0
fi

echo "CKF documentation validation failed (attempt $n/$MAX_ATTEMPTS). Every error below is mechanically fixable and carries a stated fix:" >&2
echo "$out" >&2
exit 2
