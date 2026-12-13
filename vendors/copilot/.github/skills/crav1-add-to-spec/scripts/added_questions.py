#!/usr/bin/env python3
"""A `Blocks:` line for every open question this run adds (1.222.0).

An open question with no `Blocks:` line holds the tasks its text names, or
the whole slice, so a question added without one can stop a branch run that
the same input said goes ahead. This script finds the questions this run
added (open, not answered, no `Blocks:` line, not in the committed spec.md)
and builds one card per question; `write` writes the picked line after a yes.

    added_questions.py check --root <spec folder> [--input <file with the input text>] [--base HEAD]
    added_questions.py write --root <spec folder> --question "<first words>" --blocks <none|T2,T4|whole slice> --yes

When the input says the work goes ahead without waiting for the answers
(`go_ahead`), `None` is the recommended option and `default` is
`Blocks: none`. Otherwise a question that names tasks recommends those
tasks, and one that names none is asked with no recommendation. `write`
without --yes writes nothing. Every subcommand takes `--get <field>`.
Standard library only. One JSON object on stdout.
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

GO_AHEAD = re.compile(
    r"(?i)\bwithout waiting\b|\bwon'?t wait\b|\bnot wait(?:ing)?\b|\bdo(?:es)?n'?t wait\b|\bdo(?:es)? not wait\b"
    r"|\bgo(?:es)? ahead\b|\bgoing ahead\b|\bproceed(?:s|ing)?\b|\bcarry on\b|\bkeep building\b|\bin parallel\b"
    r"|\bdo(?:es)?n'?t block\b|\bdo(?:es)? not block\b|\bnot blocking\b|\bnon-blocking\b"
)
TASK = re.compile(r"\bT(\d+)\b")


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def blocks_mod():
    """skill crav1-tasks-ready-to-build scripts/question_blocks.py, the one reader of Blocks lines."""
    path = Path(__file__).resolve().parents[2] / "crav1-tasks-ready-to-build" / "scripts" / "question_blocks.py"
    spec = importlib.util.spec_from_file_location("question_blocks_added", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def go_ahead(text: str) -> bool:
    """True when the input says the work goes ahead without waiting for the answers."""
    return bool(GO_AHEAD.search(text or ""))


def _committed(root: Path, base: str) -> str:
    try:
        done = subprocess.run(["git", "show", f"{base}:./spec.md"], cwd=str(root), capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.decode("utf-8", errors="replace") if done.returncode == 0 else ""


def _short(text: str, limit: int = 80) -> str:
    one = " ".join(str(text or "").split())
    return one if len(one) <= limit else one[:limit].rsplit(" ", 1)[0] + "…"


def card(question: dict, ahead: bool, task_ids: list[str]) -> dict:
    """One card: which tasks wait for this answer. Recommended first; no recommendation when nothing says."""
    named = [t for t in (f"T{n}" for n in TASK.findall(question["text"])) if not task_ids or t in task_ids]
    where = "under the question in spec.md (specs repo, only you until you push)"
    none = {"word": "none", "blocks": "none", "label": "None, the work goes ahead",
            "result": f"writes `Blocks: none` {where}; no task waits for the answer"}
    tasks = {"word": ",".join(named), "blocks": ", ".join(named), "label": f"Hold {', '.join(named)}",
             "result": f"writes `Blocks: {', '.join(named)}` {where}; those tasks wait for the answer"}
    whole = {"word": "whole", "blocks": "whole slice", "label": "Hold the whole slice",
             "result": f"writes `Blocks: whole slice` {where}; every open task waits for the answer"}
    if ahead:
        options = [dict(none, label=none["label"] + " (Recommended)",
                        why="the same input says the work goes ahead without waiting")]
        options += [tasks] if named else []
        options += [whole]
        default = "none"
    elif named:
        options = [dict(tasks, label=tasks["label"] + " (Recommended)", why="the question names them"), none, whole]
        default = ", ".join(named)
    else:
        options = [none, whole]
        default = None
    return {"question": f"Which tasks wait for the answer to: {_short(question['text'])}",
            "options": options, "default": default}


def check(root: Path, input_text: str = "", base: str = "HEAD") -> dict:
    qb = blocks_mod()
    spec = (root / "spec.md").read_text(encoding="utf-8")
    tasks_path = root / "tasks.md"
    task_ids = qb.task_ids_from_tasks(tasks_path.read_text(encoding="utf-8")) if tasks_path.is_file() else []
    old = {q["key"] for q in qb.kept_open(_committed(root, base))}
    ahead = go_ahead(input_text)
    added = [q for q in qb.kept_open(spec, task_ids) if not q["recorded"] and q["key"] not in old]
    cards = [dict(card(q, ahead, task_ids), text=q["text"]) for q in added]
    if not cards:
        line = "No added open question is missing its Blocks: line."
    else:
        n = len(cards)
        line = f"{n} added open question{'s' if n != 1 else ''} need{'s' if n == 1 else ''} a Blocks: line."
        if ahead:
            line += " The input says the work goes ahead, so each defaults to Blocks: none."
    return {"ok": True, "go_ahead": ahead, "questions": [c["text"] for c in cards], "cards": cards, "line": line}


def write(root: Path, question: str, blocks: str, yes: bool) -> dict:
    """Write or replace the one `Blocks:` line under the question that starts with these words."""
    blocks = " ".join(str(blocks or "").split())
    if blocks.lower() in ("whole", "whole slice", "the whole slice"):
        blocks = "whole slice"
    elif blocks.lower() != "none" and not re.fullmatch(r"T\d+(?:\s*,\s*T\d+)*", blocks):
        return {"ok": False, "error": "blocks", "line": "Blocks must be none, whole slice, or task ids such as T2, T4."}
    path = root / "spec.md"
    text = path.read_text(encoding="utf-8")
    ending = "\r\n" if "\r\n" in text else "\n"
    lines = text.replace("\r\n", "\n").split("\n")
    want = " ".join(question.split()).lower()
    inside, hit = False, None
    for i, line in enumerate(lines):
        if line.startswith("## "):
            inside = line.strip().lower() == "## open questions"
            continue
        if inside and line.startswith("- ") and " ".join(line[2:].split()).lower().startswith(want):
            hit = i
            break
    if hit is None:
        return {"ok": False, "error": "question", "line": f"No open question starts with: {_short(question)}"}
    end = hit + 1
    while end < len(lines) and (lines[end].startswith("  ") and lines[end].strip()):
        end += 1
    body = [ln for ln in lines[hit + 1:end] if not re.match(r"^\s+-\s*Blocks:", ln, re.I)]
    new_line = f"  - Blocks: {blocks}"
    lines[hit + 1:end] = body + [new_line]
    new = "\n".join(lines).replace("\n", ending)
    wrote = bool(yes and new != text)
    if wrote:
        path.write_text(new, encoding="utf-8", newline="")
    head = _short(lines[hit][2:], 60)
    return {"ok": True, "wrote": wrote, "blocks": blocks, "question": lines[hit][2:],
            "line": (f"Wrote `Blocks: {blocks}` under \"{head}\" in spec.md." if wrote
                     else f"Preview: `Blocks: {blocks}` under \"{head}\". Add --yes to write it.")}


def _out(payload: dict, get: str | None) -> int:
    if get and payload.get("ok"):
        value = payload.get(get)
        sys.stdout.write(("" if value is None else value if isinstance(value, str) else json.dumps(value)) + "\n")
        return 0
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if payload.get("ok") else 2


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description="Blocks: lines for added open questions")
    sub = parser.add_subparsers(dest="cmd", required=True)
    ck = sub.add_parser("check", help="added open questions with no Blocks: line, and their cards")
    ck.add_argument("--root", required=True, help="the spec folder, docs/specs/<slug>")
    ck.add_argument("--input", help="a file with the input text, to see whether the work goes ahead")
    ck.add_argument("--base", default="HEAD", help="the committed spec to compare with")
    wr = sub.add_parser("write", help="write the Blocks: line under one question")
    wr.add_argument("--root", required=True)
    wr.add_argument("--question", required=True, help="the question's first words")
    wr.add_argument("--blocks", required=True, help="none, whole slice, or T2,T4")
    wr.add_argument("--yes", action="store_true")
    for one in sub.choices.values():
        one.add_argument("--get", help="print only this field of the result, e.g. line")
    args = parser.parse_args(argv)
    root = Path(args.root)
    if not (root / "spec.md").is_file():
        return _out({"ok": False, "error": "root", "line": f"No spec.md in {root.as_posix()}."}, None)
    if args.cmd == "check":
        text = Path(args.input).read_text(encoding="utf-8") if args.input else ""
        return _out(check(root, text, args.base), args.get)
    return _out(write(root, args.question, args.blocks, args.yes), args.get)


if __name__ == "__main__":
    sys.exit(main())
