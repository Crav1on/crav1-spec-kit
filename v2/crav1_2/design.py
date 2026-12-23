"""The `design` word: a talk-first design session with strict decisions (2.0.0-alpha.13).

The log is the memory: no session file, no queue, no stored state. Sub-words:

- ``design open <topic> [--text "<one line>"]``: open a new topic (the text is
  its end state, in the user's words) or reopen one and print the recap.
- ``design decide`` (JSON on stdin) or ``design decide --reword <decision>``:
  check the four fields and append ``decision.made`` (and
  ``decision.superseded`` when it replaces one).
- ``design current-status <topic>``: the session picture, read-only, no Run next.
- ``design park <topic> --where "<user's words>"`` (``end`` is the same word).
- ``design commit <topic>``: the log and the design views in one commit of
  their own, never code files. The user or the park step runs it; the
  session never commits on its own.
- (2.0.0-alpha.16) ``design stage <topic> --label "<name>" --reads <ids>``,
  ``design stage-change <stage> --reads <ids>`` and ``design stage-settle
  <stage>``: stages the user asked for and named. The session never suggests
  one. A stage's state (open, settled, needs another look) is derived on read.
- (2.0.0-alpha.16) ``design go-ahead <topic> review|...``: the one reviewed
  write outside the log, in ``crav1_2.design_goahead``. Only on the user's word.

No word, or a sub-word with no topic, shows the topic list (and, with no word, the words table's card) instead
of refusing (2.0.0-alpha.40, A3 D4).

The sandbox (2.0.0-alpha.40, A3 D1 to D3): each topic owns ``<design>/<topic>/``, with or without a branch. Its
state is the log, so a topic gives the same files on main and on a branch; only kept reviews (``reviews/``) and
exports (``exports/``) are written there, ``.md`` only (``paths.design_file_problem``).

Branches (Q11): design lines are lines in the committed log, so they stay on
the branch until it merges. The union-merge rule and the chain-then-time order
merge two branches' lines; a clash between them is derived by the fold and
shown as an open question, never settled silently.

Notes and questions go through ``append note.captured`` and
``append question.opened`` with ``--by design``. Nothing here recommends a next
decision: the session does not steer.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import design_views as dv
from crav1_2.errors import EngineError, SchemaError
from crav1_2.event_types import DECISION_RULE
from crav1_2.fold_types import live
from crav1_2.ids import handle, is_id, new_id
from crav1_2.names import PROJECT_DIR, SOT_DIR, VIEWS_DIR
from crav1_2.schema import SCHEMA, now_utc, validate_event
from crav1_2.ulid import ulid
from crav1_2.view_model import day

SUBWORDS = ("open", "decide", "current-status", "park", "end", "commit", "stage", "stage-change", "stage-settle",
            "go-ahead", "ui-design")
FLAGS = {"open": ("text", "spec"), "decide": ("reword",), "current-status": (), "park": ("where",), "end": ("where",),
         "commit": (), "stage": ("label", "reads"), "stage-change": ("reads",), "stage-settle": ()}
EVENTS = f"{PROJECT_DIR}/events.jsonl"
ATTR = f"{PROJECT_DIR}/.gitattributes"
DESIGNS = f"{VIEWS_DIR}/designs.md"
DECISIONS = f"{SOT_DIR}/decisions.md"
# The sub-words that name a topic first; with none they show the topic list (2.0.0-alpha.40, A3 D4).
TOPIC_WORDS = ("open", "current-status", "park", "end", "commit", "stage")
DECIDE_KEYS = ("design", "question", "options", "chosen", "why", "who", "replaces", "answers", "no_alternative")
REWORD_KEYS = ("design", "question", "options", "why", "chosen")


def design_word(repo: Path, args: list[str], payload: dict | None = None) -> str:
    """Run one sub-word and return the text to print."""
    from crav1_2.repo import require_init

    require_init(repo)
    if not args:
        # A3 D4 (2.0.0-alpha.40): no word shows the topics and the table's word card, never a refusal.
        return topic_list(_state(repo)) + "\n" + wt.card_text("design")
    if args[0] not in SUBWORDS:
        raise EngineError("Refused: design takes open, decide, current-status, park, commit, stage, stage-change, "
                          "stage-settle, go-ahead, or ui-design. "
                          "As in `design open sample-topic --text \"<the end state in one line>\"`.")
    word = args[0]
    if word == "go-ahead":
        # Only when the user says go-ahead (2.0.0-alpha.16); the session never offers it.
        from crav1_2 import design_goahead

        if not args[1:]:
            return topic_list(_state(repo), word)
        return design_goahead.word(repo, args[1:])
    if word == "ui-design":
        # A trial word (2.0.0-alpha.40, A3 D6): a spec's screens, stored under its ui/ only after a yes.
        from crav1_2 import design_ui

        return design_ui.word(repo, args[1:], payload)
    positional, flags = _split(word, args[1:])
    if not positional and word in TOPIC_WORDS:
        # A3 D4 (2.0.0-alpha.40): no topic shows the topic list to pick from, never a refusal.
        return topic_list(_state(repo), word)
    if word == "open":
        return open_topic(repo, _one(word, positional), flags.get("text"), flags.get("spec"))
    if word == "decide":
        if positional:
            raise EngineError("Refused: design decide reads the decision as JSON on stdin.")
        return decide(repo, payload or {}, flags.get("reword"))
    if word == "current-status":
        state = _state(repo)
        return dv.current_status(state, _known(state, _one(word, positional)))
    if word == "commit":
        return commit(repo, _one(word, positional))
    if word in ("stage", "stage-change", "stage-settle"):
        return stage_word(repo, word, _one(word, positional), flags)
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


def topic_list(state: dict, word: str | None = None) -> str:
    """The design topics the log knows, one line each, open first (2.0.0-alpha.40, A3 D4). Reads only."""
    known = sorted(dv.topics(state).values(), key=lambda rec: (dv.is_parked(rec), dv.slug(rec["topic"])))
    said = f"design {word} <topic>" if word else wt.command("design", None, "<topic>")
    if not known:
        return (f"No design topic yet. Open one with `{said}` and its end state in one line, as in "
                "`design open sample-topic --text \"<the end state>\"`.\n")
    lines = [f"Design topics ({len(known)}). Name one: `{said}`."]
    for rec in known:
        state_word = "parked" if dv.is_parked(rec) else "open"
        lines.append(f"- {dv.slug(rec['topic'])} ({state_word}): \"{rec.get('end_state') or 'end state not recorded'}\"")
    return "\n".join(lines) + "\n"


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


def _union_line(repo: Path) -> str:
    """Add the union-merge rule for the log when the project folder's .gitattributes lacks it. One line when it did."""
    from crav1_2.paths import GITATTRIBUTES, guarded_write, has_union_line, union_line_added

    path = repo / ATTR
    old = path.read_bytes() if path.is_file() else None
    if old is not None and has_union_line(old):
        return ""
    guarded_write(repo, ATTR, GITATTRIBUTES if old is None else union_line_added(old))
    return f"Added `events.jsonl merge=union` to `{ATTR}`, so two branches' design lines merge without a conflict.\n"


