#!/usr/bin/env python3
"""Plan and record a /crav1-review-pr fix run (kit 1.216.0).

The author's side, and the case where the reviewer owes code they promised.

    fix_review.py plan    --threads <file> [--note <PR note>] [--you <name>] [--role author|reviewer] [--pr <n>] [--vendor codex]
    fix_review.py reply   --threads <file> --thread <id> --sha <sha> [--note <PR note>] [--edit <words>] [--pr <n>] [--you <name>] [--role author|reviewer]
    fix_review.py note    --note <PR note> --threads <file> [--sha <id>=<sha>]... [--replied <id>]... [--date YYYY-MM-DD] [--yes]
    fix_review.py suggest --threads <file> | --note <PR note> [--you <name>] [--role author|reviewer] [--pr <n>] [--vendor codex]

1.228.0: in author mode a Point that is `agreed` and not yet `done` is waiting
on you on both suggest paths. When it is also a spec or decision candidate,
suggest adds `run_next`: `/crav1-add-to-spec pr<n> candidates` first, then the
fix command. Callers pass --role from the mode they picked.

JSON on stdout. plan, reply and suggest write nothing. note writes the PR note
only with --yes. A reply never contains the word rebase; catching the branch
up is "merge develop into the branch". Posted text is kit-neutral.

Threads file (one object):

    {"you": "the author", "role": "author", "pr": "42", "author": "the author",
     "threads": [{"id": "104", "status": "active", "path": "src/store.py", "line": 12,
                   "waiting_on": "you",
                   "comments": [{"by": "the reviewer", "body": "Please fix the drop and add a test."}]}]}
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

CLOSED = {"fixed", "wontfix", "closed", "bydesign", "resolved"}
CODE_ASK = re.compile(
    r"\b(please\s+fix|fix this|fix the|change the|rename|drops|dropped|broken|bug|missing|wrong|update the|handle the)\b",
    re.I,
)
TEST_ASK = re.compile(
    r"\b(add a test|write a test|needs a test|add tests|unit test|test this|cover this|missing test|fixture)\b",
    re.I,
)
DECISION = re.compile(
    r"\b(should we|do we want|which approach|which option|what should|is this the right|open question|product decision|worth doing|decide whether)\b",
    re.I,
)
PROMISE = re.compile(
    r"\b(I will|I owe|I'll|I’ll)(?:\s+\w+){0,10}\s+(add|fix|write|update|change|include|put|cover|test)\b",
    re.I,
)
REBASE_WORD = re.compile(r"\brebases?\b", re.I)
OUTSIDE = re.compile(
    r"\b(while you're here|while you are here|unrelated|rewrite the whole|not part of this|out of scope)\b",
    re.I,
)
MISSING = re.compile(r"\b(missing|does not exist|doesn't exist|no test|there is no|isn't there|is not there)\b", re.I)
PRESENT = re.compile(r"\b(already (?:present|has|exists|in)|is present|already there)\b", re.I)
BANNED = re.compile(r"/crav1|\$crav1|\bspec\.md\b|\bplan\.md\b|\bSKILL\b|\bkit\b|\btasks\.md\b|\bverify\.md\b", re.I)
LEFT_OUT = ("deliberate", "not in this pr", "left out", "out of scope")


def _utf8() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def emit(payload: dict) -> int:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if payload.get("ok") else 2


def load_pr_common():
    here = Path(__file__).resolve().parent
    src = here.parent.parent / "crav1-open-pr" / "scripts" / "pr_common.py"
    if not src.is_file():
        raise SystemExit("pr_common.py was not found in crav1-open-pr/scripts\n")
    spec = importlib.util.spec_from_file_location("pr_common_fix_review", src)
    if spec is None or spec.loader is None:
        raise SystemExit("pr_common.py could not be loaded\n")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PC = load_pr_common()


def slash(skill: str, vendor: str | None) -> str:
    if vendor == "codex":
        return "$" + skill
    return "/" + skill


def pr_number(value: str | None) -> str | None:
    if not value:
        return None
    match = re.search(r"\d+", str(value))
    return match.group(0) if match else None


def short_sha(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().lower()
    if re.fullmatch(r"[0-9a-f]{7,40}", text):
        return text[:7]
    return None


def one_line(text: str) -> str:
    return " ".join(text.replace("|", "/").split())


def load_threads(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        data = {"threads": data}
    data.setdefault("threads", [])
    return data


def points_of(note: str) -> list[dict]:
    found = []
    for line in note.splitlines():
        parsed = PC.parse_point(line)
        if parsed:
            parsed["line"] = line
            found.append(parsed)
    return found


def split_anchor(anchor: str) -> tuple[str | None, tuple[int, int] | None]:
    text = anchor.strip()
    if not text or text == "general":
        return None, None
    match = re.match(r"^(?P<path>.+?):(?P<a>\d+)(?:-(?P<b>\d+))?$", text)
    if match:
        return match.group("path").lstrip("/"), (int(match.group("a")), int(match.group("b") or match.group("a")))
    return text.lstrip("/"), None


def point_matches(point: dict, thread: dict) -> bool:
    anchor = point["anchor"].strip()
    tid = str(thread.get("id") or "")
    tags = [tag.lower() for tag in point.get("tags") or []]
    if tid and (anchor == f"thread {tid}" or f"thread {tid}" in tags):
        return True
    path = (thread.get("path") or "").lstrip("/")
    if not path:
        text = (point.get("text") or "").strip().lower().rstrip("?.")
        bodies = " ".join(str(comment.get("body") or "").lower() for comment in thread.get("comments") or [])
        return bool(text) and text in bodies
    anchor_path, span = split_anchor(anchor)
    if anchor_path != path:
        return False
    line = thread.get("line")
    if line is None or span is None:
        return True
    return span[0] <= int(line) <= span[1]


def matching_point(points: list[dict], thread: dict) -> dict | None:
    found = [point for point in points if point_matches(point, thread)]
    return found[0] if found else None


def you_name(data: dict, override: str | None) -> str:
    return (override or data.get("you") or "").strip()


def role_of(data: dict, override: str | None, you: str) -> str:
    if override in ("author", "reviewer"):
        return override
    if data.get("role") in ("author", "reviewer"):
        return data["role"]
    author = (data.get("author") or "").strip().lower()
    if you and author and you.lower() == author:
        return "author"
    return "author" if author and you.lower() == "the author" else "reviewer"


def comment_by(comment: dict) -> str:
    return str(comment.get("by") or comment.get("author") or "").strip()


def comment_body(comment: dict) -> str:
    return str(comment.get("body") or "")


def is_you(by: str, you: str) -> bool:
    left = by.strip().lower()
    right = you.strip().lower()
    if not left:
        return False
    if right and left == right:
        return True
    return left == "you" and right in ("", "you")


def promised(thread: dict, you: str) -> bool:
    for comment in thread.get("comments") or []:
        if is_you(comment_by(comment), you) and PROMISE.search(comment_body(comment)):
            return True
    return False


def on_you(thread: dict, you: str, role: str) -> bool:
    if promised(thread, you):
        return True
    waiting = str(thread.get("waiting_on") or "").strip()
    if not waiting:
        status = str(thread.get("status") or "active").strip().lower()
        comments = thread.get("comments") or []
        latest_by = comment_by(comments[-1]) if comments else ""
        return role == "author" and status not in CLOSED and not is_you(latest_by, you)
    low = waiting.lower()
    if low in ("you", "the author") and (low == "you" or role == "author"):
        return True
    if you and low == you.lower():
        return True
    if role == "author" and low in ("author", "the author"):
        return True
    return False


def left_out(point: dict | None) -> bool:
    if not point:
        return False
    status = point["status"].strip().lower()
    if status in ("follow-up", "declined"):
        return True
    blob = " ".join(point.get("tags") or []).lower() + " " + point.get("text", "").lower()
    return any(phrase in blob for phrase in LEFT_OUT)


def asks_code(text: str) -> bool:
    return bool(CODE_ASK.search(text) or TEST_ASK.search(text))


def agreed_not_done(point: dict | None) -> bool:
    """1.228.0: a Point that is `agreed` (also `agreed (code not checked)`) and not yet `done`."""
    if not point:
        return False
    status = point["status"].strip().lower()
    return status == "agreed" or status.startswith("agreed ")


AGREED_WHY = "Agreed in the thread; the change is not in the code yet."


def classify(thread: dict, points: list[dict], you: str, role: str, pr: str | None, vendor: str | None) -> dict:
    tid = str(thread.get("id") or "")
    status = str(thread.get("status") or "active").strip().lower()
    comments = thread.get("comments") or []
    latest = comment_body(comments[-1]) if comments else ""
    point = matching_point(points, thread)
    owe = promised(thread, you)
    waiting = on_you(thread, you, role)
    # 1.228.0: in author mode an agreed Point that is not done is on you, as in the pr-status mode table.
    agreed = role == "author" and agreed_not_done(point)
    mine = waiting or agreed
    needs_test = bool(TEST_ASK.search(latest) or any(
        TEST_ASK.search(comment_body(comment)) for comment in comments if is_you(comment_by(comment), you)
    ))
    base = {
        "thread": tid,
        "action": "skip",
        "why": "",
        "on_you": mine,
        "needs_test": False,
        "commit": False,
        "commit_subject": None,
        "handoff": None,
        "handoff_kind": None,
        "open_question": False,
        "pushback_kind": None,
        "path": thread.get("path"),
        "line": thread.get("line"),
    }
    if not re.fullmatch(r"\d+", tid):
        base["why"] = "This thread has no numeric id."
        return base
    if owe and (status in CLOSED or not mine):
        # 1.221.0: the plan would skip a thread where a posted reply of yours
        # promised a change. That is a contradiction to fix, not a skip.
        name = Path(str(thread.get("path") or "the change")).name
        subject = f"fix thread {tid}: add a test for {name}" if needs_test else f"fix thread {tid}: update {name}"
        base.update(action="fix", needs_test=needs_test, commit=True, commit_subject=subject, on_you=True,
                    contradiction=True,
                    why="Your posted reply promised this change, but the thread looks done; keep the promise.")
        return base
    if agreed and (status in CLOSED or not waiting):
        name = Path(str(thread.get("path") or "the change")).name
        subject = f"fix thread {tid}: add a test for {name}" if needs_test else f"fix thread {tid}: update {name}"
        base.update(action="fix", needs_test=needs_test, commit=True, commit_subject=subject, on_you=True,
                    agreed=True, why=AGREED_WHY)
        return base
    if status in CLOSED:
        base["why"] = "The thread is already closed."
        base["on_you"] = False
        return base
    if not mine:
        base["why"] = "This thread is not waiting on you."
        return base
    if REBASE_WORD.search(latest):
        base.update(action="pushback", pushback_kind="history",
                    why="Say merge develop into the branch. Do not rebuild the branch history.")
        return base
    if owe:
        name = Path(str(thread.get("path") or "the change")).name
        subject = f"fix thread {tid}: add a test for {name}" if needs_test else f"fix thread {tid}: update {name}"
        base.update(action="fix", needs_test=needs_test, commit=True, commit_subject=subject,
                    why="You promised this code in the thread.")
        return base
    if left_out(point) and (asks_code(latest) or re.search(r"\bplease\b", latest, re.I)):
        base.update(action="pushback", pushback_kind="left-out",
                    why="It was left out of this pull request on purpose.")
        return base
    if OUTSIDE.search(latest):
        base.update(action="pushback", pushback_kind="outside",
                    why="This asks for work outside this pull request.")
        return base
    if point and MISSING.search(latest) and PRESENT.search(point.get("text") or ""):
        base.update(action="pushback", pushback_kind="mismatch",
                    why="The branch already has what the comment says is missing.")
        return base
    if DECISION.search(latest) or (latest.rstrip().endswith("?") and not asks_code(latest)):
        base.update(action="decision", commit=False, needs_test=False,
                    why="This asks for a decision, not a code change.")
        if point and PC.candidate_state(point).get("candidate"):
            number = pr or ""
            cmd = slash("crav1-add-to-spec", vendor)
            base["handoff"] = f"{cmd} pr{number} candidates".strip() if number else cmd
            base["handoff_kind"] = "add-to-spec"
        else:
            base["handoff_kind"] = "open-question"
            base["open_question"] = True
        return base
    if asks_code(latest):
        name = Path(str(thread.get("path") or "the change")).name
        subject = f"fix thread {tid}: add a test for {name}" if needs_test else f"fix thread {tid}: update {name}"
        base.update(action="fix", needs_test=needs_test, commit=True, commit_subject=subject,
                    why="The thread asks for a code change, and it is waiting on you.")
        return base
    if agreed:
        name = Path(str(thread.get("path") or "the change")).name
        subject = f"fix thread {tid}: add a test for {name}" if needs_test else f"fix thread {tid}: update {name}"
        base.update(action="fix", needs_test=needs_test, commit=True, commit_subject=subject, agreed=True,
                    why=AGREED_WHY)
        return base
    base["why"] = "No code change was asked."
    return base


def plan_rows(data: dict, note: str, you: str, role: str, pr: str | None, vendor: str | None) -> list[dict]:
    points = points_of(note)
    return [classify(thread, points, you, role, pr, vendor) for thread in data.get("threads") or []]


def table(rows: list[dict]) -> str:
    lines = ["| Thread | Action | Why |", "| --- | --- | --- |"]
    for row in rows:
        lines.append(f"| {row['thread']} | {row['action']} | {row['why']} |")
    return "\n".join(lines)


def plain_mod():
    """skill crav1-pr-status scripts/plain_reply.py: replies in plain words (1.221.0)."""
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "crav1-pr-status" / "scripts" / "plain_reply.py"
    spec = importlib.util.spec_from_file_location("plain_reply_fr", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def reply_body(row: dict, sha: str | None, summary: str | None) -> str | None:
    text = _reply_body(row, sha, summary)
    if text is None:
        return None
    # 1.221.0: no task ids, verify rows, ticks or specs commits in a reply.
    clean = plain_mod().plain(text)
    return clean or text


def _reply_body(row: dict, sha: str | None, summary: str | None) -> str | None:
    if row["action"] == "fix":
        short = short_sha(sha)
        if not short:
            return None
        second = one_line(summary) if summary else (
            "A test covers the change." if row["needs_test"] else "The change asked for in the thread is in that commit."
        )
        if BANNED.search(second):
            second = "A test covers the change." if row["needs_test"] else "The change asked for in the thread is in that commit."
        return f"Fixed in {short}.\n\n{second}\n"
    if row["action"] != "pushback":
        return None
    kind = row.get("pushback_kind")
    if kind == "history":
        return "I'll merge develop into the branch.\n\nThat brings the target branch in with a merge.\n"
    if kind == "outside":
        return "I don't think this belongs in this pull request.\n\nThis asks for work outside this pull request.\n"
    if kind == "mismatch":
        return "I don't think this belongs in this pull request.\n\nThe branch already has what the comment says is missing.\n"
    return "I don't think this belongs in this pull request.\n\nIt was left out of this pull request on purpose.\n"


def apply_edit(text: str, edit: str | None) -> tuple[str, bool]:
    if not edit:
        return text if text.endswith("\n") else text + "\n", False
    norm = " ".join(edit.strip().lower().split())
    parts = [part.strip() for part in re.split(r"\n\s*\n", text.strip()) if part.strip()]
    if re.search(r"\bdrop the second (?:line|bullet)\b", norm):
        if len(parts) >= 2:
            del parts[1]
        return ("\n\n".join(parts) + "\n") if parts else "\n", True
    if re.search(r"\bdrop the first line\b", norm):
        if parts:
            del parts[0]
        return ("\n\n".join(parts) + "\n") if parts else "\n", True
    return text if text.endswith("\n") else text + "\n", False


def plan_card(rows: list[dict], pr: str | None) -> dict:
    """The yes card for the fix rows, worded by outcome (1.221.0).

    It names what was asked and what was promised. When a posted reply
    promised a change the threads would otherwise skip, it leads with that
    fix and offers no way to follow the skip.
    """
    fixes = [row for row in rows if row["action"] == "fix"]
    promised_rows = [row for row in fixes if row.get("contradiction")]
    replies = [row for row in rows if row["action"] in ("fix", "pushback")]
    place = f"pull request {pr}" if pr else "the pull request"
    count = len(fixes)
    changes = "1 change" if count == 1 else f"{count} changes"
    if promised_rows:
        threads = ", ".join(row["thread"] for row in promised_rows)
        noun = "thread" if len(promised_rows) == 1 else "threads"
        question = f"Your reply in {noun} {threads} on {place} promised a change that is not made yet. Make it now?"
    elif count:
        question = f"The reviewers on {place} asked for {changes}. Make {'it' if count == 1 else 'them'} and draft the replies?"
    else:
        question = f"No code change is asked on {place}. Draft the replies?"
    options = []
    if count:
        options.append({"word": "yes", "label": f"Make {'the change' if count == 1 else f'the {count} changes'} and draft the "
                        f"{'reply' if len(replies) == 1 else 'replies'} (Recommended)",
                        "result": "one local commit per change on the pull request's branch (not pushed, only you); "
                                  "the replies are shown before anything is posted"})
        options.append({"word": "leave",
                        "label": ("Leave it, the thread stays open with an unkept promise" if promised_rows
                                  else "Leave it, the threads stay open"),
                        "result": "nothing is committed or posted"})
    else:
        options.append({"word": "yes", "label": "Draft the replies (Recommended)",
                        "result": "the replies are shown before anything is posted; no code changes"})
    options.append({"word": "stop", "label": "Stop, nothing changes", "result": "nothing is committed, written or posted"})
    return {"question": question, "options": options}


def card_for(thread: str, pr: str | None) -> dict:
    place = f" on PR {pr}" if pr else ""
    lands = (
        f"Post a reply in thread {thread}{place} "
        "(reviewers on the pull request see it). The existing comment is not edited."
    )
    return {
        "question": f"Post this reply in thread {thread}?",
        "options": [
            {"word": "yes", "label": f"Post the reply in thread {thread} (Recommended)",
             "why": "It is the text you just read. Nothing is posted until that yes."},
            {"word": "stop", "label": "Leave it unposted, keep the draft"},
        ],
        "hint": "Type your changes, e.g. drop the second line",
        "lands": lands,
    }


def fix_line(row: dict, sha: str, state: str) -> str:
    why = one_line(row["why"]) or "recorded"
    return f"- Fix: thread {row['thread']} | {row['action']} | {sha} | {state} | {why}"


def record_state(row: dict, replied: set[str]) -> str:
    if row["action"] == "skip":
        return "left"
    if row["action"] == "decision":
        return "handed off"
    if row["thread"] in replied:
        return "replied"
    return "drafted"


def upsert_fix_record(text: str, date: str, bullets: list[str]) -> str:
    heading = f"## Fix record, {date}"
    block = [heading, ""] + bullets
    lines = text.splitlines()
    start = next((index for index, line in enumerate(lines) if line.strip() == heading), None)
    if start is None:
        body = text
        if body and not body.endswith("\n"):
            body += "\n"
        if body and not body.endswith("\n\n"):
            body += "\n"
        return body + "\n".join(block) + "\n"
    end = next((index for index in range(start + 1, len(lines)) if lines[index].startswith("## ")), len(lines))
    lines[start:end] = block
    return "\n".join(lines).rstrip("\n") + "\n"


def mark_done(text: str, rows: list[dict], shas: dict[str, str], threads: list[dict]) -> str:
    by_id = {str(thread.get("id")): thread for thread in threads}
    lines = text.splitlines()
    for row in rows:
        if row["action"] != "fix":
            continue
        short = shas.get(row["thread"])
        if not short:
            continue
        thread = by_id.get(row["thread"]) or {"id": row["thread"], "path": row.get("path"), "line": row.get("line")}
        for index, line in enumerate(lines):
            parsed = PC.parse_point(line)
            if not parsed or not point_matches(parsed, thread):
                continue
            if parsed["status"].strip() == f"done {short}":
                break
            parsed["status"] = f"done {short}"
            lines[index] = PC.point_line(parsed)
            break
    body = "\n".join(lines)
    if text.endswith("\n") or body:
        return body + ("\n" if text.endswith("\n") or not body.endswith("\n") else "")
    return body


def lands_note(path: Path, written: bool) -> str:
    shown = path.as_posix()
    who = "you and the next /crav1-review-pr see it; reviewers on the pull request do not"
    if written:
        return f"Wrote the fix record on {shown} (PR note on disk; {who})."
    return f"Preview only. Add --yes to write the fix record on {shown} (PR note on disk; {who})."


def cmd_plan(args) -> dict:
    path = Path(args.threads)
    if not path.is_file():
        return {"ok": False, "error": "no-threads", "line": f"No threads file at {path}."}
    data = load_threads(path)
    note = ""
    if args.note:
        note_path = Path(args.note)
        if not note_path.is_file():
            return {"ok": False, "error": "no-note", "line": f"No PR note at {note_path}."}
        note = note_path.read_text(encoding="utf-8")
    you = you_name(data, args.you)
    role = role_of(data, args.role, you)
    pr = pr_number(args.pr or data.get("pr"))
    rows = plan_rows(data, note, you, role, pr, args.vendor)
    return {
        "ok": True,
        "pr": pr,
        "role": role,
        "you": you,
        "awaiting_yes": True,
        "rows": rows,
        "table": table(rows),
        "card": plan_card(rows, pr),
        "contradictions": [row["thread"] for row in rows if row.get("contradiction")],
        "push": {
            "now": False,
            "line": "Nothing is pushed until a yes. Say merge develop into the branch when the branch needs the target.",
        },
        "line": f"Fix plan for PR {pr or '?'}, {len(rows)} threads. Nothing is committed, posted, or written until a yes.",
    }


def cmd_reply(args) -> dict:
    path = Path(args.threads)
    if not path.is_file():
        return {"ok": False, "error": "no-threads", "line": f"No threads file at {path}."}
    data = load_threads(path)
    note = ""
    if args.note and Path(args.note).is_file():
        note = Path(args.note).read_text(encoding="utf-8")
    you = you_name(data, args.you)
    role = role_of(data, args.role, you)
    pr = pr_number(args.pr or data.get("pr"))
    rows = plan_rows(data, note, you, role, pr, None)
    row = next((item for item in rows if item["thread"] == str(args.thread)), None)
    if row is None:
        return {"ok": False, "error": "no-thread", "line": f"Thread {args.thread} is not in the plan."}
    if row["action"] not in ("fix", "pushback"):
        return {
            "ok": False,
            "error": "no-reply",
            "action": row["action"],
            "line": "A decision or a skip is not a reply. Do not post one and do not change the code.",
        }
    body = reply_body(row, args.sha, args.summary)
    if body is None:
        return {"ok": False, "error": "sha", "line": "A fix reply names a 7 to 40 character sha."}
    body, applied = apply_edit(body, args.edit)
    dropped = plain_mod().hits(body)
    if dropped:
        # 1.221.0: checked before the card shows the text.
        body = plain_mod().plain(body) or body
    if REBASE_WORD.search(body) or BANNED.search(body):
        return {"ok": False, "error": "wording", "line": "The reply is not kit-neutral."}
    posted = card_for(row["thread"], pr)
    return {
        "ok": True,
        "thread": row["thread"],
        "action": row["action"],
        "text": body,
        "kit_words_dropped": [hit["word"] for hit in dropped],
        "applied": applied if args.edit else None,
        "where": "reply",
        "never_edit_other": True,
        "card": posted,
        "lands": posted["lands"],
        "line": posted["lands"],
    }


def cmd_note(args) -> dict:
    path = Path(args.note)
    if not path.is_file():
        return {"ok": False, "error": "no-note", "line": f"No PR note at {path}."}
    threads_path = Path(args.threads)
    if not threads_path.is_file():
        return {"ok": False, "error": "no-threads", "line": f"No threads file at {threads_path}."}
    data = load_threads(threads_path)
    note = path.read_text(encoding="utf-8")
    you = you_name(data, args.you)
    role = role_of(data, args.role, you)
    pr = pr_number(args.pr or data.get("pr"))
    rows = plan_rows(data, note, you, role, pr, None)
    shas: dict[str, str] = {}
    for item in args.sha or []:
        if "=" not in item:
            return {"ok": False, "error": "sha", "line": f"Expected id=sha, got {item}."}
        tid, raw = item.split("=", 1)
        short = short_sha(raw)
        if not short:
            return {"ok": False, "error": "sha", "line": f"{raw} is not a sha."}
        shas[tid.strip()] = short
    replied = {item.strip() for item in (args.replied or [])}
    bullets = []
    for row in rows:
        sha = shas.get(row["thread"], "-") if row["action"] == "fix" else "-"
        if row["action"] == "fix" and row["thread"] in shas:
            sha = shas[row["thread"]]
        bullets.append(fix_line(row, sha if row["action"] == "fix" else "-", record_state(row, replied)))
    updated = mark_done(note, rows, shas, data.get("threads") or [])
    when = args.date or datetime.date.today().isoformat()
    updated = upsert_fix_record(updated, when, bullets)
    if args.yes:
        path.write_text(updated, encoding="utf-8")
    return {
        "ok": True,
        "written": bool(args.yes),
        "date": when,
        "lines": bullets,
        "lands": {"path": path.as_posix(), "who_sees": "you and the next /crav1-review-pr",
                  "line": lands_note(path, bool(args.yes))},
        "line": lands_note(path, bool(args.yes)),
    }


def note_waiting(note: str, you: str, role: str) -> bool:
    for point in points_of(note):
        status = point["status"].strip().lower()
        if status == "waiting on you":
            return True
        if role == "author" and status in ("waiting on the author", "waiting on author"):
            return True
        if you and status == f"waiting on {you.lower()}":
            return True
        if role == "author" and agreed_not_done(point):
            return True
    return False


def decision_topic(text: str) -> str:
    """A short plain name for a decision: after a leading `Decision:`, cut at `;`, `:` or a
    sentence end, at most 6 words (1.228.0)."""
    body = re.sub(r"^\s*decision\s*:\s*", "", text or "", flags=re.I)
    body = re.split(r"[;:]|[.?!](?:\s|$)", body, maxsplit=1)[0]
    words = body.replace("`", "").split()[:6]
    if words and words[-1].lower() == "decision":
        words = words[:-1]
    topic = " ".join(words).strip(" ,.")
    if len(topic) > 1 and topic[0].isupper() and topic[1].islower():
        topic = topic[0].lower() + topic[1:]
    return topic or "open"


def agreed_candidates(note: str, role: str) -> list[dict]:
    """Author-mode agreed-not-done Points that are spec or decision candidates, in record order."""
    if role != "author":
        return []
    return [point for point in points_of(note)
            if agreed_not_done(point) and PC.candidate_state(point).get("candidate")]


def cmd_suggest(args) -> dict:
    rows: list[dict] = []
    pr = pr_number(args.pr)
    role = args.role if args.role in ("author", "reviewer") else None
    you = (args.you or "").strip()
    if args.threads:
        path = Path(args.threads)
        if not path.is_file():
            return {"ok": False, "error": "no-threads", "line": f"No threads file at {path}."}
        data = load_threads(path)
        note = ""
        if args.note and Path(args.note).is_file():
            note = Path(args.note).read_text(encoding="utf-8")
        you = you_name(data, args.you)
        role = role_of(data, args.role, you)
        pr = pr_number(args.pr or data.get("pr"))
        rows = plan_rows(data, note, you, role, pr, args.vendor)
        hit = [row for row in rows if row["on_you"] and row["action"] in ("fix", "pushback", "decision")]
        # 1.228.0: an agreed Point with no matching thread still counts, from the note.
        if not hit and note and note_waiting(note, you, role):
            hit = [{"action": "fix"}]
    elif args.note:
        path = Path(args.note)
        if not path.is_file():
            return {"ok": False, "error": "no-note", "line": f"No PR note at {path}."}
        note = path.read_text(encoding="utf-8")
        you = you or "you"
        role = role or "author"
        hit = [{"action": "fix"}] if note_waiting(note, you, role) else []
    else:
        return {"ok": False, "error": "input", "line": "Pass --threads or --note."}
    if not hit:
        return {"ok": True, "suggest": False, "label": None, "command": None, "rows": rows, "line": None}
    command = slash("crav1-review-pr", args.vendor) + " fix"
    if pr:
        command += f" pr{pr}"
    label = "Threads are waiting on you."
    out = {
        "ok": True,
        "suggest": True,
        "label": label,
        "command": command,
        "rows": rows,
        "line": f"{label}\n`{command}`",
    }
    # 1.228.0: an agreed Point that is also a spec or decision candidate goes into the spec first.
    candidates = agreed_candidates(note, role)
    if candidates:
        spec_cmd = slash("crav1-add-to-spec", args.vendor) + (f" pr{pr} candidates" if pr else "")
        topic = decision_topic(candidates[0].get("text") or "")
        out["run_next"] = [
            {"label": f"Take the {topic} decision into the spec and plan:", "command": spec_cmd},
            {"label": "Then make the agreed change on the PR branch:", "command": command},
        ]
        out["line"] = "\n\n".join(f"{step['label']}\n`{step['command']}`" for step in out["run_next"])
    return out


def main(argv: list[str] | None = None) -> int:
    _utf8()
    parser = argparse.ArgumentParser(description="Plan a review-pr fix run")
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add_who(cmd: argparse.ArgumentParser) -> None:
        cmd.add_argument("--you")
        cmd.add_argument("--role", choices=("author", "reviewer"))
        cmd.add_argument("--pr")
        cmd.add_argument("--vendor", choices=("codex",))

    plan = sub.add_parser("plan")
    plan.add_argument("--threads", required=True)
    plan.add_argument("--note")
    add_who(plan)

    reply = sub.add_parser("reply")
    reply.add_argument("--threads", required=True)
    reply.add_argument("--note")
    reply.add_argument("--thread", required=True)
    reply.add_argument("--sha")
    reply.add_argument("--edit")
    reply.add_argument("--summary")
    add_who(reply)

    note = sub.add_parser("note")
    note.add_argument("--note", required=True)
    note.add_argument("--threads", required=True)
    note.add_argument("--sha", action="append", default=[])
    note.add_argument("--replied", action="append", default=[])
    note.add_argument("--date")
    note.add_argument("--yes", action="store_true")
    add_who(note)

    suggest = sub.add_parser("suggest")
    suggest.add_argument("--threads")
    suggest.add_argument("--note")
    add_who(suggest)

    args = parser.parse_args(argv)
    if args.cmd == "plan":
        return emit(cmd_plan(args))
    if args.cmd == "reply":
        return emit(cmd_reply(args))
    if args.cmd == "note":
        return emit(cmd_note(args))
    if args.cmd == "suggest":
        return emit(cmd_suggest(args))
    return emit({"ok": False, "error": "cmd", "line": "Unknown command."})


if __name__ == "__main__":
    sys.exit(main())
