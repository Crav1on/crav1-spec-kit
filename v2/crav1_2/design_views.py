"""The design session picture, rebuilt from the folded log (2.0.0-alpha.13).

Pure functions of the fold: no clock, no files. The recap on ``design open``,
``design current-status`` and the designs view (``views/designs.md``) all read the same picture,
so they never disagree. Nothing here is stored: the log is the memory.
"""

from __future__ import annotations

import re

from crav1_2.fold_types import live
from crav1_2.ids import handle
from crav1_2.view_model import day


def slug(text: str) -> str:
    """A topic slug, the same way spec slugs are made: lowercase words joined by hyphens."""
    return "-".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def topics(state: dict) -> dict[str, dict]:
    """Design id to its record, for designs that were opened."""
    return {did: rec for did, rec in (state.get("designs") or {}).items() if not rec.get("missing") and rec.get("topic")}


def low(text: str) -> str:
    """Lowercase the first letter of a plain word (Managed -> managed); an acronym (API) stays."""
    if len(text) > 1 and text[0].isupper() and text[1].islower():
        return text[0].lower() + text[1:]
    return text


def is_parked(rec: dict) -> bool:
    """Parked when the last design event of the topic is its park line."""
    parked = rec.get("parked")
    return bool(parked) and parked["position"] >= rec.get("last", -1)


def status_line(rec: dict, parked: bool | None = None) -> str:
    state = "parked" if (is_parked(rec) if parked is None else parked) else "open"
    return f"**Design session {state}: {slug(rec['topic'])}**"


def _in_clash(rec: dict) -> set[str]:
    return {did for clash in rec.get("clashes") or [] for did in clash["decisions"]}


def clashing(state: dict, design: str) -> set[str]:
    """The decisions of this design that are in a clash."""
    return _in_clash((state.get("designs") or {}).get(design) or {})


def stages(state: dict, design: str) -> list[dict]:
    """The topic's stages in the order they were defined, numbered from 1 (2.0.0-alpha.16)."""
    found = [rec for rec in (state.get("stages") or {}).values()
             if rec.get("design") == design and not rec.get("missing")]
    found.sort(key=lambda rec: (rec.get("position", 0), rec["stage"]))
    return [{**rec, "number": number} for number, rec in enumerate(found, 1)]


def stage_row(state: dict, stage: str) -> dict:
    design = state["stages"][stage]["design"]
    return next(row for row in stages(state, design) if row["stage"] == stage)


def stage_name(row: dict) -> str:
    """``Stage 1, Gateway in test (ST-NT2W)``."""
    from crav1_2.ids import handle

    return f"Stage {row['number']}, {row['label']} ({handle(row['stage'])})"


def stage_line(row: dict) -> str:
    """``Stage 1, Gateway in test (ST-NT2W): settled``; a stage to look at says why. Derived, never written."""
    from crav1_2.ids import handle

    if row.get("state") != "needs-look":
        return f"{stage_name(row)}: {row.get('state') or 'open'}"
    why = []
    moved = [handle(did) for did in row.get("needs_look") or []]
    if moved:
        names = moved[0] if len(moved) == 1 else ", ".join(moved[:-1]) + f" and {moved[-1]}"
        why.append(f"{names} changed {'its pick' if len(moved) == 1 else 'their picks'}")
    if row.get("end_state_changed"):
        why.append("the end state changed")
    return f"{stage_name(row)}: needs another look: {' and '.join(why)} after you settled it"


def decided(state: dict, design: str) -> list[dict]:
    """The decisions that stand, oldest first. A replaced one shows only as the ``was`` of its replacement."""
    decisions = state.get("decisions") or {}
    clashing = _in_clash((state.get("designs") or {}).get(design) or {})
    rows = []
    for rec in decisions.values():
        if not live(rec) or rec.get("design") != design or rec["decision"] in clashing:
            continue
        row = dict(rec)
        old = decisions.get(rec.get("replaces") or "") or {}
        row["was"] = None
        row["reworded"] = False
        if old.get("made"):
            if old["chosen"].strip().casefold() == rec["chosen"].strip().casefold():
                row["reworded"] = True
            else:
                row["was"] = old["chosen"]
        row["first"] = _first(decisions, rec)
        rows.append(row)
    # A changed decision keeps the place of the question's first decision.
    rows.sort(key=lambda row: (row["first"], row["decision"]))
    return rows


