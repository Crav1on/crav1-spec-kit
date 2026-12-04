#!/usr/bin/env python3
"""Write the session review report from the checklist findings (kit 1.221.0).

Maintainer tool, opt-in. The review fills a findings JSON; this script does
the structure: it checks each finding against the known-and-queued list,
marks the matches known, and writes a short report with a findings table and
one escalate or no-escalate line. It never queues work.

    review_report.py --findings <findings.json> --known <known-and-queued.md> --out <report.md>

findings.json: {"session": "<digest id>", "findings": [
    {"question": 2, "summary": "...", "evidence": ["N3", "C7"], "severity": "high|medium|low",
     "known": "K4" | null, "regression": false}]}

A finding with `known` set to an id in the list is marked known and is not
recommended for queueing again. A finding marked `regression` is new, even
when it names a known id. Escalate when any new finding is high severity or
a regression. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

KNOWN_ROW = re.compile(r"^\|\s*(K\d+)\s*\|(.*)\|\s*$")
QUESTIONS = 10


def known_items(text: str) -> dict:
    """{id: {description, release, state}} from the known-and-queued table."""
    out = {}
    for line in (text or "").splitlines():
        match = KNOWN_ROW.match(line.strip())
        if not match:
            continue
        cells = [cell.strip() for cell in match.group(2).split("|")]
        cells += [""] * 3
        out[match.group(1)] = {"description": cells[0], "release": cells[1], "state": cells[2]}
    return out


def mark(findings: list[dict], known: dict) -> list[dict]:
    rows = []
    for item in findings:
        row = dict(item)
        ref = str(row.get("known") or "").strip() or None
        if row.get("regression"):
            row["status"] = "new (regression" + (f" of {ref})" if ref else ")")
            row["queue"] = True
        elif ref and ref in known:
            row["status"] = f"known ({ref}, {known[ref]['release'] or 'todo'}, {known[ref]['state'] or 'queued'})"
            row["queue"] = False
        elif ref:
            row["status"] = f"new (no {ref} in the known list)"
            row["queue"] = True
        else:
            row["status"] = "new"
            row["queue"] = True
        rows.append(row)
    return rows


def escalate_line(rows: list[dict]) -> str:
    hits = [row for row in rows if row["queue"] and (row.get("regression") or row.get("severity") == "high")]
    if hits:
        which = ", ".join(f"Q{row.get('question')}" for row in hits)
        return f"Escalate: yes. {len(hits)} new high or regression finding{'s' if len(hits) != 1 else ''} ({which})."
    new = sum(1 for row in rows if row["queue"])
    return f"Escalate: no. {new} new finding{'s' if new != 1 else ''} to consider, none high, no regression."


def render(data: dict, rows: list[dict]) -> str:
    lines = ["# Session review", "", f"Digest: {data.get('session') or 'unnamed'}", ""]
    answered = sorted({int(row.get("question") or 0) for row in rows})
    lines.append(f"Questions with a finding: {', '.join(f'Q{n}' for n in answered) or 'none'} of {QUESTIONS}.")
    lines += ["", "| Q | Finding | Evidence | Severity | Status |", "| --- | --- | --- | --- | --- |"]
    for row in rows:
        evidence = ", ".join(row.get("evidence") or []) or "none"
        summary = str(row.get("summary") or "").replace("|", "/").strip()
        lines.append(f"| Q{row.get('question')} | {summary} | {evidence} | {row.get('severity') or 'low'} | {row['status']} |")
    if not rows:
        lines.append("| - | No findings. | - | - | - |")
    lines += ["", escalate_line(rows), ""]
    lines.append("On escalation, read this report and the flagged digest items first; read the full session only "
                 "when the cause cannot be found from those.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Session review report (maintainer, 1.221.0)")
    parser.add_argument("--findings", required=True)
    parser.add_argument("--known", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.findings).read_text(encoding="utf-8"))
        known = known_items(Path(args.known).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        sys.stdout.write(json.dumps({"ok": False, "line": f"input is not usable: {exc}"}) + "\n")
        return 2
    rows = mark(data.get("findings") or [], known)
    text = render(data, rows)
    Path(args.out).write_text(text, encoding="utf-8")
    sys.stdout.write(json.dumps({"ok": True, "out": args.out, "known": sum(1 for r in rows if not r["queue"]),
                                 "new": sum(1 for r in rows if r["queue"]), "escalate": escalate_line(rows)},
                                indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
