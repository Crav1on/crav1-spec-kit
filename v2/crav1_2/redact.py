"""Secret redaction. Remove the secret value, keep the kind.

Names stay as written. A project's SoT does not anonymise. A secret is never a choice.
2.0.0-alpha.29 (decision 6): phone numbers and mail addresses are removed by add-to-sot under the data policy,
on by default (``settings`` key ``data_policy``); ``personal_spans`` finds them, for the starter too.
2.0.0-alpha.49 (C031): ``contact_finds`` also finds postal addresses and places each detail as work, private or
unplaced; the policy keeps work ones and removes the rest, with no question. ``data_check`` is the one check for
outbound text (drafts, reviews): secrets always, personal data by the policy. Black-boxed text is never copied.

One pattern set, shared by add-to-sot and the starter (2.0.0-alpha.14 adds
connection strings, SAS tokens, VPN config secrets, cloud and code-host token
shapes, signed JWTs and .env style assignments). Every find maps to one of
the four kinds in ``schema.REDACTION_KINDS``. A value is never printed.
2.0.0-alpha.17: a word such as ``token:`` is a secret only before something
that looks like a value, and ``secret_finds`` gives each find's kind and line.
2.0.0-alpha.20: ``Bearer`` is a sure find only before a value that looks like
a token (16 characters or more, letters and digits); before an ordinary word
(``Bearer authentication``) it is prose; anything between is a candidate.

IP addresses (2.0.0-alpha.17) follow the project's own lists in the settings
file (``settings.load_ip_lists``, 2.0.0-alpha.26), shared by the starter,
add-to-sot and any later skill. In order: an address that points at no one
or is on the allow list is never flagged; one on the redact list is redacted
whole, prefix length included; a private one is kept quietly; a public one is
kept and shown as "check these". An address is never redacted by default.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass


_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
    re.S,
)
# OpenVPN inline key blocks.
_VPN_BLOCK = re.compile(r"<(key|secret|tls-auth|tls-crypt|tls-crypt-v2)>.*?</\1>", re.S)
_ACCESS_KEY = re.compile(r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}\b")
_GOOGLE_KEY = re.compile(r"\bAIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])")
# A bearer token (2.0.0-alpha.20): the value must look like one, 16 characters or more with letters and digits.
# "Bearer authentication" is prose. A value that is not an ordinary word but is not sure either is a candidate.
_TOKEN_CHARS = r"[A-Za-z0-9._~+/\-]"
_BEARER = re.compile(rf"\bBearer\s+(?={_TOKEN_CHARS}*\d)(?={_TOKEN_CHARS}*[A-Za-z]){_TOKEN_CHARS}{{16,}}=*")
_BEARER_MAYBE = re.compile(rf"\b(Bearer[ \t]+)({_TOKEN_CHARS}{{8,}}=*)")
# An ordinary word (authentication, Token-based) or a placeholder in capitals (YOUR_TOKEN) is not a value.
_PLAIN_WORD = re.compile(r"(?:[A-Za-z][a-z]*(?:-[A-Za-z][a-z]*)*|[A-Z]+(?:_[A-Z]+)*)[.]*")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")
_TOKENS = re.compile(
    r"\b(?:xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|gh[pousr]_[A-Za-z0-9]{36,}"
    r"|github_pat_[A-Za-z0-9_]{22,}"
    r"|glpat-[A-Za-z0-9_-]{20,}"
    r"|npm_[A-Za-z0-9]{36,}"
    r"|hf_[A-Za-z0-9]{30,}"
    r"|(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"
    r"|sk-[A-Za-z0-9][A-Za-z0-9_-]{19,}"
    r"|sk-[A-Za-z0-9]{16,})"
)
# An Azure-style SAS signature in a URL or a connection string.
_SAS = re.compile(r"(?i)((?:[?&]|\b)sig=)[A-Za-z0-9%+/=]{16,}")
# Credentials inside a URL: scheme://user:password@host.
_URL_CREDENTIAL = re.compile(r"\b([a-z][a-z0-9+.-]*://[^\s:/@]+:)([^\s@/]+)@")
# key=value; connection strings, WireGuard keys, IPsec pre-shared keys.
_CONNECTION = re.compile(
    r"(?i)\b(password|pwd|accountkey|sharedaccesskey|sharedaccesssignature|privatekey|presharedkey|psk)"
    r"(\s*=\s*)(\"[^\"]+\"|[^;\s\"']+)"
)
_IPSEC_PSK = re.compile(r"(?m)^([^\n:\"]*:\s*PSK\s+)\"[^\"]+\"")
# .env style: an upper-case name that says what it holds, then a value, on its own line.
_ENV = re.compile(
    r"(?m)^(\s*(?:export\s+)?[A-Z][A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD|PWD|CREDENTIALS?|"
    r"CONNECTION_STRING|CONN_STR|DSN|SAS)[A-Z0-9_]*\s*=\s*)(\S[^\r\n]*)(?=\r?$)"
)
# A bare word, then : or =, then a value on the same line (2.0.0-alpha.17: the value must look like one).
_ASSIGN = re.compile(r"(?i)\b(api[_-]?key|password|secret|token)([ \t]*[:=][ \t]*)(\"[^\"\n]*\"|'[^'\n]*'|\S+)")
_DONE = "[redacted:"
_CONNECTION_KIND = {"sharedaccesssignature": "token", "privatekey": "private-key"}
_SUBSTITUTION = re.compile(r"\$[({A-Za-z_]")
_CALL = re.compile(r"[A-Za-z_][\w.]*\(")
_WORD = re.compile(r"[a-z]+[.,;:!?)]*")


def _value_like(value: str, spaced: bool) -> bool:
    """A secret's value (2.0.0-alpha.17): a quoted string, or one unbroken token that is not Markdown, a shell
    substitution, a function or method call, or, after a space (`token: see`), an ordinary lowercase word.
    `**PR token:** may`, `the token: see`, `Token = File.ReadAllText(f)` and `token=$(head -c 32 ...)` are prose
    and code; `api_key=abcdef` written tight is a value."""
    if value[:1] in ("'", '"'):
        inner = value[1:-1] if len(value) > 1 and value[-1] == value[0] else value[1:]
        return bool(inner.strip()) and not _SUBSTITUTION.match(inner)
    if value.startswith(("*", "`")) or "`" in value or _SUBSTITUTION.match(value):
        return False
    return not (_CALL.match(value) or (spaced and _WORD.fullmatch(value)))


def _connection(match: re.Match[str]) -> tuple[str, str] | None:
    spaced = match.group(2)[-1:].isspace()
    if match.group(3).strip('"').startswith(_DONE) or not _value_like(match.group(3), spaced):
        return None
    kind = _CONNECTION_KIND.get(match.group(1).lower(), "secret")
    return kind, f"{match.group(1)}{match.group(2)}[redacted: {kind}]"


def _env(match: re.Match[str]) -> tuple[str, str] | None:
    if match.group(2).startswith(_DONE) or _SUBSTITUTION.match(match.group(2)):
        return None  # already removed, or a reference to another variable
    return "secret", f"{match.group(1)}[redacted: secret]"


def _assign(match: re.Match[str]) -> tuple[str, str] | None:
    value = match.group(3)
    if value.strip("\"'").startswith(_DONE) or not _value_like(value, match.group(2)[-1:].isspace()):
        return None
    separator = match.group(2).rstrip(" \t")  # the space after : or = goes, as before
    return "secret", f"{match.group(1)}{separator}[redacted: secret]"


def _bearer(match: re.Match[str]) -> tuple[str, str] | None:
    """A bearer value that is neither sure nor an ordinary word: removed in add-to-sot, a candidate in the starter."""
    if _PLAIN_WORD.fullmatch(match.group(2)):
        return None
    return "token", f"{match.group(1)}[redacted: token]"


def _keep_head(kind: str):
    def decide(match: re.Match[str]) -> tuple[str, str] | None:
        if match.group(match.lastindex or 1).startswith(_DONE):
            return None
        return kind, f"{match.group(1)}[redacted: {kind}]"

    return decide


def _fixed(kind: str, replacement: str):
    return lambda _match: (kind, replacement)


# In order: an earlier find is never found again by a later pattern.
_STEPS = (
    (_PRIVATE_KEY, _fixed("private-key", "[redacted: private-key]")),
    (_VPN_BLOCK, lambda m: ("private-key", f"<{m.group(1)}>[redacted: private-key]</{m.group(1)}>")),
    (_ACCESS_KEY, _fixed("access-key", "[redacted: access-key]")),
    (_GOOGLE_KEY, _fixed("access-key", "[redacted: access-key]")),
    (_BEARER, _fixed("token", "Bearer [redacted: token]")),
    (_JWT, _fixed("token", "[redacted: token]")),
    (_TOKENS, _fixed("token", "[redacted: token]")),
    (_SAS, _keep_head("token")),
    (_URL_CREDENTIAL, lambda m: ("secret", f"{m.group(1)}[redacted: secret]@")),
    (_CONNECTION, _connection),
    (_IPSEC_PSK, _keep_head("secret")),
    (_ENV, _env),
    (_ASSIGN, _assign),
    (_BEARER_MAYBE, _bearer),
)


def _run(text: str, keep_lines: bool = False) -> tuple[str, list[tuple[str, int]]]:
    """Every find as (kind, line). With ``keep_lines`` a replacement keeps the newlines it removed, so each line
    is the find's line in the source; the text is then for counting only."""
    finds: list[tuple[str, int]] = []

    def swap(decide):
        def one(match: re.Match[str]) -> str:
            got = decide(match)
            if got is None:
                return match.group(0)
            kind, replacement = got
            finds.append((kind, match.string.count("\n", 0, match.start()) + 1 if keep_lines else 0))
            if keep_lines:
                replacement = "\n" * max(match.group(0).count("\n") - replacement.count("\n"), 0) + replacement
            return replacement

        return one

    for pattern, decide in _STEPS:
        text = pattern.sub(swap(decide), text)
    return text, finds


