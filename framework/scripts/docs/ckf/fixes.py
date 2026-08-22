"""Auto-fixes that are provably intent-preserving.

Nothing else is auto-fixable, ever. Adding a missing heading means
inventing content; adding a missing ``verified_by`` means guessing a test.
Both produce the plausible-but-wrong output that erodes trust in the whole
system, so ``--fix`` is restricted to formatting whose meaning cannot
change.

Fixes operate on the raw frontmatter *lines* rather than parsing and
re-serialising, so comments, quoting style, and list formatting survive
untouched.
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

from .document import Document, read_document
from .profile import Profile

#: Rules this module can resolve. Anything else is reported and left alone.
FIXABLE = ("V010", "V013", "V003", "V005", "V009", "V004")


class FixResult:
    def __init__(self, path: str):
        self.path = path
        self.applied: List[str] = []

    def record(self, rule_id: str) -> None:
        if rule_id not in self.applied:
            self.applied.append(rule_id)

    @property
    def changed(self) -> bool:
        return bool(self.applied)


def fix_document(doc: Document, profile: Profile, rules: Optional[List[str]] = None) -> FixResult:
    """Apply every safe fix to ``doc`` and write the file if anything changed."""
    wanted = set(rules or FIXABLE)
    result = FixResult(doc.rel_path)
    lines = list(doc.all_lines)

    if "V003" in wanted and doc.filename == "index.md" and not doc.is_bundle_root_index and doc.has_frontmatter:
        lines = lines[doc.frontmatter_end + 1:]
        while lines and not lines[0].strip():
            lines.pop(0)
        result.record("V003")
        _write(doc.path, lines)
        return result

    if doc.has_frontmatter and not doc.parse_error:
        block = list(doc.frontmatter_raw)
        changed = False

        if "V013" in wanted:
            block, did = _normalise_timestamp(block)
            changed = changed or did
            if did:
                result.record("V013")

        if "V004" in wanted and doc.is_bundle_root_index:
            block, did = _ensure_versions(block, profile)
            changed = changed or did
            if did:
                result.record("V004")

        if "V010" in wanted:
            block, did = _reorder(block, profile)
            changed = changed or did
            if did:
                result.record("V010")

        if changed:
            lines = (
                lines[: doc.frontmatter_start + 1]
                + block
                + lines[doc.frontmatter_end:]
            )

    if "V005" in wanted and doc.filename == "log.md":
        lines, did = _sort_log(lines)
        if did:
            result.record("V005")

    if "V009" in wanted:
        lines, did = _absolutise_links(lines, doc)
        if did:
            result.record("V009")

    if result.changed:
        _write(doc.path, lines)
    return result


def _write(path: str, lines: List[str]) -> None:
    text = "\n".join(lines)
    if not text.endswith("\n"):
        text += "\n"
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


# --------------------------------------------------------------------------
# individual fixes
# --------------------------------------------------------------------------

def _spans(block: List[str]) -> "List[Tuple[str, int, int]]":
    spans: List[Tuple[str, int, int]] = []
    current: Optional[str] = None
    start = 0
    for index, line in enumerate(block):
        if line and not line.startswith((" ", "\t")):
            match = re.match(r"^([A-Za-z_][\w.-]*)\s*:", line)
            if match:
                if current is not None:
                    spans.append((current, start, index))
                current = match.group(1)
                start = index
    if current is not None:
        spans.append((current, start, len(block)))
    return spans


def _reorder(block: List[str], profile: Profile) -> Tuple[List[str], bool]:
    spans = _spans(block)
    if not spans:
        return block, False
    keys = [key for key, _, _ in spans]

    order = {key: index for index, key in enumerate(profile.field_order)}
    unknown_base = len(order)
    ranked = sorted(
        range(len(spans)),
        key=lambda index: (order.get(keys[index], unknown_base + index), index),
    )
    if ranked == list(range(len(spans))):
        return block, False

    leading = block[: spans[0][1]]
    rebuilt: List[str] = list(leading)
    for index in ranked:
        _, start, end = spans[index]
        rebuilt.extend(block[start:end])
    return rebuilt, True


_TIMESTAMP_LINE_RE = re.compile(r"^(timestamp\s*:\s*)(.+?)\s*$")


def _normalise_timestamp(block: List[str]) -> Tuple[List[str], bool]:
    import datetime as _dt

    from .gitutil import parse_iso

    out = list(block)
    changed = False
    for index, line in enumerate(out):
        match = _TIMESTAMP_LINE_RE.match(line)
        if not match:
            continue
        raw = match.group(2).strip().strip("'\"")
        if re.search(r"(?:Z|[+-]\d{2}:?\d{2})$", raw):
            continue
        parsed = parse_iso(raw)
        if parsed is None:
            continue
        # Normalise to UTC, never to the machine's local timezone. A fix that
        # depends on where it was run is not intent-preserving.
        canonical = parsed.astimezone(_dt.timezone.utc).replace(microsecond=0)
        text = canonical.isoformat().replace("+00:00", "Z")
        out[index] = f"{match.group(1)}{text}"
        changed = True
    return out, changed


def _ensure_versions(block: List[str], profile: Profile) -> Tuple[List[str], bool]:
    out = list(block)
    changed = False
    wanted = {
        "okf_version": f'"{profile.okf_version}"',
        "profile_version": f'"{profile.profile_version}"',
    }
    present = {key for key, _, _ in _spans(out)}
    for key, value in wanted.items():
        if key in present:
            for index, line in enumerate(out):
                match = re.match(rf"^({re.escape(key)}\s*:\s*)(.+?)\s*$", line)
                if match and match.group(2).strip().strip("'\"") != value.strip('"'):
                    out[index] = f"{match.group(1)}{value}"
                    changed = True
        else:
            out.append(f"{key}: {value}")
            changed = True
    return out, changed


_DATE_HEADING_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$")


def _sort_log(lines: List[str]) -> Tuple[List[str], bool]:
    blocks: List[Tuple[str, List[str]]] = []
    preamble: List[str] = []
    current_key: Optional[str] = None
    current: List[str] = []

    for line in lines:
        match = _DATE_HEADING_RE.match(line.strip())
        if match:
            if current_key is not None:
                blocks.append((current_key, current))
            current_key = match.group(1)
            current = [line]
        elif current_key is None:
            preamble.append(line)
        else:
            current.append(line)
    if current_key is not None:
        blocks.append((current_key, current))

    if len(blocks) < 2:
        return lines, False
    ordered = sorted(blocks, key=lambda item: item[0], reverse=True)
    if [key for key, _ in ordered] == [key for key, _ in blocks]:
        return lines, False

    rebuilt = list(preamble)
    for _, body in ordered:
        rebuilt.extend(body)
    return rebuilt, True


_INLINE_LINK_RE = re.compile(r"(?<!\!)\[(?P<text>[^\]]*)\]\((?P<target>[^)\s]+\.md(?:#[^)\s]*)?)\)")


def _absolutise_links(lines: List[str], doc: Document) -> Tuple[List[str], bool]:
    base = os.path.dirname(doc.rel_path)
    changed = False
    out: List[str] = []
    in_fence = False
    for line in lines:
        if line.strip().startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue

        def replace(match):
            nonlocal changed
            target = match.group("target")
            if target.startswith(("/", "http://", "https://", "mailto:")):
                return match.group(0)
            path, _, anchor = target.partition("#")
            resolved = os.path.normpath(os.path.join(base, path)).replace(os.sep, "/")
            if resolved.startswith(".."):
                return match.group(0)
            changed = True
            suffix = f"#{anchor}" if anchor else ""
            return f"[{match.group('text')}](/{resolved}{suffix})"

        out.append(_INLINE_LINK_RE.sub(replace, line))
    return out, changed


def fix_paths(paths: List[str], profile: Profile, rules: Optional[List[str]] = None) -> List[FixResult]:
    results: List[FixResult] = []
    for path in paths:
        if not os.path.isfile(path):
            continue
        doc = read_document(path, profile.bundle_root)
        result = fix_document(doc, profile, rules)
        if result.changed:
            results.append(result)
    return results
