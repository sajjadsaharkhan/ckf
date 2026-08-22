#!/usr/bin/env bash
# CKF bootstrap — install the Curated Knowledge Framework into a repository.
#
#   ./bootstrap.sh /path/to/repo              detect, show the plan, ask
#   ./bootstrap.sh /path/to/repo --yes        accept every detected default
#   ./bootstrap.sh /path/to/repo --dry-run    print the plan and write nothing
#   ./bootstrap.sh /path/to/repo --phase 1    only the bundle, profile, validator, CI
#   ./bootstrap.sh /path/to/repo --upgrade    refresh CKF-owned files, keep local edits
#   ./bootstrap.sh --help
#
# Requires python3 (3.9+). Nothing else — no pip install, no network.
set -euo pipefail

CKF_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done

if [ -z "${PYTHON:-}" ]; then
  echo "ckf: python3 is required and was not found on PATH." >&2
  echo "     CKF's runtime is stdlib-only, so any python3 >= 3.9 will do." >&2
  exit 2
fi

version_ok=$("$PYTHON" -c 'import sys; print(1 if sys.version_info >= (3, 9) else 0)')
if [ "$version_ok" != "1" ]; then
  echo "ckf: python 3.9 or newer is required. Found: $("$PYTHON" --version 2>&1)" >&2
  exit 2
fi

exec "$PYTHON" "$CKF_HOME/install/installer.py" "$@"