def redact_text(text: str) -> tuple[str, list[str]]:
    redacted, finds = _run(text)
    return redacted, sorted({kind for kind, _line in finds})


def secret_kinds(text: str) -> list[str]:
    """The kinds of secret in ``text``, never the values."""
    return redact_text(text)[1]


def secret_finds(text: str) -> list[dict]:
    """Each place a secret is removed, by kind and source line (2.0.0-alpha.17). Never the value."""
    places = {(kind, line) for kind, line in _run(text, keep_lines=True)[1]}
    return [{"kind": kind, "line": line} for kind, line in sorted(places, key=lambda item: (item[1], item[0]))]


# The starter's split (2.0.0-alpha.18): the exact shapes are removed without a question; the heuristic ones
# (a word such as password or token before something that looks like a value) are candidates a reader
# confirms. Same patterns, same order; the functions above are unchanged for add-to-sot.
_SURE = 9
assert _STEPS[_SURE - 1][0] is _URL_CREDENTIAL and _STEPS[_SURE][0] is _CONNECTION


def _places(text: str) -> list[dict]:
    """Every find in ``text``'s own positions, sure ones first: kind, line, start, end, the replacement, and
    whether it is sure. A find that overlaps an earlier one is not a second find."""
    finds: list[dict] = []
    for index, (pattern, decide) in enumerate(_STEPS):
        for match in pattern.finditer(text):
            if any(match.start() < item["end"] and item["start"] < match.end() for item in finds):
                continue
            got = decide(match)
            if got is None:
                continue
            kind, replacement = got
            start, end = match.start(), match.end()
            if index >= _SURE:
                # A heuristic find is its value only: the name before it stays as written.
                last = match.lastindex or 0
                start = match.start(last) if last and match.end(last) == match.end() else match.end(last or 0)
                replacement = f"[redacted: {kind}]"
            finds.append({"kind": kind, "line": text.count("\n", 0, start) + 1, "start": start, "end": end,
                          "replacement": replacement, "sure": index < _SURE})
    return sorted(finds, key=lambda item: item["start"])


