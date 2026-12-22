"""Repo-wide generated views in the content root's views folder (2.0.0-alpha.12, placement 3; moved out of the
SoT in 2.0.0-alpha.25).

One file per kind, each linked from the SoT index, each with the generated header:

- ``build-map.md``: per slice, branches in waves; a branch waits for the
  branches that hold the tasks its own tasks wait on; an active claim on a
  branch names its holder (2.0.0-alpha.23).
- ``claims.md``: claims that hold now (a claim past its until is gone).
- ``ready.md``: every task's state and why, across slices.
- ``designs.md`` (2.0.0-alpha.13): per design topic, what is decided, open, and noted
  (``crav1_2.design_views``). Committed.
- ``features.md`` (2.0.0-alpha.31, FD2): one row per 2.0 spec: the feature in one line, the slug, the
  spec and its status page, and the state from the fold. Committed.

Items in these cross-spec lists show as breadcrumbs (``crav1_2.crumbs``).
claims.md, ready.md and build-map.md change with every claim and merge, so
they are gitignored (the views folder's ``.gitignore``) and rebuilt on every engine command.
There is no todos view since 2.0.0-alpha.26: todos are JSONL in the project folder (``crav1_2.todos``), and
``todo list`` shows them. ``system/repos.md`` (2.0.0-alpha.26) renders the project folder's repos.json.
``system/security.md`` (2.0.0-alpha.33) renders the kept security findings (``crav1_2.critique``).
"""

from __future__ import annotations

import posixpath

from crav1_2 import spec_lifecycle
from crav1_2 import view_model as vm
from crav1_2.names import SOT_DIR
from crav1_2.paths import REPOS_JSON, system_rel, view_rel
from crav1_2.crumbs import Crumbs
from crav1_2.fold_types import active_claims
from crav1_2.ids import handle

LINKS = (
    ("facts.md", "Facts"),
    ("decisions.md", "Decisions"),
    ("assumptions.md", "Assumptions"),
    # build-map.md is not linked since 2.0.0-alpha.34: it exists only once `build map <slug> yes` wrote it.
    ("claims.md", "Claims"),
    ("ready.md", "Ready"),
    ("designs.md", "Designs"),
    ("features.md", "Features"),
)


def item_line(item: str, checked: bool, prefix: str, label: str, suffix: str = "") -> str:
    """One checkbox line people may tick or relabel. The id comment ties it to the log."""
    return f"- [{'x' if checked else ' '}] {prefix}{label}{suffix} <!-- {item} -->"


def render_build_map(state: dict, now: str | None = None, only: str | None = None, extra=None,
                     states: dict | None = None) -> str:
    """Per slice, branches in waves. Since 2.0.0-alpha.23 a branch line also names its active claim holder.

    ``only`` keeps one slice (by slug); ``extra(branch record)`` adds text to a branch line (``build map``).
    Since 2.0.0-alpha.34 a branch also waits for its ``base`` when that is another branch of the slice (merge
    order), and ``states`` (``view_model.task_states``) puts each task's state beside its handle.
    """
    crumbs = Crumbs(state)
    handles = crumbs.handles
    tasks = state.get("tasks") or {}
    owner = vm.task_branch(state)
    prs = vm.branch_prs(state)
    holders: dict[str, list[dict]] = {}
    for claim in sorted(active_claims(state, now).values(), key=lambda rec: (rec.get("at", ""), rec["claim"])):
        holders.setdefault(claim.get("branch"), []).append(claim)
    lines = ["# Build map", ""]
    slices = vm.slices_by_slug(state)
    if only is not None:
        slices = {slug: rec for slug, rec in slices.items() if slug == only}
    if not slices:
        return "\n".join(lines + ["(none)"]) + "\n"
    for slug, rec in sorted(slices.items()):
        branches = [b for b in (state.get("branches") or {}).values() if b.get("slice") == rec["slice"]]
        branches.sort(key=lambda b: (b.get("at", ""), b["branch"]))
        lines += [f"## {vm.label(state, rec['slice'])}", ""]
        if not branches:
            lines += ["(no branches)", ""]
            continue
        waits: dict[str, set[str]] = {}
        by_name = {b.get("name"): b["branch"] for b in branches}
        for branch in branches:
            need = set()
            base = by_name.get(branch.get("base"))
            if base and base != branch["branch"]:
                need.add(base)
            for task in branch.get("tasks") or []:
                for dep in (tasks.get(task) or {}).get("after_tasks") or []:
                    other = owner.get(dep)
                    if other and other["branch"] != branch["branch"]:
                        need.add(other["branch"])
            waits[branch["branch"]] = need
        wave = _waves([b["branch"] for b in branches], waits)
        names = {b["branch"]: b.get("name", handle(b["branch"])) for b in branches}
        for branch in sorted(branches, key=lambda b: (wave[b["branch"]] or 999, b.get("at", ""), b["branch"])):
            bid = branch["branch"]
            items = ", ".join(handles.get(task, handle(task)) + (f" {states[task]['state']}" if states and task in states
                                                                  else "")
                              for task in branch.get("tasks") or [])
            head = f"Wave {wave[bid]}" if wave[bid] else "Loop"
            text = f"{head}: {names[bid]} ({items})"
            if waits[bid]:
                text += " · Waits for: " + ", ".join(sorted(names.get(other, handle(other)) for other in waits[bid]))
            mine = prs.get(bid) or []
            if mine:
                text += f" · pull request {mine[-1].get('number')} {vm.pr_state(mine[-1])}"
            for claim in holders.get(bid, []):
                text += f" · claimed by {claim.get('owner')} until {claim.get('until')}"
            if extra is not None:
                text += extra(branch)
            lines.append(f"- {text}")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _waves(order: list[str], waits: dict[str, set[str]]) -> dict[str, int | None]:
    """Wave 1 waits on nothing; a branch in a loop gets None."""
    wave: dict[str, int | None] = {}
    remaining = list(order)
    level = 0
    while remaining:
        level += 1
        ready = [bid for bid in remaining if all(other in wave for other in waits[bid] if other in waits)]
        if not ready:
            for bid in remaining:
                wave[bid] = None
            break
        for bid in ready:
            wave[bid] = level
        remaining = [bid for bid in remaining if bid not in ready]
    return wave


