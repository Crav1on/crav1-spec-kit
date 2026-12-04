#!/usr/bin/env python3
"""Shared pull-request steps for open-pr, merge-pr, pr-status and review-pr (1.158.0).

Read-only, except `match-line --yes`, which writes one Match line in a
spec. It never pushes, posts, merges, completes, votes, logs in, or
prints a token. It never writes claims.md. The rules it follows are
crav1-docs/reference/pr-common.md.

Subcommands, each printing one JSON object:

  parse   --ref <n-or-url> [--remote-url <url>]
          Which host and number a pull request reference names. A branch
          name is not a pull request.
  host    --remote-url <url>
          github, azure, or other, with the org/project/repo parts.
  find    --branch <head> [--base <base>] [--repo <dir>] [--from-json <file>]
          Open pull requests for one head branch. Never picks the newest:
          more than one is `pick: null` with every match listed.
  checks  --ref <n-or-url> [--repo <dir>] [--from-json <file>]
          State, draft, and the checks summed up as passing, failing,
          pending; `blocked` names what stops a merge.
  claim   --root <spec-folder> --branch <branch>
          The In progress: lines in claims.md for that branch. Read-only.
  risks   --root <spec-folder> --branch <head> [--note <text>]...
          The PR body's `### Risks / before merge` lines (1.212.0):
          plan.md's Risks for this branch's tasks, release gates on them,
          and the walk's before-merge notes. Read-only.
  behind  --head <ref> --base <ref> [--repo <dir>]
          Commits the head is behind and ahead of the base, and the
          catch-up advice: merge the base in, never rebase.
  resolve --ref <n-or-url> [--remote-url <url>] [--root <specs-repo>]...
          Which pull request a reference means (1.177.0). A bare number
          (`82`, `pr82`, `PR 82`, `#82`) is looked up in the kit's own
          records first: build-progress files, the merge list, PR notes
          and docs/system/repos.md. One record match wins; a record match
          and a different remote, or several records, is `ask`. Only with
          no record does it fall back to this checkout's remote. `tool`
          is the one CLI the resolved host needs (gh or az). --root may be
          the repo root, docs/specs or a spec folder (1.177.1). A record
          that names `PR <n>` without a URL takes its host from a
          `Code repo:` line or the only docs/system/repos.md row; with no
          host it is `ask`, never the remote.
  branch-check --source <head> [--pr <n>] [--host github|azure]
          [--protect <branch>]... [--keep] [--remote <name>] [--repo <dir>]
          [--from-json <file>]
          Delete or keep the source branch after a merge (1.217.0). It reads
          the open pull requests whose base is that branch. Any one: keep
          it (stacked base). A base branch (main, master, develop,
          release/*, a --protect branch), keep-branch, or a list that could
          not be read: keep it. Otherwise delete it. `flag` is the merge
          flag (`--delete-branch` on GitHub, `--delete-source-branch true`
          or `false` on Azure DevOps); `show` and `ending` are the plain
          lines. It deletes nothing itself.
  match-line --spec <spec.md> --head <branch> [--repo <name>] [--pr <n>]
          [--protect <branch>]... [--merged] [--yes]
          The head's Match `Branch:` line (1.219.0), for any work branch,
          `fix/...` included. A base branch is never added. Without --yes
          it only plans; it is the one subcommand that writes a file.

The interpreter is crav1-docs/reference/running-scripts.md. The canonical
copy lives in skill crav1-open-pr; the other three skills ship a thin copy
that runs it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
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

GITHUB_PR = re.compile(r"^https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pull/(?P<n>\d+)/?(?:[?#].*)?$", re.I)
AZURE_PR = re.compile(
    r"^https?://(?:dev\.azure\.com/(?P<org>[^/]+)|(?P<org2>[^./]+)\.visualstudio\.com)"
    r"/(?P<project>[^/]+)/_git/(?P<repo>[^/]+)/pullrequest/(?P<n>\d+)/?(?:[?#].*)?$",
    re.I,
)
NUMBER = re.compile(r"^(?:#|pr\s*#?|pull request\s+#?)?(?P<n>\d+)$", re.I)
GITHUB_REMOTE = re.compile(r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?$", re.I)
AZURE_REMOTE = re.compile(
    r"(?:dev\.azure\.com[:/](?:v3/)?(?P<org>[^/]+)|(?P<org2>[^./@]+)\.visualstudio\.com(?::v3)?)"
    r"/(?P<project>[^/]+)/(?:_git/)?(?P<repo>[^/]+?)(?:\.git)?/?$",
    re.I,
)
CLAIM_LINE = re.compile(
    r"^In progress:\s*(?P<branch>\S+),\s*(?P<tasks>T?\d+(?:\s*,\s*T?\d+)*),\s*"
    r"(?P<user>.+),\s*since\s+(?P<since>\S.*?)\s*$",
    re.I,
)
REBASE_FREE = "Merge {base} into {head} (git merge {base}), resolve any conflicts, then push. Never rebase."

PASS = {"SUCCESS", "NEUTRAL", "SKIPPED", "PASS", "APPROVED", "SUCCEEDED"}
FAIL = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "FAIL", "REJECTED", "BROKEN"}


_GET: str | None = None  # --get <field> on every subcommand (1.220.0, F4)


def _sync_helpers():
    """The shared --get helpers in crav1-build-walk `repo_sync.py`, or None."""
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "crav1-build-walk" / "scripts" / "repo_sync.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("repo_sync_get_pr", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def emit(payload: dict, status: int = 0) -> int:
    if _GET:
        helpers = _sync_helpers()
        if helpers is not None:
            return helpers.emit_field(payload, _GET, status)
        value = payload
        for part in _GET.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        print(value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False))
        return status
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return status


def host_of(url: str | None) -> dict:
    """github, azure, or other for a remote or pull-request URL."""
    text = (url or "").strip()
    m = GITHUB_PR.match(text) or GITHUB_REMOTE.search(text)
    if m:
        return {"host": "github", "owner": m.group("owner"), "repo": m.group("repo")}
    m = AZURE_PR.match(text) or AZURE_REMOTE.search(text)
    if m:
        org = m.group("org") or m.group("org2")
        return {"host": "azure", "org": org, "project": m.group("project"), "repo": m.group("repo")}
    return {"host": "other" if text else "unknown"}


def same_repo(a: dict, b: dict) -> bool:
    """dev.azure.com/<org> and <org>.visualstudio.com are the same; case and .git are ignored."""
    if a.get("host") != b.get("host") or a.get("host") not in ("github", "azure"):
        return False
    keys = ("owner", "repo") if a["host"] == "github" else ("org", "project", "repo")
    return all((a.get(k) or "").lower().removesuffix(".git") == (b.get(k) or "").lower().removesuffix(".git") for k in keys)


def parse_ref(ref: str, remote_url: str | None = None) -> dict:
    text = (ref or "").strip()
    m = GITHUB_PR.match(text)
    if m:
        out = {"host": "github", "owner": m.group("owner"), "repo": m.group("repo"), "number": int(m.group("n")), "url": text}
    else:
        m = AZURE_PR.match(text)
        if m:
            out = {"host": "azure", "org": m.group("org") or m.group("org2"), "project": m.group("project"),
                   "repo": m.group("repo"), "number": int(m.group("n")), "url": text}
        else:
            m = NUMBER.match(text)
            if not m:
                return {"status": "not-a-pr", "line": f"{text!r} is not a pull request number or URL. A branch name is not a pull request."}
            remote = host_of(remote_url)
            if remote["host"] in ("other", "unknown"):
                return {"status": "needs-remote", "number": int(m.group("n")),
                        "line": "A bare number needs the single git remote, or a gh repo that matches it."}
            out = dict(remote, number=int(m.group("n")))
            out["status"] = "ok"
            return out
    out["status"] = "ok"
    if remote_url:
        remote = host_of(remote_url)
        if remote["host"] in ("github", "azure") and not same_repo(out, remote):
            out["status"] = "mismatch"
            out["line"] = f"PR repository {text} is not this remote ({remote_url}). Name both; do not act across that mismatch."
    return out


def decode_output(raw: bytes | None) -> str:
    """CLI or file bytes as text, safely (1.219.0).

    UTF-8 first (a BOM is dropped). Azure DevOps text on Windows can come as
    cp1252, where an ellipsis is byte 0x85 and strict UTF-8 crashed. That is
    decoded as cp1252, and any byte left undecodable becomes U+FFFD.
    """
    if isinstance(raw, str):
        return raw
    data = raw or b""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _run(cmd: list[str], cwd: str | None = None) -> tuple[int, str, str]:
    exe = shutil.which(cmd[0]) or shutil.which(cmd[0] + ".cmd")
    if not exe:
        return 127, "", f"{cmd[0]} not found"
    proc = subprocess.run([exe] + cmd[1:], cwd=cwd, capture_output=True)
    return proc.returncode, decode_output(proc.stdout), decode_output(proc.stderr)


def _remote_url(repo: str | None) -> str:
    code, out, _ = _run(["git", "remote"], cwd=repo)
    remotes = out.split() if code == 0 else []
    if len(remotes) != 1:
        return ""
    code, out, _ = _run(["git", "remote", "get-url", remotes[0]], cwd=repo)
    return out.strip() if code == 0 else ""


def summarize_find(items: list[dict], branch: str, base: str | None) -> dict:
    rows = []
    for it in items:
        head = it.get("headRefName") or (it.get("sourceRefName") or "").removeprefix("refs/heads/") or branch
        target = it.get("baseRefName") or (it.get("targetRefName") or "").removeprefix("refs/heads/")
        if base and target and target != base:
            continue
        rows.append({"number": it.get("number") or it.get("pullRequestId"), "url": it.get("url") or "",
                     "head": head, "base": target, "draft": bool(it.get("isDraft"))})
    pick = rows[0]["number"] if len(rows) == 1 else None
    if not rows:
        line = f"No open pull request for {branch}" + (f" -> {base}" if base else "") + "."
    elif pick is None:
        line = f"{len(rows)} open pull requests for {branch}; ask which one. Do not pick the newest."
    else:
        line = f"PR {pick} is the one open pull request for {branch}."
    return {"status": "ok", "branch": branch, "base": base, "matches": rows, "pick": pick, "line": line}


def cmd_find(args) -> int:
    if args.from_json:
        items = json.loads(decode_output(Path(args.from_json).read_bytes()))
        items = items.get("value", items) if isinstance(items, dict) else items
        return emit(summarize_find(items, args.branch, args.base))
    host = host_of(_remote_url(args.repo))["host"]
    if host == "github":
        cmd = ["gh", "pr", "list", "--head", args.branch, "--state", "open", "--json", "number,url,headRefName,baseRefName,isDraft"]
        if args.base:
            cmd += ["--base", args.base]
        code, out, err = _run(cmd, cwd=args.repo)
    elif host == "azure":
        cmd = ["az", "repos", "pr", "list", "--source-branch", f"refs/heads/{args.branch}", "--status", "active", "--output", "json"]
        if args.base:
            cmd += ["--target-branch", f"refs/heads/{args.base}"]
        code, out, err = _run(cmd, cwd=args.repo)
    else:
        return emit({"status": "no-host", "branch": args.branch, "line": "The remote is neither GitHub nor Azure DevOps; find the pull request by hand."}, 1)
    if code != 0:
        return emit({"status": "cli-failed", "host": host, "line": (err or out).strip()[:300]}, 1)
    return emit(summarize_find(json.loads(out or "[]"), args.branch, args.base))


# 1.217.0: the source branch after a merge. Deleted, except a branch another
# open pull request uses as its base, a base branch, or one the user keeps.
BASE_BRANCHES = ("main", "master", "develop")
DELETE_FLAG = {"github": "--delete-branch", "azure": "--delete-source-branch true"}
KEEP_FLAG = {"github": "", "azure": "--delete-source-branch false"}


def is_base_branch(branch: str, protect: list[str] | None = None) -> bool:
    name = (branch or "").removeprefix("refs/heads/")
    return name in BASE_BRANCHES or name.startswith("release/") or name in set(protect or [])


# ---------- the head's Match `Branch:` line (1.219.0) ----------

MATCH_BRANCH = re.compile(r"^(?P<lead>- )?Branch: (?P<body>.+?)\s*$")
PR_MARK = re.compile(r"\s*\(PR \d+(?:, [^)]*)?\)")


def _entry_key(body: str) -> tuple[str, str]:
    """(repo, branch) of one Branch entry; the repo is empty when the entry has none."""
    words = body.split(" (", 1)[0].split()
    if len(words) >= 2:
        return words[0], words[1]
    return "", words[0] if words else ""


def match_branch_update(text: str, head: str, repo: str | None = None, pr: int | None = None,
                        protect: list[str] | None = None, merged: bool = False) -> tuple[str, str]:
    """Add or mark the head's Match `Branch:` line in a spec (1.219.0).

    Any work branch counts, `fix/...` included, not only `feat/` and `spec/`.
    A base branch is never added (`base`). The head's own line gets ` (PR <n>)`
    (an older PR mark is replaced), or ` (PR <n>, merged)` with `merged`
    (1.222.0: git or the host shows the merge). A new line goes in sorted place (repo, then
    branch), as the first line under `## Match` when there is no Branch line,
    and `## Match` is added at the end when it is missing. Returns the new
    text and `added`, `pr-set`, `already` or `base`.
    """
    head = (head or "").removeprefix("refs/heads/")
    if not head or is_base_branch(head, protect):
        return text, "base"
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().lower() == "## match"), None)
    mark = f" (PR {pr}, merged)" if pr and merged else (f" (PR {pr})" if pr else "")
    entry = f"- Branch: {repo + ' ' if repo else ''}{head}{mark}"
    if start is None:
        body = text.rstrip("\r\n")
        return f"{body}{nl}{nl}## Match{nl}{nl}{entry}{nl}", "added"
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    branch_rows = []
    for j in range(start + 1, end):
        m = MATCH_BRANCH.match(lines[j])
        if m:
            branch_rows.append((j, m))
    for j, m in branch_rows:
        key_repo, key_branch = _entry_key(m.group("body"))
        if key_branch == head and (not repo or not key_repo or key_repo == repo):
            if not pr:
                return text, "already"
            body = re.sub(r"^\s*merged\b", "", PR_MARK.sub("", m.group("body")).rstrip()).rstrip() + mark
            new = f"{m.group('lead') or ''}Branch: {body}"
            if new == lines[j]:
                return text, "already"
            lines[j] = new
            return nl.join(lines) + (nl if text.endswith(("\n", "\r\n")) else ""), "pr-set"
    want = ((repo or "").lower(), head.lower())
    if branch_rows:
        at = branch_rows[-1][0] + 1
        for j, m in branch_rows:
            key = tuple(part.lower() for part in _entry_key(m.group("body")))
            if key > want:
                at = j
                break
    else:
        at = start + 1
        while at < end and not lines[at].strip():
            at += 1
        if at == start + 1:
            lines.insert(at, "")
            at += 1
    lines.insert(at, entry)
    return nl.join(lines) + (nl if text.endswith(("\n", "\r\n")) or not text else ""), "added"


def cmd_match_line(args) -> int:
    spec = Path(args.spec)
    if not spec.is_file():
        return emit({"ok": False, "error": "spec", "detail": f"no spec file {args.spec}"}, 2)
    before = spec.read_bytes().decode("utf-8")
    merged = bool(getattr(args, "merged", False))
    after, status = match_branch_update(before, args.head, args.repo, args.pr, args.protect, merged=merged)
    out = {"ok": True, "status": status, "head": args.head, "written": False}
    if status == "base":
        out["line"] = f"{args.head} is a base branch; no Match line is written for it."
        return emit(out)
    if status == "already":
        out["line"] = f"Match: {args.head} is already listed."
        return emit(out)
    if not args.yes:
        out["line"] = "Planned only. Run again with --yes to write the Match line."
        return emit(out)
    spec.write_bytes(after.encode("utf-8"))
    out["written"] = True
    said = f"PR {args.pr}, merged" if merged and args.pr else f"PR {args.pr}"
    out["line"] = (f"Match: added {args.head}{f' ({said})' if args.pr else ''}." if status == "added"
                   else f"Match: {args.head} now names {said}.")
    return emit(out)


def stacked_on(items: list[dict], source: str, merging: int | None = None) -> list[dict]:
    """Open pull requests whose base (target) branch is the source branch."""
    rows = []
    for it in items:
        status = (it.get("state") or it.get("status") or "open").lower()
        if status not in ("open", "active"):
            continue
        target = it.get("baseRefName") or (it.get("targetRefName") or "").removeprefix("refs/heads/")
        number = it.get("number") or it.get("pullRequestId")
        if target != source or (merging is not None and number == merging):
            continue
        head = it.get("headRefName") or (it.get("sourceRefName") or "").removeprefix("refs/heads/")
        rows.append({"number": number, "url": it.get("url") or "", "head": head})
    return rows


def plan_source_branch(source: str, host: str, items: list[dict] | None, merging: int | None = None,
                       protect: list[str] | None = None, keep: bool = False, why: str = "",
                       remote: str = "origin") -> dict:
    """Delete or keep the source branch after the merge, with the plain lines to say.

    `items` is the list of open pull requests read from the host; None means
    it could not be read, and then the branch is kept.
    """
    source = (source or "").removeprefix("refs/heads/")
    stacked: list[dict] = []
    if keep:
        reason = "asked"
        because = "you asked to keep it"
    elif is_base_branch(source, protect):
        reason = "base-branch"
        because = "it is a base branch, not a work branch"
    elif items is None:
        reason = "not-checked"
        because = ("the open pull requests could not be read, so it is not known whether one uses it as its base"
                   + (f" ({why})" if why else ""))
    else:
        stacked = stacked_on(items, source, merging)
        if stacked:
            reason = "stacked-base"
            names = [f"PR {s['number']}" + (f" ({s['head']})" if s["head"] else "") for s in stacked]
            if len(names) == 1:
                because = f"{names[0]} is still open and uses it as its base"
            else:
                listed = ", ".join(names[:-1]) + " and " + names[-1]
                because = f"{listed} are still open and use it as their base"
        else:
            reason = "none"
            because = ""
    action = "keep" if reason != "none" else "delete"
    flags = DELETE_FLAG if action == "delete" else KEEP_FLAG
    out = {"status": "ok", "host": host, "source": source, "action": action, "reason": reason,
           "stacked": stacked, "flag": flags.get(host, "")}
    if action == "delete":
        out["show"] = f"Branch: delete {source} after the merge."
        out["ending"] = f"Branch: deleted {source} after the merge."
        out["ending_if_still_there"] = (f"Branch: {source} is still on {remote}; the host did not delete it. "
                                        f"Delete it by hand: git push {remote} --delete {source}")
    else:
        out["show"] = f"Branch: keep {source}, because {because}."
        out["ending"] = f"Branch: kept {source}, because {because}."
        if reason == "stacked-base":
            which = ("that pull request merges or moves" if len(stacked) == 1
                     else "those pull requests merge or move")
            out["ending"] += f" Delete it after {which} to another base."
    return out


def cmd_source_branch(args) -> int:
    host = args.host
    if not host:
        host = host_of(_remote_url(args.repo))["host"]
    if host not in ("github", "azure") and not args.from_json:
        out = plan_source_branch(args.source, host, None, args.pr, args.protect, args.keep,
                                 "the remote is neither GitHub nor Azure DevOps", args.remote)
        return emit(out)
    items, why = None, ""
    if args.from_json:
        raw = json.loads(decode_output(Path(args.from_json).read_bytes()))
        items = raw.get("value", raw) if isinstance(raw, dict) else raw
    elif not args.keep and not is_base_branch(args.source, args.protect):
        if host == "github":
            cmd = ["gh", "pr", "list", "--base", args.source, "--state", "open",
                   "--json", "number,url,headRefName,baseRefName"]
        else:
            cmd = ["az", "repos", "pr", "list", "--target-branch", f"refs/heads/{args.source}",
                   "--status", "active", "--output", "json"]
        code, out, err = _run(cmd, cwd=args.repo)
        if code == 0:
            items = json.loads(out or "[]")
        else:
            why = _first_line(err or out) or f"{cmd[0]} failed"
    return emit(plan_source_branch(args.source, host, items, args.pr, args.protect, args.keep, why, args.remote))


def _state_of(raw: str | None) -> str:
    s = (raw or "").upper()
    return {"ACTIVE": "OPEN", "COMPLETED": "MERGED", "ABANDONED": "CLOSED"}.get(s, s)


def summarize_checks(view: dict) -> dict:
    """Sum up a gh pr view JSON (statusCheckRollup) or an Azure policy list."""
    passing, failing, pending = [], [], []
    for c in view.get("statusCheckRollup") or []:
        name = c.get("name") or c.get("context") or "check"
        verdict = (c.get("conclusion") or c.get("state") or "").upper()
        status = (c.get("status") or "").upper()
        if verdict in PASS:
            passing.append(name)
        elif verdict in FAIL:
            failing.append(name)
        elif status in ("COMPLETED",) and not verdict:
            passing.append(name)
        else:
            pending.append(name)
    for p in view.get("policies") or []:
        name = ((p.get("configuration") or {}).get("type") or {}).get("displayName") or p.get("name") or "policy"
        verdict = (p.get("status") or "").upper()
        if verdict in ("APPROVED", "NOTAPPLICABLE"):
            passing.append(name)
        elif verdict in ("REJECTED", "BROKEN"):
            failing.append(name)
        else:
            pending.append(name)
    state = _state_of(view.get("state") or view.get("status"))
    draft = bool(view.get("isDraft"))
    blocked = []
    if state != "OPEN":
        blocked.append(f"state is {state or 'unknown'}")
    if failing:
        blocked.append("failing: " + ", ".join(failing))
    if pending:
        blocked.append("pending: " + ", ".join(pending))
    review = (view.get("reviewDecision") or "").upper()
    if review in ("CHANGES_REQUESTED", "REVIEW_REQUIRED"):
        blocked.append("review: " + review.lower())
    merge_state = (view.get("mergeStateStatus") or "").upper()
    if merge_state == "BEHIND":
        blocked.append("behind the base: " + REBASE_FREE.format(base=view.get("baseRefName") or "<base>", head=view.get("headRefName") or "<head>"))
    if (view.get("mergeable") or "").upper() == "CONFLICTING":
        blocked.append("conflicts: " + REBASE_FREE.format(base=view.get("baseRefName") or "<base>", head=view.get("headRefName") or "<head>"))
    return {"status": "ok", "state": state, "draft": draft, "passing": passing, "failing": failing,
            "pending": pending, "review": review.lower() or None, "blocked": blocked,
            "line": f"{len(passing)} passing, {len(failing)} failing, {len(pending)} pending" + ("" if state == "OPEN" else f"; {state}")}


def azure_org(ref: dict, repo: str | None = None) -> str | None:
    """The Azure DevOps organization URL for `az` (1.199.0).

    From the PR URL or the git remote (`parse_ref` already has it), else the
    `docs/system/repos.md` route that `ado_threads.py` uses (skill
    crav1-review-pr). None when neither names one; az then uses its defaults.
    """
    if ref.get("org"):
        return f"https://dev.azure.com/{ref['org']}"
    try:
        import importlib.util
        path = Path(__file__).resolve().parents[2] / "crav1-review-pr" / "scripts" / "ado_threads.py"
        spec = importlib.util.spec_from_file_location("ado_threads_for_pr_common", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        found = mod.repos_md_route(Path(repo or ".").resolve(), ref.get("repo"))
        return found.get("org")
    except Exception:  # noqa: BLE001 - no route: az falls back to its defaults
        return None


def cmd_checks(args) -> int:
    if args.from_json:
        return emit(summarize_checks(json.loads(decode_output(Path(args.from_json).read_bytes()))))
    ref = parse_ref(args.ref, _remote_url(args.repo))
    if ref.get("status") not in ("ok",):
        return emit(ref, 1)
    if ref["host"] == "github":
        code, out, err = _run(["gh", "pr", "view", args.ref, "--json",
                               "number,url,state,isDraft,baseRefName,headRefName,mergeable,mergeStateStatus,reviewDecision,statusCheckRollup"], cwd=args.repo)
        if code != 0:
            return emit({"status": "cli-failed", "host": "github", "line": (err or out).strip()[:300]}, 1)
        return emit(summarize_checks(json.loads(out)))
    org = azure_org(ref, args.repo)
    org_args = ["--organization", org] if org else []
    code, out, err = _run(["az", "repos", "pr", "show", "--id", str(ref["number"]), "--detect", "false", "--output", "json", *org_args], cwd=args.repo)
    if code != 0:
        return emit({"status": "cli-failed", "host": "azure", "line": (err or out).strip()[:300]}, 1)
    view = json.loads(out)
    code, pol, _ = _run(["az", "repos", "pr", "policy", "list", "--id", str(ref["number"]), "--detect", "false", "--output", "json", *org_args], cwd=args.repo)
    view["policies"] = json.loads(pol) if code == 0 and pol.strip() else []
    return emit(summarize_checks(view))


def claims_for(text: str, branch: str) -> list[dict]:
    rows = []
    for raw in text.splitlines():
        m = CLAIM_LINE.match(raw.strip())
        if m and m.group("branch") == branch:
            tasks = ["T" + t.strip().lstrip("Tt") for t in m.group("tasks").split(",")]
            rows.append({"branch": branch, "tasks": tasks, "user": m.group("user").strip(), "since": m.group("since")})
    return rows


def cmd_claim(args) -> int:
    path = Path(args.root) / "claims.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    rows = claims_for(text, args.branch)
    line = (f"{args.branch} is claimed: " + "; ".join(f"{', '.join(r['tasks'])} by {r['user']} since {r['since']}" for r in rows)) if rows else f"No claim for {args.branch}."
    return emit({"status": "ok", "branch": args.branch, "claims": rows, "line": line,
                 "note": "Read-only. /crav1-build-walk writes and clears claims.md; the PR skills never do."})


def cmd_behind(args) -> int:
    code, out, err = _run(["git", "rev-list", "--left-right", "--count", f"{args.base}...{args.head}"], cwd=args.repo)
    if code != 0:
        return emit({"status": "git-failed", "line": (err or out).strip()[:300]}, 1)
    behind, ahead = (int(x) for x in out.split())
    advice = REBASE_FREE.format(base=args.base, head=args.head) if behind else ""
    return emit({"status": "ok", "head": args.head, "base": args.base, "behind": behind, "ahead": ahead, "advice": advice,
                 "line": f"{args.head} is {behind} behind and {ahead} ahead of {args.base}." + (" " + advice if advice else "")})


# ---------- the Azure DevOps 4,000-character description (1.176.0) ----------

ADO_LIMIT = 4000
SHORTENED = "Task lines were shortened to fit."
_TASK_LINE = re.compile(r"^\s*[-*]\s+T\d+\b")


def _in_risks(lines: list[str]) -> set[int]:
    """Indexes of the lines under a Risks heading (`### Risks / before merge`). They are never task lines (1.219.0)."""
    inside = False
    out: set[int] = set()
    for i, line in enumerate(lines):
        if line.startswith("#"):
            inside = "risk" in line.lstrip("#").strip().lower()
            continue
        if inside:
            out.add(i)
    return out


def _task_lines(lines: list[str]) -> list[int]:
    """Indexes of the task lines: `- T#` bullets, else the bullets under `### Tasks`.

    A `- T5 ...` bullet under the Risks part is a risk, not a task line; it is never shortened.
    """
    risks = _in_risks(lines)
    found = [i for i, line in enumerate(lines) if _TASK_LINE.match(line) and i not in risks]
    if found:
        return found
    inside = False
    for i, line in enumerate(lines):
        if line.startswith("#"):
            inside = line.lstrip("#").strip().lower() == "tasks"
            continue
        if inside and line.lstrip().startswith(("- ", "* ")):
            found.append(i)
    return found


def _first_sentence(line: str) -> str:
    return re.split(r"(?<=[.!?])\s+(?=[A-Z`])", line, maxsplit=1)[0].rstrip()


def _cut_words(line: str, room: int) -> str:
    if len(line) <= room:
        return line
    cut = line[:room]
    return (cut.rsplit(" ", 1)[0] if " " in cut else cut).rstrip(" ,;:.")


def fit_body(text: str, limit: int = ADO_LIMIT) -> dict:
    """A guard for a PR description over `limit` characters (format B, 1.176.0).

    Only the task lines give way: first to the task name (the first
    sentence), then cut at a word. A plain `Task lines were shortened to
    fit.` line follows them. No link and no overflow comment is added; the
    summary, Verified and the work-item mention stay as written.
    """
    body = str(text or "").replace("\r\n", "\n")
    steps: list[str] = []

    def fits(value: str) -> bool:
        return len(value) <= limit

    if fits(body):
        return {"body": body, "length": len(body), "limit": limit, "fits": True, "trimmed": steps}
    lines = body.split("\n")
    tasks = _task_lines(lines)
    if tasks:
        for i in tasks:
            lines[i] = _first_sentence(lines[i])
        lines.insert(tasks[-1] + 1, SHORTENED)
        steps.append("task-names")
        body = "\n".join(lines)
        if not fits(body):
            over = len(body) - limit
            longest = max(len(lines[i]) for i in tasks)
            room = longest
            while over > 0 and room > 20:
                room -= 10
                over = len(body) - limit - sum(max(0, len(lines[i]) - room) for i in tasks)
            for i in tasks:
                lines[i] = _cut_words(lines[i], room)
            steps.append("task-cut")
            body = "\n".join(lines)
    return {"body": body, "length": len(body), "limit": limit, "fits": fits(body), "trimmed": steps}


# ---------- risks and before-merge notes for the PR body (1.212.0) ----------

RISKS_HEADING = "### Risks / before merge"
_TASK_ROW = re.compile(r"^\s*-\s*\[[ xX]\]\s*\**\s*T(\d+)\b(.*)$")
_ON_BRANCH = re.compile(r"\((?:branch|map):\s*`?([^)`\s]+)`?\s*\)", re.I)
_AFTER_RELEASE = re.compile(r"\(after-release:\s*([^)\s]+)\s*\)", re.I)
_T_ID = re.compile(r"\bT(\d+)\b")


def _branch_tasks(root: Path, branch: str) -> tuple[set[int], dict[int, str]]:
    """The task ids on this branch (tasks.md marks and its progress header), and every task line."""
    ids: set[int] = set()
    rests: dict[int, str] = {}
    tasks = root / "tasks.md"
    if tasks.is_file():
        for line in tasks.read_text(encoding="utf-8").splitlines():
            match = _TASK_ROW.match(line)
            if not match:
                continue
            rests[int(match.group(1))] = match.group(2)
            named = _ON_BRANCH.search(match.group(2))
            if named and named.group(1) == branch:
                ids.add(int(match.group(1)))
    progress = root / "build-progress" / f"{(branch or '').replace('/', '--')}.md"
    if progress.is_file():
        head = progress.read_text(encoding="utf-8").split("\n- Step:", 1)[0]
        listed = re.search(r"^Tasks:\s*(.*)$", head, re.M)
        if listed:
            ids.update(int(n) for n in _T_ID.findall(listed.group(1)))
    return ids, rests


def plan_risks(plan_text: str) -> list[str]:
    """The bullets under plan.md's `## Risks`, in order. An empty `- ` is not a risk."""
    lines: list[str] = []
    inside = False
    for line in (plan_text or "").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "risks"
            continue
        if not inside:
            continue
        match = re.match(r"^\s*[-*]\s+(.*\S)\s*$", line)
        if match:
            lines.append(match.group(1))
        elif lines and line.startswith("  ") and line.strip():
            lines[-1] += " " + line.strip()
    return lines