def redact_spans(text: str, spans: list[dict]) -> str:
    """``text`` with exactly these places replaced: each span's ``replacement``, else ``[redacted: <kind>]``. A
    span that overlaps one already taken is skipped. Nothing else changes."""
    taken: list[dict] = []
    for span in sorted(spans, key=lambda item: item["start"]):
        if taken and span["start"] < taken[-1]["end"]:
            continue
        taken.append(span)
    for span in reversed(taken):
        replacement = span.get("replacement") or f"[redacted: {span.get('kind') or 'secret'}]"
        text = text[:span["start"]] + replacement + text[span["end"]:]
    return text


def secret_spans(text: str) -> list[dict]:
    """Every secret find, sure and heuristic, by kind, line and place; ``sure`` tells them apart."""
    return _places(text)


def sure_finds(text: str) -> list[dict]:
    """The exact secret shapes (keys, tokens, signatures, credentials in a URL): kind, line and place."""
    return [item for item in _places(text) if item["sure"]]


def redact_sure(text: str) -> tuple[str, list[dict]]:
    """``text`` with only the exact secret shapes removed, and each removal by kind and line, never the value."""
    finds = sure_finds(text)
    return redact_spans(text, finds), [{"kind": item["kind"], "line": item["line"]} for item in finds]


def secret_candidates(text: str) -> list[dict]:
    """The heuristic finds (a connection-string key, a pre-shared key, an .env name, a word such as token before a
    value) outside every exact one: kind, line and the value's span. Never the value."""
    return [{key: item[key] for key in ("kind", "line", "start", "end")} for item in _places(text) if not item["sure"]]


