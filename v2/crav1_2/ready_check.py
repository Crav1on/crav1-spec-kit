"""Read-only ready check for one 2.0 spec, from the event log only (2.0.0-alpha.34).

The check folds the project folder's events.jsonl and asks ``view_model.task_states`` (the one task-state
function the walk, ``crav1/views/ready.md`` and ``build next`` share) which tasks are ready, which wait and on
what. It reads no spec, plan, tasks, verify, claims or walk-progress file, writes nothing, runs no git command
except ``git config user.name``, and asks no host. With no slug (``choose_spec``, C068) it checks the @-mentioned
spec, else the latest edited spec folder (only file times are looked at, never ``_template/``), and asks which slug
when several fit.

The Run next rules that stay from the 1.x reader: merge order from ``branch.created`` ``base`` (a merge deadlock
and a branch loop block), release gates, approvals and their recorded yes (``Cleared:`` in 1.x), and claims
(another user's claim holds the task; the caller's own does not, through ``repo.by_user``).
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError, SchemaError
from crav1_2.names import PROJECT_DIR, SPECS_DIR
from crav1_2.repo import git_user, read_events
from crav1_2.schema import SPEC_SLUG

NOT_NAMED = "not named yet"
BUCKETS = ("ready", "waiting", "waits-in-order", "blocked", "needs-verify", "done")
COUNT_KEYS = ("ready", "waiting", "waits_in_order", "blocked", "needs_verify", "done")
NOT_CHECKED = {
    "host": "Whether the host merged a pull request the spec waits on (the check reads the event log only).",
}
SCENARIOS_ELSEWHERE = "Scenarios without a test: the spec check lists them; the ready check reads no spec file."


# Which spec (C068): the files the engine writes are not edits, so they do not make a spec the latest edited.
GENERATED = ("tasks.md", "verify.md", "status.md", "work-item.md", "walk-progress.md", "claims.md")
_MENTION = re.compile(rf"^@(?:(?:\./)?{re.escape(SPECS_DIR)}/([a-z0-9]+(?:-[a-z0-9]+)*)(?:/\S*)?"
                      rf"|([a-z0-9]+(?:-[a-z0-9]+)*))$")


def _edited_at(root: Path) -> int:
    """The newest modification time of the files in one spec folder, the generated views and progress left out.
    Only the times are looked at, never a file's text."""
    times = [path.stat().st_mtime_ns for path in root.rglob("*") if path.is_file()
             and path.name not in GENERATED and "build-progress" not in path.relative_to(root).parts]
    return max(times, default=0)


def choose_spec(repo: Path, words: list[str]) -> dict:
    """The spec a ready check is for: the slug word, else the ``@``-mentioned spec, else the latest edited spec
    folder under the specs folder (never ``_template/``). Several that fit equally are refused with a question
    that asks which slug; nothing is guessed."""
    ask = f"Say which slug: `{wt.command('walk', 'ready-check', '<slug>')}`."
    mentioned = []
    for word in words:
        found = _MENTION.fullmatch(word)
        if word.startswith("@") and not found:
            raise EngineError(f"Refused: {word} names no spec; mention a spec as @{SPECS_DIR}/<slug>/.")
        slug = (found.group(1) or found.group(2)) if found else word
        if slug not in mentioned:
            mentioned.append(slug)
    if len(mentioned) > 1:
        raise EngineError(f"Refused: several specs are named ({', '.join(mentioned)}). {ask}")
    if mentioned:
        how = "mentioned" if any(word.startswith("@") for word in words) else "named"
        return {"slug": mentioned[0], "how": how}
    specs = repo / SPECS_DIR
    folders = sorted(path for path in (specs.iterdir() if specs.is_dir() else [])
                     if path.is_dir() and SPEC_SLUG.fullmatch(path.name) and (path / "spec.md").is_file())
    if not folders:
        raise EngineError(f"Refused: there is no spec under {SPECS_DIR}/ yet, so there is nothing to check.")
    edited = {path.name: _edited_at(path) for path in folders}
    latest = max(edited.values())
    tied = [name for name, at in edited.items() if at == latest]
    if len(tied) > 1:
        raise EngineError(f"Refused: no slug was given and several specs were edited last, at the same time: "
                          f"{', '.join(tied)}. {ask}")
    return {"slug": tied[0], "how": "latest"}


