#!/usr/bin/env python3
"""Specs-repo sync for the build walk and the ready check (1.151.0).

fetch is read-only. A copy that is behind origin stops before a walk or a
ready check reads or writes; Run next is `git pull --no-rebase` (merge,
never rebase). 1.218.0: when the walk or the ready check starts on a spec
folder and the incoming commits touch only other slices' files, it pulls
them itself (`git pull --no-rebase`) and says one line of what came in;
it stops only when they touch this slice. `status --get <field>` prints one
field. No upstream, or a failed fetch, is said once and the command
continues. Ahead continues with a Waiting line to push. Diverged stops.

At the end of a walk, settle lists uncommitted files the walk wrote, and
leaves files it did not write uncommitted. A yes then pushes. If the branch
is behind, origin is merged in first (never rebased). A conflict stops and
names the files. After a successful push the ending says the specs repo is
in step with origin. An unpushed branch is a Waiting line.

Before the build step, `code-behind --repo <code repo>` checks whether the
code branch is behind origin (1.182.0). It never moves the branch itself:
behind gives a choice card, `fast-forward` or `stop`, and only
`code-behind --yes` fast-forwards (`git merge --ff-only`), after that yes.

Usage: repo_sync.py <fetch|status|settle|merge-upstream|commit|push|code-behind> [options]
The interpreter is crav1-docs/reference/running-scripts.md. The kit wrapper
is scripts/repo-sync.py. This script does not force-push and never rebases.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()


_GET: str | None = None  # --get <field> for every subcommand (1.220.0)


def emit(payload: dict, status: int = 0) -> int:
    if _GET:
        return emit_field(payload, _GET, status)
    _utf8_stdout()
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))
    sys.stdout.write("\n")
    return status


def fail(code: str, line: str, status: int = 2, **extra) -> int:
    payload = {"ok": False, "code": code, "line": line}
    payload.update(extra)
    return emit(payload, status)


def git(repo: Path, *args: str, check: bool = False, timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
        timeout=timeout,
    )


def find_repo(start: Path) -> Path | None:
    current = Path(start).resolve()
    if current.is_file():
        current = current.parent
    for folder in (current, *current.parents):
        if (folder / ".git").exists():
            return folder
    return None


def _rel(repo: Path, path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def porcelain(repo: Path) -> list[dict]:
    proc = git(repo, "status", "--porcelain", "-uall")
    rows = []
    for line in (proc.stdout or "").splitlines():
        if not line:
            continue
        code = line[:2]
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        rows.append({"code": code, "path": path, "untracked": code == "??"})
    return rows


def current_branch(repo: Path) -> str | None:
    proc = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if proc.returncode != 0:
        return None
    name = (proc.stdout or "").strip()
    if not name or name == "HEAD":
        return None
    return name


def upstream_of(repo: Path) -> str | None:
    proc = git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if proc.returncode != 0:
        return None
    name = (proc.stdout or "").strip()
    return name or None


def ahead_behind(repo: Path, upstream: str) -> tuple[int, int] | None:
    proc = git(repo, "rev-list", "--left-right", "--count", f"HEAD...{upstream}")
    if proc.returncode != 0:
        return None
    parts = (proc.stdout or "").strip().split()
    if len(parts) != 2:
        return None
    return int(parts[0]), int(parts[1])


def pull_ending(label: str = "Merge origin into your local branch, since it is behind (never rebase):") -> str:
    """The pull ending, with its label on the line above the command (1.174.0)."""
    return "Run next:\n\n" + label + "\n`git pull --no-rebase`"


def repo_name(repo: Path) -> str:
    """`The specs repo` when the repo holds docs/specs, else `The repo at <folder>` (1.176.0)."""
    if (Path(repo) / "docs" / "specs").is_dir():
        return "The specs repo"
    return f"The repo at {Path(repo).name}"


def _status_payload(repo: Path, fetched: bool, fetch_error: str | None) -> dict:
    branch = current_branch(repo)
    # 1.176.0: name the code repo by its folder, not as the specs repo.
    who = repo_name(repo)
    upstream = upstream_of(repo)
    payload = {
        "ok": True,
        "repo": str(repo),
        "branch": branch,
        "upstream": upstream,
        "fetched": fetched,
        "fetch_error": fetch_error,
        "continue": True,
        "stop": False,
        "state": "in-step",
        "ahead": 0,
        "behind": 0,
        "ending": None,
        "waiting": None,
        "message": None,
    }
    if fetch_error and not fetched:
        payload["state"] = "offline"
        payload["message"] = (
            f"{who} could not be fetched (offline). Continuing from the local copy."
        )
        payload["line"] = payload["message"]
        return payload
    if not upstream:
        payload["state"] = "no-upstream"
        payload["message"] = f"{who} has no upstream. Continuing from the local copy."
        payload["line"] = payload["message"]
        return payload
    counts = ahead_behind(repo, upstream)
    if counts is None:
        payload["state"] = "unknown"
        payload["message"] = f"{who} could not be compared to origin. Continuing from the local copy."
        payload["line"] = payload["message"]
        return payload
    ahead, behind = counts
    payload["ahead"] = ahead
    payload["behind"] = behind
    if behind and ahead:
        payload["state"] = "diverged"
        payload["continue"] = False
        payload["stop"] = True
        payload["message"] = (
            f"{who} has diverged from {upstream} "
            f"({ahead} ahead, {behind} behind). Merge origin in, never rebase."
        )
        payload["ending"] = pull_ending(
            "Merge origin into your local branch, since they have diverged (never rebase):"
        )
        payload["line"] = payload["message"]
        return payload
    if behind:
        payload["state"] = "behind"
        payload["continue"] = False
        payload["stop"] = True
        payload["message"] = (
            f"{who} is {behind} commit"
            f"{'s' if behind != 1 else ''} behind {upstream}. Pull before reading."
        )
        payload["ending"] = pull_ending()
        payload["line"] = payload["message"]
        return payload
    if ahead:
        payload["state"] = "ahead"
        payload["waiting"] = (
            f"Waiting: push the specs repo ({ahead} commit"
            f"{'s' if ahead != 1 else ''} ahead of origin)."
        )
        payload["message"] = payload["waiting"]
        payload["line"] = payload["waiting"]
        return payload
    payload["state"] = "in-step"
    payload["message"] = f"{who} is in step with origin."
    payload["line"] = payload["message"]
    return payload


def fetch_repo(repo: Path) -> tuple[bool, str | None]:
    proc = git(repo, "fetch", "--quiet")
    if proc.returncode == 0:
        return True, None
    err = (proc.stderr or proc.stdout or "git fetch failed").strip().splitlines()
    short = err[-1] if err else "git fetch failed"
    return False, short


def slice_prefix(repo: Path, start: Path) -> str | None:
    """`docs/specs/<slug>/` when start is a spec folder (or inside one), else None."""
    rel = _rel(repo, Path(start))
    parts = rel.split("/")
    if len(parts) >= 3 and parts[0] == "docs" and parts[1] == "specs" and parts[2]:
        return "/".join(parts[:3]) + "/"
    return None


def incoming(repo: Path, upstream: str) -> dict | None:
    """The files and commit subjects origin has that HEAD does not. None when git cannot say."""
    names = git(repo, "diff", "--name-only", f"HEAD...{upstream}")
    subjects = git(repo, "log", "--format=%s", f"HEAD..{upstream}")
    if names.returncode != 0 or subjects.returncode != 0:
        return None
    return {
        "paths": [line.strip() for line in (names.stdout or "").splitlines() if line.strip()],
        "subjects": [line.strip() for line in (subjects.stdout or "").splitlines() if line.strip()],
    }


def _other_slices(paths: list[str]) -> tuple[list[str], int]:
    slugs: list[str] = []
    other = 0
    for path in paths:
        parts = path.split("/")
        if len(parts) >= 4 and parts[0] == "docs" and parts[1] == "specs":
            if parts[2] not in slugs:
                slugs.append(parts[2])
        else:
            other += 1
    return slugs, other


def auto_pull(repo: Path, payload: dict, prefix: str | None) -> dict:
    """Behind, and nothing incoming touches this slice: pull (merge, never rebase) (1.218.0).

    Returns the new payload, with `pulled` and one `line` of what came in. A
    change to this slice, an unknown diff, or a failed pull keeps the stop.
    """
    if payload.get("state") != "behind" or not prefix or not payload.get("upstream"):
        return payload
    came = incoming(repo, payload["upstream"])
    if came is None:
        return payload
    touching = [path for path in came["paths"] if path.startswith(prefix)]
    if touching:
        payload["touches_slice"] = touching
        payload["message"] = payload["line"] = (
            payload["line"].rstrip(".") + f", and the incoming commits change this slice ({prefix.rstrip('/')}). Pull first."
        )
        return payload
    proc = git(repo, "pull", "--no-rebase", "--no-edit", "--quiet", timeout=120)
    if proc.returncode != 0:
        if (repo / ".git" / "MERGE_HEAD").exists():
            git(repo, "merge", "--abort")
        payload["pull_error"] = ((proc.stderr or proc.stdout or "").strip().splitlines() or ["git pull failed"])[-1]
        return payload
    behind = payload.get("behind") or 0
    slugs, other = _other_slices(came["paths"])
    fresh = _status_payload(repo, True, None)
    what = []
    if slugs:
        what.append(("other slices: " if len(slugs) > 1 else "another slice: ") + ", ".join(slugs))
    if other:
        what.append(f"{other} other file{'s' if other != 1 else ''}")
    first = came["subjects"][0] if came["subjects"] else ""
    line = (f"Pulled {behind} commit{'s' if behind != 1 else ''} from {payload['upstream']} "
            f"({'; '.join(what) or 'no file changes'}); this slice is unchanged.")
    if first:
        line += f" Latest: {first}."
    fresh["pulled"] = {"commits": behind, "slices": slugs, "other_files": other,
                       "subjects": came["subjects"][:10]}
    fresh["pulled_line"] = line
    fresh["line"] = fresh["message"] = line if fresh.get("state") == "in-step" else f"{line} {fresh.get('line') or ''}".strip()
    return fresh


def inspect(start: Path, do_fetch: bool = True, pull_other_slices: bool = False) -> dict:
    """Fetch (optional) and report the specs repo's relation to origin.

    pull_other_slices (1.218.0): when start is a spec folder and origin is
    only ahead with commits that do not touch that slice, pull them
    (`git pull --no-rebase`) and continue with one line of what came in.
    """
    repo = find_repo(start)
    if repo is None:
        return {
            "ok": True,
            "state": "no-repo",
            "continue": True,
            "stop": False,
            "repo": None,
            "ending": None,
            "waiting": None,
            "message": None,
            "line": None,
            "ahead": 0,
            "behind": 0,
        }
    fetched = False
    fetch_error = None
    if do_fetch:
        fetched, fetch_error = fetch_repo(repo)
    payload = _status_payload(repo, fetched, fetch_error)
    if pull_other_slices:
        payload = auto_pull(repo, payload, slice_prefix(repo, Path(start)))
    return payload


def settle_lists(repo: Path, written: list[str]) -> dict:
    """Split uncommitted files into walk-written and foreign."""
    wanted = set()
    for item in written:
        text = str(item).strip().replace("\\", "/")
        if not text:
            continue
        path = Path(text)
        if path.is_absolute():
            text = _rel(repo, path)
        wanted.add(text)
    rows = porcelain(repo)
    walk_files = []
    foreign = []
    for row in rows:
        path = row["path"]
        if path in wanted or any(path == item or path.startswith(item.rstrip("/") + "/") for item in wanted):
            walk_files.append(path)
        else:
            foreign.append(path)
    ahead = 0
    upstream = upstream_of(repo)
    if upstream:
        counts = ahead_behind(repo, upstream)
        if counts:
            ahead = counts[0]
    payload = {
        "ok": True,
        "repo": str(repo),
        "branch": current_branch(repo),
        "written": walk_files,
        "foreign": foreign,
        "ahead": ahead,
        "dirty": bool(walk_files or foreign),
        "commit_needed": bool(walk_files),
        "commit_message": "Record the walk in the specs repo",
        "card": {
            "words": ["yes", "stop"],
            "recommended": "yes",
            "action": "commit the walk's files, then push the specs repo",
        },
    }
    if foreign:
        payload["foreign_line"] = "Left uncommitted (not written by this walk): " + ", ".join(foreign)
    if walk_files:
        payload["written_line"] = "Commit: " + ", ".join(walk_files)
    if ahead and not walk_files:
        payload["waiting"] = (
            f"Waiting: push the specs repo ({ahead} commit"
            f"{'s' if ahead != 1 else ''} ahead of origin)."
        )
    return payload


def merge_upstream(repo: Path) -> dict:
    """Merge @{upstream} into HEAD. Never rebase. A conflict names the files."""
    upstream = upstream_of(repo)
    if not upstream:
        return {"ok": False, "code": "no-upstream", "line": "The specs repo has no upstream."}
    fetched, fetch_error = fetch_repo(repo)
    if not fetched:
        return {
            "ok": False,
            "code": "offline",
            "line": f"The specs repo could not be fetched: {fetch_error}",
        }
    proc = git(repo, "merge", "--no-edit", upstream)
    if proc.returncode == 0:
        return {
            "ok": True,
            "merged": True,
            "conflict": False,
            "files": [],
            "line": f"Merged {upstream} into the specs repo.",
        }
    conflicted = git(repo, "diff", "--name-only", "--diff-filter=U")
    files = [line.strip() for line in (conflicted.stdout or "").splitlines() if line.strip()]
    return {
        "ok": False,
        "code": "conflict",
        "conflict": True,
        "merged": False,
        "files": files,
        "line": "Merge conflict in " + (", ".join(files) if files else "the specs repo") + ". Stopped. Nothing was pushed.",
    }


def commit_paths(repo: Path, paths: list[str], message: str) -> dict:
    if not paths:
        return {"ok": True, "committed": False, "sha": None, "line": "Nothing walk-written to commit."}
    for path in paths:
        proc = git(repo, "add", "--", path)
        if proc.returncode != 0:
            return {
                "ok": False,
                "code": "add",
                "line": (proc.stderr or proc.stdout or f"could not add {path}").strip(),
            }
    proc = git(repo, "commit", "-m", message)
    if proc.returncode != 0:
        text = (proc.stderr or proc.stdout or "commit failed").strip()
        if "nothing to commit" in text.lower():
            return {"ok": True, "committed": False, "sha": None, "line": "Nothing walk-written to commit."}
        return {"ok": False, "code": "commit", "line": text}
    sha = git(repo, "rev-parse", "HEAD").stdout.strip()
    return {"ok": True, "committed": True, "sha": sha, "line": f"Committed {sha[:12]}."}


def push_repo(repo: Path) -> dict:
    proc = git(repo, "push")
    if proc.returncode != 0:
        return {
            "ok": False,
            "code": "push",
            "line": (proc.stderr or proc.stdout or "git push failed").strip(),
            "waiting": "Waiting: the specs repo is not pushed.",
        }
    return {
        "ok": True,
        "pushed": True,
        "line": "The specs repo is in step with origin.",
        "ending_note": "The specs repo is in step with origin.",
    }


def push_other_slices(repo: Path, start: Path | None = None, branch: str | None = None) -> dict:
    """Push; when rejected because origin has other-slice commits, merge and push again (1.220.0, F2).

    The same other-slice path as the start of the walk (1.218.0): origin is
    merged in (`git merge --no-edit`, never a rebase) and the push is
    retried once. It stops only when the incoming commits change this slice
    (`start` is the spec folder), the merge conflicts, or the second push
    fails. Never --force.
    """
    repo = find_repo(Path(repo)) or Path(repo)
    upstream = upstream_of(repo)
    first = git(repo, "push") if upstream else git(repo, "push", "-u", "origin", branch or current_branch(repo) or "HEAD")
    if first.returncode == 0:
        return {"ok": True, "pushed": True, "merged": False}
    upstream = upstream or upstream_of(repo)
    fetched, error = fetch_repo(repo)
    if not fetched or not upstream:
        return {"ok": False, "pushed": False, "stop": True, "kind": "sync",
                "line": "The push was rejected and origin could not be read. Merge origin in (never rebase), then rerun the walk.",
                "detail": error or (first.stderr or first.stdout or "").strip()}
    came = incoming(repo, upstream) or {"paths": [], "subjects": []}
    prefix = slice_prefix(repo, start) if start is not None else None
    touching = [path for path in came["paths"] if prefix and path.startswith(prefix)]
    if touching:
        return {"ok": False, "pushed": False, "stop": True, "kind": "sync", "touches_slice": touching,
                "line": (f"The push was rejected: origin has changes to this slice ({prefix.rstrip('/')}). "
                         "Merge origin in (never rebase) and check them, then rerun the walk.")}
    merged = git(repo, "merge", "--no-edit", upstream)
    if merged.returncode != 0:
        if (repo / ".git" / "MERGE_HEAD").exists():
            git(repo, "merge", "--abort")
        return {"ok": False, "pushed": False, "stop": True, "kind": "sync",
                "line": "The push was rejected and merging origin in conflicts. Merge it by hand (never rebase), then rerun the walk.",
                "detail": (merged.stderr or merged.stdout or "").strip()}
    second = git(repo, "push")
    if second.returncode != 0:
        return {"ok": False, "pushed": False, "stop": True, "kind": "sync",
                "line": "Merged origin in, but the push was rejected again. Rerun the walk.",
                "detail": (second.stderr or second.stdout or "").strip()}
    slugs, other = _other_slices(came["paths"])
    what = ", ".join(slugs) if slugs else (f"{other} other file{'s' if other != 1 else ''}" if other else "no file changes")
    return {"ok": True, "pushed": True, "merged": True, "pulled": {"slices": slugs, "other_files": other},
            "line": f"Merged origin in ({what}; this slice is unchanged) and pushed to origin."}


def _need_yes(args: argparse.Namespace, words: str = "yes and stop") -> int | None:
    if getattr(args, "headless", False) and not getattr(args, "yes", False):
        return fail("headless", f"a headless run stops. The words are {words}.")
    if getattr(args, "need_yes", False) and not getattr(args, "yes", False):
        return fail("yes", f"the words are {words}.")
    return None


def cmd_fetch(args: argparse.Namespace) -> int:
    payload = inspect(Path(args.repo), do_fetch=True)
    return emit(payload, 0 if payload.get("continue") or payload.get("ok") else 1)


def get_field(payload, path: str):
    """One field by dotted path (`sync.line`, `pulled.commits`), or None (1.218.0)."""
    value = payload
    for part in str(path or "").split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return None
    return value


def pop_get(argv: list[str] | None) -> tuple[list[str], str | None]:
    """Take `--get <field>` (or `--get=<field>`) out of argv, anywhere in it (1.220.0, F4).

    The shared way a kit script gains `--get`: the caller parses the rest as
    before and prints with emit_field when a field was asked for.
    """
    items = list(sys.argv[1:] if argv is None else argv)
    field = None
    out: list[str] = []
    skip = False
    for i, item in enumerate(items):
        if skip:
            skip = False
            continue
        if item == "--get" and i + 1 < len(items):
            field, skip = items[i + 1], True
            continue
        if str(item).startswith("--get="):
            field = str(item).split("=", 1)[1]
            continue
        out.append(item)
    return out, field


def emit_field(payload: dict, path: str, status: int = 0) -> int:
    """--get <field>: print only that field. Text as is, anything else as JSON."""
    _utf8_stdout()
    value = get_field(payload, path)
    if isinstance(value, str):
        sys.stdout.write(value + "\n")
    elif value is not None:
        sys.stdout.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    return status


def cmd_status(args: argparse.Namespace) -> int:
    payload = inspect(Path(args.repo), do_fetch=not args.no_fetch,
                      pull_other_slices=bool(getattr(args, "pull_other_slices", False)))
    status = 1 if payload.get("stop") else 0
    if getattr(args, "get", None):
        return emit_field(payload, args.get, status)
    return emit(payload, status)


def _written_from(args: argparse.Namespace) -> list[str]:
    items = list(args.written or [])
    if args.written_file:
        text = Path(args.written_file).read_text(encoding="utf-8")
        items.extend(line.strip() for line in text.splitlines() if line.strip())
    return items


def cmd_settle(args: argparse.Namespace) -> int:
    repo = find_repo(Path(args.repo))
    if repo is None:
        return fail("repo", "not a git repository")
    written = _written_from(args)
    payload = settle_lists(repo, written)
    return emit(payload)


def cmd_merge(args: argparse.Namespace) -> int:
    blocked = _need_yes(args)
    if blocked is not None:
        return blocked
    repo = find_repo(Path(args.repo))
    if repo is None:
        return fail("repo", "not a git repository")
    result = merge_upstream(repo)
    return emit(result, 0 if result.get("ok") else 2)


def with_mention(repo: Path, paths: list[str], message: str) -> str:
    """The message plus the slice's work-item mention, in work-item.md's and the repo's style (1.221.0).

    Only when every written spec file is in one slice. A full token such as
    `AB#52` is used as written, a bare id takes the specs repo's remote
    prefix, and anything else adds nothing; never a guessed bare `#N`.
    """
    slugs = set()
    for item in paths:
        parts = Path(str(item)).as_posix().split("/")
        if len(parts) > 3 and parts[:2] == ["docs", "specs"]:
            slugs.add(parts[2])
    if len(slugs) != 1:
        return message
    try:
        import importlib.util

        path = Path(__file__).resolve().parents[2] / "crav1-finalize-commit" / "scripts" / "work_item_pick.py"
        spec = importlib.util.spec_from_file_location("crav1_work_item_pick_sync", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mention = mod.mention_for(Path(repo) / "docs" / "specs" / slugs.pop(), repo)["text"]
    except Exception:  # noqa: BLE001 - no picker, no mention
        return message
    if not mention or mention in message:
        return message
    return message.rstrip("\n") + "\n\n" + mention


def cmd_commit(args: argparse.Namespace) -> int:
    blocked = _need_yes(args)
    if blocked is not None:
        return blocked
    repo = find_repo(Path(args.repo))
    if repo is None:
        return fail("repo", "not a git repository")
    if not args.yes:
        listed = settle_lists(repo, _written_from(args))
        listed["card"] = {
            "words": ["yes", "stop"],
            "recommended": "yes",
            "action": "commit the walk's files",
        }
        return emit(listed)
    written = _written_from(args)
    result = commit_paths(repo, written, with_mention(repo, written, args.message or "Record the walk in the specs repo"))
    if result.get("ok"):
        status = inspect(repo, do_fetch=False)
        result["ahead"] = status.get("ahead") or 0
        if result["ahead"]:
            result["waiting"] = (
                f"Waiting: push the specs repo ({result['ahead']} commit"
                f"{'s' if result['ahead'] != 1 else ''} ahead of origin)."
            )
            result["card"] = {
                "words": ["yes", "stop"],
                "recommended": "yes",
                "action": f"push the specs repo ({result['ahead']} commits ahead)"
                if result["ahead"] != 1
                else "push the specs repo (1 commit ahead)",
            }
    return emit(result, 0 if result.get("ok") else 2)


def cmd_push(args: argparse.Namespace) -> int:
    blocked = _need_yes(args)
    if blocked is not None:
        return blocked
    repo = find_repo(Path(args.repo))
    if repo is None:
        return fail("repo", "not a git repository")
    if not args.yes:
        status = inspect(repo, do_fetch=False)
        status["card"] = {
            "words": ["yes", "stop"],
            "recommended": "yes",
            "action": "push the specs repo",
        }
        return emit(status)
    # Behind or diverged: merge first, never rebase.
    status = inspect(repo, do_fetch=True)
    if status.get("state") in ("behind", "diverged"):
        merged = merge_upstream(repo)
        if not merged.get("ok"):
            return emit(merged, 2)
    result = push_repo(repo)
    return emit(result, 0 if result.get("ok") else 2)


def named_branch_upstream(repo: Path, branch: str | None) -> str | None:
    """The upstream of a named local branch, else origin/<branch> when it exists (1.220.0)."""
    if not branch:
        return None
    if git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{branch}").returncode != 0:
        return None
    proc = git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{branch}@{{upstream}}")
    if proc.returncode == 0 and (proc.stdout or "").strip():
        return proc.stdout.strip()
    if git(repo, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}").returncode == 0:
        return f"origin/{branch}"
    return None


def ahead_behind_ref(repo: Path, branch: str, upstream: str) -> tuple[int, int] | None:
    proc = git(repo, "rev-list", "--left-right", "--count", f"refs/heads/{branch}...{upstream}")
    if proc.returncode != 0:
        return None
    parts = (proc.stdout or "").strip().split()
    return (int(parts[0]), int(parts[1])) if len(parts) == 2 else None


def code_behind(repo: Path, do_fetch: bool = True, work_branch: str | None = None, task: str | None = None) -> dict:
    """Is the code branch behind origin before a build? (1.182.0)

    {"state": "in-step" | "behind" | "diverged" | "ahead" | "no-upstream" |
    "offline" | "no-repo", "behind", "ahead", "card", "ending"}. Behind
    offers the fast-forward as a choice; the walk never does it silently.
    """
    root = find_repo(repo)
    if root is None:
        return {"ok": True, "state": "no-repo", "behind": 0, "ahead": 0, "stop": False, "card": None, "ending": None}
    checked_out = current_branch(root)
    branch = checked_out or "the branch"
    upstream = upstream_of(root)
    named = named_branch_upstream(root, work_branch) if work_branch else None
    if named:
        # 1.220.0 (F3): --branch names an existing work branch; compare that
        # branch with its upstream, not whatever is checked out.
        branch, upstream = work_branch, named
    if not upstream:
        return {"ok": True, "state": "no-upstream", "behind": 0, "ahead": 0, "stop": False, "card": None, "ending": None,
                "line": f"{branch} has no upstream, so it was not compared with origin."}
    if do_fetch:
        fetched, error = fetch_repo(root)
        if not fetched:
            return {"ok": True, "state": "offline", "behind": 0, "ahead": 0, "stop": False, "card": None, "ending": None,
                    "line": f"The code repo could not be fetched ({error}); building from the local copy."}
    counts = (ahead_behind_ref(root, branch, upstream) if named else ahead_behind(root, upstream)) or (0, 0)
    ahead, behind = counts
    out = {"ok": True, "branch": branch, "upstream": upstream, "ahead": ahead, "behind": behind,
           "stop": False, "card": None, "ending": None, "compared": "named" if named else "checked-out",
           "checked_out": checked_out}
    commits = f"{behind} commit{'s' if behind != 1 else ''}"
    if behind and ahead:
        out.update(state="diverged", stop=True,
                   line=f"{branch} has diverged from {upstream} ({ahead} ahead, {behind} behind). It is not built until origin is merged in.",
                   ending=("Run next:\n\nMerge origin into the code branch, which has diverged (never rebase):\n"
                           f"`git merge {upstream}`"))
        return out
    if behind:
        out.update(state="behind", stop=True,
                   line=f"{branch} is {commits} behind {upstream}. The build waits for your choice.",
                   # 1.197.0: say it is local and nothing is pushed.
                   card={"question": f"Your local {branch} in {root.name} is {commits} behind {upstream}. Update it locally before the build?",
                         "words": ["fast-forward", "stop"], "recommended": "fast-forward",
                         "options": [
                             {"word": "fast-forward", "label": f"Update local {branch} (Recommended)",
                              "action": "git merge --ff-only, then build",
                              "result": (f"Fast-forwards your local {branch} to {upstream} (git merge --ff-only). Nothing is pushed. "
                                         f"Then cuts {work_branch or 'the work branch'} from it and builds {task or 'the task'}.")},
                             {"word": "stop", "label": "Stop", "action": "build nothing; the branch stays as it is",
                              "result": "Builds nothing; your local branch stays as it is."}]},
                   ending=("Run next:\n\nFast-forward the code branch, which is behind origin:\n"
                           f"`repo_sync.py code-behind --repo {repo} --yes`"))
        return out
    out["state"] = "ahead" if ahead else "in-step"
    return out


def cmd_code_behind(args: argparse.Namespace) -> int:
    status = code_behind(Path(args.repo), do_fetch=not args.no_fetch,
                         work_branch=getattr(args, "branch", None), task=getattr(args, "task", None))
    if not args.yes or status.get("state") != "behind":
        return emit(status)
    root = find_repo(Path(args.repo))
    if status.get("compared") == "named" and status.get("branch") != status.get("checked_out"):
        # 1.220.0: the named branch is not checked out; fast-forward its ref only.
        proc = git(root, "fetch", ".", f"{status['upstream']}:refs/heads/{status['branch']}")
    else:
        proc = git(root, "merge", "--ff-only", status["upstream"])
    if proc.returncode != 0:
        return emit({"ok": False, "code": "not-fast-forward", "state": "behind",
                     "line": f"{status['branch']} could not be fast-forwarded to {status['upstream']}. Nothing was changed."}, 2)
    return emit({"ok": True, "state": "in-step", "fast_forwarded": True, "behind": 0, "ahead": 0,
                 "line": f"Fast-forwarded your local {status['branch']} to {status['upstream']}. Nothing was pushed."})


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


def main(argv: list[str] | None = None) -> int:
    global _GET
    argv = _bind_vendor(argv)
    argv, _GET = pop_get(argv)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name, func, extra in (
        ("fetch", cmd_fetch, False),
        ("status", cmd_status, True),
    ):
        p = sub.add_parser(name)
        p.add_argument("--repo", required=True)
        if extra:
            p.add_argument("--no-fetch", action="store_true")
            p.add_argument("--pull-other-slices", action="store_true",
                           help="--repo is a spec folder: pull when origin's commits touch only other slices")
            p.add_argument("--get", help="print only this field (dotted path), never the whole JSON")
        p.set_defaults(func=func)

    s = sub.add_parser("settle")
    s.add_argument("--repo", required=True)
    s.add_argument("--written", nargs="*", default=None)
    s.add_argument("--written-file", default=None)
    s.set_defaults(func=cmd_settle)

    m = sub.add_parser("merge-upstream")
    m.add_argument("--repo", required=True)
    m.add_argument("--yes", action="store_true")
    m.add_argument("--headless", action="store_true")
    m.set_defaults(func=cmd_merge)

    c = sub.add_parser("commit")
    c.add_argument("--repo", required=True)
    c.add_argument("--written", nargs="*", default=None)
    c.add_argument("--written-file", default=None)
    c.add_argument("--message", default=None)
    c.add_argument("--yes", action="store_true")
    c.add_argument("--headless", action="store_true")
    c.set_defaults(func=cmd_commit)

    p = sub.add_parser("push")
    p.add_argument("--repo", required=True)
    p.add_argument("--yes", action="store_true")
    p.add_argument("--headless", action="store_true")
    p.set_defaults(func=cmd_push)

    cb = sub.add_parser("code-behind")
    cb.add_argument("--repo", required=True)
    cb.add_argument("--no-fetch", action="store_true")
    cb.add_argument("--yes", action="store_true")
    cb.add_argument("--branch", help="the work branch the build cuts from it, for the card's result line")
    cb.add_argument("--task", help="the T# the build starts with, for the card's result line")
    cb.set_defaults(func=cmd_code_behind)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
