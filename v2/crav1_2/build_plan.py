"""``build``: the build walk's engine words (2.0.0-alpha.23). ``build_word`` dispatches every sub-word.

- ``build next <slug> [branch <name> | task <T> | range <T1>-<T3>]`` (read-only, offline): which branch to
  build next and which of its tasks can be built now (C086, C090, C098, C094). A ready task is ready by
  ``view_model.task_states`` (2.0.0-alpha.34: the one task-state function the ready check and the ready view read
  too), where a task waiting only on **built** tasks of its own branch is ready (ticks come after the merge). Built tasks wait for the merge; a stopped task is offered again with its resume
  line; a task stopped for ``overrun`` waits to be split. A branch another person started, or claimed, waits.
  With ``CRAV1_CONTEXT_TOKENS`` set (``crav1_2.context_floor``) it prints one Context line, and a task whose
  starting input is over a quarter of that waits as too big for this setup.
- ``build map <slug> [yes]`` (read-only without yes; with yes it writes ``crav1/views/build-map.md``, the only
  writer of that view since 2.0.0-alpha.34): the slice's build map with, per branch, the claim holder, each task's unit
  status and the latest recorded run line.
- ``build handover check|show`` (``crav1_2.handover``), ``build stop`` and ``build split``
  (``crav1_2.build_units``): the handover and the units (decision N).
- ``build brief`` and ``build launch`` (``crav1_2.build_run``): the lean brief and the optional launch.
- ``build status``, ``build result`` and ``build tick`` (``crav1_2.build_results``): runs and results.
- ``build live <slug> <T> mark|approve`` (``crav1_2.build_live``): run a live task only after a recorded yes.
- ``build cause`` (``crav1_2.build_cause``, 2.0.0-alpha.37): the shared root-cause page; only a confirmed cause
  reaches the fix options (full, now, in steps). ``build change`` (``crav1_2.build_change``): a change under an
  existing spec, or under a new one-sentence spec written first through ``spec new-spec``.

Every word takes ``repo <name>`` from the client repo record as the ship words do, and a write word takes ``yes`` at
the end; without it, it prints exactly what it would do and writes nothing. The read-only words never take yes.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import claims as cl
from crav1_2 import context_floor
from crav1_2 import handover as ho
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError
from crav1_2.event_types import BRANCH_NAME
from crav1_2.repo import by_user

# cause (2.0.0-alpha.37, crav1_2.build_cause): the shared root-cause page; change (crav1_2.build_change): a change
# under an existing spec or a new one-sentence spec.
# guided and host-setup (2.0.0-alpha.38, crav1_2.build_guided): a guided task's steps and done row, and a host-setup
# task's apply (only after the recorded live yes) and read-only check.
WORDS = ("next", "map", "handover", "stop", "split", "brief", "launch", "status", "result", "tick", "live", "cause",
         "change", "guided", "host-setup")
READ_ONLY = ("next", "handover", "brief", "status", "host-setup")  # map writes build-map.md with yes (alpha.34)
USAGE = ("build next <slug> [branch <name> | task <T> | range <T1>-<T3>] | build map <slug> [yes] | "
         "build handover check <path> | build handover show <slug> <T>...|branch <name> | "
         "build stop <slug> <T> reason <word> handover-file <path> | build split <slug> <T> into \"<label>\" "
         "\"<label>\"... | build brief|launch <slug> [branch <name>] [task <T> | range <T1>-<T3>] | "
         "build status <slug> [branch <name>] | build result <slug> [branch <name>] [no-run] | "
         "build tick <slug> [<T>...] | build live <slug> <T> mark|approve | build cause <slug> \"<bug>\"|<NM> "
         "[evidence \"<text>\" cause \"<one line>\"] | build cause <slug> <NM> full test \"<test>\"|now|steps "
         "\"<label>\"... | build change <slug> \"<change>\" | build guided <slug> <T> [done how \"<evidence>\"] | "
         "build host-setup <slug> <T> [apply|check]; each takes [repo <name>], and the writes yes at the end")
TEXT_CUT = 120


def build_word(project: Path, args: list[str]) -> dict:
    words = list(args)
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: build takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = words[0], words[1:]
    rest, name = sg.take_repo(rest)
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        if word in READ_ONLY:
            raise EngineError(f"Refused: build {word} only reads; it takes no yes.")
        rest = rest[:-1]
    if rest:
        # A parked or retired spec is not built (2.0.0-alpha.32); the refusal names the resume word.
        from crav1_2.spec_lifecycle import refuse_inactive  # noqa: PLC0415

        refuse_inactive(project, rest[0], "build")
    if word == "next":
        return next_word(project, rest, name)
    if word == "map":
        return map_word(project, rest, name, yes)
    if word == "handover":
        from crav1_2.handover import handover_word  # noqa: PLC0415

        return handover_word(project, rest, name)
    if word in ("stop", "split"):
        from crav1_2 import build_units  # noqa: PLC0415

        return {"stop": build_units.stop_word, "split": build_units.split_word}[word](project, rest, name, yes)
    if word in ("brief", "launch"):
        from crav1_2 import build_run  # noqa: PLC0415

        return {"brief": build_run.brief_word, "launch": build_run.launch_word}[word](project, rest, name, yes)
    if word == "live":
        from crav1_2.build_live import live_word  # noqa: PLC0415

        return live_word(project, rest, name, yes)
    if word == "cause":
        from crav1_2.build_cause import cause_word  # noqa: PLC0415

        return cause_word(project, rest, name, yes)
    if word == "change":
        from crav1_2.build_change import change_word  # noqa: PLC0415

        return change_word(project, rest, name, yes)
    if word in ("guided", "host-setup"):
        from crav1_2 import build_guided  # noqa: PLC0415

        return {"guided": build_guided.guided_word,
                "host-setup": build_guided.host_setup_word}[word](project, rest, name, yes)
    from crav1_2 import build_results  # noqa: PLC0415

    return {"status": build_results.status_word, "result": build_results.result_word,
            "tick": build_results.tick_word}[word](project, rest, name, yes)


# The plan ------------------------------------------------------------------------


def _pick_words(rest: list[str], word: str) -> dict:
    """``branch <name>`` and one of ``task <T>`` or ``range <T1>-<T3>``, each once."""
    out: dict = {}
    words = list(rest)
    while words:
        key = words.pop(0)
        if key not in ("branch", "task", "range") or key in out or not words:
            raise EngineError(f"Refused: build {word} takes the slug, then optional branch <name> and task <T> or "
                              f"range <T1>-<T3>. Got {key}.")
        out[key] = words.pop(0)
    if "task" in out and "range" in out:
        raise EngineError("Refused: say task <T> or range <T1>-<T3>, not both.")
    return out


def _cut(text: str) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= TEXT_CUT else text[:TEXT_CUT - 1] + "…"


def plan_next(project: Path, slug: str, rest: list[str], name: str | None, word: str = "next",
              record_gates: bool = False) -> dict:
    """What ``build next`` says, as data: ready branches, built tasks and waiting tasks. Reads the log only, except
    that with ``record_gates`` (the build walk, C046) an approval the change implies is recorded first, once."""
    opts = _pick_words(rest, word)
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    caller = cl.me(project)
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no tasks yet. Add one: `task-add {slug} \"<label>\"`.")
    gate = _walk_gate(project, state, slice_rec, slug, root) if record_gates else None
    if gate and gate["wrote"]:
        state, slice_rec = sg.slice_of(project, slug)
    events = cl.ordered_events(project)
    latest = ho.latest_handovers(events)
    handles = vm.task_handles(state)
    # Branches someone else started (2.0.0-alpha.26): the caller's own branch.created lines (repo.by_user) are left out.
    mine = {event["data"].get("branch") for event in by_user(events, caller) if event["type"] == "branch.created"}
    started_by = {branch: who for branch, who in cl.writers(events, "branch.created", "branch").items()
                  if branch not in mine}
    all_tasks = vm.slice_tasks(state, slice_rec["slice"])
    tasks = [task for task in all_tasks if not task.get("removed")]
    base = sg.default_branch(root, sg.remote(root))
    placed: dict[str, dict] = {}
    for rec in sorted((state.get("branches") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["branch"])):
        if rec.get("slice") == slice_rec["slice"] and not rec.get("deleted") and not rec.get("missing"):
            for task in rec.get("tasks") or []:
                placed[task] = rec
    status = {task["task"]: ho.unit_status(state, task["task"], latest) for task in all_tasks}
    recorded = {rec.get("name") for rec in (state.get("branches") or {}).values() if not rec.get("deleted")}
    pick = opts.get("branch")
    if pick is not None:
        if not BRANCH_NAME.fullmatch(pick) or ".." in pick or sg.is_base(pick, base):
            raise EngineError(f"Refused: {pick} is not a work branch name (a base branch, or not a branch name).")
    else:
        first = next((task for task in tasks if task["task"] not in placed and status[task["task"]]["word"] not in
                      ("done", "built")), None)
        pick = f"feat/{slug}"
        if pick in recorded and first is not None:
            pick = _suggest(slug, vm.label(state, first["task"]), set(recorded))

    def branch_of(task_id: str) -> str | None:
        if task_id in placed:
            return placed[task_id].get("name")
        return status[task_id].get("branch") or None

    usable = context_floor.usable_context()
    # The one task-state function (2.0.0-alpha.34): the same answer the ready check and the ready view give.
    states = vm.task_states(state, slug, caller, mine=cl.taken_by(events, caller),
                            built={tid for tid, unit in status.items() if unit["word"] == "built"},
                            here={task["task"]: pick for task in tasks if task["task"] not in placed})
    ready, built, waiting = [], [], []
    for task in tasks:
        tid = task["task"]
        handle = handles.get(tid, tid)
        label = _cut(vm.label(state, tid))
        here = branch_of(tid) or pick
        unit = status[tid]
        row = {"task": tid, "handle": handle, "label": label, "branch": here}
        if unit["word"] == "done":
            continue
        found = states.get(tid) or {"state": "ready"}
        if unit["word"] == "built" or found["state"] in ("built", "verified"):
            built.append({**row, "why": "built, waiting for the merge", "commit": unit.get("commit")})
            continue
        # A guided task (checks manual) is the user's steps, not a build worker's; the build stops there without
        # counting it as a failure (2.0.0-alpha.38). A host-setup task is built by a worker.
        why = ho.not_built_here(task, slug, handle) or _waits(found, tid, unit, handles, placed, started_by, slug)
        if why:
            waiting.append({**row, "why": why})
            continue
        if usable is not None:
            estimate = _input_tokens(state, latest, handles, slug, tid)
            if context_floor.too_big(estimate, usable):
                waiting.append({**row, "why": context_floor.too_big_why(estimate, usable)})
                continue
        if unit["word"] == "stopped":
            row["resume"] = "resume: " + _cut(ho.first_left(unit["handover"]))
        row["new"] = tid not in placed
        ready.append(row)
    chosen = _narrow(opts, all_tasks, handles, ready, built, waiting, slug)
    if chosen is not None:
        ready = [row for row in ready if row["task"] in chosen]
    if "branch" in opts:
        ready = [row for row in ready if row["branch"] == opts["branch"]]
    branches: list[dict] = []
    for row in ready:
        entry = next((item for item in branches if item["name"] == row["branch"]), None)
        if entry is None:
            entry = {"name": row["branch"], "repo": repo_name, "tasks": [], "new_tasks": [],
                     "recorded": bool(cl.branch_group(state, row["branch"], repo_name, slice_rec["slice"]))}
            branches.append(entry)
        entry["tasks"].append(row)
        if row["new"]:
            entry["new_tasks"].append(row["task"])
    return {"slug": slug, "slice": slice_rec["slice"], "state": state, "root": root, "repo": repo_name,
            "base": base, "caller": caller, "branches": branches, "built": built, "waiting": waiting,
            "handles": handles, "statuses": status, "context": usable, "gate": gate}


def _walk_gate(project: Path, state: dict, slice_rec: dict, slug: str, root: Path) -> dict | None:
    """The build walk's approval gate (C046): an open approval that the change implies (tests, docs or chores only)
    is recorded here, once, as verify and the merge record it; any other change stays held with one card (wait, or
    skip with a typed reason). None when no approval is open."""
    from crav1_2 import approval_gate as ag  # noqa: PLC0415

    if not ag.open_gates(state, slice_rec["slice"]):
        return None
    found = ag.record_implied(project, state, cl.ordered_events(project), slice_rec["slice"], slug, "walk", root)
    found["cards"] = [ag.card(row, "walk", slug) for row in found["asked"]]
    return found


def _input_tokens(state: dict, latest: dict, handles: dict, slug: str, task_id: str) -> int:
    """A worker's starting input for the task: its label, the brief template and its handovers (as shown)."""
    from crav1_2.build_run import TEMPLATE  # noqa: PLC0415

    shown = ho.show_text(state, latest, handles, slug, [task_id])[0]
    return context_floor.starting_input(vm.label(state, task_id), TEMPLATE, shown)


