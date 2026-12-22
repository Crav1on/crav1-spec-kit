"""``verify fix`` and ``verify bug`` (2.0.0-alpha.24; C103, C104). Both read-only: they write nothing.

From 2.0.0-alpha.28 the user types them as the build skill's ``fix-item`` and ``fix-bug``, routed here unchanged;
``seen ci`` (or the option word ``seen-in-ci``) is new.

- ``verify fix <slug> [<T>]``: the fix queue in inner-loop order (verify failed, then claimed done unverified,
  then stopped). Not in the queue: a task not built (it goes to ``build``) and acceptance with no task (it goes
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
RULES = (
    "Smallest fix only. Never edit spec.md, never weaken the failing check, no unrelated refactor.",
    "Before: rerun this row's evidence once and quote the failure.",
    "After, in the same turn: rerun the same evidence and the repository tests.",
    "Then record the new result with verify record; tick only after the merge (build tick).",
    "One item per turn, unless one cause covers several rows.",
)


def queue(rows: list[dict]) -> list[dict]:
    """The fix queue: failed, then claimed done unverified, then stopped; dependency order inside each."""
    return [row for word in QUEUE for row in rows if row["status"] == word]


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


def fix_word(project: Path, rest: list[str], name: str | None) -> dict:
    if len(rest) not in (1, 2):
        raise EngineError("Refused: verify fix takes the slice slug, then optional one task (T2).")
    slug = rest[0]
    found = vf.read(project, slug, name)
    items = queue(found["rows"])
    after_next = cl.run_next([("Get the result and the next step in one reply:", f"verify next {slug}")])
    if len(rest) == 2:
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
    branch = _branch(project, slug, name)
    item = items[0]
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
    if len(items) > 1:
        lines.append("Also in the queue: " + "; ".join(f"F{number} {other['handle']} ({other['text']})"
                                                      for number, other in enumerate(items[1:], 2)) + ".")
    ending = cl.run_next([("Fix it in a fresh worker, commit with the commit word, then record the new result:",
                           f"verify record {slug} {item['handle']} verified|failed how \"<the same evidence>\"")])
    return {"wrote": False, "slug": slug, "item": item["handle"], "branch": branch,
            "queue": [other["handle"] for other in items], "text": "\n".join(lines) + "\n", "ending": ending}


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


def _spec_skill() -> bool:
    """Whether the words table has built ``spec new-spec`` yet (2.0.0-alpha.27: the table, not the folder, says)."""
    return bool(words.word("spec", "new-spec").built)


def classify(bug: dict, rows: list[dict], has_spec: bool) -> tuple[str, str, str]:
    """(lane, why, run next) for one named bug. Reads the words and the slice's statuses only."""
    text, seen, slug = bug["bug"], bug["seen"], bug["slug"]
    nothing = "Run next: nothing needed now.\n"
    built = [row for row in rows if row["unit"]["word"] in ("done", "built")]
    if _FLAKY.search(text) and not _BLOCKING.search(text):
        return ("not a real bug", "a one-off flaky check is a note, unless you say it keeps blocking.", nothing)
    if seen == "verify" and bug["shipping"] != "yes":
        return ("fix queue", "a verify failure on work that is not shipping yet stays in the fix queue.",
                cl.run_next([("Take it from the fix queue, one gap at a time:", words.command("build", "fix-item", slug))]))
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
    specify = (words.run_next("Start the spec for it:", "spec", "new-spec") if _spec_skill()
               else "Run next: start a spec (the spec skill arrives in a later release).\n")
    if _SPEC.search(text):
        return ("Specify", "a spec miss: the spec is silent, or disagrees with how it ships.", specify)
    if not has_spec and seen in ("report", "production"):
        return ("Specify", "an outside defect with no spec: it starts in Specify.", specify)
    if _PLAN.search(text):
        return ("Plan", "a plan miss: the plan never named the file or the check.",
                "Run next: the plan step (it arrives in a later release).\n")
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
