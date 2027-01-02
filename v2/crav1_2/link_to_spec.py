"""link-to-spec (the spec skill's link-notes): read unread SoT notes against 2.0 specs.

The engine checks the gap-finder JSON, builds the cards, and writes events
and crav1-2 item lines. It does not commit. dry-run writes nothing. park and
resume use the session file.

Since 2.0.0-alpha.31 it writes only into a 2.0 spec (``spec_new.is_2_0_spec``); a 1.x spec folder is refused
with a plain reason. An open question is a ``question.opened`` event on the status page, never a spec line; a
closed one is ``question.answered``. With no slug the finder sorts each item onto one of the 2.0 specs, and one
card covers the whole sort; an item no spec fits is left for new-spec, never forced into a spec.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from crav1_2 import cards as shared_cards
from crav1_2.cards import card_problems
from crav1_2.ending import render_covered, render_held, render_settled
from crav1_2.errors import EngineError
from crav1_2 import view_model as vm
from crav1_2.finder_input import build as build_finder_input
from crav1_2.finder_input import build_sort
from crav1_2.fold_types import same_text
from crav1_2.holds import held_matches
from crav1_2.fold import fold_events
from crav1_2.ids import handle, new_id
from crav1_2.lines import line_has_mark, one_x_lines_unchanged
from crav1_2.lint import lint_events
from crav1_2.measure import judgment_of, measured
from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.names import PROJECT_DIR, SOT_DIR, SPECS_DIR
from crav1_2.refs import Names, code_of, names_for, short
from crav1_2.repo import EVENTS, append_events, by_user, git_user, read_events, rebuild_views, require_init
from crav1_2.schema import (
    HYPHEN_WORD,
    NOTE_ID,
    RUN_ID,
    SPEC_SLUG,
    WEAK,
    must_on_assumption,
    now_iso,
    parse_at,
    validate_event,
)
from crav1_2.sessions import write_session
from crav1_2.slice_parse import task_rows
from crav1_2.spec_edit import anchor_for, bullet_block, has_section, insert_sorted, sort_key
from crav1_2.spec_new import not_2_0_reason, specs_2_0
from crav1_2.ulid import ulid

_WORDS = "Words: <slug> or none for every 2.0 spec, note-<id>, dry-run, resume, park."
_NOTE = re.compile(r"^note-(\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*)$")
_ANSWERS = {
    "skip", "close-all", "pick-some", "accept-all", "change-some",
    "add-pointer", "open-question", "leave-out", "prefer-source",
    "keep-spec", "ask-owner", "use-proposed",
    # The batch card and the closing yes (C003): one prompt for the cards that remain, one yes for every write.
    "apply-all", "one-by-one", "not-now", "yes", "change-something",
}
_BATCH = ("apply-all", "one-by-one", "not-now")
_CLOSING = ("yes", "change-something", "not-now")
_WRITE = {"add-pointer", "prefer-source", "use-proposed"}
_ASK = {"open-question", "ask-owner"}
_LEAVE = {"leave-out", "keep-spec", "skip"}
_GAP_OPTIONS = {
    "silent": (
        ("add-pointer", "Write the proposed line into that section.", "A later run can unlink that item."),
        ("open-question", "Open it as a question on the status page.", "Answer it with a later note."),
        ("leave-out", "Record the gap and write no line.", "Run link-to-spec on this note again."),
    ),
    "conflicting": (
        ("prefer-source", "Write the proposed line and leave the current line.", "A later run can unlink that item."),
        ("keep-spec", "Leave the current line and write no line.", "Run link-to-spec on this note again."),
        ("ask-owner", "Open a question on the status page and leave the current line.", "Answer it with a later note."),
    ),
    "vague": (
        ("use-proposed", "Write the proposed line.", "A later run can unlink that item."),
        ("ask-owner", "Open a question on the status page.", "Answer it with a later note."),
        ("leave-out", "Record the gap and write no line.", "Run link-to-spec on this note again."),
    ),
}
_RECOMMENDED = {"silent": "add-pointer", "conflicting": "prefer-source", "vague": "use-proposed"}
_FINDER_KEYS = {"items"}
_ITEM_KEYS = {
    "status", "note", "passages", "impact", "uncertainty", "holds",
    "file", "section", "text", "who", "question", "attach", "weak",
    # The spec the finder sorts the item onto (2.0.0-alpha.31); null when no 2.0 spec fits.
    "spec",
}
_PAYLOAD_KEYS = {"at", "finder"}


@dataclass
class Invocation:
    slug: str | None = None
    note_id: str | None = None
    dry_run: bool = False
    resume: bool = False
    park: bool = False
    explicit_none: bool = False
    answer: str | None = None
    picks: list[int] = field(default_factory=list)
    run_pick: str | None = None


def parse_invocation(words: list[str]) -> Invocation:
    inv = Invocation()
    for word in words:
        if word == "none":
            inv.explicit_none = True
            continue
        if word == "dry-run":
            inv.dry_run = True
            continue
        if word == "resume":
            inv.resume = True
            continue
        if word == "park":
            inv.park = True
            continue
        match = _NOTE.fullmatch(word)
        if match:
            if inv.note_id:
                raise EngineError("Refused: note-<id> is given twice.")
            inv.note_id = match.group(1)
            continue
        if re.fullmatch(r"\d+", word):
            inv.picks.append(int(word))
            continue
        if isinstance(word, str) and RUN_ID.fullmatch(word):
            if inv.run_pick:
                raise EngineError("Refused: the session id is given twice.")
            inv.run_pick = word
            continue
        if word in _ANSWERS:
            if inv.answer and inv.answer != word:
                raise EngineError("Refused: the card word is given twice and they differ.")
            inv.answer = word
            continue
        if isinstance(word, str) and SPEC_SLUG.fullmatch(word):
            if inv.slug and inv.slug != word:
                raise EngineError("Refused: the spec slug is given twice and they differ.")
            if not inv.slug:
                inv.slug = word
                continue
        raise EngineError(f"Refused: unknown word {word}. {_WORDS}")
    if inv.note_id and inv.explicit_none:
        raise EngineError("Refused: none and note-<id> are different reads.")
    if inv.resume and inv.park:
        raise EngineError("Refused: resume and park are different steps.")
    if inv.dry_run and inv.answer:
        raise EngineError("Refused: dry-run writes nothing and takes no card word.")
    if inv.picks and inv.answer not in {"pick-some", "change-some", "change-something"}:
        raise EngineError("Refused: a number needs pick-some or change-some.")
    # No slug is the sort (2.0.0-alpha.31): the finder proposes the spec for each item among the 2.0 specs.
    return inv


def link_to_spec(repo: Path, words: list[str], payload: dict | None) -> dict:
    """One link-to-spec call. The result carries ``model_use`` next to ``wrote`` (crav1_2.measure)."""
    inv = parse_invocation(words)
    payload = _payload(payload)
    result = _link(repo, inv, payload)
    return measured(result, judgment_of(inv.answer, inv.picks, payload))


def _link(repo: Path, inv: Invocation, payload: dict) -> dict:
    if inv.resume or (inv.answer and "finder" not in payload) or (inv.park and "finder" not in payload):
        return _continue(repo, inv)
    require_init(repo)
    if "finder" not in payload:
        return _packet(repo, inv)
    plan = _build_plan(repo, inv, payload)
    if inv.dry_run:
        return _preview(plan)
    if not plan["cards"]:
        if plan.get("held") and not plan.get("unsorted"):
            return _suggest_held(plan)
        done = _finalize(repo, _shell(repo, plan, parked=False), [])
        if not plan.get("unsorted"):
            done["ending"] = render_covered()
        if plan.get("settled"):
            done["settled"] = list(plan["settled"])
            done["text"] = "\n".join(plan["settled"]) + "\n"
        return done
    session = _save(repo, plan, parked=inv.park, previous=None)
    if inv.answer:
        return _apply(repo, session, inv)
    return _show(session)


def _payload(payload: dict | None) -> dict:
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise EngineError("Refused: link-to-spec reads one JSON object.")
    extra = set(payload) - _PAYLOAD_KEYS
    if extra:
        raise EngineError(f"Refused: unknown field {sorted(extra)[0]}.")
    if "at" in payload:
        try:
            parse_at(payload["at"])
        except EngineError as exc:
            raise EngineError("Refused: at must be an ISO time with a numeric offset.") from exc
    return payload


def _continue(repo: Path, inv: Invocation) -> dict:
    require_init(repo)
    if inv.resume:
        session = _load(repo, "parked", inv.run_pick)
        if inv.dry_run:
            return _preview(session["payload"]["plan"])
        if inv.answer:
            return _apply(repo, session, inv)
        return _show(session)
    if inv.park and not inv.answer:
        session = _load(repo, "open", inv.run_pick)
        saved = _save(repo, session["payload"]["plan"], parked=True, previous=session)
        return _show(saved)
    session = _load(repo, "open", inv.run_pick, missing_ok=True)
    if session is None:
        parked = _load(repo, "parked", inv.run_pick, missing_ok=True)
        if parked is not None:
            raise EngineError("Refused: that run is parked. Say resume.")
        raise EngineError("Refused: no open link-to-spec run.")
    return _apply(repo, session, inv)


def _slugs(repo: Path, state: dict, inv: Invocation) -> list[str]:
    """The 2.0 specs this read is against: the named one (a 1.x folder is refused), or every 2.0 spec."""
    from crav1_2 import spec_lifecycle as sl  # noqa: PLC0415  a parked or retired spec is skipped (2.0.0-alpha.32)

    if inv.slug:
        problem = sl.inactive_problem(state, inv.slug, "link-notes")
        if problem:
            raise EngineError(problem)
        _spec_text(repo, inv.slug, state)
        return [inv.slug]
    found = [slug for slug in specs_2_0(repo, state) if sl.is_active(state, slug)]
    if not found:
        raise EngineError(f"Refused: the project has no 2.0 spec yet. Start one with "
                          f"`{wt.command('spec', 'new-spec', '<slug>')}`; link-notes writes only into a 2.0 spec.")
    return found


def _questions(state: dict, slug: str) -> list[dict]:
    """The spec's open questions from the log, oldest first."""
    rec = vm.slices_by_slug(state).get(slug)
    if rec is None:
        return []
    found = [row for row in (state.get("questions") or {}).values()
             if row.get("slice") == rec["slice"] and row.get("status") != "answered" and not row.get("missing")]
    found.sort(key=lambda row: (row.get("at", ""), row["question"]))
    return found


