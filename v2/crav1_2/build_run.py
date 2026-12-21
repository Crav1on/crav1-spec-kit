"""The lean brief and the optional launch (2.0.0-alpha.23; C086, C087 part, C093 part).

**An optional extra, not the default path.** The default is the walk in the session the user already has, one
fresh worker per task. ``build launch`` starts the same walk on another machine through the launcher, for a long
or unattended run.

- ``build brief <slug> [branch <name>] [task <T> | range <T1>-<T3>]`` (read-only): the brief the launcher would
  get. Lean: the slice slug, the branch, the task ids with their handles and one-line labels; never spec, plan
  or acceptance text.
- ``build launch ... [yes]``: the preview prints the brief and the exact launcher command and starts nothing.
  With yes: the brief goes to a temporary file outside every repo (removed afterwards), and only
  ``<launcher> launch --brief <file> --timeout-min 120`` runs, as an argument list with a timeout. After a good
  answer it appends ``branch.created`` for tasks with no record yet and one ``claim.taken`` for the caller
  (renewing the caller's own claim on that branch). A second launch on the same branch resumes.

**The launcher is configured, never hard-coded**: ``CRAV1_RUN_LAUNCHER`` is a command line (split with
``shlex``), default ``crav1-run``. Nothing else about the build machine is read, stored or printed.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from crav1_2 import claims as cl
from crav1_2 import ship_git as sg
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.names import PROJECT_DIR, SKILL_PREFIX, TEMP_PREFIX

BUILD_TIMEOUT_MIN = 120
LAUNCHER_ENV = "CRAV1_RUN_LAUNCHER"
DEFAULT_LAUNCHER = "crav1-run"
LAUNCH_TIMEOUT = 60
STATUS_TIMEOUT = 30
SAFE_VALUE = re.compile(r"^[A-Za-z0-9._/:@=+-]+$")
EXIT_WORDS = {2: "the launcher did not understand the words", 10: "a check failed before anything ran",
              20: "the run failed", 30: "the push failed (the work is kept)", 40: "the launcher's policy refused it"}
WORKER = SKILL_PREFIX + "build-task-agent"
TEMPLATE = """---
repo: {repo}
base: {base}
branch: {branch}
tier: kit
profile: build
timeout_min: {timeout}
chain: on
---

# Goal

Build the listed tasks of the slice {slug} on the branch {branch} with the build walk. Nothing else.

# Scope

{tasks}

Read the slice's spec and tasks in the repo where it keeps them, when they are there.
Out of scope: anything not listed above.

# How

The walk: for each listed task, in order, start a fresh sub-agent: the worker `{worker}` when the kit is
installed here, otherwise any fresh sub-agent. Give it only the task, the branch, and the handovers
`build handover show {slug} <T>` prints for it. It builds the task, runs the checks quietly, commits with
`ship commit {slug} files <path>... message "<text>" tasks <T> handover-file <file> yes` (or, when the engine
is not available here, with plain git commits on the branch), and returns a status and a five-field handover
(done, checked, decided, watch, left; at most about 12 lines; never invented), then stops. When the engine is
not available, write each handover to `/out/handover-<T>.md`. Keep one status line per task. Never build a task
in your own chat. Never compact mid-task: a task that runs out of room is split or reported.

# Done means

Each listed task built and checked, in small commits with plain messages. No push: the launcher pushes. Do not
tick tasks, and do not edit the events log or any generated view. Optional: `/out/pr.md` with a `# <title>` line
and the description.

# Tests to run

The commands the repository documents in its readme or CI configuration; show only failures.

# Do not touch

- the project folder's event log and engine stamp (`{project}/events.jsonl`, `{project}/engine.json`)
- the generated views: `tasks.md`, `status.md`, `verify.md`, the SoT pages and the views folder
- no force push, no rebase, and no new dependencies unless a task names them

# Notes

