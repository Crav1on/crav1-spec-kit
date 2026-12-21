"""``ship``: the ship words, host side (2.0.0-alpha.22): pr, merge, tidy.

- ``ship pr <slug> title "<text>" body-file <path> [draft]``: finds the pull request for the current
  branch the same way every time (by branch, on the repo's host; C007), opens it when there is none and
  updates its title and body when there is one, so a re-run never duplicates. Appends ``branch.created``
  when the branch has no record yet, and ``pr.opened`` (with ``repo`` when the work is in a repo from
  the client repo record) once per pull request. The engine never writes the title or the body; the skill drafts
  them. Refused from a base branch, into a base the remote does not have, and before the branch is pushed.
- ``ship merge <slug>``: a merge commit only, after every check is green. It reads the checks through the
  ``ci-status`` read: each must be ``pass`` or ``skipped``; anything pending, failing or cancelled refuses
  and is listed, and a host that cannot be read refuses (never assumed green). The head commit it checked is
  pinned for the merge. Then ``pr.merged`` and, when the host deleted the source branch, ``branch.deleted``.
  A refused merge appends nothing and is not retried. There is no squash and no rebase option at all.
- ``ship tidy <slug>``: after a merge the log shows, switches to the base branch, fast-forwards it from the
  remote, and deletes the merged local branch only when git confirms it is merged (``git branch -d``).

Without ``yes`` each word prints what it would do (host reads only) and writes nothing.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import host_read, host_write
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.names import COMMAND_PREFIX, PROJECT_DIR

GREEN = ("pass", "skipped")


def host_word(project: Path, word: str, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    return {"pr": pr_word, "merge": merge_word, "tidy": tidy_word}[word](project, slug, rest, name, yes)


def _unreachable(found: dict, what: str) -> EngineError:
    host = host_read.HOST_NAME.get(found.get("host") or "", "the host")
    return EngineError(f"Refused: {host} could not be reached: {found.get('reason')}. {what} Sign the host CLI in "
                       "(gh auth login, or az login), then run the same words again.")


def _pr_words(rest: list[str]) -> tuple[str, str, bool]:
    title, body_file, draft = None, None, False
    words = list(rest)
    while words:
        word = words.pop(0)
        if word == "draft" and not draft:
            draft = True
        elif word in ("title", "body-file") and words:
            value = words.pop(0)
            if (title if word == "title" else body_file) is not None:
                raise EngineError(f"Refused: say {word} once.")
            if word == "title":
                title = value
            else:
                body_file = value
        else:
            raise EngineError("Refused: ship pr takes title \"<text>\" and body-file <path>, then optional draft.")
    if not title or not title.strip() or "\n" in title:
        raise EngineError("Refused: ship pr needs a one-line title: title \"<text>\".")
    if not body_file:
        raise EngineError("Refused: ship pr needs the body in a file: body-file <path>. The skill drafts it.")
    return " ".join(title.split()), body_file, draft


def _body(project: Path, raw: str) -> str:
    path = Path(raw)
    path = path if path.is_absolute() else Path.cwd() / path
    if not path.is_file():
        path = Path(project) / raw
    if not path.is_file():
        raise EngineError(f"Refused: {raw} is not a file.")
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeError as exc:
        raise EngineError(f"Refused: {raw} is not UTF-8 text.") from exc
    if not text.strip():
        raise EngineError(f"Refused: {raw} is empty. The pull request body names the tasks and the change.")
    return text.replace("\r\n", "\n")


def _open_tasks(state: dict, slice_rec: dict | None) -> list[str]:
    if not slice_rec:
        return []
    taken = {task for rec in (state.get("branches") or {}).values() for task in rec.get("tasks") or []}
    return [task["task"] for task in vm.slice_tasks(state, slice_rec["slice"])
            if not task.get("removed") and not task.get("done") and task["task"] not in taken]


def pr_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415

    title, body_file, draft = _pr_words(rest)
    body = _body(project, body_file)
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    branch, default, remote_name = sg.work_branch(root, "pr")
    record = sg.branch_record(state, branch, repo_name)
    into = record["base"] if record else default
    if remote_name is None:
        raise EngineError("Refused: the repo has no remote, so there is no host for a pull request.")
    if sg.is_base(branch, into):
        raise EngineError(f"Refused: {branch} is a base branch; a pull request comes from a work branch.")
    heads = sg.git(root, "ls-remote", "--heads", remote_name, timeout=sg.NET_TIMEOUT)
    if heads.returncode != 0:
        raise EngineError(f"Refused: the remote {remote_name} could not be read ({sg._first(heads.stderr)}).")
    remote_heads = {line.split()[1][len("refs/heads/"):]: line.split()[0]
                    for line in heads.stdout.splitlines() if len(line.split()) == 2}
    if into not in remote_heads:
        raise EngineError(f"Refused: {remote_name} has no branch {into}, so a pull request into it has no base. "
                          "This repo does not use that base.")
    if remote_heads.get(branch) != sg.out(root, "rev-parse", "HEAD"):
        raise EngineError(f"Refused: {branch} is not pushed as it is here. Push it first: "
                          f"`{COMMAND_PREFIX}ship push {slug}`.")
    appends = (([] if slice_rec else ["slice.created"]) + ([] if record else ["branch.created"])
               + ["pr.opened (once per pull request)"])
    where = f" in repo {repo_name}" if repo_name else ""
    if not yes:
        # A read only: say whether the yes would open or update. The yes finds it again, by the same rule.
        found = host_write.find_pr(root, branch)
        if not found.get("ok"):
            raise _unreachable(found, "Nothing was opened or recorded.")
        action = f"update pull request {found['number']}" if found["found"] else \
            f"open a {'draft ' if draft else ''}pull request"
        return {"wrote": False, "branch": branch, "into": into, "action": action.split()[0],
                "text": f"Would {action} from {branch} into {into}{where}, title \"{title}\", body from "
                        f"{body_file} ({len(body.splitlines())} lines). Would append {', '.join(appends)}. "
                        "Wrote nothing.\n",
                "ending": sg.preview_ending(slug, "pr")}
    done = host_write.open_or_update(root, branch, into, title, body, draft)
    if not done.get("ok"):
        raise _unreachable(done, "Nothing was opened or recorded.")
    events, appended = [], []
    slice_id = slice_rec["slice"] if slice_rec else new_id("slice")
    if not slice_rec:
        events.append(sg.event("slice.created", {"slice": slice_id, "slug": slug, "label": slug.replace("-", " ")}))
    branch_id = record["branch"] if record else new_id("branch")
    if not record:
        data = {"branch": branch_id, "name": branch, "base": into, "slice": slice_id,
                "tasks": _open_tasks(state, slice_rec)}
        if repo_name:
            data["repo"] = repo_name
        events.append(sg.event("branch.created", data))
    known = [rec for rec in (state.get("prs") or {}).values()
             if rec.get("branch") == branch_id and rec.get("number") == done["number"]]
    if not known:
        data = {"pr": new_id("pr"), "number": done["number"], "branch": branch_id, "into": into}
        if repo_name:
            data["repo"] = repo_name
        events.append(sg.event("pr.opened", data))
    if events:
        append_events(project, events, host_root=root)
        appended = [event["type"] for event in events]
    link = f" {done['url']}" if done.get("url") else ""
    return {"wrote": True, "action": done["action"], "number": done["number"], "url": done.get("url"),
            "branch": branch, "into": into, "appended": appended,
            "text": f"{done['action'].capitalize()} pull request {done['number']}{link} from {branch} into {into}"
                    f"{where}. Appended {', '.join(appended) if appended else 'nothing new'}.\n",
            "ending": sg.ending("When every check is green, merge it with a merge commit:", "merge", slug)}


def _open_pr(state: dict, slice_rec: dict | None, repo_name: str | None, slug: str) -> tuple[dict, dict]:
    """The slice's latest open pull request in this repo, and its branch record."""
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no slice record yet, so no pull request. Open one: "
                          f"`{COMMAND_PREFIX}ship pr {slug}`.")
    branches = {rec["branch"]: rec for rec in (state.get("branches") or {}).values()
                if rec.get("slice") == slice_rec["slice"] and rec.get("repo") == repo_name}
    prs = [rec for rec in (state.get("prs") or {}).values() if rec.get("branch") in branches]
    prs.sort(key=lambda rec: (rec.get("at", ""), rec["pr"]))
    open_prs = [rec for rec in prs if rec.get("state") == "open"]
    if not open_prs:
        raise EngineError(f"Refused: the log shows no open pull request for {slug}"
                          f"{' in repo ' + repo_name if repo_name else ''}. Open one: `{COMMAND_PREFIX}ship pr {slug}`.")
    pr = open_prs[-1]
    return pr, branches[pr["branch"]]


