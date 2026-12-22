"""``nominate``: items nominated for the fix queue, as events (2.0.0-alpha.37; A6 D2, D10, C103).

A nomination is one thing that should be fixed but is not a task yet: a bug, a change, a review finding, a pull
request thread or a small fix. It is a ``nomination.recorded`` event; the latest record of a nomination wins, so
``build cause`` records the confirmed cause and the fix picked on the same nomination. ``fix-item`` takes the
open ones, oldest first, after the failed and unverified tasks.

- ``nominate list [<slug>]`` (read-only): the open nominations, oldest first, and how many are closed.
- ``nominate add <kind> "<text>" [spec <slug>] [ref "<ref>"] [yes]``: one ``nomination.recorded``. The kinds are
  bug, change, finding, thread and small-fix; ``ref`` names a finding handle, a pull request and thread, a commit
  or a note. A bug goes to the root-cause page first (``build cause``).
- ``nominate dismiss <NM-xxxx> [into <NM-yyyy>] [yes]``: one ``nomination.closed``, how dismissed or (with
  ``into``) merged-into. It is the only user word that closes a nomination. How ``fixed`` is written only by the
  shared close-check of 2.0.0-alpha.38 (owner decision 2026-12-21 point 6), once verified and merged are both true.

Every write word takes ``yes`` at the end; without it, it prints what it would do and writes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import ids
from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.event_types import CLOSE_CHECK_ONLY, NOMINATION_KINDS

WORDS = ("list", "add", "dismiss")
USAGE = ('nominate list [<slug>] | nominate add <kind> "<text>" [spec <slug>] [ref "<ref>"] [yes] | '
         "nominate dismiss <NM-xxxx> [into <NM-yyyy>] [yes]")
_HANDLE = re.compile(r"^NM-[0-9A-HJKMNP-TV-Z]{4}$")
TEXT_CUT = 120
CLOSE_CHECK = "the shared close-check (2.0.0-alpha.38)"


def _state(project: Path) -> dict:
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415

    require_init(project)
    return show_state(project)


def event(kind: str, data: dict) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def cut(text: str, size: int = TEXT_CUT) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


# Reading ---------------------------------------------------------------------------------------------------------


def open_nominations(state: dict, slice_id: str | None = None) -> list[dict]:
    """The open nominations, oldest first (by when each was first nominated); of one slice when given."""
    rows = [rec for rec in (state.get("nominations") or {}).values()
            if not rec.get("missing") and not rec.get("closed")
            and (slice_id is None or rec.get("slice") == slice_id)]
    return sorted(rows, key=lambda rec: (rec.get("position", 0), rec["nomination"]))


def spec_ref(slug: str, rest: str) -> str:
    """The ref of a nomination for a spec that has no slice record yet (a spec the import read): spec <slug>; ..."""
    return f"spec {slug}; {rest}"


def for_slug(state: dict, slug: str) -> list[dict]:
    """The open nominations of one spec, oldest first: its slice's, and those with no slice whose ref names it."""
    rec = vm.slices_by_slug(state).get(slug)
    slice_id = rec["slice"] if rec else None
    return [row for row in open_nominations(state)
            if (slice_id and row.get("slice") == slice_id)
            or (not row.get("slice") and str(row.get("ref") or "").startswith(f"spec {slug};"))]


def find(state: dict, word: str) -> dict:
    """One nomination by its id or its handle (NM-1JA6)."""
    found = state.get("nominations") or {}
    if ids.is_id(word, "nomination"):
        rec = found.get(word)
    else:
        text = (word or "").upper()
        if not _HANDLE.fullmatch(text):
            raise EngineError(f"Refused: {word} is not a nomination handle like NM-1JA6.")
        hits = [rec for nid, rec in found.items() if ids.handle(nid) == text and not rec.get("missing")]
        if len(hits) > 1:
            raise EngineError(f"Refused: {len(hits)} nominations share {text}. Name one by its id: "
                              + ", ".join(sorted(rec["nomination"] for rec in hits)) + ".")
        rec = hits[0] if hits else None
    if not rec or rec.get("missing"):
        raise EngineError(f"Refused: the log has no nomination {word}.")
    return rec


def slug_of(state: dict, slice_id: str | None) -> str | None:
    if not slice_id:
        return None
    return next((slug for slug, rec in vm.slices_by_slug(state).items() if rec["slice"] == slice_id), None)


def is_handle(word: str) -> bool:
    return bool(_HANDLE.fullmatch((word or "").upper())) or ids.is_id(word, "nomination")


