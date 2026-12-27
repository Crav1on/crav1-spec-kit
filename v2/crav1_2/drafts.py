"""Drafts for people outside the kit (2.0.0-alpha.35, decision 34, C054, C149, C055).

Every draft is plain text for a person outside the kit: it says "feature", names no kit word, task handle, kit
id or kit path, and passes the shared posted-text check (``review_post.check_plain``). Before that check it passes the
personal-data and secrets check (``redact.data_check``, 2.0.0-alpha.49, C031): a secret is always removed, and personal
data follows the data policy. A draft is printed in chat.
Nothing is sent and no file is written; the user sends it.

- ``question draft <target> as-mail|as-agenda|as-chat [to <person>]`` (``draft-questions``, C054): every open
  question of the target (a spec slug, ``for-design <topic>`` or ``all-open``) for one person, in one draft. With
  no ``to`` and more than one person, a card names them. Writes nothing.
- ``question reply [to <person>] [sent [<AQ>...]] [yes]`` (``draft-reply``, C149): lists every open question a
  captured source asked of you (``asked.opened``) and drafts one plain reply. The answers come on stdin as
  ``{"answers": {"AQ-1A2B": "..."}}``; a question with none gets a blank to fill. After the user says it was sent,
  ``sent [<AQ>...] yes`` appends ``asked.closed how: answered`` for those (every one in the draft when none is
  named).
- ``question research <Q> [role <role>] [yes]`` (``research-request``, C055): a self-contained research request
  for one open question, and with yes it is tracked on the log as one ``question.opened`` (decision 34: no new
  type) whose text is the request and whose ``who`` is the role (``research`` unless said), on the same spec or
  design topic. The finding comes back through add-to-sot and link-notes like any note.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import ids
from crav1_2 import view_model as vm
from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError

FORMS = ("as-mail", "as-agenda", "as-chat")
SENT = "sent"
RESEARCH_ROLE = "research"
BLANK = "[your answer]"
NOTHING_SENT = "Nothing was sent and no file was written."
_ID = re.compile(r"\b[a-z]+_[0-9A-Z]{26}\b")
# A short handle (Q-1A2B) or a counting id (F-0001) of any id kind, and the kit's origin tags ([src: F-0001]).
_SHORT = re.compile(r"(?<![\w-])(?:" + "|".join(sorted(set(ids.KINDS.values()), key=len, reverse=True))
                    + r")-[0-9A-Z]{4,}(?![\w-])")
_TAG = re.compile(r"\[(?:src|dec|asm):[^\]]*\]")
_COMMENT = re.compile(r"<!--.*?-->")


# ---------------------------------------------------------------- plain words


def plain(text: str, state: dict | None = None) -> str:
    """Outside wording for kit text: feature for spec or slice, a spec slug as its feature name, and no handle,
    id, path or kit word."""
    from crav1_2 import review_post as rp  # noqa: PLC0415

    out = " ".join(str(text or "").split())
    out = _TAG.sub("", _COMMENT.sub("", out))
    for path in rp._kit_paths():
        out = re.sub(rf"\S*{re.escape(path)}\S*", "", out)
    if state:
        slices = vm.slices_by_slug(state)
        for slug in sorted(slices, key=len, reverse=True):
            out = re.sub(rf"(?<![\w/-]){re.escape(slug)}(?![\w/-])", vm.label(state, slices[slug]["slice"], slug), out)
    out = _ID.sub("", out)
    out = _SHORT.sub("", out)
    out = rp._HANDLE.sub("one step", out)
    out = re.sub(r"(?<![\w-])specs(?![\w-])", "features", out, flags=re.I)
    out = re.sub(r"(?<![\w-])spec(?![\w-])", "feature", out, flags=re.I)
    out = re.sub(r"(?<![\w-])slices(?![\w-])", "features", out, flags=re.I)
    out = re.sub(r"(?<![\w-])slice(?![\w-])", "feature", out, flags=re.I)
    out = re.sub(r"(?<![\w-])(?:SoT|Source of Truth)(?![\w-])", "our notes", out)
    out = re.sub(r"(?<![\w-])handovers?(?![\w-])", "hand-off notes", out, flags=re.I)
    for word in rp._kit_words():
        out = re.sub(rf"(?<![\w/-]){re.escape(word)}(?![\w-])", word.replace("-", " "), out, flags=re.I)
    out = re.sub(r"\(\s*[,;]?\s*\)", "", out)
    return re.sub(r"\s+([,.;:?!])", r"\1", " ".join(out.split())).strip()


def _checked(text: str, what: str, project: Path) -> tuple[str, list[str]]:
    """The draft after the personal-data and secrets check (2.0.0-alpha.49, C031), then the shared posted-text check.

    A secret is always removed and is never a choice. With the data policy on (``settings data-policy``, on by
    default) a private contact detail is removed, and so is one the check cannot place as work or private; a work
    one stays. Nothing is asked: each removal is listed by kind and line, never the value. Returns the text and those
    lines."""
    from crav1_2.redact import check_lines, data_check  # noqa: PLC0415
    from crav1_2.review_post import check_plain  # noqa: PLC0415
    from crav1_2.settings import data_policy_on  # noqa: PLC0415

    text, finds = data_check(text, data_policy_on(project))
    check_plain(text, what)
    return text, check_lines(finds, what)


def _said(lines: list[str]) -> str:
    return "".join(line + "\n" for line in lines)


def _feature(state: dict, row: dict) -> str:
    """The plain feature name of a question: its spec's label, or its design topic."""
    if row.get("spec"):
        rec = vm.slices_by_slug(state).get(row["spec"]) or {}
        return plain(vm.label(state, rec.get("slice"), row["spec"].replace("-", " ")) if rec else row["spec"])
    if row.get("design"):
        return plain(row["design"])
    return "the work"


