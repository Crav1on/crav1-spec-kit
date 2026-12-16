"""Writes stay inside the phase-1 path list.

Allowed: the event log, its merge rule, engine.json, the project settings
(crav1-kit-settings.json, 2.0.0-alpha.17, checked by ``redact``), session files, the four
generated sot/ pages, notes and their older originals under
sot/<YYYY-MM-DD-slug>/, originals under sot/originals/<YYYY-MM-DD-slug>/
(2.0.0-alpha.14: one flat file name each, UTF-8 text only, no note.md, plus
one MANIFEST.tsv), and a 2.0 item edit of an existing
docs/specs/<slug>/{spec,plan,tasks}.md.

Refused: .crav1/, .cursor/, .claude/, docs/notes/, docs/sources/, docs/system/,
the repo-root .gitattributes, sot/originals/ itself and any other path under
it, a binary or non-UTF-8 original in sot/originals/, a path with a symlink
on it under sot/originals/, any other path, a path that escapes the project,
a 1.x mark, and a change to a 1.x line.

Go-ahead (2.0.0-alpha.16) writes through ``guarded_goahead_write`` only:
docs/architecture/spec.md (never its ## Confirmed section) and numbered
decision records under docs/system/adr/ or docs/specs/<slug>/adr/.

Todos are the one exception under .crav1/: ``guarded_todo_append`` appends to
.crav1/todos.md (team, committed) and .crav1/todos.local.md (personal,
gitignored), and adds its rule lines to .crav1/.gitignore and .gitattributes.

One change to 1.x lines is allowed, through ``guarded_convert`` only: after
the scenarios card's yes, the old acceptance check lines it listed become
Given/When/Then scenarios in the same acceptance section.

Every write here first brings a stale engine stamp up to this engine
(``crav1_2.stamp``, 2.0.0-alpha.10). engine.json is the only path that adds.
"""

from __future__ import annotations

import os
import re

from crav1_2 import names
from crav1_2.errors import PathGuardError
from crav1_2.lines import line_has_mark, one_x_lines_unchanged, owned_mark_lines
from crav1_2.schema import FILE_NAME

# The 2.0 project folder (2.0.0-alpha.17). Its name lives in crav1_2.names (2.0.0-alpha.21); other modules
# import PROJECT_DIR from here or from names, never spell it out.
PROJECT_DIR = names.PROJECT_DIR
# The project's shared settings (2.0.0-alpha.17): committed, sorted JSON; the IP allow list and redact list.
SETTINGS = f"{PROJECT_DIR}/crav1-kit-settings.json"
GITATTRIBUTES = b"events.jsonl merge=union\n"
STAMP = f"{PROJECT_DIR}/engine.json"
EVENT_LOGS = (f"{PROJECT_DIR}/events.jsonl", f"{PROJECT_DIR}/events.local.jsonl")
EVENT_ATTRIBUTES = f"{PROJECT_DIR}/.gitattributes"
EXACT = {
    f"{PROJECT_DIR}/events.jsonl",
    EVENT_ATTRIBUTES,
    STAMP,
    # The rebuildable read cache and the rule that keeps it out of git (2.0.0-alpha.11).
    f"{PROJECT_DIR}/snapshot.json",
    f"{PROJECT_DIR}/.gitignore",
    # Personal events: same line format, gitignored, never committed (2.0.0-alpha.12).
    f"{PROJECT_DIR}/events.local.jsonl",
    SETTINGS,
    "sot/index.md",
    "sot/facts.md",
    "sot/decisions.md",
    "sot/assumptions.md",
    # Repo-wide generated views and the rule that keeps the fast-churn ones out of git (2.0.0-alpha.12).
    "sot/build-map.md",
    "sot/claims.md",
    "sot/todos.md",
    "sot/ready.md",
    "sot/.gitignore",
    # The design session record (2.0.0-alpha.13).
    "sot/designs.md",
    # The client repo record (2.0.0-alpha.19): script-owned, validated on every write.
    "sot/repos.json",
    # The starter's own record (2.0.0-alpha.19): verdicts, stored copies, hashes for a repo with no git.
    "sot/starter.json",
}
NOTE_SLUG = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*$")
SPEC_FILE = re.compile(r"^docs/specs/([a-z0-9]+(?:-[a-z0-9]+)*)/(spec|plan|tasks)\.md$")
# Generated per-spec views that are not 1.x files (2.0.0-alpha.12). tasks.md is both: see guarded_view_write.
VIEW_FILE = re.compile(r"^docs/specs/([a-z0-9]+(?:-[a-z0-9]+)*)/(verify|status)\.md$")
SESSION_FILE = re.compile(rf"^{re.escape(PROJECT_DIR)}/sessions/(s-\d{{4,}})\.json$")
# The originals home (2.0.0-alpha.14): text only, one flat folder per note id, one manifest each.
ORIGINALS = "sot/originals/"
MANIFEST = "MANIFEST.tsv"
# A slice's folder (2.0.0-alpha.24): new code names a spec file through spec_rel, never by spelling the path.
SPECS_DIR = "docs/specs"
# The 1.x promotion lines (read-only here): which branch deploys to which environment (2.0.0-alpha.24 reads it).
PROMOTION = "docs/environments/promotion.md"


