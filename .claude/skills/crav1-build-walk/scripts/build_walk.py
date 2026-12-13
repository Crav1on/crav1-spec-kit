#!/usr/bin/env python3
"""Progress and next step for /crav1-build-walk (kit 1.142.0).

One progress file per work branch. The spec, plan, and tasks stay the source
of truth. This script records position, the normalized hashes a step covered,
the merge list, and the ending for the current state (Run next first, no
Next line since 1.157.0). It does not
push, open a pull request, merge, or run a live change. Those wait for a yes
in the walk. It never rebases.

A hash is of normalized text, the same rule as walk-progress.md: line endings
do not count, and a checkbox, a (PR n) or (done) note, and a (live yes) note
do not count. The line is `Content stamp: normalized`.

Usage (JSON on stdout):
  build_walk.py route --root <spec-folder> [--branch <name> | --task <T#>] [--user <name>]
  build_walk.py next --json <file>
  build_walk.py grouping --json <file>
  build_walk.py owner --user <name> [--pr-author <name>] [--commit-author <name>]...
  build_walk.py comment --branch <name> --pr <n> --summary <text>
  build_walk.py stack --json <file>
  build_walk.py offer --root <spec-folder> --task <T#> [--repo <git dir>]
  build_walk.py live --json <file>
  build_walk.py stamp --tasks <file>
  build_walk.py record --root <spec-folder> --branch <name> --step <id> --yes
  build_walk.py progress record-merge --root <spec-folder> --branch <name> --pr <n> [--sha <sha>] [--date <d>] --yes
  build_walk.py resolve-stamps --file <build-progress.md> [--yes]
  build_walk.py merge-pr-record --specs-repo <specs repo> --branch <source> --pr <n> [--sha <sha>] [--date <d>] --yes

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()

sys.dont_write_bytecode = True

WALK = "build-walk"
DEFAULT_BASE = "develop"
STAMP_LABELS = (
    "Tasks version",
    "Spec version",
    "Plan version",
    "Verify version",
    "Content stamp",
)
RUNS_LIVE = re.compile(r"\(Runs live\)")
LIVE_YES = re.compile(r"\(live yes:\s*([^,]+),\s*(\d{4}-\d{2}-\d{2})\)")
HASH_LINE = re.compile(
    r"^(?:  )?(Tasks version|Spec version|Plan version|Verify version): ([0-9a-f]{12}|missing)$"
    r"|^(?:  )?Content stamp: normalized$"
)

# While one branch is in progress the walk prints only its own ending. These
# are the step-skill lines that must not be printed beside it.
SUPPRESSED = {
    "confirm-owner": ["/crav1-open-pr", "/crav1-merge-pr"],
    "approval": ["/crav1-build-tasks", "/crav1-open-pr"],
    "live-dry": ["/crav1-open-pr", "/crav1-merge-pr"],
    "live-yes": ["/crav1-open-pr", "/crav1-merge-pr"],
    "permission-refused": ["/crav1-open-pr", "/crav1-merge-pr"],
    "build": ["/crav1-open-pr"],
    "verify": ["/crav1-open-pr", "/crav1-fix-build-gaps"],
    "commit": ["/crav1-open-pr"],
    # 1.221.0: on a walk branch the merge step is the walk itself, never a
    # step skill's /crav1-merge-pr line, so the walk records the merge and
    # ticks the verified tasks in one step.
    "open-pr": ["/crav1-review-pr", "/crav1-merge-pr"],
    "merge-base": ["/crav1-open-pr", "/crav1-review-pr", "/crav1-merge-pr"],
    "merge-pr": ["/crav1-finalize-commit", "/crav1-review-pr", "/crav1-merge-pr"],
    "tick": ["/crav1-open-pr", "/crav1-merge-pr"],
    "comment": ["/crav1-open-pr", "/crav1-merge-pr"],
    "wait-merge": ["/crav1-open-pr", "/crav1-merge-pr"],
    "wait-verify": ["/crav1-open-pr", "/crav1-merge-pr"],
    "next-task": ["/crav1-open-pr"],
    "grouping": [],
}


# `next --get <field>` (1.218.0): print one field, so nobody pipes the JSON into head or grep.
_GET: list = [None]
# 1.222.0: `next` and `route` print a capped object unless --full (see cap_payload).
_CAP: list = [False]


def get_field(payload, path: str):
    """One field by dotted path (`ending`, `walk_start.phase`), or None."""
    value = payload
    for part in str(path or "").split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return None
    return value


def _emit(payload: dict, status: int = 0) -> int:
    if _GET[0]:
        value = get_field(payload, _GET[0])
        if isinstance(value, str):
            sys.stdout.write(value + "\n")
        elif value is not None:
            json.dump(value, sys.stdout, indent=2)
            sys.stdout.write("\n")
        return status
    if _CAP[0] and isinstance(payload, dict):
        payload = cap_payload(payload)
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return status


def _fail(code: str, message: str, status: int = 2) -> int:
    return _emit({"ok": False, "error": code, "message": message}, status)


def _load(folder: str, filename: str):
    import importlib.util

    path = Path(__file__).resolve().parents[2] / folder / "scripts" / filename
    spec = importlib.util.spec_from_file_location(filename[:-3], path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def walk_mod():
    return _load("crav1-tighten-and-plan-ready-to-build", "walk_progress.py")


def map_mod():
    return _load("crav1-tasks-ready-to-build", "build_map.py")


def kit_update_for(root) -> dict | None:
    """1.198.0: one read-only `Kit update available` check for the specs repo; None when silent."""
    try:
        repo = Path(str(root)).resolve()
        top = _git(repo, "rev-parse", "--show-toplevel")
        mod = _load("crav1-update-kit", "update_kit.py")
        return mod.update_available(Path(top.strip()) if top else repo)
    except Exception:  # noqa: BLE001 - never stop the walk for this line
        return None


_STATE_MOD = None


def state_mod():
    """The shared task state, with walk_start (1.186.0). Loaded once (1.222.0)."""
    global _STATE_MOD
    if _STATE_MOD is None:
        _STATE_MOD = _load("crav1-tasks-ready-to-build", "task_state.py")
    return _STATE_MOD


def claims_mod():
    return _load("crav1-build-walk", "claims.py")


def ending_mod():
    """The shared walk ending (1.156.0)."""
    return _load("crav1-tasks-ready-to-build", "walk_ending.py")


def approval_mod():
    return _load("crav1-record-approval", "approval_needed.py")


def permission_mod():
    return _load("crav1-build-tasks", "permission_block.py")


def same_person(left: str | None, right: str | None) -> bool:
    return (left or "").strip().casefold() == (right or "").strip().casefold()


def file_slug(branch: str) -> str:
    """feat/orders-note -> feat--orders-note. The file stores the real name."""
    safe = (branch or "").replace("/", "--")
    if not re.fullmatch(r"[A-Za-z0-9._+-]+", safe):
        raise ValueError(f"branch name cannot be a file: {branch}")
    return safe


def progress_path(root: Path, branch: str) -> Path:
    return root / "build-progress" / f"{file_slug(branch)}.md"


def tasks_hash(text: str) -> str:
    """Normalized hash. A live-yes note is progress, like a checkbox or (PR n).

    What a task line ignores is owned by walk_progress.task_progress_stripped
    (1.218.0), so this hash and the walk's Tasks version agree.
    """
    wp = walk_mod()
    return wp.version_text(wp.normalize_text("tasks", text or ""))


def text_hash(kind: str, text: str) -> str:
    wp = walk_mod()
    if kind == "tasks":
        return tasks_hash(text)
    return wp.version_text(wp.normalize_text(kind, text or ""))


def progress_only(before: str, after: str) -> bool:
    return tasks_hash(before) == tasks_hash(after)


def detect_other_owner(current_user: str | None, pr_author: str | None = None, commit_authors: list | None = None) -> dict:
    """True when the pull request or a commit on the branch is someone else.

    The walk confirms before it switches. It does not guess when the current
    user is unnamed.
    """
    if not (current_user or "").strip():
        return {"other": False, "known": False, "why": "the current user is not named", "who": []}
    who = []
    reasons = []
    if (pr_author or "").strip() and not same_person(pr_author, current_user):
        who.append(pr_author.strip())
        reasons.append(f"pull request author is {pr_author.strip()}")
    for author in commit_authors or []:
        if (author or "").strip() and not same_person(author, current_user) and author.strip() not in who:
            who.append(author.strip())
            reasons.append(f"commit author is {author.strip()}")
    return {
        "other": bool(reasons),
        "known": True,
        "why": "; ".join(reasons),
        "who": who,
    }


def allowed_actions(owner: str | None, description_asked: bool = False) -> dict:
    """Other-owner mode never opens, never merges the base, and never merges the PR.

    A pull request description is edited only when this run asked for that.
    """
    other = owner == "other"
    return {
        "open_pr": not other,
        "merge_base": not other,
        "merge_pr": not other,
        "complete_pr": not other,
        "comment_per_push": other,
        "edit_description": bool(other and description_asked),
        "tick_waits_for_merge": other,
    }


def may_tick(owner: str | None, pr_merged: bool) -> bool:
    if owner == "other":
        return bool(pr_merged)
    return True


def push_comment(branch: str, pr: int | str, summary: str) -> dict:
    """One comment for one push. It does not edit the pull request description.

    1.221.0: the summary is in plain words: task ids, verify rows, ticks and
    specs commits are dropped; what changed and what was checked stay.
    """
    plain = _load("crav1-pr-status", "plain_reply.py").plain((summary or "").strip())
    body = f"Pushed `{branch}`.\n\n{plain.strip()}\n"
    return {
        "kind": "comment",
        "pr": pr,
        "branch": branch,
        "body": body,
        "edits_description": False,
    }


def refuse_unusable(name: str | None, fate: str | None) -> str | None:
    """A merged or deleted branch is not offered. Reuses the 1.140.0 fates."""
    if fate in ("merged", "deleted"):
        return None
    return name


def offer_for(slug: str, spec: str, plan: str, tasks: str, task_id, repo=None, work_item: str = "") -> dict | None:
    """The branch to offer. Never a merged or deleted name."""
    bm = map_mod()
    offer = bm.recommendation(slug, spec, plan, tasks, task_id, work_item, repo=repo)
    if not offer:
        return None
    offer = dict(offer)
    # The offer was checked in the task's code repo (1.160.0); reuse that answer.
    fate = offer["fate"] if offer.get("fate") else bm.branch_fate(offer["name"], spec, tasks, repo, offer.get("base"))
    offer["fate"] = fate
    offer["refused"] = fate in ("merged", "deleted")
    if offer["refused"]:
        offer["refused_name"] = offer["name"]
        offer["name"] = None
    return offer


class InputError(Exception):
    def __init__(self, code: str, line: str) -> None:
        self.code = code
        self.line = line
        super().__init__(line)


def _task_number(value) -> int:
    """T27 and 27 are the same id. Anything else is not a task id."""
    text = str(value).strip()
    match = re.fullmatch(r"T?(\d+)", text, re.I)
    if not match:
        raise InputError("tasks", f"task id is not a T# or a number: {value}")
    return int(match.group(1))


def _task_token(value) -> str:
    return f"T{_task_number(value)}"


def _task_label(task: dict) -> str:
    title = (task.get("title") or "").strip()
    # 1.187.0: a title that still carries its verify items is cut to the name.
    # 1.201.1: always take the name, so a branch-and-base clause and
    # parenthesised marks are not the label.
    to = map_mod().task_order
    if title and (
        to.strip_branch_clause(title) != title
        or to.drop_mark_parens(title) != title
        or to.cut_verify(title) != title
    ):
        title = to.task_name(title)
    title = RUNS_LIVE.sub("", title)
    title = LIVE_YES.sub("", title)
    title = re.sub(r"\s{2,}", " ", title).strip()
    # Only a lone trailing full stop goes; an ellipsis stays (1.171.0).
    if title.endswith(".") and not title.endswith(".."):
        title = title[:-1].rstrip()
    title = short_title(title)
    return map_mod().task_label(_task_number(task.get("id")), title or "work")


TITLE_MAX = 120


def short_title(title: str) -> str:
    """A task title for labels (1.198.0): its first sentence, at most about 120 characters,
    cut at a word with an ellipsis. Never a 500-character task text."""
    to = map_mod().task_order
    title = to.drop_mark_parens(to.strip_branch_clause(" ".join(str(title or "").split())))
    title = " ".join(title.split())
    if len(title) <= TITLE_MAX:
        return title
    first = re.split(r"(?<=[a-z0-9)\]])\.\s+(?=[A-Z(])", title, maxsplit=1)[0]
    if len(first) <= TITLE_MAX:
        return first.rstrip(".")
    # Prefer a clause boundary inside the limit over a mid-sentence cut (1.201.1).
    window = first[:TITLE_MAX]
    for mark in ("; ", ", "):
        at = window.rfind(mark)
        if at >= 40:
            return window[:at].rstrip(",;:-— ")
    cut = window.rsplit(" ", 1)[0].rstrip(",;:-— ")
    return (cut or window.rstrip()) + "…"


def normalize_task(item) -> dict:
    """A task is a T# string, a number, or an object with id and optional title."""
    if isinstance(item, str):
        match = re.fullmatch(r"(T?\d+)(?:\s+(.*))?", item.strip(), re.I)
        if not match:
            raise InputError("tasks", f"task is not a T# or an object: {item}")
        return {"id": _task_token(match.group(1)), "title": (match.group(2) or "").strip()}
    if isinstance(item, int) and not isinstance(item, bool):
        return {"id": _task_token(item), "title": ""}
    if isinstance(item, dict):
        if "id" not in item:
            raise InputError("tasks", "each task object needs an id")
        task = dict(item)
        task["id"] = _task_token(item["id"])
        task["title"] = str(task.get("title") or "").strip()
        return task
    raise InputError("tasks", "each task must be a T# string or an object with id and title")


def normalize_tasks(tasks) -> list:
    if tasks is None:
        return []
    if isinstance(tasks, str) or not isinstance(tasks, list):
        raise InputError("tasks", "tasks must be a list of T# strings or {id, title} objects")
    out, seen = [], set()
    for item in tasks:
        task = normalize_task(item)
        key = _task_token(task["id"])
        if key in seen:
            continue  # 1.221.0: each task id once in every list
        seen.add(key)
        out.append(task)
    return out


def normalize_branches(branches, code: str) -> list:
    if branches is None:
        return []
    if not isinstance(branches, list):
        raise InputError(code, f"{code} must be a list of branch objects")
    out = []
    for branch in branches:
        if not isinstance(branch, dict):
            raise InputError(code, f"each {code} entry must be an object")
        row = dict(branch)
        row["tasks"] = normalize_tasks(row.get("tasks"))
        if "open_tasks" in row:
            row["open_tasks"] = normalize_tasks(row.get("open_tasks"))
        out.append(row)
    return out


