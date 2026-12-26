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
    """(state word, why) for one task: ``task_states`` for its slice (2.0.0-alpha.34), or removed."""
    if task.get("removed"):
        later = task["removed"].get("replaced_by")
        return "removed", f"replaced by {handles.get(later, handle(later))}" if later else "removed"
    rec = (state.get("slices") or {}).get(task.get("slice")) or {}
    found = task_states(state, rec.get("slug") or "").get(task["task"])
    if found is None:
        return "ready", "nothing it waits on is open"
    return found["state"], found["why"]


# One task-state function on the folded log (2.0.0-alpha.34, A5 F2, decision 14) ---------------------------------

STATES = ("ready", "waiting", "held", "claimed", "built", "verified", "done")
RELEASE_ROLE = "release"  # an approval.requested with this role is a release gate: the first release, then a prod yes
LIVE_ROLE = "live"


def _branch_names(state: dict) -> tuple[dict[str, str], dict[str, str | None], dict[str, dict]]:
    """(task id -> its latest live branch name, branch name -> its base, branch name -> its latest open pull request).

    A deleted branch still places a task that was built there; a branch is named by its name (a name may be
    recorded twice, and either record counts).
    """
    placed: dict[str, str] = {}
    base: dict[str, str | None] = {}
    for rec in sorted((state.get("branches") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["branch"])):
        if rec.get("missing") or not rec.get("name"):
            continue
        base[rec["name"]] = rec.get("base")
        for task in rec.get("tasks") or []:
            placed[task] = rec["name"]
    names = {bid: rec.get("name") for bid, rec in (state.get("branches") or {}).items()}
    open_pr: dict[str, dict] = {}
    for bid, prs in branch_prs(state).items():
        for pr in prs:
            if names.get(bid) and not pr.get("merged") and not pr.get("closed"):
                open_pr[names[bid]] = pr
    return placed, base, open_pr


def _merged_names(state: dict) -> set[str]:
    names = {bid: rec.get("name") for bid, rec in (state.get("branches") or {}).items()}
    return {names[bid] for bid, prs in branch_prs(state).items() for pr in prs if pr.get("merged") and names.get(bid)}


def _cycle_of(start: str, deps: dict[str, list[str]]) -> list[str] | None:
    """The first loop of ``after_tasks`` through ``start``, as a path that ends where it starts, or None."""
    stack = [(start, [start])]
    seen: set[str] = set()
    while stack:
        node, path = stack.pop()
        for dep in deps.get(node, []):
            if dep == start:
                return path + [start]
            if dep not in seen and dep in deps:
                seen.add(dep)
                stack.append((dep, path + [dep]))
    return None


def _branch_loop(name: str, base: dict[str, str | None]) -> list[str] | None:
    """Work branches whose bases point at each other: B on C and C on B. The loop as a path, or None."""
    path, at = [name], base.get(name)
    while at in base and at not in path:
        path.append(at)
        at = base.get(at)
    if at == name and len(path) > 1:
        return path + [name]
    return None


def _finding_holds(state: dict, slug: str) -> list[dict]:
    """Kept findings with blocks plan on this spec that are not closed (2.0.0-alpha.33 records them)."""
    reviews = state.get("reviews") or {}
    out = []
    for rec in sorted((state.get("findings") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["finding"])):
        review = reviews.get(rec.get("review")) or {}
        if (rec.get("state") == "kept" and rec.get("blocks") == "plan" and not rec.get("closed")
                and not rec.get("missing") and review.get("ref") == slug):
            out.append(rec)
    return out


