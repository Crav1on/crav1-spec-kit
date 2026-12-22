"""``env``: environments and release lines (2.0.0-alpha.30).

``env guard <name>...`` turns the 1.x production rules into one script. A name is split into whole-word tokens on
``-``, ``_``, ``.``, ``/`` and spaces, in lower case. ``prod``, ``production``, ``prd`` and ``live`` mark production;
a token only counts whole, so ``product-api`` is not production. Prod wins: a name that also says ``test`` (or any
other environment word) is production all the same. The word writes nothing.

Every data read of one environment goes through ``guarded_read``: a production name stops it before the read
starts. Only the names that listing commands return are ever read (C125); a production mark ends the reading of that
environment at its name.
"""

from __future__ import annotations

import re
from typing import Callable, TypeVar

from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError

PROD_TOKENS = ("prod", "production", "prd", "live")
_SPLIT = re.compile(r"[-_./\s]+")
T = TypeVar("T")


class ProductionStop(EngineError):
    """A data read was asked for an environment the guard marks production. Nothing was read."""


def tokens(name: str) -> list[str]:
    """The whole-word tokens of a name, in lower case: ``Sample-App_PROD.db`` gives sample, app, prod, db."""
    return [part for part in _SPLIT.split(str(name or "").strip().lower()) if part]


def production_token(name: str) -> str | None:
    """The token that marks the name production, or None. Prod wins over every other environment word."""
    return next((token for token in tokens(name) if token in PROD_TOKENS), None)


def is_production(name: str) -> bool:
    return production_token(name) is not None


def verdict(name: str) -> dict:
    """One name's guard verdict: its tokens, whether it is production, and why, in plain words."""
    hit = production_token(name)
    why = (f"the whole word `{hit}` marks production" if hit
           else "no whole word marks production (prod, production, prd, live)")
    return {"name": name, "tokens": tokens(name), "production": hit is not None, "why": why}


def guarded_read(name: str, read: Callable[[], T]) -> T:
    """The one door for a data read of one environment: a production name stops before ``read`` runs."""
    if is_production(name):
        raise ProductionStop(f"Refused: {name} is production ({verdict(name)['why']}). Nothing past its name was "
                             "read, and nothing will be: production data is never read.")
    return read()


def guard_word(args: list[str]) -> dict:
    """``env guard <name>...``: each name's verdict. Writes nothing."""
    if not args:
        raise EngineError("Refused: env guard takes one or more environment names, as in `env guard sample-app-prod`.")
    rows = [verdict(name) for name in args]
    lines = [f"- {row['name']}: {'production' if row['production'] else 'not production'} ({row['why']})."
             for row in rows]
    stopped = [row["name"] for row in rows if row["production"]]
    if stopped:
        lines.append(f"A data read stops before it starts for: {', '.join(stopped)}. Only their names are read.")
    ending = "Run next: nothing needed now.\n"
    check_ending(ending)
    return {"wrote": False, "names": rows, "production": stopped, "text": "\n".join(lines) + "\n", "ending": ending}


def env_word(project, args: list[str]) -> dict:
    """``env guard|read|map`` (2.0.0-alpha.30)."""
    if not args or args[0] not in WORDS:
        raise EngineError(f"Refused: env takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = args[0], args[1:]
    if word == "guard":
        return guard_word(rest)
    raise EngineError(f"Refused: env {word} is not built yet.")


WORDS = ("guard",)
USAGE = "env guard <name>..."
