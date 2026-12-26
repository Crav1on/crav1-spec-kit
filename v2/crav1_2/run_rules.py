"""How the kit's engine runs on every host (C005, 2.0.0-alpha.50).

One place for the call rules that the skills and the always-on rule state, and that the engine applies to itself:

- The interpreter order: ``python`` on Windows, ``python3`` elsewhere, then the other name, then ``py -3``. The Windows
  Store alias message (``Python was not found``) means not found, so the next name is tried. ``finder`` gives the
  silent finder snippet for bash and PowerShell; it prints only the interpreter it found.
- UTF-8 everywhere: ``PYTHONUTF8=1`` and ``-X utf8``. A child Python the engine starts is ``sys.executable`` (the same
  interpreter for every script in a run) with ``-X utf8`` and ``PYTHONUTF8=1`` (``python_call``, ``child_env``).
- ``MSYS_NO_PATHCONV=1`` on every git call, so a ``rev:path`` argument (``git show HEAD:<path>``) is not rewritten
  into a Windows path by Git Bash (``git_env``).
- The host temp directory (``tempfile``), never ``/tmp`` spelled as a portable path.
- Long text output is capped at ``OUTPUT_CAP`` lines and says how to see the rest: ``get <field>`` prints one field
  of the answer in full, so nothing needs a pipe (``take_get``, ``field``, ``cap_text``).
"""

from __future__ import annotations

import json
import os
import re
import sys

INTERPRETERS = {
    "windows": ("python", "py -3", "python3"),
    "other": ("python3", "python", "py -3"),
}
STORE_ALIAS = "Python was not found"
UTF8_ENV = {"PYTHONUTF8": "1"}
GIT_ENV = {"MSYS_NO_PATHCONV": "1"}
OUTPUT_CAP = 300
GET_WORD = "get"
_FIELD = re.compile(r"^[A-Za-z_][\w-]*(?:\.[\w-]+)*$")

FINDER = {
    "bash": ("for py in python3 python 'py -3'; do\n"
             "  if $py -X utf8 -c 'import sys' >/dev/null 2>&1; then echo \"$py\"; break; fi\n"
             "done"),
    "powershell": ("foreach ($py in @('python', 'py -3', 'python3')) {\n"
                   "  $exe, $rest = $py -split ' '\n"
                   "  $out = & $exe @rest -X utf8 -c 'import sys' 2>&1\n"
                   "  if ($LASTEXITCODE -eq 0 -and \"$out\" -notmatch 'Python was not found') { $py; break }\n"
                   "}"),
}


def interpreters(platform: str | None = None) -> tuple[str, ...]:
    """The interpreter names to try, in order, for this platform (``sys.platform`` when none is given)."""
    name = platform if platform is not None else sys.platform
    return INTERPRETERS["windows" if str(name).lower().startswith(("win", "cygwin", "msys")) else "other"]


def not_found(output: str, returncode: int) -> bool:
    """True when a try of one interpreter means "not found": it failed, or Windows printed the Store alias message."""
    return returncode != 0 or STORE_ALIAS.lower() in str(output or "").lower()


def finder(shell: str) -> str:
    """The silent finder snippet for ``bash`` or ``powershell``: it prints only the first interpreter that runs."""
    return FINDER[shell]


def child_env(base: dict | None = None) -> dict:
    """The environment of a child Python the engine starts: UTF-8 on, whatever the host set."""
    return {**(os.environ if base is None else base), **UTF8_ENV}


def python_call(*args: str) -> list[str]:
    """A child Python call: the same interpreter as this run, with ``-X utf8``."""
    return [sys.executable, "-X", "utf8", *args]


def git_env(base: dict | None = None) -> dict:
    """The environment of a git call: Git Bash path conversion off, so ``rev:path`` arguments stay as written."""
    return {**(os.environ if base is None else base), **GIT_ENV}


def take_get(argv: list[str]) -> tuple[str | None, list[str]]:
    """``... get <field> [repo <path>]``: the field to print alone, and the words without it."""
    words = list(argv)
    tail: list[str] = []
    if len(words) >= 2 and words[-2] == "repo":
        tail, words = words[-2:], words[:-2]
    if len(words) >= 3 and words[-2] == GET_WORD and _FIELD.match(words[-1]):
        return words[-1], words[:-2] + tail
    return None, list(argv)


def field(payload: dict, path: str) -> str:
    """One field of an answer, by dotted path: text as is, a list or an object as JSON, a missing field as nothing."""
    value: object = payload
    for part in path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return ""
    if isinstance(value, str):
        return value if value.endswith("\n") or not value else value + "\n"
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def cap_text(text: str, cap: int = OUTPUT_CAP) -> str:
    """Text longer than ``cap`` lines: the first ``cap`` lines and one line that says how to see the rest."""
    lines = str(text).splitlines()
    if len(lines) <= cap:
        return text
    more = len(lines) - cap
    return "\n".join(lines[:cap]) + (f"\n… {more} more line{'s' if more != 1 else ''} not shown. To see every line, "
                                     "run the same words with `get text` at the end.")
