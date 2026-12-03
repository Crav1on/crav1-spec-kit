#!/usr/bin/env python3
"""Scoped verify and row updates for verify.md (1.172.0).

    verify_rows.py scope --file verify.md --repo <code repo> [--stamp <hash>]
    verify_rows.py set   --file verify.md --task T6 --status "Implemented, verified"
                         --evidence "..." [--branch <b> --tip <sha>] [--yes] [--get <field>]
    verify_rows.py rerun --file verify.md --plan <rows.json> [--all-rows] [--yes]
    verify_rows.py rerun-unchanged --file verify.md --repo <code repo> [--date <YYYY-MM-DD>] [--yes]

1.218.0: `rerun` writes every row of a plan in one write (a header row in
the plan is skipped). `rerun-unchanged` bumps the tip, and the Date line
when nothing is left, only for rows whose inputs did not change.

`scope` says which rows to verify again: a row whose branch or tip moved
since the last verify, a row with no recorded tip, or every row when the
spec stamp (a hash of spec.md, plan.md and tasks.md; checkboxes, the kit's
progress notes on a task line and the Synced at line ignored, 1.221.0)
changed. A full rerun names the line that moved the stamp (`moved_by`) and
offers a scoped rerun on its `card`. The
rest are kept, and `kept_line` says which. `set` writes one overview row,
recounts the TL;DR table, and records the row's branch and tip under
`## Row tips`, so rows are not edited by hand. One row never moves the
whole-file spec stamp (1.182.0); `--all-rows` on the last row of a full
verify does. Nothing is written without
`--yes`. Output is one JSON object; errors have `ok: false`.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

STATUSES = (
    "Implemented, verified",
    "Implemented, verified, tick pending",
    # 1.176.0 wording for the same state, still read; 1.182.0 writes
    # `Implemented, verified, tick pending` instead and rewrites it once.
    "Implemented, verified on branch",
    "Implemented, verify failed",
    "Not implemented",
    "Claimed done, unverified",
)
ROW = re.compile(r"^\|\s*(T\d+)\s*\|(.*)$")
TIP = re.compile(r"^- (T\d+): (\S+) ([0-9a-f]{7,40})$")
TIPS_HEAD = "## Row tips"


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def overview_rows(text: str) -> dict:
    """T# -> [title, status, verify] from the overview table."""
    out = {}
    for line in text.splitlines():
        match = ROW.match(line)
        if not match:
            continue
        cells = [c.strip() for c in match.group(2).rstrip().rstrip("|").split("|")]
        if len(cells) >= 3 and cells[1] in STATUSES:
            out.setdefault(match.group(1), cells[:3])
    return out


def read_tips(text: str) -> dict:
    tips = {"stamp": None, "rows": {}}
    if TIPS_HEAD not in text:
        return tips
    section = text.split(TIPS_HEAD, 1)[1].split("\n## ", 1)[0]
    for line in section.splitlines():
        line = line.strip()
        if line.startswith("Spec stamp:"):
            tips["stamp"] = line.split(":", 1)[1].strip() or None
        match = TIP.match(line)
        if match:
            tips["rows"][match.group(1)] = {"branch": match.group(2), "tip": match.group(3)}
    return tips


def write_tips(text: str, tips: dict) -> str:
    lines = [TIPS_HEAD, "", "Written by `scripts/verify_rows.py`. A row whose branch and tip did not move is kept on the next verify."]
    if tips.get("stamp"):
        lines += ["", f"Spec stamp: {tips['stamp']}"]
    lines.append("")
    for task in sorted(tips["rows"], key=lambda t: int(t[1:])):
        row = tips["rows"][task]
        lines.append(f"- {task}: {row['branch']} {row['tip']}")
    block = "\n".join(lines).rstrip() + "\n"
    if TIPS_HEAD in text:
        before, rest = text.split(TIPS_HEAD, 1)
        after = rest.split("\n## ", 1)
        tail = ("\n## " + after[1]) if len(after) > 1 else ""
        return before + block + tail
    return text.rstrip() + "\n\n" + block


