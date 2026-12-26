"""Card shape for kit 2.0.

A card has 2 to 4 hyphen-only options. Each option has an impact and an undo.
A recommendation needs a backing fact. With no backing fact, the card names
the missing fact and does not recommend an option.
"""

from __future__ import annotations

import os
import re

from crav1_2.errors import EngineError
from crav1_2.schema import FACT_ID, HYPHEN_WORD

_LABELS = {"keep-all": "Keep all", "pick-some": "Pick some", "stop": "Stop"}

# The shared question rules (C003, the 1.x `question-cards.md`), for every card the engine prints. The rule text is
# the help skill's `references/question-cards.md`.

# A host with no questions tool sets this for the engine call; every printed card then opens with the line below.
NO_TOOL_ENV = "CRAV1_NO_QUESTIONS_TOOL"
NO_TOOL_OPENER = "Questions tool not available: reply yes, or type changes."
# The free-text answer of a card: the option that takes typed changes carries this hint, and only that option.
TYPED_WORDS = ("change-something", "pick-some", "change-some")
TYPED_HINT = "Type what to change, for example: leave out 2."
# Kit terms that never belong in a card's question or options.
KIT_TERMS = ("needs_yes", "needs-yes", "headless", "event log", "events.jsonl", "fold", "slug", "session id",
             "card id", "progress file", "engine")
_CODE = re.compile(r"\s*\((?:[A-Z]{1,3}-?[0-9][0-9A-Z]*)(?:,\s*[A-Z]{1,3}-?[0-9][0-9A-Z]*)*\)")
_BRACKETS = re.compile(r"[()\[\]{}<>]")
_SELF_CORRECTION = re.compile(r"(?i)(?:\bno:\s|\bI mean\b|\bactually\b|\bor rather\b|\bwait,)")
_OBSERVATION = re.compile(r"(?i)^\s*(?:what did\b|what does .* show\b|what do you see\b)")
_ELSEWHERE = re.compile(r"(?i)\b(?:edit the file|open the file and|type it (?:in|into) (?:the )?(?:chat|file)|"
                        r"in another (?:chat|window)|by hand in)\b")
_EDITS = re.compile(r"(?i)^\s*edits?\s*$")
_SCRIPT = re.compile(r"\.py\b|\.jsonl\b|(?:^|\s)--[a-z]|\bpython\b|\bstdin\b|\bJSON\b|\bexit code\b")
_WRITE = re.compile(r"(?i)\b(?:write|writes|post|posts|commit|commits|push|pushes|publish|send|sends|save|saves|"
                    r"record|records)\b")
_WHERE = re.compile(r"(?i)\.(?:md|ya?ml|json|txt)\b|`[^`\n]*/[^`\n]*`|\bpull request\b|\bwork items?\b|\bspec\b|"
                    r"\bplan\b|\bnote\b|\bbranch\b|\borigin\b|\bstatus page\b|\bonly you\b|\bthe team\b|"
                    r"\bnothing\b|\bfile\b|\bfolder\b|\bthe log\b")
MOST_QUESTION_WORDS = 25


def questions_tool_missing() -> bool:
    """True when the host said it has no questions tool (``CRAV1_NO_QUESTIONS_TOOL`` set, and not ``0``)."""
    return os.environ.get(NO_TOOL_ENV, "").strip() not in ("", "0")


def open_cards(value):
    """Every printed card opens with ``NO_TOOL_OPENER`` when the questions tool is not available: each ``Card:`` line
    in any text of an engine answer gets the opener on the line before it, once. Otherwise the value is unchanged."""
    if not questions_tool_missing():
        return value
    if isinstance(value, str):
        if "Card:" not in value:
            return value
        lines, out = value.split("\n"), []
        for line in lines:
            if line.lstrip().startswith("Card:") and (not out or out[-1].strip() != NO_TOOL_OPENER):
                out.append(NO_TOOL_OPENER)
            out.append(line)
        return "\n".join(out)
    if isinstance(value, list):
        return [open_cards(item) for item in value]
    if isinstance(value, dict):
        return {key: open_cards(item) for key, item in value.items()}
    return value