def open_topic(repo: Path, topic: str, text: str | None, spec: str | None = None) -> str:
    text_out = open_known(repo, topic, text, spec)
    return text_out + _union_line(repo)


def open_known(repo: Path, topic: str, text: str | None, spec: str | None = None) -> str:
    state = _state(repo)
    design = resolve(state, topic)
    if design is None:
        if not dv.slug(topic):
            raise EngineError("Refused: a topic needs letters or digits, as in sample-topic.")
        if not text or not text.strip():
            raise EngineError("Refused: a new topic needs its end state in one line, in the user's words: "
                              f"design open {dv.slug(topic)} --text \"<the end state>\".")
        data = {"design": new_id("design"), "topic": topic, "end_state": text}
        if spec is not None:
            data["slice"] = _linked_slice(state, spec)
        design = data["design"]
        _append(repo, [_event("design.opened", data, now_utc())])
        rec = dv.topics(_state(repo))[design]
        return f"{dv.status_line(rec, parked=False)}\nEnd state: \"{text}\"\n" + carte_blanche(repo, design)
    if spec is not None:
        raise EngineError("Refused: --spec links a spec when the topic is opened; this topic is open already.")
    rec = dv.topics(state)[design]
    lines = []
    if text and text != rec.get("end_state"):
        _append(repo, [_event("design.opened", {"design": design, "topic": rec["topic"], "end_state": text},
                              now_utc())])
        was = rec.get("end_state")
        lines.append(f"End state changed: \"{text}\"" + (f" (was: \"{was}\")." if was else "."))
        state = _state(repo)
    return dv.recap(state, design) + ("\n".join(lines) + "\n" if lines else "")


