"""add-to-sot: one source becomes one note, one event, and regenerated views.

The engine assigns passage ids. It does not commit. dry-run writes nothing.
this-session asks one card before it writes, and a parked run resumes from
its session file.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from crav1_2.cards import build_keep_card, format_card
from crav1_2.ending import capture_follow, render_ending, render_held
from crav1_2.errors import EngineError
from crav1_2.holds import held_matches
from crav1_2.intake import (
    drop_low_value,
    is_placeholder_name,
    mail_report_text,
    pick_line,
    pick_word,
    resolve_source_file,
    stamp_mail_passages,
)
from crav1_2.fold import empty_state, fold_events
from crav1_2.lint import lint_events
from crav1_2.names import PROJECT_DIR, SOT_DIR, TEMP_PREFIX
from crav1_2.notes import render_note
from crav1_2.questions import match_answer, open_questions
from crav1_2.quotes import annotate_quotes
from crav1_2.redact import redact_bytes, redact_text
from crav1_2.refs import short
from crav1_2.repo import append_events, read_events, rebuild_views, require_init
from crav1_2.schema import (
    FILE_NAME,
    KINDS,
    LABELS,
    NOTE_ID,
    RUN_ID,
    VENDORS,
    now_iso,
    parse_at,
    passage_when_problem,
    validate_event,
)
from crav1_2.sessions import write_session
from crav1_2.ulid import ulid
from crav1_2.words import KIND_WORDS

# The capture words and the note kind each one records (2.0.0-alpha.27: two words joined by a hyphen, from the
# words table). The old single words and from-sources are refused; nothing maps them.
_WORDS = ("Words: " + ", ".join([*KIND_WORDS, "this-session"]) + "; with dry-run, verbose, headless.")
_SOURCE = {*KIND_WORDS, "this-session"}
_CARD = {"keep-all", "pick-some", "stop"}
_PAYLOAD_KEYS = {
    "title", "date", "added_by", "at", "slug", "vendor", "session_id",
    "captured_from", "extractor", "originals", "source", "card",
    "picks", "compacted", "session_file", "home",
    # The design topic the note is linked into (2.0.0-alpha.40, any capture word, A3 D12); for this-session, also
    # the topic whose captured notes this sweep saves (2.0.0-alpha.13).
    "design",
    # The commit code was read at; passages may then cite a path and lines (2.0.0-alpha.14).
    "read_commit",
    # Answers to the address check, by item: {"A1": "allow address"} (2.0.0-alpha.17).
    "ip_answers",
    # Note marks as note.marked events: [{"mark": "used_by", "value": "..."}] (2.0.0-alpha.29, decision 7).
    "marks",
}
# A contradiction opens one question that names both passages (2.0.0-alpha.29), as source_apply's disagreements.
CONTRADICTION_RECOMMENDED = "Recommended: the newer passage holds until the person who said the older one confirms."


@dataclass
class Invocation:
    kinds: list[str] = field(default_factory=list)
    this_session: bool = False
    dry_run: bool = False
    verbose: bool = False
    # Nobody can answer in this run: public addresses are kept and the ending says so (2.0.0-alpha.17).
    headless: bool = False
    card: str | None = None
    picks: list[int] = field(default_factory=list)
    run_pick: str | None = None
    source: str | None = None
    read_commit: str | None = None
    # A pull request URL given with no word: only the word pick reads it (2.0.0-alpha.29).
    pick_source: str | None = None
    # The word the script picked from the input, and why (2.0.0-alpha.29, decision 30).
    picked: tuple[str, str] | None = None

    def has_source(self) -> bool:
        return bool(self.kinds) or self.this_session


def parse_invocation(words: list[str]) -> Invocation:
    inv = Invocation()
    for word in words:
        if word in _SOURCE:
            if word == "this-session":
                inv.this_session = True
                if "session" not in inv.kinds:
                    inv.kinds.append("session")
            elif KIND_WORDS[word] not in inv.kinds:
                inv.kinds.append(KIND_WORDS[word])
            continue
        if word == "dry-run":
            inv.dry_run = True
            continue
        if word == "verbose":
            inv.verbose = True
            continue
        if word == "headless":
            inv.headless = True
            continue
        if word in _CARD:
            if inv.card and inv.card != word:
                raise EngineError("Refused: the card word is given twice and they differ.")
            inv.card = word
            continue
        if re.fullmatch(r"\d+", word):
            inv.picks.append(int(word))
            continue
        if isinstance(word, str) and RUN_ID.fullmatch(word):
            inv.run_pick = word
            continue
        if isinstance(word, str) and word.lower().endswith(".eml"):
            if inv.source and inv.source != word:
                raise EngineError("Refused: the mail file is given twice and they differ.")
            inv.source = word
            continue
        if isinstance(word, str) and re.match(r"https?://", word):
            inv.pick_source = word
            continue
        raise EngineError(f"Refused: unknown word {word}. {_WORDS}")
    if inv.picks and inv.card != "pick-some":
        raise EngineError("Refused: a number needs pick-some.")
    # No capture word is not refused (2.0.0-alpha.29): the script picks the word the input plainly shows,
    # or shows the words card once.
    if inv.card and inv.has_source() and not inv.this_session:
        raise EngineError("Refused: keep-all, pick-some, and stop belong to this-session.")
    return inv


def add_to_sot(repo: Path, words: list[str], payload: dict | None, *, verified: list[int] | None = None,
               addresses_checked: bool = False, secrets_checked: bool = False) -> dict:
    """``verified``: indexes of extractor passages the caller has checked word for word against their source
    (the starter, 2.0.0-alpha.17). Not a payload field: only an engine caller that ran the check can pass it.
    Each verified passage gets one ``fact.cited``, as a this-session passage does.

    ``addresses_checked``: the caller (the starter) already applied the address rule and its answers, so the
    address check is not run again. Not a payload field.

    ``secrets_checked``: the caller (the starter, 2.0.0-alpha.18) already removed the exact secrets and the ones a
    reader confirmed, by place, from the passages, know blocks and originals; a find answered not-secret stays
    as written. Not a payload field."""
    inv = parse_invocation(words)
    payload = _payload(payload)
    _apply_payload_card(inv, payload)
    if not inv.has_source() and not inv.card:
        unclear = _pick(repo, inv, payload)
        if unclear is not None:
            return unclear
    if not inv.has_source():
        return _resume(repo, inv, payload)
    if inv.this_session and "extractor" not in payload:
        parked = _load_parked(repo, inv.run_pick)
        if parked is not None:
            if inv.card:
                return _finish_parked(repo, parked, inv, payload)
            return _show_parked(parked)
        raise EngineError("Refused: this-session needs the extractor JSON.")
    prepared = _prepare(repo, inv, payload, verified, secrets_checked)
    if not prepared.get("empty") and not addresses_checked:
        waiting = _address_check(repo, inv, payload, prepared)
        if waiting is not None and not inv.dry_run:
            return waiting
    if inv.dry_run:
        return _preview(repo, prepared, inv)
    if not (repo / PROJECT_DIR / "engine.json").is_file():
        raise EngineError("Refused: run init first.")
    if inv.this_session and inv.card is None:
        return _park(repo, prepared)
    if inv.card == "stop":
        _end_parked(repo, inv.run_pick)
        return _stopped()
    if inv.card == "pick-some" and not inv.picks:
        raise EngineError("Refused: pick-some takes numbers, for example 1 3.")
    _end_parked(repo, None)
    return _write(repo, prepared, inv)


def _payload(payload: dict | None) -> dict:
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise EngineError("Refused: add-to-sot reads one JSON object.")
    extra = set(payload) - _PAYLOAD_KEYS
    if extra:
        raise EngineError(f"Refused: unknown field {sorted(extra)[0]}.")
    if "compacted" in payload and type(payload["compacted"]) is not bool:
        raise EngineError("Refused: compacted must be true or false.")
    if "picks" in payload:
        picks = payload["picks"]
        if not isinstance(picks, list) or any(type(item) is not int or item < 1 for item in picks):
            raise EngineError("Refused: picks must be a list of line numbers.")
    answers = payload.get("ip_answers")
    if answers is not None and (not isinstance(answers, dict)
                                or any(not isinstance(value, str) for value in answers.values())):
        raise EngineError('Refused: ip_answers maps an address item to its answer, for example {"A1": "keep once"}.')
    marks = payload.get("marks")
    if marks is not None:
        from crav1_2.event_types import NOTE_MARKS  # noqa: PLC0415

        if not isinstance(marks, list) or any(
                not isinstance(row, dict) or set(row) != {"mark", "value"} or row["mark"] not in NOTE_MARKS
                or _line(row["value"], "a mark value") is None for row in marks):
            raise EngineError("Refused: marks is a list of {\"mark\": used_by, later_for or waiting_for, "
                              "\"value\": one line}.")
    return payload


def _apply_payload_card(inv: Invocation, payload: dict) -> None:
    card = payload.get("card")
    if card is not None and card not in _CARD:
        raise EngineError("Refused: the card word must be keep-all, pick-some, or stop.")
    if card and inv.card and card != inv.card:
        raise EngineError("Refused: the card word is given twice and they differ.")
    if card and not inv.card:
        inv.card = card
        if inv.card and inv.has_source() and not inv.this_session:
            raise EngineError("Refused: keep-all, pick-some, and stop belong to this-session.")
    picks = list(payload.get("picks") or [])
    if picks and inv.picks and picks != inv.picks:
        raise EngineError("Refused: the line numbers are given twice and they differ.")
    if picks and not inv.picks:
        inv.picks = picks
    if inv.picks and inv.card != "pick-some":
        raise EngineError("Refused: a number needs pick-some.")


def _pick(repo: Path, inv: Invocation, payload: dict) -> dict | None:
    """No capture word: the script picks the word the input plainly shows (2.0.0-alpha.29, decision 30).

    A capture word sets the note's kind and the run goes on; the preview and the ending say the pick. A word
    with its own path (a pull request, a repo) names its command and writes nothing. When nothing is plain, the
    words card is shown once and nothing is written."""
    from crav1_2 import words as wt  # noqa: PLC0415  the words table

    word, reason = pick_word(inv.pick_source or inv.source, payload, repo)
    if word in KIND_WORDS:
        inv.kinds = [KIND_WORDS[word]]
        inv.picked = (word, reason)
        return None
    result = {"wrote": False, "dry_run": inv.dry_run, "note_id": None, "note_markdown": "", "events": [],
              "ending": None, "card": None, "card_text": "", "proposal": "", "parked": None,
              "picked": None, "picked_reason": reason}
    row = wt.word("add-to-sot", word) if word else None
    if row is None or not row.built:
        result["card_text"] = wt.card_text("add-to-sot")
        return result
    source = inv.pick_source or inv.source or payload.get("source") or ""
    result["picked"] = word
    result["ending"] = wt.run_next(f"The input is {reason}; it goes through its own word.", "add-to-sot", word,
                                   str(source))
    return result


def pick_word_command(repo: Path, args: list[str], payload: dict | None) -> dict:
    """``add-to-sot pick-word [<source>]``, with an optional JSON object (``text``, ``source``, ``originals``,
    ``extractor``). Reads only: the word the input plainly shows and why, or the words card once."""
    from crav1_2 import words as wt  # noqa: PLC0415  the words table

    if len(args) > 1:
        raise EngineError("Refused: pick-word takes one source at most: a file, a folder, or a pull request.")
    payload = payload or {}
    if not isinstance(payload, dict):
        raise EngineError("Refused: pick-word reads one JSON object.")
    extra = set(payload) - {"text", "source", "originals", "extractor"}
    if extra:
        raise EngineError(f"Refused: pick-word has no field {sorted(extra)[0]}. Fields: text, source, originals, "
                          "extractor.")
    word, reason = pick_word(args[0] if args else None, payload, repo)
    if word is None:
        return {"wrote": False, "word": None, "reason": reason, "card_text": wt.card_text("add-to-sot")}
    return {"wrote": False, "word": word, "reason": reason, "text": f"{word}: {reason}.\n"}


def build_note(repo: Path, words: list[str], payload: dict, *, verified: list[int], state: dict, run: str,
               note_id: str) -> dict:
    """The starter's note in memory (2.0.0-alpha.19): the same validation and events as a write, nothing written.
    ``state`` is the fold of the log plus what the caller has staged; ``note_id`` is the id the plan showed.
    Returns the validated events and the originals as (name, bytes)."""
    inv = parse_invocation(words)
    payload = _payload(payload)
    prepared = _prepare(repo, inv, payload, verified, True, state=state, note_id=note_id)
    prepared["added"] = datetime.now().astimezone().date().isoformat()
    events, _markdown, _specs = _events_for(prepared, _selection(inv, prepared), run, state)
    return {"events": events, "originals": list(prepared.get("_originals") or []), "note_id": prepared["note_id"]}


def next_run(repo: Path, events: list[dict]) -> str:
    return _next_run(repo, events)


def _prepare(repo: Path, inv: Invocation, payload: dict, verified: list[int] | None = None,
             secrets_checked: bool = False, *, state: dict | None = None, note_id: str | None = None) -> dict:
    if state is None:
        state, _events = _state(repo)
    extractor = payload.get("extractor")
    raw_title = payload.get("title")
    if raw_title is None and isinstance(extractor, dict):
        raw_title = extractor.get("title")
    title = _line(raw_title, "title") if raw_title is not None else None
    if not title:
        title = "Session" if inv.this_session else "Source"
    title, title_kinds = redact_text(title)
    date = payload.get("date") or datetime.now().astimezone().date().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date)):
        raise EngineError("Refused: date must be YYYY-MM-DD.")
    try:
        datetime.fromisoformat(str(date))
    except ValueError as exc:
        raise EngineError("Refused: date must be YYYY-MM-DD.") from exc
    at = payload.get("at") or now_iso()
    try:
        parse_at(at)
    except EngineError as exc:
        raise EngineError("Refused: at must be an ISO time with a numeric offset.") from exc
    read_commit = payload.get("read_commit")
    if read_commit is not None and (not isinstance(read_commit, str) or not re.fullmatch(r"[0-9a-f]{7,40}", read_commit)):
        raise EngineError("Refused: read_commit must be a commit hash.")
    inv.read_commit = read_commit
    slug_word = payload.get("slug")
    passages, know = _extractor(extractor, inv, verified,
                                f" in note {slug_word}" if isinstance(slug_word, str) and slug_word else "")
    # The mail parser looks quotes up before secret redaction changes them.
    lookup = [str(passage.get("quote") or "") for passage in passages]
    redactions = list(title_kinds)
    if not secrets_checked:
        passages, more = _redact_passages(passages)
        redactions.extend(more)
    if not secrets_checked:
        know, more = _redact_know(know)
        redactions.extend(more)
    added_by = _added_by(repo, payload, passages)
    added = datetime.now().astimezone().date().isoformat()
    left_out: dict[str, list[dict]] = {}
    originals, more = _originals(payload.get("originals") or [], repo, secrets_checked, left_out)
    redactions.extend(more)
    originals, more, source_display, mail_path = _attach_mail(repo, inv, payload, originals)
    redactions.extend(more)
    mail = None
    if mail_path is not None:
        passages, kept, mail = stamp_mail_passages(passages, mail_path.read_bytes(), str(date), lookup)
        if not passages:
            raise EngineError("Refused: every passage was a signature, boilerplate, or an empty quote.")
        know = [
            {**block, "cites": [kept[cite] for cite in block["cites"] if cite in kept]}
            for block in know
        ]
    personal = 0
    policy = False
    policy_finds: list[dict] = []
    in_source: list[dict] = []
    if not secrets_checked:
        from crav1_2.redact import redact_black_boxes, redact_contacts  # noqa: PLC0415
        from crav1_2.settings import data_policy_on  # noqa: PLC0415

        # Text the source already blacked out is never copied (2.0.0-alpha.49, C031), policy or not.
        title, passages, know, originals, in_source = _clean_all(title, passages, know, originals,
                                                                 redact_black_boxes)
        # The data policy (2.0.0-alpha.29, decision 6): on by default, private contact details are removed from the
        # quotes, the know blocks and the copies, and so is one it cannot place; a work email, office phone or office
        # address stays (2.0.0-alpha.49). Nothing is asked. Names stay. The starter keeps its own answers.
        policy = data_policy_on(repo)
        if policy:
            title, passages, know, originals, policy_finds = _clean_all(title, passages, know, originals,
                                                                        redact_contacts)
            personal = sum(1 for item in policy_finds if item["done"] == "redacted")
    vendor = None
    captured = None
    session_id = None
    quotes = None
    if inv.this_session:
        vendor = payload.get("vendor")
        if vendor not in VENDORS:
            raise EngineError("Refused: this-session needs a vendor. Words: cursor, claude, codex.")
        captured = "live-context"
        if payload.get("session_id") is not None:
            session_id = _line(payload.get("session_id"), "session_id")
        home = Path(payload["home"]).expanduser() if payload.get("home") else Path.home()
        quotes, passages = annotate_quotes(
            passages,
            vendor=vendor,
            repo=repo,
            home=home,
            session_file=payload.get("session_file"),
        )
    design = None
    if payload.get("design") is not None:
        from crav1_2.design import resolve  # noqa: PLC0415  the design word imports this module's neighbours

        # Any capture word (2.0.0-alpha.40, A3 D12): a requirement found in a design talk is captured as one note and
        # linked into the design. Only a this-session note (captured_from) sweeps the design's captured notes.
        design = resolve(state, str(payload["design"]))
        if design is None:
            raise EngineError(f"Refused: there is no design topic {payload['design']}.")
    existing = _live_note(state, session_id) if inv.this_session else None
    if existing:
        passages, know = _drop_existing(existing, passages, know)
    if inv.this_session and not passages:
        prior = (existing or {}).get("passage_list") or []
        return {
            "empty": True,
            "note_id": existing["note"] if existing else None,
            "held": held_matches(repo, prior, state),
        }
    for passage in passages:
        if passage.get("contradicts"):
            target_note, _sep, target_pid = passage["contradicts"].partition("#")
            if _passage_in(state, target_note, target_pid) is None:
                raise EngineError(f"Refused: contradicts names {passage['contradicts']}, which is not a passage in "
                                  "the SoT.")
    # The open questions on the log (2.0.0-alpha.35); no spec file is read for them.
    questions = open_questions(state=state) if inv.this_session else []
    matches = _matches(passages, questions) if inv.this_session else []
    slug = payload.get("slug") or _slugify(title)
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise EngineError("Refused: the slug must be hyphen-only.")
    note_id = existing["note"] if existing else note_id or _fresh_id(repo, state, str(date), slug)
    verified = [index for index, passage in enumerate(passages) if passage.get("verified") is True]
    fact_ids = _next_facts(state, len(verified))
    card = build_keep_card(fact_ids) if inv.this_session else None
    why = _why(fact_ids, [passages[index].get("quote") for index in verified])
    preamble = _preamble(passages, payload.get("compacted") is True) if inv.this_session else ""
    redaction_list = sorted(set(redactions))
    return {
        "empty": False,
        "extend": existing is not None,
        "note_id": note_id,
        "title": title,
        "date": str(date),
        "added_by": added_by,
        "added": added,
        "at": at,
        "not_before": (existing or {}).get("at"),
        "kinds": list(inv.kinds),
        "files": [name for name, _data in originals],
        # The event field stays for the notes the 1.x import writes; add-to-sot reads no 1.x folder (2.0.0-alpha.27).
        "from_sources": None,
        "vendor": vendor,
        "captured_from": captured,
        "session_id": session_id,
        "design": design,
        "read_commit": read_commit,
        "quotes": quotes,
        "redactions": redaction_list,
        "passages": passages,
        "know": know,
        "matches": matches,
        "verified_indexes": verified,
        "fact_ids": fact_ids,
        "card": card,
        "why": why,
        "preamble": preamble,
        "_originals": originals,
        "source_display": source_display,
        "mail": mail,
        "mail_text": mail_report_text(mail),
        "picked": inv.picked[0] if inv.picked else None,
        "personal": personal,
        "policy": policy,
        "policy_finds": policy_finds,
        "in_source": in_source,
        "left_out": left_out,
        "hosted": _hosted(repo) if policy else None,
        "marks": [dict(row) for row in payload.get("marks") or []],
    }


def _hosted(repo: Path) -> str:
    """Where the repo is hosted, by service only (no owner or repo name): for the not-legal-advice line."""
    from crav1_2 import host_read  # noqa: PLC0415

    url = host_read._remote_url(repo)
    host = host_read.host_of(url).get("host")
    if host == "github":
        return "on GitHub"
    if host == "azure":
        return "on Azure DevOps"
    return "on another git host" if url else "nowhere yet (no git remote)"


def _address_check(repo: Path, inv: Invocation, payload: dict, prepared: dict) -> dict | None:
    """The address step (2.0.0-alpha.17), with the starter's shared rule (``redact``, ``ip_list``).

    Redact-list addresses are replaced whole in what is written; allow-listed, private and never-flagged ones
    stay. A public address on neither list is an item (A1 upward). With no answer for it, nothing is written
    and the card lists the items, unless the run is ``headless``: then the addresses are kept and the ending
    says so. Answers come in ``ip_answers``; the lists change only when the note is written.
    """
    from crav1_2.ip_list import address_changes, address_items, item_lines  # noqa: PLC0415
    from crav1_2.redact import redact_addresses  # noqa: PLC0415
    from crav1_2.settings import load_ip_lists  # noqa: PLC0415

    lists = load_ip_lists(repo)
    texts = [("title", prepared["title"], False)]
    texts += [(f"passage {number}", "\n".join(str(passage.get(key) or "") for key in ("quote", "answers")), False)
              for number, passage in enumerate(prepared["passages"], 1)]
    texts += [(f"know {number}", f"{block['heading']}\n{block['body']}", False)
              for number, block in enumerate(prepared["know"], 1)]
    for name, data in prepared.get("_originals") or []:
        texts.append((name, data.decode("utf-8"), True))
    answers = payload.get("ip_answers") or {}
    items, _listed = address_items(texts, lists, answers)
    unknown = sorted(set(map(str, answers)) - {item["id"] for item in items})
    if unknown:
        raise EngineError(f"Refused: ip_answers has no address item {unknown[0]}.")
    waiting = [item for item in items if not item["answer"]]
    also = frozenset(item["address"] for item in items if item["answer"] == "redact")
    count = 0

    def clean(text: str) -> str:
        nonlocal count
        text, found = redact_addresses(text, lists, also)
        count += found
        return text

    passages = []
    for passage in prepared["passages"]:
        passage = dict(passage)
        for key in ("quote", "answers"):
            if isinstance(passage.get(key), str):
                passage[key] = clean(passage[key])
        passages.append(passage)
    prepared["passages"] = passages
    if count and inv.this_session:  # the card shows the lines as they will be written
        prepared["preamble"] = _preamble(passages, payload.get("compacted") is True)
        prepared["why"] = _why(prepared["fact_ids"], [passages[index].get("quote")
                                                      for index in prepared["verified_indexes"]])
    prepared["title"] = clean(prepared["title"])
    prepared["know"] = [{**block, "heading": clean(block["heading"]), "body": clean(block["body"])}
                        for block in prepared["know"]]
    copies, ip_files = [], []
    for name, data in prepared.get("_originals") or []:
        before = count
        copies.append((name, clean(data.decode("utf-8")).encode("utf-8")))
        if count > before:
            ip_files.append(name)  # the note page says this copy is no longer the untouched original
    prepared["_originals"] = copies
    prepared["ip_files"] = ip_files
    prepared["ip_changes"] = [list(change) for change in address_changes(items)]
    lines = []
    if count:
        lines.append(f"Addresses redacted: {count}.")
    if waiting and inv.headless:
        lines.append("Kept with no answer (headless run): " + ", ".join(item["address"] for item in waiting) + ".")
    prepared["ip_lines"] = lines
    if not waiting or inv.headless:
        return None
    text = "\n".join(["Check these addresses (kept unless you answer):", *item_lines(waiting),
                      'Answer each in "ip_answers", for example {"A1": "keep once"}, and run again. '
                      "Nothing was written."]) + "\n"
    prepared["ip_card"] = text
    return {"wrote": False, "dry_run": False, "note_id": prepared["note_id"], "note_markdown": "", "events": [],
            "ending": None, "card": None, "card_text": text, "proposal": "", "parked": None,
            "addresses": [{key: item[key] for key in ("id", "address", "places", "range")} for item in waiting]}


def _extractor(raw: object, inv: Invocation, verified: list[int] | None = None,
               where: str = "") -> tuple[list[dict], list[dict]]:
    if not isinstance(raw, dict):
        raise EngineError("Refused: the extractor JSON must be an object.")
    extra = set(raw) - {"title", "passages", "know"}
    if extra:
        raise EngineError(f"Refused: unknown extractor field {sorted(extra)[0]}.")
    rows = raw.get("passages")
    if not isinstance(rows, list) or not rows:
        raise EngineError("Refused: the extractor needs at least one passage.")
    if len(rows) > 500:
        raise EngineError("Refused: a note keeps at most 500 passages.")
    passages = []
    for number, row in enumerate(rows, 1):
        passages.append(_one_passage(row, inv, number, where))
    for index in verified or []:
        if type(index) is int and 0 <= index < len(passages):
            passages[index]["verified"] = True
    passages, index_map = drop_low_value(passages)
    if not passages:
        raise EngineError("Refused: every passage was a signature, boilerplate, or an empty quote.")
    return passages, know_blocks(raw.get("know"), len(rows), index_map, where)


def know_blocks(raw: object, count: int, index_map: dict[int, int] | None = None, where: str = "") -> list[dict]:
    """The know blocks checked, as a new note's are (2.0.0-alpha.20, shared with the starter's rerun): heading
    and body on one line each, cites as indexes into ``count`` passages, mapped through ``index_map``."""
    index_map = index_map if index_map is not None else {index: index for index in range(count)}
    know = []
    for number, block in enumerate(raw or [], 1):
        if not isinstance(block, dict):
            raise EngineError(f"Refused: the know block {number}{where} is not an object (it needs heading and "
                              "body).")
        for field in ("heading", "body"):
            problem = line_problem(block.get(field))
            if problem == "empty" and field == "body":
                continue  # an empty body was always allowed; a missing one names the problem
            if problem:
                raise EngineError(f"Refused: the know block {number}{where} " + (
                    f"has no {field} (it needs heading and body)." if problem in ("missing", "empty")
                    else f"has a line break in its {field}."))
        heading, body = block["heading"].strip(), block["body"]
        cites = block.get("cites") if "cites" in block else []
        if not isinstance(cites, list) or any(type(cite) is not int or cite < 0 or cite >= count for cite in cites):
            raise EngineError(f"Refused: the cites of know block {number}{where} are indexes into the passages.")
        cites = [index_map[cite] for cite in cites if cite in index_map]
        know.append({"heading": heading, "body": body, "cites": list(cites)})
    return know


def line_problem(value: object) -> str | None:
    """Why a value is not one line of text (2.0.0-alpha.19): ``missing``, ``empty``, ``line break``, or None."""
    if value is None:
        return "missing"
    if not isinstance(value, str):
        return "missing"
    if value.strip() == "":
        return "empty"
    if "\n" in value or "\r" in value:
        return "line break"
    return None


def quote_refusal(number: int, where: str, problem: str) -> str:
    """The one message for a bad quote, shared with the starter's preview and yes (2.0.0-alpha.19)."""
    said = {"missing": "has no quote", "empty": "is empty", "line break": "has a line break"}[problem]
    return (f"Refused: the quote of passage {number}{where} {said}." if problem != "missing"
            else f"Refused: passage {number}{where} has no quote.")


