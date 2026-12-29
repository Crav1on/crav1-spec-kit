"""``question``: the engine word of the walk's open-questions words (2.0.0-alpha.35, A11 D6, A2 D12, decision 42).

One shared open-questions function, read from the event log only. Each word takes a target: a spec slug,
``for-design <topic>`` or ``all-open``.

- ``question list <target>`` (``list-questions``, C053, C023): the open questions with their holds and the
  passages matched to them, the questions asked of the user that are still open, the passages of captured notes
  whose words may answer a question (``questions.match_answer``; link-notes records the match), the approvals
  still waiting, and a count per person. Writes nothing.
- ``question settle <target> [after <Q>]`` (``settle-questions``, C043): one card for the next open question.
  ``question settle <target> answer [yes]`` reads one JSON object on stdin, ``{"question", "answer", "section"?,
  "contradicts"?, "source"?}``: without yes the preview, with yes the answer folded into the spec section by
  ``answer_fold`` through the guarded spec write (C044), or a ``**Conflict:**`` line under the quoted line when the
  answer contradicts it (C045), then ``question.answered`` and, when the question was held, ``question.unheld how:
  answered``. A design question has no spec: only the events.
- ``question hold <Q> scope <full|S#> [waits-for <text>] [yes]`` (``hold-tasks``, C073): previews which tasks the
  hold covers now, and with yes appends ``question.held``.
- ``question approval <slug>`` (``record-approval``, C046) lists the approvals; ``question approval <slug> request
  <role> holds <T>... [yes]`` appends ``approval.requested``; ``question approval <slug> <AP> role <role> who
  <person> [quote <text>] [yes]`` appends ``approval.recorded`` with the named person's yes. The role must be the
  requested one: one role's yes never clears another role's approval (the fold keeps that rule too), and the
  caller's own records are told apart through ``repo.by_user``.

Without ``yes`` every writing word prints what it would append and writes nothing. Every event gets its ``for``
from the git user (``repo.append_events``).
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import ids
from crav1_2 import view_model as vm
from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.approval_gate import gate_line
from crav1_2.errors import EngineError
from crav1_2.event_types import HOLD_SCOPE

ALL_OPEN = "all-open"
FOR_DESIGN = "for-design"
USAGE = {
    "list": "question list <slug> | for-design <topic> | all-open",
    "settle": "question settle <slug> | for-design <topic> | all-open [after <Q>] [answer] [yes]",
    "hold": "question hold <Q> scope <full|S#> [waits-for <text>] [yes]",
    "approval": "question approval <slug> [request <role> holds <T>...] [<AP> role <role> who <person> "
                "[source <link|mail|meeting> said-on <date>] [quote <text>] [accepted-on <date>]] "
                "[<AP> clear material-change <why>] [gate merge|verify|ready|walk [skip reason <text>]] [yes]",
}
NOBODY = "nobody named yet"


# ---------------------------------------------------------------- reading


def _state(project: Path) -> tuple[dict, list[dict]]:
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415

    require_init(project)
    events = read_events(project)
    return fold_events(events), events


def _take_yes(words: list[str]) -> tuple[list[str], bool]:
    yes = bool(words) and words[-1] == "yes"
    return (words[:-1] if yes else words), yes


def target(state: dict, words: list[str]) -> dict:
    """The target of a question word: a spec slug, for-design <topic>, or all-open. Refused when it names none."""
    from crav1_2.design import resolve  # noqa: PLC0415
    from crav1_2.questions import open_questions  # noqa: PLC0415

    if words == [ALL_OPEN]:
        return {"kind": "all", "args": [ALL_OPEN], "shown": "every spec and design topic",
                "rows": open_questions(state=state)}
    if words and words[0] == FOR_DESIGN:
        topic = " ".join(words[1:]).strip()
        design = resolve(state, topic) if topic else None
        if design is None:
            raise EngineError(f"Refused: there is no design topic {topic or '(none named)'}. Say `for-design "
                              "<topic>` with a topic the design session has.")
        name = (state.get("designs") or {}).get(design, {}).get("topic") or topic
        return {"kind": "design", "design": design, "args": [FOR_DESIGN, topic], "shown": f"design topic {name}",
                "rows": open_questions(state=state, design=design)}
    if len(words) == 1 and words[0] in vm.slices_by_slug(state):
        return {"kind": "spec", "slug": words[0], "args": [words[0]], "shown": f"spec {words[0]}",
                "rows": open_questions(state=state, slug=words[0])}
    said = " ".join(words) or "(nothing)"
    raise EngineError(f"Refused: {said} is not a target. Say a spec slug the log has, `for-design <topic>`, or "
                      f"`{ALL_OPEN}`.")


def find_question(state: dict, word: str) -> dict:
    """One question by its handle (Q-1A2B) or its id."""
    found = [rec for rec in (state.get("questions") or {}).values()
             if not rec.get("missing") and word in (rec["question"], ids.handle(rec["question"]))]
    if not found:
        raise EngineError(f"Refused: no question is named {word}. `list-questions` shows the handles.")
    if len(found) > 1:
        raise EngineError(f"Refused: {word} names {len(found)} questions; say its full id.")
    return found[0]


def _hold_text(hold: dict) -> str:
    scope = "every task of the spec" if hold["scope"] == "full" else f"the tasks of step {hold['scope']}"
    return f"holds {scope}" + (f", waits for {hold['waits_for']}" if hold.get("waits_for") else "")


def _where(row: dict) -> str:
    if row.get("spec"):
        return f"spec {row['spec']}"
    if row.get("design"):
        return f"design topic {row['design']}"
    return "no spec yet"


def _may_answer(state: dict, rows: list[dict]) -> dict[str, list[str]]:
    """question id -> passages (note#p-NNN) whose answer words match it and are not linked to it yet (C023)."""
    from crav1_2.questions import match_answer  # noqa: PLC0415

    out: dict[str, list[str]] = {}
    for note in sorted((state.get("notes") or {}).values(), key=lambda rec: rec.get("note", "")):
        for passage in note.get("passage_list") or []:
            text = passage.get("answers") or (passage.get("quote") if passage.get("label") == "answer" else None)
            if not text:
                continue
            ref = f"{note.get('note')}#{passage.get('id')}"
            for hit in match_answer(text, rows):
                linked = {f"{item.get('note')}#{item.get('passage')}" for item in hit.get("matches") or []}
                if ref not in linked and ref not in out.setdefault(hit["id"], []):
                    out[hit["id"]].append(ref)
    return out


def _open_approvals(state: dict, slug: str | None) -> list[dict]:
    slices = vm.slices_by_slug(state)
    want = (slices.get(slug) or {}).get("slice") if slug else None
    found = [rec for rec in (state.get("approvals") or {}).values()
             if not rec.get("recorded") and not rec.get("missing") and (want is None or rec.get("slice") == want)]
    return sorted(found, key=lambda rec: (rec.get("at", ""), rec["approval"]))


def list_word(project: Path, args: list[str]) -> dict:
    """``question list <target>``: read-only."""
    state, _events = _state(project)
    picked = target(state, list(args))
    rows = picked["rows"]
    handles = vm.task_handles(state)
    may = _may_answer(state, rows)
    lines = [f"Open questions for {picked['shown']} (read from the event log; wrote nothing)", ""]
    if not rows:
        lines.append("No open question.")
    per_person: dict[str, int] = {}
    shown_rows = []
    for row in rows:
        handle = ids.handle(row["id"])
        who = row.get("who") or NOBODY
        per_person[who] = per_person.get(who, 0) + 1
        holds = [_hold_text(hold) for hold in row["holds"]]
        lines.append(f"- {handle}: {row['question']} ({_where(row)}; for {who}; "
                     + ("; ".join(holds) if holds else "holds nothing") + ")")
        matched = [f"{item.get('note')}#{item.get('passage')}" for item in row.get("matches") or []]
        if matched:
            lines.append("  Matched: " + ", ".join(matched) + " (link-notes records the answer)")
        if may.get(row["id"]):
            lines.append("  May answer it: " + ", ".join(may[row["id"]]) + " (not linked yet)")
        shown_rows.append({**row, "handle": handle, "may_answer": may.get(row["id"], [])})
    asked = [rec for rec in (state.get("asked") or {}).values() if rec.get("status") == "open"
             and not rec.get("missing")]
    asked.sort(key=lambda rec: (rec.get("at", ""), rec["asked"]))
    if asked:
        lines += ["", "Asked of you, still open:"]
        lines += [f"- {ids.handle(rec['asked'])}: {rec.get('text')} (from {rec.get('who')})" for rec in asked]
    approvals = _open_approvals(state, picked.get("slug"))
    if approvals:
        lines += ["", "Approvals waiting:"]
        for rec in approvals:
            held = ", ".join(handles.get(task, ids.handle(task)) for task in rec.get("holds") or []) or "no task"
            lines.append(f"- {ids.handle(rec['approval'])}: the yes of {rec.get('role')} (holds {held})")
        lines.append("A yes for an approval is not an answer: record it with "
                     f"`{wt.command('walk', 'record-approval', picked.get('slug') or '<slug>')}`.")
    if per_person:
        lines += ["", "Per person: " + ", ".join(f"{who} {count}" for who, count in sorted(per_person.items()))]
    lines.append("")
    if rows:
        ending = wt.run_next("Settle them one card at a time:", "walk", "settle-questions", *picked["args"])
    else:
        ending = wt.run_next("Nothing to settle. See which tasks are ready:", "walk", "ready-check",
                             picked.get("slug") or "<slug>")
    return {"wrote": False, "target": picked["kind"], "questions": shown_rows,
            "asked": [{"asked": rec["asked"], "handle": ids.handle(rec["asked"]), "text": rec.get("text"),
                       "who": rec.get("who")} for rec in asked],
            "approvals": [rec["approval"] for rec in approvals], "per_person": per_person,
            "text": "\n".join(lines) + "\n", "ending": ending}


# ---------------------------------------------------------------- settle


def _card(row: dict, left: int) -> str:
    handle = ids.handle(row["id"])
    holds = "; ".join(_hold_text(hold) for hold in row["holds"]) or "it holds nothing"
    return (f"Card: {row['question']} ({handle}, {_where(row)}; for {row.get('who') or NOBODY}; {holds})\n"
            f"- answer (Recommended when you have it): say the answer in one line; it goes into the right section "
            f"of the spec and the question closes{', with its hold' if row['holds'] else ''}.\n"
            "- keep-open: nothing is written; the next question comes.\n"
            "- hold-tasks: hold the tasks it blocks until it is answered.\n"
            f"{left} more open after this one.\n")


def settle_word(project: Path, args: list[str], payload: dict | None) -> dict:
    """``question settle <target> [after <Q>]`` shows one card; with ``answer`` it folds one answer."""
    words, yes = _take_yes(list(args))
    answering = bool(words) and words[-1] == "answer"
    if answering:
        words.pop()
    after = None
    if len(words) >= 2 and words[-2] == "after":
        after, words = words[-1], words[:-2]
    state, _events = _state(project)
    picked = target(state, words)
    rows = picked["rows"]
    if answering:
        return _settle_answer(project, state, picked, payload or {}, yes)
    if after:
        at = next((index for index, row in enumerate(rows) if after in (row["id"], ids.handle(row["id"]))), None)
        rows = rows[at + 1:] if at is not None else rows
    if not rows:
        return {"wrote": False, "question": None, "text": f"No open question left for {picked['shown']}.\n",
                "ending": wt.run_next("Nothing left to settle. See which tasks are ready:", "walk", "ready-check",
                                      picked.get("slug") or "<slug>")}
    row = rows[0]
    return {"wrote": False, "question": row["id"], "handle": ids.handle(row["id"]), "card_text": _card(row, len(rows) - 1),
            "text": "Wrote nothing.\n",
            "ending": wt.run_next("Say the answer; the skill passes it on stdin with answer, then yes:", "walk",
                                  "settle-questions", *picked["args"])}


def _one_line(payload: dict, key: str, required: bool = False) -> str | None:
    value = payload.get(key)
    if value is None or value == "":
        if required:
            raise EngineError(f"Refused: the answer JSON needs {key}.")
        return None
    if not isinstance(value, str) or "\n" in value.strip() or len(value) > 2000:
        raise EngineError(f"Refused: {key} must be one line of text.")
    return " ".join(value.split())


def _not_an_approval_yes(state: dict, word: str, answer: str) -> None:
    """C046 (1.x add-to-spec fact.md): a yes for an approval is not an answer and never an ``Approved:`` spec line;
    it is recorded with record-approval as ``approval.recorded``. Refused before anything is written."""
    found = next((rec for rec in (state.get("approvals") or {}).values()
                  if not rec.get("missing") and word in (rec["approval"], ids.handle(rec["approval"]))), None)
    if found is None and not re.match(r"^\s*(?:-\s*)?Approved:", answer or ""):
        return
    slug = next((name for name, item in vm.slices_by_slug(state).items()
                 if found and item["slice"] == found.get("slice")), None) or "<slug>"
    handle = ids.handle(found["approval"]) if found else "<AP>"
    role = found.get("role") if found else "<role>"
    raise EngineError(f"Refused: a yes for an approval is not an answer, and no `Approved:` line is written into the "
                      f"spec. Record it with record-approval: `{wt.command('walk', 'record-approval', slug)}`, then "
                      f"`record-approval {slug} {handle} role \"{role}\" who \"<person>\" quote \"<their words>\"`. "
                      "Wrote nothing.")


def _settle_answer(project: Path, state: dict, picked: dict, payload: dict, yes: bool) -> dict:
    from crav1_2 import answer_fold  # noqa: PLC0415
    from crav1_2.paths import guarded_write, spec_rel  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    extra = sorted(set(payload) - {"question", "answer", "section", "contradicts", "source"})
    if extra:
        raise EngineError("Refused: the answer JSON takes question, answer, section, contradicts and source; not "
                          + ", ".join(extra) + ".")
    word = _one_line(payload, "question", True)
    answer = _one_line(payload, "answer", True)
    _not_an_approval_yes(state, word, answer)
    rec = find_question(state, word)
    row = next((item for item in picked["rows"] if item["id"] == rec["question"]), None)
    if row is None:
        raise EngineError(f"Refused: {word} is not an open question of {picked['shown']}.")
    handle = ids.handle(row["id"])
    folded = None
    rel = spec_rel(row["spec"]) if row.get("spec") else None
    if rel:
        path = project / rel
        if not path.is_file():
            raise EngineError(f"Refused: {rel} is not there. The answer goes into the spec; make the spec first.")
        folded = answer_fold.fold(path.read_text(encoding="utf-8"), handle, row["question"], answer,
                                  section=_one_line(payload, "section"), contradicts=_one_line(payload, "contradicts"),
                                  source=_one_line(payload, "source"))
    events = [event("question.answered", {"question": row["id"], "answer": answer})]
    if row["holds"]:
        events.append(event("question.unheld", {"question": row["id"], "how": "answered"}))
    kinds = " and ".join(item["type"] for item in events)
    if folded is None:
        what = f"no spec holds {handle} ({_where(row)}), so only the log changes"
    elif folded["kind"] == "conflict":
        what = (f"the answer contradicts a spec line, so it is not overwritten: one Conflict line goes under "
                f"\"{folded['quote']}\" in {rel}, naming both sources")
    else:
        what = f"one line goes into {folded['section']} of {rel}: {folded['line']}"
    if not yes:
        return {"wrote": False, "question": row["id"], "fold": folded,
                "text": f"Would settle {handle}: {what}. Would append {kinds}. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to write exactly this; the skill adds yes to the same words:",
                                      "walk", "settle-questions", *picked["args"])}
    if folded is not None:
        guarded_write(project, rel, folded["text"].encode("utf-8"))
    append_events(project, events)
    return {"wrote": True, "question": row["id"], "fold": folded, "appended": [item["type"] for item in events],
            "paths": [rel] if folded else [],
            "text": f"Settled {handle}: {what.replace('goes', 'went', 1)}. Appended {kinds}.\n",
            "ending": wt.run_next("Take the next open question:", "walk", "settle-questions", *picked["args"])}