If the branch already has commits, continue from them: build only the listed tasks that are not built, and do
not redo finished work.
"""


# The launcher --------------------------------------------------------------------


def launcher() -> list[str]:
    raw = os.environ.get(LAUNCHER_ENV, "").strip() or DEFAULT_LAUNCHER
    try:
        parts = shlex.split(raw, posix=True)
    except ValueError as exc:
        raise EngineError(f"Refused: {LAUNCHER_ENV} is not a command line ({exc}). Nothing was started.") from exc
    if not parts:
        raise EngineError(f"Refused: {LAUNCHER_ENV} names no command. Nothing was started.")
    return parts


def safe(value: str) -> str:
    """A value placed on the launcher's command line: plain characters only, never starting with a dash."""
    if not SAFE_VALUE.fullmatch(value or "") or value.startswith("-"):
        raise EngineError(f"Refused: {value!r} cannot go on the launcher's command line (letters, digits and "
                          "._/:@=+- only, not starting with -). Nothing was started.")
    return value


def call(words: list[str], timeout: int) -> tuple[int, str, str]:
    """One launcher call as an argument list, never through a shell. Refuses when it cannot be started."""
    cmd = [*launcher(), *words]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL, timeout=timeout, check=False, shell=False)
    except subprocess.TimeoutExpired as exc:
        raise EngineError(f"Refused: the launcher gave no answer within {timeout} s. Nothing was recorded.") from exc
    except OSError as exc:
        raise EngineError(f"Refused: the launcher could not be started ({Path(cmd[0]).name}). Install it here, or "
                          f"set {LAUNCHER_ENV} to its command line. Nothing was started or recorded.") from exc
    return done.returncode, done.stdout or "", done.stderr or ""


def last_json(text: str) -> dict | None:
    for line in reversed((text or "").splitlines()):
        if line.strip():
            try:
                found = json.loads(line)
            except json.JSONDecodeError:
                return None
            return found if isinstance(found, dict) else None
    return None


def said(found: dict | None, stdout: str, stderr: str) -> str:
    """The launcher's own message, in one line."""
    for key in ("error", "message", "summary_line", "reason"):
        if isinstance((found or {}).get(key), str) and found[key].strip():
            return " ".join(found[key].split())[:300]
    return sg._first(stderr) or sg._first(stdout) or "it gave no reason"


# The brief -----------------------------------------------------------------------


def repo_slug(root: Path) -> str:
    from crav1_2 import host_read  # noqa: PLC0415

    place = host_read.host_of(host_read._remote_url(root))
    if place.get("host") == "github":
        return f"{place['owner']}/{place['repo']}"
    if place.get("host") == "azure":
        return f"{place['org']}/{place['project']}/{place['repo']}"
    raise EngineError("Refused: the code repo's remote is not on GitHub or Azure DevOps, so the launcher has no "
                      "repo to clone. Nothing was started.")


def _choose(plan: dict, opts_branch: str | None) -> dict:
    if plan["branches"]:
        return plan["branches"][0]
    rows = [row for row in plan["waiting"] if opts_branch is None or row["branch"] == opts_branch]
    why = "".join(f"\n- {row['handle']}: {row['why']}" for row in rows)
    where = f" on {opts_branch}" if opts_branch else ""
    raise EngineError(f"Refused: nothing{where} can be built now.{why or ' Every task is built or done.'}\n"
                      f"See why: `build next {plan['slug']}`.")


def brief_for(project: Path, slug: str, rest: list[str], name: str | None, word: str) -> tuple[dict, dict, str]:
    from crav1_2.build_plan import _pick_words, plan_next  # noqa: PLC0415

    opts = _pick_words(rest, word)
    plan = plan_next(project, slug, rest, name, word=word)
    entry = _choose(plan, opts.get("branch"))
    records = cl.branch_group(plan["state"], entry["name"], plan["repo"], plan["slice"])
    base = records[0].get("base") if records else plan["base"]
    lines = "\n".join(f"- {row['handle']} ({row['task']}): {row['label']}" for row in entry["tasks"])
    text = TEMPLATE.format(repo=repo_slug(plan["root"]), base=base, branch=entry["name"], timeout=BUILD_TIMEOUT_MIN,
                           slug=slug, tasks=lines, worker=WORKER, project=PROJECT_DIR)
    plan["chosen_base"] = base
    return plan, entry, text