def _one_passage(row: object, inv: Invocation, number: int = 1, where: str = "") -> dict:
    if not isinstance(row, dict):
        raise EngineError(f"Refused: passage {number}{where} is not an object.")
    allowed = {"kind", "who", "when", "quote", "label", "answers", "path", "lines", "repo", "commit", "copy",
               "copy_lines", "asked", "contradicts"}
    extra = set(row) - allowed
    if extra:
        raise EngineError(f"Refused: unknown passage field {sorted(extra)[0]}.")
    quote = row.get("quote")
    problem = line_problem(quote)
    if problem:
        raise EngineError(quote_refusal(number, where, problem))
    if "repo" in row and "path" in row:
        # A cited passage (2.0.0-alpha.19): a path in a recorded repo, its lines, and the commit read.
        path, lines = row.get("path"), row.get("lines")
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in path.split("/"):
            raise EngineError(f"Refused: passage {number}{where} cites a path inside its repo.")
        if not isinstance(lines, str) or not re.fullmatch(r"L\d+-L\d+", lines):
            raise EngineError(f"Refused: passage {number}{where} cites lines like L40-L42.")
        out = {"quote": quote, "path": path, "lines": lines, "repo": str(row["repo"])}
        if row.get("commit"):
            out["commit"] = str(row["commit"])
        return out
    if inv.read_commit and "path" in row:
        # A code fact (2.0.0-alpha.14): path and line span, read at the note's read_commit.
        path, lines = row.get("path"), row.get("lines")
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in path.split("/"):
            raise EngineError("Refused: a code passage cites a path inside the project.")
        if not isinstance(lines, str) or not re.fullmatch(r"L\d+-L\d+", lines):
            raise EngineError("Refused: a code passage cites lines like L40-L42.")
        return {"quote": quote, "path": path, "lines": lines}
    kind = row.get("kind")
    if kind is None and len(inv.kinds) == 1:
        kind = inv.kinds[0]
    if kind not in KINDS or kind not in inv.kinds:
        raise EngineError("Refused: a passage kind must be one of the words in the invocation.")
    who = _line(row.get("who"), "who")
    if not who:
        raise EngineError("Refused: a passage needs a speaker.")
    passage = {"kind": kind, "who": who, "quote": quote}
    if "asked" in row:
        # The extractor marks a question the source asks of the user (2.0.0-alpha.29): one asked.opened.
        if row["asked"] is not True:
            raise EngineError(f"Refused: asked on passage {number}{where} is true or left out.")
        passage["asked"] = True
    if "contradicts" in row:
        # The extractor names the existing passage this quote contradicts (2.0.0-alpha.29): one question.opened.
        from crav1_2.event_types import SOURCE  # noqa: PLC0415

        if not isinstance(row["contradicts"], str) or not SOURCE.fullmatch(row["contradicts"]):
            raise EngineError(f"Refused: contradicts on passage {number}{where} is a note id, #, and a passage id, "
                              "like 2026-12-11-architecture-doc#p-003.")
        passage["contradicts"] = row["contradicts"]
    if row.get("copy"):
        # A stored document passage (2.0.0-alpha.19): the copy it quotes and the lines, set by the starter.
        passage["copy"] = str(row["copy"])
        if row.get("copy_lines"):
            passage["copy_lines"] = str(row["copy_lines"])
    if "when" in row:
        problem = passage_when_problem(row["when"])
        if problem:
            raise EngineError("Refused: " + problem)
        passage["when"] = row["when"]
    if "label" in row:
        if row["label"] not in LABELS:
            raise EngineError("Refused: a passage label must be finding, answer, decision, open, or todo.")
        passage["label"] = row["label"]
    if "answers" in row:
        answers = _line(row.get("answers"), "answers")
        if not answers:
            raise EngineError("Refused: answers must be a single line.")
        passage["answers"] = answers
    return passage