def recount(text: str) -> str:
    rows = overview_rows(text)
    out = []
    for line in text.splitlines():
        match = re.match(r"^\|\s*([^|]+?)\s*\|\s*\d+\s*\|[^|]*\|\s*$", line)
        if match and match.group(1) in STATUSES:
            label = match.group(1)
            ids = [t for t, cells in rows.items() if cells[1] == label]
            ids.sort(key=lambda t: int(t[1:]))
            had = re.findall(r"T\d+", line.rsplit("|", 2)[-2])
            # 1.176.0: re-sort only when the set changes, so no unrelated diff.
            if set(had) != set(ids) or len(had) != len(ids):
                line = f"| {label} | {len(ids)} | {', '.join(ids)} |"
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def set_row(text: str, task: str, status: str, evidence: str) -> str:
    out = []
    found = False
    for line in text.splitlines():
        match = ROW.match(line)
        if match and match.group(1) == task and not found:
            cells = [c.strip() for c in match.group(2).rstrip().rstrip("|").split("|")]
            if len(cells) >= 3 and cells[1] in STATUSES:
                cells[1] = status
                cells[2] = evidence.replace("|", "\\|").replace("\n", " ")
                line = f"| {task} | " + " | ".join(cells) + " |"
                found = True
        out.append(line)
    if not found:
        raise KeyError(task)
    return recount("\n".join(out) + ("\n" if text.endswith("\n") else ""))


STAMP_FILES = ("spec.md", "plan.md", "tasks.md")
SYNCED_AT = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Synced at(?:\*\*)?:", re.I)
CHECKBOX = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+)\[[ xX]\]", re.M)
PROGRESS_NOTE = re.compile(r"(?i)\s*\((?:PR\s*#?\d+[^)]*|done|live yes:[^)]*)\)|\s+merged\s*$")
CLAIM = re.compile(r"(?i)^\s*(?:In progress:|Claim max age:)")


def stamp_line(line: str) -> str | None:
    """One line as the verify stamp sees it (1.221.0), or None when the stamp ignores it.

    Ignored: the `Synced at:` line, a claim line, and on a task line the
    checkbox and the progress notes the kit writes, `(PR n)`, `(done)`,
    `(live yes: …)` and a trailing `merged`. A real wording change still counts.
    """
    if SYNCED_AT.match(line) or CLAIM.match(line):
        return None
    line = CHECKBOX.sub(r"\1[ ]", line)
    if CHECKBOX.match(line):
        line = PROGRESS_NOTE.sub("", line)
    return re.sub(r"[ \t]+$", "", line)


def stamp_text(text: str) -> str:
    lines = (text or "").replace("\r\n", "\n").split("\n")
    kept = [one for one in (stamp_line(line) for line in lines) if one is not None]
    return "\n".join(kept).strip()


def spec_stamp(folder: Path) -> str:
    """Hash of spec.md, plan.md and tasks.md as stamp_text sees them (1.221.0).

    Line endings, checkboxes, the kit's progress notes on a task line and the
    spec's `Synced at:` line never move it.
    """
    import hashlib

    parts = []
    for name in STAMP_FILES:
        path = Path(folder) / name
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        parts.append(stamp_text(text))
    return hashlib.sha256("\n\0".join(parts).encode("utf-8")).hexdigest()[:12]


