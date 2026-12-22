"""Fold a settled answer into the right section of a 2.0 spec (2.0.0-alpha.35, C044, C045).

``settle-questions`` hands one answer here. The answer becomes one owned bullet (``crav1-2:item``) in the section
it belongs to, sorted in like every kit line, and every other line of the spec stays byte for byte; the write goes
through the guarded spec write (``paths.guarded_write``), which refuses a change to a line the kit does not own.

When the answer contradicts a line the spec already says (the skill quotes that line), nothing is overwritten: one
``**Conflict:**`` line goes under the quoted line and names both sources, the line's own origin and the answer's,
so both stay until one is settled (C045).

The section: the one the skill names, else a plain guess from the words (a "not", "never" or "out of scope" answer
is a non-goal, a user or journey answer goes to Users and journeys, a check or test to Acceptance checks, the rest
to Constraints). A section the spec does not have is refused.
"""

from __future__ import annotations

import re

from crav1_2 import spec_edit
from crav1_2.errors import EngineError

SECTIONS = ("Goals", "Non-goals", "Users and journeys", "Acceptance checks", "Constraints")
DEFAULT = "Constraints"
_TAG = re.compile(r"\[(?:src|dec|asm):\s*([^\]]*)\]")
_NON_GOAL = re.compile(r"\b(?:not|never|out of scope|no longer|won't|will not|leave out|left out)\b", re.I)
_USER = re.compile(r"\b(?:user|users|journey|journeys|persona|customer|customers)\b", re.I)
_CHECK = re.compile(r"\b(?:check|checks|test|tests|verify|verified|acceptance|measure|measured)\b", re.I)


def pick_section(question: str, answer: str, said: str | None = None) -> str:
    """The section an answer goes into: the one said, else a plain guess from its words."""
    if said:
        for name in SECTIONS:
            if " ".join(said.split()).casefold() == name.casefold():
                return name
        raise EngineError(f"Refused: {said} is not a spec section an answer goes into. Sections: "
                          + ", ".join(SECTIONS) + ".")
    both = f"{question} {answer}"
    if _NON_GOAL.search(answer):
        return "Non-goals"
    if _USER.search(both):
        return "Users and journeys"
    if _CHECK.search(both):
        return "Acceptance checks"
    return DEFAULT


def _norm(text: str) -> str:
    return " ".join(spec_edit.sort_key(text).split())


def find_quote(spec_text: str, quote: str) -> int | None:
    """The 0-based line index of the spec line the quote names (spaces, case and kit tags ignored), or None."""
    want = _norm(quote.lstrip("-* "))
    if not want:
        return None
    for index, line in enumerate(spec_text.replace("\r\n", "\n").split("\n")):
        body = line.strip().lstrip("-* ")
        if body and _norm(body) == want:
            return index
    for index, line in enumerate(spec_text.replace("\r\n", "\n").split("\n")):
        body = line.strip().lstrip("-* ")
        if body and want in _norm(body):
            return index
    return None


def line_source(line: str) -> str:
    """Where a spec line came from: its kit tag (a fact, decision or assumption), else the spec itself."""
    found = _TAG.search(line)
    return f"spec line from {found.group(1).strip()}" if found and found.group(1).strip() else "the spec as written"


def fold(spec_text: str, handle: str, question: str, answer: str, *, section: str | None = None,
         contradicts: str | None = None, source: str | None = None) -> dict:
    """The spec text with the answer folded in, and what changed: {"text", "kind", "section", "line", "quote"}.

    ``kind`` is ``answer`` (a new bullet in ``section``) or ``conflict`` (a Conflict line under the quoted one).
    """
    answer = " ".join(str(answer).split())
    if not answer:
        raise EngineError("Refused: the answer is empty. Say the answer in one line.")
    said = f"answer to {handle}" + (f", from {' '.join(source.split())}" if source and source.strip() else "")
    comment = spec_edit.item_comment(handle)
    if contradicts:
        at = find_quote(spec_text, contradicts)
        if at is None:
            raise EngineError(f"Refused: the spec has no line that says {contradicts!r}. Quote the line as the spec "
                              "says it, or settle without contradicts.")
        crlf = "\r\n" in spec_text
        lines = spec_text.replace("\r\n", "\n").split("\n")
        quoted = lines[at]
        indent = len(quoted) - len(quoted.lstrip(" "))
        end = at + 1
        while end < len(lines) and lines[end].strip() and len(lines[end]) - len(lines[end].lstrip(" ")) > indent:
            end += 1
        line = (f"{' ' * (indent + 2)}- **Conflict:** {answer} ({said}) disagrees with this line "
                f"({line_source(quoted)}); both are kept until one is settled. {comment}")
        lines[end:end] = [line]
        text = "\n".join(lines)
        return {"text": text.replace("\n", "\r\n") if crlf else text, "kind": "conflict", "section": None,
                "line": line.strip(), "quote": quoted.strip()}
    name = pick_section(question, answer, section)
    if not spec_edit.has_section(spec_text, name):
        raise EngineError(f"Refused: the spec has no {name} section. Name a section it has, or add the heading "
                          "first.")
    bullet = f"- {answer} ({said}) {comment}"
    text = spec_edit.insert_sorted(spec_text, name, [bullet], spec_edit.sort_key(answer))
    if "\r\n" in spec_text and "\r\n" not in text:
        text = text.replace("\n", "\r\n")
    return {"text": text, "kind": "answer", "section": name, "line": bullet, "quote": None}
