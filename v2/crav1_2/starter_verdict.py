"""The starter's verdicts (2.0.0-alpha.18): the model's call per folder or file, and the engine's mechanical checks.

A verdict is ``{"path": "src/", "verdict": "cite", "reason": "product source"}``. A path that ends in ``/`` is a
folder (``./`` is the root); any other path is one file. The most specific entry wins: a file beats its folder, a
deeper folder beats a shallower one. A tracked file with no entry, and no earlier verdict, is cited.

- ``cite``: read in place; path, commit and SHA-256 go in the manifest. Always possible for a tracked file.
- ``store``: a text original under ``sot/originals/``, only when ``store_problem`` finds nothing; otherwise the
  file is cited and the preview says why.
- ``convert``: a document binary converted to text (``starter_convert``), or the model's own text in ``outcomes``.
- ``leave-out``: nothing written; listed in the preview with its reason.

The preview and the yes both call ``store_problem``, so they never disagree.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2.errors import EngineError

VERDICTS = ("cite", "store", "convert", "leave-out")
VERDICT_KEYS = ("path", "verdict", "reason")
STORE_MAX_BYTES = 200_000
MAX_REASON = 200
# Words for a file a verdict could not take, shown in the preview and recorded in the manifest.
WHY_BINARY = "a binary is never stored"
WHY_SIZE = f"over the {STORE_MAX_BYTES}-byte store limit"
WHY_NAME = "name cannot be copied"
WHY_CHANGED = "changed since the commit read"
WHY_TEXT = "a text file is stored or cited, not converted"


def parse_verdicts(repo: Path, raw: object) -> list[dict]:
    """The ``verdicts`` list, checked: one entry per path, a known word, a one-line reason with no value in it."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise EngineError("Refused: verdicts is a list of {path, verdict, reason}.")
    out, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise EngineError("Refused: a verdict is an object with path, verdict and reason.")
        extra = sorted(set(item) - set(VERDICT_KEYS))
        if extra:
            raise EngineError(f"Refused: a verdict has no field {extra[0]}. Fields: {', '.join(VERDICT_KEYS)}.")
        path = item.get("path")
        if not isinstance(path, str) or not path.strip() or path.startswith("/") or ".." in path.split("/"):
            raise EngineError("Refused: a verdict path is a repo path: a folder ending in / or one file.")
        if path != "./" and path.startswith("./"):
            path = path[2:]
        if not path.endswith("/") and (repo / path).is_dir():
            raise EngineError(f"Refused: {path} is a folder; end it with / in verdicts.")
        word = item.get("verdict")
        if word not in VERDICTS:
            raise EngineError(f"Refused: the verdict for {path} is {', '.join(VERDICTS[:-1])} or {VERDICTS[-1]}.")
        reason = item.get("reason")
        reason = "" if reason is None else str(reason)
        reason = " ".join(reason.split()) if "\n" not in reason and "\r" not in reason else None
        if reason is None or len(reason) > MAX_REASON:
            raise EngineError(f"Refused: the reason for {path} is one line of at most {MAX_REASON} characters.")
        if not reason and word != "cite" and path.endswith("/"):
            raise EngineError(f"Refused: the verdict {word} on the folder {path} needs a one-line reason.")
        if reason and _carries_a_value(reason):
            raise EngineError(f"Refused: the reason for {path} carries personal data or a secret. Say what the "
                              "file is for, never what it holds.")
        if path in seen:
            raise EngineError(f"Refused: {path} has two verdicts.")
        seen.add(path)
        out.append({"path": path, "verdict": word, "reason": reason})
    return out


def _carries_a_value(text: str) -> bool:
    from crav1_2.redact import secret_finds  # noqa: PLC0415
    from crav1_2.starter_scan import people_finds  # noqa: PLC0415

    return bool(secret_finds(text) or people_finds(text))


def entry_for(path: str, verdicts: list[dict], *, files_only: bool = False) -> dict | None:
    """The most specific entry for a file: its own, else the deepest folder that holds it, else None."""
    exact = next((item for item in verdicts if item["path"] == path), None)
    if exact is not None or files_only:
        return exact
    folders = [item for item in verdicts if item["path"].endswith("/")
               and (item["path"] == "./" or path.startswith(item["path"]))]
    if not folders:
        return None
    return max(folders, key=lambda item: 0 if item["path"] == "./" else len(item["path"]))


def store_problem(row: dict) -> str | None:
    """Why a file cannot be stored, or None. The one mechanical check the preview and the yes share: tracked and
    committed (or named in paths, or read outside git), text, at most ``STORE_MAX_BYTES``, a name the copy takes."""
    if not row["text"]:
        return WHY_BINARY
    if row["size"] > STORE_MAX_BYTES:
        return WHY_SIZE
    if row.get("origin") == "tracked" and not row.get("committed"):
        return WHY_CHANGED
    if row.get("origin") in ("tracked", "walked") and not copy_name_ok(Path(row["path"]).name):
        return WHY_NAME
    return None


def copy_name_ok(name: str) -> bool:
    from crav1_2.add_to_sot import copy_name_ok as ok  # noqa: PLC0415  the yes runs this same check

    return ok(name)


def citable(row: dict) -> bool:
    """A file that can be read in place: tracked by git, or inside a project with no git. A file from outside the
    project, or one git does not track that was named in paths, has no commit to cite."""
    return row.get("origin") in ("tracked", "walked")
