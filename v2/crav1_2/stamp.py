"""The engine stamp: `engine.json` in the project folder says which engine version last used the repo (2.0.0-alpha.10).

Writers refresh, readers warn. Every guarded write into a project (the
funnels in ``crav1_2.paths``) calls ``on_write`` first. When the running
engine is newer than the stamp, the stamp's version field is rewritten in
the same run, and the CLI adds one line to the ending. When the running
engine is older, nothing is written and the ending says so. A word that
writes nothing gets one warning line with the exact ``stamp yes`` command.

The write changes only the version value (other fields, their order, and
the file's line endings stay), goes through a temporary file and a rename,
and refuses a stamp it cannot read instead of overwriting it.
"""

from __future__ import annotations

import difflib
import fnmatch
import json
import os
import re
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.names import PROJECT_DIR
from crav1_2.version import ENGINE, SCHEMA, version_key

STAMP = f"{PROJECT_DIR}/engine.json"
FIELD = "engine"
SHOWN = f"`{STAMP}`"

# Per run, per project: what happened to the stamp. The CLI reads it once for the ending.
_NOTES: dict[str, dict] = {}


def _key(repo: Path) -> str:
    try:
        return str(Path(repo).resolve())
    except OSError:
        return str(repo)


def reset() -> None:
    _NOTES.clear()


def take(repo: Path) -> dict | None:
    """The note this run left for ``repo`` (refreshed or older), and forget it."""
    return _NOTES.pop(_key(repo), None)


def compare(stamped: str) -> str:
    """``stale`` (this engine is newer), ``older`` (this engine is older), or ``same``."""
    running = version_key(ENGINE)
    found = version_key(stamped)
    if running is None or found is None:
        raise EngineError(f"Refused: {stamped!r} is not an engine version.")
    if running > found:
        return "stale"
    if running < found:
        return "older"
    return "same"


def _refused(reason: str) -> EngineError:
    return EngineError(
        f"Refused: {SHOWN} cannot be read ({reason}). The engine left it as it is and wrote nothing. "
        f"Restore it with `git checkout -- {STAMP}`."
    )


def read(repo: Path) -> dict | None:
    """The stamp as it is on disk, or None when there is none. A stamp it cannot read is refused."""
    path = Path(repo) / PROJECT_DIR / "engine.json"
    if not path.is_file():
        return None
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        raise _refused("not UTF-8") from None
    try:
        body = json.loads(text)
    except json.JSONDecodeError:
        raise _refused("not JSON") from None
    if not isinstance(body, dict):
        raise _refused("not a JSON object")
    if version_key(body.get(FIELD)) is None:
        raise _refused(f'no "{FIELD}" version')
    return {"text": text, "body": body, "version": body[FIELD]}


# Line endings ---------------------------------------------------------------


def file_eol(text: str) -> str | None:
    """The ending a file already uses: the more common one, CRLF on a tie. None with no line end."""
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    if crlf == 0 and lf == 0:
        return None
    return "\r\n" if crlf >= lf else "\n"


def _attr_eol(repo: Path) -> str | None:
    """The `eol` the repo-root .gitattributes sets for the stamp path. The last matching line wins."""
    path = Path(repo) / ".gitattributes"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return None
    found = None
    name = STAMP.rsplit("/", 1)[-1]
    for line in lines:
        words = line.strip().split()
        if not words or words[0].startswith("#"):
            continue
        pattern, attrs = words[0], words[1:]
        if "/" in pattern.rstrip("/"):
            hit = fnmatch.fnmatchcase(STAMP, pattern.lstrip("/"))
        else:
            hit = fnmatch.fnmatchcase(name, pattern)
        if not hit:
            continue
        for attr in attrs:
            if attr in ("eol=crlf", "eol=lf"):
                found = "\r\n" if attr == "eol=crlf" else "\n"
            elif attr in ("-text", "binary", "!eol", "-eol"):
                found = None
    return found


def _events_eol(repo: Path) -> str | None:
    path = Path(repo) / PROJECT_DIR / "events.jsonl"
    try:
        data = path.read_bytes()
    except OSError:
        return None
    crlf = data.count(b"\r\n")
    lf = data.count(b"\n") - crlf
    if crlf == lf:
        return None
    return "\r\n" if crlf > lf else "\n"


def repo_eol(repo: Path) -> str:
    """The ending for a new stamp: .gitattributes `eol`, else the event log's, else the platform's."""
    return _attr_eol(repo) or _events_eol(repo) or os.linesep


def _with_eol(text: str, eol: str) -> str:
    return re.sub(r"\r?\n", lambda _m: eol, text)


# Writing ------------------------------------------------------------------------


def new_payload(repo: Path) -> bytes:
    body = {FIELD: ENGINE, "schema": SCHEMA}
    return _with_eol(json.dumps(body, indent=2) + "\n", repo_eol(repo)).encode("utf-8")