def _git_out(folder: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", *args], cwd=str(folder), capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.decode("utf-8", errors="replace")


def stamp_commit(folder: Path, stamp: str) -> str | None:
    """The commit that wrote `Spec stamp: <stamp>` into verify.md, or None."""
    out = _git_out(folder, "log", "-1", "--format=%H", f"-SSpec stamp: {stamp}", "--", "verify.md")
    sha = (out or "").strip()
    return sha or None


def moved_lines(folder: Path, stamp: str | None) -> list[dict] | None:
    """What moved the stamp since the last verify (1.221.0).

    Each `{"file", "line"}` is a real change in spec.md, plan.md or tasks.md
    since the commit that wrote the stored stamp, with ticks, progress notes
    and the Synced at line left out. [] means only ignored lines changed.
    None when git cannot tell (no repo, or the stamp was never committed).
    """
    if not stamp:
        return None
    folder = Path(folder)
    sha = stamp_commit(folder, stamp)
    if not sha:
        return None
    found = []
    for name in STAMP_FILES:
        old = _git_out(folder, "show", f"{sha}:./{name}")
        path = folder / name
        new = path.read_text(encoding="utf-8") if path.is_file() else ""
        old_lines = [x for x in (stamp_line(line) for line in (old or "").replace("\r\n", "\n").split("\n")) if x]
        new_lines = [x for x in (stamp_line(line) for line in new.replace("\r\n", "\n").split("\n")) if x]
        before, after = set(old_lines), set(new_lines)
        for line in new_lines:
            if line not in before and line.strip():
                found.append({"file": name, "line": line.strip(), "change": "added or changed"})
        for line in old_lines:
            if line not in after and line.strip():
                found.append({"file": name, "line": line.strip(), "change": "removed"})
    return found


def git_tip(repo: str, branch: str) -> str | None:
    for ref in (f"origin/{branch}", branch):
        try:
            done = subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref], cwd=repo, capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return None
        if done.returncode == 0:
            return done.stdout.decode("utf-8", errors="replace").strip()
    return None


def _short(text: str, limit: int = 100) -> str:
    one = " ".join(str(text or "").split())
    return one if len(one) <= limit else one[:limit].rsplit(" ", 1)[0] + "…"


def scope(text: str, current: dict, stamp: str | None = None, moved: list[dict] | None = None) -> dict:
    """current: T# -> tip sha now (None when unknown).

    1.221.0: `moved` is moved_lines(). When it is [] only ignored lines
    changed (ticks, progress notes, Synced at), so the stamp did not really
    move. A full rerun names the line that moved it and offers a scoped one.
    """
    rows = overview_rows(text)
    tips = read_tips(text)
    stamp_moved = bool(stamp and tips.get("stamp") and stamp != tips["stamp"])
    if stamp_moved and moved == []:
        stamp_moved = False
    rerun, kept, scoped = [], [], []
    for task in sorted(rows, key=lambda t: int(t[1:])):
        old = tips["rows"].get(task)
        now = current.get(task)
        tip_moved = not old or not now or not now.startswith(old["tip"]) and not old["tip"].startswith(now)
        if tip_moved:
            scoped.append(task)
        if stamp_moved or tip_moved:
            rerun.append(task)
        else:
            kept.append(task)
    out = {"rerun": rerun, "kept": kept, "stamp_moved": stamp_moved}
    if stamp_moved:
        first = (moved or [None])[0]
        if first:
            what = f"{first['file']} changed (`{_short(first['line'])}`)"
            more = len(moved) - 1
            if more > 0:
                what += f" and {more} other line{'s' if more != 1 else ''}"
        else:
            what = "spec.md, plan.md or tasks.md changed"
        why = f"Since the last verify, {what}, so every row is verified again."
        out["moved_by"] = moved or []
        out["scoped_rerun"] = scoped
        out["card"] = {
            "question": f"Since the last verify, {what}. Verify every row again?",
            "options": [
                {"word": "all", "label": f"Verify all {len(rerun)} rows again (Recommended)",
                 "result": "every row is checked again and verify.md gets a new spec stamp"},
                {"word": "scoped",
                 "label": (f"Verify only the {len(scoped)} rows whose code moved" if scoped
                           else "Keep every row; that line does not touch the built code"),
                 "result": "the other rows keep their last result; the spec stamp stays, so the next verify asks again"},
            ],
        }
    elif kept:
        why = f"Kept from the last verify: {', '.join(kept)} (branch and tip unchanged)."
    else:
        why = "Every row is verified again."
    out["kept_line"] = why
    return out


PLAN_TASK = re.compile(r"^[Tt]?\d+$")