def cut_from_for(task_branch: str | None, dep_branches: list, merged: set, default_base: str = DEFAULT_BASE) -> str:
    """Cut from the unmerged branch this task needs, not from the default base."""
    needed = []
    for branch in dep_branches:
        if not branch or branch == task_branch or branch in merged:
            continue
        if branch not in needed:
            needed.append(branch)
    if not needed:
        return default_base
    return needed[-1]


def ordered_merges(cuts: dict, default_base: str = DEFAULT_BASE) -> list[dict]:
    """Child merges back into the branch it was cut from, before that parent moves on.

    `cuts` maps a branch to the branch it was cut from. The default base is
    the end of the list, not a child.
    """
    children: dict[str, list] = {}
    nodes = set()
    for branch, parent in cuts.items():
        if not branch:
            continue
        nodes.add(branch)
        parent = parent or default_base
        if parent != default_base:
            nodes.add(parent)
            children.setdefault(parent, [])
            if branch not in children[parent]:
                children[parent].append(branch)
    order = []
    seen = set()

    def walk(node: str) -> None:
        if node in seen or node == default_base:
            return
        seen.add(node)
        for child in sorted(children.get(node, [])):
            walk(child)
        order.append({"branch": node, "into": cuts.get(node, default_base)})

    roots = sorted(node for node in nodes if cuts.get(node, default_base) == default_base or cuts.get(node) not in nodes)
    for root in roots:
        walk(root)
    for node in sorted(nodes):
        walk(node)
    return order


def stack_from_tasks(tasks: list, merged: set | None = None, default_base: str = DEFAULT_BASE) -> dict:
    """`tasks` items have id, title, branch, deps (ids), and optional base.

    A dependency whose branch is not merged supplies the cut-from branch.
    """
    merged = set(merged or [])
    by_id = {_task_number(task["id"]): task for task in tasks}
    cuts = {}
    rows = []
    for task in tasks:
        branch = task.get("branch")
        if not branch:
            continue
        deps = []
        for dep in task.get("deps") or []:
            other = by_id.get(_task_number(dep))
            if other and other.get("branch"):
                deps.append(other["branch"])
        base = task.get("base") or default_base
        cut = cut_from_for(branch, deps, merged, base)
        cuts[branch] = cut
        rows.append({
            "id": _task_number(task["id"]),
            "title": task.get("title") or "",
            "branch": branch,
            "cut_from": cut,
            "label": _task_label(task),
        })
    return {
        "rows": rows,
        "cuts": cuts,
        "merge_list": ordered_merges(cuts, default_base),
    }


def stack_from_texts(slug: str, spec: str, plan: str, tasks_text: str, repo=None, default_base: str = DEFAULT_BASE) -> dict:
    """Cut-from uses the 1.140.0 offer, and skips a merged or deleted branch."""
    bm = map_mod()
    parsed = bm.parse_tasks(tasks_text)
    merged = set(bm.merged_branch_names(spec, tasks_text))
    tasks = []
    for task in parsed:
        if task.get("done"):
            continue
        offer = offer_for(slug, spec, plan, tasks_text, task["id"], repo=repo)
        if not offer or not offer.get("name"):
            continue
        fate = offer.get("fate") or bm.branch_fate(offer["name"], spec, tasks_text, repo, offer.get("base"))
        if fate == "merged":
            merged.add(offer["name"])
            continue
        tasks.append({
            "id": task["id"],
            "title": task.get("title") or "",
            "branch": offer["name"],
            "base": offer.get("base") or default_base,
            "deps": list(task.get("deps") or []),
        })
    return stack_from_tasks(tasks, merged, default_base)


def runs_live(line: str) -> bool:
    return bool(RUNS_LIVE.search(line or ""))


def record_live_yes(line: str, name: str, date: str) -> str:
    """Write the yes on the task line. The checkbox stays as it is."""
    mark = f"(live yes: {name}, {date})"
    if LIVE_YES.search(line or ""):
        return LIVE_YES.sub(mark, line)
    if "(after:" in line:
        return line.replace("(after:", f"{mark} (after:", 1)
    return line.rstrip() + " " + mark


def live_gate(line: str, approval_holding: bool = False, approval_asked: bool = False, dry_ran: bool = False, user_yes: bool = False, approved: bool = False, name: str | None = None, date: str | None = None, permission_refused: bool = False, live_command: str = "") -> dict:
    """Write the script, dry-run, then ask. An Approved line is not the live yes.

    Without the user's yes the script may be written and the task stays unticked.
    A held Approval needed item stops before the dry run.
    A recorded yes that the assistant's permission check refused does not run,
    and the lines do not say the yes is missing (1.143.0).
    """
    if not runs_live(line):
        return {"applies": False, "held": False, "run_live": False, "tick": False, "approved_counts_as_yes": False}
    base = {
        "applies": True,
        "approved_counts_as_yes": False,
        "approved_present": bool(approved),
        "tick": False,
        "run_live": False,
    }
    if approval_holding:
        command = "/crav1-record-approval" if approval_asked else "/crav1-show-or-ask-open-questions"
        why = "the quote can be recorded" if approval_asked else "the approval has not been asked"
        base.update({
            "phase": "approval",
            "held": True,
            "write_script": False,
            "run_check": False,
            "next_command": command,
            "why": why,
            "line": line,
        })
        return base
    if not dry_ran:
        base.update({
            "phase": "live-dry",
            "held": False,
            "write_script": True,
            "run_check": True,
            "line": line,
        })
        return base
    if not user_yes:
        base.update({
            "phase": "live-yes",
            "held": False,
            "write_script": True,
            "run_check": False,
            "record": False,
            "line": line,
            "says_yes_missing": True,
        })
        return base
    recorded = record_live_yes(line, name or "", date or "")
    if permission_refused:
        outcome = permission_mod().classify(True, True, live_command, "/crav1-build-walk")
        base.update({
            "phase": "permission-refused",
            "held": False,
            "write_script": True,
            "run_check": False,
            "run_live": False,
            "record": True,
            "line": recorded,
            "waiting": outcome["waiting"],
            "offer": outcome["offer"],
            "next_line": outcome["next"],
            "says_yes_missing": False,
            "still_unticked": "[ ]" in recorded or "[x]" not in recorded,
        })
        return base
    base.update({
        "phase": "run-live",
        "held": False,
        "write_script": True,
        "run_check": False,
        "run_live": True,
        "record": True,
        "line": recorded,
        "still_unticked": "[ ]" in recorded or "[x]" not in recorded,
    })
    return base


def _one(command: str, because: str) -> str:
    return f"Run next:\n{because}\n\nGo on:\n`{command}`"


def _task_list(tasks: list) -> str:
    return ", ".join(_task_label(task) for task in tasks)


def _slug_for(state: dict) -> str | None:
    """Slug on a fresh-session command, or None when the repo has one slice."""
    slug = str(state.get("slug") or "").strip() or None
    root = state.get("root")
    if root:
        path = Path(str(root))
        if path.is_dir():
            needed = walk_mod().command_slug(path)
            if needed is None and walk_mod()._only_spec(path):
                return None
            slug = slug or (needed if needed else path.name)
    count = state.get("spec_count")
    if count is not None:
        try:
            count = int(count)
        except (TypeError, ValueError):
            count = None
    if count == 1:
        return None
    if count is not None and count > 1:
        return slug
    return slug


def _invocation(command: str, tasks: list, slug: str | None, branch: str | None = None) -> str:
    """A command a new session can run. The T#s are on the command, not in because.

    Two or more tasks use the branch form, `/crav1-build-walk <slug> <branch>`,
    never a comma list of T#s (1.171.0). Without a branch only the first T#.
    """
    tokens = [_task_token(task["id"]) for task in tasks if task.get("id") is not None]
    if command == "/crav1-build-walk" and len(tokens) >= 2:
        if branch:
            return f"/crav1-build-walk {slug} {branch}" if slug else f"/crav1-build-walk {branch}"
        tokens = tokens[:1]
    ids = " ".join(tokens)
    if command == "/crav1-build-walk":
        if slug and ids:
            return f"/crav1-build-walk {slug} {ids}"
        if ids:
            return f"/crav1-build-walk {ids}"
        if slug:
            return f"/crav1-build-walk {slug}"
        return "/crav1-build-walk"
    if slug:
        return f"{command} {slug}"
    return command


def _join_names(labels: list) -> str:
    items = [str(label) for label in labels if str(label).strip()]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _label_code(label) -> str:
    """The T# in a label, whether it leads (`T3 Name`) or follows (`Name (T3)`)."""
    text = str(label).strip()
    lead = re.match(r"(T\d+)\b", text)
    if lead:
        return lead.group(1)
    wrapped = re.search(r"\((T\d+)\)\s*$", text)
    return wrapped.group(1) if wrapped else text


def phase_label(phase: str | None, labels: list, branch: str, state: dict | None = None) -> str | None:
    """The Run next label for the step the task is on (1.198.0). None for build: run_entry says Build."""
    state = state or {}
    names = _join_names(labels)
    ids = _join_names([_label_code(label) for label in labels]) or "the task"
    pr = state.get("pr")
    named = f"PR {pr}" if pr else "the pull request"
    base = state.get("base") or DEFAULT_BASE
    table = {
        "verify": f"Verify {names} on {branch}:",
        "commit": f"Commit {names} on {branch}:",
        "open-pr": f"Open the pull request for {names} on {branch}:",
        "merge-base": f"Merge {base} into {branch} for {ids}:",
        "merge-pr": f"Merge {named} for {ids}:",
        "comment": f"Comment on {named} for {ids}:",
        "wait-merge": f"Check {named}'s merge for {ids}:",
        "tick": f"Tick {ids}, now that {named} is merged:",
    }
    return table.get(phase or "")


def _entry(command: str, because: str, tasks: list, branch: str, slug: str | None,
           phase: str | None = None, state: dict | None = None) -> dict:
    labels = [_task_label(task) for task in tasks] or []
    invoked = _invocation(command, tasks, slug, branch)
    step_label = phase_label(phase, labels, branch, state) if command == "/crav1-build-walk" and labels and branch else None
    if step_label:
        run = f"{step_label}\n`{invoked}`"
    elif command == "/crav1-build-walk" and len(labels) >= 2 and branch:
        # The branch_block layout, one task per line (1.171.0).
        run = map_mod().branch_block(branch, labels, first=labels[0], slug=slug)
    elif labels and branch:
        run = map_mod().run_entry(labels, branch, slug=slug if command == "/crav1-build-walk" else None)
        if command != "/crav1-build-walk":
            # Label above the command, never a lowercase line under it (1.176.0).
            names = _join_names(labels)
            if command == "/crav1-verify-build-against-spec":
                label = f"Verify the built tasks, since no work branch remains after {names}:"
            else:
                label = f"Continue {names} on {branch}:"
            run = f"{label}\n`{invoked}`"
    elif labels:
        run = f"`{invoked}`"
    elif command == READY_COMMAND:
        # 1.222.0: the ready check's list, not a second verify.
        run = f"See what holds the next task:\n`{invoked}`"
    else:
        run = f"`{invoked}`"
    return {"command": invoked, "run": run, "next": _one(invoked, because)}


def _compose_ending(entries: list, waiting, uncommitted, catch_up=None) -> str:
    """Run next, Waiting, Uncommitted (shared order, 1.156.0).

    No Next line is printed (1.157.0). Each entry's `next` sentence stays in
    the JSON, one per Run next entry, in the same order. `catch_up` (the
    ready check's `catch_up` text, or a dict of walk_ending.catch_up_block
    keywords) leads Run next (1.167.0).
    """
    return ending_mod().compose(
        run=[entry["run"] for entry in entries if entry.get("run")],
        waiting=waiting or None,
        uncommitted=uncommitted or None,
        catch_up=catch_up or None,
    )


def _other_ready(state: dict, current: str | None) -> list:
    """Other branches whose tasks can start, from readiness or from ready_branches."""
    branches = state.get("ready_branches")
    if branches is None and state.get("root"):
        path = Path(str(state["root"]))
        if path.is_dir():
            branches = walk_mod().ready_branches(path)
    out = []
    for branch in gate_and_split(branches or [], state.get("root")):
        if not isinstance(branch, dict):
            continue
        name = branch.get("branch")
        if branch.get("manual"):
            out.append(branch)
            continue
        if not name or name == current:
            continue
        tasks = branch.get("tasks") or []
        if tasks:
            out.append(branch)
    return out


def _task_meta(root) -> dict:
    path = Path(str(root)) / "tasks.md" if root else None
    if path is None or not path.is_file():
        return {}
    out = {}
    for task in map_mod().parse_tasks(path.read_text(encoding="utf-8")):
        rest = str(task.get("rest") or task.get("title") or "")
        out[f"T{int(task['id'])}"] = {"manual": bool(re.search(r"\(manual\b", rest, re.I)), "branch": task.get("branch")}
    return out


def gate_and_split(branches: list, root) -> list:
    """1.198.0: the ready check's release gate applies here too, and a manual task with no
    `(branch:)` is its own entry, not under a generated branch name."""
    if not root or not Path(str(root)).is_dir():
        return list(branches)
    try:
        gates = walk_mod().release_gates(Path(str(root)))
    except Exception:  # noqa: BLE001 - an older walk script has no gates
        gates = {}
    meta = _task_meta(root)
    out, manual = [], []

    def token(task):
        try:
            return _task_token(normalize_task(task)["id"])
        except InputError:
            return ""

    for branch in branches:
        if not isinstance(branch, dict):
            continue
        kept = dict(branch)
        for key in ("tasks", "open_tasks"):
            if kept.get(key) is None:
                continue
            items = []
            for task in kept.get(key) or []:
                tid = token(task)
                if tid in gates:
                    continue
                info = meta.get(tid) or {}
                if info.get("manual") and not info.get("branch"):
                    if key == "tasks" and all(token(m["tasks"][0]) != tid for m in manual):
                        manual.append({"branch": "", "manual": True, "tasks": [task]})
                    continue
                items.append(task)
            kept[key] = items
        if kept.get("tasks"):
            out.append(kept)
    return out + manual