def _finder_spec(repo: Path, state: dict, slug: str) -> dict:
    return {
        "slug": slug,
        "label": vm.label(state, vm.slices_by_slug(state)[slug]["slice"]),
        "spec_text": _spec_text(repo, slug, state),
        "plan_text": _slice_file(repo, slug, "plan.md"),
        "tasks_text": _slice_file(repo, slug, "tasks.md"),
        "questions": _questions(state, slug),
    }


def _packet(repo: Path, inv: Invocation) -> dict:
    state, _events = _state(repo)
    slugs = _slugs(repo, state, inv)
    notes = _select_notes(state, inv, slugs)
    if not notes:
        return _empty(inv.slug, inv.dry_run)
    specs = [_finder_spec(repo, state, slug) for slug in slugs]
    if inv.slug:
        one = specs[0]
        finder = build_finder_input(inv.slug, notes, state, one["spec_text"], one["plan_text"], one["tasks_text"],
                                    one["questions"])
    else:
        finder = build_sort(specs, notes, state)
    return {
        "wrote": False,
        "dry_run": inv.dry_run,
        "needs_finder": True,
        "spec": inv.slug,
        "ending": None,
        "card_text": "",
        "cards": [],
        "proposed_items": [],
        "parked": None,
        "session": None,
        "events": [],
        "notes": [{"note": note["note"]} for note in notes],
        "finder_input": finder,
    }


def _slice_file(repo: Path, slug: str, name: str) -> str | None:
    path = repo / SPECS_DIR / slug / name
    if not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise EngineError(f"Refused: {name} is not readable UTF-8.") from exc


def _task_ids(repo: Path, slug: str) -> set[str] | None:
    text = _slice_file(repo, slug, "tasks.md")
    return None if text is None else {row.id for row in task_rows(text)}


def _empty(slug: str, dry_run: bool = False) -> dict:
    return {
        "wrote": False,
        "dry_run": dry_run,
        "needs_finder": False,
        "spec": slug,
        "ending": render_settled(None),
        "card_text": "",
        "cards": [],
        "proposed_items": [],
        "parked": None,
        "session": None,
        "events": [],
    }


def _build_plan(repo: Path, inv: Invocation, payload: dict) -> dict:
    state, events = _state(repo)
    slugs = _slugs(repo, state, inv)
    selected = _select_notes(state, inv, slugs)
    if inv.note_id and not selected:
        raise EngineError(f"Refused: {inv.note_id} is not a note.")
    allowed = {note["note"] for note in selected}
    if not allowed:
        raise EngineError("Refused: no unread note for that spec.")
    finder = payload.get("finder")
    if not isinstance(finder, dict) or set(finder) - _FINDER_KEYS:
        raise EngineError("Refused: finder must be an object with items.")
    rows = finder.get("items")
    if not isinstance(rows, list):
        raise EngineError("Refused: finder items must be a list.")
    at = payload.get("at") or now_iso()
    at = _after(at, events)
    ids = _Ids(state)
    names = names_for(repo, spec=inv.slug, state=state)
    facts: list[dict] = []

    def cite(note_id: str, passage_id: str, hint: str | None) -> tuple[str, str | None]:
        if note_id not in allowed and note_id not in {note["note"] for note in state["notes"].values()}:
            raise EngineError(f"Refused: {note_id} is not a note.")
        if allowed and note_id not in allowed:
            raise EngineError(f"Refused: {note_id} is not in this read.")
        passage = _passage(state, note_id, passage_id)
        weak = passage.get("weak") if "weak" in passage else hint
        if weak is not None and weak not in WEAK:
            raise EngineError("Refused: weak must be verbal, unmerged, ai-summary, inferred, or null.")
        for row in facts:
            if row["note"] == note_id and row["passage"] == passage_id:
                return row["fact"], row["weak"]
        existing = _existing_fact(state, note_id, passage_id, passage["quote"])
        if existing:
            known = state["facts"][existing]
            facts.append({
                "fact": existing, "note": note_id, "passage": passage_id,
                "quote": passage["quote"], "weak": known.get("weak"), "new": False,
            })
            return existing, known.get("weak")
        ident = ids.take("F")
        names.add(ident, passage["quote"])
        facts.append({
            "fact": ident, "note": note_id, "passage": passage_id,
            "quote": passage["quote"], "weak": weak, "new": True,
        })
        return ident, weak

    gaps = []
    unsorted = []
    known_tasks = {slug: _task_ids(repo, slug) for slug in slugs}
    for raw in rows:
        target = _target(raw, inv.slug, slugs)
        if target is None:
            # No 2.0 spec fits (2.0.0-alpha.31): the item is left for new-spec, never forced into a spec.
            unsorted.append(_left_for_new_spec(raw, state, allowed))
            continue
        gaps.append(_gap_from(raw, cite, ids, target, known_tasks[target]))
    gaps = [gap for gap in gaps if not gap.get("covered")]
    # Never ask again what an answer on record already settles (C003): one line each, and no card.
    answered = _on_record(events, git_user(repo))
    settled = [_settled(gap, answered[_gap_key(gap)]) for gap in gaps if _gap_key(gap) in answered]
    gaps = [gap for gap in gaps if _gap_key(gap) not in answered]
    for gap in gaps:
        _check_target(repo, state, gap)
    slices = {slug: vm.slices_by_slug(state)[slug]["slice"] for slug in slugs}
    if inv.slug:
        answers = _answer_rows(state, inv.slug, allowed, cite)
        cards = _cards(gaps, answers, ids, names)
        reads = [[note, inv.slug] for note in sorted(allowed)]
    else:
        # The sort: one card covers every item. Answers wait for link-notes <slug>, so a note with a matched
        # answer on a spec is not marked read against that spec.
        answers = []
        cards = _sort_cards(gaps, ids, names)
        waiting = {(match["note"], slug) for slug in slugs for rec in _questions(state, slug)
                   for match in rec.get("matches") or []}
        reads = [[note, slug] for note in sorted(allowed) for slug in slugs
                 if (note, slug) not in waiting and (note, slug) not in _read_pairs(state)]
    passages = []
    for note in selected:
        passages.extend(note.get("passage_list") or [])
    held = [] if cards else held_matches(repo, passages, state)
    return {
        "spec": inv.slug,
        "specs": slugs,
        "slices": slices,
        "notes": sorted(allowed),
        "reads": reads,
        "at": at,
        "facts": facts,
        "gaps": gaps,
        "answers": answers,
        "cards": cards,
        "held": held,
        "unsorted": unsorted,
        "reserved": sorted(ids.taken),
        "settled": settled,
    }