def evaluate_chosen(repo: Path, words: list[str], user: str | None = None) -> dict:
    """``ready-check [<slug> | @<spec>]``: the ready check of the spec ``choose_spec`` picks, which says so first."""
    chosen = choose_spec(repo, words)
    out = evaluate(repo, chosen["slug"], user)
    if chosen["how"] != "named":
        said = ("the spec you mentioned" if chosen["how"] == "mentioned"
                else f"no slug was given, so the latest edited spec under {SPECS_DIR}/")
        out["chosen"] = chosen
        out["text"] = f"Spec: {chosen['slug']} ({said}).\n" + out["text"]
    return out


def slice_root(repo: Path, slug: str) -> Path:
    if not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
        raise EngineError(f"Refused: the slug is lowercase words with hyphens, as in {SPECS_DIR}/<slug>/.")
    root = repo / SPECS_DIR / slug
    if not root.is_dir():
        raise EngineError(f"Refused: there is no {SPECS_DIR}/{slug}/ folder.")
    return root


# ---------------------------------------------------------------- dependency order


def waves(tasks: list[dict]) -> list[int]:
    """Task ids in dependency order: wave by wave, lowest number first, cycles last."""
    ids = {task["id"] for task in tasks}
    deps = {task["id"]: task["deps"] for task in tasks}
    users: dict[int, list[int]] = {i: [] for i in ids}
    for task in tasks:
        for dep in task["deps"]:
            if dep in ids:
                users[dep].append(task["id"])
    indeg = {i: sum(1 for d in deps[i] if d in ids) for i in ids}
    wave = {i: 0 for i in ids if indeg[i] == 0}
    frontier = sorted(wave)
    while frontier:
        following = []
        for node in frontier:
            for user in users[node]:
                indeg[user] -= 1
                wave[user] = max(wave.get(user, 0), wave[node] + 1)
                if indeg[user] == 0:
                    following.append(user)
        frontier = sorted(following)
    placed = [i for i in ids if indeg[i] == 0]
    return sorted(placed, key=lambda i: (wave[i], i)) + sorted(ids - set(placed))


# ---------------------------------------------------------------- rows from the one state function


def _wait_phrase(pr) -> str:
    return f"waits for PR {pr} to merge" if pr else "waits for its pull request to merge"


def row_from_state(found: dict, label: str) -> dict:
    """One ready-check row from one ``task_states`` answer."""
    state, kind, why = found["state"], found.get("kind"), found.get("why") or ""
    row = {"task": found["handle"], "name": label, "deps": list(found.get("deps") or []),
           "dep_recorded": bool(found.get("recorded")), "state": state, "kind": kind}
    if found.get("who"):
        row["who"] = found["who"]
    if found.get("own_claim"):
        row["claim"] = row["own_claim"] = True
    if state == "done":
        failed = found.get("verify") in ("failed", "unverified")
        row.update(bucket="needs-verify" if failed else "done",
                   reason=f"verify recorded {found['verify']}" if failed else "")
    elif state in ("built", "verified"):
        row.update(bucket="waiting", held=True, reason=why,
                   merge_wait={"pr": found.get("pr"), "branch": found.get("branch"), "owner": "self"})
    elif state == "claimed":
        row.update(bucket="waiting", held=True, claim=True, reason=why)
    elif state == "held":
        row.update(bucket="blocked", reason=why)
        if kind in ("approval", "live"):
            row["approval"] = True
            row["reason"] = f"approval needed by {found.get('who')} (recorded)"
        elif kind == "release":
            row.update(bucket="waiting", held=True, release_gate=why)
        elif kind == "loop":
            row["loop"] = True
        elif kind == "deadlock":
            row["deadlock"] = why
        elif kind == "finding":
            row["finding"] = found.get("finding")
        elif kind == "question":
            # A question hold waits on its answer (1.x: a question-held task is waiting, not blocked).
            row.update(bucket="waiting", held=True, question=found.get("question"), scope=found.get("scope"))
    elif state == "waiting":
        if kind == "merge-order":
            row.update(bucket="waiting", held=True, reason=why,
                       merge_wait={"pr": None, "branch": None, "owner": "other"})
        else:
            tag = "recorded" if found.get("recorded") else "inferred"
            row.update(bucket="waits-in-order", reason=f"{why} ({tag})")
    else:
        row.update(bucket="ready", reason="")
    return row