def _linked_slice(state: dict, spec: str) -> str:
    """The slice id of the spec a new topic links (``--spec <slug>``, 2.0.0-alpha.40). Refused when there is none."""
    from crav1_2.view_model import slices_by_slug  # noqa: PLC0415

    rec = slices_by_slug(state).get(spec)
    if rec is None:
        raise EngineError(f"Refused: there is no spec {spec} in the log to link. Open the topic without --spec, or "
                          "start the spec first.")
    return rec["slice"]


def carte_blanche_ran(state: dict, design: str) -> bool:
    """A carte-blanche run is already recorded on this topic (``review.ran`` check carte-blanche, target design)."""
    name = dv.slug(dv.topics(state)[design]["topic"])
    from crav1_2.recheck import is_recheck_run  # noqa: PLC0415  a recheck run is never a topic's carte blanche

    return any(run.get("check") == "carte-blanche" and run.get("target") == "design" and run.get("ref") == name
               and not is_recheck_run(run) for run in (state.get("reviews") or {}).values())


def carte_blanche(repo: Path, design: str) -> str:
    """Carte blanche at a topic's first run (2.0.0-alpha.40, A4 D8, decision 46): the packet for one fresh agent, on
    the topic and its linked spec, through ``critique packet``; its answer goes through ``critique record``.

    It runs once: only the new-topic branch of ``design open`` calls this, and only while no carte-blanche run is
    recorded on the topic. Go-ahead never calls it. Writes nothing."""
    import json  # noqa: PLC0415

    from crav1_2 import critique  # noqa: PLC0415  the review engine; it reads this module's resolve

    state = _state(repo)
    if carte_blanche_ran(state, design):
        return ""
    name = dv.slug(dv.topics(state)[design]["topic"])
    packet = critique.packet_word(repo, ["carte-blanche", "design", name])["packet"]
    return (f"\nCarte blanche, once at this topic's first run (never at go-ahead): hand this packet to one fresh "
            f"agent ({packet['agent']}); it reads only the packet and returns the answer shape. Show its findings; "
            f"on the user's yes record them with `critique record carte-blanche design {name} yes`, the answer on "
            "stdin. Nothing is written until then.\n"
            f"Packet: {json.dumps(packet, ensure_ascii=False, separators=(',', ':'))}\n")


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
    clash = _clash(state, design, old["decision"]) if old else None
    if old:
        # A decision that settles a clash replaces every decision in it, in the same call.
        for did in [old["decision"], *[other for other in (clash or {}).get("decisions", []) if other != old["decision"]]]:
            events.append(_event("decision.superseded", {"decision": did, "by": data["decision"]}, at))
    _append(repo, events)
    line = f"{data['question']}: {dv.low(data['chosen'])}."
    if reword:
        return f"Reworded {handle(old['decision'])} as {handle(data['decision'])}: {line}\n"
    text = f"Recorded {handle(data['decision'])}: {line}"
    if clash:
        text += f" The clash on \"{clash['question']}\" is settled."
    elif old:
        text += f" It replaces {handle(old['decision'])} (was: {dv.low(old['chosen'])})."
    return text + "\n"


def _clash(state: dict, design: str, decision: str) -> dict | None:
    for clash in (state["designs"].get(design) or {}).get("clashes") or []:
        if decision in clash["decisions"]:
            return clash
    return None


