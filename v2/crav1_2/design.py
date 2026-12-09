"""The `design` word: a talk-first design session with strict decisions (2.0.0-alpha.13).

The log is the memory: no session file, no queue, no stored state. Sub-words:

- ``design open <topic> [--text "<one line>"]``: open a new topic (the text is
  its end state, in the user's words) or reopen one and print the recap.
- ``design decide`` (JSON on stdin) or ``design decide --reword <decision>``:
  check the four fields and append ``decision.made`` (and
  ``decision.superseded`` when it replaces one).
- ``design current-status <topic>``: the session picture, read-only, no Run next.
- ``design park <topic> --where "<user's words>"`` (``end`` is the same word).

Notes and questions go through ``append note.captured`` and
``append question.opened`` with ``--by design``. Nothing here recommends a next
decision: the session does not steer.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import design_views as dv
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError, SchemaError
from crav1_2.event_types import DECISION_RULE
from crav1_2.fold_types import live
from crav1_2.ids import handle, is_id, new_id
from crav1_2.schema import SCHEMA, now_utc, validate_event
from crav1_2.ulid import ulid
from crav1_2.view_model import day

SUBWORDS = ("open", "decide", "current-status", "park", "end")
FLAGS = {"open": ("text",), "decide": ("reword",), "current-status": (), "park": ("where",), "end": ("where",)}
DECIDE_KEYS = ("design", "question", "options", "chosen", "why", "who", "replaces", "answers", "no_alternative")
REWORD_KEYS = ("design", "question", "options", "why", "chosen")


def design_word(repo: Path, args: list[str], payload: dict | None = None) -> str:
    """Run one sub-word and return the text to print."""
    from crav1_2.repo import require_init

    require_init(repo)
    if not args or args[0] not in SUBWORDS:
        raise EngineError("Refused: design takes open, decide, current-status, park, or commit. "
                          "As in `design open sample-topic --text \"<the end state in one line>\"`.")
    word = args[0]
    positional, flags = _split(word, args[1:])
    if word == "open":
        return open_topic(repo, _one(word, positional), flags.get("text"))
    if word == "decide":
        if positional:
            raise EngineError("Refused: design decide reads the decision as JSON on stdin.")
        return decide(repo, payload or {}, flags.get("reword"))
    if word == "current-status":
        state = _state(repo)
        return dv.current_status(state, _known(state, _one(word, positional)))
    if "where" not in flags:
        raise EngineError("Refused: design park needs --where \"<where we were, in the user's words>\".")
    return park(repo, _one(word, positional), flags["where"])


def _split(word: str, args: list[str]) -> tuple[list[str], dict[str, str]]:
    positional: list[str] = []
    flags: dict[str, str] = {}
    index = 0
    while index < len(args):
        arg = args[index]
        if arg.startswith("--"):
            name = arg[2:]
            if name not in FLAGS[word] or index + 1 >= len(args):
                allowed = ", ".join(f"--{flag}" for flag in FLAGS[word])
                raise EngineError(f"Refused: design {word} takes {allowed} with a value.")
            if name in flags:
                raise EngineError(f"Refused: say --{name} once.")
            flags[name] = args[index + 1]
            index += 2
            continue
        positional.append(arg)
        index += 1
    return positional, flags


def _one(word: str, positional: list[str]) -> str:
    if len(positional) != 1:
        raise EngineError(f"Refused: design {word} takes one topic, by slug or design id.")
    return positional[0]


def _state(repo: Path) -> dict:
    from crav1_2.repo import show_state

    return show_state(repo)


def resolve(state: dict, topic: str) -> str | None:
    """The design id of a topic named by design id or slug. None when there is no such topic."""
    known = dv.topics(state)
    if is_id(topic, "design"):
        return topic if topic in known else None
    want = dv.slug(topic)
    found = sorted(did for did, rec in known.items() if dv.slug(rec["topic"]) == want)
    if len(found) > 1:
        raise EngineError(f"Refused: {len(found)} topics share the slug {want}. Name one by its design id: "
                          + ", ".join(found) + ".")
    return found[0] if found else None


def _known(state: dict, topic: str) -> str:
    design = resolve(state, topic)
    if design is None:
        raise EngineError(f"Refused: there is no design topic {dv.slug(topic) or topic}. "
                          "Open it first: design open <topic> --text \"<the end state in one line>\".")
    return design


def _event(kind: str, data: dict, at: str) -> dict:
    return {"v": SCHEMA, "id": ulid(), "at": at, "by": "design", "type": kind, "data": data}


def _append(repo: Path, events: list[dict]) -> None:
    from crav1_2.repo import append_events

    append_events(repo, events)


def open_topic(repo: Path, topic: str, text: str | None) -> str:
    state = _state(repo)
    design = resolve(state, topic)
    if design is None:
        if not dv.slug(topic):
            raise EngineError("Refused: a topic needs letters or digits, as in sample-topic.")
        if not text or not text.strip():
            raise EngineError("Refused: a new topic needs its end state in one line, in the user's words: "
                              f"design open {dv.slug(topic)} --text \"<the end state>\".")
        design = new_id("design")
        _append(repo, [_event("design.opened", {"design": design, "topic": topic, "end_state": text}, now_utc())])
        rec = dv.topics(_state(repo))[design]
        return f"{dv.status_line(rec, parked=False)}\nEnd state: \"{text}\"\n"
    rec = dv.topics(state)[design]
    lines = []
    if text and text != rec.get("end_state"):
        _append(repo, [_event("design.opened", {"design": design, "topic": rec["topic"], "end_state": text},
                              now_utc())])
        was = rec.get("end_state")
        lines.append(f"End state changed: \"{text}\"" + (f" (was: \"{was}\")." if was else "."))
        state = _state(repo)
    return dv.recap(state, design) + ("\n".join(lines) + "\n" if lines else "")


def _decision(state: dict, design: str, ref: object, what: str) -> dict:
    """A design decision of this topic, named by its id or its handle (D-J69A)."""
    for did, rec in (state.get("decisions") or {}).items():
        if rec.get("made") and rec.get("design") == design and ref in (did, handle(did)):
            return rec
    raise EngineError(f"Refused: {what} {ref} is not a decision of this topic.")


def _question(state: dict, ref: object) -> dict:
    for qid, rec in (state.get("questions") or {}).items():
        if ref in (qid, handle(qid)) and not rec.get("missing"):
            return rec
    raise EngineError(f"Refused: answers {ref} is not a question in the log.")


def decide(repo: Path, payload: dict, reword: str | None = None) -> str:
    if not isinstance(payload, dict):
        raise EngineError("Refused: design decide reads one JSON object.")
    keys = REWORD_KEYS if reword else DECIDE_KEYS
    extra = sorted(set(payload) - set(keys))
    if extra:
        raise EngineError(f"Refused: design decide has no field {extra[0]}. Fields: {', '.join(keys)}.")
    state = _state(repo)
    if not payload.get("design"):
        raise EngineError(f"Refused: the decision has no design. {DECISION_RULE}")
    design = _known(state, str(payload["design"]))
    data = _reworded(state, design, reword, payload) if reword else _fresh(state, design, payload)
    data["decision"] = new_id("decision")
    data["design"] = design
    at = now_utc()
    made = _event("decision.made", {key: data[key] for key in
                                    ("decision", "design", "question", "options", "chosen", "why", "who",
                                     "replaces", "answers", "no_alternative") if key in data}, at)
    try:
        validate_event(made)
    except SchemaError as exc:
        raise EngineError(exc.message) from exc
    events = [made]
    old = state["decisions"].get(data.get("replaces") or "")
    if old:
        events.append(_event("decision.superseded", {"decision": old["decision"], "by": data["decision"]}, at))
    _append(repo, events)
    line = f"{data['question']}: {dv.low(data['chosen'])}."
    if reword:
        return f"Reworded {handle(old['decision'])} as {handle(data['decision'])}: {line}\n"
    text = f"Recorded {handle(data['decision'])}: {line}"
    if old:
        text += f" It replaces {handle(old['decision'])} (was: {dv.low(old['chosen'])})."
    return text + "\n"


def _fresh(state: dict, design: str, payload: dict) -> dict:
    data = {key: payload[key] for key in DECIDE_KEYS if key in payload and key != "design"}
    question = str(data.get("question") or "").strip().casefold()
    if data.get("replaces"):
        old = _decision(state, design, data["replaces"], "replaces")
        if not live(old):
            raise EngineError(f"Refused: replaces {handle(old['decision'])} is already replaced. "
                              "Name the decision that stands now.")
        data["replaces"] = old["decision"]
        if str(data.get("chosen") or "").strip().casefold() == old["chosen"].strip().casefold():
            raise EngineError("Refused: the pick is the same as the decision it replaces. A wording fix keeps the "
                              f"pick: design decide --reword {handle(old['decision'])}.")
    elif question:
        for rec in (state.get("decisions") or {}).values():
            if live(rec) and rec.get("design") == design and rec["question"].strip().casefold() == question:
                raise EngineError(f"Refused: \"{rec['question']}\" is already decided ({handle(rec['decision'])}: "
                                  f"{dv.low(rec['chosen'])}). Settled stays settled; a change is a decision with "
                                  f"replaces {handle(rec['decision'])}.")
    if data.get("answers"):
        asked = _question(state, data["answers"])
        if asked.get("status") != "open":
            raise EngineError(f"Refused: answers {handle(asked['question'])} is not an open question.")
        data["answers"] = asked["question"]
    return data


def _reworded(state: dict, design: str, reword: str, payload: dict) -> dict:
    old = _decision(state, design, reword, "--reword")
    if not live(old):
        raise EngineError(f"Refused: {handle(old['decision'])} is already replaced. Reword the one that stands now.")
    if "chosen" in payload and str(payload["chosen"]).strip().casefold() != old["chosen"].strip().casefold():
        raise EngineError("Refused: a reword keeps the pick. A new pick is a decision with replaces "
                          f"{handle(old['decision'])}.")
    data = {key: old[key] for key in ("question", "options", "chosen", "why", "who", "no_alternative") if key in old}
    data.update({key: payload[key] for key in ("question", "options", "why") if key in payload})
    if all(data.get(key) == old.get(key) for key in ("question", "options", "why")):
        raise EngineError("Refused: nothing to reword. Give the new question, options, or why.")
    data["replaces"] = old["decision"]
    return data


def park(repo: Path, topic: str, where: str) -> str:
    state = _state(repo)
    design = _known(state, topic)
    if not where.strip():
        raise EngineError("Refused: design park needs where we were, in the user's words.")
    at = now_utc()
    _append(repo, [_event("design.parked", {"design": design, "where": where}, at)])
    state = _state(repo)
    rec = dv.topics(state)[design]
    summary = (f"Summary: {len(dv.decided(state, design))} decided, {len(dv.open_items(state, design))} open, "
               f"{dv.plural(dv.unswept(rec), 'note')} not yet swept.")
    ending = ("Run next:\nSave what this session said; it saves only after a yes:\n"
              "`/crav1-2-add-to-sot this-session`\n")
    check_ending(ending)
    return "\n".join([
        dv.status_line(rec, parked=True),
        f"Parked: \"{where}\" ({day(at)})",
        summary,
        f"Come back with `/crav1-2-design {dv.slug(rec['topic'])}`.",
        "",
        ending,
    ])