def spec_rel(slug: str, name: str = "spec.md") -> str:
    """The project-relative path of one file in a slice's spec folder."""
    return f"{SPECS_DIR}/{slug}/{name}"


def has_union_line(text: bytes) -> bool:
    return GITATTRIBUTES.strip() in [line.strip() for line in text.splitlines()]


def union_line_added(old: bytes) -> bytes:
    """``old`` with the events.jsonl merge rule added as its last line."""
    return old + (b"" if not old or old.endswith(b"\n") else b"\n") + GITATTRIBUTES


def normalize_rel(rel: str) -> str:
    if not isinstance(rel, str) or rel.strip() == "":
        raise PathGuardError("Refused: empty path.")
    text = rel.replace("\\", "/").strip()
    if text.startswith("/") or (len(text) >= 2 and text[1] == ":"):
        raise PathGuardError(f"Refused: {rel} is outside the project.")
    parts = []
    for part in text.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise PathGuardError(f"Refused: {rel} is outside the project.")
        parts.append(part)
    if not parts:
        raise PathGuardError("Refused: empty path.")
    return "/".join(parts)


def _forbidden(rel: str) -> bool:
    if rel in {".gitattributes", ".crav1", ".cursor", ".claude", "docs/notes", "docs/sources", "docs/system"}:
        return True
    prefixes = (".crav1/", ".cursor/", ".claude/", "docs/notes/", "docs/sources/", "docs/system/")
    return rel.startswith(prefixes)


def classify(rel: str) -> str:
    rel = normalize_rel(rel)
    if rel in EXACT:
        return rel
    if SESSION_FILE.fullmatch(rel):
        return "session"
    if rel.startswith(PROJECT_DIR + "/"):
        raise PathGuardError(f"Refused: {rel} is not a kit 2.0 path.")
    if _forbidden(rel):
        raise PathGuardError(f"Refused: {rel} is not a kit 2.0 path.")
    if rel.startswith(ORIGINALS):
        slug, sep, name = rel[len(ORIGINALS) :].partition("/")
        if sep and NOTE_SLUG.fullmatch(slug) and FILE_NAME.fullmatch(name) and name != "note.md":
            return "original"
        raise PathGuardError(f"Refused: {rel} is not sot/originals/<date-slug>/<file name>.")
    if rel.startswith("sot/"):
        rest = rel[len("sot/") :]
        slug, sep, tail = rest.partition("/")
        if sep and NOTE_SLUG.fullmatch(slug) and tail and not tail.endswith("/"):
            return "note"
        raise PathGuardError(f"Refused: {rel} is outside the paths kit 2.0 writes.")
    if SPEC_FILE.fullmatch(rel):
        return "spec"
    if VIEW_FILE.fullmatch(rel):
        return "view"
    raise PathGuardError(f"Refused: {rel} is outside the paths kit 2.0 writes.")


