"""Generated SoT pages (the rollups and the notes under the content root's sot folder). A pure function of the fold: no clocks, no edit-in-place."""

from __future__ import annotations

import re

from crav1_2.names import SOT_DIR
from crav1_2.notes import render_note
from crav1_2.refs import Names, clean_name, fallback, names_for, short

BANNER = "Generated from the event log. Do not edit."
DECISION_BANNER = "Generated from the event log. Do not edit. Entries are never edited, only superseded."


def _num(value: str) -> tuple[int, str]:
    match = re.search(r"(\d+)$", value or "")
    return (int(match.group(1)) if match else 0, value or "")


def _finish(lines: list[str]) -> str:
    text = "\n".join(lines)
    if not text.endswith("\n"):
        text += "\n"
    return text


def render_index(state: dict, views: bool = False) -> str:
    """``views``: the caller says views are on (`view` has run), so the five generated views exist and are linked."""
    notes = list(state["notes"].values())
    notes.sort(key=lambda note: note["note"])
    notes.sort(key=lambda note: note["date"], reverse=True)
    from crav1_2.sot_views import index_links

    # Every view that exists is linked from the index (2.0.0-alpha.12, placement 3; 2.0.0-alpha.17).
    lines = ["# SoT index", "", BANNER, "", *index_links(views), *asked_lines(state), "## Notes", ""]
    if not notes:
        lines.append("(none)")
        return _finish(lines)
    for note in notes:
        kinds = ", ".join(note.get("kinds") or [])
        title = clean_name(note.get("title"), note["note"]) or fallback(note["note"])
        lines.append(
            f"- {note['date']} · [{title}]({note['note']}/note.md) ({note['note']}) · {kinds} · {note['passages']} passages"
        )
    return _finish(lines)


def asked_lines(state: dict) -> list[str]:
    """The open questions captured sources ask of the user (2.0.0-alpha.29), oldest first; none, no section."""
    from crav1_2.ids import handle  # noqa: PLC0415

    rows = sorted((rec for rec in (state.get("asked") or {}).values()
                   if rec.get("status") == "open" and not rec.get("missing")),
                  key=lambda rec: (rec.get("at") or "", rec["asked"]))
    if not rows:
        return []
    lines = ["## Asked of you", ""]
    for rec in rows:
        where = ""
        if rec.get("note"):
            anchor = f"#{rec['passage']}" if rec.get("passage") else ""
            where = f" · [{rec['note']}]({rec['note']}/note.md{anchor})"
        lines.append(f"- {handle(rec['asked'])} · {rec['who']}: \"{rec['text']}\"{where}")
    return lines + [""]


def _names(state: dict, names: Names | None) -> Names:
    return names if names is not None else names_for(state=state)


def render_facts(state: dict, names: Names | None = None, repos: list[dict] | None = None) -> str:
    """``repos``: the loaded client repo record (2.0.0-alpha.19), so a cited fact links to its source."""
    from crav1_2.citations import cite, passage_of, quote_links  # noqa: PLC0415

    facts = sorted(state["facts"].values(), key=lambda fact: _num(fact["fact"]))
    lines = ["# Facts", "", BANNER, ""]
    if not facts:
        lines.append("(none)")
        return _finish(lines)
    blocks = []
    for fact in facts:
        fid = fact["fact"]
        target = f"{SOT_DIR}/{fact['note']}/note.md#{fact['passage']}"
        relative = f"{fact['note']}/note.md#{fact['passage']}"
        weak = f" · {fact['weak']}" if fact.get("weak") else ""
        passage = passage_of(state, fact["note"], fact["passage"]) or {}
        cited = cite(passage, repos, SOT_DIR)
        quote = quote_links(fact["quote"], passage, repos, SOT_DIR)  # relative links point at the source (alpha.20)
        blocks.append(
            f'<a id="{fid}"></a>\n**{short(quote_links(fact["quote"], {}, None, SOT_DIR), fid)}** → '
            f'[{target}]({relative}) "{quote}"{weak}'
            + (f" · cited: {cited}" if cited else "")
        )
    lines.append("\n\n".join(blocks))
    return _finish(lines)