def render_claims(state: dict, now: str | None = None) -> str:
    crumbs = Crumbs(state)
    held = sorted(active_claims(state, now).values(), key=lambda rec: (rec.get("at", ""), rec["claim"]))
    lines = ["# Claims", ""]
    if not held:
        return "\n".join(lines + ["(none)"]) + "\n"
    by_task: dict[str, list[dict]] = {}
    for rec in held:
        for task in rec.get("tasks") or []:
            lines.append(f"- {crumbs.task(task)} · {rec.get('owner')} · until {rec.get('until')}")
            by_task.setdefault(task, []).append(rec)
    # A double claim (2.0.0-alpha.34, C095): two owners on one task, as a union merge of two branches' logs can leave.
    # The earlier claim stands; `claim list <slug>` says the same with the log order.
    doubles = [(task, recs) for task, recs in by_task.items() if len({rec.get("owner") for rec in recs}) > 1]
    if doubles:
        lines += ["", "## Double claims", ""]
        for task, recs in doubles:
            owners = " and ".join(str(rec.get("owner")) for rec in recs)
            lines.append(f"- {crumbs.task(task)} · claimed by {owners} · {recs[0].get('owner')}'s claim stands")
    return "\n".join(lines) + "\n"


def render_ready(state: dict, now: str | None = None) -> str:
    """One row per open task, from ``view_model.task_states`` (2.0.0-alpha.34): the same answer as the ready check
    and ``build next``. The view is for everyone, so every live claim shows as claimed."""
    crumbs = Crumbs(state)
    lines = ["# Ready", ""]
    slices = vm.slices_by_slug(state)
    rows = []
    for slug, _rec in sorted(slices.items()):
        if not spec_lifecycle.is_active(state, slug):
            continue  # a parked or retired spec has no ready task (2.0.0-alpha.32)
        for tid, found in vm.task_states(state, slug, now=now).items():
            rows.append((crumbs.task(tid), found["state"], found["why"]))
    if not rows:
        return "\n".join(lines + ["(none)"]) + "\n"
    lines += ["| Task | State | Why |", "| --- | --- | --- |"]
    for name, word, why in rows:
        lines.append(f"| {name.replace('|', '/')} | {word} | {why.replace('|', '/')} |")
    return "\n".join(lines) + "\n"


# The client repos page (2.0.0-alpha.26): generated from the project folder's repos.json into the system notes.
REPOS_VIEW = system_rel("repos.md")


def render_repos(state: dict) -> str:
    """One line per client repo in repos.json (``state["repos_record"]``, read by ``view_run.view_state``).

    There is no page until the project has a repos.json (``repos_record`` is False then).
    """
    record = state.get("repos_record")
    lines = ["# Repos", "", f"The client repos the kit reads, from `{REPOS_JSON}`. `repos list` shows the same.", ""]
    if record is None:
        return "\n".join(lines + [f"(`{REPOS_JSON}` cannot be read: run `repos check`)"]) + "\n"
    if not record:
        return "\n".join(lines + ["(none)"]) + "\n"
    lines += ["| Repo | Location | URL | Commit |", "| --- | --- | --- | --- |"]
    for entry in sorted(record, key=lambda item: item["repo"]):
        cells = [entry["repo"], entry.get("location") or "", entry.get("url") or "", (entry.get("commit") or "")[:12]]
        lines.append("| " + " | ".join(cell.replace("|", "/") for cell in cells) + " |")
    return "\n".join(lines) + "\n"


