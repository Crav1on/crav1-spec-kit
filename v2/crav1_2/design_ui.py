"""``design ui-design``: a trial word (2.0.0-alpha.40, A3 D6, decision 59). Does a spec need a UI, and which screens.

- ``design ui-design <slug> no``: the spec needs no UI. Nothing is written.
- ``design ui-design <slug> unclear``: not clear yet. Nothing is written; the talk goes on.
- ``design ui-design <slug> screens [yes]``: the screens described in chat, as JSON on stdin
  (``{"screens": [{"name": "...", "what": "...", "parts": ["..."]}]}``). Without yes it prints what it would store
  and writes nothing; with yes it writes one page per screen under the spec's ``ui/`` folder, and nothing else.

Sign-off and data modelling stay later (C064 to C066). No event is written: the pages are the record.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import design_views as dv
from crav1_2 import words as wt
from crav1_2.errors import EngineError

MAX_SCREENS = 20
NAME_MAX = 80
WHAT_MAX = 600
PART_MAX = 200
MAX_PARTS = 20


def word(repo: Path, args: list[str], payload: dict | None) -> str:
    from crav1_2.event_types import SLUG  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    words = list(args)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words = words[:-1]
    if len(words) != 2 or words[1] not in wt.UI_ANSWERS:
        raise EngineError("Refused: design ui-design takes the spec slug and one answer: "
                          f"{', '.join(wt.UI_ANSWERS)}, as in `design ui-design sample-spec no`.")
    slug, answer = words
    if not SLUG.fullmatch(slug):
        raise EngineError(f"Refused: {slug} is not a spec slug like feed-intake.")
    if not (repo / spec_rel(slug)).is_file():
        raise EngineError(f"Refused: there is no spec {spec_rel(slug)}. Nothing is written.")
    if answer == "no":
        if payload:
            raise EngineError("Refused: no takes no screens.")
        return f"No UI for {slug}: it needs no screens. Nothing is written.\n"
    if answer == "unclear":
        if payload:
            raise EngineError("Refused: unclear takes no screens.")
        return (f"Unclear whether {slug} needs a UI. Nothing is written; say no or describe its screens when it is "
                "clear.\n")
    pages = _pages(slug, _screens(payload))
    listed = "".join(f"- {rel}: {name}\n" for rel, name, _text in pages)
    if not yes:
        return (f"Would store {dv.plural(len(pages), 'screen')} for {slug}, one page each, under "
                f"{spec_rel(slug, 'ui')}/:\n{listed}Nothing is written until yes.\n\n"
                + wt.run_next("Say yes to store exactly these; the skill adds yes to the same words:", "design",
                              "ui-design", slug, "screens"))
    from crav1_2.paths import guarded_write  # noqa: PLC0415

    for rel, _name, text in pages:
        guarded_write(repo, rel, text.encode("utf-8"))
    return f"Stored {dv.plural(len(pages), 'screen')} for {slug}:\n{listed}Nothing else is written.\n"


def _line(value: object, where: str, cap: int) -> str:
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\x00" in value or len(value) > cap:
        raise EngineError(f"Refused: {where} must be one line of at most {cap} characters. Nothing is written.")
    return " ".join(value.split())


def _screens(payload: dict | None) -> list[dict]:
    if not isinstance(payload, dict) or set(payload) != {"screens"}:
        raise EngineError('Refused: screens reads {"screens": [{"name": "...", "what": "...", "parts": [...]}]} on '
                          "stdin. Nothing is written.")
    rows = payload["screens"]
    if not isinstance(rows, list) or not rows or len(rows) > MAX_SCREENS:
        raise EngineError(f"Refused: screens is a list of 1 to {MAX_SCREENS} screens. Nothing is written.")
    out, seen = [], set()
    for number, row in enumerate(rows, 1):
        at = f"screens[{number}]"
        if not isinstance(row, dict) or set(row) - {"name", "what", "parts"}:
            raise EngineError(f"Refused: {at} takes name, what and optional parts. Nothing is written.")
        name = _line(row.get("name"), f"{at}.name", NAME_MAX)
        what = _line(row.get("what"), f"{at}.what", WHAT_MAX)
        parts = row.get("parts") or []
        if not isinstance(parts, list) or len(parts) > MAX_PARTS:
            raise EngineError(f"Refused: {at}.parts is a list of at most {MAX_PARTS} lines. Nothing is written.")
        key = dv.slug(name)[:60].strip("-")  # the page name, so two screens never share a page
        if not key or key in seen:
            raise EngineError(f"Refused: {at}.name must be a new name with letters or digits. Nothing is written.")
        seen.add(key)
        out.append({"name": name, "what": what, "slug": key,
                    "parts": [_line(part, f"{at}.parts", PART_MAX) for part in parts]})
    return out


def _pages(slug: str, screens: list[dict]) -> list[tuple[str, str, str]]:
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    pages = []
    for screen in screens:
        lines = [f"# Screen: {screen['name']}", "", screen["what"]]
        if screen["parts"]:
            lines += ["", "## Parts", "", *[f"- {part}" for part in screen["parts"]]]
        lines += ["", "Described in the design session (ui-design, a trial word)."]
        pages.append((spec_rel(slug, f"ui/{screen['slug']}.md"), screen["name"],
                      "\n".join(lines) + "\n"))
    return pages