# ---------------------------------------------------------------- draft-questions


def _take(words: list[str], key: str) -> tuple[list[str], str | None]:
    if key not in words:
        return words, None
    at = words.index(key)
    value = " ".join(" ".join(words[at + 1:]).split())
    if not value:
        raise EngineError(f"Refused: {key} needs a value, as in `{key} person B`.")
    return words[:at], value


def draft_questions(project: Path, args: list[str]) -> dict:
    """``question draft <target> as-mail|as-agenda|as-chat [to <person>]``: printed, never sent or written."""
    from crav1_2.question_words import NOBODY, _state, target  # noqa: PLC0415

    words, person = _take(list(args), "to")
    form = next((word for word in words if word in FORMS), None)
    if form is None:
        raise EngineError("Refused: draft-questions takes a form: " + ", ".join(FORMS) + ".")
    words = [word for word in words if word != form]
    state, _events = _state(project)
    picked = target(state, words)
    rows = picked["rows"]
    people = sorted({row.get("who") or NOBODY for row in rows})
    if person is None and len([who for who in people if who != NOBODY]) > 1:
        counts = {who: sum(1 for row in rows if (row.get("who") or NOBODY) == who) for who in people}
        card = ("Card: Which person is the draft for?\n"
                + "".join(f"- to {who}: {count} question{'s' if count != 1 else ''}\n" for who, count in counts.items()
                          if who != NOBODY))
        return {"wrote": False, "draft": None, "people": counts, "card_text": card, "text": "Wrote nothing.\n",
                "ending": wt.run_next("Say the person; the skill adds to <person> to the same words:", "walk",
                                      "draft-questions", *picked["args"], form)}
    if person is not None:
        rows = [row for row in rows if " ".join(str(row.get("who") or "").split()).casefold() == person.casefold()]
    elif people and people != [NOBODY]:
        person = next(who for who in people if who != NOBODY)
        rows = [row for row in rows if (row.get("who") or NOBODY) in (person, NOBODY)]
    if not rows:
        raise EngineError(f"Refused: no open question of {picked['shown']} is for {person or 'anyone'}.")
    draft, said = _render(project, state, rows, form, person)
    return {"wrote": False, "form": form, "to": person, "questions": [row["id"] for row in rows], "draft": draft,
            "data_check": said, "text": draft + "\n" + _said(said) + NOTHING_SENT + "\n",
            "ending": wt.run_next("When the answers come back, settle them one card at a time:", "walk",
                                  "settle-questions", *picked["args"])}


