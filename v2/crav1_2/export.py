"""The shared export (2.0.0-alpha.44, C050, A11 D7, decision 48 and Folder Decision 3).

One engine word turns a spec, a plan or a design into files for people outside the kit:

- ``export design <topic> as-md|as-docx|as-pdf... [yes]``: what a design topic decided and what is still open;
- ``export spec <slug> as-md|as-docx|as-pdf... [yes]`` and ``export plan <slug> ...``: a 2.0 spec or its plan;
- ``export spec <slug> as-ears|as-openspec|as-yaml|as-json|as-bmad... [yes]`` (the spec skill's ``export-spec``,
  decision 10): only the requirement lines of the acceptance section, each with a stable id (its own ``AC<n>`` or
  ``REQ-<nnn>``, else ``REQ-001``... in spec order), always in the Downloads folder. ``as-bdd`` is refused: BDD
  stays dropped, the scenarios are in the spec itself;
- ``export proposal <topic> [yes]`` (the design skill's ``export-proposal``, A11 D7): the design as a short proposal
  for decision makers outside the team and a technical one, each saying what, why, and what it mitigates or
  enables; both ``.md`` in ``<design>/<topic>/exports/<YYYY-MM-DD>-short.md`` and ``-technical.md``, their ``.pdf``
  and ``.docx`` in the Downloads folder.

Two targets, and nothing else:

- **in git**: only ``.md``, only through ``paths.guarded_write``, only where the path list allows an export: a
  design topic's ``exports/`` folder. A spec folder has no ``exports/`` (Folder Decision 3), so a spec or plan
  export goes outside git in every format;
- **outside git**: the Downloads folder under your home (``names.downloads_dir``; the test-only
  ``CRAV1_2_DOWNLOADS_FOR_TESTS`` takes its place). It is made only when it is missing, and the note says so. A
  Downloads folder inside the project or a recorded code repo is refused: the engine never writes a binary into a
  repository.

Before the ending the engine reads ``git status --porcelain``; a ``.pdf``, ``.docx`` or any other non-``.md``
export path there refuses the run and its outside files that git sees are removed. Nothing is staged or committed.

The ``.docx`` is a minimal WordprocessingML package written with ``zipfile``; the ``.pdf`` a minimal text-layout
PDF (Helvetica, A4). Standard library only. The text is secret-redacted before it is rendered.

Every export is outside text: each line is worded plain (``reports.plain_line``: a spec is a feature), a line that
still names a kit word, task handle, kit id or kit path is left out and counted, and the whole text must pass the
shared posted-text check and say "feature" (``review_post.check_plain``). What the kit has to say goes in the
closing note: every written file as a clickable ``file://`` link and its plain path, and that the binaries are
outside git on purpose.

Without ``yes`` the run shows what it would write and writes nothing. No event is appended.
"""

from __future__ import annotations

import re
import subprocess
import zipfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from crav1_2 import names
from crav1_2.errors import EngineError

FILE_FORMATS = {"as-md": ".md", "as-docx": ".docx", "as-pdf": ".pdf"}
BINARY = (".docx", ".pdf")
SOURCES = ("design", "spec", "plan")
USAGE = ("export design <topic> | spec <slug> | plan <slug>, then as-md, as-docx or as-pdf (one or more; a spec also "
         "as-ears, as-openspec, as-yaml, as-json or as-bmad), and yes to write; export proposal <topic> [yes]")
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_COMMENT = re.compile(r"<!--.*?-->", re.S)


# Where an export goes ------------------------------------------------------------------------------------------


def today() -> str:
    return date.today().isoformat()


def downloads_folder() -> Path:
    """The Downloads folder an export's outside files go to (the test override when set)."""
    try:
        return Path(names.downloads_dir())
    except ValueError as exc:
        raise EngineError(f"Refused: {exc}") from exc


def repo_roots(project: Path) -> list[Path]:
    """The project, its git work tree, and every recorded code repo: an outside file goes in none of them."""
    roots = [Path(project)]
    top = _git(project, "rev-parse", "--show-toplevel")
    if top.returncode == 0 and top.stdout.strip():
        roots.append(Path(top.stdout.strip()))
    try:
        from crav1_2 import repos as repos_record  # noqa: PLC0415

        for entry in repos_record.read(project):
            where = Path(entry["location"])
            roots.append(where if where.is_absolute() else Path(project) / where)
    except (EngineError, OSError, KeyError, TypeError):
        pass
    return roots


def _inside(path: Path, roots: list[Path]) -> bool:
    target = path.resolve()
    for root in roots:
        top = root.resolve()
        if target == top or top in target.parents:
            return True
    return False


def outside_folder(project: Path) -> tuple[Path, bool]:
    """The Downloads folder and whether it still has to be made. Refused when it sits inside a repository."""
    folder = downloads_folder()
    if _inside(folder, repo_roots(project)):
        raise EngineError(f"Refused: the Downloads folder {folder} is inside a repository. An export's .pdf and .docx "
                          "never go into git; nothing was written.")
    if folder.exists() and not folder.is_dir():
        raise EngineError(f"Refused: {folder} is not a folder; nothing was written.")
    return folder, not folder.exists()


def free_path(folder: Path, stem: str, suffix: str, taken: set[Path]) -> Path:
    """``<stem><suffix>`` in the folder, or ``<stem>-2<suffix>`` and on when the name is taken."""
    path, number = folder / f"{stem}{suffix}", 1
    while path.exists() or path in taken:
        number += 1
        path = folder / f"{stem}-{number}{suffix}"
    return path