def starting_tokens(project: Path, state: dict, slug: str, task_id: str) -> int:
    """The estimate ``build next`` compares with the usable context, for one task. Reads the log only."""
    return _input_tokens(state, ho.latest_handovers(cl.ordered_events(project)), vm.task_handles(state), slug,
                         task_id)


def _suggest(slug: str, label: str, used: set[str]) -> str:
    """Another branch of the same slice, named apart from every branch the event log records (2.0.0-alpha.34:
    the event map's names; branch_map.suggest gives feat/<slug>-<words>)."""
    from crav1_2.branch_map import suggest  # noqa: PLC0415

    name = suggest(slug, label, used)
    return name if name.startswith("feat/") else f"feat/{name}"


def _waits(found, tid, unit, handles, placed, started_by, slug):
    """Why the task cannot be built now, or None: a branch someone else started, then ``task_states``'s answer, with
    the build-only reasons (a stopped overrun, the live yes) in their places."""
    rec = placed.get(tid)
    if rec is not None:
        writer = started_by.get(rec["branch"])
        if writer:
            # C094 (2.0.0-alpha.37): their branch is never built from here; switch to it with them, or own another.
            return (f"started by {writer} on {rec.get('name')}: switch to their branch and work with them, or build "
                    "other tasks on your own branch")
    if found["state"] == "claimed":
        return found["why"]
    if unit["word"] == "stopped" and unit.get("reason") == "overrun":
        return (f"too big for the last worker: split it: `build split {slug} {handles.get(tid, tid)} into "
                "\"<label>\" \"<label>\"`")
    if found.get("kind") == "live":
        from crav1_2.build_live import waiting_line  # noqa: PLC0415

        return waiting_line(slug, handles.get(tid, tid))
    if found["state"] in ("held", "waiting"):
        return found["why"]
    return None


