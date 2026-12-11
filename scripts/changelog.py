#!/usr/bin/env python3
"""Add, edit, update, read and check the release headings of the kit changelogs (1.229.0).

The build-to-release chain tags and releases the newest heading of each
changelog and skips a heading marked `(unreleased)`. This script is the one
way a build writes those headings, and `check` is the kit-lint gate on them.

Lines:
  --line 1x   CHANGELOG.md       version X.Y.Z, plugin file plugins/crav1/.cursor-plugin/plugin.json
  --line 2.0  v2/CHANGELOG.md    version 2.*,   plugin file v2/cursor-plugin/plugin.json

A heading is `## <version> (<YYYY-MM-DD>)` or `## <version> (unreleased)`.

Commands:
  read   [--version X]                      list headings newest first, or print one section
  add    <version> --notes FILE             new `(unreleased)` section on top, under the preamble
  edit   <version> --notes FILE | --append FILE
                                            replace or extend the notes; the heading stays
  update <version> --released YYYY-MM-DD | --unreleased
                                            date the heading, or mark it unreleased again
  check                                     report heading problems; --line optional (default both)

Every write keeps the rest of the file byte for byte, line endings included,
and prints one line saying what changed. A refusal prints the reason and
exits 2 without writing. `check` exits 1 when it finds a problem.

Usage: python3 scripts/changelog.py <command> ... --line 1x|2.0 [--root DIR]
Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True

DEFAULT_ROOT = Path(__file__).resolve().parents[1]

LINES = {
    "1x": {
        "label": "1.x",
        "changelog": "CHANGELOG.md",
        "plugin": "plugins/crav1/.cursor-plugin/plugin.json",
        "version": re.compile(r"^\d+\.\d+\.\d+$"),
        "version_rule": "1.x versions are X.Y.Z",
    },
    "2.0": {
        "label": "2.0",
        "changelog": "v2/CHANGELOG.md",
        "plugin": "v2/cursor-plugin/plugin.json",
        "version": re.compile(r"^2\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"),
        "version_rule": "2.0 versions start with 2. (2.Y.Z or 2.Y.Z-pre.N)",
    },
}

# Allowed to stay `(unreleased)` even when a tag exists, as v2/README.md says.
ALLOWED_UNRELEASED = {
    "2.0": {"2.0.0-alpha.1", "2.0.0-alpha.2", "2.0.0-alpha.3"},
}

# History written before this script, kept as it is:
# - 1.0.0 is the first release heading. It has no date; its notes say the
#   changelog does not create a tag.
# - 1.146.0, 1.147.0 and 1.148.0 merged within hours of each other; the chain
#   tagged only the newest of them, v1.149.0.
ALLOWED_UNDATED = {
    "1x": {"1.0.0"},
}
ALLOWED_UNTAGGED = {
    "1x": {"1.146.0", "1.147.0", "1.148.0"},
}

VERSION_TEXT = r"\d+\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
HEADING = re.compile(rf"^## (?P<version>{VERSION_TEXT}) \((?P<state>\d{{4}}-\d{{2}}-\d{{2}}|unreleased)\)$")
UNDATED = re.compile(rf"^## (?P<version>{VERSION_TEXT})$")
LOOSE_VERSION = re.compile(r"^## (\S+)")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
LIST_ITEM = re.compile(r"^\s{0,3}(?:[-*+]|\d+[.)])\s")
UNRELEASED = "unreleased"


class Refusal(Exception):
    """A request the script will not carry out. Exit 2, nothing written."""


@dataclass
class Heading:
    index: int          # index of the heading line in Doc.lines
    lineno: int         # 1-based line number in the file
    text: str           # heading line without its line ending
    version: str | None  # None when no version can be read
    state: str | None   # a date, "unreleased", "" for an undated heading, None when malformed
    valid: bool         # matches the heading form


class Doc:
    """A changelog split into lines that keep their own line endings."""

    def __init__(self, path: Path):
        self.path = path
        raw = path.read_bytes()
        try:
            self.text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise Refusal(f"{path.name} is not UTF-8: {exc}") from exc
        self.lines = [piece for piece in re.split(r"(?<=\n)", self.text) if piece != ""]
        self.eol = "\n"
        for line in self.lines:
            if line.endswith("\r\n"):
                self.eol = "\r\n"
                break
            if line.endswith("\n"):
                break
        self.headings = self._parse()

    def _parse(self) -> list[Heading]:
        out: list[Heading] = []
        fenced = False
        for i, line in enumerate(self.lines):
            bare = strip_eol(line)
            if FENCE.match(bare):
                fenced = not fenced
                continue
            if fenced or not bare.startswith("## "):
                continue
            m = HEADING.match(bare)
            if m:
                out.append(Heading(i, i + 1, bare, m["version"], m["state"], True))
                continue
            m = UNDATED.match(bare)
            if m:
                out.append(Heading(i, i + 1, bare, m["version"], "", False))
                continue
            loose = LOOSE_VERSION.match(bare)
            out.append(Heading(i, i + 1, bare, loose.group(1) if loose else None, None, False))
        return out

    def find(self, version: str) -> Heading | None:
        for h in self.headings:
            if h.version == version:
                return h
        return None

    def section_end(self, heading: Heading) -> int:
        """Index one past the last line of the section that starts at heading."""
        for h in self.headings:
            if h.index > heading.index:
                return h.index
        return len(self.lines)

    def write(self, lines: list[str]) -> None:
        self.path.write_bytes("".join(lines).encode("utf-8"))


def strip_eol(line: str) -> str:
    if line.endswith("\r\n"):
        return line[:-2]
    if line.endswith("\n") or line.endswith("\r"):
        return line[:-1]
    return line


def is_blank(line: str) -> bool:
    return strip_eol(line).strip() == ""


def version_key(version: str) -> tuple:
    """Semantic-version order: a pre-release sorts below its release."""
    core, _, pre = version.partition("-")
    nums = tuple(int(part) for part in core.split("."))
    if not pre:
        return (nums, 1, ())
    ids = []
    for part in pre.split("."):
        ids.append((0, int(part), "") if part.isdigit() else (1, 0, part))
    return (nums, 0, tuple(ids))


def valid_date(text: str) -> bool:
    if not DATE.match(text):
        return False
    try:
        dt.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def read_notes(path: str, eol: str, keep_leading_blank: bool = False) -> list[str]:
    """Notes from a file as lines ending in the changelog's line ending."""
    try:
        text = Path(path).read_bytes().decode("utf-8")
    except OSError as exc:
        raise Refusal(f"cannot read notes file {path}: {exc.strerror or exc}") from exc
    except UnicodeDecodeError as exc:
        raise Refusal(f"notes file {path} is not UTF-8: {exc}") from exc
    if text.startswith("﻿"):
        text = text[1:]
    rows = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while rows and rows[-1].strip() == "":
        rows.pop()
    if not keep_leading_blank:
        while rows and rows[0].strip() == "":
            rows.pop(0)
    if not any(row.strip() for row in rows):
        raise Refusal(f"notes file {path} is empty")
    for row in rows:
        if strip_eol(row).startswith("## "):
            raise Refusal(f"notes file {path} has a level-2 heading ({row.strip()}); notes cannot start a new section")
    return [row.rstrip() + eol if row.strip() else eol for row in rows]


