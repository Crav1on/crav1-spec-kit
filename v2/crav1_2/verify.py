"""``verify``: check a built slice task by task against the spec (2.0.0-alpha.24; C099, C101, C042).

``verify_word`` dispatches every ``verify`` sub-word:

- ``verify show <slug> [branch <name>] [full]`` (read-only): each task of the slice, in dependency order, with
  its status word: **verified** and **failed** (the latest verify row), **claimed done, unverified** (built or
  ticked, no newer verify row that says verified or failed), **stopped: <reason>** (``build stop``), **not
  built**, **waiting** (a task it waits on is not built). A task downstream of a failed task keeps its own
  status and says ``depends on T7 (failed)``. It says what changed since the last verify row, lists the
  acceptance items no task names, and drops rows that name a task the slice no longer has.
- ``verify record <slug> <T> verified|failed|unverified how "<text>" [yes]``: appends one ``verify.recorded``.
  Since 2.0.0-alpha.38 (owner decision 2026-12-21 point 6) a verified row also ticks the task done
  (``task.ticked seen: verify``), a failed or unverified row on a done task whose branch is not merged unticks it,
  and the shared close-check (``crav1_2.close_check``) runs after the row.
- ``verify next <slug>`` (read-only): the Result line and one ``Run next:``.
- ``verify tick-acceptance <slug> [yes]``: ticks a spec's acceptance box only from a passing verify row.
- ``verify deps`` (``crav1_2.verify_deps``), ``verify fix`` and ``verify bug`` (``crav1_2.verify_fix``).
- ``verify after-build <slug> [branch <name>] [task <T>]`` (read-only, ``crav1_2.verify_auto``, 2.0.0-alpha.38): the
  automatic verify after a build, with no card, and the proof line of each task from its ``covers``.
- ``verify suggest`` (``crav1_2.tests_suggest``, C049) and ``verify explore`` (``crav1_2.explore``, C102), both
  2.0.0-alpha.38: test suggestions kept or dismissed, and an exploratory pass whose real bugs become nominations.

Verify rows are the existing ``verify.recorded`` events; ``build stop`` writes one whose ``how`` starts with
``stopped:``, and verify reads that as **stopped**, never as a verify result. No word here writes to a host; only
``verify record`` ticks a task, when it is verified. Every word takes ``repo <name>`` from the client repo record as
the ship words do.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import claims as cl
from crav1_2 import handover as ho
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.paths import spec_rel

WORDS = ("show", "record", "next", "deps", "tick-acceptance", "fix", "bug", "after-build", "suggest", "explore")
READ_ONLY = ("show", "next", "deps", "fix", "bug", "after-build")
USAGE = ("verify show <slug> [branch <name>] [full] | verify record <slug> <T> verified|failed|unverified how "
         "\"<text>\" | verify next <slug> | verify tick-acceptance <slug> | verify deps <slug> | "
         "verify after-build <slug> [branch <name>] [task <T>] | verify suggest <slug> [all] | verify suggest <slug> "
         "keep|dismiss \"<text>\"|<SG> | verify suggest <slug> bring-back <SG> | verify explore <slug> [bug "
         "\"<text>\"] | "
         "verify fix <slug> [<T>] | verify bug <slug> \"<bug>\" [seen verify|report|production|ci] "
         "[shipping yes|no] [breaks \"<text>\"]; each takes [repo <name>], and the writes yes at the end")
RESULTS = ("verified", "failed", "unverified")
HOW_MAX = 300
LINE_CUT = 120
VERIFIED, FAILED, CLAIMED = "verified", "failed", "claimed done, unverified"
STOPPED, NOT_BUILT, WAITING = "stopped", "not built", "waiting"
STATUS_ORDER = (VERIFIED, FAILED, CLAIMED, STOPPED, NOT_BUILT, WAITING)
# Evidence a stranger could rerun names a command or a file.
_CODE = re.compile(r"`[^`]+`")
_FILE = re.compile(r"(?:^|[\s(])[\w.-]*(?:/[\w.-]+)+|\b[\w-]+\.(?:py|js|ts|tsx|sh|md|json|yaml|yml|toml|txt|log|"
                   r"cfg|ini|go|rs|java|cs|rb|sql|html|css)\b")
_COMMANDS = re.compile(r"^(?:python3?|pytest|npm|npx|pnpm|yarn|node|make|go|cargo|dotnet|mvn|gradle|bash|sh|"
                       r"curl|podman|docker|ruff|tox|uv|pip|bundle|rake|php|composer|deno|bun)\b")
ITEM_REF = re.compile(r"(?<![\w-])(AC\d+|A\d+)(?![\w-])")
_BOX = re.compile(r"^- \[([ xX])\] ")


def verify_word(project: Path, args: list[str]) -> dict:
    words = list(args)
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: verify takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = words[0], words[1:]
    rest, name = sg.take_repo(rest)
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        if word in READ_ONLY:
            raise EngineError(f"Refused: verify {word} only reads; it takes no yes.")
        rest = rest[:-1]
    if not rest:
        raise EngineError(f"Refused: verify {word} takes the slice slug next. Words: {USAGE}.")
    # A parked or retired spec is not verified (2.0.0-alpha.32); the refusal names the resume word.
    from crav1_2.spec_lifecycle import refuse_inactive  # noqa: PLC0415

    refuse_inactive(project, rest[0], "verify")
    if word == "show":
        return show_word(project, rest, name)
    if word == "record":
        return record_word(project, rest, name, yes)
    if word == "next":
        return next_word(project, rest, name)
    if word == "tick-acceptance":
        return tick_acceptance_word(project, rest, name, yes)
    if word == "deps":
        from crav1_2.verify_deps import deps_word  # noqa: PLC0415  loaded only for this word

        return deps_word(project, rest, name)
    if word == "after-build":
        from crav1_2.verify_auto import after_build_word  # noqa: PLC0415  loaded only for this word (alpha.38)

        return after_build_word(project, rest, name)
    if word == "suggest":
        from crav1_2.tests_suggest import suggest_word  # noqa: PLC0415  C049 (alpha.38)

        return suggest_word(project, rest, name, yes)
    if word == "explore":
        from crav1_2.explore import explore_word  # noqa: PLC0415  C102 (alpha.38)

        return explore_word(project, rest, name, yes)
    from crav1_2 import verify_fix  # noqa: PLC0415  loaded only for these words

    return {"fix": verify_fix.fix_word, "bug": verify_fix.bug_word}[word](project, rest, name)


# Reading -------------------------------------------------------------------------


def cut(text: str, size: int = LINE_CUT) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= size else text[:size - 1] + "…"


def ordered_tasks(state: dict, slice_id: str) -> list[dict]:
    """The slice's open tasks (removed ones left out) in dependency order, creation order otherwise."""
    tasks = [task for task in vm.slice_tasks(state, slice_id) if not task.get("removed")]
    ids = {task["task"] for task in tasks}
    out, placed, pending = [], set(), list(tasks)
    while pending:
        for task in pending:
            if all(dep in placed or dep not in ids for dep in task.get("after_tasks") or []):
                out.append(task)
                placed.add(task["task"])
                pending.remove(task)
                break
        else:
            out.extend(pending)
            break
    return out


