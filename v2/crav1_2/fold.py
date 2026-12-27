"""Fold events into state.

Exact duplicate ids are dropped. Two different bodies that share an id keep
one id and give the others a run suffix. The suffix is chosen by sorting, so
the same set folds to the same state in any merge order. Application order is
the true order of ``crav1_2.order``: the ``after`` chain, then (UTC time, id)
between events that did not see each other. Never file order.
"""

from __future__ import annotations

import copy
import hashlib

from crav1_2 import fold_types
from crav1_2.events import canonical
from crav1_2.ids import is_id, legacy_ids
from crav1_2.order import true_order
from crav1_2.version import SCHEMA


def empty_state() -> dict:
    return {
        "schema": SCHEMA,
        "notes": {},
        "facts": {},
        "gaps": {},
        "cards": {},
        "decisions": {},
        "assumptions": {},
        "items": {},
        "runs": {},
        "answers": [],
        "reads": {},
        "parts": {},
        "legacy_ids": {},
        **fold_types.empty(),
        "dropped_duplicate_ids": [],
        "disambiguated": [],
    }


def fold_events(events: list[dict]) -> dict:
    return fold_marked(events)[0]


def fold_marked(events: list[dict]) -> tuple[dict, dict[str, int], list[str]]:
    """The state, when each decision last moved (by position), and the event ids in true order.

    The snapshot cache keeps the last two so it can fold new events onto a saved state.
    """
    copied = [copy.deepcopy(event) for event in events]
    unique, dropped, disambiguated = _dedup(copied)
    # The after chain decides the order; (UTC time, id) only between events that did not see each other.
    unique = true_order(unique)
    state = empty_state()
    state["dropped_duplicate_ids"] = dropped
    state["disambiguated"] = disambiguated
    state["legacy_ids"] = legacy_ids(unique)
    moved: dict[str, int] = {}
    _fold_into(state, unique, 0, moved)
    return state, moved, [event["id"] for event in unique]


def fold_more(state: dict, moved: dict[str, int], start: int, events: list[dict]) -> dict:
    """Fold events that all come after the saved state, in true order, onto a copy of it."""
    state = copy.deepcopy(state)
    events = [copy.deepcopy(event) for event in events]
    for old, new in legacy_ids(events).items():
        state["legacy_ids"].setdefault(old, new)
    _fold_into(state, events, start, moved)
    return state


def _fold_into(state: dict, events: list[dict], start: int, moved: dict[str, int]) -> None:
    for index, event in enumerate(events, start):
        _touch_run(state, event)
        fold_types.decision_moved(event, index, moved)
        if fold_types.handles(event["type"]):
            fold_types.apply(state, event, index, moved)
        elif event["type"] == "answer.matched" and is_id(event["data"]["question"], "question"):
            fold_types.answer_by_id(state, event)
        else:
            _apply(state, event)
            fold_types.note_swept(state, event, index)
    fold_types.finish(state, moved)


def _dedup(events: list[dict]) -> tuple[list[dict], list[str], list[dict]]:
    groups: dict[str, list[dict]] = {}
    for event in events:
        groups.setdefault(event["id"], []).append(event)
    dropped: list[str] = []
    unique_groups: dict[str, list[dict]] = {}
    for eid, group in groups.items():
        seen = set()
        unique = []
        for event in group:
            key = canonical(event)
            if key in seen:
                dropped.append(eid)
                continue
            seen.add(key)
            unique.append(event)
        unique_groups[eid] = sorted(unique, key=lambda event: (event.get("run", ""), canonical(event)))
    used = {eid for eid, group in unique_groups.items()}
    assigned = []
    disambiguated = []
    for eid in sorted(unique_groups):
        group = unique_groups[eid]
        for index, event in enumerate(group):
            body = copy.deepcopy(event)
            if index == 0:
                assigned.append(body)
                continue
            digest = hashlib.sha256(canonical(event).encode("utf-8")).hexdigest()[:6]
            run = event.get("run")
            candidate = f"{eid}-{run}" if run else f"{eid}-{digest}"
            if candidate in used:
                candidate = f"{eid}-{run}-{digest}"
            if candidate in used:
                candidate = f"{eid}-{digest}"
            used.add(candidate)
            body["id"] = candidate
            disambiguated.append({"from": eid, "to": candidate, "run": run})
            assigned.append(body)
    disambiguated.sort(key=lambda item: item["to"])
    return assigned, sorted(set(dropped)), disambiguated


