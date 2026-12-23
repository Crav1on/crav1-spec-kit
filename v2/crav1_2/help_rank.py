"""``next-step [only-mine] [with-designs]`` (2.0.0-alpha.43, C002, C133, C134): what to do next, ranked by rule.

Engine word ``guide next [only-mine] [with-designs]``. It folds the event log and ranks the open work by one fixed
rule, never by judgement:

1. held questions (an open question with a live hold);
2. kept security findings that are not closed, counted as work;
3. failed or unverified tasks;
4. ready tasks (``view_model.task_states``, the walk's own task states);
5. open nominations.

``with-designs`` adds the open design topics after them. ``only-mine`` keeps the items the events written for the
caller name (``repo.by_user``, through ``known.mine``), so one user's events never rank another user's work.
Parked and retired specs are skipped. It also gives the route position from the walk skill: the next part of
the tighten-and-plan flow for the spec of the first item (``walk_runner.flow_next``).

With nothing in the log, the starters come from the workflow order (``words.STARTERS``). Reads only.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.ids import handle

RANKS = ("held-question", "security-finding", "failed-task", "ready-task", "nomination", "design")
RANK_WORDS = {"held-question": "Held question", "security-finding": "Kept security finding",
              "failed-task": "Failed or unverified task", "ready-task": "Ready task",
              "nomination": "Open nomination", "design": "Open design topic"}
FLOW = "tighten-and-plan"
MOST = 12


def _parse(words: list[str]) -> set[str]:
    options = set(words)
    unknown = options - set(wt.NEXT_OPTIONS)
    if unknown or len(options) != len(words):
        raise EngineError(f"Refused: next-step takes {' and '.join(wt.NEXT_OPTIONS)}, each once.")
    return options


def _item(rank: str, item_id: str, label: str, slug: str | None, command: str, why: str) -> dict:
    return {"rank": rank, "id": item_id, "label": label, "spec": slug, "command": command, "why": why}


def rank_items(state: dict, events: list[dict], user: str | None, *, with_designs: bool = False) -> list[dict]:
    """Every open item, in rank order; inside a rank, oldest first."""
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2 import handover as ho  # noqa: PLC0415
    from crav1_2 import spec_lifecycle  # noqa: PLC0415
    from crav1_2 import view_model as vm  # noqa: PLC0415
    from crav1_2.known import slice_slugs, task_state  # noqa: PLC0415

    slugs = slice_slugs(state)
    active = {slug for slug in vm.slices_by_slug(state) if spec_lifecycle.is_active(state, slug)}
    handles = vm.task_handles(state)

    def live(slice_id: str | None) -> bool:
        return slice_id is None or slugs.get(slice_id) in active

    out: list[dict] = []
    for rec in sorted((state.get("questions") or {}).values(), key=lambda r: (r.get("at", ""), r["question"])):
        if rec.get("missing") or rec.get("status") != "open" or not rec.get("holds") or not live(rec.get("slice")):
            continue
        slug = slugs.get(rec.get("slice"))
        scopes = ", ".join(hold["scope"] for hold in rec["holds"])
        out.append(_item("held-question", rec["question"], f"{rec['text']} ({handle(rec['question'])})", slug,
                         wt.command("walk", "settle-questions", slug or ""), f"it holds tasks ({scopes})"))
    reviews = state.get("reviews") or {}
    for rec in sorted((state.get("findings") or {}).values(), key=lambda r: r.get("position", 0)):
        review = reviews.get(rec.get("review")) or {}
        if rec.get("missing") or rec.get("state") != "kept" or rec.get("closed") or review.get("check") != "security":
            continue
        slug = review.get("ref") if review.get("ref") in active else None
        out.append(_item("security-finding", rec["finding"], f"{rec['text']} ({handle(rec['finding'])})", slug,
                         wt.command("walk", "edit-task", slug or "<slug>"),
                         f"a kept {rec.get('severity', '')} security finding is work: add a task that links it"))
    for rec in sorted((state.get("tasks") or {}).values(), key=lambda r: (r.get("at", ""), r["task"])):
        status = task_state(rec)
        if rec.get("missing") or status not in ("verify failed", "verify unverified") or not live(rec.get("slice")):
            continue
        slug = slugs.get(rec.get("slice"))
        short = handles.get(rec["task"], handle(rec["task"]))
        out.append(_item("failed-task", rec["task"], f"{vm.label(state, rec['task'])} ({short})", slug,
                         wt.command("build", "fix-item", slug or "", short), status))
    latest = ho.latest_handovers(events)
    built = {task for task in latest if ho.unit_status(state, task, latest)["word"] == "built"}
    mine = cl.taken_by(events, user) if user else set()
    for slug in sorted(active):
        found = vm.task_states(state, slug, user, mine=mine, built=built)
        for task, row in found.items():
            # An item shows once, at its highest rank: a failed task the walk still calls ready stays a failed task.
            if row.get("state") != "ready" or any(item["id"] == task for item in out):
                continue
            short = handles.get(task, handle(task))
            out.append(_item("ready-task", task, f"{vm.label(state, task)} ({short})", slug,
                             wt.command("build", "build-task", slug, short), "it waits on nothing"))
    for rec in sorted((state.get("nominations") or {}).values(), key=lambda r: r.get("position", 0)):
        if rec.get("missing") or rec.get("closed") or not live(rec.get("slice")):
            continue
        slug = slugs.get(rec.get("slice"))
        short = handle(rec["nomination"])
        out.append(_item("nomination", rec["nomination"], f"{rec['text']} ({short})", slug,
                         wt.command("build", "fix-item", slug or "", short), f"nominated {rec.get('kind', '')}"))
    if with_designs:
        for rec in sorted((state.get("designs") or {}).values(), key=lambda r: (r.get("at", ""), r["design"])):
            if rec.get("missing") or rec.get("went_ahead"):
                continue
            out.append(_item("design", rec["design"], f"{rec.get('topic', '')} ({handle(rec['design'])})",
                             slugs.get(rec.get("slice")), wt.command("design", "current-status"),
                             "parked" if rec.get("parked") else "open"))
    return out


def route(project: Path, slug: str | None, user: str | None) -> dict | None:
    """Where the walk stands for one spec: the next part of the tighten-and-plan flow, or None when unknown."""
    if not slug:
        return None
    from crav1_2.walk_runner import flow_next  # noqa: PLC0415

    try:
        out = flow_next(project, FLOW, slug, user)
    except (EngineError, OSError, ValueError):
        return None
    packet = out.get("next")
    return {"spec": slug, "flow": out.get("flow"), "part": packet["part"] if packet else None,
            "name": packet["name"] if packet else None, "gates": len(out.get("gates") or [])}


def next_step(project: Path, words: list[str]) -> dict:
    """``guide next [only-mine] [with-designs]``: the ranked list, the route position and one Run next."""
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.known import mine  # noqa: PLC0415
    from crav1_2.repo import git_user, read_events, require_init  # noqa: PLC0415

    options = _parse(words)
    require_init(project)
    events = read_events(project)
    state = fold_events(events)
    user = git_user(project)
    items = rank_items(state, events, user, with_designs="with-designs" in options)
    if "only-mine" in options:
        _user, ids = mine(project, events)
        items = [item for item in items if item["id"] in ids]
    shown = items[:MOST]
    lines = ["Next steps, ranked by rule from the event log (held questions, kept security findings, failed or "
             "unverified tasks, ready tasks, open nominations" + (", open design topics" if "with-designs" in options
                                                                   else "") + "):", ""]
    if "only-mine" in options:
        lines[0] = lines[0][:-1] + f" Only the items written for {user or 'you'}:"
    for number, item in enumerate(shown, 1):
        where = f" in {item['spec']}" if item["spec"] else ""
        lines.append(f"{number}. {RANK_WORDS[item['rank']]}{where}: {item['label']}; {item['why']}. "
                     f"`{item['command']}`")
    if len(items) > len(shown):
        lines.append(f"... and {len(items) - len(shown)} more.")
    position = route(project, next((item["spec"] for item in items if item["spec"]), None), user)
    if position:
        lines += ["", f"Route position for {position['spec']} in `{wt.command('walk')}`: "
                  + (f"next part {position['name']} ({position['part']})." if position["part"]
                     else "every part of the walk is finished.")]
    if not items:
        lines.append("Nothing in the log is waiting on you. To start, from the workflow order:")
        for old, pair in wt.STARTERS.items():
            lines.append(f"- `{wt.command(*pair)}` (was `{old}`)")
    lines += ["", wt.REMINDER, "Wrote nothing."]
    if items:
        first = items[0]
        ending = f"Run next:\n{RANK_WORDS[first['rank']]} first:\n`{first['command']}`\n"
    else:
        ending = wt.run_next("Start one spec from one sentence:", "spec", "new-spec", "<slug>")
    from crav1_2.ending import _check  # noqa: PLC0415

    _check(ending)
    return {"wrote": False, "user": user, "options": sorted(options), "items": items, "route": position,
            "text": "\n".join(lines) + "\n", "ending": ending}
