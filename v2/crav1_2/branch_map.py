"""The build map on the event log (2.0.0-alpha.34), and the 1.x build map's judgement kept as an import parser.

The event part: ``event_map`` renders one spec's build map from ``view_model.task_states`` and the
``branch.created`` records (a branch waits for its ``base`` when the base is another work branch, and for the
branches that hold the tasks its own tasks wait on). ``write_map`` writes ``crav1/views/build-map.md`` only when
asked (``build map <slug> yes``, C085, decision 16); no view rebuild writes it, and plans write no branch or step
marks. ``suggest`` names a new work branch from the names the log already holds. The build words import this
module for the event part only: ``build_plan._suggest`` takes ``suggest``, and ``build map`` takes ``event_map``
and ``write_map``.

The 1.x part, below it: 1.x puts each task on a branch (its `(map:)` or `(branch:)` mark, a Branches paragraph
in tasks.md, its plan step under `## Approach`, or a suggested name) and blocks the open tasks on branches that
wait for each other. It stays only for the 1.x import (``slice_parse`` and ``slice_read`` are imported lazily
there); no ready path and no build word calls it.
"""

from __future__ import annotations

import re
from pathlib import Path

MAP_VIEW = "build-map.md"


def _sp():
    from crav1_2 import slice_parse  # noqa: PLC0415  the 1.x import's parser, loaded only by the 1.x part

    return slice_parse


def _sr():
    from crav1_2 import slice_read  # noqa: PLC0415  the 1.x import's reader, loaded only by the 1.x part

    return slice_read


# ---------------------------------------------------------------- the build map on the event log


def event_map(state: dict, slug: str, user: str | None = None, now: str | None = None, extra=None) -> str:
    """One spec's build map from the folded log: branches in waves (merge order from ``branch.created`` ``base``
    and the tasks' recorded ``after``), each task with its ``task_states`` word."""
    from crav1_2 import view_model as vm  # noqa: PLC0415
    from crav1_2.sot_views import render_build_map  # noqa: PLC0415

    if slug not in vm.slices_by_slug(state):
        return f"# Build map\n\n{slug} has no tasks yet.\n"
    states = vm.task_states(state, slug, user, now=now)
    return render_build_map(state, now, only=slug, extra=extra, states=states)


def write_map(project: Path, slug: str, user: str | None = None) -> dict:
    """Write ``crav1/views/build-map.md`` for one spec, on request only (decision 16). Returns what it wrote."""
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.generated import wrap  # noqa: PLC0415
    from crav1_2.paths import guarded_write, view_rel  # noqa: PLC0415

    events = cl.ordered_events(project)
    body = event_map(fold_events(events), slug, user)
    rel = view_rel(MAP_VIEW)
    guarded_write(project, rel, wrap(body, events[-1]["id"] if events else None).encode("utf-8"))
    return {"wrote": [rel], "text": body}


# ---------------------------------------------------------------- the 1.x build map's judgement (import only)

STEP_LINE = re.compile(r"^(\d+)[.)]\s*(.*)$")
STEP_MARK = re.compile(r"\(step:\s*(\d+)\)")
TASK_ID = re.compile(r"\bT(\d+)\b")
MARKER = re.compile(r"\((?:verify|spec|after|branch|step|map|question):[^)]*\)", re.I)
ONLY_IDS = re.compile(r"\(\s*(?:T\d+\s*,?\s*)+\)")
COMMITTED_LATER = re.compile(r"committed later on\s+`?([^\s`,.;)]+)`?", re.I)
PERSON_NAME = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")
STOP = {"a", "an", "the", "and", "or", "of", "to", "for", "on", "in", "with", "from", "by", "its", "into"}


def _token(value: str | None) -> str:
    parts = (value or "").replace("\r", " ").strip().split()
    return parts[-1].strip("`.,;:") if parts else ""


