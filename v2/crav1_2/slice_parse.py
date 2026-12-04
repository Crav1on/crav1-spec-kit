"""The one parser for slice files: the shared contract every engine reader uses.

It owns five readings, and nothing else in the engine re-reads them:

- task rows in ``tasks.md``: checkbox, id, text, ``(after: ...)``, ``(PR n)``
  notes and the merge mark, ``(verify: ...)``, ``(branch: ...)``, ``(map: ...)``;
- ``## `` sections of ``plan.md`` and ``spec.md``, and the plan ``Reviewed:`` line;
- open questions under ``## Open questions``, each with its ``Blocks:`` line;
- the pull request a walk record (``build-progress/<branch>.md``) is about;
- the pull request a task row names.

A pull-request number counts only from the record's own field: a task row's
``(PR n)`` note, or a walk record's ``PR:`` line and its step ``Result:``
values. A number in a title, a ``Tasks:`` line, or free text never counts.

The rules are written out in ``v2/docs/slice-parse.md``. That page is the
shared contract; a port (Fuku) mirrors it. Output is plain data that
serialises to short JSON (``to_dict``). Nothing here writes a file, calls
git, or asks a host.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

# ---------------------------------------------------------------- text


def normalize(text: str | None) -> str:
    """CRLF, CR and LF read the same; a leading byte-order mark is dropped."""
    body = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    return body[1:] if body.startswith("﻿") else body


def lines_of(text: str | None) -> list[str]:
    """The lines; a final newline ends the last line and adds no empty one."""
    body = normalize(text)
    if not body:
        return []
    lines = body.split("\n")
    return lines[:-1] if body.endswith("\n") else lines


_FENCE = re.compile(r"^\s*(```|~~~)")


def _fenced_flags(lines: list[str]) -> list[bool]:
    """True for each line inside a fenced code block, fence lines included."""
    flags = []
    inside = None
    for line in lines:
        match = _FENCE.match(line)
        if match and inside is None:
            inside = match.group(1)
            flags.append(True)
            continue
        if match and inside == match.group(1):
            inside = None
            flags.append(True)
            continue
        flags.append(inside is not None)
    return flags


_OWNED_COMMENT = re.compile(r"\s*<!--.*?-->")


def strip_comments(text: str) -> str:
    """An HTML comment (the 2.0 ``crav1-2:item`` mark) is not part of a value."""
    return _OWNED_COMMENT.sub("", text or "").strip()


# ---------------------------------------------------------------- pull-request numbers

# A task row's own note: `(PR 71)`, `(PR #71)`, `(PR 71, merged)`. 1.x 1.220.0.
PR_NOTE = re.compile(r"\(PR\s*#?(\d+)\s*(?:\)|,)", re.I)
# The kit merge mark: `(PR 78, merged)` or `(PR 78) merged`.
MERGE_MARK = re.compile(r"\(PR\s+\d+\s*,\s*merged\b|\(PR\s+\d+\)\s*merged\b", re.I)
# A number inside one field value (a `Result:` value). Never a whole record.
_PR_NUMBER = re.compile(r"\b(?:PR|pull request)\s*#?(\d+)\b|/(?:pull|pullrequest)/(\d+)\b", re.I)
_PR_LINE = re.compile(r"^[ \t]*PR:\s*#?(\d+)\s*$", re.M | re.I)
_STEP_ROW = re.compile(r"^-\s*Step:\s*(?P<step>[^\n]*?)\s*$(?P<body>(?:\n[ \t]+.*)*)", re.M | re.I)
PR_FIELD_STEPS = ("open-pr", "merge-pr", "comment", "wait-merge")


def pr_notes(text: str | None) -> list[int]:
    """Numbers in `(PR n)` notes only, in order, without repeats."""
    found: list[int] = []
    for match in PR_NOTE.finditer(text or ""):
        number = int(match.group(1))
        if number not in found:
            found.append(number)
    return found


def has_merge_mark(text: str | None) -> bool:
    return bool(MERGE_MARK.search(text or ""))


def named_prs(value: str | None) -> list[int]:
    """The pull-request numbers one field value names, in order. Never for a whole record."""
    return [int(a or b) for a, b in _PR_NUMBER.findall(value or "")]


def record_pr(text: str | None) -> int | None:
    """The pull request a walk record is about, from its own fields only.

    A `PR: <n>` header line, else the first number in the last `open-pr`
    step's `Result:`, else the last number in the last `merge-pr`, `comment`
    or `wait-merge` step's `Result:`. The `Tasks:` line, task titles and free
    text never count: no field means no pull request. Same rule as the 1.x
    `task_state.pr_of` (1.222.0).
    """
    body = normalize(text)
    head = body.split("\n- Step:", 1)[0]
    line = _PR_LINE.search(head)
    if line:
        return int(line.group(1))
    steps = []
    for match in _STEP_ROW.finditer(body):
        name = (match.group("step").split() or [""])[0].lower()
        block = match.group("body") or ""
        own = _PR_LINE.search(block)
        numbers = [n for value in re.findall(r"^[ \t]+Result:\s*(.*)$", block, re.M) for n in named_prs(value)]
        if own:
            numbers = [int(own.group(1))] + numbers
        steps.append((name, numbers))
    for name, numbers in reversed(steps):
        if name == "open-pr" and numbers:
            return numbers[0]
    for name, numbers in reversed(steps):
        if name in PR_FIELD_STEPS and numbers:
            return numbers[-1]
    return None


# ---------------------------------------------------------------- task rows

# 1.x 1.219.0: one or more spaces or tabs after the checkbox.
TASK_ROW = re.compile(r"^\s*- \[( |x|X)\][ \t]+T(\d+)\b[:.]?\s*(.*)$")
AFTER = re.compile(r"\(after:\s*([^)]*)\)")
_AFTER_PR = re.compile(r"\bPR\s*(\d+)\b", re.I)
_AFTER_PR_PROSE = re.compile(r"\bafter\s+PR\s+(\d+)\s+merges\b", re.I)
BRANCH_MARK = re.compile(r"\(branch:\s*([^)]*)\)", re.I)
MAP_MARK = re.compile(r"\(map:\s*([^)]*)\)", re.I)
ANY_BRANCH_MARK = re.compile(r"\((?:branch|map):\s*([^)]+)\)", re.I)
_VERIFY_OPEN = re.compile(r"\(verify:\s*", re.I)


@dataclass
class TaskRow:
    """One task row. `text` is everything after the id (the 1.x `rest`)."""

    id: str
    number: int
    line: int
    ticked: bool
    text: str
    after: list[str] = field(default_factory=list)
    after_recorded: bool = False
    after_prs: list[int] = field(default_factory=list)
    pr_notes: list[int] = field(default_factory=list)
    pr_merged: bool = False
    verify: str | None = None
    branch_mark: str | None = None
    map_mark: str | None = None

    @property
    def pr(self) -> int | None:
        """The row's own pull request: the last `(PR n)` note."""
        return self.pr_notes[-1] if self.pr_notes else None

    def to_dict(self) -> dict:
        out = asdict(self)
        out["pr"] = self.pr
        return out