def _render(project: Path, state: dict, rows: list[dict], form: str, person: str | None) -> tuple[str, list[str]]:
    features: dict[str, list[str]] = {}
    for row in rows:
        features.setdefault(_feature(state, row), []).append(plain(row["question"], state))
    names = list(features)
    about = f"the {names[0]} feature" if len(names) == 1 else "these features: " + ", ".join(names)
    count = len(rows)
    many = "s" if count != 1 else ""
    hello = f"Hello {person}," if person else "Hello,"

    def numbered(prefix: str = "") -> list[str]:
        lines, number = [], 0
        for name, texts in features.items():
            if len(features) > 1:
                lines.append(f"{name}:")
            for text in texts:
                number += 1
                lines.append(f"{prefix}{number}. {text}")
        return lines

    if form == "as-mail":
        body = [f"Subject: Open question{many} about {about}", "", hello, "",
                f"We are working on {about} and need your view on {'these points' if count != 1 else 'one point'}:",
                "", *numbered(), "", "A short answer to each is enough. Thank you."]
    elif form == "as-agenda":
        body = [f"Agenda: open question{many} about {about}" + (f", with {person}" if person else ""), "",
                *numbered(), "", "For each point: the answer, who decides, and what happens next."]
    else:
        body = [f"Hi {person}, {'a few quick questions' if count != 1 else 'a quick question'} about {about}:"
                if person else f"Hi, {'a few quick questions' if count != 1 else 'a quick question'} about {about}:",
                *[f"- {line.split('. ', 1)[1]}" if ". " in line and line[0].isdigit() else line
                  for line in numbered()]]
    return _checked("\n".join(body) + "\n", "the draft", project)


# ---------------------------------------------------------------- draft-reply


def _open_asked(state: dict) -> list[dict]:
    rows = [rec for rec in (state.get("asked") or {}).values() if rec.get("status") == "open" and not rec.get("missing")]
    return sorted(rows, key=lambda rec: (rec.get("at", ""), rec["asked"]))


def draft_reply(project: Path, args: list[str], payload: dict | None) -> dict:
    """``question reply [to <person>] [sent [<AQ>...]] [yes]``."""
    from crav1_2.question_words import _state, _take_yes  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    words, yes = _take_yes(list(args))
    sent = None
    if SENT in words:
        at = words.index(SENT)
        sent, words = words[at + 1:], words[:at]
    words, person = _take(words, "to")
    if words:
        raise EngineError("Refused: draft-reply takes to <person> and sent; not " + " ".join(words) + ".")
    state, _events = _state(project)
    every = _open_asked(state)
    listing = "\n".join(f"- {ids.handle(rec['asked'])}: {rec.get('text')} (from {rec.get('who')})" for rec in every)
    if not every:
        return {"wrote": False, "asked": [], "draft": None, "text": "No question asked of you is open.\n",
                "ending": wt.run_next("Nothing to answer. See the open questions:", "walk", "list-questions",
                                      "all-open")}
    people = sorted({rec.get("who") for rec in every})
    if person is None and len(people) > 1 and sent is None:
        card = "Card: Which person is the reply for?\n" + "".join(
            f"- to {who}: {sum(1 for rec in every if rec.get('who') == who)} open\n" for who in people)
        return {"wrote": False, "asked": [rec["asked"] for rec in every], "draft": None, "card_text": card,
                "text": f"Open questions asked of you:\n{listing}\nWrote nothing.\n",
                "ending": wt.run_next("Say the person; the skill adds to <person> to the same words:", "walk",
                                      "draft-reply")}
    person = person or people[0]
    mine = [rec for rec in every if " ".join(str(rec.get("who") or "").split()).casefold() == person.casefold()]
    if not mine:
        raise EngineError(f"Refused: no open question was asked of you by {person}. Open ones:\n{listing}")
    if sent is not None:
        return _sent(project, state, mine, sent, yes, append_events, event)
    answers = _answers(payload, mine, state)
    lines = [f"Hello {person},", "", f"Thank you for your question{'s' if len(mine) != 1 else ''}. Here is what we know:",
             ""]
    for number, rec in enumerate(mine, 1):
        lines += [f"{number}. {plain(rec.get('text'), state)}", f"   {answers.get(rec['asked']) or BLANK}"]
    lines += ["", "Best regards"]
    draft, said = _checked("\n".join(lines) + "\n", "the reply", project)
    return {"wrote": False, "asked": [rec["asked"] for rec in every], "to": person, "draft": draft,
            "data_check": said, "text": f"Open questions asked of you:\n{listing}\n\n{draft}\n{_said(said)}{NOTHING_SENT}\n",
            "ending": wt.run_next("Once you have sent it, say so; the skill adds sent and yes to the same words:",
                                  "walk", "draft-reply", "to", person)}


