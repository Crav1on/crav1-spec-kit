#!/usr/bin/env python3
"""Whole-branch run for /crav1-build-walk <slug> <branch> (kit 1.155.0).

`/crav1-build-walk <slug> T5` still builds one task. `/crav1-build-walk <slug>
<branch>` builds every open task on that branch in task order and stops only
for a real stop: an open question on the next task, a stakeholder yes that is
not recorded, a manual or secret step, tests or lint that stay red after a
fair try, a wanted change outside the task's scope, someone else claiming or
changing one of the run's tasks, and always before the pull request merge.

Position is kept in the branch's build-progress file, in a `## Run` section:
the tasks built with their commits and the next task. Rerunning the same
command continues from the next open task, reuses its own claim, and repeats
no work. One claim line in claims.md names every open task on the branch, in
the 1.151.0 format, so older ready checks read it too.

Usage (JSON on stdout):
  branch_run.py parse --root <docs/specs or spec-folder> --args "<slug> <branch-or-T#>"
  branch_run.py plan --root <spec-folder> --branch <name> [--user <name>]
  branch_run.py start --root <spec-folder> --branch <name> --user <name> --yes [--hint-every N]
  branch_run.py guard --root <spec-folder> --branch <name> --user <name> [--repo <git dir>]
  branch_run.py after --json <file>
  branch_run.py record --root <spec-folder> --branch <name> --task <T#> --commit <sha>
      --tests <green|red|none> [--repo <git dir> --push]
  branch_run.py ending --json <file>
  branch_run.py status --root <spec-folder> --branch <name> --state "<state>"

Each start and record also writes one status line for the branch in
walk-progress.md, for example `running, T9 done, next T10`, `stopped before
merge`, or `merged`, with a link to this log. That file stays the one place
every skill reads.

`start` without --yes writes nothing. `record --push` pushes the work
branch with no card: the start yes covers every push in the run. It never
merges, never rebases, and never force-pushes. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()

DEFAULT_HINT_EVERY = 3
DEFAULT_FAIR_TRY = 3
RUN_HEADING = "## Run"
TASK_ARG = re.compile(r"^T?\d+,?$", re.I)
MANUAL_MARK = re.compile(r"\((?:[^)]*\b(?:manual|secret)\b[^)]*|host setup|Runs live)\)", re.I)
TASK_LINE = re.compile(r"^\s*- \[( |x|X)\][ \t]+T(\d+)\b[:.]?\s*(.*)$")
BUILT_LINE = re.compile(r"^- Built: (T\d+), commit ([0-9a-f]{7,40}), tests (green|red|none)$")
STOPS = ("question", "approval", "manual", "tests", "scope", "claimed", "changed", "sync", "merge")


_GET: str | None = None  # --get <field> on every subcommand (1.220.0, F4)


def _emit(payload: dict, status: int = 0) -> int:
    if _GET:
        return sync_mod().emit_field(json.loads(json.dumps(payload, default=list)), _GET, status)
    json.dump(payload, sys.stdout, indent=2, default=list)
    sys.stdout.write("\n")
    return status


def _load(folder: str, filename: str):
    import importlib.util

    path = Path(__file__).resolve().parents[2] / folder / "scripts" / filename
    spec = importlib.util.spec_from_file_location(filename[:-3] + "_br", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sync_mod():
    return _load("crav1-build-walk", "repo_sync.py")


def map_mod():
    return _load("crav1-tasks-ready-to-build", "build_map.py")


def claims_mod():
    return _load("crav1-build-walk", "claims.py")


def ending_mod():
    """The shared walk ending (1.156.0)."""
    return _load("crav1-tasks-ready-to-build", "walk_ending.py")


def approval_mod():
    return _load("crav1-record-approval", "approval_needed.py")


def walk_mod():
    return _load("crav1-tighten-and-plan-ready-to-build", "walk_progress.py")


def manual_mod():
    """Guided manual steps: the `## Manual` section of the progress file (1.221.0)."""
    return _load("crav1-build-walk", "manual_step.py")


def build_walk_mod():
    return _load("crav1-build-walk", "build_walk.py")


TEXT_MAX = 120


def cut(text: str, limit: int = TEXT_MAX) -> str:
    """The walk's 120-character cut for task text in an ending (1.221.0)."""
    return manual_mod().cut(text, limit)


_STAMP_STRIP = []


def _stamp_strip():
    """walk_progress.task_progress_stripped: the one owner of what a task stamp ignores (1.218.0)."""
    if not _STAMP_STRIP:
        _STAMP_STRIP.append(walk_mod().task_progress_stripped)
    return _STAMP_STRIP[0]


def set_status(root: Path, branch: str, state: str, when: str | None = None) -> str | None:
    """One status line per branch in walk-progress.md (1.155.0). Returns the line."""
    try:
        out = walk_mod().set_branch_run(Path(root), branch, state, when)
    except SystemExit:
        return None
    return out.get("line")


def held_state(current: str | None, pr=None) -> str | None:
    """A status line a late record keeps as it is (1.224.0), or None.

    `merged`, and `stopped before merge` with a pull request open (named in
    the line, or the record's own PR field). A late `- Built:` row never
    turns either back into `running, T# done, next T#`.
    """
    text = " ".join(str(current or "").split()).rstrip(".")
    low = text.lower()
    if low == "merged" or low.startswith("merged "):
        return text
    if low.startswith("stopped before merge") and (pr or re.search(r"\b(pr|pull request)\b", low)):
        return text
    return None


def current_status(root: Path, branch: str) -> dict | None:
    """This branch's status line in walk-progress.md, parsed, or None."""
    try:
        return (walk_mod().load(Path(root))["branch_runs"] or {}).get(branch)
    except (SystemExit, Exception):  # noqa: BLE001 - an unreadable file holds nothing
        return None


def run_state(next_task: str | None, done: str | None = None, current: str | None = None, pr=None) -> str:
    """The status line's state. A held line (`held_state`) stays as it is (1.224.0)."""
    held = held_state(current, pr)
    if held:
        return held
    if not next_task:
        return "stopped before merge"
    if done:
        return f"running, {done} done, next {next_task}"
    return f"running, next {next_task}"


def questions_mod():
    return _load("crav1-tasks-ready-to-build", "question_blocks.py")


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().replace(microsecond=0).isoformat()


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def tid(value) -> str:
    match = re.match(r"^T?(\d+)$", str(value).strip().rstrip(","), re.I)
    if not match:
        raise ValueError(f"not a task id: {value}")
    return f"T{int(match.group(1))}"


def file_slug(branch: str) -> str:
    return branch.replace("/", "--")


def progress_path(root: Path, branch: str) -> Path:
    return Path(root) / "build-progress" / f"{file_slug(branch)}.md"


# ---------- invocation ----------

