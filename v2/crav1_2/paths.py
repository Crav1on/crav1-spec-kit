"""Writes stay inside the kit 2.0 path list.

Every human-readable path sits under the content root (2.0.0-alpha.25), whose
parts are named in ``crav1_2.names``; below, ``<root>`` is that folder
(``crav1`` today).

Allowed: the event log, its merge rule, engine.json, the project settings
(settings.json, committed, and settings.local.json, git-ignored; 2.0.0-alpha.26, checked by ``settings``), session
files;
under ``<root>/sot/``: a note folder ``<YYYY-MM-DD-slug>/`` holding note.md and
flat secret-redacted text copies of its sources (one flat file name each,
UTF-8 text only), ``system/`` (authored files plus the generated repos and
security pages), ``ai-notes/``, the rollup pages (index, facts, decisions,
assumptions, environments); under ``<root>/views/``: the generated work-state dashboards
and their .gitignore; under ``<root>/specs/<slug>/``: a 2.0 item edit of an
existing spec, plan or tasks file, the generated per-spec views, and files
under manual/, adr/ and ui/; under ``<root>/design/<topic>/``: ``.md`` files under
reviews/ and exports/ (2.0.0-alpha.40: any other suffix is refused; a .pdf or .docx export goes to the Downloads
folder, never into git).

Refused: .crav1/, .cursor/, .claude/, the 1.x and pre-alpha.25 content folders
(the 1.x docs folders and the old SoT folder at the project root, all spelled in
``names.REFUSED_CONTENT``), any path with an
``originals`` folder on it, the repo-root .gitattributes, a binary or
non-UTF-8 copy in a note folder, a path with a symlink on it to a copy, any
other path, a path that escapes the project, a 1.x mark, and a change to a
1.x line.

Go-ahead (2.0.0-alpha.16) writes through ``guarded_goahead_write`` only:
``<root>/sot/system/architecture.md`` (never its ## Confirmed section) and
numbered decision records under ``<root>/sot/system/adr/`` or
``<root>/specs/<slug>/adr/``.

Todos (2.0.0-alpha.26) are script-owned JSONL in the project folder:
``guarded_todo_append`` appends JSON object lines with an ``id`` to
todos.jsonl (team, committed, merged by union) and todos.local.jsonl
(personal, gitignored), and nothing else. Nothing under .crav1/ is written;
``guarded_todo_retire`` removes the two Markdown todo files of earlier
versions after ``todo convert yes`` read the JSONL back the same.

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
# The content root and its parts (2.0.0-alpha.25), read from crav1_2.names; other modules name a content path
# through these and the helpers below, never by spelling it.
CONTENT_ROOT = names.CONTENT_ROOT
SOT_DIR = names.SOT_DIR
SYSTEM_DIR = names.SYSTEM_DIR
AI_NOTES_DIR = names.AI_NOTES_DIR
VIEWS_DIR = names.VIEWS_DIR
SPECS_DIR = names.SPECS_DIR
DESIGN_DIR = names.DESIGN_DIR


def sot_rel(name: str) -> str:
    """A path under the Source of Truth: a rollup page, a record, or ``<note id>/<file>``."""
    return f"{SOT_DIR}/{name}"


def note_rel(note_id: str, name: str = "note.md") -> str:
    """A file in one note folder: the note itself or a flat redacted copy of one of its sources."""
    return f"{SOT_DIR}/{note_id}/{name}"


def view_rel(name: str) -> str:
    """One generated work-state dashboard."""
    return f"{VIEWS_DIR}/{name}"


def system_rel(name: str) -> str:
    """A path under the system notes: architecture.md, glossary.md, adr/<file>, ..."""
    return f"{SYSTEM_DIR}/{name}"


def spec_rel(slug: str, name: str = "spec.md") -> str:
    """The project-relative path of one file in a slice's spec folder."""
    return f"{SPECS_DIR}/{slug}/{name}"