def free_rel(project: Path, folder: str, stem: str, taken: set[str]) -> str:
    """A free ``.md`` path in a design topic's exports folder."""
    rel, number = f"{folder}/{stem}.md", 1
    while (Path(project) / rel).exists() or rel in taken:
        number += 1
        rel = f"{folder}/{stem}-{number}.md"
    return rel


def exports_rel(topic: str) -> str:
    """A design topic's exports folder, the one place an export is kept in git."""
    return f"{names.DESIGN_DIR}/{topic}/exports"


def write_md_in_git(project: Path, rel: str, text: str) -> None:
    """The in-git target: a ``.md`` file through the path guard, and nothing else."""
    from crav1_2.paths import guarded_write  # noqa: PLC0415

    if not rel.endswith(".md"):
        raise EngineError(f"Refused: {rel} is not a .md file. Only .md exports are kept in git; a .pdf or .docx goes "
                          "to the Downloads folder.")
    guarded_write(project, rel, text.encode("utf-8"))


def write_outside(project: Path, path: Path, data: bytes) -> None:
    """The outside-git target: one file in the Downloads folder, never inside a repository."""
    if _inside(path.parent, repo_roots(project)):
        raise EngineError(f"Refused: {path} is inside a repository. An export's .pdf and .docx never go into git.")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


# The git check -------------------------------------------------------------------------------------------------