def plan_rows(data) -> tuple[list[dict], list]:
    """Rows from a rerun plan: a list of objects or of cells, or {"rows": [...]}.

    A row whose task is not a T# (a table's header row such as `T#` or
    `Task`, or a `---` rule) is skipped and returned second (1.218.0).
    """
    items = data.get("rows") if isinstance(data, dict) else data
    rows, skipped = [], []
    for item in items or []:
        if isinstance(item, (list, tuple)):
            cells = [str(c).strip() for c in item] + [""] * 5
            item = {"task": cells[0], "status": cells[1], "evidence": cells[2],
                    "branch": cells[3] or None, "tip": cells[4] or None}
        if not isinstance(item, dict):
            skipped.append(item)
            continue
        task = str(item.get("task") or "").strip()
        if not PLAN_TASK.match(task):
            skipped.append(task)
            continue
        rows.append({"task": "T" + str(int(task.lstrip("Tt"))), "status": str(item.get("status") or "").strip(),
                     "evidence": str(item.get("evidence") or ""), "branch": item.get("branch"),
                     "tip": item.get("tip")})
    return rows, skipped


def apply_plan(text: str, rows: list[dict], folder: Path, all_rows: bool = False) -> tuple[str, list[str], list[str]]:
    """Every row of the plan in memory, then one recount and one Row tips write."""
    states = task_state_mod()
    text = states.rewrite_old_status(text)
    done, missing = [], []
    tips = None
    for row in rows:
        if row["status"] not in STATUSES:
            missing.append(f"{row['task']} (status {row['status'] or 'missing'})")
            continue
        try:
            text = set_row(text, row["task"], states.new_status(row["status"]), row["evidence"])
        except KeyError:
            missing.append(f"{row['task']} (no row)")
            continue
        done.append(row["task"])
        if row.get("branch") and row.get("tip"):
            tips = tips or read_tips(text)
            tips["rows"][row["task"]] = {"branch": row["branch"], "tip": str(row["tip"])[:12]}
    if tips is not None:
        if not tips.get("stamp") or all_rows:
            tips["stamp"] = spec_stamp(folder)
        text = write_tips(text, tips)
    return text, done, missing


def rerun_unchanged(text: str, current: dict, stamp: str | None, date: str,
                    moved: list[dict] | None = None) -> tuple[str, dict]:
    """Bump the tip of each row whose inputs did not change; leave the rest (1.218.0).

    The `Date:` line moves only when no row is left to verify again, so a
    partly checked file never looks current.
    """
    plan = scope(text, current, stamp, moved)
    tips = read_tips(text)
    bumped = []
    for task in plan["kept"]:
        now = current.get(task)
        old = tips["rows"].get(task)
        if now and old and now[:12] != old["tip"]:
            tips["rows"][task] = {"branch": old["branch"], "tip": now[:12]}
        bumped.append(task)
    new = write_tips(text, tips) if bumped else text
    dated = False
    if bumped and not plan["rerun"]:
        new, count = re.subn(r"(?m)^Date:.*$", f"Date: {date}", new, count=1)
        dated = bool(count)
    return new, {"bumped": bumped, "left": plan["rerun"], "dated": dated, "stamp_moved": plan["stamp_moved"]}


def _write_keep_endings(path: Path, new: str) -> None:
    # Keep the file's own line endings (1.176.0): a CRLF checkout stays CRLF.
    ending = "\r\n" if b"\r\n" in path.read_bytes() else "\n"
    path.write_text(new, encoding="utf-8", newline=ending)