def latest_rows(events: list[dict]) -> dict[str, dict]:
    """task id -> its latest verify row (a stop is not a verify row), with its log position."""
    out: dict[str, dict] = {}
    for index, event in enumerate(events):
        if event.get("type") != "verify.recorded":
            continue
        data = event.get("data") or {}
        if str(data.get("how", "")).startswith(ho.STOPPED):
            continue
        out[data["task"]] = {"result": data["result"], "how": data["how"], "at": event.get("at"), "position": index}
    return out


def task_rows(state: dict, slice_id: str, events: list[dict]) -> list[dict]:
    """One row per open task of the slice, in dependency order, with its status word. Reads the log only."""
    latest = ho.latest_handovers(events)
    rows_by_task = latest_rows(events)
    handles = vm.task_handles(state)
    tasks = ordered_tasks(state, slice_id)
    units = {task["task"]: ho.unit_status(state, task["task"], latest) for task in tasks}
    every = state.get("tasks") or {}
    out: list[dict] = []
    status: dict[str, str] = {}
    for task in tasks:
        tid = task["task"]
        unit = units[tid]
        row = rows_by_task.get(tid)
        since = latest.get(tid, {}).get("position", -1)
        word, waits = None, []
        if row and row["position"] > since and row["result"] in (VERIFIED, FAILED):
            word = row["result"]
        elif unit["word"] == "stopped":
            word = STOPPED
        elif unit["word"] in ("done", "built"):
            word = CLAIMED
        else:
            for dep in task.get("after_tasks") or []:
                dep_unit = units.get(dep) or ho.unit_status(state, dep, latest)
                if (every.get(dep) or {}).get("removed") or dep_unit["word"] in ("done", "built"):
                    continue
                waits.append(handles.get(dep, dep))
            word = WAITING if waits else NOT_BUILT
        status[tid] = word
        text = f"{STOPPED}: {unit['reason']}" if word == STOPPED else word
        out.append({"task": tid, "handle": handles.get(tid, tid), "label": vm.label(state, tid), "status": word,
                    "text": text, "unit": unit, "row": row, "waits": waits,
                    "branch": (vm.task_branch(state).get(tid) or {}).get("name") or unit.get("branch")})
    for item in out:
        failed = [handles.get(dep, dep) for dep in ho._depends(state, item["task"]) if status.get(dep) == FAILED]
        notes = [f"depends on {name} (failed)" for name in failed]
        if item["waits"]:
            notes.insert(0, "waits on " + ", ".join(f"{name} (not built)" for name in item["waits"]))
        item["notes"] = notes
    return out


