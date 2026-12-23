"""Stable item ids (2.0.0-alpha.11).

Every item gets one id when it is created: a ULID with a kind prefix, such as
``task_01JA...`` or ``decision_01JA...``. Ids never count up (D-0005 on two
branches would clash under a union merge). Events link items only by id;
labels are plain fields that can change.

Views show a short handle instead of the full id: the kind letter and the last
four characters, for example ``D-1JA6``.

Alpha logs used counting ids (F-0001, G-0001, C-0001, D-0001, A-0001,
I-0001). ``legacy_ids`` maps each one to a new id once, on read: the ULID
time is the time of the event that created it and the rest comes from a hash
of the old id and that event's id, so every machine gets the same mapping and
the log is never rewritten.
"""

from __future__ import annotations

import hashlib
import re

from crav1_2.ulid import decode, encode, is_ulid, ulid

# Kind prefix and its handle letters.
KINDS = {
    "task": "T",
    "branch": "B",
    "pr": "PR",
    "slice": "S",
    "question": "Q",
    "claim": "CL",
    "todo": "TD",
    "design": "DS",
    "stage": "ST",
    "approval": "AP",
    "decision": "D",
    "fact": "F",
    "gap": "G",
    "card": "C",
    "assumption": "A",
    "item": "I",
    # A question a captured source asks of the user (2.0.0-alpha.29, asked.opened).
    "asked": "AQ",
    # A review run and one finding it recorded (2.0.0-alpha.33, review.ran and finding.recorded). F is a fact.
    "review": "RV",
    "finding": "FN",
    # A nominated item for the fix queue (2.0.0-alpha.37, nomination.recorded): a bug, change, finding, thread or
    # small fix. N alone is unused, but NM keeps it apart from the note ids.
    "nomination": "NM",
    # A test suggestion kept or dismissed (2.0.0-alpha.38, suggestion.recorded): suggest-tests, add-scenarios and
    # make-plan share it.
    "suggestion": "SG",
}
ITEM_ID = re.compile(r"^(" + "|".join(sorted(KINDS, key=len, reverse=True)) + r")_([0-7][0-9A-HJKMNP-TV-Z]{25})$")
# Counting ids from alpha logs, and the event type that created each one.
LEGACY = {
    "F": ("fact", "fact.cited", "fact"),
    "G": ("gap", "gap.found", "gap"),
    "C": ("card", "card.asked", "card"),
    "D": ("decision", "decision.recorded", "decision"),
    "A": ("assumption", "assumption.recorded", "assumption"),
    "I": ("item", "item.linked", "item"),
}
LEGACY_ID = re.compile(r"^([FGCDAI])-\d{4,}$")


def new_id(kind: str, now_ms: int | None = None) -> str:
    """A fresh id for one item of ``kind``."""
    if kind not in KINDS:
        raise ValueError(f"unknown item kind {kind}")
    return f"{kind}_{ulid(now_ms)}"


def kind_of(text: object) -> str | None:
    """The kind of a 2.0 id or a legacy counting id, or None."""
    if not isinstance(text, str):
        return None
    match = ITEM_ID.fullmatch(text)
    if match:
        return match.group(1)
    legacy = LEGACY_ID.fullmatch(text)
    if legacy:
        return LEGACY[legacy.group(1)][0]
    return None


def is_id(text: object, kind: str | None = None) -> bool:
    """True for a kind-prefixed ULID, of ``kind`` when given."""
    if not isinstance(text, str):
        return False
    match = ITEM_ID.fullmatch(text)
    if not match or not is_ulid(match.group(2)):
        return False
    return kind is None or match.group(1) == kind


def is_ref(text: object, kind: str | None = None) -> bool:
    """A 2.0 id, or a legacy counting id of the same kind."""
    if is_id(text, kind):
        return True
    return bool(isinstance(text, str) and LEGACY_ID.fullmatch(text) and (kind is None or kind_of(text) == kind))


def handle(text: str) -> str:
    """Short display handle: ``D-1JA6`` for a 2.0 id; a legacy id shows as itself."""
    match = ITEM_ID.fullmatch(text or "")
    if not match:
        return text
    return f"{KINDS[match.group(1)]}-{match.group(2)[-4:]}"


def legacy_new_id(old: str, event_id: str, at_ms: int) -> str:
    """The one mapping of a legacy counting id, from the event that created it."""
    kind = LEGACY[old[0]][0]
    digest = hashlib.sha256(f"{old}|{event_id}".encode("utf-8")).digest()
    return f"{kind}_{encode(at_ms, int.from_bytes(digest[:10], 'big'))}"


def legacy_ids(events: list[dict]) -> dict[str, str]:
    """Map every legacy counting id created in ``events`` to its 2.0 id.

    The first creating event in the given order wins, so a fold that passes
    events in true order gets the same mapping on every machine.
    """
    mapping: dict[str, str] = {}
    for event in events:
        for kind, creator, key in LEGACY.values():
            if event.get("type") != creator:
                continue
            old = (event.get("data") or {}).get(key)
            if not isinstance(old, str) or not LEGACY_ID.fullmatch(old) or old in mapping:
                continue
            event_id = event.get("id", "")
            at_ms = decode(event_id)[0] if is_ulid(event_id) else 0
            mapping[old] = legacy_new_id(old, event_id, at_ms)
    return mapping