# ---------------------------------------------------------------- hold


def hold_word(project: Path, args: list[str]) -> dict:
    """``question hold <Q> scope <full|S#> [waits-for <text>] [yes]``: the preview, then question.held."""
    from crav1_2 import holds as hl  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    words, yes = _take_yes(list(args))
    if len(words) < 3 or words[1] != "scope":
        raise EngineError(f"Refused: hold-tasks takes a question, then scope full or a step. Words: `{USAGE['hold']}`.")
    waits = None
    if "waits-for" in words:
        at = words.index("waits-for")
        waits = " ".join(" ".join(words[at + 1:]).split()) or None
        words = words[:at]
        if not waits:
            raise EngineError("Refused: waits-for needs the pull request or release it waits for, in plain words.")
    if len(words) != 3 or not HOLD_SCOPE.fullmatch(words[2]):
        raise EngineError(f"Refused: the scope is full or a spec step like S2. Words: `{USAGE['hold']}`.")
    state, _events = _state(project)
    rec = find_question(state, words[0])
    handle = ids.handle(rec["question"])
    if rec.get("status") == "answered":
        raise EngineError(f"Refused: {handle} is answered; an answered question holds nothing.")
    if not rec.get("slice"):
        raise EngineError(f"Refused: {handle} has no spec yet, so it holds no task.")
    scope = words[2]
    hold = {"question": rec["question"], "scope": scope, "slice": rec["slice"]}
    handles = vm.task_handles(state)
    tasks = [f"{vm.label(state, task)} ({handles.get(task, ids.handle(task))})" for task in hl.held_tasks(state, hold)]
    covered = ", ".join(tasks) if tasks else "no open task yet (a task of that scope added later is held too)"
    data = {"question": rec["question"], "scope": scope, **({"waits_for": waits} if waits else {})}
    shown = (f"hold {handle} ({rec.get('text')}) on {'every task of the spec' if scope == 'full' else 'step ' + scope}"
             + (f", waiting for {waits}" if waits else "") + f". It holds now: {covered}")
    slug = next((name for name, item in vm.slices_by_slug(state).items() if item["slice"] == rec["slice"]), None)
    if not yes:
        return {"wrote": False, "question": rec["question"], "tasks": tasks, "event": data,
                "text": f"Would {shown}. Would append question.held. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to hold exactly these; the skill adds yes to the same words:", "walk",
                                      "hold-tasks", handle, "scope", scope)}
    append_events(project, [event("question.held", data)])
    return {"wrote": True, "question": rec["question"], "tasks": tasks, "appended": ["question.held"],
            "text": f"Did: {shown}. Appended question.held.\n",
            "ending": wt.run_next("See which tasks are ready now:", "walk", "ready-check", slug or "<slug>")}


