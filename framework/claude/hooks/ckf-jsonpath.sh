#!/usr/bin/env bash
# Read a dotted key out of the JSON on stdin.
#
# jq is not installed everywhere, and a hook that fails on a missing dependency
# is worse than no hook: it becomes the reason someone disables all of them.
#
# The program is passed with -c rather than a heredoc, because a heredoc would
# become python's stdin and the JSON would never arrive.
set -uo pipefail
exec python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for key in sys.argv[1].split("."):
    if not isinstance(data, dict):
        sys.exit(0)
    data = data.get(key)
    if data is None:
        sys.exit(0)
print(data if isinstance(data, str) else json.dumps(data))
' "$1"
