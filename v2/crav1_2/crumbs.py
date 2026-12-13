"""Breadcrumbs: ``slice › feature › item`` where context is not already clear (2.0.0-alpha.12).

Example: ``Feed intake › feed-intake › T3 Write the runbook``.

- slice: the slice's current label;
- feature: the task's branch, by its feature name without the ``feat/``
  prefix; ``(no branch)`` when the task has none;
- item: the short handle and the current label.

A breadcrumb is built in the view from ids and current labels and never
stored in an event, so a rename updates every breadcrumb. The separator is
``›`` (a ``|`` breaks Markdown tables). When a breadcrumb is too wide, middle
levels are shortened first, then the slice, and the item last. Inside a
spec's own views the short form (``T3 Write the runbook``) is enough.
"""

from __future__ import annotations

from crav1_2 import view_model as vm
from crav1_2.ids import handle, kind_of

SEP = " › "
WIDTH = 80
_MIN = 6


def join(levels: list[str], width: int = WIDTH) -> str:
    """Join levels with ›, shortening the middle ones first, then the first, then the last."""
    levels = [level for level in levels if level]
    text = SEP.join(levels)
    if len(text) <= width or not levels:
        return text
    order = list(range(1, len(levels) - 1)) + [0, len(levels) - 1]
    for index in order:
        over = len(SEP.join(levels)) - width
        if over <= 0:
            break
        level = levels[index]
        keep = max(_MIN, len(level) - over - 1)
        if keep < len(level):
            levels[index] = level[:keep].rstrip() + "…"
    return SEP.join(levels)


class Crumbs:
    """Breadcrumbs for one folded state. Build it once per view."""

    def __init__(self, state: dict, width: int = WIDTH):
        self.state = state
        self.width = width
        self.handles = vm.task_handles(state)
        self.branches = vm.task_branch(state)

    def slice_label(self, slice_id: str | None) -> str:
        if not slice_id:
            return "(no slice)"
        return vm.label(self.state, slice_id)

    def task_item(self, task_id: str) -> str:
        return f"{self.handles.get(task_id, handle(task_id))} {vm.label(self.state, task_id)}".strip()

    def task(self, task_id: str) -> str:
        rec = (self.state.get("tasks") or {}).get(task_id) or {}
        return join([self.slice_label(rec.get("slice")), vm.feature_name(self.branches.get(task_id)),
                     self.task_item(task_id)], self.width)

    def branch(self, branch_id: str, tasks: list[str] | None = None) -> str:
        rec = (self.state.get("branches") or {}).get(branch_id) or {}
        tasks = rec.get("tasks") if tasks is None else tasks
        items = ", ".join(self.handles.get(task, handle(task)) for task in tasks or [])
        return join([self.slice_label(rec.get("slice")), vm.feature_name(rec or None), items], self.width)

    def todo(self, todo_id: str) -> str:
        rec = (self.state.get("todos") or {}).get(todo_id) or {}
        text = vm.label(self.state, todo_id, rec.get("text"))
        if not rec.get("slice"):
            return text
        return join([self.slice_label(rec["slice"]), text], self.width)

    def item(self, item_id: str) -> str:
        """Any item by id."""
        kind = kind_of(item_id)
        if kind == "task":
            return self.task(item_id)
        if kind == "branch":
            return self.branch(item_id)
        if kind == "todo":
            return self.todo(item_id)
        if kind == "slice":
            return self.slice_label(item_id)
        return f"{handle(item_id)} {vm.label(self.state, item_id)}"