def counts_line(rows: list[dict]) -> str:
    parts = []
    for word in STATUS_ORDER:
        mine = [row["handle"] for row in rows if row["status"] == word]
        if mine:
            parts.append(f"{len(mine)} {word} ({', '.join(mine)})")
    return "TL;DR: " + ("; ".join(parts) if parts else "no tasks") + "."


def dropped_rows(state: dict, slice_id: str, events: list[dict]) -> list[str]:
    """Handles of removed tasks of the slice that still have a verify row: left out of the counts."""
    handles = vm.task_handles(state)
    rows = latest_rows(events)
    return [handles.get(task["task"], task["task"]) for task in vm.slice_tasks(state, slice_id)
            if task.get("removed") and task["task"] in rows]


def changes_since(project: Path, state: dict, slice_id: str, slug: str, events: list[dict]) -> list[str]:
    """What changed after the last verify row of the slice, grouped by kind (tasks, spec). Reads only."""
    ours = {task["task"] for task in vm.slice_tasks(state, slice_id)}
    rows = [row for task, row in latest_rows(events).items() if task in ours]
    if not rows:
        return []
    last = max(rows, key=lambda row: row["position"])
    handles = vm.task_handles(state)
    words = {"task.created": "added", "task.changed": "changed", "task.removed": "removed",
             "item.renamed": "renamed"}
    tasks: dict[str, list[str]] = {}
    for event in events[last["position"] + 1:]:
        data = event.get("data") or {}
        task = data.get("task") or data.get("item")
        if event.get("type") in words and task in ours:
            tasks.setdefault(words[event["type"]], [])
            name = handles.get(task, task)
            if name not in tasks[words[event["type"]]]:
                tasks[words[event["type"]]].append(name)
    out = []
    if tasks:
        out.append("tasks: " + "; ".join(f"{kind} {', '.join(names)}" for kind, names in tasks.items()))
    rel = spec_rel(slug)
    if (Path(project) / rel).is_file():
        spec_bits = []
        committed = sg.out(project, "log", "-1", "--format=%cI", "--", rel)
        if committed and last.get("at"):
            try:
                if cl.parse_utc(committed) > cl.parse_utc(last["at"]):
                    spec_bits.append(f"spec.md committed {committed[:10]}")
            except ValueError:
                pass
        if sg.out(project, "status", "--porcelain", "--", rel):
            spec_bits.append("spec.md has edits not committed")
        if spec_bits:
            out.append("spec: " + "; ".join(spec_bits))
    return out


