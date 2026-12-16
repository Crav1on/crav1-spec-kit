"""The context floor (2.0.0-alpha.23, decision N): how much context one worker has, and tasks too big for it.

The engine has no setup profile; the floor is one generic setting read from the environment:
``CRAV1_CONTEXT_TOKENS``, a positive whole number of tokens usable by one worker. The runner sets it from its
setup profile, and a user running the walk in their own editor sets it for their own setup. It is not a
committed file: it depends on the model and the machine, not the project. Unset means no check.

``build next`` reads it:

- set: one line ``Context: <n> tokens usable.``; below ``CONTEXT_FLOOR_TOKENS`` the line says tasks must be
  smaller and names ``build split``;
- a value that is not a whole number of at least ``MIN_TOKENS`` is treated as unset, with one note;
- a task whose starting input (its label, the brief template and the ``build handover show`` text for it, in
  tokens as bytes divided by 4, rounded up) is more than ``INPUT_SHARE`` of the usable context waits as too big
  for this setup.

Read-only, like ``build next``. Nothing here compacts a worker's context: an overrun is ``build stop ...
overrun`` and ``build split``.
"""

from __future__ import annotations

import os

ENV = "CRAV1_CONTEXT_TOKENS"
CONTEXT_FLOOR_TOKENS = 32000
INPUT_SHARE = 0.25
MIN_TOKENS = 1000
BYTES_PER_TOKEN = 4


def _read() -> tuple[int | None, str | None]:
    """(the usable tokens or None, a note when the value was set but not usable)."""
    raw = os.environ.get(ENV)
    if raw is None or not raw.strip():
        return None, None
    text = raw.strip()
    if not text.isdigit() or int(text) < MIN_TOKENS:
        return None, (f"Context: {ENV}={text!r} is not a whole number of at least {MIN_TOKENS} tokens; "
                      "treated as unset.")
    return int(text), None


def usable_context() -> int | None:
    """The tokens one worker can use, or None when the setting is unset or not usable."""
    return _read()[0]


def note() -> str | None:
    """One line when the setting is there but not usable, else None."""
    return _read()[1]


def context_line(usable: int) -> str:
    if usable < CONTEXT_FLOOR_TOKENS:
        return (f"Context: {usable} tokens usable; below the floor of {CONTEXT_FLOOR_TOKENS}: tasks must be "
                "smaller. Split a task before building (`build split`).")
    return f"Context: {usable} tokens usable."


def tokens(text: str) -> int:
    """The estimate: UTF-8 bytes divided by 4, rounded up."""
    return -(-len(text.encode("utf-8")) // BYTES_PER_TOKEN)


def starting_input(label: str, template: str, handovers: str) -> int:
    """A worker's starting input in tokens: the task's label, the brief template and its handovers.

    The file-size estimate from the plan's "files likely touched" arrives with the plan step in a later alpha;
    until then the estimate is this text, plus the overruns the log records (``build next`` lists those itself).
    """
    return tokens(label) + tokens(template) + tokens(handovers)


def too_big(estimate: int, usable: int) -> bool:
    return estimate > usable * INPUT_SHARE


def too_big_why(estimate: int, usable: int) -> str:
    return (f"too big for this setup (its starting input is about {estimate} tokens, over a quarter of the "
            f"{usable} usable): split it")