# ---------------------------------------------------------------- approvals


def _task_ids(state: dict, slice_id: str, words: list[str]) -> list[str]:
    by_handle = {vm.task_handles(state).get(rec["task"]): rec["task"] for rec in vm.slice_tasks(state, slice_id)}
    out = []
    for word in words:
        task = by_handle.get(word) or (word if word in (state.get("tasks") or {}) else None)
        if task is None:
            raise EngineError(f"Refused: {word} is not a task of this spec.")
        if task not in out:
            out.append(task)
    return out


def _same(one: str | None, other: str | None) -> bool:
    return " ".join(str(one or "").split()).casefold() == " ".join(str(other or "").split()).casefold()


def approval_word(project: Path, args: list[str]) -> dict:
    """``question approval <slug> ...``: list, request, or record one role's yes."""
    from crav1_2.repo import append_events, by_user, git_user  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    words, yes = _take_yes(list(args))
    if not words:
        raise EngineError(f"Refused: record-approval takes a spec slug. Words: `{USAGE['approval']}`.")
    state, events = _state(project)
    slug = words[0]
    slice_rec = vm.slices_by_slug(state).get(slug)
    if slice_rec is None:
        raise EngineError(f"Refused: {slug} is not a spec the log has.")
    rest = words[1:]
    handles = vm.task_handles(state)
    user = git_user(project)
    mine = {item["data"].get("approval") for item in by_user(events, user) if item["type"] == "approval.recorded"}
    if not rest:
        rows = sorted((rec for rec in (state.get("approvals") or {}).values()
                       if rec.get("slice") == slice_rec["slice"] and not rec.get("missing")),
                      key=lambda rec: (rec.get("at", ""), rec["approval"]))
        lines = [f"Approvals for spec {slug} (read from the event log; wrote nothing)", ""]
        for rec in rows:
            held = ", ".join(handles.get(task, ids.handle(task)) for task in rec.get("holds") or []) or "no task"
            done = rec.get("recorded")
            state_text = (f"yes recorded from {done.get('who') or done.get('role')}"
                          + (" (you recorded it)" if rec["approval"] in mine else "") if done else "waiting")
            lines.append(f"- {ids.handle(rec['approval'])}: the yes of {rec.get('role')}, holds {held}: {state_text}")
            # C046: the recorded yes keeps its source and both dates; a cleared yes stays, above its Cleared mark.
            for old in rec.get("voided") or []:
                lines.append(f"  {approved_line(old)} (no longer counts)")
                lines.append(f"  Cleared: {old['cleared']['on']}, material change: {old['cleared']['why']}")
            if done:
                lines.append(f"  {approved_line(done)}")
            for skip in rec.get("skipped") or []:
                lines.append(f"  {gate_line(state, skip)}")
        if not rows:
            lines.append("No approval is requested.")
        records = [{"approval": rec["approval"], "role": rec.get("role"), "holds": list(rec.get("holds") or []),
                    "recorded": dict(rec["recorded"]) if rec.get("recorded") else None,
                    "line": approved_line(rec["recorded"]) if rec.get("recorded") else None,
                    "cleared": list(rec.get("cleared") or []), "skipped": list(rec.get("skipped") or [])}
                   for rec in rows]
        return {"wrote": False, "approvals": [rec["approval"] for rec in rows], "records": records,
                "text": "\n".join(lines) + "\n",
                "ending": wt.run_next("See which tasks are ready:", "walk", "ready-check", slug)}
    if rest[0] == "request":
        if "holds" not in rest or rest.index("holds") < 2:
            raise EngineError(f"Refused: request takes a role, then holds and the tasks. Words: `{USAGE['approval']}`.")
        at = rest.index("holds")
        role = " ".join(rest[1:at])
        tasks = _task_ids(state, slice_rec["slice"], rest[at + 1:])
        if not tasks:
            raise EngineError("Refused: an approval holds at least one task.")
        data = {"approval": ids.new_id("approval"), "role": role, "holds": tasks, "slice": slice_rec["slice"]}
        shown = f"request the yes of {role}, holding " + ", ".join(handles.get(task, task) for task in tasks)
        if not yes:
            return {"wrote": False, "event": data, "text": f"Would {shown}. Would append approval.requested. Wrote "
                                                            "nothing.\n",
                    "ending": wt.run_next("Say yes to request it; the skill adds yes to the same words:", "walk",
                                          "record-approval", slug)}
        append_events(project, [event("approval.requested", data)])
        return {"wrote": True, "approval": data["approval"], "appended": ["approval.requested"],
                "text": f"Did: {shown}. Appended approval.requested.\n",
                "ending": wt.run_next("See which tasks are ready:", "walk", "ready-check", slug)}
    if rest[0] == "gate":
        return gate_word(project, state, events, slug, slice_rec, rest[1:], yes)
    return _record(project, state, slug, slice_rec, rest, yes, mine)


