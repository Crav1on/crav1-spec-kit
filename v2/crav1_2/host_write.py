"""The host write side for the ship words (2.0.0-alpha.22): pull requests on GitHub and Azure DevOps.

One function per host action ``ship`` needs, each returning a small dict and never raising on a host
problem: ``find_pr`` (the open pull request for a branch), ``open_or_update`` (find first, so a re-run
updates and never duplicates; open when none; draft or ready), ``pr_state`` (open, merged, closed, draft,
mergeable, head commit, author) and ``merge`` (a merge commit only, with the checked head commit pinned, and the
source branch deleted through the host's own option on the merge, or kept). 2.0.0-alpha.28 adds ``prs_into``: the
open pull requests whose base is a branch, so a merge keeps a branch that another pull request still goes into. 2.0.0-alpha.24 adds ``post_comment``: one
review comment (``gh pr review`` with the vote, ``gh pr comment`` on your own pull request, or one new Azure DevOps
thread through ``az devops invoke`` with POST to pullRequestThreads only); never a reject, never retried.

It builds on ``host_read``: the same host lookup (``host_of`` and the remote rules), the same timeouts,
the same "not signed in" and "host unreadable" wording. Commands run only as argument lists, never through
a shell, each with a timeout, and only when they begin with one of ``WRITE``. A command carrying a refused
flag (``REFUSED``: force, squash, rebase, admin, auto, policy bypass, skip hooks) never starts. The one
exception is ``--squash false`` on ``az repos pr update``, which is how Azure DevOps is told not to squash.

A refused merge (checks, branch protection, policy, a moved head) comes back as ``merged: false`` with the
host's reason in plain words, and is never retried.

2.0.0-alpha.45 (``boards push``) adds three Azure Boards writes: ``az boards work-item create`` and ``update`` (one
work item each), and ``relation add`` with ``--relation-type parent`` only (a new child item under its feature).
Any other ``az boards`` command is refused here.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from crav1_2 import host_read as hr
from crav1_2.errors import EngineError

# Every command this module may start begins with one of these.
WRITE = (
    ("gh", "pr", "list"),
    ("gh", "pr", "view"),
    ("gh", "pr", "create"),
    ("gh", "pr", "edit"),
    ("gh", "pr", "merge"),
    ("az", "repos", "pr", "list"),
    ("az", "repos", "pr", "show"),
    ("az", "repos", "pr", "create"),
    ("az", "repos", "pr", "update"),
    # 2.0.0-alpha.24, review post: one review comment. gh pr review carries the vote; gh pr comment is the form
    # on your own pull request; on Azure DevOps one new thread (POST to pullRequestThreads only, checked below).
    ("gh", "pr", "review"),
    ("gh", "pr", "comment"),
    ("az", "devops", "invoke"),
    # 2.0.0-alpha.45, boards push (C121, C122): create or update one work item, and link a new child item to its
    # feature. No other az boards write runs (checked below).
    ("az", "boards", "work-item", "create"),
    ("az", "boards", "work-item", "update"),
    ("az", "boards", "work-item", "relation", "add"),
)
# The az boards writes, and the one relation a child item gets (2.0.0-alpha.45).
BOARDS_WRITES = (("az", "boards", "work-item", "create"), ("az", "boards", "work-item", "update"),
                 ("az", "boards", "work-item", "relation", "add"))
# Flags that never appear in a command here: no force, no squash, no rebase, no bypass, no auto-merge.
REFUSED = ("--force", "--force-with-lease", "--squash", "--rebase", "--admin", "--auto", "--auto-complete",
           "--bypass-policy", "--bypass-policy-reason", "--no-verify", "--disable-auto", "-s", "-r", "-f")
GH_FIELDS = ("number,url,state,isDraft,mergeable,mergeStateStatus,headRefName,baseRefName,headRefOid,mergeCommit,"
             "author")
_PR_URL = re.compile(r"https?://\S+/pull(?:request)?/(\d+)")
# gh's hint to merge later with auto-merge; ship never offers it, so it is left out of the reason.
_AUTO_HINT = re.compile(r"--auto\b")
_ALREADY = re.compile(r"already exists", re.I)
_COMMENT_URL = re.compile(r"https?://\S+#issuecomment-\d+")
_HEAD_MOVED = re.compile(r"head (?:branch|commit|sha)[^.\n]*(?:modified|changed|moved|match)", re.I)


def check_command(cmd: list[str]) -> list[str]:
    """The command as named (tool first), or a refusal when it is not on the write list or carries a refused flag."""
    if not isinstance(cmd, list) or not cmd or not all(isinstance(part, str) for part in cmd):
        raise EngineError("Refused: a host write is an argument list.")
    named = [Path(cmd[0]).name.removesuffix(".exe").removesuffix(".cmd").removesuffix(".bat"), *cmd[1:]]
    if named[:2] == ["az", "boards"]:
        if not any(tuple(named[:len(prefix)]) == prefix for prefix in BOARDS_WRITES):
            raise EngineError("Refused: az boards writes here only to create or update one work item, or to link a "
                              "child item to its feature. Nothing else is written to the board.")
        if named[3:5] == ["relation", "add"]:
            kind = named[named.index("--relation-type") + 1:][:1] if "--relation-type" in named else []
            if kind != ["parent"]:
                raise EngineError("Refused: a work item relation is added here only as a child item's parent.")
    if not any(tuple(named[:len(prefix)]) == prefix for prefix in WRITE):
        raise EngineError("Refused: only the ship host commands run here.")
    if named[:3] == ["az", "devops", "invoke"]:
        method = named[named.index("--http-method") + 1:][:1] if "--http-method" in named else []
        resource = named[named.index("--resource") + 1:][:1] if "--resource" in named else []
        if method != ["POST"] or resource != ["pullRequestThreads"] or "--in-file" not in named:
            raise EngineError("Refused: az devops invoke runs here only to post one pull request thread.")
    for at, part in enumerate(named):
        flag = part.split("=", 1)[0]
        if flag not in REFUSED:
            continue
        azure_no_squash = (named[:4] == ["az", "repos", "pr", "update"] and flag == "--squash"
                           and (part == "--squash=false" or named[at + 1:at + 2] == ["false"]))
        if not azure_no_squash:
            raise EngineError(f"Refused: {flag} never runs here. Merges are merge commits, after every check.")
    return named


def run_write(cmd: list[str], *, cwd: Path, timeout: int, env: dict | None = None, tool: str | None = None,
              stdin_text: str | None = None):
    """Start one ship host command as an argument list. Refuses anything not in WRITE, or a refused flag."""
    check_command([tool, *cmd[1:]] if tool else cmd)
    return subprocess.run(
        cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace",
        input=stdin_text if stdin_text is not None else None,
        stdin=None if stdin_text is not None else subprocess.DEVNULL,
        timeout=timeout, check=False, env=env, shell=False,
    )


# Host -----------------------------------------------------------------------


def place(root: Path) -> tuple[str, dict]:
    """github or azure and the place (owner and repo, or org, project and repo), from the git remote."""
    return hr._host(root, {}, None)


def _where(host: str, place: dict) -> list[str]:
    if host == "github":
        return ["--repo", f"{place['owner']}/{place['repo']}"] if place.get("owner") and place.get("repo") else []
    out = ["--detect", "false", "--output", "json"]
    if place.get("org"):
        out += ["--organization", f"https://dev.azure.com/{place['org']}"]
    return out


def _azure_repo(place: dict) -> list[str]:
    out = []
    if place.get("project"):
        out += ["--project", place["project"]]
    if place.get("repo"):
        out += ["--repository", place["repo"]]
    return out


def _run(root: Path, host: str, cmd: list[str], stdin_text: str | None = None):
    exe = hr._cli(host)
    tool = hr.TOOL[host]
    check_command(cmd)
    if not exe:
        raise hr.Unreadable("cli-missing", f"{tool} is not installed, so {hr.HOST_NAME[host]} cannot be reached", host)
    limit = hr.host_timeout(host)
    try:
        return run_write([exe, *cmd[1:]], cwd=root, timeout=limit, env=hr._env(host), tool=cmd[0],
                         stdin_text=stdin_text)
    except subprocess.TimeoutExpired as exc:
        raise hr.Unreadable("timeout", f"{tool} gave no answer within {limit} s", host) from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise hr.Unreadable("cli-not-runnable", f"{tool} could not be started", host) from exc


def _json(host: str, proc) -> object:
    text = proc.stdout or ""
    if proc.returncode != 0:
        code = hr._classify(proc.stderr or "")
        if code in ("not-signed-in", "extension-missing"):
            raise hr.Unreadable(code, hr._plain_error(host, code, hr._first_line(proc.stderr)), host)
        raise hr.Unreadable(code, hr._plain_error(host, code, hr._first_line(proc.stderr)
                                                  or f"exit code {proc.returncode}"), host)
    try:
        return json.loads(text) if text.strip() else None
    except ValueError:
        raise hr.Unreadable("bad-output", f"{hr.TOOL[host]} did not print JSON", host) from None


def _unreachable(exc: hr.Unreadable, host: str | None) -> dict:
    return {"ok": False, "host": host or exc.host, "read": "host-unreadable", "error": exc.code, "reason": exc.message}


def _guarded(root: Path, action, *args) -> dict:
    """Run one host action; a host problem becomes a plain result, never an exception."""
    host = None
    try:
        host, where = place(Path(root))
        return action(Path(root), host, where, *args)
    except hr.Unreadable as exc:
        return _unreachable(exc, host)


# Shapes ---------------------------------------------------------------------


def _ref(name: object) -> str:
    text = str(name or "")
    return text[len("refs/heads/"):] if text.startswith("refs/heads/") else text


def _shape(host: str, raw: dict) -> dict:
    """One pull request in the shape ship reads."""
    if host == "github":
        state = str(raw.get("state") or "").upper()
        mergeable = str(raw.get("mergeable") or "").upper()
        return {
            "number": raw.get("number"), "url": raw.get("url"),
            "state": {"OPEN": "open", "MERGED": "merged", "CLOSED": "closed"}.get(state, state.lower() or "unknown"),
            "draft": bool(raw.get("isDraft")),
            "mergeable": True if mergeable == "MERGEABLE" else (False if mergeable == "CONFLICTING" else None),
            "blocked": str(raw.get("mergeStateStatus") or "").upper() in ("BLOCKED", "DIRTY", "BEHIND"),
            "branch": raw.get("headRefName"), "base": raw.get("baseRefName"), "head": raw.get("headRefOid"),
            "merge_commit": (raw.get("mergeCommit") or {}).get("oid"),
            "author": (raw.get("author") or {}).get("login"),
            "author_login": (raw.get("author") or {}).get("login"),
        }
    status = str(raw.get("status") or "").lower()
    merge = str(raw.get("mergeStatus") or "").lower()
    number = raw.get("pullRequestId")
    web = ((raw.get("repository") or {}).get("webUrl"))
    return {
        "number": number, "url": f"{web}/pullrequest/{number}" if web and number else None,
        "state": {"active": "open", "completed": "merged", "abandoned": "closed"}.get(status, status or "unknown"),
        "draft": bool(raw.get("isDraft")),
        "mergeable": True if merge == "succeeded" else (False if merge in ("conflicts", "failure", "rejectedbypolicy")
                                                        else None),
        "blocked": merge in ("conflicts", "rejectedbypolicy"),
        "branch": _ref(raw.get("sourceRefName")), "base": _ref(raw.get("targetRefName")),
        "head": (raw.get("lastMergeSourceCommit") or {}).get("commitId"),
        "merge_commit": (raw.get("lastMergeCommit") or {}).get("commitId") if status == "completed" else None,
        "author": (raw.get("createdBy") or {}).get("displayName"),
        # 2.0.0-alpha.39: the author's sign-in name, compared with the signed-in user (az account show).
        "author_login": (raw.get("createdBy") or {}).get("uniqueName"),
    }


def _number_from(text: str) -> int | None:
    match = _PR_URL.search(text or "")
    return int(match.group(1)) if match else None


def _reason(stderr: str) -> str:
    """The host's refusal in plain words: its first real line, without gh's marks or its auto-merge hint."""
    for line in str(stderr or "").splitlines():
        line = line.strip().removeprefix("X ").removeprefix("ERROR: ").strip()
        if not line or _AUTO_HINT.search(line) or line.startswith("To have the pull request merged"):
            continue
        return line[:300]
    return "the host gave no reason"


# Actions --------------------------------------------------------------------


def find_pr(root: Path, branch: str) -> dict:
    """The open pull request for ``branch``, by branch on the repo's host (one rule, C007). ``found`` says if any."""
    return _guarded(root, _find, branch)


