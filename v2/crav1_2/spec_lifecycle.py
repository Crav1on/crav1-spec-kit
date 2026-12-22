"""The spec lifecycle (2.0.0-alpha.32, A2 D9, C051, C052): active, parked or retired, from three events.

- ``slice.parked`` (``slice``, optional ``why``): the spec waits. Views list it last, the ready check answers
  "parked" with the resume word, and build, verify and link-notes refuse it with the resume word named.
- ``slice.resumed`` (``slice``): a parked spec is active again. A retired spec stays retired.
- ``slice.retired`` (``slice``, ``how`` of ``retired``, ``merged`` or ``converted``, optional ``into``: the slice
  it was merged into, required when merged; ``note``: the note it became, required when converted; ``why``).

A slice with no lifecycle event is active, so a log written before alpha.32 folds as it did. Nothing is deleted
and nothing moves: a retired spec keeps its folder and files where they are. Every reader asks ``is_active``.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import view_model as vm
from crav1_2.event_types import RETIRE_HOWS as HOWS  # noqa: F401  how a spec is retired (slice.retired how)

ACTIVE, PARKED, RETIRED = "active", "parked", "retired"
STATES = (ACTIVE, PARKED, RETIRED)
TYPES = ("slice.parked", "slice.resumed", "slice.retired")


def fold(state: dict, kind: str, data: dict, at: str, index: int) -> None:
    """Apply one lifecycle event to the slice record. An event for a slice the log has not made yet is kept on a
    ``missing`` record, as the other folds do, so a log merged out of order still folds the same."""
    rec = state["slices"].setdefault(data["slice"], {"slice": data["slice"], "missing": True})
    if kind == "slice.parked":
        if rec.get("state") == RETIRED:
            return
        rec["state"] = PARKED
        rec["parked"] = {"at": at, "position": index, **({"why": data["why"]} if data.get("why") else {})}
    elif kind == "slice.resumed":
        if rec.get("state") == PARKED:
            rec["state"] = ACTIVE
            rec["resumed"] = {"at": at, "position": index}
            rec.pop("parked", None)
    elif kind == "slice.retired":
        rec["state"] = RETIRED
        rec.pop("parked", None)
        rec["retired"] = {"how": data["how"], "at": at, "position": index,
                          **{key: data[key] for key in ("into", "note", "why") if data.get(key)}}


def check(data: dict, fail) -> None:
    """The cross-field rules of ``slice.retired``: merged names ``into``, converted names ``note``."""
    how = data.get("how")
    if how == "merged" and "into" not in data:
        fail("slice.retired how merged needs into: the slice it was merged into.")
    if how != "merged" and "into" in data:
        fail("into is for how merged only.")
    if how == "merged" and data.get("into") == data.get("slice"):
        fail("a spec is not merged into itself.")
    if how == "converted" and "note" not in data:
        fail("slice.retired how converted needs note: the note it became.")
    if how != "converted" and "note" in data:
        fail("note is for how converted only.")


def record(state: dict, slug: str) -> dict | None:
    """The slice record of ``slug``, or None when the log has no slice for it."""
    return vm.slices_by_slug(state).get(slug)


def state_of(state: dict, slug: str) -> str:
    """``active``, ``parked`` or ``retired``. A slug the log has no slice for is active: nothing parked it."""
    rec = record(state, slug)
    return (rec or {}).get("state") or ACTIVE


def is_active(state: dict, slug: str) -> bool:
    """The one helper every reader asks (2.0.0-alpha.32): False for a parked or a retired spec."""
    return state_of(state, slug) == ACTIVE


def merged_from(state: dict, slice_id: str) -> list[dict]:
    """The slices merged into ``slice_id``, oldest first."""
    found = [rec for rec in (state.get("slices") or {}).values()
             if (rec.get("retired") or {}).get("how") == "merged" and rec["retired"].get("into") == slice_id]
    return sorted(found, key=lambda rec: (rec["retired"].get("position", 0), rec["slice"]))


def slug_of(state: dict, slice_id: str) -> str | None:
    rec = (state.get("slices") or {}).get(slice_id) or {}
    return rec.get("slug")


def state_line(state: dict, slug: str) -> str | None:
    """One plain line for a spec that is not active, for the status page and the refusals; None when active."""
    rec = record(state, slug) or {}
    word = rec.get("state") or ACTIVE
    if word == PARKED:
        parked = rec.get("parked") or {}
        why = f": {parked['why']}" if parked.get("why") else ""
        return f"State: parked since {vm.day(parked.get('at'))}{why}"
    if word == RETIRED:
        retired = rec.get("retired") or {}
        how = retired.get("how")
        tail = ""
        if how == "merged":
            tail = f", merged into {slug_of(state, retired.get('into', '')) or retired.get('into')}"
        elif how == "converted":
            tail = f", converted into note {retired.get('note')}"
        why = f": {retired['why']}" if retired.get("why") else ""
        return f"State: retired on {vm.day(retired.get('at'))}{tail}{why}"
    return None


def merged_line(state: dict, slice_id: str) -> str | None:
    """``Merged from: a, b`` for the status page of a spec others were merged into; None when none was."""
    found = [rec.get("slug") or rec["slice"] for rec in merged_from(state, slice_id)]
    return f"Merged from: {', '.join(found)}" if found else None


# The refusal every other reader shares -------------------------------------------------------------------------


def resume_command(slug: str) -> str:
    from crav1_2 import words as wt  # noqa: PLC0415  words reads names only; kept lazy for the fold's import

    return wt.command("spec", "resume-spec", slug)


def inactive_problem(state: dict, slug: str, what: str) -> str | None:
    """The refusal for ``what`` (build, verify, link-notes) on a parked or retired spec; None when it is active."""
    word = state_of(state, slug)
    if word == PARKED:
        return (f"Refused: {slug} is parked; {what} does not take a parked spec. Resume it first: "
                f"`{resume_command(slug)}`.")
    if word == RETIRED:
        return f"Refused: {slug} is retired; {what} does not take a retired spec. {state_line(state, slug)}."
    return None


def refuse_inactive(project, slug: object, what: str) -> None:
    """Raise the refusal when ``slug`` names a parked or retired spec in the project's log. Anything else passes:
    a word that is not a slug, a project with no log, a slug with no slice."""
    from crav1_2.errors import EngineError  # noqa: PLC0415
    from crav1_2.names import PROJECT_DIR  # noqa: PLC0415
    from crav1_2.schema import SPEC_SLUG  # noqa: PLC0415

    if not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
        return
    if not (project / PROJECT_DIR / "events.jsonl").is_file():
        return
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415

    problem = inactive_problem(fold_events(read_events(project)), slug, what)
    if problem:
        raise EngineError(problem)


# The words: spec park-spec, resume-spec, retire-spec (engine: spec park|resume|retire) ---------------------------

LIFECYCLE_USAGE = 'spec park|resume|retire <slug> [why "<why>"] [yes]'


def _event(kind: str, data: dict) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def take_why(words: list[str]) -> tuple[list[str], str | None]:
    """``why "<text>"`` out of the words (the rest of the words up to a final yes), checked as one line."""
    from crav1_2.errors import EngineError  # noqa: PLC0415

    if "why" not in words:
        return words, None
    at = words.index("why")
    tail = words[at + 1:]
    yes = bool(tail) and tail[-1] == "yes"
    text = " ".join(" ".join(tail[:-1] if yes else tail).split())
    if not text:
        raise EngineError('Refused: why takes the reason, as in why "Waiting for partner A".')
    if len(text) > 300:
        raise EngineError("Refused: why is one line of at most 300 characters.")
    return words[:at] + (["yes"] if yes else []), text


def _take_yes(words: list[str]) -> tuple[list[str], bool]:
    yes = bool(words) and words[-1] == "yes"
    return (words[:-1] if yes else words), yes


def _known(state: dict, slug: str, word: str) -> dict:
    from crav1_2.errors import EngineError  # noqa: PLC0415
    from crav1_2.schema import SPEC_SLUG  # noqa: PLC0415

    if not SPEC_SLUG.fullmatch(slug or ""):
        raise EngineError(f"Refused: {slug} is not a spec slug. Words: `{LIFECYCLE_USAGE}`.")
    rec = record(state, slug)
    if rec is None:
        raise EngineError(f"Refused: the log has no spec {slug}; {word} takes a spec the kit made.")
    return rec


def _state(project) -> dict:
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415

    require_init(project)
    return fold_events(read_events(project))


def _yes_ending(word: str, *args: str) -> str:
    from crav1_2 import words as wt  # noqa: PLC0415

    return wt.run_next("Say yes to do exactly this; the skill adds yes to the same words:", "spec", word, *args)


def waiting_notes(state: dict, slug: str) -> list[dict]:
    """The notes marked ``waiting_for`` this spec (alpha.29 ``note.marked``): the value names the slug as a word."""
    import re  # noqa: PLC0415

    word = re.compile(rf"(?<![a-z0-9-]){re.escape(slug)}(?![a-z0-9-])")
    out = []
    for note, rows in sorted((state.get("marks") or {}).items()):
        for row in rows:
            if row.get("mark") == "waiting_for" and word.search(str(row.get("value") or "").lower()):
                out.append({"note": note, "value": row["value"]})
                break
    return out


def links_to(project, slug: str) -> list[dict]:
    """The Markdown links in other specs and in the SoT notes that point into ``slug``'s spec folder.

    Reads only. Each row: the file, the line number and the link target as written. The spec's own folder and
    the generated views are not read; a symlink or a file that is not UTF-8 is skipped.
    """
    import os  # noqa: PLC0415
    import posixpath  # noqa: PLC0415
    import re  # noqa: PLC0415

    from crav1_2.paths import SOT_DIR, SPECS_DIR, spec_dir  # noqa: PLC0415

    folder = spec_dir(slug)
    link = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
    rows = []
    for top in (SPECS_DIR, SOT_DIR):
        base = project / top
        if not base.is_dir():
            continue
        for here, dirs, files in os.walk(base):
            dirs[:] = sorted(name for name in dirs if not (Path(here) / name).is_symlink())
            rel_dir = Path(here).relative_to(project).as_posix()
            if rel_dir == folder or rel_dir.startswith(folder + "/"):
                dirs[:] = []
                continue
            for name in sorted(files):
                path = Path(here) / name
                if not name.endswith(".md") or path.is_symlink():
                    continue
                try:
                    text = path.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    continue
                for number, line in enumerate(text.splitlines(), 1):
                    for target in link.findall(line):
                        bare = target.split("#", 1)[0]
                        if not bare or "://" in bare or bare.startswith(("mailto:", "/")):
                            continue
                        where = posixpath.normpath(posixpath.join(rel_dir, bare))
                        if where == folder or where.startswith(folder + "/"):
                            rows.append({"file": f"{rel_dir}/{name}", "line": number, "target": target})
    return rows


def lifecycle_word(project, word: str, args: list[str]) -> dict:
    """``spec park|resume|retire <slug> [why "..."] [yes]``: one preview, one yes, events only."""
    from crav1_2.errors import EngineError  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    words, why = take_why(list(args))
    words, yes = _take_yes(words)
    if len(words) != 1:
        raise EngineError(f"Refused: {word} takes one slug, then why and yes. Words: `{LIFECYCLE_USAGE}`.")
    slug = words[0]
    state = _state(project)
    rec = _known(state, slug, word)
    now = state_of(state, slug)
    skill_word = {"park": "park-spec", "resume": "resume-spec", "retire": "retire-spec"}[word]
    if now == RETIRED:
        raise EngineError(f"Refused: {slug} is retired; a retired spec is not parked, resumed or retired again. "
                          f"{state_line(state, slug)}.")
    if word == "park" and now == PARKED:
        raise EngineError(f"Refused: {slug} is already parked. Resume it with `{resume_command(slug)}`.")
    if word == "resume" and now != PARKED:
        raise EngineError(f"Refused: {slug} is not parked; there is nothing to resume.")
    if word == "resume" and why:
        raise EngineError("Refused: resume takes no why.")
    data = {"slice": rec["slice"], **({"why": why} if why else {})}
    kind = {"park": "slice.parked", "resume": "slice.resumed", "retire": "slice.retired"}[word]
    if word == "retire":
        data = {"slice": rec["slice"], "how": "retired", **({"why": why} if why else {})}
    links = links_to(project, slug) if word == "retire" else []
    waiting = waiting_notes(state, slug) if word == "resume" else []
    lines = _what(word, slug, kind, links, waiting)
    if not yes:
        extra = [f'why "{why}"'] if why else []
        return {"wrote": False, "slug": slug, "type": kind, "links_to_fix": links, "waiting_notes": waiting,
                "text": "Would " + lines + "Wrote nothing.\n", "ending": _yes_ending(skill_word, slug, *extra)}
    append_events(project, [_event(kind, data)])
    return {"wrote": True, "slug": slug, "type": kind, "appended": [kind], "links_to_fix": links,
            "waiting_notes": waiting, "text": "Did: " + lines.replace("append ", "appended ", 1),
            "ending": _after(word, slug, waiting)}


def _what(word: str, slug: str, kind: str, links: list[dict], waiting: list[dict]) -> str:
    head = {"park": f"park {slug}: views list it last, the ready check and build, verify and link-notes skip it.",
            "resume": f"resume {slug}: it is active again.",
            "retire": f"retire {slug}: its folder and files stay where they are; nothing is deleted or moved."}[word]
    out = f"{head} append {kind}.\n"
    if word == "retire":
        out += _links_text(links)
    if word == "resume":
        out += _waiting_text(slug, waiting)
    return out


def _links_text(links: list[dict]) -> str:
    if not links:
        return "Links to fix: none; no other spec or note links to it.\n"
    rows = "".join(f"- {row['file']} line {row['line']}: {row['target']}\n" for row in links)
    return f"Links to fix ({len(links)}; this run edits none of them):\n{rows}"


def _waiting_text(slug: str, waiting: list[dict]) -> str:
    if not waiting:
        return f"Notes waiting for {slug}: none.\n"
    rows = "".join(f"- {row['note']}: waiting for {row['value']}\n" for row in waiting)
    return (f"Notes waiting for {slug} ({len(waiting)}; offered to link-notes, never folded in without a card):\n"
            f"{rows}")


def _after(word: str, slug: str, waiting: list[dict]) -> str:
    from crav1_2 import words as wt  # noqa: PLC0415

    if word == "resume" and waiting:
        return wt.run_next(f"{len(waiting)} note{'s' if len(waiting) != 1 else ''} waited for this spec. Link "
                           "them in, card by card:", "spec", "link-notes", slug,
                           *[f"note-{row['note']}" for row in waiting])
    if word == "resume":
        return wt.run_next("The spec is active again. See which tasks are ready:", "walk", "ready-check", slug)
    if word == "park":
        return wt.run_next("The spec is parked. Bring it back when the wait is over:", "spec", "resume-spec", slug)
    return wt.run_next("The spec is retired; fix the links listed above by hand. See what the Source of Truth "
                       "holds:", "what-do-we-know", "show-sot")


# merge-specs (engine: spec merge <from> into <to>) -------------------------------------------------------------

MERGE_USAGE = 'spec merge <from> into <to> [why "<why>"] [yes]'


def merge_word(project, args: list[str]) -> dict:
    """``spec merge <from> into <to> [why "..."] [yes]``: appends ``slice.retired how=merged into=<to slice>``.

    Both histories stay: the merged spec's events and files are untouched, and the target's status page lists
    "Merged from". The links that still point at the merged spec are listed, never edited.
    """
    from crav1_2.errors import EngineError  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    words, why = take_why(list(args))
    words, yes = _take_yes(words)
    if len(words) != 3 or words[1] != "into":
        raise EngineError(f"Refused: merge takes two slugs. Words: `{MERGE_USAGE}`.")
    source, target = words[0], words[2]
    if source == target:
        raise EngineError("Refused: a spec is not merged into itself.")
    state = _state(project)
    from_rec, to_rec = _known(state, source, "merge"), _known(state, target, "merge")
    for slug in (source, target):
        if state_of(state, slug) == RETIRED:
            raise EngineError(f"Refused: {slug} is retired. {state_line(state, slug)}.")
    if state_of(state, target) == PARKED:
        raise EngineError(f"Refused: {target} is parked; merge into an active spec. Resume it first: "
                          f"`{resume_command(target)}`.")
    data = {"slice": from_rec["slice"], "how": "merged", "into": to_rec["slice"], **({"why": why} if why else {})}
    links = links_to(project, source)
    what = (f"merge {source} into {target}: {source} is retired and keeps its folder, files and events; the status "
            f"page of {target} lists it under Merged from. append slice.retired (how merged).\n" + _links_text(links))
    if not yes:
        extra = [f'why "{why}"'] if why else []
        return {"wrote": False, "from": source, "into": target, "links_to_fix": links,
                "text": "Would " + what + "Wrote nothing.\n",
                "ending": _yes_ending("merge-specs", source, "into", target, *extra)}
    append_events(project, [_event("slice.retired", data)])
    from crav1_2 import words as wt  # noqa: PLC0415

    return {"wrote": True, "from": source, "into": target, "appended": ["slice.retired"], "links_to_fix": links,
            "text": "Did: " + what.replace("append ", "appended ", 1),
            "ending": wt.run_next(f"{source} is merged into {target}. Link the notes the merged spec read into "
                                  f"{target}, card by card:", "spec", "link-notes", target)}


# convert-spec (engine: spec convert <slug>) ---------------------------------------------------------------------

CONVERT_USAGE = "spec convert <slug> [yes]"
# The speaker of a converted spec's passages.
CONVERT_WHO = "the spec owner"


def spec_passages(spec_text: str) -> list[dict]:
    """One passage per filled line under a spec section: ``<Section>: <line>``, the list mark, the passage links
    and the template's empty placeholders dropped. The status line and comments are not passages."""
    import re  # noqa: PLC0415

    from crav1_2.finder_input import spec_lines  # noqa: PLC0415

    rows = []
    for row in spec_lines(spec_text):
        text = re.sub(r"^(?:[-*]|\d+\.)\s*", "", row["text"]).strip()
        text = re.sub(r"\s*\((?:\[p-\d{3,}\]\([^)]*\)(?:,\s*)?)+\)\s*$", "", text).strip()
        if not text or text.startswith(("Status:", "<!--")):
            continue
        rows.append({"kind": "document", "who": CONVERT_WHO, "quote": f"{row['section']}: {text}",
                     "label": "finding"})
    return rows