GATE_NEXT = {"merge": ("ship", "merge-pr"), "verify": ("verify", "verify-tasks"), "ready": ("walk", "ready-check"),
             "walk": ("build", "build-branch")}


def gate_word(project: Path, state: dict, events: list[dict], slug: str, slice_rec: dict, rest: list[str],
              yes: bool) -> dict:
    """``record-approval <slug> gate merge|verify|ready|walk [tasks <T>...] [repo <name>] [skip reason <text>] [yes]``
    (C046, 1.x gate_skip.py): an implied approval for a test-only, docs-only or chore-only change, else one card,
    wait or skip with a typed reason. A passed gate appends approval.skipped and one spec Trace line."""
    from crav1_2 import approval_gate as ag  # noqa: PLC0415
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.event_types import APPROVAL_GATES  # noqa: PLC0415
    from crav1_2.names import PROJECT_DIR  # noqa: PLC0415
    from crav1_2.repo import append_events, git_user  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415

    usage = f"`record-approval {slug} gate merge|verify|ready|walk [tasks <T>...] [skip reason \"<reason>\"]`"
    words, name = sg.take_repo(list(rest))
    if not words or words[0] not in APPROVAL_GATES:
        raise EngineError(f"Refused: gate takes merge, verify, ready or walk. Words: {usage}.")
    gate, words = words[0], words[1:]
    reason = None
    if "skip" in words:
        at = words.index("skip")
        tail = words[at + 1:]
        if tail[:1] != ["reason"] or not " ".join(tail[1:]).strip():
            raise EngineError("Refused: a skip needs the user's typed reason: `skip reason \"<reason>\"`. A skip "
                              "without a reason is not a skip; never a silent skip. Wrote nothing.")
        reason, words = " ".join(" ".join(tail[1:]).split()), words[:at]
    tasks = None
    if words:
        if words[0] != "tasks" or len(words) < 2:
            raise EngineError(f"Refused: say the tasks of the step after tasks. Words: {usage}.")
        tasks = _task_ids(state, slice_rec["slice"], words[1:])
    try:
        root = sg.code_root(project, name)[0]
    except EngineError:
        root = None
    rows = ag.check(state, events, slice_rec["slice"], tasks, root)
    implied = [row for row in rows if row["result"] == "implied"]
    asked = [row for row in rows if row["result"] == "ask"]
    if not rows:
        if reason:
            raise EngineError(f"Refused: no approval holds this step of {slug}, so there is nothing to skip.")
        return {"wrote": False, "gate": gate, "rows": [], "text": "No approval holds this step. Wrote nothing.\n",
                "ending": wt.run_next("Go on:", *GATE_NEXT[gate], slug)}
    on = now_utc()[:10]
    who = git_user(project) if reason else None
    data = [ag.skipped_data(row, gate, "implied", row["reason"], None, on) for row in implied]
    if reason:
        data += [ag.skipped_data(row, gate, "skipped", reason, who, on) for row in asked]
    trace = [ag.trace_entry(state, gate, item) for item in data]
    lines = [row["line"] for row in implied]
    cards = [] if reason else [ag.card(row, gate, slug) for row in asked]
    if reason:
        lines += [ag.gate_line(state, item) for item in data if item["how"] == "skipped"]
    out = {"gate": gate, "rows": rows, "lines": lines, "card_text": "".join(cards) or None, "trace": trace}
    body = "".join(f"{line}\n" for line in lines) + "".join(cards)
    waits = asked and not reason
    after = (wt.run_next("Wait for the approval; record the yes when it comes:", "walk", "record-approval", slug)
             if waits else wt.run_next("Go on:", *GATE_NEXT[gate], slug))
    if not yes or not data:
        what = (f"Would append {len(data)} approval.skipped and write {len(trace)} line"
                f"{'s' if len(trace) != 1 else ''} under ## Trace. " if data else "")
        return {**out, "wrote": False, "text": f"{body}{what}Wrote nothing.\n",
                "ending": (wt.run_next("Say yes to record it; the skill adds yes to the same words:", "walk",
                                       "record-approval", slug, "gate", gate) if data else after)}
    rel = ag.write_trace(project, slug, trace)
    append_events(project, [sg.event("approval.skipped", item) for item in data])
    unc = uncommitted_line(project, [path for path in (rel, f"{PROJECT_DIR}/events.jsonl") if path])
    return {**out, "wrote": True, "appended": ["approval.skipped"] * len(data), "uncommitted": unc,
            "text": f"{body}Appended {len(data)} approval.skipped" + (f" and wrote the Trace lines in {rel}" if rel
                                                                       else "") + ". The hold on those tasks is "
                    "released; a later yes is still recorded with record-approval.\n" + (f"{unc}\n" if unc else ""),
            "ending": after}


