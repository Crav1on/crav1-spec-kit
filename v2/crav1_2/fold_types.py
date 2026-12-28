"""Fold the 2.0.0-alpha.11 event types into state.

Events arrive in true order (``crav1_2.order``). Each item is keyed by its id;
labels come from the creating event and from ``item.renamed``. Derived states
are never written as events:

- a pull request merged more than once (seen in git, then confirmed by the
  host) folds to one merge that keeps every ``seen`` value;
- a claim past its ``until`` counts as gone (``active_claims``), with no
  clean-up event;
- a stage needs another look when a decision it reads changed its pick after
  the stage's last settle; ``needs_look`` names them (2.0.0-alpha.16). A
  rename changes the label only, and a wording-only replacement moves
  nothing. A legacy decision (``D-0001``, link-to-spec) moves on
  ``decision.recorded`` and ``decision.superseded`` as before. A real change
  of the topic's end state marks every settled stage of it as well.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from crav1_2 import spec_lifecycle
from crav1_2.event_types import REVIEW_KINDS, TYPES
from crav1_2.ids import is_id

STATE_KEYS = (
    "slices", "tasks", "branches", "prs", "questions", "approvals",
    "claims", "todos", "designs", "stages", "labels",
    # Questions a captured source asks of the user, and note marks by note id (2.0.0-alpha.29).
    "asked", "marks",
    # Environment marks by host, kind and name, and promotion lines by repo, pipeline, environment and branch
    # (2.0.0-alpha.30).
    "envs", "promotion",
    # Review runs and their findings, by id (2.0.0-alpha.33); the latest record of a finding wins.
    "reviews", "findings",
    # Nominated items for the fix queue, by id (2.0.0-alpha.37); the latest record of a nomination wins.
    "nominations",
    # Test suggestions, by id (2.0.0-alpha.38); the latest record of a suggestion wins.
    "suggestions",
    # Pull request threads, by "<pr id> <thread>" (2.0.0-alpha.39); the latest record of a thread wins.
    "threads",
    # Work items on the board, by slice id (2.0.0-alpha.45): {"feature": link, "tasks": {task id: link}}. The latest
    # link of a spec or a task wins.
    "workitems",
)
# Which state map holds an item of each id kind, for item.renamed.
_MAP = {
    "slice": "slices", "task": "tasks", "branch": "branches", "pr": "prs", "question": "questions",
    "approval": "approvals", "claim": "claims", "todo": "todos", "design": "designs", "stage": "stages",
    "decision": "decisions", "asked": "asked", "review": "reviews", "finding": "findings",
    "nomination": "nominations", "suggestion": "suggestions",
}


def thread_key(pr: str, thread: object) -> str:
    """The key of one pull request thread in the folded ``threads`` (2.0.0-alpha.39)."""
    return f"{pr} {thread}"


def empty() -> dict:
    return {key: {} for key in STATE_KEYS}


def handles(kind: str) -> bool:
    return kind in TYPES


def apply(state: dict, event: dict, index: int, moved: dict[str, int]) -> None:
    """Apply one new-type event. ``moved`` collects when each decision last moved, by position."""
    kind = event["type"]
    data = copy.deepcopy(event["data"])
    at = event["at"]
    if kind == "slice.created":
        # A lifecycle event that came first (a log merged out of order) keeps its state (2.0.0-alpha.32).
        prior = state["slices"].get(data["slice"]) or {}
        kept = {key: prior[key] for key in ("state", "parked", "resumed", "retired") if key in prior}
        state["slices"][data["slice"]] = {**data, "at": at, **kept}
    elif kind in spec_lifecycle.TYPES:
        # The spec lifecycle (2.0.0-alpha.32): active, parked or retired; nothing is deleted.
        spec_lifecycle.fold(state, kind, data, at, index)
    elif kind == "item.renamed":
        _rename(state, data["item"], data["label"], at)
    elif kind == "task.created":
        state["tasks"][data["task"]] = {
            "task": data["task"], "slice": data["slice"], "label": data["label"],
            "after_tasks": data.get("after_tasks", []), "links": [], "done": False, "step": data.get("step"),
            # covers, checks and files (2.0.0-alpha.36); the kind is derived from checks (task_fields.kind).
            "covers": data.get("covers", []), "checks": data.get("checks", []), "files": data.get("files", []),
            # C071: the named checks and the owner of a production write, from plan write.
            "verify_note": data.get("verify_note"), "owner": data.get("owner"),
            "removed": None, "verify": None, "at": at,
        }
    elif kind.startswith("task.") or kind == "verify.recorded":
        _task(state, kind, data, at)
    elif kind == "branch.created":
        state["branches"][data["branch"]] = {**data, "deleted": None, "at": at}
    elif kind == "branch.deleted":
        rec = state["branches"].setdefault(data["branch"], {"branch": data["branch"], "missing": True, "deleted": None})
        rec["deleted"] = _seen_list(rec.get("deleted"), data["seen"], at)
    elif kind == "pr.opened":
        state["prs"][data["pr"]] = {**data, "state": "open", "merged": None, "closed": None, "at": at}
    elif kind == "pr.merged":
        rec = _pr(state, data["pr"])
        merged = rec.get("merged") or {"commit": data["commit"], "on": data["on"], "seen": [], "at": at}
        if data["seen"] not in merged["seen"]:
            merged["seen"].append(data["seen"])
        rec["merged"] = merged
        rec["state"] = "merged"
    elif kind == "pr.closed":
        rec = _pr(state, data["pr"])
        rec["closed"] = {key: data[key] for key in ("reason", "by", "seen") if key in data} | {"at": at}
        if rec["state"] != "merged":
            rec["state"] = "closed"
    elif kind == "review.posted":
        # A list per pull request, oldest first (2.0.0-alpha.24). Only a review or a re-review counts (alpha.39).
        if data.get("kind") in REVIEW_KINDS:
            rec = _pr(state, data["pr"])
            rec.setdefault("reviews", []).append({**data, "at": at})
    elif kind == "thread.recorded":
        # The latest record of a thread wins (2.0.0-alpha.39, A9 D2); records counts how many there were.
        key = thread_key(data["pr"], data["thread"])
        before = state["threads"].get(key) or {}
        state["threads"][key] = {**data, "at": at, "for": event.get("for"),
                                 "records": int(before.get("records") or 0) + 1}
    elif kind == "workitem.linked":
        # A work item on the board (2.0.0-alpha.45): the latest link of a spec (kind feature) or a task (kind child)
        # wins; links counts how many records there were.
        rec = state["workitems"].setdefault(data["slice"], {"feature": None, "tasks": {}})
        link = {**data, "at": at, "for": event.get("for")}
        if data["kind"] == "feature":
            link["links"] = int((rec["feature"] or {}).get("links") or 0) + 1
            rec["feature"] = link
        else:
            link["links"] = int((rec["tasks"].get(data["task"]) or {}).get("links") or 0) + 1
            rec["tasks"][data["task"]] = link
    elif kind == "question.opened":
        # A hold that came first (a log merged out of order) stays on the question (2.0.0-alpha.35).
        prior = state["questions"].get(data["question"]) or {}
        state["questions"][data["question"]] = {
            **data, "status": "open", "matches": [], "answer": None, "refs": [], "at": at,
            "holds": list(prior.get("holds") or []), "lifted": list(prior.get("lifted") or []),
        }
        if data.get("design"):
            _touch_design(state, data["design"], index)
    elif kind == "question.answered":
        rec = _question(state, data["question"])
        rec.update(status="answered", answer=data["answer"], refs=data.get("refs", []), answered_at=at)
    elif kind == "question.held":
        # A hold (2.0.0-alpha.35, decision 42): one per scope; holding the same scope again replaces it.
        rec = _question(state, data["question"])
        holds = [hold for hold in rec.get("holds") or [] if hold["scope"] != data["scope"]]
        holds.append({**{key: data[key] for key in ("scope", "waits_for") if key in data}, "at": at,
                      "position": index})
        rec["holds"] = holds
    elif kind == "question.unheld":
        # Every hold of the question is lifted, or with scope (2.0.0-alpha.47) only that one; the lifted ones are
        # kept with how and when.
        rec = _question(state, data["question"])
        lifted = list(rec.get("lifted") or [])
        holds = rec.get("holds") or []
        gone = [hold for hold in holds if "scope" not in data or hold["scope"] == data["scope"]]
        lifted += [{**hold, "how": data["how"], "lifted_at": at} for hold in gone]
        rec["holds"] = [hold for hold in holds if hold not in gone]
        rec["lifted"] = lifted
    elif kind == "approval.requested":
        state["approvals"][data["approval"]] = {**data, "recorded": None, "at": at}
    elif kind == "approval.recorded":
        rec = state["approvals"].setdefault(data["approval"], {"approval": data["approval"], "holds": [], "missing": True})
        yes = {**{key: data[key] for key in ("role", "who", "quote", "source", "said_on", "accepted_by",
                                             "accepted_on") if key in data}, "at": at}
        if rec.get("role") and " ".join(rec["role"].split()).casefold() != " ".join(data["role"].split()).casefold():
            # One role's yes never clears another role's approval (2.0.0-alpha.35, C046): kept, not counted.
            rec.setdefault("other_roles", []).append(yes)
        elif not rec.get("recorded"):
            rec["recorded"] = yes
    elif kind == "approval.cleared":
        # C046 (1.x `Cleared:`): the recorded yes no longer counts and is kept as voided; the hold is back.
        rec = state["approvals"].setdefault(data["approval"], {"approval": data["approval"], "holds": [], "missing": True})
        mark = {"on": data["on"], "why": data["why"], "at": at}
        if rec.get("recorded"):
            rec.setdefault("voided", []).append({**rec["recorded"], "cleared": mark})
        rec["recorded"] = None
        rec.setdefault("cleared", []).append(mark)
    elif kind == "approval.skipped":
        # C046: a gate that did not wait releases the hold on the tasks it names; it is not the yes.
        rec = state["approvals"].setdefault(data["approval"], {"approval": data["approval"], "holds": [], "missing": True})
        rec.setdefault("skipped", []).append({**data, "at": at})
    elif kind == "claim.taken":
        rec = state["claims"].get(data["claim"])
        if rec is None or rec.get("released"):
            state["claims"][data["claim"]] = {**data, "released": None, "at": at}
        else:
            # Taking the same claim again renews it.
            rec.update({key: data[key] for key in ("branch", "tasks", "owner", "until")})
            rec["renewed_at"] = at
    elif kind == "claim.released":
        rec = state["claims"].setdefault(data["claim"], {"claim": data["claim"], "missing": True})
        rec["released"] = {"why": data["why"], "at": at}
    elif kind == "todo.added":
        state["todos"][data["todo"]] = {**data, "closed": None, "at": at}
    elif kind == "todo.closed":
        rec = state["todos"].setdefault(data["todo"], {"todo": data["todo"], "missing": True})
        rec["closed"] = {"why": data["why"], "at": at}
    elif kind == "todo.reopened":
        rec = state["todos"].setdefault(data["todo"], {"todo": data["todo"], "missing": True})
        rec["closed"] = None
    elif kind == "design.opened":
        rec = state["designs"].get(data["design"])
        if rec is None or rec.get("missing"):
            state["designs"][data["design"]] = {**(rec or {}), **data, "at": at}
            state["designs"][data["design"]].pop("missing", None)
        elif data.get("end_state") and data["end_state"] != rec.get("end_state"):
            # A later end state (2.0.0-alpha.13): the topic keeps its id, notes and decisions.
            if rec.get("end_state") and not same_text(data["end_state"], rec["end_state"]):
                # A real change reopens the topic's settled stages (2.0.0-alpha.16); case and spaces do not.
                rec["end_state_moved"] = index
            rec["end_state"] = data["end_state"]
            rec["end_state_at"] = at
        _touch_design(state, data["design"], index)
    elif kind == "decision.made":
        _made(state, data, at, index, moved)
    elif kind == "note.captured":
        rec = _touch_design(state, data["design"], index)
        rec.setdefault("notes", []).append({"kind": data["kind"], "text": data["text"], "at": at, "position": index})
    elif kind == "design.parked":
        rec = _touch_design(state, data["design"], index)
        rec["parked"] = {"where": data["where"], "at": at, "position": index}
    elif kind == "design.went_ahead":
        # The decisions that stood at this go-ahead are the accepted ones; a later new pick is a reversal.
        rec = _touch_design(state, data["design"], index)
        accepted = sorted(did for did, other in state["decisions"].items()
                          if live(other) and other.get("design") == data["design"])
        rec.setdefault("went_ahead", []).append({**data, "at": at, "position": index, "decisions": accepted})
    elif kind == "design.pr":
        # A design topic's pull request (2.0.0-alpha.40): one row per number, the latest record of it wins.
        rec = _touch_design(state, data["design"], index)
        prs = [row for row in rec.get("prs") or [] if row["pr"] != data["pr"]]
        rec["prs"] = [*prs, {**data, "at": at, "position": index}]
    elif kind == "asked.opened":
        # A question a captured source asks of the user (2.0.0-alpha.29): open until answered or skipped.
        state["asked"][data["asked"]] = {**data, "status": "open", "closed": None, "at": at}
    elif kind == "asked.closed":
        rec = state["asked"].setdefault(data["asked"], {"asked": data["asked"], "status": "open", "missing": True})
        rec["status"] = data["how"]
        rec["closed"] = {"how": data["how"], "at": at}
    elif kind == "nomination.recorded":
        # The latest record of a nomination wins (2.0.0-alpha.37: the confirmed cause, then the fix picked);
        # first_at and position keep when it was first nominated, so the fix queue stays oldest first.
        before = state["nominations"].get(data["nomination"]) or {}
        state["nominations"][data["nomination"]] = {
            **data, "at": at, "first_at": before.get("first_at") or at,
            "position": before.get("position", index), "closed": before.get("closed"),
            "records": int(before.get("records") or 0) + 1}
    elif kind == "suggestion.recorded":
        # The latest record of a suggestion wins (2.0.0-alpha.38): kept, dismissed, kept again by bring-back.
        before = state["suggestions"].get(data["suggestion"]) or {}
        state["suggestions"][data["suggestion"]] = {
            **data, "at": at, "first_at": before.get("first_at") or at, "position": before.get("position", index),
            "history": list(before.get("history") or []) + [{"state": data["state"], "at": at}]}
    elif kind == "nomination.closed":
        # nominate dismiss, or (how fixed) only the shared close-check of 2.0.0-alpha.38.
        rec = state["nominations"].setdefault(data["nomination"], {"nomination": data["nomination"],
                                                                   "missing": True})
        rec["closed"] = {key: data[key] for key in ("how", "into") if key in data}
        rec["closed"]["at"] = at
    elif kind == "note.marked":
        # A note mark (2.0.0-alpha.29): kept by note id, once per mark and value, oldest first.
        rows = state["marks"].setdefault(data["note"], [])
        if not any(row["mark"] == data["mark"] and row["value"] == data["value"] for row in rows):
            rows.append({"mark": data["mark"], "value": data["value"], "at": at})
    elif kind == "env.marked":
        # The latest mark of one environment wins (2.0.0-alpha.30); first_at keeps when it was first seen.
        key = env_key(data)
        before = state["envs"].get(key) or {}
        state["envs"][key] = {**data, "at": at, "first_at": before.get("first_at", at)}
    elif kind == "promotion.lined":
        # One line per repo, pipeline, environment and branch; the latest wins (its order may move).
        state["promotion"][line_key(data)] = {**data, "at": at}
    elif kind == "review.ran":
        # One review run (2.0.0-alpha.33): the check, the target, the agent.
        state["reviews"][data["review"]] = {**data, "at": at, "position": index}
    elif kind == "finding.recorded":
        # The latest record of a finding wins (struck, then kept again by bring-back); first_at keeps its day.
        before = state["findings"].get(data["finding"]) or {}
        history = list(before.get("history") or []) + [{"state": data["state"], "at": at,
                                                         **({"why": data["why"]} if data.get("why") else {})}]
        state["findings"][data["finding"]] = {**data, "at": at, "position": index, "history": history,
                                              "first_at": before.get("first_at") or at,
                                              "closed": before.get("closed")}
    elif kind == "finding.closed":
        # Only the shared close-check writes it (2.0.0-alpha.38); the fold keeps it on the finding.
        rec = state["findings"].setdefault(data["finding"], {"finding": data["finding"], "missing": True,
                                                             "history": []})
        rec["closed"] = {"how": data["how"], "at": at}
    elif kind == "policy.set":
        # The latest policy wins (2.0.0-alpha.14); the log keeps the history.
        state["policy"] = {**data, "at": at, "position": index}
    elif kind == "stage.defined":
        state["stages"][data["stage"]] = {**data, "settled": None, "at": at, "position": index}
        _touch_design(state, data["design"], index)
    elif kind == "stage.changed":
        rec = state["stages"].setdefault(data["stage"], {"stage": data["stage"], "settled": None, "missing": True})
        rec["reads"] = data["reads"]
        # New reads need a new settle: the old one did not cover them (2.0.0-alpha.16).
        rec["settled"] = None
        if rec.get("design"):
            _touch_design(state, rec["design"], index)
    elif kind == "stage.settled":
        rec = state["stages"].setdefault(data["stage"], {"stage": data["stage"], "reads": [], "missing": True})
        rec["settled"] = {"at": at, "position": index}
        if rec.get("design"):
            _touch_design(state, rec["design"], index)


def env_key(data: dict) -> str:
    """The fold key of one environment mark: host, kind and name."""
    return "\x1f".join((data["host"], data["kind"], data["env"]))


def line_key(data: dict) -> str:
    """The fold key of one promotion line: repo (empty for the kit's own repo), pipeline, environment and branch."""
    return "\x1f".join((data.get("repo") or "", data["pipeline"], data["env"], data["branch"]))


def answer_by_id(state: dict, event: dict) -> None:
    """``answer.matched`` with a question id: a match on that question, which stays open."""
    data = event["data"]
    rec = _question(state, data["question"])
    rec["matches"].append({"note": data["note"], "passage": data["passage"], "at": event["at"]})


def same_text(one: str, other: str) -> bool:
    """Equal when case and spaces are ignored: ``Managed  gateway`` is ``managed gateway``."""
    return " ".join(one.split()).casefold() == " ".join(other.split()).casefold()


def decision_moved(event: dict, index: int, moved: dict[str, int]) -> None:
    """A legacy (link-to-spec) decision moves on recorded and superseded, as before 2.0.0-alpha.16.

    A ``decision.superseded`` whose ``by`` is a made decision moves nothing by
    itself: the ``decision.made`` beside it moves the old one only when the
    pick changed (``_made``).
    """
    kind = event["type"]
    data = event["data"]
    if kind == "decision.recorded" or (kind == "decision.superseded" and not is_id(data["by"], "decision")):
        moved[data["decision"]] = index


def note_swept(state: dict, event: dict, index: int) -> None:
    """A this-session sweep note for one design marks that design's captured notes before it as swept."""
    data = event["data"]
    if event["type"] not in ("note.added", "note.extended") or not data.get("design"):
        return
    if (state["notes"].get(data["note"]) or {}).get("captured_from"):
        _design(state, data["design"])["swept"] = index


def superseded(rec: dict, by: str) -> None:
    """``decision.superseded`` on a design decision: keep every replacement, so a clash stays visible."""
    if by not in rec.setdefault("replaced_by", []):
        rec["replaced_by"].append(by)


def _design(state: dict, design: str) -> dict:
    return state["designs"].setdefault(design, {"design": design, "missing": True})


def _touch_design(state: dict, design: str, index: int) -> dict:
    rec = _design(state, design)
    rec["last"] = index
    return rec


def _made(state: dict, data: dict, at: str, index: int, moved: dict[str, int]) -> None:
    """``decision.made``: one entry in the same decisions map link-to-spec uses, marked ``made``.

    A replacement with a different pick moves the replaced decision; a wording-only one does not.
    """
    chosen = data["chosen"].strip().casefold()
    rec = {
        **data,
        "made": True,
        "over": [option for option in data["options"] if option.strip().casefold() != chosen],
        "at": at,
        "position": index,
        "superseded_by": None,
        "replaced_by": [],
    }
    old = state["decisions"].get(data["decision"]) or {}
    if old.get("missing"):
        rec["replaced_by"] = list(old.get("replaced_by") or ([old["superseded_by"]] if old.get("superseded_by") else []))
    state["decisions"][data["decision"]] = rec
    # An imported decision (2.0.0-alpha.14) has no design.
    if data.get("design"):
        _touch_design(state, data["design"], index)
    if data.get("replaces"):
        before = state["decisions"].get(data["replaces"]) or {}
        # An unknown old pick (a line from another branch not folded yet) counts as a change.
        if not before.get("chosen") or not same_text(before["chosen"], data["chosen"]):
            moved[data["replaces"]] = index
        target = state["decisions"].setdefault(
            data["replaces"], {"decision": data["replaces"], "superseded_by": None, "at": at, "missing": True},
        )
        superseded(target, data["decision"])
    if data.get("answers"):
        question = _question(state, data["answers"])
        question.update(status="answered", answer=data["chosen"], refs=[data["decision"]], answered_at=at)


def live(rec: dict) -> bool:
    """A design decision no other decision replaced."""
    return bool(rec.get("made")) and not rec.get("replaced_by")


def _designs_finish(state: dict) -> None:
    """Derived, never written: which decision replaced which, and clashes between branches.

    A clash is two live decisions that replace the same decision, whatever
    their picks, or two live decisions on one design with the same question
    and different picks. The fold picks neither: the replaced decision keeps
    no ``superseded_by``.
    """
    decisions = state["decisions"]
    for rec in state["designs"].values():
        rec["clashes"] = []
    in_clash: set[str] = set()
    for rec in decisions.values():
        if "replaced_by" not in rec:
            continue
        rec["clash"] = None
        later = list(rec["replaced_by"])
        standing = [other for other in later if live(decisions.get(other) or {})]
        # Two live replacements clash even with the same pick: their why, question or options may differ.
        if len(standing) >= 2:
            rec["clash"] = standing
            rec["superseded_by"] = None
            in_clash.update(standing)
            first = decisions[standing[0]]
            question = rec.get("question") or first.get("question")
            # A clash among imported decisions has no design to list it on; the replaced record keeps it.
            if first.get("design"):
                _design(state, first["design"])["clashes"].append({"question": question, "decisions": standing})
        else:
            rec["superseded_by"] = later[-1] if later else None
    groups: dict[tuple, list[dict]] = {}
    for rec in decisions.values():
        # A decision with no design (imported, 2.0.0-alpha.14) is never in a design clash.
        if live(rec) and rec["decision"] not in in_clash and rec.get("design"):
            groups.setdefault((rec["design"], rec["question"].strip().casefold()), []).append(rec)
    for (design, _question_key), recs in sorted(groups.items()):
        if len({rec["chosen"].strip().casefold() for rec in recs}) < 2:
            continue
        recs.sort(key=lambda rec: rec.get("position", 0))
        group = [rec["decision"] for rec in recs]
        recs[0]["clash"] = group
        _design(state, design)["clashes"].append({"question": recs[0]["question"], "decisions": group})


def finish(state: dict, moved: dict[str, int]) -> None:
    """Derived states: a stage's look state from the decisions it reads, and design clashes."""
    _designs_finish(state)
    legacy = state.get("legacy_ids") or {}
    back = {new: old for old, new in legacy.items()}
    for rec in state["stages"].values():
        settled = rec.get("settled")
        needs = []
        end_state = False
        if settled:
            for decision in rec.get("reads", []):
                when = max(moved.get(decision, -1), moved.get(back.get(decision, ""), -1), moved.get(legacy.get(decision, ""), -1))
                if when > settled["position"]:
                    needs.append(decision)
            topic = state["designs"].get(rec.get("design") or "") or {}
            end_state = topic.get("end_state_moved", -1) > settled["position"]
        rec["needs_look"] = needs
        rec["end_state_changed"] = end_state
        rec["state"] = "open" if not settled else ("needs-look" if needs or end_state else "settled")


def active_claims(state: dict, now: str | None = None) -> dict:
    """Claims that hold now: not released, and ``until`` still ahead. A claim past its until is gone."""
    moment = _utc(now) if now else datetime.now(timezone.utc)
    out = {}
    for cid, rec in state.get("claims", {}).items():
        if rec.get("released") or not rec.get("until"):
            continue
        if _utc(rec["until"]) > moment:
            out[cid] = rec
    return out


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)