def _fresh(state: dict, design: str, payload: dict) -> dict:
    data = {key: payload[key] for key in DECIDE_KEYS if key in payload and key != "design"}
    question = str(data.get("question") or "").strip().casefold()
    if data.get("replaces"):
        old = _decision(state, design, data["replaces"], "replaces")
        if not live(old):
            raise EngineError(f"Refused: replaces {handle(old['decision'])} is already replaced. "
                              "Name the decision that stands now.")
        data["replaces"] = old["decision"]
        same = str(data.get("chosen") or "").strip().casefold() == old["chosen"].strip().casefold()
        # Settling a clash may keep one side's pick; anywhere else the same pick is a wording fix.
        if same and _clash(state, design, old["decision"]) is None:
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
    if _clash(state, design, old["decision"]):
        raise EngineError(f"Refused: {handle(old['decision'])} is in a clash. Settle it first with a decision that "
                          "replaces one of the clashing decisions.")
    if "chosen" in payload and str(payload["chosen"]).strip().casefold() != old["chosen"].strip().casefold():
        raise EngineError("Refused: a reword keeps the pick. A new pick is a decision with replaces "
                          f"{handle(old['decision'])}.")
    data = {key: old[key] for key in ("question", "options", "chosen", "why", "who", "no_alternative") if key in old}
    data.update({key: payload[key] for key in ("question", "options", "why") if key in payload})
    if all(data.get(key) == old.get(key) for key in ("question", "options", "why")):
        raise EngineError("Refused: nothing to reword. Give the new question, options, or why.")
    data["replaces"] = old["decision"]
    return data


def stage_word(repo: Path, word: str, name: str, flags: dict[str, str]) -> str:
    """Define, change or settle a stage the user asked for (2.0.0-alpha.16). Never called on the session's own."""
    state = _state(repo)
    if word == "stage":
        design = _known(state, name)
        label = (flags.get("label") or "").strip()
        if not label:
            raise EngineError("Refused: a stage needs the name the user gave it: --label \"<name>\".")
        reads = _reads(state, design, flags.get("reads"))
        sid = new_id("stage")
        _append(repo, [_event("stage.defined", {"stage": sid, "design": design, "label": label, "reads": reads},
                              now_utc())])
        row = dv.stage_row(_state(repo), sid)
        return f"Defined {dv.stage_name(row)}: reads {_read_list(reads)}. It stays open until the user settles it.\n"
    rec = _stage(state, name)
    if word == "stage-change":
        reads = _reads(state, rec["design"], flags.get("reads"))
        if reads == rec.get("reads"):
            raise EngineError("Refused: the stage already reads these decisions.")
        _append(repo, [_event("stage.changed", {"stage": rec["stage"], "reads": reads}, now_utc())])
        row = dv.stage_row(_state(repo), rec["stage"])
        return f"Changed {dv.stage_name(row)}: reads {_read_list(reads)}. It is open until the user settles it again.\n"
    decisions = state.get("decisions") or {}
    for did in rec.get("reads") or []:
        found = decisions.get(did) or {}
        if not found.get("made") or found.get("missing"):
            raise EngineError(f"Refused: {handle(did)} is not in the log here. Settle the stage when the decision "
                              "it reads is on this branch, or change what it reads.")
        if not live(found):
            raise EngineError(f"Refused: {handle(did)} is replaced by {handle(found['replaced_by'][-1])}. Change "
                              f"what the stage reads first: design stage-change {handle(rec['stage'])} --reads "
                              f"{handle(found['replaced_by'][-1])}.")
    _append(repo, [_event("stage.settled", {"stage": rec["stage"]}, now_utc())])
    row = dv.stage_row(_state(repo), rec["stage"])
    return f"Settled {dv.stage_name(row)}.\n"


def _stage(state: dict, ref: str) -> dict:
    for sid, rec in (state.get("stages") or {}).items():
        if ref in (sid, handle(sid)) and not rec.get("missing") and rec.get("design"):
            return rec
    raise EngineError(f"Refused: {ref} is not a stage in the log. Name it by its handle, as in ST-NT2W.")


def _reads(state: dict, design: str, text: str | None) -> list[str]:
    """The live decisions of this topic a stage reads, by handle or id, comma or space separated."""
    refs = [part for part in (text or "").replace(",", " ").split() if part]
    if not refs:
        raise EngineError("Refused: a stage reads at least one decision: --reads D-XXXX[,D-YYYY].")
    out: list[str] = []
    for ref in refs:
        rec = _decision(state, design, ref, "--reads")
        if not live(rec):
            newer = handle(rec["replaced_by"][-1])
            raise EngineError(f"Refused: {handle(rec['decision'])} is replaced by {newer}. Name the decision that "
                              f"stands now: --reads {newer}.")
        if rec["decision"] in dv.clashing(state, design):
            raise EngineError(f"Refused: {handle(rec['decision'])} is in a clash. Settle the clash first.")
        if rec["decision"] not in out:
            out.append(rec["decision"])
    return out


