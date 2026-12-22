"""Insert crav1-2 item lines into a 2.0 spec.md or plan.md (2.0.0-alpha.31: 2.0 specs only).

A new line carries ``crav1-2:item``. Full source under that bullet is owned
with it. Every other line is copied unchanged, including its bytes.

A 2.0 spec holds intent only: open questions, their answers and the tasks they
hold are events shown on the generated status page, so there is no splicer for
an Open questions section or a tasks file here.
"""

from __future__ import annotations

import re

from crav1_2 import slice_parse as sp
from crav1_2.errors import EngineError
from crav1_2.names import SOT_DIR

_COMMENT = re.compile(r"<!--.*?-->")
_TAG = re.compile(r"\[(src|dec|asm):[^\]]*\]")


def origin_tag(origin: str, refs: list[str], weak: str | None) -> str:
    body = ", ".join(refs)
    if weak and origin == "src":
        body = f"{body} {weak}"
    return f"[{origin}: {body}]"


def item_comment(item: str) -> str:
    return f"<!-- crav1-2:item {item} -->"


def sort_key(text: str) -> str:
    cleaned = _TAG.sub("", _COMMENT.sub("", text or ""))
    return re.sub(r"\s+", " ", cleaned).strip().casefold()


def bullet_block(text: str, origin: str, refs: list[str], weak: str | None, item: str, *, blocks: str | None, anchor: str) -> list[str]:
    """A new top-level bullet, its Full source line, and an optional Blocks mark."""
    lines = [f"- {text} {origin_tag(origin, refs, weak)} {item_comment(item)}"]
    lines.append(f"  Full source: {anchor}")
    if blocks is not None:
        lines.append(f"  - Blocks: {blocks} {item_comment(item)}")
    return lines


def anchor_for(ref: str) -> str:
    if ref.startswith("D-"):
        return f"{SOT_DIR}/decisions.md#{ref}"
    if ref.startswith("A-"):
        return f"{SOT_DIR}/assumptions.md#{ref}"
    return f"{SOT_DIR}/facts.md#{ref}"


def has_section(text: str, section: str) -> bool:
    """The file has a ``## <section>`` the shared parser finds."""
    lines, _ended = _split(text)
    return _section_span(lines, section) is not None


def insert_sorted(text: str, section: str, block: list[str], key: str) -> str:
    lines, ended = _split(text)
    span = _section_span(lines, section)
    if span is None:
        raise EngineError(f"Refused: the spec has no section {section}.")
    start, end = span
    place = end
    for begin, _stop, existing in _bullets(lines, start, end):
        if existing > key:
            place = begin
            break
    lines[place:place] = block
    return _join(lines, ended)


def _split(text: str) -> tuple[list[str], bool]:
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    ended = norm.endswith("\n") or norm == ""
    parts = norm.split("\n")
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return parts, ended


def _join(lines: list[str], ended: bool) -> str:
    body = "\n".join(lines)
    if ended:
        body += "\n"
    return body


def _section_span(lines: list[str], section: str) -> tuple[int, int] | None:
    """(heading index, end index) of the section, found by the shared parser's rule."""
    found = sp.find_section("\n".join(lines) + "\n", section)
    if found is None:
        return None
    start = found.line - 1
    return start, start + 1 + len(found.lines)


def _bullets(lines: list[str], start: int, end: int) -> list[tuple[int, int, str]]:
    found = []
    index = start + 1
    while index < end:
        line = lines[index]
        if line.startswith("- ") and not line.startswith("  "):
            begin = index
            key = sort_key(line[2:])
            index += 1
            while index < end and not (lines[index].startswith("- ") and not lines[index].startswith("  ")):
                if lines[index].startswith("## "):
                    break
                index += 1
            found.append((begin, index, key))
            continue
        index += 1
    return found
