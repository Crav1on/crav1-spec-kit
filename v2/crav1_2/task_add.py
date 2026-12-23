"""``task-add <slug> "<label>" [after <task|S#>...] [step <S#>] [covers <ids>] [checks <words>] [files <globs>] [yes]``.

One task, by hand or from chat (2.0.0-alpha.22). Without ``yes`` it prints what it would add and writes nothing.
With ``yes`` it appends one ``task.created`` (task id, slice, label, optional ``after_tasks``) through the engine's
one writer, first a ``slice.created`` from the slug when the slice has none yet (label: the slug's words), and
rebuilds the slice's ``tasks.md`` view from the log. ``after`` names tasks of the same slice, by id or by handle
(T1), or (2.0.0-alpha.36) an earlier spec step (``after S2``), which resolves to that step's tasks: the tasks whose
``step`` is S2 or whose ``covers`` names it. An unknown task, a repeated one, a step with no tasks, a step that is
not earlier than the task's own step, or one that waits on a cycle is refused, and so is a label the slice already
has. No branch is made here: the branch comes from ``ship`` and ``branch.created``.

Since 2.0.0-alpha.36 it also takes ``step`` (the spec step the task builds), ``covers`` (spec item ids or step ids),
``checks`` (words from ``event_types.CHECKS``; ``manual`` makes a guided task and ``host-setup`` a host-setup task)
and ``files`` (path globs in the code repo). Each takes comma or space separated values up to the next option word.
The same field checks as the event table apply, so a bad value is refused before anything is written.

It stays after the plan step exists, for a task added by hand, and ``edit-task`` runs it. It never edits
``tasks.md`` by hand; a hand edit to that view goes through the hand-edit rules.

The same word changes a task the slice already has: ``task-add <slug> <T#|task_id> [after ...] [step ...]
[covers ...] [checks ...] [files ...] [yes]``. When the slice exists and the second word is the handle or the id of
one of its active tasks, it appends one ``task.changed`` carrying only the options said (``after`` as
``after_tasks``), so every field not said stays as it is, and rebuilds ``tasks.md``. A handle or id that names no
active task of the slice is refused, and so is a change with no option, a task that would wait on itself, and an
order that would hold a cycle. A new label is not set here.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.event_types import SLUG, STEP_ID, shape_of
from crav1_2.event_types import _check as check
from crav1_2.ids import new_id
from crav1_2.names import SPECS_DIR

USAGE = ('task-add <slug> "<label>" [after <task|S#>...] [step <S#>] [covers <ids>] [checks <words>] '
         '[files <globs>] [links <FN-|NM-handles>] [yes] adds a task; task-add <slug> <T#|task_id> [after ...] '
         '[step ...] [covers ...] [checks ...] [files ...] [links ...] [yes] changes one with task.changed')
# links (2.0.0-alpha.38): the finding (FN-1JA6) or nomination (NM-1JA6) the task fixes; the shared close-check
# closes it once every linked task is verified and merged. task.created has no links, so a new task gets a
# task.changed (links) right after it, as build cause steps does.
OPTIONS = ("after", "step", "covers", "checks", "files", "links")
FIELDS = ("step", "covers", "checks", "files")
# The second word as a task reference: a handle (T1) or a task id. With an existing slice it means a change.
TASK_REF = re.compile(r"^(?:T\d+|task_[A-Za-z0-9]+)$")


def _event(kind: str, data: dict) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def _refuse(message: str) -> None:
    raise EngineError(f"Refused: {message}")


def parse(args: list[str]) -> dict:
    """slug, label, after, the optional fields, and yes. Values are split on commas and spaces."""
    from crav1_2.task_fields import split_words  # noqa: PLC0415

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
    found: dict[str, list[str]] = {}
    key = None
    for word in rest:
        if word in OPTIONS:
            if word in found:
                raise EngineError(f"Refused: {word} is said twice. Words: `{USAGE}`.")
            key = word
            found[key] = []
            continue
        if key is None:
            raise EngineError(f"Refused: after the label comes an option word ({', '.join(OPTIONS)}) or `yes`. "
                              f"Words: `{USAGE}`.")
        found[key] += split_words(word)
    for name, values in found.items():
        if not values:
            raise EngineError(f"Refused: {name} takes at least one value. Words: `{USAGE}`.")
    fields: dict = {name: found[name] for name in ("covers", "checks", "files") if name in found}
    if "step" in found:
        if len(found["step"]) != 1:
            raise EngineError("Refused: step takes one spec step, as in `step S2`.")
        fields["step"] = found["step"][0]
    raw = dict(fields)
    fields = check_fields(fields)
    return {"slug": slug, "label": label, "ref": words[1], "after": found.get("after", []), "fields": fields,
            "raw": raw, "links": found.get("links", []), "yes": yes}


def resolve_links(state: dict, words: list[str], before: list[str] | None = None) -> list[str]:
    """The finding and nomination ids the words after ``links`` name (handles or ids), after any links before."""
    from crav1_2 import ids  # noqa: PLC0415
    from crav1_2.critique import _find  # noqa: PLC0415
    from crav1_2.nominate import find  # noqa: PLC0415

    out = list(before or [])
    for word in words:
        upper = word.upper()
        if upper.startswith("FN-") or ids.is_id(word, "finding"):
            item = _find(state, word)["finding"]
        elif upper.startswith("NM-") or ids.is_id(word, "nomination"):
            item = find(state, word)["nomination"]
        else:
            raise EngineError(f"Refused: links names a finding (FN-1JA6) or a nomination (NM-1JA6), not {word}.")
        if item in out:
            raise EngineError(f"Refused: links names {word} twice, or the task already links it.")
        out.append(item)
    return out


def check_fields(fields: dict, kind: str = "task.created") -> dict:
    """The task fields, checked by the event table's own shapes for ``kind``. Refuses a bad value."""
    return {key: check(key, shape_of(kind, key), value, _refuse) for key, value in fields.items()}