def _gap_key(gap: dict) -> tuple:
    return (gap["spec"], gap["kind"], tuple(sorted(gap["facts"])))


def _on_record(events: list[dict], user: str | None) -> dict[tuple, dict]:
    """The gaps this user already answered: (spec, kind, facts) to the latest decision on record (C003).

    Only the events written for this user count (``for``); another person's answer is not theirs."""
    gap_of, asked, found = {}, {}, {}
    for event in events:
        data = event.get("data") or {}
        if event.get("type") == "gap.found":
            gap_of[data["gap"]] = data
        elif event.get("type") == "card.asked":
            asked[data["card"]] = data.get("gap")
    for event in by_user(events, user):
        data = event.get("data") or {}
        if event.get("type") != "decision.recorded":
            continue
        gap = gap_of.get(asked.get(data.get("card")))
        if gap is None or not data.get("facts"):
            continue
        key = (gap["spec"], gap["kind"], tuple(sorted(data["facts"])))
        found[key] = {"chosen": data["chosen"], "at": str(event.get("at") or "")[:10], "for": event.get("for")}
    return found


def _settled(gap: dict, answer: dict) -> str:
    return shared_cards.settled_line(f"the {gap['kind']} gap \"{gap['text']}\" was answered {answer['chosen']} on "
                                     f"{answer['at']}", f"your answer in {EVENTS}")


def _read_pairs(state: dict) -> set[tuple[str, str]]:
    return {(row["note"], row["spec"]) for row in (state.get("reads") or {}).values()}


def _target(raw: object, slug: str | None, slugs: list[str]) -> str | None:
    """The spec a finder item goes onto: the named slug, or the finder's pick in the sort. None: no spec fits."""
    if not isinstance(raw, dict):
        raise EngineError("Refused: a finder item must be an object.")
    picked = raw.get("spec")
    if slug:
        if picked not in (None, slug):
            raise EngineError(f"Refused: a finder item names spec {picked}, but this read is against {slug}.")
        return slug
    if picked is None:
        if raw.get("status") == "covered":
            return slugs[0]
        return None
    if picked not in slugs:
        raise EngineError(f"Refused: a finder item names spec {picked}, which is not a 2.0 spec of this project. "
                          f"2.0 specs: {', '.join(slugs)}.")
    return picked


def _left_for_new_spec(raw: dict, state: dict, allowed: set[str]) -> dict:
    """An item no 2.0 spec fits: checked, kept in the reply for new-spec, and written nowhere."""
    note_id = _finder_note(raw.get("note"))
    if note_id not in allowed:
        raise EngineError(f"Refused: {note_id} is not in this read.")
    passages = raw.get("passages")
    if not isinstance(passages, list) or not passages or any(not isinstance(item, str) for item in passages):
        raise EngineError("Refused: an item left for new-spec cites its passages.")
    for passage in passages:
        _passage(state, note_id, passage)
    text = raw.get("text")
    if not isinstance(text, str) or not text.strip() or "\n" in text:
        raise EngineError("Refused: an item left for new-spec needs its proposed text on one line.")
    return {"note": note_id, "passages": list(passages), "text": text.strip()}


def _check_target(repo: Path, state: dict, gap: dict) -> None:
    """The section a gap names is in its spec or plan, and a see-also names one of the spec's open questions."""
    rel = f"{SPECS_DIR}/{gap['spec']}/{gap['file']}"
    if gap["attach"] == "see-also" and gap.get("question"):
        found = [rec for rec in _questions(state, gap["spec"]) if same_text(rec.get("text") or "", gap["question"])]
        if not found:
            raise EngineError(f"Refused: see-also names an open question {gap['spec']} does not have.")
        gap["question_id"] = found[0]["question"]
        return
    text = _slice_file(repo, gap["spec"], gap["file"])
    if text is None:
        raise EngineError(f"Refused: {rel} does not exist.")
    if not has_section(text, gap["section"]):
        raise EngineError(f"Refused: {rel} has no section {gap['section']}.")


def _gap_from(raw: object, cite, ids: "_Ids", spec: str, known_tasks: set[str] | None = None) -> dict:
    if not isinstance(raw, dict):
        raise EngineError("Refused: a finder item must be an object.")
    extra = set(raw) - _ITEM_KEYS
    if extra:
        raise EngineError(f"Refused: unknown finder field {sorted(extra)[0]}.")
    status = raw.get("status")
    if status not in {"covered", "silent", "conflicting", "vague"}:
        raise EngineError("Refused: status must be covered, silent, conflicting, or vague.")
    note_id = _finder_note(raw.get("note"))
    passages = raw.get("passages")
    if not isinstance(passages, list) or any(not isinstance(item, str) for item in passages):
        raise EngineError("Refused: passages must be a list of passage ids.")
    hint = raw.get("weak") if "weak" in raw else None
    if status == "covered" and not passages:
        return {"covered": True}
    if status != "covered" and not passages:
        raise EngineError("Refused: a gap cites a passage.")
    cited = [cite(note_id, passage, hint) for passage in passages]
    if status == "covered":
        return {"covered": True}
    impact = raw.get("impact")
    uncertainty = raw.get("uncertainty")
    if impact not in (1, 2, 3) or uncertainty not in (1, 2, 3):
        raise EngineError("Refused: impact and uncertainty must be 1, 2, or 3.")
    holds = raw.get("holds") if "holds" in raw else []
    if isinstance(holds, list):
        # A task may be typed as T12 or as its readable form, Name (T12).
        holds = [code_of(item) or item if isinstance(item, str) else item for item in holds]
    if not isinstance(holds, list) or any(not isinstance(item, str) or not re.fullmatch(r"T\d+", item) for item in holds):
        raise EngineError("Refused: holds must be a list of task ids like T12.")
    unknown = [item for item in holds if known_tasks is None or item not in known_tasks]
    if unknown:
        where = "the slice has no tasks.md" if known_tasks is None else "tasks.md does not have it"
        raise EngineError(f"Refused: holds names {unknown[0]}, but {where}.")
    file_name = raw.get("file") or "spec.md"
    if file_name not in {"spec.md", "plan.md"}:
        raise EngineError("Refused: a finder item writes spec.md or plan.md. Phase 1 adds no tasks.")
    section = raw.get("section")
    text = raw.get("text")
    if not isinstance(section, str) or not section.strip() or "\n" in section:
        raise EngineError("Refused: a gap needs a section.")
    if not isinstance(text, str) or not text.strip() or "\n" in text or "\r" in text:
        raise EngineError("Refused: a gap needs proposed text on one line.")
    if line_has_mark(text) or line_has_mark(section):
        raise EngineError("Refused: proposed text would write a 1.x mark.")
    attach = raw.get("attach") or "new"
    if attach not in {"new", "see-also"}:
        raise EngineError("Refused: attach must be new or see-also.")
    question = raw.get("question")
    if attach == "see-also" and (not isinstance(question, str) or not question.strip()):
        raise EngineError("Refused: see-also names the open question.")
    if question is not None and (not isinstance(question, str) or "\n" in question):
        raise EngineError("Refused: question must be a single line.")
    who = raw.get("who") or "the spec owner"
    if not isinstance(who, str) or not who.strip() or "\n" in who:
        raise EngineError("Refused: who must be a single line.")
    fact_ids = [item[0] for item in cited]
    weaks = {item[1] for item in cited}
    weak = next(iter(weaks)) if len(weaks) == 1 else None
    low = impact == 1 and not must_on_assumption("asm", text)
    return {
        "covered": False,
        "gap": ids.take("G"),
        "spec": spec,
        "kind": status,
        "impact": impact,
        "uncertainty": uncertainty,
        "holds": list(holds),
        "facts": fact_ids,
        "file": file_name,
        "section": section.strip(),
        "text": text.strip(),
        "attach": attach,
        "question": question.strip() if isinstance(question, str) else None,
        "who": who.strip(),
        "weak": weak,
        "low": low,
    }


def _answer_rows(state: dict, spec: str, allowed: set[str], cite) -> list[dict]:
    """The spec's open questions (``question.opened``) that a passage of an unread note may answer
    (``answer.matched`` by id), one row per question, oldest question first (2.0.0-alpha.31)."""
    rows = []
    for rec in _questions(state, spec):
        match = next((row for row in rec.get("matches") or [] if row["note"] in allowed), None)
        if match is None:
            continue
        fact, _weak = cite(match["note"], match["passage"], None)
        passage = _passage(state, match["note"], match["passage"])
        note = state["notes"][match["note"]]
        kinds = list(note.get("kinds") or [])
        kind = "session" if "session" in kinds else (kinds[0] if kinds else "note")
        rows.append({
            "note": match["note"],
            "passage": match["passage"],
            "question": rec.get("text") or handle(rec["question"]),
            "question_id": rec["question"],
            "quote": passage["quote"],
            "who": passage.get("who") or "person A",
            "date": note.get("date") or match["note"][:10],
            "kind": kind,
            "fact": fact,
        })
    return rows