def branch_entries(branch: dict, slug: str | None = None) -> list[dict]:
    """Run next entries for one ready branch (1.155.0).

    One Run next block (1.164.0): the whole branch first when it has two or
    more open tasks, then the first task. Each keeps its own Next sentence.
    """
    tasks = branch.get("tasks") or []
    name = branch.get("branch") or ""
    if branch.get("manual") and tasks:
        # 1.198.0: an unbranched manual task is listed on its own.
        label = _task_label(normalize_task(tasks[0]))
        tid = _task_token(normalize_task(tasks[0])["id"])
        command = f"/crav1-build-walk {slug} {tid}" if slug else f"/crav1-build-walk {tid}"
        return [{"command": command, "run": f"Run the manual task {label} (no branch):\n`{command}`",
                 "next": _one(command, f"{tid} is a manual task with no branch")}]
    opens = branch.get("open_tasks")
    if opens is None:
        opens = tasks
    entries = []
    if not tasks:
        return entries
    # One Run next block per branch (1.164.0): whole branch first, then the
    # first task. The second entry keeps its Next sentence as data only.
    first = tasks[:1]
    label = _task_list(first) or name
    task_entry = _entry(
        "/crav1-build-walk",
        f"that work is on {name}" + (f" ({label})" if label and label != name else ""),
        first,
        name,
        slug,
    )
    open_labels = [_task_label(task) for task in opens] or [_task_label(task) for task in first]
    waits = {_task_token(task.get("id")): task.get("waits") for task in opens if isinstance(task, dict) and task.get("waits")}
    block = map_mod().branch_block(name, open_labels, first=_task_label(first[0]), slug=slug, about=branch.get("about"), waits=waits)
    if name and len(opens) >= 2:
        command = f"/crav1-build-walk {slug} {name}" if slug else f"/crav1-build-walk {name}"
        entries.append({
            "command": command,
            "run": block,
            "next": _one(command, f"every open task on {name} builds in one run ({_task_list(opens)})"),
        })
        task_entry["run"] = ""
        entries.append(task_entry)
    else:
        task_entry["run"] = block
        entries.append(task_entry)
    return entries


def grouping_lines(branches: list, slug: str | None = None) -> list[dict]:
    """Entries per ready branch. Parallel work, each a complete command."""
    entries = []
    for branch in branches:
        entries.extend(branch_entries(branch, slug))
    return entries


READY_COMMAND = "/crav1-tasks-ready-to-build"


def verify_is_current(root) -> bool:
    """verify.md exists and is not behind tasks.md, with no failed row (1.222.0).

    After a tick, a merge or a verify, the walk's ending does not send the
    user back to verify unless something changed since it ran.
    """
    if not root:
        return False
    path = Path(str(root))
    if not (path / "verify.md").is_file():
        return False
    try:
        gap = walk_mod().verify_gap(path)
    except Exception:  # noqa: BLE001 - an unreadable gap keeps the old verify entry
        return False
    return not gap.get("behind") and not gap.get("failed") and not gap.get("orphan_tasks")


def _because(phase: str, state: dict) -> tuple[str, str]:
    """Return (command, because) for one in-walk phase. One command only."""
    branch = state.get("branch") or "this branch"
    tasks = _task_list(state.get("tasks") or [])
    pr = state.get("pr")
    owner = state.get("owner")
    if phase == "confirm-owner":
        who = state.get("who") or "someone else"
        return ("/crav1-build-walk", f"{who} owns {branch} and the walk has not switched")
    if phase == "approval":
        asked = bool(state.get("approval_asked"))
        command = "/crav1-record-approval" if asked else "/crav1-show-or-ask-open-questions"
        why = "that Approval needed item is unanswered" if not asked else "that Approval needed item can be recorded"
        return (command, f"{tasks or 'the task'} is held and {why}")
    if phase == "live-dry":
        return ("/crav1-build-walk", f"{tasks or 'the task'} runs live and the dry run has not been run")
    if phase == "live-yes":
        return ("/crav1-build-walk", f"{tasks or 'the task'} runs live and the live run needs your yes")
    if phase == "permission-refused":
        outcome = permission_mod().classify(
            True, True, state.get("command") or "", "/crav1-build-walk", tasks,
        )
        state["_permission"] = outcome
        text = outcome["next"]
        if ", because " in text:
            why = text.split(", because ", 1)[1].rstrip(".")
        else:
            why = next((line for line in text.splitlines()
                        if line and not line.startswith(("Run next", "Go on", "`"))), text)
        return ("/crav1-build-walk", why)
    if phase == "build":
        return ("/crav1-build-walk", f"the next step on {branch} is to build {tasks or 'the tasks'}")
    if phase == "verify":
        return ("/crav1-build-walk", f"the next step on {branch} is to verify")
    if phase == "commit":
        return ("/crav1-build-walk", f"the next step on {branch} is to commit")
    if phase == "open-pr":
        return ("/crav1-build-walk", f"the next step on {branch} is to open the pull request")
    if phase == "merge-base":
        base = state.get("base") or DEFAULT_BASE
        if state.get("before_pr"):
            return ("/crav1-build-walk", f"the next step is to merge {base} into {branch}, before the pull request opens")
        return ("/crav1-build-walk", f"the next step is to merge {base} into {branch}")
    if phase == "merge-pr":
        named = f"pull request {pr}" if pr else "the pull request"
        return ("/crav1-build-walk", f"the next step is to merge {named}")
    if phase == "comment":
        named = f"pull request {pr}" if pr else "the pull request"
        return ("/crav1-build-walk", f"the push to {branch} needs one comment on {named}")
    if phase == "wait-merge":
        named = f"pull request {pr}" if pr else "the pull request"
        return ("/crav1-build-walk", f"ticks on {branch} wait until {named} is merged")
    if phase == "tick":
        return ("/crav1-build-walk", f"the next step on {branch} is to tick {tasks or 'the tasks'}")
    if phase == "wait-verify":
        return ("/crav1-build-walk", f"the tick on {branch} waits for open verify checks")
    if phase == "next-task":
        nxt = state.get("next_branch")
        nxt_tasks = _task_list(state.get("next_tasks") or [])
        if nxt:
            return ("/crav1-build-walk", f"{nxt_tasks or 'the next task'} can start on {nxt}")
        if verify_is_current(state.get("root")):
            # 1.222.0: verify just ran and nothing changed since, so it is not
            # offered again; the ready check names what holds the next task.
            return (READY_COMMAND, "verify.md is current and no task can start yet")
        return ("/crav1-verify-build-against-spec", "no work branch remains")
    if owner == "other":
        return ("/crav1-build-walk", f"the walk is on {branch} in other-owner mode")
    return ("/crav1-build-walk", f"the walk is on {branch}")


def verify_wait_sentence(state: dict) -> str:
    """`the open verify checks for T5 (deploy health check on TEST) on feat/x, merged in PR 41;
    the tick comes after they pass` (1.212.0)."""
    branch = state.get("branch") or "this branch"
    pr = state.get("pr")
    merged = f", merged in PR {pr}" if pr else ", merged"
    waits = state.get("verify_waits") or []
    named = verify_waits_text(waits) or "the task"
    return f"the open verify checks for {named} on {branch}{merged}; the tick comes after they pass"


def _waiting_line(phase: str, state: dict, because: str) -> str:
    """A plain Waiting line: who or what the walk waits for, and why (1.164.0)."""
    branch = state.get("branch") or "this branch"
    tasks = _task_list(state.get("tasks") or []) or "the task"
    pr = state.get("pr")
    named = f"pull request {pr}" if pr else "the pull request"
    who = state.get("who")
    if phase == "confirm-owner":
        text = f"you, to say whether your work goes into {who or 'the other owner'}'s pull request on {branch}"
    elif phase == "approval":
        if state.get("approval_asked"):
            text = f"the approval that holds {tasks} to be recorded"
        else:
            text = f"an answer on the approval that holds {tasks}"
    elif phase == "live-yes":
        text = f"your yes to run {tasks} live"
    elif phase == "wait-merge":
        ids = []
        for item in state.get("tasks") or []:
            try:
                ids.append(_task_token(normalize_task(item)["id"]))
            except InputError:
                continue
        # 1.184.0: every task on the branch is named once there are two.
        ticked = (", ".join(ids[:-1]) + " and " + ids[-1] + f" on {branch} are ticked") if len(ids) > 1 else f"the tasks on {branch} are ticked"
        text = (f"{who} to merge {named}" if who else f"{named} to be merged") + f", then {ticked}"
    elif phase == "wait-verify":
        text = verify_wait_sentence(state)
    else:
        text = because
    return f"Waiting: {text}."


# Phases that wait on a person or a merge. With no Next line (1.157.0), the
# reason is a Waiting line when the caller passed none.
WAIT_PHASES = {"confirm-owner", "approval", "live-yes", "wait-merge", "wait-verify"}

# Phases where the current branch is not a Run next entry when Waiting says
# why (1.171.0): only someone else's merge moves it on. 1.212.0: a merged
# task whose verify checks are still open waits the same way, until those
# checks run; the walk never offers a tick tick_only.py refuses.
SKIP_CURRENT_PHASES = {"wait-merge", "wait-verify"}


def verify_waits_text(waits: list, pr=None) -> str:
    """`T5 (deploy health check on TEST)`: what each merged task's tick waits on (1.212.0)."""
    parts = []
    for item in waits or []:
        what = (item.get("checks") or "").strip() or (
            f"verify.md says {item['status']}" if item.get("status") else "no passing verify row")
        parts.append(f"{item['task']} ({what})")
    return _join_names(parts)


def tick_holds(root, tasks: list) -> dict:
    """{"T5": tick_check(...)} for each task tick_only.py would refuse (1.212.0)."""
    try:
        tick = _load("crav1-build-tasks", "tick_only.py")
    except Exception:  # noqa: BLE001 - without the script the tick is offered as before
        return {}
    out = {}
    for item in tasks or []:
        try:
            token = _task_token(normalize_task(item)["id"])
        except InputError:
            continue
        found = tick.tick_check(Path(root), _task_number(token))
        if found.get("code") == "not-tick-only":
            out[token] = found
    return out


def lead_for(phase: str, state: dict, uncommitted=None) -> str:
    """One sentence the walk prints before Run next (1.171.0).

    Built from phase and owner. It never says there is nothing to commit,
    and when `uncommitted` is set it says files are left to commit, so it
    agrees with the Uncommitted line.
    """
    tokens = []
    for item in state.get("tasks") or []:
        try:
            tokens.append(_task_token(normalize_task(item)["id"]))
        except InputError:
            continue
    if len(tokens) > 1:
        tasks = ", ".join(tokens[:-1]) + " and " + tokens[-1]
    else:
        tasks = tokens[0] if tokens else "The task"
    branch = state.get("branch") or "this branch"
    pr = state.get("pr")
    named = f"PR {pr}" if pr else "the pull request"
    owner = state.get("owner") or "self"
    # 1.220.0: the verb follows the task list only. `PR 5 is open for T21
    # and T19` keeps its `is`; `T43 and T47 are pushed ...` takes `are`.
    plural = len(tokens) > 1
    be = "are" if plural else "is"
    wait = "wait" if plural else "waits"
    if phase == "wait-merge":
        text = f"{tasks} {be} pushed to {named} and {wait} for its merge"
    elif phase == "comment":
        text = f"{tasks} {be} pushed to {named}, and one comment on it is next"
    elif phase == "build":
        text = f"{tasks} {be} next to build on {branch}"
    elif phase == "verify":
        text = f"{tasks} {be} built on {branch}, and verify is next"
    elif phase == "commit":
        text = f"{tasks} {be} built and verified on {branch}, and the commit is next"
    elif phase == "open-pr":
        text = f"{tasks} {be} committed on {branch}, and the pull request is next"
    elif phase == "merge-base":
        base_name = state.get("base") or DEFAULT_BASE
        if state.get("behind_count"):
            text = f"{branch} is {state['behind_count']} commit{'s' if state['behind_count'] != 1 else ''} behind {base_name}, and that merge is next"
            if state.get("before_pr"):
                # 1.221.0: merged in first, so the pull request's diff does not move.
                text += ", before the pull request opens"
        else:
            # 1.198.0: only checked facts. Unknown behind state is not stated as behind.
            text = f"{named} is open for {tasks}; the walk checks whether {branch} needs {base_name} merged in first"
    elif phase == "merge-pr":
        text = f"{named} is open for {tasks}, and its merge is next"
    elif phase == "tick":
        text = f"{tasks} {be} merged, and the tick is next"
    elif phase == "wait-verify":
        text = f"{tasks} {be} merged in {named}, and the tick waits for open verify checks"
    elif phase == "next-task":
        # 1.221.0: done lists ticked tasks only; tick-pending ones wait.
        held = [str(item.get("task")) for item in state.get("verify_waits") or [] if item.get("task")]
        if held:
            names = _join_names(held)
            if tokens:
                text = (f"{tasks} {be} done on {branch}; {names} {'wait' if len(held) > 1 else 'waits'} "
                        "on open verify checks before the tick")
            else:
                text = (f"{names} {'are' if len(held) > 1 else 'is'} merged on {branch} and "
                        f"{'wait' if len(held) > 1 else 'waits'} on open verify checks before the tick")
        else:
            text = f"{tasks} {be} done on {branch}"
    elif phase in ("approval", "confirm-owner", "live-yes", "live-dry", "permission-refused"):
        text = f"{tasks} on {branch} {wait} before it can go on"
    else:
        text = f"The walk is on {branch}" + (" in other-owner mode" if owner == "other" else "")
    if uncommitted:
        text += "; some files are not committed yet"
    if branch and text.startswith(branch):
        # 1.198.0: never capitalize a branch name.
        return text + "."
    return text[0].upper() + text[1:] + "."


# Phases that other-owner mode must never enter.
OTHER_FORBIDDEN = {"open-pr", "merge-base", "merge-pr"}