def _git(project: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=project, capture_output=True, text=True, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return subprocess.CompletedProcess(args, 1, "", "")


def status_paths(project: Path) -> list[str] | None:
    """Every path ``git status --porcelain`` shows, untracked ones one by one; None when there is no git."""
    done = _git(project, "status", "--porcelain", "--untracked-files=all", "-z")
    if done.returncode != 0:
        return None
    out, items = [], done.stdout.split("\0")
    index = 0
    while index < len(items):
        item = items[index]
        index += 1
        if len(item) < 4:
            continue
        out.append(item[3:])
        if item[0] in "RC":
            index += 1  # the rename's old path follows
    return out


def export_path_problem(rel: str) -> bool:
    """A path git must never show after an export: a .pdf or .docx under the content root, or a non-.md file in a
    design topic's exports folder."""
    if rel.startswith(names.CONTENT_ROOT + "/") and rel.lower().endswith(BINARY):
        return True
    parts = rel.split("/")
    design = names.DESIGN_DIR.split("/")
    if parts[: len(design)] == design and len(parts) > len(design) + 2 and parts[len(design) + 1] == "exports":
        return not rel.endswith(".md")
    return False


def git_check(project: Path, outside: list[Path]) -> bool:
    """Refuse when git shows a non-.md export path. Returns whether git was there to ask."""
    shown = status_paths(project)
    if shown is None:
        return False
    top = _git(project, "rev-parse", "--show-toplevel").stdout.strip()
    base = Path(top).resolve() if top else Path(project).resolve()
    ours = set()
    for path in outside:
        try:
            ours.add(path.resolve().relative_to(base).as_posix())
        except ValueError:
            continue
    prefix = Path(project).resolve().relative_to(base).as_posix() if Path(project).resolve() != base else ""
    bad = []
    for rel in shown:
        own = rel[len(prefix) + 1:] if prefix and rel.startswith(prefix + "/") else rel
        if rel in ours or export_path_problem(own):
            bad.append(rel)
    if bad:
        # 2.0.0-alpha.47 (3.14): only the exact resolved files this run wrote are removed, each once; a same-named
        # earlier export, a folder, a link and every other file stay.
        for target in sorted({Path(path).resolve() for path in outside}):
            if target.is_file() and not target.is_symlink() and _inside(target, [base]):
                target.unlink()
        raise EngineError("Refused: git shows a non-.md export, and no binary goes into git: "
                          + ", ".join(sorted(bad)) + ". Move or remove it; only .md exports are kept in git.")
    return True


# The closing note ----------------------------------------------------------------------------------------------


def link_line(path: Path, shown: str, where: str) -> str:
    """One written file: a clickable ``file://`` link, then the plain path."""
    return f"- [{path.name}]({path.resolve().as_uri()}) · `{shown}` ({where})"


def closing_note(project: Path, in_git: list[str], outside: list[Path], *, made: Path | None = None,
                 dropped: int = 0, redacted: int = 0, checked: bool = True, extra: list[str] | None = None) -> str:
    lines = []
    if made is not None:
        lines.append(f"The Downloads folder {made} was missing, so it was made first.")
    count = len(in_git) + len(outside)
    lines.append(f"Wrote {count} file{'s' if count != 1 else ''}:")
    lines += [link_line(Path(project) / rel, rel, "in git, not staged") for rel in in_git]
    lines += [link_line(path, str(path), "Downloads, outside git") for path in outside]
    if outside:
        lines.append("The .pdf and .docx files are in the Downloads folder, outside git on purpose: only .md exports "
                     "are kept in the repository.")
    if dropped:
        lines.append(f"{dropped} line{'s' if dropped != 1 else ''} left out: "
                     f"{'they' if dropped != 1 else 'it'} named kit words, task handles or kit paths.")
    if redacted:
        lines.append(f"{redacted} secret{'s' if redacted != 1 else ''} redacted before rendering.")
    lines += list(extra or [])
    # Where a spec meets the document an outside reader gets (C001): the reminder, in the note and never the export.
    from crav1_2.words import REMINDER  # noqa: PLC0415

    lines.append(REMINDER)
    lines.append("git shows no binary export. Nothing was staged or committed." if checked
                 else "There is no git here to check. Nothing was staged or committed.")
    return "\n".join(lines) + "\n"


def preview_note(in_git: list[str], outside: list[Path], made: Path | None) -> str:
    lines = [f"Would write {len(in_git) + len(outside)} file{'s' if len(in_git) + len(outside) != 1 else ''}:"]
    lines += [f"- `{rel}` (in git, not staged)" for rel in in_git]
    lines += [f"- `{path}` (Downloads, outside git)" for path in outside]
    if made is not None:
        lines.append(f"The Downloads folder {made} is missing; it is made first.")
    lines.append("Wrote nothing.")
    return "\n".join(lines) + "\n"


# Outside wording -----------------------------------------------------------------------------------------------


def plain_markdown(text: str) -> tuple[str, int]:
    """Markdown in outside wording: comments and the generated status line gone, each line worded plain, a line
    that is still not plain left out and counted. Returns the text and the count."""
    from crav1_2.reports import Writer  # noqa: PLC0415  the report's plain writer

    out = Writer()
    fenced = False
    for raw in _COMMENT.sub("", str(text)).replace("\r\n", "\n").split("\n"):
        line = raw.rstrip()
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if re.match(r"^Status:\s*\[", line) or re.fullmatch(r"\s*[-*]\s*", line) or re.fullmatch(r"\s*1\.\s*", line):
            continue
        if not line.strip():
            out.add("")
            continue
        out.add(line)
    return out.text(), out.dropped


def redacted(text: str) -> tuple[str, int]:
    from crav1_2.redact import redact_text  # noqa: PLC0415

    clean, kinds = redact_text(text)
    return clean, len(kinds)


def check_outside(text: str, what: str, feature: str | bool = True) -> None:
    from crav1_2.review_post import check_plain  # noqa: PLC0415  the shared posted-text check

    check_plain(text, what, feature=feature)


# Renderers -----------------------------------------------------------------------------------------------------

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_TICK = re.compile(r"`([^`]*)`")
_LINKED = re.compile(r"\[([^\]]+)\]\([^)]*\)")


def blocks(text: str) -> list[tuple[str, str]]:
    """Markdown as (kind, text) blocks: h1, h2, h3, bullet, number, or para. Links keep their text only."""
    out = []
    for raw in str(text).replace("\r\n", "\n").split("\n"):
        line = _LINKED.sub(r"\1", _TICK.sub(r"\1", raw.rstrip()))
        if not line.strip() or re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", line) and "-" in line:
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            out.append((f"h{min(len(heading.group(1)), 3)}", heading.group(2).strip()))
        elif re.match(r"^\s*[-*+]\s+", line):
            out.append(("bullet", re.sub(r"^\s*[-*+]\s+", "", line)))
        elif re.match(r"^\s*\d+\.\s+", line):
            out.append(("number", re.sub(r"^\s*(\d+\.)\s+", r"\1 ", line).strip()))
        elif line.lstrip().startswith("|"):
            out.append(("para", " · ".join(cell.strip() for cell in line.strip().strip("|").split("|"))))
        else:
            out.append(("para", line.strip()))
    return out


_STYLES = {"h1": "Heading1", "h2": "Heading2", "h3": "Heading3", "bullet": "ListBullet", "number": "ListNumber"}
_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_STAMP = (1980, 1, 1, 0, 0, 0)


def _runs(text: str) -> str:
    out = []
    for index, part in enumerate(_BOLD.split(text)):
        if not part:
            continue
        bold = "<w:rPr><w:b/></w:rPr>" if index % 2 else ""
        out.append(f'<w:r>{bold}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def render_docx(text: str, title: str) -> bytes:
    """A minimal WordprocessingML package: the document, its styles, the package parts and the title."""
    import io  # noqa: PLC0415

    paragraphs = []
    for kind, body in blocks(text):
        style = _STYLES.get(kind)
        props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        paragraphs.append(f"<w:p>{props}{_runs(body)}</w:p>")
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document xmlns:w="{_W_NS}"><w:body>'
                + "".join(paragraphs) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" '
                'w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/>'
                "</w:sectPr></w:body></w:document>")
    style_rows = ['<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
                  '<w:rPr><w:sz w:val="22"/></w:rPr></w:style>']
    for level, size in ((1, 32), (2, 26), (3, 23)):
        style_rows.append(f'<w:style w:type="paragraph" w:styleId="Heading{level}"><w:name w:val="heading {level}"/>'
                          f'<w:basedOn w:val="Normal"/><w:pPr><w:spacing w:before="240" w:after="80"/></w:pPr>'
                          f'<w:rPr><w:b/><w:sz w:val="{size}"/></w:rPr></w:style>')
    for style, name in (("ListBullet", "List Bullet"), ("ListNumber", "List Number")):
        style_rows.append(f'<w:style w:type="paragraph" w:styleId="{style}"><w:name w:val="{name}"/>'
                          '<w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="360"/></w:pPr></w:style>')
    styles = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:styles xmlns:w="{_W_NS}">'
              + "".join(style_rows) + "</w:styles>")
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'wordprocessingml.document.main+xml"/>'
             '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'wordprocessingml.styles+xml"/>'
             '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.'
             'core-properties+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/'
            'core-properties" Target="docProps/core.xml"/></Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                'styles" Target="styles.xml"/></Relationships>')
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{escape(title)}</dc:title>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{today()}T00:00:00Z</dcterms:created>'
            "</cp:coreProperties>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in (("[Content_Types].xml", types), ("_rels/.rels", rels), ("word/document.xml", document),
                           ("word/_rels/document.xml.rels", doc_rels), ("word/styles.xml", styles),
                           ("docProps/core.xml", core)):
            archive.writestr(zipfile.ZipInfo(name, _STAMP), body.encode("utf-8"), zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


_PAGE_W, _PAGE_H, _MARGIN = 595, 842, 56
_SIZES = {"h1": 16, "h2": 13, "h3": 12, "bullet": 11, "number": 11, "para": 11}


def _pdf_text(text: str) -> str:
    data = text.encode("cp1252", "replace").decode("latin-1")
    return data.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text: str, size: int, indent: int) -> list[str]:
    width = int((_PAGE_W - 2 * _MARGIN - indent) / (size * 0.52))
    words, lines, line = text.split(), [], ""
    for word in words:
        while len(word) > width:
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:width])
            word = word[width:]
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}" if line else word
    if line:
        lines.append(line)
    return lines or [""]


