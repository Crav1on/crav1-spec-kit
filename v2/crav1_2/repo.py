"""Project commands: init, append, show-state, rebuild-views."""

from __future__ import annotations

import subprocess
from pathlib import Path

from crav1_2 import snapshot, stamp
from crav1_2.event_types import CREATES
from crav1_2.ids import handle, new_id
from crav1_2.schema import DATA_KEYS, WRITER_TEXT, WRITERS, now_utc
from crav1_2.ulid import is_ulid, ulid
from crav1_2.errors import EngineError, SchemaError
from crav1_2.events import dump_event, load_jsonl
from crav1_2.fold import fold_events
from crav1_2.order import tip
from crav1_2.generated import SOT_IGNORE, SOT_IGNORE_TEXT
from crav1_2.paths import PROJECT_DIR, GITATTRIBUTES, guarded_append, guarded_view_write, guarded_write, locate
from crav1_2.refs import names_for
from crav1_2.schema import utc_at, validate_event
from crav1_2.sessions import write_session
from crav1_2.version import ENGINE, SCHEMA
from crav1_2.views import view_files

EVENTS = f"{PROJECT_DIR}/events.jsonl"
ATTR = f"{PROJECT_DIR}/.gitattributes"
ENGINE_JSON = f"{PROJECT_DIR}/engine.json"


def require_init(repo: Path) -> None:
    if not (repo / PROJECT_DIR / "engine.json").is_file():
        raise EngineError("Refused: run init first.")


def init_repo(repo: Path) -> dict:
    locate(repo, EVENTS)
    locate(repo, ATTR)
    locate(repo, ENGINE_JSON)
    # A stamp that cannot be read is refused before anything is written.
    existing = stamp.read(repo)
    events = repo / PROJECT_DIR / "events.jsonl"
    events.parent.mkdir(parents=True, exist_ok=True)
    if not events.exists():
        events.write_bytes(b"")
    (repo / PROJECT_DIR / "sessions").mkdir(parents=True, exist_ok=True)
    guarded_write(repo, ATTR, GITATTRIBUTES)
    # The snapshot cache is rebuildable and never committed; nor is the personal log.
    snapshot.ensure_ignore(repo)
    if not (repo / SOT_IGNORE).exists():
        # The fast-churn views are rebuilt on every engine command and never committed (2.0.0-alpha.12).
        guarded_view_write(repo, SOT_IGNORE, SOT_IGNORE_TEXT)
    if existing is None:
        guarded_write(repo, ENGINE_JSON, stamp.new_payload(repo))
    else:
        # Same rule as every writer: refresh a stale stamp, never downgrade.
        stamp.refresh(repo)
    return {"initialized": True, "engine": ENGINE, "schema": SCHEMA}


def read_events(repo: Path) -> list[dict]:
    path = repo / PROJECT_DIR / "events.jsonl"
    if not path.exists():
        return []
    locate(repo, EVENTS)
    return load_jsonl(path.read_text(encoding="utf-8"))


LOCAL = f"{PROJECT_DIR}/events.local.jsonl"


def read_local_events(repo: Path) -> list[dict]:
    """Personal events (2.0.0-alpha.12): same line format, gitignored, folded with the main log."""
    path = repo / LOCAL
    if not path.is_file():
        return []
    locate(repo, LOCAL)
    return load_jsonl(path.read_text(encoding="utf-8"))


def read_all_events(repo: Path) -> list[dict]:
    """The main log and the personal log together, as the fold reads them."""
    return read_events(repo) + read_local_events(repo)


