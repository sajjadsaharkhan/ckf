#!/usr/bin/env bash
# CKF PostToolUse — validate the document that was just written.
#
# Never blocks: the write already happened. Exit 2 is the only way to put the
# validator's output in front of the agent immediately, which is the point —
# feedback at the moment of writing is worth far more than feedback at commit.
set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
input=$(cat)

path=$(printf '%s' "$input" | "$ROOT/.claude/hooks/ckf-jsonpath.sh" tool_input.file_path)
[ -z "$path" ] && exit 0
case "$path" in *.md) ;; *) exit 0 ;; esac
[ -f "$path" ] || exit 0

out=$(python3 "$ROOT/scripts/docs/validate.py" --file "$path" --homogeneity \
        --severity error --format text 2>&1)
status=$?

[ "$status" -eq 0 ] && exit 0
if [ "$status" -eq 2 ]; then
  echo "CKF validator could not run (exit 2). This is a tooling problem, not a document problem:" >&2
  echo "$out" >&2
  exit 2
fi

echo "CKF validation failed for $path. Every ERROR below carries a stated fix — apply it rather than guessing:" >&2
echo "$out" >&2
exit 2