def _first(decisions: dict, rec: dict) -> int:
    seen = set()
    while rec.get("replaces") and rec["replaces"] not in seen:
        seen.add(rec["replaces"])
        older = decisions.get(rec["replaces"]) or {}
        if not older.get("made"):
            break
        rec = older
    return rec.get("position", 0)


def clash_line(state: dict, clash: dict) -> str:
    decisions = state.get("decisions") or {}
    picks = [low(decisions[did]["chosen"]) for did in clash["decisions"] if did in decisions]
    if len({pick.strip().casefold() for pick in picks}) == 1:
        # Replacements of one decision clash also with the same pick (their why or wording differs).
        count = "Two" if len(picks) == 2 else str(len(picks))
        where = f"{'both' if len(picks) == 2 else 'all'} picked {picks[0]}, on different branches"
    elif len(picks) == 2:
        where = f"{picks[0]} on one branch, {picks[1]} on another"
        count = "Two"
    else:
        where = ", ".join(picks[:-1]) + f" and {picks[-1]} on different branches"
        count = str(len(picks))
    return f'{count} decisions on "{clash["question"]}" clash ({where}). Which one stands?'


def open_items(state: dict, design: str) -> list[dict]:
    """Open questions of the topic, oldest first, then clash lines (derived, never written)."""
    rows = [rec for rec in (state.get("questions") or {}).values()
            if rec.get("design") == design and rec.get("status") == "open" and not rec.get("missing")]
    rows.sort(key=lambda rec: (rec.get("at", ""), rec["question"]))
    out = [{"question": rec["question"], "text": rec["text"], "who": rec.get("who"), "since": day(rec.get("at"))}
           for rec in rows]
    for clash in ((state.get("designs") or {}).get(design) or {}).get("clashes") or []:
        out.append({"question": None, "text": clash_line(state, clash), "who": None, "since": None})
    return out


def unswept(rec: dict) -> int:
    """Captured notes of this design with no later this-session sweep note for the same design."""
    swept = rec.get("swept", -1)
    return sum(1 for note in rec.get("notes") or [] if note["position"] > swept)


def open_text(item: dict, word: str = "since") -> str:
    """``text (who, since date)``; a clash line stands on its own."""
    if item["question"] is None:
        return item["text"]
    tail = ", ".join(part for part in (item.get("who"), f"{word} {item['since']}") if part)
    return f"{item['text']} ({tail})"


def decided_text(row: dict, was_word: str = "was: ") -> str:
    """``(changed date, was: X)``, ``(reworded date)`` or ``(date)``."""
    when = day(row.get("at"))
    if row["was"] is not None:
        return f"changed {when}, {was_word}{low(row['was'])}"
    if row["reworded"]:
        return f"reworded {when}"
    return when


def design_ref(state: dict, design: str) -> str:
    """The ``ref`` a nomination found in this topic's talk carries (2.0.0-alpha.40): ``design <topic>``."""
    return f"design {slug(topics(state)[design]['topic'])}"


def linked_notes(state: dict, design: str) -> list[dict]:
    """The SoT notes linked into this topic (2.0.0-alpha.40, A3 D12): a capture with ``design``, oldest first.
    A requirement found in the talk goes through capture; the note stays in the SoT and is linked here."""
    rows = [rec for rec in (state.get("notes") or {}).values() if rec.get("design") == design and rec.get("note")]
    return sorted(rows, key=lambda rec: (rec.get("at") or "", rec["note"]))


