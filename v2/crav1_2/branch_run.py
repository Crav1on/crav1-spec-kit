"""The branch run's own checks (C096): ``build guard``, ``build after`` and the stacking lines of ``build next``.

A whole-branch run is the caller's one ``claim.taken`` on every open task of the branch (``claim take``); the event
log records the run, so there is no progress file (owner decision 2026-12-26).

- ``build guard <slug> branch <name> [yes]`` runs before each task. It stops when someone else claimed one of the
  run's tasks, or changed one (``task.changed``, ``task.removed`` or ``item.renamed`` written for another person)
  since the run's claim was taken. Then it catches the branch up the one way every push does
  (``ship_git.catch_up``): fetch, and merge the remote's copy and the recorded base in when they have commits the
  branch lacks, never a rebase. Without ``yes`` it says what it would merge and writes nothing; with ``yes`` (the
  run's start yes covers it) it merges, and a conflict is a stop with the files listed.
- ``build after <slug> <T> green|red|out-of-scope|push-rejected|conflict`` (read-only) decides fix, continue or
  stop after a task. A red try is recorded as it is now, ``build stop <slug> <T> reason needs_fix`` (a
  ``verify.recorded`` with ``how: stopped: needs_fix``); a fair try is three of them since the run's claim, then the
  run stops. An out-of-scope change, a rejected push and a sync conflict are stops at once.
- ``stack_lines`` (``build next``): a recorded branch cut from another work branch that is not merged gets a
  ``Cut from:`` line and the ordered merge list; a task that waits only on a built task of another, unmerged
  branch is told it can be cut from that branch (``ship branch <slug> from-branch <branch>``).
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import claims as cl
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError

FAIR_TRY = 3
OUTCOMES = ("green", "red", "out-of-scope", "push-rejected", "conflict")
CHANGES = ("task.changed", "task.removed", "item.renamed")
NEEDS_FIX = "stopped: needs_fix"
_WAITS_BRANCH = re.compile(r"^waits for branch (\S+) to merge \((\S+)\)$")


def _slug_branch(rest: list[str], word: str) -> tuple[str, str]:
    if len(rest) != 3 or rest[1] != "branch":
        raise EngineError(f"Refused: build {word} takes the slug, then branch <name>, as in "
                          f"`build {word} <slug> branch feat/<slug>`.")
    return rest[0], rest[2]


def _run_claim(project: Path, state: dict, slice_rec: dict | None, slug: str, branch: str,
               repo_name: str | None, events: list[dict]) -> tuple[str, dict]:
    caller = cl.me(project)
    recs = cl.branch_group(state, branch, repo_name, slice_rec["slice"] if slice_rec else "")
    if not recs:
        raise EngineError(f"Refused: the log has no record of branch {branch} for {slug}.")
    mine = cl.own_claim(state, {rec["branch"] for rec in recs}, caller, events=events)
    if mine is None:
        raise EngineError(f"Refused: you hold no claim on {branch}, so no run is going on there. A branch run starts "
                          f"with its claim: `claim take {slug} branch {branch}`.")
    return caller, mine


def guard_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    slug, branch = _slug_branch(rest, "guard")
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    events = cl.ordered_events(project)
    caller, mine = _run_claim(project, state, slice_rec, slug, branch, repo_name, events)
    handles = vm.task_handles(state)
    run_tasks = list(mine.get("tasks") or [])
    stops = [f"{handles.get(task, task)} is claimed by {rec.get('owner')} until {rec.get('until')}"
             for task, rec in cl.others_on(state, run_tasks, caller)]
    start = cl.claim_positions(events).get(mine["claim"], 0)
    for event in events[start + 1:]:
        data = event.get("data") or {}
        task = data.get("task") or data.get("item")
        if event["type"] in CHANGES and task in run_tasks and event.get("for") != caller:
            stops.append(f"{handles.get(task, task)} was changed by {event.get('for') or 'someone else'} since the "
                         f"run started ({event['type']})")
    ending_stop = cl.run_next([("Stop the run and show the user why; see who holds what:", f"claim list {slug}")])
    if stops:
        return {"wrote": False, "go": False, "stops": stops,
                "text": "Stopped before the next task:\n" + "".join(f"- {line}\n" for line in stops),
                "ending": ending_stop}
    if sg.current(root) != branch:
        raise EngineError(f"Refused: the work tree is not on {branch}. Switch to it before the next task.")
    remote_name = sg.remote(root)
    sources = sg.catch_up_sources(project, root, repo_name, branch, remote_name)
    if not yes:
        fetch = f"fetch {remote_name}, then " if remote_name else ""
        return {"wrote": False, "go": True, "stops": [],
                "text": f"No one else claimed or changed the run's tasks. Would {fetch}merge "
                        f"{' and '.join(sources) or 'nothing'} into {branch} where they have commits it lacks, by "
                        "merge only, never a rebase. Wrote nothing.\n",
                "ending": cl.run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                        f"build guard {slug} branch {branch}")])}
    try:
        done = sg.catch_up(project, root, repo_name, branch, remote_name, sources) if sources else \
            {"wrote": False, "merged": [], "text": f"{branch} has nothing to catch up from.\n"}
    except EngineError as exc:
        return {"wrote": False, "go": False, "stops": [f"sync: {exc.message}"],
                "text": f"Stopped before the next task: the catch-up could not run: {exc.message}\n",
                "ending": ending_stop}
    if done.get("stopped"):
        return {"wrote": True, "go": False, "stops": ["sync conflict"], "conflicts": done.get("conflicts"),
                "text": "Stopped before the next task: sync conflict.\n" + done["text"],
                "ending": cl.run_next([("Settle the files, then commit the merge with them named:",
                                        sg.command_for("commit", slug))])}
    return {"wrote": bool(done.get("merged")), "go": True, "stops": [], "merged": done.get("merged") or [],
            "text": "No one else claimed or changed the run's tasks. " + done["text"],
            "ending": cl.run_next([("Build the next task:", f"build next {slug} branch {branch}")])}


def attempts(events: list[dict], task: str, since: int = 0) -> int:
    """The red tries of one task since position ``since``: each is a recorded ``build stop ... reason needs_fix``."""
    return sum(1 for event in events[since:] if event["type"] == "verify.recorded"
               and (event.get("data") or {}).get("task") == task
               and (event.get("data") or {}).get("how") == NEEDS_FIX)


def after_word(project: Path, rest: list[str], name: str | None) -> dict:
    if len(rest) not in (3, 5) or rest[2] not in OUTCOMES or (len(rest) == 5 and rest[3] != "branch"):
        raise EngineError(f"Refused: build after <slug> <T> {'|'.join(OUTCOMES)} [branch <name>].")
    slug, ref, outcome = rest[0], rest[1], rest[2]
    state, slice_rec = sg.slice_of(project, slug)
    sg.code_root(project, name)
    task = sg.task_refs(state, slice_rec, [ref], slug)[0]
    handle = vm.task_handles(state).get(task, ref)
    events = cl.ordered_events(project)
    caller = cl.me(project)
    mine = [rec for rec in cl.active_claims(state).values() if rec.get("owner") == caller
            and task in (rec.get("tasks") or [])]
    since = min((cl.claim_positions(events).get(rec["claim"], 0) for rec in mine), default=0)
    tries = attempts(events, task, since)
    resume = f"build next {slug}" + (f" branch {rest[4]}" if len(rest) == 5 else "")
    stops = {"out-of-scope": "the change went outside the task",
             "push-rejected": "the push was rejected",
             "conflict": "sync conflict"}
    if outcome == "green":
        decision, why = "continue", f"{handle} is green: go on with the next task"
        ending = cl.run_next([("Guard, then build the next task:", resume)])
    elif outcome == "red" and tries == 0:
        raise EngineError(f"Refused: no red try of {handle} is recorded yet. Record it first: `build stop {slug} "
                          f"{handle} reason needs_fix handover-file <path>`.")
    elif outcome == "red" and tries < FAIR_TRY:
        decision, why = "fix", (f"{handle} is red after try {tries} of {FAIR_TRY}: resume its worker with the word "
                                "fix")
        ending = cl.run_next([("Resume the task with fix:", resume)])
    elif outcome == "red":
        decision, why = "stop", (f"{handle}: tests or lint are still red after a fair try of {FAIR_TRY} attempts; "
                                 "the run stops here")
        ending = cl.run_next([("Stop the run and show the user the task's first left line:", resume)])
    else:
        decision, why = "stop", f"{handle}: {stops[outcome]}; the run stops here"
        ending = cl.run_next([("Stop the run and show the user why:", resume)])
    return {"wrote": False, "task": task, "outcome": outcome, "tries": tries, "decision": decision,
            "text": f"{why}.\n", "ending": ending}


def _merge_chain(state: dict, rec: dict) -> list[str]:
    """The branch names in merge order, ending with ``rec``: each unmerged work-branch base first."""
    chain, seen = [rec.get("name")], {rec.get("name")}
    current = rec
    while True:
        base = current.get("base")
        parent = next((item for item in (state.get("branches") or {}).values() if item.get("name") == base
                       and item.get("repo") == current.get("repo") and not item.get("deleted")), None)
        if parent is None or base in seen or cl.merged_branch(state, cl.group_ids(state, base, parent.get("repo"))):
            return chain
        chain.insert(0, base)
        seen.add(base)
        current = parent


def stack_lines(plan: dict) -> list[str]:
    """``Cut from:`` lines and the ordered merge list for stacked branches (C096). Reads the folded log only."""
    state, slug = plan["state"], plan["slug"]
    lines: list[str] = []
    for rec in sorted((state.get("branches") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["branch"])):
        if rec.get("slice") != plan["slice"] or rec.get("deleted") or rec.get("missing"):
            continue
        chain = _merge_chain(state, rec)
        if len(chain) > 1:
            line = f"Cut from: {chain[-2]} (not merged yet). Merge order: {', then '.join(chain)}."
            if line not in lines:
                lines.append(line)
    handles = plan["handles"]
    by_handle = {value: key for key, value in handles.items()}
    for row in plan["waiting"]:
        found = _WAITS_BRANCH.match(row["why"])
        if not found:
            continue
        other, dep = found.group(1), by_handle.get(found.group(2), found.group(2))
        tasks = state.get("tasks") or {}
        built = (plan["statuses"].get(dep) or {}).get("word") == "built" or \
            ((tasks.get(dep) or {}).get("verify") or {}).get("result") == "verified"
        if built:
            lines.append(f"Cut from: {other}: {row['handle']} needs the unmerged code of {found.group(2)}; start its "
                         f"branch on it: `ship branch {slug} from-branch {other}`. Merge order: {other}, then the new "
                         "branch.")
    return lines