_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The marks of a recorded yes (C046). Inside a quote only a hyphenated mark starts the next value, so the quote may
# hold the words role, who or source.
RECORD_MARKS = ("role", "who", "source", "said-on", "quote", "accepted-on")
_IN_QUOTE_MARKS = ("said-on", "accepted-on")
UNBLOCKED = "that approval is on record and the task can start"
LIVE_STILL = ("{task} runs live: the build still needs your own live yes in that build run, after its dry run "
              "(`build live {slug} {task} approve`). An approval on record never replaces it, and {task} stays "
              "unticked until then.")
# The 1.x commit command the Uncommitted line points to, as the 1.x line does (crav1-docs/from-record-approval.md):
# the one 1.x command whose 2.0 step is the commit skill, read from the words table's 1.x map, which spells it.
FINALIZE_COMMIT = next(old for old, step in wt.ONE_X.items() if step == ("commit", None))


def approved_line(yes: dict) -> str:
    """The 1.x line shape of one recorded yes (C046): ``Approved: <person>, <source date>, <source>, "<quote>"
    (accepted by <recorder> <date>)``. Both dates are kept; a part the record does not have is left out."""
    parts = [str(yes.get("who") or yes.get("role") or "")]
    parts += [str(yes[key]) for key in ("said_on", "source") if yes.get(key)]
    if yes.get("quote"):
        parts.append(f"\"{yes['quote']}\"")
    tail = ""
    if yes.get("accepted_by") or yes.get("accepted_on"):
        tail = " (accepted by " + " ".join(str(yes[key]) for key in ("accepted_by", "accepted_on") if yes.get(key)) + ")"
    return "Approved: " + ", ".join(parts) + tail


