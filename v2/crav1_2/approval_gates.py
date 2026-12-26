"""Approval gates (C046): which constraint asks a person's yes, which tasks it holds, the recorded line, and the
changes whose approval is implied.

- ``gates(spec_text, tasks)``: each ``## Constraints`` line where a named person gives a yes before something
  (``needs a yes from the security lead before ...``, ``the product owner signs off ...``) becomes a gate with the
  person, the constraint text (``what``) and the tasks whose labels share a word with it (the suggested ``holds``).
  A gate with no matching task has no suggestion: the skill asks once which tasks it holds.
- ``constraints_naming(spec_text, who, role)``: the ``## Constraints`` lines that name the person or the role.
- ``approved_line(yes, recorder)``: ``Approved: <who>, <said on>, <source>, "<quote>" (accepted by <recorder>
  <accepted on>)``, both dates kept. The yes is an ``approval.recorded`` event; the line is how it is shown.
- ``implied_kind(task)``: ``test-only``, ``docs-only`` or ``chore-only`` when every file a task builds is a test, a
  document or repo housekeeping. Such a change is an implied approval (``Approval implied: <kind> change (T<n>)``);
  every other gated change waits for the yes or a recorded skip with a reason.

Reads only; writes nothing.
"""

from __future__ import annotations

import re

_ITEM_MARK = re.compile(r"\s*(?:\[src:[^\]]*\]|<!--.*?-->)")
_PERSON = r"(?:the\s+)?([A-Za-z][\w'-]*(?:\s+[A-Za-z][\w'-]*){0,3}?)"
_STOP = r"(?=\s+(?:before|for|on|to|when|once|if|and|so)\b|[.,;:]|$)"
_YES_FROM = re.compile(r"(?i)\b(?:a\s+|the\s+)?(?:yes|approval|sign-off|sign off|go-ahead|ok)\s+(?:of|from|by)\s+"
                       + _PERSON + _STOP)
_SAYS_YES = re.compile(r"(?i)(?:^|\b(?:and|but|until)\s+)" + _PERSON
                       + r"\s+(?:must\s+|has\s+to\s+|needs\s+to\s+|should\s+)?(?:approves?|signs?\s+off|says?\s+yes|"
                         r"gives?\s+(?:a\s+|the\s+)?yes)\b")
_WORD = re.compile(r"[a-z][a-z0-9-]{3,}")
_COMMON = frozenset("""
    a about after also before being from gives give have into must needs need only over said says should sign signs
    that their them then they this those until when with without yes approval approve approves the and every each
    once there where which while will would been does done change changes person lead owner team
""".split())
_TESTS = re.compile(r"(?i)(?:^|/)(?:tests?|__tests__|specs?)/|(?:^|/)test_[^/]*$|[^/]*_test\.[^/]+$|"
                    r"[^/]*\.(?:test|spec)\.[^/]+$")
_DOCS = re.compile(r"(?i)(?:^|/)docs?/|\.(?:md|rst|adoc|txt)$|(?:^|/)(?:README|CHANGELOG|LICENSE)[^/]*$")
_CHORE = re.compile(r"(?i)(?:^|/)\.github/|(?:^|/)\.gitignore$|(?:^|/)\.gitattributes$|(?:^|/)\.editorconfig$|"
                    r"(?:^|/)CODEOWNERS$|\.lock$|(?:^|/)package-lock\.json$|(?:^|/)\.pre-commit-config\.ya?ml$")
IMPLIED_KINDS = (("test-only", _TESTS), ("docs-only", _DOCS), ("chore-only", _CHORE))


def _clean(line: str) -> str:
    return " ".join(_ITEM_MARK.sub("", line).split()).lstrip("-* ").strip()


def constraint_lines(spec_text: str | None) -> list[str]:
    """The bullet lines under ``## Constraints``, without their kit marks."""
    out, inside = [], False
    for line in (spec_text or "").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "constraints"
            continue
        if inside and re.match(r"^\s*[-*]\s+", line):
            out.append(_clean(line))
    return [line for line in out if line]


def person_of(line: str) -> str | None:
    """The person a constraint line waits for a yes from, or None when it asks nobody's yes."""
    for pattern in (_YES_FROM, _SAYS_YES):
        found = pattern.search(line)
        if found:
            return " ".join(found.group(1).split())
    return None


def _words(text: str) -> set[str]:
    return {word for word in _WORD.findall(text.lower()) if word not in _COMMON}


def gates(spec_text: str | None, tasks: list[dict]) -> list[dict]:
    """Each constraint that asks a named person's yes: {person, what, holds}. ``tasks`` are {task, label} rows; holds
    are the task ids whose label shares a word with the constraint, outside the person's own name."""
    out = []
    for line in constraint_lines(spec_text):
        person = person_of(line)
        if not person:
            continue
        words = _words(line) - _words(person)
        holds = [row["task"] for row in tasks if words & _words(row.get("label") or "")]
        out.append({"person": person, "what": line, "holds": holds})
    return out


def constraints_naming(spec_text: str | None, *names: str | None) -> list[str]:
    """The ``## Constraints`` lines that name any of ``names`` (whole words, any case)."""
    found = []
    for line in constraint_lines(spec_text):
        for name in names:
            if name and re.search(rf"(?i)(?<!\w){re.escape(' '.join(name.split()))}(?!\w)", line):
                found.append(line)
                break
    return found


def approved_line(yes: dict, recorder: str | None) -> str:
    """The recorded yes as the one line: both dates kept, the recorder and the day it was accepted."""
    said = yes.get("said_on") or "date not given"
    source = yes.get("source") or "source not given"
    quote = yes.get("quote") or ""
    accepted = " ".join(part for part in (recorder or "", yes.get("accepted_on") or "") if part) or "not named"
    return f"Approved: {yes.get('who') or yes.get('role')}, {said}, {source}, \"{quote}\" (accepted by {accepted})"


def implied_kind(task: dict) -> str | None:
    """test-only, docs-only or chore-only when every file the task builds is of that kind; else None."""
    files = [str(path) for path in task.get("files") or [] if str(path).strip()]
    if not files:
        return None
    for kind, pattern in IMPLIED_KINDS:
        if all(pattern.search(path.strip().removeprefix("./")) for path in files):
            return kind
    return None


def implied_line(kind: str, handle: str) -> str:
    return f"Approval implied: {kind} change ({handle})"