def step_tasks(tasks: list[dict], step: str) -> list[dict]:
    """The tasks of one spec step: their ``step`` is it, or their ``covers`` names it."""
    return [task for task in tasks if task.get("step") == step or step in (task.get("covers") or [])]


def resolve_after(state: dict, slug: str, tasks: list[dict], after: list[str], own_step: str | None) -> list[str]:
    """The task ids the words after ``after`` name: tasks by id or handle, and earlier steps as their tasks."""
    handles = vm.task_handles(state)
    by_ref = {task["task"]: task for task in tasks}
    by_ref.update({handles[task["task"]]: task for task in tasks})
    waits: list[str] = []
    for ref in after:
        if STEP_ID.fullmatch(ref) and ref not in by_ref:
            if own_step and int(ref[1:]) >= int(own_step[1:]):
                raise EngineError(f"Refused: a task of {own_step} waits only on an earlier step, not {ref}.")
            found = step_tasks(tasks, ref)
            if not found:
                raise EngineError(f"Refused: step {ref} of {slug} has no tasks yet, so there is nothing to wait on.")
            for task in found:
                if task["task"] not in waits:
                    waits.append(task["task"])
            continue
        task = by_ref.get(ref)
        if task is None:
            known = ", ".join(handles[t["task"]] for t in tasks) or "none yet"
            raise EngineError(f"Refused: {ref} is not a task of {slug}. Its tasks: {known}.")
        if task["task"] in waits:
            raise EngineError(f"Refused: after names {ref} twice.")
        waits.append(task["task"])
    return waits