def _answers(payload: dict | None, mine: list[dict], state: dict) -> dict[str, str]:
    raw = (payload or {}).get("answers") or {}
    if not isinstance(raw, dict):
        raise EngineError('Refused: answers is an object, as in {"answers": {"AQ-1A2B": "..."}}.')
    out = {}
    for rec in mine:
        for key in (rec["asked"], ids.handle(rec["asked"])):
            value = raw.get(key)
            if isinstance(value, str) and value.strip():
                out[rec["asked"]] = plain(value, state)
    return out


def _sent(project: Path, state: dict, mine: list[dict], named: list[str], yes: bool, append_events, event) -> dict:
    chosen = mine if not named else [rec for rec in mine if rec["asked"] in named
                                     or ids.handle(rec["asked"]) in named]
    if named and len(chosen) != len(set(named)):
        raise EngineError("Refused: sent names a question that is not open in this reply.")
    shown = ", ".join(ids.handle(rec["asked"]) for rec in chosen)
    if not yes:
        return {"wrote": False, "asked": [rec["asked"] for rec in chosen],
                "text": f"Would close {shown} as answered. Would append asked.closed. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to close them; the skill adds yes to the same words:", "walk",
                                      "draft-reply")}
    append_events(project, [event("asked.closed", {"asked": rec["asked"], "how": "answered"}) for rec in chosen])
    return {"wrote": True, "asked": [rec["asked"] for rec in chosen], "appended": ["asked.closed"] * len(chosen),
            "text": f"Closed {shown} as answered. Appended asked.closed.\n",
            "ending": wt.run_next("See what is still open:", "walk", "list-questions", "all-open")}


# ---------------------------------------------------------------- research-request


def _problem(project: Path, slug: str | None) -> str | None:
    """The first line of the spec's Problem section, plain, for the background (the spec text, not its questions)."""
    from crav1_2 import slice_parse as sp  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    if not slug or not (project / spec_rel(slug)).is_file():
        return None
    found = sp.find_section((project / spec_rel(slug)).read_text(encoding="utf-8"), "Problem")
    lines = [line.strip().lstrip("-* ") for line in (found.lines if found else []) if line.strip()]
    return plain(lines[0]) if lines else None


def research_request(project: Path, args: list[str]) -> dict:
    """``question research <Q> [role <role>] [yes]``: the draft, and with yes the request tracked on the log."""
    from crav1_2.question_words import _state, _take_yes, find_question  # noqa: PLC0415
    from crav1_2.questions import open_questions  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    words, yes = _take_yes(list(args))
    words, role = _take(words, "role")
    if len(words) != 1:
        raise EngineError("Refused: research-request takes one open question, as in `research-request Q-1A2B`.")
    state, _events = _state(project)
    rec = find_question(state, words[0])
    row = next((item for item in open_questions(state=state) if item["id"] == rec["question"]), None)
    if row is None:
        raise EngineError(f"Refused: {words[0]} is answered; a research request is for an open question.")
    role = role or RESEARCH_ROLE
    feature = _feature(state, row)
    question = plain(row["question"], state)
    background = _problem(project, row.get("spec"))
    draft, said = _checked("\n".join([
        f"Research request: {question}", "",
        f"Background: we are working on the {feature} feature." + (f" {background}" if background else ""),
        f"What we need to know: {question}",
        "What to bring back: a short answer, where it comes from (a link or a document), and how sure it is.",
        "Please keep it to what is needed to decide; a page is plenty.",
    ]) + "\n", "the research request", project)
    # The saved text gets the same check as the draft (2.0.0-alpha.49): the first draft line is the request.
    data = {"question": ids.new_id("question"), "text": draft.split("\n", 1)[0], "who": role,
            **({"slice": rec["slice"]} if rec.get("slice") else {}),
            **({"design": rec["design"]} if rec.get("design") else {})}
    if not yes:
        return {"wrote": False, "draft": draft, "event": data, "data_check": said,
                "text": f"{draft}\n{_said(said)}{NOTHING_SENT} With yes it is tracked as one open question for {role} "
                        "(question.opened).\n",
                "ending": wt.run_next("Say yes to track it; the skill adds yes to the same words:", "walk",
                                      "research-request", ids.handle(rec["question"]))}
    append_events(project, [event("question.opened", data)])
    return {"wrote": True, "draft": draft, "question": data["question"], "appended": ["question.opened"],
            "text": f"{draft}\nTracked as open question {ids.handle(data['question'])} for {role}. Appended "
                    "question.opened. Nothing was sent.\n",
            "ending": wt.run_next("When the finding comes back, capture it as one note:", "add-to-sot",
                                  "from-document")}