def next_for(state: dict) -> dict:
    """The walk ending. Run next is first, and the ending has no Next line (1.157.0).

    `next` keeps one full Next sentence per Run next entry, in the same
    order, as data. It is not printed.

    While this branch is in progress, the first entry continues the walk.
    Each other branch whose tasks can start is its own entry. Grouping is
    one entry per ready branch. The step skill's own Next is not included.
    """
    slug = _slug_for(state)
    waiting = state.get("waiting")
    uncommitted = state.get("uncommitted")
    if state.get("mode") == "grouping":
        entries = grouping_lines(state.get("branches") or [], slug)
        lines = [entry["next"] for entry in entries]
        ending = _compose_ending(entries, waiting, uncommitted, state.get("catch_up"))
        return {
            "mode": "grouping",
            "next": lines,
            "ending": ending,
            "count": len(lines),
            "suppressed": [],
            "allowed": allowed_actions(state.get("owner"), state.get("description_asked")),
        }
    phase = state.get("phase") or "build"
    owner = state.get("owner") or "self"
    if owner == "other" and phase in OTHER_FORBIDDEN:
        phase = "comment" if state.get("pushed") and not state.get("commented") else "wait-merge"
    command, because = _because(phase, state)
    if not waiting and phase in WAIT_PHASES:
        # No Next line carries the reason any more (1.157.0): say it as Waiting,
        # in plain words that name who or what and why (1.164.0).
        waiting = _waiting_line(phase, state, because)
    if phase in ("tick", "next-task") and state.get("verify_waits"):
        # 1.212.0: the tasks that can tick are Run next; a merged task whose
        # verify checks are open is only in Waiting, naming what it waits on.
        extra = f"Waiting: {verify_wait_sentence(state)}."
        waiting = [waiting, extra] if waiting else extra
    branch = state.get("branch") or ""
    tasks = state.get("tasks") or []
    entries = []
    if phase == "next-task":
        ready = list(state.get("ready_branches") or [])
        if not ready and state.get("root"):
            path = Path(str(state["root"]))
            if path.is_dir():
                ready = walk_mod().ready_branches(path)
        ready = gate_and_split(ready, state.get("root"))
        if ready:
            entries.extend(grouping_lines(ready, slug))
        else:
            use_tasks = state.get("next_tasks") or []
            use_branch = state.get("next_branch") or ""
            entries.append(_entry(command, because, use_tasks, use_branch, slug))
    else:
        # In wait-merge the Waiting line already says why; running the walk
        # again would only reprint the wait, so the current branch is not a
        # Run next entry (1.171.0).
        if not (phase in SKIP_CURRENT_PHASES and waiting):
            entries.append(_entry(command, because, tasks, branch, slug, phase=phase, state=state))
        for other in _other_ready(state, branch):
            entries.extend(branch_entries(other, slug))
    kit = state.get("kit_update")
    if kit and kit.get("run"):
        entries.append({"command": "/crav1-update-kit", "run": kit["run"], "next": _one("/crav1-update-kit", kit["line"])})
    lines = [entry["next"] for entry in entries]
    ending = _compose_ending(entries, waiting, uncommitted, state.get("catch_up"))
    outcome = state.get("_permission") if phase == "permission-refused" else None
    result = {
        "mode": "walk",
        "phase": phase,
        "lead": lead_for(phase, state, uncommitted),
        "next": lines,
        "ending": ending,
        "count": len(lines),
        "suppressed": list(SUPPRESSED.get(phase, [])),
        "allowed": allowed_actions(owner, state.get("description_asked")),
        "command": entries[0]["command"] if entries else command,
    }
    if kit:
        result["kit_update"] = kit["line"]
    if outcome:
        result["waiting"] = outcome["waiting"]
        result["offer"] = outcome["offer"]
        result["says_yes_missing"] = False
        result["lines"] = permission_mod().printable(outcome)
        if not waiting:
            ending = _compose_ending(entries, outcome["waiting"], uncommitted, state.get("catch_up"))
            result["ending"] = ending
    return result


def current_phase(facts: dict) -> str:
    """The phase the walk is on, from what is already true."""
    if facts.get("detected_other") and facts.get("owner") not in ("self", "other"):
        return "confirm-owner"
    owner = facts.get("owner") or "self"
    if facts.get("approval_holding"):
        return "approval"
    if facts.get("runs_live") and not facts.get("dry_ran"):
        return "live-dry"
    if facts.get("runs_live") and facts.get("live_yes") and facts.get("permission_refused"):
        return "permission-refused"
    if facts.get("runs_live") and not facts.get("live_yes"):
        return "live-yes"
    if not facts.get("built"):
        return "build"
    if not facts.get("verified"):
        return "verify"
    if facts.get("dirty"):
        return "commit"
    if owner == "other":
        if facts.get("pushed") and not facts.get("commented"):
            return "comment"
        if not facts.get("pr_merged"):
            return "wait-merge"
        if not facts.get("ticked"):
            return "tick"
        return "next-task"
    if not facts.get("pr_open"):
        # 1.221.0: a branch behind its base merges the base in (never a
        # rebase) before the pull request opens, so its diff does not move.
        return "merge-base" if facts.get("behind") else "open-pr"
    if facts.get("behind"):
        return "merge-base"
    if not facts.get("pr_merged"):
        return "merge-pr"
    if not facts.get("ticked"):
        return "tick"
    return "next-task"


def render_merge_list(merges: list) -> list[str]:
    if not merges:
        return ["Merge list: none"]
    lines = ["Merge list:"]
    for row in merges:
        lines.append(f"Merge: {row['branch']} into {row['into']}")
    return lines


def render_progress(slice_label: str, branch: str, owner: str, tasks: list, cut_from: str, merges: list, steps: list) -> str:
    lines = [
        "# Build progress",
        "",
        f"Walk: {WALK}",
        f"Slice: {slice_label}",
        f"Branch: {branch}",
        f"Owner: {owner}",
        f"Tasks: {_task_list(tasks) if tasks else 'none'}",
        f"Cut from: {cut_from}",
    ]
    lines.extend(render_merge_list(merges))
    lines.append("")
    for step in steps:
        lines.append(f"- Step: {step['step']}")
        lines.append(f"  Done: {step['when']}")
        lines.append(f"  Result: {step['result']}")
        for label in ("Spec version", "Plan version", "Tasks version", "Verify version"):
            if label in step:
                lines.append(f"  {label}: {step[label]}")
        if step.get("content_stamp"):
            lines.append("  Content stamp: normalized")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _marker(line: str) -> str | None:
    stripped = (line or "").lstrip()
    for prefix in ("<<<<<<<", "=======", ">>>>>>>", "|||||||"):
        if stripped.startswith(prefix):
            return prefix
    return None


def classify_conflict(text: str) -> str:
    """`clean`, `stamps`, or `mixed`. A stamp hunk is only hash lines."""
    if "<<<<<<<" not in (text or ""):
        return "clean"
    lines = (text or "").splitlines()
    i = 0
    saw = False
    while i < len(lines):
        if _marker(lines[i]) == "<<<<<<<":
            saw = True
            i += 1
            while i < len(lines) and _marker(lines[i]) != ">>>>>>>":
                row = lines[i]
                i += 1
                if _marker(row) in ("=======", "|||||||"):
                    continue
                stripped = row.strip()
                if not stripped:
                    continue
                if HASH_LINE.match(stripped) or HASH_LINE.match(row):
                    continue
                return "mixed"
            if i < len(lines) and _marker(lines[i]) == ">>>>>>>":
                i += 1
            continue
        i += 1
    return "stamps" if saw else "clean"


def settle_stamps(text: str, hashes: dict | None = None) -> str | None:
    """Take the upstream side of stamp-only hunks. Mixed conflicts are not rewritten.

    `hashes` replaces a settled hash line when the caller already knows the
    merged file's normalized hash. `Content stamp: normalized` is written
    when a Tasks version line is rewritten.
    """
    if classify_conflict(text) == "mixed":
        return None
    if classify_conflict(text) == "clean":
        return text
    out = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if _marker(lines[i]) == "<<<<<<<":
            ours = []
            theirs = []
            side = ours
            i += 1
            while i < len(lines) and _marker(lines[i]) != ">>>>>>>":
                if _marker(lines[i]) == "=======":
                    side = theirs
                    i += 1
                    continue
                side.append(lines[i])
                i += 1
            if i < len(lines) and _marker(lines[i]) == ">>>>>>>":
                i += 1
            chosen = theirs if theirs else ours
            for row in chosen:
                match = re.match(r"^(  )?(Tasks version|Spec version|Plan version|Verify version): \S+$", row)
                if match and hashes and match.group(2) in hashes:
                    out.append(f"{match.group(1) or ''}{match.group(2)}: {hashes[match.group(2)]}")
                else:
                    out.append(row)
            continue
        out.append(lines[i])
        i += 1
    text_out = "\n".join(out)
    if hashes and hashes.get("Tasks version") and "Content stamp: normalized" not in text_out:
        text_out = text_out.rstrip() + "\n  Content stamp: normalized\n"
    if not text_out.endswith("\n"):
        text_out += "\n"
    return text_out


# Walk state from files (1.172.0). `next --root --branch` and `progress
# init/record` replace hand-written next JSON and a hand-written progress file.

SELF_ORDER = ["build", "verify", "commit", "open-pr", "merge-base", "merge-pr", "tick", "next-task"]
OTHER_ORDER = ["build", "verify", "commit", "comment", "wait-merge", "tick", "next-task"]
STEP_NAMES = set(SELF_ORDER) | set(OTHER_ORDER) | {"approval", "live-dry", "live-yes", "confirm-owner", "permission-refused"}
_BUILD_TASK_STEP = re.compile(r"^build\s+(T\d+(?:\s*(?:,|and)\s*T\d+)*)$", re.I)


def build_step_tasks(step: str | None) -> list[str] | None:
    """`build T47` -> ["T47"]; None when the step names no task (1.182.0)."""
    match = _BUILD_TASK_STEP.match(" ".join(str(step or "").split()))
    if not match:
        return None
    return [f"T{int(n)}" for n in re.findall(r"T(\d+)", match.group(1), re.I)]


_STEP_TASKS = re.compile(r"\s+T\d+(?:\s*(?:,|and)\s*T\d+)*$", re.I)


def step_base(step: str | None) -> str:
    """`build T47` is the build step for T47 (1.182.0); `tick T5` is the tick step (1.222.0)."""
    if build_step_tasks(step) is not None:
        return "build"
    return _STEP_TASKS.sub("", " ".join(str(step or "").split())).lower()


def _readable_task(part: str) -> str:
    """`T3 Name` and `Name (T3)` both print as `Name (T3)` (1.207.0)."""
    text = part.strip()
    wrapped = re.search(r"^(.*?)\s*\((T\d+)\)\s*$", text)
    if wrapped and wrapped.group(1).strip():
        return text
    lead = re.match(r"^(T\d+)\s+(.+)$", text)
    if lead:
        return f"{lead.group(2).strip()} ({lead.group(1)})"
    return text


def add_header_tasks(text: str, root: Path, tasks: list[str]) -> str:
    """Add tasks missing from the header's Tasks: line, in order (1.182.0).

    A second task built on a branch whose progress file lists only the first
    one is added to the header, so the walk's lead and ending, the merge
    list and the build map all name both.
    """
    head, sep, rest = (text or "").partition("\n- Step:")
    match = re.search(r"^Tasks:\s*(.*)$", head, re.M)
    if not match:
        return text
    have = [f"T{int(n)}" for n in re.findall(r"\bT(\d+)\b", match.group(1))]
    missing = [task for task in tasks if task not in have]
    if not missing:
        return text
    titles = task_titles(root)
    rows = [{"id": tid, "title": (titles.get(tid) or {}).get("title") or ""} for tid in missing]
    current = ", ".join(_readable_task(part) for part in match.group(1).split(",") if part.strip())
    added = _task_list(rows)
    value = added if current.lower() in ("", "none") else f"{current}, {added}"
    head = head[:match.start(1)] + value + head[match.end(1):]
    return head + sep + rest


_STEP_BLOCK = re.compile(r"^- Step:\s*(?P<step>\S+(?:\s+T\d+(?:\s*(?:,|and)\s*T\d+)*)?)\s*$(?P<body>(?:\n  .*)*)", re.M | re.I)


def _all_task_ids(text: str, tasks_field: str) -> list[str]:
    """Header tasks, then any task a `build T#` step names (1.182.0)."""
    ids = [f"T{int(n)}" for n in re.findall(r"\bT(\d+)\b", tasks_field)]
    for match in re.finditer(r"^- Step:\s*(build\b[^\n]*)$", text or "", re.M | re.I):
        for task in build_step_tasks(match.group(1)) or []:
            if task not in ids:
                ids.append(task)
    # 1.184.0: a plain `build` step from an older kit names its task only in
    # the result (`done (T47: ...)`); the shared task_state module reads it.
    for task in _shared_progress_tasks(text):
        if task not in ids:
            ids.append(task)
    return ids


def _shared_progress_tasks(text: str) -> list[str]:
    try:
        return list(map_mod().task_state.progress_tasks(text or "")["all"])
    except Exception:  # noqa: BLE001 - the header and build T# steps still count
        return []


def read_progress(text: str) -> dict:
    """Header fields and steps of a build-progress file."""
    head = (text or "").split("\n- Step:", 1)[0]

    def field(label):
        match = re.search(rf"^{label}:\s*(.*)$", head, re.M)
        return match.group(1).strip() if match else None

    steps = []
    for match in _STEP_BLOCK.finditer(text or ""):
        body = match.group("body") or ""
        result = re.search(r"^  Result:\s*(.*)$", body, re.M)
        done = re.search(r"^  Done:\s*(.*)$", body, re.M)
        steps.append({
            "step": match.group("step").strip().lower(),
            "result": result.group(1).strip() if result else "",
            "when": done.group(1).strip() if done else "",
        })
    tasks_field = field("Tasks") or ""
    return {
        "branch": field("Branch"),
        "owner": (field("Owner") or "self").lower(),
        "slice": field("Slice"),
        "cut_from": field("Cut from"),
        "author": field("PR author"),
        "code_repo": field("Code repo"),
        "task_ids": _all_task_ids(text, tasks_field),
        "steps": steps,
        # 1.222.0: the record's own PR field only, never a task title.
        "pr": state_mod().pr_of(text),
    }


# 1.198.0: a step with nothing to do is finished too.
DONE_RESULTS = ("done", "merged", "nothing-to-do", "nothing to do", "skipped", "not needed")


def phase_from_progress(info: dict) -> str:
    """The step the walk is on. A done step moves to the next one in order."""
    steps = info.get("steps") or []
    if not steps:
        return "build"
    last = steps[-1]
    step = step_base(last["step"])
    order = OTHER_ORDER if info.get("owner") == "other" else SELF_ORDER
    result = (last.get("result") or "").lower()
    if step == "wait-merge":
        return "tick" if result.startswith("merged") else "wait-merge"
    if step == "merge-pr" and result.startswith("merged"):
        # 1.212.0: a merge recorded outside the walk (record-merge, the ready
        # check's host check) is the tick next, in other-owner mode too.
        return "tick"
    if not result.startswith(DONE_RESULTS):
        return step if step in STEP_NAMES else "build"
    if step in order:
        i = order.index(step)
        return order[min(i + 1, len(order) - 1)]
    return "build"


def task_titles(root: Path) -> dict:
    path = Path(root) / "tasks.md"
    if not path.is_file():
        return {}
    out = {}
    for task in map_mod().parse_tasks(path.read_text(encoding="utf-8")):
        out[f"T{int(task['id'])}"] = task
    return out


