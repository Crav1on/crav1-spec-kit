"""``build cause``: the shared root-cause page as engine words (2.0.0-alpha.37; A6 D1, D3, C104).

Every fix goes through one root cause. ``fix-bug``, ``fix-item``, the pull request review (2.0.0-alpha.39) and a
review finding that is a bug all come here. The bug is confirmed first, and only a confirmed cause reaches the fix
options:

1. reproduce it, or cite the evidence (a failing test, a log line, a verify row);
2. name the cause in one line;
3. record it: one ``nomination.recorded`` of kind bug with ``cause`` and ``evidence``.

Then one card offers the fix (the latest record of the nomination wins, so each pick records it again):

- **full** (recommended): remove the cause and add a regression test (``test``, required);
- **now**: a stopgap; the nomination is recorded with ``fix: now`` and stays open, tracking the leftover cause;
- **in steps**: the fix is planned as tasks of the spec (``task-add``), each linked to the nomination.

Words:

- ``build cause <slug> "<bug>" [seen <where>] [evidence "<text>" cause "<one line>"] [yes]``
- ``build cause <slug> <NM-xxxx> [evidence "<text>" cause "<one line>"] [yes]`` (a nominated bug or finding)
- ``build cause <slug> <NM-xxxx> full test "<the regression test>" [yes]``
- ``build cause <slug> <NM-xxxx> now [yes]``
- ``build cause <slug> <NM-xxxx> steps "<label>" "<label>"... [yes]``

Without ``yes`` a word prints what it would do and writes nothing. Nothing here closes a nomination: a fixed one
closes only through the shared close-check of 2.0.0-alpha.38, once it is both verified and merged.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ids
from crav1_2 import nominate as nm
from crav1_2 import ship_git as sg
from crav1_2 import words as wt
from crav1_2.claims import run_next
from crav1_2.errors import EngineError

FIXES = ("full", "now", "steps")  # the card's order: the recommended one first
CAUSE_MAX = 200
MAX_STEPS = 8
STEPS = ("1. Reproduce it, or cite the evidence (a failing test, a log line, a verify row).",
         "2. Name the cause in one line.",
         "3. Record it.")
CARD = {
    "full": "full (Recommended): remove the cause and add a regression test that fails before the fix and passes "
            "after.",
    "now": "now: a stopgap now; the nomination stays open with fix now and tracks the leftover cause.",
    "steps": "in steps: plan the fix as tasks of the spec, each linked to the nomination and tracked.",
}
# A nomination of these kinds can be a bug: a finding or a thread may report one.
CAN_BE_BUG = ("bug", "finding", "thread")
USAGE = ('build cause <slug> "<bug>"|<NM-xxxx> [seen <where>] [evidence "<text>" cause "<one line>"] | '
         'build cause <slug> <NM-xxxx> full test "<test>" | now | steps "<label>"...; the writes take yes')


def _take(words: list[str], key: str) -> str | None:
    if key not in words:
        return None
    at = words.index(key)
    if at + 1 >= len(words) or words.count(key) > 1:
        raise EngineError(f"Refused: say {key} once, with its value in quotes. Words: {USAGE}.")
    value = " ".join(words[at + 1].split())
    del words[at:at + 2]
    if not value:
        raise EngineError(f"Refused: {key} needs a value in quotes.")
    return value


def _take_seen(words: list[str]) -> str | None:
    from crav1_2.verify_fix import SEEN  # noqa: PLC0415

    seen = _take(words, "seen")
    for word in list(words):
        if word.startswith("seen-in-"):
            if seen is not None:
                raise EngineError("Refused: say where it was seen once.")
            seen = word[len("seen-in-"):]
            words.remove(word)
    if seen is not None and seen not in SEEN:
        raise EngineError(f"Refused: seen is one of {', '.join(SEEN)}.")
    return seen


def cause_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    if len(rest) < 2:
        raise EngineError(f"Refused: build cause takes the slug, then the bug in quotes or a nomination (NM-1JA6). "
                          f"Words: {USAGE}.")
    slug, words = rest[0], list(rest[1:])
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    subject = words.pop(0)
    rec = nm.find(state, subject) if nm.is_handle(subject) else None
    if rec is not None and words[:1] and words[0] in FIXES:
        return _fix(project, state, slug, rec, words[0], words[1:], yes)
    seen = _take_seen(words)
    evidence = _take(words, "evidence")
    cause = _take(words, "cause")
    if words:
        raise EngineError(f"Refused: after the bug: seen <where>, evidence \"<text>\" and cause \"<one line>\". "
                          f"Got {words[0]}. Words: {USAGE}.")
    if rec is not None:
        if rec.get("closed"):
            raise EngineError(f"Refused: {ids.handle(rec['nomination'])} is closed.")
        if rec.get("kind") not in CAN_BE_BUG:
            raise EngineError(f"Refused: {ids.handle(rec['nomination'])} is a {rec['kind']}, not a bug; the fix queue "
                              f"takes it as it is: `{wt.command('build', 'fix-item', slug)}`.")
        bug = rec["text"]
    else:
        bug = " ".join(subject.split())
        if not bug:
            raise EngineError("Refused: name the bug in quotes; the root-cause page confirms one bug you name.")
    if cause is None and evidence is None:
        return _confirm_first(state, slug, bug, rec, seen)
    if cause is None or evidence is None:
        raise EngineError("Refused: a confirmed cause needs both: evidence \"<how it was reproduced or cited>\" and "
                          "cause \"<the cause in one line>\".")
    if len(cause) > CAUSE_MAX:
        raise EngineError(f"Refused: name the cause in one line of at most {CAUSE_MAX} characters.")
    return _record_cause(project, state, slice_rec, slug, bug, rec, seen, evidence, cause, yes)


def _subject_words(slug: str, bug: str, rec: dict | None) -> str:
    return f"build cause {slug} " + (ids.handle(rec["nomination"]) if rec else f'"{bug}"')


def _confirm_first(state: dict, slug: str, bug: str, rec: dict | None, seen: str | None) -> dict:
    """No confirmed cause: the steps to confirm it, and no fix options."""
    lines = [f"Bug: {bug}"]
    if rec is not None:
        lines.append(f"Nominated: {nm.line(rec)}")
    if rec is not None and rec.get("cause"):
        return _card_result(state, slug, rec, f"{ids.handle(rec['nomination'])} already has a confirmed cause.",
                            wrote=False)
    if seen:
        lines.append(f"Seen: {seen}")
    lines += ["Confirm the cause first. The fix options open only for a confirmed cause.", *STEPS,
              "Fix options: none yet (no confirmed cause)."]
    ending = run_next([("Reproduce it or cite the evidence, name the cause in one line, then record it:",
                        _subject_words(slug, bug, rec) + ' evidence "<how it was reproduced or cited>" '
                                                         'cause "<the cause in one line>"')])
    return {"wrote": False, "slug": slug, "bug": bug, "confirmed": False, "options": [],
            "text": "\n".join(lines) + "\n", "ending": ending}


def _record_cause(project, state, slice_rec, slug, bug, rec, seen, evidence, cause, yes) -> dict:
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415

    if rec is not None:
        new = nm.again(rec, cause=cause, evidence=evidence)
        if rec.get("kind") != "bug":
            new["data"]["kind"] = "bug"  # a finding or thread with a confirmed cause is a bug now
    else:
        data = {"kind": "bug", "text": bug, "cause": cause, "evidence": evidence}
        if slice_rec:
            data["slice"] = slice_rec["slice"]
        else:
            data["ref"] = nm.spec_ref(slug, "no tasks yet")
        if seen:
            data["ref"] = (data.get("ref", "") + "; " if data.get("ref") else "") + f"seen in {seen}"
        new = nm.record(data)
    handle = ids.handle(new["data"]["nomination"])
    what = f"the confirmed cause of {handle}: {cause} (evidence: {nm.cut(evidence, 80)})"
    if not yes:
        return {"wrote": False, "slug": slug, "bug": bug, "confirmed": False, "options": [],
                "text": f"Bug: {bug}\nWould record {what}. Would append nomination.recorded. Wrote nothing.\n"
                        "Fix options: after the cause is recorded.\n",
                "ending": run_next([("Say yes to record the cause; the skill adds yes to the same words:",
                                     _subject_words(slug, bug, rec) + f' evidence "{evidence}" cause "{cause}" yes')])}
    append_events(project, [new])
    state = show_state(project)
    return _card_result(state, slug, nm.find(state, new["data"]["nomination"]), f"Recorded {what}.")


def fix_card() -> str:
    """The fix-bug card in outcome words: each option says what it does; kit-lint checks its wording (C003)."""
    return "Card: How is it fixed?\n" + "".join(f"- {CARD[word]}\n" for word in FIXES)


def _card_result(state: dict, slug: str, rec: dict, lead: str, *, wrote: bool = True) -> dict:
    """The fix card. Reached only with a confirmed cause on record."""
    if not rec.get("cause"):
        raise AssertionError("the fix card needs a confirmed cause")
    handle = ids.handle(rec["nomination"])
    lines = [lead, f"Bug: {rec['text']}", f"Cause: {rec['cause']}", f"Evidence: {rec.get('evidence') or 'none'}"]
    if rec.get("fix"):
        lines.append(f"Fix picked: {rec['fix']}")
    lines.append(fix_card().rstrip("\n"))
    ending = run_next([("Pick one; full names its regression test:",
                        f'build cause {slug} {handle} full test "<the regression test>"')])
    return {"wrote": wrote, "slug": slug, "nomination": rec["nomination"], "handle": handle, "confirmed": True,
            "options": list(FIXES), "text": "\n".join(lines) + "\n", "ending": nm.with_line(ending, state, slug)}


def _fix(project: Path, state: dict, slug: str, rec: dict, fix: str, words: list[str], yes: bool) -> dict:
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415

    handle = ids.handle(rec["nomination"])
    if rec.get("closed"):
        raise EngineError(f"Refused: {handle} is closed.")
    if not rec.get("cause"):
        raise EngineError(f"Refused: {handle} has no confirmed cause yet, so it has no fix options. Confirm it "
                          f"first: `build cause {slug} {handle} evidence \"<how it was reproduced or cited>\" cause "
                          f"\"<the cause in one line>\"`.")
    if fix == "full":
        test = _take(words, "test")
        if words:
            raise EngineError(f'Refused: full takes test "<the regression test>" and nothing else. Got {words[0]}.')
        if not test:
            raise EngineError(f"Refused: a full fix removes the cause and adds a regression test. Name it: `build "
                              f"cause {slug} {handle} full test \"<the regression test>\"`.")
        events = [nm.again(rec, fix="full", test=test)]
        what = f"fix {handle} in full: remove the cause ({rec['cause']}) and add the regression test {test}"
        after = run_next([("Fix it in a fresh worker, one item at a time:",
                           wt.command("build", "fix-item", slug, handle))])
    elif fix == "now":
        if words:
            raise EngineError(f"Refused: now takes no other words. Got {words[0]}.")
        events = [nm.again(rec, fix="now")]
        what = (f"fix {handle} now with a stopgap; {handle} stays open with fix now and tracks the leftover cause "
                f"({rec['cause']})")
        after = run_next([("Make the stopgap in a fresh worker; the cause stays nominated:",
                           wt.command("build", "fix-item", slug, handle))])
    else:
        return _steps(project, state, slug, rec, words, yes)
    if not yes:
        return {"wrote": False, "slug": slug, "nomination": rec["nomination"], "fix": fix,
                "text": f"Would {what}. Would append nomination.recorded. Wrote nothing.\n",
                "ending": run_next([("Say yes to record it; the skill adds yes to the same words:",
                                     f"build cause {slug} {handle} {fix}"
                                     + (f' test "{events[0]["data"]["test"]}"' if fix == "full" else "") + " yes")])}
    append_events(project, events)
    return {"wrote": True, "slug": slug, "nomination": rec["nomination"], "fix": fix,
            "appended": ["nomination.recorded"], "text": f"Did: {what}.\n",
            "ending": nm.with_line(after, show_state(project), slug)}


def _steps(project: Path, state: dict, slug: str, rec: dict, labels: list[str], yes: bool) -> dict:
    """The fix in steps: one task per label, in order (each after the one before), linked to the nomination."""
    from crav1_2 import task_add  # noqa: PLC0415
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415

    handle = ids.handle(rec["nomination"])
    labels = [" ".join(label.split()) for label in labels]
    if not labels or any(not label for label in labels):
        raise EngineError(f"Refused: steps takes one label in quotes per task, in order: `build cause {slug} {handle} "
                          "steps \"<label>\" \"<label>\"`.")
    if len(labels) > MAX_STEPS:
        raise EngineError(f"Refused: at most {MAX_STEPS} steps at once; plan the rest with the walk.")
    if len({label.casefold() for label in labels}) != len(labels):
        raise EngineError("Refused: two steps have the same label.")
    first = task_add.plan(project, [slug, labels[0]])
    number = int(first["handle"][1:])
    shown = [f"T{number + at} {label}" + (f" (after T{number + at - 1})" if at else "")
             for at, label in enumerate(labels)]
    what = f"plan {handle} in {len(labels)} steps, each linked to {handle}: " + "; ".join(shown)
    if not yes:
        quoted = " ".join(f'"{label}"' for label in labels)
        return {"wrote": False, "slug": slug, "nomination": rec["nomination"], "fix": "steps",
                "text": f"Would {what}. Would append task.created and task.changed (links) per step, then "
                        f"nomination.recorded (fix steps). Wrote nothing.\n",
                "ending": run_next([("Say yes to cut the tasks; the skill adds yes to the same words:",
                                     f"build cause {slug} {handle} steps {quoted} yes")])}
    made: list[str] = []
    for at, label in enumerate(labels):
        found = task_add.plan(project, [slug, label, *(["after", made[-1]] if made else [])])
        task_id = found["events"][-1]["data"]["task"]
        links = nm.event("task.changed", {"task": task_id, "links": [rec["nomination"]]})
        append_events(project, [*found["events"], links])
        made.append(found["handle"])
    append_events(project, [nm.again(rec, fix="steps")])
    task_add._view(project, slug)
    state = show_state(project)
    after = run_next([("Build the first step in a fresh worker:", wt.command("build", "build-task", slug, made[0]))])
    return {"wrote": True, "slug": slug, "nomination": rec["nomination"], "fix": "steps", "tasks": made,
            "appended": ["task.created", "task.changed"] * len(made) + ["nomination.recorded"],
            "text": f"Did: {what}.\n", "ending": nm.with_line(after, state, slug)}


def bug_nomination(state: dict, task_id: str) -> dict | None:
    """The bug nomination a task was cut from (its links), when it has a confirmed cause; else None."""
    task = (state.get("tasks") or {}).get(task_id) or {}
    for link in task.get("links") or []:
        rec = (state.get("nominations") or {}).get(link)
        if rec and rec.get("kind") == "bug" and rec.get("cause"):
            return rec
    return None


def cause_line(state: dict, task_id: str) -> str | None:
    """The root-cause line of a task cut from a bug, for the task card; None for any other task."""
    rec = bug_nomination(state, task_id)
    if rec is None:
        return None
    return f"Root cause ({ids.handle(rec['nomination'])}): {rec['cause']}"


__all__ = ["cause_word", "cause_line", "bug_nomination", "FIXES"]