def _sort_cards(gaps: list[dict], ids: "_Ids", names: Names | None = None) -> list[dict]:
    """The one card of the sort (2.0.0-alpha.31): each item, the spec it is sorted onto, and its line."""
    names = names or Names()
    if not gaps:
        return []
    gaps = sorted(gaps, key=lambda gap: (gap["spec"], gap["gap"]))
    facts = []
    for gap in gaps:
        for fact in gap["facts"]:
            if fact not in facts:
                facts.append(fact)
    specs = sorted({gap["spec"] for gap in gaps})
    options = [
        _option("accept-all", "Write every line into the spec it is sorted onto.", "A later run can unlink each item."),
        _option("pick-some", "Write only the numbered lines.", "Run link-notes with that spec for one you left out."),
        _option("skip", "Write no line; the notes count as read.", "Run link-notes with note-<id> again."),
    ]
    card = _backed(
        f"Sort these {len(gaps)} lines onto {len(specs)} spec{'s' if len(specs) != 1 else ''}?",
        options,
        "accept-all" if facts else None,
        facts,
        gaps[0]["who"],
        "No cited passage backs this sort.",
    )
    lines = [f"{number}. {gap['spec']} · {gap['section']}: {gap['text']}" for number, gap in enumerate(gaps, 1)]
    entry = {
        "role": "sort",
        "card_id": ids.take("C"),
        "gap": gaps[0]["gap"],
        "gap_ids": [gap["gap"] for gap in gaps],
        "card": card,
        "preamble": "Sorted:\n" + "\n".join(lines),
        "proposed": [_item_preview(gap, "accept-all") | {"origin": "src"} for gap in gaps],
    }
    entry["card_text"] = _render(entry["card"], entry["preamble"], names)
    problems = card_problems(card)
    if problems:
        raise EngineError("Refused: " + problems[0])
    return [entry]


def _cards(gaps: list[dict], answers: list[dict], ids: "_Ids", names: Names | None = None) -> list[dict]:
    names = names or Names()
    real = [gap for gap in gaps if not gap.get("covered")]
    high = [gap for gap in real if not gap["low"]]
    low = [gap for gap in real if gap["low"]]
    high.sort(key=lambda gap: (-(gap["impact"] * gap["uncertainty"]), -gap["impact"], gap["gap"]))
    low.sort(key=lambda gap: gap["gap"])
    cards = [_gap_card(gap, ids, names) for gap in high]
    if low:
        cards.append(_assumption_card(low, ids, names))
    if answers:
        cards.append(_answer_card(answers, ids, names))
    for card in cards:
        problems = card_problems(card["card"])
        if problems:
            raise EngineError("Refused: " + problems[0])
    return cards


def _gap_card(gap: dict, ids: "_Ids", names: Names) -> dict:
    options = [_option(*row) for row in _GAP_OPTIONS[gap["kind"]]]
    card = _backed(
        f"What should the spec do with this {gap['kind']} gap?",
        options,
        _RECOMMENDED[gap["kind"]] if gap["facts"] else None,
        gap["facts"],
        gap["who"],
        "No cited passage backs a recommendation for this gap.",
    )
    holds = names.refs(gap["holds"])
    preamble = (
        f"Impact {gap['impact']}, uncertainty {gap['uncertainty']}, holds {holds}.\n"
        f"Proposed: {gap['text']}"
    )
    entry = {
        "role": "gap",
        "card_id": ids.take("C"),
        "gap": gap["gap"],
        "gap_ids": [gap["gap"]],
        "card": card,
        "preamble": preamble,
        "proposed": [],
    }
    entry["card_text"] = _render(card, preamble, names)
    entry["proposed"] = _preview_lines(gap, card.get("recommended"))
    return entry


def _assumption_card(gaps: list[dict], ids: "_Ids", names: Names) -> dict:
    facts = []
    for gap in gaps:
        for fact in gap["facts"]:
            if fact not in facts:
                facts.append(fact)
    options = [
        _option("accept-all", "Record every assumption and write the lines.", "A later fact can close an assumption."),
        _option("change-some", "Record only the numbered assumptions.", "Run link-to-spec again for one you left out."),
        _option("skip", "Record none of them.", "Resume and choose accept-all."),
    ]
    who = gaps[0]["who"]
    card = _backed(
        "These low-impact gaps can be recorded as assumptions.",
        options,
        "accept-all" if facts else None,
        facts,
        who,
        "No cited passage backs these assumptions.",
    )
    lines = [f"{number}. {gap['text']}" for number, gap in enumerate(gaps, 1)]
    preamble = "Assumptions:\n" + "\n".join(lines)
    entry = {
        "role": "assumptions",
        "card_id": ids.take("C"),
        "gap": gaps[0]["gap"],
        "gap_ids": [gap["gap"] for gap in gaps],
        "card": card,
        "preamble": preamble,
        "proposed": [],
    }
    entry["card_text"] = _render(card, preamble, names)
    entry["proposed"] = []
    for gap in gaps:
        entry["proposed"].extend(_preview_lines(gap, "accept-all"))
    return entry


def _answer_card(answers: list[dict], ids: "_Ids", names: Names) -> dict:
    facts = []
    for answer in answers:
        if answer["fact"] not in facts:
            facts.append(answer["fact"])
    count = len(answers)
    options = [
        _option("close-all", "Close every listed question and write Answered.", "The questions stay open if you skip."),
        _option("pick-some", "Close only the numbered questions.", "Run link-to-spec again for one you left open."),
        _option("skip", "Leave the questions open.", "Resume and choose close-all."),
    ]
    who = answers[0]["who"]
    card = _backed(
        f"These {count} open questions have answers in the SoT",
        options,
        "close-all" if facts else None,
        facts,
        who,
        "No cited passage backs these answers.",
    )
    lines = []
    for number, answer in enumerate(answers, 1):
        lines.append(f"{number}. {answer['question']}")
        lines.append(f"   \"{answer['quote']}\"")
    entry = {
        "role": "answers",
        "card_id": ids.take("C"),
        "gap": None,
        "gap_ids": [],
        "answer_gap": ids.take("G"),
        "card": card,
        "preamble": "\n".join(lines),
        "proposed": [_answered_preview(answer) for answer in answers],
    }
    entry["card_text"] = _render(card, entry["preamble"], names)
    return entry


def _backed(question: str, options: list[dict], recommended: str | None, facts: list[str], who: str, missing: str) -> dict:
    card = {"question": question, "options": options, "recommended": None}
    if recommended and facts:
        card["recommended"] = recommended
        card["facts"] = list(facts)
    else:
        card["recommended"] = None
        card["missing_fact"] = f"{missing} {who} could give it."
    return card


def _option(word: str, impact: str, undo: str) -> dict:
    if not HYPHEN_WORD.fullmatch(word):
        raise EngineError("Refused: an option word is hyphen-only.")
    return {"word": word, "impact": impact, "undo": undo}


def _end(text: str) -> str:
    body = text.rstrip()
    if body.endswith((".", "?", "!")):
        return body
    return body + "."


def _render(card: dict, preamble: str, names: Names | None = None) -> str:
    names = names or Names()
    lines = []
    if preamble.strip():
        lines.append(preamble.rstrip())
        lines.append("")
    lines.append("Card: " + card["question"])
    options = list(card["options"])
    recommended = card.get("recommended")
    if recommended:
        options.sort(key=lambda option: option["word"] != recommended)
    words = {option["word"] for option in card["options"]}
    for option in options:
        label = " ".join(part.capitalize() for part in option["word"].split("-"))
        impact = _end(option["impact"])
        undo = _end(option["undo"])
        if option["word"] == recommended:
            facts = names.refs(list(card.get("facts") or []))
            why = f"{facts} is cited in the note" if len(card.get("facts") or []) == 1 else f"{facts} are cited in the note"
            lines.append(
                f"- **{label} (Recommended)** (`{option['word']}`): {impact} Undo: {undo} Why: {why}."
            )
        elif option["word"] in {"pick-some", "change-some"}:
            lines.append(
                f"- **{label}** (`{option['word']}`): {impact} Type the numbers, e.g. 1 3. Undo: {undo}"
            )
        else:
            lines.append(f"- **{label}** (`{option['word']}`): {impact} Undo: {undo}")
    if "skip" not in words:
        lines.append("- **Skip** (`skip`): Leave this for later. Undo: Resume and answer it.")
    if not recommended:
        lines.append("Missing fact: " + card["missing_fact"])
    return "\n".join(lines) + "\n"


