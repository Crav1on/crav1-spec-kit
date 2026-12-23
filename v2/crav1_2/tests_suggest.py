"""``verify suggest``: test suggestions, kept or dismissed (2.0.0-alpha.38; C049, A2 D10, A7 D9).

One engine serves the verify word ``suggest-tests``, the spec word ``add-scenarios`` and the walk word
``make-plan`` alike: a fresh worker proposes the tests a spec still needs, and the user keeps or dismisses each one.
Each choice is one ``suggestion.recorded`` (``state`` kept or dismissed; ``slice``; ``where`` names the scenario, the
spec item or the file it is about). The latest record of a suggestion wins, so ``bring-back`` records a dismissed one
again kept, and a dismissed suggestion is never offered again unless it is brought back.

- ``verify suggest <slug> [all]`` (read-only): the kept suggestions of the slice; ``all`` adds the dismissed ones.
- ``verify suggest <slug> keep "<text>" [where "<where>"] [yes]``: a new suggestion, kept.
- ``verify suggest <slug> dismiss "<text>" [where "<where>"] [yes]``: a new suggestion, dismissed so it is not
  offered again.
- ``verify suggest <slug> dismiss <SG-xxxx> [yes]`` and ``verify suggest <slug> bring-back <SG-xxxx> [yes]``.

``kept`` and ``dismissed`` are the shared reads: ``scenarios <slug>`` lists the kept ones beside the scenarios, and
``plan missed`` lists them as points before tasks are cut. Without ``yes`` a write word prints what it would do and
writes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import ids
from crav1_2 import view_model as vm
from crav1_2.claims import run_next
from crav1_2.errors import EngineError

WORDS = ("keep", "dismiss", "bring-back")
USAGE = ('verify suggest <slug> [all] | verify suggest <slug> keep|dismiss "<text>" [where "<where>"] | '
         "verify suggest <slug> dismiss|bring-back <SG-xxxx>; the writes take yes at the end")
_HANDLE = re.compile(r"^SG-[0-9A-HJKMNP-TV-Z]{4}$")
TEXT_MAX = 300


def _event(data: dict) -> dict:
    from crav1_2.ship_git import event  # noqa: PLC0415

    return event("suggestion.recorded", data)


def for_slice(state: dict, slice_id: str | None) -> list[dict]:
    """Every suggestion of the slice, oldest first."""
    rows = [rec for rec in (state.get("suggestions") or {}).values() if rec.get("slice") == slice_id]
    return sorted(rows, key=lambda rec: (rec.get("position", 0), rec["suggestion"]))


def kept(state: dict, slug: str) -> list[dict]:
    """The kept suggestions of a spec: the shared read for suggest-tests, add-scenarios and make-plan."""
    rec = vm.slices_by_slug(state).get(slug)
    return [row for row in for_slice(state, rec["slice"] if rec else None) if row["state"] == "kept"] if rec else []


def dismissed(state: dict, slug: str) -> list[dict]:
    rec = vm.slices_by_slug(state).get(slug)
    return [row for row in for_slice(state, rec["slice"] if rec else None) if row["state"] == "dismissed"] if rec else []


def line(rec: dict) -> str:
    return f"{ids.handle(rec['suggestion'])} {rec['text']}" + (f" ({rec['where']})" if rec.get("where") else "")


def points(state: dict, slug: str) -> list[str]:
    """The kept suggestions as plan points (make-plan's what-have-I-missed)."""
    return [f"Suggested test {line(rec)}" for rec in kept(state, slug)]


def _find(state: dict, slice_id: str, word: str) -> dict:
    text = word.upper()
    if not _HANDLE.fullmatch(text) and not ids.is_id(word, "suggestion"):
        raise EngineError(f"Refused: {word} is not a suggestion handle like SG-1JA6.")
    hits = [rec for sid, rec in (state.get("suggestions") or {}).items()
            if (sid == word or ids.handle(sid) == text) and rec.get("slice") == slice_id]
    if len(hits) != 1:
        raise EngineError(f"Refused: the spec has {'no' if not hits else len(hits)} suggestion {word}.")
    return hits[0]


def _take(words: list[str], key: str) -> str | None:
    if key not in words:
        return None
    at = words.index(key)
    if at + 1 >= len(words):
        raise EngineError(f"Refused: {key} takes a value in quotes.")
    value = " ".join(words[at + 1].split())
    del words[at:at + 2]
    return value


def suggest_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    if not rest:
        raise EngineError(f"Refused: {USAGE}.")
    slug, words = rest[0], list(rest[1:])
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no record yet, so it has no suggestions.")
    slice_id = slice_rec["slice"]
    if not words or words == ["all"]:
        if yes:
            raise EngineError("Refused: verify suggest only reads here; it takes no yes.")
        shown = for_slice(state, slice_id) if words else kept(state, slug)
        lines = [f"Suggestions for {slug}: {len(kept(state, slug))} kept, {len(dismissed(state, slug))} dismissed."]
        lines += [f"- {rec['state']}: {line(rec)}" for rec in shown]
        return {"wrote": False, "slug": slug, "kept": [line(rec) for rec in kept(state, slug)],
                "dismissed": [line(rec) for rec in dismissed(state, slug)], "text": "\n".join(lines) + "\n",
                "ending": run_next([("Keep or dismiss the next one the worker suggests:",
                                     f"verify suggest {slug} keep|dismiss \"<the test>\"")])}
    word = words.pop(0)
    if word not in WORDS:
        raise EngineError(f"Refused: verify suggest takes {', '.join(WORDS)}. Words: {USAGE}.")
    where = _take(words, "where")
    if len(words) != 1:
        raise EngineError(f"Refused: {USAGE}.")
    target = words[0]
    if word == "bring-back" or (word == "dismiss" and (_HANDLE.fullmatch(target.upper())
                                                       or ids.is_id(target, "suggestion"))):
        if where:
            raise EngineError("Refused: where goes with a new suggestion, not a handle.")
        rec = _find(state, slice_id, target)
        state_word = "kept" if word == "bring-back" else "dismissed"
        if rec["state"] == state_word:
            raise EngineError(f"Refused: {ids.handle(rec['suggestion'])} is already {state_word}.")
        data = {key: rec[key] for key in ("suggestion", "text", "slice", "where") if rec.get(key)}
        data["state"] = state_word
    else:
        text = " ".join(target.split())
        if not text or len(text) > TEXT_MAX:
            raise EngineError(f"Refused: say the test in one line of at most {TEXT_MAX} characters, in quotes.")
        same = [rec for rec in for_slice(state, slice_id) if rec["text"].casefold() == text.casefold()]
        if same:
            raise EngineError(f"Refused: {slug} already has this suggestion: {line(same[0])}, {same[0]['state']}. "
                              + ("Bring it back: `verify suggest " + f"{slug} bring-back "
                                 f"{ids.handle(same[0]['suggestion'])}`." if same[0]["state"] == "dismissed" else ""))
        data = {"suggestion": ids.new_id("suggestion"), "text": text, "state": "kept" if word == "keep" else
                "dismissed", "slice": slice_id}
        if where:
            data["where"] = where
    handle = ids.handle(data["suggestion"])
    what = {"keep": "keep", "dismiss": "dismiss", "bring-back": "bring back"}[word]
    told = f"{what} {handle} {data['text']}"
    if not yes:
        return {"wrote": False, "slug": slug, "suggestion": data["suggestion"], "state": data["state"],
                "text": f"Would {told}. Appends suggestion.recorded ({data['state']}). Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"verify suggest {slug} {word} " + (handle if word == "bring-back" or
                                                                         target.upper() == handle else '"..."'))])}
    append_events(project, [_event(data)])
    return {"wrote": True, "slug": slug, "suggestion": data["suggestion"], "state": data["state"],
            "appended": ["suggestion.recorded"], "text": f"Did {told}. Appended suggestion.recorded.\n",
            "ending": run_next([("See the kept suggestions:", f"verify suggest {slug}")])}


__all__ = ["suggest_word", "kept", "dismissed", "points", "for_slice"]
