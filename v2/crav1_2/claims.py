"""``claim``: who builds which tasks of a branch, as ``claim.taken`` and ``claim.released`` events (C095, C094).

The claims live in the log only; the project's claims view (``views/claims.md``) stays the generated view (decision 18). The
log is merged by union (``.gitattributes`` from ``init``), so two claims taken on two branches both load.

- ``claim take <slug> branch <name> [tasks <T>...] [hours <N>] [yes]``: one ``claim.taken`` for the caller (git
  ``user.name``) on tasks of a branch the log records. Tasks default to the branch's open tasks. A task with an
  active claim by someone else is refused, naming the owner and the until; the caller's own claim on the same
  branch is renewed under the same claim id. until is now plus hours (default 24, at most 168).
- ``claim release <slug> branch <name> [why "<text>"] [yes]``: ``claim.released`` for the caller's own claim.
- ``claim prune <slug> [yes]``: ``claim.released`` (why ``finished``) for every active claim whose tasks are all
  done or removed, or whose branch has a merged pull request or was deleted. No card (C095): it clears only finished
  claims and prints ``Cleared N finished claims``. ``ship merge`` and ``plan write`` clear them the same way.
- ``claim list <slug>``: read-only. Active claims, a warning for a claim held more than ``claim_max_age`` days
  (settings, default three) that names ``claim release`` and is never cleared on its own, one short line instead
  when the claim is verified and waits only for its merge, or a not-stale line when its pull request is open; and a
  double claim (two owners on one task, as a union merge can leave) flagged; the earlier one stands. The kit never
  releases an open claim: it holds until its owner releases it, its work finishes, or the until its owner chose.

Every word takes ``repo <name>`` from the client repo record as the ship words do. The shared log readers the build
words use (the caller, the events in true order, every live record of one branch name) live here too.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError
from crav1_2.fold_types import active_claims
from crav1_2.ids import new_id

WORDS = ("take", "release", "prune", "list")
DEFAULT_HOURS = 24
MAX_HOURS = 168
OLD_DAYS = 3
USAGE = ("claim take <slug> branch <name> [tasks <T>...] [hours <N>] | claim release <slug> branch <name> "
         "[why \"<text>\"] | claim prune <slug> | claim list <slug>; each takes [repo <name>], and the writes yes "
         "at the end")
RELEASED_BY_OWNER = "released by the owner of the claim"


# Shared readers ------------------------------------------------------------------


def me(project: Path) -> str:
    """The caller: git ``user.name`` of the project repo, the engine's own ``for``. Refuses when git has none."""
    from crav1_2.repo import NO_USER, git_user  # noqa: PLC0415

    name = git_user(project)
    if not name:
        raise EngineError(NO_USER)
    return name


def taken_by(events: list[dict], user: str) -> set[str]:
    """The claim ids ``user`` took (2.0.0-alpha.26): claim.taken lines written for them, through ``repo.by_user``.

    A claim.taken line with no ``for`` (written before alpha.26) still counts by its owner field.
    """
    from crav1_2.repo import by_user  # noqa: PLC0415

    mine = {event["data"].get("claim") for event in by_user(events, user) if event.get("type") == "claim.taken"}
    old = {event["data"].get("claim") for event in events
           if event.get("type") == "claim.taken" and not event.get("for") and event["data"].get("owner") == user}
    return mine | old


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(text: str) -> datetime:
    return datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text).astimezone(timezone.utc)


def ordered_events(project: Path) -> list[dict]:
    """The main and personal log in true order, each id once."""
    from crav1_2.order import true_order  # noqa: PLC0415
    from crav1_2.repo import read_all_events  # noqa: PLC0415

    unique: dict[str, dict] = {}
    for event in read_all_events(project):
        unique.setdefault(event["id"], event)
    return true_order(list(unique.values()))


def writers(events: list[dict], kind: str, key: str) -> dict[str, str | None]:
    """item id -> the ``for`` of the first event of ``kind`` that made it."""
    out: dict[str, str | None] = {}
    for event in events:
        if event["type"] == kind:
            out.setdefault(event["data"].get(key), event.get("for"))
    return out