def tags(root: Path) -> set[str]:
    try:
        done = subprocess.run(["git", "-C", str(root), "tag", "--list", "v*"], capture_output=True, text=True,
                              encoding="utf-8")
    except OSError as exc:
        raise Refusal(f"git is not available: {exc}") from exc
    if done.returncode != 0:
        raise Refusal(f"git tag failed in {root}: {done.stderr.strip()}")
    return {line.strip() for line in done.stdout.splitlines() if line.strip()}


def load(root: Path, line: str) -> Doc:
    path = root / LINES[line]["changelog"]
    if not path.is_file():
        raise Refusal(f"{LINES[line]['changelog']} not found under {root}")
    return Doc(path)


def need_version(doc: Doc, version: str) -> Heading:
    h = doc.find(version)
    if h is None:
        raise Refusal(f"{doc.path.name}: no heading for version {version}")
    return h


def state_text(h: Heading) -> str:
    if h.state == "":
        return "undated"
    return h.state or "malformed"


# ---------------------------------------------------------------- commands


def cmd_read(root: Path, line: str, version: str | None) -> int:
    doc = load(root, line)
    rel = LINES[line]["changelog"]
    if version:
        h = need_version(doc, version)
        sys.stdout.write("".join(doc.lines[h.index:doc.section_end(h)]))
        return 0
    have = tags(root)
    print(f"{rel} ({LINES[line]['label']}), newest first:")
    width = max((len(h.version or h.text) for h in doc.headings), default=0)
    for h in doc.headings:
        name = h.version or h.text
        tag = "tag: yes" if h.version and f"v{h.version}" in have else "tag: no"
        print(f"  {name:<{width}}  {state_text(h):<10}  {tag}")
    if not doc.headings:
        print("  (no headings)")
    return 0


