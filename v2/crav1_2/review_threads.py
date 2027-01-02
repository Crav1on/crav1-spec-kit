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

from crav1_2 import cards as shared_cards
from crav1_2 import host_read
from crav1_2 import review as rv
from crav1_2 import ship_git as sg
from crav1_2.errors import EngineError
from crav1_2.event_types import THREAD_STATUSES

MODES = ("as-reviewer", "as-author")
STATUS_ORDER = ("waiting on", "needs", "open", "agreed", "done", "declined")
_SHA = re.compile(r"^[0-9a-f]{40}$")
AROUND = 2
# A posted reply that promises a change (C003): the fix plan card leads with keeping it.
PROMISE = re.compile(r"(?i)\b(?:I will|I'll|we will|we'll|will (?:fix|add|change|update|rename|remove|handle|do))\b")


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


def script_status(row: dict, recorded: dict | None = None) -> str:
    """The thread's status in the five words of ``thread.recorded`` (2.0.0-alpha.39), set by script, never typed.

    Resolved on the host is resolved; a done commit on an active thread, or the pull request's author on their own
    thread, waits on the reviewer; a reply the signed-in user recorded is answered; nobody named is open; the rest
    waits on the author."""
    status = row["status"]
    if row.get("resolved"):
        return "resolved"
    if status.startswith("done") or status == "waiting on the reviewer":
        return "waiting-on-reviewer"
    if recorded and recorded.get("status") == "answered":
        return "answered"
    if status == "open":
        return "open"
    return "waiting-on-author"


def recorded_threads(project: Path, number: int, repo_name: str | None) -> dict:
    """The latest ``thread.recorded`` of each thread of this pull request, by thread id (2.0.0-alpha.39)."""
    from crav1_2.repo import show_state  # noqa: PLC0415
    from crav1_2.review_post import reviews  # noqa: PLC0415

    state = show_state(project)
    prs = {rec["pr"] for rec in (state.get("prs") or {}).values()
           if rec.get("number") == number and rec.get("repo") == repo_name}
    prs |= {item["pr"] for item in reviews(state, number, repo_name)}
    return {str(rec["thread"]): rec for rec in (state.get("threads") or {}).values() if rec.get("pr") in prs}


def read_threads(project: Path, number: int, name: str | None, mode: str | None) -> dict:
    ctx = rv.open_pr(project, number, name)
    root, pr = ctx["root"], ctx["pr"]
    ctx["refs"] = rv.refs(ctx)
    head = ctx["refs"]["head_sha"]
    reviews = recorded_reviews(project, number, ctx["repo"])
    # The signed-in host user (2.0.0-alpha.39), never the pull request's author, says who "you" are.
    me = host_read.signed_in(root)
    # The request point is your own latest review (2.0.0-alpha.39): for you (repo.by_user) and by your login (else
    # your git name), never the newest review of anyone.
    from crav1_2.repo import git_user  # noqa: PLC0415

    user = git_user(project)
    who = me or sg.out(root, "config", "user.name") or user
    yours = [item for item in reviews if user and item.get("for") == user and item.get("reviewer") == who]
    since = yours[-1]["head"] if yours else None
    guessed = mode is None
    how = None
    if mode is None and me and pr.get("author_login"):
        mode = "as-author" if me == pr["author_login"] else "as-reviewer"
        how = f"the signed-in user {me} {'is' if mode == 'as-author' else 'is not'} the pull request's author"
    elif mode is None:
        mode = "as-author" if sg.current(root) == pr.get("branch") else "as-reviewer"
        how = "the head branch " + ("is" if mode == "as-author" else "is not") + " checked out here"
    read = host_read.host_word(root, "pr-threads", [str(number)])
    recorded = recorded_threads(project, number, ctx["repo"])
    rows = []
    for thread in read.get("threads") or []:
        done = done_commit(root, head, thread.get("file"), thread.get("line"), since) if head else None
        status, flags = _status(thread, pr.get("author"), done)
        row = {**thread, "status": status, "flags": flags}
        row["state"] = script_status(row, recorded.get(str(thread.get("id"))))
        rows.append(row)
    return {"ctx": ctx, "mode": mode, "guessed": guessed, "how": how, "read": read, "rows": rows,
            "reviews": reviews, "since": since, "head": head, "me": me, "recorded": recorded}