def _git(root: Path, *args: str) -> str | None:
    import subprocess

    try:
        done = subprocess.run(["git", *args], cwd=str(root), capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.decode("utf-8", errors="replace")


def uncommitted_line(root: Path) -> str | None:
    """Uncommitted line from git status of the spec folder, or None when clean."""
    out = _git(Path(root), "status", "--porcelain", "-uall", "--", ".")
    if not out:
        return None
    names = []
    for row in out.splitlines():
        name = row[3:].strip().strip('"')
        if " -> " in name:
            name = name.split(" -> ", 1)[1]
        if name:
            names.append(name.rsplit("/", 1)[-1])
    if not names:
        return None
    count = len(names)
    files = "1 file" if count == 1 else f"{count} files"
    return f"Uncommitted: {files} ({', '.join(names[:5])}{', …' if count > 5 else ''})."


OWN_NAMES = {"claims.md", "walk-progress.md", "verify.md"}
SYNCED_AT = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Synced at(?:\*\*)?:", re.I)


def _only_synced_at(top: Path, rel: str) -> bool:
    """True when the uncommitted change to spec.md is its `Synced at:` line alone."""
    diff = _git(top, "diff", "HEAD", "--unified=0", "--", rel)
    if diff is None:
        return False
    changed = [row[1:] for row in diff.splitlines()
               if row[:1] in "+-" and not row.startswith(("+++", "---"))]
    return bool(changed) and all(SYNCED_AT.match(row) for row in changed)


def own_files(root: Path, pr=None) -> list[str]:
    """Uncommitted files the walk itself wrote (1.221.0), from the specs repo top.

    build-progress/, claims.md, walk-progress.md and verify.md in the spec
    folder; spec.md only when its change is the Synced at line alone; and
    the note of pull request `pr` under docs/notes/ (`*-pr-*-<n>.md`).
    """
    top_text = _git(Path(root), "rev-parse", "--show-toplevel")
    if not top_text:
        return []
    top = Path(top_text.strip())
    out = _git(top, "status", "--porcelain", "-uall")
    if not out:
        return []
    try:
        folder = Path(root).resolve().relative_to(top.resolve()).as_posix()
    except ValueError:
        return []
    found = []
    for row in out.splitlines():
        name = row[3:].strip().strip('"')
        if " -> " in name:
            name = name.split(" -> ", 1)[1]
        rel = name.replace("\\", "/")
        inside = rel.startswith(folder + "/")
        base = rel.rsplit("/", 1)[-1]
        if inside and (rel.startswith(folder + "/build-progress/") or base in OWN_NAMES):
            found.append(rel)
        elif inside and base == "spec.md" and _only_synced_at(top, rel):
            found.append(rel)
        elif pr and re.search(rf"(?:^|/)docs/notes/.+-pr-.+-{int(pr)}\.md$", rel):
            found.append(rel)
    return sorted(dict.fromkeys(found))


def commit_own_offer(files: list[str], branch: str) -> dict:
    """One yes commits the walk's own files (1.221.0); never a bare pointer to finalize-commit."""
    count = len(files)
    what = "1 file" if count == 1 else f"{count} files"
    shown = ", ".join(f"`{name}`" for name in files[:6]) + (", …" if count > 6 else "")
    command = f"build_walk.py commit-own --root <spec folder> --branch {branch} --yes"
    return {
        "files": files,
        "command": command,
        "card": {
            "question": f"Commit the {what} this walk wrote ({shown})?",
            "options": [
                {"word": "yes", "label": "Commit them on this branch (Recommended)",
                 "result": "a local commit in the specs repo (not pushed, only you)"},
                {"word": "not-now", "label": "Leave them uncommitted for now",
                 "result": "nothing is committed; the ending keeps its Uncommitted line"},
            ],
        },
    }


def specs_mention(root: Path, repo: Path | None = None) -> str | None:
    """The work-item mention for a specs-repo commit, in work-item.md's and the repo's style (1.221.0).

    `AB#52` as written, a bare id with the specs repo's remote prefix, or
    nothing; never a guessed bare `#N`.
    """
    try:
        return _load("crav1-finalize-commit", "work_item_pick.py").mention_for(Path(root), repo)["text"]
    except Exception:  # noqa: BLE001 - no picker, no mention
        return None


def commit_own(root: Path, branch: str, yes: bool, pr=None, message: str | None = None) -> dict:
    """Commit only the walk's own files (1.221.0). Nothing is pushed."""
    files = own_files(root, pr)
    if not files:
        return {"ok": True, "committed": False, "files": [], "line": "Nothing of the walk's own is left to commit."}
    top = Path((_git(Path(root), "rev-parse", "--show-toplevel") or "").strip())
    if not yes:
        return {"ok": True, "committed": False, "files": files, "offer": commit_own_offer(files, branch),
                "line": f"Preview: commits {len(files)} file(s). Add --yes after the user's yes."}
    import os
    import tempfile

    for name in files:
        _git(top, "add", "--", name)
    subject = message or f"Record the build walk's own files for {branch}"
    mention = specs_mention(Path(root), top)
    # Only these files go in the commit; the list goes to git in a file, so
    # it never meets the Windows command line limit (1.220.1).
    fd, listed = tempfile.mkstemp(suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(files) + "\n")
        body = ["-m", mention] if mention and mention not in subject else []
        done = _git(top, "commit", "-m", subject, *body, f"--pathspec-from-file={listed}")
    finally:
        try:
            os.unlink(listed)
        except OSError:
            pass
    head = (_git(top, "rev-parse", "--short", "HEAD") or "").strip()
    current = (_git(top, "rev-parse", "--abbrev-ref", "HEAD") or "").strip() or branch
    if done is None:
        return {"ok": False, "committed": False, "files": files,
                "line": "The commit failed. Nothing was committed; the files stay as they are."}
    written = ending_mod_run().written_line([f"commit:{current}"] + [f"file:{name}" for name in files])
    return {"ok": True, "committed": True, "files": files, "sha": head,
            "line": f"Committed the walk's own files ({head}).", "written": written}


def ending_mod_run():
    return _load("crav1-tasks-ready-to-build", "run_ending.py")


def behind_count(code_repo, branch: str, base: str) -> int | None:
    """Commits on origin/<base> that <branch> lacks, in the code repo (1.198.0). None when unknown."""
    if not code_repo or not branch:
        return None
    repo = Path(str(code_repo))
    if not repo.is_dir():
        return None
    head = branch if _git(repo, "rev-parse", "--verify", "-q", branch) else f"origin/{branch}"
    for ref in (f"origin/{base}", base):
        if _git(repo, "rev-parse", "--verify", "-q", ref):
            out = _git(repo, "rev-list", "--count", f"{head}..{ref}")
            if out is not None and out.strip().isdigit():
                return int(out.strip())
    return None


def state_from_files(root: Path, branch: str, waiting: str | None = None, who: str | None = None, pr=None,
                     code_repo=None) -> dict:
    """The next JSON, derived from build-progress, tasks.md and git status."""
    root = Path(root)
    path = progress_path(root, branch)
    info = read_progress(path.read_text(encoding="utf-8")) if path.is_file() else {"owner": "self", "steps": [], "task_ids": [], "pr": None}
    titles = task_titles(root)
    ids = info.get("task_ids") or [tid for tid, t in titles.items() if t.get("branch") == branch and not t.get("done")]
    tasks = [{"id": tid, "title": (titles.get(tid) or {}).get("title") or ""} for tid in ids]
    state = {
        "phase": phase_from_progress(info),
        "owner": info.get("owner") or "self",
        "branch": branch,
        "tasks": tasks,
        "root": str(root),
        "slug": root.name,
        "progress_file": path.is_file(),
    }
    if info.get("cut_from"):
        state["base"] = info["cut_from"]
    if pr or info.get("pr"):
        state["pr"] = int(pr or info["pr"])
    if state["phase"] in ("merge-base", "merge-pr") and state["owner"] != "other":
        # 1.220.0 (F1): a recorded merge-base step is not a reason to merge.
        # The merge is next only when every branch task is built and a pull
        # request exists; else the next unbuilt task, or the pull request.
        unbuilt = unbuilt_branch_tasks(root, branch, path.read_text(encoding="utf-8") if path.is_file() else "")
        if unbuilt:
            state["phase"] = "build"
            state["tasks"] = [{"id": unbuilt[0], "title": (titles.get(unbuilt[0]) or {}).get("title") or ""}]
            state["unbuilt"] = unbuilt
        elif not state.get("pr"):
            state["phase"] = "open-pr"
    if state["phase"] == "merge-base":
        behind = behind_count(code_repo or info.get("code_repo"), branch, state.get("base") or DEFAULT_BASE)
        if behind == 0:
            # 1.198.0: a real check; not behind skips the merge-in.
            state["phase"] = "merge-pr"
        elif behind:
            state["behind_count"] = behind
    if state["phase"] == "open-pr" and state["owner"] != "other":
        # 1.221.0: a branch behind its base merges the base in before the pull
        # request opens, so the pull request's diff does not move after it
        # opens. Only a real behind check moves the step; unknown stays.
        behind = behind_count(code_repo or info.get("code_repo"), branch, state.get("base") or DEFAULT_BASE)
        if behind:
            state["phase"] = "merge-base"
            state["behind_count"] = behind
            state["before_pr"] = True
    if state["phase"] == "tick":
        # 1.212.0: never offer a tick tick_only.py refuses. A merged task whose
        # verify checks are still open waits for them, in Waiting only.
        holds = tick_holds(root, state["tasks"])
        if holds:
            state["verify_waits"] = [dict(found, task=token) for token, found in holds.items()]
            left = [task for task in state["tasks"] if _task_token(normalize_task(task)["id"]) not in holds]
            if left:
                state["tasks"] = left
            else:
                state["phase"] = "wait-verify"
    if state["phase"] == "next-task" and state["tasks"]:
        # 1.221.0: the lead calls a task done only when tasks.md ticks it. A
        # merged task still tick-pending (a deploy-time check not run yet)
        # is named as waiting; one the tick would take sends the walk back
        # to the tick.
        def _ticked(task) -> bool:
            return bool((titles.get(_task_token(normalize_task(task)["id"])) or {}).get("done"))

        pending = [task for task in state["tasks"] if not _ticked(task)]
        if pending:
            holds = tick_holds(root, pending)
            tickable = [task for task in pending if _task_token(normalize_task(task)["id"]) not in holds]
            if tickable:
                state["phase"] = "tick"
                state["tasks"] = tickable
            else:
                state["tasks"] = [task for task in state["tasks"] if _ticked(task)]
            if holds:
                state["verify_waits"] = [dict(found, task=token) for token, found in holds.items()]
    if waiting:
        state["waiting"] = waiting
    if not who and state["owner"] == "other" and info.get("author"):
        # 1.186.0: the Waiting line names who merges.
        who = state_mod().clean_name(info["author"]) or None
    if who:
        state["who"] = who
    started = _started_task(info)
    if started and state["phase"] not in ("wait-merge", "tick", "next-task"):
        # 1.186.0: after `start T8`, the steps that follow are T8's.
        state["tasks"] = [{"id": started, "title": (titles.get(started) or {}).get("title") or ""}]
    line = uncommitted_line(root)
    if line:
        state["uncommitted"] = line
    return state


def unbuilt_branch_tasks(root: Path, branch: str, text: str) -> list[str]:
    """Open tasks on this branch with no done build step yet (1.220.0, F1).

    A task is on the branch when tasks.md names the branch on its line or the
    progress file lists it. Ticked tasks and tasks with a done `build T#`
    step (or a `- Built: T#` row) are built.
    """
    titles = task_titles(root)
    shared = map_mod().task_state.progress_tasks(text or "")
    built = set(shared.get("built") or [])
    if re.search(r"^- Step:\s*build\s*\n(?:[ \t]+.*\n)*?[ \t]+Result:\s*(?:done|merged)\b", text or "", re.M | re.I):
        # An older plain `build` step that is done built the header's tasks.
        built.update(shared.get("listed") or [])
    on_branch = list(shared.get("all") or [])
    for tid, task in titles.items():
        if task.get("branch") == branch and tid not in on_branch:
            on_branch.append(tid)
    out = []
    for tid in on_branch:
        task = titles.get(tid) or {}
        if task.get("done") or tid in built:
            continue
        out.append(tid)
    return sorted(out, key=lambda t: int(t[1:]))


def _started_task(info: dict) -> str | None:
    """The T# of the last `start T#` step, when one is recorded (1.186.0)."""
    for step in reversed(info.get("steps") or []):
        match = re.match(r"^start\s+t(\d+)$", step.get("step") or "", re.I)
        if match:
            return f"T{int(match.group(1))}"
    return None


def git_user(root: Path) -> str | None:
    """`git config user.name` in the specs repo, or None."""
    out = _git(Path(root), "config", "user.name")
    return out.strip() if out and out.strip() else None


def start_state(root: Path, branch: str, start: dict, waiting: str | None = None, who: str | None = None, pr=None) -> dict:
    """The next JSON for an open task that starts as new work (1.186.0).

    The branch may be waiting for its pull request's merge for tasks already
    pushed; that wait does not hold a task that is not built yet.
    """
    state = state_from_files(root, branch, waiting, who, pr)
    state["phase"] = "build"
    state["tasks"] = [{"id": start["task"], "title": start.get("title") or ""}]
    state["start"] = start
    return state


def start_fields(start: dict, slug: str, branch: str, user: str | None, state: dict) -> dict:
    """What the walk does before the build: claim, header, the take-in yes (1.186.0)."""
    task = start["task"]
    command = (f"build_walk.py progress start-task --root docs/specs/{slug} --branch {branch} "
               f"--task {task} --user \"{user or '<name>'}\" --yes")
    out = {
        "task": task,
        "branch": branch,
        "claim_needed": bool(start.get("claim_needed")),
        "header_needed": bool(start.get("header_needed")),
        "take_in": start.get("take_in"),
        "command": command,
    }
    base = start.get("take_in")
    if base and state.get("owner") == "other":
        pr = state.get("pr")
        named = f"PR {pr}" if pr else "the pull request"
        who = state.get("who") or "the owner"
        out["card"] = {
            "question": f"{task} takes {base} into {branch}, {who}'s {named}. Take it in now?",
            "options": [
                {"word": "take-in", "label": f"Take {base} into the branch (Recommended)",
                 "text": (f"git fetch, then git merge --no-ff origin/{base} on {branch}; resolve the conflicts, "
                          f"run the whole suite and the linter, commit, push after your yes, and comment once on {named}. "
                          f"{who} merges {named}.")},
                {"word": "stop", "label": "Stop", "text": "Change nothing and end the walk here."},
            ],
        }
    return out


def cannot_start(start: dict, slug: str) -> dict:
    """A named task that cannot start: a card and a Run next (1.186.0)."""
    task = start["task"]
    phase = start.get("phase")
    reason = (start.get("reason") or "").rstrip(".")
    lead = f"{task} cannot start yet. {start['reason']}"
    if phase == "held" and re.search(r"\bwaits for PR \d+ to merge\b", reason, re.I):
        title = " ".join(str(start.get("title") or "").split())
        named = f"{task} {title}".strip() if title else task
        waiting = f"{named} — {reason}"
        lead = f"{task} {reason}."
    elif phase == "held":
        deps = start.get("waits_on") or []
        joined = ", ".join(deps[:-1]) + " and " + deps[-1] if len(deps) > 1 else (deps[0] if deps else "its dependencies")
        waiting = f"Waiting: {joined} to be done before {task} can start."
    elif phase == "claimed":
        waiting = f"Waiting: {start.get('claimed_by') or 'someone else'} to finish {task}. {start['reason']}"
    else:
        waiting = f"Waiting: {start['reason']}"
    ending = ("Run next:\n\nCheck what can start now:\n"
              f"`/crav1-tasks-ready-to-build {slug}`\n\n{waiting}")
    return {
        "mode": "walk",
        "phase": "cannot-start",
        "lead": lead,
        "next": [f"Run /crav1-tasks-ready-to-build {slug}, because {task} cannot start yet."],
        "ending": ending,
        "count": 1,
        "suppressed": ["/crav1-open-pr", "/crav1-merge-pr"],
        "allowed": allowed_actions(start.get("owner")),
        "command": "/crav1-tasks-ready-to-build",
        "walk_start": start,
        "card": {
            "question": f"{task} cannot start yet: {start['reason']} What now?",
            "options": [
                {"word": "check-ready", "label": "Check what can start (Recommended)",
                 "text": f"Run the ready check for {slug}. Nothing is written."},
                {"word": "stop", "label": "Stop", "text": "Change nothing and end the walk here."},
            ],
        },
    }


def _now_stamp() -> str:
    import datetime

    return datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()


def file_stamps(root: Path) -> dict:
    """Normalized hashes of spec, plan, tasks and verify, as each step records."""
    out = {}
    for label, name, kind in (
        ("Spec version", "spec.md", "spec"),
        ("Plan version", "plan.md", "plan"),
        ("Tasks version", "tasks.md", "tasks"),
        ("Verify version", "verify.md", "verify"),
    ):
        path = Path(root) / name
        if path.is_file():
            out[label] = text_hash(kind, path.read_text(encoding="utf-8"))
        else:
            out[label] = "missing"
    return out


def progress_init(root: Path, branch: str, owner: str = "self", tasks: list | None = None, cut_from: str = DEFAULT_BASE, merges: list | None = None) -> str:
    titles = task_titles(root)
    rows = [{"id": tid, "title": (titles.get(tid) or {}).get("title") or ""} for tid in (tasks or [])]
    slice_label = f"docs/specs/{Path(root).name}/"
    text = render_progress(slice_label, branch, owner, rows, cut_from or DEFAULT_BASE, merges or [], [])
    return with_specs_start(text, Path(root))


def with_specs_start(text: str, root: Path) -> str:
    """The header with `Specs start: <sha>`, the specs repo commit the walk began at (1.222.0).

    The ending's Written: line compares it with HEAD and the upstream, so
    the model passes no --written flag for a commit or a push.
    """
    if re.search(r"(?m)^Specs start:", text or ""):
        return text
    sha = (_git(Path(root), "rev-parse", "--short=12", "HEAD") or "").strip()
    if not sha:
        return text
    head, sep, rest = (text or "").partition("\n- Step:")
    head = head.rstrip("\n") + f"\nSpecs start: {sha}\n"
    return head + (sep + rest if sep else "")


def progress_record(text: str, root: Path, step: str, result: str, when: str | None = None,
                    stamps: dict | None = None) -> str:
    entry = {"step": step, "when": when or _now_stamp(), "result": result, "content_stamp": True}
    entry.update(stamps or file_stamps(root))
    lines = [f"- Step: {entry['step']}", f"  Done: {entry['when']}", f"  Result: {entry['result']}"]
    for label in ("Spec version", "Plan version", "Tasks version", "Verify version"):
        lines.append(f"  {label}: {entry[label]}")
    lines.append("  Content stamp: normalized")
    return (text or "").rstrip() + "\n\n" + "\n".join(lines) + "\n"


# 1.222.0: the steps a no-code (guided or manual) task never runs, recorded
# as nothing-to-do with its tick so `next` does not offer it again.
NO_CODE_STEPS = ("build", "verify", "commit", "open-pr", "merge-base", "merge-pr")


def _step_done(text: str, name: str, task: str) -> bool:
    for match in _STEP_BLOCK.finditer(text or ""):
        step = match.group("step").strip().lower()
        if step_base(step) != name:
            continue
        named = {f"T{int(n)}" for n in re.findall(r"\bt(\d+)\b", step)}
        if named and task not in named:
            continue
        result = re.search(r"^  Result:\s*(.*)$", match.group("body") or "", re.M)
        if result and result.group(1).strip().lower().startswith(DONE_RESULTS):
            return True
    return False


def tick_steps(root: Path, branch: str, task: str, no_code: bool = False, when: str | None = None) -> tuple[Path, str | None]:
    """The branch's walk record with `task`'s tick step added (1.222.0).

    Returns (path, new text), or (path, None) when the tick step is already
    there. A no-code task also gets each step it never ran (build, verify,
    commit, open-pr, merge-base, merge-pr) as nothing-to-do, in the same
    write. A missing record is started from its header. The caller writes
    it in the same write as the tick.
    """
    task = _task_token(normalize_task(task)["id"])
    path = progress_path(Path(root), branch)
    text = path.read_text(encoding="utf-8") if path.is_file() else progress_init(Path(root), branch, tasks=[task])
    if _step_done(text, "tick", task):
        return path, None
    text = add_header_tasks(text, Path(root), [task])
    when = when or _now_stamp()
    stamps = file_stamps(Path(root))
    if no_code:
        for name in NO_CODE_STEPS:
            if _step_done(text, name, task):
                continue
            result = "done (checks passed)" if name == "verify" else "nothing-to-do (no code for this task)"
            text = progress_record(text, Path(root), f"{name} {task}", result, when, stamps)
    text = progress_record(text, Path(root), f"tick {task}", "done", when, stamps)
    return path, text


def progress_start_task(root: Path, branch: str, task: str | None, user: str | None, yes: bool) -> int:
    """Claim an open task and add it to the branch's progress file (1.186.0).

    One call after the start yes: the `In progress:` line in claims.md, the
    task on the header's Tasks: line, and a `start T#` step. Idempotent: a
    second call writes nothing new.
    """
    if not task:
        return _bad("task", "start-task needs --task <T#>")
    user = user or git_user(root)
    if not user:
        return _bad("user", "start-task needs --user <name> (git config user.name is not set)")
    found = state_mod().walk_start(root, task, user)
    token = found["task"]
    path = progress_path(root, branch)
    already = path.is_file() and re.search(rf"^- Step: start {token}\s*$", path.read_text(encoding="utf-8"), re.M)
    if not found.get("startable") and not already:
        return _emit({"ok": False, "code": found.get("phase"), "line": found.get("reason"), "walk_start": found}, 2)
    if found.get("branch") and found["branch"] != branch:
        return _bad("branch", f"{token} is on {found['branch']}, not {branch}")
    if not yes:
        return _emit({"ok": True, "wrote": False, "line": f"Preview only. Add --yes after the user's yes to claim {token} and add it to {path.name}."})
    claim = claims_mod().add_claim(root, branch, [token], user)
    if not claim.get("ok"):
        return _emit({"ok": False, "code": claim.get("code"), "line": claim.get("line"), "claim": claim}, 2)
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        # Tasks an older kit named only in a build step come first, in order.
        text = add_header_tasks(text, root, _shared_progress_tasks(text))
        text = add_header_tasks(text, root, [token])
    else:
        text = progress_init(root, branch, found.get("owner") or "self", [token])
    if not already:
        base = found.get("take_in")
        result = f"started ({'take-in: ' + base if base else 'new task on this branch'})"
        text = progress_record(text, root, f"start {token}", result)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return _emit({"ok": True, "wrote": True, "path": str(path), "task": token, "take_in": found.get("take_in"),
                  "claim": claim.get("line") or claim.get("claim"),
                  "line": f"Claimed {token} and added it to {path.name}."})


def progress_record_merge(root: Path, branch: str, pr, sha: str | None, date: str | None, yes: bool) -> int:
    """Record a merge done outside the walk, after the card's yes (1.212.0).

    The same merge-pr result the ready check's host check writes
    (walk_progress.record_pr_merged). Without --yes it writes nothing.
    """
    number = str(pr or "").lstrip("#")
    if not number.isdigit():
        return _bad("pr", "record-merge needs --pr <n>")
    path = progress_path(root, branch)
    if not path.is_file():
        return _bad("file", "No build progress file yet. Run progress init first.")
    if not yes:
        return _emit({"ok": True, "wrote": False, "path": str(path),
                      "line": f"Preview only. Add --yes after the user's yes to record PR {number}'s merge."})
    marks: dict = {}
    wrote = walk_mod().record_pr_merged(root, int(number), sha, date, branch, marks=marks)
    # 1.225.0: the same step writes `(PR n, merged)` on the Match line and the branch's task lines.
    marks_line = walk_mod().merge_marks_line(root.name, int(number), branch, marks)
    if wrote is None:
        line = f"PR {number}'s merge is already recorded in {path.name}."
        return _emit({"ok": True, "wrote": bool(marks.get("written")), "path": str(path), "marks": marks,
                      "line": line + ("\n" + marks_line if marks_line else "")})
    return _emit({"ok": True, "wrote": True, "path": str(wrote), "marks": marks,
                  "line": f"Recorded PR {number}'s merge in {Path(wrote).name}." + ("\n" + marks_line if marks_line else "")})


def walk_specs_for(specs_repo: Path, branch: str) -> list[Path]:
    """Spec folders whose walk has a progress file for this branch (1.221.0)."""
    folder = Path(specs_repo) / "docs" / "specs"
    if not folder.is_dir():
        return []
    out = []
    for spec in sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith("_")):
        try:
            if progress_path(spec, branch).is_file():
                out.append(spec)
        except ValueError:
            continue
    return out