def _preview_lines(gap: dict, word: str | None) -> list[dict]:
    if word in _LEAVE or word is None:
        return []
    if word in _ASK or (word == "accept-all"):
        return [_item_preview(gap, word)]
    if word in _WRITE or word == "accept-all":
        return [_item_preview(gap, word)]
    return []


def _item_preview(gap: dict, word: str) -> dict:
    origin = "asm" if word == "accept-all" else "src"
    if word in _ASK:
        # An open question is an event shown on the generated status page (2.0.0-alpha.31), not a spec line.
        return {"file": f"{SPECS_DIR}/{gap['spec']}/status.md", "origin": "question", "text": gap["text"],
                "section": "Open questions"}
    return {
        "file": f"{SPECS_DIR}/{gap['spec']}/{gap['file']}" if "spec" in gap else gap["file"],
        "origin": origin,
        "text": gap["text"],
        "section": gap["section"],
    }


def _answered_preview(answer: dict, spec: str | None = None) -> dict:
    return {
        "file": f"{SPECS_DIR}/{spec}/status.md" if spec else "status.md",
        "origin": "answer",
        "text": answer["question"],
        "section": "Answered questions",
    }


def _preview(plan: dict) -> dict:
    texts = [card["card_text"] for card in plan["cards"]]
    proposed = []
    for card in plan["cards"]:
        proposed.extend(card["proposed"])
    if not plan["cards"]:
        ending = _quiet_ending(plan)
    else:
        ending = None
    return {
        "wrote": False,
        "dry_run": True,
        "needs_finder": False,
        "spec": plan["spec"],
        "ending": ending,
        "card_text": texts[0] if texts else "",
        "cards": texts,
        "proposed_items": proposed,
        "for_new_spec": list(plan.get("unsorted") or []),
        "parked": None,
        "session": None,
        "events": [],
    }


def _quiet_ending(plan: dict) -> str:
    """The ending of a run with no card: left for new-spec, held by a question, or covered."""
    if plan.get("unsorted"):
        return _new_spec_ending(plan["unsorted"])
    return render_held(plan["held"]) if plan.get("held") else render_covered()


def _new_spec_ending(unsorted: list[dict], recorded: str | None = None) -> str:
    """Items no 2.0 spec fits (2.0.0-alpha.31): offer a new spec for them. Runs nothing."""
    from crav1_2.ending import _check  # noqa: PLC0415

    count = len(unsorted)
    lines = ["Run next:",
             f"{count} item{'s' if count != 1 else ''} fit no 2.0 spec and stay out of every spec. Start a spec for "
             f"{'them' if count != 1 else 'it'}; link-notes then reads the note against it:",
             f"`{wt.command('spec', 'new-spec', '<slug>')}`"]
    if recorded:
        lines += ["", f"Also recorded: {recorded}."]
    text = "\n".join(lines) + "\n"
    _check(text)
    return text


def _suggest_held(plan: dict) -> dict:
    """Covered would say nothing needed, but an open question still holds a task."""
    return {
        "wrote": False,
        "dry_run": False,
        "needs_finder": False,
        "spec": plan["spec"],
        "ending": render_held(plan["held"]),
        "card_text": "",
        "cards": [],
        "proposed_items": [],
        "parked": None,
        "session": None,
        "events": [],
    }


def _shell(repo: Path, plan: dict, *, parked: bool) -> dict:
    state, events = _state(repo)
    run = _next_run(repo, events)
    body = write_session(
        repo, run, "parked" if parked else "open", step="card" if plan["cards"] else "done",
        at=plan["at"], payload={"flow": "link-to-spec", "spec": plan["spec"], "plan": plan, "cursor": 0, "choices": []},
    )
    return body


def _save(repo: Path, plan: dict, *, parked: bool, previous: dict | None) -> dict:
    if previous is None:
        return _shell(repo, plan, parked=parked)
    payload = dict(previous["payload"])
    payload["plan"] = plan
    body = write_session(
        repo, previous["id"], "parked" if parked else previous["status"],
        step=previous.get("step") or "card", left=previous.get("left") or [],
        at=plan["at"], payload=payload,
    )
    return body


def _batch_open(payload: dict) -> bool:
    """Two or more cards remain and the user has not asked to go one by one: they share one batch card."""
    return len(payload["plan"]["cards"]) - payload["cursor"] >= 2 and not payload.get("one_by_one")


def _issue(plan: dict, card: dict) -> str:
    if card["role"] == "gap":
        gap = next(row for row in plan["gaps"] if row["gap"] == card["gap"])
        return f"{gap['kind'].capitalize()} gap: {gap['text']}"
    if card["role"] == "assumptions":
        return f"{len(card['gap_ids'])} low-impact gaps as assumptions"
    if card["role"] == "answers":
        return f"{len(plan['answers'])} open questions with a matched answer"
    return f"Sort {len(card['gap_ids'])} lines onto the specs"


def _where(plan: dict, file: str) -> str:
    """The full path of a write: the answers card names only its status page."""
    return f"{SPECS_DIR}/{plan['spec']}/{file}" if "/" not in file and plan.get("spec") else file


def _batch_text(plan: dict, cursor: int) -> str:
    """The one prompt for the cards that remain (C003): the findings table, one bullet each, the card, On yes."""
    items, destinations = [], []
    for card in plan["cards"][cursor:]:
        body = card["card"]
        recommended = body.get("recommended")
        words = [option["word"] for option in body["options"]]
        items.append({
            "id": card["card_id"],
            "issue": _issue(plan, card),
            "options": words + ([] if "skip" in words else ["skip"]),
            "recommendation": recommended or "skip, no cited passage backs a recommendation",
            "why": f"{', '.join(body['facts'])} cited in the note" if recommended else body["missing_fact"],
        })
        if recommended:
            destinations += [_where(plan, row["file"]) for row in card["proposed"]]
    text = shared_cards.batch_card(items, destinations + [EVENTS],
                                   one_by_one="shows each card in turn, then one closing yes lists every write.")
    return shared_cards.checked(text)


def _pending(plan: dict, choices: list[dict]) -> list[dict]:
    """What the closing yes writes: each answered card's lines, and the answers in the log."""
    rows = []
    gaps = {gap["gap"]: gap for gap in plan["gaps"]}
    for choice in choices:
        card, word, picks = plan["cards"][choice["index"]], choice["word"], choice["picks"]
        if word == "skip":
            continue
        if card["role"] == "gap":
            previews = _preview_lines(gaps[card["gap"]], word)
        elif card["role"] in {"assumptions", "sort", "answers"}:
            every = list(card["proposed"])
            all_word = {"assumptions": "accept-all", "sort": "accept-all", "answers": "close-all"}[card["role"]]
            previews = every if word == all_word else [every[n - 1] for n in picks if 1 <= n <= len(every)]
        else:
            previews = []
        rows += [{"file": _where(plan, row["file"]), "text": f"{row.get('section') or ''}: {row['text']}".lstrip(": ")}
                 for row in previews]
    rows.append({"file": EVENTS, "text": f"{len(choices)} answers, as events"})
    return rows


def _closing_text(plan: dict, choices: list[dict]) -> str:
    text = shared_cards.closing_card(_pending(plan, choices),
                                     change="change-something 2 answers the second card again")
    return shared_cards.checked(text)


def _show(session: dict) -> dict:
    plan = session["payload"]["plan"]
    cursor = session["payload"]["cursor"]
    card = plan["cards"][min(cursor, len(plan["cards"]) - 1)]
    parked = session["id"] if session["status"] == "parked" else None
    if session["payload"].get("closing"):
        text = _closing_text(plan, session["payload"]["choices"])
    elif _batch_open(session["payload"]):
        text = _batch_text(plan, cursor)
    else:
        text = card["card_text"]
    if plan.get("settled"):
        text = "\n".join(plan["settled"]) + "\n\n" + text
    return {
        "wrote": False,
        "dry_run": False,
        "needs_finder": False,
        "spec": plan["spec"],
        "ending": None,
        "card_text": text,
        "cards": [text],
        "proposed_items": card["proposed"],
        "settled": list(plan.get("settled") or []),
        "parked": parked,
        "session": session["id"],
        "events": [],
    }