def _read_list(reads: list[str]) -> str:
    return ", ".join(handle(did) for did in reads)


def commit(repo: Path, topic: str) -> str:
    """Commit the log and the design views, and nothing else, in one commit of their own."""
    from crav1_2.import_1x import _git
    from crav1_2.paths import guarded_write
    from crav1_2.refs import names_for
    from crav1_2.view_run import log_tip, view_state, write_views
    from crav1_2.views import render_decisions

    state = _state(repo)
    design = _known(state, topic)
    name = dv.slug(dv.topics(state)[design]["topic"])
    try:
        inside = _git(repo, "rev-parse", "--is-inside-work-tree")
    except OSError:
        inside = None
    if inside is None or inside.returncode != 0 or inside.stdout.strip() != "true":
        return f"Not a git work tree: design commit {name} did nothing.\n"
    # The record is written from the log first, even when the other views are off.
    write_views(repo, view_state(repo), upto=log_tip(repo), only={DESIGNS})
    from crav1_2.repos import for_views  # noqa: PLC0415  the same links as every other render (2.0.0-alpha.19)

    page = render_decisions(state, names_for(repo, state=state), for_views(repo)).encode("utf-8")
    if not (repo / DECISIONS).is_file() or (repo / DECISIONS).read_bytes() != page:
        guarded_write(repo, DECISIONS, page)
    paths = [EVENTS, DESIGNS]
    if _git(repo, "status", "--porcelain", "--", DECISIONS).stdout.strip():
        paths.append(DECISIONS)
    if not _git(repo, "status", "--porcelain", "--", *paths).stdout.strip():
        return f"Nothing to commit for {name}: the log and the design views match the last commit.\n"
    decisions, notes = _new_lines(repo, design)
    message = f"design: {name}, {dv.plural(decisions, 'decision')}, {dv.plural(notes, 'note')}"
    added = _git(repo, "add", "-A", "--", *paths)
    if added.returncode != 0:
        raise EngineError(f"Refused: git add failed: {added.stderr.strip()}")
    # A commit with paths commits only those paths; other staged or changed files stay as they are.
    done = _git(repo, "commit", "-q", "-m", message, "--", *paths)
    if done.returncode != 0:
        raise EngineError(f"Refused: git commit failed: {done.stderr.strip() or done.stdout.strip()}")
    short = _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    # The kit names its commit (commit.created, 2.0.0-alpha.15) in a record commit of its own.
    from crav1_2.source_apply import commit_record
    record = commit_record(repo)
    tail = f" Recorded it as kit work in {record}." if record else ""
    return f"Committed {short}: {message}. Only the log and the design views are in it.{tail}\n"


def _new_lines(repo: Path, design: str) -> tuple[int, int]:
    """Design decisions and notes of this topic that the last commit does not hold yet."""
    import json

    from crav1_2.import_1x import _git

    shown = _git(repo, "show", f"HEAD:{EVENTS}")
    before = set()
    if shown.returncode == 0:
        for line in shown.stdout.splitlines():
            try:
                before.add(json.loads(line).get("id"))
            except (ValueError, AttributeError):
                continue
    decisions = notes = 0
    from crav1_2.repo import read_events

    for event in read_events(repo):
        if event["id"] in before or (event.get("data") or {}).get("design") != design:
            continue
        decisions += event["type"] == "decision.made"
        notes += event["type"] == "note.captured"
    return decisions, notes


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
    ending = wt.run_next("Save what this session said; it saves only after a yes:", "add-to-sot", "this-session")
    return "\n".join([
        dv.status_line(rec, parked=True),
        f"Parked: \"{where}\" ({day(at)})",
        summary,
        f"Come back with `{wt.command('design', None, dv.slug(rec['topic']))}`.",
        "",
        ending,
    ])