def merge_pr_record(specs_repo: Path, branch: str, pr, sha: str | None = None, date: str | None = None,
                    yes: bool = False) -> dict:
    """Record a /crav1-merge-pr merge in the walk itself (1.221.0).

    The safety net for a merge made outside the walk: after a confirmed
    merge, merge-pr runs this, so the walk needs no separate record step.
    The same merge-pr result as `progress record-merge`, in every spec whose
    walk has a progress file for the merged branch. The merge's yes covers
    it; without --yes nothing is written. A walk that already recorded the
    merge is left as it is.
    1.225.0: the same step writes `(PR n, merged)` on the spec's Match
    `Branch:` line and on that branch's task lines (never the Branches
    paragraph), uncommitted; `line` names those files.
    """
    number = str(pr or "").lstrip("#")
    if not number.isdigit():
        return {"ok": False, "code": "pr", "line": "merge-pr-record needs --pr <n>"}
    specs = walk_specs_for(Path(specs_repo), branch)
    out: dict = {"ok": True, "wrote": False, "recorded": [], "already": [], "run_next": [], "marked": [],
                 "marks_lines": []}
    if not specs:
        out["line"] = None
        return out
    if not yes:
        names = ", ".join(spec.name for spec in specs)
        out["line"] = f"Preview only. Add --yes after the merge's yes to record pull request {number}'s merge in the walk ({names})."
        return out
    for spec in specs:
        marks: dict = {}
        wrote = walk_mod().record_pr_merged(spec, int(number), sha, date, branch, marks=marks)
        # 1.225.0: the merge marks, written from the record itself (no git evidence needed).
        out["marked"].extend(f"docs/specs/{spec.name}/{name}" for name in marks.get("written") or [])
        marks_line = walk_mod().merge_marks_line(spec.name, int(number), branch, marks)
        if marks_line:
            out["marks_lines"].append(marks_line)
        rel = f"docs/specs/{spec.name}/build-progress/{progress_path(spec, branch).name}"
        if wrote is None:
            out["already"].append(rel)
            continue
        out["recorded"].append(rel)
        try:
            slug = walk_mod().command_slug(spec)
        except Exception:  # noqa: BLE001 - the slug is words only
            slug = spec.name
        command = f"/crav1-build-walk {slug} {branch}" if slug else f"/crav1-build-walk {branch}"
        out["run_next"].append(f"Tick the verified tasks on {branch}:\n`{command}`")
    out["wrote"] = bool(out["recorded"] or out["marked"])
    if out["recorded"]:
        out["line"] = (f"Walk: recorded the merge of pull request {number} in "
                       + ", ".join(f"`{rel}`" for rel in out["recorded"]) + ".")
    else:
        out["line"] = f"Walk: the merge of pull request {number} was already recorded."
    if out["marks_lines"]:
        out["line"] += "\n" + "\n".join(out["marks_lines"])
    return out


def cmd_merge_pr_record(args: argparse.Namespace) -> int:
    out = merge_pr_record(Path(args.specs_repo), args.branch, args.pr, args.sha, args.date, args.yes)
    return _emit(out, 0 if out.get("ok") else 2)


def cmd_progress(args: argparse.Namespace) -> int:
    root = Path(args.root)
    if not root.is_dir():
        return _bad("root", f"no spec folder {root}")
    try:
        path = progress_path(root, args.branch)
    except ValueError as exc:
        return _bad("branch", str(exc))
    if args.action == "start-task":
        return progress_start_task(root, args.branch, args.task, args.user, args.yes)
    if args.action == "record-merge":
        return progress_record_merge(root, args.branch, args.pr, getattr(args, "sha", None),
                                     getattr(args, "date", None), args.yes)
    if args.action == "init":
        if path.is_file():
            return _emit({"ok": True, "wrote": False, "path": str(path), "line": "The build progress file already exists. Nothing was rewritten."})
        ids = [_task_token(normalize_task(t)["id"]) for t in re.split(r"[,\s]+", args.tasks or "") if t]
        text = progress_init(root, args.branch, args.owner, ids, args.cut_from)
    else:
        # 1.198.0: several steps in one call, `--step build,verify,commit`, each with the same result.
        steps = [part.strip() for part in (args.step or "").split(",") if part.strip()]
        for one in steps or [""]:
            if not one or (one not in STEP_NAMES and build_step_tasks(one) is None):
                return _bad("step", f"--step must be one of: {', '.join(sorted(STEP_NAMES))}, or build <task> such as build T47")
        if not args.result:
            return _bad("result", "--result is required for record")
        if not path.is_file():
            return _bad("file", "No build progress file yet. Run progress init first.")
        result_text = args.result
        if getattr(args, "pr", None):
            # 1.198.0: `--pr 85` records the pull request so `next` reads it.
            number = str(args.pr).lstrip("#")
            if not re.search(rf"\bPR\s*#?{re.escape(number)}\b", result_text, re.I):
                result_text = f"{result_text} (PR {number})"
        before = path.read_text(encoding="utf-8")
        for one in steps:
            named = build_step_tasks(one)
            if named:
                # 1.182.0: a build for a task the header does not list adds it.
                before = add_header_tasks(before, root, named)
            # 1.184.0: a task an older kit's plain build step names only in its
            # result is added to the header the next time the file is written.
            before = add_header_tasks(before, root, _shared_progress_tasks(before))
            before = progress_record(before, root, one, result_text)
        text = before
    wrote = False
    if args.yes:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        wrote = True
    if wrote and args.action == "record":
        # 1.198.0: after a write, only the line; the file is not echoed.
        steps = ", ".join(part.strip() for part in args.step.split(",") if part.strip())
        return _emit({"ok": True, "wrote": True, "path": str(path),
                      "line": f"Recorded {steps} in the build progress file."})
    return _emit({"ok": True, "wrote": wrote, "path": str(path), "text": text,
                  "line": "Wrote the build progress file." if wrote else "Preview only. Add --yes after the user's yes to write it."})