def spec_dir(slug: str = "") -> str:
    """A slice's spec folder, or the folder that holds every slice's folder."""
    return f"{SPECS_DIR}/{slug}" if slug else SPECS_DIR


# The SoT rollup pages and the generated dashboards (2.0.0-alpha.25 placement). environments.md is generated from
# the env.marked and promotion.lined events (2.0.0-alpha.30); features.md lists the 2.0 specs (2.0.0-alpha.31).
SOT_ROLLUPS = ("index.md", "facts.md", "decisions.md", "assumptions.md", "environments.md")
# todos.md is gone (2.0.0-alpha.26): todos are JSONL in the project folder, listed by `todo list`.
VIEW_PAGES = ("build-map.md", "claims.md", "ready.md", "designs.md", "features.md")
# The client repo record (2.0.0-alpha.19) and the starter's own record: script-owned, validated on every write, in
# the project folder since 2.0.0-alpha.26 (machine state beside the log; the SoT shows the generated system/repos.md).
REPOS_JSON = f"{PROJECT_DIR}/repos.json"
STARTER_JSON = f"{PROJECT_DIR}/starter.json"
# The project's one settings file (2.0.0-alpha.26): committed, sorted JSON (the IP lists since alpha.17, the version
# pin, the commit style, the chain), and the git-ignored personal one beside it. ``crav1_2.settings`` reads both.
SETTINGS = f"{PROJECT_DIR}/settings.json"
SETTINGS_LOCAL = f"{PROJECT_DIR}/settings.local.json"
# The name up to 2.0.0-alpha.25. Never written; read once and removed by `settings move` (guarded_settings_retire).
OLD_SETTINGS = f"{PROJECT_DIR}/crav1-kit-settings.json"
# The union merge rules: the event log, and (2.0.0-alpha.26) the team todos.
GITATTRIBUTES = b"events.jsonl merge=union\ntodos.jsonl merge=union\n"
# Team and personal todos (2.0.0-alpha.26): script-owned JSONL, append-only.
TODOS_TEAM = f"{PROJECT_DIR}/todos.jsonl"
TODOS_PERSONAL = f"{PROJECT_DIR}/todos.local.jsonl"
TODO_FILES = {TODOS_TEAM: "team", TODOS_PERSONAL: "personal"}
# The Markdown todo files of earlier versions: read and removed only by `todo convert yes`.
ONE_X_TODOS = (f"{names.LEGACY_1X_DIR}/todos.md", f"{names.LEGACY_1X_DIR}/todos.local.md")
# The same files in the parked 1.x folder the swap-over's move reads (2.0.0-alpha.48, 1.3).
PARKED_TODOS = (f"{names.LEGACY_1X_PARKED}/todos.md", f"{names.LEGACY_1X_PARKED}/todos.local.md")
STAMP = f"{PROJECT_DIR}/engine.json"
# The glossary's working copy (2.0.0-alpha.42): written only by `glossary look-up ... as-file`, git-ignored since
# 2.0.0-alpha.26 (snapshot.IGNORE_TEXT). The glossary itself is a system notes page.
GLOSSARY_LIST = f"{PROJECT_DIR}/glossary-list.md"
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
    SETTINGS_LOCAL,
    GLOSSARY_LIST,
    *(sot_rel(name) for name in SOT_ROLLUPS),
    # Repo-wide generated views and the rule that keeps the fast-churn ones out of git (2.0.0-alpha.12),
    # the design session record among them (2.0.0-alpha.13).
    *(view_rel(name) for name in VIEW_PAGES),
    view_rel(".gitignore"),
    REPOS_JSON,
    # The starter's own record (2.0.0-alpha.19): verdicts, stored copies, hashes for a repo with no git.
    STARTER_JSON,
}
NOTE_SLUG = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*$")
_SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_SPECS = re.escape(SPECS_DIR)
SPEC_FILE = re.compile(rf"^{_SPECS}/({_SLUG})/(spec|plan|tasks)\.md$")
# Generated per-spec views that are not 1.x files (2.0.0-alpha.12). tasks.md is both: see guarded_view_write.
VIEW_FILE = re.compile(rf"^{_SPECS}/({_SLUG})/(verify|status|work-item)\.md$")
# A spec folder's own parts (2.0.0-alpha.25): the manual, its decision records, the UI files.
SPEC_PART = re.compile(rf"^{_SPECS}/({_SLUG})/(manual|adr|ui)/[^/]+(?:/[^/]+)*$")
# The design sandbox (2.0.0-alpha.25): one folder per topic, reviews and exports. Since 2.0.0-alpha.40 (decision 48)
# both hold only .md files in git; any other suffix is refused by classify with DESIGN_NOT_MD.
DESIGN_FILE = re.compile(rf"^{re.escape(DESIGN_DIR)}/({_SLUG})/(reviews|exports)/[^/]+(?:/[^/]+)*$")
DESIGN_SUFFIX = ".md"
DESIGN_NOT_MD = ("Refused: {rel} is not a .md file. A design topic's reviews and exports keep only .md in git; a "
                 ".pdf or .docx export goes to the Downloads folder, never into git.")


