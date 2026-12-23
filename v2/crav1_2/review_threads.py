"""``review threads`` and ``review fix-plan``: where a pull request stands from its threads (2.0.0-alpha.24; C111, C116).

Both words only read. ``review threads <pr> [as-reviewer|as-author] [since-last]`` reads every thread through the
``pr-threads`` host read and gives each one status:

- **open**: nobody is named on it;
- **waiting on <name>**: the pull request's author has to act on a reviewer's comment (or a reviewer on the
  author's own thread);
- **needs <name>**: a question that needs a decision;
- **agreed**: resolved on the host, no commit proves the change;
- **done <sha>**: a commit after the request changed the anchored lines (``git log -L`` on the anchor's file);
  never guessed. The request point is the head of the last review the log records for the pull request; with
  none, or with no file and line on the thread, a thread is never ``done``;
- **declined**: closed on the host as won't fix or by design.

It prints a verdict line with counts, the threads waiting on you first, the rest by status, flags (``resolved, code
unchanged``, ``done, thread still active``), a ``Ready:`` line with its reasons, and first-person reply drafts for
the threads waiting on you (drafted text only; nothing is posted). The mode is ``as-reviewer`` or ``as-author``
when given; otherwise it is guessed from whether the pull request's head branch is checked out here, and said so.
``since-last`` shows only what changed since the last recorded review's head. A host that cannot be read shows the
recorded state only, with its date.

``review fix-plan <pr>`` gives one row per thread waiting on the author: **fix**, **skip**, **pushback** or
**decision**, each with a why, and asks "Apply this fix plan?". It writes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import host_read
from crav1_2 import review as rv
from crav1_2 import ship_git as sg
from crav1_2.errors import EngineError

MODES = ("as-reviewer", "as-author")
STATUS_ORDER = ("waiting on", "needs", "open", "agreed", "done", "declined")
_SHA = re.compile(r"^[0-9a-f]{40}$")
AROUND = 2


def recorded_reviews(project: Path, number: int, repo_name: str | None) -> list[dict]:
    """The review.posted records for this pull request, oldest first (read straight from the log).

    Only a review or a re-review counts (2.0.0-alpha.39); each carries the event's ``for``."""
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2.event_types import REVIEW_KINDS  # noqa: PLC0415

    out = []
    for event in cl.ordered_events(project):
        data = event.get("data") or {}
        if event.get("type") == "review.posted" and data.get("number") == number and data.get("repo") == repo_name \
                and data.get("kind") in REVIEW_KINDS:
            out.append({**data, "at": event.get("at"), "for": event.get("for")})
    return out


def done_commit(root: Path, head: str, path: str | None, line: int | None, since: str | None) -> str | None:
    """The newest commit after ``since`` up to ``head`` that changed the lines around ``path:line``, else None."""
    if not path or not line or not since or not head:
        return None
    if sg.git(root, "merge-base", "--is-ancestor", since, head).returncode != 0:
        return None
    path = path.lstrip("/")
    start = max(1, int(line) - AROUND)
    done = sg.git(root, "log", "--format=%H", f"-L{start},{int(line) + AROUND}:{path}", f"{since}..{head}")
    if done.returncode != 0:
        return None
    for text in done.stdout.splitlines():
        if _SHA.fullmatch(text.strip()):
            return text.strip()
    return None


def _status(thread: dict, author: str | None, done: str | None) -> tuple[str, list[str]]:
    flags = []
    who = author or "the author"
    if done:
        if not thread["resolved"]:
            flags.append("done, thread still active")
        return f"done {done[:12]}", flags
    if thread["resolved"]:
        if thread.get("declined"):
            return "declined", flags
        if thread.get("file") and thread.get("line"):
            flags.append("resolved, code unchanged")
        else:
            flags.append("changed, check it")
        return "agreed", flags
    if not thread.get("author"):
        return "open", flags
    if author and thread["author"] == author:
        return "waiting on the reviewer", flags
    if thread.get("first_line", "").rstrip().endswith("?"):
        return f"needs {who}", flags
    return f"waiting on {who}", flags


def read_threads(project: Path, number: int, name: str | None, mode: str | None) -> dict:
    ctx = rv.open_pr(project, number, name)
    root, pr = ctx["root"], ctx["pr"]
    ctx["refs"] = rv.refs(ctx)
    head = ctx["refs"]["head_sha"]
    reviews = recorded_reviews(project, number, ctx["repo"])
    since = reviews[-1]["head"] if reviews else None
    guessed = mode is None
    if mode is None:
        mode = "as-author" if sg.current(root) == pr.get("branch") else "as-reviewer"
    read = host_read.host_word(root, "pr-threads", [str(number)])
    rows = []
    for thread in read.get("threads") or []:
        done = done_commit(root, head, thread.get("file"), thread.get("line"), since) if head else None
        status, flags = _status(thread, pr.get("author"), done)
        rows.append({**thread, "status": status, "flags": flags})
    return {"ctx": ctx, "mode": mode, "guessed": guessed, "read": read, "rows": rows, "reviews": reviews,
            "since": since, "head": head}


