"""The starter's yes, all or nothing (2.0.0-alpha.19).

``stage`` builds everything the yes writes in memory and checks it: each note through the add-to-sot validation
and event builder, the stored copies and their result check, the decisions, questions, policy and starting
position, the client repo record, the starter's record, the IP lists and the views. The preview runs the same
``stage``, so it refuses with the yes's own message. Nothing touches the repo until every check passed.

``place`` then puts it in place, the event append last. If anything fails while placing, everything placed is
undone: files created are removed, files replaced get their bytes back, the project folder is restored, and the
log is truncated to its earlier length. The refusal says what was written, that it was undone, and the log's line
count before and after.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.paths import CONTENT_ROOT, EVENT_LOGS, PROJECT_DIR, REPOS_JSON, SOT_DIR, STAMP, guarded_write, locate
from crav1_2.repo import append_events

STEPS = ("init", "copies", "records", "settings", "views", "events")


def _fold(events: list[dict]) -> dict:
    from crav1_2.fold import fold_events  # noqa: PLC0415

    return fold_events(events)


def _existing(repo: Path) -> list[dict]:
    if not (repo / EVENT_LOGS[0]).is_file():
        return []
    from crav1_2.repo import read_events  # noqa: PLC0415

    return read_events(repo)


def stage(repo: Path, plan: dict, *, notes_text, update_text=None) -> dict:
    """Everything the yes writes, built and validated in memory. ``notes_text`` is the starter's own helper that
    turns a planned note into its payload and its originals (kept in starter_apply); ``update_text`` builds the
    addition to a note already in the log (2.0.0-alpha.20)."""
    from crav1_2.add_to_sot import build_note, next_run  # noqa: PLC0415
    from crav1_2.lint import lint_events  # noqa: PLC0415
    from crav1_2.schema import utc_at  # noqa: PLC0415
    from crav1_2.words import WORD_OF_KIND  # noqa: PLC0415  a note's kinds as add-to-sot capture words
    from crav1_2.starter_decisions import decision_events, event  # noqa: PLC0415
    from crav1_2.starter_items import Hidden  # noqa: PLC0415
    from crav1_2.ids import new_id  # noqa: PLC0415

    existing = _existing(repo)
    hidden = Hidden(plan)
    pending: list[dict] = []
    files: list[tuple[str, bytes]] = []
    checks: list[tuple[str, bytes, str | None]] = []
    sources: list[tuple[str, str]] = []
    note_ids: dict[str, str] = {}
    passages: dict[str, list] = {}
    redacted: dict[str, int] = {}
    from crav1_2.schema import validate_event  # noqa: PLC0415

    for note in plan["notes"]:
        if note.get("existing"):
            built = update_text(plan, note, hidden, redacted, _fold(existing + pending))
            originals = built["planned"]
            built["events"] = [validate_event(item) for item in built["events"]]
        else:
            payload, originals, verified = notes_text(plan, note, hidden, redacted)
            built = build_note(repo, [WORD_OF_KIND[kind] for kind in note["kinds"]], payload, verified=verified,
                               state=_fold(existing + pending), run=next_run(repo, existing + pending),
                               note_id=note["id"])
        events = [{**item, "at": utc_at(item["at"])} for item in built["events"]]
        pending += events
        note_ids[note["slug"]] = built["note_id"]
        passages[note["slug"]] = built.get("passage_list") or events[0]["data"].get("passage_list") or []
        # Redacted copies sit flat in the note's own folder, beside note.md (2.0.0-alpha.25: no originals/ folder).
        folder = f"{SOT_DIR}/{built['note_id']}"
        planned = {name: (want, sha, source) for name, _text, want, sha, source in originals}
        for name, data in built["originals"]:
            if name not in planned:
                raise EngineError(f"Refused: the result check found an original whose name differs from the plan: "
                                  f"{folder}/{name}")
            want, sha, source = planned[name]
            files.append((f"{folder}/{name}", data))
            checks.append((f"{folder}/{name}", want.encode("utf-8"), sha))
            sources.append((f"{folder}/{name}", source))
    rewrites = []
    for item in plan.get("rewrites") or []:
        # A copy stored earlier, rewritten for the redact list and recorded (2.0.0-alpha.20).
        files.append((item["copy"], item["_data"]))
        checks.append((item["copy"], item["_data"], None))
        data = {"copy": item["copy"], "count": item["count"],
                "why": "an address on the redact list, or answered redact, is removed"}
        from crav1_2.event_types import NOTE_ID  # noqa: PLC0415

        parts = item["copy"][len(SOT_DIR) + 1 :].split("/") if item["copy"].startswith(SOT_DIR + "/") else []
        if len(parts) == 2 and NOTE_ID.fullmatch(parts[0]):
            data["note"] = parts[0]
        rewrites.append(event("copy.redacted", data))
    problem = result_problems({rel: data for rel, data in files}, checks)
    if problem:
        raise EngineError(problem)
    state = _fold(existing + pending)
    decisions = decision_events(plan, note_ids, passages, state, hidden)
    extra = rewrites + decisions + [event("question.opened", {"question": new_id("question"), "text": item["text"]})
                         for item in plan["questions"]]
    policy = plan["policy"]
    if policy:
        wanted = {key: policy.get(key) for key in ("types", "mode", "hosted")}
        # The latest policy wins; the same policy again is not a new line.
        if any((state.get("policy") or {}).get(key) != value for key, value in wanted.items()):
            extra.append(event("policy.set", wanted))
    if plan["position"] and (plan["notes"] or plan["records"]):
        extra.append(plan["position"])
    pending += [{**validate_event(item), "at": utc_at(item["at"])} for item in extra]
    before, after = lint_events(existing, repo), lint_events(existing + pending, repo)
    if len(after) > len(before):
        raise EngineError("Refused: " + after[0]["message"])
    # The staged events chain as the append will chain them, so the views written before the append fold in the
    # same order as every later read: the decisions list reads the same in the SoT and in show-sot (2.0.0-alpha.20).
    from crav1_2.order import tip  # noqa: PLC0415

    last = tip(existing)
    for item in pending:
        item["after"] = last
        last = item["id"]
    records = list(plan["records"])
    settings, added = _settings(repo, plan)
    if settings is not None:
        records.append(settings)
    for rel, _data in files + records:
        locate(repo, rel)  # every path is one the kit writes, checked before anything is placed
    return {"events": pending, "files": files, "records": records, "added": added, "note_ids": note_ids,
            "sources": sources, "redacted": redacted, "decisions": decisions,
            "state": _fold(existing + pending)}


def _settings(repo: Path, plan: dict) -> tuple[tuple[str, bytes] | None, list]:
    """The project's IP lists with this yes's additions, in memory. None when nothing is added."""
    from crav1_2.ip_list import LIST_NAMES, address_changes  # noqa: PLC0415
    from crav1_2.paths import SETTINGS  # noqa: PLC0415
    from crav1_2.settings import read as read_settings  # noqa: PLC0415
    from crav1_2.settings import to_bytes as settings_bytes  # noqa: PLC0415

    stored = read_settings(repo)
    added = []
    for which, entry in address_changes(plan["addresses"]):
        key = LIST_NAMES[which]
        if entry not in stored[key] and (which, entry) not in added:
            stored[key].append(entry)
            added.append((which, entry))
    return ((SETTINGS, settings_bytes(stored)) if added else None), added


def result_problems(written: dict[str, bytes], checks: list[tuple[str, bytes, str | None]]) -> str | None:
    """Every copy checked before it is placed (2.0.0-alpha.17): unredacted, its SHA-256 is the source's; redacted,
    it is the plan's text. None when all match, else the refusal naming the cause."""
    source, plan = [], []
    for rel, want, sha in checks:
        data = written[rel]
        if sha is not None and hashlib.sha256(data).hexdigest() != sha:
            source.append(rel)
        elif sha is None and data != want:
            plan.append(rel)
    parts = ([f"from its source: {', '.join(source)}"] if source else []) + (
        [f"from the plan: {', '.join(plan)}"] if plan else [])
    return "Refused: the result check found an original that differs " + "; differs ".join(parts) if parts else None


