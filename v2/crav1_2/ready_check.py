"""Read-only ready check for one 1.x slice (2.0.0-alpha.7).

Reads the slice's spec folder (``<content root>/specs/<slug>/``) laid out as 1.x writes it (spec.md, plan.md, tasks.md,
verify.md, claims.md, build-progress/, walk-progress.md) and the
project folder's events.jsonl log, and says which tasks are ready, which wait and
on what, and which open questions block. It writes nothing, runs no git
command except `git config user.name`, and asks no host.

The rules are the 1.x ready check's (walk_progress.py readiness), applied in
the same order. docs/ready-check-parity.md maps each rule to its 1.x home.
"""

from __future__ import annotations

import difflib
import re
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import branch_map
from crav1_2 import slice_parse as sp
from crav1_2 import slice_read as sr
from crav1_2.errors import EngineError, SchemaError
from crav1_2.names import PROJECT_DIR, SPECS_DIR
from crav1_2.repo import git_user, read_events  # noqa: F401  git_user: the one reader (2.0.0-alpha.26)
from crav1_2.scenarios import scenarios_without_tests
from crav1_2.schema import SPEC_SLUG

DONE, TICK_PENDING, MERGE_WAIT, OPEN = "done", "tick-pending", "merge-wait", "open"
NOT_NAMED = "not named yet"
BUCKETS = ("ready", "waiting", "waits-in-order", "blocked", "needs-verify", "done")
COUNT_KEYS = ("ready", "waiting", "waits_in_order", "blocked", "needs_verify", "done")
READ_FILES = ("spec.md", "plan.md", "tasks.md", "verify.md", "claims.md", "walk-progress.md")
NOT_CHECKED = {
    "reopened": "Whether a later edit reopened a step that walk-progress.md records (1.x checks the step stamps).",
    "git": "Whether git shows a branch already merged or deleted (1.x asks git when it names a branch; 2.0 keeps the name the files give).",
    "host": "Whether the host merged a pull request the slice waits on (2.0 reads local files only).",
}


def slice_root(repo: Path, slug: str) -> Path:
    if not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
        raise EngineError(f"Refused: the slug is lowercase words with hyphens, as in {SPECS_DIR}/<slug>/.")
    root = repo / SPECS_DIR / slug
    if not root.is_dir():
        raise EngineError(f"Refused: there is no {SPECS_DIR}/{slug}/ folder.")
    return root


# ---------------------------------------------------------------- dependency order


def _cycles(ids: set[int], deps: dict[int, list[int]]) -> dict[int, list[int]]:
    on_cycle: dict[int, list[int]] = {}
    color: dict[int, int] = {}
    stack: list[int] = []

    def visit(node: int) -> None:
        color[node] = 1
        stack.append(node)
        for dep in deps.get(node, []):
            if dep not in ids:
                continue
            if color.get(dep) == 1:
                path = stack[stack.index(dep):] + [dep]
                for item in path[:-1]:
                    on_cycle.setdefault(item, path)
            elif not color.get(dep):
                visit(dep)
        stack.pop()
        color[node] = 2

    for node in sorted(ids):
        if not color.get(node):
            visit(node)
    return on_cycle


def order_reasons(tasks: list[dict]) -> dict[int, str | None]:
    """{task id: why it cannot start by order, or None} for tasks not done."""
    ids = {task["id"] for task in tasks}
    by = {task["id"]: task for task in tasks}
    cycles = _cycles(ids, {task["id"]: task["deps"] for task in tasks})
    out: dict[int, str | None] = {}
    # One answer per id, from the last line with that id, as 1.x keys its tasks.
    for number in sorted(by):
        task = by[number]
        if task["done"]:
            continue
        missing = [dep for dep in task["deps"] if dep not in ids]
        open_deps = [dep for dep in task["deps"] if dep in ids and not by[dep]["done"]]
        tag = "recorded" if task["recorded"] else "inferred"
        if number in cycles:
            out[number] = "cycle " + " → ".join(f"T{x}" for x in cycles[number]) + " (recorded)"
        elif missing:
            out[number] = "after: " + ", ".join(f"T{x}" for x in missing) + " names no task (recorded)"
        elif open_deps:
            out[number] = "waits on " + ", ".join(f"T{x}" for x in open_deps) + f" ({tag})"
        else:
            out[number] = None
    return out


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


# ---------------------------------------------------------------- question aliases (kept keys)

_COMPARE_STOP = frozenset(
    "a an the of to for and or in on at by with from that this is are was be it as do not "
    "before after should would can".split()
)


def _compare_text(text: str) -> str:
    raw = re.sub(r"[^a-z0-9]+", " ", sr._VOLATILE.sub(" ", text or "").lower())
    return " ".join(word for word in raw.split() if word not in _COMPARE_STOP and not word.isdigit())


def _similarity(left: str, right: str) -> float:
    a, b = _compare_text(left), _compare_text(right)
    if len(a) < 12 or len(b) < 12:
        return 0.0
    return 1.0 if a == b else difflib.SequenceMatcher(None, a, b).ratio()


