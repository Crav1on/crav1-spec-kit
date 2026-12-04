#!/usr/bin/env python3
"""Scoped verify and row updates for verify.md (1.172.0).

    verify_rows.py refs  --root <spec folder> [--invocation "<words>"]
    verify_rows.py scope --file verify.md --repo <code repo> [--stamp <hash>]
    verify_rows.py set   --file verify.md --task T6 --status "Implemented, verified"
                         --evidence "..." [--branch <b> --tip <sha>] [--yes] [--get <field>]
    verify_rows.py plan  --file verify.md --from-state <results.json> [--repo <code repo>] [--out <plan.json>]
    verify_rows.py rerun --file verify.md --plan <rows.json> [--all-rows] [--yes]
    verify_rows.py rerun-unchanged --file verify.md --repo <code repo> [--date <YYYY-MM-DD>] [--yes]

Every subcommand takes `--get <field>` and prints only that field (1.222.0).
`plan --from-state` builds the rerun plan from the run's own results (status
and evidence per task, short words such as `verified` or `not implemented`
accepted), so a full rerun needs no plan script; it prints the `rerun` command.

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
        old_lines = _with_sections(old or "")
        new_lines = _with_sections(new)
        before, after = {x for x, _ in old_lines}, {x for x, _ in new_lines}
        for line, section in new_lines:
            if line not in before and line.strip():
                found.append({"file": name, "line": line.strip(), "change": "added or changed", "section": section})
        for line, section in old_lines:
            if line not in after and line.strip():
                found.append({"file": name, "line": line.strip(), "change": "removed", "section": section})
    return found


def _with_sections(text: str) -> list[tuple[str, str]]:
    """(line as the stamp sees it, the heading it sits under) for each kept line (1.222.0)."""
    out, section = [], ""
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = stamp_line(raw)
        if not line:
            continue
        heading = re.match(r"^#{1,6}\s+(.*)$", line)
        if heading:
            section = heading.group(1).strip()
        out.append((line, section))
    return out


# ---------- what changed, grouped (1.222.0) ----------

BRANCH_LINE = re.compile(r"(?i)^\s*(?:[-*]\s+)?(?:\*\*)?(?:work )?branch(?:es)?(?:\*\*)?\s*:")
BRANCH_NOTE = re.compile(r"(?i)\s*\(branch:\s*[^)]*\)")
TASK_ID = re.compile(r"\bT(\d+)\b")
GROUP_ORDER = ("Branch lines", "task lines", "acceptance", "text")


def task_branches(text: str, tasks_text: str = "") -> dict:
    """T# -> work branch, from verify.md's Row tips and tasks.md's `(branch: …)` notes."""
    out = {t: row["branch"] for t, row in read_tips(text)["rows"].items()}
    for line in tasks_text.splitlines():
        task, branch = TASK_ID.search(line), re.search(r"\(branch:\s*([^)\s]+)\)", line)
        if task and branch and CHECKBOX.match(line):
            out.setdefault(f"T{task.group(1)}", branch.group(1))
    return out


