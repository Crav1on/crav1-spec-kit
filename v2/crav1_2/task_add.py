"""``task-add <slug> "<label>" [after <task>...] [yes]``: one task, by hand or from chat (2.0.0-alpha.22).

Without ``yes`` it prints what it would add and writes nothing. With ``yes`` it appends one
``task.created`` (task id, slice, label, optional ``after_tasks``) through the engine's one writer, first
a ``slice.created`` from the slug when the slice has none yet (label: the slug's words), and rebuilds the
slice's ``tasks.md`` view from the log. ``after`` names tasks of the same slice, by id or by handle (T1);
an unknown task, a repeated one, or one that waits on a cycle is refused, and so is a label the slice
already has. No branch is made here: the branch comes from ``ship`` and ``branch.created``.

It stays after the plan step exists, for a task added by hand. It never edits ``tasks.md`` by hand; a hand
edit to that view goes through the hand-edit rules.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import view_model as vm
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError
from crav1_2.event_types import SLUG
from crav1_2.ids import new_id
from crav1_2.names import COMMAND_PREFIX, SPECS_DIR

USAGE = 'task-add <slug> "<label>" [after <task>...] [yes]'


def _event(kind: str, data: dict) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def parse(args: list[str]) -> tuple[str, str, list[str], bool]:
    words = list(args)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words.pop()
    if len(words) < 2:
        raise EngineError(f"Refused: task-add takes a slug and a label. Words: `{USAGE}`.")
    slug, label, rest = words[0], words[1], words[2:]
    if not SLUG.fullmatch(slug):
        raise EngineError(f"Refused: {slug} is not a slug. A slug is lower-case words joined by -, like feed-intake.")
    label = " ".join(label.split())
    if not label or "\n" in words[1] or len(label) > 300:
        raise EngineError("Refused: the label is one line of words, as in \"Add the nightly import\".")
    after: list[str] = []
    if rest:
        if rest[0] != "after" or len(rest) < 2:
            raise EngineError(f"Refused: after the label comes `after <task>...` or `yes`. Words: `{USAGE}`.")
        after = [item for word in rest[1:] for item in word.split(",") if item]
    return slug, label, after, yes


def plan(repo: Path, args: list[str]) -> dict:
    """What the word would write. Refuses a bad slug, a repeated label, an unknown or cyclic after."""
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415

    slug, label, after, yes = parse(args)
    require_init(repo)
    state = show_state(repo)
    slice_rec = vm.slices_by_slug(state).get(slug)
    tasks = [task for task in vm.slice_tasks(state, slice_rec["slice"]) if not task.get("removed")] if slice_rec else []
    handles = vm.task_handles(state)
    for task in tasks:
        if vm.label(state, task["task"]).strip().casefold() == label.casefold():
            raise EngineError(f"Refused: {slug} already has this task: {handles[task['task']]} "
                              f"{vm.label(state, task['task'])} ({task['task']}).")
    by_ref = {task["task"]: task for task in tasks}
    by_ref.update({handles[task["task"]]: task for task in tasks})
    waits = []
    for ref in after:
        task = by_ref.get(ref)
        if task is None:
            known = ", ".join(handles[t["task"]] for t in tasks) or "none yet"
            raise EngineError(f"Refused: {ref} is not a task of {slug}. Its tasks: {known}.")
        if task["task"] in waits:
            raise EngineError(f"Refused: after names {ref} twice.")
        waits.append(task["task"])
    cycle = _cycle(state, waits)
    if cycle:
        raise EngineError("Refused: the order would hold a cycle: "
                          + " waits on ".join(handles.get(item, item) for item in cycle) + ". Fix that order first.")
    slice_id = slice_rec["slice"] if slice_rec else new_id("slice")
    events = []
    if not slice_rec:
        events.append(_event("slice.created", {"slice": slice_id, "slug": slug, "label": slug.replace("-", " ")}))
    data = {"task": new_id("task"), "slice": slice_id, "label": label}
    if waits:
        data["after_tasks"] = waits
    events.append(_event("task.created", data))
    handle = f"T{len(vm.slice_tasks(state, slice_id)) + 1}" if slice_rec else "T1"
    return {"slug": slug, "label": label, "after": [handles[item] for item in waits], "new_slice": not slice_rec,
            "events": events, "handle": handle, "yes": yes}


def _cycle(state: dict, start: list[str]) -> list[str]:
    """A cycle reachable from ``start`` through the tasks' after_tasks, as a list of task ids; empty when none."""
    tasks = state.get("tasks") or {}
    path: list[str] = []
    done: set[str] = set()

    def walk(item: str) -> list[str]:
        if item in path:
            return path[path.index(item):] + [item]
        if item in done:
            return []
        path.append(item)
        for dep in (tasks.get(item) or {}).get("after_tasks") or []:
            found = walk(dep)
            if found:
                return found
        path.pop()
        done.add(item)
        return []

    for item in start:
        found = walk(item)
        if found:
            return found
    return []


def task_add_word(repo: Path, args: list[str]) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    found = plan(repo, args)
    slug = found["slug"]
    waits = f", after {', '.join(found['after'])}" if found["after"] else ""
    what = f"{found['handle']} {found['label']}{waits}"
    first = f"slice.created for {slug}, then " if found["new_slice"] else ""
    if not found["yes"]:
        ending = ("Run next:\nSay yes to add the task; the skill adds yes to the same words:\n"
                  f"`{COMMAND_PREFIX}ship tasks {slug}`\n")
        check_ending(ending)
        return {"wrote": False, "slug": slug, "task": what,
                "text": f"Would add to {slug}: {what}. Would append {first}task.created, then rebuild "
                        f"{SPECS_DIR}/{slug}/tasks.md. Wrote nothing.\n",
                "ending": ending}
    append_events(repo, found["events"])
    wrote = _view(repo, slug)
    task_id = found["events"][-1]["data"]["task"]
    ending = ("Run next:\nWhen the work for it is done, commit the named files:\n"
              f"`{COMMAND_PREFIX}ship commit {slug}`\n")
    check_ending(ending)
    return {"wrote": True, "slug": slug, "task": task_id, "handle": found["handle"],
            "appended": [event["type"] for event in found["events"]], "views": wrote,
            "text": f"Added to {slug}: {what} ({task_id}). Appended {first}task.created.\n", "ending": ending}


def _view(repo: Path, slug: str) -> list[str]:
    """Rebuild only this slice's tasks.md from the log, views on or off."""
    from crav1_2.view_run import log_tip, view_state, write_views  # noqa: PLC0415

    rel = f"{SPECS_DIR}/{slug}/tasks.md"
    return write_views(repo, view_state(repo), upto=log_tip(repo), only={rel})["wrote"]
