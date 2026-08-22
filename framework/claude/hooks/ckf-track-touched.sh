#!/usr/bin/env bash
# CKF PostToolUse — record which source files this session touched.
#
# Pure bookkeeping, deliberately silent. Interrupting an agent mid-implementation
# with "by the way, a document is stale" derails the task for information that is
# not actionable in that moment. Surfaced at Stop instead.
set -uo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
input=$(cat)
mkdir -p "$ROOT/.claude/state"
path=$(printf '%s' "$input" | "$ROOT/.claude/hooks/ckf-jsonpath.sh" tool_input.file_path)
[ -n "$path" ] && echo "$path" >> "$ROOT/.claude/state/ckf-touched.txt"
exit 0