# ---------------------------------------------------------------- classify, hold, result

_OWN_PUSHED = re.compile(
    r"\bpushed\b.*\bwaits? (?:for|on) (?:its|the) (?:merge|pull request|pr)\b"
    r"|\bwaits? (?:for|on) (?:its|the) (?:pull request'?s? |pr'?s? )?merge\b", re.I)


def classify(row: dict) -> tuple[str | None, dict]:
    """(kind, hold): kind is None, waiting, verify, loop, or blocker.

    For a waiting row, hold is what a dependent task inherits: who (`not named yet` when nobody is recorded; none
    for a merge or release wait) and whether an approval holds it.
    """
    kind = _classify(row)
    if kind != "waiting":
        return kind, {}
    if row.get("merge_wait") or row.get("release_gate"):
        return kind, {"who": None, "approval": bool(row.get("approval"))}
    who = row.get("who").strip() if isinstance(row.get("who"), str) else None
    return kind, {"who": who or NOT_NAMED, "approval": bool(row.get("approval"))}


def _classify(row: dict) -> str | None:
    bucket = str(row.get("bucket") or "")
    if bucket == "needs-verify":
        return "verify"
    if bucket in ("ready", "done", "waits-in-order"):
        return None
    if row.get("loop"):
        # Blocked on the map and here; other tasks can still start (1.154.0).
        return "loop"
    if row.get("deadlock") or row.get("finding"):
        return "blocker"
    if (row.get("merge_wait") or row.get("release_gate") or row.get("approval") or row.get("claim")
            or row.get("question")):
        return "waiting"
    return "blocker"


def propagate_held(rows: list[dict], held: dict[str, dict]) -> None:
    """A task that waits on a held task is held too (1.x 1.132.0)."""
    by_id = {row.get("task"): row for row in rows if row.get("task")}
    changed = True
    while changed:
        changed = False
        for row in rows:
            task = row.get("task")
            if not task or task in held or row.get("bucket") != "waits-in-order":
                continue
            deps = [dep for dep in row.get("deps") or [] if dep in held]
            if not deps:
                continue
            tag = "recorded" if row.get("dep_recorded") else "inferred"
            prs = {((by_id.get(dep) or {}).get("merge_wait") or {}).get("pr") for dep in deps}
            if all((by_id.get(dep) or {}).get("merge_wait") for dep in deps) and len(prs) == 1:
                pr = prs.pop()
                text = f"held, waits on {f'PR {pr}' if pr else 'its pull request'} to merge ({', '.join(deps)}, {tag})"
            else:
                text = "held, waits on " + ", ".join(deps) + f" ({tag})"
            row.update(bucket="waiting", reason=text, held=True, held_by=deps[0])
            source = held[deps[0]]
            if source.get("who"):
                row["who"] = source["who"]
            if source.get("approval"):
                row["approval"] = True
            who = row.get("who").strip() if isinstance(row.get("who"), str) else ""
            held[task] = {"who": who or NOT_NAMED, "approval": bool(row.get("approval"))}
            changed = True


def slice_result(rows: list[dict], kinds: list[str]) -> str:
    hard = [kind for kind in kinds if kind in ("blocker", "assumption")]
    verify_only = "verify" in kinds
    looped = [row for row in rows if row.get("loop") and row.get("task")]
    can_start = [row for row in rows if row.get("bucket") == "ready" and row.get("task")]
    held = [row for row in rows if row.get("bucket") == "waiting" and row.get("task")]
    if hard:
        return "not-ready"
    if can_start and (held or looped or verify_only):
        return "ready-partial"
    if (held or looped or verify_only) and not can_start:
        return "not-ready"
    return "ready"


def counts_for(rows: list[dict]) -> dict:
    counts = {key: 0 for key in COUNT_KEYS}
    for row in rows:
        if not row.get("task"):
            continue
        bucket = row.get("bucket") or ""
        if bucket == "ready":
            counts["ready"] += 1
        elif bucket == "waiting" or row.get("held"):
            counts["waiting"] += 1
        elif bucket in BUCKETS:
            counts[COUNT_KEYS[BUCKETS.index(bucket)]] += 1
    return counts