def parse_args(tokens: list[str], specs_root: Path | None = None) -> dict:
    """task, branch, or (reserved) chain. A chain run is not in this release."""
    tokens = [tok for tok in (tokens or []) if tok.strip()]
    slug = None
    slugs = set()
    if specs_root is not None and Path(specs_root).is_dir():
        base = Path(specs_root)
        if (base / "tasks.md").is_file():
            slugs.add(base.name)
        else:
            slugs = {p.name for p in base.iterdir() if p.is_dir() and not p.name.startswith("_")}
    if tokens and tokens[0] in slugs:
        slug = tokens.pop(0)
    if tokens and tokens[0].lower() == "chain":
        return {"ok": False, "code": "chain", "slug": slug,
                "line": "A chain run is not in this release. Name a branch or a T#."}
    if not tokens:
        return {"ok": True, "mode": "pick", "slug": slug}
    if all(TASK_ARG.match(tok) for tok in tokens):
        return {"ok": True, "mode": "task", "slug": slug, "tasks": [tid(tok) for tok in tokens]}
    if len(tokens) == 1 and not TASK_ARG.match(tokens[0]):
        if slug is None and tokens[0] in slugs:
            return {"ok": True, "mode": "pick", "slug": tokens[0]}
        return {"ok": True, "mode": "branch", "slug": slug, "branch": tokens[0]}
    return {"ok": False, "code": "args", "slug": slug,
            "line": "Name one branch, or one or more T#s, not both."}


# ---------- the branch's tasks ----------

def _task_lines(tasks_text: str) -> dict:
    found = {}
    for line in (tasks_text or "").splitlines():
        match = TASK_LINE.match(line)
        if match:
            found[f"T{int(match.group(2))}"] = line
    return found


def task_stamp(line: str) -> str:
    """Hash of a task line, ignoring the checkbox and progress notes."""
    match = TASK_LINE.match(line or "")
    body = match.group(3) if match else (line or "")
    body = _stamp_strip()(body)
    body = re.sub(r"\s+", " ", body).strip()
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]


def stop_for(task_id: str, line: str, questions: list, holds: dict) -> dict | None:
    """The stop that holds this task before it is built, or None."""
    for question in questions:
        if task_id in (question.get("tasks") or []) or question.get("blocks_slice"):
            return {"kind": "question", "task": task_id,
                    "line": f"{task_id} has an open question: {question.get('text')}"}
    item = holds.get(task_id)
    if item:
        who = (item.get("who") or "").strip()
        if who.lower() in ("", "not named yet", "nobody named yet"):
            line = f"{task_id} needs a yes that is not recorded, and nobody is named to give it yet"
        else:
            line = f"{task_id} needs a yes from {who} that is not recorded"
        return {"kind": "approval", "task": task_id, "line": line}
    if MANUAL_MARK.search(line or ""):
        return {"kind": "manual", "task": task_id,
                "line": f"{task_id} has a manual, secret, or live step that needs you"}
    return None


def verify_titles(root: Path) -> dict:
    """T# -> the short title in verify.md's overview (1.176.0). Empty when there is none."""
    text = _read(Path(root) / "verify.md")
    if not text:
        return {}
    try:
        rows = _load("crav1-verify-build-against-spec", "verify_rows.py").overview_rows(text)
    except (OSError, RuntimeError, AttributeError):
        return {}
    return {task: cells[0] for task, cells in rows.items() if cells and cells[0].strip()}


def short_label(task_id: str, task: dict, titles: dict) -> str:
    """The plan's label: verify.md's short title, else the map's name (1.176.0).

    Never the first 80 characters of the task body with an ellipsis. The full
    name stays in `full` for the ending, which shows it uncut (1.174.0).
    """
    title = re.sub(r"\s+", " ", titles.get(task_id) or "").strip()
    if title:
        return f"{task_id} {title}"
    return task.get("label") or task_id


def branch_plan(root: Path, branch: str, user: str | None = None) -> dict:
    """Open tasks on the branch in task order, each with the stop that holds it."""
    root = Path(root)
    tasks_text = _read(root / "tasks.md")
    if not tasks_text:
        return {"ok": False, "code": "tasks", "line": f"No tasks.md in {root}."}
    spec_text = _read(root / "spec.md")
    plan_path = root / "plan.md"
    plan_text = _read(plan_path) if plan_path.is_file() else None
    bm = map_mod()
    built = bm.build(root.name, spec_text, plan_text, tasks_text)
    match = [b for b in built["branches"] if b["name"] == branch]
    if not match:
        names = [b["name"] for b in built["branches"]]
        return {"ok": False, "code": "branch",
                "line": f"No task in tasks.md is on {branch}.", "branches": names}
    found = match[0]
    analysed = bm.task_order.analyse(bm.parse_tasks(tasks_text))
    order = {n: i for i, n in enumerate(analysed["order"])}
    lines = _task_lines(tasks_text)
    ids = [f"T{t['id']}" for t in bm.parse_tasks(tasks_text)]
    questions = questions_mod().kept_open(spec_text, task_ids=ids)
    holds = approval_mod().holds(spec_text, ids) if spec_text else {}
    claims = claims_mod().parse_claims(_read(root / "claims.md"))["claims"]
    titles = verify_titles(root)
    manual = manual_mod().manual_state(_read(progress_path(root, branch)))
    rows = []
    for task in sorted(found["tasks"], key=lambda t: (order.get(t["id"], 10**6), t["id"])):
        task_id = f"T{task['id']}"
        line = lines.get(task_id, "")
        row = {
            "id": task_id,
            "label": short_label(task_id, task, titles),
            "full": task.get("label") or task_id,
            "done": bool(task.get("done")),
            "deps": [f"T{d}" for d in task.get("deps") or []],
            "stamp": task_stamp(line),
            "stop": None,
        }
        if not row["done"]:
            row["stop"] = stop_for(task_id, line, questions, holds)
            claim = claims_mod().claim_for(claims, task_id)
            if claim and user and not same_person(claim["user"], user):
                row["stop"] = {"kind": "claimed", "task": task_id,
                               "line": f"{task_id} is {claim['phrase']}"}
            # 1.221.0: a parked manual task waits on you and is not the stop;
            # a manual task done and waiting on a later check is not either.
            if task_id in manual["parked"]:
                row["parked"] = manual["parked"][task_id]
            if task_id in manual["waiting_check"]:
                row["waiting_check"] = manual["waiting_check"][task_id]
        rows.append(row)
    open_rows = [row for row in rows if not row["done"]]
    live = [row for row in open_rows if not row.get("parked") and not row.get("waiting_check")]
    return {
        "ok": True,
        "branch": branch,
        "status": found.get("status"),
        "tasks": rows,
        "open": [row["id"] for row in open_rows],
        "done": [row["id"] for row in rows if row["done"]],
        "parked": {row["id"]: row["parked"] for row in open_rows if row.get("parked")},
        "waiting_check": {row["id"]: row["waiting_check"] for row in open_rows if row.get("waiting_check")},
        "first_stop": next((row["stop"] for row in live if row["stop"]), None),
    }