def wording_problems(question: str, options: list[tuple[str, str]], *, recommended: str | None = None) -> list[str]:
    """The question rules for one card: ``options`` are (label, what it does) pairs, ``recommended`` a label.

    The question is short and plain (no brackets but a code in parentheses, no kit terms, one question); there are
    at least two options; no option only says to type elsewhere and there is no ``Edits`` option; no option corrects
    itself mid-sentence or names a script word; a card about what the user saw recommends nothing; and a card that
    writes or posts says where it lands.
    """
    problems = []
    shown = _CODE.sub("", str(question or ""))
    if _BRACKETS.search(shown):
        problems.append("the question has brackets; put the background before the card.")
    low = shown.lower()
    problems += [f"the question uses the kit term `{term}`." for term in KIT_TERMS if term in low]
    if shown.count("?") > 1:
        problems.append("two questions on one card; ask one question per card.")
    if len(shown.split()) > MOST_QUESTION_WORDS:
        problems.append("the question is long; put the background before the card in one sentence.")
    if len(options) < 2:
        problems.append("a card needs a second option, such as `Change something` or `Not now`.")
    for label, text in options:
        both = f"{label} {text}"
        if _EDITS.match(label) or _ELSEWHERE.search(both):
            problems.append(f"option `{label}` only tells the user to type elsewhere; use the free-text answer.")
        if _SELF_CORRECTION.search(both):
            problems.append(f"option `{label}` corrects itself mid-sentence; write the option once, as meant.")
        if _SCRIPT.search(both):
            problems.append(f"option `{label}` names a script word; say what the answer does and where it lands.")
        problems += [f"option `{label}` uses the kit term `{term}`." for term in KIT_TERMS
                     if term in label.lower()]
    if recommended and _OBSERVATION.match(shown):
        problems.append("a card about what the user saw recommends nothing; only the user knows the answer.")
    if options:
        label, text = options[0]
        if _WRITE.search(f"{shown} {label}") and not (_WHERE.search(f"{label} {text}") or _WHERE.search(shown)):
            problems.append(f"option `{label}` writes or posts but does not say where it lands.")
    return problems


def card_wording(card: dict) -> list[str]:
    """``wording_problems`` for an engine card dict (question, options with word and impact, recommended)."""
    options = [(_label(option["word"]), f"{option.get('impact', '')} {option.get('undo', '')}".strip())
               for option in card.get("options") or [] if isinstance(option, dict) and "word" in option]
    recommended = _label(card["recommended"]) if card.get("recommended") else None
    return wording_problems(card.get("question") or "", options, recommended=recommended)


def _label(word: str) -> str:
    return _LABELS.get(word, " ".join(part.capitalize() for part in str(word).split("-")))


def printed_cards(text: str) -> list[tuple[str, list[tuple[str, str]], str | None]]:
    """(question, options, recommended label) for each ``Card:`` block in printed text."""
    out, lines, i = [], str(text or "").split("\n"), 0
    while i < len(lines):
        line = lines[i].strip()
        if not line.startswith("Card:"):
            i += 1
            continue
        question, options, recommended, i = line[len("Card:"):].strip(), [], None, i + 1
        while i < len(lines) and lines[i].lstrip().startswith("- "):
            rest = lines[i].lstrip()[2:]
            bold = re.match(r"^\*\*(.+?)\*\*(.*)$", rest)
            label, tail = (bold.group(1), bold.group(2)) if bold else (rest.split(": ", 1)[0], rest.partition(": ")[2])
            if "(Recommended)" in label:
                label = label.replace("(Recommended)", "").strip()
                recommended = label
            tail = re.sub(r"^\s*\(`[^`]+`\)", "", tail).lstrip(":. ")
            options.append((label.strip(), tail.strip()))
            i += 1
        out.append((question, options, recommended))
    return out


