"""Read and write events.jsonl lines. Append-only; one JSON object per line."""

from __future__ import annotations

import json

from crav1_2.errors import SchemaError
from crav1_2.schema import DATA_KEYS, validate_event


def dump_event(event: dict) -> str:
    """One canonical line, UTF-8, keys in schema order, no ASCII escaping."""
    cleaned = validate_event(event)
    return json.dumps(cleaned, ensure_ascii=False, separators=(",", ":"))


def load_jsonl(text: str, *, strict: bool = False) -> list[dict]:
    """Every event in the text, in file order. Reading never changes the file.

    An unknown event type is skipped and an unknown field dropped, with one
    warning per run (``schema.skipped_warning``). ``strict`` refuses them
    instead: it is for input that is about to be appended.
    """
    if text.startswith("\ufeff"):
        raise SchemaError("Refused: events.jsonl must be UTF-8 without a BOM.")
    events = []
    skipped_after: dict[str, str | None] = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SchemaError(f"Refused: line {lineno}: not a JSON object ({exc.msg}).") from exc
        event = validate_event(raw, line=lineno, strict=strict)
        if event is None:
            # Keep the chain whole: an event that came after a skipped one comes after what that one followed.
            skipped_after[raw["id"]] = raw.get("after") if isinstance(raw.get("after"), str) else None
            continue
        events.append(event)
    if skipped_after:
        for event in events:
            hops = 0
            while event.get("after") in skipped_after and hops <= len(skipped_after):
                event["after"] = skipped_after[event["after"]]
                hops += 1
    return events


def canonical(event: dict) -> str:
    """Order-independent identity of one event, used to drop exact duplicates."""
    return json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def event_types() -> tuple[str, ...]:
    return tuple(DATA_KEYS)
