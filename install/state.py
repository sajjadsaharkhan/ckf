"""Install state, so that re-running bootstrap upgrades instead of clobbering.

``.docmeta/.ckf-install.json`` records the framework version, the choices made
at install time, and a hash of every file CKF wrote. On a later run the
installer can tell three cases apart:

* **unchanged** since CKF wrote it — safe to replace with the new version
* **locally modified** — never overwritten silently; reported, and written
  beside the original as ``.ckf-new`` so the diff is available
* **absent** — newly added by this version of CKF

Without this, "upgrade" means "lose local edits", and the framework becomes
something people install once and never update.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, List, Optional

STATE_RELPATH = os.path.join(".docmeta", ".ckf-install.json")


def file_hash(path: str) -> Optional[str]:
    try:
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return None


class InstallState:
    def __init__(self, root: str, data: Optional[Dict[str, Any]] = None):
        self.root = root
        self.data: Dict[str, Any] = data or {}
        self.data.setdefault("files", {})
        self.data.setdefault("phases", [])
        self.data.setdefault("config", {})

    # -- accessors ---------------------------------------------------------

    @property
    def version(self) -> Optional[str]:
        return self.data.get("ckf_version")

    @property
    def installed_phases(self) -> List[int]:
        return sorted(int(phase) for phase in self.data.get("phases", []))

    @property
    def config(self) -> Dict[str, Any]:
        return dict(self.data.get("config", {}))

    def recorded_hash(self, target: str) -> Optional[str]:
        entry = self.data["files"].get(target)
        return entry.get("sha256") if isinstance(entry, dict) else None

    def status(self, target: str) -> str:
        """One of: absent, unchanged, modified, untracked."""
        full = os.path.join(self.root, target)
        if not os.path.exists(full):
            return "absent"
        recorded = self.recorded_hash(target)
        if recorded is None:
            return "untracked"
        return "unchanged" if file_hash(full) == recorded else "modified"

    # -- mutation ----------------------------------------------------------

    def record(self, target: str, kind: str = "copy") -> None:
        full = os.path.join(self.root, target)
        digest = file_hash(full)
        if digest is None:
            return
        self.data["files"][target] = {"sha256": digest, "kind": kind}

    def forget(self, target: str) -> None:
        self.data["files"].pop(target, None)

    def set_version(self, version: str) -> None:
        self.data["ckf_version"] = version

    def add_phases(self, phases: List[int]) -> None:
        current = set(self.data.get("phases", []))
        current.update(int(p) for p in phases)
        self.data["phases"] = sorted(current)

    def set_config(self, config: Dict[str, Any]) -> None:
        merged = dict(self.data.get("config", {}))
        merged.update(config)
        self.data["config"] = merged

    def note_history(self, action: str, version: str, timestamp: str) -> None:
        history = self.data.setdefault("history", [])
        history.append({"action": action, "version": version, "at": timestamp})

    # -- persistence -------------------------------------------------------

    def save(self) -> None:
        path = os.path.join(self.root, STATE_RELPATH)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(self.data, handle, indent=2, sort_keys=True)
            handle.write("\n")


def load(root: str) -> InstallState:
    path = os.path.join(root, STATE_RELPATH)
    if not os.path.isfile(path):
        return InstallState(root)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return InstallState(root, json.load(handle))
    except (OSError, ValueError):
        return InstallState(root)