def _apply(repo: Path, session: dict, inv: Invocation) -> dict:
    payload = session["payload"]
    plan = payload["plan"]
    cursor = payload["cursor"]
    if payload.get("closing"):
        return _closing_answer(repo, session, inv)
    if cursor >= len(plan["cards"]):
        return _finalize(repo, session, payload["choices"])
    if inv.answer in _BATCH and _batch_open(payload):
        return _batch_answer(repo, session, inv)
    card = plan["cards"][cursor]
    _check_answer(card, inv)
    if _batch_open(payload):
        # The first card's own word on the batch card goes card by card, so it ends on the closing yes too (C003).
        payload["one_by_one"] = True
    payload["choices"].append({"index": cursor, "word": inv.answer, "picks": list(inv.picks)})
    payload["cursor"] = cursor + 1
    if payload["cursor"] >= len(plan["cards"]) and payload.get("one_by_one"):
        # One by one ends on the closing yes that lists every write (C003); nothing is written before it.
        payload["closing"] = True
    status = session["status"]
    saved = write_session(
        repo, session["id"], status, step="card", at=plan["at"], payload=payload,
    )
    if payload["cursor"] >= len(plan["cards"]) and not payload.get("closing"):
        return _finalize(repo, saved, payload["choices"])
    return _show(saved)


def _park(repo: Path, session: dict, payload: dict) -> dict:
    saved = write_session(repo, session["id"], "parked", step="card", at=payload["plan"]["at"], payload=payload)
    return _show(saved)


def _batch_answer(repo: Path, session: dict, inv: Invocation) -> dict:
    """The batch card's answer: apply-all is the one closing yes; one-by-one shows each card; not-now parks."""
    payload = session["payload"]
    plan = payload["plan"]
    if inv.picks:
        raise EngineError(f"Refused: {inv.answer} takes no numbers.")
    if inv.answer == "not-now":
        return _park(repo, session, payload)
    if inv.answer == "one-by-one":
        payload["one_by_one"] = True
        saved = write_session(repo, session["id"], session["status"], step="card", at=plan["at"], payload=payload)
        return _show(saved)
    for index in range(payload["cursor"], len(plan["cards"])):
        payload["choices"].append({"index": index, "word": plan["cards"][index]["card"].get("recommended") or "skip",
                                   "picks": []})
    payload["cursor"] = len(plan["cards"])
    saved = write_session(repo, session["id"], session["status"], step="card", at=plan["at"], payload=payload)
    return _finalize(repo, saved, payload["choices"])


def _closing_answer(repo: Path, session: dict, inv: Invocation) -> dict:
    """The closing yes: yes writes everything listed; change-something N answers card N again; not-now parks."""
    payload = session["payload"]
    plan = payload["plan"]
    if inv.answer not in _CLOSING:
        raise EngineError(f"Refused: {inv.answer} is not an option on this card. Words: {', '.join(_CLOSING)}.")
    if inv.answer == "not-now":
        return _park(repo, session, payload)
    if inv.answer == "yes":
        return _finalize(repo, session, payload["choices"])
    if len(inv.picks) != 1 or not 1 <= inv.picks[0] <= len(plan["cards"]):
        raise EngineError(f"Refused: change-something takes the number of one card, 1 to {len(plan['cards'])}.")
    again = inv.picks[0] - 1
    payload["choices"] = [choice for choice in payload["choices"] if choice["index"] < again]
    payload["cursor"] = again
    payload["closing"] = False
    saved = write_session(repo, session["id"], session["status"], step="card", at=plan["at"], payload=payload)
    return _show(saved)


def _check_answer(card: dict, inv: Invocation) -> None:
    if not inv.answer:
        raise EngineError("Refused: the card needs a word.")
    words = [option["word"] for option in card["card"]["options"]]
    allowed = set(words)
    allowed.add("skip")
    if inv.answer not in allowed:
        listed = ", ".join(words + (["skip"] if "skip" not in words else []))
        raise EngineError(f"Refused: {inv.answer} is not an option on this card. Words: {listed}.")
    if inv.answer in {"pick-some", "change-some"} and not inv.picks:
        raise EngineError(f"Refused: {inv.answer} takes numbers, for example 1 3.")
    if inv.picks and inv.answer not in {"pick-some", "change-some"}:
        raise EngineError("Refused: a number needs pick-some or change-some.")


def _finalize(repo: Path, session: dict, choices: list[dict]) -> dict:
    plan = session["payload"]["plan"]
    state, existing = _state(repo)
    ids = _Ids(state, plan.get("reserved") or [])
    built = _effects(repo, plan, choices, ids)
    marked = {(note_id, row["value"]) for note_id, rows in (state.get("marks") or {}).items() for row in rows
              if row["mark"] == "used_by"}
    events = _events(plan, built, session["id"], marked)
    for event in events:
        validate_event(event)
    before = lint_events(existing, repo)
    after = lint_events(existing + [validate_event(event) for event in events], repo)
    fresh = [row for row in after if row not in before]
    if fresh:
        raise EngineError("Refused: " + fresh[0]["message"])
    _commit_files(repo, built["files"])
    if events:
        append_events(repo, events)
    rebuild_views(repo)
    write_session(repo, session["id"], "ended", step="done", left=built["left"], at=plan["at"], payload=session["payload"])
    recorded = _recorded(built, plan.get("specs") or [plan["spec"]])
    unsorted = list(plan.get("unsorted") or [])
    return {
        "wrote": True,
        "dry_run": False,
        "needs_finder": False,
        "spec": plan["spec"],
        "ending": _new_spec_ending(unsorted, recorded) if unsorted else render_settled(recorded),
        "card_text": "",
        "cards": [],
        "proposed_items": built["written"],
        "for_new_spec": unsorted,
        "parked": None,
        "session": session["id"],
        "events": [validate_event(event) for event in events],
        "todo_candidates": _todo_candidates(plan, built),
    }


def _todo_candidates(plan: dict, built: dict) -> list[dict]:
    """Open questions this run opened. The ending offers each as a personal todo; nothing is added here."""
    slugs = {slice_id: slug for slug, slice_id in (plan.get("slices") or {}).items()}
    rows = []
    for kind, data in built["extras"]:
        if kind == "question.opened":
            rows.append({"text": f"Get an answer from {data.get('who') or 'the spec owner'}: {data['text']}",
                         "spec": slugs.get(data.get("slice"), plan["spec"])})
    return rows


def _effects(repo: Path, plan: dict, choices: list[dict], ids: "_Ids") -> dict:
    files: dict[str, str] = {}
    extras: list[tuple[str, dict]] = []
    written = []
    left = []
    gaps = {gap["gap"]: gap for gap in plan["gaps"] if not gap.get("covered")}
    choice_by_index = {choice["index"]: choice for choice in choices}

    def text_of(rel: str) -> str:
        if rel not in files:
            path = repo / rel
            if not path.is_file():
                raise EngineError(f"Refused: {rel} does not exist. A spec is created only by new-spec.")
            files[rel] = path.read_text(encoding="utf-8")
        return files[rel]

    def put(rel: str, updated: str) -> None:
        files[rel] = updated

    for index, card in enumerate(plan["cards"]):
        choice = choice_by_index.get(index)
        word = choice["word"] if choice else "skip"
        picks = choice["picks"] if choice else []
        if word == "skip":
            left.append(card["card_id"])
            continue
        if card["role"] == "gap":
            _apply_gap(card, gaps[card["gap"]], word, ids, plan, extras, written, text_of, put)
        elif card["role"] == "assumptions":
            chosen = _picked(card, picks, word)
            _apply_assumptions(card, [gaps[gid] for gid in chosen], word, ids, plan, extras, written, text_of, put)
        elif card["role"] == "answers":
            chosen_answers = _picked_answers(plan, card, picks, word)
            _apply_answers(card, chosen_answers, word, ids, plan, extras, written, text_of, put)
        elif card["role"] == "sort":
            chosen = _picked(card, picks, "accept-all" if word == "accept-all" else "change-some")
            if not chosen:
                raise EngineError("Refused: pick-some takes numbers, for example 1 3.")
            for gap_id in chosen:
                gap = gaps[gap_id]
                item = ids.take("I")
                _write_bullet(gap, item, "src", gap["facts"], gap["section"], gap["file"], None, plan, written,
                              text_of, put)
                _decision(extras, ids, card, word, plan, gap["facts"], [item, *gap["holds"]],
                          "The item is in the spec.", "The proposed line is written.")
    return {"files": files, "extras": extras, "written": written, "left": left}