def render_pdf(text: str, title: str) -> bytes:
    """A minimal text-layout PDF 1.4: Helvetica and Helvetica-Bold, A4 pages, lines wrapped to the margins."""
    pages: list[list[str]] = [[]]
    y = _PAGE_H - _MARGIN
    for kind, body in blocks(text):
        size = _SIZES[kind]
        bold = kind.startswith("h")
        indent = 14 if kind in ("bullet", "number") else 0
        body = _BOLD.sub(r"\1", body)
        lead = size * 1.4
        gap = size * 0.6 if bold else size * 0.3
        for number, line in enumerate(_wrap(body, size, indent)):
            if y - lead < _MARGIN:
                pages.append([])
                y = _PAGE_H - _MARGIN
            y -= lead + (gap if number == 0 else 0)
            x = _MARGIN + indent
            if kind == "bullet" and number == 0:
                pages[-1].append(f"BT /F1 {size} Tf {_MARGIN + 3} {y:.1f} Td (-) Tj ET")
            font = "F2" if bold else "F1"
            pages[-1].append(f"BT /{font} {size} Tf {x} {y:.1f} Td ({_pdf_text(line)}) Tj ET")
    objects: list[bytes] = []
    count = len(pages)
    kids = " ".join(f"{5 + 2 * index} 0 R" for index in range(count))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {count} >>".encode("latin-1"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    for index, rows in enumerate(pages):
        stream = "\n".join(rows).encode("latin-1")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_W} {_PAGE_H}] /Resources << /Font << "
                       f"/F1 3 0 R /F2 4 0 R >> >> /Contents {6 + 2 * index} 0 R >>".encode("latin-1"))
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream")
    objects.append(f"<< /Title ({_pdf_text(title)}) /Producer (standard library) >>".encode("latin-1"))
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode("latin-1") + body + b"\nendobj\n"
    start = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")
    out += b"".join(f"{offset:010d} 00000 n \n".encode("latin-1") for offset in offsets)
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info {len(objects)} 0 R >>\nstartxref\n{start}\n"
            "%%EOF\n").encode("latin-1")
    return bytes(out)


def render(text: str, title: str, suffix: str) -> bytes:
    if suffix == ".docx":
        return render_docx(text, title)
    if suffix == ".pdf":
        return render_pdf(text, title)
    return text.encode("utf-8")


# The documents -------------------------------------------------------------------------------------------------


def feature_name(text: str) -> str:
    """A slug in plain words: sample-topic is the sample topic feature."""
    return " ".join(part for part in str(text).split("-") if part)


def design_document(state: dict, design: str) -> str:
    """What a design topic decided and what is still open, in plain Markdown for the writer to word."""
    from crav1_2 import design_views as dv  # noqa: PLC0415

    rec = dv.topics(state)[design]
    name = feature_name(dv.slug(rec["topic"]))
    lines = [f"# The {name} feature: design", "", f"Date: {today()}", ""]
    if rec.get("end_state"):
        lines += ["## Where the feature should end up", "", rec["end_state"], ""]
    decided = dv.decided(state, design)
    lines += ["## Decided", ""]
    lines += [f"- {row['question']}: {row['chosen']}. {row.get('why') or ''}".rstrip() for row in decided] or [
        "Nothing is decided yet."]
    open_items = dv.open_items(state, design)
    lines += ["", "## Still open", ""]
    lines += [f"- {item['text']}" for item in open_items] or ["Nothing is open."]
    return "\n".join(lines) + "\n"


SHORT_ITEMS = 5


def _or(items: list[str]) -> str:
    items = [item for item in items if item]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " or " + items[-1] if items else ""


def _end(text: str) -> str:
    text = " ".join(str(text or "").split())
    return text if not text or text[-1] in ".!?" else text + "."