def merge_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415

    if rest:
        raise EngineError("Refused: ship merge takes the slug, then optional repo <name> and yes. It merges with a "
                          "merge commit only; there is no other way.")
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    pr, branch = _open_pr(state, slice_rec, repo_name, slug)
    number = pr["number"]
    now = host_write.pr_state(root, number)
    if not now.get("ok"):
        raise _unreachable(now, "Nothing was merged or recorded; checks are never assumed green.")
    if now["state"] != "open" or now["draft"]:
        raise EngineError(f"Refused: pull request {number} is {'a draft' if now['draft'] else now['state']}. "
                          "Only an open, ready pull request is merged.")
    head = now["head"]
    checks = host_read.host_word(root, "ci-status", [str(number)])
    if checks["read"] != "ok":
        raise EngineError(f"Refused: the checks on pull request {number} could not be read: {checks['reason']}. "
                          "Nothing was merged or recorded; checks are never assumed green.")
    waiting = [row for row in checks["checks"] if row["state"] not in GREEN]
    if waiting:
        raise EngineError(f"Refused: pull request {number} has checks that are not green:\n"
                          + "\n".join(f"- {row['state']}: {row['name']}" for row in waiting)
                          + f"\nNothing was merged. When they pass, run the same words again: "
                            f"`{COMMAND_PREFIX}ship merge {slug}`.")
    count = len(checks["checks"])
    seen = f"{count} check{'s' if count != 1 else ''} green" if count else "no checks on it"
    if not yes:
        return {"wrote": False, "number": number, "head": head, "checks": checks["checks"],
                "text": f"Would merge pull request {number} ({branch['name']} into {pr['into']}) with a merge commit, "
                        f"head {str(head)[:12]} pinned ({seen}), and let the host delete the source branch. Would "
                        "append pr.merged and branch.deleted. Wrote nothing.\n",
                "ending": sg.preview_ending(slug, "merge")}
    done = host_write.merge(root, number, head)
    if not done.get("ok"):
        raise _unreachable(done, "Nothing was merged or recorded.")
    if not done["merged"]:
        raise EngineError(f"Refused: the host did not merge pull request {number}: {done['reason']}. Nothing was "
                          "recorded, and the merge is not retried.")
    events = [sg.event("pr.merged", {"pr": pr["pr"], "commit": done["commit"], "on": now_utc(), "seen": "host"})]
    if done.get("branch_deleted"):
        events.append(sg.event("branch.deleted", {"branch": branch["branch"], "seen": "host"}))
    append_events(project, events, host_root=root)
    return {"wrote": True, "number": number, "commit": done["commit"], "appended": [e["type"] for e in events],
            "text": f"Merged pull request {number} with merge commit {done['commit'][:12]} ({seen}). Appended "
                    + ", ".join(e["type"] for e in events) + ".\n",
            "ending": sg.ending("Switch to the base branch and remove the merged branch:", "tidy", slug)}


