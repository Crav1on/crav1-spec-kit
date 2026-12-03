#!/usr/bin/env python3
"""Change one Point's tags in a PR note's record (1.193.0), in place, only with --yes.

    pr_points.py answered --note <PR note> (--thread <id> | --number <n>) --date <YYYY-MM-DD> [--yes]
    pr_points.py in-spec  --note <PR note> (--thread <id> | --number <n>) --slug <slug> --date <YYYY-MM-DD> [--yes]
    pr_points.py follow-up --note <PR note> (--thread <id> | --number <n>) [--changes-code] [--yes]
    pr_points.py pending  --root <specs repo or docs/specs/<slug>> --slug <slug>

`follow-up` (1.220.0) sets the Point's status to `follow-up`; with
`--changes-code` it also tags it `to spec`, so the spec and plan take it in
(`/crav1-add-to-spec pr<n> candidates`). `pending` is read-only: the spec's
PR notes (front matter `used_by` names the slug, or the spec names `PR <n>`)
and their follow-up Points not yet `in spec <slug>`, with one warning line.

`answered` sets `answered <date>` and narrows an older `in spec <slug>` tag to
`in spec <slug> (question)`, so the Point is a candidate again. `in-spec`
writes `in spec <slug> <date>` after a Point is taken into a spec. Which
Points are candidates is decided only by `pr_common.py candidates` in
crav1-open-pr (shared with /crav1-pr-status); this script reuses its parser.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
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


def _pr_common():
    path = Path(__file__).resolve().parent.parent.parent / "crav1-open-pr" / "scripts" / "pr_common.py"
    spec = importlib.util.spec_from_file_location("pr_common_points", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pc = _pr_common()


def emit(payload: dict, status: int = 0) -> int:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return status


def rewrite(note: str, args, fn) -> int:
    path = Path(note)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    hits, n = [], 0
    for i, line in enumerate(lines):
        point = pc.parse_point(line)
        if not point:
            continue
        n += 1
        if (args.thread and f"thread {args.thread}" in point["tags"]) or (args.number and n == args.number):
            hits.append(i)
    if len(hits) != 1:
        return emit({"status": "refused", "reason": f"{len(hits)} Points match; name one by --thread or --number"}, 2)
    i = hits[0]
    eol = "\n" if lines[i].endswith("\n") else ""
    new = fn(lines[i]) + eol
    out = {"status": "written" if args.yes else "planned", "old": lines[i].rstrip("\n"), "new": new.rstrip("\n")}
    if not args.yes:
        out["line"] = "Planned only. Run again with --yes to change this one line in place."
    elif new != lines[i]:
        lines[i] = new
        path.write_text("".join(lines), encoding="utf-8")
    return emit(out)


_PR_NOTE_FILE = re.compile(r"-pr-.+-(\d+)\.md$")


def _repo_root(start: Path) -> Path:
    here = start.resolve()
    for cand in [here, *here.parents]:
        if (cand / "docs" / "notes").is_dir() or (cand / ".git").exists():
            return cand
    return here


def _used_by(text: str) -> list[str]:
    head = text.split("\n---", 2)
    front = head[1] if text.startswith("---") and len(head) > 1 else ""
    match = re.search(r"^used_by:\s*(.*)$", front, re.M)
    if not match:
        return []
    return [item.strip().strip("[]'\" ") for item in re.split(r"[,\s]+", match.group(1)) if item.strip().strip("[]'\" ")]


def pending(root: Path, slug: str) -> dict:
    """The spec's PR notes and their follow-up Points not yet in this spec (1.220.0). Read-only."""
    repo = _repo_root(root if root.is_dir() else root.parent)
    spec = repo / "docs" / "specs" / slug / "spec.md"
    spec_text = spec.read_text(encoding="utf-8") if spec.is_file() else ""
    named = {int(n) for n in re.findall(r"\(PR\s*#?(\d+)\s*[,)]", spec_text)}
    notes = []
    for path in sorted((repo / "docs" / "notes").glob("**/*-pr-*.md")):
        match = _PR_NOTE_FILE.search(path.name)
        if not match:
            continue
        text = path.read_text(encoding="utf-8")
        if slug not in _used_by(text) and int(match.group(1)) not in named:
            continue
        points = pc.pending_follow_ups(text, slug)
        if points:
            notes.append({"pr": int(match.group(1)), "note": path.relative_to(repo).as_posix(), "points": points})
    count = sum(len(n["points"]) for n in notes)
    out = {"slug": slug, "notes": notes, "count": count, "line": None, "commands": []}
    if count:
        prs = [n["pr"] for n in notes]
        named_prs = ", ".join(f"pull request {n}" for n in prs[:-1]) + (" and " if len(prs) > 1 else "") + f"pull request {prs[-1]}"
        out["commands"] = [f"/crav1-add-to-spec pr{n} candidates" for n in prs]
        out["line"] = (f"Warning: the notes for {named_prs} hold {count} follow-up point{'s' if count != 1 else ''} "
                       f"not yet in this spec. Take {'them' if count != 1 else 'it'} in with "
                       f"`{out['commands'][0]}`" + (" (one command per pull request)." if len(prs) > 1 else "."))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    an = sub.add_parser("answered")
    an.add_argument("--note", required=True)
    an.add_argument("--thread")
    an.add_argument("--number", type=int)
    an.add_argument("--date", required=True)
    an.add_argument("--yes", action="store_true")
    ins = sub.add_parser("in-spec")
    ins.add_argument("--note", required=True)
    ins.add_argument("--thread")
    ins.add_argument("--number", type=int)
    ins.add_argument("--slug", required=True)
    ins.add_argument("--date", required=True)
    ins.add_argument("--yes", action="store_true")
    fu = sub.add_parser("follow-up")
    fu.add_argument("--note", required=True)
    fu.add_argument("--thread")
    fu.add_argument("--number", type=int)
    fu.add_argument("--changes-code", action="store_true", help="the fix changes code: also tag `to spec`")
    fu.add_argument("--yes", action="store_true")
    pe = sub.add_parser("pending")
    pe.add_argument("--root", required=True, help="the specs repo, or the spec folder")
    pe.add_argument("--slug", required=True)
    args = parser.parse_args(argv)
    if args.cmd == "pending":
        return emit(pending(Path(args.root), args.slug))
    if not args.thread and not args.number:
        return emit({"status": "refused", "reason": "name the Point by --thread or --number"}, 2)
    if args.cmd == "answered":
        return rewrite(args.note, args, lambda line: pc.mark_answered(line, args.date))
    if args.cmd == "follow-up":
        return rewrite(args.note, args, lambda line: pc.mark_follow_up(line, args.changes_code))
    return rewrite(args.note, args, lambda line: pc.mark_in_spec(line, args.slug, args.date))


if __name__ == "__main__":
    sys.exit(main())
