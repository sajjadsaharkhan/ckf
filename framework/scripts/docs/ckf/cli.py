"""Shared CLI plumbing for every CKF entry point."""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional

# Allow the entry-point scripts to be run directly from anywhere.
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from ckf.profile import Profile, ProfileError, find_repo_root, load_profile  # noqa: E402

EXIT_OK = 0
EXIT_VIOLATIONS = 1
EXIT_TOOL_ERROR = 2


def add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--profile",
        default=None,
        help="path to profile.yaml (default: nearest .docmeta/profile.yaml)",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="repository root (default: inferred from the profile location)",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="output format",
    )


def resolve_profile(args) -> Profile:
    """Load the profile, exiting with code 2 on a tooling failure.

    CI must be able to tell a violation (1) from a broken validator (2). A
    broken validator that silently passes is worse than no validator.
    """
    try:
        return load_profile(getattr(args, "profile", None), getattr(args, "repo_root", None))
    except ProfileError as exc:
        fail(str(exc))
    raise SystemExit(EXIT_TOOL_ERROR)  # pragma: no cover - fail() exits


def check_profile_integrity(profile: Profile, strict: bool = True) -> None:
    problems = profile.self_check()
    if not problems:
        return
    sys.stderr.write(f"profile {profile.path} has structural problems:\n")
    for problem in problems:
        sys.stderr.write(f"  - {problem}\n")
    if strict:
        sys.stderr.write(
            "\nRefusing to run against a malformed profile: checks would be silently "
            "disabled.\n"
        )
        raise SystemExit(EXIT_TOOL_ERROR)


def fail(message: str, code: int = EXIT_TOOL_ERROR) -> None:
    sys.stderr.write(f"ckf: {message}\n")
    raise SystemExit(code)


def expand_paths(profile: Profile, entries: Optional[List[str]]) -> List[str]:
    """Expand file and directory arguments into a list of markdown files."""
    if not entries:
        return []
    out: List[str] = []
    for entry in entries:
        path = entry if os.path.isabs(entry) else os.path.join(os.getcwd(), entry)
        path = os.path.normpath(path)
        if os.path.isdir(path):
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = [name for name in dirnames if not name.startswith(".")]
                for filename in sorted(filenames):
                    if filename.endswith(".md"):
                        out.append(os.path.join(dirpath, filename))
        elif path.endswith(".md"):
            out.append(path)
    return out


def write_report(path: Optional[str], content: str) -> None:
    if not path:
        return
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
        if not content.endswith("\n"):
            handle.write("\n")


def relative_to_repo(profile: Profile, path: str) -> str:
    return os.path.relpath(os.path.abspath(path), profile.repo_root).replace(os.sep, "/")