def acceptance(project: Path, slug: str) -> dict | None:
    """The acceptance items of the slice's spec.md, or None when the slice has no spec.md.

    A checkbox line (``- [ ]``) under the acceptance heading is ``A<n>`` by its place among the acceptance
    lines, or its own ``AC<n>``; a scenario heading is its ``AC<n>``. A plain check line has no box.
    """
    from crav1_2.scenarios import parse_spec  # noqa: PLC0415

    rel = spec_rel(slug)
    path = Path(project) / rel
    if not path.is_file():
        return None
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeError as exc:
        raise EngineError(f"Refused: {rel} is not UTF-8 text.") from exc
    parsed = parse_spec(text)
    items = []
    for number, statement in enumerate(parsed["statements"], 1):
        line = parsed["lines"][statement["index"]]
        box = _BOX.match(line)
        items.append({"id": statement["id"] or f"A{number}", "kind": "checkbox" if box else "line",
                      "text": statement["text"], "checked": bool(box) and box.group(1) != " ",
                      "index": statement["index"]})
    for scenario in parsed["scenarios"]:
        if scenario.id:
            items.append({"id": scenario.id, "kind": "scenario", "text": scenario.name, "checked": False,
                          "index": scenario.line - 1})
    return {"rel": rel, "text": text, "items": items, "span": parsed["accept_span"]}


def named_items(text: str) -> set[str]:
    return set(ITEM_REF.findall(text or ""))


def task_refs(state: dict, row: dict) -> set[str]:
    """What one task row proves: its ``covers`` first, else the refs its label names (2.0.0-alpha.36)."""
    from crav1_2.task_fields import refs  # noqa: PLC0415

    return refs((state.get("tasks") or {}).get(row["task"]), row["label"], named_items)


def no_task(spec: dict | None, state: dict, rows: list[dict]) -> list[dict]:
    """Acceptance items no open task covers: its ``covers``, or its label's refs when it has none."""
    if not spec:
        return []
    named: set[str] = set()
    for row in rows:
        named |= task_refs(state, row)
    return [item for item in spec["items"] if item["id"] not in named]


NO_TASK = "Acceptance with no task: "


def no_task_line(items: list[dict]) -> str:
    """The one line ``verify show`` and the generated verify.md print for the acceptance with no task."""
    return NO_TASK + "; ".join(cut(f"{item['id']} {item['text']}", 80) for item in items) + "."


def acceptance_by_slug(project: Path, state: dict) -> dict[str, dict | None]:
    """slug -> its spec.md acceptance items (None: no spec.md or not UTF-8), for the verify.md view."""
    out: dict[str, dict | None] = {}
    for slug in vm.slices_by_slug(state):
        try:
            spec = acceptance(project, slug)
        except (EngineError, OSError):
            spec = None
        out[slug] = {"items": spec["items"]} if spec else None
    return out


def read(project: Path, slug: str, name: str | None) -> dict:
    """Everything verify show and verify next say, as data."""
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no tasks yet. Add one: `task-add {slug} \"<label>\"`.")
    events = cl.ordered_events(project)
    rows = task_rows(state, slice_rec["slice"], events)
    spec = acceptance(project, slug)
    return {"state": state, "slice": slice_rec["slice"], "events": events, "rows": rows, "spec": spec,
            "no_task": no_task(spec, state, rows), "dropped": dropped_rows(state, slice_rec["slice"], events),
            "changed": changes_since(project, state, slice_rec["slice"], slug, events)}