def same_person(left, right) -> bool:
    return (left or "").strip().casefold() == (right or "").strip().casefold()


# ---------- progress (the ## Run section) ----------

def parse_run(text: str) -> dict | None:
    """The ## Run section of a build-progress file, or None."""
    lines = (text or "").splitlines()
    span = run_span(lines)
    if span is None:
        return None
    run = {"yes": None, "next": None, "hint_every": DEFAULT_HINT_EVERY,
           "built": [], "stamps": {}, "session": 0}
    for line in lines[span[0] + 1:span[1]]:
        stripped = line.strip()
        if stripped.startswith("Run yes:"):
            run["yes"] = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("Next task:"):
            value = stripped.split(":", 1)[1].strip()
            run["next"] = None if value == "none" else value
        elif stripped.startswith("Specs start:"):
            run["specs_start"] = stripped.split(":", 1)[1].strip() or None
        elif stripped.startswith("Fresh session hint:"):
            match = re.search(r"(\d+)", stripped)
            if match:
                run["hint_every"] = int(match.group(1))
        elif stripped.startswith("Task stamps:"):
            for part in stripped.split(":", 1)[1].split(","):
                bits = part.split()
                if len(bits) == 2:
                    run["stamps"][bits[0]] = bits[1]
        else:
            match = BUILT_LINE.match(stripped)
            if match:
                run["built"].append({"task": match.group(1), "commit": match.group(2),
                                     "tests": match.group(3)})
    return run


def _git_head(root: Path) -> str | None:
    try:
        proc = subprocess.run(["git", "-C", str(root), "rev-parse", "--short=12", "HEAD"], capture_output=True,
                              text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.strip() or None if proc.returncode == 0 else None


def render_run(run: dict) -> str:
    lines = [RUN_HEADING, "", "Run: whole branch", f"Run yes: {run['yes']}"]
    if run.get("hint_every", DEFAULT_HINT_EVERY) != DEFAULT_HINT_EVERY:
        lines.append(f"Fresh session hint: every {run['hint_every']} tasks")
    stamps = ", ".join(f"{task} {stamp}" for task, stamp in run.get("stamps", {}).items())
    if stamps:
        lines.append(f"Task stamps: {stamps}")
    lines.append(f"Next task: {run.get('next') or 'none'}")
    if run.get("specs_start"):
        lines.append(f"Specs start: {run['specs_start']}")
    for row in run.get("built", []):
        lines.append(f"- Built: {row['task']}, commit {row['commit']}, tests {row['tests']}")
    return "\n".join(lines) + "\n"


RUN_KEYS = ("Run:", "Run yes:", "Fresh session hint:", "Task stamps:", "Next task:", "Specs start:", "- Built:")


def run_span(lines: list[str]) -> tuple[int, int] | None:
    """(heading, end) of the `## Run` section, or None (1.224.0).

    The section is its heading and the lines `render_run` writes. It ends at
    the next heading, a `- Step:` block, or any other line, so the walk steps
    `build_walk.py progress record` appends after it are never part of it.
    """
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == RUN_HEADING)
    except StopIteration:
        return None
    end = start + 1
    while end < len(lines):
        stripped = lines[end].strip()
        if lines[end].startswith("## ") or (stripped and not stripped.startswith(RUN_KEYS)):
            break
        end += 1
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    return start, end


def write_run(path: Path, run: dict, branch: str) -> None:
    """Refresh the `## Run` section in place (1.224.0); every other line stays."""
    text = _read(path)
    if not text:
        text = f"# Build progress\n\nWalk: build-walk\nBranch: {branch}\nOwner: self\n"
    lines = text.splitlines()
    span = run_span(lines)
    block = render_run(run).rstrip("\n").splitlines()
    if span is None:
        body = "\n".join(lines).rstrip() + "\n\n" + "\n".join(block) + "\n"
    else:
        after = lines[span[1]:]
        while after and not after[0].strip():
            after.pop(0)
        body = "\n".join(lines[:span[0]] + block + ([""] + after if after else [])).rstrip() + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def load_run(root: Path, branch: str) -> dict | None:
    return parse_run(_read(progress_path(root, branch)))


# ---------- start and resume ----------

def start(root: Path, branch: str, user: str, yes: bool, hint_every: int | None = None,
          now: str | None = None) -> dict:
    """Claim the branch and write the run section. Resume reuses both."""
    root = Path(root)
    plan = branch_plan(root, branch, user)
    if not plan["ok"]:
        return plan
    existing = load_run(root, branch)
    claims = claims_mod().parse_claims(_read(root / "claims.md"))["claims"]
    mine = [c for c in claims if c["branch"] == branch and same_person(c["user"], user)]
    others = [row["stop"] for row in plan["tasks"] if row["stop"] and row["stop"]["kind"] == "claimed"]
    if others:
        return {"ok": False, "code": "claimed", "stop": others[0], "line": others[0]["line"]}
    built = {row["task"] for row in (existing or {}).get("built", [])}
    waits = set(plan.get("parked") or {}) | set(plan.get("waiting_check") or {})
    remaining = [t for t in plan["open"] if t not in built and t not in waits]
    next_task = remaining[0] if remaining else None
    held = set(claims_mod().claimed_ids(mine))
    resume = existing is not None and existing.get("yes") is not None
    claim_action = "reuse" if remaining and set(remaining) <= held else ("none" if not remaining else "add")
    # 1.221.0: on resume at a manual stop, ask Done? first, never the same stop again.
    ask_done = sorted(plan.get("parked") or {}, key=lambda t: int(t[1:]))
    stop = plan["first_stop"]
    if resume and stop and stop.get("kind") == "manual" and stop.get("task") == next_task and next_task not in ask_done:
        ask_done.append(next_task)
    payload = {
        "ok": True,
        "branch": branch,
        "resume": resume,
        "next_task": next_task,
        "remaining": remaining,
        "built": sorted(built, key=lambda t: int(t[1:])),
        "claim": claim_action,
        "first_stop": plan["first_stop"],
        "ask_done": ask_done,
        "card": None if resume else {"words": ["yes", "stop"], "recommended": "yes",
                                      "action": f"claim {', '.join(remaining)} on {branch}, then build, commit, and push each task without another card"},
    }
    if not yes:
        payload["wrote"] = False
        return payload
    if claim_action == "add":
        added = claims_mod().add_claim(root, branch, remaining, user)
        if not added.get("ok"):
            return {**added, "stop": {"kind": "claimed", "line": added.get("line")}}
        payload["claim_line"] = f"In progress: {branch}, {', '.join(remaining)}, {user}, since {added['added']['since']}"
        payload["commit_message"] = added["commit_message"]
    run = existing or {"built": [], "stamps": {}, "hint_every": DEFAULT_HINT_EVERY}
    run["yes"] = run.get("yes") or f"{user}, {now or now_iso()}"
    if hint_every:
        run["hint_every"] = int(hint_every)
    run["stamps"] = {row["id"]: row["stamp"] for row in plan["tasks"] if row["id"] in remaining} or run.get("stamps", {})
    run["next"] = next_task
    if not run.get("specs_start"):
        # 1.222.0: the ending's Written: line is read from git against this commit.
        run["specs_start"] = _git_head(root)
    write_run(progress_path(root, branch), run, branch)
    last = run["built"][-1]["task"] if run.get("built") else None
    payload["status_line"] = set_status(root, branch, run_state(next_task, last))
    payload["wrote"] = True
    payload["progress"] = str(progress_path(root, branch))
    return payload