def _span(body: str, lines: str) -> str:
    start_s, end_s = lines[1:].split("-L")
    start, end = int(start_s), int(end_s)
    rows = body.splitlines()
    if start < 1 or end < start or end > len(rows):
        return ""
    return "\n".join(rows[start - 1 : end])


def _redact_passages(passages: list[dict]) -> tuple[list[dict], list[str]]:
    kinds: list[str] = []
    cleaned = []
    for passage in passages:
        passage = dict(passage)
        for key in ("quote", "answers"):
            if isinstance(passage.get(key), str):
                text, found = redact_text(passage[key])
                if key == "quote" and text.strip() == "":
                    raise EngineError("Refused: a passage quote is empty after redaction.")
                passage[key] = text
                kinds.extend(found)
        cleaned.append(passage)
    return cleaned, kinds


def _clean_all(title: str, passages: list[dict], know: list[dict], originals: list[tuple[str, bytes]], check
               ) -> tuple[str, list[dict], list[dict], list[tuple[str, bytes]], list[dict]]:
    """``check(text) -> (text, finds)`` over everything the note writes: the title, the quotes, the know blocks and
    the copies. Each find comes back with where it is (``title``, ``passage 2``, ``know 1``, ``chat.txt line 3``)
    and, for a copy, its file. The data policy (2.0.0-alpha.29) and black-boxed text (2.0.0-alpha.49) use it."""
    found: list[dict] = []

    def clean(text: str, where: str, file: str | None = None) -> str:
        text, finds = check(text)
        for item in finds:
            place = {"where": f"{file} line {item['line']}", "file": file} if file else {"where": where}
            found.append({**item, **place})
        return text

    title = clean(title, "title")
    cleaned = []
    for number, passage in enumerate(passages, 1):
        passage = dict(passage)
        for key in ("quote", "answers"):
            if isinstance(passage.get(key), str):
                passage[key] = clean(passage[key], f"passage {number}")
        cleaned.append(passage)
    know = [{**block, "heading": clean(block["heading"], f"know {number}"),
             "body": clean(block["body"], f"know {number}")} for number, block in enumerate(know, 1)]
    copies = []
    for name, data in originals:
        try:
            copies.append((name, clean(data.decode("utf-8"), name, name).encode("utf-8")))
        except UnicodeError:
            copies.append((name, data))
    return title, cleaned, know, copies, found


