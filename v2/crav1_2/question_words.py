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

from pathlib import Path

from crav1_2 import ids
from crav1_2 import view_model as vm
from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError
from crav1_2.event_types import HOLD_SCOPE

ALL_OPEN = "all-open"
FOR_DESIGN = "for-design"
USAGE = {
    "list": "question list <slug> | for-design <topic> | all-open",
    "settle": "question settle <slug> | for-design <topic> | all-open [after <Q>] [answer] [yes]",
    "hold": "question hold <Q> scope <full|S#> [waits-for <text>] [yes]",
    "approval": "question approval <slug> [request <role> holds <T>...] [<AP> role <role> who <person> "
                "[quote <text>]] [yes]",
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
        if not rows:
            lines.append("No approval is requested.")
        return {"wrote": False, "approvals": [rec["approval"] for rec in rows], "text": "\n".join(lines) + "\n",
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
    return _record(project, state, slug, slice_rec, rest, yes, mine)


def _record(project: Path, state: dict, slug: str, slice_rec: dict, rest: list[str], yes: bool, mine: set) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    found = [rec for rec in (state.get("approvals") or {}).values()
             if rest[0] in (rec["approval"], ids.handle(rec["approval"])) and not rec.get("missing")]
    if not found or found[0].get("slice") != slice_rec["slice"]:
        raise EngineError(f"Refused: {rest[0]} is not an approval of {slug}. `record-approval {slug}` lists them.")
    rec = found[0]
    handle = ids.handle(rec["approval"])
    marks = ("role", "who", "quote")
    said: dict[str, str] = {}
    key = None
    for word in rest[1:]:
        if word in marks:
            key = word
            said.setdefault(key, "")
            continue
        if key is None:
            raise EngineError(f"Refused: say role, who and quote. Words: `{USAGE['approval']}`.")
        said[key] = f"{said[key]} {word}".strip()
    if not said.get("role") or not said.get("who"):
        raise EngineError("Refused: a recorded yes names the role and who said it: "
                          f"`record-approval {slug} {handle} role \"<role>\" who \"<person>\"`.")
    if not _same(said["role"], rec.get("role")):
        raise EngineError(f"Refused: {handle} waits for the yes of {rec.get('role')}, not {said['role']}. One role's "
                          "yes never clears another role's approval.")
    if rec.get("recorded"):
        whose = " (you recorded it)" if rec["approval"] in mine else ""
        raise EngineError(f"Refused: the yes of {rec.get('role')} on {handle} is already recorded{whose}.")
    data = {"approval": rec["approval"], "role": rec["role"], "who": said["who"],
            **({"quote": said["quote"]} if said.get("quote") else {})}
    if any(not value.strip() for value in data.values() if isinstance(value, str)):
        raise EngineError("Refused: role, who and quote must not be empty.")
    shown = f"record the yes of {rec['role']} from {said['who']} on {handle}" + (
        f": \"{said['quote']}\"" if said.get("quote") else "")
    if not yes:
        return {"wrote": False, "event": data, "text": f"Would {shown}. Would append approval.recorded. Wrote "
                                                        "nothing.\n",
                "ending": wt.run_next("Say yes to record it; the skill adds yes to the same words:", "walk",
                                      "record-approval", slug)}
    append_events(project, [event("approval.recorded", data)])
    return {"wrote": True, "approval": rec["approval"], "appended": ["approval.recorded"],
            "text": f"Did: {shown}. Appended approval.recorded.\n",
            "ending": wt.run_next("See which tasks are ready now:", "walk", "ready-check", slug)}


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
