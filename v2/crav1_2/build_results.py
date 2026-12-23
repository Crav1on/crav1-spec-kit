"""Runs and results (2.0.0-alpha.23; C087 part, C093, C096 resume, C098): status, result, tick.

- ``build status <slug> [branch <name>]`` (read-only): for a launched run only (the in-session walk needs no
  launcher). Asks ``<launcher> status`` and says, in plain words, the latest run of the branch and what is next.
- ``build result <slug> [branch <name>] [no-run] [yes]``: after a run ended (or, with ``no-run``, after an
  in-session walk). Reads the run's result line, the branch's pull request and its checks (the existing read
  path: ``host_write.find_pr`` and the ``ci-status`` read), and appends only what the log does not have yet:
  ``branch.created``, ``pr.opened``, and ``claim.released`` for the caller's claim, whose why carries the
  result in one line (no new event type: the checks are recorded in that line). Tasks are not ticked here.
- ``build tick <slug> [<T>...] [yes]``: ``task.ticked`` (seen host) for tasks whose branch's pull request is
  recorded merged, and, in the same batch, ``claim.released`` (finished) for the claims that finished. Since
  2.0.0-alpha.38 a task ticks when it is verified (``verify record``, ``seen: verify``); this word stays as the
  merge safety net that ``ship merge`` calls.

No word here writes to a host.
"""

from __future__ import annotations

import json
from pathlib import Path

from crav1_2 import build_run as br
from crav1_2 import claims as cl
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError

ACTIVE = ("queued", "preparing", "running", "publishing")
STOPPED = ("failed", "timed_out", "cost_capped", "limit_reached", "cancelled", "lost")
STATE_WORDS = {
    "queued": "is queued", "preparing": "is being prepared", "running": "is running", "publishing": "is publishing",
    "succeeded": "succeeded", "succeeded_not_pushed": "succeeded but did not push", "failed": "failed",
    "timed_out": "ran out of time", "cost_capped": "reached its cost cap", "limit_reached": "reached a limit",
    "cancelled": "was cancelled", "lost": "was lost by the build machine",
}
WHY_CUT = 300


def _branch_words(rest: list[str], word: str, extra: tuple[str, ...] = ()) -> tuple[str, str | None, set[str]]:
    if not rest:
        raise EngineError(f"Refused: build {word} takes the slice slug.")
    slug, words, flags = rest[0], list(rest[1:]), set()
    branch = None
    while words:
        key = words.pop(0)
        if key == "branch" and words and branch is None:
            branch = words.pop(0)
        elif key in extra and key not in flags:
            flags.add(key)
        else:
            raise EngineError(f"Refused: build {word} takes the slug, then optional branch <name>"
                              + "".join(f" and {item}" for item in extra) + f". Got {key}.")
    return slug, branch, flags


def _where(project: Path, slug: str, branch: str | None, name: str | None) -> dict:
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no tasks yet, so no branch to read.")
    if branch is None:
        live = [rec for rec in (state.get("branches") or {}).values()
                if rec.get("slice") == slice_rec["slice"] and rec.get("repo") == repo_name and not rec.get("deleted")]
        live.sort(key=lambda rec: (rec.get("at", ""), rec["branch"]))
        if not live:
            raise EngineError(f"Refused: the log has no branch of {slug}. Name it: branch <name>.")
        branch = live[-1]["name"]
    return {"state": state, "slice": slice_rec["slice"], "root": root, "repo": repo_name, "branch": branch,
            "records": cl.branch_group(state, branch, repo_name, slice_rec["slice"]),
            "ids": cl.group_ids(state, branch, repo_name)}


def _json_answer(stdout: str) -> dict | None:
    try:
        found = json.loads(stdout)
        return found if isinstance(found, dict) else None
    except json.JSONDecodeError:
        return br.last_json(stdout)


def latest_run(root: Path, branch: str) -> dict | None:
    """The latest run of the branch the launcher knows (active and recent), or None. Refuses a bad answer."""
    code, stdout, stderr = br.call(["status"], br.STATUS_TIMEOUT)
    found = _json_answer(stdout)
    if code != 0 or found is None:
        raise EngineError(f"Refused: the launcher's status could not be read: {br.said(found, stdout, stderr)}. "
                          "Nothing was recorded.")
    try:
        mine = br.repo_slug(root)
    except EngineError:
        mine = None
    runs = []
    for group in ("active", "recent"):
        for run in found.get(group) or []:
            if isinstance(run, dict) and run.get("branch") == branch and run.get("run_id") \
                    and (mine is None or not run.get("repo") or run.get("repo") == mine):
                runs.append(run)
    runs.sort(key=lambda run: str(run["run_id"]))
    return runs[-1] if runs else None