_SECRET_MARK = re.compile(r"\[redacted: (access-key|private-key|secret|token)\]")


def _copies_changed(prepared: dict) -> list[dict]:
    """Each stored copy that is no longer the untouched original (2.0.0-alpha.49, C031): what was removed by kind
    (a secret kind, a personal-data kind or an address), the places the source had blacked out, and the parts a
    partial extract left out. The note page lists them, as a 1.x source README did."""
    rows = []
    policy = [item for item in prepared.get("policy_finds") or [] if item["done"] == "redacted"]
    for name, data in prepared.get("_originals") or []:
        text = data.decode("utf-8", errors="replace")
        kinds = set(_SECRET_MARK.findall(text)) | {item["kind"] for item in policy if item.get("file") == name}
        if name in (prepared.get("ip_files") or []):
            kinds.add("ip-address")
        row: dict = {"file": name}
        if kinds:
            row["redacted"] = sorted(kinds)
        boxed = sum(1 for item in prepared.get("in_source") or [] if item.get("file") == name)
        if boxed:
            row["in_source"] = boxed
        if (prepared.get("left_out") or {}).get(name):
            row["left_out"] = [dict(part) for part in prepared["left_out"][name]]
        if len(row) > 1:
            rows.append(row)
    return rows


def _redact_know(know: list[dict]) -> tuple[list[dict], list[str]]:
    kinds: list[str] = []
    cleaned = []
    for block in know:
        heading, found_h = redact_text(block["heading"])
        body, found_b = redact_text(block["body"])
        kinds.extend(found_h)
        kinds.extend(found_b)
        cleaned.append({"heading": heading, "body": body, "cites": list(block["cites"])})
    return cleaned, kinds


