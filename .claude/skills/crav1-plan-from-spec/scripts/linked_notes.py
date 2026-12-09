#!/usr/bin/env python3
"""Linked notes for the plan (kit 1.226.0).

An answered open question can link a note (`docs/notes/...` or
`docs/research/...`) that holds a fix's build details: how it is built, what
it costs and how it rolls out. The spec keeps its one-line constraint; those
details belong in the matching plan task, which names the note.

This script does the structure, so the model only writes the task text:

  find  --root <spec-folder>
      Every `Answered:` line in spec.md (under an open question or kept with
      the decision it became) that links a note. For each: the question or
      constraint it sits under, the note path, whether the note exists, and
      only the note sections the plan needs (How, Cost, Rollout), plus the
      draft lines to put under the matching task. A missing note is one plain
      line, never a crash. No answered question links a note: `notes` is
      empty and nothing is read.
  check --root <spec-folder>
      After the plan is written: each linked note is named by a task in
      tasks.md, and the spec line it sits under is still one line (no build
      detail copied under it). One line per problem, then a count.

JSON or text on stdout. Writes nothing. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

NOTE_PATH = re.compile(r"(docs/(?:notes|research)/[^\s`'\"()<>\]]+?\.md)\b")
ANSWERED = re.compile(r"^\s+[-*]\s+Answered:", re.I)
TOP_BULLET = re.compile(r"^[-*]\s+(.*)$")
# The note sections the plan needs, matched on the heading's words.
WANTED = {
    "How": re.compile(r"\b(how|design|approach|build|implementation|fix|change)\b", re.I),
    "Cost": re.compile(r"\b(cost|costs|effort|price|budget|size)\b", re.I),
    "Rollout": re.compile(r"\b(roll-?out|release|deploy|deployment|migration|go-live)\b", re.I),
}
# Lines a spec item may keep under it: its records, not build detail.
RECORD_LINE = re.compile(r"^\s+[-*]\s+(Answered|Asked|Pending|Source|Blocks|Approved|Trace|Superseded|Stale since)\b",
                         re.I)
MAX_SECTION_CHARS = 600


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (AttributeError, OSError, ValueError):
            pass


def _repo_root(spec_folder: Path) -> Path:
    """The folder that holds docs/: the spec folder is docs/specs/<slug>/."""
    for parent in [spec_folder, *spec_folder.parents]:
        if (parent / "docs").is_dir():
            return parent
    return spec_folder


def _heading_of(lines: list[str], index: int) -> str:
    for line in reversed(lines[:index]):
        if line.startswith("## "):
            return line[3:].strip()
    return ""


def links(spec: str) -> list[dict]:
    """Each answered line that names a note, with the item it sits under."""
    lines = spec.splitlines()
    out: list[dict] = []
    item, item_index = "", -1
    for i, line in enumerate(lines):
        top = TOP_BULLET.match(line)
        if top:
            item, item_index = top.group(1).strip(), i
            continue
        if line.startswith("#"):
            item, item_index = "", -1
            continue
        if not ANSWERED.match(line) or not item:
            continue
        for path in NOTE_PATH.findall(line):
            if not any(x["note"] == path and x["item"] == item for x in out):
                out.append({"item": item, "section": _heading_of(lines, item_index), "line": item_index + 1,
                            "note": path})
    return out


def note_sections(text: str) -> dict[str, str]:
    """Only the How, Cost and Rollout sections of a note, each trimmed."""
    found: dict[str, str] = {}
    for block in re.split(r"(?m)^#{2,3} ", text)[1:]:
        head, _, body = block.partition("\n")
        body = " ".join(body.split())
        if not body:
            continue
        for name, pattern in WANTED.items():
            if name not in found and pattern.search(head):
                if len(body) > MAX_SECTION_CHARS:
                    body = body[:MAX_SECTION_CHARS].rsplit(" ", 1)[0] + " …"
                found[name] = body
                break
    return found


def task_lines(note: str, sections: dict[str, str]) -> list[str]:
    """The lines to put under the matching task, in the plan only."""
    names = [n for n in WANTED if n in sections]
    lines = [f"  - From note: {note}" + (f" ({', '.join(names)})" if names else "")]
    lines += [f"  - {n}: {sections[n]}" for n in names]
    return lines


def find(root: Path) -> dict:
    spec_path = root / "spec.md"
    if not spec_path.is_file():
        return {"notes": [], "lines": [f"No spec.md in {root}; nothing read."]}
    repo = _repo_root(root)
    notes, lines = [], []
    for link in links(spec_path.read_text(encoding="utf-8")):
        path = repo / link["note"]
        row = dict(link, exists=path.is_file(), sections={}, task_lines=[])
        if not row["exists"]:
            lines.append(f"Linked note {link['note']} is missing; the task keeps the spec line only.")
        else:
            row["sections"] = note_sections(path.read_text(encoding="utf-8"))
            row["task_lines"] = task_lines(link["note"], row["sections"])
            got = ", ".join(row["sections"]) or "no How, Cost or Rollout section"
            lines.append(f"Linked note {link['note']} for \"{' '.join(link['item'].split()[:6])} …\": {got}.")
        notes.append(row)
    return {"notes": notes, "lines": lines}


def check(root: Path) -> list[str]:
    spec_path, tasks_path = root / "spec.md", root / "tasks.md"
    if not spec_path.is_file():
        return ["Linked notes: 0 problems."]
    spec_lines = spec_path.read_text(encoding="utf-8").splitlines()
    tasks = tasks_path.read_text(encoding="utf-8") if tasks_path.is_file() else ""
    out = []
    for link in links("\n".join(spec_lines)):
        if not (_repo_root(root) / link["note"]).is_file():
            continue
        if link["note"] not in tasks:
            out.append(f"Linked note {link['note']} is not named by any task in tasks.md; put its build details "
                       "under the matching task with a `From note:` line.")
        extra = []
        for line in spec_lines[link["line"]:]:
            if not line.startswith((" ", "\t")) or not line.strip():
                break
            if not RECORD_LINE.match(line):
                extra.append(line.strip())
        if extra:
            out.append(f"Spec line \"{' '.join(link['item'].split()[:6])} …\" carries {len(extra)} detail "
                       f"line{'s' if len(extra) != 1 else ''} under it; keep it one line, the detail goes in the plan task.")
    out.append(f"Linked notes: {len(out)} problem{'s' if len(out) != 1 else ''}.")
    return out


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description="Linked notes for the plan (1.226.0).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("find", "check"):
        p = sub.add_parser(name)
        p.add_argument("--root", required=True, help="the spec folder, docs/specs/<slug>")
    args = parser.parse_args(argv)
    root = Path(args.root)
    if args.command == "find":
        sys.stdout.write(json.dumps(find(root), ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write("\n".join(check(root)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