def proposal_documents(state: dict, design: str) -> tuple[str, str, str]:
    """A design topic as two proposals (log 12-18 18:21): a short one for decision makers outside the team and a
    technical one. Each says what, why, and what it mitigates or enables, from the log only: the end state, the
    decisions that stand (the pick, the options weighed, the why), the stages and the open questions. Returns the
    short text, the technical text and the feature name."""
    from crav1_2 import design_views as dv  # noqa: PLC0415

    rec = dv.topics(state)[design]
    name = feature_name(dv.slug(rec["topic"]))
    end = dv.low(_end(rec.get("end_state")))
    decided = dv.decided(state, design)
    open_items = dv.open_items(state, design)
    picks = [f"- {_end(row['question'] + ': ' + dv.low(row['chosen']))}" for row in decided]
    whys = [f"- {_end(row['why'])}" for row in decided if row.get("why")]
    avoided = [f"- Mitigates, over {_or([dv.low(item) for item in row['over']])}: {_end(row.get('why'))}"
               for row in decided if row.get("over") and row.get("why")]
    still = len(open_items)
    short = [f"# Proposal: the {name} feature", "", f"Date: {today()}", "", "## What", ""]
    short += [f"The {name} feature: {end}" if end else f"The {name} feature."]
    short += (["", "We propose:", ""] + picks[:SHORT_ITEMS]) if picks else ["", "Nothing is decided yet."]
    short += ["", "## Why", ""] + (whys[:SHORT_ITEMS] or ["No reason is recorded yet."])
    short += ["", "## What it enables and what it mitigates", ""]
    short += [f"- Enables: {end}"] if end else []
    short += avoided[:SHORT_ITEMS] or ["- No other option was weighed."]
    short += ["", "## What is still open", ""]
    short += [f"{still} question{'s are' if still != 1 else ' is'} still open; the technical proposal lists "
              f"{'them' if still != 1 else 'it'}." if still else "Nothing is open."]
    short += ["", "## What we ask", "",
              f"A yes to go ahead with the {name} feature as proposed"
              + (", once the open questions are answered." if still else ".")]
    tech = [f"# Technical proposal: the {name} feature", "", f"Date: {today()}", "", "## What", ""]
    tech += [f"The {name} feature: {end}" if end else f"The {name} feature."]
    tech += ["", "## Decisions", ""]
    if not decided:
        tech.append("Nothing is decided yet.")
    for row in decided:
        tech += [f"### {row['question']}", "", f"- Chosen: {_end(row['chosen'])}"]
        if row.get("options"):
            tech.append(f"- Options weighed: {', '.join(row['options'])}.")
        if row.get("why"):
            tech.append(f"- Why: {_end(row['why'])}")
        if row.get("over"):
            tech.append(f"- What it mitigates: the reason above counts against "
                        f"{_or([dv.low(item) for item in row['over']])}.")
        if row.get("was"):
            tech.append(f"- Changed from: {_end(row['was'])}")
        tech.append("")
    tech += ["## What it enables", ""]
    tech += [f"- Once built: {end}"] if end else ["- The decisions above, once the open questions are answered."]
    stages = dv.stages(state, design)
    if stages:
        # Label and state only: a stage's handle is kit bookkeeping.
        states = {"needs-look": "needs another look"}
        tech += ["", "## Stages", ""] + [f"- Stage {row['number']}, {row['label']}: "
                                         f"{states.get(row.get('state'), row.get('state') or 'open')}"
                                         for row in stages]
    tech += ["", "## Still open", ""]
    tech += [f"- {item['text']}" + (f" (asked of {item['who']})" if item.get("who") else "") for item in open_items]
    if not open_items:
        tech.append("Nothing is open.")
    return "\n".join(short) + "\n", "\n".join(tech) + "\n", name


def export_proposal(project: Path, words: list[str]) -> dict:
    """``export proposal <topic> [yes]``: the short and the technical proposal, each as ``.md`` in the topic's
    exports folder (``<YYYY-MM-DD>-short.md``, ``-technical.md``) and as ``.pdf`` and ``.docx`` in Downloads."""
    yes = "yes" in words
    rest = [word for word in words if word != "yes"]
    if len(rest) != 1 or not _SLUG.fullmatch(rest[0]):
        raise EngineError("Refused: export proposal takes one design topic, as in `export proposal sample-topic`.")
    state, design, topic = _design(project, rest[0])
    short_raw, tech_raw, name = proposal_documents(state, design)
    run = Export(project)
    for kind, raw, label in (("short", short_raw, "the short proposal"), ("technical", tech_raw,
                                                                         "the technical proposal")):
        text, dropped, secrets = outside_text(raw, label, name)
        run.dropped += dropped
        run.redacted += secrets
        run.add_md_in_git(exports_rel(topic), f"{today()}-{kind}", text)
        for suffix in (".pdf", ".docx"):
            run.add_outside(f"{topic}-{today()}-{kind}", suffix, render(text, f"Proposal: the {name} feature", suffix))
    out = run.write(yes, ["The short proposal is for decision makers outside the team; the technical one for the "
                          "people who build it. Both say feature and pass the posted-text check."] if yes else None)
    from crav1_2 import words as wt  # noqa: PLC0415

    out["ending"] = ("Run next: nothing needed now.\n" if yes else
                     wt.run_next("Say yes to write both proposals; the skill adds yes to the same words:", "design",
                                 "export-proposal", topic, "yes"))
    return out


# Spec formats (decision 10): only the requirement lines, with stable ids. BDD stays dropped: the scenarios are in
# the spec itself (add-scenarios).
SPEC_FORMATS = {"as-ears": ("requirements-ears", ".md"), "as-openspec": ("requirements-openspec", ".md"),
                "as-yaml": ("requirements", ".yaml"), "as-json": ("requirements", ".json"),
                "as-bmad": ("requirements-bmad", ".md")}