def redact_bytes(data: bytes) -> tuple[bytes, list[str]]:
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        return data, []
    redacted, kinds = redact_text(text)
    if not kinds:
        return data, []
    return redacted.encode("utf-8"), kinds


# Phone numbers and mail addresses (2.0.0-alpha.29: moved here from the starter's scan, which still reads them
# through ``personal_spans``). Add-to-sot removes them by default under the data policy (decision 6) and keeps
# names. An address on a reserved example domain is a placeholder, not a person, and stays.
_EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<![\w+])(?:\+\d{1,3}[ .-]?\(?\d{1,4}\)?(?:[ .-]?\d{2,4}){2,4}"
                    r"|\(?0\d{1,4}\)?[ -]\d{2,4}(?:[ -]\d{2,4}){1,3})(?![\w-])")
# A national id number in a phone's shape is not a phone (the starter finds it as an id number).
ID_NUMBER = re.compile(r"(?<![\w-])(?:(?:19|20)?\d{6}[-+]\d{4}|\d{3}-\d{2}-\d{4}|[A-CEGHJ-PR-TW-Z]{2}\d{6}[A-D])(?![\w-])")
_DATE_LIKE = re.compile(r"^\d{4}[-./]\d{2}[-./]\d{2}$")
_EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net")
_RESERVED_TLDS = ("example", "test", "invalid", "localhost")


def example_email(value: str) -> bool:
    """An address on a reserved example domain or top-level name: a placeholder, not a person."""
    domain = value.rsplit("@", 1)[-1].lower()
    return (domain.rsplit(".", 1)[-1] in _RESERVED_TLDS
            or any(domain == base or domain.endswith("." + base) for base in _EXAMPLE_DOMAINS))


def personal_spans(text: str) -> list[tuple[str, int, int]]:
    """Phone numbers and mail addresses as (kind, start, end), kind ``email`` or ``phone``, in that order. Never
    printed. Example domains are not found."""
    spans: list[tuple[str, int, int]] = []
    for match in _EMAIL.finditer(text):
        if not example_email(match.group(0)):
            spans.append(("email", match.start(), match.end()))
    for match in _PHONE.finditer(text):
        value = match.group(0).strip()
        digits = re.sub(r"\D", "", value)
        if 8 <= len(digits) <= 15 and not _DATE_LIKE.match(value) and not ID_NUMBER.fullmatch(value):
            spans.append(("phone", match.start(), match.end()))
    return spans


