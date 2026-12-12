"""The starter's imported decisions (2.0.0-alpha.14, moved out of starter_apply in 2.0.0-alpha.18).

A decision is a passage that states a pick and its reason. The preview lists each; the yes writes one
``decision.made`` per confirmed decision, with the note passage as its source, and replaces an older one on the
same question. Two picks on one question with no date to order them open a question instead.
"""

from __future__ import annotations

from crav1_2 import event_types
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.schema import now_utc


def plan_decisions(payload: dict, notes: list[dict], skipped: list[str]) -> tuple[list[dict], list[dict]]:
    slugs = {note["slug"]: note for note in notes}
    out = []
    for raw in payload.get("decisions") or []:
        if str(raw.get("note")) in skipped:
            continue  # its note is unchanged since the last run, which imported it
        note = slugs.get(str(raw.get("note")))
        number = raw.get("passage")
        if note is None or type(number) is not int or not 1 <= number <= len(note["passages"]):
            raise EngineError("Refused: a decision names its note slug and passage number.")
        if not str(raw.get("why") or "").strip():
            raise EngineError("Refused: a passage with a pick and no recorded reason is a fact, not a decision.")
        options = list(raw.get("options") or [raw.get("chosen")])
        item = {"note": note["slug"], "passage": number, "question": raw.get("question"), "options": options,
                "chosen": raw.get("chosen"), "why": raw.get("why")}
        if len(options) < 2:
            item["no_alternative"] = event_types.NOT_RECORDED
        if raw.get("original_date"):
            item["original_date"] = raw["original_date"]
        # Shape check now, so the preview never offers a decision the log would refuse.
        trial = {**item, "decision": new_id("decision")}
        trial.pop("note")
        trial.pop("passage")
        event_types.validate("decision.made", trial, _refuse)
        out.append(item)
    kept, conflicts = [], []
    groups: dict[str, list[dict]] = {}
    for item in out:
        groups.setdefault(" ".join(str(item["question"]).split()).casefold(), []).append(item)
    for group in groups.values():
        picks = {str(item["chosen"]).strip().casefold() for item in group}
        dates = [item.get("original_date") for item in group]
        if len(group) > 1 and len(picks) > 1 and (None in dates or len(set(dates)) < len(dates)):
            # No date settles which is newest: a question opens and neither is written.
            conflicts.append({"text": f"Two sources decide \"{group[0]['question']}\" differently. Which one stands?",
                              "where": ", ".join(f"note {item['note']} passage {item['passage']}" for item in group)})
            continue
        group.sort(key=lambda item: item.get("original_date") or "")
        for older, newer in zip(group, group[1:]):
            newer["replaces_plan"] = older
        kept.extend(group)
    return kept, conflicts


def _refuse(message: str) -> None:
    raise EngineError(f"Refused: {message}")


def event(kind: str, data: dict) -> dict:
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def decision_events(plan: dict, note_ids: dict, passages: dict, state: dict, hidden) -> list[dict]:
    """One decision.made per confirmed decision; an older one on the same question is replaced."""
    live = {" ".join(str(rec.get("question")).split()).casefold(): did for did, rec in state["decisions"].items()
            if rec.get("made") and not rec.get("design") and not rec.get("replaced_by")}
    minted: dict[int, str] = {}
    events = []
    for item in plan["decisions"]:
        pid = passage_id(passages[item["note"]], plan, item, hidden)
        data = {key: item[key] for key in ("question", "options", "chosen", "why", "no_alternative", "original_date")
                if key in item}
        data["decision"] = new_id("decision")
        data["source"] = f"{note_ids[item['note']]}#{pid}"
        minted[id(item)] = data["decision"]
        older = minted.get(id(item.get("replaces_plan"))) if item.get("replaces_plan") else None
        older = older or live.get(" ".join(str(item["question"]).split()).casefold())
        if older:
            data["replaces"] = older
        events.append(event("decision.made", data))
        if older:
            events.append(event("decision.superseded", {"decision": older, "by": data["decision"]}))
    return events


def passage_id(written: list[dict], plan: dict, item: dict, hidden) -> str:
    note = next(note for note in plan["notes"] if note["slug"] == item["note"])
    quote = str(note["passages"][item["passage"] - 1].get("quote") or "")
    clean = hidden.text((note["slug"], "passage", item["passage"], "quote"), quote)
    for passage in written:
        if passage.get("quote") in (quote, clean):
            return passage["id"]
    if item["passage"] <= len(written):
        return written[item["passage"] - 1]["id"]
    raise EngineError("Refused: a decision's passage was dropped from its note.")
