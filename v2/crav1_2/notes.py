"""Render a note folder's note.md (``<content root>/sot/<date-slug>/note.md``) from a folded note."""

from __future__ import annotations

import re

from crav1_2.names import SOT_DIR
from crav1_2.refs import short


MARK_LABELS = {"used_by": "Used by", "later_for": "Later for", "waiting_for": "Waiting for"}


def _num(value: str) -> int:
    match = re.search(r"(\d+)$", value)
    return int(match.group(1)) if match else 0


def render_note(note: dict, repos: list[dict] | None = None) -> str:
    """``repos``: the loaded client repo record (2.0.0-alpha.19), so a cited passage links to its source."""
    title = note.get("title") or note["note"]
    kinds = list(note.get("kinds") or [])
    date = note["date"]
    added_by = note.get("added_by") or "engine"
    added = note.get("added") or date
    files = list(note.get("files") or [])
    source = note.get("from_sources") or None
    lines = [
        f"# {title} ({_and(kinds)}, {date})",
        "",
        f"Kinds: {', '.join(kinds)} · Date: {date} · Added: {added} by {added_by}",
        "Originals: " + (", ".join(files) if files else "none"),
        "From sources: " + (source if source else "none"),
    ]
    if note.get("captured_from") == "live-context":
        lines.append("Captured from: live context")
    elif note.get("captured_from"):
        lines.append(f"Captured from: {note['captured_from']}")
    if note.get("vendor"):
        lines.append(f"Vendor: {note['vendor']}")
    if note.get("session_id"):
        lines.append(f"Session: {note['session_id']}")
    if note.get("quotes") == "unchecked":
        lines.append("Quotes: not checked against a file.")
    elif note.get("quotes") == "checked":
        lines.append("Quotes: checked against the session file.")
    if note.get("redactions"):
        lines.append("Redactions: " + ", ".join(note["redactions"]))
    lines.extend(changed_copy_lines(note.get("copies_changed")))
    # Note marks are note.marked events (2.0.0-alpha.29), shown here and never stored on the note.
    for mark in note.get("marks") or []:
        lines.append(f"{MARK_LABELS.get(mark['mark'], mark['mark'])}: {mark['value']}")
    lines.extend(["", "## Passages"])
    passages = sorted(note.get("passage_list") or [], key=lambda item: _num(item["id"]))
    for passage in passages:
        lines.append(_passage(passage, repos, f"{SOT_DIR}/{note['note']}"))
    know = list(note.get("know") or [])
    if know:
        lines.append("")
        lines.append("## Know about this")
        for block in know:
            inferred = block.get("inferred")
            if inferred is None:
                inferred = not block.get("cites")
            suffix = " · inferred" if inferred else ""
            lines.append(f"### {block['heading']}{suffix}")
            lines.append(block["body"])
            cites = block.get("cites") or []
            if cites:
                quotes = {item["id"]: item.get("quote") for item in passages}
                lines.append("Cites: " + ", ".join(short(quotes.get(cite), cite) for cite in cites))
    lines.append("")
    return "\n".join(lines)


def changed_copy_lines(rows: list[dict] | None) -> list[str]:
    """The note page's list of changed copies (2.0.0-alpha.49, C031), rebuilt from ``copies_changed``: each stored
    copy that is not the untouched original says so, with what was removed by kind, never the value, and the parts a
    partial extract left out. The copy the engine redacted carries its own note too (``copy_note``)."""
    if not rows:
        return []
    lines = ["Changed copies (each is no longer the untouched original):"]
    for row in rows:
        lines.append(f"- {row['file']}: not the untouched original; " + "; ".join(_changed_bits(row)))
    return lines


# The note a redacted text copy carries as its own last line (C031, line 1314). A note folder holds note.md and flat
# text copies only, and README.md is a name a stored copy already takes there (the starter stores a repo's README.md
# as one), so no separate README is written. Decision 5 has the text copy record what a 1.x source README said about
# its file; this is that record for a redaction.
COPY_NOTE = "Import note: this copy is no longer the untouched original"


def copy_note(row: dict) -> str:
    """One line for the end of a copy the engine redacted: by kind, never the value."""
    return f"{COPY_NOTE}; " + "; ".join(_changed_bits(row)) + ". The removed values are not kept."


def _changed_bits(row: dict) -> list[str]:
    bits = []
    if row.get("redacted"):
        bits.append("redacted by kind: " + ", ".join(row["redacted"]))
    if row.get("in_source"):
        count = row["in_source"]
        bits.append(f"blacked out in the source: {count} place{'s' if count != 1 else ''}, marked "
                    "[redacted in source]")
    if row.get("left_out"):
        bits.append("left out: " + "; ".join(f"{part['part']} ({part['why']})" for part in row["left_out"]))
    return bits


def _and(kinds: list[str]) -> str:
    if not kinds:
        return "note"
    if len(kinds) == 1:
        return kinds[0]
    return " and ".join(kinds)


def _passage(passage: dict, repos: list[dict] | None = None, from_dir: str = SOT_DIR) -> str:
    from crav1_2.citations import cite, quote_links  # noqa: PLC0415

    # A relative link copied from the source points at the cited source, or becomes its text (2.0.0-alpha.20).
    quote = quote_links(passage["quote"], passage, repos, from_dir).replace("\n", " ")
    pid = passage["id"]
    # The quote is the passage's plain name, so it comes first and the code follows.
    head = f'<a id="{pid}"></a>"{quote}" ({pid})'
    bits = [head]
    cited = cite(passage, repos, from_dir)
    if cited and passage.get("path"):
        bits.append(cited)  # a cited passage in a recorded repo (2.0.0-alpha.19)
    elif passage.get("path"):
        loc = f"`{passage['path']}`"
        if passage.get("lines"):
            loc += f" {passage['lines']}"
        bits.append(loc)
    else:
        who = passage.get("who") or ""
        when = passage.get("when")
        bits.append(passage.get("kind", ""))
        bits.append(f"{who}, {when}" if when else who)
        if cited:
            bits.append(cited)  # the stored copy it quotes (2.0.0-alpha.19)
    if passage.get("label"):
        bits.append(passage["label"])
    if passage.get("verified") is True:
        bits.append("verified")
    elif passage.get("verified") is False:
        bits.append("unverified")
    if passage.get("weak"):
        bits.append(passage["weak"])
    if passage.get("answers"):
        bits.append(f"answers: {passage['answers']}")
    return " · ".join(bits)
