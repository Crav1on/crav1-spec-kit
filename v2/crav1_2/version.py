"""Engine version recorded in a project's .crav1-2/engine.json."""

from __future__ import annotations

import re

ENGINE = "2.0.0-alpha.16"
SCHEMA = 1
MIN_1X = (1, 205, 0)

_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$")


def version_key(text: object) -> tuple | None:
    """The engine's version ordering, or None for text that is not a version.

    Semantic-versioning order: the three numbers first; a pre-release
    (``-alpha.10``) sorts before its release; pre-release parts compare one
    by one, numbers as numbers (alpha.10 is newer than alpha.9), a number
    before a word, and a shorter list first when the rest is equal.
    """
    if not isinstance(text, str):
        return None
    match = _VERSION.fullmatch(text.strip())
    if not match:
        return None
    core = tuple(int(part) for part in match.group(1, 2, 3))
    pre = match.group(4)
    if pre is None:
        return (core, 1, ())
    parts = tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in pre.split("."))
    return (core, 0, parts)
