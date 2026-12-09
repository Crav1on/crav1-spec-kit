#!/usr/bin/env python3
"""Write at the source (1.219.0): the spec lines a finished piece of work earned.

After a work commit (/crav1-finalize-commit) or a merge (/crav1-merge-pr) the
kit offers one card, `Add these N lines to the spec?`, instead of leaving the
lines for the sweep. This script collects the candidate lines from what the
work touched; the model only words the `<...>` parts. Nothing is asked when
there are no lines. The same card shape covers new review threads as Points
in a PR note (merge-pr, pr-status), and `to spec` Points (pr-status).

    spec_lines.py collect --root <spec folder> --repo <name> --branch <branch> --sha <sha>
                          --date <YYYY-MM-DD> [--path <changed path>]...
                          [--code-repo <dir> --from <ref> [--to <ref>]]
                          [--source "<what the work was>"] [--protect <branch>]...
    spec_lines.py card    --root <spec folder> --line "<where>=<line>"...
    spec_lines.py write   --root <spec folder> --line "<where>=<line>"... --yes

    spec_lines.py points-new   --note <PR note> --threads <json file> --date <YYYY-MM-DD> --by <skill> [--yes]
    spec_lines.py points-spec  --note <PR note> --root <spec folder> --slug <slug> --date <YYYY-MM-DD>
                               [--where <n>=<heading>]... [--pick 1,3] [--yes]

`<where>` is a spec heading (`In the code`, `Trace`, `Match`, or any other)
or `Synced at` for the stamp before the first heading. `write`,
`points-new --yes` and `points-spec --yes` are the only writes, each after
the card's yes. Standard library only. One JSON object on stdout.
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
SKILLS = HERE.parent.parent


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()


def _load(skill: str, name: str, alias: str):
    path = SKILLS / skill / "scripts" / name
    spec = importlib.util.spec_from_file_location(alias, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pc = _load("crav1-open-pr", "pr_common.py", "pr_common_spec_lines")


def _sweep():
    # One owner for the Synced at stamp: the sweep's synced_entry_update.
    return _load("crav1-update-specs-from-changes-and-prs", "sweep_progress.py", "sweep_progress_spec_lines")


def emit(payload: dict, status: int = 0) -> int:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return status


def refuse(code: str, message: str, status: int = 2) -> int:
    return emit({"ok": False, "error": code, "message": message}, status)


SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PLACEHOLDER = re.compile(r"<(?:what|why|the |words)[^>]*>", re.I)
SYNCED_WHERE = {"synced at", "before the first heading", "preamble"}
# Paths that are the spec repo's own records or kit files: never In the code.
NOT_CODE = ("docs/specs/", "docs/notes/", "docs/sources/", "docs/system/", ".cursor/", ".claude/",
            ".codex/", ".github/copilot", ".grok/", "agent-tools/")
MAX_CODE_LINES = 8


# ---------- spec text helpers ----------

def _nl(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def section_lines(text: str, heading: str) -> list[str] | None:
    """The lines under `## <heading>`, or None when the heading is missing."""
    lines = text.splitlines()
    want = heading.strip().lower()
    start = next((i for i, line in enumerate(lines) if line.startswith("## ") and line[3:].strip().lower() == want), None)
    if start is None:
        return None
    out = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        out.append(line)
    return out


def add_to_section(text: str, heading: str, line: str) -> str:
    """Add one line under `## <heading>`, in sorted place among the bullets there.

    A missing heading is added at the end. An identical line is not added twice.
    """
    nl = _nl(text)
    lines = text.splitlines()
    want = heading.strip().lower()
    start = next((i for i, row in enumerate(lines) if row.startswith("## ") and row[3:].strip().lower() == want), None)
    if start is None:
        body = text.rstrip("\r\n")
        return f"{body}{nl}{nl}## {heading.strip()}{nl}{nl}{line}{nl}"
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    if any(lines[j].strip() == line.strip() for j in range(start + 1, end)):
        return text
    bullets = [j for j in range(start + 1, end) if lines[j].startswith("- ")]
    # An empty "- " placeholder bullet is replaced, not kept beside the new line.
    empty = [j for j in bullets if not lines[j][2:].strip()]
    if empty:
        lines[empty[0]] = line
        return nl.join(lines) + nl
    if bullets:
        at = bullets[-1] + 1
        while at < end and lines[at].startswith("  "):
            at += 1
        # Trace is one line per pass, in the order the passes ran: always last.
        if want != "trace":
            for j in bullets:
                if lines[j].casefold() > line.casefold():
                    at = j
                    break
    else:
        last = max((j for j in range(start + 1, end) if lines[j].strip()), default=start)
        at = last + 1
        lines.insert(at, "")
        at += 1
    lines.insert(at, line)
    out = nl.join(lines)
    return out + nl


def synced_entries(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.startswith("Synced at: ")]


# ---------- collect ----------

def changed_paths(code_repo: str, start: str, end: str) -> list[str] | None:
    proc = subprocess.run(["git", "-C", code_repo, "diff", "--name-only", f"{start}..{end}"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if proc.returncode != 0:
        return None
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def code_areas(paths: list[str]) -> list[dict]:
    """One area per folder the work touched; a top-level file is its own area."""
    areas: dict[str, list[str]] = {}
    for raw in paths:
        path = raw.replace("\\", "/").strip()
        while path.startswith("./"):
            path = path[2:]
        if not path or path.startswith(NOT_CODE) or path.endswith(".md") and path.startswith("docs/"):
            continue
        folder = path.rsplit("/", 1)[0] + "/" if "/" in path else path
        areas.setdefault(folder, []).append(path)
    return [{"area": area, "paths": sorted(set(found))} for area, found in sorted(areas.items())]


def unnamed(section: list[str] | None, areas: list[dict]) -> list[str]:
    """What still needs an In the code line: a whole folder, or only its new files.

    A folder the section already names needs nothing. A folder where some
    files are named gets one line per file that is not.
    """
    text = "\n".join(section or [])

    def named(path: str) -> bool:
        # A whole path token: `src/orders/` is not named by `src/orders/api.py`.
        return re.search(rf"(?<![\w./-]){re.escape(path)}(?![\w.-])", text) is not None

    out = []
    for area in areas:
        if named(area["area"]):
            continue
        missing = [path for path in area["paths"] if not named(path)]
        if not missing:
            continue
        if len(missing) == len(area["paths"]) and area["area"].endswith("/"):
            out.append(area["area"])
        else:
            out.extend(missing)
    return out


def collect(root: Path, repo: str, branch: str, sha: str, date: str, paths: list[str],
            source: str | None = None, protect: list[str] | None = None) -> list[dict]:
    spec = root / "spec.md"
    text = spec.read_bytes().decode("utf-8")
    out: list[dict] = []
    in_code = section_lines(text, "In the code")
    areas = code_areas(paths)
    names = unnamed(in_code, areas)
    for name in names[:MAX_CODE_LINES]:
        covered = [path for area in areas for path in area["paths"] if path == name or path.startswith(name)]
        out.append({"where": "In the code", "line": f"- `{name}`: <what this code does now>",
                    "words": True, "paths": covered})
    synced = f"Synced at: {repo} {branch}@{sha[:7]}, {date}"
    prefix = f"Synced at: {repo} {branch}@{sha[:7]}"
    if not any(entry.startswith(prefix) for entry in synced_entries(text)):
        out.append({"where": "Synced at", "line": synced, "words": False})
    if not pc.is_base_branch(branch, protect):
        _after, status = pc.match_branch_update(text, branch, repo, None, protect)
        if status == "added":
            out.append({"where": "Match", "line": f"- Branch: {repo} {branch}", "words": False})
    if out and section_lines(text, "Trace") is not None and names:
        what = source or f"{branch}@{sha[:7]}"
        out.append({"where": "Trace",
                    "line": f"- Trace: {what} — This pass marked new: <what the work added>. "
                            "Already there: none. Inferred: none written.",
                    "words": True})
    return out


def shown(root: Path) -> str:
    text = str(root / "spec.md").replace("\\", "/")
    at = text.rfind("docs/specs/")
    return text[at:] if at >= 0 else text


def count_words(count: int, noun: str) -> str:
    """`this line` for one, `these 3 lines` for more (the noun is given singular or plural)."""
    if count == 1:
        return f"this {noun}"
    return f"these {count} {noun}"


# 1.226.0: a printed text card opens with this line, so it never looks like a card that failed.
TEXT_CARD_LINE = "Questions tool not available: reply yes, or type changes."


def card_text(spec: str, lines: list[tuple[str, str]]) -> str:
    count = len(lines)
    noun = "line" if count == 1 else "lines"
    return "\n".join([
        TEXT_CARD_LINE,
        f"Card: Add {count_words(count, noun)} to the spec?",
        f"- **Yes, write {'it' if count == 1 else 'them'} (Recommended)** (`yes`): the kit writes the {count} {noun} "
        f"above into `{spec}`. Why: they record what this work changed, where it happened.",
        "- **Change something** (`change`): type what to change, for example `drop the Trace line`; "
        "the lines and this card come back.",
        "- **Not now** (`not-now`): nothing is written. The sweep can still add them later.",
    ])


def lines_block(spec: str, lines: list[tuple[str, str]]) -> str:
    out = [f"Planned lines for `{spec}`:"]
    current = None
    for where, line in lines:
        if where != current:
            if current is not None:
                out.append("```")
            out += ["", "Before the first heading:" if where == "Synced at" else f"Under `## {where}`:", "```text"]
            current = where
        out.append(line)
    out.append("```")
    return "\n".join(out)


def parse_lines(raw: list[str]) -> tuple[list[tuple[str, str]] | None, str | None]:
    found = []
    for entry in raw or []:
        where, sep, line = entry.partition("=")
        where = where.strip().lstrip("#").strip()
        line = line.rstrip()
        if not sep or not where or not line.strip():
            return None, "Each --line is <where>=<line>, for example \"In the code=- `src/orders/`: the notes field\"."
        if "\n" in line or "\r" in line:
            return None, "One spec line per --line."
        if PLACEHOLDER.search(line):
            return None, f"Word the <...> part first: {line}"
        key = "Synced at" if where.lower() in SYNCED_WHERE else where
        found.append((key, line))
    return found, None


def cmd_collect(args) -> int:
    root = Path(args.root)
    if not (root / "spec.md").is_file():
        return refuse("spec", f"No spec.md in {args.root}.")
    if not SHA_RE.fullmatch(args.sha or ""):
        return refuse("sha", "The sha is hex, at least 7 characters.")
    if not DATE_RE.fullmatch(args.date or ""):
        return refuse("date", "The date is YYYY-MM-DD.")
    paths = list(args.path or [])
    if args.code_repo and args.start:
        found = changed_paths(args.code_repo, args.start, args.end or "HEAD")
        if found is None:
            return refuse("git", f"Could not list the changed paths {args.start}..{args.end or 'HEAD'} in {args.code_repo}.")
        paths += found
    lines = collect(root, args.repo, args.branch, args.sha, args.date, paths, args.source, args.protect)
    spec = shown(root)
    out = {"ok": True, "spec": spec, "count": len(lines), "lines": lines, "ask": bool(lines)}
    if not lines:
        out["say"] = ""
        out["message"] = "No new spec lines from this work. Ask nothing and say nothing."
        return emit(out)
    out["next"] = ("Word each <...> part in a few plain words from the diff, then run `card` with every line "
                   "as --line \"<where>=<line>\". Never ask the card before its lines are printed.")
    return emit(out)


def cmd_card(args) -> int:
    root = Path(args.root)
    if not (root / "spec.md").is_file():
        return refuse("spec", f"No spec.md in {args.root}.")
    lines, err = parse_lines(args.line)
    if err:
        return refuse("line", err)
    if not lines:
        return emit({"ok": True, "count": 0, "ask": False, "message": "No lines: ask nothing."})
    spec = shown(root)
    block, card = lines_block(spec, lines), card_text(spec, lines)
    return emit({"ok": True, "count": len(lines), "ask": True, "spec": spec, "card": card,
                 "text": block + "\n\n" + card})


def apply_lines(text: str, lines: list[tuple[str, str]]) -> str:
    sweep = None
    for where, line in lines:
        if where == "Synced at":
            m = re.match(r"^Synced at: (\S+) (\S+)@([0-9a-f]{7,40}), (\d{4}-\d{2}-\d{2})$", line)
            if not m:
                raise ValueError(f"A Synced at line is `Synced at: <repo> <branch>@<short sha>, <date>`: {line}")
            sweep = sweep or _sweep()
            text = sweep.synced_entry_update(text, m.group(1), m.group(2), m.group(3), m.group(4))
        elif where.lower() == "match":
            m = re.match(r"^-?\s*Branch: (?:(\S+) )?(\S+)(?: \(PR (\d+)\))?$", line.strip())
            if not m:
                raise ValueError(f"A Match line is `- Branch: <repo> <branch>`: {line}")
            text, _status = pc.match_branch_update(text, m.group(2), m.group(1), int(m.group(3)) if m.group(3) else None)
        else:
            text = add_to_section(text, where, line)
    return text


def cmd_write(args) -> int:
    root = Path(args.root)
    spec = root / "spec.md"
    if not spec.is_file():
        return refuse("spec", f"No spec.md in {args.root}.")
    lines, err = parse_lines(args.line)
    if err:
        return refuse("line", err)
    if not lines:
        return emit({"ok": True, "written": False, "count": 0, "message": "No lines; nothing written."})
    if not args.yes:
        return emit({"ok": False, "needs_yes": True, "written": False,
                     "message": "Planned only. Ask the card first; run again with --yes after its yes."})
    before = spec.read_bytes().decode("utf-8")
    try:
        after = apply_lines(before, lines)
    except ValueError as exc:
        return refuse("line", str(exc))
    if after != before:
        spec.write_bytes(after.encode("utf-8"))
    count = len(lines)
    return emit({"ok": True, "written": after != before, "count": count, "spec": shown(root),
                 "line": f"Wrote {count} line{'s' if count != 1 else ''} to {shown(root)}."})


# ---------- review threads as Points (merge-pr, pr-status) ----------

def thread_ids(note_text: str) -> set[str]:
    found = set()
    for line in note_text.splitlines():
        point = pc.parse_point(line)
        if not point:
            continue
        for tag in point["tags"]:
            m = re.match(r"^thread (\S+)$", tag)
            if m:
                found.add(m.group(1))
    return found


def _clean(value: str) -> str:
    return " ".join(str(value or "").replace("|", "/").split())


def new_points(note_text: str, threads: list[dict], date: str, by: str) -> list[str]:
    """One `open` Point per review thread that has no Point yet."""
    have = thread_ids(note_text)
    out = []
    for thread in threads:
        ident = str(thread.get("id") or "").strip()
        text = _clean(thread.get("text") or "")
        if not ident or ident in have or not text or thread.get("system"):
            continue
        anchor = _clean(thread.get("anchor") or "general") or "general"
        owner = _clean(thread.get("author") or "unknown") or "unknown"
        status = thread.get("host_status")
        tags = [f"thread {ident}", f"from {by} {date}"] + ([f"host {_clean(status)}"] if status else [])
        out.append(pc.point_line({"anchor": anchor, "status": "open", "owner": owner, "tags": tags, "text": text}))
        have.add(ident)
    return out


def insert_points(note_text: str, points: list[str]) -> str:
    """New Points in sorted place (anchor, then text) inside `## PR record`; the section is added when missing."""
    nl = _nl(note_text)
    lines = note_text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == "## PR record"), None)
    if start is None:
        body = note_text.rstrip("\r\n")
        return f"{body}{nl}{nl}## PR record{nl}{nl}" + nl.join(sorted(points, key=str.casefold)) + nl
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    for point in sorted(points, key=str.casefold):
        rows = [j for j in range(start + 1, end) if pc.parse_point(lines[j])]
        if rows:
            at = rows[-1] + 1
            for j in rows:
                if lines[j].casefold() > point.casefold():
                    at = j
                    break
        else:
            # Points come after Order lines and before Read, Ready and State.
            later = [j for j in range(start + 1, end) if re.match(r"^- (Read|Ready|State):", lines[j])]
            at = later[0] if later else max((j for j in range(start + 1, end) if lines[j].strip()), default=start) + 1
        lines.insert(at, point)
        end += 1
    return nl.join(lines) + nl


def points_card(count: int, where: str) -> str:
    noun = "thread" if count == 1 else "threads"
    return "\n".join([
        TEXT_CARD_LINE,
        f"Card: Add {count_words(count, 'review ' + noun)} to the PR record?",
        f"- **Yes, write {'it' if count == 1 else 'them'} (Recommended)** (`yes`): the kit adds {count} open "
        f"Point{'s' if count != 1 else ''} to `{where}`. Why: the record then has every thread now, not after the next sweep.",
        "- **Not now** (`not-now`): nothing is written. The sweep can still add them later.",
    ])


def cmd_points_new(args) -> int:
    note = Path(args.note)
    if not note.is_file():
        return refuse("note", f"No PR note at {args.note}.")
    try:
        threads = json.loads(Path(args.threads).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return refuse("threads", f"Could not read the threads JSON: {exc}")
    if isinstance(threads, dict):
        threads = threads.get("threads") or []
    text = note.read_bytes().decode("utf-8")
    points = new_points(text, threads, args.date, args.by)
    where = str(note).replace("\\", "/")
    at = where.rfind("docs/notes/")
    where = where[at:] if at >= 0 else note.name
    if not points:
        return emit({"ok": True, "count": 0, "ask": False, "message": "Every thread already has a Point. Ask nothing."})
    out = {"ok": True, "count": len(points), "ask": True, "points": points,
           "text": "New review threads:\n```text\n" + "\n".join(points) + "\n```\n\n" + points_card(len(points), where)}
    if not args.yes:
        out["written"] = False
        return emit(out)
    note.write_bytes(insert_points(text, points).encode("utf-8"))
    out.update({"written": True, "ask": False,
                "line": f"Added {len(points)} Point{'s' if len(points) != 1 else ''} to {where}."})
    out.pop("text")
    return emit(out)


# ---------- to spec Points (pr-status) ----------

def _pr_of(note: Path, text: str) -> str:
    m = re.search(r"-pr-.+-(\d+)\.md$", note.name)
    if m:
        return m.group(1)
    m = re.search(r"^source: PR (\d+)", text, re.M)
    return m.group(1) if m else "?"


def cmd_points_spec(args) -> int:
    note = Path(args.note)
    root = Path(args.root)
    spec = root / "spec.md"
    if not note.is_file():
        return refuse("note", f"No PR note at {args.note}.")
    if not spec.is_file():
        return refuse("spec", f"No spec.md in {args.root}.")
    if not DATE_RE.fullmatch(args.date or ""):
        return refuse("date", "The date is YYYY-MM-DD.")
    note_text = note.read_bytes().decode("utf-8")
    pick = {int(x) for x in args.pick.split(",") if x.strip()} if args.pick else None
    points = [p for p in pc.record_candidates_of(note_text)
              if p["candidate"] and "to spec" in p["tags"] and (pick is None or p["number"] in pick)]
    if not points:
        return emit({"ok": True, "count": 0, "ask": False, "message": "No to spec Points are open. Ask nothing."})
    where_of: dict[int, str] = {}
    for entry in args.where or []:
        number, sep, heading = entry.partition("=")
        if not sep or not number.strip().isdigit() or not heading.strip():
            return refuse("where", "Each --where is <point number>=<spec heading>, for example 2=Acceptance criteria.")
        where_of[int(number)] = heading.strip().lstrip("#").strip()
    pr = _pr_of(note, note_text)
    missing = [p["number"] for p in points if p["number"] not in where_of]
    lines = [(where_of.get(p["number"], "<heading>"),
              f"- **New:** \"{p['text']}\" (From PR {pr} record, {args.date}.)") for p in points]
    shown_spec = shown(root)
    count = len(points)
    noun = "point" if count == 1 else "points"
    card = "\n".join([
        TEXT_CARD_LINE,
        f"Card: Add {count_words(count, noun)} to the spec?",
        f"- **Yes, write {'it' if count == 1 else 'them'} (Recommended)** (`yes`): the kit writes the {count} "
        f"{'line' if count == 1 else 'lines'} above into `{shown_spec}` and marks each Point `in spec {args.slug}`. "
        "Why: the review settled them.",
        "- **Change something** (`change`): type what to change, for example `leave out point 2`; the card comes back.",
        "- **Not now** (`not-now`): nothing is written. `/crav1-add-to-spec pr" + pr + " candidates` can take them later.",
    ])
    out = {"ok": True, "count": count, "ask": True, "points": [p["number"] for p in points], "spec": shown_spec}
    if missing:
        out.update({"ask": False, "needs_where": missing,
                    "message": "Name the spec heading for each Point with --where <n>=<heading>, then run again."})
        return emit(out)
    out["text"] = lines_block(shown_spec, lines) + "\n\n" + card
    if not args.yes:
        out["written"] = False
        return emit(out)
    text = spec.read_bytes().decode("utf-8")
    for where, line in lines:
        text = add_to_section(text, where, line)
    spec.write_bytes(text.encode("utf-8"))
    note_lines = note_text.splitlines(keepends=True)
    taken = {p["line"] for p in points}
    for i, line in enumerate(note_lines, 1):
        if i in taken:
            eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
            note_lines[i - 1] = pc.mark_in_spec(line.rstrip("\r\n"), args.slug, args.date) + eol
    note.write_bytes("".join(note_lines).encode("utf-8"))
    out.pop("text")
    out.update({"written": True, "ask": False,
                "line": f"Wrote {count} {noun} to {shown_spec} and marked {'it' if count == 1 else 'them'} in spec {args.slug}."})
    return emit(out)


def build() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spec_lines.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="the candidate spec lines from what the work touched; writes nothing")
    c.add_argument("--root", required=True, help="the spec folder")
    c.add_argument("--repo", required=True, help="the code repo name")
    c.add_argument("--branch", required=True, help="the branch the work is on (the target after a merge)")
    c.add_argument("--sha", required=True, help="the work commit, or the merge commit")
    c.add_argument("--date", required=True)
    c.add_argument("--path", action="append", default=[], help="a changed path; repeatable")
    c.add_argument("--code-repo", help="the code checkout, to list the changed paths itself")
    c.add_argument("--from", dest="start", help="the first ref of the range (with --code-repo)")
    c.add_argument("--to", dest="end", help="the last ref of the range; default HEAD")
    c.add_argument("--source", help="what the work was, for the Trace line")
    c.add_argument("--protect", action="append", default=[], help="a base branch, such as Merges into")
    k = sub.add_parser("card", help="print the lines, then the card; writes nothing")
    k.add_argument("--root", required=True)
    k.add_argument("--line", action="append", default=[])
    w = sub.add_parser("write", help="write the lines after the card's yes")
    w.add_argument("--root", required=True)
    w.add_argument("--line", action="append", default=[])
    w.add_argument("--yes", action="store_true")
    p = sub.add_parser("points-new", help="review threads with no Point yet; --yes writes them")
    p.add_argument("--note", required=True, help="the PR note")
    p.add_argument("--threads", required=True, help="JSON list: id, anchor, author, text, host_status")
    p.add_argument("--date", required=True)
    p.add_argument("--by", required=True, help="the skill, e.g. merge-pr or pr-status")
    p.add_argument("--yes", action="store_true")
    s = sub.add_parser("points-spec", help="to spec Points into the spec; --yes writes them")
    s.add_argument("--note", required=True)
    s.add_argument("--root", required=True, help="the spec folder")
    s.add_argument("--slug", required=True)
    s.add_argument("--date", required=True)
    s.add_argument("--where", action="append", default=[], help="<point number>=<spec heading>; repeatable")
    s.add_argument("--pick", help="Point numbers in record order, e.g. 1,3")
    s.add_argument("--yes", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build().parse_args(argv)
    return {"collect": cmd_collect, "card": cmd_card, "write": cmd_write,
            "points-new": cmd_points_new, "points-spec": cmd_points_spec}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