def clean_prose(text: str) -> str:
    """Kit marks and task ids dropped, as the 1.x map cleans a step or task text."""
    text = MARKER.sub(" ", text or "")
    text = ONLY_IDS.sub(" ", text)
    text = re.sub(r"\bT(\d+)'s\b", " ", text)
    text = re.sub(r"\bT(\d+)\b", " ", text)
    text = re.sub(r"(^|\s)'s\b", r"\1", text)
    previous = None
    while previous != text:
        previous = text
        text = re.sub(r"\(\s*,\s*", "(", text)
        text = re.sub(r",\s*,+", ",", text)
        text = re.sub(r",\s*\)", ")", text)
        text = re.sub(r"\(\s*\)", " ", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    return text.strip(" ,;")


def kebab(text: str, limit: int = 4, fallback: str = "work") -> str:
    words = re.findall(r"[a-z0-9]+", clean_prose(PERSON_NAME.sub(" ", text or "")).lower())
    words = [word for word in words if word not in STOP]
    return "-".join(words[:limit]) if words else fallback


def suggest(slug: str, label: str, used: set[str]) -> str:
    base = f"feat/{kebab(slug, 6)}-{kebab(label)}"
    name, n = base, 2
    while name in used:
        name = f"{base}-{n}"
        n += 1
    used.add(name)
    return name


def parse_steps(plan_text: str | None) -> list[dict]:
    steps: list[dict] = []
    current = None
    for line in _sr().section(plan_text, "## Approach"):
        match = STEP_LINE.match(line.strip())
        if match and match.group(2).strip():
            if current:
                steps.append(current)
            current = {"n": int(match.group(1)), "parts": [match.group(2).strip()]}
        elif match:
            if current:
                steps.append(current)
            current = None
        elif current is not None and line.strip():
            current["parts"].append(line.strip())
    if current:
        steps.append(current)
    for step in steps:
        step["body"] = " ".join(step["parts"])
        step["ids"] = [int(n) for n in TASK_ID.findall(step["body"])]
    return steps


def branches_named(rest: str | None) -> list[str]:
    found: list[str] = []

    def add(value: str) -> None:
        token = _token(value)
        if token and token not in found:
            found.append(token)

    for match in _sp().BRANCH_MARK.finditer(rest or ""):
        add(match.group(1))
    for match in COMMITTED_LATER.finditer(rest or ""):
        add(match.group(1))
    for match in _sr().BRANCH_NAME.finditer(rest or ""):
        add(match.group(1).rstrip(".,;:"))
    for match in _sp().MAP_MARK.finditer(rest or ""):
        add(match.group(1))
    return found


def paragraph_branches(text: str | None) -> dict[int, str]:
    """The branch a leading `Branches` paragraph in tasks.md names for each task."""
    mapping: dict[int, str] = {}
    body = _sp().normalize(text)
    match = re.search(r"^Branches\b", body, re.I | re.M)
    if not match:
        return mapping
    start_line = body.count("\n", 0, match.start()) + 1
    rows = [row for row in _sp().task_rows(body) if row.line > start_line]
    rest = body[match.start():]
    if rows:
        stop = sum(len(line) + 1 for line in body.split("\n")[: rows[0].line - 1]) - match.start()
        rest = rest[:stop]
    heading = re.search(r"^##?\s+", rest[1:], re.M)
    if heading:
        rest = rest[: heading.start() + 1]
    found = list(_sr().BRANCH_NAME.finditer(rest))
    for index, hit in enumerate(found):
        name = hit.group(1).rstrip(".,;:")
        end = found[index + 1].start() if index + 1 < len(found) else len(rest)
        paren = re.search(r"\(([^)]*)\)", rest[hit.end():end])
        if not paren:
            continue
        for tm in re.finditer(r"T(\d+)(?:'s)?(?:\s*[–-]\s*T?(\d+))?", paren.group(1), re.I):
            start, stop_id = int(tm.group(1)), int(tm.group(2)) if tm.group(2) else int(tm.group(1))
            if stop_id < start:
                start, stop_id = stop_id, start
            if stop_id - start > 40:
                continue
            for tid in range(start, stop_id + 1):
                mapping[tid] = name
    return mapping


def line_choice(task: dict, paragraph: str | None = None, avoid: set[str] | None = None) -> str | None:
    """The branch the task line (or the Branches paragraph) names, or None."""
    if task.get("map"):
        return task["map"]
    if task.get("branch"):
        return task["branch"]
    candidates = branches_named(task["rest"])
    if paragraph and paragraph not in candidates:
        candidates.append(paragraph)
    if not candidates:
        return None
    skipped = set(avoid or ())
    preferred = [name for name in candidates if name not in skipped]
    if paragraph and paragraph in preferred:
        return paragraph
    if preferred and skipped:
        return preferred[-1]
    if preferred:
        return preferred[0]
    if paragraph and paragraph in candidates:
        return paragraph
    return candidates[0]


def _strong_groups(order: list[str], waits: dict[str, list[str]]) -> list[list[str]]:
    """Strongly connected sets of two or more branches, in map order (Tarjan)."""
    names = set(order)
    rank = {name: index for index, name in enumerate(order)}
    index_of: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    groups: list[list[str]] = []
    counter = [0]

    def strong(node: str) -> None:
        index_of[node] = low[node] = counter[0]
        counter[0] += 1
        stack.append(node)
        on_stack.add(node)
        for dep in waits.get(node, ()):
            if dep not in names:
                continue
            if dep not in index_of:
                strong(dep)
                low[node] = min(low[node], low[dep])
            elif dep in on_stack:
                low[node] = min(low[node], index_of[dep])
        if low[node] == index_of[node]:
            group = []
            while True:
                item = stack.pop()
                on_stack.discard(item)
                group.append(item)
                if item == node:
                    break
            if len(group) > 1:
                groups.append(sorted(group, key=lambda name: rank[name]))

    for node in order:
        if node not in index_of:
            strong(node)
    return sorted(groups, key=lambda group: rank[group[0]])


def assign_branches(slug: str, tasks: list[dict], plan_text: str | None, tasks_text: str | None) -> dict[int, str]:
    """{task id: branch name}, the 1.x map's grouping when no repo can be read."""
    steps = parse_steps(plan_text if plan_text is not None else "")
    by_n = {step["n"]: step for step in steps}
    mentioned: dict[int, int] = {}
    for step in steps:
        for task_id in step["ids"]:
            mentioned.setdefault(task_id, step["n"])
    linked = False
    for task in tasks:
        mark = STEP_MARK.search(task["rest"])
        owner = int(mark.group(1)) if mark else mentioned.get(task["id"])
        task["owner"] = owner if owner in by_n else None
        linked = linked or task["owner"] is not None
    by_steps = bool(steps) and linked
    used: set[str] = set()
    step_names: dict[int, str] = {}
    if by_steps:
        for step in steps:
            if any(task["owner"] == step["n"] for task in tasks):
                step_names[step["n"]] = suggest(slug, step["body"], used)
    paragraph = paragraph_branches(tasks_text)
    finished = {task["id"] for task in tasks if task["done"] or _sr().pr_merged(task["rest"])}
    done_branches = {name for task in tasks if task["id"] in finished
                     for name in [line_choice(task, paragraph.get(task["id"]))] if name}
    out: dict[int, str] = {}
    for task in tasks:
        avoid = None if task["id"] in finished else done_branches
        line_name = line_choice(task, paragraph.get(task["id"]), avoid)
        step_name = step_names.get(task["owner"]) if by_steps else None
        if line_name:
            name = line_name
            used.add(name)
        elif step_name:
            name = step_name
        else:
            name = suggest(slug, task["rest"] or task["name"], used)
        out[task["id"]] = name
    return out


def loop_holds(slug: str, tasks_text: str | None, plan_text: str | None, done_ids: set[int]) -> dict[int, str]:
    """{open task id: the 1.x Loop line} for tasks on branches that wait for each other."""
    if tasks_text is None:
        return {}
    tasks = _sr().parse_tasks(tasks_text)
    for task in tasks:
        task["done"] = task["id"] in done_ids
    assign = assign_branches(slug, tasks, plan_text, tasks_text)
    by_id = {task["id"]: task for task in tasks}
    groups: dict[str, list[dict]] = {}
    for task in tasks:
        groups.setdefault(assign[task["id"]], []).append(task)
    order = [name for name, members in sorted(groups.items(), key=lambda item: (min(t["id"] for t in item[1]), item[0]))]
    waits: dict[str, list[str]] = {name: [] for name in order}
    why: dict[tuple[str, str], list[tuple[int, int, bool]]] = {}
    for name in order:
        for task in sorted(groups[name], key=lambda t: t["id"]):
            for dep in task["deps"]:
                if dep not in by_id:
                    continue
                other = assign[dep]
                if other == name:
                    continue
                why.setdefault((name, other), []).append((task["id"], dep, bool(task["recorded"])))
                if other not in waits[name]:
                    waits[name].append(other)
    holds: dict[int, str] = {}
    for group in _strong_groups(order, waits):
        line = _loop_line(group, why, assign)
        for name in group:
            for task in groups[name]:
                if not task["done"]:
                    holds.setdefault(task["id"], line)
    return holds


def _loop_line(group: list[str], why: dict, assign: dict[int, str]) -> str:
    if len(group) == 2:
        head = f"{group[0]} and {group[1]} wait for each other"
    else:
        head = ", ".join(group[:-1]) + f" and {group[-1]} wait for each other in a loop"
    links = []
    for name in group:
        for dep in group:
            edges = why.get((name, dep)) or [] if dep != name else []
            if not edges:
                continue
            task_id, dep_id, recorded = edges[0]
            text = f"T{task_id} on {assign[task_id]} waits for T{dep_id} on {assign[dep_id]}"
            if not recorded:
                text += " (the task just before it, no (after:) mark)"
            if len(edges) > 1:
                text += " (also " + ", ".join(f"T{edge[0]}" for edge in edges[1:]) + ")"
            links.append(text)
    if len(links) > 1:
        body = ", ".join(links[:-1]) + ", and " + links[-1]
    else:
        body = links[0] if links else "the waits close a loop"
    return f"Loop: {head}: {body}."