def _check_date(value: str, mark: str) -> str:
    from datetime import date  # noqa: PLC0415

    if not _DATE.fullmatch(value or ""):
        raise EngineError(f"Refused: {mark} must be a date as YYYY-MM-DD, not {value or '(nothing)'}. Wrote nothing.")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise EngineError(f"Refused: {mark} {value} is not a real date (YYYY-MM-DD). Wrote nothing.") from None
    return value


def _names(text: str, words: list[str]) -> bool:
    low = " ".join(text.split()).casefold()
    return any(word and re.search(r"(?<!\w)" + re.escape(" ".join(word.split()).casefold()) + r"(?!\w)", low)
               for word in words)


def spec_constraints(project: Path, slug: str, words: list[str]) -> list[str]:
    """The ``## Constraints`` lines of the spec that name one of ``words`` (the person or the role), kit marks cut."""
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.slice_read import section  # noqa: PLC0415

    path = project / spec_rel(slug)
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    out = []
    for line in section(text, "## Constraints"):
        if not line.startswith("- "):
            continue
        body = re.sub(r"\s*<!--.*?-->", "", line[2:])
        body = " ".join(re.sub(r"\s*\[(?:src|dec|asm):[^\]]*\]", "", body).split())
        if body and _names(body, words):
            out.append(body)
    return out