DROPPED_FORMATS = {"as-bdd": "Refused: there is no BDD export (decision 10). The scenarios are Given/When/Then lines "
                             "in the spec itself; add-scenarios lists them and turns old checks into scenarios."}
_REQ_ID = re.compile(r"^(REQ-\d{3,})\s*[:.]\s*(.*)$")
_MUST = ((re.compile(r"\bMUST NOT\b"), "SHALL NOT"), (re.compile(r"\bMUST\b"), "SHALL"))


def requirement_lines(text: str) -> list[dict]:
    """The requirement lines of a spec's acceptance section, in spec order, each with a stable id.

    A rule or limit (a plain bullet) keeps the id it carries (``AC3``, ``REQ-004``); a bullet without one is
    ``REQ-001``, ``REQ-002``... in order, skipping a number a bullet already carries. A scenario keeps its ``AC`` id,
    and its Given, When and Then steps (And and But join the step before) and its Examples table."""
    from crav1_2.scenarios import parse_spec  # noqa: PLC0415  the one scenario reader

    parsed = parse_spec(text)
    rows: list[dict] = []
    for item in parsed["statements"]:
        body, ident = item["text"], item.get("id")
        found = _REQ_ID.match(body)
        if found and not ident:
            ident, body = found.group(1), found.group(2)
        rows.append({"line": item["line"], "id": ident, "kind": "rule", "text": body})
    for scenario in parsed["scenarios"]:
        steps: dict[str, list[str]] = {"given": [], "when": [], "then": []}
        last = "given"
        for keyword, step, _line in scenario.steps:
            key = keyword.lower()
            last = key if key in steps else last
            steps[last].append(step)
        rows.append({"line": scenario.line, "id": scenario.id, "kind": "scenario", "name": scenario.name, **steps,
                     "examples": scenario.examples})
    rows.sort(key=lambda row: row["line"])
    taken = {row["id"] for row in rows if row["id"]}
    number = 0
    for row in rows:
        if row["id"]:
            continue
        number += 1
        while f"REQ-{number:03d}" in taken:
            number += 1
        row["id"] = f"REQ-{number:03d}"
        taken.add(row["id"])
    return [{key: value for key, value in row.items() if key != "line"} for row in rows]


def _plain_rows(rows: list[dict]) -> tuple[list[dict], list[str]]:
    """Each requirement worded plain; one whose words still are not plain is left out, by id."""
    from crav1_2.reports import plain_line  # noqa: PLC0415

    kept, left = [], []
    for row in rows:
        out = dict(row)
        fields = ["text"] if row["kind"] == "rule" else ["name"]
        ok = True
        for name in fields:
            value = plain_line(row.get(name) or "")
            ok = ok and value is not None
            out[name] = value
        for key in ("given", "when", "then"):
            if key in row:
                steps = [plain_line(step) for step in row[key]]
                ok = ok and all(step is not None for step in steps)
                out[key] = steps
        if row.get("examples"):
            cells = [plain_line(cell) if cell.strip() else cell for line in
                     [row["examples"]["header"], *row["examples"]["rows"]] for cell in line]
            ok = ok and all(cell is not None for cell in cells)
        if ok:
            kept.append(out)
        else:
            left.append(row["id"])
    return kept, left


def _shall(text: str) -> str:
    for pattern, word in _MUST:
        text = pattern.sub(word, text)
    return _end(text)


def _examples_line(examples: dict | None) -> str:
    if not examples or not examples.get("rows"):
        return ""
    header = examples["header"]
    rows = ["; ".join(f"{name} {value}" for name, value in zip(header, row)) for row in examples["rows"]]
    return " Examples: " + " | ".join(rows) + "."


def _steps_text(row: dict) -> str:
    parts = []
    for key, word in (("given", "WHILE"), ("when", "WHEN"), ("then", "THEN")):
        if row.get(key):
            parts.append(f"{word} {' and '.join(row[key])}")
    return ", ".join(parts)


def spec_format(slug: str, title: str, rows: list[dict], word: str) -> str:
    """One spec format from the requirement lines only."""
    import json  # noqa: PLC0415

    rules = [row for row in rows if row["kind"] == "rule"]
    scenarios = [row for row in rows if row["kind"] == "scenario"]
    head = f"The {title} feature"
    if word in ("as-yaml", "as-json"):
        data = {"id": slug, "title": head, "requirements": []}
        for row in rows:
            item = {"id": row["id"], "kind": row["kind"]}
            if row["kind"] == "rule":
                item["text"] = row["text"]
            else:
                item.update(name=row["name"], given=row["given"], when=row["when"], then=row["then"])
                if row.get("examples"):
                    item["examples"] = row["examples"]
            data["requirements"].append(item)
        if word == "as-json":
            return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        return _yaml(data)
    if word == "as-ears":
        lines = [f"# {head}: requirements (EARS)", "", "## Ubiquitous", ""]
        lines += [f"- {row['id']}: {_shall(row['text'])}" for row in rules] or ["None."]
        lines += ["", "## Event-driven", ""]
        lines += [f"- {row['id']}, {row['name']}: {_steps_text(row)}.{_examples_line(row.get('examples'))}"
                  for row in scenarios] or ["None."]
        return "\n".join(lines) + "\n"
    if word == "as-openspec":
        lines = [f"# {head}", "", "## Purpose", "", f"The requirements of the {title} feature, as written.", "",
                 "## ADDED Requirements", ""]
        for row in rows:
            if row["kind"] == "rule":
                lines += [f"### Requirement: {row['id']}", "", _shall(row["text"]), ""]
                continue
            lines += [f"### Requirement: {row['id']} {row['name']}", "", f"#### Scenario: {row['id']} {row['name']}",
                      ""]
            lines += [f"- {key.upper()} {step}" for key in ("given", "when", "then") for step in row[key]]
            if row.get("examples"):
                lines.append(f"-{_examples_line(row['examples'])}")
            lines.append("")
        return "\n".join(lines).rstrip("\n") + "\n"
    # as-bmad: Behavior, Model, API, Data. Only the requirement lines are exported, so the last three say so.
    lines = [f"# {head}: Behavior, Model, API, Data", "", "## Behavior", ""]
    lines += [f"- {row['id']}: {_shall(row['text'])}" for row in rules]
    lines += [f"- {row['id']}, {row['name']}: {_steps_text(row)}.{_examples_line(row.get('examples'))}"
              for row in scenarios]
    for part in ("Model", "API", "Data"):
        lines += ["", f"## {part}", "", "None in the requirement lines."]
    return "\n".join(lines) + "\n"


