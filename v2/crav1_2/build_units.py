"""The units of a build walk (2.0.0-alpha.23, decision N): ``build stop`` and ``build split``.

- ``build stop <slug> <T> reason <word> handover-file <path> [repo <name>] [yes]``: a task that ends without a
  good commit. Appends ``verify.recorded`` (result ``unverified``, how ``stopped: <reason>``) with the checked
  handover. Reasons: ``handover.STOP_REASONS``.
- ``build split <slug> <T> into "<label>" "<label>"... [yes]``: the fix for an overrun (never compact
  mid-task). One ``task.created`` per label (the first after the old task's own waits, each next after the one
  before), one ``task.changed`` for every task that waited on the old task so it waits on the last new one, and
  ``task.removed`` for the old task with ``replaced_by`` the first new one. The new tasks have no branch record;
  ``build next`` places them.

Without ``yes`` each prints what it would append and writes nothing.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import handover as ho
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.claims import ordered_events, run_next, task_done
from crav1_2.errors import EngineError
from crav1_2.ids import new_id


def _one_task(state: dict, slice_rec: dict | None, ref: str, slug: str) -> str:
    task = sg.task_refs(state, slice_rec, [ref], slug)[0]
    rec = (state.get("tasks") or {}).get(task) or {}
    if rec.get("removed"):
        raise EngineError(f"Refused: {ref} is removed from {slug}.")
    if task_done(state, task):
        raise EngineError(f"Refused: {ref} is done; there is nothing to stop or split.")
    return task


def stop_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    if len(rest) != 6 or rest[2] != "reason" or rest[4] != "handover-file":
        raise EngineError("Refused: build stop <slug> <T> reason <word> handover-file <path>. Reasons: "
                          + ", ".join(ho.STOP_REASONS) + ".")
    slug, ref, reason, raw = rest[0], rest[1], rest[3], rest[5]
    if reason not in ho.STOP_REASONS:
        raise EngineError(f"Refused: {reason} is not a stop reason. Reasons: {', '.join(ho.STOP_REASONS)}.")
    state, slice_rec = sg.slice_of(project, slug)
    root, _repo_name = sg.code_root(project, name)
    task = _one_task(state, slice_rec, ref, slug)
    path, text = ho.read_file(raw)
    kit_top = Path(sg.out(project, "rev-parse", "--show-toplevel") or project)
    ho.outside_repos(path, [root, kit_top, Path(project)], raw)
    block = ho.check(text)
    handle = vm.task_handles(state).get(task, ref)
    data = {"task": task, "result": "unverified", "how": ho.STOPPED + reason, "handover": block}
    waiting = ""
    if reason == "overrun":
        after = ("Split it into smaller tasks (never compact mid-task):", f"build split {slug} {handle} into "
                 "\"<label>\" \"<label>\"")
    elif reason == "needs_yes":
        after, waiting = _needs_yes(state, slug, task, handle)
    else:
        after = ("See what can be built now:", f"build next {slug}")
    if not yes:
        return {"wrote": False, "task": task, "reason": reason,
                "text": f"Would record {handle} as stopped: {reason}, with the handover:\n"
                        + "".join(f"    {line}\n" for line in block.split("\n"))
                        + waiting + "Appends verify.recorded (unverified). Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"build stop {slug} {handle} reason {reason}")])}
    append_events(project, [sg.event("verify.recorded", data)])
    return {"wrote": True, "task": task, "reason": reason, "appended": ["verify.recorded"],
            "text": f"Recorded {handle} as stopped: {reason}. Appended verify.recorded with the handover.\n" + waiting,
            "ending": run_next(after if isinstance(after, list) else [after])}


def _needs_yes(state: dict, slug: str, task: str, handle: str) -> tuple[list[tuple[str, str]], str]:
    """C046: ``needs_yes`` is waiting, not blocked. With an approval that holds the task, Waiting names that person's
    yes; with none, the card offers to write the approval item or leave it. Run next is the draft request, then
    record-approval."""
    held = [rec for rec in (state.get("approvals") or {}).values()
            if task in (rec.get("holds") or []) and not rec.get("recorded") and not rec.get("skipped")
            and rec.get("role") != "live"]
    if held:
        who = ", ".join(f"the yes of {rec.get('role')}" for rec in held)
        text = f"Waiting, not blocked: {handle} waits for {who}.\n"
    else:
        text = (f"Waiting, not blocked: {handle} needs a person's yes, and no approval item holds it yet.\n"
                "Card: Write an approval item that holds this task?\n"
                f"- **write the item** (Recommended): one approval request goes into the event log; {handle} waits "
                "for that person's yes.\n"
                "- **leave it**: nothing is written; the task stays stopped until you say how to go on.\n")
    after = [("Draft the request to that person, printed in chat and never sent:",
              f"question draft {slug} as-mail"),
             ("When the yes comes, record it:", f"question approval {slug}"
              + ("" if held else f" request \"<role>\" holds {handle}"))]
    return after, text


def _split_words(rest: list[str]) -> tuple[str, str, list[str]]:
    if len(rest) < 3 or rest[2] != "into":
        raise EngineError("Refused: build split <slug> <T> into \"<label>\" \"<label>\"....")
    labels = [" ".join(label.split()) for label in rest[3:]]
    if len(labels) < 2:
        raise EngineError("Refused: a split makes two or more tasks: into \"<label>\" \"<label>\"....")
    for label in labels:
        if not label or len(label) > 300:
            raise EngineError("Refused: each label is one line of words, as in \"Parse the header\".")
    if len({label.casefold() for label in labels}) != len(labels):
        raise EngineError("Refused: the split repeats a label; each new task needs its own.")
    return rest[0], rest[1], labels


def split_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.task_add import _view  # noqa: PLC0415

    slug, ref, labels = _split_words(rest)
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    task = _one_task(state, slice_rec, ref, slug)
    status = ho.unit_status(state, task, ho.latest_handovers(ordered_events(project)))
    if status["word"] == "built":
        raise EngineError(f"Refused: {ref} is built; a built task is not split. Add the rest as a new task: "
                          f"`task-add {slug} \"<label>\" after {ref}`.")
    tasks = [rec for rec in vm.slice_tasks(state, slice_rec["slice"]) if not rec.get("removed")]
    existing = {vm.label(state, rec["task"]).strip().casefold() for rec in tasks if rec["task"] != task}
    for label in labels:
        if label.casefold() in existing:
            raise EngineError(f"Refused: {slug} already has a task \"{label}\".")
    old = state["tasks"][task]
    events, made = [], []
    waits = list(old.get("after_tasks") or [])
    # Tasks made in one second sort by id (view_model.slice_tasks): ids in label order keep the handles in order.
    fresh = sorted(new_id("task") for _label in labels)
    for label, new in zip(labels, fresh):
        data = {"task": new, "slice": slice_rec["slice"], "label": label}
        if waits:
            data["after_tasks"] = waits
        events.append(sg.event("task.created", data))
        made.append(new)
        waits = [new]
    moved = []
    for rec in tasks:
        if task in (rec.get("after_tasks") or []):
            after = []
            for dep in rec["after_tasks"]:
                dep = made[-1] if dep == task else dep
                if dep not in after:
                    after.append(dep)
            events.append(sg.event("task.changed", {"task": rec["task"], "after_tasks": after}))
            moved.append(rec["task"])
    events.append(sg.event("task.removed", {"task": task, "replaced_by": made[0]}))
    handles = vm.task_handles(state)
    count = len(vm.slice_tasks(state, slice_rec["slice"]))
    new_handles = [f"T{count + index}" for index in range(1, len(labels) + 1)]
    lines = [f"{h} {label}" + (f" (after {new_handles[i - 1]})" if i else "") for i, (h, label)
             in enumerate(zip(new_handles, labels))]
    moved_text = ", ".join(handles.get(item, item) for item in moved)
    what = (f"split {ref} into {', '.join(new_handles)}:\n" + "".join(f"- {line}\n" for line in lines)
            + (f"{moved_text} will wait on {new_handles[-1]}.\n" if moved else "")
            + f"Appends {len(labels)} task.created, {len(moved)} task.changed and task.removed for {ref}.")
    if not yes:
        return {"wrote": False, "task": task, "labels": labels, "text": f"Would {what} Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"build split {slug} {ref} into ...")])}
    append_events(project, events)
    views = _view(project, slug)
    return {"wrote": True, "task": task, "new_tasks": made, "moved": moved, "views": views,
            "appended": [event["type"] for event in events],
            "text": f"Did {what.replace('Appends', 'Appended', 1)}\n",
            "ending": run_next([("Place the new tasks on a branch:", f"build next {slug}")])}