def row_line(row: dict) -> str:
    extra = list(row["notes"])
    if row["row"] and row["status"] in (VERIFIED, FAILED):
        extra.append(row["row"]["how"])
    return cut(f"{row['handle']} {row['label']}: {row['text']}" + (f" ({'; '.join(extra)})" if extra else ""))


def _cell(text: object) -> str:
    return str(text or "").replace("|", "\\|")


def table(rows: list[dict]) -> list[str]:
    lines = ["| Task | Status | Unit | How | Date | Notes |", "| --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        verify = row["row"] or {}
        lines.append(f"| {_cell(row['handle'] + ' ' + row['label'])} | {_cell(row['text'])} | "
                     f"{_cell(row['unit']['text'])} | {_cell(verify.get('how', ''))} | {vm.day(verify.get('at'))} | "
                     f"{_cell('; '.join(row['notes']))} |")
    return lines


# Words ---------------------------------------------------------------------------


def show_word(project: Path, rest: list[str], name: str | None) -> dict:
    slug, words = rest[0], list(rest[1:])
    full, branch = False, None
    while words:
        key = words.pop(0)
        if key == "full" and not full:
            full = True
        elif key == "branch" and words and branch is None:
            branch = words.pop(0)
        else:
            raise EngineError(f"Refused: verify show takes the slug, then optional branch <name> and full. Got {key}.")
    found = read(project, slug, name)
    rows = found["rows"]
    if branch is not None:
        rows = [row for row in rows if row["branch"] == branch]
        if not rows:
            raise EngineError(f"Refused: no task of {slug} is on branch {branch}.")
    lines = [f"Verify {slug}" + (f" on {branch}" if branch else "") + ":", counts_line(rows)]
    lines += table(rows) if full else [row_line(row) for row in rows]
    if found["changed"]:
        lines.append("Changed since the last verify row: " + " · ".join(found["changed"]) + ".")
    if found["spec"] is None:
        lines.append("Acceptance: the slice has no spec.md, so no acceptance items are read.")
    elif found["no_task"]:
        lines.append(no_task_line(found["no_task"]))
    if found["dropped"]:
        lines.append("Rows dropped from the counts (the task is no longer in the slice): "
                     + ", ".join(found["dropped"]) + ".")
    data_rows = [{"task": row["task"], "handle": row["handle"], "status": row["status"], "text": row["text"],
                  "unit": row["unit"]["text"], "notes": row["notes"]} for row in rows]
    return {"wrote": False, "slug": slug, "tasks": data_rows, "changed": found["changed"],
            "no_task": [item["id"] for item in found["no_task"]], "dropped": found["dropped"],
            "text": "\n".join(lines) + "\n",
            "ending": cl.run_next([("Get the result and the next step in one reply:", f"verify next {slug}")])}


def _evidence_problem(how: str) -> str | None:
    if not how.strip():
        return "how is empty; say the command or the file a stranger could rerun, as in how \"`make test` passed\"."
    if len(how) > HOW_MAX:
        return f"how is {len(how)} characters; at most {HOW_MAX}. Name the command or the file, not the output."
    if how.startswith(ho.STOPPED):
        return "how may not start with stopped:; a stop is recorded by build stop."
    if not (_CODE.search(how) or _FILE.search(how) or _COMMANDS.match(how.strip())):
        return ("how must name a command or a file a stranger could rerun, as in how \"`python3 -m unittest "
                "tests.test_app` passed\".")
    return None


def record_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    if len(rest) != 5 or rest[2] not in RESULTS or rest[3] != "how":
        raise EngineError("Refused: verify record <slug> <T> verified|failed|unverified how \"<text>\".")
    slug, ref, result, how = rest[0], rest[1], rest[2], " ".join(rest[4].split())
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    task = sg.task_refs(state, slice_rec, [ref], slug)[0]
    handle = vm.task_handles(state).get(task, ref)
    if ((state.get("tasks") or {}).get(task) or {}).get("removed"):
        raise EngineError(f"Refused: {handle} is removed from {slug}; there is nothing to verify.")
    problem = _evidence_problem(how)
    if problem:
        raise EngineError(f"Refused: {problem}")
    events = cl.ordered_events(project)
    unit = ho.unit_status(state, task, ho.latest_handovers(events))
    if result == VERIFIED and unit["word"] == "not started":
        raise EngineError(f"Refused: {handle} is not built, so there is nothing to verify. Build it first: "
                          f"`{sg.wt.command('build', 'build-task', slug, handle)}`.")
    if result == VERIFIED and unit["word"] == "built" and unit.get("branch"):
        missing = [word for word in (unit["branch"], unit["commit"][:7]) if word not in how]
        if missing:
            raise EngineError(f"Refused: {handle} is verified on the unmerged branch {unit['branch']}; how names "
                              f"the branch and the commit ({unit['branch']} {unit['commit'][:7]}).")
    last = latest_rows(events).get(task)
    after = cl.run_next([("Get the result and the next step in one reply:", f"verify next {slug}")])
    if last and last["result"] == result and last["how"] == how:
        return {"wrote": False, "task": task, "result": result,
                "text": f"{handle} already has this row ({result}: {how}). Nothing new to record.\n", "ending": after}
    gate = _approval_gate(project, state, events, slice_rec, task, slug, name) if result == VERIFIED else {}
    tick = tick_events(state, task, result) + gate.get("events", [])
    what = f"record {handle} as {result}: {how}" + "".join(f"; {line}" for line in gate.get("lines", []))
    kinds = ["verify.recorded"] + [item["type"] for item in tick]
    said = {"task.ticked": f"; {handle} ticks done (verified)",
            "task.unticked": f"; {handle} is no longer done ({result}, not merged)", "approval.skipped": ""}
    what += "".join(said[item["type"]] for item in tick)
    if not yes:
        return {"wrote": False, "task": task, "result": result,
                "text": f"Would {what}. Appends {', '.join(kinds)}. Wrote nothing.\n",
                "ending": cl.run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                        f"verify record {slug} {handle} {result} how \"...\"")])}
    if gate.get("trace"):
        from crav1_2.approval_gate import write_trace  # noqa: PLC0415

        write_trace(project, slug, gate["trace"])
    append_events(project, [sg.event("verify.recorded", {"task": task, "result": result, "how": how}), *tick])
    from crav1_2 import close_check  # noqa: PLC0415  the shared close-check runs after every verify record

    closed = close_check.run(project)
    views = view(project, slug)
    proof = ""
    if result == VERIFIED:
        from crav1_2.verify_auto import proof_line  # noqa: PLC0415  the proof line comes from covers (A7 D6)

        proof = proof_line(project, state, slug, task) + "\n"
    out = {"wrote": True, "task": task, "result": result, "appended": kinds, "views": views,
           "ticked": [task] if any(item["type"] == "task.ticked" for item in tick) else [],
           "text": f"Did {what}. Appended {', '.join(kinds)}.\n{proof}", "ending": after}
    return close_check.fold_into(out, closed)