def small_fixes(state: dict, design: str) -> list[dict]:
    """The open small fixes nominated from this topic's talk (2.0.0-alpha.40): ``nomination.recorded`` kind
    small-fix with ``ref`` ``design <topic>``, oldest first."""
    ref = design_ref(state, design)
    rows = [rec for rec in (state.get("nominations") or {}).values()
            if rec.get("kind") == "small-fix" and rec.get("ref") == ref and not rec.get("closed")]
    return sorted(rows, key=lambda rec: (rec.get("first_at") or "", rec["nomination"]))


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def recap(state: dict, design: str) -> str:
    """What ``design open`` prints for a topic that already has events. No Run next, no next decision."""
    rec = topics(state)[design]
    lines = [status_line(rec, parked=False)]
    parked = rec.get("parked")
    if parked:
        lines.append(f'Where we were (parked {day(parked["at"])}): "{parked["where"]}"')
    rows = decided(state, design)
    said = "; ".join(f"{row['question']}: {low(row['chosen'])}" for row in rows)
    lines.append(f"Decided since the start: {len(rows)}" + (f" ({said})" if rows else ""))
    items = open_items(state, design)
    shown = "; ".join(_recap_open(item) for item in items)
    lines.append(f"Open: {len(items)}" + (f" ({shown})" if items else ""))
    if rows:
        lines.append("Not re-asked: the decided questions above. A change needs a replacing decision.")
    return "\n".join(lines) + "\n"


def current_status(state: dict, design: str) -> str:
    """The session picture on request. No Run next, no suggestion; never printed on its own."""
    rec = topics(state)[design]
    lines = [status_line(rec)]
    rows = decided(state, design)
    if rows:
        lines += ["", f"Decided ({len(rows)})"]
        lines += [f"- {row['question']}: {low(row['chosen'])} ({decided_text(row)})" for row in rows]
    items = open_items(state, design)
    if items:
        lines += ["", f"Open questions ({len(items)})"]
        lines += [f"- {open_text(item)}" for item in items]
    staged = stages(state, design)
    if staged:
        lines += ["", f"Stages ({len(staged)})"]
        lines += [f"- {stage_line(row)}" for row in staged]
    notes = linked_notes(state, design)
    if notes:
        lines += ["", f"Linked notes ({len(notes)})"]
        lines += [f"- {row['note']}: {row.get('title') or 'untitled'}" for row in notes]
    fixes = small_fixes(state, design)
    if fixes:
        lines += ["", f"Small fixes nominated ({len(fixes)})"]
        lines += [f"- {handle(row['nomination'])}: {row['text']}" for row in fixes]
    lines.append("")
    parked = rec.get("parked")
    if parked:
        lines.append(f'Parked: "{parked["where"]}" ({day(parked["at"])})')
    if rec.get("went_ahead"):
        lines.append(f"Went ahead {day(rec['went_ahead'][-1]['at'])}.")
    lines.append(f"Notes not yet swept: {unswept(rec)}")
    # 2.0.0-alpha.47 (3.15): the kept findings and full-fix nominations no task links, so nothing can close them.
    from crav1_2 import close_check  # noqa: PLC0415  close_check reads the view model, not this module

    left = close_check.unlinked(state)
    if not left:
        return "\n".join(lines) + "\n"
    lines += ["", f"Not linked to a task yet ({len(left)})"]
    lines += [f"- {row['handle']} ({row['kind']}): {row['text']}" for row in left]
    from crav1_2.claims import run_next  # noqa: PLC0415

    return "\n".join(lines) + "\n\n" + run_next(
        [("Link it to the task that fixes it, so the close-check can close it:", close_check.link_command(row))
         for row in left[:3]])


def _sentence(text: str) -> str:
    text = low(text.strip())
    return text if text.endswith((".", "!", "?")) else text + "."


