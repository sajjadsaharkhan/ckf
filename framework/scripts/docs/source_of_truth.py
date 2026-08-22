#!/usr/bin/env python3
"""Answer "what produces this file?" — used by the write-protection hook.

A denial that only says "no" produces an agent that tries three variations.
A denial that says "here instead" produces an agent that does the right
thing, so the deny hook needs this answer to turn a block into a redirect.

    python scripts/docs/source_of_truth.py docs/generated/graph.md
    -> scripts/docs/genindex.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ckf.profile import ProfileError, load_profile  # noqa: E402


def source_for(path: str) -> str:
    try:
        profile = load_profile()
    except ProfileError:
        return "an unknown generator (no CKF profile found)"

    absolute = os.path.abspath(path)
    try:
        rel = os.path.relpath(absolute, profile.bundle_root).replace(os.sep, "/")
    except ValueError:
        return "an unknown generator"

    declared = profile.source_of_truth(rel)
    if declared:
        return declared

    basename = os.path.basename(rel)
    if basename in ("index.md", "log.md") or rel.startswith("generated/"):
        return "scripts/docs/genindex.py"

    config = profile.type_config(profile.type_for_path(rel))
    if config is not None and config.immutable_body:
        return (
            f"nothing — this is an immutable {config.name}. Create a superseding document "
            "and run scripts/docs/supersede.py"
        )
    return "an unknown generator"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.stderr.write("usage: source_of_truth.py <path>\n")
        sys.exit(2)
    print(source_for(sys.argv[1]))