def change_groups(moved: list[dict], all_rows: list[str], branches: dict) -> list[dict]:
    """The changed lines by kind, each with a count and the rows it touches (1.222.0).

    Branch lines (a `Branch:` line, or a task line whose only change is its
    `(branch: …)` note) touch the rows built on that branch; a task line
    touches its own row; an acceptance line touches the rows it names, else
    every row; any other text may touch every row (`rows` is None).
    """
    stripped = {}
    for item in moved:
        if CHECKBOX.match(item["line"]):
            stripped.setdefault(item["change"], set()).add(BRANCH_NOTE.sub("", item["line"]))
    groups: dict[str, dict] = {}

    def put(kind: str, item: dict, rows) -> None:
        group = groups.setdefault(kind, {"group": kind, "count": 0, "files": [], "rows": set(),
                                         "example": {"file": item["file"], "line": item["line"]},
                                         "added": 0, "removed": 0})
        # A changed line is one removed and one added line; count it once.
        group["removed" if item["change"] == "removed" else "added"] += 1
        group["count"] = max(group["added"], group["removed"])
        if item["file"] not in group["files"]:
            group["files"].append(item["file"])
        if rows is None or group["rows"] is None:
            group["rows"] = None
        else:
            group["rows"].update(rows)

    for item in moved:
        line, section = item["line"], item.get("section") or ""
        other = "removed" if item["change"] != "removed" else "added or changed"
        ids = [f"T{n}" for n in TASK_ID.findall(line)]
        is_task = bool(CHECKBOX.match(line)) and bool(ids)
        if BRANCH_LINE.match(line) or "branch" in section.lower() and not is_task:
            name = (re.search(r"(?i)branch(?:es)?(?:\*\*)?\s*:\s*`?([^`\s,()]+)", line)
                    or re.search(r"`?([\w.-]+/[\w./-]+)`?", line))
            put("Branch lines", item, [t for t, b in branches.items() if name and b == name.group(1)] + ids)
        elif is_task and BRANCH_NOTE.sub("", line) in stripped.get(other, set()):
            put("Branch lines", item, ids[:1])
        elif is_task:
            put("task lines", item, ids[:1])
        elif "acceptance" in section.lower():
            put("acceptance", item, ids or None)
        else:
            put("text", item, None)
    out = []
    order = {t: i for i, t in enumerate(all_rows)}
    for kind in GROUP_ORDER:
        if kind in groups:
            group = groups[kind]
            if group["rows"] is not None:
                group["rows"] = sorted((t for t in group["rows"] if t in order), key=order.get)
            out.append(group)
    return out


def _group_text(group: dict) -> str:
    count, kind = group["count"], group["group"]
    noun = {"Branch lines": "Branch line", "task lines": "task line", "acceptance": "acceptance line",
            "text": "other line"}[kind]
    head = f"{count} {noun}{'s' if count != 1 else ''}"
    if kind == "text":
        head += f" in {', '.join(group['files'])}"
    if group["rows"] is None:
        return f"{head} (may touch every row)"
    if not group["rows"]:
        return f"{head} (touch no row)" if count != 1 else f"{head} (touches no row)"
    verb = "touches" if count == 1 else "touch"
    return f"{head} ({verb} {', '.join(group['rows'])})"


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


def _rows_word(n: int) -> str:
    return f"{n} row{'s' if n != 1 else ''}"


def stamp_card(rerun: list[str], scoped: list[str], moved: list[dict] | None, branches: dict) -> dict:
    """What changed since the last verify, grouped, and the full-or-scoped card (1.221.0, groups 1.222.0).

    A change confined to Branch lines and task lines touches known rows, so
    the scoped rerun (those rows plus the rows whose code moved) is the
    recommended option, and it may move the stamp: no other row is touched.
    """
    groups = change_groups(moved or [], rerun, branches) if moved else []
    if groups:
        parts = [_group_text(g) for g in groups]
        text_group = next((g for g in groups if g["group"] == "text"), None)
        line = f"Since the last verify: {'; '.join(parts)}."
        if text_group:
            first = text_group["example"]
            line = line[:-1] + f", such as `{_short(first['line'])}`."
    else:
        line = "Since the last verify, spec.md, plan.md or tasks.md changed."
    bounded = bool(groups) and all(g["rows"] is not None for g in groups)
    order = {t: i for i, t in enumerate(rerun)}
    touched = sorted({t for g in groups if g["rows"] for t in g["rows"]} | set(scoped), key=lambda t: order.get(t, 0))
    if bounded and len(touched) < len(rerun):
        scope_rows = touched
        scoped_label = (f"Verify only {', '.join(scope_rows)} again (Recommended)" if scope_rows
                        else "Keep every row; the change touches no row (Recommended)")
        options = [
            {"word": "scoped", "label": scoped_label,
             "result": "the other rows keep their last result; verify.md gets a new spec stamp, since the change "
                       "touches no other row"},
            {"word": "all", "label": f"Verify all {_rows_word(len(rerun))} again",
             "result": "every row is checked again and verify.md gets a new spec stamp"},
        ]
        why = line + f" Recommended: verify only {', '.join(scope_rows) or 'no row'} again."
    else:
        scope_rows = scoped
        options = [
            {"word": "all", "label": f"Verify all {_rows_word(len(rerun))} again (Recommended)",
             "result": "every row is checked again and verify.md gets a new spec stamp"},
            {"word": "scoped",
             "label": (f"Verify only the {_rows_word(len(scoped))} whose code moved" if scoped
                       else "Keep every row; that change does not touch the built code"),
             "result": "the other rows keep their last result; the spec stamp stays, so the next verify asks again"},
        ]
        why = line + " So every row is verified again."
    return {"moved_by": moved or [], "changes": groups, "changed_line": why, "scoped_rerun": scope_rows,
            "scoped_moves_stamp": bounded and len(touched) < len(rerun),
            "card": {"background": line, "question": "Which rows should verify check again?", "options": options}}