def _yaml(value, indent: int = 0) -> str:
    """A small YAML writer for the export's own shapes: maps, lists and strings, every string double-quoted."""
    import json  # noqa: PLC0415

    pad = "  " * indent
    if isinstance(value, dict):
        out = []
        for key, item in value.items():
            if isinstance(item, (dict, list)) and item:
                out.append(f"{pad}{key}:\n{_yaml(item, indent + 1)}")
            else:
                out.append(f"{pad}{key}: {json.dumps(item, ensure_ascii=False)}\n")
        return "".join(out)
    out = []
    for item in value:
        if isinstance(item, dict):
            body = _yaml(item, indent + 1)
            out.append(f"{pad}- {body[len(pad) + 2:]}")
        else:
            out.append(f"{pad}- {json.dumps(item, ensure_ascii=False)}\n")
    return "".join(out)


def export_spec_formats(project: Path, slug: str, formats: list[str]) -> Export:
    """The requested spec formats as files in the Downloads folder (a spec folder has no exports folder)."""
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    reason = not_2_0_reason(project, slug)
    if reason:
        raise EngineError(f"Refused: {reason}. Only a 2.0 spec is exported.")
    text = (Path(project) / spec_rel(slug)).read_text(encoding="utf-8")
    clean, secrets = redacted(text)
    title = _spec_title(clean, slug)
    rows = requirement_lines(clean)
    if not rows:
        raise EngineError(f"Refused: {slug} has no requirement lines to export yet: its acceptance section has no rule "
                          "and no scenario. Add them to the spec first; nothing was written.")
    kept, left = _plain_rows(rows)
    run = Export(project)
    run.redacted = secrets
    run.left = left
    if not kept:
        raise EngineError(f"Refused: every requirement line of {slug} names the kit ({', '.join(left)}). Reword them "
                          "in the spec first; nothing was written.")
    for word in formats:
        kind, suffix = SPEC_FORMATS[word]
        body = spec_format(slug, title, kept, word)
        check_outside(body, f"the {word[3:]} export", title)
        run.add_outside(f"{slug}-{today()}-{kind}", suffix, body.encode("utf-8"))
    return run


def _spec_title(text: str, slug: str) -> str:
    for line in text.splitlines():
        found = re.match(r"^#\s+(.+?)\s*$", line)
        if found:
            return found.group(1)
    return feature_name(slug)


def spec_document(project: Path, slug: str, part: str) -> tuple[str, str]:
    """A 2.0 spec's spec.md or plan.md, with its title line saying feature. Returns the text and the name."""
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    reason = not_2_0_reason(project, slug)
    if reason:
        raise EngineError(f"Refused: {reason}. Only a 2.0 spec is exported.")
    path = Path(project) / spec_rel(slug, f"{part}.md")
    if not path.is_file():
        raise EngineError(f"Refused: {spec_rel(slug, f'{part}.md')} does not exist.")
    text = path.read_text(encoding="utf-8")
    title = _spec_title(text, slug)
    heading = f"# The {title} feature" + (": plan" if part == "plan" else "")
    rest = re.sub(r"^#\s+.+?\n", "", text, count=1)
    return f"{heading}\n\n{rest}", title


# The word ------------------------------------------------------------------------------------------------------