def pr_state(root: Path, number: int) -> dict:
    """Open, merged, closed or draft; mergeable or not; the head commit."""
    return _guarded(root, _state, number)


def prs_into(root: Path, branch: str) -> dict:
    """The open pull requests whose base is ``branch`` (2.0.0-alpha.28: a merge keeps a branch another one uses)."""
    return _guarded(root, _into, branch)


def _into(root: Path, host: str, where: dict, branch: str) -> dict:
    if host == "github":
        cmd = ["gh", "pr", "list", "--base", branch, "--state", "open", "--json", GH_FIELDS, *_where(host, where)]
    else:
        cmd = ["az", "repos", "pr", "list", "--target-branch", branch, "--status", "active",
               *_where(host, where), *_azure_repo(where)]
    rows = _json(host, _run(root, host, cmd))
    rows = rows.get("value") if isinstance(rows, dict) else rows
    shaped = [_shape(host, row) for row in rows or [] if isinstance(row, dict)]
    return {"ok": True, "host": host, "prs": [row for row in shaped if row.get("base") == branch]}


def open_or_update(root: Path, branch: str, base: str, title: str, body: str, draft: bool = False) -> dict:
    """Find the open pull request for the branch; update its title and body, or open one (draft or ready)."""
    return _guarded(root, _open_or_update, branch, base, title, body, draft)