def brief_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    if not rest:
        raise EngineError("Refused: build brief takes the slice slug.")
    plan, entry, text = brief_for(project, rest[0], rest[1:], name, "brief")
    return {"wrote": False, "slug": plan["slug"], "branch": entry["name"],
            "tasks": [row["handle"] for row in entry["tasks"]], "text": text,
            "ending": cl.run_next([("Run it on the build machine (optional; the default is the walk in this session):",
                                    f"build launch {plan['slug']} branch {entry['name']}")])}


def launch_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events, read_all_events  # noqa: PLC0415

    if not rest:
        raise EngineError("Refused: build launch takes the slice slug.")
    plan, entry, text = brief_for(project, rest[0], rest[1:], name, "launch")
    slug = plan["slug"]
    shown = [*launcher(), "launch", "--brief", "<temporary brief file>", "--timeout-min", str(BUILD_TIMEOUT_MIN)]
    if not yes:
        return {"wrote": False, "slug": slug, "branch": entry["name"], "command": shown,
                "text": text + "\nWould run: " + " ".join(shlex.quote(part) for part in shown)
                        + "\nThen append branch.created (tasks with no record yet) and claim.taken for you. "
                          "Started nothing. Wrote nothing.\n",
                "ending": cl.run_next([("Say yes to start it; the skill adds yes to the same words:",
                                        f"build launch {slug} branch {entry['name']}")])}
    handle, path = tempfile.mkstemp(prefix=TEMP_PREFIX, suffix=".md")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text)
        words = ["launch", "--brief", safe(path), "--timeout-min", safe(str(BUILD_TIMEOUT_MIN))]
        code, stdout, stderr = call(words, LAUNCH_TIMEOUT)
    finally:
        Path(path).unlink(missing_ok=True)
    found = last_json(stdout)
    if code != 0 or not found or not found.get("ok") or not found.get("run_id"):
        meaning = EXIT_WORDS.get(code, f"it ended with code {code}") if code else (
            "its last line was not a JSON answer" if not found else "it did not say ok with a run id")
        raise EngineError(f"Refused: the launcher did not start the build: {meaning}: {said(found, stdout, stderr)}. "
                          "Nothing was recorded.")
    events, state = [], plan["state"]
    records = cl.branch_group(state, entry["name"], plan["repo"], plan["slice"])
    branch_id = records[-1]["branch"] if records else None
    if entry["new_tasks"] or not records:
        branch_id = new_id("branch")
        data = {"branch": branch_id, "name": entry["name"], "base": plan["chosen_base"], "slice": plan["slice"],
                "tasks": list(entry["new_tasks"] or [row["task"] for row in entry["tasks"]])}
        if plan["repo"]:
            data["repo"] = plan["repo"]
        events.append(sg.event("branch.created", data))
    ids = {rec["branch"] for rec in records} | {branch_id}
    mine = cl.own_claim(state, ids, plan["caller"], events=read_all_events(project))
    until = (datetime.now(timezone.utc) + timedelta(hours=cl.DEFAULT_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    tasks = [row["task"] for row in entry["tasks"]]
    if mine:
        tasks += [task for task in mine.get("tasks") or [] if task not in tasks]
    events.append(sg.event("claim.taken", {"claim": mine["claim"] if mine else new_id("claim"), "branch": branch_id,
                                           "tasks": tasks, "owner": plan["caller"], "until": until}))
    append_events(project, events, host_root=plan["root"])
    run_id = str(found["run_id"])
    return {"wrote": True, "slug": slug, "branch": entry["name"], "run_id": run_id, "state": found.get("state"),
            "renewed": bool(mine), "appended": [event["type"] for event in events],
            "text": f"Launched run {run_id} on {entry['name']}: the build is running in the background on the build "
                    "machine; you can carry on with the next item; the finish notice wakes the next step. Appended "
                    + ", ".join(event["type"] for event in events) + ".\n",
            "ending": cl.run_next([("See how the run is doing:", f"build status {slug} branch {entry['name']}")])}