def mine(row: dict, mode: str) -> bool:
    """Is the thread waiting on you in this mode?"""
    status = row["status"]
    if mode == "as-author":
        return (status.startswith(("waiting on", "needs")) and status != "waiting on the reviewer") or status == "open"
    return status == "waiting on the reviewer" or status.startswith("done") or status == "agreed"


def _place(row: dict) -> str:
    return f"{str(row['file']).lstrip('/')}:{row['line']}" if row.get("file") and row.get("line") else \
        (str(row.get("file") or "").lstrip("/") or "the pull request")


def _draft(row: dict, mode: str) -> str:
    if mode == "as-author":
        if row["status"].startswith("needs"):
            return f"I have not decided this yet; I will answer on {_place(row)} once I have."
        return f"I will change {_place(row)} for this and name the commit here."
    if row["status"].startswith("done"):
        return f"I read {row['status'][5:]} and the change on {_place(row)} answers my comment."
    return f"I read your note on {_place(row)}; here is my answer."


def ready(ctx: dict, rows: list[dict], number: int) -> tuple[str, list[str]]:
    pr = ctx["pr"]
    if pr.get("state") == "merged":
        return "merged", []
    reasons = []
    still = [row for row in rows if row["status"].startswith(("open", "waiting", "needs"))]
    if still:
        reasons.append(f"{len(still)} open thread{'s' if len(still) != 1 else ''}")
    agreed = [row for row in rows if row["status"] == "agreed"]
    if agreed:
        reasons.append(f"{len(agreed)} agreed, not done")
    if pr.get("draft"):
        reasons.append("draft")
    if pr.get("mergeable") is False:
        reasons.append("conflicts")
    checks = host_read.host_word(ctx["root"], "ci-status", [str(number)])
    failing = [row for row in checks.get("checks") or [] if row["state"] in ("fail", "cancelled")]
    if failing:
        reasons.append("failing check: " + ", ".join(row["name"] for row in failing))
    elif checks["read"] != "ok":
        reasons.append("checks not read")
    return ("no" if reasons else "yes"), reasons


def _words(rest: list[str], allowed: tuple[str, ...]) -> set[str]:
    extra = [word for word in rest if word not in allowed]
    if extra:
        raise EngineError(f"Refused: the words take {', '.join(allowed) or 'nothing more'}. Got {extra[0]}.")
    if len(set(rest) & set(MODES)) > 1:
        raise EngineError("Refused: say as-reviewer or as-author, not both.")
    return set(rest)