# Work and private contact details (2.0.0-alpha.49, C031). The data policy keeps a work email, an office phone and an
# office address, and redacts a private one. One it cannot place as either is redacted too (decision 6: nothing is
# asked per import) and listed by kind and place. The nearest cue on the same line places a find: the last one
# before it, else a short label right after it ("(office)"). A free-mail address is private whatever the cue.
PERSONAL_KINDS = ("email", "phone", "postal-address")
PLACES = ("work", "private", "unplaced")
_PRIVATE_CUE = re.compile(r"(?i)(?<![\w-])(?:home|private|personal|mobile|cell(?:phone)?|own number)(?![\w-])")
_WORK_CUE = re.compile(r"(?i)(?<![\w-])(?:work|office|switchboard|reception|desk|company|business|headquarters|hq|"
                       r"visiting address|corporate)(?![\w-])")
_HEADER = re.compile(r"(?i)\s*(?:from|to|cc)\s*:")
_FREE_MAIL = re.compile(r"(?i)(?:gmail\.com|googlemail\.com|hotmail\.(?:com|co\.[a-z]{2}|[a-z]{2})|"
                        r"outlook\.(?:com|[a-z]{2})|live\.(?:com|co\.[a-z]{2}|[a-z]{2})|msn\.com|"
                        r"yahoo\.(?:com|co\.[a-z]{2}|[a-z]{2})|ymail\.com|icloud\.com|me\.com|mac\.com|aol\.com|"
                        r"proton\.me|protonmail\.(?:com|ch)|pm\.me|gmx\.(?:com|net|[a-z]{2})|web\.de|mail\.com|"
                        r"yandex\.(?:com|[a-z]{2})|zoho\.com|fastmail\.(?:com|fm)|hey\.com|tutanota\.com|tuta\.io)")
_CUE_BEFORE = 48
_CUE_AFTER = 24
# A postal address: a number, one to three capitalised words and a capitalised street word (12 Harbour Road), or a
# street name with its own street ending, then the number (Storgatan 12, Hauptstraße 5). A postcode and a town
# after a comma belong to it. "2 minutes drive" is not one: the words are not capitalised.
_STREET_WORD = (r"(?:Street|St\.|Road|Rd\.|Avenue|Ave\.|Lane|Ln\.|Drive|Dr\.|Boulevard|Blvd\.|Way|Court|Ct\.|"
                r"Place|Pl\.|Square|Sq\.|Terrace|Close|Crescent|Parkway|Highway)")
_STREET_END = r"(?:gatan|gata|vägen|väg|gränd|torget|backe|straße|strasse|gasse|weg|platz|gade|vej|veien|gaten|straat|laan)"
_TOWN = r"[A-ZÅÄÖÆØÜ][a-zåäöæøüßé]+(?:[ -][A-ZÅÄÖÆØÜ][a-zåäöæøüßé]+)?"
_POSTCODE = (r"(?:\d{3}\s?\d{2}|\d{4,5}|[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}|[A-Z]{2}\s\d{5}(?:-\d{4})?)")
_TAIL = rf"(?:,\s*(?:{_POSTCODE}\s+{_TOWN}|{_TOWN}(?:,?\s+{_POSTCODE})?))?"
_POSTAL = re.compile(
    rf"(?<![\w-])(?:\d{{1,5}}[A-Za-z]?\s+(?:[A-Z][a-z]+\s+){{1,3}}{_STREET_WORD}(?![\w-])"
    rf"|[A-ZÅÄÖÆØÜ][a-zåäöæøüßé]*{_STREET_END}\s+\d{{1,4}}[A-Za-z]?(?![\w-])){_TAIL}")
