"""The one mail parser: messages, dates, and signature lines.

add-to-sot stamps a mail passage with the date of the message that holds its
quote, and drops a quote that is a signature or boilerplate, through this
module only. The ``mail-messages`` word prints the same split for the source
extractor, so the model reads one short object per message and never parses
headers, dates, or signatures itself.

CRLF and LF mails give the same result: line endings are made LF first.
Standard library only.
"""

from __future__ import annotations

import email
import re
from dataclasses import dataclass, field
from datetime import datetime
from email import policy
from email.utils import parseaddr, parsedate_to_datetime

from crav1_2.redact import redact_text

_SIGNOFF = re.compile(
    r"^(?:thanks|thank you|many thanks|regards|best regards|kind regards|warm regards|"
    r"cheers|sincerely|yours sincerely|best|br|sent from my (?:iphone|phone|mobile|ipad)|"
    r"get outlook for (?:ios|android)|sent from mail for windows)"
    # The name after a sign-off starts with a capital, so "Thanks, this works." is a sentence.
    r"[,.!]?(?-i:\s+[A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){0,3})?$",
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
_ORIGINAL = re.compile(r"^(?:-{2,}\s*(?:original message|forwarded message)\s*-{2,}|_{10,})$", re.IGNORECASE)
_NEXT_MESSAGE = re.compile(r"\n(?=From: [^\n]+\n(?:[^\n:]+: [^\n]*\n)*(?:Date|Sent): )")
_MBOX = re.compile(r"(?m)^From \S")
_MBOX_LINE = re.compile(r"(?m)^From \S[^\n]*\n")
# A sign-off may be followed by a short block: a name, a role, a company, a phone.
_SIGNATURE_TAIL = 6
_LONG_DATE = ("%A, %B %d, %Y %I:%M %p", "%A, %d %B %Y %H:%M", "%B %d, %Y %I:%M %p", "%d %B %Y %H:%M")

NO_DATE = "the message has no Date header"
BAD_DATE = "the message's Date header cannot be read"


@dataclass(frozen=True)
class Message:
    """One message in a mail file, in file order."""

    number: int
    who: str | None
    when: str | None
    date_problem: str | None
    subject: str | None
    paragraphs: tuple[str, ...]
    signature: tuple[str, ...]
    boilerplate: tuple[str, ...]
    quoted: tuple[str, ...]
    body: str = field(repr=False, default="")

    def as_json(self) -> dict:
        """What the extractor reads. Secret values are already removed."""
        row = {
            "n": self.number,
            "who": self.who,
            "when": self.when,
            "paragraphs": [redact_text(paragraph)[0] for paragraph in self.paragraphs],
        }
        if self.subject:
            row["subject"] = self.subject
        if self.date_problem:
            row["date_problem"] = self.date_problem
        return row


@dataclass(frozen=True)
class Hit:
    message: Message
    how: str  # "direct", "quoted", or "signature"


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


def format_when(header: str | None) -> str | None:
    """``YYYY-MM-DD HH:MM`` plus ``+HH:MM`` when the header has a zone. None when unreadable."""
    if not header:
        return None
    text = " ".join(str(header).split())
    parsed = None
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError, OverflowError):
        parsed = None
    if parsed is None:
        for pattern in _LONG_DATE:
            try:
                parsed = datetime.strptime(text, pattern)
                break
            except ValueError:
                continue
    if parsed is None:
        return None
    clock = parsed.strftime("%Y-%m-%d %H:%M")
    if parsed.tzinfo is None:
        return clock
    offset = parsed.strftime("%z")
    if len(offset) == 5:
        return f"{clock}{offset[:3]}:{offset[3:]}"
    return clock


def read_messages(raw: bytes) -> list[Message]:
    """Every message in the file, nested rfc822 parts included, in file order.

    A message with no readable date is kept, with ``when`` None and the reason
    in ``date_problem``. Callers report it; nothing guesses a date.
    """
    found: list[Message] = []
    seen: set[tuple[str, str]] = set()
    for chunk in _chunks(raw):
        try:
            message = email.message_from_bytes(chunk, policy=policy.default)
        except (ValueError, email.errors.MessageError):
            continue
        _collect(message, found, seen)
    return found


def locate(messages: list[Message], quote: str) -> list[Hit]:
    """Where a quote sits: in a message's own words, its quoted history, or its signature."""
    needle = _fold(quote)
    if not needle:
        return []
    hits = []
    for message in messages:
        how = _where(message, needle)
        if how:
            hits.append(Hit(message, how))
    return hits


def mail_view(raw: bytes, source: str) -> dict:
    """The ``mail-messages`` result: one short object per message. Writes nothing."""
    messages = read_messages(raw)
    undated = [message.number for message in messages if message.when is None]
    dropped = {
        "signature": sum(len(message.signature) for message in messages),
        "boilerplate": sum(len(message.boilerplate) for message in messages),
        "quoted": sum(len(message.quoted) for message in messages),
    }
    lines = [f"{source}: {len(messages)} message{'s' if len(messages) != 1 else ''}."]
    if undated:
        lines.append("No date on message " + ", ".join(str(number) for number in undated)
                     + ". Their passages get no time; add-to-sot reports them.")
    lines.append(
        f"Left out: {dropped['signature']} signature, {dropped['boilerplate']} boilerplate, "
        f"and {dropped['quoted']} quoted-history lines."
    )
    return {
        "wrote": False,
        "source": source,
        "messages": [message.as_json() for message in messages],
        "undated": undated,
        "dropped": dropped,
        "text": "\n".join(lines) + "\n",
    }