def mine(row: dict, mode: str, me: str | None = None) -> bool:
    """Is the thread waiting on you in this mode? As a reviewer with a signed-in user, only your own threads."""
    status = row["status"]
    if mode == "as-author":
        return (status.startswith(("waiting on", "needs")) and status != "waiting on the reviewer") or status == "open"
    if me and row.get("login") and row["login"] != me:
        return False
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
    lines = [rv._head_line(ctx), f"Mode: {mode}" + (f" (guessed: {found['how']}; say as-reviewer or as-author to "
                                                     "set it)." if found["guessed"] else ".")]
    lines.append(f"Signed in as {found['me']}." if found["me"] else "No signed-in host user was read; the mode and "
                 "the threads waiting on you are not checked against one.")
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
    states = {state: sum(1 for row in rows if row["state"] == state) for state in THREAD_STATUSES}
    if rows:
        lines.append("States (set by script): " + ", ".join(f"{count} {state}" for state, count in states.items()
                                                              if count) + ".")
    me = found["me"]
    yours = [row for row in rows if mine(row, mode, me)]
    others = sorted((row for row in rows if not mine(row, mode, me)),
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
    return {"wrote": False, "number": number, "read": "ok", "mode": mode, "guessed": found["guessed"], "me": me,
            "states": states,
            "rows": rows, "yours": [row["id"] for row in yours], "ready": state, "reasons": reasons,
            "drafts": drafts, "text": "\n".join(lines) + "\n",
            "ending": rv.ending("Work the threads waiting on the author:", "fix-plan", number, ctx["repo"])
            if mode == "as-author" else rv.ending("Review the change:", "review", number, ctx["repo"])}


KINDS = ("fix", "decision", "pushback", "skip")


def promises(recorded: dict, me: str | None) -> dict[str, str]:
    """The replies you recorded as posted that promise a change, by thread. Only your own login counts."""
    return {thread: rec["reply"] for thread, rec in recorded.items()
            if me and rec.get("login") == me and rec.get("reply") and PROMISE.search(rec["reply"])}


def plan_rows(rows: list[dict], promised: dict[str, str] | None = None) -> list[dict]:
    """One row per thread waiting on the author, fix first, then decision, then skip.

    A thread whose posted reply promised a change is a fix row that comes first, whatever the host says (C003)."""
    out = []
    promised = promised or {}
    for row in rows:
        status = row["status"]
        if str(row["id"]) in promised:
            out.append({"thread": row["id"], "kind": "fix", "why": "your posted reply promised it",
                        "place": _place(row), "text": row["first_line"], "promise": promised[str(row["id"])]})
            continue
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
    return sorted(out, key=lambda item: (not item.get("promise"), KINDS.index(item["kind"])))


def plan_card(rows: list[dict], branch: str | None) -> str:
    """The fix plan card in outcome words; a promise a posted reply made is kept first (C003)."""
    where = branch or "the head branch"
    kept = [row for row in rows if row.get("promise")]
    lines = [f"Promised: {row['promise']} (thread {row['thread']})" for row in kept]
    if kept:
        which = f"thread {kept[0]['thread']}" if len(kept) == 1 else f"the {len(kept)} promised threads"
        first = (f"- **Keep the promise: fix {which} on {where} (Recommended)** (`yes`): one commit on {where} per fix "
                 "row, the promised ones first; you post the replies in the threads. Why: your posted reply said so.")
    else:
        first = (f"- **Yes, fix on {where} (Recommended)** (`yes`): one commit on {where} per fix row; you post the "
                 "replies in the threads. Why: each row waits on you.")
    lines += ["Card: Apply this fix plan?", first,
              "- **Change something** (`change-something`): nothing is committed yet and the rows are shown again. "
              f"{shared_cards.CHANGE_HINT} thread 104 pushback",
              f"- **Not now** (`not-now`): nothing is committed on {where} and nothing is posted."]
    return shared_cards.checked("\n".join(lines) + "\n")


def fix_plan_word(project: Path, number: int, name: str | None, rest: list[str]) -> dict:
    _words(rest, ())
    found = read_threads(project, number, name, "as-author")
    ctx = found["ctx"]
    if found["read"]["read"] != "ok":
        raise EngineError(f"Refused: the threads could not be read: {found['read']['reason']}. No fix plan is made "
                          "from a guess.")
    rows = plan_rows(found["rows"], promises(found["recorded"], found["me"]))
    branch = ctx["pr"].get("branch")
    lines = [rv._head_line(ctx), f"Fix plan ({len(rows)} row{'s' if len(rows) != 1 else ''}):"]
    lines += [f"- {item['kind']}: {item['place']}: {item['text']} ({item['why']})"
              + (f" Promised: {item['promise']}" if item.get("promise") else "") for item in rows] or \
        ["- nothing waits on the author"]
    lines += [f"Fixes are ordinary commits on {branch} (`commit`), one per fixed thread, a test when one was "
              "asked, never on a base branch. A fix reply names its commit; a pushback reply names none; a decision "
              "row stays an open question and edits no spec. You post the replies inside the threads; a reply is "
              "never recorded as a review: `review thread <pr> <thread> reply \"<text>\"` records it on the thread. "
              "`review nominate <pr>` puts the fix rows in the fix queue for fix-item.", "Apply this fix plan?"]
    return {"wrote": False, "number": number, "rows": rows, "question": "Apply this fix plan?",
            "text": "\n".join(lines) + "\n", "card_text": plan_card(rows, branch),
            "ending": rv.ending("Say which rows to change, then apply the plan one thread at a time:", "fix", number,
                                ctx["repo"])}


# Writing (2.0.0-alpha.39): a thread as the script read it, and the code fixes nominated for fix-item ---------------


def _thread_row(found: dict, thread: str) -> dict:
    if found["read"]["read"] != "ok":
        raise EngineError(f"Refused: the threads could not be read: {found['read']['reason']}. Nothing is recorded "
                          "from a guess.")
    row = next((row for row in found["rows"] if str(row.get("id")) == thread), None)
    if row is None:
        ids = ", ".join(str(row.get("id")) for row in found["rows"]) or "none"
        raise EngineError(f"Refused: pull request {found['ctx']['number']} has no thread {thread}. Threads: {ids}.")
    return row


def thread_word(project: Path, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    """``review thread <pr> <thread> [reply "<text>"] [yes]``: one ``thread.recorded`` (2.0.0-alpha.39, A9 D2).

    The status is set by script from the host read (answered when a reply is recorded on an unresolved thread); the
    login is the signed-in host user, and none refuses. The reply is outside text, so it passes ``review plain``."""
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415
    from crav1_2.review_post import _pr_id, check_plain  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    words = list(rest)
    if not words or words[0] == "reply":
        raise EngineError('Refused: review thread takes the thread, then optional reply "<text>", as in '
                          '`review thread 41 PRRT_x reply "I named the timeout in the fix commit."`.')
    thread, reply = words[0], None
    if words[1:]:
        if words[1] != "reply" or len(words) < 3:
            raise EngineError(f'Refused: after the thread, review thread takes reply "<text>". Got {words[1]}.')
        reply = " ".join(" ".join(words[2:]).split())
        check_plain(reply, "the reply")
    found = read_threads(project, number, name, None)
    row = _thread_row(found, thread)
    if not found["me"]:
        raise EngineError("Refused: no signed-in host user was read, and a thread record names the signed-in login. "
                          "Sign the host CLI in (gh auth login, or az login), then run the same words again.")
    ctx = found["ctx"]
    status = row["state"]
    if reply and status != "resolved":
        status = "answered"
    data = {"pr": _pr_id(show_state(project), number, ctx["repo"]), "thread": thread, "status": status,
            "login": found["me"], **({"reply": reply} if reply else {})}
    what = (f"thread {thread} on {_place(row)} as {status} for {found['me']}" + (f", with the reply: {reply}"
                                                                                  if reply else ""))
    if not yes:
        return {"wrote": False, "number": number, "thread": thread, "status": status, "login": found["me"],
                "text": f"Would record {what}. Appends thread.recorded; nothing is posted. Wrote nothing.\n",
                "ending": rv.ending("Say yes to record exactly this; the skill adds yes to the same words:", "thread",
                                    number, ctx["repo"])}
    append_events(project, [event("thread.recorded", data)])
    return {"wrote": True, "number": number, "thread": thread, "status": status, "login": found["me"],
            "appended": ["thread.recorded"], "text": f"Recorded {what}. Appended thread.recorded.\n",
            "ending": rv.ending("See where the pull request stands:", "status", number, ctx["repo"])}


def thread_ref(number: int, repo_name: str | None, thread: object) -> str:
    """The nomination ref of one pull request thread (2.0.0-alpha.39)."""
    return f"pull request {number}" + (f" in {repo_name}" if repo_name else "") + f" thread {thread}"


def nominate_word(project: Path, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    """``review nominate <pr> [yes]``: each fix row of the fix plan as ``nomination.recorded`` kind thread, so
    fix-item takes it (2.0.0-alpha.39, A6 D9). A thread already nominated and open is not nominated again."""
    from crav1_2 import nominate as nm  # noqa: PLC0415
    from crav1_2 import words as wt  # noqa: PLC0415
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415

    _words(rest, ())
    found = read_threads(project, number, name, "as-author")
    if found["read"]["read"] != "ok":
        raise EngineError(f"Refused: the threads could not be read: {found['read']['reason']}. Nothing is nominated "
                          "from a guess.")
    ctx = found["ctx"]
    state = show_state(project)
    sl = rv.slice_files(project, state, ctx["pr"].get("branch"), ctx["repo"])
    open_refs = {rec.get("ref") for rec in nm.open_nominations(state)}
    new, already = [], []
    for item in plan_rows(found["rows"]):
        if item["kind"] != "fix":
            continue
        ref = thread_ref(number, ctx["repo"], item["thread"])
        if ref in open_refs:
            already.append(ref)
            continue
        data = {"kind": "thread", "text": nm.cut(f"{item['place']}: {item['text']}", 400), "ref": ref}
        if sl["record"] and sl["record"].get("slice"):
            data["slice"] = sl["record"]["slice"]
        new.append(nm.record(data))
    lines = [f"- {nm.cut(rec['data']['text'])} ({rec['data']['ref']})" for rec in new]
    said = (f"{len(already)} already nominated and open, not again.\n" if already else "")
    if not new:
        return {"wrote": False, "number": number, "nominated": [], "already": already,
                "text": "Nothing to nominate: no fix row waits on the author" + (" that is not nominated already"
                                                                                  if already else "") + ".\n" + said,
                "ending": "Run next: nothing needed now.\n"}
    if not yes:
        return {"wrote": False, "number": number, "nominated": [], "already": already,
                "text": f"Would nominate {len(new)} thread fix{'es' if len(new) != 1 else ''} for fix-item "
                        f"(nomination.recorded, kind thread):\n" + "\n".join(lines) + "\n" + said + "Wrote nothing.\n",
                "ending": rv.ending("Say yes to nominate exactly these; the skill adds yes to the same words:",
                                    "nominate", number, ctx["repo"])}
    append_events(project, new)
    handles = [nm.ids.handle(rec["data"]["nomination"]) for rec in new]
    slug = sl["slug"]
    return {"wrote": True, "number": number, "nominated": handles, "already": already,
            "appended": ["nomination.recorded"] * len(new),
            "text": f"Nominated {len(new)}: {', '.join(handles)}.\n" + "\n".join(lines) + "\n" + said,
            "ending": wt.run_next("Take them from the fix queue, one fresh worker per item:", "build", "fix-item",
                                  *([slug] if slug else []))}