def _approval_gate(project: Path, state: dict, events: list[dict], slice_rec: dict | None, task: str, slug: str,
                   name: str | None) -> dict:
    """The approval gate at verify (C046, 1.x gate-skip.md): an open approval on the task is implied by a test-only,
    docs-only or chore-only change and recorded with the row; any other change stops with one card."""
    from crav1_2 import approval_gate as ag  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415

    if not slice_rec:
        return {}
    try:
        root = sg.code_root(project, name)[0]
    except EngineError:
        root = None
    rows = ag.check(state, events, slice_rec["slice"], [task], root)
    asked = [row for row in rows if row["result"] == "ask"]
    if asked:
        raise EngineError("Refused: an approval holds this task, and the change is not only tests, docs or chores. "
                          "Nothing was recorded.\n" + "".join(ag.card(row, "verify", slug) for row in asked)
                          + f"Wait for the approval (`{sg.wt.command('walk', 'record-approval', slug)}` records it), or "
                            f"skip it with the user's typed reason: `record-approval {slug} gate verify skip reason "
                            "\"<reason>\"`; then record the row again.")
    data = [ag.skipped_data(row, "verify", "implied", row["reason"], None, now_utc()[:10]) for row in rows]
    return {"lines": [row["line"] for row in rows], "events": [sg.event("approval.skipped", item) for item in data],
            "trace": [ag.trace_entry(state, "verify", item) for item in data]}