def _picked(card: dict, picks: list[int], word: str) -> list[str]:
    gap_ids = card["gap_ids"]
    if word == "accept-all":
        return list(gap_ids)
    if len(picks) != len(set(picks)):
        raise EngineError("Refused: a number is repeated.")
    chosen = []
    for number in picks:
        if number < 1 or number > len(gap_ids):
            raise EngineError(f"Refused: {number} is not one of the assumptions.")
        chosen.append(gap_ids[number - 1])
    return chosen


def _picked_answers(plan: dict, card: dict, picks: list[int], word: str) -> list[dict]:
    rows = plan["answers"]
    if word == "close-all":
        return list(rows)
    if len(picks) != len(set(picks)):
        raise EngineError("Refused: a number is repeated.")
    chosen = []
    for number in picks:
        if number < 1 or number > len(rows):
            raise EngineError(f"Refused: {number} is not one of the questions.")
        chosen.append(rows[number - 1])
    return chosen


def _apply_gap(card, gap, word, ids, plan, extras, written, text_of, put) -> None:
    if word in _LEAVE:
        if gap["holds"]:
            _decision(extras, ids, card, word, plan, gap["facts"], gap["holds"], "No line was written.", "The current line stays.")
        return
    if word in _ASK:
        # An open question is a question.opened event on the status page (2.0.0-alpha.31), never a spec line. The
        # tasks it holds are in the decision; tasks.md is a generated view.
        extras.append(("question.opened", {"question": new_id("question"), "slice": plan["slices"][gap["spec"]],
                                           "text": gap["text"], "who": gap["who"]}))
        _decision(extras, ids, card, word, plan, gap["facts"], gap["holds"], "The question is on the status page.",
                  "An open question was opened.")
        return
    if gap["attach"] == "see-also" and gap.get("question_id"):
        # A passage that speaks to an open question: a match on that question, shown on the status page.
        fact = _fact_row(plan, gap["facts"][0])
        extras.append(("answer.matched", {"note": fact["note"], "passage": fact["passage"],
                                          "spec": gap["spec"], "question": gap["question_id"]}))
        _decision(extras, ids, card, word, plan, gap["facts"], gap["holds"], "The match is on the status page.",
                  "The passage is matched to the open question.")
        return
    item = ids.take("I")
    _write_bullet(gap, item, "src", gap["facts"], gap["section"], gap["file"], None, plan, written, text_of, put)
    affects = [item, *gap["holds"]]
    _decision(extras, ids, card, word, plan, gap["facts"], affects, "The item is in the spec.", "The proposed line is written.")


def _fact_row(plan: dict, fact: str) -> dict:
    for row in plan["facts"]:
        if row["fact"] == fact:
            return row
    raise EngineError(f"Refused: {fact} is not cited in this run.")


def _apply_assumptions(card, gaps, word, ids, plan, extras, written, text_of, put) -> None:
    if not gaps:
        raise EngineError("Refused: change-some takes numbers, for example 1 3.")
    items = []
    facts = []
    for gap in gaps:
        if must_on_assumption("asm", gap["text"]):
            raise EngineError("Refused: MUST is not allowed on an asm item.")
        item = ids.take("I")
        assumption = ids.take("A")
        extras.append(("assumption.recorded", {
            "assumption": assumption,
            "gap": gap["gap"],
            "text": gap["text"],
            "owner": gap["who"],
            "confirms_if": "A later source cites the same passage.",
            "breaks_if": "A later source contradicts the passage.",
        }))
        blocks = "none" if gap["section"] == "Open questions" else None
        _write_bullet(gap, item, "asm", [assumption], gap["section"], gap["file"], blocks, plan, written, text_of, put, text=gap["text"])
        items.append(item)
        for fact in gap["facts"]:
            if fact not in facts:
                facts.append(fact)
    _decision(
        extras, ids, card, word, plan, facts, items,
        "The assumptions are recorded.",
        "The assumption lines are in the spec.",
    )


def _apply_answers(card, answers, word, ids, plan, extras, written, text_of, put) -> None:
    if not answers:
        raise EngineError("Refused: pick-some takes numbers, for example 1 3.")
    for answer in answers:
        # The question closes in the log (2.0.0-alpha.31): question.answered with the cited fact, shown under
        # Answered questions on the status page. The spec gets no line.
        extras.append(("question.answered", {"question": answer["question_id"], "answer": _sentence(answer),
                                             "refs": [answer["fact"]]}))


def _write_bullet(gap, item, origin, refs, section, file_name, blocks, plan, written, text_of, put, text=None) -> None:
    prose = text if text is not None else gap["text"]
    weak = gap.get("weak") if origin == "src" else None
    anchor = anchor_for(gap["facts"][0]) if origin == "asm" and gap.get("facts") else anchor_for(refs[0])
    block_lines = bullet_block(prose, origin, refs, weak, item, blocks=blocks, anchor=anchor)
    rel = f"{SPECS_DIR}/{gap['spec']}/{file_name}"
    put(rel, insert_sorted(text_of(rel), section, block_lines, sort_key(prose)))
    extras_item = {
        "item": item,
        "spec": gap["spec"],
        "file": file_name,
        "section": section,
        "text": prose,
        "origin": origin,
        "refs": list(refs),
    }
    written.append({"file": rel, "item": item, "origin": origin, "text": prose, "preview": "\n".join(block_lines)})
    gap.setdefault("_items", []).append(extras_item)


def _decision(extras, ids, card, word, plan, facts, affects, check, accepting) -> str:
    if not facts or not affects:
        return ""
    decision = ids.take("D")
    over = [option["word"] for option in card["card"]["options"] if option["word"] != word]
    if word == "skip":
        over = [option["word"] for option in card["card"]["options"]]
    extras.append(("decision.recorded", {
        "decision": decision,
        "card": card["card_id"],
        "chosen": word,
        "over": over,
        "accepting": accepting,
        "facts": list(facts),
        "affects": list(affects),
        "check": check,
    }))
    return decision


def _used_by(plan: dict, built: dict, marked: set[tuple[str, str]]) -> list[tuple[str, dict]]:
    """The Used by mark (C001, the shared conventions): a note a spec now quotes, in a line written into the spec or
    in the answer that closes one of its questions, gets one ``note.marked`` (used_by ``spec <slug>``), the same mark
    from-notes writes. Once per note and spec: a note already marked for that spec gets none."""
    note_of = {row["fact"]: row["note"] for row in plan["facts"]}
    pairs: list[tuple[str, str]] = []
    for gap in plan["gaps"]:
        if gap.get("_items"):
            pairs += [(note_of[fact], gap["spec"]) for fact in gap["facts"] if fact in note_of]
    for kind, data in built["extras"]:
        if kind == "question.answered" and plan.get("spec"):
            pairs += [(note_of[fact], plan["spec"]) for fact in data.get("refs") or [] if fact in note_of]
    rows = []
    for note_id, slug in pairs:
        value = f"spec {slug}"
        if (note_id, value) not in marked:
            marked.add((note_id, value))
            rows.append(("note.marked", {"note": note_id, "mark": "used_by", "value": value}))
    return rows


def _events(plan: dict, built: dict, run: str, marked: set[tuple[str, str]] | None = None) -> list[dict]:
    rows: list[tuple[str, dict]] = []
    for fact in plan["facts"]:
        if not fact["new"]:
            continue
        rows.append(("fact.cited", {
            "fact": fact["fact"], "note": fact["note"], "passage": fact["passage"],
            "quote": fact["quote"], "weak": fact["weak"],
        }))
    for gap in plan["gaps"]:
        if gap.get("covered"):
            continue
        rows.append(("gap.found", {
            "gap": gap["gap"], "spec": gap["spec"], "kind": gap["kind"], "facts": list(gap["facts"]),
            "impact": gap["impact"], "uncertainty": gap["uncertainty"], "holds": list(gap["holds"]),
        }))
    for card in plan["cards"]:
        if card["role"] == "answers":
            facts = list(card["card"].get("facts") or [])
            if not facts:
                continue
            rows.append(("gap.found", {
                "gap": card["answer_gap"], "spec": plan["spec"], "kind": "vague", "facts": facts,
                "impact": 2, "uncertainty": 1, "holds": [],
            }))
            card["gap"] = card["answer_gap"]
        rows.append(("card.asked", _card_event(card)))
    for gap in plan["gaps"]:
        for item in gap.get("_items") or []:
            rows.append(("item.linked", item))
    rows.extend(built["extras"])
    rows.extend(_used_by(plan, built, set(marked or ())))
    # One note.read per note and spec it was read against; in the sort, every 2.0 spec it was compared with.
    pairs = plan["reads"] if "reads" in plan else [[note_id, plan["spec"]] for note_id in plan["notes"]]
    for note_id, slug in pairs:
        rows.append(("note.read", {"note": note_id, "spec": slug}))
    rows.append(("run.ended", {"step": "done", "left": list(built["left"])}))
    # Item events were appended before extras, but a decision must exist for a
    # dec item and an assumption must exist for an asm item. Lint uses the
    # whole list, so order does not matter. Fold still wants facts first.
    stamps = _stamps(plan["at"], len(rows))
    base = int(parse_at(plan["at"]).timestamp() * 1000)
    events = []
    for offset, (kind, data) in enumerate(rows):
        events.append({
            "v": 1, "id": ulid(base + offset), "at": stamps[offset], "by": "engine",
            "run": run, "type": kind, "data": data,
        })
    return events


