"""The checks each task needs (C071), run by ``plan write`` on the cut before the recap card.

A task names its verify kinds in ``checks`` (words from ``event_types.CHECKS``) and, when it needs them, its named
checks in ``verify_note``: one line, items split by ``;``, each item ``<kind>: <named check>``. A kind is one check
or many, never one test per kind, so a kind needs no item and may have several.

- Always available: ``unit``, ``system``, ``browser``, and ``integration`` only when an edge exists: a task with
  ``integration`` names the two parts that meet in ``edge``.
- Only when needed: ``contract`` (an item naming the shared API or message shape), ``load`` or ``speed`` (an item
  that quotes a limit the spec states, word for word), ``accessibility`` (with a ``browser`` check), ``ui`` (an item
  naming the screen's check in its own words), ``golden`` or ``property`` (a task with ``algorithm``).
- Smoke after deploy, chaos and fuzzing for its own sake stay out: they are no kind, and a label or an item that
  plans one is refused. A property check for an algorithm stays.
"""

from __future__ import annotations

import re

from crav1_2.errors import EngineError
from crav1_2.event_types import CHECKS

# The verify kinds: what proves a task. lint and typecheck are the linter's; manual and host-setup make the kind.
ALWAYS = ("unit", "system", "browser", "integration")
WHEN_NEEDED = ("contract", "load", "speed", "accessibility", "ui", "golden", "property")
LIMIT_KINDS = ("load", "speed")
ALGORITHM_KINDS = ("golden", "property")
NAMED_KINDS = ("contract", "ui")
NOTE_CAP = 600
STAY_OUT = re.compile(r"\b(?:smoke|chaos|fuzz(?:es|ed|ing|er)?)\b", re.I)
_ITEM = re.compile(r"^(?P<kind>[a-z][a-z-]*)\s*(?::|—|–)\s*(?P<check>\S.*)$")
_QUOTE = re.compile(r'"([^"]+)"|`([^`]+)`|“([^”]+)”')
EXTRA_KEYS = ("edge", "algorithm")


def note_items(note: str | None) -> list[str]:
    """The ``;`` items of a verify note, each trimmed, empty ones dropped."""
    return [" ".join(item.split()) for item in (note or "").split(";") if item.strip()]


def item_kind(item: str) -> str | None:
    """The kind an item names first (``unit: ...``), when it is a checks word."""
    found = _ITEM.match(item)
    return found.group("kind") if found and found.group("kind") in CHECKS else None


def kind_items(items: list[str], kind: str) -> list[str]:
    return [item for item in items if item_kind(item) == kind]


def quotes(text: str) -> list[str]:
    return [" ".join(next(part for part in found.groups() if part).split()) for found in _QUOTE.finditer(text)]


def check_note(value: object, name: str) -> str | None:
    """A verify note: one line of at most ``NOTE_CAP`` characters, or nothing."""
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or len(value) > NOTE_CAP \
            or "<!--" in value:
        raise EngineError(f"Refused: verify_note of {name} is one line of at most {NOTE_CAP} characters, its "
                          "named checks split by ;.")
    return " ".join(value.split())


def check_extra(row: dict, key: str, name: str) -> str | None:
    value = row.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or len(value) > 300:
        raise EngineError(f"Refused: {key} of {name} is one line of at most 300 characters.")
    return " ".join(value.split())


def check_task(name: str, label: str, checks: list[str], note: str | None, extras: dict, spec_text: str) -> None:
    """The kind rules for one task of the cut. Refuses the first rule it breaks, by name."""
    items = note_items(note)
    for text in [label, *items]:
        if STAY_OUT.search(text):
            raise EngineError(f"Refused: {name} plans a smoke, chaos or fuzz check ({text}). Smoke after deploy, "
                              "chaos and fuzzing for its own sake stay out of a plan; a property check for an "
                              "algorithm stays (checks property, with algorithm).")
    for item in items:
        kind = item_kind(item)
        if kind and kind not in checks:
            raise EngineError(f"Refused: {name} names a {kind} check in verify_note ({item}) but has no {kind} in "
                              "checks.")
    if "integration" in checks and not extras.get("edge"):
        raise EngineError(f"Refused: {name} has an integration check but no edge. An integration check is only for "
                          "the boundary where two parts meet: name them in edge, or use unit or system.")
    flat = " ".join((spec_text or "").split())
    for kind in LIMIT_KINDS:
        if kind not in checks:
            continue
        quoted = [quote for item in kind_items(items, kind) for quote in quotes(item)]
        if not any(quote and quote in flat for quote in quoted):
            raise EngineError(f"Refused: {name} has a {kind} check with no limit the spec states. A {kind} check "
                              f"quotes the spec's own limit in its item, as in {kind}: \"<the spec's words>\"; the "
                              "plan never invents a performance goal.")
    if "accessibility" in checks and "browser" not in checks:
        raise EngineError(f"Refused: {name} has an accessibility check with no browser check; accessibility is "
                          "named with the browser check of someone using the screen.")
    for kind in ALGORITHM_KINDS:
        if kind in checks and not extras.get("algorithm"):
            raise EngineError(f"Refused: {name} has a {kind} check but no algorithm. golden and property are for an "
                              "algorithm the spec states: name it in algorithm.")
    for kind in NAMED_KINDS:
        if kind in checks and not kind_items(items, kind):
            what = "the published API or message shape the two parts share" if kind == "contract" else \
                "the screen's check in its own words"
            raise EngineError(f"Refused: {name} has a {kind} check with no {kind} item in verify_note; name {what}, "
                              f"as in {kind}: <the check>.")


__all__ = ["ALWAYS", "WHEN_NEEDED", "check_note", "check_task", "item_kind", "note_items", "quotes"]