def branch_group(state: dict, name: str, repo_name: str | None, slice_id: str | None = None) -> list[dict]:
    """Every live ``branch.created`` record of one name and repo, oldest first (a name may be recorded twice)."""
    recs = [rec for rec in (state.get("branches") or {}).values()
            if rec.get("name") == name and rec.get("repo") == repo_name and not rec.get("deleted")
            and not rec.get("missing") and (slice_id is None or rec.get("slice") == slice_id)]
    recs.sort(key=lambda rec: (rec.get("at", ""), rec["branch"]))
    return recs


def group_ids(state: dict, name: str, repo_name: str | None) -> set[str]:
    """Branch ids of every record of the name and repo, deleted ones included (their pull requests count)."""
    return {rec["branch"] for rec in (state.get("branches") or {}).values()
            if rec.get("name") == name and rec.get("repo") == repo_name}


def group_tasks(recs: list[dict]) -> list[str]:
    out: list[str] = []
    for rec in recs:
        for task in rec.get("tasks") or []:
            if task not in out:
                out.append(task)
    return out


def merged_branch(state: dict, ids: set[str]) -> dict | None:
    """The merged pull request of any of these branch ids, if one is recorded."""
    prs = vm.branch_prs(state)
    for bid in ids:
        for pr in prs.get(bid, []):
            if pr.get("merged"):
                return pr
    return None


def task_done(state: dict, task_id: str) -> bool:
    """Ticked, or on a branch whose pull request is merged (any record of that branch name counts)."""
    task = (state.get("tasks") or {}).get(task_id) or {}
    if task.get("done"):
        return True
    return merged_branch(state, task_branch_ids(state, task_id)) is not None


def task_branch_ids(state: dict, task_id: str) -> set[str]:
    """Every branch id of every branch name a record lists the task on (a name may be recorded twice)."""
    ids: set[str] = set()
    for rec in (state.get("branches") or {}).values():
        if task_id in (rec.get("tasks") or []):
            ids |= group_ids(state, rec.get("name"), rec.get("repo")) if rec.get("name") else {rec["branch"]}
    return ids


def claim_positions(events: list[dict]) -> dict[str, int]:
    """claim id -> the position of its first claim.taken in true order."""
    out: dict[str, int] = {}
    for index, event in enumerate(events):
        if event["type"] == "claim.taken":
            out.setdefault(event["data"]["claim"], index)
    return out


def others_on(state: dict, tasks: list[str], owner: str, now: str | None = None) -> list[tuple[str, dict]]:
    """(task, claim) for each task with an active claim by someone other than ``owner``."""
    out = []
    for rec in sorted(active_claims(state, now).values(), key=lambda rec: (rec.get("at", ""), rec["claim"])):
        if rec.get("owner") == owner:
            continue
        for task in rec.get("tasks") or []:
            if task in tasks:
                out.append((task, rec))
    return out


def own_claim(state: dict, ids: set[str], owner: str, now: str | None = None,
              events: list[dict] | None = None) -> dict | None:
    """The caller's active claim on any record of the branch, if there is one.

    With ``events`` (2.0.0-alpha.26), a claim is the caller's only when its claim.taken line was written for them
    (``taken_by``): a line someone else wrote that names the caller as owner is not the caller's to renew or release.
    """
    taken = taken_by(events, owner) if events is not None else None
    mine = [rec for rec in active_claims(state, now).values() if rec.get("owner") == owner and rec.get("branch") in ids
            and (taken is None or rec["claim"] in taken)]
    mine.sort(key=lambda rec: (rec.get("at", ""), rec["claim"]))
    return mine[-1] if mine else None


def finished_claims(state: dict, slice_id: str | None, now: str | None = None, ticked: set[str] | None = None) -> list[dict]:
    """Active claims (any owner) whose tasks are all done or removed, or whose branch merged or was deleted."""
    branches = state.get("branches") or {}
    tasks = state.get("tasks") or {}
    out = []
    for rec in sorted(active_claims(state, now).values(), key=lambda rec: (rec.get("at", ""), rec["claim"])):
        branch = branches.get(rec.get("branch")) or {}
        if slice_id is not None and branch.get("slice") != slice_id:
            continue
        ids = group_ids(state, branch.get("name"), branch.get("repo")) if branch.get("name") else {rec.get("branch")}
        over = all(task_done(state, task) or (tasks.get(task) or {}).get("removed") or task in (ticked or set())
                   for task in rec.get("tasks") or [])
        gone = merged_branch(state, ids) is not None or bool(branch.get("deleted"))
        if over or gone:
            out.append(rec)
    return out