# Text a source already blacked out (block characters, as a PDF's black box reads) is never copied (2.0.0-alpha.49).
IN_SOURCE = "[redacted in source]"
_BLACK_BOX = re.compile(r"[█-▏■▮]{2,}(?:[ \t]*[█-▏■▮]{2,})*")


def _cue(text: str) -> str | None:
    found = [(match.start(), "private") for match in _PRIVATE_CUE.finditer(text)]
    found += [(match.start(), "work") for match in _WORK_CUE.finditer(text)]
    return max(found)[1] if found else None


def _first_cue(text: str) -> str | None:
    found = [(match.start(), "private") for match in _PRIVATE_CUE.finditer(text)]
    found += [(match.start(), "work") for match in _WORK_CUE.finditer(text)]
    return min(found)[1] if found else None


def contact_finds(text: str) -> list[dict]:
    """Each email, phone number and postal address in ``text``, in order: kind, start, end, line and place (work,
    private or unplaced). Never the value. Example-domain mail addresses are not found."""
    spans = [(kind, start, end) for kind, start, end in personal_spans(text)]
    spans += [("postal-address", match.start(), match.end()) for match in _POSTAL.finditer(text)]
    taken: list[tuple[str, int, int]] = []
    for span in sorted(spans, key=lambda item: (item[1], -item[2])):
        if taken and span[1] < taken[-1][2]:
            continue
        taken.append(span)
    finds = []
    for index, (kind, start, end) in enumerate(taken):
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", end)
        line_end = len(text) if line_end < 0 else line_end
        prev_end = taken[index - 1][2] if index else 0
        next_start = taken[index + 1][1] if index + 1 < len(taken) else len(text)
        place = None
        if kind == "email" and _FREE_MAIL.fullmatch(text[start:end].rsplit("@", 1)[-1]):
            place = "private"
        if place is None:
            place = _cue(text[max(line_start, prev_end, start - _CUE_BEFORE):start])
        if place is None and line_start >= prev_end and _HEADER.match(text[line_start:start]):
            place = "work"  # a mail header line: From, To or Cc
        if place is None:
            place = _first_cue(text[end:min(line_end, next_start, end + _CUE_AFTER)])
        finds.append({"kind": kind, "start": start, "end": end, "line": text.count("\n", 0, start) + 1,
                      "place": place or "unplaced"})
    return finds


def redact_contacts(text: str) -> tuple[str, list[dict]]:
    """``text`` with each private or unplaced contact detail replaced whole by ``[redacted: personal data]``; work
    ones stay. Each find by kind, line, place and what was done (``kept`` or ``redacted``), never the value."""
    finds = contact_finds(text)
    for item in reversed(finds):
        if item["place"] != "work":
            text = text[:item["start"]] + PERSONAL + text[item["end"]:]
    return text, [{"kind": item["kind"], "line": item["line"], "place": item["place"],
                   "done": "kept" if item["place"] == "work" else "redacted"} for item in finds]


def redact_personal(text: str) -> tuple[str, int]:
    """``text`` with each private or unplaced phone number, mail address and postal address replaced whole by
    ``[redacted: personal data]``, and how many were replaced. Work contact details, names and everything else stay
    as written (2.0.0-alpha.49: work details are kept)."""
    text, finds = redact_contacts(text)
    return text, sum(1 for item in finds if item["done"] == "redacted")


def redact_black_boxes(text: str) -> tuple[str, list[dict]]:
    """Text a source already blacked out, replaced by ``[redacted in source]``, and each place by line. Never
    copied, whatever the data policy says."""
    finds = [{"kind": "in-source", "line": text.count("\n", 0, match.start()) + 1, "done": "redacted"}
             for match in _BLACK_BOX.finditer(text)]
    return _BLACK_BOX.sub(IN_SOURCE, text), finds