# ---------- before each task ----------

def _upstream_author(repo: Path | None, path: Path) -> str | None:
    if repo is None:
        return None
    proc = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%an", "@{upstream}", "--", str(path)],
                          capture_output=True, text=True, check=False)
    name = (proc.stdout or "").strip()
    return name or None


def guard(root: Path, branch: str, user: str, repo: Path | None = None) -> dict:
    """After the fetch and merge: stop when someone else claimed or changed a run task."""
    root = Path(root)
    run = load_run(root, branch)
    if run is None:
        return {"ok": False, "code": "run", "line": f"No run is recorded for {branch}. Start it first."}
    claims = claims_mod().parse_claims(_read(root / "claims.md"))["claims"]
    built = {row["task"] for row in run["built"]}
    watched = [task for task in run["stamps"] if task not in built]
    for task in watched:
        claim = claims_mod().claim_for(claims, task)
        if claim and not same_person(claim["user"], user):
            return {"ok": True, "stop": True, "kind": "claimed", "task": task, "who": claim["user"],
                    "line": f"{task} is now {claim['phrase']}. Stopped before building it."}
    lines = _task_lines(_read(root / "tasks.md"))
    for task in watched:
        line = lines.get(task)
        if line is None:
            who = _upstream_author(repo, root / "tasks.md") or "someone"
            return {"ok": True, "stop": True, "kind": "changed", "task": task, "who": who,
                    "line": f"{task} was removed from tasks.md by {who}. Stopped before building it."}
        if task_stamp(line) != run["stamps"][task]:
            who = _upstream_author(repo, root / "tasks.md") or "someone"
            return {"ok": True, "stop": True, "kind": "changed", "task": task, "who": who,
                    "line": f"{task} was changed in tasks.md by {who}: {line.strip()}. Stopped before building it."}
    return {"ok": True, "stop": False, "line": "No one else claimed or changed this run's tasks."}


# ---------- after each task ----------

def after(state: dict) -> dict:
    """Keep going or stop, after one task was built and tested.

    state: task, next (T# or null), next_stop (stop dict or null), tests
    ("green", "red", "none"), attempts (fix tries so far), fair_try
    (default 3), out_of_scope (text or empty), done_in_session (count),
    hint_every (default 3), command (the resume command).
    """
    task = tid(state["task"])
    tests = state.get("tests") or "none"
    attempts = int(state.get("attempts") or 0)
    fair = int(state.get("fair_try") or DEFAULT_FAIR_TRY)
    if state.get("out_of_scope"):
        return {"stop": True, "kind": "scope", "task": task,
                "line": f"{task} wants a change outside its scope: {state['out_of_scope']}"}
    if tests == "red":
        if attempts < fair:
            return {"stop": False, "action": "fix", "task": task,
                    "line": f"{task} tests are red, fix try {attempts + 1} of {fair}"}
        return {"stop": True, "kind": "tests", "task": task,
                "line": f"{task} tests or lint are still red after {attempts} tries"}
    nxt = state.get("next")
    word = "tests green" if tests == "green" else "no tests to run"
    if not nxt:
        return {"stop": True, "kind": "merge", "task": task,
                "line": f"{task} done, {word}. Every task on the branch is built. Stopping before the merge."}
    nxt = tid(nxt)
    if state.get("next_stop"):
        stop = dict(state["next_stop"])
        stop.setdefault("kind", "question")
        if stop["kind"] == "manual":
            # 1.221.0: a manual, secret or live step pauses the walk with a
            # guided checklist; it does not end the run.
            return {"stop": False, "action": "manual", "task": nxt,
                    "line": f"{task} done, {word}. {nxt} is a manual step: its guided checklist is next",
                    "checklist": f"manual_step.py checklist --root <spec-folder> --task {nxt}"}
        return {"stop": True, "kind": stop["kind"], "task": nxt,
                "line": f"{task} done, {word}. Stopped before {nxt}: {stop.get('line') or stop['kind']}"}
    line = f"{task} done, {word}, starting {nxt}"
    count = int(state.get("done_in_session") or 0)
    every = int(state.get("hint_every") or DEFAULT_HINT_EVERY)
    hint = None
    if every > 0 and count > 0 and count % every == 0:
        command = state.get("command") or "/crav1-build-walk"
        hint = f"{count} tasks in this session; a fresh session with `{command}` keeps the context small"
        line = f"{line} ({hint})"
    return {"stop": False, "action": "continue", "task": task, "next": nxt, "line": line, "hint": hint}


def _toplevel(path: Path) -> Path | None:
    proc = _git(path, "rev-parse", "--show-toplevel")
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip()).resolve()


def _inside(path: Path, repo: Path) -> bool:
    try:
        path.resolve().relative_to(repo.resolve())
        return True
    except ValueError:
        return False


def work_item_mention(root: Path, specs_repo: Path | None = None, tasks: list[str] | None = None) -> str | None:
    """The work-item mention for a specs-repo commit (1.176.0, 1.221.0).

    1.221.0: the style comes from work-item.md and the specs repo
    (`work_item_pick.mention_for` in crav1-finalize-commit): a full token such
    as `AB#2` is used as written, a bare id takes the specs repo's remote
    prefix, and anything else is no mention, never a guessed bare `#N`.
    """
    try:
        return _load("crav1-finalize-commit", "work_item_pick.py").mention_for(
            Path(root), specs_repo, tasks or [])["text"]
    except Exception:  # noqa: BLE001 - no picker: only a full AB# token is safe
        match = re.search(r"\bAB#\d+\b", _read(Path(root) / "work-item.md"))
        return match.group(0) if match else None


def repos_for(root: Path, repo: Path | None = None, specs_repo: Path | None = None,
              code_repo: Path | None = None) -> dict:
    """Keep the specs repo and the code repo apart (1.176.0).

    The specs repo is `--specs-repo`, else the git top level of `--root`. The
    code repo is `--code-repo`, else a `--repo` that does not hold the specs
    folder (the older single flag). Checked before anything is written.
    """
    root = Path(root)
    specs = Path(specs_repo).resolve() if specs_repo else None
    code = Path(code_repo).resolve() if code_repo else None
    if repo is not None:
        given = Path(repo).resolve()
        if _inside(root, given):
            specs = specs or given
        else:
            code = code or given
    if specs is None:
        specs = _toplevel(root)
    if specs is None or not _inside(root, specs):
        return {"ok": False, "code": "specs-repo",
                "line": f"The spec folder {root} is not inside the specs repo; pass --specs-repo. Nothing was written."}
    if code is not None and _toplevel(code) is None:
        return {"ok": False, "code": "code-repo",
                "line": f"{code} is not a git repo; pass the code repo with --code-repo. Nothing was written."}
    return {"ok": True, "specs": specs, "code": code}