def say(run: dict, slug: str, branch: str) -> tuple[str, list[tuple[str, str]]]:
    """The run's state in plain words, and the Run next entries."""
    state = str(run.get("state") or "unknown")
    head = f"Run {run['run_id']} on {branch} {STATE_WORDS.get(state, state)}"
    where = f" ({run['summary_line']})" if run.get("summary_line") else ""
    status = (f"See it again later:", f"build status {slug} branch {branch}")
    if state in ACTIVE:
        return (f"{head}{where}: it is still running on the build machine. You can carry on with the next item; the "
                "finish notice wakes the next step.\n", [status])
    if state == "succeeded":
        return (f"{head}{where}: ready for `build result {slug} branch {branch}`.\n",
                [("Record the result, the pull request and the checks:", f"build result {slug} branch {branch}")])
    if state == "succeeded_not_pushed":
        publish = run.get("next_command") or "the launcher's publish word"
        return (f"{head}{where}: the work is kept on the build machine. Publish it with `{publish}`, then record "
                "the result.\n", [status])
    if state in STOPPED:
        return (f"{head}{where}: stopped: run `build launch {slug} branch {branch}` again on the same branch to "
                "resume (it renews the claim and continues from the branch's commits).\n",
                [("Resume it, or record the stop first:", f"build launch {slug} branch {branch}")])
    return f"{head}{where}.\n", [status]


def status_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    slug, branch, _flags = _branch_words(rest, "status")
    where = _where(project, slug, branch, name)
    run = latest_run(where["root"], where["branch"])
    if run is None:
        return {"wrote": False, "slug": slug, "branch": where["branch"], "run": None,
                "text": f"No run of {where['branch']} is known to the launcher. The walk in this session needs no "
                        "launcher.\n",
                "ending": cl.run_next([("See what can be built now:", f"build next {slug}")])}
    text, steps = say(run, slug, where["branch"])
    return {"wrote": False, "slug": slug, "branch": where["branch"], "run": run.get("run_id"),
            "state": run.get("state"), "text": text, "ending": cl.run_next(steps)}


def _checks(root: Path, number: int) -> dict:
    from crav1_2 import host_read  # noqa: PLC0415

    found = host_read.host_word(root, "ci-status", [str(number)])
    if found.get("read") != "ok":
        raise EngineError(f"Refused: the checks on pull request {number} could not be read: {found.get('reason')}. "
                          "Nothing was recorded; checks are never guessed.")
    counts = found.get("counts") or {}
    return {"pass": counts.get("pass", 0) + counts.get("skipped", 0), "pending": counts.get("pending", 0),
            "fail": counts.get("fail", 0) + counts.get("cancelled", 0)}


def result_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2 import host_write  # noqa: PLC0415
    from crav1_2.ids import new_id  # noqa: PLC0415
    from crav1_2.repo import append_events, read_all_events  # noqa: PLC0415
    from crav1_2.ship_pr import _open_tasks  # noqa: PLC0415

    slug, branch, flags = _branch_words(rest, "result", ("no-run",))
    where = _where(project, slug, branch, name)
    branch, state, root = where["branch"], where["state"], where["root"]
    caller = cl.me(project)
    run_text, good, run_id = "after the walk in this session", True, None
    if "no-run" not in flags:
        run = latest_run(root, branch)
        if run is None:
            raise EngineError(f"Refused: no run of {branch} is known to the launcher. After a walk in this session, "
                              f"say no-run: `build result {slug} branch {branch} no-run`.")
        run_id, run_state = str(run["run_id"]), str(run.get("state"))
        if run_state in ACTIVE:
            raise EngineError(f"Refused: run {run_id} is still running. See it: `build status {slug} branch "
                              f"{branch}`.")
        code, stdout, stderr = br.call(["result", br.safe(run_id)], br.STATUS_TIMEOUT)
        found = _json_answer(stdout)
        if code != 0 or found is None:
            raise EngineError(f"Refused: the launcher's result could not be read: {br.said(found, stdout, stderr)}. "
                              "Nothing was recorded.")
        summary = " ".join(str(found.get("summary_line") or run.get("summary_line") or "no summary").split())
        good = run_state == "succeeded"
        run_text = f"run {run_id} {STATE_WORDS.get(run_state, run_state)}: {summary}"
    pr, counts = None, None
    if good:
        found_pr = host_write.find_pr(root, branch)
        if not found_pr.get("ok"):
            raise EngineError(f"Refused: the host could not be read: {found_pr.get('reason')}. Nothing was recorded; "
                              "a pull request is never guessed.")
        if found_pr.get("found"):
            pr = found_pr
            counts = _checks(root, int(pr["number"]))
        why = (f"built: pull request {pr['number']}; checks {counts['pass']} pass, {counts['pending']} pending, "
               f"{counts['fail']} fail" if pr else "built: no pull request yet")
    else:
        why = f"stopped: {run_state}: {summary}"
    why = why[:WHY_CUT]
    events, records = [], where["records"]
    branch_id = records[-1]["branch"] if records else None
    if not records:
        branch_id = new_id("branch")
        data = {"branch": branch_id, "name": branch, "base": pr.get("base") if pr and pr.get("base") else
                sg.default_branch(root, sg.remote(root)), "slice": where["slice"],
                "tasks": _open_tasks(state, {"slice": where["slice"]})}
        if where["repo"]:
            data["repo"] = where["repo"]
        events.append(sg.event("branch.created", data))
    ids = where["ids"] | {branch_id}
    if pr:
        known = [rec for rec in (state.get("prs") or {}).values()
                 if rec.get("branch") in ids and rec.get("number") == pr["number"]]
        if not known:
            data = {"pr": new_id("pr"), "number": int(pr["number"]), "branch": branch_id,
                    "into": pr.get("base") or (records[0].get("base") if records else "main")}
            if where["repo"]:
                data["repo"] = where["repo"]
            events.append(sg.event("pr.opened", data))
    mine = cl.own_claim(state, ids, caller, events=read_all_events(project))
    if mine:
        events.append(sg.event("claim.released", {"claim": mine["claim"], "why": why}))
    kinds = [event["type"] for event in events]
    told = f"The {run_text}. Result: {why}."
    if good and not pr:
        told += (" The run ended well but no pull request exists yet; the chain opens it, or open it yourself: "
                 f"`{sg.command_for('pr', slug)}`.")
    if not events:
        return {"wrote": False, "slug": slug, "branch": branch, "why": why,
                "text": told + " Nothing new to record: the log already has it.\n",
                "ending": cl.run_next([("See the map:", f"build map {slug}")])}
    if not yes:
        return {"wrote": False, "slug": slug, "branch": branch, "why": why, "appends": kinds,
                "text": told + f" Would append {', '.join(kinds)}. Wrote nothing.\n",
                "ending": cl.run_next([("Say yes to record it; the skill adds yes to the same words:",
                                        f"build result {slug} branch {branch}" + (" no-run" if "no-run" in flags
                                                                                  else ""))])}
    append_events(project, events, host_root=root)
    after = (("When every check is green, merge it with a merge commit:", sg.command_for("merge", slug))
             if pr else ("Resume the walk on the same branch:", f"build next {slug} branch {branch}"))
    return {"wrote": True, "slug": slug, "branch": branch, "why": why, "appended": kinds,
            "text": told + f" Appended {', '.join(kinds)}.\n", "ending": cl.run_next([after])}