def task_states(state: dict, slug: str, user: str | None = None, *, mine: set[str] | None = None,
                built: set[str] | None = None, here: dict[str, str] | None = None,
                now: str | None = None) -> dict[str, dict]:
    """task id -> {"state", "why", "kind", ...} for every task of the spec, from the folded log only.

    The state is one of ``STATES``. It reads ``task.*``, ``claim.*``, ``approval.*``, ``verify.recorded``,
    ``pr.*``, ``branch.created`` (its ``base``: merge order), kept ``finding.recorded`` with ``blocks: plan`` and
    (2.0.0-alpha.35) the live ``question.held`` whose scope covers the task: full, or the task's ``step``.
    A task waits only on its recorded ``after_tasks``: with none it waits on nothing (A5 P17); no wait is ever
    inferred from order or position.

    ``user`` is whose claims do not hold a task; ``mine`` is the claim ids ``repo.by_user`` gave for them (a claim
    whose owner is ``user`` counts too). ``built`` is the task ids a worker's handover marks built; ``here`` is the
    branch a caller would build an unplaced task on (``build next``). Removed tasks are left out.
    """
    from crav1_2.fold_types import active_claims  # noqa: PLC0415

    slice_rec = slices_by_slug(state).get(slug)
    if not slice_rec:
        return {}
    handles = task_handles(state)
    tasks = [rec for rec in slice_tasks(state, slice_rec["slice"]) if not rec.get("removed")]
    every = state.get("tasks") or {}
    placed, base, open_pr = _branch_names(state)
    merged = _merged_names(state)
    built = set(built or ())
    here = dict(here or {})
    mine = set(mine or ())
    claims = sorted(active_claims(state, now).values(), key=lambda rec: (rec.get("at", ""), rec["claim"]))
    approvals = [rec for rec in sorted((state.get("approvals") or {}).values(),
                                       key=lambda rec: (rec.get("at", ""), rec["approval"]))
                 if not rec.get("recorded") and not rec.get("missing") and not rec.get("skipped")]
    release_out = any(pr.get("release") and pr.get("merged") for pr in (state.get("prs") or {}).values())
    findings = _finding_holds(state, slug)
    # Question holds (2.0.0-alpha.35, decision 42): only a live hold whose scope covers the task holds it; an open
    # question with no hold blocks nothing.
    from crav1_2 import holds as hl  # noqa: PLC0415  holds reads this module

    question_holds = hl.live_holds(state, slice_rec["slice"])
    deps_of ={rec["task"]: [dep for dep in rec.get("after_tasks") or [] if dep in every] for rec in tasks}
    name = lambda tid: handles.get(tid, handle(tid))  # noqa: E731

    def done(tid: str) -> bool:
        rec = every.get(tid) or {}
        return bool(rec.get("done")) or (placed.get(tid) in merged and not rec.get("removed"))

    def on_branch(tid: str) -> bool:
        """Built or verified on a branch whose merge is still ahead."""
        rec = every.get(tid) or {}
        verified = ((rec.get("verify") or {}).get("result") == "verified")
        return tid in built or verified or placed.get(tid) in open_pr

    out: dict[str, dict] = {}
    for rec in tasks:
        tid = rec["task"]
        mine_branch = placed.get(tid) or here.get(tid)
        row = {"task": tid, "handle": name(tid), "branch": placed.get(tid), "deps": [name(d) for d in deps_of[tid]],
               "recorded": bool(rec.get("after_tasks"))}
        out[tid] = row
        pr = open_pr.get(placed.get(tid) or "")
        verify = (rec.get("verify") or {}).get("result")
        if done(tid):
            branch_pr = next((p for bid, brec in (state.get("branches") or {}).items()
                              if brec.get("name") == placed.get(tid) for p in branch_prs(state).get(bid) or []
                              if p.get("merged")), None)
            why = f"pull request {branch_pr.get('number')} {pr_state(branch_pr)}" if branch_pr else "ticked"
            row.update(state="done", kind="done", why=why, verify=verify)
            continue
        if verify == "verified" and (pr or placed.get(tid)):
            wait = f"PR {pr.get('number')}" if pr else "its pull request"
            row.update(state="verified", kind="merge", pr=pr.get("number") if pr else None,
                       why=f"verified on {placed.get(tid)}, waits for {wait} to merge")
            continue
        if pr or tid in built:
            row.update(state="built", kind="merge", pr=pr.get("number") if pr else None,
                       why=f"waits for PR {pr.get('number')} to merge" if pr else "built, waiting for the merge")
            continue
        claim = next((item for item in claims if tid in (item.get("tasks") or [])), None)
        if claim and not (claim["claim"] in mine or (user and claim.get("owner") == user)):
            row.update(state="claimed", kind="claim", who=claim.get("owner"),
                       why=f"claimed by {claim.get('owner')} until {claim.get('until')}")
            continue
        if claim:
            row["own_claim"] = True
        if findings:
            first = findings[0]
            row.update(state="held", kind="finding", finding=first["finding"],
                       why=f"finding {handle(first['finding'])} blocks the plan: {first.get('text', '')}")
            continue
        held_by = [hold for hold in question_holds if hl.covers(hold["scope"], rec)]
        if held_by:
            first = held_by[0]
            wait = f"; waits for {first['waits_for']}" if first.get("waits_for") else ""
            row.update(state="held", kind="question", question=first["question"], scope=first["scope"],
                       who=first.get("who"), waits_for=first.get("waits_for"),
                       why=f"held by question {handle(first['question'])}: {first['text']}{wait}")
            continue
        holds = [item for item in approvals if tid in (item.get("holds") or [])]
        gates = [item for item in holds if item.get("role") == RELEASE_ROLE]
        others = [item for item in holds if item.get("role") != RELEASE_ROLE]
        # C046: a test-only, docs-only or chore-only change is an implied approval; the live yes is never implied.
        from crav1_2.approval_gates import implied_kind, implied_line  # noqa: PLC0415

        implied = implied_kind(rec) if others and all(i.get("role") != LIVE_ROLE for i in others) else None
        if implied:
            row["implied"] = implied_line(implied, name(tid))
            others = []
        if others:
            roles = ", ".join(item.get("role", "") for item in others)
            row.update(state="held", kind="live" if any(i.get("role") == LIVE_ROLE for i in others) else "approval",
                       who=roles, approval=True, why=f"held for approval by {roles}")
            continue
        cycle = _cycle_of(tid, deps_of)
        if cycle:
            row.update(state="held", kind="cycle", why="cycle " + " → ".join(name(t) for t in cycle) + " (recorded)")
            continue
        loop = _branch_loop(mine_branch, base) if mine_branch else None
        if loop:
            row.update(state="held", kind="loop", why="in a loop: " + " waits on ".join(loop))
            continue
        why, kind, deadlock, waited = None, None, None, None
        for dep in deps_of[tid]:
            if done(dep):
                continue
            other = placed.get(dep) or here.get(dep)
            if mine_branch and other == mine_branch and on_branch(dep):
                continue  # built or verified on the same branch: it ticks with this one's merge
            if mine_branch and other and base.get(mine_branch) == other and on_branch(dep):
                continue  # this branch is stacked on the dependency's branch (merge order)
            if mine_branch and other and other != mine_branch and base.get(other) == mine_branch:
                dep_pr = open_pr.get(other)
                when = f"PR {dep_pr.get('number')}" if dep_pr else f"branch {other}"
                deadlock = (f"Merge deadlock: {name(tid)} is on {mine_branch} and waits on {name(dep)}, which ticks "
                            f"only when {when} merges, and {other} merges after {mine_branch}.")
                break
            waited = dep
            if other and mine_branch and other != mine_branch:
                why, kind = f"waits for branch {other} to merge ({name(dep)})", "merge-order"
            else:
                why, kind = f"waits on {name(dep)}", "order"
            break
        if deadlock:
            row.update(state="held", kind="deadlock", why=deadlock)
            continue
        if why:
            row.update(state="waiting", kind=kind, why=why, waits_on=name(waited))
            continue
        if gates:
            row.update(state="held", kind="release", release_gate=True,
                       why=("waits for a prod yes after the first release" if release_out
                            else "waits for the first release and a prod yes"))
            continue
        row.update(state="ready", kind="ready", why="nothing it waits on is open")
    return out
