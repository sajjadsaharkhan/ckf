"""The document model: frontmatter, body, headings, sections, fences, links.

Every rule in CKF reads a :class:`Document`. Parsing happens once per file
and is deliberately lossless about line positions so that violations can
point at a line number and ``--fix`` can rewrite frontmatter without
reserialising it.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import yamlcompat

FRONTMATTER_DELIM = "---"

RESERVED_FILENAMES = ("index.md", "log.md")


class Heading:
    __slots__ = ("level", "text", "line", "raw")

    def __init__(self, level: int, text: str, line: int, raw: str):
        self.level = level
        self.text = text
        self.line = line
        self.raw = raw

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Heading {'#' * self.level} {self.text!r} L{self.line}>"


class Section:
    """A heading and every body line up to the next heading of the same or higher level."""

    __slots__ = ("heading", "lines", "start_line", "end_line")

    def __init__(self, heading: Heading, lines: List[str], start_line: int, end_line: int):
        self.heading = heading
        self.lines = lines
        self.start_line = start_line
        self.end_line = end_line

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    @property
    def is_empty(self) -> bool:
        return not any(line.strip() for line in self.lines)

    def bullets(self) -> List[Tuple[int, str]]:
        """Top-level list items in this section, as ``(line_number, text)``."""
        out: List[Tuple[int, str]] = []
        for offset, line in enumerate(self.lines):
            stripped = line.strip()
            indent = len(line) - len(line.lstrip(" "))
            if indent > 3:
                continue
            match = re.match(r"^(?:[-*+]|\d+[.)])\s+(.*)$", stripped)
            if match:
                out.append((self.start_line + offset, match.group(1).strip()))
        return out

    def prose_lines(self) -> List[Tuple[int, str]]:
        """Non-empty lines that are not list items, headings, fences, or tables.

        A wrapped continuation of a list item is part of that item, not
        prose. Counting continuations would make every well-wrapped bullet
        look like smuggled rationale.
        """
        out: List[Tuple[int, str]] = []
        in_fence = False
        in_comment = False
        in_item = False
        for offset, line in enumerate(self.lines):
            stripped = line.strip()
            indent = len(line) - len(line.lstrip(" "))

            if in_comment:
                if "-->" in stripped:
                    in_comment = False
                continue
            if stripped.startswith("<!--"):
                if "-->" not in stripped:
                    in_comment = True
                continue
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            if not stripped:
                in_item = False
                continue
            if stripped.startswith("#"):
                in_item = False
                continue
            if re.match(r"^(?:[-*+]|\d+[.)])\s+", stripped) and indent <= 3:
                in_item = True
                continue
            if in_item and indent >= 2:
                continue
            if stripped.startswith("|") or re.match(r"^:?-{3,}", stripped):
                in_item = False
                continue
            in_item = False
            out.append((self.start_line + offset, stripped))
        return out

    def table_rows(self) -> List[str]:
        """Data rows of any pipe table in this section (header and rule excluded)."""
        rows: List[str] = []
        seen_separator = False
        for line in self.lines:
            stripped = line.strip()
            if not stripped.startswith("|"):
                seen_separator = False
                continue
            if re.match(r"^\|[\s:|-]+\|$", stripped):
                seen_separator = True
                continue
            if seen_separator and stripped.strip("| ").strip():
                rows.append(stripped)
        return rows


class Fence:
    __slots__ = ("language", "line", "content")

    def __init__(self, language: str, line: int, content: str):
        self.language = language
        self.line = line
        self.content = content


class Link:
    __slots__ = ("text", "target", "line")

    def __init__(self, text: str, target: str, line: int):
        self.text = text
        self.target = target
        self.line = line


class Document:
    """A parsed markdown file inside the bundle."""

    def __init__(self, path: str, bundle_root: str, text: str):
        self.path = path
        self.bundle_root = bundle_root
        self.text = text
        self.parse_error: Optional[str] = None

        self.rel_path = os.path.relpath(path, bundle_root).replace(os.sep, "/")
        self.filename = os.path.basename(path)
        self.dirname = os.path.dirname(self.rel_path).replace(os.sep, "/")
        self.concept_id = self.rel_path[:-3] if self.rel_path.endswith(".md") else self.rel_path
        self.is_reserved = self.filename in RESERVED_FILENAMES
        self.is_bundle_root_index = self.rel_path == "index.md"

        self.all_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

        (
            self.has_frontmatter,
            self.frontmatter_raw,
            self.frontmatter_start,
            self.frontmatter_end,
            self.body_start,
        ) = _split_frontmatter(self.all_lines)

        self.frontmatter: Dict[str, Any] = {}
        if self.has_frontmatter:
            try:
                parsed = yamlcompat.load("\n".join(self.frontmatter_raw))
                if parsed is None:
                    self.frontmatter = {}
                elif isinstance(parsed, dict):
                    self.frontmatter = parsed
                else:
                    self.parse_error = "frontmatter is not a mapping"
            except yamlcompat.YamlError as exc:
                self.parse_error = f"unparseable frontmatter: {exc}"

        self.body_lines = self.all_lines[self.body_start:]
        self.body = "\n".join(self.body_lines)

        self.headings: List[Heading] = []
        self.fences: List[Fence] = []
        self._scan_body()
        self.sections: List[Section] = _build_sections(self.headings, self.body_lines, self.body_start)
        self.links: List[Link] = _extract_links(self.body_lines, self.body_start, self.fences)

    # -- convenience accessors ---------------------------------------------

    @property
    def type(self) -> Optional[str]:
        value = self.frontmatter.get("type")
        return value if isinstance(value, str) and value.strip() else None

    @property
    def id(self) -> Optional[str]:
        value = self.frontmatter.get("id")
        return value if isinstance(value, str) and value.strip() else None

    @property
    def status(self) -> Optional[str]:
        value = self.frontmatter.get("status")
        return value if isinstance(value, str) else None

    @property
    def description(self) -> str:
        value = self.frontmatter.get("description")
        return value if isinstance(value, str) else ""

    @property
    def title(self) -> str:
        value = self.frontmatter.get("title")
        return value if isinstance(value, str) else ""

    def field(self, name: str, default: Any = None) -> Any:
        return self.frontmatter.get(name, default)

    def list_field(self, name: str) -> List[str]:
        """Return a frontmatter field normalised to a list of strings."""
        value = self.frontmatter.get(name)
        if value is None:
            return []
        if isinstance(value, str):
            return [value] if value.strip() else []
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value if item is not None and str(item).strip()]
        return [str(value)]

    def _scan_body(self) -> None:
        _scan(self)

    def headings_at(self, level: int) -> List[Heading]:
        return [heading for heading in self.headings if heading.level == level]

    def heading_texts(self, level: int = 2) -> List[str]:
        return [heading.text for heading in self.headings_at(level)]

    def section(self, title: str, level: int = 2) -> Optional[Section]:
        wanted = _normalise_heading(title)
        for section in self.sections:
            if section.heading.level == level and _normalise_heading(section.heading.text) == wanted:
                return section
        return None

    def subsections(self, parent_title: str, level: int = 3) -> List[Section]:
        parent = self.section(parent_title)
        if parent is None:
            return []
        return [
            section
            for section in self.sections
            if section.heading.level == level
            and parent.start_line <= section.heading.line <= parent.end_line
        ]

    def content_lines(self) -> List[str]:
        """Body lines with HTML comment blocks removed.

        Comments are not rendered and are not what a reader pays attention
        for, so they do not count toward a length band. This is what lets a
        reference exemplar carry its own teaching commentary without
        breaching the band it is meant to demonstrate.
        """
        out: List[str] = []
        in_comment = False
        for line in self.body_lines:
            if in_comment:
                if "-->" in line:
                    in_comment = False
                    remainder = line.split("-->", 1)[1]
                    if remainder.strip():
                        out.append(remainder)
                continue
            if "<!--" in line:
                before, _, rest = line.partition("<!--")
                if "-->" in rest:
                    after = rest.split("-->", 1)[1]
                    combined = (before + after)
                    if combined.strip():
                        out.append(combined)
                else:
                    in_comment = True
                    if before.strip():
                        out.append(before)
                continue
            out.append(line)
        return out

    def body_line_count(self) -> int:
        lines = self.content_lines()
        while lines and not lines[-1].strip():
            lines.pop()
        while lines and not lines[0].strip():
            lines.pop(0)
        return len(lines)

    def file_line_count(self) -> int:
        lines = list(self.all_lines)
        while lines and not lines[-1].strip():
            lines.pop()
        return len(lines)

    def length(self, mode: str = "body") -> int:
        return self.file_line_count() if mode == "file" else self.body_line_count()

    def body_without_fences(self) -> str:
        out: List[str] = []
        in_fence = False
        for line in self.body_lines:
            if line.strip().startswith("```") or line.strip().startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence:
                out.append(line)
        return "\n".join(out)

    def body_content(self) -> str:
        """Prose only: no code fences, no HTML comments.

        Content rules (forbidden patterns, required patterns, terminology)
        read this. A word inside an explanatory comment or a code sample is
        not the document making a claim.
        """
        out: List[str] = []
        in_fence = False
        for line in self.content_lines():
            if line.strip().startswith("```") or line.strip().startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence:
                out.append(line)
        return "\n".join(out)

    @property
    def is_generated(self) -> bool:
        return self.frontmatter.get("authored_by") == "generated"

    def frontmatter_key_order(self) -> List[str]:
        """Top-level frontmatter keys, in the order they appear in the file."""
        keys: List[str] = []
        for line in self.frontmatter_raw:
            if not line or line.startswith((" ", "\t", "#", "-")):
                continue
            match = re.match(r"^([A-Za-z_][\w.-]*)\s*:", line)
            if match:
                keys.append(match.group(1))
        return keys

    def frontmatter_spans(self) -> "Dict[str, Tuple[int, int]]":
        """Map each top-level key to its ``(start, end)`` slice of ``frontmatter_raw``."""
        spans: Dict[str, Tuple[int, int]] = {}
        current: Optional[str] = None
        start = 0
        for index, line in enumerate(self.frontmatter_raw):
            if line and not line.startswith((" ", "\t")):
                match = re.match(r"^([A-Za-z_][\w.-]*)\s*:", line)
                if match:
                    if current is not None:
                        spans[current] = (start, index)
                    current = match.group(1)
                    start = index
        if current is not None:
            spans[current] = (start, len(self.frontmatter_raw))
        return spans

    def frontmatter_line(self, key: str) -> int:
        """1-based file line number where ``key`` is declared, or the file start."""
        spans = self.frontmatter_spans()
        if key in spans:
            return self.frontmatter_start + spans[key][0] + 1
        return 1

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Document {self.rel_path} type={self.type}>"


# --------------------------------------------------------------------------
# parsing helpers
# --------------------------------------------------------------------------

def _split_frontmatter(lines: List[str]):
    """Return ``(present, raw_lines, start_index, end_index, body_start_index)``."""
    index = 0
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index >= len(lines) or lines[index].strip() != FRONTMATTER_DELIM:
        return False, [], 0, 0, 0

    start = index
    close = None
    for cursor in range(start + 1, len(lines)):
        if lines[cursor].strip() == FRONTMATTER_DELIM:
            close = cursor
            break
    if close is None:
        return False, [], 0, 0, 0

    body_start = close + 1
    while body_start < len(lines) and not lines[body_start].strip():
        body_start += 1
    return True, lines[start + 1:close], start, close, body_start


_FENCE_RE = re.compile(r"^(?P<marker>```+|~~~+)\s*(?P<lang>[A-Za-z0-9_+-]*)")


def _scan(document: "Document") -> None:
    in_fence = False
    fence_marker = ""
    fence_lang = ""
    fence_start = 0
    fence_buffer: List[str] = []

    for offset, line in enumerate(document.body_lines):
        lineno = document.body_start + offset + 1
        stripped = line.strip()
        match = _FENCE_RE.match(stripped)
        if match:
            marker = match.group("marker")
            if not in_fence:
                in_fence = True
                fence_marker = marker[0] * 3
                fence_lang = match.group("lang") or ""
                fence_start = lineno
                fence_buffer = []
                continue
            if stripped.startswith(fence_marker):
                in_fence = False
                document.fences.append(Fence(fence_lang, fence_start, "\n".join(fence_buffer)))
                continue
        if in_fence:
            fence_buffer.append(line)
            continue

        heading = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if heading:
            document.headings.append(
                Heading(len(heading.group(1)), heading.group(2).strip(), lineno, line)
            )

    if in_fence:
        document.fences.append(Fence(fence_lang, fence_start, "\n".join(fence_buffer)))


def _build_sections(headings: List[Heading], body_lines: List[str], body_start: int) -> List[Section]:
    sections: List[Section] = []
    for position, heading in enumerate(headings):
        start_offset = heading.line - body_start  # first line after the heading
        end_offset = len(body_lines)
        for later in headings[position + 1:]:
            if later.level <= heading.level:
                end_offset = later.line - body_start - 1
                break
        lines = body_lines[start_offset:end_offset]
        sections.append(Section(heading, lines, body_start + start_offset + 1, body_start + end_offset))
    return sections


_LINK_RE = re.compile(r"(?<!\!)\[(?P<text>[^\]]*)\]\((?P<target>[^)\s]+)(?:\s+\"[^\"]*\")?\)")


def _extract_links(body_lines: List[str], body_start: int, fences: Iterable[Fence]) -> List[Link]:
    fence_ranges = []
    for fence in fences:
        depth = fence.content.count("\n") + 1 if fence.content else 0
        fence_ranges.append((fence.line, fence.line + depth + 1))

    def inside_fence(lineno: int) -> bool:
        return any(start <= lineno <= end for start, end in fence_ranges)

    links: List[Link] = []
    for offset, line in enumerate(body_lines):
        lineno = body_start + offset + 1
        if inside_fence(lineno):
            continue
        stripped = re.sub(r"`[^`]*`", "", line)
        for match in _LINK_RE.finditer(stripped):
            links.append(Link(match.group("text"), match.group("target"), lineno))
    return links


def _normalise_heading(text: str) -> str:
    cleaned = re.sub(r"[`*_]", "", text or "").strip().lower()
    return re.sub(r"\s+", " ", cleaned)


normalise_heading = _normalise_heading


def read_document(path: str, bundle_root: str) -> Document:
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return Document(path, bundle_root, handle.read())
