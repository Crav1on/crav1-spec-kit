"""events.jsonl schema version 1.

Required fields are the phase-1 design. ``note.added`` also accepts optional
``title``, ``added_by``, ``added``, ``passage_list``, and ``know`` so a note page can be
rebuilt from the log, plus ``vendor``, ``captured_from``, ``session_id``,
``quotes``, ``redactions``, (2.0.0-alpha.13) ``design`` for this-session and
(2.0.0-alpha.14, also on ``note.extended``) ``read_commit``, the commit code was read at. ``added`` is the date the note
was written. ``date`` stays the source date. ``note.extended`` appends
passages to a note. ``answer.matched`` records an open-question match and does
not close the question. ``note.read`` records that a note was read against one
spec. ``part.started``, ``part.finished``, and ``part.reopened`` (2.0.0-alpha.8)
record the walk of one flow part on one spec; ``part.finished`` carries the
content fingerprints of what the part read and wrote. (2.0.0-alpha.20) The starter's rerun
adds to a note it wrote with ``note.extended``: ``know_replaced`` names the headings of earlier know blocks a
changed block replaces; an older reader drops the field with its warning and shows both blocks. ``located`` on
``note.extended`` points passages already in the note at a copy stored later; an older reader keeps the old link.

Tolerance (2.0.0-alpha.11): ``v`` stays on every line. New event types are
added without bumping ``v``. A reader skips an event type it does not know,
and drops a field it does not know, with one warning per run
(``skipped_warning``); it never refuses the log for them. A writer is strict:
an unknown type or field is refused before anything is appended. ``v`` is
bumped only when an existing type changes meaning or a key is removed, and a
higher ``v`` is still refused.

Envelope (2.0.0-alpha.11): ``v, id, after, at, by, for, type, data``. ``after``
is the id of the last event the writer saw; ``for`` is the person (git
``user.name``). Both are filled by the engine. ``run`` is kept for the session
words and old lines. Lines written by 2.0.0-alpha.10 and earlier have no
``after`` and no ``for``; they load as they are.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from crav1_2 import event_types, ids
from crav1_2.errors import SchemaError
from crav1_2.names import PROJECT_DIR, SKILL_PREFIX, SOT_DIR
from crav1_2.ulid import is_ulid
from crav1_2.version import SCHEMA

KINDS = ("mail", "chat", "meeting", "session", "document", "fact")
LABELS = ("finding", "answer", "decision", "open", "todo")
VENDORS = ("cursor", "claude", "codex")
CAPTURED = ("live-context", "file")
QUOTE_STATE = ("checked", "unchecked")
REDACTION_KINDS = ("access-key", "private-key", "secret", "token")
# What a stored copy can have had removed (2.0.0-alpha.49, C031): a secret kind, a personal-data kind or an address.
COPY_REDACTION_KINDS = REDACTION_KINDS + ("email", "phone", "postal-address", "ip-address")
WEAK = ("verbal", "unmerged", "ai-summary", "inferred")
GAP_KINDS = ("silent", "conflicting", "vague")
ORIGINS = ("src", "dec", "asm")
SPEC_FILES = ("spec.md", "plan.md", "tasks.md")

NOTE_ID = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*$")
FACT_ID = re.compile(r"^F-\d{4,}$")
GAP_ID = re.compile(r"^G-\d{4,}$")
DEC_ID = re.compile(r"^D-\d{4,}$")
ASM_ID = re.compile(r"^A-\d{4,}$")
ITEM_ID = re.compile(r"^I-\d{4,}$")
CARD_ID = re.compile(r"^C-\d{4,}$")
PASSAGE_ID = re.compile(r"^p-\d{3,}$")
RUN_ID = re.compile(r"^s-\d{4,}$")
HYPHEN_WORD = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
SPEC_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
BY_AGENT = re.compile(rf"^{re.escape(SKILL_PREFIX)}[a-z0-9][a-z0-9-]*$")
_WHEN_CLOCK = re.compile(r"^(\d{2}):(\d{2})$")
# Date and time, optional zone: Z, +HH:MM, +HHMM, or a space before the offset.
_WHEN_STAMP = re.compile(
    r"^(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})(?:[Zz]| ?([+-])(\d{2}):?(\d{2}))?$"
)
WHEN_PROBLEM = "a passage time must be HH:MM or YYYY-MM-DD HH:MM, with an optional zone."
LINE_SPAN = re.compile(r"^L\d+-L\d+$")

TOP_KEYS = ("v", "id", "after", "at", "by", "for", "run", "type", "data")
REQUIRED_KEYS = ("v", "id", "at", "by", "type", "data")
# The writing tool. Lines from earlier alphas may also say user or a kit 2.0 agent name (BY_AGENT).
WRITERS = ("engine", "walk", "chain", "fuku", "hand", "design")
WRITER_TEXT = "engine, walk, chain, fuku, hand, or design"
# What a reader skipped this run: unknown types and unknown fields. One warning says it.
_SKIPPED: dict[str, set] = {"types": set(), "fields": set()}


def reset_skipped() -> None:
    _SKIPPED["types"].clear()
    _SKIPPED["fields"].clear()


def skipped_warning() -> str | None:
    """One line for everything this run skipped, then forget it. None when nothing was skipped."""
    types = sorted(_SKIPPED["types"])
    fields = sorted(_SKIPPED["fields"])
    reset_skipped()
    if not types and not fields:
        return None
    parts = []
    if types:
        parts.append("event types " + ", ".join(types))
    if fields:
        parts.append("fields " + ", ".join(fields))
    return (
        "Warning: the events log has " + " and ".join(parts)
        + " that this engine does not know; it skipped them and read the rest. Update kit 2.0 to use them."
    )
NOTE_KEYS = (
    "note", "kinds", "date", "files", "from_sources", "passages",
    "title", "added_by", "added", "passage_list", "know",
    "vendor", "captured_from", "session_id", "quotes", "redactions",
    # The design whose captured notes a this-session sweep saved (2.0.0-alpha.13).
    "design",
    # The commit the code was read at, for a note that cites code (2.0.0-alpha.14).
    "read_commit",
    # Where each passage points (2.0.0-alpha.19): repo and commit, or a stored copy and lines.
    "located",
    # Each stored copy that is not the untouched original (2.0.0-alpha.49): what was removed by kind, how many
    # places the source had blacked out, and the parts a partial extract left out.
    "copies_changed",
)
PASSAGE_KEYS = ("id", "kind", "who", "when", "quote", "path", "lines", "label", "verified", "weak", "answers")
KNOW_KEYS = ("heading", "body", "cites", "inferred")
OPTION_KEYS = ("word", "impact", "undo")

DATA_KEYS = {
    "note.added": NOTE_KEYS,
    "note.extended": ("note", "passages", "passage_list", "files", "know", "design", "read_commit",
                      # 2.0.0-alpha.20: the starter's rerun replaces a changed know block by its heading, and
                      # points passages already in the note at a copy stored later.
                      "know_replaced", "located", "copies_changed"),
    "answer.matched": ("note", "passage", "spec", "question"),
    "note.read": ("note", "spec"),
    "fact.cited": ("fact", "note", "passage", "quote", "weak"),
    "gap.found": ("gap", "spec", "kind", "facts", "impact", "uncertainty", "holds"),
    "card.asked": ("card", "gap", "question", "options", "recommended", "missing_fact", "facts"),
    "decision.recorded": ("decision", "card", "chosen", "over", "accepting", "facts", "affects", "check"),
    "decision.superseded": ("decision", "by"),
    "assumption.recorded": ("assumption", "gap", "text", "owner", "confirms_if", "breaks_if"),
    "assumption.closed": ("assumption", "by"),
    "item.linked": ("item", "spec", "file", "section", "text", "origin", "refs"),
    "item.updated": ("item", "text", "refs"),
    "item.unlinked": ("item", "reason"),
    "run.parked": ("step", "left"),
    "run.ended": ("step", "left"),
    "part.started": ("flow", "spec", "part"),
    # handover (2.0.0-alpha.34, decision N): the part's one block for the next part's fresh worker; optional.
    "part.finished": ("flow", "spec", "part", "inputs", "outputs", "handover"),
    "part.reopened": ("flow", "spec", "part", "reason", "finding"),
    # 2.0.0-alpha.11: branches, pull requests, tasks, verify, identity, questions, approvals,
    # claims, todos, designs, and stages (crav1_2.event_types).
    **event_types.KEYS,
}
PART_KINDS = ("part.started", "part.finished", "part.reopened")
FINDING_KEYS = ("part", "what")
# An input code from a flow: spec:constraints, spec-id:AC1, tasks:T3, sot:all, ...
INPUT_CODE = re.compile(
    r"^(?:spec|plan):[a-z0-9]+(?:-[a-z0-9]+)*$"
    r"|^spec-id:[A-Z]{1,3}\d+$"
    r"|^tasks:(?:all|T\d+)$"
    r"|^sot:(?:all|\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*)$"
    r"|^decisions:(?:all|D-\d{4,})$"
    # The open questions on the log (2.0.0-alpha.35); a part input, never a spec section.
    r"|^questions:all$"
)
# A content fingerprint: 16 hex characters of SHA-256, or absent.
FINGERPRINT = re.compile(r"^(?:[0-9a-f]{16}|absent)$")
MAX_INPUTS = 200


def parse_at(value: str) -> datetime:
    """ISO-8601 time with a numeric offset. Z is accepted as +00:00."""
    if not isinstance(value, str):
        raise SchemaError("Refused: at must be an ISO time with a numeric offset.")
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    if not re.search(r"[+-]\d{2}:\d{2}$", text):
        raise SchemaError("Refused: at must be an ISO time with a numeric offset.")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise SchemaError("Refused: at must be an ISO time with a numeric offset.") from exc
    if parsed.tzinfo is None:
        raise SchemaError("Refused: at must be an ISO time with a numeric offset.")
    return parsed


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def now_utc() -> str:
    """The time an event is appended: UTC, seconds, with Z (2026-12-09T00:50:00Z)."""
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_at(value: str) -> str:
    """Any valid event time as UTC with Z. Views turn it back into local time."""
    parsed = parse_at(value).astimezone(timezone.utc)
    text = parsed.isoformat()
    return text.removesuffix("+00:00") + "Z"


# How a fact learned from outside was seen: in git, on the pull request host, by the walk, or from the user.
SEEN = event_types.SEEN


def seen_problem(value: object) -> str | None:
    if value not in SEEN:
        return "seen must be git, host, walk, user, or verify."
    return None


def passage_when_problem(value: object) -> str | None:
    """None when ``value`` is HH:MM or a date and time, optionally with a zone.

    HH:MM stays valid. A mail that spans days uses ``YYYY-MM-DD HH:MM``,
    for example ``2026-11-24 15:57`` or ``2026-11-24 15:57+01:00``.
    The stored text is the value as given, not a trimmed clock time.
    """
    if not isinstance(value, str) or not value:
        return WHEN_PROBLEM
    clock = _WHEN_CLOCK.fullmatch(value)
    if clock:
        if int(clock.group(1)) > 23 or int(clock.group(2)) > 59:
            return WHEN_PROBLEM
        return None
    stamp = _WHEN_STAMP.fullmatch(value)
    if stamp is None:
        return WHEN_PROBLEM
    try:
        datetime.fromisoformat(stamp.group(1))
    except ValueError:
        return WHEN_PROBLEM
    if int(stamp.group(2)) > 23 or int(stamp.group(3)) > 59:
        return WHEN_PROBLEM
    if stamp.group(4) is not None and (int(stamp.group(5)) > 23 or int(stamp.group(6)) > 59):
        return WHEN_PROBLEM
    return None


def origin_problem(origin: str, refs: list) -> str | None:
    """None when the item has one origin kind and every ref matches it."""
    if origin not in ORIGINS:
        return "origin must be src, dec, or asm"
    if not isinstance(refs, list) or not refs:
        return "an item needs at least one ref"
    kinds = []
    for ref in refs:
        if not isinstance(ref, str):
            return "a ref must be a string"
        if FACT_ID.fullmatch(ref):
            kinds.append("src")
        elif DEC_ID.fullmatch(ref):
            kinds.append("dec")
        elif ASM_ID.fullmatch(ref):
            kinds.append("asm")
        else:
            return f"ref {ref} is not an origin id"
    if set(kinds) != {origin}:
        return "an item must have exactly one origin kind"
    return None


def must_on_assumption(origin: str, text: str) -> bool:
    return origin == "asm" and re.search(r"\bMUST\b", text or "") is not None


def _order(data: dict, keys: tuple[str, ...]) -> dict:
    return {key: data[key] for key in keys if key in data}


def require_for(event: dict) -> dict:
    """The write-side check (2.0.0-alpha.26): a line being written names its user in a non-empty one-line ``for``.

    Readers still load older lines with ``for`` null or left out; only a new line must have it.
    """
    person = event.get("for")
    if not isinstance(person, str) or not person.strip() or "\n" in person or "\r" in person or len(person) > 200:
        raise SchemaError("Refused: a new event needs for: a person's name on one line (git user.name).")
    return event


def validate_event(raw: object, line: int | None = None, *, strict: bool = True) -> dict | None:
    """One clean event. ``strict`` (writing) refuses unknown types and fields.

    A reader passes ``strict=False``: an unknown type returns None (skip the
    line) and an unknown field is dropped; both are noted for the one warning.
    """
    prefix = f"line {line}: " if line else ""

    def fail(message: str) -> None:
        raise SchemaError(f"Refused: {prefix}{message}")

    if not isinstance(raw, dict):
        fail("an event must be a JSON object.")
    extra = set(raw) - set(TOP_KEYS)
    missing = [key for key in REQUIRED_KEYS if key not in raw]
    if extra and strict:
        fail(f"unknown field {sorted(extra)[0]}.")
    if missing:
        fail(f"missing field {missing[0]}.")
    if type(raw["v"]) is not int or isinstance(raw["v"], bool):
        fail("v must be an integer.")
    if raw["v"] != SCHEMA:
        fail(f"unknown events schema version {raw['v']}. Update kit 2.0.")
    if not is_ulid(raw["id"]):
        fail("id must be a 26-character ULID.")
    try:
        parse_at(raw["at"])
    except SchemaError as exc:
        fail(exc.message.removeprefix("Refused: "))
    by = raw["by"]
    if by not in WRITERS and by != "user" and not (isinstance(by, str) and BY_AGENT.fullmatch(by)):
        fail(f"by must be {WRITER_TEXT}.")
    after = raw.get("after")
    if after is not None and not is_ulid(after):
        fail("after must be the id of an earlier event, or null.")
    person = raw.get("for")
    if person is not None and (not isinstance(person, str) or not person.strip() or "\n" in person or len(person) > 200):
        fail("for must be a person's name on one line, or null.")
    if "run" in raw and (not isinstance(raw["run"], str) or not RUN_ID.fullmatch(raw["run"])):
        fail("run must be a session id like s-0001.")
    kind = raw["type"]
    if kind not in DATA_KEYS:
        if strict or not isinstance(kind, str):
            fail(f"unknown event type {kind}.")
        _SKIPPED["types"].add(kind)
        return None
    for key in extra:
        _SKIPPED["fields"].add(key)
    data = raw["data"]
    if not isinstance(data, dict):
        fail("data must be an object.")
    cleaned = _validate_data(kind, data, fail, strict=strict)
    out = {
        "v": SCHEMA,
        "id": raw["id"],
        "at": raw["at"],
        "by": by,
        "type": kind,
        "data": cleaned,
    }
    for key in ("after", "for", "run"):
        if key in raw:
            out[key] = raw[key]
    return _order(out, TOP_KEYS)


def _validate_data(kind: str, data: dict, fail, *, strict: bool = True) -> dict:
    allowed = set(DATA_KEYS[kind])
    extra = set(data) - allowed
    if extra and strict:
        fail(f"unknown data field {sorted(extra)[0]}.")
    if extra:
        for key in extra:
            _SKIPPED["fields"].add(f"{kind}.{key}")
        data = {key: value for key, value in data.items() if key in allowed}
    if kind == "note.added":
        return _note(data, fail)
    if kind == "note.extended":
        return _extended(data, fail)
    if kind == "answer.matched":
        return _answer_matched(data, fail)
    if kind == "note.read":
        return _note_read(data, fail)
    if kind == "fact.cited":
        return _fact(data, fail)
    if kind == "gap.found":
        return _gap(data, fail)
    if kind == "card.asked":
        return _card(data, fail)
    if kind == "decision.recorded":
        return _decision(data, fail)
    if kind == "decision.superseded":
        # A counting id (D-0001, link-to-spec) or a decision_<ULID> (design session, 2.0.0-alpha.13).
        return _order(
            {"decision": _decision_id(data, "decision", fail), "by": _decision_id(data, "by", fail)},
            DATA_KEYS[kind],
        )
    if kind == "assumption.recorded":
        return _assumption(data, fail)
    if kind == "assumption.closed":
        return _closed_assumption(data, fail)
    if kind == "item.linked":
        return _item_linked(data, fail)
    if kind == "item.updated":
        return _item_updated(data, fail)
    if kind == "item.unlinked":
        return _order(
            {"item": _ident(data, "item", ITEM_ID, fail), "reason": _text(data, "reason", fail)},
            DATA_KEYS[kind],
        )
    if kind in {"run.parked", "run.ended"}:
        return _run(data, fail)
    if kind in PART_KINDS:
        return _part(kind, data, fail)
    if kind in event_types.TYPES:
        return event_types.validate(kind, data, fail)
    fail(f"unknown event type {kind}.")
    return {}


def _part(kind: str, data: dict, fail) -> dict:
    """part.started, part.finished, and part.reopened. A part is named by flow, spec, and part id."""
    cleaned: dict = {
        "flow": _ident(data, "flow", HYPHEN_WORD, fail),
        "spec": _ident(data, "spec", SPEC_SLUG, fail),
        "part": _ident(data, "part", HYPHEN_WORD, fail),
    }
    if kind == "part.finished":
        cleaned["inputs"] = _fingerprints(data, "inputs", fail)
        cleaned["outputs"] = _fingerprints(data, "outputs", fail)
        if not cleaned["outputs"]:
            fail("outputs is empty. A part writes at least one input.")
        if "handover" in data:
            cleaned["handover"] = _part_handover(data["handover"], fail)
    if kind == "part.reopened":
        cleaned["reason"] = _text(data, "reason", fail)
        if "finding" in data:
            finding = data["finding"]
            if not isinstance(finding, dict) or set(finding) != set(FINDING_KEYS):
                fail("finding needs a part and what it touched.")
            part = finding["part"]
            what = finding["what"]
            if not isinstance(part, str) or not HYPHEN_WORD.fullmatch(part):
                fail("finding part has the wrong id shape.")
            if not isinstance(what, str) or not INPUT_CODE.fullmatch(what):
                fail("finding what must be an input code such as spec:constraints.")
            cleaned["finding"] = {"part": part, "what": what}
    return _order(cleaned, DATA_KEYS[kind])


PART_HANDOVER_MAX = 2000  # characters: one short block, so the next part's packet stays small


def _part_handover(value: object, fail) -> str:
    """One block of text for the next part (2.0.0-alpha.34): size-capped, and refused while it holds a secret
    (``part-finish`` redacts it before writing)."""
    from crav1_2.redact import secret_kinds  # noqa: PLC0415

    if not isinstance(value, str) or "\x00" in value or not value.strip():
        fail("handover must be a non-empty block of text.")
    if len(value) > PART_HANDOVER_MAX:
        fail(f"handover is {len(value)} characters; at most {PART_HANDOVER_MAX}.")
    if secret_kinds(value):
        fail("handover holds a secret; redact it first.")
    return value


def _fingerprints(data: dict, key: str, fail) -> dict:
    value = _require(data, key, fail)
    if not isinstance(value, dict):
        fail(f"{key} must map input codes to fingerprints.")
    if len(value) > MAX_INPUTS:
        fail(f"{key} has too many inputs.")
    out = {}
    for code in sorted(value):
        if not isinstance(code, str) or not INPUT_CODE.fullmatch(code):
            fail(f"{key} has an input code with the wrong shape.")
        print_ = value[code]
        if not isinstance(print_, str) or not FINGERPRINT.fullmatch(print_):
            fail(f"{key} has a fingerprint with the wrong shape.")
        out[code] = print_
    return out


def _require(data: dict, key: str, fail) -> object:
    if key not in data:
        fail(f"missing data field {key}.")
    return data[key]


def _text(data: dict, key: str, fail, *, empty: bool = False) -> str:
    value = _require(data, key, fail)
    if not isinstance(value, str) or "\n" in value or "\r" in value or "\x00" in value:
        fail(f"{key} must be a single-line string.")
    if not empty and value.strip() == "":
        fail(f"{key} is empty.")
    if len(value) > 8000:
        fail(f"{key} is too long.")
    return value


def _ident(data: dict, key: str, pattern: re.Pattern[str], fail) -> str:
    value = _text(data, key, fail)
    if not pattern.fullmatch(value):
        fail(f"{key} has the wrong id shape.")
    return value


def _decision_id(data: dict, key: str, fail) -> str:
    value = _text(data, key, fail)
    if not (DEC_ID.fullmatch(value) or ids.is_id(value, "decision")):
        fail(f"{key} has the wrong id shape.")
    return value


def _id_list(data: dict, key: str, pattern: re.Pattern[str], fail, *, empty: bool = False) -> list[str]:
    value = _require(data, key, fail)
    if not isinstance(value, list):
        fail(f"{key} must be a list.")
    if not value and not empty:
        fail(f"{key} is empty.")
    out = []
    for item in value:
        if not isinstance(item, str) or not pattern.fullmatch(item):
            fail(f"{key} has an id with the wrong shape.")
        out.append(item)
    return out


def _score(data: dict, key: str, fail) -> int:
    value = _require(data, key, fail)
    if type(value) is not int or value not in (1, 2, 3):
        fail(f"{key} must be 1, 2, or 3.")
    return value


def _rel_path(value: object, key: str, fail) -> str:
    if not isinstance(value, str) or not value or "\\" in value or value.startswith("/"):
        fail(f"{key} must be a relative path.")
    body = value[:-1] if value.endswith("/") else value
    parts = body.split("/")
    if not body or any(part in ("", ".", "..") for part in parts):
        fail(f"{key} must be a relative path.")
    return value


def _date(value: str, fail, key: str = "date") -> str:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        fail(f"{key} must be YYYY-MM-DD.")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        fail(f"{key} must be YYYY-MM-DD.")
    return value


def _note(data: dict, fail) -> dict:
    note = _text(data, "note", fail)
    if not NOTE_ID.fullmatch(note):
        fail("note must be a YYYY-MM-DD-slug id.")
    date = _date(_text(data, "date", fail), fail)
    if not note.startswith(date + "-"):
        fail("note id must start with its date.")
    kinds = _require(data, "kinds", fail)
    if not isinstance(kinds, list) or not kinds:
        fail("kinds must be a non-empty list.")
    if any(not isinstance(kind, str) or kind not in KINDS for kind in kinds) or len(set(kinds)) != len(kinds):
        fail("kinds must be mail, chat, meeting, session, document, or fact.")
    files = _require(data, "files", fail)
    if not isinstance(files, list) or any(not isinstance(name, str) or not FILE_NAME.fullmatch(name) for name in files):
        fail("files must be a list of file names.")
    if "from_sources" not in data:
        fail("missing data field from_sources.")
    source = data["from_sources"]
    if source is not None:
        source = _rel_path(source, "from_sources", fail)
    passages = _require(data, "passages", fail)
    if type(passages) is not int or passages < 0:
        fail("passages must be a count.")
    cleaned = {
        "note": note,
        "kinds": list(kinds),
        "date": date,
        "files": list(files),
        "from_sources": source,
        "passages": passages,
    }
    if "title" in data:
        cleaned["title"] = _text(data, "title", fail)
    if "added_by" in data:
        cleaned["added_by"] = _text(data, "added_by", fail)
    if "added" in data:
        cleaned["added"] = _date(_text(data, "added", fail), fail, key="added")
    if "passage_list" in data:
        cleaned["passage_list"] = _passages(data["passage_list"], fail)
        if passages != len(cleaned["passage_list"]):
            fail("passages count does not match passage_list.")
    if "know" in data:
        cleaned["know"] = _know(data["know"], cleaned.get("passage_list"), fail)
    if "vendor" in data:
        vendor = _text(data, "vendor", fail)
        if vendor not in VENDORS:
            fail("vendor must be cursor, claude, or codex.")
        cleaned["vendor"] = vendor
    if "captured_from" in data:
        captured = _text(data, "captured_from", fail)
        if captured not in CAPTURED:
            fail("captured_from must be live-context or file.")
        cleaned["captured_from"] = captured
    if "session_id" in data:
        cleaned["session_id"] = _text(data, "session_id", fail)
    if "quotes" in data:
        quotes = _text(data, "quotes", fail)
        if quotes not in QUOTE_STATE:
            fail("quotes must be checked or unchecked.")
        cleaned["quotes"] = quotes
    if "redactions" in data:
        redactions = data["redactions"]
        if (
            not isinstance(redactions, list)
            or any(item not in REDACTION_KINDS for item in redactions)
            or len(set(redactions)) != len(redactions)
        ):
            fail("redactions must be access-key, private-key, secret, or token.")
        cleaned["redactions"] = list(redactions)
    if "design" in data:
        if not ids.is_id(data["design"], "design"):
            fail("design must be a design id like design_<ULID>.")
        cleaned["design"] = data["design"]
    _read_commit(data, cleaned, fail)
    if "located" in data:
        cleaned["located"] = _located(data["located"], cleaned.get("passage_list"), fail)
    _copies_changed(data, cleaned["files"], cleaned, fail)
    return _order(cleaned, NOTE_KEYS)


LOCATED_COMMIT = re.compile(r"^[0-9a-f]{40}$")
LOCATED_REPO = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# A stored copy sits flat in its note folder (2.0.0-alpha.25): <content root>/sot/<note id>/<file name>, never
# the note itself and never under an originals/ folder.
LOCATED_COPY = re.compile(rf"^{re.escape(SOT_DIR)}/\d{{4}}-\d{{2}}-\d{{2}}-[a-z0-9]+(?:-[a-z0-9]+)*/(?!note\.md$)[^/]+$")


def _located(value: object, passages: list[dict] | None, fail) -> dict:
    """Where each passage points (2.0.0-alpha.19), by passage id: a cited passage's repo (an entry of
    the client repo record) and the commit read, or a stored document's copy and its lines. A note field, not a passage
    field, so an alpha.18 reader drops it with its warning and reads the rest of the line."""
    if not isinstance(value, dict) or not value:
        fail("located must map passage ids to where they point.")
    known = {item["id"]: item for item in passages or []}
    out = {}
    for pid in sorted(value):
        where = value[pid]
        if pid not in known:
            fail(f"located names {pid}, which is not in the passage list.")
        if not isinstance(where, dict) or not where or set(where) - {"repo", "commit", "copy", "lines"}:
            fail("a located entry holds repo and commit, or copy and lines.")
        if "repo" in where:
            if set(where) - {"repo", "commit"} or not known[pid].get("path"):
                fail("a located repo belongs to a passage with a path, with an optional commit.")
            if not isinstance(where["repo"], str) or not LOCATED_REPO.fullmatch(where["repo"]):
                fail(f"a located repo is a repo name from {PROJECT_DIR}/repos.json.")
            if "commit" in where and (not isinstance(where["commit"], str)
                                      or not LOCATED_COMMIT.fullmatch(where["commit"])):
                fail("a located commit is 40 hex characters.")
        else:
            if set(where) - {"copy", "lines"} or "copy" not in where:
                fail("a located copy names the stored copy, with optional lines.")
            if not isinstance(where["copy"], str) or not LOCATED_COPY.fullmatch(where["copy"]):
                fail(f"a located copy is {SOT_DIR}/<note id>/<file name>.")
            if "lines" in where and (not isinstance(where["lines"], str) or not LINE_SPAN.fullmatch(where["lines"])):
                fail("passage lines must look like L40-L42.")
        out[pid] = dict(sorted(where.items()))
    return out


def _copies_changed(data: dict, files: list[str], cleaned: dict, fail) -> None:
    """Each stored copy that is not the untouched original (2.0.0-alpha.49): ``file`` (one of ``files``), then
    ``redacted`` (kinds), ``in_source`` (places the source blacked out) and ``left_out`` (each part with why)."""
    if "copies_changed" not in data:
        return
    value = data["copies_changed"]
    message = ("copies_changed lists stored copies, each once: file, then redacted kinds, in_source places, or "
               "left_out parts with why.")
    if not isinstance(value, list) or not value:
        fail(message)
    out, seen = [], set()
    for row in value:
        if (not isinstance(row, dict) or set(row) - {"file", "redacted", "in_source", "left_out"}
                or row.get("file") not in files or row["file"] in seen or len(row) < 2):
            fail(message)
        seen.add(row["file"])
        item = {"file": row["file"]}
        if "redacted" in row:
            kinds = row["redacted"]
            if (not isinstance(kinds, list) or not kinds or len(set(kinds)) != len(kinds)
                    or any(kind not in COPY_REDACTION_KINDS for kind in kinds)):
                fail("copies_changed redacted kinds are " + ", ".join(COPY_REDACTION_KINDS) + ".")
            item["redacted"] = list(kinds)
        if "in_source" in row:
            if type(row["in_source"]) is not int or row["in_source"] < 1:
                fail("copies_changed in_source is a count of places.")
            item["in_source"] = row["in_source"]
        if "left_out" in row:
            parts = row["left_out"]
            if (not isinstance(parts, list) or not parts
                    or any(not isinstance(part, dict) or set(part) != {"part", "why"}
                           or any(not isinstance(part[key], str) or not part[key].strip() or "\n" in part[key]
                                  for key in ("part", "why")) for part in parts)):
                fail("copies_changed left_out lists each part with why, one line each.")
            item["left_out"] = [{"part": part["part"], "why": part["why"]} for part in parts]
        out.append(item)
    cleaned["copies_changed"] = out


def _read_commit(data: dict, cleaned: dict, fail) -> None:
    if "read_commit" in data:
        value = data["read_commit"]
        if not isinstance(value, str) or not event_types.COMMIT.fullmatch(value):
            fail("read_commit must be a commit hash.")
        cleaned["read_commit"] = value


def _extended(data: dict, fail) -> dict:
    note = _text(data, "note", fail)
    if not NOTE_ID.fullmatch(note):
        fail("note must be a YYYY-MM-DD-slug id.")
    passages = _passages(data.get("passage_list"), fail) if "passage_list" in data else None
    if passages is None:
        fail("missing data field passage_list.")
    count = _require(data, "passages", fail)
    if type(count) is not int or count != len(passages):
        fail("passages count does not match passage_list.")
    cleaned: dict = {"note": note, "passages": count, "passage_list": passages}
    if "files" in data:
        files = data["files"]
        if not isinstance(files, list) or any(not isinstance(name, str) or not FILE_NAME.fullmatch(name) for name in files):
            fail("files must be a list of file names.")
        cleaned["files"] = list(files)
    if "know" in data:
        cleaned["know"] = _know(data["know"], None, fail)
    if "design" in data:
        if not ids.is_id(data["design"], "design"):
            fail("design must be a design id like design_<ULID>.")
        cleaned["design"] = data["design"]
    _read_commit(data, cleaned, fail)
    if "know_replaced" in data:
        value = data["know_replaced"]
        if (not isinstance(value, list) or not value or len(set(value)) != len(value)
                or any(not isinstance(item, str) or not item.strip() or "\n" in item or "\r" in item for item in value)):
            fail("know_replaced must list the headings of earlier know blocks, each once.")
        cleaned["know_replaced"] = list(value)
    if "located" in data:
        # Passages already in the note, now found in a copy stored later: copy and lines only.
        value = data["located"]
        if not isinstance(value, dict) or not value or any(not isinstance(pid, str) or not PASSAGE_ID.fullmatch(pid)
                                                           for pid in value):
            fail("located must map passage ids to where they point.")
        if any(not isinstance(where, dict) or "copy" not in where for where in value.values()):
            fail("located on note.extended names a stored copy and lines.")
        cleaned["located"] = _located(value, [{"id": pid} for pid in value], fail)
    _copies_changed(data, cleaned.get("files") or [], cleaned, fail)
    return _order(cleaned, DATA_KEYS["note.extended"])


def _note_read(data: dict, fail) -> dict:
    return _order(
        {
            "note": _ident(data, "note", NOTE_ID, fail),
            "spec": _ident(data, "spec", SPEC_SLUG, fail),
        },
        DATA_KEYS["note.read"],
    )


def _answer_matched(data: dict, fail) -> dict:
    """A passage answers an open question; the question stays open.

    Since 2.0.0-alpha.11 ``question`` is a question id (``question_<ULID>``)
    and ``spec`` may be left out. The older form, with the question's text and
    the spec slug, still loads.
    """
    if ids.is_id(data.get("question"), "question"):
        cleaned = {
            "note": _ident(data, "note", NOTE_ID, fail),
            "passage": _ident(data, "passage", PASSAGE_ID, fail),
            "question": data["question"],
        }
        if "spec" in data:
            cleaned["spec"] = _ident(data, "spec", SPEC_SLUG, fail)
        return _order(cleaned, DATA_KEYS["answer.matched"])
    return _order(
        {
            "note": _ident(data, "note", NOTE_ID, fail),
            "passage": _ident(data, "passage", PASSAGE_ID, fail),
            "spec": _ident(data, "spec", SPEC_SLUG, fail),
            "question": _text(data, "question", fail),
        },
        DATA_KEYS["answer.matched"],
    )


def _passages(value: object, fail) -> list[dict]:
    if not isinstance(value, list):
        fail("passage_list must be a list.")
    seen = set()
    out = []
    for item in value:
        if not isinstance(item, dict):
            fail("a passage must be an object.")
        extra = set(item) - set(PASSAGE_KEYS)
        if extra or "id" not in item or "quote" not in item:
            fail("a passage needs an id and a quote.")
        pid = item["id"]
        if not isinstance(pid, str) or not PASSAGE_ID.fullmatch(pid):
            fail("a passage id must look like p-001.")
        if pid in seen:
            fail(f"passage {pid} is repeated.")
        seen.add(pid)
        quote = item["quote"]
        # Name the real problem (2.0.0-alpha.19), as add-to-sot and the starter do.
        if not isinstance(quote, str) or quote.strip() == "":
            fail(f"the quote of passage {pid} is empty.")
        if "\n" in quote or "\r" in quote:
            fail(f"the quote of passage {pid} has a line break.")
        cleaned = {"id": pid, "quote": quote}
        if "path" in item:
            cleaned["path"] = _rel_path(item["path"], "path", fail)
            if "lines" in item:
                if not isinstance(item["lines"], str) or not LINE_SPAN.fullmatch(item["lines"]):
                    fail("passage lines must look like L40-L42.")
                cleaned["lines"] = item["lines"]
        else:
            if "lines" in item:
                fail("passage lines need a path.")
            if "kind" not in item or "who" not in item:
                fail("a passage needs a path, or a kind and a speaker.")
            if item["kind"] not in KINDS:
                fail("a passage kind is not a source kind.")
            who = item["who"]
            if not isinstance(who, str) or who.strip() == "" or "\n" in who:
                fail("a passage speaker must be a single line.")
            cleaned["kind"] = item["kind"]
            cleaned["who"] = who
        if "when" in item:
            problem = passage_when_problem(item["when"])
            if problem:
                fail(problem)
            cleaned["when"] = item["when"]
        if "label" in item:
            if item["label"] not in LABELS:
                fail("a passage label must be finding, answer, decision, open, or todo.")
            cleaned["label"] = item["label"]
        if "verified" in item:
            if type(item["verified"]) is not bool:
                fail("verified must be true or false.")
            cleaned["verified"] = item["verified"]
        if "weak" in item:
            if item["weak"] is not None and item["weak"] not in WEAK:
                fail("weak must be verbal, unmerged, ai-summary, inferred, or null.")
            cleaned["weak"] = item["weak"]
        if "answers" in item:
            answers = item["answers"]
            if not isinstance(answers, str) or answers.strip() == "" or "\n" in answers or "\r" in answers:
                fail("answers must be a single line.")
            cleaned["answers"] = answers
        out.append(_order(cleaned, PASSAGE_KEYS))
    return out


def _know(value: object, passages: list[dict] | None, fail) -> list[dict]:
    if not isinstance(value, list):
        fail("know must be a list.")
    known = {item["id"] for item in passages} if passages is not None else None
    out = []
    for block in value:
        if not isinstance(block, dict):
            fail("a know-about block must be an object.")
        extra = set(block) - set(KNOW_KEYS)
        if extra or any(key not in block for key in ("heading", "body", "cites")):
            fail("a know-about block needs a heading, a body, and cites.")
        heading = block["heading"]
        body = block["body"]
        cites = block["cites"]
        if not isinstance(heading, str) or heading.strip() == "":
            fail("a know-about block has no heading (it needs heading and body).")
        if "\n" in heading or "\r" in heading:
            fail("a know-about heading has a line break.")
        if not isinstance(body, str):
            fail("a know-about block has no body (it needs heading and body).")
        if "\n" in body or "\r" in body:
            fail("a know-about body has a line break.")
        if not isinstance(cites, list) or any(not isinstance(cite, str) or not PASSAGE_ID.fullmatch(cite) for cite in cites):
            fail("know-about cites must be passage ids.")
        if known is not None and any(cite not in known for cite in cites):
            fail("a know-about cite is not in the passage list.")
        inferred = block.get("inferred")
        if inferred is None:
            inferred = not cites
        if type(inferred) is not bool:
            fail("inferred must be true or false.")
        if not cites and not inferred:
            fail("a know-about answer with no cite is inferred.")
        if cites and inferred:
            fail("a know-about answer with cites is not inferred.")
        out.append(_order({"heading": heading, "body": body, "cites": list(cites), "inferred": inferred}, KNOW_KEYS))
    return out


def _fact(data: dict, fail) -> dict:
    weak = data.get("weak", None)
    if "weak" not in data:
        fail("missing data field weak.")
    if weak is not None and weak not in WEAK:
        fail("weak must be verbal, unmerged, ai-summary, inferred, or null.")
    return _order(
        {
            "fact": _ident(data, "fact", FACT_ID, fail),
            "note": _ident(data, "note", NOTE_ID, fail),
            "passage": _ident(data, "passage", PASSAGE_ID, fail),
            "quote": _text(data, "quote", fail),
            "weak": weak,
        },
        DATA_KEYS["fact.cited"],
    )


def _gap(data: dict, fail) -> dict:
    kind = _text(data, "kind", fail)
    if kind not in GAP_KINDS:
        fail("gap kind must be silent, conflicting, or vague.")
    holds = _require(data, "holds", fail)
    if not isinstance(holds, list) or any(not isinstance(item, str) or not re.fullmatch(r"T\d+", item) for item in holds):
        fail("holds must be a list of task ids like T12.")
    return _order(
        {
            "gap": _ident(data, "gap", GAP_ID, fail),
            "spec": _ident(data, "spec", SPEC_SLUG, fail),
            "kind": kind,
            "facts": _id_list(data, "facts", FACT_ID, fail),
            "impact": _score(data, "impact", fail),
            "uncertainty": _score(data, "uncertainty", fail),
            "holds": list(holds),
        },
        DATA_KEYS["gap.found"],
    )


def _options(value: object, fail) -> tuple[list[dict], list[str]]:
    if not isinstance(value, list) or not 2 <= len(value) <= 4:
        fail("a card needs 2 to 4 options.")
    words = []
    out = []
    for item in value:
        if not isinstance(item, dict) or set(item) != set(OPTION_KEYS):
            fail("an option needs a word, an impact, and an undo.")
        word = item["word"]
        if not isinstance(word, str) or not HYPHEN_WORD.fullmatch(word):
            fail("an option word is hyphen-only.")
        impact = item["impact"]
        undo = item["undo"]
        if not isinstance(impact, str) or impact.strip() == "" or "\n" in impact:
            fail("an option impact must be a single line.")
        if not isinstance(undo, str) or undo.strip() == "" or "\n" in undo:
            fail("an option undo must be a single line.")
        words.append(word)
        out.append(_order({"word": word, "impact": impact, "undo": undo}, OPTION_KEYS))
    if len(set(words)) != len(words):
        fail("option words must be distinct.")
    return out, words


def _card(data: dict, fail) -> dict:
    for key in ("card", "gap", "question", "options", "recommended"):
        if key not in data:
            fail(f"missing data field {key}.")
    options, words = _options(data["options"], fail)
    recommended = data["recommended"]
    cleaned = {
        "card": _ident(data, "card", CARD_ID, fail),
        "gap": _ident(data, "gap", GAP_ID, fail),
        "question": _text(data, "question", fail),
        "options": options,
        "recommended": None,
    }
    if recommended is None:
        if "missing_fact" not in data:
            fail("a card with no recommendation names the missing fact.")
        cleaned["missing_fact"] = _text(data, "missing_fact", fail)
        if "facts" in data:
            fail("a card with no recommendation has no backing facts.")
    else:
        if not isinstance(recommended, str) or recommended not in words:
            fail("recommended must be one of the option words.")
        if "missing_fact" in data:
            fail("a recommendation does not also name a missing fact.")
        cleaned["recommended"] = recommended
        cleaned["facts"] = _id_list(data, "facts", FACT_ID, fail)
    return _order(cleaned, DATA_KEYS["card.asked"])


def _decision(data: dict, fail) -> dict:
    chosen = _text(data, "chosen", fail)
    if not HYPHEN_WORD.fullmatch(chosen):
        fail("chosen must be a hyphen-only word.")
    over = _require(data, "over", fail)
    if not isinstance(over, list) or any(not isinstance(word, str) or not HYPHEN_WORD.fullmatch(word) for word in over):
        fail("over must be a list of hyphen-only words.")
    affects = _require(data, "affects", fail)
    if not isinstance(affects, list) or not affects:
        fail("affects must be a non-empty list.")
    for item in affects:
        if not isinstance(item, str) or not (ITEM_ID.fullmatch(item) or re.fullmatch(r"T\d+", item)):
            fail("affects entries must be item ids or task ids.")
    return _order(
        {
            "decision": _ident(data, "decision", DEC_ID, fail),
            "card": _ident(data, "card", CARD_ID, fail),
            "chosen": chosen,
            "over": list(over),
            "accepting": _text(data, "accepting", fail),
            "facts": _id_list(data, "facts", FACT_ID, fail),
            "affects": list(affects),
            "check": _text(data, "check", fail),
        },
        DATA_KEYS["decision.recorded"],
    )


def _assumption(data: dict, fail) -> dict:
    return _order(
        {
            "assumption": _ident(data, "assumption", ASM_ID, fail),
            "gap": _ident(data, "gap", GAP_ID, fail),
            "text": _text(data, "text", fail),
            "owner": _text(data, "owner", fail),
            "confirms_if": _text(data, "confirms_if", fail),
            "breaks_if": _text(data, "breaks_if", fail),
        },
        DATA_KEYS["assumption.recorded"],
    )


def _closed_assumption(data: dict, fail) -> dict:
    by = _text(data, "by", fail)
    if not (FACT_ID.fullmatch(by) or DEC_ID.fullmatch(by)):
        fail("assumption.closed by must be a fact or decision id.")
    return _order(
        {"assumption": _ident(data, "assumption", ASM_ID, fail), "by": by},
        DATA_KEYS["assumption.closed"],
    )


def _item_linked(data: dict, fail) -> dict:
    origin = _text(data, "origin", fail)
    refs = _require(data, "refs", fail)
    problem = origin_problem(origin, refs)
    if problem:
        fail(problem + ".")
    file_name = _text(data, "file", fail)
    if file_name not in SPEC_FILES:
        fail("file must be spec.md, plan.md, or tasks.md.")
    return _order(
        {
            "item": _ident(data, "item", ITEM_ID, fail),
            "spec": _ident(data, "spec", SPEC_SLUG, fail),
            "file": file_name,
            "section": _text(data, "section", fail),
            "text": _text(data, "text", fail),
            "origin": origin,
            "refs": list(refs),
        },
        DATA_KEYS["item.linked"],
    )


def _one_kind(refs: list, fail) -> None:
    kinds = []
    for ref in refs:
        if not isinstance(ref, str):
            fail("a ref must be a string.")
        if FACT_ID.fullmatch(ref):
            kinds.append("src")
        elif DEC_ID.fullmatch(ref):
            kinds.append("dec")
        elif ASM_ID.fullmatch(ref):
            kinds.append("asm")
        else:
            fail(f"ref {ref} is not an origin id.")
    if len(set(kinds)) != 1:
        fail("an item must have exactly one origin kind.")


def _item_updated(data: dict, fail) -> dict:
    refs = _require(data, "refs", fail)
    if not isinstance(refs, list) or not refs:
        fail("an item needs at least one ref.")
    _one_kind(refs, fail)
    return _order(
        {
            "item": _ident(data, "item", ITEM_ID, fail),
            "text": _text(data, "text", fail),
            "refs": list(refs),
        },
        DATA_KEYS["item.updated"],
    )


def _run(data: dict, fail) -> dict:
    left = _require(data, "left", fail)
    if not isinstance(left, list) or any(not isinstance(item, str) or not CARD_ID.fullmatch(item) for item in left):
        fail("left must be a list of card ids.")
    return _order({"step": _text(data, "step", fail), "left": list(left)}, ("step", "left"))