def merge(root: Path, number: int, head: str, delete_branch: bool = True) -> dict:
    """Merge with a merge commit, the checked head pinned. ``merged: false`` with the host's reason when refused."""
    return _guarded(root, _merge, number, head, delete_branch)


def post_comment(root: Path, number: int, body: str, vote: str) -> dict:
    """Post one review comment (2.0.0-alpha.24). ``vote``: request-changes, comment or approve; never reject.

    GitHub: ``gh pr review`` with the vote, or ``gh pr comment`` when ``vote`` is ``comment-only`` (your own pull
    request). Azure DevOps: one new thread through ``az devops invoke`` (POST); the vote there is a separate call
    that is not made here. Returns ``posted`` and, when the host returns it, the posted text. Never retried.
    """
    return _guarded(root, _post, number, body, vote)


VOTES = {"request-changes": "--request-changes", "comment": "--comment", "approve": "--approve"}


def _post(root: Path, host: str, where: dict, number: int, body: str, vote: str) -> dict:
    import os  # noqa: PLC0415
    import tempfile  # noqa: PLC0415

    if vote not in (*VOTES, "comment-only"):
        raise EngineError(f"Refused: {vote} is not a vote here. Votes: {', '.join(VOTES)}; never reject.")
    if host == "github":
        cmd = (["gh", "pr", "comment", str(number), "--body-file", "-"] if vote == "comment-only"
               else ["gh", "pr", "review", str(number), VOTES[vote], "--body-file", "-"])
        proc = _run(root, host, [*cmd, *_where(host, where)], stdin_text=body)
        if proc.returncode != 0:
            refused = _refused(host, proc)
            return {"ok": True, "host": host, "posted": False, "reason": refused["reason"]}
        return {"ok": True, "host": host, "posted": True, "text": None, "url": (_PR_URL.search(proc.stdout or "")
                                                                                 or _COMMENT_URL.search(proc.stdout or "")
                                                                                 or [None])[0]}
    folder = tempfile.mkdtemp(prefix="review-post-")
    path = os.path.join(folder, "thread.json")
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"comments": [{"parentCommentId": 0, "content": body, "commentType": 1}], "status": 1}, handle)
        route = [f"pullRequestId={number}"]
        if where.get("project"):
            route.append(f"project={where['project']}")
        if where.get("repo"):
            route.append(f"repositoryId={where['repo']}")
        org = ["--org", f"https://dev.azure.com/{where['org']}"] if where.get("org") else []
        cmd = ["az", "devops", "invoke", "--area", "git", "--resource", "pullRequestThreads", "--route-parameters",
               *route, "--http-method", "POST", "--in-file", path, "--api-version", "7.1", "--output", "json", *org]
        proc = _run(root, host, cmd)
    finally:
        try:
            os.remove(path)
            os.rmdir(folder)
        except OSError:
            pass
    if proc.returncode != 0:
        refused = _refused(host, proc)
        return {"ok": True, "host": host, "posted": False, "reason": refused["reason"]}
    raw = _json(host, proc)
    comments = (raw or {}).get("comments") if isinstance(raw, dict) else None
    text = comments[0].get("content") if comments and isinstance(comments[0], dict) else None
    return {"ok": True, "host": host, "posted": True, "text": text, "url": None}