def age_text(at: str | None, now: datetime | None = None) -> tuple[str, float]:
    if not at:
        return "unknown", 0.0
    moment = now or datetime.now(timezone.utc)
    hours = max((moment - parse_utc(at)).total_seconds() / 3600, 0.0)
    if hours < 48:
        return f"{int(hours)} h", hours / 24
    return f"{int(hours // 24)} days", hours / 24


def max_age(project: Path) -> int:
    """The old-claim age in days: ``claim_max_age`` in the shared settings (1.x ``Claim max age:``), else three."""
    from crav1_2 import settings  # noqa: PLC0415

    try:
        return int(settings.effective(project).get("claim_max_age") or OLD_DAYS)
    except EngineError:
        return OLD_DAYS


def open_pr_of(state: dict, ids: set[str]) -> dict | None:
    """The latest pull request of these branch ids that is neither merged nor closed."""
    prs = [pr for bid in ids for pr in vm.branch_prs(state).get(bid, []) if not pr.get("merged") and not pr.get("closed")]
    prs.sort(key=lambda pr: (pr.get("at", ""), pr["pr"]))
    return prs[-1] if prs else None


def claim_note(state: dict, rec: dict, slug: str, days_max: int, now: datetime | None = None) -> dict:
    """How old one active claim is, and what that means (C095). Never clears anything.

    ``kind`` is ``fresh`` (held up to ``days_max`` days), ``verified`` (older, every task verified and only the
    merge is left: one short line), ``waits-pr`` (older, its pull request is open: not stale, it waits for that
    pull request), or ``old`` (older and nothing waits: the warning that names ``claim release``)."""
    branches = state.get("branches") or {}
    branch = branches.get(rec.get("branch")) or {}
    name = branch.get("name") or "?"
    ids = group_ids(state, name, branch.get("repo")) if branch.get("name") else {rec.get("branch")}
    age, days = age_text(rec.get("at"), now)
    out = {"kind": "fresh", "age": age, "branch": name, "line": None, "pr": None}
    if days <= days_max:
        return out
    tasks = state.get("tasks") or {}
    verified = bool(rec.get("tasks")) and all(((tasks.get(task) or {}).get("verify") or {}).get("result") == "verified"
                                              for task in rec.get("tasks") or [])
    pr = open_pr_of(state, ids)
    if verified:
        wait = f"pull request {pr['number']}" if pr else "its pull request"
        out.update(kind="verified", pr=pr.get("number") if pr else None,
                   line=f"Verified; waits only for {wait} to merge.")
    elif pr:
        out.update(kind="waits-pr", pr=pr["number"],
                   line=f"Not stale: it waits for pull request {pr['number']} to merge.")
    else:
        out.update(kind="old", line=f"Warning: held more than {days_max} day{'s' if days_max != 1 else ''}. If "
                                    "the work stopped, release it: "
                                    f"`claim release {slug} branch {name}`. It is never cleared on its own.")
    return out


def claim_notes(state: dict, slug: str, slice_id: str, days_max: int, now: datetime | None = None) -> list[dict]:
    """One note per active claim of the spec that is older than ``days_max`` days, in claim order (read-only)."""
    branches = state.get("branches") or {}
    handles = vm.task_handles(state)
    out = []
    for rec in sorted(active_claims(state).values(), key=lambda rec: (rec.get("at", ""), rec["claim"])):
        if (branches.get(rec.get("branch")) or {}).get("slice") != slice_id:
            continue
        note = claim_note(state, rec, slug, days_max, now)
        if note["kind"] != "fresh":
            names = ", ".join(handles.get(task, task) for task in rec.get("tasks") or [])
            out.append({**note, "claim": rec["claim"], "owner": rec.get("owner"), "tasks": names,
                        "text": f"{rec.get('owner')}'s claim on {note['branch']} ({names}), held {note['age']}: "
                                f"{note['line']}"})
    return out