# ---------------------------------------------------------------- the check


def _fold(repo: Path) -> tuple[list[dict], dict | None, list[str]]:
    """(events, folded state, problems). A log that cannot be read is a problem, not a crash."""
    from crav1_2.fold import fold_events  # noqa: PLC0415

    try:
        events = read_events(repo)
    except SchemaError as exc:
        return [], None, [f"The event log ({PROJECT_DIR}/events.jsonl) was not read: {exc.message}"]
    return events, fold_events(events), []


def rows_for(events: list[dict], state: dict, slug: str, user: str | None, now: str | None = None) -> list[dict]:
    """The ready-check rows of one spec, built from ``task_states`` and nothing else."""
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2 import handover as ho  # noqa: PLC0415
    from crav1_2 import view_model as vm  # noqa: PLC0415

    latest = ho.latest_handovers(events)
    built = {task for task in latest if ho.unit_status(state, task, latest)["word"] == "built"}
    mine = cl.taken_by(events, user) if user else set()
    found = vm.task_states(state, slug, user, mine=mine, built=built, now=now)
    return [row_from_state(item, vm.label(state, tid)) for tid, item in found.items()]


def evaluate(repo: Path, slug: str, user: str | None = None, now: str | None = None) -> dict:
    """The 2.0 ready-check result for one spec, from the folded event log. Writes nothing, except an approval that
    the change implies (C046): the check records it itself, once, as verify and the merge do."""
    from crav1_2 import view_model as vm  # noqa: PLC0415

    if not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
        raise EngineError(f"Refused: the slug is lowercase words with hyphens, as in {SPECS_DIR}/<slug>/.")
    stopped = _stopped_spec(repo, slug)
    if stopped is not None:
        return stopped
    if user is None:
        user = git_user(repo)
    events, state, problems = _fold(repo)
    # A spec folder with no tasks in the log yet is a problem, not a refusal; neither is refused. Only the folder's
    # presence is looked at, never a file in it.
    if state is not None and slug not in vm.slices_by_slug(state) and not (repo / SPECS_DIR / slug).is_dir():
        raise EngineError(f"Refused: {slug} has no spec in the event log ({PROJECT_DIR}/events.jsonl). "
                          f"Add its first task: `task-add {slug} \"<label>\"`.")
    gate = _record_gates(repo, events, state, slug) if state is not None else None
    if gate and gate["wrote"]:
        events, state, problems = _fold(repo)
    rows = rows_for(events, state, slug, user, now) if state is not None else []
    kinds: list[str] = []
    held: dict[str, dict] = {}
    for row in rows:
        kind, hold = classify(row)
        if kind:
            kinds.append(kind)
        if kind == "waiting":
            row["bucket"] = "waiting"
            held[row["task"]] = hold
    propagate_held(rows, held)
    if not rows:
        kinds.append("blocker")
    result = slice_result(rows, kinds)
    order = waves([{"id": int(row["task"][1:]), "deps": [int(d[1:]) for d in row.get("deps") or []]}
                   for row in rows])
    by_task = {row["task"]: row for row in rows}
    ordered = [by_task[f"T{n}"] for n in order if f"T{n}" in by_task]
    out = {
        "ok": True,
        "slug": slug,
        "result": result,
        "counts": counts_for(rows),
        "tasks": [_public_row(row) for row in ordered],
        "can_start": [row["task"] for row in ordered if row["bucket"] == "ready"],
        "held": [row["task"] for row in ordered if row["bucket"] == "waiting"],
        "questions": sorted({row["question"] for row in rows if row.get("question")}),
        "findings": sorted({row["finding"] for row in rows if row.get("finding")}),
        # 2.0.0-alpha.43 (C144): a project pinned to another kit version than the engine that runs says so.
        "warnings": _pin_warnings(repo),
        "problems": problems + ([] if rows or problems else [f"{slug} has no tasks in the event log yet."]),
        "not_checked": [NOT_CHECKED["host"]],
        "scenarios": {"checked": False, "reason": SCENARIOS_ELSEWHERE},
        "user": user,
        "read": [f"{PROJECT_DIR}/events.jsonl"] if (repo / PROJECT_DIR / "events.jsonl").is_file() else [],
        "wrote": list(gate["wrote"]) if gate else [],
        "gates": _gate_lines(state, slug, gate) if state is not None else [],
        "cards": _gate_cards(gate, slug),
    }
    out["run_next"] = ready_ending(out)
    out["text"] = render(out)
    return out