def get_field(payload, path: str):
    """One field by dotted path, or None (1.218.0)."""
    value = payload
    for part in str(path or "").split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description="Scoped verify rows")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("scope")
    sc.add_argument("--file", required=True)
    sc.add_argument("--repo", default=".")
    sc.add_argument("--stamp", help="defaults to the spec stamp of the verify.md folder")
    sc.add_argument("--tips-json", help="T# -> sha, instead of reading git")
    st = sub.add_parser("set")
    st.add_argument("--file", required=True)
    st.add_argument("--task", required=True)
    st.add_argument("--status", required=True, choices=STATUSES)
    st.add_argument("--evidence", required=True)
    st.add_argument("--branch")
    st.add_argument("--tip")
    st.add_argument("--all-rows", action="store_true",
                    help="the last row of a full verify (every row rerun): moves the whole-file spec stamp (1.182.0)")
    st.add_argument("--yes", action="store_true")
    st.add_argument("--get", help="print only this field of the result (1.218.0)")
    rr = sub.add_parser("rerun", help="write every row of a rerun plan in one write (1.218.0)")
    rr.add_argument("--file", required=True)
    rr.add_argument("--plan", required=True, help="JSON: a list of {task, status, evidence, branch, tip}, or of cells")
    rr.add_argument("--all-rows", action="store_true", help="the plan is a full verify: moves the spec stamp")
    rr.add_argument("--yes", action="store_true")
    ru = sub.add_parser("rerun-unchanged", help="bump date and tips only for rows whose inputs did not change (1.218.0)")
    ru.add_argument("--file", required=True)
    ru.add_argument("--repo", default=".")
    ru.add_argument("--tips-json", help="T# -> sha, instead of reading git")
    ru.add_argument("--stamp", help="defaults to the spec stamp of the verify.md folder")
    ru.add_argument("--date", help="YYYY-MM-DD; defaults to today")
    ru.add_argument("--yes", action="store_true")
    tk = sub.add_parser("tick", help="offer or write the tick for a task recorded merged (1.180.0)")
    tk.add_argument("--file", required=True)
    tk.add_argument("--task", required=True)
    tk.add_argument("--merged", choices=("yes", "no"), default="no")
    tk.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    if args.cmd == "tick":
        return _out(tick(Path(args.file), args.task, args.merged == "yes", args.yes))
    path = Path(args.file)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return _out({"ok": False, "error": "file", "line": str(exc)})
    task = "T" + str(int(re.sub(r"^[Tt]", "", args.task))) if args.cmd == "set" else None
    if args.cmd == "rerun":
        try:
            data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return _out({"ok": False, "error": "plan", "line": f"cannot read the plan: {exc}"})
        rows, skipped = plan_rows(data)
        new, done, missing = apply_plan(text, rows, path.parent, args.all_rows)
        wrote = bool(args.yes and done and new != text)
        if wrote:
            _write_keep_endings(path, new)
        names = ", ".join(done) or "no rows"
        line = (f"Wrote {len(done)} row{'s' if len(done) != 1 else ''} in one write: {names}." if wrote
                else f"Preview: {names}. Add --yes to write them in one write.")
        if missing:
            line += " Not written: " + ", ".join(missing) + "."
        return _out({"ok": True, "wrote": wrote, "rows": done, "missing": missing,
                     "skipped": [str(s) for s in skipped], "line": line})
    if args.cmd == "rerun-unchanged":
        if args.tips_json:
            current = json.loads(Path(args.tips_json).read_text(encoding="utf-8"))
        else:
            current = {t: git_tip(args.repo, row["branch"]) for t, row in read_tips(text)["rows"].items()}
        import datetime as _dt
        date = args.date or _dt.date.today().isoformat()
        stamp = args.stamp or spec_stamp(path.parent)
        stored = read_tips(text).get("stamp")
        moved = moved_lines(path.parent, stored) if stored and stored != stamp else None
        new, info = rerun_unchanged(text, current, stamp, date, moved)
        wrote = bool(args.yes and new != text)
        if wrote:
            _write_keep_endings(path, new)
        line = (f"Kept and re-dated: {', '.join(info['bumped'])}." if info["bumped"] else "No row has unchanged inputs.")
        if info["left"]:
            line += f" Verify again: {', '.join(info['left'])} (their inputs changed); the Date line stays."
        if not args.yes and new != text:
            line += " Preview only. Add --yes to write."
        return _out({"ok": True, "wrote": wrote, **info, "line": line})
    if args.cmd == "scope":
        if args.tips_json:
            current = json.loads(Path(args.tips_json).read_text(encoding="utf-8"))
        else:
            current = {t: git_tip(args.repo, row["branch"]) for t, row in read_tips(text)["rows"].items()}
        stamp = args.stamp or spec_stamp(path.parent)
        stored = read_tips(text).get("stamp")
        moved = moved_lines(path.parent, stored) if stored and stored != stamp else None
        result = scope(text, current, stamp, moved)
        result["ok"] = True
        return _out(result)
    # 1.182.0: one wording for verified and waiting for the tick. The old
    # on-branch wording is written as tick pending, and any old row in the
    # file is rewritten once now that the file is touched.
    status = task_state_mod().new_status(args.status)
    text = task_state_mod().rewrite_old_status(text)
    try:
        new = set_row(text, task, status, args.evidence)
    except KeyError:
        return _out({"ok": False, "error": "task", "line": f"{task} has no row in the overview table."})
    if args.branch and args.tip:
        tips = read_tips(new)
        tips["rows"][task] = {"branch": args.branch, "tip": args.tip[:12]}
        # 1.182.0: one row does not move the whole-file spec stamp. It is
        # written only when the file has none yet; a full verify moves it.
        if not tips.get("stamp") or args.all_rows:
            tips["stamp"] = spec_stamp(path.parent)
        new = write_tips(new, tips)
    wrote = False
    if args.yes:
        _write_keep_endings(path, new)
        wrote = True
    payload = {"ok": True, "wrote": wrote, "task": task, "status": status,
               "line": f"Wrote the {task} row." if wrote else "Preview only. Add --yes to write the row."}
    if args.get:
        value = get_field(payload, args.get)
        sys.stdout.write(("" if value is None else value if isinstance(value, str) else json.dumps(value)) + "\n")
        return 0
    return _out(payload)


