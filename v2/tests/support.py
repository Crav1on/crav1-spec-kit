"""Shared fixtures for the kit 2.0 engine tests."""

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

import samples  # the listed sample names (2.0.0-alpha.48)

V2 = Path(__file__).resolve().parents[1]
if str(V2) not in sys.path:
    sys.path.insert(0, str(V2))

# A git identity for every test (2.0.0-alpha.26): every appended event needs a name in ``for``. A scratch global
# config holds it; a test repo's own user.name still wins, and child processes inherit it through the environment.
TEST_USER = samples.PERSON_A
TEST_EMAIL = "person-a@example.com"
_IDENTITY = Path(tempfile.mkdtemp(prefix="crav1-test-identity-"))
(_IDENTITY / "gitconfig").write_text(f"[user]\n\tname = {TEST_USER}\n\temail = {TEST_EMAIL}\n", encoding="utf-8")
os.environ["GIT_CONFIG_GLOBAL"] = str(_IDENTITY / "gitconfig")
atexit.register(shutil.rmtree, _IDENTITY, True)

from crav1_2 import names as _names  # noqa: E402
from crav1_2.ulid import encode  # noqa: E402

# The content root and its parts (2.0.0-alpha.25), read from the engine so the scratch run can move them. Tests
# name a content path through these, never by spelling it.
# The kit's engine folder before 2.0.0 (2.0.0-alpha.48): tests that build a kit tree in the old layout name it here.
KIT_V2 = _names.KIT_ENGINE_DIRS[-1]
# The kit root (2.0.0-alpha.48): the parent of v2/ before the swap-over, the engine folder itself once it sits at the
# root. The 1.x tree is at the kit root before the swap-over and in v1/ after it.
SWAPPED = V2.name != KIT_V2
REPO = V2 if SWAPPED else V2.parent
ONE_X_TREE = REPO / "v1" if SWAPPED else REPO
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


def make_2_0_spec(root: Path, slug: str, text: str | None = None, label: str | None = None) -> str:
    """Make a fixture spec folder a 2.0 spec (2.0.0-alpha.31): its spec.md keeps the template's status line and
    the log has a ``slice.created`` for the slug. Writes ``text`` (else keeps the spec.md there). Returns the
    slice id. Kit 2.0 creates a spec only through new-spec; fixtures write it directly."""
    from crav1_2.ids import new_id  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.spec_views import STATUS_LINK  # noqa: PLC0415

    path = root / _names.SPECS_DIR / slug / "spec.md"
    if text is None:
        text = path.read_text(encoding="utf-8")
    if STATUS_LINK not in text.splitlines():
        text = text.rstrip("\n") + "\n\n" + STATUS_LINK + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    from crav1_2.ulid import ulid  # noqa: PLC0415

    slice_id = new_id("slice")
    append_events(root, [{"v": 1, "id": ulid(), "at": "2026-11-24T09:00:00+01:00", "by": "engine",
                          "type": "slice.created",
                          "data": {"slice": slice_id, "slug": slug, "label": label or slug.replace("-", " ")}}])
    return slice_id


def open_question(root: Path, slice_id: str, text: str, n: int, *, match: tuple[str, str] | None = None) -> str:
    """Append one ``question.opened`` for a 2.0 spec, and with ``match`` (note, passage) an ``answer.matched`` on
    it by id. Returns the question id."""
    from crav1_2.ids import new_id  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    question = new_id("question")
    events = [{"v": 1, "id": ulid_n(800 + n), "at": f"2026-11-24T10:{n:02d}:00+01:00", "by": "engine",
               "type": "question.opened", "data": {"slice": slice_id, "question": question, "text": text,
                                                   "who": "person A"}}]
    if match:
        events.append({"v": 1, "id": ulid_n(850 + n), "at": f"2026-11-25T12:{n:02d}:00+01:00", "by": "engine",
                       "run": "s-0001", "type": "answer.matched",
                       "data": {"note": match[0], "passage": match[1], "question": question}})
    append_events(root, events)
    return question
