"""`starter convert <file> [--out <temp file>]`: one binary to faithful text (2.0.0-alpha.14).

Word becomes Markdown (the 1.x ``docx_to_md`` logic, moved here: paragraphs,
headings, list levels, bold runs, tracked changes accepted and counted,
comments listed with author and date). A spreadsheet becomes one CSV per
sheet. Slides become Markdown, one section per slide. A PDF becomes text only
when a PDF tool (``pdftotext``) is installed; with none it says so and exits
0 with ``converted: false``. Anything else is not converted.

The output goes to a temp folder outside the repo, never into it. The
converted text is checked for secret kinds; values are never printed.
Standard library only.
"""

from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from crav1_2.errors import EngineError
from crav1_2.names import TEMP_PREFIX
from crav1_2.redact import redact_text, secret_kinds
from crav1_2.starter_scan import file_format

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DC = "{http://purl.org/dc/terms/}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
SUFFIX = {"word": ".md", "slides": ".md", "pdf": ".txt", "spreadsheet": ".csv"}


# Word (moved from plugins/crav1/skills/crav1-add-to-spec/scripts/docx_to_md.py, 1.195.0).
def _run_text(run) -> str:
    out = []
    for node in run:
        if node.tag == W + "t":
            out.append(node.text or "")
        elif node.tag == W + "tab":
            out.append("\t")
        elif node.tag in (W + "br", W + "cr"):
            out.append(" ")
    return "".join(out)


def _is_bold(run) -> bool:
    props = run.find(W + "rPr")
    if props is None:
        return False
    bold = props.find(W + "b")
    return bold is not None and bold.get(W + "val", "true") not in ("0", "false")


def paragraph_md(paragraph) -> str:
    props = paragraph.find(W + "pPr")
    style = ""
    level = None
    if props is not None:
        named = props.find(W + "pStyle")
        style = named.get(W + "val", "") if named is not None else ""
        num = props.find(W + "numPr")
        if num is not None:
            lvl = num.find(W + "ilvl")
            level = int(lvl.get(W + "val", "0")) if lvl is not None else 0
    parts = []
    for run in paragraph.iter(W + "r"):
        text = _run_text(run)
        if not text:
            continue
        if _is_bold(run) and text.strip():
            lead = text[: len(text) - len(text.lstrip())]
            tail = text[len(text.rstrip()):]
            parts.append(f"{lead}**{text.strip()}**{tail}")
        else:
            parts.append(text)
    line = re.sub(r"\*\*\*\*", "", "".join(parts)).rstrip()
    if not line.strip():
        return ""
    heading = re.match(r"(?i)heading\s*(\d)", style)
    if heading:
        return "#" * min(int(heading.group(1)), 6) + " " + line.replace("**", "").strip()
    if level is not None or style.lower().startswith("list"):
        return "  " * (level or 0) + "- " + line.strip()
    return line


def word(path: Path) -> dict:
    """Markdown, the created date, tracked changes (accepted, counted) and comments (author, date, text)."""
    with zipfile.ZipFile(path) as archive:
        doc = ET.fromstring(archive.read("word/document.xml"))
        created = None
        if "docProps/core.xml" in archive.namelist():
            node = ET.fromstring(archive.read("docProps/core.xml")).find(DC + "created")
            created = node.text if node is not None else None
        comments = []
        if "word/comments.xml" in archive.namelist():
            for comment in ET.fromstring(archive.read("word/comments.xml")).iter(W + "comment"):
                text = " ".join("".join(t.text or "" for t in p.iter(W + "t")) for p in comment.iter(W + "p")).strip()
                comments.append({"author": comment.get(W + "author"), "date": comment.get(W + "date"),
                                 "text": redact_text(text)[0]})
    body = doc.find(W + "body")
    lines = [line for line in (paragraph_md(p) for p in (body.iter(W + "p") if body is not None else [])) if line]
    tracked = sum(1 for _ in doc.iter(W + "ins")) + sum(1 for _ in doc.iter(W + "del"))
    return {"text": "\n\n".join(lines) + "\n" if lines else "", "created": created, "paragraphs": len(lines),
            "tracked_changes": tracked, "comments": comments}


def words(text: str) -> list[str]:
    """The words of a text with Markdown markup ignored, for the word-for-word compare."""
    text = re.sub(r"[*#`]", " ", text)
    text = re.sub(r"(?m)^\s*-\s+", " ", text)
    return text.split()


# Spreadsheet: one CSV per sheet.
def _col(ref: str) -> int:
    number = 0
    for char in re.match(r"[A-Z]+", ref).group(0):
        number = number * 26 + ord(char) - 64
    return number - 1


