"""The starter's verdicts (2.0.0-alpha.18): the model's call per folder or file, and the engine's mechanical checks.

A verdict is ``{"path": "src/", "verdict": "cite", "reason": "product source"}``. A path that ends in ``/`` is a
folder (``./`` is the root); any other path is one file. The most specific entry wins: a file beats its folder, a
deeper folder beats a shallower one. A tracked file with no entry, and no earlier verdict, is cited.

- ``cite``: read in place at the commit read (2.0.0-alpha.19: nothing per file is recorded for it). Always
  possible for a tracked file.
- ``store``: a flat redacted text copy in the note's own folder, only when ``store_problem`` finds nothing; otherwise the
  file is cited and the preview says why.
- ``convert``: a document binary converted to text (``starter_convert``), or the model's own text in ``outcomes``.
- ``leave-out``: nothing written; listed in the preview with its reason.

The preview and the yes both call ``store_problem``, so they never disagree.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.names import TEMP_PREFIX
from crav1_2.schema import FILE_NAME

VERDICTS = ("cite", "store", "convert", "leave-out")
VERDICT_KEYS = ("repo", "path", "verdict", "reason")
# outcomes holds a convert's result only (2.0.0-alpha.18); cite and store are verdicts.
OUTCOME_KEYS = ("outcome", "text_file", "name", "description", "labels")
STORE_MAX_BYTES = 200_000
MAX_REASON = 200
# Words for a file a verdict could not take, shown in the preview and recorded in the manifest.
WHY_BINARY = "a binary is never stored"
WHY_SIZE = f"over the {STORE_MAX_BYTES}-byte store limit"
WHY_NAME = "name cannot be copied"
WHY_CHANGED = "changed since the commit read"
WHY_TEXT = "a text file is stored or cited, not converted"


def parse_verdicts(repo: Path, raw: object, roots: dict[str, str] | None = None) -> list[dict]:
    """The ``verdicts`` list, checked: one entry per path, a known word, a one-line reason with no value in it.

    ``roots`` maps each scanned repo's name to its root (2.0.0-alpha.19). A path is relative to its repo's root;
    ``repo`` names the repo and may be left out when one repo is scanned. With several repos the entry's key is
    ``<repo>:<path>``, the same key the scan gives each file."""
    if raw is None:
        return []
    roots = roots or {}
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
        name = item.get("repo")
        if name is None and len(roots) == 1:
            name = next(iter(roots))
        if roots and name not in roots:
            raise EngineError(f"Refused: the verdict for {path} names its repo ({', '.join(sorted(roots))}).")
        base = Path(roots[name]) if roots and roots[name] else repo
        if not path.endswith("/") and (base / path).is_dir():
            raise EngineError(f"Refused: {path} is a folder; end it with / in verdicts.")
        if len(roots) > 1:
            path = f"{name}:{path}"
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
        out.append({"path": path, "verdict": word, "reason": reason, "repo": name,
                    "rel": path.split(":", 1)[1] if len(roots) > 1 else path})
    return out


def _carries_a_value(text: str) -> bool:
    from crav1_2.redact import secret_finds  # noqa: PLC0415
    from crav1_2.starter_scan import people_finds  # noqa: PLC0415

    return bool(secret_finds(text) or people_finds(text))


def covers(folder: str, path: str) -> bool:
    """Whether a folder entry holds a file. ``./`` (or ``<repo>:./``) holds the files directly in the root only,
    never a prefix of every path (2.0.0-alpha.19); any other folder holds its whole subtree."""
    if folder.endswith("./") and (folder == "./" or folder.endswith(":./")):
        base = folder[:-2]
        return path.startswith(base) and "/" not in path[len(base):]
    return folder.endswith("/") and path.startswith(folder)


def entry_for(path: str, verdicts: list[dict], *, files_only: bool = False) -> dict | None:
    """The most specific entry for a file: its own, else the deepest folder that holds it, else None."""
    exact = next((item for item in verdicts if item["path"] == path), None)
    if exact is not None or files_only:
        return exact
    folders = [item for item in verdicts if covers(item["path"], path)]
    if not folders:
        return None
    return max(folders, key=lambda item: len(item["path"]))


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


# A convert's result: the engine's conversion, or the model's own text in outcomes.
def convert_file(repo: Path, row: dict) -> dict:
    from crav1_2.starter_convert import SUFFIX, convert  # noqa: PLC0415

    folder = Path(tempfile.mkdtemp(prefix=f"{TEMP_PREFIX}starter-"))
    result = convert(repo, row["_abs"], str(folder / (Path(row["path"]).stem + ".out")))
    if not result["converted"]:
        return {"outcome": "left-out", "reason": result.get("reason") or "not converted",
                "description": f"a {row.get('format')} file: {result.get('reason')}"}
    outputs = [Path(path) for path in result["outputs"]]
    suffix = SUFFIX[result["kind"]]
    names = [Path(row["path"]).stem + suffix] if len(outputs) == 1 else [path.name for path in outputs]
    names = [safe_name(name) for name in names]
    note = {"word": "word-for-word check passed", "pdf": "PDF text, compare skipped"}.get(result["kind"], "")
    if result.get("tracked_changes"):
        note = (note + f"; {result['tracked_changes']} tracked changes accepted").lstrip("; ")
    if result.get("comments"):
        note = (note + f"; {len(result['comments'])} comments listed").lstrip("; ")
    return {"outcome": "converted", "texts": [str(path) for path in outputs], "names": names,
            "note": f"to {', '.join(names)}" + (f"; {note}" if note else "")}


def safe_name(name: str) -> str:
    """A flat name the copy takes: other characters become -, leading dots and dashes go (2.0.0-alpha.17)."""
    if copy_name_ok(name):
        return name
    clean = re.sub(r"[^A-Za-z0-9._-]", "-", name).lstrip(".-") or "original"
    if len(clean) > 121:
        stem, ext = (clean.rsplit(".", 1) + [""])[:2]
        clean = stem[: 120 - len(ext)] + "." + ext if ext and len(ext) < 20 else clean[:121]
    return clean if copy_name_ok(clean) else "original-" + clean[:110]


def _labels(root: Path, rows: list[dict]) -> list[dict]:
    from crav1_2.starter_check import labels  # noqa: PLC0415

    return labels(root, rows)


def _svg(root: Path, paths: list[str]) -> list[dict]:
    from crav1_2.starter_check import svg  # noqa: PLC0415

    return svg(root, paths)


def apply_outcome(item: dict, override: object) -> None:
    """A convert's result from ``outcomes``: the model's own text for an image or a PDF, or its call to leave the
    file out after viewing it."""
    if not isinstance(override, dict):
        raise EngineError("Refused: an outcome is an object.")
    extra = sorted(set(override) - set(OUTCOME_KEYS))
    if extra:
        raise EngineError(f"Refused: an outcome has no field {extra[0]}.")
    outcome = override.get("outcome")
    if outcome not in ("converted", "left-out"):
        raise EngineError("Refused: an outcome is converted or left-out, a convert's result. Cite and store are "
                          "verdicts.")
    item.pop("fallback", None)
    if outcome == "left-out":
        item.update(outcome="left-out", note="", description=override.get("description") or item.get("description")
                    or "")
        return
    if override.get("text_file"):
        text_file = Path(str(override["text_file"])).expanduser()
        name = str(override.get("name") or text_file.name)
        if not FILE_NAME.fullmatch(name) or name == "note.md":
            raise EngineError(f"Refused: {name} is not a flat file name.")
        item.update(outcome="converted", texts=[str(text_file)], names=[name], note=f"to {name}")
        problems = []
        if override.get("labels"):
            problems += _labels(Path("/"), [{"diagram": str(text_file), "labels": override["labels"]}])
            if not problems:
                item["note"] += f"; all {len(override['labels'])} labels present"
        if name.lower().endswith(".svg"):
            problems += _svg(Path("/"), [str(text_file)])
        if problems:
            item.update(outcome="left-out", description=f"a {item.get('format') or 'binary'} whose converted text "
                                                          f"failed the check ({problems[0]['what']})")
            return
    if item["outcome"] != "converted" or not item.get("texts"):
        raise EngineError(f"Refused: {item['source']} has no converted text; give text_file.")