def split_risks(root: Path, branch: str) -> tuple[list[str], list[str]]:
    """plan.md `## Risks` bullets: (the ones that name a task on this branch, the rest)."""
    root = Path(root)
    ids, _rests = _branch_tasks(root, branch)
    plan = root / "plan.md"
    mine: list[str] = []
    other: list[str] = []
    for risk in plan_risks(plan.read_text(encoding="utf-8") if plan.is_file() else ""):
        named = {int(n) for n in _T_ID.findall(risk)}
        (mine if ids and named & ids else other).append(" ".join(risk.split()))
    return mine, other


def risk_lines(root: Path, branch: str, notes: list[str] | None = None) -> list[str]:
    """Risks and before-merge notes for one branch's pull request body (1.212.0).

    1.219.0: only plan.md `## Risks` bullets that name a task on this branch,
    a release gate `(after-release: <branch>)` on a task on this branch, and
    the walk's own before-merge notes (`notes`). The other risks (slice-wide,
    or other branches' tasks) are not in the body at all, not even as a
    count: `other_risks` gives them for the chat. Read-only.
    """
    root = Path(root)
    ids, rests = _branch_tasks(root, branch)
    out: list[str] = []
    seen: set[str] = set()

    def add(text: str) -> None:
        text = " ".join(str(text or "").split())
        if text and text.casefold() not in seen:
            seen.add(text.casefold())
            out.append(text)

    mine, _other = split_risks(root, branch)
    for risk in mine:
        add(risk)
    for number in sorted(ids):
        gate = _AFTER_RELEASE.search(rests.get(number, ""))
        if gate:
            add(f"T{number} waits for the first release to {gate.group(1)} and a prod yes.")
    for note in notes or []:
        add(note)
    return out


