#!/usr/bin/env python3
"""The shared gap-and-fix path (1.218.0). crav1-docs/reference/gap-path.md is the rule.

    gap_path.py check  --root <spec folder> --text "<the gap>" [--file <path>]... [--task T3]
    gap_path.py decide --root <spec folder> --text "<the gap>" --class <class> --why "<one line>"
                       [--task T3] [--size small|spec] [--branch <work branch>] [--spec-added]
    gap_path.py add    --root <spec folder> --size small --title "<task row>" [--title "<second row>"]
                       [--verify "<kind> — <check>"] [--spec-ref "<words>"] [--branch <b>] [--after T3] --yes
    gap_path.py add    --root <spec folder> --size spec --line "<spec line>" --yes

1. Is it real? `check` is read-only: it looks for a task row that already
   covers the gap (word overlap, a named file, a named T#), a spec line that
   says the behavior is intended (Non-goals, Out of scope, or an acceptance
   line), and signs that the cause is outside the kit and the project. It
   suggests one class; the model confirms it with one short judgement:
   `real-gap`, `covered` (with --task), `works-as-designed`, or `not-ours`.
2. Add as work? `decide` turns that class into the one reply. Only
   `real-gap` gets the "Add as work?" card, with a recommended size: a small
   fix (1-2 task rows on the current slice and branch) or a spec change (a
   spec line, then /crav1-plan-from-spec). The recommended option is first.
3. On yes, `add` writes the task rows (or the spec line) itself and returns
   a ready-to-copy Run next with one command. Nobody edits a file by hand.

JSON on stdout. Exit 0 for every answer, including "needs yes"; 2 only for
a usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

CLASSES = ("real-gap", "covered", "works-as-designed", "not-ours")
TASK_ROW = re.compile(r"^\s*- \[(?P<box>[ xX])\] (?P<id>T\d+)\b[:.]?\s*(?P<rest>.*)$")
T_REF = re.compile(r"\bT(\d+)\b")
STOP = frozenset("""
a an and are as at be been but by can do does for from has have if in into is it its not of on or
should so that the their then there these this those to too was were when which while will with
would after before also only more most other some such than them they what where who why how
""".split())
# Signs the cause is outside the kit and the project (a host, the network, a tool).
OUTSIDE = (
    "outage", "rate limit", "rate-limited", "network", "proxy", "vpn", "dns", "certificate", "tls",
    "service unavailable", "status page", "502", "503", "504", "az login", "not logged in",
    "token expired", "antivirus", "disk full", "out of disk", "python was not found", "store alias",
)
# Words that make a gap a behavior change (a spec change) rather than a fix.
SPEC_WORDS = ("should be able", "user can", "users can", "new screen", "new field", "requirement",
              "acceptance", "allow ", "support for", "must also", "add support", "new option", "new report")
FIX_WORDS = ("fails", "failing", "error", "crash", "exception", "wrong", "broken", "bug", "typo",
             "missing check", "regression", "null", "timeout", "does not", "doesn't", "not saved")
NOT_INTENDED = re.compile(r"^#{2,3}\s+(non-goals|out of scope)\b", re.I)


def emit(payload: dict, status: int = 0) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return status


def words(text: str) -> set[str]:
    found = re.findall(r"[a-z0-9][a-z0-9_-]{2,}", (text or "").lower())
    return {w.rstrip("s") if len(w) > 4 else w for w in found if w not in STOP}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def task_rows(tasks_text: str) -> list[dict]:
    rows = []
    for line in (tasks_text or "").splitlines():
        m = TASK_ROW.match(line)
        if m:
            rest = re.sub(r"\((?:verify|spec|after|branch|map|into|PR|live yes)[^)]*\)", "", m.group("rest"), flags=re.I)
            rows.append({"task": f"T{int(m.group('id')[1:])}", "open": m.group("box") == " ",
                         "title": " ".join(rest.split()).strip(" :"), "line": line.strip()})
    return rows


def overlap(gap: set[str], other: set[str]) -> float:
    if not gap or not other:
        return 0.0
    return len(gap & other) / min(len(gap), max(len(other), 1))


def covered_candidates(gap: str, rows: list[dict], files: list[str], named: str | None) -> list[dict]:
    want = words(gap)
    out = []
    names = {Path(f).name.lower() for f in files or [] if f}
    named_ids = {f"T{int(n)}" for n in T_REF.findall(gap)} | ({named} if named else set())
    for row in rows:
        score = overlap(want, words(row["line"]))
        why = []
        if row["task"] in named_ids:
            score, why = max(score, 1.0), ["named"]
        if names and any(name in row["line"].lower() for name in names):
            score, why = max(score, 0.8), why + ["file"]
        if score >= 0.5:
            out.append({"task": row["task"], "open": row["open"], "title": row["title"],
                        "score": round(score, 2), "why": why or ["words"]})
    return sorted(out, key=lambda item: (-item["score"], int(item["task"][1:])))


def as_designed_candidates(gap: str, spec_text: str) -> list[dict]:
    want = words(gap)
    out = []
    section = ""
    for line in (spec_text or "").splitlines():
        if line.startswith("#"):
            section = line.lstrip("#").strip()
            continue
        text = line.strip().lstrip("-*").strip()
        if not text:
            continue
        score = overlap(want, words(text))
        intended = bool(NOT_INTENDED.match(f"## {section}"))
        if score >= 0.6 and (intended or section.lower().startswith("acceptance")):
            out.append({"section": section, "line": text[:200], "score": round(score, 2)})
    return sorted(out, key=lambda item: -item["score"])[:3]


def outside_signals(gap: str) -> list[str]:
    low = (gap or "").lower()
    return [sign for sign in OUTSIDE if sign in low]


def check(root: Path, gap: str, files: list[str], task: str | None) -> dict:
    rows = task_rows(_read(root / "tasks.md"))
    covered = covered_candidates(gap, rows, files, task)
    designed = as_designed_candidates(gap, _read(root / "spec.md"))
    outside = outside_signals(gap)
    if covered:
        suggested, reason = "covered", f"{covered[0]['task']} ({covered[0]['title']}) looks like it covers it"
    elif outside:
        suggested, reason = "not-ours", "it names " + ", ".join(outside[:3])
    elif designed and any(not d["section"].lower().startswith("acceptance") for d in designed):
        top = next(d for d in designed if not d["section"].lower().startswith("acceptance"))
        suggested, reason = "works-as-designed", f"the spec's {top['section']} says: {top['line']}"
    else:
        suggested, reason = "real-gap", "no task covers it and the spec does not rule it out"
    return {
        "ok": True, "gap": gap, "suggested": suggested, "suggested_task": covered[0]["task"] if covered else None,
        "reason": reason, "covered": covered[:3], "as_designed": designed, "outside": outside,
        "judge": ("Confirm one class with one short reason, then run decide: real-gap, covered (with --task), "
                  "works-as-designed, or not-ours. Read only the lines above and the files the gap names."),
        "line": f"Root cause check: {suggested.replace('-', ' ')}, because {reason}.",
    }


def recommend_size(gap: str, files: list[str] | None = None) -> tuple[str, str]:
    low = (gap or "").lower()
    if any(word in low for word in SPEC_WORDS) and not files:
        return "spec", "it changes what the slice promises"
    if files or any(word in low for word in FIX_WORDS):
        return "small", "it fixes behavior the spec already promises"
    return "small", "it fits in one or two tasks"


def _slug(root: Path) -> str:
    return root.resolve().name


def decide(root: Path, gap: str, klass: str, why: str, task: str | None, size: str | None,
           branch: str | None, spec_added: bool) -> dict:
    slug = _slug(root)
    why = " ".join((why or "").split()).rstrip(".")
    if klass == "covered":
        rows = {row["task"]: row for row in task_rows(_read(root / "tasks.md"))}
        row = rows.get(task or "")
        if row is None:
            return {"ok": False, "error": "task", "line": f"--task {task} is not a task in tasks.md."}
        if row["open"]:
            return {"ok": True, "class": klass, "card": None,
                    "line": f"Already covered by {row['task']} ({row['title']}); nothing new to add.",
                    "ending": f"Run next:\n\nBuild {row['task']}, which covers it:\n`/crav1-build-tasks {slug} {row['task']}`\n"}
        return {"ok": True, "class": klass, "card": None,
                "line": f"{row['task']} ({row['title']}) covers it and is ticked; verify will show whether it holds.",
                "ending": f"Run next:\n\nCheck {row['task']} against the spec:\n`/crav1-verify-build-against-spec {slug}`\n"}
    if klass == "works-as-designed":
        return {"ok": True, "class": klass, "card": None, "line": f"Works as designed: {why}. Nothing to add.",
                "ending": "Run next: nothing needed now.\n"}
    if klass == "not-ours":
        return {"ok": True, "class": klass, "card": None,
                "line": f"Not a kit or project issue: {why}. Nothing to add.",
                "ending": "Run next: nothing needed now.\n"}
    picked, because = (size, "you chose it") if size in ("small", "spec") else recommend_size(gap)
    on = f" on {branch}" if branch else ""
    small = f"Add it as a small fix: 1 task row in tasks.md{on}"
    # 1.221.0: labels say the outcome, never a script word such as "plan".
    spec = ("Turn the new spec line into tasks next" if spec_added
            else "Add it as a spec change: one spec line, then its tasks")
    options = [small + " (Recommended)", spec] if picked == "small" else [spec + " (Recommended)", small]
    options.append("Not now, add nothing")
    words_ = ["small-fix", "spec-change"] if picked == "small" else ["spec-change", "small-fix"]
    return {
        "ok": True, "class": "real-gap", "size": picked,
        "line": (f"Real gap: {why}. " if why else "Real gap. ")
        + ("No task covers it, so it creates work." if spec_added else ""),
        "card": {"question": "Add as work?", "options": options, "words": words_ + ["not-now"],
                 "why": f"{'Small fix' if picked == 'small' else 'Spec change'} recommended: {because}."
                        + (" The tasks for a spec line come from /crav1-plan-from-spec." if spec_added else "")},
    }


def next_task_number(tasks_text: str) -> int:
    nums = [int(n) for n in re.findall(r"^\s*- \[[ xX]\] T(\d+)\b", tasks_text or "", re.M)]
    return (max(nums) + 1) if nums else 1


def add_rows(root: Path, titles: list[str], verify: str | None, spec_ref: str | None, branch: str | None,
             after: str | None) -> tuple[str, list[str]]:
    path = root / "tasks.md"
    text = _read(path) or "# Tasks\n"
    n = next_task_number(text)
    made, lines = [], []
    previous = after
    for title in titles[:2]:
        title = " ".join(title.split()).rstrip(".")
        parts = [f"- [ ] T{n}: {title}", f"(verify: {verify or 'test — a test that shows the fix'})"]
        if spec_ref:
            parts.append(f"(spec: {spec_ref})")
        if previous:
            parts.append(f"(after: {previous})")
        if branch:
            parts.append(f"(branch: {branch})")
        lines.append(" ".join(parts))
        made.append(f"T{n}")
        previous = f"T{n}"
        n += 1
    new = text.rstrip("\n") + "\n" + "\n".join(lines) + "\n"
    return new, made


def add_spec_line(root: Path, line: str) -> str:
    text = _read(root / "spec.md")
    item = "- [ ] " + " ".join(line.split()).lstrip("-[] ").rstrip()
    m = re.search(r"(?m)^## Acceptance[^\n]*\n", text)
    if not m:
        return text.rstrip("\n") + "\n\n## Acceptance criteria\n\n" + item + "\n"
    nxt = re.search(r"(?m)^## ", text[m.end():])
    end = m.end() + nxt.start() if nxt else len(text)
    body = text[m.end():end].rstrip("\n")
    return text[:m.end()] + body + "\n" + item + "\n" + ("\n" + text[end:] if nxt else "")


def add(root: Path, size: str, titles: list[str], line: str | None, verify: str | None, spec_ref: str | None,
        branch: str | None, after: str | None, yes: bool) -> dict:
    slug = _slug(root)
    if size == "small":
        if not titles:
            return {"ok": False, "error": "title", "line": "add --size small needs --title (one or two)."}
        new, made = add_rows(root, titles, verify, spec_ref, branch, after)
        if not yes:
            return {"ok": True, "needs_yes": True, "wrote": False, "rows": made,
                    "line": f"Would add {', '.join(made)} to tasks.md. Add --yes after the user's yes."}
        (root / "tasks.md").write_text(new, encoding="utf-8")
        first = made[0]
        return {"ok": True, "wrote": True, "rows": made, "file": f"docs/specs/{slug}/tasks.md",
                "line": f"Added {' and '.join(made)} to docs/specs/{slug}/tasks.md.",
                "ending": f"Run next:\n\nBuild the fix:\n`/crav1-build-tasks {slug} {first}`\n"}
    if size == "spec":
        if not line:
            return {"ok": False, "error": "line", "line": "add --size spec needs --line."}
        new = add_spec_line(root, line)
        if not yes:
            return {"ok": True, "needs_yes": True, "wrote": False,
                    "line": "Would add one acceptance line to spec.md. Add --yes after the user's yes."}
        (root / "spec.md").write_text(new, encoding="utf-8")
        return {"ok": True, "wrote": True, "file": f"docs/specs/{slug}/spec.md",
                "line": f"Added the acceptance line to docs/specs/{slug}/spec.md. No task covers it yet.",
                "ending": f"Run next:\n\nPlan the new acceptance line into tasks:\n`/crav1-plan-from-spec {slug}`\n"}
    return {"ok": False, "error": "size", "line": "--size is small or spec."}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="read-only root-cause check")
    c.add_argument("--root", required=True)
    c.add_argument("--text", required=True)
    c.add_argument("--file", action="append", default=[])
    c.add_argument("--task")
    d = sub.add_parser("decide", help="the reply for a confirmed class")
    d.add_argument("--root", required=True)
    d.add_argument("--text", required=True)
    d.add_argument("--class", dest="klass", required=True, choices=CLASSES)
    d.add_argument("--why", default="")
    d.add_argument("--task")
    d.add_argument("--size", choices=("small", "spec"))
    d.add_argument("--branch")
    d.add_argument("--spec-added", action="store_true", help="the gap is a spec line add-to-spec just wrote")
    a = sub.add_parser("add", help="write the rows or the spec line after yes")
    a.add_argument("--root", required=True)
    a.add_argument("--size", required=True, choices=("small", "spec"))
    a.add_argument("--title", action="append", default=[])
    a.add_argument("--line")
    a.add_argument("--verify")
    a.add_argument("--spec-ref")
    a.add_argument("--branch")
    a.add_argument("--after")
    a.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        return emit({"ok": False, "error": "root", "line": f"no spec folder {root}"}, 2)
    if args.cmd == "check":
        return emit(check(root, args.text, args.file, args.task))
    if args.cmd == "decide":
        task = f"T{int(args.task.lstrip('Tt'))}" if args.task and args.task.lstrip("Tt").isdigit() else args.task
        return emit(decide(root, args.text, args.klass, args.why, task, args.size, args.branch, args.spec_added))
    return emit(add(root, args.size, args.title, args.line, args.verify, args.spec_ref, args.branch,
                    args.after, args.yes))


if __name__ == "__main__":
    sys.exit(main())