def _find(root: Path, host: str, where: dict, branch: str) -> dict:
    if host == "github":
        cmd = ["gh", "pr", "list", "--head", branch, "--state", "open", "--json", GH_FIELDS, *_where(host, where)]
    else:
        cmd = ["az", "repos", "pr", "list", "--source-branch", branch, "--status", "active",
               *_where(host, where), *_azure_repo(where)]
    rows = _json(host, _run(root, host, cmd))
    rows = rows.get("value") if isinstance(rows, dict) else rows
    # The host lists by branch already (--head, --source-branch): one rule for finding it.
    rows = [_shape(host, row) for row in rows or [] if isinstance(row, dict)]
    return {"ok": True, "host": host, "found": bool(rows), **(rows[0] if rows else {})}


def _state(root: Path, host: str, where: dict, number: int) -> dict:
    if host == "github":
        cmd = ["gh", "pr", "view", str(number), "--json", GH_FIELDS, *_where(host, where)]
    else:
        cmd = ["az", "repos", "pr", "show", "--id", str(number), *_where(host, where)]
    raw = _json(host, _run(root, host, cmd))
    if not isinstance(raw, dict):
        raise hr.Unreadable("bad-output", f"{hr.TOOL[host]} did not print a pull request", host)
    return {"ok": True, "host": host, **_shape(host, raw)}


