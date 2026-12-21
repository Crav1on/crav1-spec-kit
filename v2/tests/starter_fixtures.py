"""Synthetic Office files for the starter tests, built in the test. No binary fixture is committed."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.event_types import NOTE_ID
from support import SOT

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00"


def stored_copies(root: Path) -> list[str]:
    """Every stored copy as ``<note id>/<file>``: the files flat in a note folder under the SoT, beside its
    note.md (2.0.0-alpha.25)."""
    base = root / SOT
    if not base.is_dir():
        return []
    return sorted(path.relative_to(base).as_posix() for path in base.glob("*/*")
                  if path.is_file() and path.name != "note.md" and NOTE_ID.fullmatch(path.parent.name))


def _zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return buffer.getvalue()


def docx(paragraphs: list[str], *, heading: str | None = None, inserted: str | None = None,
         deleted: str | None = None, comment: tuple[str, str, str] | None = None) -> bytes:
    """A Word file. ``inserted`` and ``deleted`` add one tracked change; ``comment`` is (author, date, text)."""
    body = []
    if heading:
        body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{escape(heading)}</w:t></w:r></w:p>')
    for text in paragraphs:
        body.append(f"<w:p><w:r><w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r></w:p>")
    if inserted or deleted:
        change = ""
        if inserted:
            change += f'<w:ins w:id="1" w:author="reviewer"><w:r><w:t>{escape(inserted)}</w:t></w:r></w:ins>'
        if deleted:
            change += f'<w:del w:id="2" w:author="reviewer"><w:r><w:delText>{escape(deleted)}</w:delText></w:r></w:del>'
        body.append(f"<w:p>{change}</w:p>")
    files = {
        "[Content_Types].xml": "<Types/>",
        "word/document.xml": f'<w:document xmlns:w="{W_NS}"><w:body>{"".join(body)}</w:body></w:document>',
    }
    if comment:
        author, date, text = comment
        files["word/comments.xml"] = (f'<w:comments xmlns:w="{W_NS}"><w:comment w:id="0" w:author="{author}" '
                                      f'w:date="{date}"><w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p>'
                                      "</w:comment></w:comments>")
    return _zip(files)


def xlsx(sheets: dict[str, list[list[str]]]) -> bytes:
    """A spreadsheet with inline strings, one sheet per entry."""
    files = {"[Content_Types].xml": "<Types/>"}
    entries, rels = [], []
    for number, (name, rows) in enumerate(sheets.items(), 1):
        entries.append(f'<sheet name="{escape(name)}" sheetId="{number}" r:id="rId{number}"/>')
        rels.append(f'<Relationship Id="rId{number}" Target="worksheets/sheet{number}.xml" Type="worksheet"/>')
        xml_rows = []
        for r_index, row in enumerate(rows, 1):
            cells = "".join(
                f'<c r="{chr(65 + c_index)}{r_index}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
                for c_index, value in enumerate(row)
            )
            xml_rows.append(f'<row r="{r_index}">{cells}</row>')
        files[f"xl/worksheets/sheet{number}.xml"] = (f'<worksheet xmlns="{S_NS}"><sheetData>{"".join(xml_rows)}'
                                                     "</sheetData></worksheet>")
    files["xl/workbook.xml"] = f'<workbook xmlns="{S_NS}" xmlns:r="{R_NS}"><sheets>{"".join(entries)}</sheets></workbook>'
    files["xl/_rels/workbook.xml.rels"] = f'<Relationships xmlns="{P_NS}">{"".join(rels)}</Relationships>'
    return _zip(files)


def pptx(slides: list[list[str]]) -> bytes:
    files = {"[Content_Types].xml": "<Types/>"}
    for number, texts in enumerate(slides, 1):
        paras = "".join(f"<a:p><a:r><a:t>{escape(text)}</a:t></a:r></a:p>" for text in texts)
        files[f"ppt/slides/slide{number}.xml"] = f'<p:sld xmlns:p="p" xmlns:a="{A_NS}"><p:txBody>{paras}</p:txBody></p:sld>'
    return _zip(files)
