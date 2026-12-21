"""The system notes' one writer (2.0.0-alpha.29, A1 D11, A2 D5).

Every page under the system notes folder (``names.SYSTEM_DIR``) is written by ``write_system_page`` and nothing
else: the system picture (``add-to-sot system-picture``), the generated client repos page (``repos.md``,
2.0.0-alpha.26) and design go-ahead's architecture page and decision records.

The writer refuses any path outside the system notes folder: the 1.x system folder and a root SoT folder
(``names.REFUSED_CONTENT``), and any other folder. A hand-written ``## Confirmed`` section is never changed: a picture keeps the one already in the
file, and go-ahead keeps its own rule (it refuses a write that would change the section, and any 1.x mark).
A generated page keeps the generated-view guard (the header, and never over an authored file).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.names import SYSTEM_DIR
from crav1_2.paths import PathGuardError, normalize_rel, system_rel

PICTURE = system_rel("picture.md")
KINDS = ("page", "generated", "goahead")
_CONFIRMED = re.compile(r"^## Confirmed[ \t]*\n(?:.*?)(?=^## |\Z)", re.S | re.M)
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()/-]{0,80}$")


def system_path(rel: str) -> str:
    """``rel`` normalized, when it is a page under the system notes folder; refused otherwise."""
    try:
        rel = normalize_rel(rel)
    except PathGuardError as exc:
        raise EngineError(str(exc)) from exc
    if not rel.startswith(SYSTEM_DIR + "/") or not rel.endswith(".md"):
        raise EngineError(f"Refused: {rel} is not a system notes page. The system notes live under {SYSTEM_DIR}/ "
                          "only.")
    return rel


def keep_confirmed(old: str, new: str) -> str:
    """``new`` with the ``## Confirmed`` section of ``old`` kept as it is: in place of the new one, or at the end."""
    found = _CONFIRMED.search(old)
    if not found:
        return new
    section = found.group(0)
    if not section.endswith("\n"):
        section += "\n"
    if _CONFIRMED.search(new):
        return _CONFIRMED.sub(lambda _match: section, new, count=1)
    return new.rstrip("\n") + "\n\n" + section


def write_system_page(repo: Path, name: str, body: str | bytes, *, kind: str = "page") -> str:
    """Write one system notes page and return its path. ``kind``: ``page`` (an authored page such as the system
    picture: a hand-written Confirmed section stays), ``generated`` (a generated view such as repos.md) or
    ``goahead`` (design go-ahead's pages, with go-ahead's guard)."""
    from crav1_2 import paths  # noqa: PLC0415  the guarded writes

    if kind not in KINDS:
        raise ValueError(kind)
    rel = system_path(name)
    data = body.encode("utf-8") if isinstance(body, str) else body
    if kind == "generated":
        paths.guarded_view_write(repo, rel, data)
    elif kind == "goahead":
        paths.guarded_goahead_write(repo, rel, data)
    else:
        path = Path(repo) / rel
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        paths.guarded_write(repo, rel, keep_confirmed(old, data.decode("utf-8")).encode("utf-8"))
    return rel


# The system picture ---------------------------------------------------------------------------------------------


