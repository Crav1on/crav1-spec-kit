"""A small YAML subset for flow files. Standard library only.

The engine has no YAML reader and takes no third-party package, so flow
files use a small, strict subset:

- block mappings (``key: value`` and ``key:`` followed by a deeper block),
- block lists (``- item``, and ``- key: value`` that starts a mapping),
- flow lists of scalars on one line (``[a, b, c]``),
- plain, single-quoted, and double-quoted scalars, all kept as text,
- ``#`` comments, a leading ``---``, CRLF or LF line ends.

Anchors, aliases, tags, flow mappings, block text (``|`` and ``>``), tabs in
indentation, and more than one document are refused with the line number.
Every value is a string, a list, or a mapping. Nothing is converted to a
number or a boolean; the flow loader reads what it needs.
"""

from __future__ import annotations

from crav1_2.errors import EngineError


class FlowYamlError(EngineError):
    pass


def parse(text: str, source: str = "flow file") -> object:
    if text.startswith("﻿"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = _lines(text, source)
    if not lines:
        return None
    reader = _Reader(lines, source)
    value = reader.block(0, lines[0][1])
    if reader.at < len(lines):
        number, _indent, _content = lines[reader.at]
        reader.fail(number, "this line is outside the document's top block")
    return value


def _lines(text: str, source: str) -> list[tuple[int, int, str]]:
    out = []
    started = False
    for number, raw in enumerate(text.split("\n"), 1):
        body = _strip_comment(raw).rstrip()
        if not body.strip():
            continue
        stripped = body.lstrip(" ")
        if stripped.startswith("\t") or "\t" in body[: len(body) - len(stripped)]:
            raise FlowYamlError(f"Refused: {source} line {number}: indent with spaces, not tabs.")
        if stripped == "---":
            if started:
                raise FlowYamlError(f"Refused: {source} line {number}: one document only.")
            started = True
            continue
        if stripped == "...":
            raise FlowYamlError(f"Refused: {source} line {number}: one document only.")
        started = True
        out.append((number, len(body) - len(stripped), stripped))
    return out


def _strip_comment(line: str) -> str:
    quote = ""
    index = 0
    while index < len(line):
        char = line[index]
        if quote:
            if char == "\\" and quote == '"':
                index += 2
                continue
            if char == quote:
                quote = ""
            index += 1
            continue
        if char in "\"'" and (index == 0 or line[index - 1] in " [,-:"):
            quote = char
        elif char == "#" and (index == 0 or line[index - 1] in " \t"):
            return line[:index]
        index += 1
    return line


class _Reader:
    def __init__(self, lines: list[tuple[int, int, str]], source: str) -> None:
        self.lines = lines
        self.source = source
        self.at = 0

    def fail(self, number: int, problem: str) -> None:
        raise FlowYamlError(f"Refused: {self.source} line {number}: {problem}.")

    def block(self, index: int, indent: int) -> object:
        self.at = index
        _number, _indent, content = self.lines[index]
        if _is_item(content):
            return self.sequence(indent)
        return self.mapping(indent)

    def sequence(self, indent: int) -> list:
        out: list = []
        while self.at < len(self.lines):
            number, here, content = self.lines[self.at]
            if here < indent:
                break
            if here > indent:
                self.fail(number, "this line is indented more than the list around it")
            if not _is_item(content):
                break
            rest = content[1:].lstrip(" ")
            column = here + (len(content) - len(rest))
            if not rest:
                self.at += 1
                out.append(self._nested(number, indent))
                continue
            if _key_split(rest) is not None:
                self.lines[self.at] = (number, column, rest)
                out.append(self.mapping(column))
                continue
            out.append(self.scalar(rest, number))
            self.at += 1
        return out

    def mapping(self, indent: int) -> dict:
        out: dict = {}
        while self.at < len(self.lines):
            number, here, content = self.lines[self.at]
            if here < indent:
                break
            if here > indent:
                self.fail(number, "this line is indented more than the keys around it")
            if _is_item(content):
                break
            split = _key_split(content)
            if split is None:
                self.fail(number, "expected `key: value`")
            key, value = split
            key = self.key(key, number)
            if key in out:
                self.fail(number, f"the key {key} is repeated")
            self.at += 1
            if value:
                out[key] = self.scalar(value, number)
                continue
            if self.at < len(self.lines):
                _next_number, next_indent, next_content = self.lines[self.at]
                if next_indent == indent and _is_item(next_content):
                    out[key] = self.sequence(indent)
                    continue
            out[key] = self._nested(number, indent, allow_empty=True)
        return out

    def _nested(self, number: int, indent: int, allow_empty: bool = False) -> object:
        if self.at < len(self.lines):
            _next_number, next_indent, _content = self.lines[self.at]
            if next_indent > indent:
                return self.block(self.at, next_indent)
        if allow_empty:
            return None
        self.fail(number, "an empty list item")
        return None

    def key(self, text: str, number: int) -> str:
        text = text.strip()
        if text[:1] in "\"'":
            value = self.scalar(text, number)
            if not isinstance(value, str):
                self.fail(number, "a key must be text")
            return value
        if text[:1] in "&*!?{[|>%@`":
            self.fail(number, "anchors, aliases, tags, and complex keys are not supported")
        return text

    def scalar(self, text: str, number: int) -> object:
        text = text.strip()
        head = text[:1]
        if head == "[":
            if not text.endswith("]"):
                self.fail(number, "a flow list must close on the same line")
            inner = text[1:-1].strip()
            if not inner:
                return []
            return [self._plain_or_quoted(part.strip(), number) for part in _split_commas(inner, number, self)]
        if head == "{":
            self.fail(number, "flow mappings are not supported; use a block mapping")
        if head in "|>":
            self.fail(number, "block text (| or >) is not supported")
        if head in "&*!":
            self.fail(number, "anchors, aliases, and tags are not supported")
        return self._plain_or_quoted(text, number)

    def _plain_or_quoted(self, text: str, number: int) -> str:
        if not text:
            self.fail(number, "an empty value in a flow list")
        if text[0] == '"':
            if len(text) < 2 or not text.endswith('"'):
                self.fail(number, "a double-quoted value is not closed")
            body = text[1:-1]
            out = []
            index = 0
            while index < len(body):
                char = body[index]
                if char == "\\":
                    if index + 1 >= len(body):
                        self.fail(number, "a double-quoted value ends with a backslash")
                    nxt = body[index + 1]
                    mapped = {'"': '"', "\\": "\\", "n": "\n", "t": "\t", "/": "/"}.get(nxt)
                    if mapped is None:
                        self.fail(number, f"the escape \\{nxt} is not supported")
                    out.append(mapped)
                    index += 2
                    continue
                if char == '"':
                    self.fail(number, "a double quote inside a double-quoted value needs a backslash")
                out.append(char)
                index += 1
            return "".join(out)
        if text[0] == "'":
            if len(text) < 2 or not text.endswith("'"):
                self.fail(number, "a single-quoted value is not closed")
            body = text[1:-1]
            if "'" in body.replace("''", ""):
                self.fail(number, "a single quote inside a single-quoted value is written twice")
            return body.replace("''", "'")
        if text[0] in "&*!|>{":
            self.fail(number, "anchors, aliases, tags, and block text are not supported")
        if ": " in text or text.endswith(":"):
            self.fail(number, "a plain value cannot hold `: `; quote it")
        return text


def _is_item(content: str) -> bool:
    return content == "-" or content.startswith("- ")


def _key_split(content: str) -> tuple[str, str] | None:
    """``key: value`` or ``key:``. A colon inside quotes or without a space after it is text."""
    quote = ""
    for index, char in enumerate(content):
        if quote:
            if char == quote:
                quote = ""
            continue
        if char in "\"'" and index == 0:
            quote = char
            continue
        if char == ":" and (index + 1 == len(content) or content[index + 1] == " "):
            key = content[:index].strip()
            if not key:
                return None
            return key, content[index + 1:].strip()
        if char in "[{" and index == 0:
            return None
    return None


def _split_commas(text: str, number: int, reader: _Reader) -> list[str]:
    parts = []
    current = []
    quote = ""
    for char in text:
        if quote:
            current.append(char)
            if char == quote:
                quote = ""
            continue
        if char in "\"'":
            quote = char
            current.append(char)
            continue
        if char in "[]{}":
            reader.fail(number, "nested flow lists are not supported")
        if char == ",":
            parts.append("".join(current))
            current = []
            continue
        current.append(char)
    if quote:
        reader.fail(number, "a quoted value is not closed")
    parts.append("".join(current))
    return parts