def record(root: Path, branch: str, task: str, commit: str, tests: str,
           repo: Path | None = None, push: bool = False,
           specs_repo: Path | None = None, code_repo: Path | None = None) -> dict:
    """Write one built task to the run section, commit it, and push with no card.

    1.176.0: the specs repo and the code repo are kept apart. Every check runs
    before anything is written, so a bad path never leaves a half-written
    run. The specs commit ends with the work-item mention. 1.224.0: it holds
    only what this record wrote: the progress file (the `## Run` section is
    refreshed in place, every `- Step:` block kept), this branch's status
    line in walk-progress.md, and this task's verify row. Nothing else in
    those files, and nothing in claims.md, goes in or is left staged.
    `--push` pushes the work branch in the code repo and the specs repo.
    """
    root = Path(root)
    run = load_run(root, branch)
    if run is None or not run.get("yes"):
        return {"ok": False, "code": "run", "line": "No run yes is recorded. Nothing is pushed without the start yes."}
    task = tid(task)
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit or ""):
        return {"ok": False, "code": "commit", "line": f"not a commit sha: {commit}"}
    if tests not in ("green", "red", "none"):
        return {"ok": False, "code": "tests", "line": "tests is green, red, or none"}
    commits = repo is not None or specs_repo is not None or code_repo is not None
    repos = repos_for(root, repo, specs_repo, code_repo) if commits else {"ok": True, "specs": None, "code": None}
    if not repos["ok"]:
        return repos
    run["built"] = [row for row in run["built"] if row["task"] != task]
    run["built"].append({"task": task, "commit": commit[:12], "tests": tests})
    built = {row["task"] for row in run["built"]}
    plan = branch_plan(root, branch)
    order = plan.get("tasks") or []
    remaining = [row["id"] for row in order if not row["done"] and row["id"] not in built
                 and not row.get("parked") and not row.get("waiting_check")]
    run["next"] = remaining[0] if remaining else None
    path = progress_path(root, branch)
    write_run(path, run, branch)
    # 1.224.0: a run stopped before the merge with its pull request open (or
    # merged) keeps that line; a late Built row does not make it running again.
    current = current_status(root, branch)
    state = run_state(run["next"], task, (current or {}).get("state"), state_mod().pr_of(_read(path)))
    if current and state == current.get("state"):
        status = walk_mod().branch_run_line(current)
    else:
        status = set_status(root, branch, state)
    out = {"ok": True, "task": task, "next_task": run["next"], "progress": str(path),
           "status_line": status, "committed": False, "pushed": False}
    if not commits:
        return out
    specs = repos["specs"]
    # 1.224.0: only what this record wrote goes in the commit: the progress
    # file, this branch's status line, and this task's verify row. Other
    # uncommitted edits in walk-progress.md, claims.md or verify.md stay
    # uncommitted and unstaged.
    blobs = {_rel(path, specs): _read(path)}
    status_text = own_status_text(root, specs, branch)
    if status_text is not None:
        blobs[_rel(root / "walk-progress.md", specs)] = status_text
    row_text = own_verify_text(root, specs, task)
    if row_text is not None:
        blobs[_rel(root / "verify.md", specs)] = row_text
    subject = f"Record {task} on {branch} with its verify evidence"
    mention = work_item_mention(root, specs, [task])
    message = subject + (f"\n\n{mention}" if mention else "")
    out["committed"] = commit_only(specs, blobs, message)
    out["specs_repo"] = str(specs)
    out["code_repo"] = str(repos["code"]) if repos["code"] else None
    out["files"] = list(blobs)
    if push:
        if repos["code"] is not None:
            code_push = push_branch(repos["code"], branch)
            out["code_pushed"] = code_push.get("pushed", False)
            if not code_push.get("pushed"):
                out.update(code_push)
                return out
        current = _git(specs, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or branch
        # 1.220.0 (F2): other-slice commits on origin are merged in (never a
        # rebase) and the push is retried, as at the start of the walk.
        try:
            specs_push = sync_mod().push_other_slices(specs, root, current)
        except Exception:  # noqa: BLE001 - the plain push still runs
            specs_push = push_branch(specs, current)
        out["specs_pushed"] = bool(specs_push.get("pushed"))
        if specs_push.get("merged"):
            out["merged_origin"] = True
            out["merge_line"] = specs_push.get("line")
        if not specs_push.get("pushed"):
            out.update({k: v for k, v in specs_push.items() if k not in ("pushed", "ok")})
        out["pushed"] = bool(out.get("code_pushed", True)) and out["specs_pushed"]
    return out


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)


def _rel(path: Path, repo: Path) -> str:
    return Path(path).resolve().relative_to(Path(repo).resolve()).as_posix()


def _head_text(repo: Path, rel: str) -> str | None:
    proc = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"], capture_output=True, check=False)
    return proc.stdout.decode("utf-8") if proc.returncode == 0 else None


def own_status_text(root: Path, specs: Path, branch: str) -> str | None:
    """walk-progress.md as committed, with only this branch's status line from the tree (1.224.0).

    None when the tree has no line for the branch or the commit already has it.
    The line is set with `walk_progress.set_branch_run`, the one writer.
    """
    import tempfile
    try:
        wp = walk_mod()
        line = (wp.load(Path(root))["branch_runs"] or {}).get(branch)
    except (SystemExit, Exception):  # noqa: BLE001 - an unreadable file adds nothing
        return None
    if not line:
        return None
    head = _head_text(specs, _rel(Path(root) / "walk-progress.md", specs))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / Path(root).name
        folder.mkdir()
        target = folder / "walk-progress.md"
        if head is not None:
            target.write_text(head, encoding="utf-8")
            if (wp.load(folder)["branch_runs"] or {}).get(branch) == line:
                return None
        try:
            wp.set_branch_run(folder, branch, line["state"], line["when"])
        except SystemExit:
            return None
        return target.read_text(encoding="utf-8")


def own_verify_text(root: Path, specs: Path, task: str) -> str | None:
    """verify.md as committed, with only this task's row and tip from the tree (1.224.0), or None."""
    path = Path(root) / "verify.md"
    if not path.is_file():
        return None
    head = _head_text(specs, _rel(path, specs))
    if head is None:
        return None
    work = _read(path)
    mine = re.compile(rf"^(?:\|\s*{task}\s*\||- {task}: )")
    rows = {line[:2]: line for line in work.splitlines() if mine.match(line)}
    out = [rows.get(line[:2], line) if mine.match(line) else line for line in head.splitlines()]
    text = "\n".join(out) + ("\n" if head.endswith("\n") else "")
    try:
        text = _load("crav1-verify-build-against-spec", "verify_rows.py").recount(text)
    except (OSError, RuntimeError, AttributeError):
        pass
    return None if text == head else text