def _rename(state: dict, item: str, label: str, at: str) -> None:
    """A new label only. A renamed decision does not move, so no stage reopens (2.0.0-alpha.16)."""
    state["labels"][item] = label
    kind = item.split("_", 1)[0] if "_" in item else None
    target = _MAP.get(kind or "")
    if target is None and item[:2] == "D-":
        target = "decisions"
    if target and item in state.get(target, {}):
        state[target][item]["label"] = label
        state[target][item]["renamed_at"] = at


def _task(state: dict, kind: str, data: dict, at: str) -> None:
    rec = state["tasks"].setdefault(data["task"], {
        "task": data["task"], "after_tasks": [], "links": [], "done": False,
        "removed": None, "verify": None, "missing": True,
    })
    if kind == "task.changed":
        if "after_tasks" in data:
            rec["after_tasks"] = data["after_tasks"]
        if "links" in data:
            rec["links"] = data["links"]
        for key in ("step", "covers", "checks", "files"):
            if key in data:
                rec[key] = data[key]
    elif kind == "task.ticked":
        rec["done"] = True
        rec["ticked_at"] = at
    elif kind == "task.unticked":
        rec["done"] = False
        rec["ticked_at"] = None
    elif kind == "task.removed":
        rec["removed"] = {"replaced_by": data.get("replaced_by"), "at": at}
    elif kind == "verify.recorded":
        rec["verify"] = {"result": data["result"], "how": data["how"], "at": at}


def _pr(state: dict, pr: str) -> dict:
    return state["prs"].setdefault(pr, {"pr": pr, "state": "open", "merged": None, "closed": None, "missing": True})


def _question(state: dict, question: str) -> dict:
    return state["questions"].setdefault(question, {
        "question": question, "status": "open", "matches": [], "answer": None, "refs": [], "missing": True,
        "holds": [], "lifted": [],
    })


def _seen_list(current: dict | None, seen: str, at: str) -> dict:
    out = current or {"seen": [], "at": at}
    if seen not in out["seen"]:
        out["seen"].append(seen)
    return out
