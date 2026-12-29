"""Approval gates (C046, 1.x ``gate_skip.py``): implied, wait, or skip with a reason.

One rule for every place the kit stops work for an approval: the merge, verify, the ready check and the build walk.
A gate looks at the open approvals (no recorded yes, not passed) that hold the tasks of the step.

- A change whose every changed path is tests, docs or chores (``test-only``, ``docs-only``, ``chore-only``, or a mix
  of those) is an implied approval, said as ``Approval implied: <kind> change (T<n>)``. No card.
- Any other change gets one card: **Wait for the approval** (nothing changes; the step stops as it does) or **Skip
  it, with a reason** (the user types the reason). Never a silent skip: a skip without a reason is refused.

A gate that did not wait appends one ``approval.skipped`` (how ``implied`` or ``skipped``) and writes one line under
the spec's ``## Trace``. Verify, the merge, the ready check and the build walk record an implied approval
themselves (``record_implied``), once; a skip with a reason is recorded with ``record-approval <slug> gate``. That releases the hold on the tasks it names; it is not the yes, so a later real yes is
still recorded with record-approval. The merge line carries every gate note of the pull request's tasks.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import ids
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError

GATE_NAMES = {"merge": "the merge", "verify": "verify", "ready": "the ready check", "walk": "the build walk"}
_TEST = re.compile(r"(?:^|/)(?:tests?|__tests__|spec|specs|testdata|fixtures)/|(?:^|/)test_[^/]*$|"
                   r"_test\.[^/]+$|\.(?:test|spec)\.[^/]+$|(?:^|/)conftest\.py$")
_DOCS = re.compile(r"(?:^|/)docs?/|\.(?:md|markdown|rst|adoc|txt)$|(?:^|/)(?:LICENSE|NOTICE|AUTHORS)[^/]*$", re.I)
_CHORE = re.compile(r"(?:^|/)\.(?:gitignore|gitattributes|editorconfig|prettierrc[^/]*|eslintignore)$|"
                    r"(?:^|/)\.(?:github|vscode|devcontainer)/|(?:^|/)(?:CODEOWNERS|\.mailmap)$|"
                    r"(?:^|/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock|"
                    r"go\.sum|uv\.lock|Pipfile\.lock)$")


def path_kind(path: str) -> str | None:
    """test, docs or chore for one changed path; None for any other change."""
    if _TEST.search(path):
        return "test"
    if _DOCS.search(path):
        return "docs"
    if _CHORE.search(path):
        return "chore"
    return None


def change_kind(paths: list[str]) -> str | None:
    """``test-only``, ``docs-only``, ``chore-only`` or a mix of those (``test-and-docs-only``); None when a path is
    any other change or there is no path."""
    kinds = [path_kind(path) for path in paths]
    if not kinds or None in kinds:
        return None
    found = [kind for kind in ("test", "docs", "chore") if kind in kinds]
    return "-and-".join(found) + "-only"


def gate_line(state: dict, skip: dict) -> str:
    """The Trace and merge-line words of one passed gate."""
    handles = vm.task_handles(state)
    tasks = ", ".join(handles.get(task, ids.handle(task)) for task in skip.get("tasks") or []) or "no task"
    if skip.get("how") == "implied":
        return f"Approval implied: {skip['reason']} ({tasks})"
    who = f", by {skip['who']}" if skip.get("who") else ""
    return f"Approval skipped: {skip['reason']} ({tasks}){who}, {skip.get('on')}"


def task_paths(events: list[dict], task: str, root: Path | None) -> list[str]:
    """The paths the task's commits changed, read from git in the code repo (``commit.created`` names the task)."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    out: list[str] = []
    if root is None:
        return out
    for item in events:
        data = item.get("data") or {}
        if item.get("type") != "commit.created" or task not in (data.get("tasks") or []):
            continue
        try:
            text = sg.out(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", data["commit"])
        except EngineError:
            continue
        out += [line for line in (text or "").splitlines() if line and line not in out]
    return out


def open_gates(state: dict, slice_id: str, tasks: list[str] | None = None) -> list[dict]:
    """The open approvals of the slice that hold any of ``tasks`` (every task when None): no recorded yes, and the
    held tasks not yet passed at a gate. The release gate and the live yes are their own rules, never skipped here."""
    from crav1_2.build_live import LIVE_ROLE  # noqa: PLC0415

    out = []
    for rec in sorted((state.get("approvals") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["approval"])):
        if (rec.get("missing") or rec.get("recorded") or rec.get("slice") != slice_id
                or rec.get("role") in (vm.RELEASE_ROLE, LIVE_ROLE)):
            continue
        passed = {task for skip in rec.get("skipped") or [] for task in skip.get("tasks") or []}
        held = [task for task in rec.get("holds") or [] if task not in passed and (tasks is None or task in tasks)]
        if held:
            out.append({"rec": rec, "tasks": held})
    return out


def check(state: dict, events: list[dict], slice_id: str, tasks: list[str] | None, root: Path | None) -> list[dict]:
    """One row per open approval of the step: implied (with its kind and line) or ask (one card)."""
    handles = vm.task_handles(state)
    rows = []
    for gate in open_gates(state, slice_id, tasks):
        paths: list[str] = []
        for task in gate["tasks"]:
            paths += [path for path in task_paths(events, task, root) if path not in paths]
        kind = change_kind(paths)
        names = ", ".join(handles.get(task, ids.handle(task)) for task in gate["tasks"])
        row = {"approval": gate["rec"]["approval"], "role": gate["rec"].get("role"), "tasks": gate["tasks"],
               "names": names, "paths": paths, "result": "implied" if kind else "ask"}
        if kind:
            row["reason"] = f"{kind} change"
            row["line"] = f"Approval implied: {kind} change ({names})"
        rows.append(row)
    return rows


def card(row: dict, gate: str, slug: str) -> str:
    """The one card for a gated change that is not implied (1.x gate-skip.md): wait, or skip with a typed reason."""
    from crav1_2 import words as wt  # noqa: PLC0415

    step = GATE_NAMES[gate]
    return (f"Card: Wait for the approval of {row['role']} before {step} ({row['names']})?\n"
            f"- Wait for the approval (Recommended): nothing changes; {step} stops as it does, and "
            f"`{wt.command('walk', 'record-approval', slug)}` records the yes when it comes.\n"
            f"- Skip it, with a reason: type a short reason; `record-approval {slug} gate {gate} skip reason "
            "\"<reason>\"` records it in the spec Trace and on the merge line, and releases the hold on "
            f"{row['names']}. Never a silent skip.\n")


def skipped_data(row: dict, gate: str, how: str, reason: str, who: str | None, on: str) -> dict:
    return {"approval": row["approval"], "how": how, "gate": gate, "reason": reason, "tasks": list(row["tasks"]),
            **({"who": who} if who else {}), "on": on}


TRACE_HEADING = "## Trace"


def trace_entry(state: dict, gate: str, data: dict) -> tuple[str, str]:
    """(the Trace words, the approval handle that owns the line) for one passed gate."""
    return f"approval gate, {gate}: {gate_line(state, data)}", ids.handle(data["approval"])


def trace_text(text: str, entries: list[tuple[str, str]]) -> str:
    """The spec with one owned bullet per passed gate under ``## Trace``, the heading made (owned) when missing.

    Only owned lines are added (``crav1-2:item``), so every line kit 2.0 does not own stays as it is."""
    from crav1_2.spec_edit import item_comment  # noqa: PLC0415

    if not entries:
        return text
    add = [f"- {words}. {item_comment(owner)}" for words, owner in entries]
    lines = text.split("\n")
    ended = text.endswith("\n")
    if ended:
        lines = lines[:-1]
    at = next((index for index, line in enumerate(lines) if re.match(r"^## Trace(?:\s|$)", line)), None)
    if at is None:
        lines += [f"{TRACE_HEADING} {item_comment('trace')}", *add]
    else:
        end = next((index for index in range(at + 1, len(lines)) if lines[index].startswith("## ")), len(lines))
        while end > at + 1 and not lines[end - 1].strip():
            end -= 1
        lines[end:end] = add
    return "\n".join(lines) + ("\n" if ended or at is None else "")


def write_trace(project: Path, slug: str, lines: list[tuple[str, str]]) -> str | None:
    """Write the Trace lines into the spec through the guarded spec write; the spec's path, or None without a spec."""
    from crav1_2.paths import guarded_write, spec_rel  # noqa: PLC0415

    rel = spec_rel(slug)
    path = project / rel
    if not lines or not path.is_file():
        return None
    guarded_write(project, rel, trace_text(path.read_text(encoding="utf-8"), lines).encode("utf-8"))
    return rel


def gate_root(project: Path, state: dict, slice_id: str) -> Path | None:
    """The code repo whose commits a step's gate reads: the one repo the slice's branches name, else the project's
    own work tree. None when there is no git work tree to read."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    repos = {rec.get("repo") for rec in (state.get("branches") or {}).values()
             if rec.get("slice") == slice_id and not rec.get("deleted") and not rec.get("missing")}
    name = next(iter(repos)) if len(repos) == 1 else None
    try:
        return sg.code_root(project, name)[0]
    except EngineError:
        return None


def record_implied(project: Path, state: dict, events: list[dict], slice_id: str, slug: str, gate: str,
                   root: Path | None) -> dict:
    """Pass every open approval of the step that the change implies, as verify and the merge do: one
    ``approval.skipped`` (how ``implied``) each and one owned line under the spec's ``## Trace``. An approval already
    passed is not open, so a second run records nothing again. Any other change stays held: its rows come back as
    ``asked``, with no write. Returns the implied rows, the asked rows and the files written."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.names import PROJECT_DIR  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415

    rows = check(state, events, slice_id, None, root)
    implied = [row for row in rows if row["result"] == "implied"]
    asked = [row for row in rows if row["result"] == "ask"]
    wrote: list[str] = []
    if implied:
        data = [skipped_data(row, gate, "implied", row["reason"], None, now_utc()[:10]) for row in implied]
        rel = write_trace(project, slug, [trace_entry(state, gate, item) for item in data])
        append_events(project, [sg.event("approval.skipped", item) for item in data])
        wrote = [path for path in (rel, f"{PROJECT_DIR}/events.jsonl") if path]
    return {"implied": implied, "asked": asked, "wrote": wrote}


def notes_for(state: dict, tasks: list[str]) -> list[str]:
    """Every passed gate that names one of ``tasks``, as the merge line says it (earlier gates are carried)."""
    out = []
    for rec in sorted((state.get("approvals") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["approval"])):
        for skip in rec.get("skipped") or []:
            if set(skip.get("tasks") or []) & set(tasks):
                line = gate_line(state, skip)
                if line not in out:
                    out.append(line)
    return out