def _balanced(text: str, start: int) -> str:
    depth, index = 1, start
    while index < len(text) and depth:
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
        index += 1
    return text[start:index - 1 if depth == 0 else index].strip()


def after_prs(text: str | None) -> list[int]:
    """`(after: PR 12)` and the prose `after PR 12 merges`, in order."""
    body = text or ""
    found: list[int] = []
    mark = AFTER.search(body)
    if mark:
        for raw in _AFTER_PR.findall(mark.group(1)):
            if int(raw) not in found:
                found.append(int(raw))
    for raw in _AFTER_PR_PROSE.findall(body):
        if int(raw) not in found:
            found.append(int(raw))
    return found


def task_row(line: str, line_no: int = 0) -> TaskRow | None:
    """One line read as a task row, or None."""
    match = TASK_ROW.match(normalize(line).split("\n", 1)[0])
    if not match:
        return None
    number, rest = int(match.group(2)), match.group(3)
    after = AFTER.search(rest)
    branch = BRANCH_MARK.search(rest)
    mapped = MAP_MARK.search(rest)
    verify = _VERIFY_OPEN.search(rest)
    return TaskRow(
        id=f"T{number}",
        number=number,
        line=line_no,
        ticked=match.group(1) != " ",
        text=rest,
        after=[f"T{int(n)}" for n in re.findall(r"T(\d+)", after.group(1))] if after else [],
        after_recorded=bool(after),
        after_prs=after_prs(rest),
        pr_notes=pr_notes(rest),
        pr_merged=has_merge_mark(rest),
        verify=_balanced(rest, verify.end()) if verify else None,
        branch_mark=branch.group(1) if branch else None,
        map_mark=mapped.group(1) if mapped else None,
    )