def _open_or_update(root: Path, host: str, where: dict, branch: str, base: str, title: str, body: str,
                    draft: bool) -> dict:
    found = _find(root, host, where, branch)
    if found.get("found"):
        return _edit(root, host, where, found, title, body)
    if host == "github":
        cmd = ["gh", "pr", "create", "--base", base, "--head", branch, "--title", title, "--body-file", "-",
               *(["--draft"] if draft else []), *_where(host, where)]
        proc = _run(root, host, cmd, stdin_text=body)
        if proc.returncode != 0 and _ALREADY.search(proc.stderr or "") and _number_from(proc.stderr):
            return _edit(root, host, where, {"number": _number_from(proc.stderr), "branch": branch, "base": base},
                         title, body)
        if proc.returncode != 0:
            _json(host, proc)  # raises Unreadable with the plain wording
        match = _PR_URL.search(proc.stdout or "")
        if not match:
            raise hr.Unreadable("bad-output", "gh did not print the pull request address", host)
        return {"ok": True, "host": host, "action": "opened", "number": int(match.group(1)), "url": match.group(0),
                "draft": draft, "branch": branch, "base": base}
    cmd = ["az", "repos", "pr", "create", "--source-branch", branch, "--target-branch", base, "--title", title,
           "--description", body or title, *(["--draft", "true"] if draft else []),
           *_where(host, where), *_azure_repo(where)]
    raw = _json(host, _run(root, host, cmd))
    if not isinstance(raw, dict) or not raw.get("pullRequestId"):
        raise hr.Unreadable("bad-output", "az did not print a pull request", host)
    shaped = _shape(host, raw)
    return {"ok": True, "host": host, "action": "opened", "number": shaped["number"], "url": shaped["url"],
            "draft": shaped["draft"], "branch": branch, "base": base}