def tick_events(state: dict, task: str, result: str) -> list[dict]:
    """The tick that goes with a verify row (owner decision 2026-12-21 point 6): a verified task ticks done
    (``task.ticked seen: verify``); a failed or unverified row on a done task whose branch is not merged unticks it.
    The merge tick (``build tick``, called by ship merge) stays as the safety net."""
    rec = (state.get("tasks") or {}).get(task) or {}
    if result == VERIFIED and not rec.get("done"):
        return [sg.event("task.ticked", {"task": task, "seen": "verify"})]
    if result != VERIFIED and rec.get("done") and cl.merged_branch(state, cl.task_branch_ids(state, task)) is None:
        return [sg.event("task.unticked", {"task": task, "seen": "verify"})]
    return []


def view(project: Path, slug: str) -> list[str]:
    """Rebuild only this slice's verify.md from the log, views on or off."""
    from crav1_2.view_run import log_tip, view_state, write_views  # noqa: PLC0415

    return write_views(project, view_state(project), upto=log_tip(project), only={spec_rel(slug, "verify.md")})["wrote"]


def next_word(project: Path, rest: list[str], name: str | None) -> dict:
    from crav1_2.ending import _check as check_ending  # noqa: PLC0415

    if len(rest) != 1:
        raise EngineError("Refused: verify next takes the slice slug, then optional repo <name>.")
    slug = rest[0]
    found = read(project, slug, name)
    rows = found["rows"]

    def of(*words: str) -> list[dict]:
        return [row for row in rows if row["status"] in words]

    verified = of(VERIFIED)
    state = found["state"]
    # Verified tasks are ticked at verify (2.0.0-alpha.38); what is left for them is the merge.
    tick = [row for row in verified if cl.merged_branch(state, cl.task_branch_ids(state, row["task"])) is None
            and "manual" not in (((state.get("tasks") or {}).get(row["task"]) or {}).get("checks") or [])]
    parts = []
    if verified:
        parts.append(f"{len(verified)} verified ({', '.join(row['handle'] for row in verified)})")
    if tick:
        parts.append(f"{len(tick)} not merged yet ({', '.join(row['handle'] for row in tick)})")
    for word in (FAILED, NOT_BUILT, CLAIMED, STOPPED, WAITING):
        mine = of(word)
        if mine:
            parts.append(f"{len(mine)} {word} ({', '.join(row['handle'] for row in mine)})")
    result = "Result: " + ("; ".join(parts) if parts else "no tasks") + "."
    fix = of(FAILED, CLAIMED)
    steps: list[tuple[str, str]] = []
    if fix:
        first = fix[0]
        steps.append((f"Fix {first['handle']} ({first['text']}), one gap at a time:",
                      sg.wt.command("build", "fix-item", slug, first["handle"])))
    elif of(NOT_BUILT, WAITING, STOPPED):
        steps = _build_steps(project, slug, name)
    elif tick:
        steps.append(("Everything is verified; open the pull request, or update it:", sg.command_for("pr", slug)))
    if steps:
        ending = cl.run_next(steps)
    else:
        ending = "Run next: Nothing needed now.\n"
    for row in of(WAITING):
        ending += f"Waiting: {row['handle']} {cut(row['label'], 60)}: {'; '.join(row['notes'])}\n"
    for row in tick:
        ending += (f"Waiting: {row['handle']} {cut(row['label'], 60)}: verified and ticked; its pull request is not "
                   "merged yet\n")
    check_ending(ending)
    return {"wrote": False, "slug": slug, "result": result,
            "counts": {word: len(of(word)) for word in STATUS_ORDER}, "text": result + "\n", "ending": ending}