def _with_copy_note(data: bytes, row: dict) -> bytes:
    """A copy the engine redacted says so itself (C031, line 1314): one ``Import note:`` line after a blank line at
    the end, by kind, never the value. Every source line keeps its number, so a place such as ``contacts.txt line 3``
    and a passage's copy lines stay true. A CRLF copy gets CRLF."""
    from crav1_2.notes import copy_note  # noqa: PLC0415

    text = data.decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    if text and not text.endswith(("\n", "\r")):
        text += eol
    return (text + eol + copy_note(row) + eol).encode("utf-8")


def _left_out(item: dict) -> list[dict]:
    """A partial extract's ``left_out`` (2.0.0-alpha.49, C031): each part not in the copy, with why."""
    parts = item.get("left_out")
    if parts is None:
        return []
    ok = isinstance(parts, list) and parts and all(
        isinstance(part, dict) and set(part) == {"part", "why"}
        and all(isinstance(part[key], str) and part[key].strip() and "\n" not in part[key] for key in ("part", "why"))
        for part in parts)
    if not ok:
        raise EngineError('Refused: left_out lists each part the extract skipped, with why, as in '
                          '[{"part": "page 3", "why": "a scan with no text layer"}].')
    found = []
    for part in parts:
        text = f"{part['part']} {part['why']}"
        if redact_text(text)[1] or _personal_in(text):
            raise EngineError(f"Refused: a left_out part of {item.get('name')} carries personal data or a secret.")
        found.append({"part": " ".join(part["part"].split()), "why": " ".join(part["why"].split())})
    return found


def _personal_in(text: str) -> bool:
    from crav1_2.redact import contact_finds  # noqa: PLC0415

    return bool(contact_finds(text))


def _originals(items: object, repo: Path, checked: bool = False,
               left_out: dict | None = None) -> tuple[list[tuple[str, bytes]], list[str]]:
    """The copies to store, and the secret kinds removed. ``left_out`` collects each partial extract's skipped
    parts by stored copy name (2.0.0-alpha.49)."""
    if not isinstance(items, list):
        raise EngineError("Refused: originals must be a list.")
    loaded = []
    kinds: list[str] = []
    seen = set()
    for item in items:
        if not isinstance(item, dict) or "name" not in item:
            raise EngineError("Refused: an original needs a name and from or text.")
        extra = set(item) - {"name", "from", "text", "left_out"}
        if extra:
            raise EngineError(f"Refused: unknown original field {sorted(extra)[0]}.")
        name = item["name"]
        if not copy_name_ok(name):
            raise EngineError(copy_name_refusal(name))
        if name in seen:
            raise EngineError(f"Refused: {name} is repeated.")
        seen.add(name)
        if "from" in item and "text" in item:
            raise EngineError("Refused: an original is a file or text, not both.")
        if "text" in item:
            if not isinstance(item["text"], str):
                raise EngineError("Refused: original text must be a string.")
            data = item["text"].encode("utf-8")
        elif "from" in item:
            path = resolve_source_file(repo, str(item["from"]))
            data = path.read_bytes()
        else:
            raise EngineError("Refused: an original needs from or text.")
        if len(data) > 50_000_000:
            raise EngineError(f"Refused: {name} is too large.")
        # No binary is stored (2.0.0-alpha.14): Word, spreadsheet, slide and PDF files become text, or are refused.
        pieces = [(name, data)] if _is_text(data) or "from" not in item else _converted(repo, name, path)
        parts = _left_out(item)
        if parts and left_out is not None:
            left_out[pieces[0][0]] = parts
        for piece_name, piece in pieces:
            if piece_name != name and (piece_name in seen or piece_name == "note.md"):
                raise EngineError(f"Refused: {piece_name} is repeated.")
            seen.add(piece_name)
            if not checked or "text" not in item:
                piece, found = redact_bytes(piece)
                kinds.extend(found)
            if not _is_text(piece):
                raise EngineError(
                    f"Refused: {name} is a binary. No binary is stored: convert it to text faithfully, "
                    "or leave it out and give its name and a description in the note."
                )
            loaded.append((piece_name, piece))
    return loaded, kinds


def copy_name_ok(name: object) -> bool:
    """A flat name kit 2.0 can copy into a note folder beside note.md. The starter's preview runs this same check."""
    return isinstance(name, str) and FILE_NAME.fullmatch(name) is not None and name != "note.md"


def copy_name_refusal(name: object) -> str:
    return f"Refused: {name} is not a file name kit 2.0 can copy."


def _converted(repo: Path, name: str, path: Path) -> list[tuple[str, bytes]]:
    """A binary original as faithful text (the starter's convert), named after the original. Never the binary."""
    import shutil  # noqa: PLC0415
    import tempfile  # noqa: PLC0415

    from crav1_2.starter_convert import SUFFIX, convert  # noqa: PLC0415  loaded only for a binary

    folder = Path(tempfile.mkdtemp(prefix=f"{TEMP_PREFIX}convert-"))
    try:
        result = convert(repo, str(path), str(folder / (Path(name).stem + ".out")))
        if not result["converted"]:
            raise EngineError(
                f"Refused: {name} is a binary with no faithful text form ({result.get('reason')}). No binary is "
                "stored: leave it out and give its name and a description in the note."
            )
        pieces = []
        for output in result["outputs"]:
            out = Path(output)
            stem = Path(name).stem if len(result["outputs"]) == 1 else out.stem.replace(".out", "", 1)
            suffix = SUFFIX.get(result["kind"], ".txt")
            pieces.append((f"{stem}{suffix}", out.read_bytes()))
        return pieces
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _is_text(data: bytes) -> bool:
    if b"\x00" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeError:
        return False
    return True


def _added_by(repo: Path, payload: dict, passages: list[dict]) -> str:
    """The person running the command. Never a passage speaker.

    The skill may pass ``added_by``. When it does not, or when that value is
    a placeholder such as person A, the name is ``git config user.name``.
    A placeholder and a name that matches a speaker are refused.
    """
    speakers = set()
    for passage in passages:
        who = passage.get("who")
        if isinstance(who, str) and who.strip():
            speakers.add(who.strip().casefold())
    raw = payload.get("added_by")
    passed = None
    if raw is not None:
        passed = _line(raw, "added_by")
        if passed and is_placeholder_name(passed):
            passed = None
        elif passed and _same_speaker(passed, speakers):
            raise EngineError("Refused: added_by is the person running the command, not a speaker label.")
        elif passed:
            return passed
    git_name = _git_user_name(repo)
    if git_name and is_placeholder_name(git_name):
        raise EngineError(
            "Refused: added_by must be the person running the command. A placeholder such as person A is not a name."
        )
    if git_name and not _same_speaker(git_name, speakers):
        return git_name
    if git_name:
        raise EngineError("Refused: added_by is the person running the command, not a speaker label.")
    if raw is not None and is_placeholder_name(_line(raw, "added_by") or ""):
        raise EngineError(
            "Refused: added_by must be the person running the command. A placeholder such as person A is not a name."
        )
    raise EngineError(
        "Refused: added_by is the person running the command. Pass it, or set git user.name. It must not be a speaker label."
    )


def added_by_problem(repo: Path, passages: list[dict]) -> str | None:
    """The refusal the added_by check would give with no added_by passed, or None. The starter's preview
    runs this before the yes (2.0.0-alpha.17), so the one check decides both."""
    try:
        _added_by(repo, {}, passages)
    except EngineError as exc:
        return exc.message
    return None


def _same_speaker(name: str, speakers: set[str]) -> bool:
    return name.strip().casefold() in speakers


def _git_user_name(repo: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), "config", "--get", "user.name"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    name = result.stdout.strip()
    if not name or "\n" in name or "\r" in name:
        return None
    return name


def _attach_mail(
    repo: Path, inv: Invocation, payload: dict, originals: list[tuple[str, bytes]]
) -> tuple[list[tuple[str, bytes]], list[str], str | None, Path | None]:
    """Copy the mail file as an original when the run names one.

    The extractor does not have to list it. Secret values are removed the
    same way as any other original.
    """
    raw = payload.get("source")
    if raw is not None and not isinstance(raw, str):
        raise EngineError("Refused: source must be a path.")
    word = inv.source
    if raw and word and raw != word:
        raise EngineError("Refused: the mail file is given twice and they differ.")
    chosen = raw or word
    if not chosen:
        return originals, [], None, None
    if "mail" not in inv.kinds:
        raise EngineError("Refused: source is the mail file. Pass it with the from-mail word.")
    path = resolve_source_file(repo, chosen)
    name = path.name
    if any(existing == name for existing, _data in originals):
        return originals, [], chosen, path
    extra, found = _originals([{"name": name, "from": str(path)}], repo)
    return extra + originals, found, chosen, path


