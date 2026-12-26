"""`starter check`: the faithful checks a script can make (2.0.0-alpha.14).

Reads one JSON object (stdin), every key optional:

- ``quotes``: ``[{path, quote, lines?}]``, each quote is in its source at the
  cited lines (the add-to-sot quote check);
- ``docx``: ``[{source, converted}]``, the converted Word text matches word for word;
- ``labels``: ``[{diagram, labels}]``, every label noted from an image appears in
  the converted diagram (``--labels FILE DIAGRAM`` is the short form; FILE holds
  one label per line);
- ``svg``: ``[path]``, well-formed XML with no script and no outside link;
- ``code``: ``[{path, lines?, commit}]``, the commit, the path at it and the line span exist;
- ``decisions``: ``[{question, chosen, source?}]``, two decisions on one question;
- ``dates``: ``[{text, where}]``, a date that reads two ways (03/04).

Each problem names the check and the place, never a quoted value. Read-only.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from crav1_2.add_to_sot import _span as span  # the add-to-sot quote check reads lines the same way
from crav1_2.errors import EngineError
from crav1_2.starter_convert import word, words

KEYS = ("quotes", "docx", "labels", "svg", "code", "decisions", "dates")
_LINES = re.compile(r"^L(\d+)(?:-L(\d+))?$")
_COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
_AMBIGUOUS = re.compile(r"(?<![\d/.-])(\d{1,2})([/.-])(\d{1,2})(?:\2(\d{2,4}))?(?![\d/-])(?!\.\d)")
_SVG = "{http://www.w3.org/2000/svg}"


def _file(repo: Path, raw: str) -> Path:
    path = Path(raw).expanduser()
    return path if path.is_absolute() else repo / path


def _read(repo: Path, raw: str) -> str | None:
    try:
        return _file(repo, raw).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


def span_of(lines: object) -> str | None:
    """A line span as ``L58-L60``; one line, ``L58``, is ``L58-L58`` (2.0.0-alpha.18). None when it is neither."""
    match = _LINES.fullmatch(str(lines or ""))
    if not match:
        return None
    return f"L{match.group(1)}-L{match.group(2) or match.group(1)}"


def quotes(repo: Path, rows: list[dict]) -> list[dict]:
    out = []
    for index, row in enumerate(rows):
        where = f"{row.get('path')} {row.get('lines') or ''}".strip()
        body = _read(repo, str(row.get("path") or ""))
        quote = str(row.get("quote") or "")
        cited = span_of(row.get("lines")) if row.get("lines") else None
        count = len(body.splitlines()) if body is not None else 0
        if body is None:
            out.append({"check": "quote", "where": where, "what": "the source is not a readable text file"})
        elif cited and int(cited.rsplit("L", 1)[1]) > count:
            # A span past the end says so, with the line count (2.0.0-alpha.20).
            out.append({"check": "quote", "where": where,
                        "what": f"quote {index + 1}: {cited} is past the end of the file, which has "
                                f"{count} line{'s' if count != 1 else ''}"})
        elif row.get("lines") and not (cited and quote in span(body, cited)):
            out.append({"check": "quote", "where": where, "what": f"quote {index + 1} is not at the cited lines"})
        elif not quote or quote not in body:
            out.append({"check": "quote", "where": where, "what": f"quote {index + 1} is not in the source"})
    return out


def docx(repo: Path, rows: list[dict]) -> list[dict]:
    out = []
    for row in rows:
        where = Path(str(row.get("source"))).name
        try:
            want = words(word(_file(repo, str(row["source"])))["text"])
        except Exception:  # noqa: BLE001  any unreadable Word file is one finding
            out.append({"check": "docx", "where": where, "what": "not a readable Word file"})
            continue
        have = words(_read(repo, str(row.get("converted") or "")) or "")
        first = next((i for i, (x, y) in enumerate(zip(want, have)) if x != y), None)
        if first is not None or len(want) != len(have):
            at = first if first is not None else min(len(want), len(have))
            out.append({"check": "docx", "where": where, "what": f"the converted text differs at word {at}"})
    return out


def labels(repo: Path, rows: list[dict]) -> list[dict]:
    out = []
    for row in rows:
        text = _read(repo, str(row.get("diagram") or ""))
        where = Path(str(row.get("diagram"))).name
        if text is None:
            out.append({"check": "labels", "where": where, "what": "the diagram is not a readable text file"})
            continue
        flat = " ".join(text.split()).casefold()
        missing = [label for label in row.get("labels") or [] if " ".join(str(label).split()).casefold() not in flat]
        if missing:
            out.append({"check": "labels", "where": where,
                        "what": f"{len(missing)} of {len(row.get('labels') or [])} labels are missing"})
    return out


def svg(repo: Path, paths: list[str]) -> list[dict]:
    out = []
    for raw in paths:
        where = Path(str(raw)).name
        text = _read(repo, str(raw))
        try:
            root = ET.fromstring(text or "")
        except ET.ParseError:
            out.append({"check": "svg", "where": where, "what": "not well-formed XML"})
            continue
        if re.search(r"<!(?:DOCTYPE|ENTITY)", text or "", re.I):
            out.append({"check": "svg", "where": where, "what": "has a DOCTYPE or an entity"})
        for node in root.iter():
            tag = node.tag.rsplit("}", 1)[-1].lower()
            if tag in ("script", "foreignobject"):
                out.append({"check": "svg", "where": where, "what": f"has a {tag} element"})
            for key, value in node.attrib.items():
                name = key.rsplit("}", 1)[-1].lower()
                if name.startswith("on"):
                    out.append({"check": "svg", "where": where, "what": f"has an {name} handler"})
                elif name == "href" and not value.strip().startswith("#"):
                    out.append({"check": "svg", "where": where, "what": "links outside the file"})
                elif re.search(r"url\(\s*['\"]?(?!#)", value):
                    out.append({"check": "svg", "where": where, "what": "links outside the file"})
    return _unique(out)


def _git(repo: Path, *args: str) -> str | None:
    try:
        from crav1_2.run_rules import git_env  # noqa: PLC0415  rev:path stays as written on Git Bash (C005)

        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False, timeout=60,
                              env=git_env())
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def code(repo: Path, rows: list[dict]) -> list[dict]:
    out = []
    for row in rows:
        path, commit, lines = str(row.get("path") or ""), str(row.get("commit") or ""), row.get("lines")
        where = " ".join(part for part in (path, str(lines or ""), "@", commit) if part)
        if not _COMMIT.fullmatch(commit) or _git(repo, "cat-file", "-e", f"{commit}^{{commit}}") is None:
            out.append({"check": "code", "where": where, "what": "the commit does not exist"})
            continue
        body = _git(repo, "show", f"{commit}:{path}")
        if body is None:
            out.append({"check": "code", "where": where, "what": "the path does not exist at that commit"})
            continue
        if lines:
            match = re.fullmatch(r"L(\d+)-L(\d+)", span_of(lines) or "")
            count = len(body.splitlines())
            if not match or not 1 <= int(match.group(1)) <= int(match.group(2)) <= count:
                out.append({"check": "code", "where": where, "what": "the line span is outside the file"})
    return out


def decisions(rows: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    out = []
    for row in rows:
        groups.setdefault(" ".join(str(row.get("question") or "").split()).casefold(), []).append(row)
        # The pick is one of the options (2.0.0-alpha.20), the check the preview makes, named here first.
        options = row.get("options")
        if isinstance(options, list) and options and str(row.get("chosen") or "").strip().casefold() not in {
                str(option).strip().casefold() for option in options}:
            out.append({"check": "decisions", "where": str(row.get("source") or "?"),
                        "what": f"the pick \"{row.get('chosen')}\" is not one of the options of \"{row.get('question')}\"",
                        "question": row.get("question")})
    for key, group in groups.items():
        if len(group) < 2:
            continue
        picks = {str(row.get("chosen") or "").strip().casefold() for row in group}
        where = ", ".join(str(row.get("source") or "?") for row in group)
        what = "two decisions on one question, same pick" if len(picks) == 1 else "two decisions on one question"
        out.append({"check": "decisions", "where": where, "what": what, "question": group[0].get("question")})
    return out


def dates(rows: list[dict]) -> list[dict]:
    out = []
    for row in rows:
        for match in _AMBIGUOUS.finditer(str(row.get("text") or "")):
            first, second = int(match.group(1)), int(match.group(3))
            if 1 <= first <= 12 and 1 <= second <= 12 and first != second:
                out.append({"check": "dates", "where": str(row.get("where") or "?"),
                            "what": f"{match.group(0)} reads two ways (day/month or month/day)"})
    return out


def _unique(rows: list[dict]) -> list[dict]:
    seen, out = set(), []
    for row in rows:
        key = (row["check"], row["where"], row["what"])
        if key not in seen:
            seen.add(key)
            out.append(row)
    return out


def check(repo: Path, payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise EngineError("Refused: starter check reads one JSON object.")
    extra = sorted(set(payload) - set(KEYS))
    if extra:
        raise EngineError(f"Refused: starter check has no key {extra[0]}. Keys: {', '.join(KEYS)}.")
    problems = (quotes(repo, payload.get("quotes") or []) + docx(repo, payload.get("docx") or [])
                + labels(repo, payload.get("labels") or []) + svg(repo, payload.get("svg") or [])
                + code(repo, payload.get("code") or []) + decisions(payload.get("decisions") or [])
                + dates(payload.get("dates") or []))
    checked = {key: len(payload.get(key) or []) for key in KEYS if payload.get(key)}
    return {"ok": not problems, "checked": checked, "problems": problems}


def labels_file(path: str) -> list[str]:
    try:
        text = Path(path).expanduser().read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise EngineError(f"Refused: {path} is not a readable labels file.") from exc
    return [line.strip() for line in text.splitlines() if line.strip()]
