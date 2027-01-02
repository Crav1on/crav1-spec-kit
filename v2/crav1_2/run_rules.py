"""How a kit script runs the same way on every host (C005): the engine run rules.

The full text is ``docs/running-scripts.md`` beside the engine, which the help skill's ``ask-kit`` word quotes with its
file and line. This module holds the parts the engine itself applies:

- the interpreter order: on Windows ``python``, then ``py -3``, then ``python3``; elsewhere ``python3``, then
  ``python``, then ``py -3``; the Windows Store alias message ``Python was not found`` means not found (``order``,
  ``not_found``, ``pick``);
- UTF-8 for every script the engine starts, with the same interpreter as the engine (``script_command``,
  ``script_env``);
- the silent finders for bash and PowerShell (``BASH_FINDER``, ``POWERSHELL_FINDER``);
- the host temp directory, never a fixed ``/tmp`` (``temp_dir``);
- ``MSYS_NO_PATHCONV=1`` for a ``rev:path`` argument on Git Bash (``git_env``);
- one field of the output, so nothing is piped (``get_field``, ``get_line``);
- long output cut at ``CAP_LINES`` lines, with the words that show the rest (``cap``).
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Callable

WINDOWS_ORDER = ("python", "py -3", "python3")
OTHER_ORDER = ("python3", "python", "py -3")
# What the Windows Store alias prints instead of running Python: that command is not found.
STORE_ALIAS = "Python was not found"
UTF8_FLAG = ("-X", "utf8")
UTF8_ENV = {"PYTHONUTF8": "1"}
NO_PATH_CONVERSION = {"MSYS_NO_PATHCONV": "1"}
# Plain output longer than this is cut; `--get text` prints the whole text (C005).
CAP_LINES = 400
GET_OPTION = "--get"


def is_windows(os_name: str | None = None) -> bool:
    """Windows, from ``os.name`` (``nt``) unless given."""
    return (os_name if os_name is not None else os.name) == "nt"


def order(os_name: str | None = None) -> tuple[str, ...]:
    """The interpreters to try, in order: ``python`` first on Windows, ``python3`` first elsewhere."""
    return WINDOWS_ORDER if is_windows(os_name) else OTHER_ORDER


def not_found(returncode: int | None, output: str) -> bool:
    """True when the command is missing: no process ran, or the Store alias printed its message."""
    return returncode is None or STORE_ALIAS in (output or "")


def pick(probe: Callable[[str], tuple[int | None, str]], os_name: str | None = None) -> str | None:
    """The first interpreter in ``order`` that runs: ``probe(candidate)`` gives its exit code (None when the command
    is missing) and its output. The Store alias message is not found: the next one is tried, and nothing stops."""
    for candidate in order(os_name):
        code, output = probe(candidate)
        if not_found(code, output) or code != 0:
            continue
        return candidate
    return None


def engine_call(interpreter: str) -> str:
    """The engine call with one interpreter: ``<interpreter> -X utf8 -m crav1_2``."""
    return f"{interpreter} {' '.join(UTF8_FLAG)} -m crav1_2"


def script_command(script: str | Path, *args: str) -> list[str]:
    """A Python script the engine starts: the same interpreter as the engine (one interpreter for every script in a
    run), with ``-X utf8``."""
    return [sys.executable, *UTF8_FLAG, str(script), *args]


def script_env(env: dict | None = None) -> dict:
    """The environment of a script the engine starts: ``PYTHONUTF8=1`` on top of ``env`` (this process's)."""
    return {**(os.environ if env is None else env), **UTF8_ENV}


def git_bash(env: dict | None = None) -> bool:
    """Git Bash (MSYS or MinGW): ``MSYSTEM`` is set there."""
    env = os.environ if env is None else env
    return bool(env.get("MSYSTEM"))


_REV_PATH = re.compile(r"^[^\s:\-][^\s]*:[^\s:]+$|^:\d:[^\s:]+$")


def rev_path(arg: str) -> bool:
    """A ``rev:path`` argument such as ``HEAD:crav1/specs/orders/spec.md`` or ``:2:spec.md`` (never a flag, a drive
    letter or a URL)."""
    return bool(_REV_PATH.match(arg)) and not re.match(r"^[A-Za-z]:[\\/]", arg) and "://" not in arg


def git_env(args: list[str], env: dict | None = None) -> dict | None:
    """The environment for a git call: on Git Bash, a ``rev:path`` argument gets ``MSYS_NO_PATHCONV=1`` so MSYS does
    not rewrite its path part into a Windows path. None when nothing changes (the call keeps this process's)."""
    base = os.environ if env is None else env
    if git_bash(base) and any(rev_path(arg) for arg in args):
        return {**base, **NO_PATH_CONVERSION}
    return None


def temp_dir() -> Path:
    """The host temp directory (``TMPDIR``, ``TEMP`` or the system's); never a fixed ``/tmp``, which is not the temp
    folder on Windows."""
    return Path(tempfile.gettempdir())


def take_get(argv: list[str]) -> tuple[str | None, list[str]]:
    """``--get <field>`` anywhere in the words: the field, and the words without it."""
    if GET_OPTION not in argv:
        return None, argv
    at = argv.index(GET_OPTION)
    if at + 1 >= len(argv) or argv[at + 1].startswith("-"):
        from crav1_2.errors import EngineError  # noqa: PLC0415

        raise EngineError("Refused: --get takes one field, as in `--get run_next` or `--get next.part`.")
    return argv[at + 1], argv[:at] + argv[at + 2:]


def _shown(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def get_field(payload: object, field: str) -> str | None:
    """One field of the JSON answer: a dotted path (a number picks a list item). Text prints as it is; a list or an
    object prints as JSON. None when the field is not there."""
    value = payload
    for part in field.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return None
    return _shown(value)


def _label(text: str) -> str:
    return re.sub(r"[\s_-]+", " ", text).strip().lower()


def get_line(text: str, field: str) -> str | None:
    """One field of plain text: the value of the first line labelled ``<field>:`` (case, spaces, a leading list dash,
    ``-`` and ``_`` do not count). A label with nothing after it, as in a ``Run next:`` block, takes the lines under
    it up to the next blank line; a label with a value takes the indented lines under it. None when no line has that
    label."""
    want = _label(field)
    lines = text.splitlines()
    for at, line in enumerate(lines):
        head, sep, rest = line.partition(":")
        if not sep or _label(head) != want:
            continue
        block = not rest.strip()
        out = [] if block else [rest.strip()]
        for below in lines[at + 1:]:
            if not below.strip() or (not block and not below.startswith((" ", "\t"))):
                break
            out.append(below.strip())
        return "\n".join(out)
    return None


def pick_output(field: str, payload: object | None, text: str) -> str:
    """``--get <field>``: from the JSON answer when it has the field, else from the plain text. Empty when missing."""
    found = get_field(payload, field) if payload is not None else None
    if found is None:
        found = get_line(text, field)
    return "" if found is None else found.rstrip("\n") + "\n"


def cap(text: str, words: str | None = None, most: int | None = None) -> str:
    """Plain output over ``most`` lines (``CAP_LINES``) keeps its first lines and its last one, and says how to see
    the rest: the same words with ``--get text``. Shorter output is unchanged."""
    most = CAP_LINES if most is None else most
    lines = text.rstrip("\n").split("\n")
    if len(lines) <= most:
        return text
    kept, last = lines[: most - 2], lines[-1]
    again = f"`{words} {GET_OPTION} text`" if words else f"the same words with `{GET_OPTION} text`"
    cut = len(lines) - len(kept) - 1
    return "\n".join([*kept, f"... {cut} more lines cut. To see all of it, run {again}.", last]) + "\n"


BASH_FINDER = """crav1_python() {
  local candidate out
  local -a candidates
  candidates=(python3 python "py -3")
  case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) candidates=(python "py -3" python3) ;;
  esac
  if [ "${OS:-}" = "Windows_NT" ]; then
    candidates=(python "py -3" python3)
  fi
  for candidate in "${candidates[@]}"; do
    out=$(eval "$candidate -c \\"import sys\\"" 2>&1) || continue
    case "$out" in
      *"Python was not found"*) continue ;;
    esac
    export PYTHONUTF8=1
    printf '%s\\n' "$candidate"
    return 0
  done
  return 1
}
"""

POWERSHELL_FINDER = """function Get-Crav1Python {
  $candidates = @("python3", "python", "py -3")
  if ($env:OS -eq "Windows_NT") { $candidates = @("python", "py -3", "python3") }
  foreach ($candidate in $candidates) {
    $parts = $candidate -split " ", 2
    $arg = @("-c", "import sys")
    if ($parts.Length -gt 1) { $arg = @($parts[1]) + $arg }
    try { $out = & $parts[0] @arg 2>&1 | Out-String } catch { continue }
    if ($out -match "Python was not found") { continue }
    if ($LASTEXITCODE -eq 0) { $env:PYTHONUTF8 = "1"; return $candidate }
  }
  return $null
}
"""


def host_lines(os_name: str | None = None) -> list[str]:
    """The run-rule lines for this host, as ``list-skills`` prints them."""
    first, *rest = order(os_name)
    return [f"On this host the interpreter is `{first}`; when it is missing, `{rest[0]}`, then `{rest[1]}`. "
            f"`{STORE_ALIAS}` from the Windows Store alias means not found: try the next one.",
            f"Set `PYTHONUTF8=1` and pass `-X utf8`, as in `{engine_call(first)} <words>`, and use that same "
            "interpreter for every kit script in the run.",
            "The silent finders for bash and PowerShell, the temp folder, Git Bash and `--get`: "
            "`docs/running-scripts.md` beside the engine."]
