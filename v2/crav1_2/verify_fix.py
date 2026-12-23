"""``verify fix`` and ``verify bug`` (2.0.0-alpha.24; C103, C104). Both read-only: they write nothing.

From 2.0.0-alpha.28 the user types them as the build skill's ``fix-item`` and ``fix-bug``, routed here unchanged;
``seen ci`` (or the option word ``seen-in-ci``) is new.

- ``verify fix <slug> [<T>|<NM-xxxx>]``: the fix queue in inner-loop order (verify failed, then claimed done
  unverified, then stopped; since 2.0.0-alpha.37 the open nominations follow, oldest first, A7 D3). A nominated bug
  with no confirmed cause goes to the root-cause page (``build cause``) first. Not in the queue: a task not built (it goes to ``build``) and acceptance with no task (it goes
  to the plan). It prints one item, its latest verify row, the branch to fix on (a base branch is refused) and
  the rules; the fix itself is a fresh worker's, committed with ``commit`` and recorded with
  ``verify record``. No ``fix-log.md``: the handover and the verify row carry the before and the after.
- ``verify bug <slug> "<bug>" [seen verify|report|production|ci] [shipping yes|no] [breaks "<text>"]``: classifies
  one bug the user named and names its lane (Specify, Plan, Build, CI check), or says it is not a real bug, or that
  it stays in the fix queue or with host setup. It never starts the lane. Since 2.0.0-alpha.37 the Build and CI
  check lanes go to the shared root-cause page (``build cause``): no fix before a confirmed cause.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import claims as cl
from crav1_2 import ship_git as sg
from crav1_2 import verify as vf
from crav1_2 import words
from crav1_2.errors import EngineError

QUEUE = (vf.FAILED, vf.CLAIMED, vf.STOPPED)
# Where a bug was seen. ci (2.0.0-alpha.28): a failing check on the pull request; since 2.0.0-alpha.37 it has its
# own lane, CI check, which goes to the root-cause page (build cause) unless it is a one-off flake or a host setting.
SEEN = ("verify", "report", "production", "ci")
CI_LANE = "CI check"
# The settled fix rule (decision 50, 51; 2.0.0-alpha.37): the smallest change that removes the confirmed cause.
FIX_RULE = "the smallest change that removes the confirmed cause"
RULES = (
    f"Make {FIX_RULE}. Never edit spec.md, never weaken the failing check, no unrelated refactor.",
    "Before: rerun this row's evidence once and quote the failure.",
    "After, in the same turn: rerun the same evidence and the repository tests.",
    "Then record the new result with verify record; tick only after the merge (build tick).",
    "One fresh worker per item, one item per turn, unless one cause covers several rows.",
)
# A nominated item (2.0.0-alpha.37) has no verify row of its own yet: its rules say what proves it instead.
NOMINATION_RULES = (
    f"Make {FIX_RULE}. Never edit spec.md, never weaken a check, no unrelated refactor.",
    "Before: show the item happens (rerun the evidence, or read the cited thread, finding or note) and quote it.",
    "After, in the same turn: rerun the same evidence and the repository tests.",
    "It closes only through the shared close-check (2.0.0-alpha.38), once it is both verified and merged; "
    "never close it as fixed by hand.",
    "One fresh worker per item, one item per turn.",
)
NOMINATED = "nominated"


def queue(rows: list[dict], nominations: list[dict] | None = None) -> list[dict]:
    """The fix queue (2.0.0-alpha.37, A7 D3): failed, then claimed done unverified, then stopped, dependency order
    inside each; then the open nominations, oldest first."""
    tasks = [row for word in QUEUE for row in rows if row["status"] == word]
    return tasks + [nomination_item(rec) for rec in nominations or []]


def nomination_item(rec: dict) -> dict:
    """One open nomination as a fix-queue item."""
    from crav1_2 import ids  # noqa: PLC0415

    return {"task": None, "nomination": rec["nomination"], "handle": ids.handle(rec["nomination"]),
            "label": rec["text"], "status": NOMINATED, "text": f"nominated {rec['kind']}", "rec": rec}


def _branch(project: Path, slug: str, name: str | None) -> str:
    root, _repo_name = sg.code_root(project, name)
    here = sg.current(root)
    if here is None:
        raise EngineError(f"Refused: the head is detached. Fix on a work branch: `{sg.command_for('branch', slug)}` "
                          f"or fix/{slug}.")
    if sg.is_base(here, sg.default_branch(root, sg.remote(root))):
        raise EngineError(f"Refused: {here} is a base branch; a fix is never made there. Make a work branch: "
                          f"`{sg.command_for('branch', slug)}`, or fix/{slug}.")
    return here


def _read(project: Path, slug: str, name: str | None) -> dict:
    """The slice's verify rows and its open nominations. A spec with only nominations (no tasks yet) has no rows."""
    from crav1_2 import nominate as nm  # noqa: PLC0415

    state, slice_rec = sg.slice_of(project, slug)
    nominations = nm.for_slug(state, slug)
    if slice_rec is None and nominations:
        if name:
            sg.code_root(project, name)
        return {"state": state, "slice": None, "rows": [], "no_task": [], "nominations": nominations}
    return {**vf.read(project, slug, name), "nominations": nominations}