def other_risks(root: Path, branch: str) -> list[str]:
    """The plan risks that are not this pull request's: shown in the chat, never in the body (1.219.0)."""
    return split_risks(root, branch)[1]


def risks_section(lines: list[str]) -> str | None:
    if not lines:
        return None
    return RISKS_HEADING + "\n" + "\n".join(f"- {line}" for line in lines)


def cmd_risks(args) -> int:
    root = Path(args.root)
    if not root.is_dir():
        return emit({"ok": False, "error": "root", "detail": f"no spec folder {root}"}, 2)
    lines = risk_lines(root, args.branch, args.note)
    chat = other_risks(root, args.branch)
    chat_line = None
    if chat:
        noun = "risk" if len(chat) == 1 else "risks"
        chat_line = (f"Not in the pull request body: {len(chat)} other {noun} in plan.md "
                     f"{'covers' if len(chat) == 1 else 'cover'} the rest of the slice: " + " ".join(chat))
    return emit({"ok": True, "branch": args.branch, "lines": lines, "section": risks_section(lines),
                 "chat": chat, "chat_line": chat_line})


def limit_of(out: dict) -> int:
    return int(out["limit"])


def cmd_fit(args) -> int:
    path = Path(args.body)
    text = path.read_text(encoding="utf-8-sig")
    out = fit_body(text, args.limit)
    if args.text:
        if not out["fits"]:
            print(f"Still {out['length']} characters after trimming; the limit is {limit_of(out)}.", file=sys.stderr)
            return 2
        sys.stdout.write(out["body"])
        return 0
    if not args.show:
        out.pop("body")
    return emit({"ok": out["fits"], **out}, 0 if out["fits"] else 2)