class Placement:
    """Puts files in place and remembers how to undo each one."""

    def __init__(self, repo: Path):
        self.repo = repo
        self.done: list[tuple[str, bytes | None]] = []
        self.project = _tree(repo / PROJECT_DIR)
        self.content = {rel for rel in _tree(repo / CONTENT_ROOT, keep=False)}
        self.dirs = _dirs(repo)
        self.log = repo / EVENT_LOGS[0]
        self.log_bytes = self.log.stat().st_size if self.log.is_file() else None
        self.lines_before = _lines(self.log)

    def write(self, rel: str, data: bytes, *, system: str | None = None) -> None:
        """``system``: the page is a system notes page, written by the one system-notes writer as that kind
        (2.0.0-alpha.29)."""
        path = self.repo / rel
        old = path.read_bytes() if path.is_file() else None
        self.done.append((rel, old))
        if system:
            from crav1_2.system_notes import write_system_page  # noqa: PLC0415

            write_system_page(self.repo, rel, data, kind=system)
        else:
            guarded_write(self.repo, rel, data)

    def rollback(self) -> list[str]:
        undone = []
        for rel, old in reversed(self.done):
            path = self.repo / rel
            try:
                if old is None:
                    if path.is_file():
                        path.unlink()
                else:
                    path.write_bytes(old)
                undone.append(rel)
            except OSError:
                pass
        # The project folder as it was: files the run added go, files it changed get their bytes back.
        base = self.repo / PROJECT_DIR
        for rel, data in _tree(base).items():
            if rel in (Path(EVENT_LOGS[0]).name, Path(EVENT_LOGS[1]).name):
                continue
            if rel not in self.project:
                (base / rel).unlink()
            elif data != self.project[rel]:
                (base / rel).write_bytes(self.project[rel])
        for rel, data in self.project.items():
            if not (base / rel).exists():
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                (base / rel).write_bytes(data)
        for rel in _tree(self.repo / CONTENT_ROOT, keep=False):
            if rel not in self.content:
                (self.repo / CONTENT_ROOT / rel).unlink()
        if self.log_bytes is None:
            if self.log.is_file() and "events.jsonl" not in self.project:
                self.log.unlink()
        elif self.log.is_file():
            with self.log.open("r+b") as handle:
                handle.truncate(self.log_bytes)
        for folder in sorted(_dirs(self.repo) - self.dirs, key=lambda item: -len(item.parts)):
            try:
                folder.rmdir()
            except OSError:
                pass
        return undone


