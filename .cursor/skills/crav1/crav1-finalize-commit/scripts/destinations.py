#!/usr/bin/env python3
"""Where a write or post lands, and who sees it, in the kit's one wording (1.220.0).

  destinations.py line --kind file --target docs/specs/orders-api/plan.md
  destinations.py written --entry file:docs/specs/orders-api/tasks.md --entry comment:71
  destinations.py option --kind file --target tasks.md

`line` prints one phrase, `written` the end-of-run `Written:` line that lists
every place the run wrote, `option` a card label that names the destination
(`Yes, write to tasks.md`). The table is `crav1-docs/reference/write-destinations.md`.
Read-only: it prints text and writes nothing. `--json` prints JSON instead.
"""
from __future__ import annotations

import argparse
import json
import sys

sys.dont_write_bytecode = True


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (AttributeError, OSError, ValueError):
                pass


_utf8_stdout()

ONLY_YOU = "only you"
TEAM = "the team sees it"

# kind -> (sentence for `line`, short place for `written`, label verb for `option`)
KINDS = {
    "chat": ("Shown here only, nothing is written.", "nothing; shown here only", "Show it here only"),
    "file": ("Writes to `{t}` (specs repo, only you until you push).",
             "`{t}` (specs repo, only you until you push)", "Yes, write to {base}"),
    "code-file": ("Writes to `{t}` (code repo, only you until you push).",
                  "`{t}` (code repo, only you until you push)", "Yes, write to {base}"),
    "commit": ("Committed locally on {t} (not pushed, only you).",
               "a local commit on {t} (not pushed, only you)", "Yes, commit locally on {t}"),
    "push": ("Pushed {t} to origin (the team sees it).", "origin/{t} (pushed, the team sees it)", "Yes, push {t} to origin"),
    "pr": ("Opens pull request {t} (the team sees it).", "pull request {t} (opened, the team sees it)",
           "Yes, open pull request {t}"),
    "comment": ("Posts a comment on pull request {t} (the team sees it).",
                "a comment on pull request {t} (the team sees it)", "Yes, post on pull request {t}"),
    "description": ("Updates the description of pull request {t} (the team sees it).",
                    "the description of pull request {t} (the team sees it)",
                    "Yes, update pull request {t}'s description"),
    "thread": ("Changes thread {t} on the pull request (the team sees it).",
               "thread {t} on the pull request (the team sees it)", "Yes, update thread {t}"),
    "work-item": ("Writes to Azure Boards work item {t} (the team sees it).",
                  "Azure Boards work item {t} (the team sees it)", "Yes, write to work item {t}"),
    "git-config": ("Sets {t} in this repo's local git config (only you).",
                   "local git config {t} (only you)", "Yes, set {t} locally"),
    # 1.221.0: /crav1-update-kit writes kit files in the repo and kit 2.0 in your user folder.
    "kit-files": ("Writes {t} kit files in this repo (only you until you commit and push).",
                  "{t} kit files in this repo (not committed, only you)", "Yes, write the {t} kit files"),
    "user-folder": ("Writes to `{t}` (your user folder, only you).",
                    "`{t}` (your user folder, only you)", "Yes, write to {base}"),
}

TEAM_KINDS = {"push", "pr", "comment", "description", "thread", "work-item"}


class UsageError(ValueError):
    pass


def _fill(template: str, target: str) -> str:
    base = target.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] if target else ""
    return template.format(t=target, base=base or target)


def line(kind: str, target: str = "") -> str:
    """One phrase: what changes, where it lands, who sees it."""
    if kind not in KINDS:
        raise UsageError(f"unknown kind {kind!r}; one of {', '.join(sorted(KINDS))}")
    return _fill(KINDS[kind][0], target)


def option(kind: str, target: str = "") -> str:
    """A card label that names the destination, e.g. `Yes, write to tasks.md`."""
    if kind not in KINDS:
        raise UsageError(f"unknown kind {kind!r}")
    return _fill(KINDS[kind][2], target)