def uncommitted_line(project: Path, rels: list[str]) -> str | None:
    """``Uncommitted:`` (C046, 1.x from-record-approval): the files this run changed that git still shows as not
    committed, pointing to the 1.x finalize-commit command (``FINALIZE_COMMIT``), which saves them. None when git
    shows none."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    dirty = []
    for rel in rels:
        try:
            if sg.out(project, "status", "--porcelain", "--", rel):
                dirty.append(rel)
        except EngineError:
            continue
    if not dirty:
        return None
    return (f"Uncommitted: {', '.join(dirty)} changed and is not committed. Commit it with "
            f"`{FINALIZE_COMMIT}`.")


def _said_words(rest: list[str], slug: str, handle: str) -> dict[str, str]:
    said: dict[str, str] = {}
    key = None
    for word in rest:
        if word in RECORD_MARKS and (key != "quote" or word in _IN_QUOTE_MARKS) and word not in said:
            key = word
            said[key] = ""
            continue
        if key is None:
            raise EngineError(f"Refused: say role, who, source, said-on and quote. Words: `{USAGE['approval']}`.")
        said[key] = f"{said[key]} {word}".strip()
    return said


def _record(project: Path, state: dict, slug: str, slice_rec: dict, rest: list[str], yes: bool, mine: set) -> dict:
    from crav1_2 import build_live  # noqa: PLC0415
    from crav1_2.redact import check_lines, data_check  # noqa: PLC0415
    from crav1_2.repo import append_events, git_user  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.settings import data_policy_on  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    found = [rec for rec in (state.get("approvals") or {}).values()
             if rest[0] in (rec["approval"], ids.handle(rec["approval"])) and not rec.get("missing")]
    if not found or found[0].get("slice") != slice_rec["slice"]:
        raise EngineError(f"Refused: {rest[0]} is not an approval of {slug}. `record-approval {slug}` lists them.")
    rec = found[0]
    handle = ids.handle(rec["approval"])
    handles = vm.task_handles(state)
    held = [handles.get(task, ids.handle(task)) for task in rec.get("holds") or []]
    if rec.get("role") == build_live.LIVE_ROLE:
        # C046 (1.x 1.142.0): the live yes is the user's own, in the build run; record-approval never gives it.
        task = held[0] if held else "<T>"
        raise EngineError(f"Refused: {handle} is the live yes of {task}. " + LIVE_STILL.format(task=task, slug=slug)
                          + " Wrote nothing.")
    if rest[1:2] == ["clear"]:
        return _clear(project, state, slug, rec, rest[2:], yes)
    said = _said_words(rest[1:], slug, handle)
    if not said.get("role") or not said.get("who"):
        raise EngineError("Refused: a recorded yes names the role and who said it: "
                          f"`record-approval {slug} {handle} role \"<role>\" who \"<person>\"`.")
    if not _same(said["role"], rec.get("role")):
        raise EngineError(f"Refused: {handle} waits for the yes of {rec.get('role')}, not {said['role']}. One role's "
                          "yes never clears another role's approval.")
    if rec.get("recorded"):
        whose = " (you recorded it)" if rec["approval"] in mine else ""
        raise EngineError(f"Refused: the yes of {rec.get('role')} on {handle} is already recorded{whose}.")
    if ("source" in said) != ("said-on" in said):
        raise EngineError("Refused: a source comes with the date on it: say source and said-on together, as in "
                          "`source mail said-on 2026-12-20`. Wrote nothing.")
    said_on = _check_date(said["said-on"], "said-on") if "said-on" in said else None
    accepted_on = _check_date(said["accepted-on"], "accepted-on") if "accepted-on" in said else now_utc()[:10]
    quote = said.get("quote")
    if quote is not None and '"' in quote:
        raise EngineError("Refused: the quote holds a double quote. The line keeps the quote inside double quotes; "
                          "say the words without one. Wrote nothing.")
    # The personal-data and secrets check runs on the quote before the write: a secret is always removed and is never
    # a choice; personal data follows the data policy (redact.data_check, as the drafts use it).
    checked: list[str] = []
    if quote:
        quote, finds = data_check(quote, data_policy_on(project))
        quote = " ".join(quote.split())
        checked = check_lines(finds, "the quote")
    recorder = git_user(project)
    data = {"approval": rec["approval"], "role": rec["role"], "who": said["who"],
            **({"quote": quote} if quote else {}),
            **({"source": said["source"], "said_on": said_on} if said_on else {}),
            **({"accepted_by": recorder} if recorder else {}), "accepted_on": accepted_on}
    if any(not value.strip() for value in data.values() if isinstance(value, str)):
        raise EngineError("Refused: role, who, source and quote must not be empty.")
    line = approved_line(data)
    named = spec_constraints(project, slug, [said["who"], rec["role"]])
    if named:
        beside = [f"Constraint (## Constraints): {text}" for text in named]
        beside.append("The quote does not satisfy the constraint until this yes is recorded.")
    else:
        beside = [f"No constraint in ## Constraints names {said['who']} or {rec['role']}; the yes is still asked."]
    tasks_text = ", ".join(held) or "no task"
    shown = f"record the yes of {rec['role']} from {said['who']} on {handle}"
    block = (f"Line: {line}\n" + "".join(f"{item}\n" for item in beside) + "".join(f"{item}\n" for item in checked)
             + f"For: the yes of {rec['role']} ({handle}). It holds {tasks_text}.\n")
    if not yes:
        return {"wrote": False, "event": data, "line": line, "constraints": named, "data_check": checked,
                "text": f"Would {shown}.\n{block}Would append approval.recorded. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to record it; the skill adds yes to the same words:", "walk",
                                      "record-approval", slug)}
    append_events(project, [event("approval.recorded", data)])
    return _recorded_ending(project, slug, rec, data, line, f"Did: {shown}.\n{block}Appended approval.recorded.\n",
                            named, checked)


def _recorded_ending(project: Path, slug: str, rec: dict, data: dict, line: str, text: str, named: list[str],
                     checked: list[str]) -> dict:
    """The ending of a recorded yes (C046, 1.x record-approval): the line, who it is for, the tasks it unblocks, the
    live yes still to give, the Uncommitted line, and Run next build-task for a task that can start now."""
    from crav1_2 import build_live  # noqa: PLC0415
    from crav1_2.names import PROJECT_DIR  # noqa: PLC0415

    state, _events = _state(project)
    handles = vm.task_handles(state)
    now = vm.task_states(state, slug)
    unblocked, labels, still = [], [], []
    for task in rec.get("holds") or []:
        row = now.get(task) or {}
        name = handles.get(task, ids.handle(task))
        if row.get("state") == "held" or row.get("state") == "claimed":
            still.append(f"{name} ({row.get('why')})")
        elif row.get("state") not in ("done", None):
            unblocked.append(name)
            labels.append(f"{name} {vm.label(state, task)}")
    lines = [text.rstrip("\n"), "Unblocks: " + (", ".join(labels) or "no task yet")]
    if still:
        lines.append("Still held: " + "; ".join(still))
    for task in rec.get("holds") or []:
        if any(not item.get("recorded") for item in build_live.live_approvals(state, task)):
            lines.append(LIVE_STILL.format(task=handles.get(task, ids.handle(task)), slug=slug))
    unc = uncommitted_line(project, [f"{PROJECT_DIR}/events.jsonl"])
    if unc:
        lines.append(unc)
    if unblocked and not still:
        ending = wt.run_next(f"Build {unblocked[0]}: {UNBLOCKED}.", "build", "build-task", slug, unblocked[0])
    else:
        ending = wt.run_next("See which tasks are ready now:", "walk", "ready-check", slug)
    return {"wrote": True, "approval": rec["approval"], "appended": ["approval.recorded"], "line": line,
            "constraints": named, "data_check": checked, "unblocks": unblocked, "uncommitted": unc,
            "text": "\n".join(lines) + "\n", "ending": ending}


def _clear(project: Path, state: dict, slug: str, rec: dict, rest: list[str], yes: bool) -> dict:
    """``record-approval <slug> <AP> clear material-change <why> [on <date>] [yes]`` (C046, 1.x ``Cleared:``)."""
    from crav1_2.names import PROJECT_DIR  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    handle = ids.handle(rec["approval"])
    on = None
    if len(rest) >= 2 and rest[-2] == "on":
        on, rest = _check_date(rest[-1], "on"), rest[:-2]
    if not rest or rest[0] != "material-change" or not " ".join(rest[1:]).strip():
        raise EngineError(f"Refused: clear takes material-change and why: `record-approval {slug} {handle} clear "
                          "material-change \"<why>\"`.")
    if not rec.get("recorded"):
        raise EngineError(f"Refused: {handle} has no recorded yes to clear; it already holds its tasks.")
    why = " ".join(" ".join(rest[1:]).split())
    data = {"approval": rec["approval"], "on": on or now_utc()[:10], "why": why}
    mark = f"Cleared: {data['on']}, material change: {why}"
    shown = (f"clear the yes on {handle}: {mark}. The recorded yes above it no longer counts and stays on the log; "
             f"{handle} holds its tasks again until a new yes is recorded below the mark, even one in the same words")
    if not yes:
        return {"wrote": False, "event": data, "mark": mark,
                "text": f"Would {shown}. Would append approval.cleared. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to clear it; the skill adds yes to the same words:", "walk",
                                      "record-approval", slug)}
    append_events(project, [event("approval.cleared", data)])
    unc = uncommitted_line(project, [f"{PROJECT_DIR}/events.jsonl"])
    return {"wrote": True, "approval": rec["approval"], "appended": ["approval.cleared"], "mark": mark,
            "uncommitted": unc, "text": f"Did: {shown}. Appended approval.cleared.\n" + (f"{unc}\n" if unc else ""),
            "ending": wt.run_next("Record the new yes when it comes:", "walk", "record-approval", slug)}


# ---------------------------------------------------------------- the word

SUBWORDS = ("list", "settle", "hold", "approval", "draft", "reply", "research")
# The draft words (2.0.0-alpha.35, crav1_2.drafts): printed in chat, never sent.
USAGE.update({
    "draft": "question draft <slug> | for-design <topic> | all-open as-mail|as-agenda|as-chat [to <person>]",
    "reply": "question reply [to <person>] [sent [<AQ>...]] [yes]",
    "research": "question research <Q> [role <role>] [yes]",
})


def question_word(project: Path, args: list[str], payload: dict | None = None) -> dict:
    from crav1_2 import drafts  # noqa: PLC0415  drafts reads this module

    if not args or args[0] not in SUBWORDS:
        raise EngineError("Refused: question takes " + ", ".join(SUBWORDS) + ". Words: "
                          + "; ".join(f"`{USAGE[word]}`" for word in SUBWORDS) + ".")
    word, rest = args[0], list(args[1:])
    if word == "draft":
        return drafts.draft_questions(project, rest)
    if word == "reply":
        return drafts.draft_reply(project, rest, payload)
    if word == "research":
        return drafts.research_request(project, rest)
    if word == "list":
        return list_word(project, rest)
    if word == "settle":
        return settle_word(project, rest, payload)
    if word == "hold":
        return hold_word(project, rest)
    return approval_word(project, rest)
