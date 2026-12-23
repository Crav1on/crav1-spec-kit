"""``add-to-sot import-file <file> [yes]`` (2.0.0-alpha.44, C050, A11 D7): an edited export comes back through capture.

A file someone outside the kit filled in or edited (an export's ``.md``, its ``.docx``, its ``.pdf`` when a PDF tool
is installed, or a known format: ``.yaml``, ``.json``) is read back as one ``from-document`` note, through the
add-to-sot capture path, with a flat secret-redacted text copy beside ``note.md``. The file itself is never copied:
a ``.docx`` or ``.pdf`` stays where it is, outside git.

The export is recognised by its name: ``<name>-<YYYY-MM-DD>-<kind>.<suffix>`` as the export writes it to the
Downloads folder, or ``<design>/<topic>/exports/<YYYY-MM-DD>-<kind>.md`` in git. Its kind says what it came from:
``short``, ``technical`` and ``design`` from a design topic, ``feature``, ``plan`` and ``requirements...`` from a
2.0 spec. The lines are compared with the export as the kit writes it now (for a proposal, the ``.md`` kept in git
on that day when it is there): only the changed or added lines become the note's passages. An unknown file is
captured whole, one passage per line.

Then it offers the spec skill's ``link-notes`` for the changed lines, on the spec it came from when it knows one. It
never edits a spec, a plan or a design. A proposal's note is linked into its design topic with the capture's
``design`` field (alpha.40): no new event type or field. Without ``yes`` it shows the note and writes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import names
from crav1_2.errors import EngineError

KINDS = ("short", "technical", "design", "feature", "plan", "requirements-ears", "requirements-openspec",
         "requirements-bmad", "requirements")
SUFFIXES = (".md", ".docx", ".pdf", ".yaml", ".json", ".txt")
_KIND = "|".join(sorted(KINDS, key=len, reverse=True))
DOWNLOADED = re.compile(rf"^(?P<name>[a-z0-9]+(?:-[a-z0-9]+)*?)-(?P<date>\d{{4}}-\d{{2}}-\d{{2}})-(?P<kind>{_KIND})"
                        r"(?:-\d+)?\.(?P<ext>md|docx|pdf|yaml|json)$")
KEPT = re.compile(rf"^(?P<date>\d{{4}}-\d{{2}}-\d{{2}})-(?P<kind>{_KIND})(?:-\d+)?\.md$")
DESIGN_KINDS = ("short", "technical", "design")
MAX_PASSAGES = 500
USAGE = "add-to-sot import-file <file> [yes]"
WHO = "the person who edited the export"


def recognise(path: Path) -> dict | None:
    """What an export file came from, by its name and place: {name, date, kind}, or None."""
    found = DOWNLOADED.fullmatch(path.name)
    if found:
        return {"name": found.group("name"), "date": found.group("date"), "kind": found.group("kind")}
    kept = KEPT.fullmatch(path.name)
    if kept and path.parent.name == "exports" and path.parent.parent.parent.name == names.DESIGN_DIR.split("/")[-1]:
        return {"name": path.parent.parent.name, "date": kept.group("date"), "kind": kept.group("kind")}
    return None


def file_text(project: Path, path: Path) -> str:
    """The file as text: as it is, or a Word file as Markdown, or a PDF through the PDF tool. Never the binary."""
    data = path.read_bytes()
    if len(data) > 5_000_000:
        raise EngineError(f"Refused: {path.name} is too large to import.")
    if b"\x00" not in data:
        try:
            return data.decode("utf-8")
        except UnicodeError:
            pass
    import shutil  # noqa: PLC0415
    import tempfile  # noqa: PLC0415

    from crav1_2.starter_convert import convert  # noqa: PLC0415  the capture's own converter

    folder = Path(tempfile.mkdtemp(prefix=f"{names.TEMP_PREFIX}import-"))
    try:
        result = convert(project, str(path), str(folder / (path.stem + ".out")))
        if not result["converted"] or len(result["outputs"]) != 1:
            raise EngineError(f"Refused: {path.name} has no faithful text form here "
                              f"({result.get('reason') or 'more than one part'}). Nothing was written; save it as "
                              ".md or .docx and import that.")
        return Path(result["outputs"][0]).read_text(encoding="utf-8")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _norm(line: str) -> str:
    line = re.sub(r"^\s*(?:#{1,6}\s+|[-*+]\s+|\d+\.\s+)", "", line)
    return " ".join(line.replace("**", "").replace("`", "").split())


def _source_text(project: Path, found: dict, state: dict) -> tuple[str | None, dict]:
    """The export as the kit writes it now, and where it came from: {design, slug}."""
    from crav1_2 import export  # noqa: PLC0415

    kind, name = found["kind"], found["name"]
    if kind in DESIGN_KINDS:
        from crav1_2.design import resolve  # noqa: PLC0415

        design = resolve(state, name)
        if design is None:
            return None, {}
        kept = Path(project) / export.exports_rel(name) / f"{found['date']}-{kind}.md"
        if kept.is_file():
            return kept.read_text(encoding="utf-8"), {"design": design}
        if kind == "design":
            raw, title = export.design_document(state, design), export.feature_name(name)
        else:
            short, tech, title = export.proposal_documents(state, design)
            raw = short if kind == "short" else tech
        return export.plain_markdown(export.redacted(raw)[0])[0], {"design": design}
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    if not_2_0_reason(project, name):
        return None, {}
    if kind in ("feature", "plan"):
        try:
            raw, _title = export.spec_document(project, name, "spec" if kind == "feature" else kind)
        except EngineError:
            return None, {"slug": name}
        return export.plain_markdown(export.redacted(raw)[0])[0], {"slug": name}
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    clean = export.redacted((Path(project) / spec_rel(name)).read_text(encoding="utf-8"))[0]
    rows, _left = export._plain_rows(export.requirement_lines(clean))
    title = export._spec_title(clean, name)
    texts = [export.spec_format(name, title, rows, word) for word in export.SPEC_FORMATS]
    return "\n".join(texts), {"slug": name}


def changed_lines(text: str, before: str | None) -> list[str]:
    """The lines of ``text`` that the export did not have, in order, each once. With no export, every line."""
    seen = {_norm(line) for line in (before or "").splitlines()}
    out, kept = [], set()
    for line in text.splitlines():
        body = _norm(line)
        if not body or body in kept or (before is not None and body in seen):
            continue
        if re.fullmatch(r"[|:\s-]+", body):
            continue
        kept.add(body)
        out.append(body)
    return out


def _copy_name(path: Path) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", path.stem).strip("-._") or "import"
    suffix = path.suffix.lower() if path.suffix.lower() in (".md", ".yaml", ".json", ".txt") else ".md"
    return f"{stem[:100]}{suffix}"


def import_file(project: Path, args: list[str]) -> dict:
    """``add-to-sot import-file <file> [yes]``."""
    from crav1_2 import words as wt  # noqa: PLC0415
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415
    from crav1_2.intake import resolve_source_file  # noqa: PLC0415
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415

    project = Path(project)
    require_init(project)
    yes = "yes" in args
    rest = [word for word in args if word != "yes"]
    if len(rest) != 1:
        raise EngineError(f"Refused: import-file takes one file. Words: {USAGE}.")
    path = resolve_source_file(project, rest[0])
    if path.suffix.lower() not in SUFFIXES:
        raise EngineError(f"Refused: {path.name} is not a file import-file reads: .md, .docx, .pdf, .yaml, .json or "
                          ".txt.")
    text = file_text(project, path)
    state = show_state(project)
    found = recognise(path)
    before, source = _source_text(project, found, state) if found else (None, {})
    lines = changed_lines(text, before)
    shown = path.name
    if not lines:
        return {"wrote": False, "paths": [], "text": f"{shown} has no line the export did not have. Nothing was "
                                                     "captured; wrote nothing.\n",
                "ending": "Run next: nothing needed now.\n"}
    if len(lines) > MAX_PASSAGES:
        raise EngineError(f"Refused: {shown} has {len(lines)} changed lines; a note keeps at most {MAX_PASSAGES}.")
    # The speaker is a role: the capture refuses the person running it as a speaker (added_by is that person).
    who = WHO
    what =(f"edited {found['kind']} export of {found['name']}" if found else f"imported file {path.stem}")
    payload = {
        "title": f"Edited export: {found['name']} {found['kind']}" if found else f"Imported file: {path.stem}",
        "originals": [{"name": _copy_name(path), "text": text}],
        "extractor": {"passages": [{"kind": "document", "who": who, "quote": line} for line in lines]},
    }
    if source.get("design"):
        payload["design"] = source["design"]
    out = add_to_sot(project, ["from-document"] + ([] if yes else ["dry-run"]), payload)
    slug = source.get("slug")
    said = (f"{len(lines)} changed line{'s' if len(lines) != 1 else ''}" if before is not None
            else f"{len(lines)} line{'s' if len(lines) != 1 else ''} (no export to compare with)")
    stays = (f"{path} stays where it is" + (", outside git" if path.suffix.lower() in (".docx", ".pdf") else "")
             + ": only a flat redacted text copy goes beside the note.")
    if not yes:
        out["text"] = (f"Would capture the {what}: {said}, as one from-document note.\n{stays}\nWrote nothing.\n")
        out["ending"] = wt.run_next("Say yes to capture it; the skill adds yes to the same words:", "add-to-sot",
                                    "import-file", str(path), "yes")
        return out
    if out.get("wrote") is not True:
        return out  # a card the capture asks first (the address check), as add-to-sot shows it
    note = out["note_id"]
    out["text"] = (f"Captured the {what}: {said}, as note {note}.\n{stays}\n"
                   "No spec, plan or design was edited: the changed lines wait in the note.\n")
    # 2.0.0-alpha.47 (3.13): the ending counts the lines the note holds that the export did not.
    new = f"{len(lines)} new line{'s' if len(lines) != 1 else ''}"
    out["ending"] = wt.run_next(
        f"Link the {new} into {'the ' + slug + ' spec' if slug else 'a spec'}, card by card:", "spec",
        "link-notes", *([slug] if slug else []))
    out["new_lines"] = len(lines)
    return out
