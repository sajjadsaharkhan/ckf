"""Violations, severities, and output formatting.

Every violation carries a ``fix`` string. This is load-bearing rather than
decorative: a coding agent acts on it, and it is the reason a blocking hook
is safe. A violation whose fix cannot be stated must not be an ERROR.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, Iterable, List, Optional

ERROR = "error"
WARN = "warn"
INFO = "info"

SEVERITY_ORDER = {ERROR: 3, WARN: 2, INFO: 1}

_COLOURS = {
    ERROR: "\033[31m",
    WARN: "\033[33m",
    INFO: "\033[36m",
}
_RESET = "\033[0m"
_DIM = "\033[2m"
_BOLD = "\033[1m"


def colour_enabled(stream=None) -> bool:
    if os.environ.get("NO_COLOR") is not None:
        return False
    if os.environ.get("CKF_COLOR") == "always":
        return True
    stream = stream or sys.stdout
    return hasattr(stream, "isatty") and stream.isatty()


class Violation:
    __slots__ = ("rule", "severity", "path", "line", "message", "fix", "auto_fixable", "extra")

    def __init__(
        self,
        rule: str,
        severity: str,
        path: str,
        message: str,
        fix: str = "",
        line: Optional[int] = None,
        auto_fixable: bool = False,
        **extra: Any,
    ):
        self.rule = rule
        self.severity = severity
        self.path = path
        self.line = line
        self.message = message
        self.fix = fix
        self.auto_fixable = auto_fixable
        self.extra = extra

    @property
    def key(self):
        """Identity used for baseline suppression — stable across line shifts."""
        return (self.path, self.rule, self.message)

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "rule": self.rule,
            "severity": self.severity,
            "path": self.path,
            "line": self.line,
            "message": self.message,
            "fix": self.fix,
            "auto_fixable": self.auto_fixable,
        }
        payload.update(self.extra)
        return payload

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Violation {self.rule} {self.severity} {self.path}:{self.line}>"


class Report:
    def __init__(self, profile_version: str = "", okf_version: str = ""):
        self.profile_version = profile_version
        self.okf_version = okf_version
        self.violations: List[Violation] = []
        self.document_count = 0
        self.suppressed = 0
        self.notes: List[str] = []

    def add(self, violation: Optional[Violation]) -> None:
        if violation is not None:
            self.violations.append(violation)

    def extend(self, violations: Iterable[Optional[Violation]]) -> None:
        for violation in violations:
            self.add(violation)

    def note(self, text: str) -> None:
        self.notes.append(text)

    def at_least(self, severity: str) -> List[Violation]:
        floor = SEVERITY_ORDER.get(severity, 1)
        return [v for v in self.violations if SEVERITY_ORDER.get(v.severity, 0) >= floor]

    def counts(self) -> Dict[str, int]:
        counts = {ERROR: 0, WARN: 0, INFO: 0}
        for violation in self.violations:
            counts[violation.severity] = counts.get(violation.severity, 0) + 1
        return counts

    def has(self, severity: str) -> bool:
        return any(v.severity == severity for v in self.violations)

    def sorted(self) -> List[Violation]:
        return sorted(
            self.violations,
            key=lambda v: (
                -SEVERITY_ORDER.get(v.severity, 0),
                v.path,
                v.line if v.line is not None else 0,
                v.rule,
            ),
        )

    # -- rendering ---------------------------------------------------------

    def to_json(self, severity: str = INFO) -> str:
        selected = [v for v in self.sorted() if SEVERITY_ORDER.get(v.severity, 0) >= SEVERITY_ORDER.get(severity, 1)]
        return json.dumps(
            {
                "profile_version": self.profile_version,
                "okf_version": self.okf_version,
                "documents": self.document_count,
                "suppressed_by_baseline": self.suppressed,
                "violations": [v.to_dict() for v in selected],
                "summary": self.counts(),
                "notes": self.notes,
            },
            indent=2,
        )

    def to_text(self, severity: str = INFO, colour: Optional[bool] = None) -> str:
        use_colour = colour_enabled() if colour is None else colour
        floor = SEVERITY_ORDER.get(severity, 1)
        selected = [v for v in self.sorted() if SEVERITY_ORDER.get(v.severity, 0) >= floor]

        lines: List[str] = []
        current_path = None
        for violation in selected:
            if violation.path != current_path:
                current_path = violation.path
                header = current_path or "(corpus)"
                lines.append(_paint(header, _BOLD, use_colour))
            location = f":{violation.line}" if violation.line else ""
            tag = _paint(violation.severity.upper().ljust(5), _COLOURS.get(violation.severity, ""), use_colour)
            lines.append(f"  {tag} {violation.rule}{location}  {violation.message}")
            if violation.fix:
                lines.append(_paint(f"        fix: {violation.fix}", _DIM, use_colour))

        counts = self.counts()
        summary = (
            f"{self.document_count} document(s) · "
            f"{counts[ERROR]} error, {counts[WARN]} warn, {counts[INFO]} info"
        )
        if self.suppressed:
            summary += f" · {self.suppressed} suppressed by baseline"
        lines.append("")
        lines.append(summary)
        for note in self.notes:
            lines.append(_paint(f"note: {note}", _DIM, use_colour))
        return "\n".join(lines)

    def render(self, fmt: str = "text", severity: str = INFO) -> str:
        return self.to_json(severity) if fmt == "json" else self.to_text(severity)


def _paint(text: str, code: str, enabled: bool) -> str:
    return f"{code}{text}{_RESET}" if enabled and code else text


# --------------------------------------------------------------------------
# baseline
# --------------------------------------------------------------------------

def load_baseline(path: str) -> set:
    """Load a baseline file into a set of violation keys."""
    if not path or not os.path.isfile(path):
        return set()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return set()
    keys = set()
    for entry in data.get("violations", []):
        keys.add((entry.get("path"), entry.get("rule"), entry.get("message")))
    return keys