def _load_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_json(path: str):
    try:
        return _load_json(path)
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError("json", f"cannot read next json: {exc}") from exc


def prepare_state(state: dict) -> dict:
    """Normalize the next --json object. tasks may be T# strings or objects."""
    if not isinstance(state, dict):
        raise InputError("json", "next --json must be an object")
    state = dict(state)
    if "tasks" in state:
        state["tasks"] = normalize_tasks(state.get("tasks"))
    if "next_tasks" in state:
        state["next_tasks"] = normalize_tasks(state.get("next_tasks"))
    if "branches" in state:
        state["branches"] = normalize_branches(state.get("branches"), "branches")
    if "ready_branches" in state:
        state["ready_branches"] = normalize_branches(state.get("ready_branches"), "ready_branches")
    return state


def _bad(code: str, line: str, status: int = 2) -> int:
    return _emit({"ok": False, "code": code, "line": line}, status)


def recommended_branch_for(root: Path, task) -> str | None:
    """The branch build_map --recommend names from the task line or the map (1.198.0), so a
    task whose branch is written in its sentence starts as printed."""
    try:
        text, code = map_mod().run_dir(str(root), recommend=str(task))
    except Exception:  # noqa: BLE001 - no recommendation, the caller asks for --branch
        return None
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if code != 0 or len(lines) < 2 or lines[1] not in ("source: task line", "source: build map"):
        return None
    return lines[0]


# 1.212.0: a pull request merged outside the walk. Tests may set HOST_LOOKUP
# to a callable (root, pr) -> {"state": {...}}; the default is the ready
# check's read-only host lookup (gh or az), off with CRAV1_NO_HOST_LOOKUP.
HOST_LOOKUP = None
BEFORE_MERGE = {"open-pr", "merge-base", "merge-pr", "comment", "wait-merge"}


def host_pr_state(root, pr) -> dict | None:
    """PR <n>'s state on its own host, read-only, or None when unread (1.212.0)."""
    lookup = HOST_LOOKUP
    try:
        if lookup is None:
            lookup = walk_mod().host_pr_lookup
        return (lookup(Path(root), int(pr)) or {}).get("state")
    except Exception:  # noqa: BLE001 - an unread host leaves the walk as it was
        return None


def merged_outside(root: Path, state: dict) -> dict | None:
    """The record-the-merge offer when the host says the PR merged (1.212.0).

    Only when the branch's progress file ends before merge-pr and names a
    pull request. One yes card; the yes runs `progress record-merge`.
    """
    pr = state.get("pr")
    if not state.get("progress_file") or not pr or state.get("phase") not in BEFORE_MERGE:
        return None
    found = host_pr_state(root, pr)
    if not found or found.get("state") != "merged":
        return None
    branch = state.get("branch") or ""
    slug = Path(root).name
    command = (f"build_walk.py progress record-merge --root docs/specs/{slug} --branch {branch} --pr {int(pr)}"
               + (f" --sha {found['sha']}" if found.get("sha") else "")
               + (f" --date {found['date']}" if found.get("date") else "") + " --yes")
    name = progress_path(Path(root), branch).name
    return {
        "pr": int(pr),
        "sha": found.get("sha"),
        "date": found.get("date"),
        "command": command,
        "card": {
            "question": (f"PR {int(pr)} is merged on the host, but {name} stops before merge-pr. "
                         "Record the merge now?"),
            "options": [
                {"word": "record-merge", "label": "Record the merge (Recommended)",
                 "text": (f"Add a merge-pr result for PR {int(pr)} to {name}, so the walk goes on to the tick. "
                          "Nothing is pushed or merged on the host.")},
                {"word": "stop", "label": "Stop", "text": "Change nothing and end the walk here."},
            ],
        },
    }


def apply_merged_outside(result: dict, offer: dict, state: dict, slug: str | None) -> dict:
    """The walk's reply when the merge happened outside it (1.212.0)."""
    branch = state.get("branch") or ""
    pr = offer["pr"]
    invoked = f"/crav1-build-walk {slug} {branch}" if slug else f"/crav1-build-walk {branch}"
    result.update({
        "phase": "record-merge",
        "lead": f"PR {pr} is merged on the host; the build progress file for {branch} stops before merge-pr.",
        "card": offer["card"],
        "record_merge": {key: offer[key] for key in ("pr", "sha", "date", "command")},
        "suppressed": ["/crav1-open-pr", "/crav1-merge-pr"],
        "command": invoked,
    })
    entry = {"run": f"Record the merge of PR {pr}, done outside the walk:\n`{invoked}`"}
    result["next"] = [_one(invoked, f"PR {pr} merged outside the walk and its merge is not recorded")]
    result["ending"] = _compose_ending([entry], None, state.get("uncommitted"), state.get("catch_up"))
    result["count"] = 1
    return result


def _pr_common():
    return _load("crav1-open-pr", "pr_common.py")


def cmd_next(args: argparse.Namespace) -> int:
    """`next`, inside one host scope: one host wait at most, then the recorded state (1.222.0)."""
    try:
        _pr_common().host_run_begin()
    except Exception:  # noqa: BLE001 - the walk goes on without the scope
        pass
    try:
        if getattr(args, "tasks", None) or getattr(args, "all", False):
            return cmd_next_many(args)
        return _cmd_next(args)
    finally:
        try:
            _pr_common().host_run_end()
        except Exception:  # noqa: BLE001
            pass


def host_fallback_line() -> str:
    try:
        return _pr_common().host_fallback_line()
    except Exception:  # noqa: BLE001
        return ""


def cmd_next_many(args: argparse.Namespace) -> int:
    """`next --tasks T18,T33` or `--all`: one answer per task from one readiness pass (1.222.0)."""
    if not args.root or not Path(args.root).is_dir():
        return _bad("root", f"no spec folder {args.root}")
    root = Path(args.root)
    user = getattr(args, "user", None) or git_user(root)
    starts = state_mod().walk_starts(root, user)
    if getattr(args, "all", False):
        wanted = [tid for tid, item in starts.items() if item.get("phase") != "done"]
    else:
        wanted = []
        for raw in re.split(r"[,\s]+", str(args.tasks or "")):
            digits = re.sub(r"[^0-9]", "", raw)
            if digits and f"T{int(digits)}" not in wanted:
                wanted.append(f"T{int(digits)}")
    slug = root.name
    answers = []
    for tid in wanted:
        item = starts.get(tid)
        if item is None:
            answers.append({"task": tid, "phase": "unknown", "startable": False, "reason": f"{tid} is not in tasks.md."})
            continue
        row = {"task": tid, "phase": item.get("phase"), "startable": bool(item.get("startable")),
               "branch": item.get("branch"), "reason": item.get("reason")}
        if item.get("startable"):
            row["command"] = f"/crav1-build-walk {slug} {tid}"
        answers.append(row)
    lines = [f"{row['task']}: {row['phase']}" + (f" on {row['branch']}" if row.get("startable") and row.get("branch") else "")
             + (f", {row['reason']}" if not row.get("startable") and row.get("reason") else "") for row in answers]
    out = {"ok": True, "tasks": answers, "lines": lines,
           "readiness_passes": state_mod().STARTS_PASSES[0]}
    fallback = host_fallback_line()
    if fallback:
        out["host_fallback"] = fallback
        out["lines"].append(fallback)
    return _emit(out)


def _cmd_next(args: argparse.Namespace) -> int:
    try:
        if args.json:
            raw = _read_json(args.json)
        elif args.root and (args.branch or getattr(args, "task", None)):
            root = Path(args.root)
            if not root.is_dir():
                return _bad("root", f"no spec folder {args.root}")
            user = getattr(args, "user", None) or git_user(root)
            start = None
            if getattr(args, "task", None):
                # 1.186.0: a named task decides the start, not the branch's
                # last step. The ready check asks the same walk_start.
                found = state_mod().walk_start(root, args.task, user)
                if not found.get("startable") and found.get("phase") not in ("wait-merge", "done"):
                    result = cannot_start(found, root.name)
                    result["ok"] = True
                    return _emit(result)
                branch = args.branch or found.get("branch") or recommended_branch_for(root, found.get("task") or args.task)
                if not branch:
                    return _bad("branch", f"{found['task']} names no branch in tasks.md; pass --branch")
                if found.get("startable"):
                    start = found
            else:
                branch = args.branch
            raw = state_from_files(root, branch, args.waiting, args.who, args.pr, getattr(args, "code_repo", None))
            if start is None and raw.get("phase") == "wait-merge":
                # 1.186.0: wait-merge only once every task on the branch is
                # pushed. An open task on it starts as new work.
                starts = state_mod().walk_starts(root, user)
                ready = [item for item in starts.values() if item.get("branch") == branch and item.get("startable")]
                if ready:
                    start = ready[0]
            if start is not None:
                raw = start_state(root, branch, start, args.waiting, args.who, args.pr)
        else:
            return _bad("input", "next needs --json <file>, or --root <spec folder> and --branch <branch> or --task <T#>")
        state = prepare_state(raw)
        if args.root and "kit_update" not in state:
            state["kit_update"] = kit_update_for(args.root)
        if not state.get("phase") and state.get("mode") != "grouping":
            state["phase"] = current_phase(state)
        result = next_for(state)
        start = raw.get("start") if isinstance(raw, dict) else None
        if not args.json and not start:
            offer = merged_outside(Path(args.root), state)
            if offer:
                result = apply_merged_outside(result, offer, state, _slug_for(state))
        if start:
            slug = Path(args.root).name
            fields = start_fields(start, slug, raw.get("branch") or "", user, state)
            result["start"] = fields
            if fields.get("take_in"):
                result["allowed"]["take_in_base"] = True
            if fields.get("card"):
                result["card"] = fields.pop("card")
            waits = [t for t in (state_from_files(Path(args.root), raw.get("branch") or "").get("tasks") or [])
                     if _task_token(normalize_task(t)["id"]) != start["task"]]
            ids = [_task_token(normalize_task(t)["id"]) for t in waits]
            what = f"take {fields['take_in']} into {raw.get('branch')}" if fields.get("take_in") else f"build it on {raw.get('branch')}"
            lead = f"{start['task']} starts as new work: {what}"
            if ids and raw.get("owner") == "other":
                pr = raw.get("pr")
                lead += "; " + (", ".join(ids[:-1]) + " and " + ids[-1] if len(ids) > 1 else ids[0])
                lead += f" wait for {'PR ' + str(pr) if pr else 'the pull request'}'s merge"
            result["lead"] = lead + "."
        if args.root and not args.json and state.get("branch"):
            # 1.221.0: the ending offers to commit its own files on one yes.
            files = own_files(Path(args.root), state.get("pr"))
            if files:
                result["commit_own"] = commit_own_offer(files, state["branch"])
        written = getattr(args, "written", None)
        if args.root and not args.json and state.get("branch"):
            # 1.222.0: commits, pushes and files come from git against the
            # walk's start commit; --written keeps only what git cannot see.
            record = progress_path(Path(args.root), state["branch"])
            since = ending_mod_run().specs_start(record.read_text(encoding="utf-8") if record.is_file() else "")
            written = ending_mod_run().git_written(Path(args.root), since=since, extra=written) or None
        if written:
            # 1.221.0: the ending says what this run wrote and where.
            result["written_line"] = ending_mod_run().written_line(written)
            result["ending"] = result["ending"].rstrip("\n") + "\n\n" + result["written_line"]
            # 1.222.0: a commit only on this machine gets one push reminder.
            reminder = ending_mod_run().push_reminder(written)
            if reminder:
                result["push_reminder"] = reminder
                result["ending"] += "\n" + reminder
        fallback = host_fallback_line()
        if fallback and isinstance(result.get("ending"), str):
            # 1.222.0: a host that did not answer is one line, never a long wait.
            result["host_fallback"] = fallback
            result["ending"] = result["ending"].rstrip("\n") + "\n\n" + fallback
    except InputError as exc:
        return _bad(exc.code, exc.line)
    except (AttributeError, TypeError, ValueError, KeyError) as exc:
        return _bad("input", f"next input is not usable: {exc}")
    result["ok"] = True
    return _emit(result)


def cmd_owner(args: argparse.Namespace) -> int:
    found = detect_other_owner(args.user, args.pr_author, args.commit_author)
    found["ok"] = True
    found["allowed"] = allowed_actions("other" if found["other"] else "self", args.edit_description)
    return _emit(found)


def cmd_comment(args: argparse.Namespace) -> int:
    body = push_comment(args.branch, args.pr, args.summary)
    body["ok"] = True
    return _emit(body)


def cmd_live(args: argparse.Namespace) -> int:
    state = _load_json(args.json)
    result = live_gate(
        state.get("line") or "",
        approval_holding=bool(state.get("approval_holding")),
        approval_asked=bool(state.get("approval_asked")),
        dry_ran=bool(state.get("dry_ran")),
        user_yes=bool(state.get("user_yes")),
        approved=bool(state.get("approved")),
        name=state.get("name"),
        date=state.get("date"),
    )
    result["ok"] = True
    return _emit(result)


def cmd_stack(args: argparse.Namespace) -> int:
    state = _load_json(args.json)
    if "tasks" in state and "spec" not in state:
        result = stack_from_tasks(state.get("tasks") or [], set(state.get("merged") or []), state.get("base") or DEFAULT_BASE)
    else:
        result = stack_from_texts(
            state.get("slug") or "orders",
            state.get("spec") or "",
            state.get("plan") or "",
            state.get("tasks_text") or "",
            default_base=state.get("base") or DEFAULT_BASE,
        )
    result["ok"] = True
    return _emit(result)