def fix_word(project: Path, rest: list[str], name: str | None) -> dict:
    from crav1_2 import nominate as nm  # noqa: PLC0415

    if len(rest) not in (1, 2):
        raise EngineError("Refused: verify fix takes the slice slug, then optional one task (T2) or nomination "
                          "(NM-1JA6).")
    slug = rest[0]
    found = _read(project, slug, name)
    items = queue(found["rows"], found["nominations"])
    after_next = nm.with_line(words.run_next("Get the result and the next step in one reply:", "verify",
                                             "verify-tasks", slug),
                              found["state"], slug) if found["slice"] else "Run next: nothing needed now.\n"
    if len(rest) == 2 and nm.is_handle(rest[1]):
        rec = nm.find(found["state"], rest[1])
        item = next((other for other in items if other.get("nomination") == rec["nomination"]), None)
        if item is None:
            why = "closed" if rec.get("closed") else f"not nominated for {slug}"
            raise EngineError(f"Refused: {ids_handle(rec)} is {why}; there is nothing to fix here.")
        items = [item] + [other for other in items if other is not item]
    elif len(rest) == 2:
        task = sg.task_refs(found["state"], {"slice": found["slice"]}, [rest[1]], slug)[0]
        row = next((item for item in found["rows"] if item["task"] == task), None)
        if row is None:
            raise EngineError(f"Refused: {rest[1]} is removed from {slug}; there is nothing to fix.")
        if row not in items:
            if row["status"] in (vf.NOT_BUILT, vf.WAITING):
                where = (f"{row['handle']} is {row['status']}: it goes to build, not to the fix queue.",
                         cl.run_next([("Build it, one fresh worker per task:", words.command("build", "build-branch", slug))]))
            else:
                where = (f"{row['handle']} is verified: nothing to fix.", after_next)
            return {"wrote": False, "slug": slug, "item": None, "queue": [item["handle"] for item in items],
                    "text": where[0] + "\n", "ending": where[1]}
        items = [row] + [item for item in items if item is not row]
    if not items:
        lines = ["Nothing in the fix queue."]
        builds = [row["handle"] for row in found["rows"] if row["status"] in (vf.NOT_BUILT, vf.WAITING)]
        if builds:
            lines.append(f"Not built ({', '.join(builds)}): goes to build, not to the fix queue.")
        if found["no_task"]:
            lines.append("Acceptance with no task (" + ", ".join(item["id"] for item in found["no_task"])
                         + "): goes to the plan (the plan step arrives in a later release).")
        return {"wrote": False, "slug": slug, "item": None, "queue": [], "text": "\n".join(lines) + "\n",
                "ending": after_next}
    item = items[0]
    if item["status"] == NOMINATED:
        return _nomination_fix(project, slug, name, item, items, found["state"])
    branch = _branch(project, slug, name)
    row = item["row"] or {}
    if row and item["status"] in (vf.FAILED, vf.CLAIMED):
        latest = f"{row['result']}: {row['how']} ({row['at'][:10] if row.get('at') else 'no date'})"
    else:
        latest = "none" if not row else f"{row['result']}: {row['how']}"
    evidence = row.get("how") if row else None
    lines = [f"Fix F1: {item['handle']} {vf.cut(item['label'], 80)} ({item['text']})",
             f"Latest verify row: {latest}",
             f"Evidence to rerun: {evidence or 'none yet: find the check that proves the task, and name it'}",
             f"Fix on: {branch}", "Rules:"]
    lines += [f"- {rule}" for rule in RULES]
    lines += _also(items)
    ending = cl.run_next([("Fix it in a fresh worker, commit with the commit word, then record the new result:",
                           f"verify record {slug} {item['handle']} verified|failed how \"<the same evidence>\"")])
    from crav1_2 import nominate as nm  # noqa: PLC0415

    return {"wrote": False, "slug": slug, "item": item["handle"], "branch": branch,
            "queue": [other["handle"] for other in items], "text": "\n".join(lines) + "\n",
            "ending": nm.with_line(ending, found["state"], slug)}


