"""Read-only view of sot/. Writes nothing."""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.refs import Names, names_for, ref, short
from crav1_2.repo import read_events, require_init
from crav1_2.views import view_files

_ABOUT = re.compile(r"^about-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)$", re.IGNORECASE)

_WORDS = "Words: none, facts, decisions, assumptions, about-<topic>."


def show_sot(repo: Path, words: list[str]) -> dict:
    mode, topic = _words(words)
    require_init(repo)
    state = fold_events(read_events(repo))
    names = names_for(repo, state=state)
    from crav1_2.view_run import views_on  # noqa: PLC0415

    from crav1_2.repos import for_views  # noqa: PLC0415  read once; citations become links (2.0.0-alpha.19)

    files = view_files(state, names, views=views_on(repo), repos=for_views(repo))
    if mode == "index":
        text = files["sot/index.md"]
    elif mode == "facts":
        text = files["sot/facts.md"]
    elif mode == "decisions":
        text = files["sot/decisions.md"]
    elif mode == "assumptions":
        text = files["sot/assumptions.md"]
    else:
        text = _about(state, topic or "", names)
    broken = _broken(repo, state, names)
    if broken:
        text = text.rstrip("\n") + "\n\n## Broken pointers\n" + "\n".join(broken) + "\n"
    return {"wrote": False, "word": "none" if mode == "index" else words[0], "text": text}


def _words(words: list[str]) -> tuple[str, str | None]:
    if not words or words == ["none"]:
        return "index", None
    if len(words) != 1:
        raise EngineError("Refused: show-sot takes one word. " + _WORDS)
    word = words[0]
    if word in {"facts", "decisions", "assumptions"}:
        return word, None
    topic = _about_topic(word)
    if topic:
        return "about", topic
    raise EngineError("Refused: unknown word. " + _WORDS)


def _about_topic(word: str) -> str | None:
    """The topic after about-, keeping the case the user typed."""
    match = _ABOUT.fullmatch(word)
    if not match:
        return None
    topic = match.group(1)
    if topic.casefold() == "about" and "-" not in topic:
        return None
    return topic


def _mentions(text: str, topic: str) -> bool:
    hay = text.lower()
    needle = topic.lower()
    spaced = needle.replace("-", " ")
    return needle in hay or (spaced != needle and spaced in hay)


def _about(state: dict, topic: str, names: Names | None = None) -> str:
    names = names or names_for(state=state)
    hits = []
    for note in sorted(state["notes"].values(), key=lambda item: item["note"]):
        shown = names.short(note["note"])
        if _mentions(note.get("title") or "", topic):
            hits.append(f"- {names.ref(note['note'])}")
        for passage in note.get("passage_list") or []:
            blob = passage.get("quote", "") + " " + (passage.get("answers") or "")
            if _mentions(blob, topic):
                hits.append(f"- \"{passage['quote']}\" ({passage['id']}) · in {shown}")
        for block in note.get("know") or []:
            blob = (block.get("heading") or "") + " " + (block.get("body") or "")
            if _mentions(blob, topic):
                hits.append(f"- Know about this: {block.get('heading', '')} · in {shown}")
    for decision in sorted(state["decisions"].values(), key=lambda item: item["decision"]):
        blob = " ".join(str(decision.get(key) or "") for key in ("chosen", "accepting", "check"))
        if _mentions(blob, topic):
            later = decision.get("superseded_by")
            mark = f" · superseded by {names.short(later)}" if later else ""
            hits.append(f"- {names.ref(decision['decision'])}{mark}")
    for row in sorted(state["assumptions"].values(), key=lambda item: item["assumption"]):
        if _mentions(row.get("text") or "", topic):
            hits.append(f"- {names.ref(row['assumption'])}")
    body = "\n".join(hits) if hits else "(none)"
    return f"# About {_header_topic(topic, state)}\n\n{body}\n"


def _header_topic(topic: str, state: dict) -> str:
    """Show the topic without lowercasing an acronym the notes already use."""
    forms: dict[str, set[str]] = {}
    chunks = []
    for note in state["notes"].values():
        chunks.append(str(note.get("title") or ""))
        for passage in note.get("passage_list") or []:
            chunks.append(str(passage.get("quote") or ""))
        for block in note.get("know") or []:
            chunks.append(str(block.get("heading") or ""))
            chunks.append(str(block.get("body") or ""))
    for token in re.findall(r"[A-Za-z0-9]+", " ".join(chunks)):
        forms.setdefault(token.casefold(), set()).add(token)
    parts = []
    for part in topic.split("-"):
        if len(part) >= 2 and part.isalpha() and part.isupper():
            parts.append(part)
            continue
        acronym = next(
            (
                form
                for form in sorted(forms.get(part.casefold(), ()))
                if len(form) >= 2 and form.isalpha() and form.isupper()
            ),
            None,
        )
        parts.append(acronym or part)
    return " ".join(parts)


def _checkout(project: Path, name: str) -> Path | None:
    from crav1_2.repos import for_views  # noqa: PLC0415

    entry = next((item for item in for_views(project) or [] if item["repo"] == name), None)
    if entry is None:
        return None
    base = Path(entry["location"]) if Path(entry["location"]).is_absolute() else project / entry["location"]
    return base if base.is_dir() else None


def _broken(repo: Path, state: dict, names: Names | None = None) -> list[str]:
    """Source files that no longer hold the quote, and note pointers that do not resolve."""
    names = names or names_for(state=state)
    lines = []
    notes = state["notes"]
    for note in sorted(notes.values(), key=lambda item: item["note"]):
        ids = {item["id"] for item in note.get("passage_list") or []}
        shown = names.short(note["note"])
        page = repo / "sot" / note["note"] / "note.md"
        if not page.is_file():
            lines.append(f"- {shown}: note file is missing")
        else:
            try:
                page_text = page.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                page_text = ""
                lines.append(f"- {shown}: note file is not UTF-8 text")
            else:
                for passage in note.get("passage_list") or []:
                    anchor = f'id="{passage["id"]}"'
                    if anchor not in page_text:
                        lines.append(f"- {short(passage.get('quote'), passage['id'])} in {shown}: note has no anchor")
        for block in note.get("know") or []:
            for cite in block.get("cites") or []:
                if cite not in ids:
                    lines.append(f"- {shown}: cite {short('', cite)} is not a passage")
        for passage in note.get("passage_list") or []:
            path = passage.get("path")
            if not path:
                continue
            file_path = repo / path
            if passage.get("repo"):
                # A passage cited in a recorded client repo (2.0.0-alpha.19) is read from that repo's checkout; a
                # repo the record does not hold, or one not checked out here, is not checked.
                base = _checkout(repo, passage["repo"])
                if base is None:
                    continue
                file_path = base / path
            quote = passage.get("quote") or ""
            if not file_path.is_file():
                problem = "file is missing"
            else:
                try:
                    body = file_path.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    problem = "file is not UTF-8 text"
                else:
                    problem = "" if quote in body else "quote is gone"
            if problem:
                lines.append(f"- {short(quote, passage['id'])} in {shown}: {problem}")
    for fact in sorted(state["facts"].values(), key=lambda item: item["fact"]):
        note = notes.get(fact["note"])
        fact_shown = short(fact.get("quote"), fact["fact"])
        if note is None:
            lines.append(f"- {fact_shown}: note {short('', fact['note'])} is missing")
            continue
        ids = {item["id"] for item in note.get("passage_list") or []}
        if fact.get("passage") not in ids:
            lines.append(
                f"- {fact_shown}: {short('', fact['passage'])} is not in {names.short(fact['note'])}"
            )
    return lines
