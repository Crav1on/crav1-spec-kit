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
    "pick_word",
    "pick_line",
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


# The word pick (2.0.0-alpha.29, decision 30): the script picks the capture word the input plainly shows.
_PR_URL = re.compile(
    r"^https?://(?:[^/\s]+/[^/\s]+/[^/\s]+/pull/\d+"  # a GitHub pull request
    r"|dev\.azure\.com/[^\s]+/_git/[^/\s]+/pullrequest/\d+"  # an Azure DevOps pull request
    r"|[^/\s]+\.visualstudio\.com/[^\s]+/_git/[^/\s]+/pullrequest/\d+)/?(?:[?#]\S*)?$",
    re.IGNORECASE,
)
_PR_NUMBER = re.compile(r"^(?:#|!|pr-?)?(\d{1,7})$", re.IGNORECASE)
_SESSION_WORDS = {"this session", "this-session", "this chat"}
_MAIL_FILES = {".eml", ".mbox", ".msg"}
_MEETING_FILES = {".vtt", ".srt"}
_SESSION_FILES = {".jsonl"}
DOCUMENT_FILES = {".md", ".txt", ".pdf", ".docx", ".doc", ".odt", ".rtf", ".html", ".htm", ".pptx", ".ppt",
                  ".xlsx", ".xls", ".csv", ".adoc", ".rst"}
_TEXT_FILES = {".md", ".txt", ".adoc", ".rst", ""}
_MAIL_HEADER = re.compile(r"^(From|To|Cc|Subject|Date|Message-ID|Sent):[ \t]*\S", re.IGNORECASE | re.MULTILINE)
# Timestamped speaker lines: [10:42] Name: text, 2026-11-25 10:42 Name: text, 25/11/2026, 10:42 - Name: text.
_CHAT_LINE = re.compile(
    r"^\[?(?:\d{4}-\d{2}-\d{2}[ T,]+|\d{1,2}[./]\d{1,2}[./]\d{2,4},?[ \t]+)?\d{1,2}:\d{2}(?::\d{2})?(?:[ \t]?[AaPp][Mm])?"
    r"\]?[ \t]*(?:-[ \t]*)?[^:\n]{1,40}:[ \t]+\S",
    re.MULTILINE,
)
_MEETING_HEAD = re.compile(r"^(?:#+[ \t]*)?(?:attendees|participants|present|agenda|minutes|action items)\b",
                           re.IGNORECASE | re.MULTILINE)
_CUE = re.compile(r"^\d{2}:\d{2}(?::\d{2})?[.,]\d{3} --> \d{2}:\d{2}", re.MULTILINE)
_SENTENCE_END = re.compile(r"[.!?](?:\s|$)")


def pick_word(source: object, payload: dict | None = None, repo: Path | None = None) -> tuple[str | None, str]:
    """The capture word the input plainly shows, and why: (word, reason), or (None, why not).

    ``source`` is what the user named (a file, a folder, a pull request URL or number, or None); ``payload`` is
    the add-to-sot JSON (``source``, ``originals``, ``extractor``) or ``{"text": ...}``. Every signal must agree:
    two different words, or none, is not plain, and the caller shows the words card once.
    """
    payload = payload if isinstance(payload, dict) else {}
    found: list[tuple[str, str]] = []
    for value in (source, payload.get("source")):
        if isinstance(value, str) and value.strip():
            hit = _pick_source(value.strip(), repo)
            if hit:
                found.append(hit)
    for item in payload.get("originals") or []:
        if not isinstance(item, dict):
            continue
        hit = None
        if isinstance(item.get("text"), str):
            hit = _pick_text(item["text"], str(item.get("name") or ""))
        if hit is None and isinstance(item.get("name"), str):
            hit = _pick_suffix(item["name"])
        if hit:
            found.append(hit)
    if isinstance(payload.get("text"), str) and payload["text"].strip():
        hit = _pick_text(payload["text"], "") or _one_sentence(payload["text"])
        if hit:
            found.append(hit)
    if not found:
        hit = _pick_passages(payload.get("extractor"))
        if hit:
            found.append(hit)
    picked = {word for word, _reason in found}
    if len(picked) == 1:
        return found[0]
    if not found:
        return None, "the input does not show which word it is"
    return None, "the input shows more than one word (" + ", ".join(sorted(picked)) + ")"


def pick_line(word: str) -> str:
    """The one line a preview and an ending carry when the script picked the word."""
    return f"Captured as {word} (picked from the input)."


def _pick_source(value: str, repo: Path | None) -> tuple[str, str] | None:
    if _PR_URL.match(value):
        return "from-pr", "a pull request URL"
    if _PR_NUMBER.fullmatch(value):
        return "from-pr", "a pull request number"
    if value.casefold() in _SESSION_WORDS:
        return "from-session", "this session"
    path = Path(value).expanduser()
    if not path.is_absolute() and repo is not None:
        path = repo / path
    try:
        is_dir = path.is_dir()
        is_file = path.is_file()
    except OSError:
        is_dir = is_file = False
    if is_dir:
        return "import-repo", "a repo folder"
    suffix = Path(value).suffix.lower()
    if is_file and suffix in _TEXT_FILES:
        try:
            text = path.read_bytes()[:200_000].decode("utf-8", errors="replace")
        except OSError:
            text = ""
        hit = _pick_text(text, value)
        if hit:
            return hit
    return _pick_suffix(value)


def _pick_suffix(name: str) -> tuple[str, str] | None:
    suffix = Path(name).suffix.lower()
    if suffix in _MAIL_FILES:
        return "from-mail", f"a {suffix} mail file"
    if suffix in _MEETING_FILES:
        return "from-meeting", f"a {suffix} transcript"
    if suffix in _SESSION_FILES:
        return "from-session", f"a {suffix} session export"
    if suffix in DOCUMENT_FILES:
        return "from-document", f"a {suffix} document"
    return None


def _pick_text(text: str, name: str) -> tuple[str, str] | None:
    head = "\n".join(text.splitlines()[:40])
    headers = {match.group(1).lower() for match in _MAIL_HEADER.finditer(head)}
    if "from" in headers and len(headers) >= 2:
        return "from-mail", "mail headers"
    if text.lstrip().startswith("WEBVTT") or len(_CUE.findall(text)) >= 2 or _MEETING_HEAD.search(text):
        return "from-meeting", "meeting notes or a transcript"
    if len(_CHAT_LINE.findall(text)) >= 2:
        return "from-chat", "timestamped speaker lines"
    return None


def _one_sentence(text: str) -> tuple[str, str] | None:
    line = text.strip()
    if "\n" in line or len(line) > 300 or len(line.split()) < 3:
        return None
    ends = _SENTENCE_END.findall(line)
    if len(ends) > 1 or (ends and not _SENTENCE_END.search(line[-1:] + " ")):
        return None
    return "add-fact", "one sentence"


def _pick_passages(extractor: object) -> tuple[str, str] | None:
    if not isinstance(extractor, dict) or not isinstance(extractor.get("passages"), list):
        return None
    rows = [row for row in extractor["passages"] if isinstance(row, dict)]
    if not rows:
        return None
    kinds = {row.get("kind") for row in rows}
    from crav1_2.words import WORD_OF_KIND  # noqa: PLC0415  the words table imports names only

    if len(kinds) == 1 and next(iter(kinds)) in WORD_OF_KIND:
        kind = next(iter(kinds))
        return WORD_OF_KIND[kind], f"every passage is kind {kind}"
    if len(rows) == 1 and kinds == {None} and isinstance(rows[0].get("quote"), str):
        return _one_sentence(rows[0]["quote"])
    return None
