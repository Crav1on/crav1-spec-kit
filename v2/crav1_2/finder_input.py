"""The gap finder's input: a short script result, never the raw files.

The engine reads the notes, the spec, the plan, the tasks, and the decisions
with the shared parser (``crav1_2.slice_parse``) and hands the finder only
what its judgment needs: counts, ids, the quoted lines, and the reason each
line is a candidate. The finder judges covered, silent, conflicting, or vague
and returns the same JSON as before.

Since 2.0.0-alpha.31 link-notes reads only 2.0 specs: their open questions come from the log, not from the spec,
and with no slug ``build_sort`` hands the finder every 2.0 spec so it can sort each item onto one.
"""

from __future__ import annotations

import re

from crav1_2 import slice_parse as sp
from crav1_2.questions import match_answer
from crav1_2.refs import task_names

LINE_CAP = 240
PER_PASSAGE = 3
DECISION_CAP = 10
_STOP = frozenset({
    "about", "after", "again", "also", "been", "before", "could", "does",
    "each", "from", "have", "into", "just", "like", "more", "most", "only",
    "other", "over", "same", "should", "some", "such", "than", "that",
    "their", "them", "then", "there", "these", "they", "this", "those",
    "very", "what", "when", "where", "which", "with", "would", "your",
})
_PASSAGE_KEYS = ("id", "who", "label", "quote", "answers", "weak", "when")


def words(text: str | None) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(word) >= 4 and word not in _STOP}


def shares(left: set[str], right: set[str]) -> list[str]:
    """The shared words when they count: one of five letters or more, or two of four."""
    shared = sorted(left & right)
    if any(len(word) >= 5 for word in shared) or len(shared) >= 2:
        return shared
    return []


