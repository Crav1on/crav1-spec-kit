"""The design session picture, rebuilt from the folded log (2.0.0-alpha.13).

Pure functions of the fold: no clock, no files. The recap on ``design open``,
``design current-status`` and ``sot/designs.md`` all read the same picture,
so they never disagree. Nothing here is stored: the log is the memory.
"""

from __future__ import annotations

import re

from crav1_2.fold_types import live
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
        rows.append(row)
    rows.sort(key=lambda row: (row.get("position", 0), row["decision"]))
    return rows


def clash_line(state: dict, clash: dict) -> str:
    decisions = state.get("decisions") or {}
    picks = [low(decisions[did]["chosen"]) for did in clash["decisions"] if did in decisions]
    if len(picks) == 2:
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


def _recap_open(item: dict) -> str:
    if item["question"] is None:
        return item["text"]
    tail = ", ".join(part for part in (item.get("who"), f"since {item['since']}") if part)
    joint = " " if item["text"].rstrip().endswith(("?", ".", "!")) else "; "
    return f"{item['text']}{joint}{tail}"