def _edit(root: Path, host: str, where: dict, found: dict, title: str, body: str) -> dict:
    number = found["number"]
    url = found.get("url")
    if host == "github":
        cmd = ["gh", "pr", "edit", str(number), "--title", title, "--body-file", "-", *_where(host, where)]
        proc = _run(root, host, cmd, stdin_text=body)
        if proc.returncode != 0:
            _json(host, proc)
        match = _PR_URL.search(proc.stdout or "")
        url = url or (match.group(0) if match else None)
    else:
        cmd = ["az", "repos", "pr", "update", "--id", str(number), "--title", title, "--description", body or title,
               *_where(host, where)]
        raw = _json(host, _run(root, host, cmd))
        url = url or (_shape(host, raw)["url"] if isinstance(raw, dict) else None)
    return {"ok": True, "host": host, "action": "updated", "number": number, "url": url,
            "draft": bool(found.get("draft")), "branch": found.get("branch"), "base": found.get("base")}


def _refused(host: str, proc) -> dict:
    code = hr._classify(proc.stderr or "")
    if code in ("not-signed-in", "extension-missing"):
        raise hr.Unreadable(code, hr._plain_error(host, code, hr._first_line(proc.stderr)), host)
    reason = _reason(proc.stderr)
    if _HEAD_MOVED.search(proc.stderr or ""):
        reason = "the head commit moved since the checks were read (" + reason + ")"
    return {"ok": True, "host": host, "merged": False, "reason": reason}


def _merge(root: Path, host: str, where: dict, number: int, head: str, delete_branch: bool) -> dict:
    now = _state(root, host, where, number)
    if now["state"] != "open":
        return {"ok": True, "host": host, "merged": False, "reason": f"the pull request is {now['state']}, not open"}
    if now["draft"]:
        return {"ok": True, "host": host, "merged": False, "reason": "the pull request is a draft"}
    current = str(now.get("head") or "")
    if not head or not current or not (current.startswith(head) or head.startswith(current)):
        return {"ok": True, "host": host, "merged": False,
                "reason": f"the head commit moved since the checks were read ({str(head)[:12]} checked, "
                          f"{current[:12] or 'none'} now)"}
    if host == "github":
        cmd = ["gh", "pr", "merge", str(number), "--merge", "--match-head-commit", current,
               *(["--delete-branch"] if delete_branch else []), *_where(host, where)]
        proc = _run(root, host, cmd)
        if proc.returncode != 0:
            return _refused(host, proc)
        after = _state(root, host, where, number)
        if after["state"] != "merged" or not after.get("merge_commit"):
            return {"ok": True, "host": host, "merged": False,
                    "reason": f"GitHub did not report the pull request merged (it is {after['state']})"}
        return {"ok": True, "host": host, "merged": True, "commit": after["merge_commit"],
                "branch_deleted": bool(delete_branch), "branch": now.get("branch")}
    cmd = ["az", "repos", "pr", "update", "--id", str(number), "--status", "completed", "--squash", "false",
           "--delete-source-branch", "true" if delete_branch else "false", *_where(host, where)]
    proc = _run(root, host, cmd)
    if proc.returncode != 0:
        return _refused(host, proc)
    raw = _json(host, proc)
    raw = raw if isinstance(raw, dict) else {}
    shaped = _shape(host, raw)
    if shaped["state"] != "merged" or not shaped["merge_commit"]:
        return {"ok": True, "host": host, "merged": False,
                "reason": f"Azure DevOps did not complete the pull request (it is {raw.get('status') or 'unknown'})"}
    options = raw.get("completionOptions") or {}
    if options.get("squashMerge"):
        return {"ok": True, "host": host, "merged": False, "reason": "Azure DevOps reported a squash; not recorded"}
    return {"ok": True, "host": host, "merged": True, "commit": shaped["merge_commit"],
            "branch_deleted": bool(options.get("deleteSourceBranch")), "branch": shaped["branch"]}
