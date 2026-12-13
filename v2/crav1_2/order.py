"""True order of the events log (2.0.0-alpha.11).

Every event carries ``after``: the id of the last event its writer saw. The
true order follows that chain: an event always comes after the one it names.
Between events that did not see each other (two branches before a union
merge, or lines from before 2.0.0-alpha.11 with no ``after``), the order falls
back to (time in UTC, id). Clocks across machines are not trusted beyond that.

The order depends only on the set of events, never on file order, so a log
merged from two branches folds the same whichever branch's lines come first.
An ``after`` that names an id not in the log counts as no ``after``. A loop
(only possible by hand) is broken at its earliest (time, id).
"""

from __future__ import annotations

import heapq

from crav1_2.schema import parse_at


def _key(event: dict) -> tuple:
    return (parse_at(event["at"]), event["id"])


def true_order(events: list[dict]) -> list[dict]:
    """The events in chain order. Events with the same id must be deduplicated first."""
    by_id = {event["id"]: event for event in events}
    children: dict[str, list[dict]] = {}
    waiting: dict[str, int] = {}
    ready: list[tuple] = []
    for event in events:
        parent = event.get("after")
        if parent and parent in by_id and parent != event["id"]:
            children.setdefault(parent, []).append(event)
            waiting[event["id"]] = 1
        else:
            heapq.heappush(ready, (_key(event), event["id"]))
    out: list[dict] = []
    done: set[str] = set()
    while len(out) < len(by_id):
        if not ready:
            # A loop: release its earliest event.
            rest = min((_key(event), event["id"]) for eid, event in by_id.items() if eid not in done)
            waiting.pop(rest[1], None)
            heapq.heappush(ready, rest)
        _key_value, eid = heapq.heappop(ready)
        if eid in done:
            continue
        done.add(eid)
        out.append(by_id[eid])
        for child in children.get(eid, []):
            if child["id"] in done:
                continue
            waiting.pop(child["id"], None)
            heapq.heappush(ready, (_key(child), child["id"]))
    return out


def tip(events: list[dict]) -> str | None:
    """The id a new event names in ``after``: the last event in true order, or None for an empty log."""
    ordered = true_order(_unique(events))
    return ordered[-1]["id"] if ordered else None


def _unique(events: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for event in events:
        seen.setdefault(event["id"], event)
    return list(seen.values())
