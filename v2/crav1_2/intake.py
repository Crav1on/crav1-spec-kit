"""Intake checks for add-to-sot.

Relative sources resolve under the project. A mail passage takes the date of
the message that contains the quote. Signatures, boilerplate, and empty quotes
are dropped. A placeholder is not a runner name.

Mail dates and signatures come from ``crav1_2.mail_parse`` only. This module
applies that parser's answer to the extractor's passages and reports what it
could not stamp; it does not parse a mail itself.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.mail_parse import Hit, is_low_value_quote, locate, read_messages

__all__ = [
    "drop_low_value",
    "is_low_value_quote",
    "is_placeholder_name",
    "mail_report_text",
    "resolve_source_file",
    "stamp_mail_passages",
]

_PLACEHOLDER = re.compile(
    r"^(?:person|partner|speaker|someone|somebody|anonymous|redacted|placeholder|user|assistant)"
    r"(?:\s+[a-z0-9])?$",
    re.IGNORECASE,
)
_SHORT = 80


def is_placeholder_name(name: str) -> bool:
    """True for an anonymised label such as person A or partner B."""
    return _PLACEHOLDER.fullmatch(name.strip()) is not None


def drop_low_value(passages: list[dict]) -> tuple[list[dict], dict[int, int]]:
    """Drop low-value passages. The map sends an old index to its new index."""
    kept: list[dict] = []
    mapping: dict[int, int] = {}
    for index, passage in enumerate(passages):
        quote = passage.get("quote")
        if isinstance(quote, str) and is_low_value_quote(quote):
            continue
        mapping[index] = len(kept)
        kept.append(passage)
    return kept, mapping


def resolve_source_file(repo: Path, raw: str) -> Path:
    """Resolve one source path. Absolute paths stay absolute.

    A relative path is the project. A file that exists only in the working
    directory is not used. The engine does not try a second base.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise EngineError("Refused: source must be a path.")
    path = Path(raw)
    if path.is_absolute():
        if path.is_file():
            return path
        raise EngineError(f"Refused: {raw} is not a file.")
    if ".." in path.parts:
        raise EngineError(
            "Refused: a relative source is resolved under the project. "
            "Pass a project path, or an absolute path. The engine does not guess."
        )
    root = repo.resolve()
    candidate = (repo / path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise EngineError(
            "Refused: a relative source is resolved under the project. "
            "Pass a project path, or an absolute path. The engine does not guess."
        ) from exc
    if candidate.is_file():
        return candidate
    if Path.cwd().resolve() != root and path.is_file():
        raise EngineError(
            f"Refused: {raw} is not under the project. "
            "It is a file in the working directory. Pass the absolute path, or a path under the project. "
            "The engine does not guess."
        )
    raise EngineError(
        f"Refused: {raw} is not a file under the project. Pass a path under the project, or an absolute path."
    )


def stamp_mail_passages(
    passages: list[dict],
    raw: bytes,
    note_date: str,
    lookup: list[str] | None = None,
) -> tuple[list[dict], dict[int, int], dict]:
    """Put each mail passage on the date of the message that contains its quote.

    The script's date always wins over a ``when`` the extractor sent. A quote
    found only in a message's signature or boilerplate is dropped. A quote in a
    message with no readable date keeps no time and is reported. A quote the
    parser cannot find keeps the time it was given and is reported as not
    checked. A quote in two messages with two dates is refused unless ``when``
    names one of them. ``lookup`` holds the quotes before secret redaction, so
    a redacted quote is still found. Returns the kept passages, a map from old
    index to new index, and the report.
    """
    messages = read_messages(raw)
    report: dict = {"messages": len(messages), "stamped": 0, "dropped": [], "undated": [], "unmatched": []}
    kept: list[dict] = []
    mapping: dict[int, int] = {}
    for index, passage in enumerate(passages):
        if passage.get("kind") != "mail":
            mapping[index] = len(kept)
            kept.append(passage)
            continue
        quote = str((lookup[index] if lookup is not None else passage.get("quote")) or "")
        shown = _short(str(passage.get("quote") or ""))
        hits = locate(messages, quote)
        if not hits:
            report["unmatched"].append({"quote": shown, "when_given": passage.get("when")})
            mapping[index] = len(kept)
            kept.append(passage)
            continue
        words = [hit for hit in hits if hit.how != "signature"]
        if not words:
            report["dropped"].append({"quote": shown, "message": hits[0].message.number, "why": "signature"})
            continue
        chosen = _choose(words, passage.get("when"), note_date)
        passage = dict(passage)
        if chosen.message.when is None:
            passage.pop("when", None)
            report["undated"].append({
                "quote": shown,
                "message": chosen.message.number,
                "why": chosen.message.date_problem,
            })
        else:
            passage["when"] = chosen.message.when
            report["stamped"] += 1
        mapping[index] = len(kept)
        kept.append(passage)
    return kept, mapping, report


def mail_report_text(report: dict | None) -> str:
    """Short lines for the user: what the script stamped, dropped, and could not date."""
    if not report:
        return ""
    count = report.get("messages", 0)
    lines = [
        f"Mail: {count} message{'s' if count != 1 else ''}; "
        f"{report.get('stamped', 0)} passage{'s' if report.get('stamped', 0) != 1 else ''} "
        "stamped with the date of the message that holds the quote."
    ]
    for row in report.get("undated") or []:
        lines.append(f"No time set: message {row['message']} ({row['why']}) holds \"{row['quote']}\".")
    for row in report.get("unmatched") or []:
        given = row.get("when_given")
        tail = f" Kept the time given ({given}), not checked." if given else " No time set."
        lines.append(f"Not found in the mail file: \"{row['quote']}\".{tail}")
    dropped = report.get("dropped") or []
    if dropped:
        lines.append(
            f"Dropped {len(dropped)} passage{'s' if len(dropped) != 1 else ''} that "
            f"{'are' if len(dropped) != 1 else 'is'} only a signature or boilerplate line."
        )
    return "\n".join(lines) + "\n"


def _choose(hits: list[Hit], given: object, note_date: str) -> Hit:
    directs = [hit for hit in hits if hit.how == "direct"]
    pool = directs or hits
    by_when: dict[str | None, Hit] = {}
    for hit in pool:
        by_when.setdefault(hit.message.when, hit)
    if len(by_when) == 1:
        return next(iter(by_when.values()))
    if isinstance(given, str) and len(given) >= 16 and not given.startswith(note_date):
        matched = [hit for when, hit in by_when.items() if when is not None and when[:16] == given[:16]]
        if len(matched) == 1:
            return matched[0]
    listed = ", ".join(sorted(
        when if when is not None else f"message {hit.message.number} (no date)" for when, hit in by_when.items()
    ))
    raise EngineError(
        "Refused: that quote is in more than one message. "
        f"Pass when as that message's own date. Candidates: {listed}."
    )


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _SHORT else text[: _SHORT - 1] + "…"