def _narrow(opts, all_tasks, handles, ready, built, waiting, slug) -> set[str] | None:
    """The task ids ``task <T>`` or ``range <T1>-<T3>`` name, refusing one that is not ready."""
    if "task" not in opts and "range" not in opts:
        return None
    order = [task["task"] for task in all_tasks]
    by_handle = {handles.get(tid, tid): tid for tid in order}
    by_handle.update({tid: tid for tid in order})
    if "task" in opts:
        if opts["task"] not in by_handle:
            raise EngineError(f"Refused: {opts['task']} is not a task of {slug}.")
        named = [by_handle[opts["task"]]]
    else:
        ends = opts["range"].split("-")
        if len(ends) != 2 or ends[0] not in by_handle or ends[1] not in by_handle:
            raise EngineError(f"Refused: range takes two tasks of {slug}, as in range T1-T3.")
        first, last = order.index(by_handle[ends[0]]), order.index(by_handle[ends[1]])
        if first > last:
            raise EngineError("Refused: the range runs backwards; give the earlier task first, as in range T1-T3.")
        named = order[first:last + 1]
    ok = {row["task"] for row in ready}
    why = {row["task"]: row["why"] for row in built + waiting}
    for tid in named:
        task = next(item for item in all_tasks if item["task"] == tid)
        if task.get("removed"):
            if "task" in opts:
                raise EngineError(f"Refused: {handles.get(tid, tid)} is removed.")
            continue
        if tid not in ok:
            raise EngineError(f"Refused: {handles.get(tid, tid)} is not ready: {why.get(tid, 'done')}.")
    return set(named)


