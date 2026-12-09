#!/usr/bin/env python3
"""One approval gate for every stop (1.219.0): implied, wait, or skip with a reason.

Every place the kit stops the user's work for an approval uses this one
helper: the merge (a spec Constraint that names an approver, or an Approval
needed item on the pull request's tasks), verify, the ready check, and the
build walk's stops. The rules are crav1-docs/reference/gate-skip.md.

    gate_skip.py check  --root <spec folder> --gate <merge|verify|ready|walk>
                        [--task T<n>]... [--pr <n>] [--path <changed path>]...
                        [--code-repo <dir> --from <ref> [--to <ref>]]
                        [--reviewers <a,b | ->] [--approved-by <name>]...
    gate_skip.py record --root <spec folder> --gate <...> --kind <implied|skipped>
                        --reason "<short reason>" --date <YYYY-MM-DD>
                        [--task T<n>]... [--pr <n>] [--who <name>] [--yes]
    gate_skip.py merge-line --root <spec folder> [--task T<n>]... [--pr <n>]
    gate_skip.py classify [--path <changed path>]... [--code-repo <dir> --from <ref> [--to <ref>]]

`check` reads only. A test-only, docs-only or chore-only change is an
implied approval: `record --kind implied` writes it. Any other change gets
one card, **Wait for the approval** or **Skip it, with a reason**. A skip is
recorded with the typed reason; there is never a silent skip. `record` writes
one spec Trace line, only with --yes, and prints the note for the merge line.
An empty reviewer list is never a pass when a spec Constraint names an
approver. Standard library only. One JSON object on stdout.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()


def _approval():
    spec = importlib.util.spec_from_file_location("approval_needed_gate", HERE / "approval_needed.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


an = _approval()

GATES = ("merge", "verify", "ready", "walk")
WHAT = {"merge": "the merge", "verify": "the verify run", "ready": "the build", "walk": "the next step of the walk"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TASK_RE = re.compile(r"^T\d+$")
REASON_MAX = 120


def emit(payload: dict, status: int = 0) -> int:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return status


def refuse(code: str, message: str) -> int:
    return emit({"ok": False, "error": code, "message": message}, 2)


# ---------- classify the change from its paths ----------

DOC_EXT = (".md", ".mdx", ".rst", ".adoc", ".txt")
DOC_NAMES = ("license", "licence", "changelog", "readme", "authors", "notice", "contributing", "security")
CHORE_NAMES = {".gitignore", ".gitattributes", ".editorconfig", ".mailmap", "codeowners", ".prettierrc",
               ".prettierignore", ".eslintignore", ".markdownlint.json", ".markdownlint.yaml", ".dockerignore"}
CHORE_DIRS = (".vscode/", ".idea/", ".github/issue_template/", ".devcontainer/")
CHORE_FILES = (".github/pull_request_template.md", ".github/codeowners", "docs/codeowners")
TEST_DIRS = ("test/", "tests/", "__tests__/", "testdata/", "test-data/", "spec/", "e2e/", "cypress/", "playwright/")
TEST_FILE = re.compile(
    r"(^|/)(test_[^/]+\.py|[^/]+_test\.(py|go|rb|exs?)|conftest\.py|[^/]+\.(test|spec)\.[jt]sx?|"
    r"[^/]+Tests?\.(cs|java|kt|swift)|[^/]+_spec\.rb)$", re.I)


def path_kind(raw: str) -> str:
    """test, docs, chore, or code for one changed path."""
    path = raw.replace("\\", "/").strip()
    while path.startswith("./"):
        path = path[2:]
    low = path.lower()
    name = low.rsplit("/", 1)[-1]
    if not path:
        return "code"
    if low.startswith("docs/specs/") or low.startswith("docs/notes/"):
        return "docs"
    parts = [part + "/" for part in low.split("/")[:-1]]
    if TEST_FILE.search(path) or any(part in TEST_DIRS for part in parts):
        return "test"
    if name in CHORE_NAMES or low in CHORE_FILES or low.startswith(CHORE_DIRS):
        return "chore"
    if low.startswith("docs/") and not low.endswith((".yml", ".yaml", ".json", ".py", ".sh", ".ps1")):
        return "docs"
    if name.endswith(DOC_EXT) or name.split(".")[0] in DOC_NAMES:
        return "docs"
    return "code"


def classify(paths: list[str]) -> dict:
    kinds = {}
    for path in paths:
        if path.strip():
            kinds.setdefault(path_kind(path), []).append(path.strip())
    if not kinds:
        return {"implied": False, "kind": "unknown", "why": "no changed paths were read", "by_kind": {}}
    if "code" in kinds:
        return {"implied": False, "kind": "code", "why": f"{len(kinds['code'])} changed path(s) are code",
                "code": kinds["code"][:10], "by_kind": {k: len(v) for k, v in kinds.items()}}
    names = [k for k in ("test", "docs", "chore") if k in kinds]
    label = f"{names[0]}-only" if len(names) == 1 else " and ".join(names) + " only"
    return {"implied": True, "kind": label, "why": f"every changed path is {' or '.join(names)}",
            "by_kind": {k: len(v) for k, v in kinds.items()}}


def changed_paths(code_repo: str, start: str, end: str) -> list[str] | None:
    proc = subprocess.run(["git", "-C", code_repo, "diff", "--name-only", f"{start}..{end}"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if proc.returncode != 0:
        return None
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def gather_paths(args) -> tuple[list[str] | None, str | None]:
    paths = list(getattr(args, "path", None) or [])
    if getattr(args, "code_repo", None) and getattr(args, "start", None):
        found = changed_paths(args.code_repo, args.start, args.end or "HEAD")
        if found is None:
            return None, f"Could not list the changed paths {args.start}..{args.end or 'HEAD'} in {args.code_repo}."
        paths += found
    return paths, None


# ---------- which approvals this gate needs ----------

def refs_text(tasks: list[str], pr: int | None) -> str:
    refs = list(tasks) + ([f"PR {pr}"] if pr else [])
    return ", ".join(refs)


def needed(spec_text: str, gate: str, tasks: list[str], approved_by: list[str]) -> list[dict]:
    """Approvals this gate waits on and that have no Approved line yet.

    An Approval needed item that holds one of the tasks counts at every gate.
    At the merge, a Constraint that names an approver counts too, unless that
    person has an Approved line or approved the pull request on the host.
    """
    rows = []
    released = an.released_tasks(spec_text)
    for item in an.items(spec_text, None):
        if item["approved"]:
            continue
        hit = [tid for tid in item["tasks"] if tid in tasks and tid not in released]
        if hit:
            rows.append({"who": item.get("who") or "nobody named yet", "what": item["text"], "source": "item", "tasks": hit})
    if gate == "merge":
        approvers = {an._norm_person(name) for name in approved_by}
        for gate_row in an.constraints(spec_text):
            who = gate_row["who"]
            if an._norm_person(who) in approvers:
                continue
            if any(item["approved"] and an.same_person(item.get("approved_who") or item.get("who"), who)
                   for item in an.items(spec_text, None)):
                continue
            if any(an.same_person(row["who"], who) for row in rows):
                continue
            rows.append({"who": who, "what": gate_row["what"], "source": "constraint", "tasks": [],
                         "line": gate_row["line"]})
    return rows


# 1.226.0: a printed text card opens with this line, so it never looks like a card that failed.
TEXT_CARD_LINE = "Questions tool not available: reply yes, or type changes."


def wait_card(gate: str, rows: list[dict]) -> str:
    people = sorted({row["who"] for row in rows})
    who = people[0] if len(people) == 1 else ", ".join(people[:-1]) + " and " + people[-1]
    return "\n".join([
        TEXT_CARD_LINE,
        f"Card: Wait for {who}'s approval before {WHAT[gate]}?",
        f"- **Wait for the approval (Recommended)** (`wait`): nothing changes. {WHAT[gate].capitalize()} waits "
        f"until the yes is recorded with `/crav1-record-approval`. Why: the spec names {who} for this yes.",
        "- **Skip it, with a reason** (`skip`): type a short reason. The kit records it in the spec Trace and on "
        "the merge line, then goes on. Nothing is skipped without a reason.",
    ])


def cmd_check(args) -> int:
    root = Path(args.root)
    spec = root / "spec.md"
    if not spec.is_file():
        return refuse("spec", f"No spec.md in {args.root}.")
    if args.gate not in GATES:
        return refuse("gate", f"--gate is one of {', '.join(GATES)}.")
    bad = [t for t in args.task if not TASK_RE.fullmatch(t)]
    if bad:
        return refuse("task", f"A task is T<n>: {', '.join(bad)}.")
    text = spec.read_bytes().decode("utf-8")
    rows = needed(text, args.gate, args.task, args.approved_by)
    out = {"ok": True, "gate": args.gate, "needed": rows, "tasks": args.task}
    reviewers = None
    if args.reviewers is not None:
        reviewers = [name.strip() for name in args.reviewers.split(",") if name.strip() and name.strip() != "-"]
    constraint_rows = [row for row in rows if row["source"] == "constraint"]
    if reviewers is not None and not reviewers and constraint_rows:
        names = ", ".join(sorted({row["who"] for row in constraint_rows}))
        out["empty_reviewers"] = (f"The pull request has no reviewers, and that is not a pass: the spec's Constraints "
                                  f"name {names} for a yes before {constraint_rows[0]['what']}.")
    if not rows:
        out.update({"result": "none", "line": "No approval holds this step."})
        return emit(out)
    paths, err = gather_paths(args)
    if err:
        return refuse("git", err)
    kind = classify(paths or [])
    out["change"] = kind
    refs = refs_text(args.task, args.pr) or "this change"
    if kind["implied"]:
        reason = f"{kind['kind']} change"
        out.update({
            "result": "implied",
            "line": f"Approval implied: {reason} ({refs})",
            "record": (f"gate_skip.py record --root {args.root} --gate {args.gate} --kind implied --reason \"{reason}\" "
                       + " ".join(f"--task {t}" for t in args.task)
                       + (f" --pr {args.pr}" if args.pr else "") + " --date <YYYY-MM-DD> --yes"),
            "message": "Say the line, then record it with `record ... --yes`; no card is asked.",
        })
        return emit(out)
    out.update({
        "result": "ask",
        "card": wait_card(args.gate, rows),
        "record": (f"gate_skip.py record --root {args.root} --gate {args.gate} --kind skipped --reason \"<the typed reason>\" "
                   + " ".join(f"--task {t}" for t in args.task)
                   + (f" --pr {args.pr}" if args.pr else "") + " --who \"<who skipped>\" --date <YYYY-MM-DD> --yes"),
        "message": "Ask the card. On wait, stop as the step says. On skip, take the typed reason and run record.",
    })
    return emit(out)


# ---------- record ----------

def trace_line(gate: str, kind: str, reason: str, refs: str, who: str | None, date: str) -> str:
    by = f", by {who}" if who and kind == "skipped" else ""
    return f"- Trace: approval gate, {gate} — Approval {kind}: {reason} ({refs}){by}, {date}."


def add_trace(text: str, line: str) -> str:
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    start = next((i for i, row in enumerate(lines) if row.strip().lower() == "## trace"), None)
    if start is None:
        return text.rstrip("\r\n") + f"{nl}{nl}## Trace{nl}{nl}{line}{nl}"
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    if any(lines[j].strip() == line for j in range(start + 1, end)):
        return text
    last = max((j for j in range(start + 1, end) if lines[j].strip()), default=None)
    if last is None:
        lines[start + 1:start + 1] = ["", line]
    else:
        lines.insert(last + 1, line)
    return nl.join(lines) + nl


def cmd_record(args) -> int:
    root = Path(args.root)
    spec = root / "spec.md"
    if not spec.is_file():
        return refuse("spec", f"No spec.md in {args.root}.")
    if args.gate not in GATES:
        return refuse("gate", f"--gate is one of {', '.join(GATES)}.")
    reason = " ".join((args.reason or "").split()).rstrip(".")
    if not reason or reason.startswith("<"):
        return refuse("reason", "A skip needs the user's short reason. Never record a skip without one.")
    if len(reason) > REASON_MAX or "|" in reason or "(" in reason or ")" in reason:
        return refuse("reason", f"Keep the reason short and plain: at most {REASON_MAX} characters, no |, ( or ).")
    if not DATE_RE.fullmatch(args.date or ""):
        return refuse("date", "The date is YYYY-MM-DD.")
    bad = [t for t in args.task if not TASK_RE.fullmatch(t)]
    if bad:
        return refuse("task", f"A task is T<n>: {', '.join(bad)}.")
    refs = refs_text(args.task, args.pr)
    if not refs:
        return refuse("refs", "Name what the gate holds: --task T<n> (repeatable) or --pr <n>.")
    if args.kind == "skipped" and not (args.who or "").strip():
        return refuse("who", "A skip names who skipped it: --who <name>.")
    line = trace_line(args.gate, args.kind, reason, refs, (args.who or "").strip() or None, args.date)
    note = f"Approval {args.kind}: {reason} ({refs})"
    out = {"ok": True, "trace": line, "merge_note": note, "written": False}
    if not args.yes:
        out["message"] = "Planned only. Run again with --yes to write the Trace line."
        return emit(out)
    before = spec.read_bytes().decode("utf-8")
    after = add_trace(before, line)
    if after != before:
        spec.write_bytes(after.encode("utf-8"))
    out["written"] = after != before
    out["line"] = f"{note}. Recorded in the spec Trace."
    return emit(out)


def cmd_merge_line(args) -> int:
    root = Path(args.root)
    spec = root / "spec.md"
    if not spec.is_file():
        return refuse("spec", f"No spec.md in {args.root}.")
    text = spec.read_bytes().decode("utf-8")
    want_pr = f"PR {args.pr}" if args.pr else None
    notes = [note["note"] for note in an.gate_notes(text)
             if set(note["tasks"]) & set(args.task) or (want_pr and want_pr in note["prs"])]
    seen = []
    for note in notes:
        if note not in seen:
            seen.append(note)
    return emit({"ok": True, "notes": seen, "why": "; ".join(seen),
                 "message": "Add `why` after the merge short sha on the `Ready: merged` line, separated by `; `."})


def cmd_classify(args) -> int:
    paths, err = gather_paths(args)
    if err:
        return refuse("git", err)
    return emit({"ok": True, **classify(paths or [])})


def build() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gate_skip.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    def change(p):
        p.add_argument("--path", action="append", default=[], help="a changed path; repeatable")
        p.add_argument("--code-repo", help="the code checkout, to list the changed paths itself")
        p.add_argument("--from", dest="start", help="the first ref of the range")
        p.add_argument("--to", dest="end", help="the last ref; default HEAD")

    c = sub.add_parser("check", help="does an approval hold this step; implied, or the wait-or-skip card")
    c.add_argument("--root", required=True)
    c.add_argument("--gate", required=True, choices=GATES)
    c.add_argument("--task", action="append", default=[])
    c.add_argument("--pr", type=int)
    c.add_argument("--reviewers", help="the pull request's reviewers, comma separated; - for none")
    c.add_argument("--approved-by", action="append", default=[], help="someone who approved on the host")
    change(c)
    r = sub.add_parser("record", help="write the implied approval or the skip and its reason to the spec Trace")
    r.add_argument("--root", required=True)
    r.add_argument("--gate", required=True, choices=GATES)
    r.add_argument("--kind", required=True, choices=("implied", "skipped"))
    r.add_argument("--reason", required=True)
    r.add_argument("--date", required=True)
    r.add_argument("--task", action="append", default=[])
    r.add_argument("--pr", type=int)
    r.add_argument("--who")
    r.add_argument("--yes", action="store_true")
    m = sub.add_parser("merge-line", help="the gate notes for the Ready: merged line")
    m.add_argument("--root", required=True)
    m.add_argument("--task", action="append", default=[])
    m.add_argument("--pr", type=int)
    k = sub.add_parser("classify", help="test-only, docs-only, chore-only or code, from the changed paths")
    change(k)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build().parse_args(argv)
    return {"check": cmd_check, "record": cmd_record, "merge-line": cmd_merge_line,
            "classify": cmd_classify}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