def append_events(repo: Path, raw_events: list[dict], *, local: bool = False) -> dict:
    """The one write path into the events log. Every engine writer comes through here.

    The engine fills ``after`` (the last event this writer saw), ``for`` (git
    ``user.name``), and turns ``at`` into UTC with Z. An event whose id is
    already in the log with the same type and data is a no-op; the same id
    with other content is refused. Nothing already in the file is rewritten.
    ``local`` appends to the personal log, which is gitignored (2.0.0-alpha.12).
    """
    require_init(repo)
    if not raw_events:
        raise SchemaError("Refused: append needs at least one event.")
    normalized = [validate_event(event) for event in raw_events]
    existing = read_all_events(repo)
    known = {event["id"]: event for event in existing}
    person = git_user(repo)
    # Each new line names the last event this writer saw; a batch chains on itself.
    last = tip(existing)
    fresh: list[dict] = []
    present: list[str] = []
    for event in normalized:
        prior = known.get(event["id"])
        if prior is not None:
            if prior["type"] == event["type"] and prior["data"] == event["data"]:
                present.append(event["id"])
                continue
            raise SchemaError(f"Refused: id {event['id']} is already used by a different event.")
        # Every appended line says its time in UTC with Z; views show local time.
        event["at"] = utc_at(event["at"])
        event["after"] = last
        event["for"] = person
        event = validate_event(event)
        known[event["id"]] = event
        fresh.append(event)
        last = event["id"]
    result: dict = {"appended": len(fresh)}
    if present:
        result["already_present"] = present
    if not fresh:
        return result
    blob = "".join(dump_event(event) + "\n" for event in fresh).encode("utf-8")
    # The write funnel refreshes a stale engine stamp; it never downgrades one.
    guarded_append(repo, LOCAL if local else EVENTS, blob)
    snapshot.refresh(repo)
    return result


def git_user(repo: Path) -> str | None:
    """The person an event is for: git ``user.name`` for this repo, or None when git has none."""
    try:
        out = subprocess.run(
            ["git", "config", "user.name"], cwd=repo, capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    name = out.stdout.strip() if out.returncode == 0 else ""
    if not name or "\n" in name or len(name) > 200:
        return None
    return name


def append_typed(repo: Path, kind: str, data: dict, by: str, event_id: str | None = None,
                 *, local: bool = False) -> dict:
    """``append <type> --field value ... --by <writer>``: one event, filled and checked by the engine.

    The item a creating type makes (``task`` on task.created, ``claim`` on
    claim.taken, ...) gets a new id when it is left out.
    """
    if by not in WRITERS:
        raise SchemaError(f"Refused: --by must be {WRITER_TEXT}.")
    if kind not in DATA_KEYS:
        raise SchemaError(f"Refused: unknown event type {kind}. Types: {', '.join(sorted(DATA_KEYS))}.")
    if event_id is not None and not is_ulid(event_id):
        raise SchemaError("Refused: --id must be a 26-character ULID.")
    data = dict(data)
    made = CREATES.get(kind)
    if made and made[0] not in data:
        data[made[0]] = new_id(made[1])
    event = {"v": SCHEMA, "id": event_id or ulid(), "at": now_utc(), "by": by, "type": kind, "data": data}
    result = append_events(repo, [event], local=local)
    out = {"appended": result["appended"], "id": event["id"], "type": kind}
    if made:
        out["item"] = data[made[0]]
    if result.get("already_present"):
        out["already_present"] = result["already_present"]
        out["text"] = f"Nothing appended: event {event['id']} is already in the log."
    else:
        subject = data.get(made[0]) if made else next(iter(data.values()), "")
        out["text"] = f"Appended {kind} for {handle(subject) if isinstance(subject, str) else subject}."
    return out


def show_state(repo: Path) -> dict:
    require_init(repo)
    # From the snapshot cache when it still holds; the same state either way.
    return snapshot.load_state(repo)


def record_session(repo: Path, session_id: str, status: str) -> dict:
    require_init(repo)
    return write_session(repo, session_id, status)


def rebuild_views(repo: Path) -> dict:
    require_init(repo)
    from crav1_2.view_run import views_on  # noqa: PLC0415  view_run reads this module lazily

    state = show_state(repo)
    from crav1_2.repos import for_views  # noqa: PLC0415  read once; citations become links (2.0.0-alpha.19)

    files = view_files(state, names_for(repo, state=state), views=views_on(repo), repos=for_views(repo))
    for rel, text in files.items():
        guarded_write(repo, rel, text.encode("utf-8"))
    if not (repo / SOT_IGNORE).exists():
        guarded_view_write(repo, SOT_IGNORE, SOT_IGNORE_TEXT)
    snapshot.refresh(repo)
    return {"wrote": list(files)}