def data_check(text: str, policy_on: bool = True) -> tuple[str, list[dict]]:
    """The personal-data and secrets check on outbound text (a draft, a review, a reply; 2.0.0-alpha.49, C031).

    A secret is always removed and is never a choice; with the data policy on, private and unplaced contact
    details are removed and work ones kept. Returns the text and each find by kind and line (with place and what was
    done for personal data), never the value."""
    finds = [{"kind": item["kind"], "line": item["line"], "done": "redacted"} for item in secret_finds(text)]
    text = redact_text(text)[0]
    if policy_on:
        text, contacts = redact_contacts(text)
        finds += contacts
    return text, sorted(finds, key=lambda item: (item["line"], item["kind"]))


def not_legal_line(hosted: str | None) -> str:
    """The data policy's note (2.0.0-alpha.49, C031), shown once above what it removed and kept: not legal advice,
    with where the repo is hosted (``on GitHub``), by service only."""
    return (f"Not legal advice. This repo is hosted {hosted or 'somewhere not known'}; removing something after a "
            "push means rewriting history, so the check runs before anything is written.")


def check_lines(finds: list[dict], what: str) -> list[str]:
    """What the check did to ``what``, one line each, by kind and line, never the value. Nothing when it found
    nothing."""
    secrets = [item for item in finds if item["kind"] not in PERSONAL_KINDS]
    removed = [item for item in finds if item["kind"] in PERSONAL_KINDS and item["done"] == "redacted"]
    kept = [item for item in finds if item["kind"] in PERSONAL_KINDS and item["done"] == "kept"]
    lines = []
    if secrets:
        lines.append(f"Secrets removed from {what} (always, never a choice), by kind: "
                     + ", ".join(f"{item['kind']} line {item['line']}" for item in secrets) + ".")
    if removed:
        lines.append(f"Personal data removed from {what} under the data policy: "
                     + ", ".join(f"{item['place']} {item['kind']} line {item['line']}" for item in removed) + ".")
    if kept:
        lines.append(f"Work contact details kept in {what}: "
                     + ", ".join(f"{item['kind']} line {item['line']}" for item in kept) + ".")
    return lines


# IP addresses (2.0.0-alpha.17). An address with its prefix length, if any, is one token: a redaction never
# leaves "/24" behind.
PERSONAL = "[redacted: personal data]"
LIST_NAMES = {"allow": "ip_allow", "redact": "ip_redact"}
# A full stop after the token ends the sentence; only a dot before a digit or letter continues it.
_IPV4 = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:/\d{1,2})?"
                   r"(?!\d|\.\d)")
_HEX = r"[0-9a-fA-F]{1,4}"
_IPV6 = re.compile(rf"(?<![\w:.])(?:{_HEX}(?::{_HEX}){{7}}|(?:{_HEX}(?::{_HEX}){{0,6}})?::(?:{_HEX}(?::{_HEX}){{0,6}})?)"
                   r"(?:/\d{1,3})?(?![\w:]|\.\w)")