def _matches(passages: list[dict], questions: list[dict]) -> list[dict]:
    found = []
    for index, passage in enumerate(passages):
        if passage.get("label") != "answer" and "answers" not in passage:
            continue
        text = passage.get("answers") or passage.get("quote") or ""
        for hit in match_answer(text, questions):
            # By id (2.0.0-alpha.35): the question is on the log; spec is its slug, or None for a design question.
            found.append({"index": index, "spec": hit["spec"], "question": hit["id"]})
    return found


def _passage_in(state: dict, note_id: str, pid: str) -> dict | None:
    """One passage of a note in the fold, or None."""
    for passage in (state["notes"].get(note_id) or {}).get("passage_list") or []:
        if passage.get("id") == pid:
            return passage
    return None


def _clip(text: str, size: int = 160) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= size else text[: size - 1] + "…"


def _live_note(state: dict, session_id: str | None) -> dict | None:
    if not session_id:
        return None
    rows = [
        note for note in state["notes"].values()
        if note.get("session_id") == session_id and not note.get("missing")
    ]
    if not rows:
        return None
    rows.sort(key=lambda note: note.get("at") or "")
    return rows[-1]


def _drop_existing(existing: dict, passages: list[dict], know: list[dict]) -> tuple[list[dict], list[dict]]:
    have = {item.get("quote") for item in existing.get("passage_list") or []}
    mapping = {}
    shown = []
    for index, passage in enumerate(passages):
        if passage.get("quote") in have:
            continue
        mapping[index] = len(shown)
        shown.append(passage)
    remapped = []
    for block in know:
        cites = [mapping[cite] for cite in block["cites"] if cite in mapping]
        remapped.append({"heading": block["heading"], "body": block["body"], "cites": cites})
    return shown, remapped


def fresh_note_id(repo: Path, taken: set[str], date: str, slug: str) -> str:
    """The id a new note gets, with ``taken`` ids besides the log's (the starter's plan, 2.0.0-alpha.19)."""
    return _fresh_id(repo, {"notes": {key: {} for key in taken}}, date, slug)


def _fresh_id(repo: Path, state: dict, date: str, slug: str) -> str:
    base = f"{date}-{slug}"
    candidate = base
    number = 2
    used = set(state["notes"])
    while candidate in used or (repo / SOT_DIR / candidate).exists():
        candidate = f"{base}-{number}"
        number += 1
        if number > 50:
            raise EngineError("Refused: too many notes already use that slug.")
    if not NOTE_ID.fullmatch(candidate):
        raise EngineError("Refused: the note id is not a YYYY-MM-DD-slug.")
    return candidate


def _slugify(title: str) -> str:
    parts = re.findall(r"[a-z0-9]+", title.lower())
    slug = "-".join(parts)
    if len(slug) > 48:
        slug = slug[:48].rstrip("-")
    return slug or "note"


def next_facts(state: dict, count: int) -> list[str]:
    """The next ``count`` fact ids after those in ``state`` (shared with the starter's rerun, 2.0.0-alpha.20)."""
    return _next_facts(state, count)


def _next_facts(state: dict, count: int) -> list[str]:
    nums = []
    for key in state["facts"]:
        match = re.search(r"(\d+)$", key)
        if match:
            nums.append(int(match.group(1)))
    start = max(nums, default=0) + 1
    return [f"F-{number:04d}" for number in range(start, start + count)]


def _why(fact_ids: list[str], quotes: list[str | None] | None = None) -> str:
    if not fact_ids:
        return ""
    quotes = list(quotes or [])
    shown = [short(quotes[i] if i < len(quotes) else "", fact) for i, fact in enumerate(fact_ids)]
    if len(shown) == 1:
        return f"{shown[0]} is a quote checked against the session file"
    return ", ".join(shown) + " are quotes checked against the session file"


def _preamble(passages: list[dict], compacted: bool) -> str:
    lines = [f"{len(passages)} lines from this session."]
    if compacted:
        lines.append("Early turns may be missing from this chat. The session word reads a session file.")
    for number, passage in enumerate(passages, 1):
        mark = ""
        if passage.get("verified") is True:
            mark = " · verified"
        elif passage.get("verified") is False:
            mark = " · unverified"
        label = passage.get("label") or passage.get("kind") or "line"
        who = passage.get("who") or ""
        lines.append(f"{number}. {label} · {who}{mark} · \"{passage['quote']}\"")
    return "\n".join(lines)


def _preview(repo: Path, prepared: dict, inv: Invocation) -> dict:
    if prepared.get("empty"):
        return _empty_result(prepared, dry_run=True)
    state, _events = _state(repo)
    selected = _selection(inv, prepared)
    events, markdown, specs = _events_for(prepared, selected, "s-0000", state)
    return {
        "wrote": False,
        "dry_run": True,
        "note_id": prepared["note_id"],
        "note_markdown": markdown,
        "events": events,
        "ending": _with_address_lines(render_ending(specs, None, _follow(repo, prepared, selected)),
                                      _pick_lines(prepared) + list(prepared.get("ip_lines") or [])),
        "card": prepared.get("card"),
        "card_text": _card_text(prepared) + (prepared.get("ip_card") or ""),
        "proposal": prepared.get("preamble") or "",
        "parked": None,
        "todo_candidates": _todo_candidates(selected, specs),
        "mail": prepared.get("mail"),
        "mail_text": prepared.get("mail_text") or "",
        "picked": prepared.get("picked"),
        "personal": prepared.get("personal") or 0,
    }


def _park(repo: Path, prepared: dict) -> dict:
    if prepared.get("empty"):
        return _empty(prepared)
    require_init(repo)
    _end_parked(repo, None)
    state, events = _state(repo)
    run = _next_run(repo, events)
    body = write_session(
        repo,
        run,
        "parked",
        step="card",
        at=prepared["at"],
        payload=_public(prepared),
    )
    return {
        "wrote": False,
        "dry_run": False,
        "note_id": prepared["note_id"],
        "note_markdown": "",
        "events": [],
        "ending": None,
        "card": prepared.get("card"),
        "card_text": _card_text(prepared),
        "proposal": prepared.get("preamble") or "",
        "parked": body["id"],
    }


def _show_parked(parked: dict) -> dict:
    prepared = dict(parked["payload"])
    prepared["empty"] = False
    return {
        "wrote": False,
        "dry_run": False,
        "note_id": prepared.get("note_id"),
        "note_markdown": "",
        "events": [],
        "ending": None,
        "card": prepared.get("card"),
        "card_text": _card_text(prepared),
        "proposal": prepared.get("preamble") or "",
        "parked": parked["id"],
    }


def _finish_parked(repo: Path, parked: dict, inv: Invocation, payload: dict) -> dict:
    if inv.dry_run:
        prepared = dict(parked["payload"])
        prepared.setdefault("empty", False)
        return _preview(repo, prepared, inv)
    if inv.card == "stop":
        _end_one(repo, parked)
        return _stopped()
    if inv.card == "pick-some" and not inv.picks:
        raise EngineError("Refused: pick-some takes numbers, for example 1 3.")
    prepared = dict(parked["payload"])
    prepared["empty"] = False
    prepared["_originals"] = []
    prepared["_run"] = parked["id"]
    result = _write(repo, prepared, inv)
    _end_one(repo, parked)
    return result