def design_file_problem(rel: str) -> str | None:
    """Why a path under a design topic's folder is refused (2.0.0-alpha.40), or None. A path that is not under
    ``<design>/<topic>/(reviews|exports)/`` is not this check's to judge, so it gives None."""
    if DESIGN_FILE.fullmatch(rel) and not rel.endswith(DESIGN_SUFFIX):
        return DESIGN_NOT_MD.format(rel=rel)
    return None
SESSION_FILE = re.compile(rf"^{re.escape(PROJECT_DIR)}/sessions/(s-\d{{4,}})\.json$")


_UNION_LINES = tuple(line for line in GITATTRIBUTES.splitlines() if line)


def has_union_line(text: bytes) -> bool:
    """Every union merge rule (events.jsonl, and todos.jsonl since 2.0.0-alpha.26) is in the text."""
    lines = [line.strip() for line in text.splitlines()]
    return all(rule in lines for rule in _UNION_LINES)


def union_line_added(old: bytes) -> bytes:
    """``old`` with each missing merge rule added at its end, in GITATTRIBUTES order."""
    lines = [line.strip() for line in old.splitlines()]
    missing = b"".join(rule + b"\n" for rule in _UNION_LINES if rule not in lines)
    return old + (b"" if not old or old.endswith(b"\n") else b"\n") + missing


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


_HOST_FOLDERS = (".crav1", ".cursor", ".claude")


def _forbidden(rel: str) -> bool:
    """A host folder, a 1.x or pre-alpha.25 content folder, or a path with an ``originals`` folder on it."""
    if rel == ".gitattributes":
        return True
    for folder in _HOST_FOLDERS + names.REFUSED_CONTENT:
        if rel == folder or rel.startswith(folder + "/"):
            return True
    return names.REFUSED_SEGMENT in rel.split("/")[:-1]


