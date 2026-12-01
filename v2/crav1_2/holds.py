"""Open questions that hold a task, matched against note passages."""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2.questions import match_answer
from crav1_2.refs import task_names
from crav1_2.schema import SPEC_SLUG

_BLOCKS = re.compile(r"^(?:-\s*)?Blocks:\s*(.*)$", re.IGNORECASE)
_TASK = re.compile(r"\bT\d+\b")


def questions_holding_tasks(spec_text: str, tasks_text: str | None) -> list[dict]:
    """Questions under Open questions that hold at least one task.

    ``Blocks: T1`` is a hold. ``Blocks: none`` is not. With no Blocks line, a
    task id in the question counts only when that task is still open in tasks.md.
    """
    open_ids = _open_tasks(tasks_text or "")
    found: list[dict] = []
    inside = False
    question = None
    blocks = None
    answered = False

    def flush() -> None:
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


def held_matches(repo: Path, passages: list[dict]) -> list[dict]:
    """Hold rows the passages speak to. Each row is spec, question, and tasks."""
    root = repo / "docs" / "specs"
    if not root.is_dir() or not passages:
        return []
    blob = " ".join(
        str(passage.get(key) or "")
        for passage in passages
        for key in ("quote", "answers")
        if passage.get(key)
    )
    matches = []
    for path in sorted(root.glob("*/spec.md")):
        slug = path.parent.name
        if not SPEC_SLUG.fullmatch(slug):
            continue
        try:
            spec_text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        tasks_path = path.parent / "tasks.md"
        tasks_text = None
        if tasks_path.is_file():
            try:
                tasks_text = tasks_path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                tasks_text = ""
        titles = task_names(tasks_text or "")
        for row in questions_holding_tasks(spec_text, tasks_text):
            if match_answer(blob, [{"spec": slug, "question": row["question"]}]):
                matches.append({
                    "spec": slug,
                    "question": row["question"],
                    "tasks": list(row["tasks"]),
                    "task_names": {task: titles.get(task, "") for task in row["tasks"]},
                })
    return matches


def _tasks(question: str, blocks: str | None, open_ids: set[str], have_tasks: bool) -> list[str]:
    if blocks is not None:
        if re.match(r"none\b", blocks, re.IGNORECASE):
            return []
        return _unique(_TASK.findall(blocks))
    if not have_tasks:
        return []
    return _unique(task for task in _TASK.findall(question) if task in open_ids)


def _unique(items) -> list[str]:
    found = []
    for item in items:
        if item not in found:
            found.append(item)
    return found


def _open_tasks(text: str) -> set[str]:
    found = set()
    for line in text.splitlines():
        if re.search(r"\[[xX]\]", line):
            continue
        found.update(_TASK.findall(line))
    return found
