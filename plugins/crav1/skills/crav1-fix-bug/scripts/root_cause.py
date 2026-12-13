#!/usr/bin/env python3
"""Root cause before a fix (1.219.0): what the evidence confirms and rules out.

When /crav1-fix-bug only infers a bug's cause, a read-only investigation runs
first (host and CLI reads, file checks, run history, a pipeline trigger
against the changed paths). This script does the structure; the model fills
the fields from what it read. Only a confirmed cause gets fix options and a
recommendation. An unconfirmed cause names the missing evidence and proposes
no fix, and its ending never hands off to a fix skill.

    root_cause.py verdict --cause "<the inferred cause>"
        --evidence "<confirms|rules-out|neutral>|<kind>|<what was read and what it showed>"...
        [--missing "<evidence that would settle it>"]...

Kinds: host, file, run-history, trigger, log, test, other. Read-only: it
reads nothing and writes nothing itself. One JSON object on stdout.
"""
from __future__ import annotations

import argparse
import json
import sys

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

VERDICTS = ("confirms", "rules-out", "neutral")
KINDS = ("host", "file", "run-history", "trigger", "log", "test", "other")
SAY = {"confirms": "Confirms", "rules-out": "Rules out", "neutral": "Shows nothing either way"}


def emit(payload: dict, status: int = 0) -> int:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return status


def parse_evidence(raw: list[str]) -> tuple[list[dict] | None, str | None]:
    rows = []
    for entry in raw or []:
        parts = [part.strip() for part in entry.split("|", 2)]
        if len(parts) != 3 or not parts[2]:
            return None, f"Each --evidence is <confirms|rules-out|neutral>|<kind>|<what>: {entry}"
        verdict, kind, what = parts
        if verdict not in VERDICTS:
            return None, f"The first field is one of {', '.join(VERDICTS)}: {entry}"
        if kind not in KINDS:
            return None, f"The kind is one of {', '.join(KINDS)}: {entry}"
        rows.append({"verdict": verdict, "kind": kind, "what": " ".join(what.split())})
    return rows, None


def verdict(cause: str, evidence: list[dict], missing: list[str]) -> dict:
    confirms = [row for row in evidence if row["verdict"] == "confirms"]
    against = [row for row in evidence if row["verdict"] == "rules-out"]
    if against:
        state = "ruled-out"
    elif confirms:
        state = "confirmed"
    else:
        state = "unconfirmed"
    lines = [f"Cause (inferred): {cause}"]
    for row in evidence:
        lines.append(f"- {SAY[row['verdict']]} ({row['kind']}): {row['what']}")
    if not evidence:
        lines.append("- Nothing was read yet.")
    out = {"ok": True, "state": state, "may_offer_fix": state == "confirmed", "evidence": evidence}
    if state == "confirmed":
        lines.append("Verdict: confirmed by what was read. The fix options and a recommendation follow.")
    elif state == "ruled-out":
        lines.append("Verdict: ruled out. The evidence above contradicts this cause. No fix is proposed for it.")
        out["waiting"] = "Waiting: the cause of this bug is not known yet; the inferred cause was ruled out."
    else:
        need = [" ".join(item.split()) for item in missing if item.strip()]
        if not need:
            need = ["a read that shows the cause directly (a host or CLI read, a log line, or the failing run)"]
        lines.append("Verdict: not confirmed. No fix is proposed until it is.")
        lines.append("Missing evidence: " + "; ".join(need) + ".")
        out["missing"] = need
        out["waiting"] = "Waiting: the cause is not confirmed; missing evidence: " + "; ".join(need) + "."
    if state != "confirmed":
        out["ending"] = out["waiting"]
        out["rule"] = ("No Run next to a fix skill. End with this Waiting line; the run hands off to no fix "
                       "skill on an unconfirmed cause.")
    out["text"] = "\n".join(lines)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="root_cause.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verdict", help="confirmed, ruled out, or not confirmed, from what was read")
    v.add_argument("--cause", required=True, help="the cause as inferred, one line")
    v.add_argument("--evidence", action="append", default=[], help="<confirms|rules-out|neutral>|<kind>|<what>")
    v.add_argument("--missing", action="append", default=[], help="evidence that would settle it; repeatable")
    args = parser.parse_args(argv)
    cause = " ".join((args.cause or "").split())
    if not cause:
        return emit({"ok": False, "error": "cause", "message": "Name the inferred cause in one line."}, 2)
    rows, err = parse_evidence(args.evidence)
    if err:
        return emit({"ok": False, "error": "evidence", "message": err}, 2)
    return emit(verdict(cause, rows, args.missing))


if __name__ == "__main__":
    sys.exit(main())
