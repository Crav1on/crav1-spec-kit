"""``build``: the build walk's engine words (2.0.0-alpha.23). ``build_word`` dispatches every sub-word.

- ``build handover check|show`` (``crav1_2.handover``), ``build stop`` and ``build split``
  (``crav1_2.build_units``): the handover and the units (decision N).

Every word takes ``repo <name>`` from ``sot/repos.json`` as the ship words do, and a write word takes ``yes`` at
the end; without it, it prints exactly what it would do and writes nothing. The read-only words never take yes.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ship_git as sg
from crav1_2.errors import EngineError

WORDS = ("handover", "stop", "split")
READ_ONLY = ("handover",)
USAGE = ("build handover check <path> | build handover show <slug> <T>...|branch <name> | "
         "build stop <slug> <T> reason <word> handover-file <path> | build split <slug> <T> into \"<label>\" "
         "\"<label>\"...; each takes [repo <name>], and the writes yes at the end")


def build_word(project: Path, args: list[str]) -> dict:
    words = list(args)
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: build takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = words[0], words[1:]
    rest, name = sg.take_repo(rest)
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        if word in READ_ONLY:
            raise EngineError(f"Refused: build {word} only reads; it takes no yes.")
        rest = rest[:-1]
    if word == "handover":
        from crav1_2.handover import handover_word  # noqa: PLC0415

        return handover_word(project, rest, name)
    from crav1_2 import build_units  # noqa: PLC0415

    return {"stop": build_units.stop_word, "split": build_units.split_word}[word](project, rest, name, yes)