def prune_events(state: dict, slice_id: str | None) -> tuple[list[dict], str]:
    """The ``claim.released`` (why ``finished``) events for every finished claim, and one summary line. No card:
    a finished claim holds nothing (the merge, the plan write and ``claim prune`` use it)."""
    found = finished_claims(state, slice_id)
    count = len(found)
    line = f"Cleared {count} finished claim{'s' if count != 1 else ''}."
    return [sg.event("claim.released", {"claim": rec["claim"], "why": "finished"}) for rec in found], line


def claimed_tasks(state: dict, task_ids: list[str], caller: str | None) -> list[tuple[str, dict]]:
    """(task, claim) for each of ``task_ids`` that someone other than ``caller`` holds an active claim on. A plan
    rewrite leaves these tasks unchanged: no renumber, reorder, rewrite or removal (C095)."""
    return others_on(state, list(task_ids), caller or "")


def run_next(lines: list[tuple[str, str]]) -> str:
    """The engine's ending: Run next, then a why line and a command line per entry."""
    text = "Run next:\n" + "".join(f"{why}\n`{command}`\n" for why, command in lines)
    check_ending(text)
    return text


# Words -------------------------------------------------------------------------


def _words(args: list[str]) -> tuple[str, str, list[str], str | None, bool]:
    words = list(args)
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: claim takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = words[0], words[1:]
    rest, name = sg.take_repo(rest)
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        rest = rest[:-1]
        if word == "list":
            raise EngineError("Refused: claim list only reads; it takes no yes.")
    if not rest:
        raise EngineError(f"Refused: claim {word} takes the slice slug next. Words: {USAGE}.")
    return word, rest[0], rest[1:], name, yes


def claim_word(project: Path, args: list[str]) -> dict:
    word, slug, rest, name, yes = _words(args)
    return {"take": take_word, "release": release_word, "prune": prune_word, "list": list_word}[word](
        project, slug, rest, name, yes)


def _options(rest: list[str], allowed: tuple[str, ...], word: str) -> dict:
    """``branch <name>``, ``tasks <T>...``, ``hours <N>`` and ``why "<text>"`` in any order, each once."""
    out: dict = {}
    words = list(rest)
    while words:
        key = words.pop(0)
        if key not in allowed or key in out or not words:
            raise EngineError(f"Refused: claim {word} takes {', '.join(allowed)}. Got {key}. Words: {USAGE}.")
        if key == "tasks":
            out["tasks"] = []
            while words and words[0] not in allowed:
                out["tasks"].extend(part for part in words.pop(0).split(",") if part)
        else:
            out[key] = words.pop(0)
    return out


def _branch(state: dict, slice_rec: dict | None, slug: str, branch: str | None, repo_name: str | None) -> list[dict]:
    if not branch:
        raise EngineError(f"Refused: name the branch: branch <name>. See the branches: `build map {slug}`.")
    recs = branch_group(state, branch, repo_name, slice_rec["slice"] if slice_rec else "")
    if not recs:
        where = f" in repo {repo_name}" if repo_name else ""
        raise EngineError(f"Refused: the log has no record of branch {branch}{where} for {slug}. Record it first: "
                          f"`build launch {slug} branch {branch}` or `ship branch {slug}`.")
    return recs