def plan(repo: Path, args: list[str]) -> dict:
    """What the word would write. Refuses a bad slug, a repeated label, an unknown or cyclic after, a bad field."""
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415

    found = parse(args)
    slug, label, fields = found["slug"], found["label"], found["fields"]
    require_init(repo)
    _check_step(repo, slug, fields.get("step"), found["after"])
    state = show_state(repo)
    slice_rec = vm.slices_by_slug(state).get(slug)
    tasks = [task for task in vm.slice_tasks(state, slice_rec["slice"]) if not task.get("removed")] if slice_rec else []
    handles = vm.task_handles(state)
    if slice_rec and TASK_REF.fullmatch(found["ref"]):
        return change_plan(state, slug, tasks, found)
    for task in tasks:
        if vm.label(state, task["task"]).strip().casefold() == label.casefold():
            raise EngineError(f"Refused: {slug} already has this task: {handles[task['task']]} "
                              f"{vm.label(state, task['task'])} ({task['task']}).")
    waits = resolve_after(state, slug, tasks, found["after"], fields.get("step"))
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
    data.update({key: fields[key] for key in FIELDS if key in fields})
    events.append(_event("task.created", data))
    links = resolve_links(state, found["links"])
    if links:
        events.append(_event("task.changed", {"task": data["task"], "links": links}))
    handle = f"T{len(vm.slice_tasks(state, slice_id)) + 1}" if slice_rec else "T1"
    return {"slug": slug, "label": label, "after": [handles[item] for item in waits], "new_slice": not slice_rec,
            "fields": fields, "events": events, "handle": handle, "yes": found["yes"], "links": links}


def change_plan(state: dict, slug: str, tasks: list[dict], found: dict) -> dict:
    """The one task.changed the change form would append: only the options said, checked by its own shapes."""
    handles = vm.task_handles(state)
    ref = found["ref"]
    task = next((t for t in tasks if ref in (t["task"], handles.get(t["task"]))), None)
    if task is None:
        known = ", ".join(handles[t["task"]] for t in tasks) or "none"
        _refuse(f"{ref} is not an active task of {slug}. Its active tasks: {known}.")
    task_id, handle = task["task"], handles[task["task"]]
    if not found["after"] and not found["raw"] and not found["links"]:
        _refuse(f"say what changes for {handle} of {slug}: at least one of {', '.join(OPTIONS)}. "
                "A new label is not set here.")
    fields = check_fields(found["raw"], "task.changed")
    data: dict = {"task": task_id}
    if found["links"]:
        data["links"] = resolve_links(state, found["links"], list(task.get("links") or []))
    shown: list[str] = []
    if found["after"]:
        waits = resolve_after(state, slug, tasks, found["after"], fields.get("step") or task.get("step"))
        if task_id in waits:
            _refuse(f"{handle} cannot wait on itself.")
        waits = check("after_tasks", shape_of("task.changed", "after_tasks"), waits, _refuse)
        trial_tasks = dict(state.get("tasks") or {})
        trial_tasks[task_id] = {**trial_tasks[task_id], "after_tasks": waits}
        cycle = _cycle({**state, "tasks": trial_tasks}, [task_id])
        if cycle:
            _refuse("the order would hold a cycle: " + " waits on ".join(handles.get(item, item) for item in cycle)
                    + ". Fix that order first.")
        data["after_tasks"] = waits
        shown = [handles[item] for item in waits]
    data.update({key: fields[key] for key in FIELDS if key in fields})
    return {"change": True, "slug": slug, "label": vm.label(state, task_id), "after": shown, "fields": fields,
            "events": [_event("task.changed", data)], "handle": handle, "task_id": task_id, "yes": found["yes"]}


def _check_step(repo: Path, slug: str, step: str | None, after: list[str]) -> None:
    """When the spec has a Steps section, a named step must be one of its steps."""
    from crav1_2.spec_steps import steps  # noqa: PLC0415

    path = Path(repo) / SPECS_DIR / slug / "spec.md"
    named = [ref for ref in ([step] if step else []) + list(after) if STEP_ID.fullmatch(ref)]
    if not named or not path.is_file():
        return
    known = [row["id"] for row in steps(path.read_text(encoding="utf-8"))]
    if not known:
        return
    for ref in named:
        if ref not in known:
            raise EngineError(f"Refused: the spec of {slug} has no step {ref}. Its steps: {', '.join(known)}.")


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