def ids_handle(rec: dict) -> str:
    from crav1_2 import ids  # noqa: PLC0415

    return ids.handle(rec["nomination"])


def _also(items: list[dict]) -> list[str]:
    if len(items) < 2:
        return []
    return ["Also in the queue: " + "; ".join(f"F{number} {other['handle']} ({other['text']})"
                                              for number, other in enumerate(items[1:], 2)) + "."]


def _nomination_fix(project: Path, slug: str, name: str | None, item: dict, items: list[dict], state: dict) -> dict:
    """One nominated item: a bug goes to the root-cause page until its cause is confirmed; anything else, and a
    confirmed bug, goes to one fresh worker with the rules. Nothing is closed here (alpha.38's close-check is)."""
    from crav1_2 import nominate as nm  # noqa: PLC0415

    rec = item["rec"]
    handle = item["handle"]
    head = [f"Fix F1: {handle} {vf.cut(item['label'], 80)} ({item['text']})",
            f"Ref: {rec.get('ref') or 'none'}"]
    queued = [other["handle"] for other in items]
    if rec["kind"] == "bug" and not rec.get("cause"):
        lines = head + ["Cause: not confirmed. The root-cause page comes first: no fix before a confirmed cause."]
        lines += _also(items)
        ending = cl.run_next([("Confirm the cause on the root-cause page:",
                               f"build cause {slug} {handle} evidence \"<how it was reproduced or cited>\" "
                               f"cause \"<the cause in one line>\"")])
        return {"wrote": False, "slug": slug, "item": handle, "queue": queued, "text": "\n".join(lines) + "\n",
                "ending": nm.with_line(ending, state, slug)}
    if rec.get("fix") == "steps":
        lines = head + [f"Cause: {rec.get('cause')}", "Fix: in steps; each step is a task, built as any task.",
                        *_also(items)]
        ending = cl.run_next([("Build its steps, one fresh worker per task:",
                               words.command("build", "build-branch", slug))])
        return {"wrote": False, "slug": slug, "item": handle, "queue": queued, "text": "\n".join(lines) + "\n",
                "ending": nm.with_line(ending, state, slug)}
    branch = _branch(project, slug, name)
    lines = list(head)
    if rec.get("cause"):
        lines += [f"Cause: {rec['cause']}", f"Evidence to rerun: {rec.get('evidence') or 'none'}"]
    else:
        lines.append("Evidence to rerun: none yet: read the cited item and name the check that shows it")
    fix = rec.get("fix")
    if fix == "full":
        lines.append(f"Fix: full; remove the cause and add the regression test {rec.get('test')}.")
    elif fix == "now":
        lines.append("Fix: now, a stopgap; the item stays nominated and tracks the leftover cause.")
    lines += [f"Fix on: {branch}", "Rules:", *(f"- {rule}" for rule in NOMINATION_RULES), *_also(items)]
    ending = cl.run_next([("Fix it in one fresh worker, commit with the commit word, then take the next item:",
                           words.command("build", "fix-item", slug))])
    return {"wrote": False, "slug": slug, "item": handle, "branch": branch, "queue": queued,
            "text": "\n".join(lines) + "\n", "ending": nm.with_line(ending, state, slug)}