def _build_steps(project: Path, slug: str, name: str | None) -> list[tuple[str, str]]:
    from crav1_2.build_plan import plan_next  # noqa: PLC0415

    try:
        plan = plan_next(project, slug, [], name)
    except EngineError:
        plan = {"branches": []}
    steps = [(f"Build {entry['name']}, one fresh worker per task:",
              sg.wt.command("build", "build-branch", slug, entry["name"])) for entry in plan["branches"]]
    return steps or [("Nothing can be built now; see the map:", f"build map {slug}")]


# Acceptance ticks (C042) -----------------------------------------------------------


def acceptance_plan(project: Path, slug: str, name: str | None) -> dict:
    """Which acceptance items a passing verify row proves, which stay open and why. Reads only."""
    found = read(project, slug, name)
    spec = found["spec"]
    if spec is None:
        raise EngineError(f"Refused: {slug} has no spec.md, so it has no acceptance boxes.")
    passing: dict[str, list[str]] = {}
    failing: dict[str, list[str]] = {}
    for row in found["rows"]:
        if not row["row"] or row["status"] not in (VERIFIED, FAILED):
            continue
        refs = named_items(row["row"]["how"]) | task_refs(found["state"], row)
        for ref in refs:
            (passing if row["status"] == VERIFIED else failing).setdefault(ref, []).append(row["handle"])
    tick, proven, still = [], [], []
    for item in spec["items"]:
        if item["kind"] == "line":
            continue
        if item["id"] in failing:
            still.append({**item, "why": f"{', '.join(failing[item['id']])} failed"})
        elif item["id"] in passing:
            if item["kind"] == "scenario":
                proven.append({**item, "by": passing[item["id"]]})
            elif not item["checked"]:
                tick.append({**item, "by": passing[item["id"]]})
        elif not item["checked"]:
            still.append({**item, "why": "no passing verify row names it"})
    return {"spec": spec, "tick": tick, "proven": proven, "open": still}


def tick_acceptance_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.paths import guarded_tick  # noqa: PLC0415

    if len(rest) != 1:
        raise EngineError("Refused: verify tick-acceptance takes the slice slug, then optional repo <name>.")
    slug = rest[0]
    plan = acceptance_plan(project, slug, name)
    lines = []
    for item in plan["tick"]:
        lines.append(cut(f"tick {item['id']} {item['text']} (proven by {', '.join(item['by'])})"))
    for item in plan["proven"]:
        lines.append(cut(f"proven {item['id']} {item['text']} (scenario, no box; proven by {', '.join(item['by'])})"))
    for item in plan["open"]:
        lines.append(cut(f"open {item['id']} {item['text']}: {item['why']}"
                         + (" (scenario, no box)" if item["kind"] == "scenario" else "")))
    body = "".join(f"- {line}\n" for line in lines) or "- no acceptance items to tick or report\n"
    after = cl.run_next([("Get the result and the next step in one reply:", f"verify next {slug}")])
    rel = plan["spec"]["rel"]
    if not plan["tick"]:
        return {"wrote": False, "ticked": [], "text": f"Nothing to tick in {rel}:\n{body}", "ending": after}
    ids = [item["id"] for item in plan["tick"]]
    if not yes:
        return {"wrote": False, "ticked": [], "would_tick": ids,
                "text": f"Would tick {', '.join(ids)} in {rel} (a file edit; no event):\n{body}Wrote nothing.\n",
                "ending": cl.run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                        f"verify tick-acceptance {slug}")])}
    guarded_tick(project, rel, plan["spec"]["text"], ticks=[item["index"] for item in plan["tick"]],
                 span=plan["spec"]["span"])
    return {"wrote": True, "ticked": ids, "appended": [],
            "text": f"Ticked {', '.join(ids)} in {rel}. A file edit of the spec: no event is appended.\n{body}",
            "ending": after}
