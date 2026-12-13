"""Frozen copies of the readers the shared parser replaced (2.0.0-alpha.9).

Each function is the engine's reading before ``crav1_2.slice_parse``, copied
as it was so the parity tests can show the old and new readings agree on the
existing fixtures, and name the cases where they differ on purpose. Test
code only: nothing in the engine imports this module.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------- slice_read.py

TASK = re.compile(r"^\s*- \[( |x|X)\] T(\d+)\b[:.]?\s*(.*)$")
AFTER = re.compile(r"\(after:\s*([^)]*)\)")
_AFTER_PR = re.compile(r"\bPR\s*(\d+)\b", re.I)
_AFTER_PR_PROSE = re.compile(r"\bafter\s+PR\s+(\d+)\s+merges\b", re.I)
MAP_MARK = re.compile(r"\(map:\s*([^)]*)\)", re.I)
BRANCH_MARK = re.compile(r"\(branch:\s*([^)]*)\)", re.I)
TASK_BRANCH_LINE = re.compile(r"^\s*[-*]\s*\[[ xX]\]\s*\**\s*(T\d+)\b.*?\(branch:\s*([^)]*)\)", re.M)
PR_MERGED = re.compile(r"\(PR\s+\d+\s*,\s*merged\b|\(PR\s+\d+\)\s*merged\b", re.I)
TASK_PR = re.compile(r"(?<![\w/])PR\s*#?(\d+)\b|/(?:pull|pullrequest)/(\d+)", re.I)
PR_NOTE = re.compile(r"\(PR\s+#?(\d+)\b", re.I)
REVIEWED = re.compile(r"^Reviewed:\s*.*?P# open:\s*(\d+)", re.M)
_Q_TASKS = re.compile(r"^T\d+(, T\d+)*$")
_NONE = re.compile(r"^none(?: \(([^)]+)\))?$")
_WHOLE = re.compile(r"^(?:the\s+)?whole\s+slice$", re.I)
_PROGRESS_PR = re.compile(r"\b(?:PR|pull request)\s+#?(\d+)", re.I)
_PR_HEADER = re.compile(r"^PR:\s*#?(\d+)\s*$", re.M | re.I)
MERGE_WAIT_STEPS = ("comment", "wait-merge")


def section(text, heading):
    lines = (text or "").splitlines()
    want = heading.strip().lower()
    for index, line in enumerate(lines):
        if line.strip().lower() == want:
            out = []
            for rest in lines[index + 1:]:
                if rest.startswith("## "):
                    break
                out.append(rest)
            return out
    return []


def branch_token(value):
    parts = (value or "").strip().split()
    return parts[-1].strip("`.,;:") if parts else ""


def task_pr_numbers(rest):
    numbers = []
    for match in TASK_PR.finditer(rest or ""):
        number = int(match.group(1) or match.group(2))
        if number not in numbers:
            numbers.append(number)
    return numbers


def after_pr_numbers(rest):
    text = rest or ""
    found = []
    mark = AFTER.search(text)
    if mark:
        for raw in _AFTER_PR.findall(mark.group(1)):
            if int(raw) not in found:
                found.append(int(raw))
    for raw in _AFTER_PR_PROSE.findall(text):
        if int(raw) not in found:
            found.append(int(raw))
    return found


def parse_tasks(text):
    """The old parse_tasks without `name` (task_name did not change)."""
    tasks = []
    prev = None
    for line in (text or "").splitlines():
        match = TASK.match(line)
        if not match:
            continue
        number, rest = int(match.group(2)), match.group(3)
        after = AFTER.search(rest)
        if after:
            deps = [int(n) for n in re.findall(r"T(\d+)", after.group(1))]
            recorded = True
        else:
            deps = [prev] if prev is not None else []
            recorded = False
        mapped = MAP_MARK.search(rest)
        marked = BRANCH_MARK.search(rest)
        tasks.append({
            "id": number,
            "ticked": match.group(1) != " ",
            "rest": rest,
            "deps": deps,
            "recorded": recorded,
            "after_prs": after_pr_numbers(rest),
            "map": branch_token(mapped.group(1)) if mapped else None,
            "branch": branch_token(marked.group(1)) if marked else None,
        })
        prev = number
    return tasks


def task_branch_marks(text):
    return {f"T{int(m.group(1)[1:])}": m.group(2).strip().strip("`")
            for m in TASK_BRANCH_LINE.finditer(text or "")}


def reviewed_open(plan_text):
    match = REVIEWED.search(plan_text or "") if (plan_text or "").strip() else None
    return int(match.group(1)) if match else None


def open_question_marks(spec_text, task_ids, resolve_recorded):
    """The old open_questions, reduced to the fields the shared parser now reads."""
    raw = []
    current = None
    for line in section(spec_text, "## Open questions"):
        if line.startswith("- ") and not line.startswith("  "):
            body = line[2:].strip()
            current = {"text": body, "marks": []} if body else None
            if current:
                raw.append(current)
            continue
        if current is not None and line.startswith("  - "):
            current["marks"].append(line[4:].strip())
    known = set(task_ids) if task_ids is not None else None
    out = []
    for item in raw:
        marks = item["marks"]
        if any(mark.startswith("Answered:") for mark in marks):
            continue
        blocks = [mark.split(":", 1)[1].strip() for mark in marks if mark.lower().startswith("blocks:")]
        line = blocks[-1] if blocks else None
        reason = None
        whole = False
        if line is None:
            named = [] if known is None else list(dict.fromkeys(t for t in re.findall(r"\bT\d+\b", item["text"]) if t in known))
            if named:
                mark, tasks = "inferred", named
            else:
                mark, tasks = "missing", []
                whole = not resolve_recorded
        elif _NONE.fullmatch(line):
            mark, tasks, reason = "none", [], _NONE.fullmatch(line).group(1)
        elif _WHOLE.fullmatch(line):
            mark, tasks, whole = "whole", [], True
        elif _Q_TASKS.fullmatch(line):
            mark, tasks = "tasks", [part.strip() for part in line.split(",")]
        else:
            mark, tasks, whole = "unparsed", [], True
        out.append({"text": item["text"], "mark": mark, "tasks": tasks, "reason": reason, "blocks_slice": whole})
    return out


def file_pr(text):
    head = (text or "").partition("\n- Step:")[0]
    match = _PR_HEADER.search(head)
    if match:
        return int(match.group(1))
    blocks = re.split(r"(?m)^- Step:", text or "")[1:]
    steps = [(block.split(None, 1)[0].strip().lower() if block.split() else "", block) for block in blocks]
    for name, block in reversed(steps):
        if name == "open-pr":
            prs = _PROGRESS_PR.findall(block)
            if prs:
                return int(prs[0])
    for name, block in reversed(steps):
        if name in MERGE_WAIT_STEPS:
            prs = _PROGRESS_PR.findall(block)
            if prs:
                return int(prs[-1])
    prs = _PROGRESS_PR.findall(text or "")
    return int(prs[-1]) if prs else None


def walk_pr(text):
    """walk_state's and progress_header's old `pr`: the last number in the file."""
    prs = _PROGRESS_PR.findall(text or "")
    return int(prs[-1]) if prs else None


# ---------------------------------------------------------------- holds.py

_BLOCKS = re.compile(r"^(?:-\s*)?Blocks:\s*(.*)$", re.IGNORECASE)
_TASK_ID = re.compile(r"\bT\d+\b")


def questions_holding_tasks(spec_text, tasks_text):
    open_ids = _open_tasks(tasks_text or "")
    found = []
    inside = False
    question = None
    blocks = None
    answered = False

    def flush():
        nonlocal question, blocks, answered
        if question and not answered:
            tasks = _tasks(question, blocks, open_ids, tasks_text is not None)
            if tasks:
                found.append({"question": question, "tasks": tasks})
        question, blocks, answered = None, None, False

    for line in spec_text.splitlines():
        if line.startswith("## "):
            flush()
            inside = line.strip() == "## Open questions"
            continue
        if not inside:
            continue
        if line.startswith("- ") and not line.startswith(" "):
            flush()
            question = line[2:].strip()
            continue
        stripped = line.strip()
        matched = _BLOCKS.match(stripped)
        if question and matched:
            blocks = matched.group(1).strip()
            continue
        if question and stripped.lower().startswith("answered:"):
            answered = True
    flush()
    return found


def _tasks(question, blocks, open_ids, have_tasks):
    if blocks is not None:
        if re.match(r"none\b", blocks, re.IGNORECASE):
            return []
        return list(dict.fromkeys(_TASK_ID.findall(blocks)))
    if not have_tasks:
        return []
    return list(dict.fromkeys(task for task in _TASK_ID.findall(question) if task in open_ids))


def _open_tasks(text):
    found = set()
    for line in text.splitlines():
        if re.search(r"\[[xX]\]", line):
            continue
        found.update(_TASK_ID.findall(line))
    return found


# ---------------------------------------------------------------- questions.py


def question_section(text):
    found = []
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Open questions"
            continue
        if inside and line.startswith("- "):
            question = line[2:].strip()
            if question:
                found.append(question)
    return found


# ---------------------------------------------------------------- refs.py

_TASK_LINE = re.compile(r"^\s*-\s*\[[ xX]\]\s*(T\d+)\b[:.]?\s*(.*)$")


def task_name_ids(text):
    """The ids the old task_names read (the name rule after the id is unchanged)."""
    return [m.group(1) for m in (_TASK_LINE.match(line) for line in text.splitlines()) if m]


# ---------------------------------------------------------------- parts.py

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_PARTS_TASK = re.compile(r"^(\s*)[-*]\s*\[[ xX]\]\s*\**\s*(T\d+)\b")


def _lines_outside_fences(text):
    fence = ""
    for index, line in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n")):
        stripped = line.lstrip()
        marker = stripped[:3]
        if marker in ("```", "~~~"):
            if not fence:
                fence = marker
                yield index, line, True
                continue
            if marker == fence:
                fence = ""
                yield index, line, True
                continue
        yield index, line, bool(fence)


def parts_task_ids(text):
    return [m.group(2) for _i, line, fenced in _lines_outside_fences(text or "")
            if not fenced for m in [_PARTS_TASK.match(line)] if m]


def parts_section_titles(text):
    """(title, body) pairs the old parts.sections cut, before slugs."""
    found = []
    current = None
    for _index, line, fenced in _lines_outside_fences(text or ""):
        match = None if fenced else _HEADING.match(line)
        if match and len(match.group(1)) <= 2:
            current = None
            if len(match.group(1)) == 2:
                current = [match.group(2), []]
                found.append(current)
            continue
        if current is not None:
            current[1].append(line)
    return [(title, "\n".join(body)) for title, body in found]


# ---------------------------------------------------------------- spec_edit.py

_EDIT_TASK = re.compile(r"^- \[[ xX]\] (T\d+)\b")


def edit_task_ids(text):
    return [m.group(1) for m in (_EDIT_TASK.match(line) for line in text.splitlines()) if m]


def edit_section_span(lines, section_name):
    want = f"## {section_name}".strip()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == want:
            start = index
            break
    if start is None:
        return None
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("## "):
            end = index
            break
    return start, end


# ---------------------------------------------------------------- ready_check.py release gate

_GATE_TASK = re.compile(r"^\s*-\s*\[ \]\s*(T\d+)\b(.*)$")


def gate_ids(text):
    return [m.group(1) for m in (_GATE_TASK.match(line) for line in (text or "").splitlines()) if m]


def gate_risks(plan_text):
    risks = plan_text.split("## Risks", 1)[1] if "## Risks" in plan_text else ""
    return re.split(r"\n## ", risks, maxsplit=1)[0]


# ---------------------------------------------------------------- todos.py


def todo_ticked(tasks, task):
    return bool(re.search(rf"(?m)^\s*-\s*\[[xX]\]\s*{re.escape(task)}\b", tasks))


_TODO_PR = re.compile(r"\b(?:PR|pull request)\s*#?(\d+)\b", re.IGNORECASE)


def todo_pr(text):
    match = _TODO_PR.search(text)
    return int(match.group(1)) if match else None