def cmd_add(root: Path, line: str, version: str, notes_file: str) -> int:
    spec = LINES[line]
    if not spec["version"].match(version):
        raise Refusal(f"{version} does not match the {spec['label']} line: {spec['version_rule']}")
    doc = load(root, line)
    if doc.find(version):
        raise Refusal(f"{spec['changelog']}: version {version} already has a heading")
    newest = next((h for h in doc.headings if h.version), None)
    if newest and newest.version and spec["version"].match(newest.version):
        if version_key(version) <= version_key(newest.version):
            raise Refusal(f"{version} is not higher than the newest heading {newest.version} in {spec['changelog']}")
    notes = read_notes(notes_file, doc.eol)
    eol = doc.eol
    section = [f"## {version} ({UNRELEASED}){eol}", eol, *notes]
    lines = list(doc.lines)
    if doc.headings:
        at = doc.headings[0].index
        section.append(eol)
        lines[at:at] = section
    else:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += eol
        if lines and not is_blank(lines[-1]):
            lines.append(eol)
        lines.extend(section)
    doc.write(lines)
    print(f"{spec['changelog']}: added ## {version} ({UNRELEASED}) on top with {len(notes)} notes lines")
    return 0


def cmd_edit(root: Path, line: str, version: str, notes_file: str | None, append_file: str | None) -> int:
    spec = LINES[line]
    doc = load(root, line)
    h = need_version(doc, version)
    start, end = h.index + 1, doc.section_end(h)
    body = doc.lines[start:end]
    lead_n = 0
    while lead_n < len(body) and is_blank(body[lead_n]):
        lead_n += 1
    trail_n = 0
    while trail_n < len(body) - lead_n and is_blank(body[len(body) - 1 - trail_n]):
        trail_n += 1
    lead = body[:lead_n] or [doc.eol]
    middle = body[lead_n:len(body) - trail_n]
    trail = body[len(body) - trail_n:] if trail_n else ([doc.eol] if end < len(doc.lines) else [])
    if middle and not middle[-1].endswith("\n"):
        middle = [*middle[:-1], middle[-1] + doc.eol]
    if notes_file is not None:
        new_middle = read_notes(notes_file, doc.eol)
        what = f"replaced the notes ({len(middle)} lines -> {len(new_middle)} lines)"
    else:
        added = read_notes(append_file, doc.eol, keep_leading_blank=True)
        joined = added
        if middle and not is_blank(added[0]):
            if not (LIST_ITEM.match(strip_eol(middle[-1])) and LIST_ITEM.match(strip_eol(added[0]))):
                joined = [doc.eol, *added]
        new_middle = middle + joined
        what = f"appended {len(added)} lines to the notes"
    lines = doc.lines[:start] + lead + new_middle + trail + doc.lines[end:]
    doc.write(lines)
    print(f"{spec['changelog']}: {version}: {what}; heading unchanged")
    return 0


def cmd_update(root: Path, line: str, version: str, released: str | None) -> int:
    spec = LINES[line]
    if released is not None and not valid_date(released):
        raise Refusal(f"{released} is not a date in the form YYYY-MM-DD")
    doc = load(root, line)
    h = need_version(doc, version)
    new_state = released if released is not None else UNRELEASED
    old_state = state_text(h)
    if h.state is None:
        raise Refusal(f"{spec['changelog']}:{h.lineno}: heading '{h.text}' does not match the heading form; fix it by hand")
    if h.state == new_state:
        print(f"{spec['changelog']}: {version} is already ({new_state}); nothing changed")
        return 0
    old = doc.lines[h.index]
    ending = old[len(strip_eol(old)):]
    lines = list(doc.lines)
    lines[h.index] = f"## {version} ({new_state}){ending}"
    doc.write(lines)
    print(f"{spec['changelog']}: {version}: ({old_state}) -> ({new_state})")
    return 0