# Never flagged, like loopback: the documentation ranges (RFC 5737, RFC 3849).
_DOCUMENTATION = tuple(ipaddress.ip_network(net) for net in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32"))
# Kept quietly, never "check these": private ranges (RFC 1918), shared address space (RFC 6598), unique-local IPv6.
# A range answer for an address in one of these takes the whole block.
PRIVATE_BLOCKS = tuple(ipaddress.ip_network(net) for net in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fc00::/7"))
_BLOCK_WORDS = {"100.64.0.0/10": "the shared address block", "fc00::/7": "the unique-local block"}


@dataclass(frozen=True)
class IpLists:
    """The project's lists as networks; a single address is a /32 or /128."""

    allow: tuple = ()
    redact: tuple = ()


def parse_entry(value: object):
    """An address or a range in network form as a network, else None."""
    if not isinstance(value, str) or not value or value != value.strip():
        return None
    try:
        if "/" in value:
            return ipaddress.ip_network(value, strict=True)
        return ipaddress.ip_network(ipaddress.ip_address(value))
    except ValueError:
        return None


def entry_text(network) -> str:
    """How an entry is stored: an address alone (IPv6 compressed, lower case), a range in its network form."""
    if network.prefixlen == network.max_prefixlen:
        return str(network.network_address)
    return str(network)


def _on(ip, networks) -> bool:
    return any(ip.version == net.version and ip in net for net in networks)


def address_of(token: str):
    """The address of a token such as ``8.8.4.0/24``, or None when it is not one."""
    try:
        return ipaddress.ip_address(token.partition("/")[0])
    except ValueError:
        return None


def verdict(ip, lists: IpLists) -> str:
    """``never`` (points at no one, or allowed), ``redact`` (on the redact list), ``private`` or ``public``."""
    if (ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast or ip.is_reserved
            or _on(ip, _DOCUMENTATION) or _on(ip, lists.allow)):
        return "never"
    if _on(ip, lists.redact):
        return "redact"
    if _on(ip, PRIVATE_BLOCKS) or not ip.is_global:
        return "private"
    return "public"


def _ipv6_shaped(value: str) -> bool:
    """Two groups or more and four hex digits or more: `fd7a:115c:a1e0::1` is an address, `A::B` is code."""
    groups = [part for part in value.partition("/")[0].split(":") if part]
    return len(groups) >= 2 and sum(len(part) for part in groups) >= 4


# A four-part version number is not an address (2.0.0-alpha.19): the value of an attribute, element or key whose
# name holds "version" (Version="1.2.3.4", <AssemblyVersion>1.2.3.4<, "version": "1.2.3.4",
# AssemblyVersion("1.2.3.4")), or one after "version" or "v" and a space or =. Read on the same line, just before.
_VERSION_BEFORE = re.compile(
    r"(?i)(?:version[\w.:-]*[\"']?\s*(?:[:=]|\()\s*[\"']?|<[\w.:-]*version[\w.:-]*(?:\s[^<>]*)?>\s*"
    r"|(?<![\w.-])(?:version|v)[ =])$")


def _is_version(text: str, start: int) -> bool:
    line_start = text.rfind("\n", 0, start) + 1
    return bool(_VERSION_BEFORE.search(text[max(line_start, start - 120):start]))


def address_finds(text: str, lists: IpLists) -> list[dict]:
    """Every address in ``text``, in order: start, end, token (prefix included), address, verdict and line. A
    version number in an address's shape is not one (2.0.0-alpha.19)."""
    found = []
    for pattern in (_IPV4, _IPV6):
        for match in pattern.finditer(text):
            token = match.group(0)
            if pattern is _IPV6 and not _ipv6_shaped(token):
                continue
            if pattern is _IPV4 and "/" not in token and _is_version(text, match.start()):
                continue
            ip = address_of(token)
            if ip is None:
                continue
            found.append({"start": match.start(), "end": match.end(), "token": token, "address": str(ip),
                          "verdict": verdict(ip, lists), "line": text.count("\n", 0, match.start()) + 1})
    return sorted(found, key=lambda item: item["start"])


def check_addresses(text: str, lists: IpLists) -> list[dict]:
    """The public addresses on neither list: kept, and shown as "check these"."""
    return [item for item in address_finds(text, lists) if item["verdict"] == "public"]


def redact_addresses(text: str, lists: IpLists, also: frozenset | set = frozenset()) -> tuple[str, int]:
    """Each address on the redact list, or named in ``also`` (addresses answered redact in this run), replaced
    whole by ``[redacted: personal data]``. Returns the text and the number of tokens replaced."""
    spans = [item for item in address_finds(text, lists)
             if item["verdict"] == "redact" or (item["verdict"] != "never" and item["address"] in also)]
    for item in reversed(spans):
        text = text[:item["start"]] + PERSONAL + text[item["end"]:]
    return text, len(spans)


def range_for(address: str) -> tuple[str, str]:
    """The range a range answer stores, and the rule: the whole private block, else the surrounding /24 or /64."""
    ip = ipaddress.ip_address(address)
    for block in PRIVATE_BLOCKS:
        if ip.version == block.version and ip in block:
            return str(block), _BLOCK_WORDS.get(str(block), "the private block")
    size = 24 if ip.version == 4 else 64
    return str(ipaddress.ip_network(f"{ip}/{size}", strict=False)), f"the surrounding /{size}"