def take_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events, read_all_events  # noqa: PLC0415

    opts = _options(rest, ("branch", "tasks", "hours"), "take")
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    owner = me(project)
    recs = _branch(state, slice_rec, slug, opts.get("branch"), repo_name)
    branch = opts["branch"]
    hours = opts.get("hours", str(DEFAULT_HOURS))
    if not hours.isdigit() or not 1 <= int(hours) <= MAX_HOURS:
        raise EngineError(f"Refused: hours is a whole number from 1 to {MAX_HOURS}; the default is {DEFAULT_HOURS}.")
    handles = vm.task_handles(state)
    tasks_rec = state.get("tasks") or {}
    on_branch = group_tasks(recs)
    if opts.get("tasks"):
        tasks = sg.task_refs(state, slice_rec, opts["tasks"], slug)
        for task in tasks:
            rec = tasks_rec.get(task) or {}
            if rec.get("removed"):
                raise EngineError(f"Refused: {handles.get(task, task)} is removed; it is not claimed.")
            if task_done(state, task):
                raise EngineError(f"Refused: {handles.get(task, task)} is done; it is not claimed.")
            if task not in on_branch:
                raise EngineError(f"Refused: {handles.get(task, task)} is not a task of {branch}. Claim it on its own "
                                  f"branch; see `build map {slug}`.")
    else:
        tasks = [task for task in on_branch
                 if not (tasks_rec.get(task) or {}).get("removed") and not task_done(state, task)]
        if not tasks:
            raise EngineError(f"Refused: {branch} has no open tasks to claim.")
    taken = others_on(state, tasks, owner)
    if taken:
        task, rec = taken[0]
        raise EngineError(f"Refused: {handles.get(task, task)} is claimed by {rec.get('owner')} until "
                          f"{rec.get('until')}. They release it with `claim release {slug} branch {branch}`, or "
                          "the claim ends at its until.")
    ids = {rec["branch"] for rec in recs}
    mine = own_claim(state, ids, owner, events=read_all_events(project))
    until = (datetime.now(timezone.utc) + timedelta(hours=int(hours))).strftime("%Y-%m-%dT%H:%M:%SZ")
    claim_id = mine["claim"] if mine else new_id("claim")
    names = ", ".join(handles.get(task, task) for task in tasks)
    what = "renew your claim" if mine else "claim"
    text = f"{what.capitalize()} {names} on {branch} for {owner} until {until}. Appends claim.taken."
    ending = run_next([("See what can be built now:", f"build next {slug} branch {branch}")])
    if not yes:
        return {"wrote": False, "claim": claim_id, "renew": bool(mine), "tasks": tasks, "until": until,
                "text": f"Would {text[0].lower()}{text[1:]} Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"claim take {slug} branch {branch}")])}
    data = {"claim": claim_id, "branch": recs[-1]["branch"], "tasks": tasks, "owner": owner, "until": until}
    append_events(project, [sg.event("claim.taken", data)], host_root=root)
    done = "Renewed" if mine else "Claimed"
    return {"wrote": True, "claim": claim_id, "renew": bool(mine), "tasks": tasks, "until": until,
            "appended": ["claim.taken"],
            "text": f"{done} {names} on {branch} for {owner} until {until}. Appended claim.taken.\n",
            "ending": ending}


def release_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events, read_all_events  # noqa: PLC0415

    opts = _options(rest, ("branch", "why"), "release")
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    owner = me(project)
    recs = _branch(state, slice_rec, slug, opts.get("branch"), repo_name)
    branch = opts["branch"]
    why = " ".join((opts.get("why") or RELEASED_BY_OWNER).split())
    if not why or len(why) > 300:
        raise EngineError("Refused: why is one line of up to 300 characters.")
    ids = {rec["branch"] for rec in recs}
    mine = own_claim(state, ids, owner, events=read_all_events(project))
    if mine is None:
        other = [rec for rec in active_claims(state).values() if rec.get("branch") in ids]
        if other and other[0].get("owner") == owner:
            raise EngineError(f"Refused: the claim on {branch} names you, but someone else wrote it; it is not yours "
                              f"to release. It ends at its until ({other[0].get('until')}).")
        if other:
            raise EngineError(f"Refused: the claim on {branch} is {other[0].get('owner')}'s. They release their own "
                              f"claim, or it ends at its until ({other[0].get('until')}).")
        raise EngineError(f"Refused: there is no active claim of yours on {branch}. See the claims: "
                          f"`claim list {slug}`.")
    if not yes:
        return {"wrote": False, "claim": mine["claim"],
                "text": f"Would release your claim on {branch} (why: {why}). Appends claim.released. Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"claim release {slug} branch {branch}")])}
    append_events(project, [sg.event("claim.released", {"claim": mine["claim"], "why": why})], host_root=root)
    return {"wrote": True, "claim": mine["claim"], "appended": ["claim.released"],
            "text": f"Released your claim on {branch}. Appended claim.released.\n",
            "ending": run_next([("See what can be built now:", f"build next {slug}")])}


def prune_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    if rest:
        raise EngineError("Refused: claim prune takes the slug, then optional repo <name> and yes.")
    state, slice_rec = sg.slice_of(project, slug)
    root, _repo_name = sg.code_root(project, name)
    found = finished_claims(state, slice_rec["slice"] if slice_rec else "")
    ending = run_next([("See the claims that still hold:", f"claim list {slug}")])
    if not found:
        return {"wrote": False, "cleared": 0, "text": "Cleared 0 finished claims: none is finished.\n", "ending": ending}
    # No card (C095, 1.196.0): a finished claim holds nothing, so prune clears it with or without yes; it never
    # touches a claim whose work is still open.
    events, _line = prune_events(state, slice_rec["slice"] if slice_rec else "")
    append_events(project, events, host_root=root)
    return {"wrote": True, "cleared": len(found), "claims": [rec["claim"] for rec in found],
            "appended": ["claim.released"] * len(found),
            "text": f"Cleared {len(found)} finished claim{'s' if len(found) != 1 else ''}.\n", "ending": ending}


def double_claims(state: dict, events: list[dict], slice_id: str | None = None, now: str | None = None) -> list[dict]:
    """Two active claims on one task by different owners: both named, the earlier (by log order) stands."""
    where = claim_positions(events)
    branches = state.get("branches") or {}
    by_task: dict[str, list[dict]] = {}
    for rec in active_claims(state, now).values():
        if slice_id is not None and (branches.get(rec.get("branch")) or {}).get("slice") != slice_id:
            continue
        for task in rec.get("tasks") or []:
            by_task.setdefault(task, []).append(rec)
    out = []
    for task, recs in by_task.items():
        recs.sort(key=lambda rec: where.get(rec["claim"], 0))
        if len({rec.get("owner") for rec in recs}) > 1:
            out.append({"task": task, "claims": recs, "stands": recs[0]})
    return out


def list_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    if rest:
        raise EngineError("Refused: claim list takes the slug, then optional repo <name>.")
    state, slice_rec = sg.slice_of(project, slug)
    if name:
        sg.code_root(project, name)
    slice_id = slice_rec["slice"] if slice_rec else ""
    caller = me(project)
    events = ordered_events(project)
    handles = vm.task_handles(state)
    branches = state.get("branches") or {}
    held = [rec for rec in active_claims(state).values() if (branches.get(rec.get("branch")) or {}).get("slice") == slice_id]
    held.sort(key=lambda rec: claim_positions(events).get(rec["claim"], 0))
    rows, lines = [], []
    days_max = max_age(project)
    for rec in held:
        branch = (branches.get(rec.get("branch")) or {}).get("name", "?")
        note = claim_note(state, rec, slug, days_max)
        age = note["age"]
        names = ", ".join(handles.get(task, task) for task in rec.get("tasks") or [])
        mark = " (yours)" if rec.get("owner") == caller else ""
        line = f"- {branch}: {names} · {rec.get('owner')}{mark} · until {rec.get('until')} · held {age}"
        old = note["kind"] == "old"
        if note["line"]:
            # Over the age: the warning, or one short line when only the merge is left (C095, 1.220.0, 1.222.0).
            line += f"\n  {note['line']}"
        lines.append(line)
        rows.append({"claim": rec["claim"], "branch": branch, "owner": rec.get("owner"), "tasks": rec.get("tasks"),
                     "until": rec.get("until"), "age": age, "old": old, "note": note["kind"],
                     "yours": rec.get("owner") == caller})
    doubles = double_claims(state, events, slice_id)
    for item in doubles:
        owners = " and ".join(f"{rec.get('owner')} (until {rec.get('until')})" for rec in item["claims"])
        lines.append(f"Double claim on {handles.get(item['task'], item['task'])}: {owners}. The earlier one stands: "
                     f"{item['stands'].get('owner')}.")
    text = (f"Claims on {slug}:\n" + "\n".join(lines) + "\n") if lines else f"No active claims on {slug}.\n"
    return {"wrote": False, "claims": rows,
            "doubles": [{"task": item["task"], "owners": [rec.get("owner") for rec in item["claims"]],
                         "stands": item["stands"].get("owner")} for item in doubles],
            "text": text, "ending": run_next([("See what can be built now:", f"build next {slug}")])}