def picture_body(picture: object) -> str:
    """The picture page from the JSON picture: ``components`` (each ``name`` and optional ``what``), ``links``
    (each ``from``, ``to`` and optional ``how``) and an optional ``mermaid`` block."""
    if not isinstance(picture, dict):
        raise EngineError("Refused: system-picture reads one JSON object: components, links, and optional mermaid.")
    extra = set(picture) - {"components", "links", "mermaid", "title"}
    if extra:
        raise EngineError(f"Refused: system-picture has no field {sorted(extra)[0]}. Fields: components, links, "
                          "mermaid, title.")
    components = picture.get("components")
    if not isinstance(components, list) or not components:
        raise EngineError("Refused: system-picture needs at least one component.")
    names = []
    lines = [f"# {_one_line(picture.get('title'), 'title') or 'System picture'}", "",
             "The parts of the system and how they connect, as captured with add-to-sot system-picture.", "",
             "## Components", ""]
    for row in components:
        if not isinstance(row, dict) or set(row) - {"name", "what"}:
            raise EngineError("Refused: a component is {\"name\": ..., \"what\": ...}.")
        name = _one_line(row.get("name"), "a component name")
        if not name or not _NAME.fullmatch(name):
            raise EngineError(f"Refused: {name or 'a component'} is not a component name.")
        if name in names:
            raise EngineError(f"Refused: the component {name} is repeated.")
        names.append(name)
        what = _one_line(row.get("what"), "what")
        lines.append(f"- **{name}**" + (f": {what}" if what else ""))
    lines += ["", "## Links", ""]
    links = picture.get("links") or []
    if not isinstance(links, list):
        raise EngineError("Refused: links is a list of {\"from\", \"to\", \"how\"}.")
    for row in links:
        if not isinstance(row, dict) or set(row) - {"from", "to", "how"}:
            raise EngineError("Refused: a link is {\"from\": ..., \"to\": ..., \"how\": ...}.")
        for end in ("from", "to"):
            if row.get(end) not in names:
                raise EngineError(f"Refused: the link {end} {row.get(end)!r} is not a component.")
        how = _one_line(row.get("how"), "how")
        lines.append(f"- {row['from']} → {row['to']}" + (f": {how}" if how else ""))
    if not links:
        lines.append("(none)")
    mermaid = picture.get("mermaid")
    if mermaid is not None:
        if not isinstance(mermaid, str) or not mermaid.strip() or "```" in mermaid:
            raise EngineError("Refused: mermaid is the diagram text, without the ``` fence.")
        lines += ["", "## Diagram", "", "```mermaid", mermaid.strip("\n"), "```"]
    return "\n".join(lines) + "\n"


def _one_line(value: object, what: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str) or "\n" in value or "\r" in value:
        raise EngineError(f"Refused: {what} must be one line.")
    return value.strip()


def system_picture(repo: Path, words: list[str], payload: dict | None) -> dict:
    """``add-to-sot system-picture [dry-run]``: write the picture page and append one note pointing at it."""
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415  the one note write path

    dry = "dry-run" in words
    extra = [word for word in words if word not in ("system-picture", "dry-run", "verbose")]
    if extra:
        raise EngineError(f"Refused: system-picture takes dry-run only, not {extra[0]}.")
    payload = dict(payload or {})
    picture = payload.pop("picture", None)
    if picture is None:
        raise EngineError("Refused: system-picture reads {\"picture\": {\"components\": [...], \"links\": [...], "
                          "\"mermaid\": \"...\"}}.")
    body = picture_body(picture)
    path = Path(repo) / PICTURE
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    page = keep_confirmed(old, body)
    count = len(picture["components"])
    links = len(picture.get("links") or [])
    note = {
        "title": payload.pop("title", None) or "System picture",
        "slug": payload.pop("slug", None) or "system-picture",
        "extractor": {"passages": [{"kind": "document", "who": "system picture", "quote": (
            f"The system picture at {PICTURE} has {count} component{'s' if count != 1 else ''} and {links} "
            f"link{'s' if links != 1 else ''}.")}]},
        "originals": [],
        **payload,
    }
    # The note is checked first (a dry run writes nothing), then the page, then the note: a refusal writes nothing.
    result = add_to_sot(repo, ["from-document", "dry-run"], json.loads(json.dumps(note)))
    if not dry and result.get("card_text"):
        return result
    if not dry:
        write_system_page(repo, PICTURE, page)
        result = add_to_sot(repo, ["from-document"], note)
        result["paths"] = [PICTURE, *(result.get("paths") or [])]
    result["picture"] = PICTURE
    result["picture_markdown"] = page
    return result