def fields_text(fields: dict) -> str:
    """The fields in one plain clause, as in `; step S1; covers AC1; checks unit, lint`."""
    out = ""
    for key in FIELDS:
        if key in fields:
            value = fields[key]
            out += f"; {key} {value if isinstance(value, str) else ', '.join(value)}"
    return out


def links_text(links: list[str] | None) -> str:
    """`; links FN-1JA6` for the finding and nomination handles a task fixes, or nothing."""
    from crav1_2.ids import handle  # noqa: PLC0415

    return f"; links {', '.join(handle(item) for item in links)}" if links else ""


def task_add_word(repo: Path, args: list[str]) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    found = plan(repo, args)
    slug = found["slug"]
    if found.get("change"):
        return _change_word(repo, found)
    waits = f", after {', '.join(found['after'])}" if found["after"] else ""
    what = f"{found['handle']} {found['label']}{waits}{fields_text(found['fields'])}{links_text(found.get('links'))}"
    first = (f"slice.created for {slug}, then " if found["new_slice"] else "") + (
        "task.changed (links) after " if found.get("links") else "")
    if not found["yes"]:
        ending = wt.run_next("Say yes to add the task; the skill adds yes to the same words:", "walk", "edit-task",
                             slug)
        return {"wrote": False, "slug": slug, "task": what,
                "text": f"Would add to {slug}: {what}. Would append {first}task.created, then rebuild "
                        f"{SPECS_DIR}/{slug}/tasks.md. Wrote nothing.\n",
                "ending": ending}
    append_events(repo, found["events"])
    wrote = _view(repo, slug)
    task_id = found["events"][-1]["data"]["task"]
    ending = wt.run_next("When the work for it is done, commit the named files:", "commit", None, slug)
    return {"wrote": True, "slug": slug, "task": task_id, "handle": found["handle"],
            "appended": [event["type"] for event in found["events"]], "views": wrote,
            "text": f"Added to {slug}: {what} ({task_id}). Appended {first}task.created.\n", "ending": ending}


def _change_word(repo: Path, found: dict) -> dict:
    """The change form: preview the one task.changed, or with yes append it and rebuild the slice's tasks.md."""
    from crav1_2.repo import append_events  # noqa: PLC0415

    slug, handle, task_id = found["slug"], found["handle"], found["task_id"]
    changes = ((f"; after {', '.join(found['after'])}" if found["after"] else "") + fields_text(found["fields"])
               + links_text(found["events"][0]["data"].get("links")))
    what = f"{handle} {found['label']}{changes}"
    if not found["yes"]:
        ending = wt.run_next("Say yes to change the task; the skill adds yes to the same words:", "walk",
                             "edit-task", slug)
        return {"wrote": False, "slug": slug, "task": what,
                "text": f"Would change in {slug}: {what}. Would append task.changed, then rebuild "
                        f"{SPECS_DIR}/{slug}/tasks.md. Fields not said stay as they are. Wrote nothing.\n",
                "ending": ending}
    append_events(repo, found["events"])
    wrote = _view(repo, slug)
    ending = wt.run_next("When the work for it is done, commit the named files:", "commit", None, slug)
    return {"wrote": True, "slug": slug, "task": task_id, "handle": handle, "appended": ["task.changed"],
            "views": wrote, "text": f"Changed in {slug}: {what} ({task_id}). Appended task.changed.\n",
            "ending": ending}


def _view(repo: Path, slug: str) -> list[str]:
    """Rebuild only this slice's tasks.md from the log, views on or off."""
    from crav1_2.view_run import log_tip, view_state, write_views  # noqa: PLC0415

    rel = f"{SPECS_DIR}/{slug}/tasks.md"
    return write_views(repo, view_state(repo), upto=log_tip(repo), only={rel})["wrote"]