def task_state_mod():
    """skill crav1-tasks-ready-to-build scripts/task_state.py, the one owner of a task's state (1.180.0)."""
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "crav1-tasks-ready-to-build" / "scripts" / "task_state.py"
    spec = importlib.util.spec_from_file_location("task_state_vr", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tick(verify_path: Path, task: str, merged: bool, yes: bool) -> dict:
    """The tick offer as a Run next entry, or the tick itself after a yes (1.180.0, M3)."""
    task = "T" + str(int(re.sub(r"^[Tt]", "", task)))
    tasks_path = verify_path.parent / "tasks.md"
    try:
        raw = tasks_path.read_bytes().decode("utf-8")
    except OSError as exc:
        return {"ok": False, "error": "tasks", "line": str(exc)}
    line_re = re.compile(r"^(\s*[-*]\s*\[)([ xX])(\]\s*\**\s*" + task + r"\b)", re.M)
    match = line_re.search(raw)
    if not match:
        return {"ok": False, "error": "task", "line": f"{task} has no task line in tasks.md."}
    status = (overview_rows(verify_path.read_text(encoding="utf-8")).get(task) or ["", ""])[1]
    state = task_state_mod().task_state(match.group(2).lower() == "x", merged, status)
    slug = verify_path.parent.name
    if not state["offer_tick"]:
        return {"ok": True, "offer": False, "state": state["state"], "task": task, "line": f"{task} has no tick to offer."}
    if state.get("verify_first"):
        entry = f"Verify {task}, recorded merged on the host, before it is ticked:\n`/crav1-verify-build-against-spec {slug}`"
        return {"ok": True, "offer": False, "state": state["state"], "task": task, "run_next": entry, "line": entry}
    command = f"verify_rows.py tick --file docs/specs/{slug}/verify.md --task {task} --merged yes --yes"
    entry = f"Tick {task} in tasks.md, recorded merged and verified:\n`{command}`"
    if not yes:
        return {"ok": True, "offer": True, "state": state["state"], "task": task, "run_next": entry, "line": entry}
    new = raw[:match.start(2)] + "x" + raw[match.end(2):]
    with open(tasks_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(new)
    return {"ok": True, "offer": False, "wrote": True, "state": "done", "task": task, "line": f"Ticked {task} in tasks.md."}


def _out(payload: dict) -> int:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if payload.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