def ending_lines(plan: dict) -> str:
    """Run next: one entry per ready branch (the walk first, then the optional launch), then the Waiting lines."""
    slug = plan["slug"]
    lines = []
    for entry in plan["branches"]:
        lines.append(f"Walk {entry['name']} in this session, one fresh worker per task:\n"
                     f"`{sg.wt.command('build', 'build-branch', slug, entry['name'])}`")
        lines.append(f"Or run the same walk on the build machine (optional):\n"
                     f"`build launch {slug} branch {entry['name']}`")
    if not lines:
        lines.append(f"Nothing can be built now; see the map:\n`build map {slug}`")
    text = "Run next:\n" + "\n".join(lines) + "\n"
    for row in plan["waiting"]:
        text += f"Waiting: {row['handle']} {row['label']}: {row['why']}\n"
    # C046: an approval the change does not imply stays held, with its one card.
    text += "".join((plan.get("gate") or {}).get("cards") or [])
    # One nominations line (2.0.0-alpha.37): the open nominations of the slice wait in the fix-item queue.
    from crav1_2.nominate import ending_line  # noqa: PLC0415

    text += ending_line(plan["state"], slug)
    check_ending(text)
    return text


def next_word(project: Path, rest: list[str], name: str | None) -> dict:
    if not rest:
        raise EngineError(f"Refused: build next takes the slice slug. Words: {USAGE}.")
    plan = plan_next(project, rest[0], rest[1:], name, record_gates=True)
    lines = []
    gate = plan.get("gate") or {}
    if gate.get("implied"):
        lines += [row["line"] for row in gate["implied"]]
        lines.append(f"Recorded the implied approval in {' and '.join(gate['wrote'])}; the hold is released. It is "
                     "not the yes: a later yes is still recorded with record-approval.")
    note = context_floor.note()
    if note:
        lines.append(note)
    elif plan["context"] is not None:
        lines.append(context_floor.context_line(plan["context"]))
    for entry in plan["branches"]:
        state = "recorded" if entry["recorded"] else "new"
        lines.append(f"Ready to build on {entry['name']} ({state} branch):")
        for row in entry["tasks"]:
            extra = f" ({row['resume']})" if row.get("resume") else ""
            place = " (not on a branch yet)" if row["new"] and entry["recorded"] else ""
            lines.append(f"- {row['handle']} {row['label']}{place}{extra}")
    if not plan["branches"]:
        lines.append("Nothing is ready to build now.")
    if plan["built"]:
        lines.append("Built, waiting for the merge:")
        lines += [f"- {row['handle']} {row['label']} on {row['branch']}" for row in plan["built"]]
    return {"wrote": bool(gate.get("wrote")), "slug": plan["slug"], "context": plan["context"],
            **({"appended": ["approval.skipped"] * len(gate["implied"]), "written": gate["wrote"]}
               if gate.get("wrote") else {}),
            "branches": [{"name": entry["name"], "recorded": entry["recorded"], "repo": entry["repo"],
                          "tasks": [{key: row[key] for key in ("task", "handle", "label", "resume") if key in row}
                                    for row in entry["tasks"]],
                          "new_tasks": entry["new_tasks"]} for entry in plan["branches"]],
            "built": [{key: row[key] for key in ("task", "handle", "branch", "why")} for row in plan["built"]],
            "waiting": [{key: row[key] for key in ("task", "handle", "why") if key in row}
                        for row in plan["waiting"]],
            "text": "\n".join(lines) + "\n", "ending": ending_lines(plan)}