def _chunks(raw: bytes) -> list[bytes]:
    text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    if _MBOX.search(text):
        parts = _MBOX_LINE.split(text)
    else:
        parts = _NEXT_MESSAGE.split(text)
    return [part.encode("utf-8") for part in parts if part.strip()]


def _collect(message, found: list[Message], seen: set[tuple[str, str]]) -> None:
    if message is None:
        return
    body = _plain_body(message)
    header = message.get("Date") or message.get("Sent")
    when = format_when(header)
    problem = None if when else (BAD_DATE if header else NO_DATE)
    key = (when or "", body[:120])
    if body.strip() and _has_headers(message) and key not in seen:
        seen.add(key)
        own, signature, boilerplate, quoted = split_body(body)
        found.append(Message(
            number=len(found) + 1,
            who=_who(message.get("From")),
            when=when,
            date_problem=problem,
            subject=_one_line(message.get("Subject")),
            paragraphs=tuple(own),
            signature=tuple(signature),
            boilerplate=tuple(boilerplate),
            quoted=tuple(quoted),
            body=body,
        ))
    if not message.is_multipart():
        return
    for part in message.walk():
        if part is message or part.get_content_type() != "message/rfc822":
            continue
        inner = _inner_message(part)
        if inner is not None and inner is not message:
            _collect(inner, found, seen)


def _has_headers(message) -> bool:
    return any(message.get(name) for name in ("From", "Date", "Sent", "Subject"))


def split_body(body: str) -> tuple[list[str], list[str], list[str], list[str]]:
    """Own paragraphs (one line each), then signature, boilerplate, and quoted-history lines."""
    rows = body.splitlines()
    kinds = ["own"] * len(rows)
    quoted_from = len(rows)
    for index, row in enumerate(rows):
        text = row.strip()
        if _ORIGINAL.fullmatch(text):
            quoted_from = index
            break
    for index in range(quoted_from, len(rows)):
        kinds[index] = "quoted"
    for index in range(quoted_from):
        text = rows[index].strip()
        if text.startswith(">") or _WROTE.fullmatch(text):
            kinds[index] = "quoted"
        elif _BOILER.fullmatch(text):
            kinds[index] = "boilerplate"
    _mark_signature(rows, kinds, quoted_from)
    own: list[str] = []
    paragraph: list[str] = []
    signature, boilerplate, quoted = [], [], []
    for row, kind in zip(rows, kinds):
        text = row.strip()
        if kind != "own" or not text:
            if paragraph:
                own.append(" ".join(paragraph))
                paragraph = []
            if text and kind == "signature":
                signature.append(text)
            elif text and kind == "boilerplate":
                boilerplate.append(text)
            elif text and kind == "quoted":
                quoted.append(text)
            continue
        if is_low_value_quote(text):
            signature.append(text)
            continue
        paragraph.append(" ".join(text.split()))
    if paragraph:
        own.append(" ".join(paragraph))
    return own, signature, boilerplate, quoted


def _mark_signature(rows: list[str], kinds: list[str], end: int) -> None:
    own = [index for index in range(end) if kinds[index] == "own" and rows[index].strip()]
    for index in own:
        if rows[index].rstrip() in {"--", "-- "}:
            for later in range(index, end):
                if kinds[later] == "own":
                    kinds[later] = "signature"
            return
    for position, index in enumerate(own):
        if position == 0 or not _SIGNOFF.fullmatch(rows[index].strip()):
            continue
        tail = own[position + 1:]
        if len(tail) > _SIGNATURE_TAIL:
            continue
        for later in [index, *tail]:
            kinds[later] = "signature"
        return


def _where(message: Message, needle: str) -> str:
    if any(needle in paragraph for paragraph in message.paragraphs):
        return "direct"
    if needle in _fold("\n".join(message.paragraphs)):
        return "direct"
    # The extractor saw redacted paragraphs, so its quote may carry the redaction mark.
    if "[redacted: " in needle and any(needle in _fold(redact_text(p)[0]) for p in message.paragraphs):
        return "direct"
    if any(needle in _fold(line) for line in message.signature + message.boilerplate):
        return "signature"
    if needle in _fold("\n".join(message.signature + message.boilerplate)):
        return "signature"
    if needle in _fold(message.body):
        return "quoted"
    return ""


def _fold(text: str) -> str:
    return " ".join(str(text).split())


def _who(header: str | None) -> str | None:
    if not header:
        return None
    name, address = parseaddr(str(header))
    chosen = name or address
    return _one_line(chosen)


def _one_line(value: object) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text or None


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
        body = "\n".join(chunks)
    else:
        body = _part_text(message)
    return body.replace("\r\n", "\n").replace("\r", "\n")


def _part_text(part) -> str:
    try:
        content = part.get_content()
    except (KeyError, ValueError, LookupError, email.errors.MessageError):
        payload = part.get_payload(decode=True)
        if isinstance(payload, bytes):
            return payload.decode("utf-8", errors="replace")
        return ""
    return content if isinstance(content, str) else ""