def scope(text: str, current: dict, stamp: str | None = None, moved: list[dict] | None = None,
          tasks_text: str = "") -> dict:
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
        out.update(stamp_card(rerun, scoped, moved, task_branches(text, tasks_text)))
        why = out["changed_line"]
    elif kept:
        why = f"Kept from the last verify: {', '.join(kept)} (branch and tip unchanged)."
    else:
        why = "Every row is verified again."
    out["kept_line"] = why
    return out


# ---------- which references this verify needs (1.222.0) ----------

LIVE_WORDS = re.compile(r"(?i)\(Runs live\)|\blocalhost\b|https?://|\baspire\b|\bcompose\b|\bpublished url\b|\bbrowser\b")
BASE_BRANCHES = {"main", "master", "develop", "dev", "trunk"}


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def references_for(root: Path, invocation: str = "") -> dict:
    """The reference files this spec's verify needs now, and the ones it can skip.

    Read-only, from the spec folder: `now` is read before checking, `at_end`
    once verify.md is written, and `skip` is never opened on this run.
    """
    spec, plan, tasks = _text(root / "spec.md"), _text(root / "plan.md"), _text(root / "tasks.md")
    verify = _text(root / "verify.md")
    branches = {b for b in re.findall(r"\(branch:\s*([^)\s]+)\)", tasks) if b not in BASE_BRANCHES}
    branches |= {b for b in re.findall(r"(?m)^\s*-?\s*Branch:\s*`?([^`\s,]+)", spec) if b not in BASE_BRANCHES}
    checks = [
        ("scoped-verify.md", bool(verify.strip()), "a previous verify.md exists"),
        ("tick-pending.md", bool(re.search(r"(?i)tick pending|verified on branch", verify))
         or bool(re.search(r"(?m)^\s*- \[ \].*\(PR \d+\).*\bmerged\b", tasks)), "a row is tick pending"),
        ("host-setup-task.md", "(host setup)" in tasks, "a task is marked (host setup)"),
        ("work-branches.md", bool(branches), "the spec has work branches"),
        ("sub-branches.md", "(into " in spec or "(into " in tasks, "a branch entry has (into <spec branch>)"),
        ("promotion.md", (root.parent.parent / "environments" / "promotion.md").is_file()
         or "pipeline-runs" in invocation, "promotion.md exists or pipeline-runs was asked"),
        ("live-host.md", bool(LIVE_WORDS.search(spec + "\n" + tasks)), "a check runs against a live host"),
        ("ui-checks.md", bool(re.search(r"(?i)verify:\s*ui", tasks)), "a task has verify: ui"),
    ]
    now = [{"file": f"references/{name}", "why": why} for name, need, why in checks if need]
    skip = [f"references/{name}" for name, need, _why in checks if not need]
    before_tests = "references/test-dependencies.md"
    at_end = ["references/reply.md", "references/next-<case>.md (only the one case the result names)"]
    line = (f"Read now: {', '.join(item['file'] for item in now) or 'no reference'}. "
            f"Before the first test command: test-dependencies.md. Skip on this run: {len(skip)} files. "
            "Once verify.md is written: reply.md and one next file.")
    return {"now": now, "before_tests": before_tests, "skip": skip, "at_end": at_end, "line": line}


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


