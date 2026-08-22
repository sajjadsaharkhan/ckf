"""YAML loading with a dependency-free fallback.

CKF must run in CI on any repository, including ones with no Python
dependencies installed and no network access. PyYAML is used when it is
importable; otherwise a bundled parser handles the YAML subset that CKF
itself defines and uses.

Supported subset (fallback parser)
----------------------------------
* block mappings, nested by indentation
* block sequences (``- item``), including sequences of mappings
* flow sequences ``[a, b, c]`` and flow mappings ``{a: b, c: d}``
* scalars: plain, 'single-quoted', "double-quoted"
* typed scalars: int, float, true/false/yes/no, null/~/empty
* block scalars ``|`` and ``>`` (with ``-``/``+`` chomping indicators)
* full-line and trailing ``#`` comments
* a leading ``---`` document marker

Deliberately unsupported: anchors, aliases, tags, multiple documents,
complex keys. ``profile.yaml`` and CKF frontmatter stay inside the subset
by design; :func:`load` reports a clear error rather than guessing when
input strays outside it.
"""

from __future__ import annotations

import re
from typing import Any, List, Tuple

try:  # pragma: no cover - depends on the host environment
    import yaml as _pyyaml
except Exception:  # pragma: no cover
    _pyyaml = None

HAVE_PYYAML = _pyyaml is not None


class YamlError(ValueError):
    """Raised when input cannot be parsed as the supported YAML subset."""

    def __init__(self, message: str, line: int | None = None):
        self.line = line
        super().__init__(message if line is None else f"line {line}: {message}")


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------

def load(text: str) -> Any:
    """Parse ``text`` as YAML and return plain Python data.

    Uses PyYAML when available so that real-world documents parse
    identically to every other tool; falls back to the bundled parser
    otherwise.
    """
    if _pyyaml is not None:
        try:
            return _pyyaml.safe_load(text)
        except Exception as exc:  # normalise the exception type
            raise YamlError(str(exc)) from exc
    return _fallback_load(text)


def load_file(path) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return load(handle.read())


# --------------------------------------------------------------------------
# fallback parser
# --------------------------------------------------------------------------

_Line = Tuple[int, int, str]  # (line_number, indent, content)


def _fallback_load(text: str) -> Any:
    lines = _significant_lines(text)
    if not lines:
        return None
    value, index = _parse_block(lines, 0, lines[0][1])
    if index != len(lines):
        raise YamlError("unexpected content", lines[index][0])
    return value


