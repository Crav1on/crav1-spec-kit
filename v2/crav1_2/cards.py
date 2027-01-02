"""Card shape for kit 2.0.

A card has 2 to 4 hyphen-only options. Each option has an impact and an undo.
A recommendation needs a backing fact. With no backing fact, the card names
the missing fact and does not recommend an option.

The asking rules every skill shares (C003) live here too: an answer already
settled is one line and no card (``settled_line``); an obvious default is
picked and stated (``default_line``); the questions that remain go on one batch
card with its findings table and ``On yes:`` line (``batch_card``); every write
is confirmed once by a closing yes that lists it (``closing_card``); a card a
script prints opens with ``NO_TOOL_LINE`` (``for_print``); and ``text_problems``
checks the wording of every ``Card:`` block, which kit-lint runs.
"""

from __future__ import annotations

import re

from crav1_2.errors import EngineError
from crav1_2.schema import FACT_ID, HYPHEN_WORD

_LABELS = {"keep-all": "Keep all", "pick-some": "Pick some", "stop": "Stop"}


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
    from crav1_2.words import card_text  # noqa: PLC0415  the table imports only NO_TOOL_LINE from here, lazily

    return card_text(skill)


# The asking rules every skill shares (C003) -------------------------------------------------------------------

NO_TOOL_LINE = "Questions tool not available: reply yes, or type changes."
CHANGE_HINT = "Type your changes, e.g."


def settled_line(what: str, source: str) -> str:
    """The one line that replaces a question the files, the log or an earlier answer already settle."""
    return f"Already settled: {what.rstrip('.')} ({source}); not asked."


def default_line(value: str, role: str, why: str) -> str:
    """An obvious default, picked and stated instead of asked, as in ``Using develop as the base``."""
    return f"Using {value} as the {role}: {why.rstrip('.')}."


def for_print(text: str) -> str:
    """Every card a script prints opens with ``NO_TOOL_LINE``; a host with a questions tool asks there instead."""
    lines = text.split("\n")
    out: list[str] = []
    for line in lines:
        if line.startswith("Card:") and (not out or out[-1] != NO_TOOL_LINE):
            out.append(NO_TOOL_LINE)
        out.append(line)
    return "\n".join(out)


def _cell(text: object) -> str:
    return " ".join(str(text).replace("|", "/").split())


def findings_table(items: list[dict]) -> str:
    """The table a batch card is never asked without: Id, Issue, Options, Recommendation, one row per item."""
    rows = ["| Id | Issue | Options | Recommendation |", "| --- | --- | --- | --- |"]
    for item in items:
        rows.append(f"| {_cell(item['id'])} | {_cell(item['issue'])} | {_cell(', '.join(item['options']))} | "
                    f"{_cell(item['recommendation'])} |")
    return "\n".join(rows)


def _lands(destinations: list[str]) -> str:
    shown = [f"`{place}`" for place in dict.fromkeys(destinations)]
    if not shown:
        return "nothing is written"
    return shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]


def batch_card(items: list[dict], destinations: list[str], *, one_by_one: str) -> str:
    """One prompt for the questions that remain: the findings table, one bullet per item, the card, ``On yes:``.

    Each item is ``{"id", "issue", "options", "recommendation", "why"}``. The yes applies every recommendation and
    is the closing yes of the run: the recommended option names where the writes land."""
    count = len(items)
    lines = [findings_table(items), ""]
    lines += [f"- {_cell(item['issue'])} ({item['id']}). Why: {_cell(item['why'])}. Yes: {_cell(item['recommendation'])}."
              for item in items]
    lines += ["", f"Card: Apply all {count} recommendations?",
              "On yes: " + "; ".join(f"{_cell(item['issue'])} ({item['id']}): {_cell(item['recommendation'])}"
                                     for item in items) + ".",
              f"- **Yes, write to {_lands(destinations)} (Recommended)** (`apply-all`): applies every recommendation "
              f"on the On yes line and writes to {_lands(destinations)}; nothing is committed. Why: each one is the "
              "card's own recommendation.",
              f"- **Go through them one by one** (`one-by-one`): {one_by_one}",
              "- **Not now** (`not-now`): nothing is written; the run is parked and `resume` shows this card again."]
    return "\n".join(lines) + "\n"


