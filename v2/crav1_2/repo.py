"""Project commands: init, append, show-state, rebuild-views."""

from __future__ import annotations

from pathlib import Path

from crav1_2 import stamp
from crav1_2.errors import EngineError, SchemaError
from crav1_2.events import dump_event, load_jsonl
from crav1_2.fold import fold_events
from crav1_2.order import tip
from crav1_2.paths import GITATTRIBUTES, guarded_append, guarded_write, locate
from crav1_2.refs import names_for
from crav1_2.schema import utc_at, validate_event
from crav1_2.sessions import write_session
from crav1_2.version import ENGINE, SCHEMA
from crav1_2.views import view_files

EVENTS = ".crav1-2/events.jsonl"
ATTR = ".crav1-2/.gitattributes"
ENGINE_JSON = ".crav1-2/engine.json"


def require_init(repo: Path) -> None:
    if not (repo / ".crav1-2" / "engine.json").is_file():
        raise EngineError("Refused: run init first.")


def init_repo(repo: Path) -> dict:
    locate(repo, EVENTS)
    locate(repo, ATTR)
    locate(repo, ENGINE_JSON)
    # A stamp that cannot be read is refused before anything is written.
    existing = stamp.read(repo)
    events = repo / ".crav1-2" / "events.jsonl"
    events.parent.mkdir(parents=True, exist_ok=True)
    if not events.exists():
        events.write_bytes(b"")
    (repo / ".crav1-2" / "sessions").mkdir(parents=True, exist_ok=True)
    guarded_write(repo, ATTR, GITATTRIBUTES)
    if existing is None:
        guarded_write(repo, ENGINE_JSON, stamp.new_payload(repo))
    else:
        # Same rule as every writer: refresh a stale stamp, never downgrade.
        stamp.refresh(repo)
    return {"initialized": True, "engine": ENGINE, "schema": SCHEMA}


def read_events(repo: Path) -> list[dict]:
    path = repo / ".crav1-2" / "events.jsonl"
    if not path.exists():
        return []
    locate(repo, EVENTS)
    return load_jsonl(path.read_text(encoding="utf-8"))


def append_events(repo: Path, raw_events: list[dict]) -> dict:
    require_init(repo)
    if not raw_events:
        raise SchemaError("Refused: append needs at least one event.")
    normalized = [validate_event(event) for event in raw_events]
    for event in normalized:
        # Every appended line says its time in UTC with Z; views show local time.
        event["at"] = utc_at(event["at"])
    existing = read_events(repo)
    seen = {event["id"] for event in existing}
    # Each new line names the last event this writer saw; a batch chains on itself.
    last = tip(existing)
    for event in normalized:
        if event["id"] in seen:
            raise SchemaError(f"Refused: duplicate id {event['id']}.")
        seen.add(event["id"])
        event["after"] = last
        last = event["id"]
    blob = "".join(dump_event(event) + "\n" for event in normalized).encode("utf-8")
    # The write funnel refreshes a stale engine stamp; it never downgrades one.
    guarded_append(repo, EVENTS, blob)
    return {"appended": len(normalized)}


def show_state(repo: Path) -> dict:
    require_init(repo)
    return fold_events(read_events(repo))


def record_session(repo: Path, session_id: str, status: str) -> dict:
    require_init(repo)
    return write_session(repo, session_id, status)


def rebuild_views(repo: Path) -> dict:
    require_init(repo)
    state = show_state(repo)
    files = view_files(state, names_for(repo, state=state))
    for rel, text in files.items():
        guarded_write(repo, rel, text.encode("utf-8"))
    return {"wrote": list(files)}