def tick_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.task_add import _view  # noqa: PLC0415

    if not rest:
        raise EngineError("Refused: build tick takes the slice slug, then optional tasks.")
    slug = rest[0]
    state, slice_rec = sg.slice_of(project, slug)
    root = sg.code_root(project, name)[0] if name else project
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no tasks yet.")
    handles = vm.task_handles(state)
    prs = vm.branch_prs(state)

    def merged_for(task: str) -> dict | None:
        # Every record of the task's branch name counts: a launch may record the same name a second time.
        return cl.merged_branch(state, cl.task_branch_ids(state, task))

    tasks = state.get("tasks") or {}
    if rest[1:]:
        named = sg.task_refs(state, slice_rec, rest[1:], slug)
        for task in named:
            if merged_for(task) is None:
                mine = [pr for bid in sorted(cl.task_branch_ids(state, task)) for pr in prs.get(bid, [])]
                said = (f"its pull request {mine[-1].get('number')} is {vm.pr_state(mine[-1])}" if mine
                        else "the log shows no pull request for its branch")
                raise EngineError(f"Refused: {handles.get(task, task)} is not merged: {said}. build tick is the merge "
                                  "safety net; a task ticks when it is verified (`verify record "
                                  f"{slug} {handles.get(task, task)} verified how \"...\"`), or after the merge: "
                                  f"`{sg.command_for('merge', slug)}`.")
    else:
        named = [task["task"] for task in vm.slice_tasks(state, slice_rec["slice"]) if merged_for(task["task"])]
    ticking = [task for task in named if not (tasks.get(task) or {}).get("done")
               and not (tasks.get(task) or {}).get("removed")]
    finished = cl.finished_claims(state, slice_rec["slice"], ticked=set(ticking))
    events = [sg.event("task.ticked", {"task": task, "seen": "host"}) for task in ticking]
    events += [sg.event("claim.released", {"claim": rec["claim"], "why": "finished"}) for rec in finished]
    names = ", ".join(handles.get(task, task) for task in ticking) or "none"
    if not events:
        return {"wrote": False, "ticked": [], "text": "Nothing to tick: no open task has a merged pull request.\n",
                "ending": cl.run_next([("See what can be built now:", f"build next {slug}")])}
    what = f"tick {names} (merged) and clear {len(finished)} finished claim{'s' if len(finished) != 1 else ''}"
    if not yes:
        return {"wrote": False, "ticked": ticking, "text": f"Would {what}. Wrote nothing.\n",
                "ending": cl.run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                        f"build tick {slug}")])}
    append_events(project, events, host_root=root)
    views = _view(project, slug)
    return {"wrote": True, "ticked": ticking, "cleared": len(finished), "views": views,
            "appended": [event["type"] for event in events], "text": f"Did {what}.\n",
            "ending": cl.run_next([("See what can be built next:", f"build next {slug}")])}
