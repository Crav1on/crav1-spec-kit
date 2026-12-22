"""The task fields of 2.0.0-alpha.36: ``covers``, ``checks`` and ``files``, and what is derived from them.

``covers`` names the spec item ids (AC1, A2) or spec step ids (S1) a task proves; ``checks`` lists words from
``event_types.CHECKS``; ``files`` lists path globs in the code repo. All three are optional on ``task.created``
and ``task.changed``, and the fold keeps them on the task.

The task kind is derived, never stored (owner decision 2026-12-21, point 7): ``manual`` in ``checks`` makes a
guided task, ``host-setup`` a host-setup task, and any other task is a build task. The guided and host-setup
runtimes come in 2.0.0-alpha.38; this alpha only plans them.

The trace (spec item -> the tasks that prove it) is derived from ``covers`` only. Verify reads ``covers`` first
and falls back to the refs a task label names (A7 D6 needs that fallback in 2.0.0-alpha.38).
"""

from __future__ import annotations

from crav1_2 import view_model as vm
from crav1_2.event_types import CHECKS, COVER_ID

GUIDED = "guided"
HOST_SETUP = "host-setup"
BUILD = "build"
KINDS = (BUILD, GUIDED, HOST_SETUP)
# The checks value that makes each kind; a build task has none of them.
KIND_CHECK = {GUIDED: "manual", HOST_SETUP: "host-setup"}


def kind(task: dict) -> str:
    """guided, host-setup or build, from the task's ``checks`` only."""
    checks = task.get("checks") or []
    if "manual" in checks:
        return GUIDED
    if "host-setup" in checks:
        return HOST_SETUP
    return BUILD


def trace(state: dict, slice_id: str) -> dict[str, list[str]]:
    """covered id -> the handles of the open tasks whose ``covers`` names it, in task order. ``covers`` only."""
    handles = vm.task_handles(state)
    out: dict[str, list[str]] = {}
    for task in vm.slice_tasks(state, slice_id):
        if task.get("removed"):
            continue
        for ref in task.get("covers") or []:
            out.setdefault(ref, []).append(handles.get(task["task"], task["task"]))
    return out


def refs(task: dict | None, label: str, from_label) -> set[str]:
    """What one task proves: its ``covers`` when it has them, else the refs its label names (``from_label``)."""
    covers = (task or {}).get("covers") or []
    if covers:
        return set(covers)
    return set(from_label(label))


def split_words(text: str) -> list[str]:
    """A comma or space separated list from one word of the command line, empty parts dropped."""
    return [part for chunk in text.split(",") for part in chunk.split() if part]


__all__ = ["BUILD", "CHECKS", "COVER_ID", "GUIDED", "HOST_SETUP", "KINDS", "KIND_CHECK", "kind", "refs",
           "split_words", "trace"]