def _write(repo: Path, prepared: dict, inv: Invocation) -> dict:
    if prepared.get("empty"):
        return _empty(prepared)
    prepared = dict(prepared)
    prepared["added"] = datetime.now().astimezone().date().isoformat()
    require_init(repo)
    state, existing = _state(repo)
    run = prepared.get("_run") or _next_run(repo, existing)
    selected = _selection(inv, prepared)
    events, markdown, specs = _events_for(prepared, selected, run, state)
    before = lint_events(existing, repo)
    after = lint_events(existing + events, repo)
    if len(after) > len(before):
        raise EngineError("Refused: " + after[0]["message"])
    changes = [tuple(change) for change in prepared.get("ip_changes") or []]
    if changes:
        from crav1_2.settings import read as read_settings  # noqa: PLC0415

        read_settings(repo)  # a settings file the engine cannot read stops the run before the note is written
    append_events(repo, events)
    written = []
    redacted = {row["file"]: row for row in _copies_changed(prepared) if row.get("redacted")}
    for name, data in prepared.get("_originals") or []:
        # Redacted text copies sit flat in the note's own folder, beside note.md (2.0.0-alpha.25).
        from crav1_2.paths import guarded_write, note_rel

        rel = note_rel(prepared["note_id"], name)
        if name in redacted:
            data = _with_copy_note(data, redacted[name])
        guarded_write(repo, rel, data)
        written.append(rel)
    rebuild_views(repo)
    if inv.this_session and not prepared.get("_run"):
        write_session(repo, run, "ended", step="done", at=prepared["at"])
    lines = _pick_lines(prepared) + list(prepared.get("ip_lines") or [])
    if changes:
        # The project's lists change only once the note is written (2.0.0-alpha.17).
        from crav1_2.ip_list import added_lines, apply_changes  # noqa: PLC0415
        from crav1_2.paths import SETTINGS  # noqa: PLC0415

        added = apply_changes(repo, changes)
        lines = added_lines(added) + lines
        if added:
            written.append(SETTINGS)
    return {
        "wrote": True,
        "dry_run": False,
        "note_id": prepared["note_id"],
        "note_markdown": markdown,
        "events": events,
        "ending": _with_address_lines(render_ending(
            specs, prepared["note_id"], _follow(repo, prepared, selected), note_title=prepared.get("title")
        ), lines),
        "card": prepared.get("card"),
        "card_text": "",
        "proposal": "",
        "parked": None,
        "paths": written,
        "todo_candidates": _todo_candidates(selected, specs),
        "mail": prepared.get("mail"),
        "mail_text": prepared.get("mail_text") or "",
        "picked": prepared.get("picked"),
        "personal": prepared.get("personal") or 0,
    }


def _todo_candidates(selected: list[tuple[int, dict]], specs: list[str]) -> list[dict]:
    """Passages labelled todo or open. The ending offers them as personal todos; nothing is added here."""
    rows = []
    for _index, passage in selected:
        if passage.get("label") in {"todo", "open"} and passage.get("quote"):
            row = {"text": str(passage["quote"])}
            if len(specs) == 1:
                row["spec"] = specs[0]
            rows.append(row)
    return rows


def _events_for(prepared: dict, selected: list[tuple[int, dict]], run: str, state: dict) -> tuple[list[dict], str, list[str]]:
    start = 1
    if prepared.get("extend"):
        current = state["notes"].get(prepared["note_id"]) or {}
        numbers = []
        for passage in current.get("passage_list") or []:
            match = re.search(r"(\d+)$", passage.get("id") or "")
            if match:
                numbers.append(int(match.group(1)))
        start = max(numbers, default=0) + 1
    assigned, mapping = _assign(selected, start)
    located = {passage["id"]: passage.pop("_located") for passage in assigned if "_located" in passage}
    know = []
    for block in prepared.get("know") or []:
        cites = [mapping[index] for index in block.get("cites") or [] if index in mapping]
        know.append({
            "heading": block["heading"],
            "body": block["body"],
            "cites": cites,
            "inferred": not bool(cites),
        })
    note_body = {
        "note": prepared["note_id"],
        "kinds": list(prepared["kinds"]),
        "date": prepared["date"],
        "files": list(prepared.get("files") or []),
        "from_sources": _folder(prepared.get("from_sources")),
        "passages": len(assigned),
        "title": prepared["title"],
        "added_by": prepared["added_by"],
        "added": prepared["added"],
        "passage_list": assigned,
    }
    if know:
        note_body["know"] = know
    for key in ("vendor", "captured_from", "session_id", "quotes"):
        if prepared.get(key):
            note_body[key] = prepared[key]
    if prepared.get("redactions"):
        note_body["redactions"] = list(prepared["redactions"])
    changed = _copies_changed(prepared)
    if changed:
        note_body["copies_changed"] = changed
    if prepared.get("extend"):
        event_data = {
            "note": prepared["note_id"],
            "passages": len(assigned),
            "passage_list": assigned,
        }
        if prepared.get("files"):
            event_data["files"] = list(prepared["files"])
        if know:
            event_data["know"] = know
        if changed:
            event_data["copies_changed"] = changed
        event_type = "note.extended"
    else:
        event_data = note_body
        event_type = "note.added"
    if prepared.get("design"):
        # The sweep marks this design's captured notes as swept (2.0.0-alpha.13).
        event_data["design"] = prepared["design"]
    if prepared.get("read_commit"):
        event_data["read_commit"] = prepared["read_commit"]
    if located:
        if prepared.get("extend"):
            raise EngineError("Refused: a passage that points into a repo or a stored copy starts a new note.")
        event_data["located"] = located
    # The rendered page is the full note. An extension folds onto the previous passages.
    render_source = dict(note_body)
    if prepared.get("extend"):
        previous = list((state["notes"].get(prepared["note_id"]) or {}).get("passage_list") or [])
        render_source["passage_list"] = previous + assigned
        render_source["passages"] = len(render_source["passage_list"])
        old_know = list((state["notes"].get(prepared["note_id"]) or {}).get("know") or [])
        if old_know or know:
            render_source["know"] = old_know + know
        current = state["notes"].get(prepared["note_id"]) or {}
        for key in ("vendor", "captured_from", "session_id", "quotes", "redactions", "title", "added_by", "added", "kinds", "files", "from_sources"):
            if key in current and key not in render_source:
                render_source[key] = current[key]
        if current.get("added_by"):
            render_source["added_by"] = current["added_by"]
        if current.get("added"):
            render_source["added"] = current["added"]
        else:
            render_source.pop("added", None)
        if current.get("files") and not prepared.get("files"):
            render_source["files"] = list(current["files"])
        if current.get("copies_changed"):
            render_source["copies_changed"] = list(current["copies_changed"]) + changed
    verified = [passage for passage in assigned if passage.get("verified") is True]
    fact_ids = _next_facts(state, len(verified))
    matches = []
    for match in prepared.get("matches") or []:
        if match["index"] in mapping:
            matches.append({**match, "passage": mapping[match["index"]]})
    specs = []
    for match in matches:
        if match.get("spec") and match["spec"] not in specs:
            specs.append(match["spec"])
    asked = [(mapping[index], passage) for index, passage in selected if passage.get("asked") and index in mapping]
    contradictions = []
    for index, passage in selected:
        pair = (mapping.get(index), passage.get("contradicts"))
        if pair[0] and pair[1] and pair not in [(pid, target) for pid, target, _quote in contradictions]:
            contradictions.append((pair[0], pair[1], passage["quote"]))
    marks = list(prepared.get("marks") or [])
    count = 1 + len(verified) + len(matches) + len(asked) + len(contradictions) + len(marks)
    stamps = _stamps(prepared["at"], count, prepared.get("not_before"))
    base_ms = int(datetime.now().timestamp() * 1000)
    events = [_event(base_ms, stamps[0], run, event_type, event_data)]
    cursor = 1
    for fact_id, passage in zip(fact_ids, verified):
        events.append(_event(base_ms + cursor, stamps[cursor], run, "fact.cited", {
            "fact": fact_id,
            "note": prepared["note_id"],
            "passage": passage["id"],
            "quote": passage["quote"],
            "weak": passage.get("weak"),
        }))
        cursor += 1
    for match in matches:
        events.append(_event(base_ms + cursor, stamps[cursor], run, "answer.matched", {
            "note": prepared["note_id"],
            "passage": match["passage"],
            **({"spec": match["spec"]} if match.get("spec") else {}),
            "question": match["question"],
        }))
        cursor += 1
    for pid, passage in asked:
        # A question the source asks of the user (2.0.0-alpha.29): the SoT index lists it under Asked of you.
        events.append(_event(base_ms + cursor, stamps[cursor], run, "asked.opened", {
            "asked": f"asked_{ulid(base_ms + cursor)}",
            "text": passage["quote"],
            "who": passage.get("who") or prepared["added_by"],
            "note": prepared["note_id"],
            "passage": pid,
        }))
        cursor += 1
    for pid, target, quote in contradictions:
        # One question per contradicting quote, naming both passages (2.0.0-alpha.29; the source_apply pattern).
        old_note, _sep, old_pid = target.partition("#")
        old = _passage_in(state, old_note, old_pid) or {}
        events.append(_event(base_ms + cursor, stamps[cursor], run, "question.opened", {
            "question": f"question_{ulid(base_ms + cursor)}",
            "text": (f"Note {prepared['note_id']} {pid} (\"{_clip(quote)}\") contradicts note {old_note} {old_pid} "
                     f"(\"{_clip(old.get('quote'))}\"). Which one holds? {CONTRADICTION_RECOMMENDED}"),
        }))
        cursor += 1
    for mark in marks:
        # Note marks are events, never note fields (2.0.0-alpha.29, decision 7).
        events.append(_event(base_ms + cursor, stamps[cursor], run, "note.marked", {
            "note": prepared["note_id"], "mark": mark["mark"], "value": mark["value"]}))
        cursor += 1
    if marks:
        render_source["marks"] = list((state.get("marks") or {}).get(prepared["note_id"]) or []) + [
            {"mark": mark["mark"], "value": mark["value"]} for mark in marks]
    cleaned = [validate_event(event) for event in events]
    return cleaned, render_note(render_source), specs