def _record_gates(repo: Path, events: list[dict], state: dict, slug: str) -> dict | None:
    """The ready check's approval gate (C046): an open approval that the change implies (tests, docs or chores
    only) is recorded here, once, as verify and the merge record it; any other change stays held and gets one card.
    Git is read only when an approval is open. None when the spec has no open approval."""
    from crav1_2 import approval_gate as ag  # noqa: PLC0415
    from crav1_2 import view_model as vm  # noqa: PLC0415

    slice_rec = vm.slices_by_slug(state).get(slug)
    if not slice_rec or not ag.open_gates(state, slice_rec["slice"]):
        return None
    root = ag.gate_root(repo, state, slice_rec["slice"])
    return ag.record_implied(repo, state, events, slice_rec["slice"], slug, "ready", root)


def _gate_lines(state: dict, slug: str, gate: dict | None) -> list[str]:
    """The approval gates of the spec (C046): each passed one (``Approval implied: ...``, ``Approval skipped: ...``),
    and what this check recorded."""
    from crav1_2 import approval_gate as ag  # noqa: PLC0415
    from crav1_2 import view_model as vm  # noqa: PLC0415

    slice_rec = vm.slices_by_slug(state).get(slug)
    if not slice_rec:
        return []
    tasks = [rec["task"] for rec in vm.slice_tasks(state, slice_rec["slice"]) if not rec.get("removed")]
    lines = ag.notes_for(state, tasks)
    if gate and gate["implied"]:
        names = ", ".join(row["names"] for row in gate["implied"])
        lines.append(f"This check recorded the implied approval ({names}) in {' and '.join(gate['wrote'])}; the "
                     "hold is released. It is not the yes: a later yes is still recorded with record-approval.")
    return lines


def _gate_cards(gate: dict | None, slug: str) -> list[str]:
    """One card per approval the change does not imply: wait for it, or skip it with a typed reason."""
    from crav1_2 import approval_gate as ag  # noqa: PLC0415

    return [ag.card(row, "ready", slug) for row in (gate or {}).get("asked") or []]


def _pin_warnings(repo: Path) -> list[str]:
    from crav1_2.update import pin_warning  # noqa: PLC0415

    found = pin_warning(repo)
    return [found] if found else []


def _stopped_spec(repo: Path, slug: str) -> dict | None:
    """A parked or retired spec (2.0.0-alpha.32): the answer says so, names the resume word for a parked one, and
    reads no spec file. None for an active spec or a project with no log. A log that cannot be read is left to the
    check itself, which says why."""
    from crav1_2 import spec_lifecycle as sl  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415

    log = repo / PROJECT_DIR / "events.jsonl"
    if not log.is_file():
        return None
    try:
        state = fold_events(read_events(repo))
    except (EngineError, SchemaError, OSError, ValueError):
        return None
    word = sl.state_of(state, slug)
    if word == sl.ACTIVE:
        return None
    line = sl.state_line(state, slug)
    if word == sl.PARKED:
        ending = wt.run_next("The spec is parked; no task of it is ready. Bring it back first:", "spec",
                             "resume-spec", slug)
    else:
        ending = wt.run_next("The spec is retired; no task of it is ready. See what the Source of Truth holds:",
                             "what-do-we-know", "show-sot")
    out = {"ok": True, "slug": slug, "result": word, "state": word, "counts": {}, "tasks": [], "can_start": [],
           "held": [], "questions": [], "findings": [], "warnings": [], "problems": [], "not_checked": [],
           "scenarios": {"checked": False, "reason": SCENARIOS_ELSEWHERE},
           "read": [f"{PROJECT_DIR}/events.jsonl"], "wrote": [], "run_next": ending}
    out["text"] = f"Ready check: {slug}\n{line}. The ready check read no spec file.\n\n{ending}"
    return out


def _public_row(row: dict) -> dict:
    out = {"task": row["task"], "name": row.get("name") or "", "bucket": row["bucket"],
           "reason": row.get("reason") or "", "who": row.get("who"), "deps": row.get("deps") or []}
    if row.get("held_by"):
        out["held_by"] = row["held_by"]
    if row.get("warning"):
        out["warning"] = row["warning"]
    return out


