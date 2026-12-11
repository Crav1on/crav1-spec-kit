"""Secret redaction. Remove the secret value, keep the kind.

Names and other personal data stay as written. A project's sot/ does not anonymise.
There is no anonymise switch. A secret is never a choice.

One pattern set, shared by add-to-sot and the starter (2.0.0-alpha.14 adds
connection strings, SAS tokens, VPN config secrets, cloud and code-host token
shapes, signed JWTs and .env style assignments). Every find maps to one of
the four kinds in ``schema.REDACTION_KINDS``. A value is never printed.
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
    r"CONNECTION_STRING|CONN_STR|DSN|SAS)[A-Z0-9_]*\s*=\s*)(\S[^\n]*)$"
)
_ASSIGN = re.compile(r"(?i)\b(api[_-]?key|password|secret|token)\s*[:=]\s*\S+")
_DONE = "[redacted:"
_CONNECTION_KIND = {"sharedaccesssignature": "token", "privatekey": "private-key"}


def redact_text(text: str) -> tuple[str, list[str]]:
    kinds: list[str] = []

    def take(kind: str, replacement: str):
        def swap(_match: re.Match[str]) -> str:
            kinds.append(kind)
            return replacement

        return swap

    def keep_head(kind: str):
        def swap(match: re.Match[str]) -> str:
            if match.group(match.lastindex or 1).startswith(_DONE):
                return match.group(0)
            kinds.append(kind)
            return f"{match.group(1)}[redacted: {kind}]"

        return swap

    def connection(match: re.Match[str]) -> str:
        if match.group(3).strip('"').startswith(_DONE):
            return match.group(0)
        kind = _CONNECTION_KIND.get(match.group(1).lower(), "secret")
        kinds.append(kind)
        return f"{match.group(1)}{match.group(2)}[redacted: {kind}]"

    def block(match: re.Match[str]) -> str:
        kinds.append("private-key")
        return f"<{match.group(1)}>[redacted: private-key]</{match.group(1)}>"

    def url(match: re.Match[str]) -> str:
        kinds.append("secret")
        return f"{match.group(1)}[redacted: secret]@"

    def assign(match: re.Match[str]) -> str:
        raw = match.group(0)
        parts = re.split(r"([:=])", raw, maxsplit=1)
        if len(parts) == 3 and parts[2].strip().startswith(_DONE):
            return raw
        kinds.append("secret")
        if len(parts) == 3:
            return f"{parts[0]}{parts[1]}[redacted: secret]"
        return "[redacted: secret]"

    text = _PRIVATE_KEY.sub(take("private-key", "[redacted: private-key]"), text)
    text = _VPN_BLOCK.sub(block, text)
    text = _ACCESS_KEY.sub(take("access-key", "[redacted: access-key]"), text)
    text = _GOOGLE_KEY.sub(take("access-key", "[redacted: access-key]"), text)
    text = _BEARER.sub(take("token", "Bearer [redacted: token]"), text)
    text = _JWT.sub(take("token", "[redacted: token]"), text)
    text = _TOKENS.sub(take("token", "[redacted: token]"), text)
    text = _SAS.sub(keep_head("token"), text)
    text = _URL_CREDENTIAL.sub(url, text)
    text = _CONNECTION.sub(connection, text)
    text = _IPSEC_PSK.sub(keep_head("secret"), text)
    text = _ENV.sub(keep_head("secret"), text)
    text = _ASSIGN.sub(assign, text)
    return text, sorted(set(kinds))


def secret_kinds(text: str) -> list[str]:
    """The kinds of secret in ``text``, never the values."""
    return redact_text(text)[1]


def redact_bytes(data: bytes) -> tuple[bytes, list[str]]:
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        return data, []
    redacted, kinds = redact_text(text)
    if not kinds:
        return data, []
    return redacted.encode("utf-8"), kinds