def locate(repo, rel: str):
    """Return (normalized relative path, absolute path inside repo)."""
    if not repo.is_dir():
        raise PathGuardError("Refused: the project directory does not exist.")
    rel = normalize_rel(rel)
    classify(rel)
    return _resolve(repo, rel)


def _no_symlink(repo, rel: str) -> None:
    """Refuse a path with a symlink on it. A committed symlink must not redirect a write."""
    current = repo
    for part in rel.split("/"):
        current = current / part
        if current.is_symlink():
            raise PathGuardError(f"Refused: {rel} goes through a symlink.")


def _resolve(repo, rel: str):
    root = repo.resolve()
    current = root
    for part in rel.split("/"):
        current = current / part
        if current.is_symlink():
            resolved = current.resolve()
            if resolved != root and root not in resolved.parents:
                raise PathGuardError(f"Refused: {rel} is outside the project.")
    destination = (root / rel).resolve()
    if destination != root and root not in destination.parents:
        raise PathGuardError(f"Refused: {rel} is outside the project.")
    return rel, destination


def _marks(text: str, rel: str) -> None:
    for line in text.splitlines():
        if line_has_mark(line):
            raise PathGuardError(f"Refused: {rel} would write a 1.x mark.")


def atomic_write(path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def guarded_write(repo, rel: str, data: bytes) -> None:
    rel, path = locate(repo, rel)
    if rel in EVENT_LOGS:
        raise PathGuardError(f"Refused: {rel.rsplit('/', 1)[-1]} is append-only.")
    kind = classify(rel)
    if kind == "original":
        _no_symlink(repo, rel)
    # Older originals under a note folder are copied unchanged, including screenshots.
    # The originals home takes UTF-8 text only (2.0.0-alpha.14), kept as it is.
    original = kind == "original" or (kind == "note" and not rel.endswith("/note.md"))
    text = ""
    if not original or kind == "original":
        if b"\x00" in data:
            raise PathGuardError(f"Refused: {rel} is not UTF-8 text.")
        try:
            text = data.decode("utf-8")
        except UnicodeError as exc:
            raise PathGuardError(f"Refused: {rel} is not UTF-8 text.") from exc
    if rel == EVENT_ATTRIBUTES:
        old = path.read_bytes() if path.exists() else None
        # The one change allowed to a file that lacks the rule: the rule added at its end (2.0.0-alpha.13).
        added = old is not None and not has_union_line(old) and data == union_line_added(old)
        if data != GITATTRIBUTES and not added:
            raise PathGuardError(f"Refused: {EVENT_ATTRIBUTES} must be the events.jsonl merge rule.")
        if old is not None and old != data and not added:
            raise PathGuardError(f"Refused: {EVENT_ATTRIBUTES} already differs.")
    elif rel == SETTINGS:
        from crav1_2.redact import settings_problem  # noqa: PLC0415  the one reader decides what the file may hold

        problem = settings_problem(text)
        if problem:
            raise PathGuardError(f"Refused: {rel} {problem}")
    elif rel == "sot/repos.json":
        from crav1_2.repos import problem  # noqa: PLC0415  the one reader decides what the record may hold

        found = problem(text)
        if found:
            raise PathGuardError(f"Refused: {rel} {found}")
    elif rel == "sot/starter.json":
        from crav1_2.starter_record import problem as record_problem  # noqa: PLC0415

        found = record_problem(text)
        if found:
            raise PathGuardError(f"Refused: {rel} {found}")
    elif kind == "spec":
        if not path.is_file():
            raise PathGuardError(f"Refused: {rel} is a 1.x file kit 2.0 does not create.")
        old = path.read_text(encoding="utf-8")
        if not one_x_lines_unchanged(old, text):
            raise PathGuardError(f"Refused: {rel} would change a 1.x line.")
        if owned_mark_lines(text):
            raise PathGuardError(f"Refused: {rel} would write a 1.x mark.")
    elif not original:
        _marks(text, rel)
    if rel != STAMP:
        _stamp_first(repo)
    atomic_write(path, data)


ARCH_SPEC = "docs/architecture/spec.md"
# The decision records go-ahead writes (2.0.0-alpha.16): numbered, one file name each.
ADR_FILE = re.compile(r"^(?:docs/system|docs/specs/[a-z0-9]+(?:-[a-z0-9]+)*)/adr/\d{4}-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
_CONFIRMED = re.compile(r"^## Confirmed[ \t]*$(.*?)(?=^## |\Z)", re.S | re.M)


def guarded_goahead_write(repo, rel: str, data: bytes) -> None:
    """Write one file of ``design go-ahead``: the architecture spec or a decision record.

    These are the only paths outside the log and the generated views that the
    design session writes, and only after the go-ahead. The spec keeps its
    ``## Confirmed`` section and every 1.x mark line byte for byte.
    """
    rel = normalize_rel(rel)
    if rel != ARCH_SPEC and not ADR_FILE.fullmatch(rel):
        raise PathGuardError(f"Refused: {rel} is not a path go-ahead writes.")
    if not repo.is_dir():
        raise PathGuardError("Refused: the project directory does not exist.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    try:
        text = data.decode("utf-8")
    except UnicodeError as exc:
        raise PathGuardError(f"Refused: {rel} is not UTF-8 text.") from exc
    if "\x00" in text:
        raise PathGuardError(f"Refused: {rel} is not UTF-8 text.")
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    if rel == ARCH_SPEC:
        if _confirmed(old) != _confirmed(text):
            raise PathGuardError(f"Refused: go-ahead never writes under ## Confirmed in {rel}.")
    if [line for line in old.splitlines() if line_has_mark(line)] != [
            line for line in text.splitlines() if line_has_mark(line)]:
        raise PathGuardError(f"Refused: {rel} would write or change a 1.x mark.")
    _stamp_first(repo)
    atomic_write(path, data)


def _confirmed(text: str) -> str:
    found = _CONFIRMED.search(text)
    return found.group(1).strip() if found else ""


def guarded_view_write(repo, rel: str, data: bytes, *, replace_1x: bool = False) -> None:
    """Write one generated view (2.0.0-alpha.12).

    The text must start with the generated header. A view never overwrites an
    authored file: an existing file without the header is refused, except
    when the one-time import turns a 1.x tasks.md into its view
    (``replace_1x``) after the import's yes.
    """
    from crav1_2.generated import HEADER, SOT_IGNORE, SOT_IGNORE_TEXT, SPEC_VIEWS, SOT_VIEWS

    rel, path = locate(repo, rel)
    _no_symlink(repo, rel)
    if rel == SOT_IGNORE:
        if data != SOT_IGNORE_TEXT:
            raise PathGuardError("Refused: sot/.gitignore must list the fast-churn views.")
    else:
        spec = re.fullmatch(r"docs/specs/[a-z0-9]+(?:-[a-z0-9]+)*/([a-z]+\.md)", rel)
        if not (rel in SOT_VIEWS or (spec and spec.group(1) in SPEC_VIEWS)):
            raise PathGuardError(f"Refused: {rel} is not a generated view.")
        try:
            text = data.decode("utf-8")
        except UnicodeError as exc:
            raise PathGuardError(f"Refused: {rel} is not UTF-8 text.") from exc
        if not text.startswith(HEADER + "\n") or "\x00" in text:
            raise PathGuardError(f"Refused: {rel} must start with the generated header.")
        _marks(text, rel)
        if path.is_file() and not replace_1x:
            first = path.read_bytes().split(b"\n", 1)[0].rstrip(b"\r")
            if first != HEADER.encode("utf-8"):
                raise PathGuardError(f"Refused: {rel} is an authored file, not a generated view.")
    _stamp_first(repo)
    atomic_write(path, data)


def guarded_convert(
    repo,
    rel: str,
    before: str,
    *,
    removed: list[int],
    expected: dict[int, str],
    insert_at: int,
    block: list[str],
    span: tuple[int, int],
) -> str:
    """Replace old acceptance check lines in a spec.md with scenario lines.

    This is the one write that changes 1.x lines, and only after the
    conversion card's yes. The guard rebuilds the file from the instructions
    itself: the listed lines (each still holding the bytes the card showed)
    are dropped, the block goes in at one place inside the acceptance
    section, and every other line keeps its bytes and its line ending.
    """
    rel, path = locate(repo, rel)
    if classify(rel) != "spec" or not rel.endswith("/spec.md"):
        raise PathGuardError(f"Refused: {rel} is not a spec.md.")
    _no_symlink(repo, rel)
    if not path.is_file():
        raise PathGuardError(f"Refused: {rel} is a 1.x file kit 2.0 does not create.")
    # Bytes, not read_text: read_text turns CRLF into LF, and every line must keep its ending.
    current = path.read_bytes().decode("utf-8")
    if current != before:
        raise PathGuardError(f"Refused: {rel} changed since the card was shown.")
    newline = "\r\n" if "\r\n" in before else "\n"
    # One piece per line, each with its own ending. Indexes match parse_spec,
    # which splits on LF after turning CRLF into LF.
    pieces = re.findall(r"[^\n]*\n|[^\n]+$", before)
    start, end = span
    if not removed:
        raise PathGuardError("Refused: no check to convert.")
    for index in removed:
        if not start < index < end or index >= len(pieces):
            raise PathGuardError("Refused: a converted line is outside the acceptance section.")
        if pieces[index].rstrip("\n").rstrip("\r") != expected.get(index):
            raise PathGuardError(f"Refused: {rel} line {index + 1} is not the check the card showed.")
    if not start < insert_at <= end:
        raise PathGuardError("Refused: scenarios go inside the acceptance section.")
    for line in block:
        if "\n" in line or "\r" in line or line_has_mark(line) or "crav1-2:item" in line:
            raise PathGuardError(f"Refused: {rel} would write a 1.x mark.")
    drop = set(removed)
    added = [line + newline for line in block]
    out: list[str] = []
    for index, piece in enumerate(pieces):
        if index == insert_at:
            out.extend(added)
        if index in drop:
            continue
        out.append(piece)
    if insert_at >= len(pieces):
        if out and not out[-1].endswith("\n"):
            out[-1] += newline
        out.extend(added)
    text = "".join(out)
    _stamp_first(repo)
    atomic_write(path, text.encode("utf-8"))
    return text


_BOX_OPEN = re.compile(r"^- \[ \] ")


def guarded_tick(repo, rel: str, before: str, *, ticks: list[int], span: tuple[int, int]) -> str:
    """Tick acceptance checkboxes in a spec.md: ``- [ ]`` becomes ``- [x]`` on the listed lines (2.0.0-alpha.24).

    The one change: three bytes on each listed line inside the acceptance section. The file must still be the
    text the preview read; every other byte, line ending included, stays as it is.
    """
    rel, path = locate(repo, rel)
    if classify(rel) != "spec" or not rel.endswith("/spec.md"):
        raise PathGuardError(f"Refused: {rel} is not a spec.md.")
    _no_symlink(repo, rel)
    if not path.is_file():
        raise PathGuardError(f"Refused: {rel} does not exist.")
    current = path.read_bytes().decode("utf-8")
    if current != before:
        raise PathGuardError(f"Refused: {rel} changed since the preview was shown.")
    pieces = re.findall(r"[^\n]*\n|[^\n]+$", before)
    start, end = span
    if not ticks:
        raise PathGuardError("Refused: no acceptance box to tick.")
    for index in ticks:
        if not start < index < end or index >= len(pieces) or not _BOX_OPEN.match(pieces[index]):
            raise PathGuardError(f"Refused: {rel} line {index + 1} is not an open acceptance box.")
    out = [("- [x] " + piece[6:]) if index in ticks else piece for index, piece in enumerate(pieces)]
    text = "".join(out)
    _stamp_first(repo)
    atomic_write(path, text.encode("utf-8"))
    return text


TODO_FILES = {".crav1/todos.md": "team", ".crav1/todos.local.md": "personal"}
TODO_RULES = {
    ".crav1/.gitignore": {"todos.local.md", "!todos.md", "!.gitattributes", "!.gitignore"},
    ".crav1/.gitattributes": {"todos.md merge=union"},
}
TODO_MARK = "<!-- crav1-todo "


def guarded_todo_append(repo, rel: str, tail: bytes, *, header: bytes | None = None) -> None:
    """Append lines to a todo file, or one rule line to .crav1/.gitignore or .gitattributes.

    These are the only .crav1/ paths kit 2.0 writes, and it only appends.
    Each write is one ``write`` on a file opened for append, so parallel
    sessions add whole lines and never overwrite each other. A header is
    written once, by the session that creates the file.
    """
    rel = normalize_rel(rel)
    if rel not in TODO_FILES and rel not in TODO_RULES:
        raise PathGuardError(f"Refused: {rel} is not a kit 2.0 todo path.")
    if not repo.is_dir():
        raise PathGuardError("Refused: the project directory does not exist.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    if not tail or not tail.endswith(b"\n") or b"\x00" in tail:
        raise PathGuardError("Refused: a todo line must be UTF-8 and end in a newline.")
    try:
        text = tail.decode("utf-8")
    except UnicodeError as exc:
        raise PathGuardError("Refused: a todo line must be UTF-8.") from exc
    for line in text.splitlines():
        if rel in TODO_FILES:
            if not line.startswith("- [") or TODO_MARK not in line:
                raise PathGuardError(f"Refused: {rel} takes only todo lines.")
        elif line and line not in TODO_RULES[rel]:
            raise PathGuardError(f"Refused: {rel} takes only the todo rule lines.")
        if line_has_mark(line):
            raise PathGuardError(f"Refused: {rel} would write a 1.x mark.")
    _stamp_first(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    if header is not None:
        try:
            # O_APPEND as well: a parallel session may append between the
            # create and this write, and its line must not be overwritten.
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND, 0o644)
        except FileExistsError:
            pass
        else:
            try:
                _write_all(fd, header)
            finally:
                os.close(fd)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        _write_all(fd, tail)
    finally:
        os.close(fd)


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        view = view[written:]


ONE_X_RECORDS = re.compile(
    r"^(?:docs/specs/[a-z0-9]+(?:-[a-z0-9]+)*/(?:build-progress/[^/]+\.md|walk-progress\.md|claims\.md)"
    r"|\.crav1/todos\.md|\.crav1/todos\.local\.md)$"
)


def guarded_remove(repo, rel: str) -> None:
    """Remove one retired 1.x record file (2.0.0-alpha.12 import). No other path is ever removed."""
    rel = normalize_rel(rel)
    if not ONE_X_RECORDS.fullmatch(rel):
        raise PathGuardError(f"Refused: {rel} is not a 1.x record file the import retires.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    if path.is_file():
        _stamp_first(repo)
        path.unlink()
        folder = path.parent
        if folder.name == "build-progress" and not any(folder.iterdir()):
            folder.rmdir()


def guarded_append(repo, rel: str, tail: bytes) -> None:
    rel = normalize_rel(rel)
    if rel not in EVENT_LOGS:
        raise PathGuardError("Refused: only events.jsonl and events.local.jsonl are appended.")
    if not tail or not tail.endswith(b"\n") or b"\x00" in tail:
        raise PathGuardError("Refused: an event line must be UTF-8 and end in a newline.")
    try:
        tail.decode("utf-8")
    except UnicodeError as exc:
        raise PathGuardError("Refused: an event line must be UTF-8.") from exc
    _rel, path = locate(repo, rel)
    _stamp_first(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as handle:
        handle.write(tail)


def _stamp_first(repo) -> None:
    """Writers refresh: a stale engine stamp is brought up to this engine before the write.

    An older engine never writes the stamp. A stamp that cannot be read
    stops the write before anything is written. See ``crav1_2.stamp``.
    """
    from crav1_2 import stamp

    stamp.on_write(repo)