def check_line(root: Path, line: str, have: set[str]) -> list[str]:
    spec = LINES[line]
    rel = spec["changelog"]
    label = spec["label"]
    path = root / rel
    if not path.is_file():
        return [f"{rel}: {label} changelog not found"]
    doc = Doc(path)
    found: list[str] = []
    allowed_unreleased = ALLOWED_UNRELEASED.get(line, set())
    allowed_undated = ALLOWED_UNDATED.get(line, set())
    allowed_untagged = ALLOWED_UNTAGGED.get(line, set())

    if not doc.headings:
        return [f"{rel}: no release headings"]

    seen: dict[str, int] = {}
    previous: Heading | None = None
    for h in doc.headings:
        where = f"{rel}:{h.lineno}"
        version_ok = bool(h.version and spec["version"].match(h.version))
        if h.state == "" and h.version in allowed_undated:
            pass
        elif not h.valid:
            found.append(f"{where}: heading '{h.text}' does not match '## <version> (YYYY-MM-DD)' or '## <version> (unreleased)'")
        elif h.state != UNRELEASED and not valid_date(h.state or ""):
            found.append(f"{where}: heading '{h.text}' has a date that does not exist")
        if h.version and not version_ok:
            found.append(f"{where}: version {h.version} does not match the {label} line ({spec['version_rule']})")
        if not h.version:
            continue
        if h.version in seen:
            found.append(f"{where}: duplicate version {h.version} (first at line {seen[h.version]})")
        else:
            seen[h.version] = h.lineno
        if version_ok and previous is not None and previous.version and spec["version"].match(previous.version):
            if version_key(h.version) >= version_key(previous.version) and h.version != previous.version:
                found.append(f"{where}: {h.version} is not older than {previous.version} above it; headings go newest first")
        if version_ok:
            previous = h

    newest = doc.headings[0]
    tagged = lambda v: f"v{v}" in have  # noqa: E731
    for h in doc.headings:
        if not h.valid or not h.version:
            continue
        where = f"{rel}:{h.lineno}"
        if h.state == UNRELEASED:
            if tagged(h.version) and h.version not in allowed_unreleased:
                found.append(f"{where}: {h.version} is marked (unreleased) but tag v{h.version} exists; "
                             f"run: changelog.py update {h.version} --released <YYYY-MM-DD> --line {line}")
        elif not tagged(h.version) and h is not newest and h.version not in allowed_untagged:
            found.append(f"{where}: {h.version} is dated ({h.state}) but tag v{h.version} does not exist")

    plugin = root / spec["plugin"]
    try:
        plugin_version = json.loads(plugin.read_text(encoding="utf-8")).get("version")
    except FileNotFoundError:
        found.append(f"{spec['plugin']}: plugin file not found")
    except (json.JSONDecodeError, AttributeError) as exc:
        found.append(f"{spec['plugin']}: cannot read the version: {exc}")
    else:
        if newest.version != plugin_version:
            found.append(f"{rel}:{newest.lineno}: newest heading {newest.version or newest.text} differs from "
                         f"{spec['plugin']} version {plugin_version}")
    return found


def cmd_check(root: Path, line: str | None) -> int:
    have = tags(root)
    lines = [line] if line else list(LINES)
    found: list[str] = []
    for name in lines:
        found += check_line(root, name, have)
    for item in found:
        print(item)
    if found:
        print(f"changelog check: {len(found)} problem(s)")
        return 1
    print(f"changelog check: ok ({', '.join(LINES[name]['changelog'] for name in lines)})")
    return 0


# ---------------------------------------------------------------- arguments


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=str(DEFAULT_ROOT), help="kit repo root (default: this script's repo)")
    need_line = argparse.ArgumentParser(add_help=False, parents=[common])
    need_line.add_argument("--line", required=True, choices=list(LINES), help="1x (CHANGELOG.md) or 2.0 (v2/CHANGELOG.md)")

    p = argparse.ArgumentParser(prog="changelog.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)

    r = sub.add_parser("read", parents=[need_line], help="list headings, or print one section")
    r.add_argument("--version", dest="version", help="print this version's heading and notes")

    a = sub.add_parser("add", parents=[need_line], help="add a new (unreleased) section on top")
    a.add_argument("version")
    a.add_argument("--notes", required=True, metavar="FILE")

    e = sub.add_parser("edit", parents=[need_line], help="replace or extend one section's notes")
    e.add_argument("version")
    g = e.add_mutually_exclusive_group(required=True)
    g.add_argument("--notes", metavar="FILE")
    g.add_argument("--append", metavar="FILE")

    u = sub.add_parser("update", parents=[need_line], help="date a heading, or mark it unreleased")
    u.add_argument("version")
    g = u.add_mutually_exclusive_group(required=True)
    g.add_argument("--released", metavar="YYYY-MM-DD")
    g.add_argument("--unreleased", action="store_true")

    c = sub.add_parser("check", parents=[common], help="report heading problems (exit 1 when found)")
    c.add_argument("--line", choices=list(LINES), help="one line only (default: both)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    root = Path(args.root).resolve()
    try:
        if args.command == "read":
            return cmd_read(root, args.line, args.version)
        if args.command == "add":
            return cmd_add(root, args.line, args.version, args.notes)
        if args.command == "edit":
            return cmd_edit(root, args.line, args.version, args.notes, args.append)
        if args.command == "update":
            return cmd_update(root, args.line, args.version, None if args.unreleased else args.released)
        return cmd_check(root, args.line)
    except Refusal as exc:
        print(f"refused: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