def tidy_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    if rest:
        raise EngineError("Refused: ship tidy takes the slug, then optional repo <name> and yes.")
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    merged = []
    if slice_rec:
        branches = {rec["branch"]: rec for rec in (state.get("branches") or {}).values()
                    if rec.get("slice") == slice_rec["slice"] and rec.get("repo") == repo_name}
        merged = [(pr, branches[pr["branch"]]) for pr in (state.get("prs") or {}).values()
                  if pr.get("branch") in branches and pr.get("state") == "merged"]
        merged.sort(key=lambda item: (item[0].get("at", ""), item[0]["pr"]))
    here = sg.current(root)
    target = next(((pr, rec) for pr, rec in reversed(merged) if rec["name"] == here), merged[-1] if merged else None)
    if target is None:
        raise EngineError(f"Refused: the log shows no merged pull request for {slug}. Tidy touches only a branch "
                          f"the log shows as merged; merge first: `{COMMAND_PREFIX}ship merge {slug}`.")
    pr, record = target
    branch, base = record["name"], pr["into"]
    remote_name = sg.remote(root)
    local = bool(sg.out(root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}"))
    steps = [f"switch to {base}"]
    if remote_name:
        steps.append(f"fast-forward {base} from {remote_name}")
    steps.append(f"delete the local {branch} if git confirms it is merged" if local else f"({branch} is gone here)")
    if not yes:
        return {"wrote": False, "branch": branch, "base": base,
                "text": "Would " + ", ".join(steps) + ". Wrote nothing.\n", "ending": sg.preview_ending(slug, "tidy")}
    if remote_name:
        fetched = sg.git(root, "fetch", "-q", "--prune", remote_name, timeout=sg.NET_TIMEOUT)
        if fetched.returncode != 0:
            raise EngineError(f"Refused: git fetch failed: {sg._first(fetched.stderr)}. Nothing was changed.")
    if here != base:
        if remote_name and sg.out(root, "rev-parse", "--verify", "-q", f"refs/remotes/{remote_name}/{base}"):
            if sg.out(root, "rev-parse", "--verify", "-q", f"refs/heads/{base}"):
                moved = sg.git(root, "fetch", "-q", ".", f"refs/remotes/{remote_name}/{base}:refs/heads/{base}")
                if moved.returncode != 0:
                    raise EngineError(f"Refused: {base} here has commits {remote_name}/{base} does not; it cannot be "
                                      "fast-forwarded. Nothing was changed.")
        changed = sg.dirty(root)
        logs = {f"{PROJECT_DIR}/events.jsonl", f"{PROJECT_DIR}/events.local.jsonl"}
        others = [path for path in changed if path not in logs]
        if others:
            raise EngineError("Refused: the work tree has changes that are not committed: " + ", ".join(others[:8])
                              + ". Commit them (or put them aside) first; nothing was changed.")
        # Only the kit's own log has new lines (appended after the push): carry them across. The log is
        # merged by union (its .gitattributes), so no line is lost and none is edited.
        switched = sg.git(root, "switch", "-q", *(["--merge"] if changed else []), base)
        if switched.returncode != 0:
            raise EngineError(f"Refused: git would not switch to {base}: {sg._first(switched.stderr)}. Commit or put "
                              "aside the changes first.")
    elif remote_name:
        moved = sg.git(root, "merge", "-q", "--ff-only", f"{remote_name}/{base}")
        if moved.returncode != 0:
            raise EngineError(f"Refused: {base} cannot be fast-forwarded from {remote_name}: "
                              f"{sg._first(moved.stderr)}.")
    lines = [f"On {base} at {sg.out(root, 'rev-parse', '--short=12', 'HEAD')}."]
    deleted = False
    if local:
        # Merged means in the base branch here, not only pushed: git branch -d alone accepts a branch that
        # matches its upstream.
        inside = sg.git(root, "merge-base", "--is-ancestor", f"refs/heads/{branch}", "HEAD").returncode == 0
        gone = sg.git(root, "branch", "-d", branch) if inside else None
        deleted = bool(gone) and gone.returncode == 0
        why = sg._first(gone.stderr) if gone is not None else f"it is not in {base} yet"
        lines.append(f"Deleted the local {branch}." if deleted
                     else f"Kept the local {branch}: git says it is not merged here ({why}).")
    text = " ".join(lines) + "\n"
    end = "Run next:\nSee which tasks are ready to build next:\n" f"`{COMMAND_PREFIX}ready-check {slug}`\n"
    check_ending(end)
    return {"wrote": True, "branch": branch, "base": base, "deleted": deleted, "text": text, "ending": end}