# The bug lane (C104) ------------------------------------------------------------------

_FLAKY = re.compile(r"\b(flaky|flakes|intermittent\w*|sometimes|once|random(?:ly)?)\b", re.I)
_BLOCKING = re.compile(r"\bkeeps? blocking\b", re.I)
_HOST = re.compile(r"\b(host setting|secret|environment variable|variable group|service connection|"
                   r"permission|pipeline setting|app setting)s?\b", re.I)
_SPEC = re.compile(r"\bspec\b.*\b(silent|says nothing|does not say|doesn't say|disagree\w*|missing|wrong|"
                   r"contradict\w*)\b|\bnot in the spec\b", re.I)
_PLAN = re.compile(r"\bplan\b.*\b(never named|did not name|didn't name|missed|forgot|missing)\b|"
                   r"\bnot in the plan\b", re.I)
_DESIGN = re.compile(r"\b(design gap|design question|undecided|not decided)\b", re.I)
_TASK = re.compile(r"\bT(\d+)\b")


def _bug_words(rest: list[str]) -> dict:
    if not rest:
        raise EngineError("Refused: verify bug takes the slice slug, then the bug in quotes.")
    out: dict = {"slug": rest[0], "bug": None, "seen": None, "shipping": None, "breaks": None}
    words = list(rest[1:])
    if words and words[0] not in ("seen", "shipping", "breaks"):
        out["bug"] = " ".join(words.pop(0).split())
    if not out["bug"]:
        raise EngineError("Refused: name the bug in quotes, as in verify bug <slug> \"<what goes wrong>\". "
                          "It classifies one bug you name; it does not go hunting for bugs.")
    while words:
        key = words.pop(0)
        if key.startswith("seen-in-"):  # the build fix-bug option word (2.0.0-alpha.28): seen-in-ci
            key, value = "seen", key[len("seen-in-"):]
            if out["seen"] is not None:
                raise EngineError("Refused: say where it was seen once.")
        else:
            if key not in ("seen", "shipping", "breaks") or out[key] is not None or not words:
                raise EngineError(f"Refused: after the bug: seen {'|'.join(SEEN)}, shipping yes|no, "
                                  f"breaks \"<text>\", each once. Got {key}.")
            value = words.pop(0)
        if key == "seen" and value not in SEEN:
            raise EngineError(f"Refused: seen is one of {', '.join(SEEN)}.")
        if key == "shipping" and value not in ("yes", "no"):
            raise EngineError("Refused: shipping is yes or no.")
        out[key] = " ".join(value.split())
    return out


def _built_or_nothing(why: str, skill: str, word: str, *args: str) -> str:
    """The ``Run next:`` ending for one built word of the table, or nothing needed now while it is not built
    (2.0.0-alpha.47: an ending names only what runs today, never a later release)."""
    if not words.word(skill, word).built:
        return "Run next: nothing needed now.\n"
    return words.run_next(why, skill, word, *args)


