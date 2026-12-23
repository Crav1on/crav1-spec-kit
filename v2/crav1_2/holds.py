"""Holds: which tasks an open question holds, from the event log (2.0.0-alpha.35, A2 D12, decision 42).

A hold is a ``question.held`` event with a scope: ``full`` holds every task of the question's spec, and a spec
step (``S2``) holds only the tasks whose ``step`` is S2. ``question.unheld`` lifts every hold of the question
(answered, met or lifted), or with its ``scope`` (2.0.0-alpha.47) only that one, and an answered question holds
nothing. **An open question with no hold blocks
nothing.**

``task_states`` (``crav1_2.view_model``), ``held_matches`` (link-notes and add-to-sot) and the question words read
the holds through ``live_holds`` and ``covers``. The 1.x ``Blocks:`` parser (``questions_holding_tasks``) stays only
for the 1.x import; no reader of a 2.0 spec uses it.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import slice_parse as sp
from crav1_2.event_types import FULL_SCOPE
from crav1_2.questions import match_answer


def is_open(rec: dict) -> bool:
    return rec.get("status") != "answered" and not rec.get("missing")


def live_holds(state: dict, slice_id: str | None = None) -> list[dict]:
    """The holds of open questions, oldest first: question, text, slice, scope, waits_for, at.

    With ``slice_id``, only the holds on that spec's questions.
    """
    out = []
    for rec in (state.get("questions") or {}).values():
        if not is_open(rec) or (slice_id is not None and rec.get("slice") != slice_id):
            continue
        for hold in rec.get("holds") or []:
            out.append({"question": rec["question"], "text": rec.get("text", ""), "slice": rec.get("slice"),
                        "who": rec.get("who"), "scope": hold["scope"], "waits_for": hold.get("waits_for"),
                        "at": hold.get("at", "")})
    out.sort(key=lambda row: (row["at"], row["question"], row["scope"]))
    return out


def covers(scope: str, task: dict) -> bool:
    """Whether a hold's scope covers one task record: full covers every task, S2 the tasks whose step is S2."""
    if scope == FULL_SCOPE:
        return True
    return bool(task.get("step")) and task.get("step") == scope


def holding(state: dict, slice_id: str, task: dict) -> list[dict]:
    """The live holds that cover one task of the spec, oldest first."""
    return [row for row in live_holds(state, slice_id) if covers(row["scope"], task)]


def waits_met(waits_for: str | None, number: int | None, names: tuple[str, ...] = ()) -> bool:
    """Whether a release merge meets a hold's ``waits_for`` (A8 D12): it names the merged pull request (``pull
    request 12``, ``PR 12``, ``#12``), its branch or its target branch. A hold with no waits_for is not met, and
    since 2.0.0-alpha.47 neither is one that only says release: it must name this merge."""
    text = " ".join(str(waits_for or "").lower().split())
    if not text:
        return False
    if number is not None and re.search(rf"(?:\b(?:pr|pull request)\s*#?|#){number}\b", text):
        return True
    return any(name and re.search(rf"(?<![\w/.-]){re.escape(name.lower())}(?![\w/-])", text) for name in names)


def held_tasks(state: dict, hold: dict) -> list[str]:
    """The open task ids one hold covers, in creation order."""
    from crav1_2 import view_model as vm  # noqa: PLC0415  view_model reads this module

    if not hold.get("slice"):
        return []
    return [rec["task"] for rec in vm.slice_tasks(state, hold["slice"])
            if not rec.get("removed") and not rec.get("done") and covers(hold["scope"], rec)]


def held_matches(repo: Path, passages: list[dict], state: dict | None = None) -> list[dict]:
    """Hold rows the passages speak to, from the log: spec, question, tasks (T1, T2) and task_names."""
    from crav1_2 import view_model as vm  # noqa: PLC0415

    if not passages:
        return []
    if state is None:
        from crav1_2.fold import fold_events  # noqa: PLC0415
        from crav1_2.repo import read_events  # noqa: PLC0415

        state = fold_events(read_events(repo))
    blob = " ".join(
        str(passage.get(key) or "")
        for passage in passages
        for key in ("quote", "answers")
        if passage.get(key)
    )
    slugs = {rec["slice"]: slug for slug, rec in vm.slices_by_slug(state).items()}
    handles = vm.task_handles(state)
    rows: dict[str, dict] = {}
    for hold in live_holds(state):
        slug = slugs.get(hold["slice"])
        tasks = held_tasks(state, hold)
        if not slug or not tasks or not match_answer(blob, [{"spec": slug, "question": hold["text"]}]):
            continue
        row = rows.setdefault(hold["question"], {"spec": slug, "question": hold["text"], "tasks": [],
                                                 "task_names": {}})
        for tid in tasks:
            shown = handles.get(tid, tid)
            if shown not in row["tasks"]:
                row["tasks"].append(shown)
                row["task_names"][shown] = vm.label(state, tid)
    return list(rows.values())


def questions_holding_tasks(spec_text: str, tasks_text: str | None) -> list[dict]:
    """The 1.x import only: open questions under Open questions that hold at least one task, from ``Blocks:``.

    ``Blocks: T1`` is a hold. ``Blocks: none`` is not. ``Blocks: the whole slice`` holds every open task. With no
    Blocks line, a task id in the question counts only when that task is still open in tasks.md. An answered
    question holds nothing. The rules are ``slice_parse.held_tasks``. A 2.0 reader uses ``live_holds``.
    """
    rows = sp.task_rows(tasks_text) if tasks_text is not None else None
    found: list[dict] = []
    for item in sp.questions(spec_text, answered=False):
        tasks = sp.held_tasks(item, rows)
        if tasks:
            found.append({"question": item.text, "tasks": tasks})
    return found