def folder_problems(repo) -> list[dict]:
    """The folder lint (C001, Folder Decisions 1-3): the project's folders against the one shape the path guard
    writes. The content root holds only its four parts (``names.CONTENT_PARTS``); machine state sits in the project
    folder. Each finding names one folder: a 1.x or pre-alpha.25 content folder (``names.REFUSED_CONTENT``, the root
    SoT folder among them), anything else directly under the content root, and any ``originals`` folder under the
    content root. It only reads; the guard in ``classify`` still refuses every write there."""
    from pathlib import Path  # noqa: PLC0415

    from crav1_2 import words as wt  # noqa: PLC0415  words reads this module's names

    root = Path(repo)
    out: list[dict] = []

    def add(rel: str, why: str) -> None:
        out.append({"code": "folder", "path": rel, "message": f"{rel}/ {why}"})

    move = wt.command("misc", "move-from-1x")
    for rel in names.REFUSED_CONTENT:
        if (root / rel).exists():
            add(rel, f"is not a kit 2.0 folder: kit 2.0 keeps its content under {CONTENT_ROOT}/ and never writes "
                     f"here. {move} moves it.")
    content = root / CONTENT_ROOT
    if not content.is_dir() or content.is_symlink():
        return out
    parts = ", ".join(f"{part}/" for part in names.CONTENT_PARTS)
    for child in sorted(content.iterdir(), key=lambda item: item.name):
        if child.name not in names.CONTENT_PARTS:
            add(f"{CONTENT_ROOT}/{child.name}", f"is not a part of the content root: {CONTENT_ROOT}/ holds only "
                                                f"{parts}; machine state goes in {PROJECT_DIR}/.")
    for top, folders, _files in os.walk(content, followlinks=False):
        folders.sort()
        for name in folders:
            if name == names.REFUSED_SEGMENT and Path(top) != content:
                rel = (Path(top) / name).relative_to(root).as_posix()
                add(rel, "is not a kit 2.0 folder: stored copies sit flat in their note folder.")
    return out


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
    if rel.startswith(SOT_DIR + "/"):
        first, sep, tail = rel[len(SOT_DIR) + 1 :].partition("/")
        if sep and tail and first == "system":
            return "system"
        if sep and tail and first == "ai-notes":
            return "ai-note"
        if sep and NOTE_SLUG.fullmatch(first):
            if tail == "note.md":
                return "note"
            # A flat secret-redacted text copy of one of the note's sources (2.0.0-alpha.25: no originals/ folder).
            if FILE_NAME.fullmatch(tail):
                return "copy"
            raise PathGuardError(f"Refused: {rel} is not {SOT_DIR}/<date-slug>/<file name>.")
        raise PathGuardError(f"Refused: {rel} is outside the paths kit 2.0 writes.")
    if SPEC_FILE.fullmatch(rel):
        return "spec"
    if VIEW_FILE.fullmatch(rel):
        return "view"
    if SPEC_PART.fullmatch(rel):
        return "spec-part"
    if DESIGN_FILE.fullmatch(rel):
        problem = design_file_problem(rel)
        if problem:
            raise PathGuardError(problem)
        return "design"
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
    if kind == "copy":
        _no_symlink(repo, rel)
    # A note folder's flat copies are UTF-8 text only (2.0.0-alpha.14 rule, 2.0.0-alpha.25 place), kept as they are.
    copy = kind == "copy"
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
            raise PathGuardError(f"Refused: {EVENT_ATTRIBUTES} must be the events.jsonl and todos.jsonl merge rules.")
        if old is not None and old != data and not added:
            raise PathGuardError(f"Refused: {EVENT_ATTRIBUTES} already differs.")
    elif rel in (SETTINGS, SETTINGS_LOCAL):
        from crav1_2.settings import problem as settings_problem  # noqa: PLC0415  the one reader decides

        problem = settings_problem(text, local=rel == SETTINGS_LOCAL)
        if problem:
            raise PathGuardError(f"Refused: {rel} {problem}")
    elif rel == REPOS_JSON:
        from crav1_2.repos import problem  # noqa: PLC0415  the one reader decides what the record may hold

        found = problem(text)
        if found:
            raise PathGuardError(f"Refused: {rel} {found}")
    elif rel == STARTER_JSON:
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
    elif not copy:
        _marks(text, rel)
    if rel != STAMP:
        _stamp_first(repo)
    atomic_write(path, data)