def line(rec: dict) -> str:
    """One nomination in one line: handle, kind, text, and what is known about it."""
    extra = []
    if rec.get("ref"):
        extra.append(rec["ref"])
    if rec.get("cause"):
        extra.append(f"cause: {cut(rec['cause'], 80)}")
    elif rec.get("kind") == "bug":
        extra.append("cause not confirmed")
    if rec.get("fix"):
        extra.append(f"fix {rec['fix']}")
    tail = f" ({'; '.join(extra)})" if extra else ""
    return f"{ids.handle(rec['nomination'])} {rec['kind']}: {cut(rec['text'])}{tail}"


def ending_line(state: dict, slug: str | None = None) -> str:
    """The one nominations line for an ending ("2 items nominated: " and the build fix-item command), or ""."""
    count = len(for_slug(state, slug) if slug else open_nominations(state))
    if not count:
        return ""
    return f"{count} item{'s' if count != 1 else ''} nominated: `{wt.command('build', 'fix-item', *([slug] if slug else []))}`\n"


def with_line(ending: str, state: dict, slug: str | None) -> str:
    """The ending with the nominations line added once at its end (decision 11: Run next stays first)."""
    from crav1_2.ending import _check  # noqa: PLC0415

    extra = ending_line(state, slug)
    if not extra or " nominated: `" in ending:
        return ending
    out = ending + extra
    _check(out)
    return out


# Writing ---------------------------------------------------------------------------------------------------------


def record(data: dict) -> dict:
    """One ``nomination.recorded`` event; a new nomination gets its id here."""
    data = {"nomination": data.get("nomination") or ids.new_id("nomination"), **data}
    if data["kind"] not in NOMINATION_KINDS:
        raise EngineError(f"Refused: a nomination is one of: {', '.join(NOMINATION_KINDS)}.")
    return event("nomination.recorded", data)


def again(rec: dict, **changes: str) -> dict:
    """The same nomination recorded again with the changed fields (the latest record wins)."""
    keep = ("nomination", "kind", "text", "slice", "ref", "fix", "cause", "evidence", "test")
    data = {key: rec[key] for key in keep if rec.get(key)}
    data.update({key: value for key, value in changes.items() if value})
    return record(data)


def close(nomination: str, how: str, into: str | None = None) -> dict:
    """One ``nomination.closed`` from a user word. How fixed is refused: only the close-check writes it."""
    if how in CLOSE_CHECK_ONLY:
        raise EngineError(f"Refused: a nomination is closed as {how} only by {CLOSE_CHECK}, once it is both verified "
                          "and merged. No user word writes it.")
    data = {"nomination": nomination, "how": how}
    if into:
        data["into"] = into
    return event("nomination.closed", data)


# Words -----------------------------------------------------------------------------------------------------------


def _take(words: list[str], key: str) -> str | None:
    if key not in words:
        return None
    at = words.index(key)
    if at + 1 >= len(words) or words.count(key) > 1:
        raise EngineError(f"Refused: say {key} once, with its value. Words: {USAGE}.")
    value = " ".join(words[at + 1].split())
    del words[at:at + 2]
    if not value:
        raise EngineError(f"Refused: {key} needs a value.")
    return value


def nominate_word(project: Path, args: list[str]) -> dict:
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    words, _name = sg.take_repo(list(args))
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: nominate takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = words[0], words[1:]
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        if word == "list":
            raise EngineError("Refused: nominate list only reads; it takes no yes.")
        rest = rest[:-1]
    if word == "list":
        return list_word(project, rest)
    if word == "add":
        return add_word(project, rest, yes)
    return dismiss_word(project, rest, yes)


def list_word(project: Path, rest: list[str]) -> dict:
    if len(rest) > 1:
        raise EngineError("Refused: nominate list takes an optional spec slug.")
    state = _state(project)
    slug = rest[0] if rest else None
    rows = for_slug(state, slug) if slug else open_nominations(state)
    slice_id = (vm.slices_by_slug(state).get(slug) or {}).get("slice") if slug else None
    closed = [rec for rec in (state.get("nominations") or {}).values() if rec.get("closed") and not rec.get("missing")
              and (slug is None or (slice_id and rec.get("slice") == slice_id))]
    lines = [f"Nominated, oldest first ({len(rows)} open):"] if rows else ["Nothing is nominated."]
    lines += [f"- {line(rec)}" for rec in rows]
    if closed:
        lines.append(f"Closed: {len(closed)}.")
    ending = "Run next: nothing needed now.\n"
    if rows:
        ending = wt.run_next("Take them one at a time, one fresh worker per item:", "build", "fix-item",
                             *([slug] if slug else []))
    return {"wrote": False, "nominations": [rec["nomination"] for rec in rows], "text": "\n".join(lines) + "\n",
            "ending": ending}


