"""The shared close-check (2.0.0-alpha.38; owner decision 2026-12-21 point 6, C091, C093).

One function, ``run``, closes what a fix finished. It runs after ``ship merge`` (an engine merge and a merge seen
on the host) and after ``verify record``. Nothing else writes these closes:

- a **kept security finding** closes with ``finding.closed how: verified-and-merged``;
- a **full-fix bug nomination** (``nomination.recorded`` kind bug with ``fix: full``) closes with
  ``nomination.closed how: fixed``.

An item closes once every task that fixes it is **both** verified and merged. A task fixes an item when its
``links`` names the item, or, for a finding, names a nomination whose ``ref`` is the finding (its handle or id).
An item no task links to stays open. A guided task (``checks: manual``) has no pull request, so its verified row
is enough.

Both facts are read through ``repo.by_user`` for the current user (git ``user.name``): the latest verify row
that user recorded for the task says verified, and that user's log has the host-recorded merge
(``pr.merged seen: host``) of the task's branch. Another user's event never closes anything here. The check is
idempotent: a closed item is skipped, so a second run appends nothing.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ids
from crav1_2 import view_model as vm

FINDING_HOW = "verified-and-merged"
NOMINATION_HOW = "fixed"
GUIDED = "manual"


def _verified(events: list[dict]) -> set[str]:
    """Tasks whose latest verify row (a stop is not a row) says verified, from these events."""
    from crav1_2.handover import STOPPED  # noqa: PLC0415

    latest: dict[str, str] = {}
    for event in events:
        if event.get("type") != "verify.recorded":
            continue
        data = event.get("data") or {}
        if str(data.get("how", "")).startswith(STOPPED):
            continue
        latest[data.get("task")] = data.get("result")
    return {task for task, result in latest.items() if result == "verified"}


def _merged_prs(events: list[dict]) -> set[str]:
    return {(event.get("data") or {}).get("pr") for event in events if event.get("type") == "pr.merged"
            and (event.get("data") or {}).get("seen") == "host"}


def facts(state: dict, events: list[dict], user: str | None) -> dict:
    """The current user's verified tasks and merged tasks, through ``repo.by_user``."""
    from crav1_2.claims import task_branch_ids  # noqa: PLC0415
    from crav1_2.repo import by_user  # noqa: PLC0415

    mine = by_user(events, user)
    verified = _verified(mine)
    merged_prs = _merged_prs(mine)
    prs = vm.branch_prs(state)
    merged = set()
    for task in state.get("tasks") or {}:
        if any(pr.get("pr") in merged_prs for bid in task_branch_ids(state, task) for pr in prs.get(bid, [])):
            merged.add(task)
    return {"verified": verified, "merged": merged}


def linked_tasks(state: dict, item: str) -> list[str]:
    """The open tasks that fix this item: their ``links`` names it, or (a finding) a nomination of it."""
    names = {item}
    if ids.kind_of(item) == "finding":
        shown = ids.handle(item)
        names |= {rec["nomination"] for rec in (state.get("nominations") or {}).values()
                  if rec.get("ref") in (item, shown)}
    return sorted(task_id for task_id, task in (state.get("tasks") or {}).items()
                  if not task.get("removed") and names & set(task.get("links") or []))


def ready(state: dict, item: str, found: dict) -> bool:
    tasks = linked_tasks(state, item)
    every = state.get("tasks") or {}

    def done(task: str) -> bool:
        guided = GUIDED in ((every.get(task) or {}).get("checks") or [])
        return task in found["verified"] and (guided or task in found["merged"])

    return bool(tasks) and all(done(task) for task in tasks)


def candidates(state: dict) -> tuple[list[dict], list[dict]]:
    """The open kept security findings and the open full-fix bug nominations."""
    reviews = state.get("reviews") or {}
    findings = [rec for rec in (state.get("findings") or {}).values()
                if rec.get("state") == "kept" and not rec.get("closed") and not rec.get("missing")
                and (reviews.get(rec.get("review")) or {}).get("check") == "security"]
    nominations = [rec for rec in (state.get("nominations") or {}).values()
                   if rec.get("kind") == "bug" and rec.get("fix") == "full" and not rec.get("closed")
                   and not rec.get("missing")]
    return (sorted(findings, key=lambda rec: rec["finding"]), sorted(nominations, key=lambda rec: rec["nomination"]))