def cmd_stamp(args: argparse.Namespace) -> int:
    text = Path(args.tasks).read_text(encoding="utf-8")
    return _emit({"ok": True, "tasks": tasks_hash(text), "content_stamp": "normalized"})


def cmd_resolve(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        return _fail("file", f"no file {path}")
    text = path.read_text(encoding="utf-8")
    kind = classify_conflict(text)
    if kind == "mixed":
        return _emit({
            "ok": False,
            "kind": "mixed",
            "line": "A build-progress conflict touches more than hash lines. Nothing was rewritten.",
        })
    settled = settle_stamps(text)
    wrote = False
    if args.yes and settled is not None and kind == "stamps":
        path.write_text(settled, encoding="utf-8")
        wrote = True
    return _emit({"ok": True, "kind": kind, "wrote": wrote, "line": "Settled stamp-only lines in the build progress file." if wrote else "Nothing to settle."})


def cmd_commit_own(args: argparse.Namespace) -> int:
    out = commit_own(Path(args.root), args.branch, args.yes, args.pr, args.message)
    return _emit(out, 0 if out.get("ok") else 2)


def _bind_vendor(argv):
    """1.201.0: --vendor codex prints $crav1- commands. The default stays /."""
    source = sys.argv[1:] if argv is None else argv
    if "--vendor" not in source and not any(str(item).startswith("--vendor=") for item in source):
        return argv
    path = Path(__file__).resolve().parents[2] / "crav1-update-kit" / "scripts" / "vendor_prefix.py"
    if not path.is_file():
        print("Refused: --vendor needs the vendor table.", file=sys.stderr)
        raise SystemExit(2)
    import importlib.util
    spec = importlib.util.spec_from_file_location("crav1_vendor_prefix", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.install_from_argv(argv)


# ---------- route (1.222.0): which reference files this run needs ----------

REFERENCES = Path(__file__).resolve().parent.parent / "references"
FIRST_STEP = re.compile(r"^First step:\s*(.+)$", re.M)
ROUTE_MANUAL = re.compile(r"\((?:[^)]*\b(?:manual|secret)\b[^)]*|host setup)\)", re.I)
ROUTE_TASK = re.compile(r"^\s*- \[( |x|X)\][ \t]+T(\d+)\b(.*)$")
ROUTE_BRANCH = re.compile(r"\(branch:\s*([^)\s]+)\s*\)", re.I)
ROUTE_CLAIM = re.compile(r"^In progress:\s*([^,]+),(.*),\s*([^,]+?),\s*since\b", re.M)
ROUTE_FIELD_MAX = 240


def first_step_of(name: str) -> str:
    """The one line of a reference that decides its first step."""
    try:
        text = (REFERENCES / name).read_text(encoding="utf-8")
    except OSError:
        return ""
    match = FIRST_STEP.search(text)
    return match.group(1).strip() if match else ""


def _ref_bytes(name: str) -> int:
    try:
        return (REFERENCES / name).stat().st_size
    except OSError:
        return 0


def _route_tasks(root: Path) -> list[dict]:
    out = []
    try:
        text = (root / "tasks.md").read_text(encoding="utf-8")
    except OSError:
        return out
    for line in text.splitlines():
        match = ROUTE_TASK.match(line)
        if match:
            branch = ROUTE_BRANCH.search(line)
            out.append({"id": f"T{int(match.group(2))}", "done": match.group(1) != " ", "line": line,
                        "branch": branch.group(1) if branch else None})
    return out


def route_for(root: Path, branch: str | None = None, task: str | None = None, user: str | None = None) -> dict:
    """Which reference files this run reads now, which later and when, with each file's first step.

    Read-only: the files under the spec folder decide; no host is asked and nothing is written.
    """
    tasks = _route_tasks(root)
    task_id = _task_token(task) if task else None
    row = next((t for t in tasks if t["id"] == task_id), None) if task_id else None
    walk_branch = branch or (row or {}).get("branch")
    now: list[tuple[str, str]] = [("common.md", "the ending rule, Written and own files; every run")]
    later: list[tuple[str, str]] = []
    if branch and not task_id:
        kind = "branch-run"
        now.append(("branch-run.md", f"the invocation names the branch {branch}"))
        later += [("branch-run-tasks.md", "after the start yes, before the first task"),
                  ("branch-run-merge.md", "when every task is built, or the run stops")]
        open_rows = [t for t in tasks if t["branch"] == branch and not t["done"]]
    elif task_id:
        kind = "task"
        now.append(("start-task.md", f"the invocation names {task_id}"))
        later += [("steps.md", "when next names the step to run"),
                  ("yes-cards.md", "before the first card that writes"),
                  ("state.md", "when a step is recorded")]
        open_rows = [row] if row and not row["done"] else []
    else:
        kind = "grouping"
        now.append(("grouping.md", "no branch or task is named"))
        open_rows = []
    progress_text = ""
    if walk_branch:
        try:
            progress_text = progress_path(root, walk_branch).read_text(encoding="utf-8")
        except (OSError, ValueError):
            progress_text = ""
    if progress_text and kind == "task":
        now.append(("progress.md", f"build-progress for {walk_branch} exists: resume reports its step"))
    info = read_progress(progress_text) if progress_text else {}
    me = user or git_user(root)
    other = None
    if info.get("owner") == "other":
        other = info.get("author") or "another person"
    else:
        try:
            claims = (root / "claims.md").read_text(encoding="utf-8")
        except OSError:
            claims = ""
        for match in ROUTE_CLAIM.finditer(claims):
            if walk_branch and match.group(1).strip() == walk_branch and me and not same_person(match.group(3), me):
                other = match.group(3).strip()
    if other:
        now.append(("other-owner.md", f"{walk_branch} is {other}'s: confirm before any switch"))
    else:
        later.append(("other-owner.md", "when the pull request or a commit author is someone else"))
    parked = "\n## Manual" in progress_text and re.search(r"^- Parked: ", progress_text, re.M)
    first_open = open_rows[0] if open_rows else None
    if parked or (first_open and ROUTE_MANUAL.search(first_open["line"])):
        why = "a parked manual task asks Done? first" if parked else f"{first_open['id']} is a manual step"
        now.append(("manual-step.md", why))
    elif any(ROUTE_MANUAL.search(t["line"]) for t in open_rows):
        later.append(("manual-step.md", "when the walk reaches a manual task"))
    if first_open and RUNS_LIVE.search(first_open["line"]):
        now.append(("live.md", f"{first_open['id']} runs live"))
    elif any(RUNS_LIVE.search(t["line"]) for t in open_rows):
        later.append(("live.md", "when the walk reaches a (Runs live) task"))
    later += [("sync.md", "when the fetch is not in step, a walk pull request merged, or the walk ends"),
              ("claims.md", "on release-claim, or a claim question"),
              ("merge-base.md", "at the merge-base step"),
              ("stack.md", "when a task needs code only on an unmerged branch"),
              ("ending.md", "only when an ending needs explaining")]
    seen = {name for name, _ in now}
    later = [(n, w) for n, w in later if n not in seen]
    read_now = [{"file": f"references/{name}", "bytes": _ref_bytes(name), "why": why,
                 "first_step": cut_field(first_step_of(name))} for name, why in now]
    total = sum(item["bytes"] for item in read_now)
    fetch = first_step_of("sync.md").replace("docs/specs/<slug>", root.as_posix())
    return {
        "ok": True, "route": kind, "branch": walk_branch, "task": task_id,
        "first": cut_field(fetch),
        "read_now": read_now, "read_now_bytes": total,
        "later": [{"file": f"references/{name}", "when": when} for name, when in later],
        "line": (f"Read only these {len(read_now)} files now ({round(total / 1024, 1)} KB): "
                 + ", ".join(item["file"] for item in read_now)
                 + ". Every other reference waits for its point in `later`."),
    }


def cut_field(text: str, limit: int = ROUTE_FIELD_MAX) -> str:
    one = " ".join(str(text or "").split())
    return one if len(one) <= limit else one[:limit].rsplit(" ", 1)[0] + "…"


def cmd_route(args: argparse.Namespace) -> int:
    root = Path(args.root)
    if not (root / "tasks.md").is_file():
        return _emit({"ok": False, "code": "root", "line": f"No tasks.md in {root.as_posix()}."}, 2)
    try:
        return _emit(route_for(root, args.branch, args.task, args.user))
    except ValueError as exc:
        return _emit({"ok": False, "code": "input", "line": str(exc)}, 2)


# Output meant for the model is capped (1.222.0). These fields are printed as is, never cut.
UNCUT = {"ending", "lead", "line", "text", "reply", "card", "command", "start", "commit_own", "written"}
CAP_STRING = 1200
CAP_LIST = 25


def cap_payload(payload: dict) -> dict:
    """Cut long strings and lists below the top level of a payload; `more` names what was cut."""
    cut: list[str] = []

    def walk(value, path):
        if isinstance(value, str) and len(value) > CAP_STRING:
            cut.append(path)
            return value[:CAP_STRING].rsplit(" ", 1)[0] + "…"
        if isinstance(value, list):
            items = value[:CAP_LIST]
            if len(value) > CAP_LIST:
                cut.append(path)
            return [walk(item, f"{path}.{i}") for i, item in enumerate(items)]
        if isinstance(value, dict):
            return {k: (v if k in UNCUT else walk(v, f"{path}.{k}" if path else k)) for k, v in value.items()}
        return value

    out = walk(payload, "")
    if cut:
        out["more"] = (f"Cut: {', '.join(cut[:8])}{' and more' if len(cut) > 8 else ''}. "
                       "See one field in full with --get <field>, or everything with --full.")
    return out


def main(argv: list[str] | None = None) -> int:
    argv = _bind_vendor(argv)
    parser = argparse.ArgumentParser(description="Build walk progress and next step")
    sub = parser.add_subparsers(dest="cmd", required=True)

    nxt = sub.add_parser("next")
    nxt.add_argument("--json")
    nxt.add_argument("--root")
    nxt.add_argument("--branch")
    nxt.add_argument("--waiting")
    nxt.add_argument("--who")
    nxt.add_argument("--pr")
    nxt.add_argument("--task", help="A T# to start (1.186.0): an open task starts as new work.")
    nxt.add_argument("--tasks", help="T#s, comma-separated: one answer each from one readiness pass (1.222.0).")
    nxt.add_argument("--all", action="store_true", help="Answer for every open task in one pass (1.222.0).")
    nxt.add_argument("--code-repo", help="The code checkout, for a real behind check before merge-base (1.198.0).")
    nxt.add_argument("--user", help="The current user; default git config user.name.")
    nxt.add_argument("--get", help="Print only this field (dotted path), never the whole JSON (1.218.0).")
    nxt.add_argument("--written", action="append", default=None,
                     help="<kind>:<target> for each place this run wrote; the ending gets the Written: line (1.221.0)")
    nxt.add_argument("--full", action="store_true", help="Print the whole JSON, uncut (1.222.0).")
    nxt.set_defaults(func=cmd_next)

    rte = sub.add_parser("route", help="which reference files this run reads now, and which later (1.222.0)")
    rte.add_argument("--root", required=True, help="The spec folder, docs/specs/<slug>.")
    rte.add_argument("--branch", help="The branch the invocation names.")
    rte.add_argument("--task", help="The T# the invocation names.")
    rte.add_argument("--user", help="The current user; default git config user.name.")
    rte.add_argument("--get", help="Print only this field (dotted path).")
    rte.set_defaults(func=cmd_route)

    prog = sub.add_parser("progress")
    prog.add_argument("action", choices=["init", "record", "start-task", "record-merge"])
    prog.add_argument("--sha", help="The merge commit, for record-merge (1.212.0).")
    prog.add_argument("--date", help="The host's merge date, for record-merge (1.212.0).")
    prog.add_argument("--task")
    prog.add_argument("--user")
    prog.add_argument("--root", required=True)
    prog.add_argument("--branch", required=True)
    prog.add_argument("--owner", default="self", choices=["self", "other"])
    prog.add_argument("--tasks", default="")
    prog.add_argument("--cut-from", default=DEFAULT_BASE)
    prog.add_argument("--step")
    prog.add_argument("--result")
    prog.add_argument("--pr", help="The pull request number for an open-pr record (1.198.0).")
    prog.add_argument("--yes", action="store_true")
    prog.set_defaults(func=cmd_progress)

    own = sub.add_parser("owner")
    own.add_argument("--user", default="")
    own.add_argument("--pr-author", default="")
    own.add_argument("--commit-author", action="append", default=[])
    own.add_argument("--edit-description", action="store_true")
    own.set_defaults(func=cmd_owner)

    comment = sub.add_parser("comment")
    comment.add_argument("--branch", required=True)
    comment.add_argument("--pr", required=True)
    comment.add_argument("--summary", required=True)
    comment.set_defaults(func=cmd_comment)

    live = sub.add_parser("live")
    live.add_argument("--json", required=True)
    live.set_defaults(func=cmd_live)

    stack = sub.add_parser("stack")
    stack.add_argument("--json", required=True)
    stack.set_defaults(func=cmd_stack)

    stamp = sub.add_parser("stamp")
    stamp.add_argument("--tasks", required=True)
    stamp.set_defaults(func=cmd_stamp)

    resolve = sub.add_parser("resolve-stamps")
    resolve.add_argument("--file", required=True)
    resolve.add_argument("--yes", action="store_true")
    resolve.set_defaults(func=cmd_resolve)

    own_commit = sub.add_parser("commit-own", help="commit only the files this walk wrote, after one yes (1.221.0)")
    own_commit.add_argument("--root", required=True)
    own_commit.add_argument("--branch", required=True)
    own_commit.add_argument("--pr")
    own_commit.add_argument("--message")
    own_commit.add_argument("--yes", action="store_true")
    own_commit.set_defaults(func=cmd_commit_own)

    merged = sub.add_parser("merge-pr-record",
                            help="record a /crav1-merge-pr merge in the walk of the merged branch (1.221.0)")
    merged.add_argument("--specs-repo", required=True)
    merged.add_argument("--branch", required=True)
    merged.add_argument("--pr", required=True)
    merged.add_argument("--sha")
    merged.add_argument("--date")
    merged.add_argument("--yes", action="store_true")
    merged.set_defaults(func=cmd_merge_pr_record)

    args = parser.parse_args(argv)
    _GET[0] = getattr(args, "get", None)
    _CAP[0] = args.cmd in ("next", "route") and not getattr(args, "full", False)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