# ---------------------------------------------------------------- plain text

RESULT_WORDS = {
    "ready": "every task that is not done can start now, or only waits in order",
    "ready-partial": "some tasks can start now and some are held",
    "not-ready": "nothing can start yet, or a blocker is still open",
}
BUCKET_TITLE = {
    "ready": "Ready now", "waiting": "Waiting", "waits-in-order": "Waits in order",
    "blocked": "Blocked", "needs-verify": "Needs verify", "done": "Done",
}


def label(row: dict) -> str:
    """Plain name first, the task id in parentheses."""
    name = (row.get("name") or "").strip()
    return f"{name} ({row['task']})" if name else row["task"]


def render(out: dict) -> str:
    counts = out["counts"]
    lines = [
        f"Ready check for {out['slug']} ({'' if out.get('wrote') else 'read-only, '}kit 2.0 engine, event log only)",
        "",
        f"Result: {RESULT_WORDS[out['result']]} ({out['result']}).",
        "Ready {ready}, Waiting {waiting}, Waits in order {waits_in_order}, Blocked {blocked}, "
        "Needs verify {needs_verify}, Done {done}.".format(**counts),
    ]
    for bucket in BUCKETS:
        rows = [row for row in out["tasks"] if row["bucket"] == bucket]
        if not rows:
            continue
        lines += ["", BUCKET_TITLE[bucket]]
        for row in rows:
            why = row["reason"]
            if row["bucket"] == "waiting" and row.get("who") and row["who"] not in why:
                why = f"{why}. Waiting for {row['who']}" if why else f"Waiting for {row['who']}"
            lines.append(f"- {label(row)}" + (f": {why}" if why and bucket != "done" else ""))
    if out.get("gates") or out.get("cards"):
        lines += ["", "Approval gates:"] + [f"- {line}" for line in out.get("gates") or []]
        lines += [card.rstrip("\n") for card in out.get("cards") or []]
    for warning in out["warnings"]:
        lines += ["", f"Warning: {warning}."]
    for problem in out["problems"]:
        lines += ["", f"Problem: {problem}"]
    lines += ["", "Not checked here:"] + [f"- {item}" for item in out["not_checked"]]
    scenarios = out["scenarios"]
    if scenarios["checked"]:
        found = scenarios.get("scenarios") or []
        if found:
            lines += ["", "Scenarios without a test"]
            for item in found:
                title = (item.get("title") or "").strip()
                ident = item.get("id") or ""
                lines.append(f"- {title} ({ident})" if title else f"- {ident}")
        flagged = scenarios.get("problems") or []
        if flagged:
            lines += ["", "Scenario problems in spec.md"]
            lines += [f"- line {row['line']}: {row['message']}" for row in flagged]
    else:
        lines.append(f"- {scenarios['reason']}")
    wrote = out.get("wrote") or []
    lines += ["", "Source: " + (", ".join(out["read"]) or "(no event log)"),
              f"Wrote {', '.join(wrote)} (the implied approval only)." if wrote else "Wrote nothing."]
    if out.get("run_next"):
        lines += ["", out["run_next"].rstrip("\n")]
    return "\n".join(lines) + "\n"


def ready_ending(out: dict) -> str:
    """One Run next block. It names a command and runs nothing."""
    slug = out["slug"]
    if out.get("findings") and not out["can_start"]:
        return wt.run_next("A kept review finding blocks the plan. Walk the spec so the part it names runs again:",
                           "walk", "look-ahead", slug)
    if out.get("questions") and not out["can_start"]:
        # 2.0.0-alpha.35: a held question waits for its answer; settling it is the next step.
        return wt.run_next("An open question holds the tasks that are not done. Settle it, one card at a time:",
                           "walk", "settle-questions", slug)
    if out["can_start"]:
        count = len(out["can_start"])
        return wt.run_next(f"{count} task{'s' if count > 1 else ''} can start. Build them, one fresh worker per task:",
                           "build", "build-branch", slug)
    return wt.run_next("Nothing can start yet. See which parts of the flow must rerun first:", "walk", "look-ahead",
                       slug)