def commit_only(repo: Path, blobs: dict, message: str) -> bool:
    """Commit exactly these file texts on top of HEAD, nothing else (1.224.0).

    A temporary index starts from HEAD, so what is already staged and any
    other edit stay out of the commit. The real index then holds the
    committed text for these paths, so nothing is left staged.
    """
    import os
    import tempfile
    head = _git(repo, "rev-parse", "--verify", "-q", "HEAD").stdout.strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp) / "index")}

        def run(*args: str, data: bytes | None = None, temp: bool = True) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True,
                                  check=False, env=env if temp else None)

        if head:
            run("read-tree", "HEAD")
        entries = []
        for rel, text in blobs.items():
            sha = run("hash-object", "-w", "--stdin", "--path", rel, data=text.encode("utf-8")).stdout.decode().strip()
            listed = run("ls-tree", "HEAD", "--", rel).stdout.decode().split() if head else []
            mode = listed[0] if listed else "100644"
            if not sha:
                continue
            run("update-index", "--add", "--cacheinfo", f"{mode},{sha},{rel}")
            entries.append(f"{mode},{sha},{rel}")
        tree = run("write-tree").stdout.decode().strip()
        if not tree or (head and tree == _git(repo, "rev-parse", "HEAD^{tree}").stdout.strip()):
            return False
        if run("commit", "-q", "-m", message).returncode != 0:
            return False
    for entry in entries:
        run("update-index", "--add", "--cacheinfo", entry, temp=False)
    return True


def push_branch(repo: Path, branch: str) -> dict:
    """Plain push of the work branch. Never --force. Sets upstream on the first push."""
    upstream = _git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if upstream.returncode == 0:
        proc = _git(repo, "push")
    else:
        proc = _git(repo, "push", "-u", "origin", branch)
    if proc.returncode != 0:
        return {"pushed": False, "stop": True, "kind": "sync",
                "line": "The push was rejected. Merge origin in (never rebase), then rerun the walk.",
                "detail": (proc.stderr or proc.stdout or "").strip()}
    return {"pushed": True}


# ---------- the ending ----------

def _label(task) -> str:
    if isinstance(task, dict):
        ident = tid(task.get("id"))
        title = (task.get("title") or "").strip()
        number = int(ident[1:]) if ident[1:].isdigit() else ident
        if title:
            return f"{title} ({ident})" if isinstance(number, int) else f"{ident} {title}"
        return ident
    text = str(task).strip()
    wrapped = re.search(r"^(.*?)\s*\((T\d+)\)\s*$", text)
    if wrapped and wrapped.group(1).strip():
        return text
    match = re.match(r"^T?(\d+)\b\s*(.*)$", text, re.I)
    if not match:
        return text
    title = match.group(2).strip()
    ident = f"T{int(match.group(1))}"
    return f"{title} ({ident})" if title else ident


_STATE_MOD = None


def state_mod():
    """The shared task state, with pr_of (1.222.0). Loaded once."""
    global _STATE_MOD
    if _STATE_MOD is None:
        _STATE_MOD = _load("crav1-tasks-ready-to-build", "task_state.py")
    return _STATE_MOD


def state_from_progress(root: Path, branch: str, notes: list | None = None) -> dict:
    """The ending state read from build-progress/<branch>.md itself (1.176.0).

    The pull request, the base, what was built (with full task names from
    tasks.md), what is left, and the other ready branches. The agent no longer
    hand-builds a JSON file for the ending.
    """
    root = Path(root)
    path = progress_path(root, branch)
    text = _read(path)
    run = parse_run(text) or {"built": [], "next": None}
    head = text.split("\n- Step:", 1)[0]
    base = re.search(r"^Cut from:\s*(\S+)", head, re.M)
    plan = branch_plan(root, branch)
    labels = {row["id"]: row.get("full") or row["label"] for row in plan.get("tasks") or []}
    built = []
    seen = set()
    for row in run.get("built") or []:
        # 1.221.0: each task once in the done list, even when the log has it twice.
        if row["task"] in seen:
            continue
        seen.add(row["task"])
        label = labels.get(row["task"]) or row["task"]
        title = ""
        if label.startswith(row["task"]):
            title = label[len(row["task"]):].strip()
        elif label.endswith(f"({row['task']})"):
            title = label[: -len(f"({row['task']})")].strip()
        built.append({**row, "title": title})
    built_ids = {row["task"] for row in built}
    # 1.222.0: the record's own PR field only, never a task title.
    pr = state_mod().pr_of(text)
    stop = live_stop(plan, run, built_ids)
    try:
        slug = walk_mod().command_slug(root)
    except Exception:  # noqa: BLE001 - the slug is words only
        slug = root.name
    try:
        ready = walk_mod().ready_branches(root)
    except Exception:  # noqa: BLE001 - a bad ready check must not hide the ending
        ready = []
    short = {row["id"]: row.get("label") or row["id"] for row in plan.get("tasks") or []}
    # 1.222.0: every task ticked in this run, manual ones too, from the record.
    ticked = []
    for task in ticked_in_record(text):
        if task in built_ids:
            continue
        label = labels.get(task) or task
        title = label[len(task):].strip() if label.startswith(task) else (
            label[: -len(f"({task})")].strip() if label.endswith(f"({task})") else "")
        ticked.append({"task": task, "title": title, "ticked": True})
    return {
        "slug": slug,
        "branch": branch,
        "pr": pr,
        "ticked": ticked,
        "specs_start": run.get("specs_start") or ending_mod_run().specs_start(text),
        "pr_state": live_pr_state(root, branch, pr) if stop.get("kind") == "merge" else None,
        "base": base.group(1) if base else "develop",
        "stop": stop,
        "built": built,
        "parked": [{"task": t, "label": short.get(t, t), "why": why} for t, why in (plan.get("parked") or {}).items()],
        "waiting_check": [{"task": t, "label": short.get(t, t), "check": c}
                          for t, c in (plan.get("waiting_check") or {}).items()],
        "ready_branches": ready,
        "notes": list(notes or []),
        "own_files": own_files(root, pr),
    }


_TICK_STEP = re.compile(r"^- Step:\s*tick\s+(T\d+(?:\s*(?:,|and)\s*T\d+)*)\s*$(?P<body>(?:\n  .*)*)", re.M | re.I)
_MANUAL_DONE = re.compile(r"^- Manual done: (T\d+), checks passed", re.M)