def spreadsheet(path: Path) -> list[tuple[str, str]]:
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            for item in ET.fromstring(archive.read("xl/sharedStrings.xml")).iter(S + "si"):
                shared.append("".join(t.text or "" for t in item.iter(S + "t")))
        rels = {rel.get("Id"): rel.get("Target") for rel in
                ET.fromstring(archive.read("xl/_rels/workbook.xml.rels")).iter(PR + "Relationship")}
        sheets = []
        for sheet in ET.fromstring(archive.read("xl/workbook.xml")).iter(S + "sheet"):
            target = rels.get(sheet.get(R + "id"), "")
            target = target.lstrip("/") if target.startswith("/") else "xl/" + target
            rows = []
            for row in ET.fromstring(archive.read(target)).iter(S + "row"):
                cells: dict[int, str] = {}
                for cell in row.iter(S + "c"):
                    kind = cell.get("t")
                    value = cell.find(S + "v")
                    if kind == "inlineStr":
                        text = "".join(t.text or "" for t in cell.iter(S + "t"))
                    elif value is None:
                        continue
                    elif kind == "s":
                        text = shared[int(value.text)]
                    elif kind == "b":
                        text = "TRUE" if value.text == "1" else "FALSE"
                    else:
                        text = value.text or ""
                    cells[_col(cell.get("r", "A"))] = text
                rows.append([cells.get(index, "") for index in range(max(cells, default=-1) + 1)])
            out = io.StringIO()
            csv.writer(out, lineterminator="\n").writerows(rows)
            sheets.append((sheet.get("name") or f"sheet{len(sheets) + 1}", out.getvalue()))
    return sheets


# Slides: one section per slide, in order.
def slides(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        names = sorted((n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                       key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
        blocks = []
        for number, name in enumerate(names, 1):
            paragraphs = []
            for para in ET.fromstring(archive.read(name)).iter(A + "p"):
                text = "".join(t.text or "" for t in para.iter(A + "t")).strip()
                if text:
                    paragraphs.append(text)
            blocks.append(f"## Slide {number}\n\n" + "\n\n".join(paragraphs))
    return "\n\n".join(blocks) + "\n" if blocks else ""


def pdf_tool() -> str | None:
    return shutil.which("pdftotext")


def _out_path(repo: Path, source: Path, out: str | None, suffix: str) -> Path:
    if out is None:
        return Path(tempfile.mkdtemp(prefix=f"{TEMP_PREFIX}starter-")) / (source.stem + suffix)
    path = Path(out).expanduser().resolve()
    try:
        path.relative_to(repo.resolve())
    except ValueError:
        return path
    raise EngineError("Refused: convert writes to a temp folder outside the repo, never into it.")


def convert(repo: Path, file: str, out: str | None = None) -> dict:
    source = Path(file).expanduser()
    if not source.is_absolute():
        source = repo / source
    if not source.is_file():
        raise EngineError(f"Refused: {file} is not a file.")
    with source.open("rb") as handle:
        kind = file_format(source, handle.read(16)) or "other"  # a format fact, never a meaning
    result: dict = {"source": source.name, "kind": kind, "converted": False, "outputs": []}
    try:
        if kind == "word":
            got = word(source)
            target = _out_path(repo, source, out, ".md")
            _write(target, got["text"], result)
            result.update({key: got[key] for key in ("created", "paragraphs", "tracked_changes")})
            result["comments"] = got["comments"]
        elif kind == "spreadsheet":
            sheets = spreadsheet(source)
            target = _out_path(repo, source, out, ".csv")
            for number, (name, text) in enumerate(sheets, 1):
                slug = "-".join(re.findall(r"[a-z0-9]+", name.lower())) or f"sheet{number}"
                _write(target.with_name(f"{target.stem}-{number:02d}-{slug}.csv"), text, result)
        elif kind == "slides":
            _write(_out_path(repo, source, out, ".md"), slides(source), result)
        elif kind == "pdf":
            tool = pdf_tool()
            if tool is None:
                result["reason"] = ("no PDF tool found: the host reads the PDF and writes the text; "
                                    "the word-for-word compare is skipped")
                return result
            target = _out_path(repo, source, out, ".txt")
            target.parent.mkdir(parents=True, exist_ok=True)
            done = subprocess.run([tool, "-enc", "UTF-8", str(source), str(target)], capture_output=True, check=False,
                                  timeout=300)
            if done.returncode != 0 or not target.is_file():
                result["reason"] = "the PDF tool could not read this file"
                return result
            text = target.read_text(encoding="utf-8", errors="replace")
            if not text.strip():
                result["reason"] = "the PDF has no text layer (a scan); leave it out with a description"
                return result
            result["outputs"].append(str(target))
            result["secrets"] = secret_kinds(text)
        else:
            result["reason"] = f"no faithful text conversion for a {kind} file"
            return result
    except (OSError, KeyError, ValueError, IndexError, AttributeError, zipfile.BadZipFile, ET.ParseError):
        result["reason"] = f"not a readable {kind} file"
        result["outputs"] = []
        return result
    result["converted"] = True
    return result


def _write(path: Path, text: str, result: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    result["outputs"].append(str(path))
    found = set(result.get("secrets") or []) | set(secret_kinds(text))
    result["secrets"] = sorted(found)
