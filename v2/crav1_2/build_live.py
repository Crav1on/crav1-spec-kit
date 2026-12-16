"""``build live``: run a live task only after a recorded yes (2.0.0-alpha.23, C097).

- ``build live <slug> <T> mark [repo <name>] [yes]``: marks the task as one that runs live. Appends
  ``approval.requested`` (role ``live``, ``holds`` the task, ``slice``). While it is open the task is held
  (``view_model.task_state``), ``build next`` lists it under Waiting as needing the live yes, and ``build launch``
  refuses it: a headless build cannot ask for a yes.
- ``build live <slug> <T> approve [repo <name>] [yes]``: appends ``approval.recorded`` (role ``live``) for the
  task's open live approval. The event itself is the recorded stamp, so the skill runs it only after it has run
  the script's dry run, shown it, and the user has said the live yes. Refused when the task is not marked, or its
  live yes is already recorded.

The engine never runs the dry run or the live step; the skill and the worker do. Without ``yes`` each word prints
what it would append and writes nothing.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.claims import me, run_next, task_done
from crav1_2.errors import EngineError
from crav1_2.ids import new_id

LIVE_ROLE = "live"
WORDS = ("mark", "approve")
USAGE = "build live <slug> <T> mark|approve [repo <name>]; yes at the end does it"
WAITING = "needs the live yes"


def live_approvals(state: dict, task_id: str) -> list[dict]:
    """Every live approval that holds the task, oldest first."""
    found = [rec for rec in (state.get("approvals") or {}).values()
             if rec.get("role") == LIVE_ROLE and task_id in (rec.get("holds") or [])]
    return sorted(found, key=lambda rec: (rec.get("at", ""), rec["approval"]))


def waiting_line(slug: str, handle: str) -> str:
    """What ``build next`` says for a task held by an open live approval."""
    return (f"{WAITING}: run its dry run, show it, then record the yes: "
            f"`build live {slug} {handle} approve`")


def live_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    if len(rest) != 3 or rest[2] not in WORDS:
        raise EngineError(f"Refused: {USAGE}.")
    slug, ref, word = rest
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no tasks yet. Add one: `task-add {slug} \"<label>\"`.")
    task = sg.task_refs(state, slice_rec, [ref], slug)[0]
    rec = (state.get("tasks") or {}).get(task) or {}
    if rec.get("removed"):
        raise EngineError(f"Refused: {ref} is removed from {slug}.")
    if task_done(state, task):
        raise EngineError(f"Refused: {ref} is done; a done task is not run live again.")
    handle = vm.task_handles(state).get(task, ref)
    found = live_approvals(state, task)
    opened = [item for item in found if not item.get("recorded")]
    if word == "mark":
        if opened:
            raise EngineError(f"Refused: {handle} is already marked live and waits for the live yes. After its dry "
                              f"run: `build live {slug} {handle} approve`.")
        if found:
            raise EngineError(f"Refused: {handle} already has its live yes recorded; it is ready to build.")
        data = {"approval": new_id("approval"), "role": LIVE_ROLE, "holds": [task], "slice": slice_rec["slice"]}
        kind = "approval.requested"
        what = (f"mark {handle} as a task that runs live: it is held until the live yes is recorded, and "
                "build launch refuses it. Appends approval.requested (role live)")
        after = ("When the task comes up, the skill runs its dry run, shows it and asks the live yes:",
                 f"build next {slug}")
    else:
        if not found:
            raise EngineError(f"Refused: {handle} is not marked live, so there is no live yes to record. Mark it "
                              f"first: `build live {slug} {handle} mark`.")
        if not opened:
            raise EngineError(f"Refused: {handle}'s live yes is already recorded; it is ready to build.")
        me(project)  # the stamp names a person: git user.name, never invented
        data = {"approval": opened[0]["approval"], "role": LIVE_ROLE}
        kind = "approval.recorded"
        what = (f"record the live yes for {handle} (after its dry run was shown): the hold clears and the task is "
                "ready again. Appends approval.recorded (role live)")
        after = ("Build it; the worker does the live step:", f"build next {slug} task {handle}")
    if not yes:
        return {"wrote": False, "task": task, "word": word, "text": f"Would {what}. Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"build live {slug} {handle} {word}")])}
    append_events(project, [sg.event(kind, data)])
    return {"wrote": True, "task": task, "word": word, "approval": data["approval"], "appended": [kind],
            "text": f"Did {what.replace('Appends', 'appended', 1)}.\n", "ending": run_next([after])}
