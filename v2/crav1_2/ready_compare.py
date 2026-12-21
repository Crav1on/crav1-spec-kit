"""Compare the 2.0 ready check with the 1.x one for the same slice.

The 1.x check (walk_progress.py readiness, from the installed 1.x kit) runs
as its own process on a temporary copy of the slice's spec folder, laid out
where 1.x reads it (``names.LEGACY_1X_SPECS``), with host lookups off, so
nothing in the project changes. 2.0 does not import it.
Both results are printed, then every difference in plain words: the task's
plain name first, its id in parentheses.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError
from crav1_2.names import LEGACY_1X_SPECS, SPECS_DIR, TEMP_PREFIX
from crav1_2.ready_check import BUCKET_TITLE, BUCKETS, COUNT_KEYS, RESULT_WORDS, evaluate, git_user, render, slice_root

ONE_X_SCRIPT = "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
ONE_X_PLACES = (
    ".cursor/skills/crav1",
    ".claude/skills",
    ".agents/skills",
    ".github/skills",
)
COUNT_WORDS = {
    "ready": "Ready", "waiting": "Waiting", "waits_in_order": "Waits in order",
    "blocked": "Blocked", "needs_verify": "Needs verify", "done": "Done",
}
_QUESTION_REASON = re.compile(r'^open question "(?P<q>.*)" (?:\(recorded\)|\(inferred from the text\)|blocks the whole slice)')


def find_one_x(repo: Path, home: Path | None = None) -> Path | None:
    """The 1.x ready-check script.

    The project's install first, then the user-level Claude Code one, then
    the kit checkout this engine runs from (`PYTHONPATH=v2` in the kit repo).
    """
    kit = Path(__file__).resolve().parents[2] / ".cursor" / "skills" / "crav1"
    bases = [repo / place for place in ONE_X_PLACES] + [(home or Path.home()) / ".claude" / "skills", kit]
    for base in bases:
        path = base / ONE_X_SCRIPT
        if path.is_file():
            return path
    return None


def run_one_x(repo: Path, slug: str, user: str | None, script: Path | None = None) -> dict:
    """The 1.x readiness JSON for a copy of the slice, or {"ok": False, "message": ...}."""
    root = slice_root(repo, slug)
    script = script or find_one_x(repo)
    if script is None:
        raise EngineError("Refused: the 1.x ready check (" + ONE_X_SCRIPT + ") is not installed in this project "
                          "or under ~/.claude/skills, so there is nothing to compare with.")
    scratch = Path(tempfile.mkdtemp(prefix=f"{TEMP_PREFIX}ready-"))
    try:
        copy = scratch / LEGACY_1X_SPECS / slug
        shutil.copytree(root, copy)
        cmd = [sys.executable, "-X", "utf8", str(script), "readiness", "--root", str(copy), "--full", "--skip-sync"]
        if user:
            cmd += ["--user", user]
        env = dict(os.environ, CRAV1_NO_HOST_LOOKUP="1", PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env,
                              cwd=str(scratch), timeout=180, stdin=subprocess.DEVNULL)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:] or ["no output"]
        return {"ok": False, "message": f"the 1.x check stopped: {tail[0]}"}
    if not payload.get("ok", True):
        return {"ok": False, "message": str(payload.get("message") or payload.get("code") or "refused")}
    return payload


def normalize_one_x(payload: dict) -> dict:
    """The fields both checks decide, from the 1.x JSON."""
    if not payload.get("ok", True):
        return {"ok": False, "message": payload.get("message") or ""}
    rows = [row for row in payload.get("rows") or [] if row.get("task")]
    return {
        "ok": True,
        "result": payload.get("result"),
        "counts": {key: int((payload.get("counts") or {}).get(key, 0) or 0) for key in COUNT_KEYS},
        "tasks": {row["task"]: {"bucket": row.get("bucket"), "reason": row.get("reason") or "", "who": row.get("who")}
                  for row in rows},
        "questions": _one_x_questions(rows),
        "reopened": [hit.get("step") for hit in payload.get("reopened") or [] if hit.get("step")],
    }


def _one_x_questions(rows: list[dict]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for row in rows:
        match = _QUESTION_REASON.match(str(row.get("reason") or ""))
        if match:
            out.setdefault(match.group("q"), []).append(row["task"])
    return out


def normalize_two(out: dict) -> dict:
    if not out.get("ok"):
        return {"ok": False, "message": out.get("message") or ""}
    return {
        "ok": True,
        "result": out["result"],
        "counts": {key: out["counts"][key] for key in COUNT_KEYS},
        "tasks": {row["task"]: {"bucket": row["bucket"], "reason": row["reason"], "who": row["who"]} for row in out["tasks"]},
        "questions": _two_questions(out["questions"]),
    }


def _two_questions(items: list[dict]) -> dict[str, list[str]]:
    """Grouped by the quoted sentence, as the 1.x reasons quote it; two questions may share one."""
    out: dict[str, list[str]] = {}
    for item in items:
        out.setdefault(item["question"], []).extend(task for task in item["holds"] if task not in out[item["question"]])
    return out


def _who(value) -> str:
    return str(value).strip() if value else "nobody named"


def differences(two: dict, one: dict, names: dict[str, str]) -> list[str]:
    """Every difference between the two normalized results, in plain words."""
    if not two["ok"] or not one["ok"]:
        if not two["ok"] and not one["ok"]:
            if one["message"] and one["message"] in two["message"]:
                return []
            if "UnicodeDecodeError" in one["message"] and "is not UTF-8" in two["message"]:
                return []
            return [f"Both checks refuse the slice, for different reasons. 2.0: {two['message']} 1.x: {one['message']}"]
        if not two["ok"]:
            return [f"2.0 refuses the slice and 1.x reads it. 2.0: {two['message']}"]
        return [f"1.x refuses the slice and 2.0 reads it. 1.x: {one['message']}"]

    def label(task: str) -> str:
        return f"{names[task]} ({task})" if names.get(task) else task

    found = []
    if two["result"] != one["result"]:
        found.append(f"The result differs. 2.0: {RESULT_WORDS.get(two['result'], two['result'])} ({two['result']}). "
                     f"1.x: {RESULT_WORDS.get(one['result'], one['result'])} ({one['result']}).")
    for key in COUNT_KEYS:
        if two["counts"][key] != one["counts"][key]:
            found.append(f"The {COUNT_WORDS[key]} count differs. 2.0: {two['counts'][key]}. 1.x: {one['counts'][key]}.")
    order = sorted(set(two["tasks"]) | set(one["tasks"]), key=lambda t: int(t[1:]))
    for task in order:
        mine, theirs = two["tasks"].get(task), one["tasks"].get(task)
        if mine is None or theirs is None:
            side = "2.0" if mine else "1.x"
            found.append(f"{label(task)} is listed only by {side}.")
            continue
        if mine["bucket"] != theirs["bucket"]:
            found.append(f"{label(task)} is {BUCKET_TITLE.get(mine['bucket'], mine['bucket'])} in 2.0 and "
                         f"{BUCKET_TITLE.get(theirs['bucket'], theirs['bucket'])} in 1.x.")
        if mine["reason"] != theirs["reason"]:
            found.append(f"{label(task)}: the reason differs. 2.0: \"{mine['reason'] or 'none'}\". "
                         f"1.x: \"{theirs['reason'] or 'none'}\".")
        if (mine["who"] or None) != (theirs["who"] or None):
            found.append(f"{label(task)}: who it waits for differs. 2.0: {_who(mine['who'])}. 1.x: {_who(theirs['who'])}.")
    for question in sorted(set(two["questions"]) | set(one["questions"])):
        mine, theirs = sorted(two["questions"].get(question, [])), sorted(one["questions"].get(question, []))
        if mine != theirs:
            held = lambda tasks: ", ".join(label(t) for t in tasks) or "no task"  # noqa: E731
            found.append(f"The open question \"{question}\" holds {held(mine)} in 2.0 and {held(theirs)} in 1.x.")
    if one.get("reopened"):
        found.append("1.x found reopened walk steps (" + ", ".join(one["reopened"]) + "). 2.0 does not check the "
                     "walk-progress.md step stamps yet (a difference on purpose, see the parity notes).")
    return found


def compare(repo: Path, slug: str, user: str | None = None, script: Path | None = None) -> dict:
    """Both results and their differences. Writes nothing in the project."""
    if user is None:
        user = git_user(repo)
    try:
        two_out = evaluate(repo, slug, user)
    except EngineError as exc:
        if exc.message.startswith(f"Refused: there is no {SPECS_DIR}/") or exc.message.startswith("Refused: the slug"):
            raise
        two_out = {"ok": False, "message": exc.message}
    one_raw = run_one_x(repo, slug, user, script)
    two, one = normalize_two(two_out), normalize_one_x(one_raw)
    names = {row["task"]: row["name"] for row in two_out.get("tasks") or []}
    found = differences(two, one, names)
    out = {
        "ok": True,
        "slug": slug,
        "same": not found,
        "differences": found,
        "two": two_out,
        "one_x": one,
        "user": user,
        "wrote": [],
    }
    out["text"] = render_compare(out, names)
    return out


def _render_one_x(one: dict, names: dict[str, str]) -> list[str]:
    if not one["ok"]:
        return [f"1.x refuses the slice: {one['message']}"]
    counts = one["counts"]
    lines = [
        f"Result: {RESULT_WORDS.get(one['result'], one['result'])} ({one['result']}).",
        "Ready {ready}, Waiting {waiting}, Waits in order {waits_in_order}, Blocked {blocked}, "
        "Needs verify {needs_verify}, Done {done}.".format(**counts),
    ]
    for bucket in BUCKETS:
        tasks = [task for task, row in sorted(one["tasks"].items(), key=lambda item: int(item[0][1:]))
                 if row["bucket"] == bucket]
        if not tasks:
            continue
        lines += ["", BUCKET_TITLE[bucket]]
        for task in tasks:
            name = f"{names[task]} ({task})" if names.get(task) else task
            reason = one["tasks"][task]["reason"]
            lines.append(f"- {name}" + (f": {reason}" if reason and bucket != "done" else ""))
    return lines


def render_compare(out: dict, names: dict[str, str]) -> str:
    two = out["two"]
    lines = [f"Ready check for {out['slug']}, kit 2.0 compared with kit 1.x (read-only)", "", "== Kit 2.0 =="]
    if two.get("ok"):
        body = render(dict(two, run_next=None)).splitlines()[2:]
        lines += [line for line in body if line != "Wrote nothing."]
    else:
        lines.append(f"2.0 refuses the slice: {two['message']}")
    lines += ["", "== Kit 1.x (walk_progress.py readiness) =="] + _render_one_x(out["one_x"], names)
    lines += ["", "== Differences =="]
    if out["same"]:
        lines.append("None. 2.0 and 1.x give the same result for every task, the same counts, and the same blocking questions.")
    else:
        lines += [f"- {item}" for item in out["differences"]]
    lines += ["", f"1.x ran on a temporary copy of {SPECS_DIR}/{out['slug']}/ with host lookups off. Wrote nothing."]
    if out["same"] and two.get("ok"):
        ending = two["run_next"]
    else:
        ending = wt.run_next_1x("2.0 and 1.x do not agree on this slice yet, so the 1.x result stands. Check it again "
                             "once they agree:", "crav1-tasks-ready-to-build", out["slug"])
    lines += ["", ending.rstrip("\n")]
    return "\n".join(lines) + "\n"
