"""The handover (decision N): a worker's fixed five-field block, checked, stored and shown (2.0.0-alpha.23).

Each unit of work (a build task) runs in a fresh worker that returns a status and a handover of at most about
twelve lines. The engine checks the block here, stores it as the optional ``handover`` field on the event the
unit already writes (its final ``commit.created``, or the ``verify.recorded`` of ``build stop``; decision G:
existing types change only by adding), and shows the next worker only the handovers it depends on.

The block: exactly five fields, in this order, each starting a line::

    done: what changed (files, words, APIs)
    checked: tests run and the result
    decided: small choices and why
    watch: what the next unit needs to know
    left: none

``left:`` is ``none``, or nothing on its own line followed by one to four lines ``- <item>: `<command>```, the
command one narrow look in a code span. Any field may say ``none``: never invent an observation. A field other
than ``left`` may go on over the next lines. Limits: ``MAX_LINES`` lines, ``MAX_LINE`` characters a line,
``MAX_BYTES`` bytes of UTF-8, no tabs, no code fences, no empty field and no empty line.

Unit status (``unit_statuses``): **done** (ticked, or its branch's pull request merged), **built** (the latest
handover names it on a commit with ``left: none``), **stopped: <reason>** (the latest handover is a stop, or a
commit whose ``left`` is not ``none``: reason ``open items``), else **not started**.

Words: ``build handover check <path>`` and ``build handover show <slug> <T>...|branch <name>``, both read-only.

The task card (2.0.0-alpha.37, A6 D7): ``build handover show <slug> <T>`` prints one card per task before its
handovers: the handle, ``covers``, ``checks``, ``files``, the tasks it waits on and the spec lines it covers, plus the
root-cause line when the task was cut from a bug (``build cause ... steps``). A guided task (``checks: manual``)
is not built by a build worker: the card and ``build next`` name ``build guided`` for it (2.0.0-alpha.38), and the
build stops there without counting it as a failure. A host-setup task is built by a worker.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import view_model as vm
from crav1_2.errors import EngineError

FIELDS = ("done", "checked", "decided", "watch", "left")
MAX_LINES = 12
MAX_LINE = 200
MAX_BYTES = 1500
MAX_LEFT = 4
SHOW_BYTES = 6000
STOP_REASONS = ("blocked", "needs_yes", "needs_fix", "needs_ready", "needs_dependency", "permission_refused",
                "failed", "overrun")
STOPPED = "stopped: "
_FIELD = re.compile(r"^([a-z]+):(.*)$")
_LEFT_ITEM = re.compile(r"^- (?P<item>[^:`]+?): `(?P<command>[^`]+)`$")
_FILE_LIKE = re.compile(r"`([^`\s]+)`")


def _lines(text: str) -> list[str]:
    return text.replace("\r\n", "\n").strip("\n").split("\n")


def problem(text: object) -> str | None:
    """The first problem with a handover block, in plain words; None when it passes."""
    if not isinstance(text, str) or not text.strip():
        return "the handover is empty; it has five fields: " + ", ".join(f + ":" for f in FIELDS) + "."
    if "\t" in text:
        return "the handover has a tab; use spaces."
    if "```" in text or "~~~" in text:
        return "the handover has a code fence; put a command in a single code span instead."
    if len(text.strip("\n").encode("utf-8")) > MAX_BYTES:
        return f"the handover is longer than {MAX_BYTES} bytes."
    lines = _lines(text)
    if len(lines) > MAX_LINES:
        return f"the handover has {len(lines)} lines; at most {MAX_LINES}."
    seen: list[str] = []
    body: dict[str, list[str]] = {}
    for number, line in enumerate(lines, 1):
        if len(line) > MAX_LINE:
            return f"line {number} is longer than {MAX_LINE} characters."
        if not line.strip():
            return f"line {number} is empty; the handover has no empty lines."
        match = _FIELD.match(line)
        if match and match.group(1) in FIELDS:
            name = match.group(1)
            if name in seen:
                return f"the field {name}: is repeated."
            want = FIELDS[len(seen)]
            if name != want:
                return f"the field {want}: is missing or out of order (found {name}: on line {number})."
            seen.append(name)
            body[name] = [match.group(2).strip()]
            continue
        if not seen:
            return f"line {number} comes before done:, the first field."
        body[seen[-1]].append(line)
    if len(seen) < len(FIELDS):
        return f"the field {FIELDS[len(seen)]}: is missing."
    for name in FIELDS[:-1]:
        if not " ".join(part.strip() for part in body[name]).strip():
            return f"the field {name}: is empty; say none when there is nothing real."
    left = body["left"]
    if left[0] == "none" and len(left) == 1:
        return None
    if left[0]:
        return "left: is none, or the items on the next lines as - <item>: `<command>`."
    items = left[1:]
    if not items:
        return "the field left: is empty; say none when nothing is left."
    if len(items) > MAX_LEFT:
        return f"left: has {len(items)} items; at most {MAX_LEFT}."
    for item in items:
        if not _LEFT_ITEM.match(item.strip()):
            return f"the left: item \"{item.strip()[:60]}\" needs the form - <item>: `<one narrow command>`."
    return None


def check(text: str) -> str:
    """The block as stored (no trailing newline, LF only), or a refusal with the first problem."""
    found = problem(text)
    if found:
        raise EngineError(f"Refused: {found}")
    return "\n".join(_lines(text))


def fields(text: str) -> dict[str, str]:
    """field -> its text (continuation lines joined with newlines)."""
    out: dict[str, list[str]] = {}
    current = None
    for line in _lines(text or ""):
        match = _FIELD.match(line)
        if match and match.group(1) in FIELDS and match.group(1) not in out:
            current = match.group(1)
            out[current] = [match.group(2).strip()]
        elif current:
            out[current].append(line.strip())
    return {name: "\n".join(part for part in parts if part) for name, parts in out.items()}


def left_none(text: str) -> bool:
    return fields(text).get("left", "").strip() == "none"


def first_left(text: str) -> str:
    left = fields(text).get("left", "").strip()
    first = left.splitlines()[0] if left else "none"
    return first[2:] if first.startswith("- ") else first


def named_files(text: str) -> list[str]:
    """Backticked file-like names in ``done:`` (a name with a dot or a slash, not a command)."""
    out = []
    for name in _FILE_LIKE.findall(fields(text).get("done", "")):
        if ("." in name or "/" in name) and not name.startswith(("-", ".")) and name not in out:
            out.append(name.rstrip(".,;:"))
    return out


def read_file(raw: str) -> tuple[Path, str]:
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    if not path.is_file():
        raise EngineError(f"Refused: {raw} is not a file.")
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeError as exc:
        raise EngineError(f"Refused: {raw} is not UTF-8 text.") from exc
    return path, text


def outside_repos(path: Path, roots: list[Path], raw: str) -> None:
    """Refuse a handover file inside a repo: it is never committed."""
    real = path.resolve()
    for root in roots:
        try:
            real.relative_to(Path(root).resolve())
        except ValueError:
            continue
        raise EngineError(f"Refused: {raw} is inside the repo {Path(root).name}; a handover file is never committed. "
                          "Write it to a temporary folder outside the repo.")


# Unit status ---------------------------------------------------------------------


def latest_handovers(events: list[dict]) -> dict[str, dict]:
    """task id -> the latest event that carries a handover for it, with its kind and position."""
    out: dict[str, dict] = {}
    for index, event in enumerate(events):
        data = event.get("data") or {}
        if not data.get("handover"):
            continue
        if event["type"] == "commit.created":
            for task in data.get("tasks") or []:
                out[task] = {"kind": "commit", "event": event, "position": index}
        elif event["type"] == "verify.recorded" and str(data.get("how", "")).startswith(STOPPED):
            out[data["task"]] = {"kind": "stop", "event": event, "position": index}
    return out


def _task_done(state: dict, task_id: str) -> bool:
    from crav1_2.claims import task_done  # noqa: PLC0415

    return task_done(state, task_id)


def unit_status(state: dict, task_id: str, latest: dict[str, dict]) -> dict:
    """{"word": done|built|stopped|not started, "reason", "text"} for one task."""
    if _task_done(state, task_id):
        return {"word": "done", "reason": None, "text": "done"}
    found = latest.get(task_id)
    if found is None:
        return {"word": "not started", "reason": None, "text": "not started"}
    data = found["event"]["data"]
    if found["kind"] == "stop":
        reason = data["how"][len(STOPPED):]
        return {"word": "stopped", "reason": reason, "text": STOPPED + reason, "handover": data["handover"]}
    if left_none(data["handover"]):
        return {"word": "built", "reason": None, "text": f"built ({data['commit'][:7]})", "commit": data["commit"],
                "branch": data.get("branch"), "handover": data["handover"]}
    return {"word": "stopped", "reason": "open items", "text": STOPPED + "open items", "commit": data["commit"],
            "branch": data.get("branch"), "handover": data["handover"]}


def unit_statuses(state: dict, events: list[dict]) -> dict[str, dict]:
    latest = latest_handovers(events)
    return {task: unit_status(state, task, latest) for task in (state.get("tasks") or {})}


# Words ---------------------------------------------------------------------------


def handover_word(project: Path, rest: list[str], name: str | None) -> dict:
    if not rest or rest[0] not in ("check", "show"):
        raise EngineError("Refused: build handover takes check <path> or show <slug> <T>... | show <slug> branch "
                          "<name>.")
    if rest[0] == "check":
        if len(rest) != 2:
            raise EngineError("Refused: build handover check takes one file path.")
        return check_word(rest[1])
    return show_word(project, rest[1:], name)


def check_word(raw: str) -> dict:
    from crav1_2.claims import run_next  # noqa: PLC0415

    _path, text = read_file(raw)
    found = problem(text)
    if found:
        return {"wrote": False, "ok": False, "problem": found, "text": f"Not a handover: {found}\n",
                "ending": run_next([("Fix the block, then check it again:", f"build handover check {raw}")])}
    count = len(_lines(text))
    return {"wrote": False, "ok": True, "lines": count, "text": f"ok, {count} lines\n",
            "ending": run_next([("Give it to the word that records the unit (the commit or the stop):",
                                 f"commit <slug> ... handover-file {raw}")])}


def _depends(state: dict, task_id: str) -> list[str]:
    """Every task ``task_id`` waits on, followed transitively, nearest first."""
    tasks = state.get("tasks") or {}
    out: list[str] = []
    todo = list((tasks.get(task_id) or {}).get("after_tasks") or [])
    while todo:
        item = todo.pop(0)
        if item in out or item == task_id:
            continue
        out.append(item)
        todo.extend((tasks.get(item) or {}).get("after_tasks") or [])
    return out


def _head(state: dict, handles: dict, task: str, found: dict) -> str:
    data = found["event"]["data"]
    branch = data.get("branch")
    if found["kind"] == "stop":
        rec = vm.task_branch(state).get(task)
        branch = rec.get("name") if rec else None
        what = data["how"]
    else:
        what = data["commit"][:7]
    return f"## {handles.get(task, task)} ({what}) on {branch or '(no branch)'}"


def show_word(project: Path, rest: list[str], name: str | None) -> dict:
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.claims import branch_group, group_tasks, ordered_events, run_next  # noqa: PLC0415

    if not rest:
        raise EngineError("Refused: build handover show takes the slug, then tasks (T3) or branch <name>.")
    slug, words = rest[0], rest[1:]
    state, slice_rec = sg.slice_of(project, slug)
    repo_name = sg.code_root(project, name)[1] if name else None
    events = ordered_events(project)
    latest = latest_handovers(events)
    handles = vm.task_handles(state)
    if words[:1] == ["branch"]:
        if len(words) != 2:
            raise EngineError("Refused: build handover show <slug> branch <name>.")
        recs = branch_group(state, words[1], repo_name, slice_rec["slice"] if slice_rec else "")
        if not recs:
            raise EngineError(f"Refused: the log has no record of branch {words[1]} for {slug}.")
        order = [task["task"] for task in vm.slice_tasks(state, slice_rec["slice"])]
        mine = [task for task in order if task in group_tasks(recs)
                and not (state["tasks"].get(task) or {}).get("removed")]
        lines = []
        for task in mine:
            status = unit_status(state, task, latest)
            line = f"{handles.get(task, task)} {status['text']}"
            if status["word"] == "built":
                line += ": " + fields(status["handover"]).get("done", "").splitlines()[0][:80]
            lines.append(line)
        return {"wrote": False, "branch": words[1], "tasks": [{"task": task, "handle": handles.get(task)} for task in mine],
                "text": "\n".join(lines) + "\n" if lines else f"{words[1]} has no tasks.\n",
                "ending": run_next([("Walk the branch from where it stopped:", f"build next {slug} branch {words[1]}")])}
    if not words:
        raise EngineError("Refused: name the tasks to show the handovers for: build handover show <slug> T3.")
    asked = sg.task_refs(state, slice_rec, words, slug)
    text, shown, hidden = show_text(state, latest, handles, slug, asked)
    # The task card comes first (2.0.0-alpha.37, A6 D7): one per task, then the handovers it depends on.
    cards = "\n".join(task_card(state, handles, slug, task, project) for task in asked)
    return {"wrote": False, "tasks": [handles.get(task, task) for task in asked], "shown": len(shown),
            "not_shown": hidden, "text": cards + "\n" + text,
            "ending": run_next([("Give each worker only its own handovers, then build the task:",
                                 f"build next {slug}")])}


# The checks value that makes a task something other than a build worker's (owner decision 2026-12-21 point 7):
# a guided task, the user's steps (2.0.0-alpha.38, C150). A host-setup task is built by a worker, who drafts its
# apply and check scripts (crav1_2.build_guided). A guided task is not a worker stop and not a failure, so it has
# no stop reason: the build stops there because it waits in build next.
NOT_BUILT_HERE = {"manual": "a guided task (checks manual)"}


def not_built_here(task: dict, slug: str | None = None, handle: str | None = None) -> str | None:
    """Why a build worker does not build this task, or None (2.0.0-alpha.37; the guided word since alpha.38)."""
    for word in task.get("checks") or []:
        if word in NOT_BUILT_HERE:
            follow = f"`build guided {slug} {handle}`" if slug and handle else "build guided"
            return (f"{NOT_BUILT_HERE[word]}: the user follows its steps, no build worker and no pull request; "
                    f"not a failure: {follow}")
    return None


def _spec_lines(project: Path | None, slug: str, covers: list[str]) -> list[str]:
    """The spec lines a task covers: its acceptance items (AC1, A2) and its steps (S1), from spec.md."""
    if project is None or not covers:
        return []
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.spec_steps import steps  # noqa: PLC0415
    from crav1_2.verify import acceptance  # noqa: PLC0415

    try:
        items = {item["id"]: item["text"] for item in (acceptance(project, slug) or {}).get("items", [])}
        path = Path(project) / spec_rel(slug)
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
    except (EngineError, OSError, UnicodeError):
        return []
    items.update({step["id"]: step["outcome"] for step in steps(text)})
    return [f"- {cover}: {_cut_line(items[cover])}" if cover in items else f"- {cover}: not in the spec"
            for cover in covers]


def _cut_line(text: str) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= 160 else text[:159].rstrip() + "…"


def task_card(state: dict, handles: dict, slug: str, task_id: str, project: Path | None = None) -> str:
    """The worker's one task card (A6 D7, 2.0.0-alpha.37): the handle, covers, checks, files, waits and the spec
    lines it covers; the root-cause line when the task was cut from a bug."""
    from crav1_2.build_cause import cause_line  # noqa: PLC0415

    task = (state.get("tasks") or {}).get(task_id) or {}

    def listed(key: str) -> str:
        return ", ".join(task.get(key) or []) or "none"

    waits = ", ".join(handles.get(dep, dep) for dep in task.get("after_tasks") or []) or "none"
    lines = [f"# Task card: {handles.get(task_id, task_id)} {_cut_line(vm.label(state, task_id))}",
             f"task: {task_id}", f"covers: {listed('covers')}", f"checks: {listed('checks')}",
             f"files: {listed('files')}", f"waits: {waits}"]
    spec = _spec_lines(project, slug, list(task.get("covers") or []))
    lines += ["spec lines:", *spec] if spec else ["spec lines: none named"]
    cause = cause_line(state, task_id)
    if cause:
        lines.append(cause)
    elsewhere = not_built_here(task, slug, handles.get(task_id, task_id))
    if elsewhere:
        lines.append(f"Not built here: {elsewhere}.")
    return "\n".join(lines) + "\n"


def show_text(state: dict, latest: dict, handles: dict, slug: str, asked: list[str]) -> tuple[str, set, list]:
    """What ``build handover show`` prints for these tasks, capped at ``SHOW_BYTES``; the shown and hidden ones.

    ``build next`` measures a task's starting input with the same text (``crav1_2.context_floor``).
    """
    blocks: list[str] = []
    size = 0
    hidden: list[str] = []
    shown: set[str] = set()
    for task in asked:
        deps = [dep for dep in _depends(state, task) if dep in latest]
        deps.sort(key=lambda dep: latest[dep]["position"], reverse=True)
        title = f"# Handovers for {handles.get(task, task)}"
        if not deps:
            block = f"{title}\n(none: nothing it depends on has a handover)\n"
            blocks.append(block)
            size += len(block.encode("utf-8"))
            continue
        blocks.append(title + "\n")
        size += len(title.encode("utf-8")) + 1
        for dep in deps:
            if dep in shown:
                continue
            block = _head(state, handles, dep, latest[dep]) + "\n" + latest[dep]["event"]["data"]["handover"] + "\n"
            if size + len(block.encode("utf-8")) > SHOW_BYTES or hidden:
                hidden.append(handles.get(dep, dep))
                continue
            shown.add(dep)
            blocks.append(block)
            size += len(block.encode("utf-8"))
    text = "\n".join(blocks)
    if hidden:
        text += (f"\n{len(hidden)} older handovers not shown ({', '.join(hidden)}): "
                 f"`build handover show {slug} {' '.join(handles.get(t, t) for t in asked)}` for the rest\n")
    return text, shown, hidden
