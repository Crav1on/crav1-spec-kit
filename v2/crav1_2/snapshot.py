"""Snapshot cache and the readable log (2.0.0-alpha.11).

The events log is never rewritten. To keep reads fast, the engine keeps a
cache next to it, ``snapshot.json`` in the project folder: the folded state ``upto`` one
event id, plus how many bytes of the log it covers and their hash. The cache
is gitignored (the project folder's ``.gitignore``), never committed, and rebuildable:
delete it and the next write folds the whole log again. Output never depends
on it.

A read uses the cache when the log still starts with the bytes it covers and
every newer line chains on from ``upto`` (the usual case: lines appended
here). Anything else (a union merge put lines in the middle, a line repeats,
the engine changed) folds the whole log. Reads never write the cache; the
append funnel and ``rebuild-views`` refresh it.

``python -m crav1_2 log`` prints the log for people: true order (the after
chain), repeated lines skipped, local times.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.events import canonical, load_jsonl
from crav1_2.fold import _dedup, fold_marked, fold_more
from crav1_2.ids import handle
from crav1_2.order import true_order
from crav1_2.paths import PROJECT_DIR, guarded_write, locate
from crav1_2.schema import parse_at
from crav1_2.version import ENGINE

SNAPSHOT = f"{PROJECT_DIR}/snapshot.json"
IGNORE = f"{PROJECT_DIR}/.gitignore"
# The snapshot cache and the personal events log (2.0.0-alpha.12) are never committed; nor (2.0.0-alpha.26) the
# personal settings, the personal todos and the generated glossary list.
IGNORE_TEXT = b"snapshot.json\nevents.local.jsonl\nsettings.local.json\ntodos.local.jsonl\nglossary-list.md\n"
# Older engines' texts: an existing file with one of these is brought up to IGNORE_TEXT.
OLD_IGNORE_TEXTS = (b"snapshot.json\n", b"snapshot.json\nevents.local.jsonl\n")


def ensure_ignore(repo: Path) -> bool:
    """Write the project folder's .gitignore when it is missing or is an older engine's text. True when written."""
    path = repo / IGNORE
    if path.exists() and path.read_bytes() not in OLD_IGNORE_TEXTS:
        return False
    guarded_write(repo, IGNORE, IGNORE_TEXT)
    return True
EVENTS = f"{PROJECT_DIR}/events.jsonl"
LOCAL = f"{PROJECT_DIR}/events.local.jsonl"


def _log_bytes(repo: Path) -> bytes:
    path = repo / EVENTS
    if not path.exists():
        return b""
    locate(repo, EVENTS)
    return path.read_bytes()


def _read_cache(repo: Path) -> dict | None:
    path = repo / SNAPSHOT
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    keys = ("engine", "upto", "bytes", "sha256", "order", "moved", "state")
    if not isinstance(cache, dict) or any(key not in cache for key in keys) or cache["engine"] != ENGINE:
        return None
    return cache


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _local_bytes(repo: Path) -> bytes:
    path = repo / LOCAL
    if not path.is_file():
        return b""
    locate(repo, LOCAL)
    return path.read_bytes()


def _compute(repo: Path) -> tuple[dict, dict]:
    """The state, and the cache payload that matches it.

    The personal log (2.0.0-alpha.12) folds with the main log. When it has
    lines, the whole of both is folded; the cache records its hash so a
    changed personal log never reuses a stale state.
    """
    data = _log_bytes(repo)
    local = _local_bytes(repo)
    if local.strip():
        events = load_jsonl(data.decode("utf-8")) if data else []
        events += load_jsonl(local.decode("utf-8"))
        state, moved, order = fold_marked(events)
        return state, _payload(data, order, moved, state, local)
    cache = _read_cache(repo)
    if cache is not None and cache.get("local_sha") not in (None, _sha(b"")):
        cache = None
    if cache is not None and isinstance(cache["bytes"], int) and 0 <= cache["bytes"] <= len(data):
        head = data[: cache["bytes"]]
        if _sha(head) == cache["sha256"]:
            tail = data[cache["bytes"]:]
            events = load_jsonl(tail.decode("utf-8")) if tail.strip() else []
            if _chains_on(events, cache):
                order = cache["order"] + [event["id"] for event in events]
                moved = dict(cache["moved"])
                state = fold_more(cache["state"], moved, len(cache["order"]), events) if events else cache["state"]
                return state, _payload(data, order, moved, state)
    events = load_jsonl(data.decode("utf-8")) if data else []
    state, moved, order = fold_marked(events)
    return state, _payload(data, order, moved, state)


def _chains_on(events: list[dict], cache: dict) -> bool:
    """True when the new lines follow ``upto`` one after another and repeat no id."""
    known = set(cache["order"])
    last = cache["upto"]
    for event in events:
        if event["id"] in known or event.get("after") != last:
            return False
        known.add(event["id"])
        last = event["id"]
    return True


def _payload(data: bytes, order: list[str], moved: dict, state: dict, local: bytes = b"") -> dict:
    return {
        "local_sha": _sha(local),
        "engine": ENGINE,
        "upto": order[-1] if order else None,
        "bytes": len(data),
        "sha256": _sha(data),
        "order": order,
        "moved": moved,
        "state": state,
    }


def load_state(repo: Path) -> dict:
    """The folded state, from the cache when it still holds. Writes nothing."""
    state, _payload_unused = _compute(repo)
    # The same JSON shapes either way: a cached state was read from JSON.
    return json.loads(json.dumps(state, ensure_ascii=False))


def refresh(repo: Path) -> None:
    """Bring the cache up to the log. Called by writers only; a cache problem never stops a write."""
    try:
        _state, payload = _compute(repo)
        ensure_ignore(repo)
        guarded_write(repo, SNAPSHOT, json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    except (EngineError, OSError, ValueError):
        return


def log_text(repo: Path) -> str:
    """The log for people: true order, repeated lines skipped, local times."""
    data = _log_bytes(repo)
    events = load_jsonl(data.decode("utf-8")) if data else []
    unique, _dropped, _clashes = _dedup(events)
    repeats = len(events) - len({canonical(event) for event in events})
    ordered = true_order(unique)
    if not ordered:
        return "The events log is empty.\n"
    rows = [f"Events log in true order: {len(ordered)} events" + (f", {repeats} repeated lines skipped." if repeats else ".")]
    for event in ordered:
        when = parse_at(event["at"]).astimezone().strftime("%Y-%m-%d %H:%M %z")
        who = event["by"] + (f" for {event['for']}" if event.get("for") else "")
        rows.append(f"- {when}  {event['type']}  {_summary(event['data'])}  ({who})")
    return "\n".join(rows) + "\n"


def _summary(data: dict) -> str:
    parts = []
    for key, value in data.items():
        if isinstance(value, list):
            shown = ",".join(_short(item) for item in value) if all(isinstance(item, str) for item in value) else f"{len(value)} items"
        elif isinstance(value, dict):
            shown = f"{len(value)} entries"
        else:
            shown = _short(value)
        parts.append(f"{key}={shown}")
    return " ".join(parts)


def _short(value: object) -> str:
    if not isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    text = handle(value)
    return text if len(text) <= 60 else text[:57] + "..."
