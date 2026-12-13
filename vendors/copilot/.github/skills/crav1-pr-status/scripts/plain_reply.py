#!/usr/bin/env python3
"""Pull request replies in plain words (kit 1.221.0).

Anything the kit drafts for a pull request thread or for other people drops
kit-only bookkeeping: task ids such as T12, verify table rows, ticks, specs
commits, walk or record state, kit commands. Facts about the work stay: what
was checked, pipeline or run results, what changed, links.

    plain_reply.py check --file <draft>      # hits: kit-only words, and the cleaned text
    plain_reply.py clean --file <draft> [--write]

`check` exits 0 with `ok: true` when the draft has no kit-only words, and
exits 1 with the hits and a `clean` text otherwise. The card shows a draft
only after `check` is clean. Standard library only. Nothing is posted.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

# (pattern, what it is). Each is kit bookkeeping the team does not need.
KIT_WORDS = [
    (re.compile(r"\bT\d{1,4}\b"), "a task id"),
    (re.compile(r"(?i)\bverify(?:\.md|\s+table|\s+rows?)\b"), "the verify table"),
    (re.compile(r"(?i)\b(?:tasks|spec|plan|claims)\.md\b|\bbuild-progress\b|\bwalk-progress\b"), "a spec file"),
    (re.compile(r"(?i)\bticks?\b|\bticked\b|\bunticked\b"), "a tick"),
    (re.compile(r"(?i)\bspecs?\s+(?:repo|commits?)\b"), "the specs repo"),
    (re.compile(r"(?i)\b(?:build|branch|tighten-and-plan)\s+walk\b|\bwalk\s+(?:state|step|record|progress)\b|\bRun next\b"),
     "walk state"),
    (re.compile(r"(?i)\bPR record\b|\bkit record\b|^\s*-?\s*Point:|\bSynced at\b"), "the kit's record"),
    (re.compile(r"/crav1-[a-z0-9-]+|\$crav1-[a-z0-9-]+"), "a kit command"),
    (re.compile(r"(?i)\bImplemented, verified\b|\bClaimed done, unverified\b|\btick pending\b"), "a verify status"),
]
BOOKKEEPING_LINE = re.compile(
    r"(?i)^\s*\|.*\bT\d+\b.*\|\s*$"  # a verify table row
    r"|\b(?:tasks|spec|plan|claims)\.md\b|\bbuild-progress\b|\bwalk-progress\b"
    r"|\bticks?\b|\bticked\b|\bspecs?\s+(?:repo|commits?)\b"
    r"|\b(?:build|branch)\s+walk\b|\bwalk\s+(?:state|step|record|progress)\b|\bRun next\b"
    r"|\bPR record\b|\bkit record\b|^\s*-?\s*Point:|\bSynced at\b|/crav1-|\$crav1-"
    r"|\bImplemented, verified\b|\bClaimed done\b|\bverify(?:\.md|\s+table|\s+rows?)\b"
)
IDS = r"T\d{1,4}(?:\s*(?:,|and|to|-|–)\s*T\d{1,4})*"
ID_PARENS = re.compile(rf"\s*\(\s*{IDS}\s*\)")
ID_PHRASE = re.compile(rf"(?i)\s*\b(?:for|in|of|on|from|covers?|covering)\s+{IDS}\b")
ID_LEAD = re.compile(rf"^(\s*[-*]?\s*){IDS}\s*(?::|—|–|-)\s*")
ID_ANY = re.compile(r"\s*\bT\d{1,4}\b")


def hits(text: str) -> list[dict]:
    """Every kit-only word in the draft, with its line, once per kind and line."""
    out = []
    for number, line in enumerate(str(text or "").splitlines(), 1):
        for pattern, what in KIT_WORDS:
            match = pattern.search(line)
            if match:
                out.append({"line": number, "word": match.group(0).strip(), "what": what})
    return out


def plain(text: str) -> str:
    """The draft with kit bookkeeping dropped and the facts kept."""
    kept = []
    for line in str(text or "").splitlines():
        if BOOKKEEPING_LINE.search(line):
            continue
        lead = ID_LEAD.match(line)
        if lead:
            rest = line[lead.end():]
            line = lead.group(1) + rest[:1].upper() + rest[1:]
        line = ID_PARENS.sub("", line)
        line = ID_PHRASE.sub("", line)
        line = ID_ANY.sub("", line)
        line = re.sub(r"[ \t]{2,}", " ", line).rstrip()
        line = re.sub(r"\s+([.,;:])", r"\1", line)
        if line.strip() in (".", ",", "-", "*", ":"):
            continue
        kept.append(line)
    out = "\n".join(kept)
    out = re.sub(r"\n{3,}", "\n\n", out).strip("\n")
    return out + "\n" if out else ""


def check(text: str) -> dict:
    found = hits(text)
    if not found:
        return {"ok": True, "hits": [], "line": "The draft is in plain words; no kit-only words."}
    cleaned = plain(text)
    kinds = sorted({hit["what"] for hit in found})
    return {"ok": False, "hits": found, "clean": cleaned,
            "line": f"The draft has kit-only words ({', '.join(kinds)}). Show the clean text instead; it keeps the facts."}


def main(argv: list[str] | None = None) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Pull request replies in plain words (1.221.0)")
    sub = parser.add_subparsers(dest="cmd", required=True, metavar="command")
    c = sub.add_parser("check", help="list kit-only words in a draft")
    c.add_argument("--file", required=True)
    k = sub.add_parser("clean", help="drop kit-only bookkeeping, keep the facts")
    k.add_argument("--file", required=True)
    k.add_argument("--write", action="store_true", help="write the clean text back to the draft file")
    args = parser.parse_args(argv)
    try:
        text = Path(args.file).read_text(encoding="utf-8")
    except OSError as exc:
        json.dump({"ok": False, "code": "file", "line": str(exc)}, sys.stdout)
        sys.stdout.write("\n")
        return 2
    if args.cmd == "check":
        out = check(text)
        json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0 if out["ok"] else 1
    cleaned = plain(text)
    if args.write:
        Path(args.file).write_text(cleaned, encoding="utf-8")
    json.dump({"ok": True, "wrote": bool(args.write), "text": cleaned, "left": hits(cleaned)}, sys.stdout,
              indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