def closing_card(writes: list[dict], *, change: str) -> str:
    """The closing yes: every write listed, then one card whose yes writes them and whose second way out writes
    nothing. Each write is ``{"file", "text"}``; ``change`` is the hint of the typed change."""
    destinations = [row["file"] for row in writes]
    lines = [f"Writes ({len(writes)}):"]
    lines += [f"{number}. `{row['file']}`: {_cell(row['text'])}" for number, row in enumerate(writes, 1)]
    lines += ["", f"Card: Write these {len(writes)} changes?",
              f"- **Yes, write to {_lands(destinations)} (Recommended)** (`yes`): writes the lines listed to "
              f"{_lands(destinations)}; nothing is committed. Why: they are the answers you just gave.",
              f"- **Change something** (`change-something`): answer one card again; nothing is written yet. "
              f"{CHANGE_HINT} {change}",
              "- **Not now** (`not-now`): nothing is written; the run is parked and `resume` shows this card again."]
    return "\n".join(lines) + "\n"


# The wording of a Card: block (kit-lint runs this on the 2.0 skills and on the cards the engine prints) ---------

CARD_LINE = re.compile(r"^\s*(?:[-*]\s+)?Card:\s*(.*)$")
_OPTION = re.compile(r"^\s*(?:\d+\.|[-*])\s+(.*)$")
_BRACKETS = re.compile(r"[()\[\]{}<>]")
_CODE_IN_PARENS = re.compile(r"\s*\((?:[A-Z]{1,3}-?\d+|[A-Z]{2}-[a-z0-9]+|PR \d+|`[^`]+`)\)")
KIT_TERMS = ("needs_yes", "needs-yes", "payload", "stdin", "json", "ulid", "event log", "session file", "headless",
             "fact id", "gap id", "card id", "finder", "fold")
SELF_CORRECTION = re.compile(r"(?i)(?:\bno:\s|\bI mean\b|\bactually\b|\bor rather\b|\bwait,)")
DEAD_OPTION = re.compile(r"(?i)^\s*edits\b|\btype (?:it |them |your [\w' -]{0,30})?(?:under|in) other\b|"
                         r"\breply with (?:your )?edits\b|\bchoose this,? then type\b|\bedit the file\b")
TYPED = re.compile(r"(?i)\btype (?:your |the |a )?change")
SCRIPT_WORD = re.compile(r"(?i)\b(?:plan|as read|script|follow the)\b")
WRITE_VERB = re.compile(r"(?i)\b(?:write|writes|post|posts|commit|commits|push|pushes|install|installs|record|"
                        r"records|save|saves|send|sends)\b")
DESTINATION = re.compile(r"(?i)\.(?:md|ya?ml|json|jsonl|txt)\b|`[^`\n]*/[^`\n]*`|\bpull request\b|\bthe branch\b|"
                         r"\bon [\w./-]+\b|\buser level\b|\bthe thread\b|\bthe log\b|\bnothing is written\b|"
                         r"\bwrites nothing\b|\bstatus page\b|\bthe spec\b")
OBSERVATION = re.compile(r"(?i)^\s*(?:what did\b|what does .* show\b|what do you see\b)")
PROMISE_LINE = re.compile(r"^\s*Promised:\s*\S")
KEEP_PROMISE = re.compile(r"(?i)^keep the promise\b")
SKIP_LABEL = re.compile(r"(?i)\b(?:skip|follow|leave it)\b")


def _option_parts(line: str) -> tuple[str, str] | None:
    match = _OPTION.match(line)
    if not match:
        return None
    rest = match.group(1).strip()
    bold = re.match(r"^\*\*(.+?)\*\*(.*)$", rest)
    if bold:
        tail = re.sub(r"^\s*\(`[^`\n]+`\)", "", bold.group(2))
        return bold.group(1).strip().rstrip(".:"), tail.strip().lstrip(":.-").strip()
    plain = re.sub(r"`[^`\n]*`", lambda m: "x" * len(m.group(0)), rest)
    cut = plain.find(": ")
    if cut < 0:
        return rest, ""
    return rest[:cut].strip(), rest[cut + 2:].strip()


