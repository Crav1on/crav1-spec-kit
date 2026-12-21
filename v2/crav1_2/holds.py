"""Open questions that hold a task, matched against note passages.

The questions and the task rows come from the shared parser
(``crav1_2.slice_parse``); this module only matches them to passages.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import slice_parse as sp
from crav1_2.names import SPECS_DIR
from crav1_2.questions import match_answer
from crav1_2.refs import task_names
from crav1_2.schema import SPEC_SLUG


def questions_holding_tasks(spec_text: str, tasks_text: str | None) -> list[dict]:
    """Open questions under Open questions that hold at least one task.

    ``Blocks: T1`` is a hold. ``Blocks: none`` is not. ``Blocks: the whole
    slice`` holds every open task. With no Blocks line, a task id in the
    question counts only when that task is still open in tasks.md. An
    answered question holds nothing. The rules are ``slice_parse.held_tasks``.
    """
    rows = sp.task_rows(tasks_text) if tasks_text is not None else None
    found: list[dict] = []
    for item in sp.questions(spec_text, answered=False):
        tasks = sp.held_tasks(item, rows)
        if tasks:
            found.append({"question": item.text, "tasks": tasks})
    return found


def held_matches(repo: Path, passages: list[dict]) -> list[dict]:
    """Hold rows the passages speak to. Each row is spec, question, and tasks."""
    root = repo / SPECS_DIR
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
