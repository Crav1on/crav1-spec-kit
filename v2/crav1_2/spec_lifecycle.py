"""The spec lifecycle (2.0.0-alpha.32, A2 D9, C051, C052): active, parked or retired, from three events.

- ``slice.parked`` (``slice``, optional ``why``): the spec waits. Views list it last, the ready check answers
  "parked" with the resume word, and build, verify and link-notes refuse it with the resume word named.
- ``slice.resumed`` (``slice``): a parked spec is active again. A retired spec stays retired.
- ``slice.retired`` (``slice``, ``how`` of ``retired``, ``merged`` or ``converted``, optional ``into``: the slice
  it was merged into, required when merged; ``note``: the note it became, required when converted; ``why``).

A slice with no lifecycle event is active, so a log written before alpha.32 folds as it did. Nothing is deleted
and nothing moves: a retired spec keeps its folder and files where they are. Every reader asks ``is_active``.
"""

from __future__ import annotations

from crav1_2 import view_model as vm
from crav1_2.event_types import RETIRE_HOWS as HOWS  # noqa: F401  how a spec is retired (slice.retired how)

ACTIVE, PARKED, RETIRED = "active", "parked", "retired"
STATES = (ACTIVE, PARKED, RETIRED)
TYPES = ("slice.parked", "slice.resumed", "slice.retired")


def fold(state: dict, kind: str, data: dict, at: str, index: int) -> None:
    """Apply one lifecycle event to the slice record. An event for a slice the log has not made yet is kept on a
    ``missing`` record, as the other folds do, so a log merged out of order still folds the same."""
    rec = state["slices"].setdefault(data["slice"], {"slice": data["slice"], "missing": True})
    if kind == "slice.parked":
        if rec.get("state") == RETIRED:
            return
        rec["state"] = PARKED
        rec["parked"] = {"at": at, "position": index, **({"why": data["why"]} if data.get("why") else {})}
    elif kind == "slice.resumed":
        if rec.get("state") == PARKED:
            rec["state"] = ACTIVE
            rec["resumed"] = {"at": at, "position": index}
            rec.pop("parked", None)
    elif kind == "slice.retired":
        rec["state"] = RETIRED
        rec.pop("parked", None)
        rec["retired"] = {"how": data["how"], "at": at, "position": index,
                          **{key: data[key] for key in ("into", "note", "why") if data.get(key)}}


def check(data: dict, fail) -> None:
    """The cross-field rules of ``slice.retired``: merged names ``into``, converted names ``note``."""
    how = data.get("how")
    if how == "merged" and "into" not in data:
        fail("slice.retired how merged needs into: the slice it was merged into.")
    if how != "merged" and "into" in data:
        fail("into is for how merged only.")
    if how == "merged" and data.get("into") == data.get("slice"):
        fail("a spec is not merged into itself.")
    if how == "converted" and "note" not in data:
        fail("slice.retired how converted needs note: the note it became.")
    if how != "converted" and "note" in data:
        fail("note is for how converted only.")


def record(state: dict, slug: str) -> dict | None:
    """The slice record of ``slug``, or None when the log has no slice for it."""
    return vm.slices_by_slug(state).get(slug)


def state_of(state: dict, slug: str) -> str:
    """``active``, ``parked`` or ``retired``. A slug the log has no slice for is active: nothing parked it."""
    rec = record(state, slug)
    return (rec or {}).get("state") or ACTIVE


def is_active(state: dict, slug: str) -> bool:
    """The one helper every reader asks (2.0.0-alpha.32): False for a parked or a retired spec."""
    return state_of(state, slug) == ACTIVE


def merged_from(state: dict, slice_id: str) -> list[dict]:
    """The slices merged into ``slice_id``, oldest first."""
    found = [rec for rec in (state.get("slices") or {}).values()
             if (rec.get("retired") or {}).get("how") == "merged" and rec["retired"].get("into") == slice_id]
    return sorted(found, key=lambda rec: (rec["retired"].get("position", 0), rec["slice"]))


def slug_of(state: dict, slice_id: str) -> str | None:
    rec = (state.get("slices") or {}).get(slice_id) or {}
    return rec.get("slug")


def state_line(state: dict, slug: str) -> str | None:
    """One plain line for a spec that is not active, for the status page and the refusals; None when active."""
    rec = record(state, slug) or {}
    word = rec.get("state") or ACTIVE
    if word == PARKED:
        parked = rec.get("parked") or {}
        why = f": {parked['why']}" if parked.get("why") else ""
        return f"State: parked since {vm.day(parked.get('at'))}{why}"
    if word == RETIRED:
        retired = rec.get("retired") or {}
        how = retired.get("how")
        tail = ""
        if how == "merged":
            tail = f", merged into {slug_of(state, retired.get('into', '')) or retired.get('into')}"
        elif how == "converted":
            tail = f", converted into note {retired.get('note')}"
        why = f": {retired['why']}" if retired.get("why") else ""
        return f"State: retired on {vm.day(retired.get('at'))}{tail}{why}"
    return None