def spec_create_problem(repo, slug: str, text: str | None = None) -> str | None:
    """Why ``guarded_spec_create`` would refuse, or None (2.0.0-alpha.31). Reads only.

    A spec is created only as a missing ``spec.md`` in a missing or empty spec folder. A folder that holds only
    the generated views of a slice (a slice made by ``task-add`` or ``ship branch`` before any spec) counts as
    empty: those views are rebuilt from the log. The text must keep the template's status line.
    """
    from crav1_2.generated import HEADER, SPEC_VIEWS  # noqa: PLC0415
    from crav1_2.spec_views import STATUS_LINK  # noqa: PLC0415

    if not isinstance(slug, str) or not re.fullmatch(_SLUG, slug):
        return f"Refused: {slug} is not a spec slug. A slug is lower-case words joined by -, like feed-intake."
    rel = spec_rel(slug)
    try:
        rel, path = locate(repo, rel)
        _no_symlink(repo, rel)
    except PathGuardError as exc:
        return exc.message
    if path.exists():
        return f"Refused: {rel} already exists. new-spec never writes over a spec."
    folder = path.parent
    if folder.exists():
        if not folder.is_dir():
            return f"Refused: {spec_dir(slug)} is not a folder."
        for child in sorted(folder.iterdir()):
            generated = (child.is_file() and not child.is_symlink() and child.name in SPEC_VIEWS
                         and child.read_bytes().split(b"\n", 1)[0].rstrip(b"\r") == HEADER.encode("utf-8"))
            if not generated:
                return f"Refused: {spec_dir(slug)} already holds {child.name}. new-spec starts a spec in a new folder."
    if text is not None:
        if "\x00" in text or STATUS_LINK not in text.replace("\r\n", "\n").split("\n"):
            return f"Refused: {rel} must keep the template's status line."
        for line in text.splitlines():
            if line_has_mark(line):
                return f"Refused: {rel} would write a 1.x mark."
    return None


def guarded_spec_create(repo, slug: str, text: str) -> None:
    """Create one 2.0 ``spec.md`` (2.0.0-alpha.31, ``spec new-spec``); every other case is refused.

    The one writer that creates a spec. ``guarded_write`` still refuses to create a ``spec.md`` and keeps its
    rules for edits to one that exists.
    """
    problem = spec_create_problem(repo, slug, text)
    if problem:
        raise PathGuardError(problem)
    _rel, path = locate(repo, spec_rel(slug))
    _stamp_first(repo)
    atomic_write(path, text.encode("utf-8"))


def guarded_plan_write(repo, slug: str, text: str) -> None:
    """Write one 2.0 spec's ``plan.md`` (2.0.0-alpha.36, ``plan write``): build reasoning only.

    The caller has checked the spec is an active 2.0 spec. The plan is the plan worker's output: a run writes it
    whole, as a new file or over the one an earlier run wrote. It must be UTF-8 text with no 1.x mark, and its
    spec folder must already hold the spec.
    """
    if not isinstance(slug, str) or not re.fullmatch(_SLUG, slug):
        raise PathGuardError(f"Refused: {slug} is not a spec slug.")
    rel, path = locate(repo, spec_rel(slug, "plan.md"))
    _no_symlink(repo, rel)
    if not (path.parent / "spec.md").is_file():
        raise PathGuardError(f"Refused: {spec_rel(slug)} does not exist; a plan needs its spec.")
    if "\x00" in text:
        raise PathGuardError(f"Refused: {rel} is not UTF-8 text.")
    _marks(text, rel)
    _stamp_first(repo)
    atomic_write(path, text.encode("utf-8"))


# The architecture page go-ahead writes (2.0.0-alpha.16; under the system notes since 2.0.0-alpha.25).
ARCH_SPEC = system_rel("architecture.md")
# The decision records go-ahead writes (2.0.0-alpha.16): numbered, one file name each, in the system notes or in
# one spec folder.
ADR_FILE = re.compile(rf"^(?:{re.escape(SYSTEM_DIR)}|{_SPECS}/{_SLUG})/adr/\d{{4}}-{_SLUG}\.md$")
# The diagrams drawn in chat that go-ahead stores (2.0.0-alpha.40): one page per topic, under the system notes.
DIAGRAM_FILE = re.compile(rf"^{re.escape(SYSTEM_DIR)}/diagrams/{_SLUG}\.md$")
_CONFIRMED = re.compile(r"^## Confirmed[ \t]*$(.*?)(?=^## |\Z)", re.S | re.M)


