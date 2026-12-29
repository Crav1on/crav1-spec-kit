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

    if len(rest) < 6 or rest[2] != "reason" or rest[4] != "handover-file":
        raise EngineError("Refused: build stop <slug> <T> reason <word> handover-file <path>. Reasons: "
                          + ", ".join(ho.STOP_REASONS) + ".")
    slug, ref, reason, raw = rest[0], rest[1], rest[3], rest[5]
    if reason not in ho.STOP_REASONS:
        raise EngineError(f"Refused: {reason} is not a stop reason. Reasons: {', '.join(ho.STOP_REASONS)}.")
    if len(rest) > 6 and reason != NEEDS_YES:
        raise EngineError("Refused: build stop <slug> <T> reason <word> handover-file <path>; only needs_yes takes "
                          f"role and item. Reasons: {', '.join(ho.STOP_REASONS)}.")
    if reason == NEEDS_YES:
        return _needs_yes(project, rest, name, yes)
    state, slice_rec = sg.slice_of(project, slug)
    root, _repo_name = sg.code_root(project, name)
    task = _one_task(state, slice_rec, ref, slug)
    path, text = ho.read_file(raw)
    kit_top = Path(sg.out(project, "rev-parse", "--show-toplevel") or project)
    ho.outside_repos(path, [root, kit_top, Path(project)], raw)
    block = ho.check(text)
    handle = vm.task_handles(state).get(task, ref)
    data = {"task": task, "result": "unverified", "how": ho.STOPPED + reason, "handover": block}
    if reason == "overrun":
        after = ("Split it into smaller tasks (never compact mid-task):", f"build split {slug} {handle} into "
                 "\"<label>\" \"<label>\"")
    else:
        after = ("See what can be built now:", f"build next {slug}")
    if not yes:
        return {"wrote": False, "task": task, "reason": reason,
                "text": f"Would record {handle} as stopped: {reason}, with the handover:\n"
                        + "".join(f"    {line}\n" for line in block.split("\n"))
                        + "Appends verify.recorded (unverified). Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"build stop {slug} {handle} reason {reason}")])}
    append_events(project, [sg.event("verify.recorded", data)])
    return {"wrote": True, "task": task, "reason": reason, "appended": ["verify.recorded"],
            "text": f"Recorded {handle} as stopped: {reason}. Appended verify.recorded with the handover.\n",
            "ending": run_next([after])}


# needs_yes (C046, 1.x build-tasks approval-needed.md): a named person's yes is not on record. The task waits for it;
# it is not blocked. The card offers the approval item: write the item (approval.requested) or leave it.
NEEDS_YES = "needs_yes"
ITEM_CHOICES = {"write": "write the item", "leave": "leave it"}


def _stop_extras(words: list[str], slug: str, ref: str) -> tuple[str | None, str | None]:
    """(role, item choice) from ``role <role> [item write|leave]``."""
    usage = (f"`build stop {slug} {ref} reason needs_yes handover-file <path> role \"<role>\" [item write|leave]`")
    choice = None
    if "item" in words:
        at = words.index("item")
        if words[at + 1:] not in (["write"], ["leave"]):
            raise EngineError(f"Refused: item takes write (write the item) or leave (leave it). Words: {usage}.")
        choice, words = words[at + 1], words[:at]
    if not words and choice is None:
        return None, None
    if not words or words[0] != "role" or not " ".join(words[1:]).strip():
        raise EngineError(f"Refused: needs_yes names whose yes the task waits for. Words: {usage}.")
    return " ".join(" ".join(words[1:]).split()), choice


def _needs_yes(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    """``build stop ... reason needs_yes ... role <role> [item write|leave] [yes]``: the stop, and the approval item
    card. The stop never records the yes and never writes an ``Approved:`` line: that is record-approval."""
    from crav1_2 import words as wt  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    slug, ref, raw = rest[0], rest[1], rest[5]
    role, choice = _stop_extras(list(rest[6:]), slug, ref)
    state, slice_rec = sg.slice_of(project, slug)
    root, _repo_name = sg.code_root(project, name)
    task = _one_task(state, slice_rec, ref, slug)
    path, text = ho.read_file(raw)
    kit_top = Path(sg.out(project, "rev-parse", "--show-toplevel") or project)
    ho.outside_repos(path, [root, kit_top, Path(project)], raw)
    block = ho.check(text)
    handle = vm.task_handles(state).get(task, ref)
    label = vm.label(state, task)
    if role is None:
        return _needs_yes_unnamed(project, slug, task, handle, label, block, yes)
    same = " ".join(role.split()).casefold()
    item = next((rec for rec in sorted((state.get("approvals") or {}).values(),
                                       key=lambda rec: (rec.get("at", ""), rec["approval"]))
                 if not rec.get("missing") and not rec.get("recorded") and task in (rec.get("holds") or [])
                 and " ".join(str(rec.get("role") or "").split()).casefold() == same), None)
    stop = sg.event("verify.recorded", {"task": task, "result": "unverified", "how": ho.STOPPED + NEEDS_YES,
                                        "handover": block})
    waiting = (f"Waiting: the yes of {role} for {handle} ({label}). {handle} is waiting, not blocked; it stays "
               "unticked until the yes is on record.")
    events, card = [stop], None
    if item is not None:
        shown = (f"record {handle} as stopped: needs_yes. The approval {ids_handle(item)} already waits for the yes of "
                 f"{role} and holds {handle}; no second item is written")
    else:
        card = (f"Card: Write the Approval needed item: the yes of {role} to {label}, holding {handle}?\n"
                f"- write the item (Recommended): `item write`; appends approval.requested (role {role}, holds "
                f"{handle}) with the stop. The yes itself is recorded later with record-approval.\n"
                "- leave it: `item leave`; only the stop is recorded.\n")
        shown = f"record {handle} as stopped: needs_yes"
        if choice == "write":
            data = {"approval": new_id("approval"), "role": role, "holds": [task], "slice": slice_rec["slice"],
                    "what": label}
            events.append(sg.event("approval.requested", data))
            shown += f", and write the Approval needed item: the yes of {role}, holding {handle}"
        elif choice == "leave":
            shown += ", and leave the Approval needed item unwritten"
    kinds = " and ".join(event["type"] for event in events)
    if item is not None or choice == "write":
        after = wt.run_next("That yes is not on record yet; record it when it comes:", "walk", "record-approval", slug)
    else:
        after = wt.run_next("That approval is not asked for yet; this drafts the request:", "walk", "record-approval",
                            slug, "request", f"\"{role}\"", "holds", handle)
    if not yes or (card is not None and choice is None):
        missing = (f"Missing choice: say {' or '.join(f'`item {key}` ({text})' for key, text in ITEM_CHOICES.items())}. "
                   if yes else "")
        return {"wrote": False, "task": task, "reason": NEEDS_YES, "card_text": card, "waiting": waiting,
                "text": f"{missing}Would {shown}, with the handover:\n"
                        + "".join(f"    {line}\n" for line in block.split("\n"))
                        + f"{waiting}\nWould append {kinds}. Wrote nothing.\n",
                "ending": run_next([("Say the choice and yes; the skill adds them to the same words:",
                                     f"build stop {slug} {handle} reason {NEEDS_YES}")])}
    append_events(project, events)
    return {"wrote": True, "task": task, "reason": NEEDS_YES, "appended": [event["type"] for event in events],
            "waiting": waiting, "approval": events[1]["data"]["approval"] if len(events) > 1 else None,
            "text": f"Did: {shown}. Appended {kinds}.\n{waiting}\n", "ending": after}


def _needs_yes_unnamed(project: Path, slug: str, task: str, handle: str, label: str, block: str, yes: bool) -> dict:
    """needs_yes with no role named: the stop only. Nobody is named to give the yes yet, so no item is offered."""
    from crav1_2 import words as wt  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    waiting = (f"Waiting: a person's yes for {handle} ({label}). Nobody is named to give it yet. {handle} is "
               "waiting, not blocked.")
    after = wt.run_next("That approval is not asked for yet; name the role, and this drafts the request:", "walk",
                        "record-approval", slug, "request", "\"<role>\"", "holds", handle)
    if not yes:
        return {"wrote": False, "task": task, "reason": NEEDS_YES, "card_text": None, "waiting": waiting,
                "text": f"Would record {handle} as stopped: needs_yes, with the handover:\n"
                        + "".join(f"    {line}\n" for line in block.split("\n"))
                        + f"{waiting}\nAppends verify.recorded (unverified). Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"build stop {slug} {handle} reason {NEEDS_YES}")])}
    append_events(project, [sg.event("verify.recorded", {"task": task, "result": "unverified",
                                                         "how": ho.STOPPED + NEEDS_YES, "handover": block})])
    return {"wrote": True, "task": task, "reason": NEEDS_YES, "appended": ["verify.recorded"], "waiting": waiting,
            "text": f"Recorded {handle} as stopped: needs_yes. Appended verify.recorded with the handover.\n"
                    f"{waiting}\n", "ending": after}


def ids_handle(rec: dict) -> str:
    from crav1_2.ids import handle  # noqa: PLC0415

    return handle(rec["approval"])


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
