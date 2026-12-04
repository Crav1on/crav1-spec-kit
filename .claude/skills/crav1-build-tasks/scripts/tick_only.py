#!/usr/bin/env python3
"""Tick one recorded-merged or already-verified task. No worker (1.137.0).

tick_only.py --root <spec-folder> T2 [--yes]

The row must still be `[ ]`. Recorded merged is `(PR n)` and the word merged
on the task line, or on the Match Branch line for its `(branch:)` or `(map:)`.
Already verified is a verify.md status that says verified and is not failed,
claimed, or unverified, including Implemented, verified, tick pending.

The slice result does not matter. A not-ready result still ticks this row.
That tick starts no worker and does not re-implement. It is not a way to
build a task the ready check refuses. Without --yes this writes nothing.

Prints JSON. worker is false. Standard library only. Exit 0 for a tick,
a preview, and `not-tick-only` (a clean answer: the worker path, 1.220.0);
exit 2 for no task, an already ticked row, or a usage error.
"""
import json
import re
import subprocess
import sys

sys.dont_write_bytecode = True

from pathlib import Path

TASK = re.compile(r"^(\s*- \[)( |x|X)(\][ \t]+T(\d+)\b.*)$")
WALK = (
    Path(__file__).resolve().parents[2]
    / "crav1-tighten-and-plan-ready-to-build"
    / "scripts"
    / "walk_progress.py"
)


def _utf8_stdout():
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()


# 1.222.0: `result` is what happened to the tick, and agrees with `ticked`.
# The slice's own ready-check result, when read, is `slice_result`.
RESULTS = {"ticked": "ticked", "needs-yes": "needs-yes", "already-ticked": "already-ticked"}


def emit(payload, code):
    _utf8_stdout()
    payload = dict(payload)
    if "result" in payload and payload.get("code") in ("ticked", "needs-yes"):
        payload["slice_result"] = payload.pop("result")
    payload["result"] = "ticked" if payload.get("ticked") else RESULTS.get(payload.get("code"), "not-ready")
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return code


def load_walk():
    import importlib.util

    spec = importlib.util.spec_from_file_location("walk_progress_tick", WALK)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {WALK}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def task_number(token):
    match = re.fullmatch(r"T?(\d+)", (token or "").strip(), re.I)
    if not match:
        return None
    return int(match.group(1))


def already_verified(status):
    if not status:
        return False
    low = status.lower()
    # Verified on a branch that is not merged is not a tick (1.176.0).
    if any(word in low for word in ("not implemented", "failed", "unverified", "claimed", "verified on branch")):
        return False
    return "verified" in low


def readiness(root):
    proc = subprocess.run(
        [sys.executable, str(WALK), "readiness", "--full", "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        payload = {}
    if proc.returncode != 0 or not payload.get("ok"):
        return None
    return payload


def tick_text(text, number):
    lines = text.splitlines(keepends=True)
    changed = False
    out = []
    for line in lines:
        match = TASK.match(line.rstrip("\r\n"))
        if match and int(match.group(4)) == number and match.group(2) == " " and not changed:
            nl = "\n" if line.endswith("\n") else ""
            if line.endswith("\r\n"):
                nl = "\r\n"
            body = line[:-len(nl)] if nl else line
            line = body.replace("- [ ]", "- [x]", 1) + nl
            changed = True
        out.append(line)
    return "".join(out), changed


def verify_row(verify_text, number):
    """(status, verify cell) of the task's verify.md overview row, or ("", "")."""
    for line in (verify_text or "").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.fullmatch(rf"T{int(number)}", cells[0]):
            return cells[2], (cells[3] if len(cells) >= 4 else "")
    return "", ""


def tick_check(root, number, walk=None):
    """The tick-only decision without the ready check (1.212.0).

    {"code": "tick-only" | "not-tick-only" | "already-ticked" | "no-task" | "no-tasks",
     "task", "status", "checks", "merged", "verified"}. The walk asks this
    before it offers a tick, so it never offers one this script refuses.
    """
    root = Path(root)
    tasks_path = root / "tasks.md"
    out = {"task": f"T{int(number)}", "status": "", "checks": "", "merged": False, "verified": False}
    if not tasks_path.is_file():
        return dict(out, code="no-tasks")
    walk = walk or load_walk()
    tasks_text = tasks_path.read_text(encoding="utf-8")
    spec_path = root / "spec.md"
    spec_text = spec_path.read_text(encoding="utf-8") if spec_path.is_file() else ""
    rests = walk._task_rests(tasks_text)
    parsed = {task["id"]: task for task in walk.order_mod().parse(tasks_text)}
    if number not in rests or number not in parsed:
        return dict(out, code="no-task")
    if parsed[number]["done"]:
        return dict(out, code="already-ticked")
    merged = walk._task_merged(rests.get(number, ""), walk._merged_branches(spec_text))
    verify_path = root / "verify.md"
    verify_text = verify_path.read_text(encoding="utf-8") if verify_path.is_file() else ""
    status = walk._overview_status(verify_text, f"T{number}")
    verified = already_verified(status)
    _row_status, checks = verify_row(verify_text, number)
    code = "tick-only" if (merged or verified) else "not-tick-only"
    return dict(out, code=code, status=status or "", checks=checks, merged=bool(merged), verified=bool(verified))


def main(argv):
    _utf8_stdout()
    if not argv or argv[0] in ("-h", "--help"):
        sys.stdout.write(__doc__ or "")
        return 0
    yes = "--yes" in argv
    args = [arg for arg in argv if arg != "--yes"]
    root = None
    positional = []
    i = 0
    while i < len(args):
        if args[i] == "--root" and i + 1 < len(args):
            root = Path(args[i + 1])
            i += 2
            continue
        positional.append(args[i])
        i += 1
    number = task_number(positional[0]) if len(positional) == 1 else None
    if root is None or number is None:
        return emit({"ok": False, "code": "usage", "worker": False, "ticked": False}, 2)
    tasks_path = root / "tasks.md"
    if not tasks_path.is_file():
        return emit({"ok": False, "code": "no-tasks", "worker": False, "ticked": False}, 2)
    tasks_text = tasks_path.read_text(encoding="utf-8")
    found = tick_check(root, number)
    if found["code"] in ("no-task", "already-ticked"):
        return emit({
            "ok": False, "code": found["code"], "task": f"T{number}", "worker": False, "ticked": False,
        }, 2)
    if found["code"] == "not-tick-only":
        # 1.220.0 (F8): a clean answer, not an error. The task follows the
        # worker path, as SKILL.md says; exit 0.
        return emit({
            "ok": True,
            "code": "not-tick-only",
            "task": f"T{number}",
            "worker": False,
            "ticked": False,
            "line": f"T{number} is not tick-only; it follows the worker path. Nothing is written.",
        }, 0)
    report = readiness(root)
    if report is None:
        return emit({"ok": False, "code": "readiness", "worker": False, "ticked": False}, 2)
    result = report.get("result")
    if not yes:
        return emit({
            "ok": False,
            "code": "needs-yes",
            "needs_yes": True,
            "task": f"T{number}",
            "result": result,
            "worker": False,
            "ticked": False,
        }, 0)  # 1.218.0: needing a yes is an answer, not an error
    updated, changed = tick_text(tasks_text, number)
    if not changed:
        return emit({
            "ok": False, "code": "not-open", "task": f"T{number}", "worker": False, "ticked": False,
        }, 2)
    tasks_path.write_text(updated, encoding="utf-8")
    return emit({
        "ok": True,
        "code": "ticked",
        "task": f"T{number}",
        "result": result,
        "worker": False,
        "ticked": True,
    }, 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
