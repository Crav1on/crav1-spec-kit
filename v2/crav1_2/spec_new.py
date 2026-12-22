"""``spec new-spec <slug> [yes]`` (2.0.0-alpha.31): a 2.0 spec from one sentence.

The skill restates the sentence, proposes the smallest spec and asks at most 7 questions in one turn. The engine
reads one JSON object on stdin::

    {"sentence": "...", "title": "...",
     "answers": [{"question": "...", "answer": "..."}],
     "sections": {"Goals": [{"text": "...", "from": [0, 2]}], ...}}

``from`` names where a line comes from: 0 is the sentence, 1 the first answer, and so on (the sentence when left
out). Without ``yes`` it prints the note and the spec it would write and writes nothing. With ``yes`` it:

1. refuses more than 7 questions, a bad slug, or a slug that already has a spec;
2. captures the sentence and the answers as one SoT note (kind ``session``, through the add-to-sot capture
   path): the sentence is ``p-001``, each answer the next passage, with its question;
3. appends ``slice.created`` when the slug has no slice yet;
4. writes ``<content root>/specs/<slug>/spec.md`` from the template through ``paths.guarded_spec_create``.
   Each filled line links to its note passage; a spec line may clarify what the passage says;
5. offers the ship skill's ``new-branch <slug>`` and never runs it.

A 2.0 spec is told from a 1.x folder by ``is_2_0_spec``: a ``slice.created`` event names the slug and the
spec keeps the template's status line. The kit writes only into 2.0 specs.
"""

from __future__ import annotations

import posixpath
from pathlib import Path

from crav1_2 import view_model as vm
from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError
from crav1_2.lines import line_has_mark
from crav1_2.paths import note_rel, spec_create_problem, spec_dir, spec_rel
from crav1_2.refs import ref
from crav1_2.schema import SPEC_SLUG
from crav1_2.spec_views import STATUS_LINK

MAX_QUESTIONS = 7
# The template's sections, in order. A filled line goes under one of them.
SECTIONS = ("Problem", "Goals", "Non-goals", "Users and journeys", "Acceptance checks", "Constraints")
_PAYLOAD_KEYS = {"sentence", "title", "answers", "sections", "who", "added_by", "date", "at"}
_LINE_CAP = 500
# The speaker of the sentence and the answers when the skill names none.
DEFAULT_WHO = "the spec owner"
USAGE = "spec new-spec <slug> [yes]"


def is_2_0_spec(repo: Path, slug: str, state: dict | None = None) -> bool:
    """A 2.0 spec: a ``slice.created`` event names the slug, and its spec.md keeps the template's status line."""
    return not_2_0_reason(repo, slug, state) is None


def not_2_0_reason(repo: Path, slug: str, state: dict | None = None) -> str | None:
    """Why ``slug`` is not a 2.0 spec, in plain words, or None when it is one."""
    if not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
        return f"{slug} is not a spec slug"
    path = repo / spec_rel(slug)
    if not path.is_file():
        return f"{spec_rel(slug)} does not exist"
    if state is None:
        from crav1_2.fold import fold_events  # noqa: PLC0415
        from crav1_2.repo import read_events  # noqa: PLC0415

        state = fold_events(read_events(repo))
    if slug not in vm.slices_by_slug(state):
        return f"{spec_dir(slug)} is a 1.x spec folder: the log has no slice for it"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return f"{spec_rel(slug)} is not UTF-8 text"
    if STATUS_LINK not in text.replace("\r\n", "\n").split("\n"):
        return f"{spec_dir(slug)} is a 1.x spec folder: its spec.md has no status line"
    return None


def specs_2_0(repo: Path, state: dict) -> list[str]:
    """Every 2.0 spec of the project, by slug, sorted."""
    return sorted(slug for slug in vm.slices_by_slug(state) if is_2_0_spec(repo, slug, state))


