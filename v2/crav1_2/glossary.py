"""The glossary words (2.0.0-alpha.42, C142, A10 D9): ``look-up`` and ``research-terms``.

The glossary is one system notes page (``known.GLOSSARY``), written only through ``system_notes.write_system_page``:
one row per term, kept in sorted place by term, each with the meaning and the source that states it. A meaning no
source states is marked "to be researched".

- ``glossary look-up [<term>] [as-file]`` shows the glossary, or one term with its sources. A starting lens on the
  shared read (``known.gather``): when the glossary has no row for the term, it widens to the notes, specs, system
  notes and code, and names where each part came from. With ``as-file`` it writes the working copy in the project
  folder (``paths.GLOSSARY_LIST``, git-ignored) and nothing else; without it, nothing.
- ``glossary research [<terms>] [yes]`` (terms split by commas) reads what is known about each term, or every term
  marked to be researched. A meaning found in chat or on the web comes on stdin (``{"meanings": [{"term",
  "meaning", "from": "chat"|"web", "source", "quote"}]}``); with yes it is captured as a note first, through
  add-to-sot, and only then added to the glossary with that note as its source. A term with no meaning found gets
  its row marked to be researched. A row whose meaning a source states is never rewritten.

A glossary gap never becomes a question (A10 D9): neither word appends ``question.opened``, ever.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from crav1_2 import known
from crav1_2.errors import EngineError

GLOSSARY = known.GLOSSARY
RESEARCH = "to be researched"
TITLE = "# Glossary"
INTRO = ("The words this project uses, what each one means, and where that meaning comes from. A meaning no source "
         "states is marked to be researched.")
# The areas look-up widens to when the glossary has no row (the shared read, decision 54).
WIDE = ("sot", "specs", "system", "code")
TERM_CAP = 80
MEANING_CAP = 400
SHOWN = 6
FROM = {"chat": ("from-chat", "chat"), "web": ("from-document", "document")}
USAGE = ("glossary look-up [<term>] [as-file] [repo <name>] | glossary research [<term>, <term>...] [yes] "
         "(meanings on stdin)")
NO_QUESTION = "A glossary gap is not a question: none was opened."

_ROW = re.compile(r"^[-*]\s+(?:\*\*(?P<bold>[^*]+?)\*\*|(?P<bare>[^:*`][^:]*?))\s*:\s*(?P<rest>.*?)\s*$")
_SOURCE = re.compile(r"^(?P<meaning>.*?)\s*Source:\s*(?P<source>.+?)\.?\s*$")
_SLUG = re.compile(r"[^a-z0-9]+")


# The page ------------------------------------------------------------------------------------------------------


def key(term: str) -> str:
    """The sort and match key of a term: case, hyphens and spacing do not count."""
    return " ".join(str(term).replace("-", " ").replace("_", " ").casefold().split())


def parse_row(line: str) -> dict | None:
    match = _ROW.match(line)
    if not match:
        return None
    term = (match.group("bold") or match.group("bare") or "").strip()
    rest = match.group("rest").strip()
    source = None
    found = _SOURCE.match(rest)
    if found:
        rest, source = found.group("meaning").strip(), found.group("source").strip().strip("`").strip()
    meaning = rest.strip()
    if meaning.endswith(f"({RESEARCH})"):
        meaning, source = meaning[: -len(RESEARCH) - 2].strip(), None
    meaning = meaning.rstrip(".").strip()
    if not term:
        return None
    if not meaning or meaning.casefold() == RESEARCH:
        meaning = RESEARCH
    return {"term": term, "meaning": meaning, "source": source or None}


def parse_page(text: str) -> tuple[str, list[dict], str]:
    """(title, rows, the rest): the rows are the top-level bullets before the first ``## `` heading; from that
    heading on, the page is kept as it is."""
    title, rows, rest = TITLE, [], ""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("## "):
            rest = "\n".join(lines[index:]).rstrip("\n") + "\n"
            break
        if line.startswith("# ") and title == TITLE:
            title = line.rstrip()
            continue
        row = parse_row(line)
        if row:
            rows.append(row)
    return title, rows, rest


def researched(row: dict) -> bool:
    """A row whose meaning some source states."""
    return bool(row.get("source")) and row.get("meaning") != RESEARCH


def row_line(row: dict) -> str:
    if row["meaning"] == RESEARCH:
        return f"- **{row['term']}**: {RESEARCH}."
    meaning = row["meaning"].rstrip(".") + "."
    if row.get("source"):
        return f"- **{row['term']}**: {meaning} Source: `{row['source']}`."
    return f"- **{row['term']}**: {meaning} ({RESEARCH})"


def render(title: str, rows: list[dict], rest: str = "") -> str:
    ordered = sorted(rows, key=lambda row: (key(row["term"]), row["term"]))
    body = [title, "", INTRO, ""] + [row_line(row) for row in ordered]
    text = "\n".join(body).rstrip("\n") + "\n"
    return text + ("\n" + rest if rest else "")


def read_page(project: Path) -> tuple[str, list[dict], str, bool]:
    path = Path(project) / GLOSSARY
    if not path.is_file() or path.is_symlink():
        return TITLE, [], "", False
    title, rows, rest = parse_page(path.read_text(encoding="utf-8"))
    return title, rows, rest, True


def find(rows: list[dict], term: str) -> dict | None:
    wanted = key(term)
    return next((row for row in rows if key(row["term"]) == wanted), None)


def merge(rows: list[dict], new: list[dict]) -> tuple[list[dict], list[str]]:
    """The rows with the new ones in their sorted place. A row whose meaning a source states is never rewritten; a
    sourced meaning fills a row still to be researched; a row to be researched never replaces anything. Returns
    the rows and the terms that changed."""
    out = [dict(row) for row in rows]
    changed = []
    for row in new:
        old = find(out, row["term"])
        if old is None:
            out.append(dict(row))
            changed.append(row["term"])
        elif row["meaning"] != RESEARCH and row.get("source") and not researched(old):
            old.update(meaning=row["meaning"], source=row.get("source"))
            changed.append(old["term"])
    return sorted(out, key=lambda item: (key(item["term"]), item["term"])), changed


def write_rows(project: Path, new: list[dict]) -> tuple[str | None, list[str]]:
    """Add rows to the glossary through the system notes' one writer, in sorted place by term. Returns the page
    path (None when nothing changed) and the terms written."""
    from crav1_2.system_notes import write_system_page  # noqa: PLC0415  the one system notes writer

    title, rows, rest, _exists = read_page(project)
    rows, changed = merge(rows, new)
    if not changed:
        return None, []
    return write_system_page(project, GLOSSARY, render(title, rows, rest)), changed


# look-up --------------------------------------------------------------------------------------------------------


def _term_words(words: list[str]) -> str:
    term = " ".join(words).strip()
    if len(term) > TERM_CAP or "\n" in term:
        raise EngineError(f"Refused: a term is one line of at most {TERM_CAP} characters.")
    return term


def _hit_lines(hits: dict[str, list[dict]], areas=WIDE) -> tuple[list[str], list[str]]:
    lines, cited = [], []
    for area in areas:
        rows = known.rank(hits.get(area) or [], SHOWN)
        if not rows:
            continue
        cited.append(area)
        lines += ["", f"## From {known.LABELS[area]}"]
        for row in rows:
            weak = f" ({row['weak']})" if row.get("weak") else ""
            lines.append(f"- {row['text']}{weak} · `{row['source']}`")
    return lines, cited


def _reminder() -> str:
    """The reminder sentence (decision 35, C001): every glossary word prints it, where the spec and feature words
    meet; the glossary page and its working copy stay as they are."""
    from crav1_2 import words as wt  # noqa: PLC0415

    return wt.REMINDER


def _research_next(term: str | None = None) -> str:
    from crav1_2 import words as wt  # noqa: PLC0415

    why = ("Find its meaning in this chat or on the web; it is captured as a note first, then added:" if term else
           "Research the terms marked to be researched:")
    return wt.run_next(why, "what-do-we-know", "research-terms", *([term] if term else []))


def look_up(project: Path, words: list[str], repo_name: str | None = None) -> dict:
    """``glossary look-up [<term>] [as-file]``. Writes only the working copy, and only with as-file."""
    from crav1_2 import paths  # noqa: PLC0415
    from crav1_2.repo import require_init  # noqa: PLC0415

    require_init(project)
    as_file = "as-file" in words
    term = _term_words([word for word in words if word != "as-file"])
    _title, rows, _rest, exists = read_page(project)
    ending = ""
    widened = False
    cited: list[str] = []
    hits: dict[str, list[dict]] = {}
    if not term:
        waiting = [row for row in rows if not researched(row)]
        lines = [TITLE, ""]
        if rows:
            lines += [f"{len(rows)} term{'s' if len(rows) != 1 else ''}, from `{GLOSSARY}`."
                      + (f" {len(waiting)} {'is' if len(waiting) == 1 else 'are'} to be researched." if waiting
                         else ""), ""]
            lines += [row_line(row) for row in sorted(rows, key=lambda item: key(item["term"]))]
        else:
            lines.append("The glossary has no row yet." if exists else f"There is no glossary yet (`{GLOSSARY}`).")
        if waiting:
            ending = _research_next()
        row = None
    else:
        row = find(rows, term)
        terms = known.terms_of(term)
        found = known.gather(project, terms, repo_name=repo_name, areas=WIDE)
        hits = found["hits"]
        lines = [f"# Glossary: {term}", ""]
        if row is not None:
            lines.append(row_line(row)[2:])
            lines.append(f"Source: `{row['source']}`." if researched(row) else
                         f"No source states it yet: it is marked {RESEARCH}.")
            extra, cited = _hit_lines(hits)
            if extra:
                lines += ["", "Where else it is used:"] + extra
            if not researched(row):
                ending = _research_next(term)
        else:
            widened = True
            extra, cited = _hit_lines(hits)
            lead = (f"The glossary has no row for {term}" + (", so the answer widened to the notes, specs, system "
                                                            "notes and code"))
            if cited:
                lines.append(lead + ": " + ", ".join(known.LABELS[area] for area in cited) + ".")
                lines += extra
            else:
                lines.append(lead + ", and they do not mention it either.")
            lines += ["", NO_QUESTION]
            ending = _research_next(term)
        for note in found.get("notes") or []:
            lines += ["", note]
    text = "\n".join(lines).rstrip("\n") + "\n"
    out = {"term": term or None, "row": row, "widened": widened, "areas": cited,
           "hits": {area: [{name: hit[name] for name in ("area", "text", "source") if name in hit}
                           for hit in known.rank(hits.get(area) or [], SHOWN)] for area in cited}}
    if as_file:
        paths.guarded_write(project, paths.GLOSSARY_LIST, text.encode("utf-8"))
        return {**out, "wrote": True, "paths": [paths.GLOSSARY_LIST],
                "text": text + f"\n{_reminder()}\nWrote only `{paths.GLOSSARY_LIST}`, the git-ignored working copy.\n",
                **({"ending": ending} if ending else {})}
    return {**out, "wrote": False, "text": text + f"\n{_reminder()}\nRead-only: wrote nothing.\n",
            **({"ending": ending} if ending else {})}


# research-terms -------------------------------------------------------------------------------------------------


def _split_terms(words: list[str]) -> list[str]:
    text = " ".join(words)
    parts = [part.strip() for part in text.split(",")] if "," in text else [text.strip()]
    out = []
    for part in parts:
        if part:
            term = _term_words([part])
            if key(term) not in {key(item) for item in out}:
                out.append(term)
    return out


def _one_line(value: object, what: str, cap: int) -> str:
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or len(value) > cap:
        raise EngineError(f"Refused: {what} is one line of at most {cap} characters.")
    return " ".join(value.split())


def _meanings(payload: dict | None) -> list[dict]:
    payload = payload or {}
    extra = set(payload) - {"meanings"}
    if extra:
        raise EngineError(f"Refused: research-terms reads {{\"meanings\": [...]}}, not {sorted(extra)[0]}.")
    raw = payload.get("meanings") or []
    if not isinstance(raw, list):
        raise EngineError("Refused: meanings is a list of {\"term\", \"meaning\", \"from\", \"source\", \"quote\"}.")
    out = []
    for item in raw:
        if not isinstance(item, dict) or set(item) - {"term", "meaning", "from", "source", "quote"}:
            raise EngineError("Refused: a meaning is {\"term\", \"meaning\", \"from\": \"chat\"|\"web\", \"source\", "
                              "\"quote\"}.")
        where = item.get("from")
        if where not in FROM:
            raise EngineError("Refused: from says where the meaning was found: chat or web.")
        out.append({"term": _one_line(item.get("term"), "term", TERM_CAP),
                    "meaning": _one_line(item.get("meaning"), "meaning", MEANING_CAP),
                    "from": where,
                    "source": _one_line(item.get("source"), "source (who said it, or the page address)", 300),
                    "quote": _one_line(item.get("quote") or item.get("meaning"), "quote", MEANING_CAP)})
    if len({key(item["term"]) for item in out}) != len(out):
        raise EngineError("Refused: give one meaning per term.")
    return out


def _slug(term: str) -> str:
    slug = _SLUG.sub("-", term.casefold()).strip("-")[:50].strip("-")
    return f"meaning-{slug or 'term'}"


def _note_payload(item: dict) -> tuple[list[str], dict]:
    word, kind = FROM[item["from"]]
    passage = {"kind": kind, "who": item["source"], "quote": item["quote"]}
    return [word], {"title": f"Meaning of {item['term']}", "slug": _slug(item["term"]),
                    "extractor": {"passages": [passage]}, "originals": []}


def research(project: Path, words: list[str], payload: dict | None, repo_name: str | None = None) -> dict:
    """``glossary research [<terms>] [yes]``: what is known about each term; with meanings and yes, each one
    captured as a note first, then added to the glossary with that note as its source."""
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415  the one note write path
    from crav1_2.paths import note_rel  # noqa: PLC0415
    from crav1_2.redact import redact_text  # noqa: PLC0415
    from crav1_2.repo import require_init  # noqa: PLC0415

    require_init(project)
    words = list(words)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words = words[:-1]
    meanings = _meanings(payload)
    _title, rows, _rest, _exists = read_page(project)
    terms = _split_terms(words)
    for item in meanings:
        if key(item["term"]) not in {key(term) for term in terms}:
            terms.append(item["term"])
    if not terms:
        terms = [row["term"] for row in rows if not researched(row)]
    if not terms:
        return {"wrote": False, "terms": [], "text": "No term is marked to be researched. Name the terms, as in "
                f"`research-terms retry window, cutoff`.\n{_reminder()}\nRead-only: wrote nothing.\n"}
    # A row whose meaning a source states is never rewritten: a meaning given for it is set aside and said so.
    settled = [item["term"] for item in meanings if (row := find(rows, item["term"])) and researched(row)]
    meanings = [item for item in meanings if item["term"] not in settled]
    by_term = {key(item["term"]): item for item in meanings}
    lines = ["# Research: " + ", ".join(terms), ""]
    if settled:
        lines += [f"Not rewritten, a source already states the meaning: {', '.join(settled)}.", ""]
    packet = []
    for term in terms:
        row = find(rows, term)
        found = known.gather(project, known.terms_of(term), repo_name=repo_name, areas=WIDE)
        extra, cited = _hit_lines(found["hits"])
        item = by_term.get(key(term))
        state = (f"in the glossary: {row['meaning']}" + (f" (source `{row['source']}`)" if row.get("source") else "")
                 if row and researched(row) else
                 "in the glossary, to be researched" if row else "not in the glossary")
        lines.append(f"## {term}: {state}")
        if item:
            lines.append(f"Meaning found in {item['from']} ({item['source']}): {item['meaning']}")
        lines.append(("Known: " + ", ".join(known.LABELS[area] for area in cited) + ".") if cited else
                     "Nothing in the notes, specs, system notes or code mentions it.")
        lines += [line for line in extra if line.startswith("- ")]
        lines.append("")
        packet.append({"term": term, "row": row, "meaning": item, "areas": cited})
    plan = [f"capture {len(meanings)} note{'s' if len(meanings) != 1 else ''} through add-to-sot"] if meanings else []
    waiting = [term for term in terms if key(term) not in by_term and not find(rows, term)]
    if meanings:
        plan.append(f"then add {len(meanings)} row{'s' if len(meanings) != 1 else ''} to `{GLOSSARY}` with that note "
                    "as the source")
    if waiting:
        plan.append(f"mark {len(waiting)} new row{'s' if len(waiting) != 1 else ''} {RESEARCH}: "
                    + ", ".join(waiting))
    if not yes:
        from crav1_2 import words as wt  # noqa: PLC0415

        if not meanings:
            lines.append("Find each meaning in this chat or on the web, then pass it on stdin as {\"meanings\": "
                         "[{\"term\", \"meaning\", \"from\": \"chat\" or \"web\", \"source\", \"quote\"}]}.")
        if plan:
            lines.append("With yes: " + "; ".join(plan) + ".")
        lines += [NO_QUESTION, _reminder(), "Wrote nothing."]
        ending = wt.run_next("Say yes to write exactly this; the skill adds yes to the same words:",
                             "what-do-we-know", "research-terms", ", ".join(terms))
        return {"wrote": False, "terms": terms, "packet": packet, "settled": settled, "text": "\n".join(lines) + "\n",
                "ending": ending}
    # A note first: every capture is checked before anything is written, then each note, then the glossary.
    prepared = [(item, *_note_payload(item)) for item in meanings]
    for _item, note_words, note in prepared:
        checked = add_to_sot(project, [*note_words, "dry-run"], json.loads(json.dumps(note)))
        if checked.get("card_text"):
            return {**checked, "wrote": False}
    notes, new_rows = [], []
    for item, note_words, note in prepared:
        result = add_to_sot(project, note_words, note)
        if not result.get("note_id"):
            raise EngineError(f"Refused: the meaning of {item['term']} was not captured as a note; the glossary is "
                              "unchanged.")
        rel = note_rel(result["note_id"])
        notes.append(rel)
        meaning, _kinds = redact_text(item["meaning"])
        new_rows.append({"term": item["term"], "meaning": meaning, "source": rel})
    new_rows += [{"term": term, "meaning": RESEARCH, "source": None} for term in waiting]
    page, changed = write_rows(project, new_rows)
    done = [f"Captured {len(notes)} note{'s' if len(notes) != 1 else ''}: " + ", ".join(f"`{rel}`" for rel in notes)
            + "."] if notes else []
    done.append(f"Glossary rows written: {', '.join(changed)}." if changed else "The glossary already had these rows.")
    if settled:
        done.append(f"Not rewritten, a source already states the meaning: {', '.join(settled)}.")
    done += [NO_QUESTION, _reminder()]
    return {"wrote": bool(notes or page), "terms": terms, "notes": notes, "changed": changed, "settled": settled,
            "paths": notes + ([page] if page else []), "text": "\n".join(done) + "\n",
            "ending": "Run next: nothing needed now.\n"}


def glossary_word(project, args: list[str], payload: dict | None = None) -> dict:
    """``glossary look-up ...`` and ``glossary research ...`` (2.0.0-alpha.42)."""
    from crav1_2.ship_git import take_repo  # noqa: PLC0415

    if not args or args[0] not in ("look-up", "research"):
        raise EngineError(f"Refused: glossary takes a word: look-up or research. Words: {USAGE}.")
    rest, name = take_repo(list(args[1:]))
    if args[0] == "look-up":
        return look_up(Path(project), rest, name)
    return research(Path(project), rest, payload, name)