def printed_problems(text: str) -> list[str]:
    """The question rules over every card in printed text."""
    return [problem for question, options, recommended in printed_cards(text)
            for problem in wording_problems(question, options, recommended=recommended)]


def settled_line(question: str, answer: str, where: str) -> str:
    """The one line that stands for a question already settled: it is said, not asked again."""
    return f"Already settled: {question.rstrip('?. ')}: {answer} ({where}). Not asked again."


def default_line(value: str, what: str) -> str:
    """An obvious default is picked and stated, never asked: ``Using develop as the base.``"""
    return f"Using {value} as the {what}."


def ask_open(cards: list[dict], record: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """Split cards into the ones still to ask and one line for each answer already on record.

    Each card is ``{"key", "question", "text"}``; ``record`` maps a key to ``{"answer", "where"}`` (a yes on record,
    an answer in the files or earlier in the run). A card whose key is on record is never asked again.
    """
    ask, said = [], []
    for card in cards:
        known = record.get(card.get("key"))
        if known:
            said.append(settled_line(card["question"], known["answer"], known["where"]))
        else:
            ask.append(card)
    return ask, said


def findings_table(findings: list[dict]) -> str:
    """The batch card's findings table, printed before the card: Id, Issue, Options, Recommendation."""
    def cell(value: object) -> str:
        return str(value or "").replace("|", "/").replace("\n", " ").strip()

    rows = ["| Id | Issue | Options | Recommendation |", "| --- | --- | --- | --- |"]
    rows += [f"| {cell(row.get('id'))} | {cell(row.get('issue'))} | {cell(', '.join(row.get('options') or []))} | "
             f"{cell(row.get('recommendation')) or 'none: you choose'} |" for row in findings]
    return "\n".join(rows)


def closing_card(writes: list[tuple[str, str]], *, undo: str = "Nothing is kept until you say yes.") -> str:
    """The one closing yes for a run: an ``On yes:`` line that lists every write and where it lands, then a card
    whose first option names the destination and whose second takes typed changes, and a way out."""
    if not writes:
        raise EngineError("Refused: a closing yes lists at least one write.")
    places = sorted({where for _what, where in writes})
    lines = ["On yes: " + "; ".join(f"{what} to {where}" for what, where in writes) + "."]
    count = len(writes)
    lines.append(f"Card: Write these {count} change{'s' if count != 1 else ''}?")
    lines.append(f"- **Yes, write to {', '.join(places)} (Recommended)** (`yes`): Writes the "
                 f"{'lines' if count != 1 else 'line'} listed on the On yes line. Undo: {undo}")
    lines.append(f"- **Change something** (`change-something`): Nothing is written yet. {TYPED_HINT}")
    lines.append("- **Not now** (`stop`): Writes nothing; the same words run it again later.")
    return "\n".join(lines) + "\n"


def one_prompt(*, cards: list[dict] = (), record: dict[str, dict] | None = None,
               defaults: list[tuple[str, str]] = (), findings: list[dict] = (),
               writes: list[tuple[str, str]] = ()) -> str:
    """Every question a run still has, in one prompt (C003): the settled ones said in one line each and not asked,
    the obvious defaults stated, the findings table, the remaining cards together, then one closing yes listing
    every write. Each card text must pass the question rules."""
    ask, said = ask_open(list(cards), record or {})
    lines = said + [default_line(value, what) for value, what in defaults]
    if findings:
        lines += ["", findings_table(list(findings))]
    for card in ask:
        problems = printed_problems(card["text"])
        if problems:
            raise EngineError("Refused: " + problems[0])
    if len(ask) > 1:
        lines += ["", f"Answer these {len(ask)} together, one answer each, in one reply:"]
    for number, card in enumerate(ask, 1):
        lines += [""] + ([f"Question {number} of {len(ask)}:"] if len(ask) > 1 else []) + [card["text"].rstrip()]
    if writes:
        lines += ["", closing_card(list(writes)).rstrip()]
    return "\n".join(line for line in lines).strip("\n") + "\n"


def card_problems(card: dict) -> list[str]:
    problems = []
    options = card.get("options")
    if not isinstance(options, list) or not 2 <= len(options) <= 4:
        problems.append("a card needs 2 to 4 options.")
        options = options if isinstance(options, list) else []
    words = []
    for option in options:
        if not isinstance(option, dict) or set(option) != {"word", "impact", "undo"}:
            problems.append("an option needs a word, an impact, and an undo.")
            continue
        word = option["word"]
        if not isinstance(word, str) or not HYPHEN_WORD.fullmatch(word):
            problems.append("an option word is hyphen-only.")
        else:
            words.append(word)
        for key in ("impact", "undo"):
            value = option[key]
            if not isinstance(value, str) or value.strip() == "" or "\n" in value:
                problems.append(f"an option {key} must be a single line.")
    if len(words) != len(set(words)):
        problems.append("option words must be distinct.")
    recommended = card.get("recommended", None)
    facts = card.get("facts")
    if recommended is None:
        missing = card.get("missing_fact")
        if not isinstance(missing, str) or missing.strip() == "":
            problems.append("a card with no recommendation names the missing fact.")
        if facts:
            problems.append("a card with no recommendation has no backing facts.")
    else:
        if recommended not in words:
            problems.append("recommended must be one of the option words.")
        if not isinstance(facts, list) or not facts or any(not FACT_ID.fullmatch(item) for item in facts if isinstance(item, str)) or any(not isinstance(item, str) for item in facts):
            problems.append("a recommendation needs a backing fact.")
        if card.get("missing_fact"):
            problems.append("a recommendation does not also name a missing fact.")
    return problems


def build_keep_card(fact_ids: list[str]) -> dict:
    card = {
        "question": "Which lines from this session should the note keep?",
        "options": [
            {
                "word": "keep-all",
                "impact": "Store every proposed line in one note.",
                "undo": "Run this-session again. This run does not edit the note.",
            },
            {
                "word": "pick-some",
                "impact": "Store only the numbered lines.",
                "undo": "Run this-session again for a line that was left out.",
            },
            {
                "word": "stop",
                "impact": "Write nothing.",
                "undo": "Run this-session again.",
            },
        ],
    }
    if fact_ids:
        card["recommended"] = "keep-all"
        card["facts"] = list(fact_ids)
    else:
        card["recommended"] = None
        card["missing_fact"] = (
            "No quote was checked against a session file. The user can say which lines to keep."
        )
    problems = card_problems(card)
    if problems:
        raise EngineError("Refused: " + problems[0])
    return card


def format_card(card: dict, *, why: str, preamble: str) -> str:
    problems = card_wording(card)
    if problems:
        raise EngineError("Refused: " + problems[0])
    lines = []
    if preamble.strip():
        lines.append(preamble.rstrip())
        lines.append("")
    lines.append("Card: " + card["question"])
    options = list(card["options"])
    recommended = card.get("recommended")
    if recommended:
        options.sort(key=lambda option: option["word"] != recommended)
    for option in options:
        shown = _LABELS.get(option["word"], option["word"])
        undo = f" Undo: {option['undo']}."
        if recommended == option["word"]:
            lines.append(f"- **{shown} (Recommended)** (`{option['word']}`): {option['impact']}{undo} Why: {why}.")
        elif option["word"] == "pick-some":
            lines.append(
                f"- **{shown}** (`{option['word']}`): {option['impact']} Type the numbers, e.g. 1 3.{undo}"
            )
        else:
            lines.append(f"- **{shown}** (`{option['word']}`): {option['impact']}{undo}")
    if not recommended:
        lines.append("Missing fact: " + card["missing_fact"])
    return "\n".join(lines) + "\n"


def no_word_card(skill: str) -> str:
    """The card a skill shows when it is run with no word: its built words, from the words table (2.0.0-alpha.27)."""
    from crav1_2.words import card_text  # noqa: PLC0415  the table imports nothing from here

    return card_text(skill)