def _tree(base: Path, keep: bool = True) -> dict:
    """Every file under ``base``, relative, with its bytes (or None when ``keep`` is off)."""
    out = {}
    if not base.is_dir():
        return out
    for folder, _dirs_here, names in os.walk(base):
        for name in names:
            path = Path(folder) / name
            out[path.relative_to(base).as_posix()] = path.read_bytes() if keep else None
    return out


def _dirs(repo: Path) -> set[Path]:
    out = set()
    for base in (repo / PROJECT_DIR, repo / CONTENT_ROOT):
        if base.is_dir():
            out.add(base)
            out |= {Path(folder) / name for folder, names, _files in os.walk(base) for name in names}
    return out


def _lines(path: Path) -> int:
    if not path.is_file():
        return 0
    with path.open("rb") as handle:
        return sum(1 for line in handle if line.strip())


def place(repo: Path, staged: dict) -> dict:
    """Put the staged yes in place, the event append last; undo all of it if any step fails."""
    from crav1_2 import snapshot  # noqa: PLC0415
    from crav1_2.generated import SOT_IGNORE, SOT_IGNORE_TEXT  # noqa: PLC0415
    from crav1_2.refs import names_for  # noqa: PLC0415
    from crav1_2.repo import init_repo  # noqa: PLC0415
    from crav1_2.view_run import views_on  # noqa: PLC0415
    from crav1_2.views import view_files  # noqa: PLC0415

    placement = Placement(repo)
    step = STEPS[0]
    try:
        if not (repo / STAMP).is_file():
            init_repo(repo)
        step = "copies"
        for rel, data in staged["files"]:
            placement.write(rel, data)
        step = "records"
        for rel, data in staged["records"]:
            placement.write(rel, data)
        step = "views"
        state = staged["state"]
        record = next((data for rel, data in staged["records"] if rel == REPOS_JSON), None)
        from crav1_2.repos import for_views, parse  # noqa: PLC0415

        repos = parse(record.decode("utf-8")) if record is not None else for_views(repo)
        for rel, text in view_files(state, names_for(repo, state=state), views=views_on(repo), repos=repos).items():
            data = text.encode("utf-8")
            if not (repo / rel).is_file() or (repo / rel).read_bytes() != data:
                placement.write(rel, data)
        if record is not None:
            # The generated repos page follows the record it just wrote (2.0.0-alpha.26); an authored file stays.
            from crav1_2 import generated as gen  # noqa: PLC0415
            from crav1_2.sot_views import render_repos  # noqa: PLC0415
            from crav1_2.view_run import log_tip  # noqa: PLC0415

            page = gen.wrap(render_repos({"repos_record": repos}), log_tip(repo)).encode("utf-8")
            old = (repo / gen.REPOS_VIEW).read_bytes() if (repo / gen.REPOS_VIEW).is_file() else None
            if old is None or (gen.is_generated(old.decode("utf-8", "replace")) and old != page):
                placement.write(gen.REPOS_VIEW, page, system="generated")
        if not (repo / SOT_IGNORE).exists():
            placement.write(SOT_IGNORE, SOT_IGNORE_TEXT)
        step = "events"
        if staged["events"]:
            append_events(repo, staged["events"])
        snapshot.refresh(repo)
    except Exception as exc:  # noqa: BLE001  any failure while placing is undone, then refused
        written = [rel for rel, _old in placement.done]
        placement.rollback()
        after = _lines(placement.log)
        cause = str(exc).removeprefix("Refused: ") or type(exc).__name__
        raise EngineError(
            f"Refused: the yes stopped while writing {step} ({cause}). It had written "
            f"{len(written)} file{'s' if len(written) != 1 else ''}"
            + (f" ({', '.join(written[:10])}{', ...' if len(written) > 10 else ''})" if written else "")
            + f"; all of it is undone. The log had {placement.lines_before} lines before and has {after} now.") from exc
    return {"lines_before": placement.lines_before, "lines_after": _lines(placement.log),
            "paths": [rel for rel, _old in placement.done]}