def sot_bodies(state: dict, now: str | None = None) -> dict[str, str]:
    from crav1_2.design_views import render_designs

    from crav1_2.critique import has_security, render_security  # noqa: PLC0415
    from crav1_2.env import render_environments  # noqa: PLC0415
    from crav1_2.generated import ENV_VIEW, SECURITY_VIEW  # noqa: PLC0415

    record = state.get("repos_record", False)
    return {
        **({REPOS_VIEW: render_repos(state)} if record is not False else {}),
        # The environments rollup (2.0.0-alpha.30): only once a mark or a promotion line is in the log.
        **({ENV_VIEW: render_environments(state)} if state.get("envs") or state.get("promotion") else {}),
        # The security page (2.0.0-alpha.33): only once a security review ran.
        **({SECURITY_VIEW: render_security(state)} if has_security(state) else {}),
        # build-map.md is written only when asked since 2.0.0-alpha.34 (`build map <slug> yes`, decision 16).
        view_rel("claims.md"): render_claims(state, now),
        view_rel("ready.md"): render_ready(state, now),
        # The design session record (2.0.0-alpha.13): committed, one section per topic.
        view_rel("designs.md"): render_designs(state),
        # The feature list (2.0.0-alpha.31, FD2): committed, one row per 2.0 spec.
        view_rel("features.md"): render_features(state),
    }


def _feature_state(state: dict, sid: str) -> str:
    """Where one spec's feature stands, from the fold: its pull request or branch, its tasks, its open questions."""
    tasks = [task for task in vm.slice_tasks(state, sid) if not task.get("removed")]
    done = sum(1 for task in tasks if task.get("done"))
    branches = [rec for rec in (state.get("branches") or {}).values() if rec.get("slice") == sid]
    prs = vm.branch_prs(state)
    last = [prs[rec["branch"]][-1] for rec in branches if prs.get(rec["branch"])]
    states = [vm.pr_state(pr) for pr in last]
    if last and all(pr.get("merged") for pr in last) and tasks and done == len(tasks):
        where = "merged"
    elif any(pr.get("state") == "open" for pr in last):
        where = "pull request open"
    elif any(not rec.get("deleted") for rec in branches):
        where = "on a work branch"
    elif states:
        where = states[-1]
    else:
        where = "no branch yet"
    parts = [where, f"{done} of {len(tasks)} tasks done" if tasks else "no tasks yet"]
    asked = sum(1 for rec in (state.get("questions") or {}).values()
                if rec.get("slice") == sid and rec.get("status") != "answered")
    if asked:
        parts.append(f"{asked} open question" + ("s" if asked != 1 else ""))
    return " · ".join(parts)


def render_features(state: dict) -> str:
    """One row per 2.0 spec (``state["specs_2_0"]``, which ``view_state`` reads and the hand-edit base reuses):
    the feature in one line, the slug, the spec and its status page, and the state from the fold."""
    from crav1_2.names import VIEWS_DIR  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    lines = ["# Features", ""]
    slices = vm.slices_by_slug(state)
    slugs = [slug for slug in state.get("specs_2_0") or [] if slug in slices]
    # Parked specs sort after the active ones, and retired ones last (2.0.0-alpha.32); the state says which.
    slugs.sort(key=lambda slug: spec_lifecycle.STATES.index(spec_lifecycle.state_of(state, slug)))
    if not slugs:
        lines.append("(none)")
        return "\n".join(lines) + "\n"
    lines += ["| Feature | Slug | Spec | State |", "| --- | --- | --- | --- |"]
    for slug in slugs:
        rec = slices[slug]
        spec = posixpath.relpath(spec_rel(slug), VIEWS_DIR)
        status = posixpath.relpath(spec_rel(slug, "status.md"), VIEWS_DIR)
        feature = vm.label(state, rec["slice"]).replace("|", "\\|")
        where = _feature_state(state, rec["slice"])
        stopped = spec_lifecycle.state_line(state, slug)
        if stopped:
            where = stopped.removeprefix("State: ").replace("|", "\\|") + " · " + where
        lines.append(f"| {feature} | {slug} | [spec]({spec}) · [status]({status}) | {where} |")
    return "\n".join(lines) + "\n"


# Written with every note (2.0.0-alpha.17): always linked. The others exist only once `view` has run.
ALWAYS = ("facts.md", "decisions.md", "assumptions.md")


def index_links(views: bool = False) -> list[str]:
    """The Views lines the SoT index shows: the three pages written with every note, and the five generated
    views only when views are on (2.0.0-alpha.17), so every link resolves. The generated views sit in the views
    folder (2.0.0-alpha.25), so their links lead out of the SoT folder."""
    shown = [(rel, title) for rel, title in LINKS if views or rel in ALWAYS]
    return ["## Views", "", " · ".join(f"[{title}]({_index_link(rel)})" for rel, title in shown), ""]


def _index_link(name: str) -> str:
    return name if name in ALWAYS else posixpath.relpath(view_rel(name), SOT_DIR)