def _over(row: dict, lower: bool = True) -> str:
    over = [low(option) if lower else option for option in row.get("over") or []]
    if not over:
        reason = row.get("no_alternative") or "none given"
        return f"no alternative: {_sentence(reason).rstrip('.') if lower else reason}"
    joined = over[0] if len(over) == 1 else ", ".join(over[:-1]) + f" and {over[-1]}"
    return f"over {joined}"


def render_designs(state: dict) -> str:
    """The designs view (``views/designs.md``): one section per topic, sorted by slug. Generated; the header is added by the writer."""
    from crav1_2.ids import handle

    lines = ["# Designs", ""]
    found = sorted(topics(state).items(), key=lambda pair: (slug(pair[1]["topic"]), pair[0]))
    if not found:
        return "\n".join(lines + ["(none)"]) + "\n"
    for design, rec in found:
        lines += [f"## {slug(rec['topic'])}", ""]
        parked = rec.get("parked")
        went = f", went ahead {day(rec['went_ahead'][-1]['at'])}" if rec.get("went_ahead") else ""
        if parked and is_parked(rec):
            lines += [f'State: parked {day(parked["at"])}{went}. Where we were: "{parked["where"]}"', ""]
        elif parked:
            lines += [f'State: open{went}. Where we were (parked {day(parked["at"])}): "{parked["where"]}"', ""]
        else:
            lines += [f"State: open{went}.", ""]
        rows = decided(state, design)
        if rows:
            lines += ["### Decided"]
            for row in rows:
                when = decided_text(row, was_word="was ").replace(f"changed {day(row['at'])}",
                                                                   f"{day(row['at'])}, changed")
                when = when.replace(f"reworded {day(row['at'])}", f"{day(row['at'])}, reworded")
                lines.append(f"- **{row['question']}** ({handle(row['decision'])}, {when}): {low(row['chosen'])}, "
                             f"{_over(row)}. Why: {_sentence(row['why'])}")
            lines.append("")
        staged = stages(state, design)
        if staged:
            lines += ["### Stages", *[f"- {stage_line(row)}" for row in staged], ""]
        items = open_items(state, design)
        if items:
            lines += ["### Open"]
            for item in items:
                prefix = f"{handle(item['question'])} " if item["question"] else ""
                lines.append(f"- {prefix}{open_text(item, 'asked')}")
            lines.append("")
        notes = rec.get("notes") or []
        if notes:
            lines += ["### Notes"]
            lines += [f'- {day(note["at"])} {note["kind"]}: "{note["text"]}"' for note in notes]
            lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def decision_block(row: dict, cited: str | None = None) -> str:
    """One short block for a design decision on the SoT decisions page (question, chosen, over, why, date). ``cited``:
    the citation of its source passage (2.0.0-alpha.19), already rendered."""
    from crav1_2.ids import handle

    did = row["decision"]
    when = day(row.get("at"))
    if row.get("original_date"):
        # An imported decision (2.0.0-alpha.14): the date it was made, then the day it was imported.
        when = f"decided {row['original_date']} (imported {when})"
    head = f"**{handle(did)}** · {when} · {row['question']}"
    if row.get("source"):
        note, _sep, passage = row["source"].partition("#")
        head += f" · source: [{row['source']}]({note}/note.md#{passage})"
        if cited:
            head += f" · cites: {cited}"
    body = [f'<a id="{did}"></a>', head,
            f"Chosen: {row['chosen']} · {_over(row, lower=False)}", f"Why: {row['why']}"]
    if row.get("superseded_by"):
        body.append(f"Replaced by {handle(row['superseded_by'])}")
    elif row.get("clash"):
        body.append("Clash: " + ", ".join(handle(other) for other in row["clash"]))
    return "\n".join(body)


def _recap_open(item: dict) -> str:
    if item["question"] is None:
        return item["text"]
    tail = ", ".join(part for part in (item.get("who"), f"since {item['since']}") if part)
    joint = " " if item["text"].rstrip().endswith(("?", ".", "!")) else "; "
    return f"{item['text']}{joint}{tail}"
