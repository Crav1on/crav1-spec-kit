"""Intake checks for add-to-sot.

Relative sources resolve under the project. A mail passage takes the date of
the message that contains the quote. Signatures, boilerplate, and empty quotes
are dropped. A placeholder is not a runner name.
"""

from __future__ import annotations

import email
import re
from email import policy
from email.utils import parsedate_to_datetime
from pathlib import Path

from crav1_2.errors import EngineError

_PLACEHOLDER = re.compile(
    r"^(?:person|partner|speaker|someone|somebody|anonymous|redacted|placeholder|user|assistant)"
    r"(?:\s+[a-z0-9])?$",
    re.IGNORECASE,
)
_SIGNOFF = re.compile(
    r"^(?:thanks|thank you|many thanks|regards|best regards|kind regards|warm regards|"
    r"cheers|sincerely|yours sincerely|best|br|sent from my (?:iphone|phone|mobile|ipad)|"
    r"get outlook for (?:ios|android)|sent from mail for windows)"
    r"[,.!]?(?:\s+[A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){0,3})?$",
    re.IGNORECASE,
)
_BOILER = re.compile(
    r"^(?:this (?:e-?mail|message)\b.{0,180}\b(?:confidential|privileged)\b.{0,180}|"
    r"if you (?:have )?received this (?:e-?mail|message) in error\b.{0,180}|"
    r"(?:please )?unsubscribe\b.{0,80}|confidentiality notice\b.{0,180})$",
    re.IGNORECASE,
)
_WROTE = re.compile(r"^on .+ wrote:?$", re.IGNORECASE)
_EMPTY_QUOTE = re.compile(r"^[>\s|]*$")
_NEXT_MESSAGE = re.compile(r"\n(?=From: [^\n]+\n(?:[^\n:]+: [^\n]+\n)*Date: )")
_MBOX = re.compile(r"(?m)^From \S")


def is_placeholder_name(name: str) -> bool:
    """True for an anonymised label such as person A or partner B."""
    return _PLACEHOLDER.fullmatch(name.strip()) is not None


def is_low_value_quote(quote: str) -> bool:
    """True for a signature, a disclaimer, an attribution line, or an empty quote."""
    text = quote.strip()
    if not text or _EMPTY_QUOTE.fullmatch(text):
        return True
    if text in {"--", "—", "–"}:
        return True
    if _SIGNOFF.fullmatch(text) or _WROTE.fullmatch(text) or _BOILER.fullmatch(text):
        return True
    return False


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


def stamp_mail_passages(passages: list[dict], raw: bytes, note_date: str) -> list[dict]:
    """Put each mail passage on the date of the message that contains its quote.

    The note date and a single thread date are not copied onto every passage.
    A quote that sits in two messages, with two dates, is refused.
    """
    messages = _messages(raw)
    if not messages:
        return passages
    stamped = []
    for passage in passages:
        if passage.get("kind") != "mail":
            stamped.append(passage)
            continue
        quote = str(passage.get("quote") or "")
        hits = _hits(messages, quote)
        chosen = _choose(hits, passage.get("when"), note_date)
        if chosen is None and len({when for when, _how in hits}) > 1:
            listed = ", ".join(sorted({when for when, _how in hits}))
            raise EngineError(
                "Refused: that quote is in more than one message. "
                f"Pass when as that message's own date. Candidates: {listed}."
            )
        if chosen:
            passage = dict(passage)
            given = passage.get("when")
            if not (isinstance(given, str) and given[:16] == chosen[:16]):
                passage["when"] = chosen
        stamped.append(passage)
    return stamped


def _choose(hits: list[tuple[str, str]], given: object, note_date: str) -> str | None:
    if not hits:
        return None
    directs = [when for when, how in hits if how == "direct"]
    pool = directs or [when for when, _how in hits]
    unique = list(dict.fromkeys(pool))
    if len(unique) == 1:
        return unique[0]
    if isinstance(given, str) and len(given) >= 16 and not given.startswith(note_date):
        matched = [when for when in unique if when[:16] == given[:16]]
        if len(matched) == 1:
            return matched[0]
    return None


def _hits(messages: list[tuple[str, str]], quote: str) -> list[tuple[str, str]]:
    needle = " ".join(quote.split())
    if not needle:
        return []
    hits = []
    for when, body in messages:
        how = _where(body, quote, needle)
        if how:
            hits.append((when, how))
    return hits


def _where(body: str, quote: str, needle: str) -> str:
    folded = " ".join(body.split())
    if quote not in body and needle not in folded:
        return ""
    for line in body.splitlines():
        if line.lstrip().startswith(">"):
            continue
        if quote in line or needle in " ".join(line.split()):
            return "direct"
    return "quoted"


def _messages(raw: bytes) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for chunk in _chunks(raw):
        try:
            message = email.message_from_bytes(chunk, policy=policy.default)
        except (ValueError, email.errors.MessageError):
            continue
        _collect(message, found, seen)
    return found


def _chunks(raw: bytes) -> list[bytes]:
    text = raw.decode("utf-8", errors="replace")
    if _MBOX.search(text):
        parts = re.split(r"(?m)^From \S[^\n]*\n", text)
    else:
        parts = _NEXT_MESSAGE.split(text)
    return [part.encode("utf-8") for part in parts if part.strip()]


def _collect(message, found: list[tuple[str, str]], seen: set[tuple[str, str]]) -> None:
    if message is None:
        return
    body = _plain_body(message)
    when = _format_when(message.get("Date"))
    key = (when or "", body[:120])
    if when and body and key not in seen:
        seen.add(key)
        found.append((when, body))
    if not message.is_multipart():
        return
    for part in message.walk():
        if part is message or part.get_content_type() != "message/rfc822":
            continue
        inner = _inner_message(part)
        if inner is not None and inner is not message:
            _collect(inner, found, seen)


def _inner_message(part):
    try:
        content = part.get_content()
    except (KeyError, ValueError, LookupError, email.errors.MessageError):
        content = None
    if content is not None and hasattr(content, "get"):
        return content
    payload = part.get_payload()
    if isinstance(payload, list) and payload and hasattr(payload[0], "get"):
        return payload[0]
    return None


def _plain_body(message) -> str:
    if message.is_multipart():
        chunks = []
        for part in message.walk():
            if part.get_content_type() != "text/plain":
                continue
            if part.get_content_disposition() == "attachment":
                continue
            text = _part_text(part)
            if text.strip():
                chunks.append(text)
        return "\n".join(chunks)
    return _part_text(message)


def _part_text(part) -> str:
    try:
        content = part.get_content()
    except (KeyError, ValueError, LookupError, email.errors.MessageError):
        payload = part.get_payload(decode=True)
        if isinstance(payload, bytes):
            return payload.decode("utf-8", errors="replace")
        return ""
    return content if isinstance(content, str) else ""


def _format_when(header: str | None) -> str | None:
    if not header:
        return None
    try:
        parsed = parsedate_to_datetime(header)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if parsed is None:
        return None
    clock = parsed.strftime("%Y-%m-%d %H:%M")
    if parsed.tzinfo is None:
        return clock
    offset = parsed.strftime("%z")
    if len(offset) == 5:
        return f"{clock}{offset[:3]}:{offset[3:]}"
    return clock
