"""Readable references. One helper for every card and text the engine prints.

A coded item (task T3, constraint C2, scenario AC1, fact F-0031, decision
D-0001, assumption A-0001, item I-0001, card C-0001, gap G-0001, passage
p-001, todo td-ab12cd, a note id) shows its plain name first and the code
after it in parentheses::

    Add login page (T3) waits on Approval from person A (C2)

A tight card uses ``short()``: a short name plus the code, never a bare code.
Codes stay searchable and typeable: ``code_of("Add login page (T3)")`` and
``code_of("T3")`` both give ``T3``.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2.names import SPECS_DIR

CODE_TEXT = (
    r"AC\d+|T\d+|C\d+|Q\d+|S\d+|[FGCDAI]-\d{4,}|p-\d{3,}|td-[a-z0-9]{6}|s-\d{4,}"
    r"|\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*"
)
CODE = re.compile(rf"(?<![A-Za-z0-9_/#-])(?:{CODE_TEXT})(?![A-Za-z0-9_-])")
_TRAILING = re.compile(rf"\s*\((?:{CODE_TEXT})\)\s*$")
_KINDS = (
    (re.compile(r"^AC\d+$"), "scenario"),
    (re.compile(r"^T\d+$"), "task"),
    (re.compile(r"^C\d+$"), "constraint"),
    (re.compile(r"^Q\d+$"), "open question"),
    (re.compile(r"^S\d+$"), "screen"),
    (re.compile(r"^F-\d+$"), "fact"),
    (re.compile(r"^G-\d+$"), "gap"),
    (re.compile(r"^C-\d+$"), "card"),
    (re.compile(r"^D-\d+$"), "decision"),
    (re.compile(r"^A-\d+$"), "assumption"),
    (re.compile(r"^I-\d+$"), "item"),
    (re.compile(r"^p-\d+$"), "passage"),
    (re.compile(r"^td-[a-z0-9]{6}$"), "todo"),
    (re.compile(r"^s-\d+$"), "run"),
    (re.compile(r"^\d{4}-\d{2}-\d{2}-"), "note"),
)
SHORT_WORDS = 6


def kind_of(code: str) -> str:
    for pattern, kind in _KINDS:
        if pattern.search(code):
            return kind
    return "item"


def clean_name(name: object, code: str | None = None) -> str:
    """One line, no markdown emphasis, no trailing code, no closing full stop."""
    text = re.sub(r"\s+", " ", str(name or "")).strip()
    text = text.replace("**", "").replace("`", "")
    text = _TRAILING.sub("", text).strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    text = text.rstrip(" .;:,")
    if code and text == code:
        return ""
    return text


def fallback(code: str) -> str:
    return f"Unnamed {kind_of(code)}"


def ref(name: object, code: str) -> str:
    """``Plain name (CODE)``. A missing name says what kind of item it is."""
    text = clean_name(name, code) or fallback(code)
    return f"{text} ({code})"


def short(name: object, code: str, words: int = SHORT_WORDS) -> str:
    """A tight reference: the first few words of the name, then the code."""
    text = clean_name(name, code) or fallback(code)
    parts = text.split(" ")
    if len(parts) > words:
        text = " ".join(parts[:words]).rstrip(" .;:,") + "…"
    return f"{text} ({code})"


def join(items: list[str]) -> str:
    return ", ".join(items)


def code_of(value: object) -> str | None:
    """The code a person typed: the bare code, or a name with the code in parentheses."""
    text = str(value or "").strip()
    if not text:
        return None
    if CODE.fullmatch(text):
        return text
    if re.fullmatch(r"[a-z]{1,2}\d+", text) and CODE.fullmatch(text.upper()):
        return text.upper()
    match = re.search(rf"\(({CODE_TEXT})\)\s*$", text)
    return match.group(1) if match else None


def _drop_comments(text: str) -> str:
    """Remove HTML comments in one pass. An unclosed comment runs to the end."""
    out = []
    at = 0
    while True:
        start = text.find("<!--", at)
        if start < 0:
            out.append(text[at:])
            break
        out.append(text[at:start] + " ")
        stop = text.find("-->", start + 4)
        if stop < 0:
            break
        at = stop + 3
    return "".join(out)


def bare_codes(text: str) -> list[str]:
    """Codes printed without a name in front of them.

    Command spans in backticks, fenced blocks (literal file text), HTML
    anchors and comments, link targets, and ``#anchor`` fragments are input
    or plumbing and do not count. A code
    counts as named when it sits alone in parentheses after a name.
    """
    body = _drop_comments(text)
    body = re.sub(r"(?ms)^```[^\n]*\n.*?^```[ \t]*$", " ", body)
    body = re.sub(r"`[^`\n]*`", " ", body)
    body = re.sub(r'\bid="[^"]*"', " ", body)
    body = re.sub(r"\]\([^)]*\)", "] ", body)
    body = re.sub(r"(?:sot|docs)/[^\s)\]]+", " ", body)
    found = []
    for match in CODE.finditer(body):
        before = body[: match.start()]
        after = body[match.end():]
        if before.endswith("(") and after.startswith(")"):
            prefix = before[:-1].rstrip()
            if prefix and not prefix.endswith((",", "(", ":")):
                continue
        found.append(match.group(0))
    return found


class Names:
    """Plain names for codes, read from the project files and the folded log."""

    def __init__(self) -> None:
        self._names: dict[str, str] = {}
        self._passages: dict[tuple[str, str], str] = {}
        self._scoped: dict[tuple[str, str], str] = {}

    def add(self, code: str, name: object) -> None:
        text = clean_name(name, code)
        if code and text:
            self._names[code] = text

    def add_passage(self, note: str, passage: str, quote: object) -> None:
        text = clean_name(quote, passage)
        if text:
            self._passages[(note, passage)] = text

    def name(self, code: str, spec: str | None = None) -> str:
        if spec and (spec, code) in self._scoped:
            return self._scoped[(spec, code)]
        return self._names.get(code, "")

    def ref(self, code: str, spec: str | None = None) -> str:
        return ref(self.name(code, spec), code)

    def short(self, code: str, words: int = SHORT_WORDS, spec: str | None = None) -> str:
        return short(self.name(code, spec), code, words)

    def refs(self, codes: list[str], *, tight: bool = True, spec: str | None = None) -> str:
        shown = [self.short(code, spec=spec) if tight else self.ref(code, spec) for code in codes]
        return join(shown) if shown else "none"

    def passage(self, note: str, passage: str, *, tight: bool = True) -> str:
        text = self._passages.get((note, passage), "")
        return short(text, passage) if tight else ref(text, passage)

    # Loaders -----------------------------------------------------------

    def load_state(self, state: dict | None) -> "Names":
        if not state:
            return self
        for note_id, note in (state.get("notes") or {}).items():
            self.add(note_id, note.get("title") or "")
            for passage in note.get("passage_list") or []:
                self.add_passage(note_id, passage["id"], passage.get("quote"))
        for fact_id, fact in (state.get("facts") or {}).items():
            self.add(fact_id, fact.get("quote"))
        for decision_id, decision in (state.get("decisions") or {}).items():
            self.add(decision_id, decision.get("accepting") or decision.get("check") or decision.get("question"))
        for assumption_id, row in (state.get("assumptions") or {}).items():
            self.add(assumption_id, row.get("text"))
        for item_id, item in (state.get("items") or {}).items():
            self.add(item_id, item.get("text"))
        for card_id, card in (state.get("cards") or {}).items():
            self.add(card_id, card.get("question"))
        for gap_id, gap in (state.get("gaps") or {}).items():
            kind = gap.get("kind") or ""
            spec = gap.get("spec") or ""
            self.add(gap_id, f"{kind} gap on {spec}".strip() if spec else f"{kind} gap".strip())
        return self

    def load_tasks(self, text: str | None) -> "Names":
        for code, name in task_names(text or "").items():
            self.add(code, name)
        return self

    def load_spec(self, text: str | None) -> "Names":
        for code, name in spec_names(text or "").items():
            self.add(code, name)
        return self

    def load_repo(self, repo: Path, spec: str | None = None) -> "Names":
        """Spec and task names. Each spec's names are kept under that spec.

        T1 exists in many specs, so a code is also a plain (spec-free) name
        only when every spec that has it gives it the same name, or when
        ``spec`` picks one spec.
        """
        root = repo / SPECS_DIR
        if not root.is_dir():
            return self
        folders = [root / spec] if spec else sorted(path for path in root.iterdir() if path.is_dir())
        seen: dict[str, set[str]] = {}
        for folder in folders:
            found: dict[str, str] = {}
            for name, reader in (("spec.md", spec_names), ("tasks.md", task_names)):
                path = folder / name
                if not path.is_file():
                    continue
                try:
                    rows = reader(path.read_text(encoding="utf-8"))
                except (OSError, UnicodeError):
                    continue
                for code, text in rows.items():
                    found.setdefault(code, text)
            for code, text in found.items():
                if text:
                    self._scoped[(folder.name, code)] = text
                    seen.setdefault(code, set()).add(text)
        for code, texts in seen.items():
            if len(texts) == 1:
                self.add(code, next(iter(texts)))
        return self


def names_for(repo: Path | None = None, *, spec: str | None = None, state: dict | None = None) -> Names:
    names = Names()
    if repo is not None:
        names.load_repo(repo, spec)
    names.load_state(state)
    return names


_MARKS = re.compile(r"\s*\((?:spec|verify|plan|host setup|size|after|needs)[^)]*\)", re.IGNORECASE)


def task_names(text: str) -> dict[str, str]:
    """``- [ ] T1 Keep the feed (spec: AC1)`` gives ``{"T1": "Keep the feed"}``.

    The rows are the shared parser's (``slice_parse.task_rows``).
    """
    from crav1_2.slice_parse import task_rows

    found: dict[str, str] = {}
    for row in task_rows(text):
        body = re.sub(r"<!--.*?-->", "", row.text)
        body = _MARKS.sub("", body)
        body = re.sub(r"\s+—\s+.*$", "", body)
        found.setdefault(row.id, clean_name(body))
    return found


_LABELLED = re.compile(r"^\s*(?:-\s*)?(?:\*\*)?([A-Z]{1,2}\d+)(?:\*\*)?\s*[:.]\s+(.+)$")
_TAILED = re.compile(r"^\s*-\s+(.+?)\s*\(([A-Z]{1,2}\d+)\)\s*[.]?\s*$")
_HEADED = re.compile(r"^#{3,4}\s+(?:Scenario:\s*)?([A-Z]{1,2}\d+)\s*[:.]\s*(.+?)\s*$")


def spec_names(text: str) -> dict[str, str]:
    """Labelled spec lines: ``- C2: name``, ``- name (C2)``, and ``### AC1: name``."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        if line.lstrip().startswith(("Given ", "When ", "Then ", "And ", "But ")):
            continue
        for pattern, code_group, name_group in ((_HEADED, 1, 2), (_LABELLED, 1, 2), (_TAILED, 2, 1)):
            match = pattern.match(line)
            if match:
                code = match.group(code_group)
                name = re.sub(r"<!--.*?-->", "", match.group(name_group))
                name = re.sub(r"^\[[ xX]\]\s*", "", name)
                found.setdefault(code, clean_name(name))
                break
    return found