def parse_entry(text: str) -> tuple[str, str]:
    kind, _, target = str(text).partition(":")
    kind = kind.strip().lower()
    if kind not in KINDS:
        raise UsageError(f"unknown kind in entry {text!r}")
    if kind != "chat" and not target.strip():
        raise UsageError(f"entry {text!r} needs a target after the colon")
    return kind, target.strip()


def written(entries: list[tuple[str, str]]) -> str:
    """`Written: <place>; <place>.` Every place once, in order; nothing says so."""
    places: list[str] = []
    for kind, target in entries:
        if kind == "chat":
            continue
        place = _fill(KINDS[kind][1], target)
        if place not in places:
            places.append(place)
    if not places:
        return "Written: nothing; shown here only."
    return "Written: " + "; ".join(places) + "."


FILES_SHOWN = 5


def _files(paths: list[str]) -> str:
    shown = ", ".join(f"`{p}`" for p in paths[:FILES_SHOWN])
    more = len(paths) - FILES_SHOWN
    return f"{shown} and {more} more" if more > 0 else shown


def written_by_repo(groups: list[dict], extra: list[tuple[str, str]] | None = None) -> str:
    """`Written:` with one short group per repo, the repo named first (1.224.0).

    Each group is a dict from `run_ending.repo_facts`: `repo`, `branch`,
    `pushed` and `local` file lists. Places git cannot see (`extra`, such as
    a comment on a pull request) follow as one `Elsewhere` group.
    """
    rows = []
    for group in groups or []:
        bits = []
        if group.get("pushed"):
            bits.append(f"{_files(group['pushed'])} on " + _fill(KINDS["push"][1], group.get("branch") or "HEAD"))
        if group.get("local"):
            bits.append(f"{_files(group['local'])} in " + _fill(KINDS["commit"][1], group.get("branch") or "HEAD"))
        if bits:
            rows.append(f"- {group['repo']}: " + "; ".join(bits))
    places = []
    for kind, target in extra or []:
        if kind == "chat":
            continue
        place = _fill(KINDS[kind][1], target)
        if place not in places:
            places.append(place)
    if places:
        rows.append("- Elsewhere: " + "; ".join(places))
    if not rows:
        return "Written: nothing; shown here only."
    return "\n".join(["Written:"] + [row + "." for row in rows])


def uncommitted_by_repo(groups: list[dict]) -> str:
    """`Uncommitted:` with one short group per repo, the repo named first (1.224.0); "" when clean."""
    rows = [f"- {g['repo']}: {_files(g['uncommitted'])} (not committed, only you)."
            for g in groups or [] if g.get("uncommitted")]
    return "\n".join(["Uncommitted:"] + rows) if rows else ""


def audience(entries: list[tuple[str, str]]) -> str:
    """`the team` when any entry reaches the host, else `only you`."""
    return "the team" if any(kind in TEAM_KINDS for kind, _ in entries) else ONLY_YOU


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    one = sub.add_parser("line")
    one.add_argument("--kind", required=True)
    one.add_argument("--target", default="")
    one.add_argument("--json", action="store_true")
    opt = sub.add_parser("option")
    opt.add_argument("--kind", required=True)
    opt.add_argument("--target", default="")
    opt.add_argument("--json", action="store_true")
    many = sub.add_parser("written")
    many.add_argument("--entry", action="append", default=[], help="<kind>:<target>; repeatable")
    many.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "line":
            text = line(args.kind, args.target)
            payload = {"ok": True, "line": text}
        elif args.cmd == "option":
            text = option(args.kind, args.target)
            payload = {"ok": True, "label": text}
        else:
            entries = [parse_entry(item) for item in args.entry]
            text = written(entries)
            payload = {"ok": True, "line": text, "who": audience(entries), "count": len(entries)}
    except UsageError as exc:
        sys.stdout.write(json.dumps({"ok": False, "code": "usage", "line": str(exc)}) + "\n")
        return 2
    if getattr(args, "json", False):
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
