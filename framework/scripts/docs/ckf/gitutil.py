"""Git access, degrading cleanly when git is unavailable.

Immutability (V329) and drift both depend on git. Neither may crash a
repository that is not a git checkout, so every helper returns a neutral
value and :attr:`Git.available` records whether the answers mean anything.
"""

from __future__ import annotations

import datetime as _dt
import os
import subprocess
from typing import Dict, List, Optional


class Git:
    def __init__(self, repo_root: str):
        self.repo_root = repo_root
        self.available = self._check()
        self._head_cache: Dict[str, Optional[str]] = {}
        self._date_cache: Dict[str, Optional[_dt.datetime]] = {}
        self._staged: Optional[List[str]] = None

    def _check(self) -> bool:
        try:
            result = subprocess.run(
                ["git", "rev-parse", "--is-inside-work-tree"],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return result.returncode == 0 and result.stdout.strip() == "true"

    def _run(self, args: List[str], timeout: int = 20) -> Optional[str]:
        if not self.available:
            return None
        try:
            result = subprocess.run(
                ["git"] + args,
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if result.returncode != 0:
            return None
        return result.stdout

    # -- content -----------------------------------------------------------

    def exists_at_head(self, rel_path: str) -> bool:
        return self.show_at_head(rel_path) is not None

    def show_at_head(self, rel_path: str) -> Optional[str]:
        """File content at HEAD, or ``None`` if it is not tracked there."""
        if rel_path in self._head_cache:
            return self._head_cache[rel_path]
        output = self._run(["show", f"HEAD:{rel_path}"])
        self._head_cache[rel_path] = output
        return output

    # -- history -----------------------------------------------------------

    def last_commit_date(self, rel_path: str) -> Optional[_dt.datetime]:
        """Author date of the newest commit touching ``rel_path``."""
        if rel_path in self._date_cache:
            return self._date_cache[rel_path]
        output = self._run(["log", "-1", "--format=%aI", "--", rel_path])
        parsed: Optional[_dt.datetime] = None
        if output and output.strip():
            parsed = parse_iso(output.strip())
        self._date_cache[rel_path] = parsed
        return parsed

    def last_commit_author(self, rel_path: str) -> Optional[str]:
        output = self._run(["log", "-1", "--format=%an", "--", rel_path])
        return output.strip() if output and output.strip() else None

    def newest_commit_date(self, rel_paths: List[str]) -> Optional[_dt.datetime]:
        newest: Optional[_dt.datetime] = None
        for rel_path in rel_paths:
            date = self.last_commit_date(rel_path)
            if date and (newest is None or date > newest):
                newest = date
        return newest

    # -- working tree ------------------------------------------------------

    def staged_files(self) -> List[str]:
        if self._staged is None:
            output = self._run(["diff", "--cached", "--name-only"]) or ""
            self._staged = [line.strip() for line in output.splitlines() if line.strip()]
        return self._staged

    def changed_files(self, ref: str = "HEAD") -> List[str]:
        output = self._run(["diff", "--name-only", ref]) or ""
        return [line.strip() for line in output.splitlines() if line.strip()]

    def added_files(self, ref: str = "HEAD") -> List[str]:
        output = self._run(["diff", "--name-only", "--diff-filter=A", ref]) or ""
        return [line.strip() for line in output.splitlines() if line.strip()]

    def untracked_files(self) -> List[str]:
        output = self._run(["ls-files", "--others", "--exclude-standard"]) or ""
        return [line.strip() for line in output.splitlines() if line.strip()]


# --------------------------------------------------------------------------
# dates
# --------------------------------------------------------------------------

def parse_iso(value: str) -> Optional[_dt.datetime]:
    """Parse an ISO 8601 timestamp, tolerating ``Z`` and naive forms."""
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = _dt.datetime.fromisoformat(text)
    except ValueError:
        for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d"):
            try:
                parsed = _dt.datetime.strptime(text, pattern)
                break
            except ValueError:
                continue
        else:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_dt.timezone.utc)
    return parsed


def now_utc() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def days_between(earlier: _dt.datetime, later: Optional[_dt.datetime] = None) -> int:
    return int(((later or now_utc()) - earlier).total_seconds() // 86400)


def iso_now() -> str:
    return now_utc().replace(microsecond=0).isoformat().replace("+00:00", "Z")


def repo_relative(repo_root: str, path: str) -> str:
    return os.path.relpath(os.path.abspath(path), repo_root).replace(os.sep, "/")