def _touch_run(state: dict, event: dict) -> None:
    if not event.get("run"):
        return
    state["runs"].setdefault(
        event["run"],
        {"run": event["run"], "status": "open", "step": "", "left": [], "at": event["at"]},
    )


def _apply(state: dict, event: dict) -> None:
    kind = event["type"]
    data = event["data"]
    if kind == "note.added":
        rec = {
            "note": data["note"],
            "kinds": list(data["kinds"]),
            "date": data["date"],
            "files": list(data["files"]),
            "from_sources": data["from_sources"],
            "passages": data["passages"],
            "at": event["at"],
        }
        for key in (
            "title", "added_by", "added", "passage_list", "know",
            "vendor", "captured_from", "session_id", "quotes", "redactions", "design", "read_commit",
            "copies_changed",
        ):
            if key in data:
                rec[key] = copy.deepcopy(data[key])
        # Where each passage points (2.0.0-alpha.19) folds onto the passage: repo and commit, or a stored copy.
        for passage in rec.get("passage_list") or []:
            where = (data.get("located") or {}).get(passage.get("id"))
            if where:
                passage.update({key: where[key] for key in ("repo", "commit", "copy") if key in where})
                if "lines" in where:
                    passage["copy_lines"] = where["lines"]
        state["notes"][data["note"]] = rec
        return
    if kind == "note.extended":
        rec = state["notes"].get(data["note"])
        if rec is None:
            rec = {
                "note": data["note"],
                "kinds": ["session"],
                "date": data["note"][:10],
                "files": [],
                "from_sources": None,
                "passages": 0,
                "passage_list": [],
                "missing": True,
                "at": event["at"],
            }
            state["notes"][data["note"]] = rec
        rec.setdefault("passage_list", [])
        rec["passage_list"].extend(copy.deepcopy(data["passage_list"]))
        rec["passages"] = len(rec["passage_list"])
        for name in data.get("files") or []:
            if name not in rec.setdefault("files", []):
                rec["files"].append(name)
        for passage in rec["passage_list"]:
            # A passage already in the note, found in a copy stored later (2.0.0-alpha.20).
            where = (data.get("located") or {}).get(passage.get("id"))
            if where:
                passage["copy"] = where["copy"]
                if "lines" in where:
                    passage["copy_lines"] = where["lines"]
        if data.get("know_replaced"):
            # A changed know block replaces the earlier one with its heading (2.0.0-alpha.20).
            gone = {" ".join(heading.split()).casefold() for heading in data["know_replaced"]}
            rec["know"] = [block for block in rec.get("know") or []
                           if " ".join(str(block.get("heading")).split()).casefold() not in gone]
        if data.get("know"):
            rec.setdefault("know", [])
            rec["know"].extend(copy.deepcopy(data["know"]))
        if data.get("read_commit"):
            rec["read_commit"] = data["read_commit"]
        if data.get("copies_changed"):
            # A copy stored later that is not the untouched original (2.0.0-alpha.49).
            rec.setdefault("copies_changed", [])
            rec["copies_changed"].extend(copy.deepcopy(data["copies_changed"]))
        return
    if kind == "note.read":
        state["reads"][f"{data['note']}|{data['spec']}"] = {
            "note": data["note"],
            "spec": data["spec"],
            "at": event["at"],
        }
        return
    if kind == "answer.matched":
        state["answers"].append({
            "note": data["note"],
            "passage": data["passage"],
            "spec": data["spec"],
            "question": data["question"],
            "at": event["at"],
            "run": event.get("run"),
        })
        return
    if kind == "fact.cited":
        state["facts"][data["fact"]] = {
            "fact": data["fact"],
            "note": data["note"],
            "passage": data["passage"],
            "quote": data["quote"],
            "weak": data["weak"],
            "at": event["at"],
        }
        return
    if kind == "gap.found":
        state["gaps"][data["gap"]] = {**copy.deepcopy(data), "at": event["at"]}
        return
    if kind == "card.asked":
        state["cards"][data["card"]] = {**copy.deepcopy(data), "at": event["at"]}
        return
    if kind == "decision.recorded":
        state["decisions"][data["decision"]] = {
            **copy.deepcopy(data),
            "at": event["at"],
            "superseded_by": None,
        }
        return
    if kind == "decision.superseded":
        rec = state["decisions"].get(data["decision"])
        if rec is None:
            rec = state["decisions"][data["decision"]] = {
                "decision": data["decision"],
                "superseded_by": data["by"],
                "at": event["at"],
                "missing": True,
            }
        else:
            rec["superseded_by"] = data["by"]
            rec["superseded_at"] = event["at"]
        if is_id(data["decision"], "decision"):
            # A design decision keeps every replacement; the clash rule reads them (2.0.0-alpha.13).
            fold_types.superseded(rec, data["by"])
        return
    if kind == "assumption.recorded":
        state["assumptions"][data["assumption"]] = {
            **copy.deepcopy(data),
            "at": event["at"],
            "closed_by": None,
        }
        return
    if kind == "assumption.closed":
        rec = state["assumptions"].get(data["assumption"])
        if rec is None:
            state["assumptions"][data["assumption"]] = {
                "assumption": data["assumption"],
                "closed_by": data["by"],
                "at": event["at"],
                "missing": True,
            }
        else:
            rec["closed_by"] = data["by"]
            rec["closed_at"] = event["at"]
        return
    if kind == "item.linked":
        state["items"][data["item"]] = {**copy.deepcopy(data), "at": event["at"], "unlinked": None}
        return
    if kind == "item.updated":
        rec = state["items"].get(data["item"])
        if rec is None or rec.get("missing"):
            state["items"][data["item"]] = {
                "item": data["item"],
                "text": data["text"],
                "refs": list(data["refs"]),
                "at": event["at"],
                "missing": True,
                "unlinked": None,
            }
        else:
            rec["text"] = data["text"]
            rec["refs"] = list(data["refs"])
            rec["updated_at"] = event["at"]
        return
    if kind == "item.unlinked":
        rec = state["items"].get(data["item"])
        if rec is None:
            state["items"][data["item"]] = {
                "item": data["item"],
                "unlinked": data["reason"],
                "at": event["at"],
                "missing": True,
            }
        else:
            rec["unlinked"] = data["reason"]
            rec["unlinked_at"] = event["at"]
        return
    if kind == "run.parked":
        _set_run(state, event, "parked")
        return
    if kind == "run.ended":
        _set_run(state, event, "ended")
        return
    if kind in {"part.started", "part.finished", "part.reopened"}:
        _apply_part(state, event)


