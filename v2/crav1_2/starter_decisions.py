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


def _key(text: object) -> str:
    return " ".join(str(text).split()).casefold()


def existing_note(state: dict, note: dict) -> dict | None:
    """The note in the log a plan note skipped as unchanged resolves to (2.0.0-alpha.19): the latest note of the
    same slug (numbered or not) that holds its passages' quotes."""
    import re  # noqa: PLC0415

    quotes = {str(item.get("quote") or "") for item in note["passages"] if isinstance(item, dict)}
    pattern = re.compile(rf"^\d{{4}}-\d{{2}}-\d{{2}}-{re.escape(note['slug'])}(?:-\d+)?$")
    found = [rec for rec in (state.get("notes") or {}).values()
             if pattern.fullmatch(rec["note"]) and quotes <= {item.get("quote") for item in rec.get("passage_list") or []}]
    return max(found, key=lambda rec: (rec.get("at") or "", rec["note"])) if found else None


def plan_decisions(payload: dict, notes: list[dict], skipped: list[dict],
                   state: dict | None = None) -> tuple[list[dict], list[dict], int]:
    """The decisions to write, the conflicts that open a question, and how many are already recorded.

    A decision whose note is skipped as unchanged is still planned (2.0.0-alpha.19), pointing at the note already
    in the log, unless the same question and pick are already recorded there: never dropped in silence."""
    slugs = {note["slug"]: note for note in notes}
    unchanged = {note["slug"]: note for note in skipped}
    live = {(_key(rec.get("question")), _key(rec.get("chosen"))) for rec in ((state or {}).get("decisions") or {}).values()
            if rec.get("made") and not rec.get("replaced_by")}
    out, already = [], 0
    for raw in payload.get("decisions") or []:
        slug = str(raw.get("note"))
        note = slugs.get(slug) or unchanged.get(slug)
        number = raw.get("passage")
        if note is None or type(number) is not int or not 1 <= number <= len(note["passages"]):
            raise EngineError("Refused: a decision names its note slug and passage number.")
        if slug in unchanged and (_key(raw.get("question")), _key(raw.get("chosen"))) in live:
            already += 1
            continue
        if not str(raw.get("why") or "").strip():
            raise EngineError("Refused: a passage with a pick and no recorded reason is a fact, not a decision.")
        options = list(raw.get("options") or [raw.get("chosen")])
        item = {"note": note["slug"], "passage": number, "question": raw.get("question"), "options": options,
                "chosen": raw.get("chosen"), "why": raw.get("why")}
        if len(options) < 2:
            item["no_alternative"] = event_types.NOT_RECORDED
        if raw.get("original_date"):
            item["original_date"] = raw["original_date"]
        if slug in unchanged:
            rec = existing_note(state or {}, note)
            quote = str(note["passages"][number - 1].get("quote") or "")
            pid = next((item["id"] for item in (rec or {}).get("passage_list") or [] if item.get("quote") == quote), None)
            if rec is None or pid is None:
                raise EngineError(f"Refused: the decision on note {slug} passage {number} points at a passage the "
                                  "log does not hold.")
            item["existing"] = f"{rec['note']}#{pid}"
        # Shape check now, so the preview never offers a decision the log would refuse.
        trial = {**item, "decision": new_id("decision")}
        trial.pop("note")
        trial.pop("passage")
        trial.pop("existing", None)

        def named(message: str, raw: dict = raw, slug: str = slug, number: int = number) -> None:
            # The refusal names the decision and its pick (2.0.0-alpha.20).
            raise EngineError(f"Refused: the decision \"{raw.get('question')}\" (note {slug} passage {number}, pick "
                              f"\"{raw.get('chosen')}\"): {message}")

        event_types.validate("decision.made", trial, named)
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
    return kept, conflicts, already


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
        data = {key: item[key] for key in ("question", "options", "chosen", "why", "no_alternative", "original_date")
                if key in item}
        data["decision"] = new_id("decision")
        if item.get("existing"):
            data["source"] = item["existing"]  # its note is in the log already (2.0.0-alpha.19)
        else:
            data["source"] = f"{note_ids[item['note']]}#{passage_id(passages[item['note']], plan, item, hidden)}"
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