def task_rows(text: str | None) -> list[TaskRow]:
    """Task rows in file order. A row inside a code fence is an example, not a task."""
    lines = lines_of(text)
    fenced = _fenced_flags(lines)
    rows = []
    for index, line in enumerate(lines):
        if fenced[index]:
            continue
        row = task_row(line, index + 1)
        if row is not None:
            rows.append(row)
    return rows


# ---------------------------------------------------------------- sections

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_NOTE_AFTER = re.compile(r"^\s*(?:\(|:|[—–]|-\s)")


@dataclass
class Section:
    title: str
    line: int
    lines: list[str]

    def to_dict(self) -> dict:
        return {"title": self.title, "line": self.line}


def fenced_flags(lines: list[str]) -> list[bool]:
    return _fenced_flags(lines)


def sections(text: str | None) -> list[Section]:
    """Level-two `## ` sections in order.

    A section runs to the next level one or two heading. A `### ` heading
    stays inside it. A line inside a code fence never starts or ends one.
    """
    out: list[Section] = []
    current: Section | None = None
    lines = lines_of(text)
    fenced = _fenced_flags(lines)
    for index, line in enumerate(lines):
        match = None if fenced[index] else _HEADING.match(line)
        if match and len(match.group(1)) <= 2:
            current = None
            if len(match.group(1)) == 2:
                current = Section(match.group(2), index + 1, [])
                out.append(current)
            continue
        if current is not None:
            current.lines.append(line)
    return out


def title_matches(title: str, name: str) -> bool:
    """`Risks` matches `## Risks`, `## risks`, and `## Risks (from review)`; not `## Risks of rollout`."""
    have = " ".join(title.split()).lower()
    want = " ".join(name.lstrip("#").split()).lower()
    if not want:
        return False
    if have == want:
        return True
    return have.startswith(want) and bool(_NOTE_AFTER.match(have[len(want):]))


def find_section(text: str | None, name: str) -> Section | None:
    """The section named `name`: an exact title first, else the first title with a trailing note."""
    found = sections(text)
    want = " ".join(name.lstrip("#").split()).lower()
    for item in found:
        if " ".join(item.title.split()).lower() == want:
            return item
    for item in found:
        if title_matches(item.title, name):
            return item
    return None


def section_lines(text: str | None, name: str) -> list[str]:
    """Lines under the named section, up to the next `## ` line; [] when absent."""
    item = find_section(text, name)
    return list(item.lines) if item else []


_REVIEWED = re.compile(r"^Reviewed:\s*.*?P# open:\s*(\d+)", re.M)


def reviewed(plan_text: str | None) -> dict | None:
    """The plan `Reviewed:` line: {"line", "open"}, or None when there is none."""
    body = normalize(plan_text)
    if not body.strip():
        return None
    match = _REVIEWED.search(body)
    if not match:
        return None
    return {"line": body.count("\n", 0, match.start()) + 1, "open": int(match.group(1))}


# ---------------------------------------------------------------- open questions

BLOCKS_TASKS = re.compile(r"^T\d+(?:\s*,\s*T\d+)*$")
BLOCKS_NONE = re.compile(r"^none(?:\s*\(([^)]*)\))?$", re.I)
BLOCKS_WHOLE = re.compile(r"^(?:the\s+)?whole\s+slice$", re.I)
_MARK_BULLET = re.compile(r"^[ \t]+[-*][ \t]+(.*)$")
_MARK_FIELD = re.compile(r"^[ \t]+((?:Blocks|Answered)\s*:.*)$", re.I)
_QUOTE = re.compile(r"^\s{2,}>\s?(.*)$")


@dataclass
class Question:
    """One top-level bullet under Open questions.

    `blocks` is the last `Blocks:` value as written (owned comment dropped),
    or None when the question has no Blocks line. `kind` is `tasks`, `none`,
    `whole`, `unparsed`, or `missing` (no Blocks line).
    """

    text: str
    line: int
    marks: list[str] = field(default_factory=list)
    quote: list[str] = field(default_factory=list)
    answered: bool = False
    blocks: str | None = None
    kind: str = "missing"
    tasks: list[str] = field(default_factory=list)
    reason: str | None = None

    def to_dict(self) -> dict:
        return {
            "text": self.text, "line": self.line, "answered": self.answered,
            "blocks": self.blocks, "kind": self.kind, "tasks": list(self.tasks), "reason": self.reason,
        }