def threads_word(project: Path, number: int, name: str | None, rest: list[str]) -> dict:
    words = _words(rest, (*MODES, "since-last"))
    mode = next((word for word in MODES if word in words), None)
    found = read_threads(project, number, name, mode)
    ctx, rows, mode = found["ctx"], found["rows"], found["mode"]
    lines = [rv._head_line(ctx), f"Mode: {mode}" + (" (guessed: say as-reviewer or as-author to set it)."
                                                     if found["guessed"] else ".")]
    if found["read"]["read"] != "ok":
        last = found["reviews"][-1] if found["reviews"] else None
        lines.append(f"Threads not read: {found['read']['reason']}.")
        lines.append(f"Recorded state from {str(last['at'])[:10]}: {last['verdict']} at {str(last['head'])[:12]} by "
                     f"{last['reviewer']}." if last else "Recorded state: no review recorded for it.")
        return {"wrote": False, "number": number, "read": found["read"]["read"], "rows": [], "mode": mode,
                "text": "\n".join(lines) + "\n",
                "ending": rv.ending("Sign the host CLI in, then read the threads again:", "threads", number,
                                    ctx["repo"])}
    if "since-last" in words:
        if not found["since"]:
            lines.append("No review recorded for it yet; everything is new.")
        else:
            changed = sg.out(ctx["root"], "log", "--format=%h %s", f"{found['since']}..{found['head']}",
                             *rv.NOT_KIT).splitlines() \
                if found["head"] else []
            touched = set(sg.out(ctx["root"], "diff", "--name-only", f"{found['since']}..{found['head']}",
                                     *rv.NOT_KIT).splitlines()) \
                if found["head"] and changed else set()
            if not changed:
                lines.append("Nothing new since your last review.")
                rows = []
            else:
                lines.append(f"Since your last review at {found['since'][:12]}: {len(changed)} commit"
                             f"{'s' if len(changed) != 1 else ''}:")
                lines += [f"- {line}" for line in changed]
                rows = [row for row in rows if str(row.get("file") or "").lstrip("/") in touched
                        or row["status"].startswith("done")]
    counts: dict[str, int] = {}
    for row in rows:
        key = next(word for word in STATUS_ORDER if row["status"].startswith(word))
        counts[key] = counts.get(key, 0) + 1
    lines.append("Verdict: " + (", ".join(f"{counts[key]} {key}" for key in STATUS_ORDER if key in counts)
                                or "no threads") + ".")
    yours = [row for row in rows if mine(row, mode)]
    others = sorted((row for row in rows if not mine(row, mode)),
                    key=lambda row: [row["status"].startswith(word) for word in STATUS_ORDER].index(True))
    if yours:
        lines.append("Waiting on you:")
        lines += [f"- {row['status']}: {row.get('author') or 'someone'} on {_place(row)}: {row['first_line']}"
                  + (f" ({'; '.join(row['flags'])})" if row["flags"] else "") for row in yours]
    if others:
        lines.append("Other threads:")
        lines += [f"- {row['status']}: {row.get('author') or 'someone'} on {_place(row)}: {row['first_line']}"
                  + (f" ({'; '.join(row['flags'])})" if row["flags"] else "") for row in others]
    state, reasons = ready(ctx, found["rows"], number)
    lines.append(f"Ready: {state}" + (f" ({'; '.join(reasons)})" if reasons else "") + ".")
    drafts = [{"thread": row["id"], "text": _draft(row, mode)} for row in yours]
    if drafts:
        lines.append("Reply drafts (nothing is posted):")
        lines += [f"- {item['thread']}: {item['text']}" for item in drafts]
    return {"wrote": False, "number": number, "read": "ok", "mode": mode, "guessed": found["guessed"],
            "rows": rows, "yours": [row["id"] for row in yours], "ready": state, "reasons": reasons,
            "drafts": drafts, "text": "\n".join(lines) + "\n",
            "ending": rv.ending("Work the threads waiting on the author:", "fix-plan", number, ctx["repo"])
            if mode == "as-author" else rv.ending("Review the change:", "review", number, ctx["repo"])}


KINDS = ("fix", "decision", "pushback", "skip")


def plan_rows(rows: list[dict]) -> list[dict]:
    """One row per thread waiting on the author, fix first, then decision, then skip."""
    out = []
    for row in rows:
        status = row["status"]
        if status.startswith("needs"):
            kind, why = "decision", "a question: it is an open question, and no spec is edited"
        elif status.startswith("waiting on") and status != "waiting on the reviewer" or status == "open":
            kind, why = "fix", "open and not done: one commit on the head branch, a test when one was asked"
        elif status == "agreed":
            kind, why = "fix", "agreed but no commit changed the anchored lines"
        elif status == "declined":
            kind, why = "skip", "declined on the host"
        else:
            continue
        out.append({"thread": row["id"], "kind": kind, "why": why, "place": _place(row),
                    "text": row["first_line"]})
    return sorted(out, key=lambda item: KINDS.index(item["kind"]))


def fix_plan_word(project: Path, number: int, name: str | None, rest: list[str]) -> dict:
    _words(rest, ())
    found = read_threads(project, number, name, "as-author")
    ctx = found["ctx"]
    if found["read"]["read"] != "ok":
        raise EngineError(f"Refused: the threads could not be read: {found['read']['reason']}. No fix plan is made "
                          "from a guess.")
    rows = plan_rows(found["rows"])
    branch = ctx["pr"].get("branch")
    lines = [rv._head_line(ctx), f"Fix plan ({len(rows)} row{'s' if len(rows) != 1 else ''}):"]
    lines += [f"- {item['kind']}: {item['place']}: {item['text']} ({item['why']})" for item in rows] or \
        ["- nothing waits on the author"]
    lines += [f"Fixes are ordinary commits on {branch} (`commit`), one per fixed thread, a test when one was "
              "asked, never on a base branch. A fix reply names its commit; a pushback reply names none; a decision "
              "row stays an open question and edits no spec. You post the replies inside the threads; a reply is "
              "never recorded as a review.", "Apply this fix plan?"]
    return {"wrote": False, "number": number, "rows": rows, "question": "Apply this fix plan?",
            "text": "\n".join(lines) + "\n",
            "ending": rv.ending("Say which rows to change, then apply the plan one thread at a time:", "fix", number,
                                ctx["repo"])}