def card_blocks(text: str) -> list[dict]:
    """Each ``Card:`` block outside code fences: its line, question, options and the background line above it."""
    blocks, fence, lines = [], False, text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.lstrip().startswith("```"):
            fence = not fence
        match = None if fence else CARD_LINE.match(line)
        if not match:
            index += 1
            continue
        above = [row for row in lines[max(0, index - 3):index] if row.strip()]
        options, after = [], index + 1
        while after < len(lines) and lines[after].startswith("On yes:"):
            after += 1
        while after < len(lines) and _option_parts(lines[after]) is not None:
            options.append(_option_parts(lines[after]))
            after += 1
        blocks.append({"line": index + 1, "question": match.group(1).strip(), "options": options,
                       "promise": any(PROMISE_LINE.match(row) for row in above)})
        index = after
    return blocks


def block_problems(block: dict) -> list[str]:
    """The wording problems of one card: the question, the options, the destination, the promise."""
    question, options = block["question"], block["options"]
    hits = []
    if _BRACKETS.search(_CODE_IN_PARENS.sub("", question)):
        hits.append("the question has brackets")
    low = question.lower()
    hits += [f"the question uses the kit term `{term}`" for term in KIT_TERMS if re.search(rf"\b{term}\b", low)]
    if question.count("?") > 1:
        hits.append("two questions on one card; ask one question per card")
    if not options:
        hits.append("the card has no options")
    elif len(options) == 1:
        hits.append("the card has one option; a confirm card always has a second, such as Change something or "
                    "Not now")
    if OBSERVATION.match(question):
        hits += [f"option `{label}` is Recommended on a question about what you saw; only you know the answer"
                 for label, _desc in options if "(Recommended)" in label]
    if options:
        label, desc = options[0]
        if WRITE_VERB.search(f"{question} {label}") and not (DESTINATION.search(f"{label} {desc}")
                                                              or DESTINATION.search(question)):
            hits.append(f"option `{label}` writes or posts but does not say where it lands")
    for index, (label, desc) in enumerate(options):
        both = f"{label} {desc}"
        if index and "(Recommended)" in label:
            hits.append(f"option `{label}` is Recommended but not first")
        if len(re.findall(r"[A-Za-z0-9]+", desc)) < 3:
            hits.append(f"option `{label}` does not say what happens")
        if SELF_CORRECTION.search(both):
            hits.append(f"option `{label}` corrects itself mid-sentence; write it once, as meant")
        if DEAD_OPTION.search(label) or DEAD_OPTION.search(desc):
            hits.append(f"option `{label}` only tells you to type or edit elsewhere; typed changes go in the "
                        "card's own answer")
        if TYPED.search(both) and "e.g." not in both:
            hits.append(f"option `{label}` takes typed changes but carries no hint, such as `{CHANGE_HINT} ...`")
        word = SCRIPT_WORD.search(label)
        if word:
            hits.append(f"option `{label}` uses the script word `{word.group(0)}`; say the outcome")
        for term in KIT_TERMS:
            if re.search(rf"\b{term}\b", label.lower()):
                hits.append(f"option `{label}` uses the kit term `{term}`")
    if block.get("promise"):
        if not options or not KEEP_PROMISE.match(options[0][0]):
            hits.append("a posted reply made a promise, but the card does not lead with keeping it")
        hits += [f"option `{label}` drops a promise a posted reply made" for label, _desc in options
                 if SKIP_LABEL.search(label)]
    return hits


def text_problems(text: str) -> list[tuple[int, str]]:
    """(line, problem) for every ``Card:`` block in a skill file or in a card the engine prints."""
    return [(block["line"], why) for block in card_blocks(text) for why in block_problems(block)]


def checked(text: str) -> str:
    """A card the engine is about to show, refused when its wording breaks a card rule."""
    problems = text_problems(text)
    if problems:
        raise EngineError(f"Refused: card wording: {problems[0][1]}.")
    return text