def blocks_reading(value: str | None) -> tuple[str, list[str], str | None]:
    """(kind, tasks, reason) for one Blocks value. None is `missing`."""
    if value is None:
        return "missing", [], None
    line = strip_comments(value)
    none = BLOCKS_NONE.fullmatch(line)
    if none:
        return "none", [], none.group(1)
    if BLOCKS_WHOLE.fullmatch(line):
        return "whole", [], None
    if BLOCKS_TASKS.fullmatch(line):
        return "tasks", [part.strip() for part in line.split(",")], None
    return "unparsed", [], None


def questions(spec_text: str | None, *, answered: bool = True) -> list[Question]:
    """Questions under `## Open questions`, in order. `answered=False` drops answered ones.

    A question is a top-level `- ` bullet. Its marks are the indented lines
    under it: a sub-bullet (`  - Blocks: T2`), or an indented `Blocks:` or
    `Answered:` line without a dash. A blockquote right under the bullet is
    its quoted text, kept apart from the question text.
    """
    found = find_section(spec_text, "Open questions")
    if found is None:
        return []
    out: list[Question] = []
    current: Question | None = None
    for offset, line in enumerate(found.lines):
        if line.startswith("- "):
            body = line[2:].strip()
            current = Question(text=body, line=found.line + offset + 1) if body else None
            if current is not None:
                out.append(current)
            continue
        if current is None:
            continue
        quoted = _QUOTE.match(line)
        if quoted and not current.marks:
            current.quote.append(quoted.group(1).strip())
            continue
        mark = _MARK_BULLET.match(line) or _MARK_FIELD.match(line)
        if mark:
            current.marks.append(strip_comments(mark.group(1)))
    for item in out:
        blocks = [mark.split(":", 1)[1].strip() for mark in item.marks if mark.lower().startswith("blocks:")]
        item.blocks = blocks[-1] if blocks else None
        item.kind, item.tasks, item.reason = blocks_reading(item.blocks)
        item.answered = any(mark.lower().startswith("answered:") for mark in item.marks)
    return [item for item in out if answered or not item.answered]


# ---------------------------------------------------------------- cross checks


def missing_refs(rows: list[TaskRow] | None, open_questions: list[Question]) -> list[dict]:
    """Waits and holds that name a task tasks.md does not have.

    An `(after: T9)` on a row, or a `Blocks: T9` on an open question, when no
    row is T9. With no tasks.md (`rows` is None) nothing can be checked.
    """
    if rows is None:
        return []
    ids = {row.id for row in rows}
    out = []
    for row in rows:
        for dep in row.after:
            if dep not in ids:
                out.append({"kind": "after", "task": row.id, "line": row.line, "missing": dep})
    for item in open_questions:
        if item.answered:
            continue
        for task in item.tasks:
            if task not in ids:
                out.append({"kind": "blocks", "question": item.text, "line": item.line, "missing": task})
    return out


def open_task_ids(rows: list[TaskRow]) -> list[str]:
    return [row.id for row in rows if not row.ticked]


def held_tasks(item: Question, rows: list[TaskRow] | None) -> list[str]:
    """The open tasks one open question holds.

    `Blocks: T1, T2` holds those tasks. `none` holds none. `whole slice` and a
    Blocks value that does not parse hold every open task. With no Blocks
    line, a task id in the question text holds that task while it is open.
    """
    if item.answered:
        return []
    open_ids = open_task_ids(rows or [])
    if item.kind == "tasks":
        return list(dict.fromkeys(item.tasks))
    if item.kind == "none":
        return []
    if item.kind in ("whole", "unparsed"):
        return open_ids
    if rows is None:
        return []
    return list(dict.fromkeys(t for t in re.findall(r"\bT\d+\b", item.text) if t in set(open_ids)))


def parse_slice(spec_text: str | None, plan_text: str | None, tasks_text: str | None) -> dict:
    """The whole reading of one slice as plain data (short JSON)."""
    rows = task_rows(tasks_text) if tasks_text is not None else None
    asked = questions(spec_text)
    return {
        "tasks": [row.to_dict() for row in rows or []],
        "questions": [item.to_dict() for item in asked],
        "plan": {
            "sections": [item.to_dict() for item in sections(plan_text)],
            "reviewed": reviewed(plan_text),
        },
        "spec_sections": [item.to_dict() for item in sections(spec_text)],
        "missing": missing_refs(rows, asked),
    }