def ticked_in_record(text: str) -> list[str]:
    """Tasks the record shows ticked: a done `tick T#` step or a `Manual done:` line (1.222.0)."""
    out: list[str] = []
    for match in _TICK_STEP.finditer(text or ""):
        result = re.search(r"^  Result:\s*(.*)$", match.group("body") or "", re.M)
        if not result or not re.match(r"(done|merged)\b", result.group(1).strip(), re.I):
            continue
        for number in re.findall(r"T(\d+)", match.group(1)):
            if f"T{int(number)}" not in out:
                out.append(f"T{int(number)}")
    for match in _MANUAL_DONE.finditer(text or ""):
        if match.group(1) not in out:
            out.append(match.group(1))
    return out


def live_stop(plan: dict, run: dict, built_ids: set) -> dict:
    """The stop from the live run state (1.221.0), never from the first unticked task.

    The run's `Next task:` is where the walk stands. A task built, parked as
    waiting on you, or done and waiting on a later check is never the stop,
    so a later check that moved on is not named again.
    """
    rows = {row["id"]: row for row in plan.get("tasks") or []}
    waiting = set(plan.get("parked") or {}) | set(plan.get("waiting_check") or {})
    left = [t for t in plan.get("open") or [] if t not in built_ids and t not in waiting]
    if not left:
        return {"kind": "merge"}
    current = run.get("next") if run.get("next") in left else left[0]
    found = (rows.get(current) or {}).get("stop")
    if found:
        return {"kind": found.get("kind") or "question", "line": found.get("line"), "task": current}
    return {"kind": "next", "task": current, "line": f"{current} is next to build"}


def live_pr_state(root: Path, branch: str, pr) -> str | None:
    """`merged` when the branch's status line or the host (read-only) says so (1.221.0)."""
    text = _read(Path(root) / "walk-progress.md")
    if re.search(rf"(?m)^- Branch run: {re.escape(branch)}: merged\b", text):
        return "merged"
    if not pr:
        return None
    try:
        found = build_walk_mod().host_pr_state(root, pr)
    except Exception:  # noqa: BLE001 - an unread host leaves the ending as it was
        return None
    state = found.get("state") if isinstance(found, dict) else found
    return str(state) if state else None


def own_files(root: Path, pr=None) -> list[str]:
    """Files the walk wrote and did not commit, which it may commit itself (1.221.0).

    The progress files, claims.md and verify.md; spec.md only when its change is
    the `Synced at:` line alone; and the pull request's own note. Paths are from
    the specs repo's top level.
    """
    try:
        return build_walk_mod().own_files(Path(root), pr)
    except Exception:  # noqa: BLE001 - no git, nothing to offer
        return []


def ending(state: dict) -> dict:
    """Run next, then what was built, then what is left. One string."""
    slug = state.get("slug")
    branch = state["branch"]
    prefix = f"/crav1-build-walk {slug}" if slug else "/crav1-build-walk"
    stop = state.get("stop") or {"kind": "merge"}
    if isinstance(stop, str):
        # A plain "merge" or "question" is the stop kind (1.176.0).
        stop = {"kind": stop.strip() or "merge"}
    kind = stop.get("kind") or "merge"
    pr = state.get("pr")
    merged = str(state.get("pr_state") or "").lower() == "merged"
    runs = []
    if kind == "merge":
        if merged and pr:
            # 1.221.0: the live state says merged; never "Merge PR N" again.
            runs.append(f"Tick the tasks on {branch}, now that pull request {pr} is merged:\n`{prefix} {branch}`")
        elif not pr or state.get("pr_failed"):
            runs.append(f"Open the pull request for {branch}:\n`/crav1-open-pr`")
        else:
            # 1.224.0: the one place the ending says the pull request is open and merges next.
            runs.append(f"Merge pull request {pr} into {state.get('base') or 'develop'}, after your yes:\n`{prefix} {branch}`")
    elif kind == "next":
        runs.append(f"Continue {branch} with {stop.get('task') or 'the next task'}:\n`{prefix} {branch}`")
    elif kind == "manual":
        runs.append(f"Do the manual step for {stop.get('task') or 'the task'}, guided one step at a time:\n`{prefix} {branch}`")
    else:
        settled = cut(str(stop.get('line') or kind).rstrip('.'))
        runs.append(f"Continue {branch} once this is settled ({settled}):\n`{prefix} {branch}`")
    em = ending_mod()
    for other in state.get("ready_branches") or []:
        if not isinstance(other, dict):
            other = {"branch": str(other), "tasks": []}
        name = other.get("branch")
        if not name or name == branch:
            continue
        tasks = [_label(task) for task in other.get("tasks") or []]
        opens = [_label(task) for task in (other.get("open_tasks") or other.get("tasks") or [])]
        if tasks:
            # One block per ready branch (1.164.0).
            waits = {tid(task.get("id")): task.get("waits") for task in (other.get("open_tasks") or []) if isinstance(task, dict) and task.get("waits")}
            runs.append(em.branch_block(name, opens or tasks[:1], first=tasks[0], slug=slug, about=other.get("about"), waits=waits))
    built = state.get("built") or []
    header = None
    rows = []
    if built:
        # 1.224.0: the Run next label already says the pull request's state; not again here.
        header = f"Built on {branch}:"
        rows = []
        listed = set()
        for row in built:
            if not isinstance(row, dict):
                row = {"task": str(row)}
            if str(row.get("task")) in listed:
                continue  # 1.221.0: each task id once
            listed.add(str(row.get("task")))
            bits = []
            if row.get("commit"):
                bits.append(f"commit {str(row['commit'])[:7]}")
            if row.get("tests"):
                bits.append(f"tests {row['tests']}")
            tail = (": " + ", ".join(bits)) if bits else ""
            shown = cut(row.get("title") or "")
            name = f"{shown} ({row.get('task')})" if shown else str(row.get("task"))
            rows.append(f"- {name}{tail}")
    ticked = [row for row in state.get("ticked") or [] if isinstance(row, dict) and row.get("task")
              and str(row["task"]) not in {str(r.get("task")) if isinstance(r, dict) else str(r) for r in built}]
    if ticked:
        # 1.222.0: a task ticked in the run (a manual one too) is in the lead.
        header = header or f"Done on {branch}:"
        for row in ticked:
            shown = cut(row.get("title") or "")
            name = f"{shown} ({row['task']})" if shown else str(row["task"])
            rows.append(f"- {name}: ticked")
    left = []
    if kind not in ("merge", "next") and stop.get("line"):
        left.append(f"- Stopped: {cut(stop['line'])}")
    for row in state.get("parked") or []:
        left.append(f"- Waiting on you: {cut(row.get('label') or row.get('task'))} ({cut(row.get('why') or '', 80)}); "
                    "say done when it is done")
    for row in state.get("waiting_check") or []:
        # 1.221.0: a task that is not ticked is never called done; it waits.
        left.append(f"- Waiting on its check, not ticked yet: {cut(row.get('label') or row.get('task'))} "
                    f"({cut(row.get('check') or '', 80)})")
    for row in state.get("skipped") or []:
        left.append(f"- Skipped {row.get('task')}: {row.get('why')}")
    for text in state.get("questions") or []:
        left.append(f"- Open question: {text}")
    for text in state.get("verify_behind") or []:
        left.append(f"- verify.md is behind: {text}")
    text = em.compose(run=runs, built=rows, built_header=header, left=left, catch_up=state.get("catch_up") or None)
    notes = [str(note).strip() for note in state.get("notes") or [] if str(note).strip()]
    if notes:
        # A sanctioned place for the agent's notes, after what was built (1.176.0).
        text += "\n\nBefore the merge:\n" + "\n".join(f"- {note}" for note in notes)
    out = {"ending": text, "kind": kind, "merges": False}
    files = [str(f) for f in state.get("own_files") or [] if str(f).strip()]
    if files:
        # 1.221.0: the ending commits its own files on one yes, instead of
        # only pointing at /crav1-finalize-commit.
        out["commit_own"] = build_walk_mod().commit_own_offer(files, branch)
    if state.get("repos"):
        # 1.224.0: Written and Uncommitted come from git after the run's last
        # write, one group per repo; rerun the ending after any later write.
        em_run = ending_mod_run()
        blocks = []
        if state.get("written_extra") or any(f.get("pushed") or f.get("local") for f in state["repos"]):
            blocks.append(em_run.written_by_repo(state["repos"], state.get("written_extra")))
            reminder = em_run.push_reminder_by_repo(state["repos"])
            if reminder:
                blocks[-1] += "\n" + reminder
        left_open = em_run.uncommitted_by_repo(state["repos"])
        if left_open:
            blocks.append(left_open)
        if blocks:
            out["ending"] = text.rstrip("\n") + "\n\n" + "\n\n".join(blocks)
    elif state.get("written"):
        out["ending"] = text.rstrip("\n") + "\n\n" + written_line(state["written"])
        # 1.222.0: a commit only on this machine gets one push reminder.
        reminder = ending_mod_run().push_reminder(state["written"])
        if reminder:
            out["ending"] += "\n" + reminder
    return out