def _significant_lines(text: str) -> List[_Line]:
    """Strip comments and blank lines, keeping block scalars intact.

    Block scalars are collapsed into the single logical line that
    introduced them, so the indentation-driven parser never sees their
    interior.
    """
    raw = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: List[_Line] = []
    i = 0
    while i < len(raw):
        line = raw[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if stripped in ("---", "..."):
            i += 1
            continue
        indent = len(line) - len(line.lstrip(" "))
        if "\t" in line[:indent]:
            raise YamlError("tabs are not permitted for indentation", i + 1)

        content = _strip_comment(stripped)
        marker = _block_scalar_marker(content)
        if marker is not None:
            key_part, style, chomp = marker
            body, consumed = _consume_block_scalar(raw, i + 1, indent, style, chomp)
            out.append((i + 1, indent, key_part + " " + _quote_for_reparse(body)))
            i = consumed
            continue

        # A flow collection may span several physical lines; join them into one
        # logical line so the indentation parser never sees the interior.
        first_line = i + 1
        depth = _bracket_balance(content)
        while depth > 0 and i + 1 < len(raw):
            i += 1
            follow = _strip_comment(raw[i].strip())
            if follow:
                content = content.rstrip() + " " + follow
                depth += _bracket_balance(follow)
        if depth > 0:
            raise YamlError("unterminated flow collection", first_line)

        out.append((first_line, indent, content))
        i += 1
    return out


def _bracket_balance(text: str) -> int:
    """Net ``[`` / ``{`` depth of ``text``, ignoring quoted regions."""
    depth = 0
    in_single = in_double = False
    for char in text:
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif in_single or in_double:
            continue
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
    return depth


_BLOCK_SCALAR_RE = re.compile(r"^(?P<key>(?:-\s+)?(?:[^:#]+:|-))\s*(?P<style>[|>])(?P<chomp>[-+]?)\d*\s*$")


def _block_scalar_marker(content: str):
    match = _BLOCK_SCALAR_RE.match(content)
    if not match:
        return None
    return match.group("key"), match.group("style"), match.group("chomp")


def _consume_block_scalar(raw: List[str], start: int, parent_indent: int, style: str, chomp: str):
    body_lines: List[str] = []
    index = start
    block_indent = None
    while index < len(raw):
        line = raw[index]
        if line.strip():
            indent = len(line) - len(line.lstrip(" "))
            if indent <= parent_indent:
                break
            if block_indent is None:
                block_indent = indent
            body_lines.append(line[block_indent:] if len(line) >= block_indent else line.lstrip(" "))
        else:
            body_lines.append("")
        index += 1

    while body_lines and not body_lines[-1].strip():
        body_lines.pop()

    if style == "|":
        body = "\n".join(body_lines)
    else:  # folded
        folded: List[str] = []
        for entry in body_lines:
            if not entry.strip():
                folded.append("\n")
            elif folded and folded[-1] not in ("\n",):
                folded.append(" " + entry)
            else:
                folded.append(entry)
        body = "".join(folded).replace("\n ", "\n")

    if chomp == "+":
        body += "\n"
    elif chomp != "-":
        body += "\n"
    return body, index


def _quote_for_reparse(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    escaped = escaped.replace("\n", "\\n").replace("\t", "\\t")
    return '"' + escaped + '"'


def _strip_comment(content: str) -> str:
    """Remove a trailing ``#`` comment that is not inside a quoted scalar."""
    in_single = in_double = False
    for index, char in enumerate(content):
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif char == "#" and not in_single and not in_double:
            if index == 0 or content[index - 1] in " \t":
                return content[:index].rstrip()
    return content.rstrip()


def _parse_block(lines: List[_Line], index: int, indent: int):
    if index >= len(lines):
        return None, index
    if lines[index][2].startswith("- ") or lines[index][2] == "-":
        return _parse_sequence(lines, index, indent)
    return _parse_mapping(lines, index, indent)


def _parse_sequence(lines: List[_Line], index: int, indent: int):
    items: List[Any] = []
    while index < len(lines):
        lineno, line_indent, content = lines[index]
        if line_indent < indent:
            break
        if line_indent > indent:
            raise YamlError("unexpected indentation in sequence", lineno)
        if not (content.startswith("- ") or content == "-"):
            break

        rest = content[2:].strip() if content.startswith("- ") else ""
        index += 1
        if not rest:
            nested, index = _parse_nested(lines, index, indent)
            items.append(nested)
            continue

        # `- key: value` opens a mapping whose first key sits on this line.
        if _looks_like_mapping_entry(rest):
            item_indent = line_indent + 2
            synthetic: List[_Line] = [(lineno, item_indent, rest)]
            while index < len(lines) and lines[index][1] >= item_indent:
                synthetic.append(lines[index])
                index += 1
            value, consumed = _parse_mapping(synthetic, 0, item_indent)
            if consumed != len(synthetic):
                raise YamlError("unparsed content in sequence item", lineno)
            items.append(value)
        else:
            items.append(_scalar(rest, lineno))
    return items, index


def _parse_mapping(lines: List[_Line], index: int, indent: int):
    mapping: dict = {}
    while index < len(lines):
        lineno, line_indent, content = lines[index]
        if line_indent < indent:
            break
        if line_indent > indent:
            raise YamlError("unexpected indentation in mapping", lineno)
        if content.startswith("- "):
            break

        key, sep, rest = _split_key(content, lineno)
        if not sep:
            raise YamlError(f"expected 'key: value', got {content!r}", lineno)
        index += 1
        rest = rest.strip()
        if rest:
            mapping[key] = _scalar(rest, lineno)
        else:
            nested, index = _parse_nested(lines, index, indent)
            mapping[key] = nested
    return mapping, index


def _parse_nested(lines: List[_Line], index: int, indent: int):
    """Parse the block belonging to a key or sequence entry with no inline value."""
    if index >= len(lines):
        return None, index
    child_indent = lines[index][1]
    if child_indent <= indent:
        # A sequence may be written at the same indentation as its key.
        if lines[index][2].startswith("- ") or lines[index][2] == "-":
            return _parse_sequence(lines, index, child_indent)
        return None, index
    # A flow collection written on the line after its key.
    content = lines[index][2]
    if content.startswith(("[", "{")):
        return _scalar(content, lines[index][0]), index + 1
    return _parse_block(lines, index, child_indent)


def _looks_like_mapping_entry(text: str) -> bool:
    if text.startswith(("{", "[", '"', "'")):
        return False
    try:
        _, sep, _ = _split_key(text, 0)
    except YamlError:
        return False
    return bool(sep)


def _split_key(content: str, lineno: int):
    in_single = in_double = False
    depth = 0
    for index, char in enumerate(content):
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif in_single or in_double:
            continue
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
        elif char == ":" and depth == 0:
            if index + 1 < len(content) and content[index + 1] not in " \t":
                continue
            key = _scalar(content[:index].strip(), lineno)
            return key, True, content[index + 1:]
    return content, False, ""


_INT_RE = re.compile(r"^[-+]?\d+$")
_FLOAT_RE = re.compile(r"^[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?$")


def _scalar(text: str, lineno: int) -> Any:
    text = text.strip()
    if not text:
        return None
    if text.startswith("'") and text.endswith("'") and len(text) >= 2:
        return text[1:-1].replace("''", "'")
    if text.startswith('"') and text.endswith('"') and len(text) >= 2:
        return _unescape_double(text[1:-1])
    if text.startswith("["):
        return _flow_sequence(text, lineno)
    if text.startswith("{"):
        return _flow_mapping(text, lineno)

    lowered = text.lower()
    if lowered in ("null", "~"):
        return None
    if lowered in ("true", "yes", "on"):
        return True
    if lowered in ("false", "no", "off"):
        return False
    if _INT_RE.match(text):
        return int(text)
    if _FLOAT_RE.match(text) and not _INT_RE.match(text):
        try:
            return float(text)
        except ValueError:
            return text
    return text


def _unescape_double(text: str) -> str:
    out: List[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            nxt = text[index + 1]
            mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/", "0": "\0"}
            out.append(mapping.get(nxt, "\\" + nxt))
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def _split_flow(inner: str, lineno: int) -> List[str]:
    parts: List[str] = []
    buffer: List[str] = []
    depth = 0
    in_single = in_double = False
    for char in inner:
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        if not in_single and not in_double:
            if char in "[{":
                depth += 1
            elif char in "]}":
                depth -= 1
            elif char == "," and depth == 0:
                parts.append("".join(buffer))
                buffer = []
                continue
        buffer.append(char)
    tail = "".join(buffer).strip()
    if tail:
        parts.append(tail)
    if in_single or in_double:
        raise YamlError("unterminated quoted scalar", lineno)
    return [part.strip() for part in parts if part.strip()]


def _flow_sequence(text: str, lineno: int) -> List[Any]:
    if not text.endswith("]"):
        raise YamlError("unterminated flow sequence", lineno)
    return [_scalar(part, lineno) for part in _split_flow(text[1:-1], lineno)]


def _flow_mapping(text: str, lineno: int) -> dict:
    if not text.endswith("}"):
        raise YamlError("unterminated flow mapping", lineno)
    result: dict = {}
    for part in _split_flow(text[1:-1], lineno):
        key, sep, rest = _split_key(part, lineno)
        if not sep:
            raise YamlError(f"expected 'key: value' in flow mapping, got {part!r}", lineno)
        result[key] = _scalar(rest, lineno)
    return result