# ---------- resolve a pull request reference from the kit's records (1.177.0) ----------

PR_URL_ANY = re.compile(
    r"https?://(?:github\.com/[^/\s]+/[^/\s]+/pull/\d+"
    r"|(?:dev\.azure\.com/[^/\s]+|[^./\s]+\.visualstudio\.com)/[^/\s]+/_git/[^/\s]+/pullrequest/\d+)",
    re.I,
)
PR_NOTE_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}-pr-(?P<repo>.+)-(?P<n>\d+)\.md$", re.I)
TOOL = {"github": "gh", "azure": "az"}


def _url_key(info: dict) -> tuple:
    keys = ("owner", "repo") if info.get("host") == "github" else ("org", "project", "repo")
    return (info.get("host"),) + tuple((info.get(k) or "").lower().removesuffix(".git") for k in keys) + (info.get("number"),)


def _repos_rows(root: Path) -> dict:
    """{repo name (lower): URL} from docs/system/repos.md."""
    path = root / "docs" / "system" / "repos.md"
    rows: dict = {}
    if not path.is_file():
        return rows
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        cells = [c.strip().strip("`") for c in raw.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[0] or cells[0].lower() in ("repo", "---") or set(cells[0]) <= {"-", ":"}:
            continue
        url = next((c for c in cells if c.lower().startswith(("http://", "https://", "git@"))), "")
        if url:
            rows[cells[0].lower()] = url
    return rows


def _pr_url_for(repo_url: str, number: int) -> str:
    info = host_of(repo_url)
    if info["host"] == "github":
        return f"https://github.com/{info['owner']}/{info['repo'].removesuffix('.git')}/pull/{number}"
    if info["host"] == "azure":
        return f"https://dev.azure.com/{info['org']}/{info['project']}/_git/{info['repo'].removesuffix('.git')}/pullrequest/{number}"
    return ""


def record_files(root: Path) -> list[tuple[str, Path]]:
    """(kind, path) for every record a bare number is looked up in."""
    out: list[tuple[str, Path]] = []
    specs = root / "docs" / "specs"
    if specs.is_dir():
        for slug in sorted(p for p in specs.iterdir() if p.is_dir() and not p.name.startswith("_")):
            for path in sorted((slug / "build-progress").glob("**/*.md")) if (slug / "build-progress").is_dir() else []:
                out.append(("build-progress", path))
            for name in ("build-map.md", "walk-progress.md"):
                if (slug / name).is_file():
                    out.append(("merge list", slug / name))
    notes = root / "docs" / "notes"
    if notes.is_dir():
        for path in sorted(notes.glob("**/*.md")):
            if PR_NOTE_NAME.match(path.name):
                out.append(("PR note", path))
    return out


_TASK_STATE = None


def task_state_mod():
    """skill crav1-tasks-ready-to-build scripts/task_state.py: pr_of and named_prs (1.222.0)."""
    global _TASK_STATE
    if _TASK_STATE is None:
        import importlib.util
        path = Path(__file__).resolve().parents[2] / "crav1-tasks-ready-to-build" / "scripts" / "task_state.py"
        spec = importlib.util.spec_from_file_location("task_state_pc", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _TASK_STATE = mod
    return _TASK_STATE


def record_names_pr(kind: str, text: str, number: int) -> bool:
    """A record names PR <number> (1.222.0).

    A walk record (build-progress) only through its own PR field
    (task_state.pr_of), never a task title. A merge list or a note line by
    line (task_state.named_prs).
    """
    ts = task_state_mod()
    if kind == "build-progress":
        return ts.pr_of(text) == int(number)
    return any(int(number) in ts.named_prs(line) for line in (text or "").splitlines())


REPO_FIELD = re.compile(r"^(?:Code repo|Repo):\s*`?([^`\s]+)`?\s*$", re.M | re.I)


def repo_root_of(path: Path) -> Path:
    """The specs repo root for a repo root, docs/specs, or a spec folder (1.177.1)."""
    here = Path(path).resolve()
    for p in (here, *here.parents):
        if (p / "docs" / "specs").is_dir() or (p / "docs" / "notes").is_dir() or (p / "docs" / "system" / "repos.md").is_file():
            return p
    return here


def _record_repo_url(text: str, repos: dict) -> str:
    """The code repo URL a record points at (1.177.1).

    A `Code repo:` or `Repo:` line (a URL, or a repos.md name), else the one
    row of docs/system/repos.md when there is exactly one. Empty when the
    host cannot be worked out.
    """
    m = REPO_FIELD.search(text or "")
    if m:
        value = m.group(1).strip()
        if host_of(value)["host"] in ("github", "azure"):
            return value
        if value.lower().removesuffix(".git") in repos:
            return repos[value.lower().removesuffix(".git")]
    if len(repos) == 1:
        return next(iter(repos.values()))
    return ""


def _branch_of(text: str, path: Path) -> str:
    m = re.search(r"^Branch:\s*(\S+)", text or "", re.M)
    return m.group(1) if m else path.stem.replace("--", "/")


def record_candidates(roots: list[Path], number: int, unhosted: list | None = None) -> list[dict]:
    """Every pull request numbered `number` that the kit's records name, one per URL.

    A record that names `PR <n>` without a URL gets its URL from the record's
    code repo (_record_repo_url, 1.177.1). When that cannot be worked out the
    record goes to `unhosted` instead.
    """
    found: dict = {}
    for root in [repo_root_of(r) for r in roots]:
        repos = _repos_rows(root)
        for kind, path in record_files(root):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = path.relative_to(root).as_posix()
            urls = []
            for raw in PR_URL_ANY.findall(text):
                ref = parse_ref(raw)
                if ref.get("status") == "ok" and ref.get("number") == number:
                    urls.append(ref)
            if kind == "PR note":
                m = PR_NOTE_NAME.match(path.name)
                if int(m.group("n")) == number and m.group("repo").lower() in repos:
                    built = _pr_url_for(repos[m.group("repo").lower()], number)
                    if built:
                        urls.append(parse_ref(built))
            elif not urls and record_names_pr(kind, text, number):
                built = _pr_url_for(_record_repo_url(text, repos), number)
                if built:
                    urls.append(parse_ref(built))
                elif unhosted is not None:
                    label = (f"build-progress for {_branch_of(text, path)}" if kind == "build-progress" else rel)
                    unhosted.append({"number": number, "host": None, "url": None, "tool": None,
                                     "sources": [rel], "label": f"PR {number} is in {label}"})
            for ref in urls:
                key = _url_key(ref)
                row = found.setdefault(key, {"host": ref["host"], "number": number, "url": ref["url"],
                                             "repo": ref.get("repo"), "tool": TOOL.get(ref["host"]), "sources": []})
                if rel not in row["sources"]:
                    row["sources"].append(rel)
    return list(found.values())


def _default_roots(repo: str | None) -> list[Path]:
    here = Path(repo or ".").resolve()
    for p in (here, *here.parents):
        if (p / "docs" / "specs").is_dir() or (p / "docs" / "notes").is_dir():
            return [p]
    return [here]


NO_CODE = re.compile(r"(?i)\bno code\b|\bspecs?\b(?: repo| only)?$|^specs?\b|\bdocs? only\b|^docs?\b|\bdocumentation\b")


def _repos_table(root: Path) -> list[dict]:
    """Every repos.md row with a URL: name, purpose and URL (1.197.0)."""
    path = root / "docs" / "system" / "repos.md"
    rows: list[dict] = []
    if not path.is_file():
        return rows
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        cells = [c.strip().strip("`") for c in raw.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[0] or cells[0].lower() in ("repo", "---") or set(cells[0]) <= {"-", ":"}:
            continue
        url = next((c for c in cells if c.lower().startswith(("http://", "https://", "git@"))), "")
        if url:
            rows.append({"name": cells[0], "purpose": cells[1] if len(cells) > 1 else "", "url": url})
    return rows


def _code_rows_elsewhere(roots: list[Path], remote_url: str | None) -> list[dict] | None:
    """The code repos to ask about when this checkout holds no code (1.197.0).

    None when this checkout may hold the pull request: no repos.md, or this
    remote's row has code. A list (maybe empty) when this remote's row says
    it has no code (purpose such as `specs`, `no code`), or the remote is
    not a listed repo while other rows are.
    """
    remote = host_of(remote_url)
    for root in roots:
        rows = _repos_table(root)
        if not rows:
            continue
        own = [r for r in rows if remote.get("host") and same_repo(host_of(r["url"]), remote)]
        if own and not any(NO_CODE.search(r["purpose"].strip()) for r in own):
            return None
        others = [r for r in rows if r not in own and not NO_CODE.search(r["purpose"].strip())
                  and host_of(r["url"]).get("host") in TOOL]
        return others
    return None


def resolve_ref(ref: str, remote_url: str | None = None, roots: list[Path] | None = None,
                remote_has_pr: bool = False, probe=None) -> dict:
    """Which pull request `ref` means: the kit's records first, the remote last (1.177.0).

    The remote is a candidate beside a record only when `remote_has_pr` says
    this checkout's host already showed a pull request with that number.
    When this checkout holds no code (1.197.0), `probe` checks each code repo
    in repos.md read-only; with no probe the script never asks a host.
    """
    text = (ref or "").strip()
    if GITHUB_PR.match(text) or AZURE_PR.match(text):
        out = parse_ref(text, remote_url)
        out["source"] = "url"
        out["tool"] = TOOL.get(out.get("host"))
        if out["status"] == "ok":
            out["line"] = f"PR {out['number']} is {out['url']}; use {out['tool']}."
        else:
            # A full URL names its host; the review reads it from the records or repos.md.
            out["line"] = out.get("line", "") + f" The URL names its host; use {out['tool']} for it."
        return out
    m = NUMBER.match(text)
    if not m:
        return {"status": "not-a-pr", "line": f"{text!r} is not a pull request number or URL. A branch name is not a pull request."}
    number = int(m.group("n"))
    unhosted: list = []
    cands = record_candidates(roots or [], number, unhosted)
    remote = host_of(remote_url)
    if not cands and unhosted:
        # 1.177.1: a record names the PR but not its host. Ask; never fall
        # back to this checkout's remote, which may be another host.
        first = unhosted[0]
        return {"status": "ask", "number": number, "candidates": unhosted, "tool": None,
                "line": f"{first['label']}, but its host isn't recorded. Ask for the pull request URL; "
                        "do not name or install a CLI until the host is known."}
    remote_pr = None
    if remote["host"] in ("github", "azure"):
        remote_pr = _pr_url_for(remote_url or "", number)
    if len(cands) == 1:
        c = cands[0]
        if remote_pr and remote_has_pr and not same_repo(parse_ref(c["url"]), host_of(remote_url)):
            options = [dict(c, label=f"PR {number} in the kit's records ({', '.join(c['sources'])})"),
                       {"host": remote["host"], "number": number, "url": remote_pr, "repo": remote.get("repo"),
                        "tool": TOOL.get(remote["host"]), "sources": ["this checkout's git remote"],
                        "label": f"PR {number} on this checkout's remote"}]
            return {"status": "ask", "number": number, "candidates": options,
                    "line": f"PR {number} could be {c['url']} (the kit's records) or {remote_pr} (this checkout's remote). Ask which one."}
        return {"status": "ok", "source": "records", **c,
                "line": f"PR {number} is {c['url']}, from {', '.join(c['sources'])}; use {c['tool']}."}
    if len(cands) > 1:
        return {"status": "ask", "number": number, "candidates": cands,
                "line": f"The kit's records name {len(cands)} pull requests numbered {number}: "
                        + "; ".join(c["url"] for c in cands) + ". Ask which one."}
    elsewhere = _code_rows_elsewhere(roots or [], remote_url) if not remote_has_pr else None
    if elsewhere:
        # 1.197.0: this checkout holds no code. Check each code repo read-only; one match is it.
        cands = []
        for row in elsewhere:
            url = _pr_url_for(row["url"], number)
            info = parse_ref(url) if url else {}
            cands.append({"host": info.get("host"), "number": number, "url": url, "repo": row["name"],
                          "tool": TOOL.get(info.get("host")), "sources": ["docs/system/repos.md"],
                          "label": f"PR {number} in {row['name']}"})
        found = []
        if probe is not None:
            for cand in cands:
                try:
                    hit = probe(parse_ref(cand["url"]))
                except Exception:  # a host that cannot be read is no match
                    hit = None
                if hit:
                    found.append(cand)
        if len(found) == 1:
            c = found[0]
            return {"status": "ok", "source": "host-check", **c,
                    "line": f"PR {number} is {c['url']}, the one code repo whose host has it; use {c['tool']}."}
        names = ", ".join(c["repo"] for c in cands)
        return {"status": "ask", "number": number, "candidates": cands, "tool": None,
                "line": f"No kit record names PR {number}, and this checkout holds no code. Ask which repo it is in: {names}. "
                        "Do not name or install a CLI until the host is known."}
    if remote_pr:
        return {"status": "ok", "source": "remote", "host": remote["host"], "number": number, "url": remote_pr,
                "repo": remote.get("repo"), "tool": TOOL.get(remote["host"]), "candidates": [],
                "line": f"No kit record names PR {number}; using this checkout's remote: {remote_pr}; use {TOOL.get(remote['host'])}."}
    return {"status": "needs-remote", "number": number, "candidates": [],
            "line": f"No kit record names PR {number} and this checkout has no single GitHub or Azure DevOps remote. Ask for the pull request URL."}


# 1.179.0: how long a host CLI may take; `gh` 8 s. 1.222.0: `az` 10 s (it was
# 20), so the ready check and `next` never wait minutes on a host.
# CRAV1_HOST_TIMEOUT overrides both.
HOST_TIMEOUT = {"github": 8, "azure": 10}

# 1.222.0: after one host call gets no answer, the rest of this run (this
# process) uses the recorded state instead of waiting again. Kept in
# sys.modules so every copy of this module that a script loads shares it.
HOST_FALLBACK_LINE = "Host not reached, used the recorded state."


def _reach():
    import types
    state = sys.modules.get("crav1_host_reach")
    if state is None:
        state = types.ModuleType("crav1_host_reach")
        state.down = False
        state.scoped = False
        sys.modules["crav1_host_reach"] = state
    return state


def host_run_begin() -> None:
    """The ready check or `next` starts a run: ask the host again, once (1.222.0)."""
    state = _reach()
    state.down = False
    state.scoped = True


def host_run_end() -> None:
    _reach().scoped = False


def host_fallback_line() -> str:
    """`Host not reached, used the recorded state.` when a host call got no answer this run, else "" (1.222.0)."""
    return HOST_FALLBACK_LINE if getattr(_reach(), "down", False) else ""


def _bounded_run(cmd: list[str], limit: int, **kwargs):
    """subprocess.run with a hard stop at `limit` plus one second (1.222.0).

    subprocess.run kills only the CLI it started. On Windows `az.cmd` starts
    Python, which keeps the output pipe open, so run() can wait long past
    its timeout. The call runs in a worker thread and is given up on after
    `limit + 1` seconds; that raises TimeoutExpired like run() does.
    """
    import threading
    box: dict = {}

    def work():
        try:
            box["proc"] = subprocess.run(cmd, timeout=limit, **kwargs)
        except BaseException as exc:  # noqa: BLE001 - handed to the caller
            box["exc"] = exc

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(limit + 1)
    if worker.is_alive():
        raise subprocess.TimeoutExpired(cmd, limit)
    if "exc" in box:
        raise box["exc"]
    return box["proc"]

# 1.179.0: why a host lookup gave no answer. Each code is one reason the
# ready check can name, with its fix, instead of a silent "no answer".
HOST_ERRORS = ("cli-missing", "cli-not-runnable", "timeout", "not-signed-in", "extension-missing",
               "not-found", "bad-output", "unknown-status", "host-error")
_EXTENSION_MISSING = re.compile(r"azure-devops|'repos' is misspelled|misspelled or not recognized"
                                r"|extension\b.*\bnot installed", re.I)
_NOT_SIGNED_IN = re.compile(r"\baz\s+(?:devops\s+)?login\b|AADSTS|TF400813|\b401\b|unauthori[sz]ed"
                            r"|not logged in|please run .*login|gh auth login|authentication (?:required|failed)"
                            r"|credentials? (?:have|has) expired|token .*expired", re.I)
_NOT_FOUND = re.compile(r"TF401180|does not exist|could not resolve to a pullrequest|no pull requests? found"
                        r"|\bnot found\b|\b404\b", re.I)


def host_timeout(host: str | None) -> int:
    """Seconds a host lookup may take: CRAV1_HOST_TIMEOUT, else 10 for az (1.222.0), 8 for gh (1.179.0)."""
    raw = os.environ.get("CRAV1_HOST_TIMEOUT", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return HOST_TIMEOUT.get(host or "", 8)


def _host_cli(host: str | None) -> str | None:
    """The full path of the host's CLI, or None (1.179.0).

    On Windows `az` is `az.cmd` (or `az.bat`). shutil.which finds it, but
    starting the bare name `az` without a shell fails, so the lookup always
    runs the path which() returned.
    """
    tool = TOOL.get(host or "")
    if not tool:
        return None
    names = [tool, f"{tool}.cmd", f"{tool}.bat"] if host == "azure" else [tool, f"{tool}.exe"]
    for name in names:
        exe = shutil.which(name)
        if exe:
            return exe
    return None


def _host_env(host: str | None) -> dict:
    env = dict(os.environ)
    if host == "azure":
        # Never prompt to install the azure-devops extension and wait for input.
        env["AZURE_EXTENSION_USE_DYNAMIC_INSTALL"] = "no"
        env["AZURE_CORE_ONLY_SHOW_ERRORS"] = "true"
        env["AZURE_CORE_NO_COLOR"] = "true"
    else:
        env["GH_PROMPT_DISABLED"] = "1"
        env["NO_COLOR"] = "1"
    return env


def _first_line(text: str | None) -> str:
    for line in str(text or "").splitlines():
        line = line.strip()
        if line:
            return line[:200]
    return ""


def classify_host_error(stderr: str | None) -> str:
    """The error code for a failed host CLI call, from its stderr (1.179.0)."""
    text = str(stderr or "")
    if _EXTENSION_MISSING.search(text):
        return "extension-missing"
    if _NOT_SIGNED_IN.search(text):
        return "not-signed-in"
    if _NOT_FOUND.search(text):
        return "not-found"
    return "host-error"


def _host_call(host: str, args: list[str], repo: str | None, timeout: int | None) -> tuple[str | None, str | None, str]:
    """Run the host CLI read-only. (stdout, error code, detail); stdout is None on an error (1.179.0)."""
    exe = _host_cli(host)
    if not exe:
        return None, "cli-missing", f"{TOOL.get(host, host)} not found"
    limit = timeout or host_timeout(host)
    if getattr(_reach(), "scoped", False) and getattr(_reach(), "down", False):
        # 1.222.0: one wait per run; the recorded state decides the rest.
        return None, "timeout", "host not reached earlier in this run"
    try:
        proc = _bounded_run([exe, *args], limit, cwd=repo, capture_output=True, stdin=subprocess.DEVNULL,
                            encoding="utf-8", errors="replace", check=False, env=_host_env(host))
    except subprocess.TimeoutExpired:
        _reach().down = True
        return None, "timeout", f"no answer within {limit} s"
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "cli-not-runnable", _first_line(str(exc)) or type(exc).__name__
    if proc.returncode != 0:
        return None, classify_host_error(proc.stderr), _first_line(proc.stderr) or f"exit code {proc.returncode}"
    if not (proc.stdout or "").strip():
        return None, "bad-output", "empty output"
    return proc.stdout, None, ""


def _host_args(info: dict, fields: str) -> list[str]:
    host, number = info.get("host"), info.get("number")
    url = info.get("url") or ""
    if host == "github":
        args = ["pr", "view", str(number), "--json", fields]
        ref = host_of(url.split("/pull/")[0]) if "/pull/" in url else {}
        if ref.get("owner"):
            args += ["-R", f"{ref['owner']}/{ref['repo']}"]
        return args
    args = ["repos", "pr", "show", "--id", str(number), "--query", fields, "-o", "json", "--detect", "false"]
    ref = parse_ref(url) if url else {}
    if ref.get("org"):
        args += ["--organization", f"https://dev.azure.com/{ref['org']}"]
    return args


def pr_number_for_branch(branch: str, repo: str | None = None, timeout: int | None = None) -> int | None:
    """The open pull request for a branch, read-only, when exactly one matches (1.200.0).

    Local files are tried first by the caller. This asks the host only when
    `CRAV1_NO_HOST_LOOKUP` is unset. A miss, a timeout, or more than one open
    pull request returns None. Nothing is written.
    """
    if os.environ.get("CRAV1_NO_HOST_LOOKUP"):
        return None
    name = str(branch or "").strip()
    if not name:
        return None
    out, error, _detail = _host_call(
        "github", ["pr", "list", "--head", name, "--state", "open", "--json", "number", "--limit", "5"], repo, timeout)
    if not error and out:
        try:
            data = json.loads(out)
        except ValueError:
            data = None
        if isinstance(data, list):
            numbers = [item.get("number") for item in data if isinstance(item, dict) and item.get("number")]
            return int(numbers[0]) if len(numbers) == 1 else None
    out, error, _detail = _host_call(
        "azure", ["repos", "pr", "list", "--source-branch", name, "--status", "active", "-o", "json"], repo, timeout)
    if error or not out:
        return None
    try:
        data = json.loads(out)
    except ValueError:
        return None
    rows = data if isinstance(data, list) else (data.get("value") if isinstance(data, dict) else None)
    if not isinstance(rows, list):
        return None
    numbers = [item.get("pullRequestId") or item.get("codeReviewId") for item in rows if isinstance(item, dict)]
    numbers = [n for n in numbers if n]
    return int(numbers[0]) if len(numbers) == 1 else None


def host_lookup(info: dict, repo: str | None = None, timeout: int | None = None) -> dict:
    """One read-only lookup on the pull request's own host, with a reason (1.179.0).

    {"ok": state | None, "error": code | None, "detail": first stderr line}.
    `ok` is what host_state returns: {"state": "merged" | "closed" | "open",
    "sha", "date"} plus "author" when the host names who opened it. `error`
    is one of HOST_ERRORS when the host could not be read: cli-missing,
    cli-not-runnable, timeout, not-signed-in, extension-missing, not-found,
    bad-output, unknown-status, host-error. Both are None when the PR's host
    is not GitHub or Azure DevOps. Only the resolved host's CLI is tried, by
    its full path, with stdin closed, UTF-8 output and no prompts.
    """
    host, number = info.get("host"), info.get("number")
    if not number or host not in TOOL:
        return {"ok": None, "error": None, "detail": ""}
    if host == "github":
        fields = "state,mergeCommit,mergedAt,closedAt,author"
    else:
        fields = "{status:status,sha:lastMergeCommit.commitId,closed:closedDate,author:createdBy.displayName}"
    out, error, detail = _host_call(host, _host_args(info, fields), repo, timeout)
    if error:
        return {"ok": None, "error": error, "detail": detail}
    try:
        data = json.loads(out)
    except ValueError:
        return {"ok": None, "error": "bad-output", "detail": _first_line(out)}
    if not isinstance(data, dict):
        return {"ok": None, "error": "bad-output", "detail": _first_line(out)}
    if host == "github":
        raw = str(data.get("state") or "").upper()
        commit = data.get("mergeCommit") or {}
        sha = commit.get("oid") if isinstance(commit, dict) else None
        date = data.get("mergedAt") or data.get("closedAt")
        state = {"MERGED": "merged", "CLOSED": "closed", "OPEN": "open"}.get(raw)
    else:
        raw = str(data.get("status") or "").lower()
        sha = data.get("sha")
        date = data.get("closed")
        state = {"completed": "merged", "abandoned": "closed", "active": "open"}.get(raw)
    if not state:
        return {"ok": None, "error": "unknown-status", "detail": f"status {raw or 'missing'}"}
    sha = sha if isinstance(sha, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", sha) else None
    day = str(date)[:10] if date and re.match(r"\d{4}-\d{2}-\d{2}", str(date)) else None
    state_out = {"state": state, "sha": sha.lower() if sha else None, "date": day}
    who = data.get("author")
    if isinstance(who, dict):
        who = who.get("name") or who.get("login")
    if isinstance(who, str) and who.strip():
        state_out["author"] = " ".join(who.split())
    return {"ok": state_out, "error": None, "detail": ""}


def host_state(info: dict, repo: str | None = None, timeout: int | None = None) -> dict | None:
    """Whether a pull request merged, read-only from its own host (1.177.2).

    The `ok` part of host_lookup (1.179.0): {"state": "merged" | "closed" |
    "open", "sha", "date"}, plus "author" when the host names who opened it
    (1.178.0). GitHub MERGED and Azure DevOps completed are merged, CLOSED
    and abandoned are closed. None when the host could not be read;
    host_lookup says why.
    """
    return host_lookup(info, repo, timeout)["ok"]


def host_author(info: dict, repo: str | None = None, timeout: int | None = None) -> str | None:
    """Who opened a pull request, read-only from its own host (1.177.1).

    `gh pr view <n> --json author` for GitHub, `az repos pr show --id <n>`
    (createdBy.displayName) for Azure DevOps, run the same way as
    host_lookup (1.179.0: full CLI path, no prompts). None when the CLI is
    missing, not signed in, slow, or fails.
    """
    host, number = info.get("host"), info.get("number")
    if not number or host not in TOOL:
        return None
    fields = "author" if host == "github" else "createdBy.displayName"
    out, error, _detail = _host_call(host, _host_args(info, fields), repo, timeout)
    if error:
        return None
    try:
        data = json.loads(out)
    except ValueError:
        return None
    if isinstance(data, dict):
        author = data.get("author") or {}
        if isinstance(author, dict):
            name = author.get("name") or author.get("login")
        else:
            name = author if isinstance(author, str) else None
    else:
        name = data if isinstance(data, str) else None
    return name.strip() if isinstance(name, str) and name.strip() else None


def cmd_resolve(args) -> int:
    roots = [repo_root_of(Path(r)) for r in (args.root or [])] or _default_roots(args.repo)
    remote = args.remote_url if args.remote_url is not None else _remote_url(args.repo)
    probe = None
    if not getattr(args, "no_host_check", False):
        def probe(info: dict) -> bool:
            # Read-only, short timeout; any error (no CLI, not signed in) is no match.
            return bool(host_lookup(info, args.repo, host_timeout(info.get("host")))["ok"])
    out = resolve_ref(args.ref, remote, roots, args.remote_has_pr, probe)
    out["note"] = "Read-only. Name only the tool for the resolved host; never ask to install or sign in to the other one."
    return emit(out, 0 if out.get("status") in ("ok", "ask") else 1)

# PR record candidates (1.193.0): one rule for /crav1-pr-status and /crav1-add-to-spec pr<n> candidates.
POINT_RE = re.compile(r"^- Point: (?P<anchor>[^|]*?) \| (?P<status>[^|]*?) \| (?P<owner>[^|]*?) \| (?P<tags>[^|]*?) \| (?P<text>.*)$")
IN_SPEC_RE = re.compile(r"^in spec (?P<slug>[a-z0-9][a-z0-9-]*)(?: (?P<date>\d{4}-\d{2}-\d{2}))?(?P<q> \(question\))?$")
DATE_TAG_RE = re.compile(r"^(?:answered|replied) (?P<date>\d{4}-\d{2}-\d{2})$")


def parse_point(line: str) -> dict | None:
    m = POINT_RE.match(line.rstrip("\n"))
    if not m:
        return None
    d = m.groupdict()
    d["tags"] = [] if d["tags"].strip() == "-" else [t.strip() for t in d["tags"].split(";") if t.strip()]
    return d


def point_line(p: dict) -> str:
    tags = "; ".join(p["tags"]) if p["tags"] else "-"
    return f"- Point: {p['anchor']} | {p['status']} | {p['owner']} | {tags} | {p['text']}"


def candidate_state(p: dict) -> dict:
    """Is a Point a spec or decision candidate? A to spec / to decision Point is one unless an
    `in spec <slug>` tag covers its newest answer: a narrowed tag `(question)`, or an in-spec date
    older than a later `answered` or `replied` date, makes it a candidate again."""
    kinds = [t for t in p["tags"] if t in ("to spec", "to decision")]
    if not kinds:
        return {"candidate": False, "why": "not tagged to spec or to decision"}
    ins = [IN_SPEC_RE.match(t) for t in p["tags"] if t.startswith("in spec ")]
    ins = [m for m in ins if m]
    if not ins:
        return {"candidate": True, "why": "not in a spec yet"}
    latest = max((m.group("date") for m in [DATE_TAG_RE.match(t) for t in p["tags"]] if m), default="")
    for m in ins:
        if m.group("q"):
            return {"candidate": True, "why": f"only the question is in spec {m.group('slug')}; a newer answer is not"}
        if latest and m.group("date") and latest > m.group("date"):
            return {"candidate": True, "why": f"answered {latest}, after it went into spec {m.group('slug')} on {m.group('date')}"}
    return {"candidate": False, "why": "already in spec " + ins[0].group("slug")}


def record_candidates_of(text: str) -> list[dict]:
    """Every Point in a PR note's record, numbered in record order, with its candidate state."""
    out, n = [], 0
    for i, line in enumerate(text.splitlines(), 1):
        p = parse_point(line)
        if not p:
            continue
        n += 1
        out.append(dict(p, number=n, line=i, **candidate_state(p)))
    return out


def mark_answered(line: str, date: str) -> str:
    """A newer answer on a Point (1.193.0): add or move `answered <date>`, and narrow an older
    `in spec <slug>` tag to `in spec <slug> (question)` so the Point is a candidate again."""
    p = parse_point(line)
    if not p:
        raise ValueError("not a Point line")
    tags = [t for t in p["tags"] if not t.startswith("answered ")] + [f"answered {date}"]
    new = []
    for t in tags:
        m = IN_SPEC_RE.match(t)
        if m and not m.group("q") and not (m.group("date") and m.group("date") >= date):
            t = f"in spec {m.group('slug')} (question)"
        new.append(t)
    p["tags"] = new
    return point_line(p)


def mark_in_spec(line: str, slug: str, date: str) -> str:
    """After add-to-spec takes a Point: one `in spec <slug> <date>` tag, replacing a narrowed one."""
    p = parse_point(line)
    if not p:
        raise ValueError("not a Point line")
    p["tags"] = [t for t in p["tags"] if not (IN_SPEC_RE.match(t) and IN_SPEC_RE.match(t).group("slug") == slug)] + [f"in spec {slug} {date}"]
    return point_line(p)


def mark_follow_up(line: str, changes_code: bool = False) -> str:
    """A Point accepted for later (1.220.0): status `follow-up`; when its fix changes code it is
    also tagged `to spec`, so `/crav1-add-to-spec pr<n> candidates` takes it into the spec and plan."""
    p = parse_point(line)
    if not p:
        raise ValueError("not a Point line")
    p["status"] = "follow-up"
    if changes_code and "to spec" not in p["tags"]:
        p["tags"] = p["tags"] + ["to spec"]
    return point_line(p)


def pending_follow_ups(text: str, slug: str | None = None) -> list[dict]:
    """Follow-up Points not yet `in spec` (for `slug` when given), in record order (1.220.0)."""
    out = []
    for p in record_candidates_of(text):
        if p["status"].strip() != "follow-up":
            continue
        ins = [IN_SPEC_RE.match(t) for t in p["tags"] if t.startswith("in spec ")]
        ins = [m for m in ins if m and not m.group("q") and (slug is None or m.group("slug") == slug)]
        if ins:
            continue
        out.append({"number": p["number"], "anchor": p["anchor"].strip(), "text": p["text"].strip(),
                    "to_spec": "to spec" in p["tags"]})
    return out


def _pick(spec: str | None) -> set[int] | None:
    return {int(x) for x in spec.split(",") if x.strip()} if spec else None


def cmd_candidates(args) -> int:
    text = Path(args.note).read_text(encoding="utf-8")
    pts = record_candidates_of(text)
    pick = _pick(args.pick)
    cands = [p for p in pts if p["candidate"] and (pick is None or p["number"] in pick)]
    return emit({"note": args.note, "candidates": cands,
                 "skipped": [{"number": p["number"], "why": p["why"]} for p in pts if not p["candidate"] and any(t in ("to spec", "to decision") for t in p["tags"])],
                 "none_left": not cands})


def main(argv: list[str] | None = None) -> int:
    global _GET
    helpers = _sync_helpers()
    if helpers is not None:
        argv, _GET = helpers.pop_get(argv)
    parser = argparse.ArgumentParser(prog="pr_common.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse")
    p.add_argument("--ref", required=True)
    p.add_argument("--remote-url")
    h = sub.add_parser("host")
    h.add_argument("--remote-url", required=True)
    f = sub.add_parser("find")
    f.add_argument("--branch", required=True)
    f.add_argument("--base")
    f.add_argument("--repo")
    f.add_argument("--from-json")
    c = sub.add_parser("checks")
    c.add_argument("--ref", required=True)
    c.add_argument("--repo")
    c.add_argument("--from-json")
    cl = sub.add_parser("claim")
    cl.add_argument("--root", required=True)
    cl.add_argument("--branch", required=True)
    ft = sub.add_parser("fit")
    ft.add_argument("--body", required=True, help="the PR body file, UTF-8")
    ft.add_argument("--limit", type=int, default=ADO_LIMIT)
    ft.add_argument("--text", action="store_true", help="print only the trimmed body, to redirect into the file you pass to create")
    ft.add_argument("--show", action="store_true", help="print the trimmed body in the JSON")
    rk = sub.add_parser("risks", help="risks and before-merge notes for the PR body (1.212.0)")
    rk.add_argument("--root", required=True, help="the spec folder")
    rk.add_argument("--branch", required=True, help="the head branch")
    rk.add_argument("--note", action="append", default=[], help="a before-merge note from the walk; repeatable")
    b = sub.add_parser("behind")
    b.add_argument("--head", required=True)
    b.add_argument("--base", required=True)
    b.add_argument("--repo")
    r = sub.add_parser("resolve")
    r.add_argument("--ref", required=True)
    r.add_argument("--remote-url")
    r.add_argument("--root", action="append", help="the specs repo root (docs/specs or a spec folder also work) to read records from; repeatable")
    r.add_argument("--repo")
    r.add_argument("--remote-has-pr", action="store_true",
                   help="this checkout's host already showed a pull request with that number")
    r.add_argument("--no-host-check", action="store_true",
                   help="do not check the code repos' hosts when this checkout holds no code (1.197.0)")
    bc = sub.add_parser("branch-check", help="delete or keep the source branch after the merge (1.217.0)")
    bc.add_argument("--source", required=True, help="the pull request's source (head) branch")
    bc.add_argument("--pr", type=int, help="the pull request being merged")
    bc.add_argument("--host", choices=["github", "azure"], help="default: from this checkout's remote")
    bc.add_argument("--protect", action="append", default=[],
                    help="a base branch to keep, such as the repo's Merges into branch; repeatable")
    bc.add_argument("--keep", action="store_true", help="the user said keep-branch")
    bc.add_argument("--remote", default="origin")
    bc.add_argument("--repo")
    bc.add_argument("--from-json", help="the open pull requests, as gh or az printed them")
    cd = sub.add_parser("candidates", help="spec and decision candidates in a PR note's record (1.193.0)")
    cd.add_argument("--note", required=True)
    cd.add_argument("--pick", help="numbers in record order, e.g. 1,3")
    ml = sub.add_parser("match-line", help="add the head's Match Branch line, any work branch (1.219.0)")
    ml.add_argument("--spec", required=True, help="the slice's spec.md")
    ml.add_argument("--head", required=True, help="the pull request's head branch")
    ml.add_argument("--repo", help="the repo name, when the list uses repo prefixes")
    ml.add_argument("--pr", type=int, help="the pull request number")
    ml.add_argument("--protect", action="append", default=[], help="a base branch, such as Merges into; repeatable")
    ml.add_argument("--merged", action="store_true",
                    help="mark the line `(PR n, merged)`: git or the host shows the merge (1.222.0)")
    ml.add_argument("--yes", action="store_true", help="write; without it the script only plans")
    args = parser.parse_args(argv)
    if args.cmd == "parse":
        out = parse_ref(args.ref, args.remote_url)
        return emit(out, 0 if out.get("status") == "ok" else 1)
    if args.cmd == "host":
        return emit(host_of(args.remote_url))
    return {"find": cmd_find, "checks": cmd_checks, "claim": cmd_claim, "behind": cmd_behind, "fit": cmd_fit, "resolve": cmd_resolve,
            "candidates": cmd_candidates, "risks": cmd_risks, "branch-check": cmd_source_branch,
            "match-line": cmd_match_line}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