# ---------- a rerun plan from the run's own results (1.222.0) ----------

STATUS_WORDS = {
    "verified": "Implemented, verified",
    "pass": "Implemented, verified",
    "passed": "Implemented, verified",
    "tick pending": "Implemented, verified, tick pending",
    "verified, tick pending": "Implemented, verified, tick pending",
    "waiting for tick": "Implemented, verified, tick pending",
    "failed": "Implemented, verify failed",
    "fail": "Implemented, verify failed",
    "verify failed": "Implemented, verify failed",
    "not implemented": "Not implemented",
    "missing": "Not implemented",
    "unverified": "Claimed done, unverified",
    "claimed": "Claimed done, unverified",
}


def state_status(word: str) -> str | None:
    """A full status, or a short word for one; None when it is neither."""
    text = " ".join(str(word or "").split())
    for full in STATUSES:
        if text.lower() == full.lower():
            return task_state_mod().new_status(full)
    return STATUS_WORDS.get(text.lower())


def read_state(data) -> dict:
    """T# -> {status, evidence, branch, tip} from the run's classification.

    Takes {"T6": {"status": ..., "evidence": ...}}, {"T6": ["status", "evidence"]},
    {"T6": "status"}, or a list (or {"rows": [...]}) of objects with `task`.
    """
    if isinstance(data, dict) and isinstance(data.get("rows"), list):
        data = data["rows"]
    items = []
    if isinstance(data, dict):
        items = [(k, v) for k, v in data.items()]
    elif isinstance(data, list):
        items = [(str(v.get("task") or ""), v) for v in data if isinstance(v, dict)]
    out = {}
    for key, value in items:
        if not PLAN_TASK.match(str(key).strip()):
            continue
        task = "T" + str(int(str(key).strip().lstrip("Tt")))
        if isinstance(value, str):
            value = {"status": value}
        elif isinstance(value, (list, tuple)):
            value = {"status": (list(value) + [""])[0], "evidence": (list(value) + ["", ""])[1]}
        if isinstance(value, dict):
            out[task] = value
    return out


def plan_from_state(text: str, state: dict, current: dict) -> dict:
    """The rerun plan for every overview row the state classifies.

    current: T# -> tip now (None when unknown); the stored tip is the fallback.
    """
    rows_now = overview_rows(text)
    tips = read_tips(text)["rows"]
    rows, unknown, no_evidence = [], [], []
    for task in sorted(rows_now, key=lambda t: int(t[1:])):
        entry = state.get(task)
        if entry is None:
            continue
        status = state_status(entry.get("status"))
        if not status:
            unknown.append(f"{task} ({entry.get('status') or 'no status'})")
            continue
        evidence = " ".join(str(entry.get("evidence") or "").split())
        if not evidence:
            # Evidence is something a stranger could rerun; a row without it is not written.
            no_evidence.append(task)
            continue
        old = tips.get(task) or {}
        branch = entry.get("branch") or old.get("branch")
        tip = entry.get("tip") or current.get(task) or old.get("tip")
        rows.append({"task": task, "status": status, "evidence": evidence, "branch": branch, "tip": tip})
    missing = [t for t in sorted(rows_now, key=lambda t: int(t[1:])) if t not in state]
    extra = sorted((t for t in state if t not in rows_now), key=lambda t: int(t[1:]))
    return {"rows": rows, "missing": missing, "unknown": unknown, "extra": extra, "no_evidence": no_evidence,
            "all_rows": bool(rows) and len(rows) == len(rows_now)}