def add_word(project: Path, rest: list[str], yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    words = list(rest)
    slug = _take(words, "spec")
    ref = _take(words, "ref")
    if len(words) != 2 or words[0] not in NOMINATION_KINDS:
        raise EngineError(f"Refused: nominate add takes the kind ({', '.join(NOMINATION_KINDS)}), then the item in "
                          f"quotes. Words: {USAGE}.")
    kind, text = words[0], " ".join(words[1].split())
    if not text:
        raise EngineError("Refused: say what to fix, in quotes.")
    state = _state(project)
    data = {"kind": kind, "text": text}
    if slug:
        rec = vm.slices_by_slug(state).get(slug)
        if rec is None:
            raise EngineError(f"Refused: {slug} has no record yet. Start it first: "
                              f"`{wt.command('spec', 'new-spec', slug)}`.")
        data["slice"] = rec["slice"]
    if ref:
        data["ref"] = ref
    new = record(data)
    handle = ids.handle(new["data"]["nomination"])
    what = f"{kind}: {cut(text)}" + (f" ({ref})" if ref else "") + (f" for {slug}" if slug else "")
    if not yes:
        return {"wrote": False, "text": f"Would nominate {what}. Would append nomination.recorded. Wrote nothing.\n",
                "ending": _say_yes(["add", kind, f'"{text}"'] + ([f"spec {slug}"] if slug else [])
                                   + ([f'ref "{ref}"'] if ref else []))}
    append_events(project, [new])
    state = _state(project)
    if kind == "bug":
        ending = _cause_next(slug, handle)
    else:
        ending = wt.run_next("Take it from the fix queue, one fresh worker per item:", "build", "fix-item",
                             *([slug] if slug else []))
    return {"wrote": True, "nomination": new["data"]["nomination"], "handle": handle,
            "appended": ["nomination.recorded"], "text": f"Nominated {handle} {what}.\n",
            "ending": with_line(ending, state, slug)}


def _cause_next(slug: str | None, handle: str) -> str:
    from crav1_2.claims import run_next  # noqa: PLC0415

    return run_next([("A bug is fixed only after its cause is confirmed (the root-cause page):",
                      f"build cause {slug or '<slug>'} {handle} evidence \"<how it was reproduced or cited>\" "
                      f"cause \"<the cause in one line>\"")])


def _say_yes(words: list[str]) -> str:
    from crav1_2.claims import run_next  # noqa: PLC0415

    return run_next([("Say yes to write it; the skill adds yes to the same words:",
                      "nominate " + " ".join(words) + " yes")])


def dismiss_word(project: Path, rest: list[str], yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    words = list(rest)
    if any(word in CLOSE_CHECK_ONLY for word in words):
        close(words[0], "fixed")  # refuses: how fixed belongs to the close-check
    into_word = _take(words, "into")
    if len(words) != 1:
        raise EngineError(f"Refused: nominate dismiss takes one nomination, then optional into <NM-xxxx>. "
                          f"Words: {USAGE}.")
    state = _state(project)
    rec = find(state, words[0])
    handle = ids.handle(rec["nomination"])
    if rec.get("closed"):
        raise EngineError(f"Refused: {handle} is already closed ({rec['closed']['how']}).")
    into = None
    if into_word:
        target = find(state, into_word)
        if target["nomination"] == rec["nomination"]:
            raise EngineError("Refused: a nomination is not merged into itself.")
        if target.get("closed"):
            raise EngineError(f"Refused: {ids.handle(target['nomination'])} is closed; merge into an open one.")
        into = target["nomination"]
    how = "merged-into" if into else "dismissed"
    closing = close(rec["nomination"], how, into)
    what = f"close {handle} {rec['kind']}: {cut(rec['text'])} as {how}" + (f" {ids.handle(into)}" if into else "")
    if not yes:
        return {"wrote": False, "text": f"Would {what}. Would append nomination.closed. Wrote nothing.\n",
                "ending": _say_yes(["dismiss", handle] + ([f"into {ids.handle(into)}"] if into else []))}
    append_events(project, [closing])
    slug = slug_of(_state(project), rec.get("slice"))
    return {"wrote": True, "nomination": rec["nomination"], "how": how, "appended": ["nomination.closed"],
            "text": f"Closed {handle} as {how}" + (f" {ids.handle(into)}" if into else "") + ".\n",
            "ending": with_line("Run next: nothing needed now.\n", _state(project), slug)}