def _card_event(card: dict) -> dict:
    body = {
        "card": card["card_id"],
        "gap": card["gap"],
        "question": card["card"]["question"],
        "options": card["card"]["options"],
        "recommended": card["card"]["recommended"],
    }
    if body["recommended"] is None:
        body["missing_fact"] = card["card"]["missing_fact"]
    else:
        body["facts"] = list(card["card"]["facts"])
    return body


def _commit_files(repo: Path, files: dict[str, str]) -> None:
    from crav1_2.paths import guarded_write

    for rel, text in files.items():
        old = (repo / rel).read_text(encoding="utf-8")
        if not one_x_lines_unchanged(old, text):
            raise EngineError(f"Refused: {rel} would change a 1.x line.")
        for line in text.splitlines():
            if "crav1-2:item" in line and line_has_mark(line):
                raise EngineError(f"Refused: {rel} would write a 1.x mark.")
        guarded_write(repo, rel, text.encode("utf-8"))


def _recorded(built: dict, specs: list[str]) -> str | None:
    """The one Also recorded line. Tight: a short name, then the code."""
    items = []
    decisions = []
    assumptions = []
    opened = []
    answered = []
    for kind, data in built["extras"]:
        if kind == "decision.recorded":
            decisions.append(short(data.get("accepting"), data["decision"]))
        elif kind == "assumption.recorded":
            assumptions.append(short(data.get("text"), data["assumption"]))
        elif kind == "question.opened":
            opened.append(short(data.get("text"), handle(data["question"])))
        elif kind == "question.answered":
            answered.append(handle(data["question"]))
    for row in built["written"]:
        items.append(short(row.get("text"), row["item"]))
    parts = []
    if items:
        parts.append("items " + ", ".join(items))
    if opened:
        parts.append("open questions " + ", ".join(opened))
    if answered:
        parts.append("answered questions " + ", ".join(answered))
    if decisions:
        parts.append("decisions " + ", ".join(decisions))
    if assumptions:
        parts.append("assumptions " + ", ".join(assumptions))
    if not parts:
        return None
    return "; ".join(parts) + f" on {', '.join(spec for spec in specs if spec)}"


def _sentence(answer: dict) -> str:
    quote = answer["quote"].replace('"', "'")
    source = f"{SOT_DIR}/{answer['note']}/note.md#{answer['passage']}"
    return f'Answered: {answer["date"]}, {answer["who"]}, {answer["kind"]}: "{quote}" Source: {source}'


def _spec_text(repo: Path, slug: str | None, state: dict | None = None) -> str:
    """The text of a 2.0 spec. A 1.x spec folder is refused with a plain reason (2.0.0-alpha.31)."""
    if not slug:
        raise EngineError(f"Refused: a spec slug is missing. {_WORDS}")
    reason = not_2_0_reason(repo, slug, state)
    if reason:
        raise EngineError(f"Refused: {reason}. link-notes writes only into a 2.0 spec; start one with "
                          f"`{wt.command('spec', 'new-spec', '<slug>')}`.")
    try:
        return (repo / SPECS_DIR / slug / "spec.md").read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise EngineError(f"Refused: {SPECS_DIR}/{slug}/spec.md is not UTF-8 text.") from exc


def _select_notes(state: dict, inv: Invocation, slugs: list[str]) -> list[dict]:
    """The notes of this read: note-<id>, or every note some spec of ``slugs`` has not read yet."""
    reads = _read_pairs(state)
    chosen = []
    for note_id in sorted(state["notes"]):
        note = state["notes"][note_id]
        if note.get("missing"):
            continue
        if inv.note_id and note_id != inv.note_id:
            continue
        if inv.note_id is None and all((note_id, slug) in reads for slug in slugs):
            continue
        chosen.append(note)
    return chosen


def _passage(state: dict, note_id: str, passage_id: str) -> dict:
    note = state["notes"].get(note_id)
    if note is None or note.get("missing"):
        raise EngineError(f"Refused: {note_id} is not a note.")
    for passage in note.get("passage_list") or []:
        if passage["id"] == passage_id:
            return passage
    raise EngineError(f"Refused: {passage_id} is not in {note_id}.")


def _existing_fact(state: dict, note_id: str, passage_id: str, quote: str) -> str | None:
    for fact in state["facts"].values():
        if fact["note"] == note_id and fact["passage"] == passage_id and fact["quote"] == quote:
            return fact["fact"]
    return None


def _finder_note(value: object) -> str:
    """A finder item names the note id. ``note-<id>`` is the command word; accept both."""
    if not isinstance(value, str):
        raise EngineError("Refused: a finder item needs a note id.")
    note_id = value.strip()
    prefixed = note_id[len("note-"):] if note_id.startswith("note-") else ""
    if prefixed and NOTE_ID.fullmatch(prefixed):
        note_id = prefixed
    if not NOTE_ID.fullmatch(note_id):
        raise EngineError("Refused: a finder item needs a note id.")
    return note_id


def _state(repo: Path) -> tuple[dict, list[dict]]:
    events = read_events(repo)
    return fold_events(events), events


def _after(at: str, events: list[dict]) -> str:
    stamp = parse_at(at)
    for event in events:
        current = parse_at(event["at"])
        if current >= stamp:
            stamp = current + timedelta(seconds=1)
    return stamp.isoformat()


def _stamps(start: str, count: int) -> list[str]:
    base = parse_at(start)
    return [(base + timedelta(seconds=offset)).isoformat() for offset in range(count)]


def _next_run(repo: Path, events: list[dict]) -> str:
    nums = []
    for event in events:
        match = re.fullmatch(r"s-(\d+)", str(event.get("run") or ""))
        if match:
            nums.append(int(match.group(1)))
    folder = repo / PROJECT_DIR / "sessions"
    if folder.is_dir():
        for path in folder.glob("s-*.json"):
            match = re.fullmatch(r"s-(\d+)", path.stem)
            if match:
                nums.append(int(match.group(1)))
    return f"s-{max(nums, default=0) + 1:04d}"


def _load(repo: Path, status: str, run_pick: str | None, missing_ok: bool = False) -> dict | None:
    folder = repo / PROJECT_DIR / "sessions"
    if not folder.is_dir():
        if missing_ok:
            return None
        raise EngineError("Refused: no parked link-to-spec run.")
    rows = []
    for path in sorted(folder.glob("s-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("status") != status:
            continue
        payload = data.get("payload")
        if not isinstance(payload, dict) or payload.get("flow") != "link-to-spec":
            continue
        if run_pick and data.get("id") != run_pick:
            continue
        rows.append(data)
    if not rows:
        if missing_ok:
            return None
        if status == "parked":
            raise EngineError("Refused: no parked link-to-spec run.")
        raise EngineError("Refused: no open link-to-spec run.")
    if len(rows) > 1:
        ids = ", ".join(str(row.get("id")) for row in rows)
        raise EngineError(f"Refused: more than one {status} link-to-spec run: {ids}.")
    return rows[0]


class _Ids:
    def __init__(self, state: dict, reserved: list[str] | None = None):
        self.taken: set[str] = set(reserved or [])
        pools = (
            state["facts"], state["gaps"], state["cards"], state["decisions"],
            state["assumptions"], state["items"],
        )
        for pool in pools:
            self.taken.update(pool)
        self._n = {prefix: 0 for prefix in "FGCDAI"}
        for ident in self.taken:
            match = re.fullmatch(r"([FGCDAI])-(\d+)", ident)
            if match:
                prefix, number = match.group(1), int(match.group(2))
                if number > self._n[prefix]:
                    self._n[prefix] = number

    def take(self, prefix: str) -> str:
        while True:
            self._n[prefix] += 1
            ident = f"{prefix}-{self._n[prefix]:04d}"
            if ident not in self.taken:
                self.taken.add(ident)
                return ident
