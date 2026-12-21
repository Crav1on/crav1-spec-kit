"""Shared fixtures for the kit 2.0 engine tests."""

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

V2 = Path(__file__).resolve().parents[1]
REPO = V2.parent
if str(V2) not in sys.path:
    sys.path.insert(0, str(V2))

# A git identity for every test (2.0.0-alpha.26): every appended event needs a name in ``for``. A scratch global
# config holds it; a test repo's own user.name still wins, and child processes inherit it through the environment.
TEST_USER = "person A"
TEST_EMAIL = "person-a@example.com"
_IDENTITY = Path(tempfile.mkdtemp(prefix="crav1-test-identity-"))
(_IDENTITY / "gitconfig").write_text(f"[user]\n\tname = {TEST_USER}\n\temail = {TEST_EMAIL}\n", encoding="utf-8")
os.environ["GIT_CONFIG_GLOBAL"] = str(_IDENTITY / "gitconfig")
atexit.register(shutil.rmtree, _IDENTITY, True)

from crav1_2 import names as _names  # noqa: E402
from crav1_2.ulid import encode  # noqa: E402

# The content root and its parts (2.0.0-alpha.25), read from the engine so the scratch run can move them. Tests
# name a content path through these, never by spelling it.
CONTENT = _names.CONTENT_ROOT
SOT = _names.SOT_DIR
SYSTEM = _names.SYSTEM_DIR
VIEWS = _names.VIEWS_DIR
SPECS = _names.SPECS_DIR
DESIGN = _names.DESIGN_DIR


def ulid_n(n: int) -> str:
    return encode(1_700_000_000_000 + n, n + 1)


def temp_dir() -> Path:
    return Path(tempfile.mkdtemp())


def remove(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def snapshot(repo: Path) -> dict[str, bytes]:
    """Every file under ``repo`` and its bytes, for read-only checks."""
    out = {}
    for path in repo.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            out[path.relative_to(repo).as_posix()] = path.read_bytes()
    return out


def note_event(n: int = 1, **data_over) -> dict:
    passage = {
        "id": "p-001",
        "kind": "chat",
        "who": "person A",
        "when": "09:12",
        "quote": "Agreed long term, likely before go-live, not in this slice.",
    }
    data = {
        "note": "2026-11-25-outbound-channel",
        "kinds": ["session", "chat"],
        "date": "2026-11-25",
        "files": ["note.md"],
        "from_sources": None,
        "passages": 1,
        "title": "Outbound messaging channel",
        "added_by": "person A",
        "passage_list": [passage],
    }
    data.update(data_over)
    if "passage_list" in data and data["passage_list"] is not None:
        data["passages"] = len(data["passage_list"])
    return {
        "v": 1,
        "id": ulid_n(n),
        "at": "2026-11-25T11:41:00+01:00",
        "by": "engine",
        "run": "s-0007",
        "type": "note.added",
        "data": data,
    }


def fact_event(n: int = 2, **data_over) -> dict:
    data = {
        "fact": "F-0031",
        "note": "2026-11-25-outbound-channel",
        "passage": "p-001",
        "quote": "Agreed long term, likely before go-live, not in this slice.",
        "weak": "verbal",
    }
    data.update(data_over)
    return {
        "v": 1,
        "id": ulid_n(n),
        "at": "2026-11-25T12:02:10+01:00",
        "by": "crav1-2-gap-finder-agent",
        "run": "s-0008",
        "type": "fact.cited",
        "data": data,
    }