def unlinked(state: dict) -> list[dict]:
    """The open kept security findings and full-fix nominations that no task links yet (2.0.0-alpha.47, 3.15):
    nothing can close them, so they are named. Each: item, handle, kind, text and the spec slug when known."""
    from crav1_2 import view_model as vm  # noqa: PLC0415

    slugs = {rec["slice"]: slug for slug, rec in vm.slices_by_slug(state).items()}
    reviews = state.get("reviews") or {}
    findings, nominations = candidates(state)
    out = []
    for rec, key in [(rec, "finding") for rec in findings] + [(rec, "nomination") for rec in nominations]:
        item = rec[key]
        if linked_tasks(state, item):
            continue
        slice_id = rec.get("slice") or (reviews.get(rec.get("review")) or {}).get("slice")
        out.append({"item": item, "handle": ids.handle(item), "kind": key, "text": rec.get("text") or "",
                    "slug": slugs.get(slice_id)})
    return out


def link_command(row: dict) -> str:
    """The edit-task words that link one unlinked item to the task that fixes it."""
    from crav1_2 import words as wt  # noqa: PLC0415

    return wt.command("walk", "edit-task", row["slug"] or "<slug>", "<T#>", "links", row["handle"])


def unlinked_text(state: dict) -> str:
    """The close-check line for the unlinked items, or nothing when every one is linked."""
    rows = unlinked(state)
    if not rows:
        return ""
    shown = ", ".join(f"{row['handle']} ({row['kind']})" for row in rows)
    return (f"Not linked to a task that fixes it, so the close-check cannot close it: {shown}. Link each with "
            f"`{link_command(rows[0])}`.\n")


def due(state: dict, events: list[dict], user: str | None) -> list[dict]:
    """The close events the check would append now (no write)."""
    from crav1_2.ship_git import event  # noqa: PLC0415

    if not user:
        return []
    found = facts(state, events, user)
    findings, nominations = candidates(state)
    out = [event("finding.closed", {"finding": rec["finding"], "how": FINDING_HOW})
           for rec in findings if ready(state, rec["finding"], found)]
    out += [event("nomination.closed", {"nomination": rec["nomination"], "how": NOMINATION_HOW})
            for rec in nominations if ready(state, rec["nomination"], found)]
    return out


def run(project: Path, host_root: Path | None = None) -> dict:
    """Append the closes that are due, then rebuild the security page when a finding closed."""
    from crav1_2.claims import ordered_events  # noqa: PLC0415
    from crav1_2.repo import append_events, git_user, show_state  # noqa: PLC0415

    state = show_state(project)
    events = due(state, ordered_events(project), git_user(project))
    if not events:
        left = unlinked_text(state)
        return {"closed": [], "appended": [], "text": left, "unlinked": [row["handle"] for row in unlinked(state)]}
    append_events(project, events, host_root=host_root)
    closed = [ids.handle(item["data"].get("finding") or item["data"].get("nomination")) for item in events]
    if any(item["type"] == "finding.closed" for item in events):
        from crav1_2.critique import _after_write  # noqa: PLC0415

        _after_write(project, "security")
    after = show_state(project)
    return {"closed": closed, "appended": [item["type"] for item in events],
            "text": f"Closed {', '.join(closed)} (verified and merged).\n" + unlinked_text(after),
            "unlinked": [row["handle"] for row in unlinked(after)]}


def fold_into(result: dict, closed: dict) -> dict:
    """``result`` with the close-check's appends and line added, for a word's reply."""
    if not closed.get("appended"):
        if not closed.get("text"):
            return result
        return {**result, "unlinked": closed.get("unlinked") or [], "text": result.get("text", "") + closed["text"]}
    return {**result, "closed": closed["closed"], "unlinked": closed.get("unlinked") or [],
            "appended": list(result.get("appended") or []) + closed["appended"],
            "text": result.get("text", "") + closed["text"]}


__all__ = ["run", "due", "facts", "linked_tasks", "unlinked", "unlinked_text", "link_command", "fold_into",
           "FINDING_HOW", "NOMINATION_HOW"]
