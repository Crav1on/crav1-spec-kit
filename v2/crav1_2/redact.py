"""Secret redaction. Remove the secret value, keep the kind.

Names and other personal data stay as written. A project's sot/ does not anonymise.
There is no anonymise switch. A secret is never a choice.

One pattern set, shared by add-to-sot and the starter (2.0.0-alpha.14 adds
connection strings, SAS tokens, VPN config secrets, cloud and code-host token
shapes, signed JWTs and .env style assignments). Every find maps to one of
the four kinds in ``schema.REDACTION_KINDS``. A value is never printed.
2.0.0-alpha.17: a word such as ``token:`` is a secret only before something
that looks like a value, and ``secret_finds`` gives each find's kind and line.
"""

from __future__ import annotations

import re

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
    re.S,
)
# OpenVPN inline key blocks.
_VPN_BLOCK = re.compile(r"<(key|secret|tls-auth|tls-crypt|tls-crypt-v2)>.*?</\1>", re.S)
_ACCESS_KEY = re.compile(r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}\b")
_GOOGLE_KEY = re.compile(r"\bAIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])")
_BEARER = re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}")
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


def redact_bytes(data: bytes) -> tuple[bytes, list[str]]:
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        return data, []
    redacted, kinds = redact_text(text)
    if not kinds:
        return data, []
    return redacted.encode("utf-8"), kinds
