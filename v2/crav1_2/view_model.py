"""Read helpers over the folded state for the generated views (2.0.0-alpha.12).

Everything here is built from ids and current labels; nothing is stored.
"""

from __future__ import annotations

from crav1_2.ids import handle

SEEN_WORDS = {
    "git": "seen in git",
    "host": "confirmed by the pull request host",
    "walk": "recorded by the build walk",
    "user": "said by the user",
}


def label(state: dict, item: str, fallback: str | None = None) -> str:
    """The current label of any item: the last rename, else the creating label."""
    labels = state.get("labels") or {}
    if item in labels:
        return labels[item]
    for key in ("slices", "tasks", "stages", "todos", "questions"):
        rec = (state.get(key) or {}).get(item)
        if rec:
            return rec.get("label") or rec.get("text") or fallback or handle(item)
    return fallback or handle(item)


def slices_by_slug(state: dict) -> dict[str, dict]:
    """slug -> slice record. A slug made twice keeps the later slice."""
    out: dict[str, dict] = {}
    for rec in sorted((state.get("slices") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["slice"])):
        if rec.get("slug"):
            out[rec["slug"]] = rec
    return out


def slice_tasks(state: dict, slice_id: str) -> list[dict]:
    """The slice's tasks in creation order, removed ones included (handles never shift)."""
    tasks = [rec for rec in (state.get("tasks") or {}).values() if rec.get("slice") == slice_id and not rec.get("missing")]
    tasks.sort(key=lambda rec: (rec.get("at", ""), rec["task"]))
    return tasks


def task_handles(state: dict) -> dict[str, str]:
    """task id -> T1, T2 ... numbered inside its slice by creation order."""
    out: dict[str, str] = {}
    for slice_id in {rec.get("slice") for rec in (state.get("tasks") or {}).values()}:
        if slice_id is None:
            continue
        for number, rec in enumerate(slice_tasks(state, slice_id), 1):
            out[rec["task"]] = f"T{number}"
    return out


def task_branch(state: dict) -> dict[str, dict]:
    """task id -> the latest branch made for it (deleted branches still count: the task was built there)."""
    out: dict[str, dict] = {}
    branches = sorted((state.get("branches") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["branch"]))
    for rec in branches:
        for task in rec.get("tasks") or []:
            out[task] = rec
    return out


def branch_prs(state: dict) -> dict[str, list[dict]]:
    """branch id -> its pull requests in the order they were opened."""
    out: dict[str, list[dict]] = {}
    for rec in sorted((state.get("prs") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["pr"])):
        if rec.get("branch"):
            out.setdefault(rec["branch"], []).append(rec)
    return out


def feature_name(branch: dict | None) -> str:
    """The branch's feature name: the name without the feat/ prefix, or (no branch)."""
    if not branch or not branch.get("name"):
        return "(no branch)"
    name = branch["name"]
    return name[len("feat/"):] if name.startswith("feat/") else name


def day(at: str | None) -> str:
    """The UTC date of an event time. Committed views show dates so every machine builds the same bytes."""
    return (at or "")[:10]


def seen_text(seen: list[str] | None) -> str:
    words = [SEEN_WORDS[value] for value in (seen or []) if value in SEEN_WORDS]
    return ", ".join(words)


def pr_state(pr: dict) -> str:
    if pr.get("merged"):
        merged = pr["merged"]
        sure = seen_text(merged.get("seen"))
        return f"merged {day(merged.get('on'))}" + (f" ({sure})" if sure else "")
    if pr.get("closed"):
        return f"closed: {pr['closed'].get('reason', '')}"
    return "open"


def task_state(state: dict, task: dict, handles: dict[str, str]) -> tuple[str, str]:
    """(state word, why) for one task, from the log only."""
    if task.get("removed"):
        later = task["removed"].get("replaced_by")
        return "removed", f"replaced by {handles.get(later, handle(later))}" if later else "removed"
    branch = task_branch(state).get(task["task"])
    prs = branch_prs(state).get(branch["branch"], []) if branch else []
    merged = next((pr for pr in prs if pr.get("merged")), None)
    if task.get("done"):
        if merged:
            return "done", f"pull request {merged.get('number')} {pr_state(merged)}"
        return "done", "ticked"
    tasks = state.get("tasks") or {}
    waits = [dep for dep in task.get("after_tasks") or [] if not (tasks.get(dep) or {}).get("done")]
    if waits:
        return "waiting", "waits on " + ", ".join(handles.get(dep, handle(dep)) for dep in waits)
    holds = [rec for rec in (state.get("approvals") or {}).values()
             if task["task"] in (rec.get("holds") or []) and not rec.get("recorded")]
    if holds:
        return "held", "waits on approval by " + ", ".join(rec.get("role", "") for rec in holds)
    return "ready", "nothing it waits on is open"