def render_decisions(state: dict, names: Names | None = None, repos: list[dict] | None = None) -> str:
    names = _names(state, names)
    # Link-to-spec decisions render as they always have; design decisions (2.0.0-alpha.13) are kept apart.
    decisions = sorted((item for item in state["decisions"].values() if "replaced_by" not in item),
                       key=lambda item: _num(item["decision"]))
    lines = ["# Decisions", "", DECISION_BANNER, ""]
    if not decisions and not any(item.get("made") for item in state["decisions"].values()):
        lines.append("(none)")
        return _finish(lines)
    blocks = []
    for decision in decisions:
        did = decision["decision"]
        if decision.get("missing"):
            later = decision.get("superseded_by")
            shown = names.short(later) if later else "none"
            blocks.append(f'<a id="{did}"></a>\n**{fallback(did)} ({did})** · superseded by {shown}')
            continue
        over = ", ".join(decision.get("over") or [])
        card = (state.get("cards") or {}).get(decision.get("card") or "") or {}
        spec = ((state.get("gaps") or {}).get(card.get("gap") or "") or {}).get("spec")
        body = [
            f'<a id="{did}"></a>',
            f"**{names.short(did)}** · {decision.get('at', '')} · chosen {decision.get('chosen', '')} · over {over}",
            f"Accepting: {decision.get('accepting', '')}",
            "Facts: " + names.refs(list(decision.get("facts") or [])),
            "Affects: " + names.refs(list(decision.get("affects") or []), spec=spec),
            f"Check: {decision.get('check', '')}",
            "Card: " + (names.short(decision["card"]) if decision.get("card") else "none"),
        ]
        if decision.get("superseded_by"):
            body.append(f"Superseded by {names.short(decision['superseded_by'])}")
        blocks.append("\n".join(body))
    # Design decisions (2.0.0-alpha.13) follow, oldest first, one short block each.
    from crav1_2.design_views import decision_block  # noqa: PLC0415  design_views imports the fold helpers

    made = sorted((item for item in state["decisions"].values() if item.get("made")),
                  key=lambda item: (item.get("position", 0), item["decision"]))
    from crav1_2.citations import cite, passage_of  # noqa: PLC0415

    for item in made:
        note, _sep, pid = str(item.get("source") or "").partition("#")
        cited = cite(passage_of(state, note, pid) or {}, repos, SOT_DIR) if item.get("source") else None
        blocks.append(decision_block(item, cited))
    lines.append("\n\n".join(blocks))
    return _finish(lines)


def render_assumptions(state: dict, names: Names | None = None) -> str:
    names = _names(state, names)
    rows = sorted(state["assumptions"].values(), key=lambda item: _num(item["assumption"]))
    open_rows = [row for row in rows if not row.get("closed_by")]
    closed_rows = [row for row in rows if row.get("closed_by")]
    lines = ["# Assumptions", "", BANNER, "", "## Open", ""]
    lines.append(_assumption_block(open_rows, names, closed=False))
    lines.extend(["", "## Closed", ""])
    lines.append(_assumption_block(closed_rows, names, closed=True))
    return _finish(lines)


def _assumption_block(rows: list[dict], names: Names, *, closed: bool) -> str:
    if not rows:
        return "(none)"
    blocks = []
    for row in rows:
        aid = row["assumption"]
        by = names.short(row["closed_by"]) if row.get("closed_by") else ""
        if row.get("missing"):
            extra = f" · closed by {by}" if closed else ""
            blocks.append(f'<a id="{aid}"></a>\n**{fallback(aid)} ({aid})**{extra}')
            continue
        gap = names.short(row["gap"]) if row.get("gap") else "none"
        head = f'<a id="{aid}"></a>\n**{names.short(aid)}** · gap {gap}'
        if closed:
            head += f" · closed by {by}"
        body = [
            head,
            row.get("text", ""),
            f"Owner: {row.get('owner', '')}",
            f"Confirms if: {row.get('confirms_if', '')}",
            f"Breaks if: {row.get('breaks_if', '')}",
        ]
        blocks.append("\n".join(body))
    return "\n\n".join(blocks)


def view_files(state: dict, names: Names | None = None, views: bool = False,
               repos: list[dict] | None = None) -> dict[str, str]:
    """Repo-relative path to UTF-8 text, each ending in one LF.

    ``names`` adds plain names the log does not hold, such as task titles from
    a spec's tasks.md. Without it, every name comes from the log. ``views``:
    views are on, so the index links the generated views too. ``repos``: the
    client repo record the caller loaded once (2.0.0-alpha.19), so citations
    become links; None renders them as plain text.
    """
    names = _names(state, names)
    files = {
        f"{SOT_DIR}/index.md": render_index(state, views),
        f"{SOT_DIR}/facts.md": render_facts(state, names, repos),
        f"{SOT_DIR}/decisions.md": render_decisions(state, names, repos),
        f"{SOT_DIR}/assumptions.md": render_assumptions(state, names),
    }
    marks = state.get("marks") or {}
    for note_id in sorted(state["notes"]):
        note = state["notes"][note_id]
        if marks.get(note_id):
            note = {**note, "marks": marks[note_id]}  # note.marked events (2.0.0-alpha.29)
        files[f"{SOT_DIR}/{note_id}/note.md"] = render_note(note, repos)
    return files