def classify(bug: dict, rows: list[dict], has_spec: bool) -> tuple[str, str, str]:
    """(lane, why, run next) for one named bug. Reads the words and the slice's statuses only."""
    text, seen, slug = bug["bug"], bug["seen"], bug["slug"]
    nothing = "Run next: nothing needed now.\n"
    built = [row for row in rows if row["unit"]["word"] in ("done", "built")]
    if _FLAKY.search(text) and not _BLOCKING.search(text):
        return ("not a real bug", "a one-off flaky check is a note, unless you say it keeps blocking.", nothing)
    if seen == "verify" and bug["shipping"] != "yes":
        return ("fix queue", "a verify failure on work that is not shipping yet stays in the fix queue.",
                words.run_next("Take it from the fix queue, one gap at a time:", "build", "fix-item", slug))
    named = {f"T{number}" for number in _TASK.findall(text)}
    unfinished = [row["handle"] for row in rows if row["handle"] in named and row["status"] in
                  (vf.NOT_BUILT, vf.WAITING, vf.STOPPED)]
    if unfinished:
        return ("not a real bug", f"{', '.join(unfinished)} is not finished; it stays that task.", nothing)
    if _HOST.search(text):
        return ("host setup", "a missing or wrong host setting stays with host setup: name the setting and set "
                "it there; nothing is run from here.", nothing)
    if seen == "ci":
        return (CI_LANE, "a failing check on the pull request: confirm its cause on the root-cause page, then fix "
                "it on the pull request's own branch.", cause_next(slug, text, seen))
    if _DESIGN.search(text) and not built:
        return ("not a real bug", "a design gap found before build stays in the spec.", nothing)
    specify = _built_or_nothing("Start the spec for it:", "spec", "new-spec")
    if _SPEC.search(text):
        return ("Specify", "a spec miss: the spec is silent, or disagrees with how it ships.", specify)
    if not has_spec and seen in ("report", "production"):
        return ("Specify", "an outside defect with no spec: it starts in Specify.", specify)
    if _PLAN.search(text):
        return ("Plan", "a plan miss: the plan never named the file or the check.",
                _built_or_nothing("Plan it again, so the plan names the file and the check:", "walk", "make-plan",
                                  slug))
    return ("Build", "a verify miss or a broken implementation against a right spec and plan.",
            cause_next(slug, text, seen))


def cause_next(slug: str, text: str, seen: str | None) -> str:
    """The root-cause page for a bug in the build lane (2.0.0-alpha.37): confirm the cause before any fix."""
    where = f" seen {seen}" if seen else ""
    return cl.run_next([("Confirm the cause first on the root-cause page; only then are the fix options offered:",
                         f'build cause {slug} "{text}"{where}')])


def bug_word(project: Path, rest: list[str], name: str | None) -> dict:
    bug = _bug_words(rest)
    slug = bug["slug"]
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    if bug["seen"] is None:
        question = (f"Where was it seen? Choose one: verify (a verify row failed), report (someone reported it), "
                    f"production (it happens in production), ci (a check failed on the pull request).")
        return {"wrote": False, "slug": slug, "bug": bug["bug"], "question": question, "options": list(SEEN),
                "text": f"Bug: {bug['bug']}\n{question}\n",
                "ending": cl.run_next([("Answer with one word; the skill adds it to the same words:",
                                        f"verify bug {slug} \"{bug['bug']}\" seen {'|'.join(SEEN)}")])}
    rows = []
    if slice_rec:
        rows = vf.task_rows(state, slice_rec["slice"], cl.ordered_events(project))
    has_spec = vf.acceptance(project, slug) is not None
    lane, why, ending = classify(bug, rows, has_spec)
    lines = [f"Bug: {bug['bug']}", f"Seen: {bug['seen']}", f"Breaks: {bug['breaks'] or 'not said'}",
             f"Lane: {lane}", f"Why: {why}"]
    return {"wrote": False, "slug": slug, "bug": bug["bug"], "lane": lane, "why": why,
            "text": "\n".join(lines) + "\n", "ending": ending}