def _event(millis: int, at: str, run: str, kind: str, data: dict) -> dict:
    return {"v": 1, "id": ulid(millis), "at": at, "by": "engine", "run": run, "type": kind, "data": data}


def _assign(selected: list[tuple[int, dict]], start: int) -> tuple[list[dict], dict[int, str]]:
    assigned = []
    mapping = {}
    number = start
    for old_index, passage in selected:
        pid = f"p-{number:03d}"
        number += 1
        body = {"id": pid, "quote": passage["quote"]}
        # Where it points (2.0.0-alpha.19) goes in the note's located field, not on the passage.
        where = {key: passage[key] for key in ("repo", "commit", "copy") if passage.get(key)}
        if passage.get("copy_lines"):
            where["lines"] = passage["copy_lines"]
        if where:
            body["_located"] = where
        for key in ("kind", "who", "when", "path", "lines", "label", "verified", "weak", "answers"):
            if key in passage and passage[key] is not None:
                body[key] = passage[key]
        if "verified" in passage:
            body["verified"] = passage["verified"]
        assigned.append(body)
        mapping[old_index] = pid
    return assigned, mapping


def _selection(inv: Invocation, prepared: dict) -> list[tuple[int, dict]]:
    passages = prepared.get("passages") or []
    if inv.card == "pick-some":
        if len(inv.picks) != len(set(inv.picks)):
            raise EngineError("Refused: a line number is repeated.")
        chosen = []
        for number in inv.picks:
            if number < 1 or number > len(passages):
                raise EngineError(f"Refused: {number} is not one of the proposed lines.")
            chosen.append((number - 1, passages[number - 1]))
        if not chosen:
            raise EngineError("Refused: pick-some takes numbers, for example 1 3.")
        return chosen
    return list(enumerate(passages))


def _stamps(start: str, count: int, not_before: str | None) -> list[str]:
    base = parse_at(start)
    if not_before:
        earlier = parse_at(not_before)
        if base <= earlier:
            base = earlier + timedelta(seconds=1)
    return [(base + timedelta(seconds=offset)).isoformat() for offset in range(count)]


def _follow(repo: Path, prepared: dict, selected: list[tuple[int, dict]]) -> list[str]:
    return capture_follow(
        repo,
        kinds=list(prepared.get("kinds") or []),
        title=str(prepared.get("title") or ""),
        source=prepared.get("source_display"),
        passages=[passage for _index, passage in selected],
    )


def _folder(value: str | None) -> str | None:
    if not value:
        return None
    return value if str(value).endswith("/") else str(value) + "/"


def _with_address_lines(ending: str, lines: list[str] | None) -> str:
    """The ending with the address lines under it: what went to which list, how many were redacted, and the
    one line a headless run gives for the addresses it kept (2.0.0-alpha.17)."""
    if not lines:
        return ending
    return ending.rstrip("\n") + "\n\n" + "\n".join(lines) + "\n"


def _pick_lines(prepared: dict) -> list[str]:
    """The line that says the script picked the word, and the data policy's one line: it is on, what it removed,
    and how to turn it off (2.0.0-alpha.29; decision 6: on every capture ending while it is on)."""
    lines = [pick_line(prepared["picked"])] if prepared.get("picked") else []
    boxed = len(prepared.get("in_source") or [])
    if boxed:
        lines.append(f"Blacked out in the source: {boxed} place{'s' if boxed != 1 else ''}, never copied, marked "
                     "`[redacted in source]`.")
    for name, parts in sorted((prepared.get("left_out") or {}).items()):
        lines.append(f"Left out of {name} (a partial extract): "
                     + "; ".join(f"{part['part']} ({part['why']})" for part in parts) + ".")
    if prepared.get("policy"):
        from crav1_2.settings import POLICY_WORD  # noqa: PLC0415

        count = prepared.get("personal") or 0
        what = (f"removed {count} phone number{'s' if count != 1 else ''} or mail address{'es' if count != 1 else ''}"
                if count else "phone numbers and mail addresses are removed")
        listed = _policy_list(prepared)
        if listed:
            # Once, above the list (2.0.0-alpha.49, C031): not legal advice, with where the repo is hosted.
            from crav1_2.redact import not_legal_line  # noqa: PLC0415

            lines.append(not_legal_line(prepared.get("hosted")))
        lines.append(f"Data policy is on: {what}; names stay. To keep them in later captures, turn it off: "
                     f"`{POLICY_WORD} off`.")
        lines += listed
    return lines


MAX_POLICY_LISTED = 20


def _policy_list(prepared: dict) -> list[str]:
    """What the data policy removed and kept, by kind and place, never the value (2.0.0-alpha.49, C031). A detail it
    could not place as work or private is removed and listed as unplaced: nothing is asked (decision 6)."""

    def shown(items: list[dict]) -> str:
        text = "; ".join(f"{item['kind']} ({item['place']}) in {item['where']}" for item in items[:MAX_POLICY_LISTED])
        more = len(items) - MAX_POLICY_LISTED
        return text + (f"; and {more} more" if more > 0 else "") + "."

    finds = prepared.get("policy_finds") or []
    removed = [item for item in finds if item["done"] == "redacted"]
    kept = [item for item in finds if item["done"] == "kept"]
    lines = []
    if removed:
        lines.append("Removed, by kind and place: " + shown(removed))
    if kept:
        lines.append("Kept as work contact details: " + shown(kept))
    return lines


def _card_text(prepared: dict) -> str:
    card = prepared.get("card")
    if not card:
        return ""
    return format_card(card, why=prepared.get("why") or "", preamble=prepared.get("preamble") or "")


def _public(prepared: dict) -> dict:
    return {key: value for key, value in prepared.items() if not key.startswith("_") and key != "empty"}


def _resume(repo: Path, inv: Invocation, payload: dict) -> dict:
    parked = _load_parked(repo, inv.run_pick)
    if parked is None:
        raise EngineError(f"Refused: no parked run. {_WORDS}")
    return _finish_parked(repo, parked, inv, payload)


def _load_parked(repo: Path, run_pick: str | None) -> dict | None:
    folder = repo / PROJECT_DIR / "sessions"
    if not folder.is_dir():
        if run_pick:
            raise EngineError(f"Refused: {run_pick} is not a parked run.")
        return None
    rows = []
    for path in sorted(folder.glob("s-*.json")):
        try:
            import json

            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("status") != "parked" or not isinstance(data.get("payload"), dict):
            continue
        if data["payload"].get("flow") == "link-to-spec":
            continue
        if run_pick and data.get("id") != run_pick:
            continue
        rows.append(data)
    if run_pick and not rows:
        raise EngineError(f"Refused: {run_pick} is not a parked run.")
    if len(rows) > 1:
        ids = ", ".join(str(row.get("id")) for row in rows)
        raise EngineError(f"Refused: more than one parked run: {ids}.")
    return rows[0] if rows else None


def _end_parked(repo: Path, run_pick: str | None) -> None:
    parked = _load_parked(repo, run_pick) if (repo / PROJECT_DIR / "sessions").is_dir() else None
    if parked is None and run_pick is None:
        return
    if parked is None:
        return
    _end_one(repo, parked)


def _end_one(repo: Path, parked: dict) -> None:
    write_session(repo, parked["id"], "ended", step=parked.get("step") or "done", at=parked.get("at"))


def _stopped() -> dict:
    return {
        "wrote": False,
        "dry_run": False,
        "note_id": None,
        "note_markdown": "",
        "events": [],
        "ending": render_ending([], None),
        "card": None,
        "card_text": "",
        "proposal": "",
        "parked": None,
    }


def _empty(prepared: dict) -> dict:
    return _empty_result(prepared, dry_run=False)


def _empty_result(prepared: dict, *, dry_run: bool) -> dict:
    held = prepared.get("held") or []
    ending = render_held(held) if held else render_ending([], None)
    return {
        "wrote": False,
        "dry_run": dry_run,
        "note_id": prepared.get("note_id"),
        "note_markdown": "",
        "events": [],
        "ending": ending,
        "card": None,
        "card_text": "",
        "proposal": "" if held else "Nothing new in this session.",
        "parked": None,
    }


def _state(repo: Path) -> tuple[dict, list[dict]]:
    if not (repo / PROJECT_DIR / "engine.json").is_file():
        return empty_state(), []
    events = read_events(repo)
    return fold_events(events), events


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


def _line(value: object, key: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or "\n" in value or "\r" in value or value.strip() == "":
        raise EngineError(f"Refused: {key} must be a single line.")
    return value
