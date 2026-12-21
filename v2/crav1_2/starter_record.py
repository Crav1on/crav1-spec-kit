"""The starter's own record, ``starter.json`` in the project folder (2.0.0-alpha.19; there since 2.0.0-alpha.26).

Notes own no files. What the starter needs on a rerun lives here, written only by the yes, read by the model
only through the engine (the scan prints ``was:`` from it):

- ``verdicts``: each verdict entry as given, ``{repo, path, verdict, reason}``, a folder or a file;
- ``stored``: each stored or converted file, ``{repo, path, sha256, copy}`` (``copy`` is the flat stored copy in
  its note folder, 2.0.0-alpha.25); a file in no repo has no ``repo`` and its ``path`` is its name;
- ``files``: for a repo with no git only, ``{repo, path, sha256}`` per file the scan listed, so a rerun can say new,
  changed, unchanged and gone. A git repo needs none: the rerun compares the commit in the client repo record.

Same format rules and guard as the client repo record: sorted keys, one entry per line, UTF-8, LF, one trailing newline;
a file that fails ``validate`` is a refusal, never a silent rewrite.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.names import SOT_DIR
from crav1_2.paths import STARTER_JSON
from crav1_2.repos import NAME, lines_json
from crav1_2.schema import LOCATED_COPY

VERDICTS = ("cite", "store", "convert", "leave-out")
KEYS = {
    "verdicts": ({"path", "verdict", "reason"}, {"repo"}),
    "stored": ({"path", "sha256", "copy"}, {"repo"}),
    "files": ({"repo", "path", "sha256"}, set()),
}
_SHA = re.compile(r"^[0-9a-f]{64}$")
# The same rule as a located copy in a note event: flat in its note folder, never the note itself.
_COPY = LOCATED_COPY


def empty() -> dict:
    return {"verdicts": [], "stored": [], "files": []}


def _order(item: dict) -> tuple:
    return (item.get("repo") or "", item["path"], item.get("copy") or "")


def validate(data: object) -> str | None:
    """The one check for the record: None when it holds, else the problem naming the entry."""
    if not isinstance(data, dict) or set(data) != {"v", *KEYS}:
        return "must be an object with v, verdicts, stored and files only."
    if data["v"] != 1:
        return f"has version {data['v']!r}; this engine reads version 1."
    for key, (required, optional) in KEYS.items():
        rows = data[key]
        if not isinstance(rows, list):
            return f"{key} must be a list."
        seen = set()
        for number, row in enumerate(rows, 1):
            where = f"{key} entry {number}"
            if not isinstance(row, dict):
                return f"{where} is not an object."
            extra = sorted(set(row) - required - optional)
            missing = sorted(required - set(row))
            if extra:
                return f"{where} has an unknown key {extra[0]}."
            if missing:
                return f"{where} has no {missing[0]}."
            where += f" ({row['path']})" if isinstance(row["path"], str) else ""
            if not isinstance(row["path"], str) or not row["path"] or row["path"].startswith("/") \
                    or ".." in row["path"].split("/"):
                return f"{where} needs a relative path."
            if "repo" in row and (not isinstance(row["repo"], str) or not NAME.fullmatch(row["repo"])):
                return f"{where} names a repo that is not a lowercase slug."
            if key == "verdicts":
                if row["verdict"] not in VERDICTS:
                    return f"{where} has a verdict that is not cite, store, convert or leave-out."
                if not isinstance(row["reason"], str) or "\n" in row["reason"]:
                    return f"{where} needs a one-line reason."
            if key in ("stored", "files") and (not isinstance(row["sha256"], str) or not _SHA.fullmatch(row["sha256"])):
                return f"{where} has a sha256 that is not 64 hex characters."
            if key == "stored" and (not isinstance(row["copy"], str) or not _COPY.fullmatch(row["copy"])):
                return f"{where} has a copy that is not {SOT_DIR}/<note id>/<file name>."
            mark = _order(row)
            if mark in seen:
                return f"{where} is repeated."
            seen.add(mark)
        if [_order(row) for row in rows] != sorted(_order(row) for row in rows):
            return f"{key} must be sorted by repo and path."
    return None


def parse(text: str) -> dict:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError("is not valid JSON.") from exc
    found = validate(data)
    if found:
        raise ValueError(found)
    return {key: [dict(row) for row in data[key]] for key in KEYS}


def read(project: Path) -> dict | None:
    """The record as stored, or None when there is none yet. A file that fails the check is refused."""
    path = Path(project) / STARTER_JSON
    if not path.is_file():
        return None
    try:
        return parse(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise EngineError(f"Refused: {STARTER_JSON} {exc if isinstance(exc, ValueError) else 'is not UTF-8 text.'} "
                          "Restore it from git. The engine never rewrites it silently.") from exc


def to_bytes(record: dict) -> bytes:
    data = {key: sorted(({k: v for k, v in row.items() if v is not None} for row in record.get(key) or []),
                        key=_order) for key in KEYS}
    return lines_json({"v": 1, **data})


def problem(text: str) -> str | None:
    """For the guarded write: None when ``text`` is a valid record in the stored form."""
    try:
        record = parse(text)
    except ValueError as exc:
        return str(exc)
    if to_bytes(record).decode("utf-8") != text:
        return "is not in the stored form (sorted keys, one entry per line)."
    return None


def verdicts_of(record: dict | None, repo: str | None) -> list[dict]:
    """The recorded verdict entries of one repo, as ``{path, verdict, reason}``."""
    return [{"path": row["path"], "verdict": row["verdict"], "reason": row["reason"]}
            for row in (record or empty())["verdicts"] if row.get("repo") == repo]


def replace(rows: list[dict], new: list[dict], key=_order) -> list[dict]:
    """``rows`` with each of ``new`` in place of the row with the same key."""
    out = {key(row): row for row in rows}
    for row in new:
        out[key(row)] = row
    return sorted(out.values(), key=_order)