# The map -------------------------------------------------------------------------


def run_line(state: dict, ids: set[str]) -> str | None:
    """The latest recorded run on the branch: the why of its last released claim that says built or stopped."""
    found = None
    for rec in (state.get("claims") or {}).values():
        released = rec.get("released") or {}
        why = released.get("why") or ""
        if rec.get("branch") in ids and why.startswith(("built:", "stopped:")):
            if found is None or released.get("at", "") >= found[0]:
                found = (released.get("at", ""), why)
    return found[1] if found else None


def map_word(project: Path, rest: list[str], name: str | None, yes: bool = False) -> dict:
    """``build map <slug> [yes]``: the event build map (2.0.0-alpha.34: ``branch_map.event_map``, from
    ``task_states`` and the branches' ``base``). Only with yes is ``crav1/views/build-map.md`` written (decision 16)."""
    from crav1_2 import branch_map  # noqa: PLC0415

    if len(rest) != 1:
        raise EngineError("Refused: build map takes the slice slug, then optional repo <name> and yes.")
    slug = rest[0]
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    events = cl.ordered_events(project)
    latest = ho.latest_handovers(events)
    handles = vm.task_handles(state)

    def extra(branch: dict) -> str:
        units = [f"{handles.get(task, task)} {ho.unit_status(state, task, latest)['text']}"
                 for task in branch.get("tasks") or []
                 if not ((state.get("tasks") or {}).get(task) or {}).get("removed")]
        text = (" · " + ", ".join(units)) if units else ""
        run = run_line(state, cl.group_ids(state, branch.get("name"), branch.get("repo")))
        return text + (f" · last run: {run}" if run else "")

    caller = cl.me(project)
    body = branch_map.event_map(state, slug, caller, extra=extra)
    if yes:
        wrote = branch_map.write_map(project, slug, caller)["wrote"]
        end = cl.run_next([("See what can be built now:", f"build next {slug}")])
        return {"wrote": wrote, "slug": slug, "text": body + f"\nWrote {wrote[0]}.\n", "ending": end}
    end = cl.run_next([("See what can be built now:", f"build next {slug}"),
                       ("Or write the map to the views folder (optional):", f"build map {slug} yes")])
    return {"wrote": False, "slug": slug, "text": body, "ending": end}