def part_key(flow: str, spec: str, part: str) -> str:
    return f"{flow}|{spec}|{part}"


def _apply_part(state: dict, event: dict) -> None:
    """A part's state comes from its events, in (time, id) order. The newest event wins.

    ``finished`` keeps the fingerprints of that finish. ``reopened`` keeps the
    last finish's fingerprints, so a plan can still say what changed since.
    """
    data = event["data"]
    key = part_key(data["flow"], data["spec"], data["part"])
    rec = state["parts"].setdefault(key, {
        "flow": data["flow"],
        "spec": data["spec"],
        "part": data["part"],
        "state": "",
        "at": event["at"],
        "finished_at": None,
        "inputs": {},
        "outputs": {},
        "reopened": None,
        "events": 0,
    })
    rec["events"] += 1
    rec["at"] = event["at"]
    if event["type"] == "part.started":
        rec["state"] = "started"
        return
    if event["type"] == "part.finished":
        rec["state"] = "finished"
        rec["finished_at"] = event["at"]
        rec["inputs"] = dict(data["inputs"])
        rec["outputs"] = dict(data["outputs"])
        rec["reopened"] = None
        # 2.0.0-alpha.34: the part's handover for the next part's fresh worker (absent on older finishes).
        rec["handover"] = data.get("handover")
        return
    rec["state"] = "reopened"
    reopened = {"reason": data["reason"], "at": event["at"]}
    if data.get("finding"):
        reopened["finding"] = dict(data["finding"])
    rec["reopened"] = reopened


def _set_run(state: dict, event: dict, status: str) -> None:
    run = event.get("run") or event["id"]
    state["runs"][run] = {
        "run": run,
        "status": status,
        "step": event["data"]["step"],
        "left": list(event["data"]["left"]),
        "at": event["at"],
    }
