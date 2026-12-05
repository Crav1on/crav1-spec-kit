"""Model use per run: the four counts the 2026-12-01 audit proposes.

A coarse estimate, not a tokenizer: one token per four characters of the
UTF-8 text, rounded up. Good enough to compare commands and runs.

- ``script_result``: the engine's JSON result (this field left out).
- ``raw_files``: files the reply asks the model or an agent to read
  (``finder_files`` before 2.0.0-alpha.9), by their size on disk.
- ``echo``: text the skill tells the model to print as it is (``ending``,
  ``card_text``, and on a dry run ``cards`` and ``proposed_items``).
- ``judgment``: what the model wrote that is not an echo and that reached
  the engine: the finder JSON and the card words.
"""

from __future__ import annotations

import json
from pathlib import Path

ESTIMATE = "characters / 4, rounded up"
KEY = "model_use"


def tokens(text: str | None) -> int:
    return (len(text or "") + 3) // 4


def _dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _raw_files(result: dict) -> int:
    total = 0
    for path in (result.get("finder_files") or {}).values():
        try:
            total += tokens(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, TypeError):
            continue
    return total


def _echo(result: dict) -> int:
    count = tokens(result.get("ending") or "") + tokens(result.get("card_text") or "")
    if result.get("dry_run"):
        count += tokens(_dump(result.get("cards") or [])) + tokens(_dump(result.get("proposed_items") or []))
    return count


def judgment_of(answer: str | None, picks: list[int], payload: dict | None) -> int:
    """The model-written input of this call: the finder JSON, the card word, and any picks."""
    count = 0
    if isinstance(payload, dict) and "finder" in payload:
        count += tokens(_dump(payload["finder"]))
    count += tokens(" ".join([answer or "", *(str(pick) for pick in picks)]).strip())
    return count


def measured(result: dict, judgment: int | None = None) -> dict:
    """The result with ``model_use`` placed right after ``wrote``."""
    if judgment is None:
        judgment = (result.get(KEY) or {}).get("judgment", 0)
    body = {key: value for key, value in result.items() if key != KEY}
    use = {
        "script_result": tokens(_dump(body)),
        "raw_files": _raw_files(body),
        "echo": _echo(body),
        "judgment": judgment,
        "estimate": ESTIMATE,
    }
    out: dict = {}
    for key, value in body.items():
        out[key] = value
        if key == "wrote":
            out[KEY] = use
    if KEY not in out:
        out[KEY] = use
    return out