def _alias_kept(question: dict, kept: set[str], stored: list[dict], task_ids: list[str]) -> bool:
    if question["key"] in kept or (question["stable_key"] and question["stable_key"] in kept):
        return True
    hits = 0
    current = set(question.get("tasks") or [])
    for row in stored:
        if _similarity(question["text"], row.get("text") or "") < 0.86:
            continue
        named = {t for t in re.findall(r"\bT\d+\b", row.get("text") or "") if t in set(task_ids)}
        if current and named and current.isdisjoint(named):
            continue
        hits += 1
    return hits == 1


# ---------------------------------------------------------------- the slice facts


class Slice:
    """Everything the rules read, read once."""

    def __init__(self, root: Path, user: str | None):
        self.root = root
        self.user = user
        self.text = {name: sr.read(root, name) for name in READ_FILES}
        self.tasks_text = self.text["tasks.md"]
        self.spec_text = self.text["spec.md"] or ""
        self.plan_text = self.text["plan.md"] or ""
        self.verify_text = self.text["verify.md"]
        self.has_plan = self.text["plan.md"] is not None
        walk = self.text["walk-progress.md"]
        self.walk_steps = sr.parse_walk_progress(walk)["steps"] if walk is not None else {}
        self.walks = sr.walks(root)
        self.statuses = sr.verify_statuses(self.verify_text)

    def walk_built(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for branch, walk in self.walks.items():
            if walk["merged"]:
                continue
            for number in sorted(walk["built"]):
                out[f"T{number}"] = {"branch": branch, "pr": walk["pr"]}
        return out

    def settled_on_branch(self) -> dict[str, str]:
        """{"T5": branch}: pushed and verified on a branch that is not merged."""
        out: dict[str, str] = {}
        for branch, walk in self.walks.items():
            if walk["merged"]:
                continue
            pushed = set(walk["pushed"])
            if walk["wait_merge"]:
                pushed |= set(walk["tasks"])
            for number in sorted(pushed):
                token = f"T{number}"
                if number in walk["verified"] or sr.verify_passed(self.statuses.get(token)):
                    out.setdefault(token, branch)
        return out

    def progress_branches(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for branch, walk in self.walks.items():
            for number in sorted(set(walk["tasks"]) | set(walk["built"])):
                out.setdefault(f"T{number}", branch)
        return out

    def task_branches(self) -> dict[str, str]:
        out = dict(self.progress_branches())
        for task in sr.parse_tasks(self.tasks_text):
            named = task["branch"] or task["map"]
            if named:
                out[f"T{task['id']}"] = named
        return out

    def task_states(self) -> dict[str, str]:
        """{"T5": done | tick-pending | merge-wait | open}, the 1.x task_state answer."""
        merged = {n for walk in self.walks.values() if walk["merged"] for n in walk["tasks"]}
        built = {n for walk in self.walks.values() if not walk["merged"] for n in walk["built"]}
        built |= {n for walk in self.walks.values() if walk["wait_merge"] for n in walk["tasks"]}
        built |= {n for walk in self.walks.values() if not walk["merged"] for n in walk["pushed"]}
        out = {}
        for task in sr.parse_tasks(self.tasks_text):
            token = f"T{task['id']}"
            if task["ticked"]:
                out[token] = DONE
            elif task["id"] in merged:
                out[token] = TICK_PENDING
            elif task["id"] in built or sr.is_waiting_status(self.statuses.get(token)):
                out[token] = MERGE_WAIT
            else:
                out[token] = OPEN
        return out


def row_state(row: dict) -> str:
    if row.get("bucket") in ("done", "needs-verify"):
        return DONE
    if row.get("merge_wait") or row.get("claim_built") or row.get("verified_on_branch"):
        return MERGE_WAIT
    return OPEN


def _wait_phrase(pr) -> str:
    return f"waits for PR {pr} to merge" if pr else "waits for its pull request to merge"


def _built_by(who: str | None, pr) -> str:
    return f"built by {(who or '').strip() or 'someone'}, {_wait_phrase(pr)}"


# ---------------------------------------------------------------- rows


def build_rows(facts: Slice) -> tuple[list[dict], list[dict]]:
    """(rows, questions). One row per task, decided by the first rule that applies."""
    tasks = sr.parse_tasks(facts.tasks_text)
    if facts.tasks_text is None or not tasks:
        return [{"bucket": "blocked", "task": None, "reason": "no tasks.md"}], []
    merged_branches = sr.merged_branch_names(facts.spec_text)
    walk_merged = sr.merged_walk_tasks(facts.root, facts.walks)
    rests = {task["id"]: task["rest"] for task in tasks}  # a repeated id reads its last line, as in 1.x
    for task in tasks:
        task["merged"] = sr.task_merged(rests[task["id"]], merged_branches) or f"T{task['id']}" in walk_merged
        task["done"] = task["ticked"] or task["merged"]
    same_branch = _same_branch_deps(facts, tasks)
    reasons = order_reasons([dict(task, deps=[d for d in task["deps"] if d not in same_branch.get(task["id"], ())])
                             for task in tasks])
    task_ids = [f"T{task['id']}" for task in tasks]
    resolve = facts.walk_steps.get("resolve-open-questions")
    questions = sr.open_questions(facts.spec_text, task_ids, resolve_recorded=resolve is not None)
    risks = sr.risk_blocks(facts.plan_text, questions)
    kept = sr.kept_keys(resolve)
    stored = list((resolve or {}).get("question_rows") or [])
    for question in questions:
        question["kept"] = question["recorded"] or _alias_kept(question, kept, stored, task_ids)
    approvals = sr.approval_holds(facts.spec_text, task_ids)
    warning = sr.reviewed_warning(facts.plan_text) if facts.has_plan else None
    rows = []
    for task in tasks:
        tid = f"T{task['id']}"
        row = _row_for(facts, task, tid, questions, risks, approvals, reasons, warning)
        row["deps"] = [f"T{dep}" for dep in task["deps"]]
        row["dep_recorded"] = task["recorded"]
        if task.get("same_branch_done"):
            row["same_branch_done"] = [f"T{dep}" for dep in task["same_branch_done"]]
        row["name"] = task["name"]
        rows.append(row)
    return rows, questions


def _row_for(facts: Slice, task: dict, tid: str, questions, risks, approvals, reasons, warning) -> dict:
    verify = facts.verify_text
    if task["ticked"] or task["merged"]:
        if sr.listed_not_implemented(verify, tid):
            return {"bucket": "done", "task": tid, "stale_verify": True}
        if task["ticked"]:
            bucket, why = sr.verify_for(verify, tid)
        else:
            status = (sr.overview_status(verify, tid) or "").lower()
            if "unverified" in status or "claimed" in status or "failed" in status:
                bucket, why = sr.verify_for(verify, tid)
            else:
                bucket, why = "done", None
        row = {"bucket": bucket, "task": tid}
        if why:
            row["reason"] = why
        return row
    if not facts.has_plan:
        return {"bucket": "blocked", "task": tid, "reason": "no plan.md (recorded)"}
    held = _question_row(questions, risks, tid)
    if held:
        return held
    approval = approvals.get(tid)
    if approval:
        row = {"bucket": "blocked", "task": tid, "reason": f'approval needed "{approval["text"]}" (recorded)',
               "asked": approval["asked"], "approval": True}
        if approval["who"]:
            row["who"] = approval["who"]
        return row
    why = reasons.get(task["id"])
    if why:
        waits = re.search(r"waits on\s+T\d+", why) and "cycle" not in why.lower() and "names no task" not in why.lower()
        return {"bucket": "waits-in-order" if waits else "blocked", "task": tid, "reason": why}
    row = {"bucket": "ready", "task": tid}
    if warning:
        row["warning"] = warning
    return row


def _question_row(questions: list[dict], risks: list[dict], tid: str) -> dict | None:
    whole = None
    for question in questions:
        if question["mark"] in ("tasks", "inferred") and tid in question["tasks"]:
            return _oq_row(tid, question, whole=False)
        if question["blocks_slice"] and whole is None:
            whole = question
    if whole is not None:
        return _oq_row(tid, whole, whole=True)
    for risk in risks:
        if risk["blocks_slice"]:
            short = risk["text"][2:].strip() if risk["text"].startswith("- ") else risk["text"]
            return {"bucket": "blocked", "task": tid, "reason": f'plan Risk "{short}" blocks the whole slice (inferred)',
                    "risk": short}
    return None


def _oq_row(tid: str, question: dict, whole: bool) -> dict:
    sentence = (question["prompt"] or question["text"]).strip()
    if question["mark"] == "inferred":
        reason = f'open question "{sentence}" (inferred from the text)'
    elif question["mark"] == "whole":
        reason = f'open question "{sentence}" blocks the whole slice (recorded)'
    elif whole:
        reason = f'open question "{sentence}" blocks the whole slice (inferred)'
    else:
        reason = f'open question "{sentence}" (recorded)'
    row = {"bucket": "blocked", "task": tid, "reason": reason, "asked": question["asked"],
           "kept": question["kept"], "inferred_text": question["mark"] == "inferred",
           "question_key": question["key"]}
    if question["who"]:
        row["who"] = question["who"]
    if question["owner_recorded"]:
        row["owner_recorded"] = True
    return row


def _same_branch_deps(facts: Slice, tasks: list[dict]) -> dict[int, set[int]]:
    settled = facts.settled_on_branch()
    branches = facts.task_branches() if settled else {}
    busy = {n for walk in facts.walks.values() if not walk["merged"] for key in ("built", "pushed") for n in walk[key]}
    out: dict[int, set[int]] = {}
    for task in tasks:
        if task["id"] in busy:
            continue
        own = branches.get(f"T{task['id']}")
        done = {dep for dep in task["deps"] if own and settled.get(f"T{dep}") == own}
        if done:
            out[task["id"]] = done
            task["same_branch_done"] = sorted(done)
    return out


# ---------------------------------------------------------------- holds after the rows


def apply_claims(facts: Slice, rows: list[dict]) -> None:
    claims = sr.claims_held(facts.text["claims.md"])
    if claims:
        by_task = {task: claim for claim in claims for task in claim["tasks"]}
        for row in rows:
            claim = by_task.get(row.get("task"))
            if not claim or row.get("bucket") == "done":
                continue
            keep_owner = bool(row.get("owner_recorded")) and str(row.get("who") or "").strip()
            if facts.user and sr.same_person_plain(claim["user"], facts.user):
                row["claim"] = row["own_claim"] = True
                if not keep_owner:
                    row["who"] = claim["user"]
                continue
            row.update(bucket="waiting", held=True, claim=True,
                       reason=f"in progress by {claim['user']} since {claim['since_date']}")
            if not keep_owner:
                row["who"] = claim["user"]
        built = facts.walk_built()
        for row in rows:
            task = row.get("task")
            if task in built and row.get("claim") and not row.get("own_claim") and row_state(row) != DONE:
                row["claim_built"] = built[task]
                row.setdefault("merge_wait", {**built[task], "owner": "other"})
                row["reason"] = _built_by(row.get("who"), built[task]["pr"])
    _apply_built_tasks(facts, rows)


def _apply_built_tasks(facts: Slice, rows: list[dict]) -> None:
    built = facts.walk_built()
    for row in rows:
        task = row.get("task")
        if not task or task not in built or row.get("merge_wait"):
            continue
        if row.get("bucket") == "needs-verify" or row_state(row) == DONE:
            continue
        other = bool(row.get("claim") and not row.get("own_claim"))
        row.update(bucket="waiting", held=True, walk_built=True,
                   merge_wait={**built[task], "owner": "other" if other else "self"})
        row["reason"] = _built_by(row["who"], built[task]["pr"]) if other and row.get("who") else _wait_phrase(built[task]["pr"])


def apply_progress_waits(facts: Slice, rows: list[dict]) -> None:
    waits = sr.merge_waits(facts.root)
    for row in rows:
        task = row.get("task")
        if not task or task not in waits:
            continue
        if row.get("bucket") == "needs-verify" or row_state(row) == DONE:
            continue
        row.update(bucket="waiting", held=True, merge_wait=dict(waits[task]))
        other = row.get("claim") and not row.get("own_claim") and row.get("who")
        row["reason"] = _built_by(row["who"], waits[task]["pr"]) if other else _wait_phrase(waits[task]["pr"])
    _apply_built_tasks(facts, rows)
    opened = sr.open_prs(facts.root)
    for row in rows:
        if row.get("task") in opened and row.get("own_claim") and not row.get("merge_wait"):
            row["own_pr_open"] = opened[row["task"]]
    fill_merge_prs(facts, rows, opened)


def _branch_pr_numbers(facts: Slice) -> dict:
    out: dict = {"branches": {}, "tasks": {}}
    for line in facts.spec_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        if not stripped.lower().startswith("branch:"):
            continue
        notes = sp.pr_notes(stripped)
        token = sr.branch_token(re.sub(r"\([^)]*\)", " ", stripped.split(":", 1)[1]))
        if notes and token:
            out["branches"].setdefault(token, notes[0])
    for row in sp.task_rows(facts.tasks_text):
        if not row.pr_notes:
            continue
        out["tasks"][row.id] = row.pr_notes[0]
        for mark in sp.ANY_BRANCH_MARK.finditer(row.text):
            token = sr.branch_token(mark.group(1))
            if token:
                out["branches"].setdefault(token, row.pr_notes[0])
    for branch, walk in facts.walks.items():
        if walk["pr"] and not walk["merged"]:
            out["branches"].setdefault(branch, int(walk["pr"]))
    return out


def fill_merge_prs(facts: Slice, rows: list[dict], opened: dict | None = None) -> None:
    """Name the pull request on a merge wait when local files know it."""
    opened = opened if opened is not None else sr.open_prs(facts.root)
    built = facts.walk_built()
    waits = [row for row in rows if isinstance(row.get("merge_wait"), dict)]
    if not waits:
        return
    known = _branch_pr_numbers(facts) if any(not row["merge_wait"].get("pr") for row in waits) else {"tasks": {}, "branches": {}}
    for row in waits:
        if not row["merge_wait"].get("pr"):
            task = row.get("task")
            row["merge_wait"]["pr"] = (known["tasks"].get(task) or known["branches"].get(row["merge_wait"].get("branch"))
                                       or opened.get(task) or (built.get(task) or {}).get("pr"))
    by_branch = {row["merge_wait"]["branch"]: row["merge_wait"]["pr"] for row in waits
                 if row["merge_wait"].get("pr") and row["merge_wait"].get("branch")}
    for row in waits:
        info = row["merge_wait"]
        pr = info.get("pr") or by_branch.get(info.get("branch"))
        if not pr:
            continue
        info["pr"] = pr
        reason = str(row.get("reason") or "")
        if "waits for its pull request to merge" in reason:
            row["reason"] = reason.replace("waits for its pull request to merge", f"waits for PR {pr} to merge")


def apply_verified_on_branch(facts: Slice, rows: list[dict]) -> None:
    tasks = {task for task, status in _all_status_rows(facts.verify_text) if sr.is_waiting_status(status)}
    if not tasks:
        return
    waits = sr.merge_waits(facts.root)
    built = facts.walk_built()
    for row in rows:
        task = row.get("task")
        if task not in tasks or row_state(row) == DONE:
            continue
        info = waits.get(task) or built.get(task)
        if not info:
            continue
        who = row.get("who") if row.get("claim") and not row.get("own_claim") else None
        row.update(bucket="waiting", held=True, verified_on_branch=True)
        row.setdefault("merge_wait", {"branch": info.get("branch"), "pr": info.get("pr"), "owner": "other" if who else "self"})
        by = f" by {who}" if who else ""
        row["reason"] = f"verified on {info.get('branch') or 'its branch'}{by}, {_wait_phrase(info.get('pr'))}"


def _all_status_rows(text: str | None) -> list[tuple[str, str]]:
    out = []
    for line in (text or "").splitlines():
        cells = sr._cells(line)
        if len(cells) >= 3 and re.fullmatch(r"T\d+", cells[0]):
            out.append((cells[0], cells[2]))
    return out


def apply_loop_holds(facts: Slice, rows: list[dict]) -> None:
    """Open tasks on branches that wait for each other are blocked (the 1.x map's loop)."""
    merged = {n for walk in facts.walks.values() if walk["merged"] for n in walk["tasks"]}
    done = {task["id"] for task in sr.parse_tasks(facts.tasks_text) if task["ticked"] or task["id"] in merged}
    holds = branch_map.loop_holds(facts.root.name, facts.tasks_text, facts.text["plan.md"], done)
    for row in rows:
        match = re.fullmatch(r"T(\d+)", str(row.get("task") or ""))
        if not match or int(match.group(1)) not in holds or row.get("bucket") in ("done", "needs-verify"):
            continue
        row.update(bucket="blocked", loop=True, reason="in a loop: " + holds[int(match.group(1))])


def apply_merge_deadlocks(rows: list[dict]) -> None:
    """A task on branch B that waits on a task only PR n of B can finish is blocked."""
    by_task = {row.get("task"): row for row in rows if row.get("task")}
    for row in rows:
        task, branch = row.get("task"), row.get("task_branch")
        if not task or not branch or row.get("bucket") == "done" or row.get("merge_wait"):
            continue
        for dep in row.get("deps") or []:
            if dep in (row.get("same_branch_done") or ()):
                continue
            info = (by_task.get(dep) or {}).get("merge_wait") or {}
            if info.get("pr") and info.get("branch") == branch and row_state(by_task.get(dep) or {}) == MERGE_WAIT:
                text = f"Merge deadlock: {task} is on {branch} and waits on {dep}, which ticks only when PR {info['pr']} merges."
                row.update(deadlock=text, bucket="blocked", reason=text)
                break


def apply_open_pr_holds(facts: Slice, rows: list[dict]) -> None:
    """A task waits while a done dependency's pull request, or its `(after: PR n)`, is not merged."""
    tasks = sr.parse_tasks(facts.tasks_text)
    if facts.tasks_text is None:
        return
    open_of: dict[int, int] = {}
    for task in tasks:
        if sr.pr_merged(task["rest"]) or not task["ticked"]:
            continue
        # The row's own `(PR n)` note only, never a number in prose (1.x 1.220.0).
        numbers = task["pr_notes"]
        pr = numbers[-1] if numbers else None
        for walk in facts.walks.values():
            if task["id"] not in (set(walk["tasks"]) | set(walk["built"])) or not walk["pr"]:
                continue
            if walk["merged"]:
                pr = None
            elif pr is None:
                pr = int(walk["pr"])
        if pr:
            open_of[task["id"]] = pr
    by_id = {task["id"]: task for task in tasks}

    def branch_of(number: int) -> str | None:
        task = by_id.get(number) or {}
        if task.get("branch") or task.get("map"):
            return task.get("branch") or task.get("map")
        for key, walk in facts.walks.items():
            if number in set(walk["tasks"]) | set(walk["built"]):
                return key
        return None

    holds: dict[int, int] = {}
    for task in tasks:
        if task["ticked"]:
            continue
        own = branch_of(task["id"])
        for dep in task["deps"]:
            if dep in open_of:
                if own and branch_of(dep) == own:
                    continue
                holds[task["id"]] = open_of[dep]
                break
    for task in tasks:
        if not task["ticked"] and task["after_prs"]:
            holds.setdefault(task["id"], task["after_prs"][0])
    for row in rows:
        match = re.fullmatch(r"T(\d+)", str(row.get("task") or ""))
        pr = holds.get(int(match.group(1))) if match else None
        if not pr or row.get("bucket") in ("done", "needs-verify"):
            continue
        row.update(bucket="waiting", held=True, pr=pr, reason=f"waits for PR {pr} to merge")


def walk_starts(facts: Slice) -> dict[str, dict]:
    """Can the 1.x build walk start each task of the slice now? The 1.x walk-start answer."""
    states = facts.task_states()
    claims = sr.claims_listed(facts.text["claims.md"])
    listed = facts.progress_branches()
    settled = facts.settled_on_branch()
    out = {}
    for task in sr.parse_tasks(facts.tasks_text):
        token = f"T{task['id']}"
        branch = task["branch"] or task["map"] or listed.get(token)
        header = sr.progress_header(facts.root, branch)
        state = states.get(token, OPEN)
        if state in (DONE, TICK_PENDING):
            out[token] = {"phase": "done", "reason": f"{token} is done."}
            continue
        if state == MERGE_WAIT:
            named = f"PR {header['pr']}" if header["pr"] else "its pull request"
            out[token] = {"phase": "wait-merge", "pr": header["pr"], "branch": branch,
                          "reason": f"{token} is pushed to {named} and waits for its merge."}
            continue
        claim = next((item for item in claims if token in item["tasks"]), None)
        if claim and not (facts.user and sr.same_person_clean(claim["user"], facts.user)):
            out[token] = {"phase": "claimed", "reason": f"{token} is in progress by {claim['user']} since {claim['since']}."}
            continue
        open_deps = []
        for dep in task["deps"]:
            dep_state = states.get(f"T{dep}", OPEN)
            if dep_state == MERGE_WAIT and branch and settled.get(f"T{dep}") == branch:
                continue
            if dep_state not in (DONE, TICK_PENDING):
                open_deps.append(f"T{dep}")
        if open_deps:
            out[token] = {"phase": "held", "reason": f"{token} waits on {', '.join(open_deps)}."}
        elif task["after_prs"]:
            out[token] = {"phase": "held", "reason": f"waits for PR {task['after_prs'][0]} to merge."}
        else:
            out[token] = {"phase": "build", "reason": f"{token} can start on {branch or 'its branch'}."}
    return out


def apply_walk_starts(facts: Slice, rows: list[dict]) -> None:
    starts = walk_starts(facts)
    for row in rows:
        found = starts.get(row.get("task"))
        if not found:
            continue
        if found["phase"] == "wait-merge":
            if row.get("bucket") == "ready":
                row.update(bucket="waiting", held=True, pr=found.get("pr"), reason=found["reason"].rstrip("."))
                if found.get("pr") and not isinstance(row.get("merge_wait"), dict):
                    row["merge_wait"] = {"pr": found["pr"], "branch": found.get("branch"), "owner": "self"}
            continue
        if row.get("bucket") == "ready" and found["phase"] in ("done", "claimed"):
            row.update(bucket="waiting", reason=found["reason"].rstrip("."))


_AFTER_RELEASE = re.compile(r"\(after-release:\s*([^)\s]+)\s*\)", re.I)
_MANUAL_PROD = re.compile(r"\(manual,\s*(?:prod|production|prd)\b", re.I)
def apply_release_gates(facts: Slice, rows: list[dict]) -> None:
    if facts.tasks_text is None:
        return
    risks = "\n".join(sp.section_lines(facts.plan_text, "Risks"))
    gates: dict[str, str] = {}
    for task in sp.task_rows(facts.tasks_text):
        if task.ticked:
            continue
        tid, rest = task.id, task.text
        mark = _AFTER_RELEASE.search(rest)
        if mark:
            gates[tid] = f"waits for the first release to {mark.group(1)} and a prod yes"
        elif _MANUAL_PROD.search(rest) and any(re.search(rf"\b{tid}\b", risk) and re.search(r"(?i)\breleases?\b", risk)
                                               for risk in risks.splitlines()):
            gates[tid] = "waits for the release its Risks line names and a prod yes"
    for row in rows:
        gate = gates.get(row.get("task"))
        if gate and row.get("bucket") in ("ready", "waits-in-order"):
            row.update(bucket="waiting", held=True, release_gate=gate, reason=gate)


# ---------------------------------------------------------------- classify, hold, result

_OWN_PUSHED = re.compile(
    r"\bpushed\b.*\bwaits? (?:for|on) (?:its|the) (?:merge|pull request|pr)\b"
    r"|\bwaits? (?:for|on) (?:its|the) (?:pull request'?s? |pr'?s? )?merge\b", re.I)
_BUILT_WAITING = re.compile(r"\bbuilt by\b.*\bwaits? for (?:pr|its pull request)\b|\bwaits? for pr \d+ to merge\b", re.I)


def classify(row: dict, resolve_recorded: bool) -> tuple[str | None, dict]:
    """(kind, hold) as 1.x classify(): kind is None, waiting, verify, assumption, or blocker.

    For a waiting row, hold is what a dependent task inherits: who (`not named
    yet` when nobody is recorded; none for a merge or release wait) and
    whether an approval holds it.
    """
    kind = _classify(row, resolve_recorded)
    if kind != "waiting":
        return kind, {}
    if row.get("own_pr_open") or row.get("merge_wait") or row.get("release_gate") or row.get("_merge_hit"):
        return kind, {"who": None, "approval": bool(row.get("approval"))}
    who = row.get("who").strip() if isinstance(row.get("who"), str) else None
    return kind, {"who": who or NOT_NAMED, "approval": bool(row.get("approval"))}


def _classify(row: dict, resolve_recorded: bool) -> str | None:
    bucket = str(row.get("bucket") or "")
    text = f"{row.get('reason') or ''} {row.get('warning') or ''}".lower()
    if bucket == "needs-verify" or "needs verify" in text or "no verify.md" in text:
        return "verify"
    if "blocks: none" in text or "blocks no task" in text or "blocks no current" in text:
        return None
    if "plan review unknown" in text or "p# open" in text or "open p#" in text:
        return "assumption"
    if bucket != "done" and (row.get("own_pr_open") or (row.get("own_claim") and _OWN_PUSHED.search(text))):
        pr = row.get("own_pr_open")
        if pr and "PR " not in str(row.get("reason") or "") and "pull request" not in str(row.get("reason") or "").lower():
            row["reason"] = f"{row.get('task')} is yours and waits for PR {pr}'s merge."
        row["_merge_hit"] = True
        return "waiting"
    if bucket == "waits-in-order":
        return None
    if bucket in ("ready", "done") and not row.get("warning"):
        return None
    if bucket == "ready":
        return "assumption"
    if "no tasks" in text or "no plan" in text:
        return "blocker"
    if row.get("loop") or text.startswith("in a loop"):
        # Blocked on the map and here; other tasks can still start (1.154.0).
        return "loop"
    if row.get("deadlock"):
        return "blocker"
    if row.get("merge_wait") or row.get("release_gate") or row.get("approval") or "approval needed" in text:
        return "waiting"
    if "open question" in text:
        stays = resolve_recorded and (row.get("kept") or row.get("inferred_text")
                                      or "(recorded)" in text or "inferred from the text" in text)
        return "waiting" if stays else "blocker"
    if "plan risk" in text:
        return "blocker"
    if "in progress by" in text or row.get("claim_built") or _BUILT_WAITING.search(text) or "held, waits on" in text:
        return "waiting"
    if "cycle" in text or "names no task" in text:
        return "blocker"
    if re.search(r"waits on\s+t\d+", text):
        return None
    if re.search(r"\bpushed to\b.*\bwaits for its merge\b", text) or re.search(r"\bwaits for (?:its|the) merge\b", text):
        row["_merge_hit"] = True
        return "waiting"
    row["unrecognized"] = True
    return "blocker"


def propagate_held(rows: list[dict], held: dict[str, dict]) -> None:
    """A task that waits on a held task is held too (1.x 1.132.0)."""
    by_id = {row.get("task"): row for row in rows if row.get("task")}
    changed = True
    while changed:
        changed = False
        for row in rows:
            task = row.get("task")
            if not task or task in held or row.get("bucket") in ("needs-verify", "done"):
                continue
            reason = (row.get("reason") or "").lower()
            if any(word in reason for word in ("cycle", "names no task", "no plan", "no tasks", "plan risk")):
                continue
            settled = set(row.get("same_branch_done") or ())
            deps = [dep for dep in row.get("deps") or [] if dep in held and dep not in settled]
            if not deps:
                continue
            tag = "recorded" if row.get("dep_recorded") else "inferred"
            prs = {((by_id.get(dep) or {}).get("merge_wait") or {}).get("pr") for dep in deps}
            if all((by_id.get(dep) or {}).get("merge_wait") for dep in deps) and len(prs) == 1:
                pr = prs.pop()
                text = f"held, waits on {f'PR {pr}' if pr else 'its pull request'} to merge ({', '.join(deps)}, {tag})"
            else:
                text = "held, waits on " + ", ".join(deps) + f" ({tag})"
            unbuilt = [dep for dep in row.get("deps") or [] if dep and dep not in held and dep not in settled
                       and (by_id.get(dep) or {}).get("bucket") not in ("done", None)]
            if unbuilt:
                text += " and " + ", ".join(unbuilt) + " (not built)"
            row.update(bucket="waiting", reason=text, held=True, held_by=deps[0])
            source = held[deps[0]]
            if source.get("who"):
                row["who"] = source["who"]
            if source.get("approval"):
                row["approval"] = True
            # The dependent's own hold, as 1.x _waiting() builds it.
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


# ---------------------------------------------------------------- the event log


def _sot_answers(repo: Path, slug: str) -> tuple[list[dict], list[str]]:
    """(answer.matched events for this spec, problems reading the log)."""
    try:
        events = read_events(repo)
    except SchemaError as exc:
        return [], [f"The event log ({PROJECT_DIR}/events.jsonl) was not read: {exc.message}"]
    answers = [event["data"] for event in events if event["type"] == "answer.matched" and event["data"]["spec"] == slug]
    return answers, []


def _answers_for(question: dict, answers: list[dict]) -> list[dict]:
    wanted = {sr._norm(question["text"]), sr._norm(question["prompt"] or "")} - {""}
    return [{"note": item["note"], "passage": item["passage"]} for item in answers if sr._norm(item["question"]) in wanted]


# ---------------------------------------------------------------- the check


def evaluate(repo: Path, slug: str, user: str | None = None) -> dict:
    """The 2.0 ready-check result for one slice. Writes nothing."""
    stopped = _stopped_spec(repo, slug)
    if stopped is not None:
        return stopped
    root = slice_root(repo, slug)
    if user is None:
        user = git_user(repo)
    facts = Slice(root, user)
    rows, questions = build_rows(facts)
    task_rows = [row for row in rows if row.get("task")]
    if task_rows:
        apply_claims(facts, rows)
        marks = sr.task_branch_marks(facts.tasks_text)
        for row in rows:
            if row.get("task") in marks:
                row.setdefault("task_branch", marks[row["task"]])
        apply_progress_waits(facts, rows)
        apply_verified_on_branch(facts, rows)
        fill_merge_prs(facts, rows)
        apply_loop_holds(facts, rows)
        apply_merge_deadlocks(rows)
        apply_open_pr_holds(facts, rows)
        apply_walk_starts(facts, rows)
        apply_release_gates(facts, rows)
    resolve_recorded = "resolve-open-questions" in facts.walk_steps
    kinds: list[str] = []
    held: dict[str, dict] = {}
    for row in rows:
        kind, hold = classify(row, resolve_recorded)
        if kind:
            kinds.append(kind)
        if kind == "waiting":
            row["bucket"] = "waiting"
            if row.get("task"):
                held[row["task"]] = hold
        elif kind == "blocker" and row.get("unrecognized"):
            row["bucket"] = "blocked"
    propagate_held(rows, held)
    result = slice_result(rows, kinds)
    answers, problems = _sot_answers(repo, slug)
    problems += [f"build-progress/{name} is not UTF-8, so it was skipped. 1.x stops on this file."
                 for name in sr.unreadable_progress(root)]
    order = waves([{"id": int(row["task"][1:]), "deps": [int(d[1:]) for d in row.get("deps") or []]}
                   for row in task_rows])
    by_task = {row["task"]: row for row in task_rows}
    ordered = [by_task[f"T{n}"] for n in order if f"T{n}" in by_task]
    blocking = _blocking_questions(questions, rows, answers)
    not_checked = [NOT_CHECKED["host"], NOT_CHECKED["git"]]
    if facts.walk_steps:
        not_checked.insert(0, NOT_CHECKED["reopened"])
    out = {
        "ok": True,
        "slug": slug,
        "result": result,
        "counts": counts_for(rows),
        "tasks": [_public_row(row) for row in ordered],
        "can_start": [row["task"] for row in ordered if row["bucket"] == "ready"],
        "held": [row["task"] for row in ordered if row["bucket"] == "waiting"],
        "questions": blocking,
        "warnings": sorted({row["warning"] for row in task_rows if row.get("warning") and row["bucket"] == "ready"}),
        "problems": problems + ([] if task_rows else ["tasks.md is missing or has no task lines (`- [ ] T1: ...`)."]),
        "not_checked": not_checked,
        "scenarios": scenarios_without_tests(root),
        "user": user,
        "read": [f"{SPECS_DIR}/{slug}/{name}" for name in READ_FILES if facts.text[name] is not None]
                + [f"{SPECS_DIR}/{slug}/build-progress/{path.name}" for path, _text in sr.progress_files(root)]
                + ([f"{PROJECT_DIR}/events.jsonl"] if (repo / PROJECT_DIR / "events.jsonl").is_file() else []),
        "wrote": [],
    }
    out["run_next"] = ready_ending(out)
    out["text"] = render(out)
    return out


def _stopped_spec(repo: Path, slug: str) -> dict | None:
    """A parked or retired spec (2.0.0-alpha.32): the answer says so, names the resume word for a parked one, and
    reads no spec file. None for an active spec, a slug with no slice, or a project with no log. A log that cannot
    be read is left to the check itself, which says why."""
    from crav1_2 import spec_lifecycle as sl  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415

    log = repo / PROJECT_DIR / "events.jsonl"
    if not log.is_file() or not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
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
           "held": [], "questions": [], "warnings": [], "problems": [], "not_checked": [], "scenarios": [],
           "read": [f"{PROJECT_DIR}/events.jsonl"], "wrote": [], "run_next": ending}
    out["text"] = f"Ready check: {slug}\n{line}. The ready check read no spec file.\n\n{ending}"
    return out


def _blocking_questions(questions: list[dict], rows: list[dict], answers: list[dict]) -> list[dict]:
    out = []
    for question in questions:
        holds = [row["task"] for row in rows if row.get("question_key") == question["key"] and row.get("task")
                 and "open question" in str(row.get("reason") or "")]
        if not holds:
            continue
        out.append({
            "question": (question["prompt"] or question["text"]).strip(),
            "holds": holds,
            "who": question["who"],
            "whole_slice": bool(question["blocks_slice"]) and question["mark"] not in ("tasks", "inferred"),
            "answers_in_sot": _answers_for(question, answers),
        })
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
        f"Ready check for {out['slug']} (read-only, kit 2.0 engine)",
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
    if out["questions"]:
        lines += ["", "Open questions that block tasks"]
        names = {row["task"]: label(row) for row in out["tasks"]}
        for question in out["questions"]:
            held = ", ".join(names.get(task, task) for task in question["holds"])
            who = f" Who answers: {question['who']}." if question["who"] else " Nobody is named to answer it yet."
            lines.append(f'- "{question["question"]}" holds {held}.{who}')
            for answer in question["answers_in_sot"]:
                lines.append(f"  The SoT has an answer: note {answer['note']}, passage {answer['passage']}. "
                             f"`{wt.command('spec', 'link-notes', out['slug'])}` can close the question.")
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
    lines += ["", "Source: " + ", ".join(out["read"]), "Wrote nothing."]
    if out.get("run_next"):
        lines += ["", out["run_next"].rstrip("\n")]
    return "\n".join(lines) + "\n"


def ready_ending(out: dict) -> str:
    """One Run next block. It names a command and runs nothing."""
    slug = out["slug"]
    answered = [question for question in out["questions"] if question["answers_in_sot"]]
    if answered:
        why = (f"The SoT already answers {len(answered)} blocking open question"
               f"{'s' if len(answered) > 1 else ''}. Close {'them' if len(answered) > 1 else 'it'} in the spec:")
        return wt.run_next(why, "spec", "link-notes", slug)
    if out["result"] == "not-ready" and out["questions"]:
        # No 2.0 word settles open questions yet: the final skill, with the spec (2.0.0-alpha.27).
        return wt.run_next_1x("An open question blocks tasks. Settle the open questions in the spec:",
                              "crav1-resolve-open-questions", slug)
    if out["can_start"]:
        count = len(out["can_start"])
        return wt.run_next(f"{count} task{'s' if count > 1 else ''} can start. Build them, one fresh worker per task:",
                           "build", "build-branch", slug)
    return wt.run_next("Nothing can start yet. See which parts of the flow must rerun first:", "walk", "look-ahead",
                       slug)