def _cap(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= LINE_CAP else text[: LINE_CAP - 1].rstrip() + "…"


def spec_lines(spec_text: str | None) -> list[dict]:
    """Every non-blank line under a spec section, the owned comment dropped."""
    out = []
    for item in sp.sections(spec_text):
        for offset, line in enumerate(item.lines):
            body = sp.strip_comments(line)
            if not body or body.startswith("#"):
                continue
            out.append({"section": item.title, "line": item.line + offset + 1, "text": body, "words": words(body)})
    return out


def found_title(text: str | None, line: int) -> str | None:
    """The title of the section that holds a line."""
    title = None
    for item in sp.sections(text):
        if item.line < line:
            title = item.title
    return title


def _passages(note: dict) -> list[dict]:
    out = []
    for passage in note.get("passage_list") or []:
        out.append({key: passage[key] for key in _PASSAGE_KEYS if passage.get(key) not in (None, "")})
    return out


def _decisions(state: dict, topics: set[str]) -> tuple[int, list[dict]]:
    live = [item for item in (state.get("decisions") or {}).values() if not item.get("missing")]
    picked = []
    for item in sorted(live, key=lambda row: row["decision"]):
        text = " ".join(str(item.get(key) or "") for key in ("chosen", "accepting", "check", "question", "why"))
        reason = shares(words(text), topics)
        if reason:
            picked.append({"id": item["decision"], "chosen": item.get("chosen"), "accepting": item.get("accepting"),
                           "reason": "shares " + ", ".join(reason[:6])})
    return len(live), picked[:DECISION_CAP]


def build(slug: str, notes: list[dict], state: dict, spec_text: str, plan_text: str | None, tasks_text: str | None,
          questions: list[dict] | None = None) -> dict:
    """The finder input for one link-to-spec read. Short JSON; no file body beyond the quoted lines.

    ``questions`` (2.0.0-alpha.31): the spec's open questions from the log (``question.opened`` records, each with
    its ``text``). A 2.0 spec holds no open questions, so link-notes passes them; they have no spec line.
    """
    rows = sp.task_rows(tasks_text) if tasks_text is not None else None
    if questions is None:
        asked = sp.questions(spec_text, answered=False)
    else:
        asked = [sp.Question(text=rec["text"], line=0, kind="none") for rec in questions]
    names = task_names(tasks_text or "")
    lines = spec_lines(spec_text)
    packet_notes = []
    candidates = []
    topics: set[str] = set()
    for note in notes:
        passages = _passages(note)
        packet_notes.append({
            "note": note["note"],
            "title": note.get("title"),
            "passages": passages,
            "know": [{"heading": block.get("heading"), "body": block.get("body"), "cites": list(block.get("cites") or [])}
                     for block in note.get("know") or []],
        })
        for passage in passages:
            said = words(passage.get("quote")) | words(passage.get("answers"))
            topics |= said
            scored = []
            for row in lines:
                shared = shares(said, row["words"])
                if shared:
                    scored.append((-len(shared), row["line"], row, shared))
            scored.sort(key=lambda item: (item[0], item[1]))
            for _rank, _line, row, shared in scored[:PER_PASSAGE]:
                candidates.append({
                    "note": note["note"], "passage": passage["id"], "section": row["section"], "line": row["line"],
                    "quote": _cap(row["text"]), "reason": "shares " + ", ".join(shared[:6]),
                })
            if not scored:
                candidates.append({
                    "note": note["note"], "passage": passage["id"], "section": None, "line": None, "quote": None,
                    "reason": "no spec line shares its words",
                })
            if passage.get("answers"):
                for hit in match_answer(passage["answers"], [{"question": item.text} for item in asked]):
                    item = next(q for q in asked if q.text == hit["question"])
                    same = next((row for row in candidates if row["passage"] == passage["id"]
                                 and row["note"] == note["note"] and row["line"] == item.line), None)
                    if same is not None:
                        same["reason"] = "answers this open question; " + same["reason"]
                        continue
                    candidates.append({
                        "note": note["note"], "passage": passage["id"],
                        "section": found_title(spec_text, item.line) if item.line else None,
                        "line": item.line or None, "quote": _cap(("- " if item.line else "") + item.text),
                        "reason": "answers this open question",
                    })
    total_decisions, decisions = _decisions(state, topics)
    open_rows = [row for row in rows or [] if not row.ticked]
    spec_sections = [item.title for item in sp.sections(spec_text)]
    plan_sections = [item.title for item in sp.sections(plan_text)] if plan_text is not None else []
    return {
        "spec": slug,
        "counts": {
            "notes": len(packet_notes),
            "passages": sum(len(note["passages"]) for note in packet_notes),
            "spec_lines": len(lines),
            "candidates": len(candidates),
            "tasks": len(rows or []),
            "open_tasks": len(open_rows),
            "open_questions": len(asked),
            "decisions": total_decisions,
        },
        "notes": packet_notes,
        "sections": {"spec.md": spec_sections, "plan.md": plan_sections},
        "open_questions": [{"text": item.text, "line": item.line or None, "kind": item.kind, "tasks": list(item.tasks)}
                           for item in asked],
        "open_tasks": [{"id": row.id, "name": names.get(row.id, ""), "after": list(row.after)} for row in open_rows],
        "decisions": decisions,
        "candidates": candidates,
        "missing": sp.missing_refs(rows, asked),
    }


def build_sort(specs: list[dict], notes: list[dict], state: dict) -> dict:
    """The finder input for a link-notes read with no slug (2.0.0-alpha.31): the notes once, then each 2.0 spec.

    ``specs``: one dict per 2.0 spec with ``slug``, ``label``, ``spec_text``, ``plan_text``, ``tasks_text`` and
    ``questions``. The finder proposes the spec for each item, or none when no spec fits (the item is left for
    new-spec). Each spec entry is the one-spec input without the notes and the decisions.
    """
    entries = []
    decisions: list[dict] = []
    total = 0
    packet_notes: list[dict] = []
    for spec in specs:
        one = build(spec["slug"], notes, state, spec["spec_text"], spec["plan_text"], spec["tasks_text"],
                    spec["questions"])
        packet_notes = one.pop("notes")
        total = one["counts"]["decisions"]
        for row in one.pop("decisions"):
            if row not in decisions:
                decisions.append(row)
        one["label"] = spec["label"]
        entries.append(one)
    return {
        "mode": "sort",
        "counts": {"specs": len(entries), "notes": len(packet_notes),
                   "passages": sum(len(note["passages"]) for note in packet_notes), "decisions": total},
        "notes": packet_notes,
        "specs": entries,
        "decisions": decisions[:DECISION_CAP],
    }