def convert_word(project, args: list[str]) -> dict:
    """``spec convert <slug> [yes]``: the spec becomes one SoT note through the capture path, with one passage per
    filled line of its sections, then ``slice.retired how=converted note=<id>`` (C051). The spec folder stays."""
    from crav1_2.errors import EngineError  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    words, yes = _take_yes(list(args))
    if len(words) != 1:
        raise EngineError(f"Refused: convert takes one slug, then yes. Words: `{CONVERT_USAGE}`.")
    slug = words[0]
    state = _state(project)
    rec = _known(state, slug, "convert")
    if state_of(state, slug) == RETIRED:
        raise EngineError(f"Refused: {slug} is retired. {state_line(state, slug)}.")
    reason = not_2_0_reason(project, slug, state)
    if reason:
        raise EngineError(f"Refused: {reason}. convert-spec takes a 2.0 spec.")
    passages = spec_passages((project / spec_rel(slug)).read_text(encoding="utf-8"))
    if not passages:
        from crav1_2 import words as wt  # noqa: PLC0415

        raise EngineError(f"Refused: {spec_rel(slug)} has no filled line to keep; retire it instead: "
                          f"`{wt.command('spec', 'retire-spec', slug)}`.")
    title = vm.label(state, rec["slice"], slug)
    payload = {"title": f"Converted spec: {title}", "slug": slug, "extractor": {"passages": passages}}
    links = links_to(project, slug)
    what = (f"convert {slug} into one note with {len(passages)} passages, one per filled line of its sections, "
            f"then append slice.retired (how converted). The spec folder stays where it is.\n" + _links_text(links))
    if not yes:
        return {"wrote": False, "slug": slug, "passages": [row["quote"] for row in passages], "links_to_fix": links,
                "text": "Would " + what + "Wrote nothing.\n", "ending": _yes_ending("convert-spec", slug)}
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    captured = add_to_sot(project, ["from-document"], payload)
    if captured.get("wrote") is not True:
        raise EngineError("Refused: a line of the spec holds an address the capture asks about. Take it out of "
                          "the spec and run convert-spec again.")
    note_id = captured["note_id"]
    append_events(project, [_event("slice.retired", {"slice": rec["slice"], "how": "converted", "note": note_id})])
    from crav1_2 import words as wt  # noqa: PLC0415

    return {"wrote": True, "slug": slug, "note_id": note_id, "appended": ["slice.retired"],
            "events": captured.get("events", []), "links_to_fix": links,
            "text": "Did: " + what.replace("append ", "appended ", 1) + f"Wrote note {note_id}.\n",
            "ending": wt.run_next("The spec is a note now. Link it into the spec that takes it over, card by card:",
                                  "spec", "link-notes")}