def repo_facts_for(root: Path, state: dict, code_repo=None) -> list[dict]:
    """Git facts for the specs repo and, when it is another repo, the code repo (1.224.0).

    The specs repo counts commits since the walk's start commit; the code
    repo counts the work branch against its base plus the Built commits.
    """
    em_run = ending_mod_run()
    out = [em_run.repo_facts(root, since=state.get("specs_start"))]
    if code_repo:
        built = [row.get("commit") for row in state.get("built") or [] if isinstance(row, dict) and row.get("commit")]
        code = em_run.repo_facts(Path(code_repo), base=state.get("base"), commits=built, ref=state.get("branch"))
        if code and (not out[0] or code["path"] != out[0]["path"]):
            out.append(code)
    return [facts for facts in out if facts]


def written_line(items) -> str:
    """The shared Written: line (1.220.0), worded by destinations.py."""
    return ending_mod_run().written_line(items)


def ending_mod_run():
    return _load("crav1-tasks-ready-to-build", "run_ending.py")


# ---------- CLI ----------

def _json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    global _GET
    argv, _GET = sync_mod().pop_get(argv)
    parser = argparse.ArgumentParser(description="Whole-branch build walk")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse")
    p.add_argument("--root", default="docs/specs")
    p.add_argument("--args", default="")
    p = sub.add_parser("plan")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--user", default=None)
    p = sub.add_parser("start")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--user", required=True)
    p.add_argument("--yes", action="store_true")
    p.add_argument("--hint-every", type=int, default=None)
    p = sub.add_parser("guard")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--user", required=True)
    p.add_argument("--repo", default=None)
    p = sub.add_parser("after")
    p.add_argument("--json", required=True)
    p = sub.add_parser("record")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--tests", required=True)
    p.add_argument("--repo", default=None)
    p.add_argument("--specs-repo", default=None)
    p.add_argument("--code-repo", default=None)
    p.add_argument("--push", action="store_true")
    p = sub.add_parser("ending")
    p.add_argument("--json", default=None)
    p.add_argument("--root", default=None)
    p.add_argument("--branch", default=None)
    p.add_argument("--note", action="append", default=[])
    p.add_argument("--written", action="append", default=None,
                   help="<kind>:<target> for a place git cannot see, such as comment:71 (1.221.0)")
    p.add_argument("--code-repo", default=None, help="the code checkout, when it is not the specs repo (1.224.0)")
    p = sub.add_parser("status")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--state", required=True)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "parse":
            return _emit(parse_args(args.args.split(), Path(args.root)))
        if args.cmd == "plan":
            out = branch_plan(Path(args.root), args.branch, args.user)
            return _emit(out, 0 if out["ok"] else 2)
        if args.cmd == "start":
            out = start(Path(args.root), args.branch, args.user, args.yes, args.hint_every)
            return _emit(out, 0 if out["ok"] else 2)
        if args.cmd == "guard":
            out = guard(Path(args.root), args.branch, args.user, Path(args.repo) if args.repo else None)
            return _emit(out, 0 if out["ok"] else 2)
        if args.cmd == "after":
            return _emit({"ok": True, **after(_json(args.json))})
        if args.cmd == "record":
            out = record(Path(args.root), args.branch, args.task, args.commit, args.tests,
                         Path(args.repo) if args.repo else None, args.push,
                         Path(args.specs_repo) if args.specs_repo else None,
                         Path(args.code_repo) if args.code_repo else None)
            return _emit(out, 0 if out["ok"] else 2)
        if args.cmd == "status":
            line = set_status(Path(args.root), args.branch, args.state)
            return _emit({"ok": bool(line), "line": line or "walk-progress.md could not be updated"}, 0 if line else 2)
        if args.cmd == "ending":
            if args.root and args.branch:
                state = state_from_progress(Path(args.root), args.branch, args.note)
                if args.json:
                    state.update({k: v for k, v in _json(args.json).items() if v is not None})
            elif args.json:
                state = _json(args.json)
                if args.note:
                    state["notes"] = list(state.get("notes") or []) + args.note
            else:
                return _emit({"ok": False, "code": "input", "line": "pass --root and --branch"}, 2)
            if args.root and args.branch:
                # 1.222.0, 1.224.0: commits, pushes and files come from git,
                # per repo, read now; --written keeps only what git cannot see.
                state["repos"] = repo_facts_for(Path(args.root), state, args.code_repo)
                state["written_extra"] = [w for w in args.written or []
                                          if str(w).split(":", 1)[0] not in ending_mod_run().GIT_KINDS]
            elif args.written:
                state["written"] = args.written
            return _emit({"ok": True, **ending(state)})
    except (ValueError, KeyError, OSError, json.JSONDecodeError, AttributeError, TypeError) as exc:
        return _emit({"ok": False, "code": "input", "line": f"input is not usable: {exc}"}, 2)
    return 2


if __name__ == "__main__":
    sys.exit(main())