def guarded_goahead_write(repo, rel: str, data: bytes) -> None:
    """Write one file of ``design go-ahead``: the architecture spec or a decision record.

    These are the only paths outside the log and the generated views that the
    design session writes, and only after the go-ahead. The spec keeps its
    ``## Confirmed`` section and every 1.x mark line byte for byte.
    """
    rel = normalize_rel(rel)
    # Go-ahead writes only the system notes and per-spec adr/ (2.0.0-alpha.40 adds the topic's diagrams page).
    if rel != ARCH_SPEC and not ADR_FILE.fullmatch(rel) and not DIAGRAM_FILE.fullmatch(rel):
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
            raise PathGuardError(f"Refused: {SOT_IGNORE} must list the fast-churn views.")
    else:
        spec = re.fullmatch(rf"{_SPECS}/{_SLUG}/([a-z]+(?:-[a-z]+)*\.md)", rel)  # work-item.md (2.0.0-alpha.45)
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


def guarded_todo_append(repo, rel: str, tail: bytes) -> None:
    """Append change lines to todos.jsonl or todos.local.jsonl (2.0.0-alpha.26). Nothing else.

    Each line must be one JSON object with an ``id``. The write is one ``write`` on a file opened for append, so
    parallel sessions add whole lines and never overwrite each other.
    """
    rel = normalize_rel(rel)
    if rel not in TODO_FILES:
        raise PathGuardError(f"Refused: {rel} is not a kit 2.0 todo file.")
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
    import json  # noqa: PLC0415

    for line in text.split("\n")[:-1]:
        try:
            data = json.loads(line)
        except ValueError:
            data = None
        if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not data["id"]:
            raise PathGuardError(f"Refused: {rel} takes only JSON object lines with an id.")
        if line_has_mark(line):
            raise PathGuardError(f"Refused: {rel} would write a 1.x mark.")
    _stamp_first(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        _write_all(fd, tail)
    finally:
        os.close(fd)


def _todo_lines_ok(rel: str, data: bytes) -> None:
    import json  # noqa: PLC0415

    if b"\x00" in data or (data and not data.endswith(b"\n")):
        raise PathGuardError(f"Refused: {rel} must be UTF-8 lines that end in a newline.")
    try:
        text = data.decode("utf-8")
    except UnicodeError as exc:
        raise PathGuardError(f"Refused: {rel} must be UTF-8.") from exc
    for line in text.split("\n")[:-1]:
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
            raise PathGuardError(f"Refused: {rel} takes only JSON object lines with an id.")
        if line_has_mark(line):
            raise PathGuardError(f"Refused: {rel} would write a 1.x mark.")


def guarded_todo_stage(repo, rel: str, data: bytes):
    """Write the whole new todos.jsonl or todos.local.jsonl to a staged file beside it (2.0.0-alpha.48, 3.18), for
    ``todo convert``: the lines already there, then the new ones. Returns the staged path; the target is untouched."""
    rel = normalize_rel(rel)
    if rel not in TODO_FILES:
        raise PathGuardError(f"Refused: {rel} is not a kit 2.0 todo file.")
    if not repo.is_dir():
        raise PathGuardError("Refused: the project directory does not exist.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    current = path.read_bytes() if path.is_file() else b""
    if not data.startswith(current):
        raise PathGuardError(f"Refused: {rel} is append-only; the staged file must start with its lines.")
    _todo_lines_ok(rel, data)
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.with_name(f".{path.name}.{os.getpid()}.staged")
    staged.write_bytes(data)
    return staged


def guarded_todo_replace(repo, rel: str, staged) -> None:
    """Move one staged todo file into place with ``os.replace`` (2.0.0-alpha.48): only a file guarded_todo_stage
    wrote, and only while the target still holds exactly the lines the staged file starts with."""
    rel = normalize_rel(rel)
    if rel not in TODO_FILES:
        raise PathGuardError(f"Refused: {rel} is not a kit 2.0 todo file.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    if staged.parent != path.parent or not staged.name.startswith(f".{path.name}.") \
            or not staged.name.endswith(".staged"):
        raise PathGuardError(f"Refused: {staged.name} is not a staged {path.name}.")
    data = staged.read_bytes()
    current = path.read_bytes() if path.is_file() else b""
    if not data.startswith(current):
        raise PathGuardError(f"Refused: {rel} changed while the conversion ran; nothing was replaced.")
    _todo_lines_ok(rel, data)
    _stamp_first(repo)
    os.replace(staged, path)


def guarded_todo_retire(repo, rel: str) -> None:
    """Remove one Markdown todo file of an earlier version, after `todo convert yes` read the JSONL back the same."""
    rel = normalize_rel(rel)
    if rel not in ONE_X_TODOS + PARKED_TODOS:
        raise PathGuardError(f"Refused: {rel} is not a Markdown todo file the conversion retires.")
    if not repo.is_dir():
        raise PathGuardError("Refused: the project directory does not exist.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    if path.is_file():
        _stamp_first(repo)
        path.unlink()


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        view = view[written:]


ONE_X_RECORDS = re.compile(
    rf"^(?:{_SPECS}/{_SLUG}/(?:build-progress/[^/]+\.md|walk-progress\.md|claims\.md))$"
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


def _move_source(rel: str) -> bool:
    return rel in names.MOVE_FILES + names.PARKED_MOVE_FILES or any(rel.startswith(root + "/")
                                                                     for root in names.MOVE_FROM)


def guarded_move_write(repo, rel: str, data: bytes) -> None:
    """Write one file move-from-1x carries over (2.0.0-alpha.43): a 1.x spec, plan or spec part, a system notes page
    or a design export, as the 1.x text (secret-redacted by the caller). It never writes over a file, and only
    those kinds; a note and its copies go through ``guarded_write``."""
    rel, path = locate(repo, rel)
    kind = classify(rel)
    if kind == "spec" and not rel.endswith(("/spec.md", "/plan.md")):
        raise PathGuardError(f"Refused: {rel} is a generated view; the move writes its events instead.")
    if kind not in ("spec", "spec-part", "system", "design"):
        raise PathGuardError(f"Refused: {rel} is not a path the move from 1.x writes.")
    _no_symlink(repo, rel)
    if path.exists():
        raise PathGuardError(f"Refused: {rel} already exists; the move never writes over a file.")
    if b"\x00" in data:
        raise PathGuardError(f"Refused: {rel} is not UTF-8 text.")
    try:
        data.decode("utf-8")
    except UnicodeError as exc:
        raise PathGuardError(f"Refused: {rel} is not UTF-8 text.") from exc
    _stamp_first(repo)
    atomic_write(path, data)


def guarded_move_retire(repo, rel: str) -> None:
    """Remove one 1.x file move-from-1x carried over (2.0.0-alpha.43), then its empty folders. Only a file under the
    1.x folders the move reads, or one of the 1.x settings files, is ever removed."""
    rel = normalize_rel(rel)
    if not _move_source(rel):
        raise PathGuardError(f"Refused: {rel} is not a 1.x file the move from 1.x retires.")
    if not repo.is_dir():
        raise PathGuardError("Refused: the project directory does not exist.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    if not path.is_file():
        return
    _stamp_first(repo)
    path.unlink()
    root = repo.resolve()
    folder = path.parent
    while folder != root and root in folder.parents and folder.is_dir() and not any(folder.iterdir()):
        if folder.name in (names.LEGACY_1X_DIR, names.LEGACY_1X_PARKED):
            break
        folder.rmdir()
        folder = folder.parent


def guarded_settings_retire(repo) -> None:
    """Remove the pre-alpha.26 settings file, after `settings move yes` read back the same lists. Nothing else."""
    rel = normalize_rel(OLD_SETTINGS)
    if not repo.is_dir():
        raise PathGuardError("Refused: the project directory does not exist.")
    _no_symlink(repo, rel)
    _rel, path = _resolve(repo, rel)
    if path.is_file():
        _stamp_first(repo)
        path.unlink()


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