def refreshed_text(current: dict) -> str:
    """The stamp text with only the version value changed. Every other byte stays."""
    text, old = current["text"], current["version"]
    pattern = re.compile(r'("' + FIELD + r'"\s*:\s*")' + re.escape(old) + r'(")')
    want = dict(current["body"])
    want[FIELD] = ENGINE
    if len(pattern.findall(text)) == 1:
        out = pattern.sub(lambda m: m.group(1) + ENGINE + m.group(2), text)
        try:
            if json.loads(out) == want:
                return out
        except json.JSONDecodeError:
            pass
    # A layout the one-value swap cannot read: dump the same fields in the same order.
    eol = file_eol(text) or "\n"
    return _with_eol(json.dumps(want, indent=2, ensure_ascii=False) + "\n", eol)


def diff_lines(before: str, after: str) -> list[str]:
    """The changed lines only, as `- old` and `+ new`."""
    out = []
    for line in difflib.ndiff(before.splitlines(), after.splitlines()):
        if line[:2] in ("- ", "+ "):
            out.append(line)
    return out


def refresh(repo: Path) -> dict | None:
    """Bring a stale stamp up to this engine. Never downgrades. Returns the note, or None when nothing to do."""
    current = read(repo)
    if current is None:
        return None
    state = compare(current["version"])
    if state == "same":
        return None
    key = _key(repo)
    if state == "older":
        note = {"kind": "older", "stamp": current["version"], "engine": ENGINE}
        _NOTES.setdefault(key, note)
        return note
    from crav1_2.paths import guarded_write

    guarded_write(repo, STAMP, refreshed_text(current).encode("utf-8"))
    note = {"kind": "refreshed", "from": current["version"], "to": ENGINE}
    previous = _NOTES.get(key)
    if previous and previous.get("kind") == "refreshed":
        note["from"] = previous["from"]
    _NOTES[key] = note
    return note


def on_write(repo: Path) -> None:
    """Called by every guarded write before it writes. A stamp it cannot read stops the write."""
    refresh(repo)


# Lines for the ending ---------------------------------------------------------------


def command(repo_word: str | None = None) -> str:
    tail = ""
    if repo_word:
        shown = f'"{repo_word}"' if any(ch.isspace() for ch in repo_word) else repo_word
        tail = f" repo {shown}"
    return f"`python -m crav1_2 stamp yes{tail}`"


def note_line(note: dict) -> str:
    if note["kind"] == "refreshed":
        return f"Engine stamp: {note['from']} to {note['to']} (one line in {SHOWN})."
    return (
        f"Engine stamp: this repo was last used by engine {note['stamp']}, newer than this engine "
        f"({note['engine']}). The stamp was not changed; install the newer engine."
    )


def reader_line(repo: Path, repo_word: str | None = None) -> str | None:
    """The one warning a run that wrote nothing prints, or None when the stamp is current or absent."""
    try:
        current = read(repo)
    except EngineError as exc:
        return "Engine stamp: " + exc.message.removeprefix("Refused: ")
    if current is None:
        return None
    state = compare(current["version"])
    if state == "same":
        return None
    if state == "older":
        return note_line({"kind": "older", "stamp": current["version"], "engine": ENGINE})
    return (
        f"Engine stamp: {SHOWN} says {current['version']}; this engine is {ENGINE}. "
        f"Refresh it (one line): {command(repo_word)}"
    )


def stamp_word(repo: Path, args: list[str], repo_word: str | None = None) -> dict:
    """`stamp [yes]`. Dry by default: shows the one-line change. `yes` writes it."""
    if args not in ([], ["yes"]):
        raise EngineError("Refused: stamp takes no words, or `yes` to write the change.")
    if not (Path(repo) / PROJECT_DIR / "engine.json").is_file():
        raise EngineError("Refused: run init first.")
    current = read(repo)
    state = compare(current["version"])
    out: dict = {"wrote": False, "stamp": current["version"], "engine": ENGINE, "state": state}
    if state == "same":
        out["ending"] = f"Run next: nothing needed; the stamp already says {ENGINE}.\n"
        return out
    if state == "older":
        out["ending"] = (
            "Run next:\n"
            f"This engine ({ENGINE}) is older than the one that last used this repo ({current['version']}). "
            "Install the newer engine; the stamp stays as it is.\n"
        )
        return out
    after = refreshed_text(current)
    out["diff"] = diff_lines(current["text"], after)
    out["text"] = "\n".join(out["diff"]) + "\n"
    if args == ["yes"]:
        refresh(repo)
        out["wrote"] = [STAMP]
        out["ending"] = "Run next: nothing needed now.\n"
        return out
    out["ending"] = (
        "Run next:\n"
        f"Write this one-line change to {SHOWN}:\n"
        f"{command(repo_word)}\n"
    )
    return out