class Export:
    """One export run: the files it will write, in git and outside it, and what the note says."""

    def __init__(self, project: Path):
        self.project = Path(project)
        self.in_git: list[tuple[str, str]] = []  # (rel, text)
        self.outside: list[tuple[Path, bytes]] = []
        self.taken_rel: set[str] = set()
        self.taken_path: set[Path] = set()
        self.folder: Path | None = None
        self.made: Path | None = None
        self.dropped = 0
        self.redacted = 0
        self.left: list[str] = []  # requirement ids left out of a spec format

    def _folder(self) -> Path:
        if self.folder is None:
            self.folder, missing = outside_folder(self.project)
            self.made = self.folder if missing else None
        return self.folder

    def add_md_in_git(self, folder: str, stem: str, text: str) -> str:
        rel = free_rel(self.project, folder, stem, self.taken_rel)
        self.taken_rel.add(rel)
        self.in_git.append((rel, text))
        return rel

    def add_outside(self, stem: str, suffix: str, data: bytes) -> Path:
        path = free_path(self._folder(), stem, suffix, self.taken_path)
        self.taken_path.add(path)
        self.outside.append((path, data))
        return path

    def write(self, yes: bool, extra: list[str] | None = None) -> dict:
        rels = [rel for rel, _text in self.in_git]
        paths = [path for path, _data in self.outside]
        if not yes:
            return {"wrote": False, "paths": rels, "outside": [str(path) for path in paths],
                    "text": preview_note(rels, paths, self.made)}
        if self.made is not None:
            self.made.mkdir(parents=True, exist_ok=True)
        for rel, text in self.in_git:
            write_md_in_git(self.project, rel, text)
        for path, data in self.outside:
            write_outside(self.project, path, data)
        checked = git_check(self.project, paths)
        return {"wrote": True, "paths": rels, "outside": [str(path) for path in paths],
                "links": [(self.project / rel).resolve().as_uri() for rel in rels] + [path.resolve().as_uri()
                                                                                     for path in paths],
                "text": closing_note(self.project, rels, paths, made=self.made, dropped=self.dropped,
                                     redacted=self.redacted, checked=checked, extra=extra)}


def _take(words: list[str], allowed: dict[str, str]) -> tuple[list[str], list[str], bool]:
    """The format words in the order typed, the other words, and yes."""
    formats, rest, yes = [], [], False
    for word in words:
        if word == "yes":
            yes = True
        elif word in allowed:
            if word not in formats:
                formats.append(word)
        else:
            rest.append(word)
    return formats, rest, yes


def outside_text(raw: str, what: str, feature: str) -> tuple[str, int, int]:
    """Redact, word plain, then check: the text, the lines left out and the secrets redacted."""
    clean, secrets = redacted(raw)
    text, dropped = plain_markdown(clean)
    check_outside(text, what, feature)
    return text, dropped, secrets


def _design(project: Path, topic: str) -> tuple[dict, str, str]:
    from crav1_2 import design_views as dv  # noqa: PLC0415
    from crav1_2.design import resolve  # noqa: PLC0415
    from crav1_2.repo import show_state  # noqa: PLC0415

    state = show_state(project)
    design = resolve(state, topic)
    if design is None:
        raise EngineError(f"Refused: there is no design topic {topic}. Open it first with the design skill.")
    return state, design, dv.slug(dv.topics(state)[design]["topic"])


def export_word(project: Path, args: list[str]) -> dict:
    """``export design|spec|plan <name> as-md|as-docx|as-pdf... [yes]``."""
    from crav1_2.repo import require_init  # noqa: PLC0415

    project = Path(project)
    require_init(project)
    if args and args[0] == "proposal":
        return export_proposal(project, list(args[1:]))
    if not args or args[0] not in SOURCES:
        raise EngineError(f"Refused: export takes what to export first. Words: {USAGE}.")
    source = args[0]
    for word in args[1:]:
        if word in DROPPED_FORMATS:
            raise EngineError(DROPPED_FORMATS[word])
    allowed = {**FILE_FORMATS, **SPEC_FORMATS} if source == "spec" else FILE_FORMATS
    formats, rest, yes = _take(args[1:], allowed)
    if len(rest) != 1:
        raise EngineError(f"Refused: name one {'topic' if source == 'design' else 'slug'}. Words: {USAGE}.")
    if not formats:
        said = ", ".join(allowed)
        raise EngineError(f"Refused: say the format, one or more of {said}. Words: {USAGE}.")
    name = rest[0]
    if not _SLUG.fullmatch(name):
        raise EngineError(f"Refused: {name} is not a slug like sample-topic.")
    picked = [word for word in formats if word in SPEC_FORMATS]
    files = [word for word in formats if word in FILE_FORMATS]
    run = export_spec_formats(project, name, picked) if picked else Export(project)
    if not files:
        extra = [f"Left out, its words name the kit: {', '.join(run.left)}. Reword them in the spec."] if run.left \
            else []
        out = run.write(yes, extra)
        out["ending"] = (_spec_ending(name, formats) if not yes else "Run next: nothing needed now.\n")
        return out
    if source == "design":
        state, design, topic = _design(project, name)
        raw, title = design_document(state, design), feature_name(topic)
    else:
        topic = name
        raw, title = spec_document(project, name, source)
    text, dropped, secrets = outside_text(raw, f"the {source} export", title)
    run.dropped += dropped
    run.redacted += secrets
    stem_kind = {"design": "design", "spec": "feature", "plan": "plan"}[source]
    for word in files:
        suffix = FILE_FORMATS[word]
        if source == "design" and suffix == ".md":
            run.add_md_in_git(exports_rel(topic), f"{today()}-{stem_kind}", text)
        else:
            run.add_outside(f"{topic}-{today()}-{stem_kind}", suffix, render(text, f"The {title} feature", suffix))
    extra = [f"Left out, its words name the kit: {', '.join(run.left)}. Reword them in the spec."] if run.left else []
    out = run.write(yes, extra)
    if yes:
        out["ending"] = "Run next: nothing needed now.\n"
    elif source == "spec":
        out["ending"] = _spec_ending(name, formats)
    else:
        out["ending"] = "Run next:\nSay yes to write them: the same export words with yes.\n"
    return out


def _spec_ending(slug: str, formats: list[str]) -> str:
    from crav1_2 import words as wt  # noqa: PLC0415

    return wt.run_next("Say yes to write them; the skill adds yes to the same words:", "spec", "export-spec", slug,
                       *formats, "yes")