def _line(value: object, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EngineError(f"Refused: {what} is one line of words.")
    if "\n" in value or "\r" in value or "\x00" in value:
        raise EngineError(f"Refused: {what} is one line; it has a line break.")
    text = " ".join(value.split())
    if len(text) > _LINE_CAP:
        raise EngineError(f"Refused: {what} is longer than {_LINE_CAP} characters.")
    if line_has_mark(text):
        raise EngineError(f"Refused: {what} would write a 1.x mark.")
    return text


def parse_payload(slug: str, payload: dict | None) -> dict:
    """The checked payload. Refuses more than 7 questions, a bad slug and anything the spec cannot hold."""
    if not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
        raise EngineError(f"Refused: {slug} is not a spec slug. A slug is lower-case words joined by -, like "
                          "feed-intake.")
    if not isinstance(payload, dict) or not payload:
        raise EngineError("Refused: new-spec reads one JSON object with sentence, answers and sections.")
    extra = set(payload) - _PAYLOAD_KEYS
    if extra:
        raise EngineError(f"Refused: unknown field {sorted(extra)[0]}.")
    sentence = _line(payload.get("sentence"), "the sentence")
    answers = payload.get("answers") if "answers" in payload else []
    if not isinstance(answers, list):
        raise EngineError("Refused: answers is a list of {question, answer}.")
    if len(answers) > MAX_QUESTIONS:
        raise EngineError(f"Refused: new-spec asks at most {MAX_QUESTIONS} questions in one turn; this has "
                          f"{len(answers)}. Keep the {MAX_QUESTIONS} that shape the spec most.")
    from crav1_2.mail_parse import is_low_value_quote  # noqa: PLC0415

    rows = []
    for number, row in enumerate(answers, 1):
        if not isinstance(row, dict) or set(row) - {"question", "answer"}:
            raise EngineError(f"Refused: answer {number} is an object with question and answer.")
        answer = _line(row.get("answer"), f"the answer to question {number}")
        if is_low_value_quote(answer):
            raise EngineError(f"Refused: the answer to question {number} says nothing the note can keep.")
        rows.append({"question": _line(row.get("question"), f"question {number}"), "answer": answer})
    title = _line(payload["title"], "the title") if payload.get("title") is not None else (
        slug.replace("-", " ").capitalize())
    who = _line(payload["who"], "who") if payload.get("who") is not None else DEFAULT_WHO
    sections = payload.get("sections") if "sections" in payload else {}
    if not isinstance(sections, dict):
        raise EngineError("Refused: sections maps a section name to its lines.")
    filled: dict[str, list[tuple[str, list[int]]]] = {}
    for name, lines in sections.items():
        if name not in SECTIONS:
            raise EngineError(f"Refused: the spec has no section {name}. Sections: {', '.join(SECTIONS)}.")
        if not isinstance(lines, list):
            raise EngineError(f"Refused: {name} takes a list of lines.")
        for row in lines:
            item = {"text": row} if isinstance(row, str) else row
            if not isinstance(item, dict) or set(item) - {"text", "from"}:
                raise EngineError(f"Refused: a line under {name} is text, or an object with text and from.")
            text = _line(item.get("text"), f"a line under {name}")
            if text.startswith(("#", "Status:")) or text == STATUS_LINK:
                raise EngineError(f"Refused: a line under {name} cannot be a heading or a status line.")
            sources = item.get("from", [0])
            if (not isinstance(sources, list) or not sources
                    or any(type(index) is not int or not 0 <= index <= len(rows) for index in sources)):
                raise EngineError(f"Refused: from under {name} lists 0 for the sentence or an answer number "
                                  f"1 to {len(rows)}.")
            filled.setdefault(name, []).append((text, list(dict.fromkeys(sources))))
    if "Problem" not in filled:
        filled["Problem"] = [(sentence, [0])]
    for key in ("added_by", "date", "at"):
        if key in payload and not isinstance(payload[key], str):
            raise EngineError(f"Refused: {key} is text.")
    return {"slug": slug, "sentence": sentence, "answers": rows, "title": title, "who": who, "sections": filled,
            "capture": {key: payload[key] for key in ("added_by", "date", "at") if key in payload}}


def _passages(found: dict) -> list[dict]:
    rows = [{"kind": "session", "who": found["who"], "quote": found["sentence"], "label": "finding"}]
    for row in found["answers"]:
        rows.append({"kind": "session", "who": found["who"], "quote": row["answer"], "label": "answer",
                     "answers": row["question"]})
    return rows


def _link(slug: str, note_id: str, pid: str) -> str:
    target = posixpath.relpath(note_rel(note_id), spec_dir(slug))
    return f"[{pid}]({target}#{pid})"


def render_spec(found: dict, note_id: str | None, pids: list[str] | None,
                refs: list[tuple[str, str]] | None = None) -> str:
    """The template filled: the title, then each section's lines with links to their passages.

    A line's sources index ``pids`` of the one note ``note_id``; with ``refs`` (2.0.0-alpha.32, from-notes) they
    index ``(note id, passage id)`` pairs, so a line can link to passages of several notes."""
    if refs is None:
        refs = [(note_id, pid) for pid in pids or []]
    from crav1_2.scenarios import spec_template  # noqa: PLC0415

    template = spec_template().replace("\r\n", "\n").split("\n")
    status = template.index(STATUS_LINK)
    tail_start = status - 1 if template[status - 1].startswith("<!--") else status
    head, tail = template[:tail_start], template[tail_start:]
    out: list[str] = []
    section = None
    body: list[str] = []

    def flush() -> None:
        if section is None:
            out.extend(body)
            return
        comments = [line for line in body if line.startswith("<!--")]
        lines = found["sections"].get(section)
        if lines:
            rendered = []
            for number, (text, sources) in enumerate(lines, 1):
                links = ", ".join(_link(found["slug"], *refs[index]) for index in sources)
                lead = f"{number}. " if section == "Users and journeys" else ("" if section == "Problem" else "- ")
                rendered.append(f"{lead}{text} ({links})")
            if section == "Problem":
                rendered = [part for line in rendered for part in (line, "")][:-1]
            out.extend(["", *[part for line in comments for part in (line, "")], *rendered, ""])
        elif section == "Acceptance checks":
            # The template's sample checks are examples, not this spec's checks.
            out.extend(["", *[part for line in comments for part in (line, "")], "-", ""])
        else:
            out.extend(body)

    for line in head:
        if line.startswith("# ") and not out and section is None and not body:
            out.append(f"# {found['title']}")
            continue
        if line.startswith("## "):
            flush()
            out.append(line)
            section, body = line[3:].strip(), []
            continue
        body.append(line)
    flush()
    return "\n".join(out + tail).rstrip("\n") + "\n"


def _note_payload(found: dict) -> dict:
    return {"title": f"New spec: {found['title']}", "slug": found["slug"],
            "extractor": {"passages": _passages(found)}, **found["capture"]}


def _pids(events: list[dict], note_id: str, count: int) -> list[str]:
    for event in events:
        if event["type"] == "note.added" and event["data"]["note"] == note_id:
            ids = [row["id"] for row in event["data"].get("passage_list") or []]
            if len(ids) == count:
                return ids
    raise EngineError("Refused: the note did not keep one passage for the sentence and each answer.")


def _preview_ending(slug: str) -> str:
    return wt.run_next("Say yes to capture the note and write the spec; the skill adds yes to the same words:",
                       "spec", "new-spec", slug)


def new_spec(repo: Path, args: list[str], payload: dict | None) -> dict:
    """``new-spec <slug> [yes]``. Without yes it writes nothing."""
    from crav1_2.add_to_sot import add_to_sot, fresh_note_id  # noqa: PLC0415
    from crav1_2.repo import append_events, read_events, rebuild_views, require_init  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415

    words = list(args)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words.pop()
    if len(words) != 1:
        raise EngineError(f"Refused: new-spec takes one slug, then yes. Words: `{USAGE}`.")
    found = parse_payload(words[0], payload)
    slug = found["slug"]
    require_init(repo)
    problem = spec_create_problem(repo, slug)
    if problem:
        raise EngineError(problem)
    state = fold_events(read_events(repo))
    count = 1 + len(found["answers"])
    if not yes:
        from datetime import datetime  # noqa: PLC0415

        date = found["capture"].get("date") or datetime.now().astimezone().date().isoformat()
        note_id = fresh_note_id(repo, set(state["notes"]), date, slug)
        text = render_spec(found, note_id, [f"p-{number:03d}" for number in range(1, count + 1)])
        return {"wrote": False, "slug": slug, "note_id": note_id, "spec": spec_rel(slug), "spec_text": text,
                "questions": len(found["answers"]),
                "text": f"Would capture the sentence and {len(found['answers'])} answers as note {note_id}, append "
                        f"slice.created for {slug}, and write {spec_rel(slug)}. Wrote nothing.\n",
                "ending": _preview_ending(slug)}
    # Check the spec text before anything is written: the note id is not known yet, so a stand-in goes in.
    problem = spec_create_problem(repo, slug, render_spec(found, f"{'0' * 4}-01-01-{slug}", ["p-001"] * count))
    if problem:
        raise EngineError(problem)
    captured = add_to_sot(repo, ["from-session"], _note_payload(found))
    if captured.get("wrote") is not True:
        raise EngineError("Refused: the sentence or an answer holds an address the capture asks about. Leave it "
                          "out and run new-spec again.")
    note_id = captured["note_id"]
    pids = _pids(captured["events"], note_id, count)
    text = render_spec(found, note_id, pids)
    state = fold_events(read_events(repo))
    events = []
    if slug not in vm.slices_by_slug(state):
        from crav1_2.ids import new_id  # noqa: PLC0415
        from crav1_2.schema import now_utc  # noqa: PLC0415
        from crav1_2.ulid import ulid  # noqa: PLC0415

        events.append({"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": "slice.created",
                       "data": {"slice": new_id("slice"), "slug": slug, "label": found["title"]}})
        append_events(repo, events)
    from crav1_2.paths import guarded_spec_create  # noqa: PLC0415

    guarded_spec_create(repo, slug, text)
    rebuild_views(repo)
    ending = wt.run_next("The spec is written. Make its work branch when you start; this run made none:",
                         "ship", "new-branch", slug)
    ending += f"\nAlso recorded: note {ref(found['title'], note_id)} and {spec_rel(slug)}.\n"
    from crav1_2.ending import _check  # noqa: PLC0415

    _check(ending)
    return {"wrote": True, "slug": slug, "note_id": note_id, "spec": spec_rel(slug), "spec_text": text,
            "questions": len(found["answers"]), "passages": pids,
            "events": [*captured["events"], *events],
            # The reminder prints once, here, when the spec starts (2.0.0-alpha.31); the status page carries it after.
            "text": f"{wt.REMINDER}\nWrote {spec_rel(slug)} and note {note_id}.\n",
            "ending": ending}


def spec_word(repo: Path, args: list[str], payload: dict | None) -> dict:
    """The ``spec`` engine word: ``new-spec <slug> [yes]``, and (2.0.0-alpha.32) ``park``, ``resume``, ``retire``,
    ``merge``, ``convert`` and ``split-steps``."""
    if args and args[0] == "new-spec":
        return new_spec(repo, args[1:], payload)
    if args and args[0] in ("park", "resume", "retire"):
        from crav1_2.spec_lifecycle import lifecycle_word  # noqa: PLC0415

        return lifecycle_word(repo, args[0], args[1:])
    if args and args[0] in ("merge", "convert"):
        from crav1_2.spec_lifecycle import convert_word, merge_word  # noqa: PLC0415

        return (merge_word if args[0] == "merge" else convert_word)(repo, args[1:])
    if args and args[0] == "from-notes":
        from crav1_2.spec_from_notes import from_notes_word  # noqa: PLC0415

        return from_notes_word(repo, args[1:], payload)
    if args and args[0] == "split-steps":
        from crav1_2.spec_steps import split_steps_word  # noqa: PLC0415

        return split_steps_word(repo, args[1:], payload)
    raise EngineError(f"Refused: spec takes new-spec, from-notes, park, resume, retire, merge, convert or "
                      f"split-steps. Words: `{USAGE}`.")
