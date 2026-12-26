"""The folder lint (C001, Folder Decisions 1 to 3; 2.0.0-alpha.50).

One shape for a 2.0 project: the visible content root (``crav1/``) holds only its four parts, ``crav1/sot/``, ``views/``,
``specs/`` and ``design/``, and the machine state (the event log, the settings, the sessions, the snapshot and the
engine stamp) sits in the project folder (``.crav1/``). The path guard refuses a write outside that shape
(``crav1_2.paths``); this lint reads what is on disk and names anything outside it, so a folder made by hand or by an
older build is found. It reads only, and the ``lint`` word adds its findings to the log checks.

Found:

- a folder or file at the top of the content root that is not one of its four parts;
- machine state under the content root: an event log, a settings file, a snapshot, an engine stamp or a sessions folder;
- an ``originals`` folder anywhere under the content root (stored copies sit flat in their note folder);
- a root SoT folder at the repo root (the layout before alpha.25, which the guard refuses).
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import names

PARTS = tuple(part.rsplit("/", 1)[-1] for part in (names.SOT_DIR, names.VIEWS_DIR, names.SPECS_DIR, names.DESIGN_DIR))
MACHINE_FILES = ("events.jsonl", "events.local.jsonl", "settings.json", "settings.local.json", "snapshot.json",
                 "engine.json", "todos.jsonl", "todos.local.jsonl", "repos.json", "starter.json")
MACHINE_DIRS = ("sessions",)
ROOT_SOT = "sot"


def folder_problems(repo: Path) -> list[dict]:
    """Every path outside the one folder shape, as lint findings (``code``, ``message``). Reads only."""
    repo = Path(repo)
    root = repo / names.CONTENT_ROOT
    out: list[dict] = []

    def add(code: str, message: str) -> None:
        out.append({"code": code, "message": message})

    if (repo / ROOT_SOT).is_dir():
        add("folder-shape", f"`{ROOT_SOT}/` sits at the repo root; the source of truth lives in `{names.SOT_DIR}/`.")
    if not root.is_dir():
        return out
    tops = [root, *(root / part for part in PARTS if (root / part).is_dir())]
    for child in sorted(root.iterdir(), key=lambda path: path.name):
        if child.name.startswith(".") or child.name in PARTS or _machine(child):
            continue
        add("folder-shape", f"`{names.CONTENT_ROOT}/{child.name}` is outside the one shape; "
                            f"`{names.CONTENT_ROOT}/` holds only {', '.join(f'`{part}/`' for part in PARTS)}.")
    for top in tops:  # machine state at the top of the content root or of one of its parts
        for child in sorted(top.iterdir(), key=lambda path: path.name):
            if _machine(child):
                add("machine-state", f"`{child.relative_to(repo).as_posix()}` is machine state; it belongs in "
                                     f"`{names.PROJECT_DIR}/`, not under `{names.CONTENT_ROOT}/`.")
    for path in sorted(root.rglob(names.REFUSED_SEGMENT)):
        if path.is_dir():
            add("folder-shape", f"`{path.relative_to(repo).as_posix()}` is an originals folder; stored copies sit "
                                "flat in their note folder.")
    return out


def _machine(path: Path) -> bool:
    return (path.is_file() and path.name in MACHINE_FILES) or (path.is_dir() and path.name in MACHINE_DIRS)
