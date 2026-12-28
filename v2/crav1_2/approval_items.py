"""Approval items from the spec's constraints, at the plan cut (C046, 1.x plan-from-spec write.md and
``approval_needed.py gates``).

A ``## Constraints`` line where a named person or role gives a yes before something (``The security lead gives a
yes before the feed reader goes live.``, ``Person A approves the export.``) becomes one approval at the cut: one
``approval.requested`` with that role, ``what`` the yes is for, and ``holds`` the tasks that do that work.

- The holds are suggested from the tasks whose label shares a word with what the yes is for. The plan payload's
  ``approvals`` (``{"security lead": ["#2", "T1"]}``) says them instead.
- An approval of the slice that already has the same role and the same what is not written again.
- When no task matches and the payload names none, the yes is refused once, with one question that names every
  such constraint: which tasks does it hold.
- The plan never records the yes and never writes an ``Approved:`` line: that is record-approval.
"""

from __future__ import annotations

import re

from crav1_2 import ids
from crav1_2.errors import EngineError

_PATTERNS = (
    re.compile(r"^(?:the\s+)?(?P<who>.+?)\s+(?:gives|must give|has to give|needs to give)\s+(?:a|their|his|her|its)"
               r"\s+yes\s+(?:before|to|on|for)\s+(?P<what>.+?)\.?$", re.I),
    re.compile(r"^(?:the\s+)?(?P<who>.+?)\s+(?:approves|must approve|signs off(?: on)?|must sign off(?: on)?)\s+"
               r"(?P<what>.+?)\.?$", re.I),
)
_STOP = {"the", "a", "an", "and", "or", "of", "to", "for", "on", "in", "with", "before", "after", "goes", "go",
         "is", "are", "be", "it", "its", "this", "that", "once", "when", "into", "from", "by", "any", "every"}


def _clean(line: str) -> str:
    body = re.sub(r"\s*<!--.*?-->", "", line)
    return " ".join(re.sub(r"\s*\[(?:src|dec|asm):[^\]]*\]", "", body).split())


def approval_constraints(spec_text: str | None) -> list[dict]:
    """[{"line", "role", "what"}] for each ``## Constraints`` line where a named person gives a yes before something."""
    from crav1_2.slice_read import section  # noqa: PLC0415

    out = []
    for line in section(spec_text, "## Constraints"):
        if not line.startswith("- "):
            continue
        body = _clean(line[2:])
        for pattern in _PATTERNS:
            found = pattern.match(body)
            if found and found.group("who").strip() and found.group("what").strip():
                out.append({"line": body, "role": " ".join(found.group("who").split()),
                            "what": " ".join(found.group("what").split())})
                break
    return out


def _words(text: str) -> set[str]:
    return {word.rstrip("s") for word in re.findall(r"[a-z0-9]+", (text or "").casefold())
            if len(word) > 2 and word not in _STOP}


def suggest(what: str, rows: list[dict]) -> list[dict]:
    """The rows (tasks of the cut, and kept ones) whose label shares a word with what the yes is for."""
    want = _words(what)
    return [row for row in rows if want & _words(row.get("label", ""))]


def _same(one: str | None, other: str | None) -> bool:
    return " ".join(str(one or "").split()).casefold() == " ".join(str(other or "").split()).casefold()


def _named(value: object, rows: list[dict], role: str) -> list[dict]:
    if not isinstance(value, list) or not value or not all(isinstance(item, str) for item in value):
        raise EngineError(f"Refused: approvals names the tasks of {role} as a list, as in {{\"{role}\": [\"#2\"]}}.")
    out = []
    for ref in value:
        match = re.fullmatch(r"#(\d+)", ref)
        row = next((item for item in rows if (match and item.get("number") == int(match.group(1)))
                    or item.get("handle") == ref), None)
        if row is None:
            raise EngineError(f"Refused: {ref} in approvals for {role} is not a task of this cut or the spec.")
        if row not in out:
            out.append(row)
    return out


def plan_approvals(state: dict, slice_id: str, spec_text: str, rows: list[dict], said: object,
                   *, need: bool) -> tuple[list[str], list[dict]]:
    """(card lines, approval.requested data) for the cut. ``need`` (the yes) refuses a constraint with no task."""
    from crav1_2.ids import new_id  # noqa: PLC0415

    if said is not None and not isinstance(said, dict):
        raise EngineError("Refused: approvals maps a role to its tasks, as in {\"security lead\": [\"#2\"]}.")
    said = dict(said or {})
    found = approval_constraints(spec_text)
    unknown = [role for role in said if not any(_same(role, item["role"]) for item in found)]
    if unknown:
        raise EngineError("Refused: approvals names " + ", ".join(unknown) + ", which no constraint of the spec "
                          "names as giving a yes.")
    if not found:
        return [], []
    have = [rec for rec in (state.get("approvals") or {}).values()
            if rec.get("slice") == slice_id and not rec.get("missing")]
    lines = ["", "Approvals the spec's constraints ask for (each holds the tasks that do that work; the yes is "
                 "recorded later with record-approval, never here):"]
    data_out, asks = [], []
    for item in found:
        twin = next((rec for rec in have if _same(rec.get("role"), item["role"]) and _same(rec.get("what"), item["what"])),
                    None)
        if twin is not None:
            lines.append(f"- the yes of {item['role']} before {item['what']}: already {ids.handle(twin['approval'])}; "
                         "no second item")
            continue
        key = next((role for role in said if _same(role, item["role"])), None)
        picked = _named(said[key], rows, item["role"]) if key else suggest(item["what"], rows)
        if not picked:
            asks.append(item)
            lines.append(f"- the yes of {item['role']} before {item['what']}: no task matches. Which tasks does it "
                         f"hold? Say them in approvals, as in {{\"{item['role']}\": [\"#1\"]}}")
            continue
        how = "said" if key else "suggested"
        lines.append(f"- the yes of {item['role']} before {item['what']}: holds "
                     + ", ".join(f"{row['handle']} {row['label']}" for row in picked) + f" ({how})")
        data_out.append({"approval": new_id("approval"), "role": item["role"], "holds": [row["task"] for row in picked],
                         "slice": slice_id, "what": item["what"]})
    if need and asks:
        raise EngineError("Refused: which tasks does each of these yeses hold? " + "; ".join(
            f"the yes of {item['role']} before {item['what']}" for item in asks)
            + ". No task matches; say them in approvals, as in {\"" + asks[0]["role"] + "\": [\"#1\"]}. "
            "Nothing was written.")
    return lines, data_out
