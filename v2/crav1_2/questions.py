"""Open questions, from the event log, and the match of an answer to them by the question's words.

Since 2.0.0-alpha.35 ``open_questions`` reads the log only: ``question.opened`` minus ``question.answered``, per
spec slug, per design topic, or every open one. No reader opens ``spec.md`` to find an open question.

A match is recorded. The question stays open. link-to-spec closes it later.
"""

from __future__ import annotations

import re
from pathlib import Path

_STOP = {
    "a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "is", "are",
    "was", "were", "be", "who", "how", "what", "when", "where", "which", "does",
    "do", "did", "will", "with", "from", "that", "this", "into", "not", "can",
    "before", "after", "about", "than", "then", "them", "they", "their",
}


def open_questions(repo: Path | None = None, *, state: dict | None = None, slug: str | None = None,
                   design: str | None = None) -> list[dict]:
    """The open questions on the log, oldest first; with ``slug`` one spec's, with ``design`` one topic's.

    Each row: ``id``, ``question`` (its text), ``spec`` (the slug, or None), ``design`` (the topic, or None),
    ``who``, ``holds`` (the live holds) and ``matches`` (the passages matched to it). ``design`` is a design id
    or its topic.
    """
    from crav1_2 import view_model as vm  # noqa: PLC0415  view_model reads the fold

    if state is None:
        from crav1_2.fold import fold_events  # noqa: PLC0415
        from crav1_2.repo import read_events  # noqa: PLC0415

        state = fold_events(read_events(repo))
    slugs = {rec["slice"]: name for name, rec in vm.slices_by_slug(state).items()}
    designs = state.get("designs") or {}
    found = []
    for rec in (state.get("questions") or {}).values():
        if rec.get("status") == "answered" or rec.get("missing") or not rec.get("text"):
            continue
        spec = slugs.get(rec.get("slice"))
        topic = (designs.get(rec.get("design")) or {}).get("topic") if rec.get("design") else None
        if slug is not None and spec != slug:
            continue
        if design is not None and design not in (rec.get("design"), topic):
            continue
        found.append({"id": rec["question"], "question": rec["text"], "spec": spec, "design": topic,
                      "design_id": rec.get("design"), "who": rec.get("who"), "holds": list(rec.get("holds") or []),
                      "matches": list(rec.get("matches") or []), "at": rec.get("at", "")})
    found.sort(key=lambda row: (row["at"], row["id"]))
    return found


def match_answer(text: str, questions: list[dict]) -> list[dict]:
    """The best word-overlap matches. An empty list is no match, not a guess."""
    scored = []
    for item in questions:
        ratio, shared = _score(text, item["question"])
        if ratio <= 0 or shared < 2 and _significant(item["question"]) and len(_significant(item["question"])) > 2:
            continue
        words = _significant(item["question"])
        if not words:
            continue
        if len(words) <= 2 and shared != len(words):
            continue
        if len(words) > 2 and (shared < 2 or shared / len(words) < 0.5):
            continue
        scored.append((shared / len(words), shared, item))
    if not scored:
        return []
    best = max(item[0] for item in scored)
    return [item[2] for item in scored if item[0] == best]


def _significant(text: str) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9]+", text.lower()) if len(word) >= 4 and word not in _STOP]


def _score(answer: str, question: str) -> tuple[float, int]:
    words = _significant(question)
    if not words:
        return 0.0, 0
    shared = [word for word in words if word in set(_significant(answer))]
    return len(shared) / len(words), len(shared)