def plan_command(path: Path, text: str, args) -> dict:
    """`plan --from-state`: write the plan JSON (a scratch file outside the repos) and name the rerun."""
    try:
        state = read_state(json.loads(Path(args.from_state).read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": "state", "line": f"cannot read the results: {exc}"}
    if args.tips_json:
        current = json.loads(Path(args.tips_json).read_text(encoding="utf-8"))
    elif args.repo:
        current = {t: git_tip(args.repo, row["branch"]) for t, row in read_tips(text)["rows"].items()}
    else:
        current = {}
    info = plan_from_state(text, state, current)
    if not info["rows"]:
        return {"ok": False, "error": "empty", **info,
                "line": "No row to write: the results name no task in the overview table with a status and evidence."}
    import tempfile
    out = Path(args.out) if args.out else Path(tempfile.gettempdir()) / f"verify-plan-{path.parent.name}.json"
    out.write_text(json.dumps({"rows": info["rows"]}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    flag = " --all-rows" if info["all_rows"] else ""
    rerun = f"verify_rows.py rerun --file {path.as_posix()} --plan {out.as_posix()}{flag} --yes"
    line = f"Plan for {len(info['rows'])} row{'s' if len(info['rows']) != 1 else ''}"
    line += " (every row)." if info["all_rows"] else "."
    gaps = [(info["missing"], "no result given"), (info["unknown"], "status not understood"),
            (info["no_evidence"], "no evidence")]
    for names, why in gaps:
        if names:
            line += f" Left out, {why}: {', '.join(names)}."
    return {"ok": True, "plan": out.as_posix(), "rerun": rerun, **info, "line": line}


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
    rf = sub.add_parser("refs", help="the reference files this spec's verify needs, and the ones to skip (1.222.0)")
    rf.add_argument("--root", required=True, help="the spec folder, docs/specs/<slug>")
    rf.add_argument("--invocation", help="the words after the command, for pipeline-runs")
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
    rr = sub.add_parser("rerun", help="write every row of a rerun plan in one write (1.218.0)")
    rr.add_argument("--file", required=True)
    rr.add_argument("--plan", required=True, help="JSON: a list of {task, status, evidence, branch, tip}, or of cells")
    rr.add_argument("--all-rows", action="store_true", help="the plan is a full verify: moves the spec stamp")
    rr.add_argument("--yes", action="store_true")
    pl = sub.add_parser("plan", help="build the rerun plan from the run's own results, no plan script (1.222.0)")
    pl.add_argument("--file", required=True)
    pl.add_argument("--from-state", required=True,
                    help='JSON: {"T6": {"status": "verified", "evidence": "..."}} or a list of {task, status, evidence}')
    pl.add_argument("--out", help="where the plan JSON goes; defaults to the temp folder")
    pl.add_argument("--repo", help="the code repo, to read each row's branch tip now")
    pl.add_argument("--tips-json", help="T# -> sha, instead of reading git")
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
    # 1.222.0: every subcommand takes the same --get, not only `set` (1.218.0).
    for one in sub.choices.values():
        one.add_argument("--get", help="print only this field of the result, e.g. line")
    args = parser.parse_args(argv)
    global _GET
    _GET = args.get
    if args.cmd == "refs":
        root = Path(args.root)
        if not (root / "spec.md").is_file():
            return _out({"ok": False, "error": "root", "line": f"No spec.md in {root.as_posix()}."})
        return _out({"ok": True, **references_for(root, args.invocation or "")})
    if args.cmd == "tick":
        return _out(tick(Path(args.file), args.task, args.merged == "yes", args.yes))
    path = Path(args.file)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return _out({"ok": False, "error": "file", "line": str(exc)})
    task = "T" + str(int(re.sub(r"^[Tt]", "", args.task))) if args.cmd == "set" else None
    if args.cmd == "plan":
        return _out(plan_command(path, text, args))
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
        result = scope(text, current, stamp, moved, _text(path.parent / "tasks.md"))
        result["references"] = references_for(path.parent)
        result["ok"] = True
        # 1.222.0: `line` on every subcommand, so `--get line` reads the same everywhere.
        result.setdefault("line", result["kept_line"])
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
    return _out(payload)


def task_state_mod():
    """skill crav1-tasks-ready-to-build scripts/task_state.py, the one owner of a task's state (1.180.0)."""
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "crav1-tasks-ready-to-build" / "scripts" / "task_state.py"
    spec = importlib.util.spec_from_file_location("task_state_vr", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# 1.222.0: what the tick rewrites in verify.md, so the model edits no line by hand.
TICK_PROSE = re.compile(r"only the tick is left|tick[- ]pending|waits? (?:only )?(?:for|on) (?:the|its) tick"
                        r"|not ticked|left to tick|the tick is left", re.I)
GAP_LINE = re.compile(r"^(\s*[-*]\s*G\d+:\s*)(.*)$")
VERIFIED = "Implemented, verified"


def _named(line: str) -> list[str]:
    seen = []
    for number in re.findall(r"\bT(\d+)\b", line):
        token = f"T{int(number)}"
        if token not in seen:
            seen.append(token)
    return seen


def close_tick(text: str, task: str, when: str) -> str:
    """verify.md after `task` is ticked (1.222.0), generated from the rows.

    The task's row reads Implemented, verified (its evidence kept, `tick
    pending` words dropped, `ticked <date>` added), the TL;DR counts are
    recounted so it leaves the tick-pending ids, its open gap line is closed,
    and every prose line that names its tick state is written again from the
    rows. Tables and the Row tips section are left alone. Running it twice
    changes nothing.
    """
    rows = overview_rows(text)
    cells = rows.get(task)
    if cells and cells[1] != VERIFIED:
        evidence = re.sub(r"[;,]?\s*(?:tick pending|only the tick is left)\.?", "", cells[2], flags=re.I).strip()
        evidence = (evidence.rstrip(".; ") + f"; ticked {when}") if evidence else f"ticked {when}"
        text = set_row(text, task, VERIFIED, evidence)
    rows = overview_rows(text)
    out = []
    in_tips = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_tips = line.strip() == TIPS_HEAD
        if in_tips or line.lstrip().startswith("|") or task not in _named(line):
            out.append(line)
            continue
        gap = GAP_LINE.match(line)
        if gap and "closed:" not in line.lower() and (TICK_PROSE.search(line) or "tick" in line.lower()):
            out.append(f"{gap.group(1)}~~{gap.group(2).strip()}~~ closed: {task} ticked {when}.")
            continue
        if gap or not TICK_PROSE.search(line):
            out.append(line)
            continue
        lead = re.match(r"^(\s*(?:[-*]\s+|\d+[.)]\s+)?)", line).group(1)
        ids = _named(line)
        done = [t for t in ids if (rows.get(t) or ["", ""])[1] == VERIFIED]
        waiting = [t for t in ids if task_state_mod().is_waiting_status((rows.get(t) or ["", ""])[1])]
        parts = []
        if done:
            parts.append(f"Ticked: {', '.join(done)} (verified, ticked in tasks.md).")
        if waiting:
            parts.append(f"Still waiting for the tick: {', '.join(waiting)}.")
        out.append(lead + " ".join(parts) if parts else line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def _task_branch(root: Path, task: str, line: str) -> str | None:
    mark = re.search(r"\((?:branch|map):\s*`?([^)`\s]+)`?\s*\)", line or "", re.I)
    if mark:
        return mark.group(1)
    try:
        return task_state_mod().progress_branches(root).get(task)
    except Exception:  # noqa: BLE001 - no branch means no walk record to write
        return None


def walk_mod():
    """skill crav1-build-walk scripts/build_walk.py, the owner of the walk record (1.222.0)."""
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "crav1-build-walk" / "scripts" / "build_walk.py"
    spec = importlib.util.spec_from_file_location("build_walk_vr", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


NO_CODE_MARK = re.compile(r"\((?:[^)]*\b(?:manual|secret|no code|docs only)\b[^)]*|host setup|Runs live)\)", re.I)


def tick(verify_path: Path, task: str, merged: bool, yes: bool, when: str | None = None) -> dict:
    """The tick offer as a Run next entry, or the tick itself after a yes (1.180.0, M3).

    1.222.0: one yes writes everything the tick changes: the box in
    tasks.md, the task's verify.md row, the TL;DR counts, the tick prose and
    gap line (close_tick), and the `tick` step in the branch's walk record
    (with nothing-to-do steps for a no-code task). The card names each file.
    """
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
    import datetime as _dt
    when = when or _dt.date.today().isoformat()
    root = verify_path.parent
    line_end = raw.find("\n", match.start())
    task_line = raw[match.start(): line_end if line_end >= 0 else len(raw)]
    branch = _task_branch(root, task, task_line)
    no_code = bool(NO_CODE_MARK.search(task_line))
    files = [f"docs/specs/{slug}/tasks.md", f"docs/specs/{slug}/verify.md"]
    if branch:
        files.append(f"docs/specs/{slug}/build-progress/{branch.replace('/', '--')}.md")
    entry = f"Tick {task} in tasks.md, recorded merged and verified:\n`{command}`"
    card = {
        "question": f"{task} is merged and verified. Tick it and record it everywhere in one write?",
        "options": [
            f"Yes, tick {task} (Recommended) - writes {', '.join(files)} in the specs repo, only you see it until you push",
            "Not now - nothing is written; the tick stays the first Run next step",
        ],
    }
    if not yes:
        return {"ok": True, "offer": True, "state": state["state"], "task": task, "run_next": entry,
                "line": entry, "files": files, "card": card}
    new = raw[:match.start(2)] + "x" + raw[match.end(2):]
    with open(tasks_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(new)
    written = [files[0]]
    verify_text = verify_path.read_text(encoding="utf-8")
    new_verify = close_tick(task_state_mod().rewrite_old_status(verify_text), task, when)
    if new_verify != verify_text:
        _write_keep_endings(verify_path, new_verify)
        written.append(files[1])
    walk_note = None
    if branch:
        try:
            path, text = walk_mod().tick_steps(root, branch, task, no_code=no_code)
        except Exception as exc:  # noqa: BLE001 - the tick itself is written; say what is left
            path, text = None, None
            walk_note = f"The walk record was not updated ({exc}); run `/crav1-build-walk {slug} {branch}` once."
        if text is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            written.append(files[2])
    else:
        walk_note = (f"No walk record names {task}'s branch; record it with "
                     f"`/crav1-build-walk {slug} {task}`.")
    line = f"Ticked {task}: " + ", ".join(written) + "."
    if walk_note:
        line += " " + walk_note
    return {"ok": True, "offer": False, "wrote": True, "state": "done", "task": task, "line": line,
            "written": written, "walk_recorded": bool(branch) and walk_note is None, "walk_note": walk_note}


_GET: str | None = None


def _out(payload: dict) -> int:
    """One JSON object, or with --get one field of it (every subcommand, 1.222.0).

    A failed run prints its whole object even with --get, so the reason shows.
    """
    if _GET and payload.get("ok"):
        value = get_field(payload, _GET)
        sys.stdout.write(("" if value is None else value if isinstance(value, str) else json.dumps(value)) + "\n")
        return 0
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if payload.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
