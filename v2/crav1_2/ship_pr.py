"""``ship``: the ship words, host side (2.0.0-alpha.22): pr, merge, tidy.

- ``ship pr <slug> title "<text>" [body-file <path>] [draft]``: finds the pull request for the current
  branch the same way every time (by branch, on the repo's host; C007), opens it when there is none and
  updates its title and body when there is one, so a re-run never duplicates. Appends ``branch.created``
  when the branch has no record yet, and ``pr.opened`` (with ``repo`` when the work is in a repo from
  the client repo record) once per pull request. From 2.0.0-alpha.28 the engine builds the body (``pr_body``):
  plain words about the feature, the skill's few lines from the optional ``body-file``, and what changes by plain
  label; no task handles, no verify line. Title and body pass the shared posted-text check
  (``review_post.check_plain``). A failed or stopped task stays out of the body; the pull request still opens as a
  normal one and the user is told. Another person's open pull request is never rewritten. Refused from a base
  branch, into a base the remote does not have, and before the branch is pushed.
- ``ship merge <slug> [pr <n>] [keep-branch] [merge-anyway] [on-branch] [for-release]`` (2.0.0-alpha.28): the
  pull request named with ``pr <n>``, or the only open one; with two or more open it lists them and asks, never
  picking the newest. A changes-needed in a reviewer's latest review.posted blocks until ``merge-anyway`` with its
  own yes. The source branch is kept with ``keep-branch`` or while another open pull request goes into it. A pull
  request merged or closed on the host is recorded (``pr.merged`` or ``pr.closed``), not refused. A task ticks when
  it is verified (2.0.0-alpha.38); after the merge the merged branch's unticked tasks are ticked as the safety net,
  then the shared close-check (``crav1_2.close_check``) runs. ``on-branch`` is accepted.
  ``for-release`` (2.0.0-alpha.35, A8 D12) also appends ``question.unheld how: met`` with its ``scope`` for each
  hold of the spec whose ``waits_for`` this merge meets (it names the pull request, its branch or its target).
- ``ship merge <slug>`` (as before): a merge commit only, after every check is green. It reads the checks through the
  ``ci-status`` read: each must be ``pass`` or ``skipped``; anything pending, failing or cancelled refuses
  and is listed, and a host that cannot be read refuses (never assumed green). The head commit it checked is
  pinned for the merge. Then ``pr.merged`` and, when the host deleted the source branch, ``branch.deleted``.
  A refused merge appends nothing and is not retried. There is no squash and no rebase option at all. After the
  merge (2.0.0-alpha.30) it reads the runs on the base branch for the pipelines the promotion lines map to it
  (``ci-status branch``, read-only): the ending gets one line per pipeline, and a failed run names fix-bug.
- ``ship tidy <slug>``: after a merge the log shows, switches to the base branch, fast-forwards it from the
  remote, and deletes the merged local branch only when git confirms it is merged (``git branch -d``).

Without ``yes`` each word prints what it would do (host reads only) and writes nothing.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import host_read, host_write
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.ids import handle, new_id
from crav1_2.names import PROJECT_DIR

GREEN = ("pass", "skipped")


def host_word(project: Path, word: str, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    if word == "pr" and slug == wt.FOR_DESIGN:
        # A design topic with no spec (2.0.0-alpha.40, A8 D17): its pull request, only on a branch.
        return design_pr_word(project, rest, name, yes)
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
    return " ".join(title.split()), body_file, draft


def pr_body(title: str, about: str | None, changes: list[str]) -> str:
    """The pull request body the engine builds (2.0.0-alpha.28): plain words about the feature, no task handles,
    no verify line, no kit bookkeeping. ``about`` is the few lines the skill drafted (a body-file), when any."""
    lines = ["## About this feature", "", (about or title).strip()]
    if changes:
        lines += ["", "## What changes", "", *(f"- {label}" for label in changes)]
    return "\n".join(lines) + "\n"


def _branch_rows(project: Path, state: dict, slice_rec: dict | None, branch: str) -> list[dict]:
    """The verify rows of the tasks recorded on this branch (read only)."""
    if not slice_rec:
        return []
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2 import verify as vf  # noqa: PLC0415

    return [row for row in vf.task_rows(state, slice_rec["slice"], cl.ordered_events(project))
            if row.get("branch") == branch]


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

    from crav1_2.review_post import check_plain  # noqa: PLC0415  the shared posted-text check

    title, body_file, draft = _pr_words(rest)
    about = _body(project, body_file) if body_file else None
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    branch, default, remote_name = sg.work_branch(root, "pr")
    # 2.0.0-alpha.28: the engine builds the body. A task that is built goes in by its plain label; a task that
    # failed or stopped stays out of the body, the pull request still opens as a normal one, and the user is told.
    rows = _branch_rows(project, state, slice_rec, branch)
    done_rows = [row for row in rows if row["status"] in ("verified", "claimed done, unverified")]
    open_rows = [row for row in rows if row not in done_rows]
    body = pr_body(title, about, [row["label"] for row in done_rows])
    check_plain(title, "the pull request title")
    check_plain(body, "the pull request body")
    told = [f"{row['handle']} {row['label']}: {row['text']}. It is left out of the body." for row in open_rows]
    if told:
        told.append("The pull request opens as a normal one, not a draft. Suggestions: fix a failed task with "
                    f"`{wt.command('build', 'fix-item', slug)}`, build what is left with "
                    f"`{wt.command('build', 'build-branch', slug)}`, then run the same words again to update it.")
    record = sg.branch_record(state, branch, repo_name)
    into = record["base"] if record else default
    _remote_ready(root, branch, into, remote_name, slug)
    appends = (([] if slice_rec else ["slice.created"]) + ([] if record else ["branch.created"])
               + ["pr.opened (once per pull request)"])
    where = f" in repo {repo_name}" if repo_name else ""
    # A read only: say whether the yes would open or update. The yes finds it again, by the same rule.
    found = host_write.find_pr(root, branch)
    if not found.get("ok"):
        raise _unreachable(found, "Nothing was opened or recorded.")
    if found["found"] and found.get("author"):
        me = host_read.signed_in(root)
        if me and me != found["author"]:
            raise EngineError(f"Refused: pull request {found['number']} for {branch} was opened by {found['author']}; "
                              "another person's pull request is never rewritten. Nothing was changed. Comment on it, "
                              "or ask them to update it.")
    told_text = "".join(f"Told: {line}\n" for line in told)
    if not yes:
        action = f"update pull request {found['number']}" if found["found"] else \
            f"open a {'draft ' if draft else ''}pull request"
        return {"wrote": False, "branch": branch, "into": into, "action": action.split()[0], "body": body,
                "told": told,
                "text": f"Would {action} from {branch} into {into}{where}, title \"{title}\", with this body "
                        f"({len(body.splitlines())} lines, plain):\n\n{body}\nWould append {', '.join(appends)}. "
                        "Wrote nothing.\n" + told_text,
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
            "branch": branch, "into": into, "appended": appended, "draft": bool(done.get("draft")), "told": told,
            "text": f"{done['action'].capitalize()} pull request {done['number']}{link} from {branch} into {into}"
                    f"{where}. Appended {', '.join(appended) if appended else 'nothing new'}.\n" + told_text,
            "ending": sg.ending("When every check is green, merge it with a merge commit:", "merge", slug)}


def _remote_ready(root: Path, branch: str, into: str, remote_name: str | None, slug: str | None) -> None:
    """Refuse unless the remote has the base and the branch is pushed as it is here. Reads only."""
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
                          f"`{sg.command_for('push', slug)}`.")


def design_pr_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    """``ship pr for-design <topic> title "<text>" [body-file <path>] [draft]`` (2.0.0-alpha.40, A8 D17).

    A design topic with no spec opens its pull request here, and only on a branch: on a base branch the design
    stays in the log and no pull request is opened. The body is plain words about the feature and passes the shared
    posted-text check. With yes it opens or updates the pull request (found by branch, as for a spec) and appends
    one ``design.pr`` with the signed-in login; a re-run that finds the same pull request appends nothing new."""
    from crav1_2 import design  # noqa: PLC0415
    from crav1_2.repo import append_events, require_init, show_state  # noqa: PLC0415
    from crav1_2.review_post import check_plain  # noqa: PLC0415  the shared posted-text check

    if not rest:
        raise EngineError(f"Refused: ship pr {wt.FOR_DESIGN} takes the design topic next, as in `ship pr "
                          f"{wt.FOR_DESIGN} sample-topic title \"<text>\"`.")
    topic, rest = rest[0], rest[1:]
    require_init(project)
    state = show_state(project)
    found_design = design.resolve(state, topic)
    if found_design is None:
        raise EngineError(f"Refused: there is no design topic {topic}. Open it first: "
                          f"`{wt.command('design', None, topic)}`.")
    topic = design.dv.slug(design.dv.topics(state)[found_design]["topic"])
    title, body_file, draft = _pr_words(rest)
    about = _body(project, body_file) if body_file else None
    root, repo_name = sg.code_root(project, name)
    here = sg.current(root)
    remote_name = sg.remote(root)
    default = sg.default_branch(root, remote_name)
    if here is None or sg.is_base(here, default):
        where = "a detached head" if here is None else f"the base branch {here}"
        raise EngineError(f"Refused: a design pull request is opened only on a branch, and this is {where}. The "
                          "design works here without one: its decisions stay in the log. Nothing was opened or "
                          "recorded.")
    branch, into = here, default
    body = pr_body(title, about, [])
    check_plain(title, "the pull request title")
    check_plain(body, "the pull request body")
    _remote_ready(root, branch, into, remote_name, None)
    where = f" in repo {repo_name}" if repo_name else ""
    found = host_write.find_pr(root, branch)
    if not found.get("ok"):
        raise _unreachable(found, "Nothing was opened or recorded.")
    me = host_read.signed_in(root)
    if found["found"] and found.get("author") and me and me != found["author"]:
        raise EngineError(f"Refused: pull request {found['number']} for {branch} was opened by {found['author']}; "
                          "another person's pull request is never rewritten. Nothing was changed.")
    if not me:
        raise EngineError("Refused: no signed-in host user was read, and design.pr names the signed-in login. Sign "
                          "the host CLI in (gh auth login, or az login), then run the same words again. Nothing was "
                          "opened or recorded.")
    words = [wt.FOR_DESIGN, topic]
    if not yes:
        action = f"update pull request {found['number']}" if found["found"] else \
            f"open a {'draft ' if draft else ''}pull request"
        return {"wrote": False, "branch": branch, "into": into, "design": found_design, "action": action.split()[0],
                "body": body,
                "text": f"Would {action} for the design {topic} from {branch} into {into}{where}, title "
                        f"\"{title}\", with this body ({len(body.splitlines())} lines, plain):\n\n{body}\nWould "
                        "append design.pr. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to do exactly this; the skill adds yes to the same words:", "ship",
                                      "open-pr", *words)}
    done = host_write.open_or_update(root, branch, into, title, body, draft)
    if not done.get("ok"):
        raise _unreachable(done, "Nothing was opened or recorded.")
    rec = design.dv.topics(state)[found_design]
    known = any(row["pr"] == done["number"] and row["branch"] == branch and row["login"] == me
                for row in rec.get("prs") or [])
    appended = []
    if not known:
        append_events(project, [sg.event("design.pr", {"design": found_design, "pr": done["number"],
                                                       "branch": branch, "login": me})], host_root=root)
        appended = ["design.pr"]
    link = f" {done['url']}" if done.get("url") else ""
    return {"wrote": True, "action": done["action"], "number": done["number"], "url": done.get("url"),
            "branch": branch, "into": into, "design": found_design, "appended": appended,
            "draft": bool(done.get("draft")),
            "text": f"{done['action'].capitalize()} pull request {done['number']}{link} for the design {topic} from "
                    f"{branch} into {into}{where}. Appended {', '.join(appended) if appended else 'nothing new'}.\n",
            "ending": wt.run_next("See where the pull request stands:", "review-pr", "pr-status",
                                  str(done["number"]))}


MERGE_FLAGS = ("keep-branch", "merge-anyway", "on-branch", "for-release")


def _merge_words(rest: list[str]) -> tuple[int | None, set[str]]:
    number, flags, words = None, set(), list(rest)
    while words:
        word = words.pop(0)
        if word == "pr" and number is None and words and words[0].lstrip("#").isdigit():
            number = int(words.pop(0).lstrip("#"))
        elif word in MERGE_FLAGS and word not in flags:
            flags.add(word)
        else:
            raise EngineError("Refused: ship merge takes the slug, then optional pr <n>, keep-branch, merge-anyway, "
                              "on-branch and for-release, repo <name> and yes. It merges with a merge commit only; "
                              "there is no other way.")
    return number, flags


def _pick_pr(state: dict, slice_rec: dict | None, repo_name: str | None, slug: str,
             number: int | None) -> tuple[dict | None, dict | None, list[dict]]:
    """The pull request to merge (2.0.0-alpha.28): the one named with ``pr <n>``, or the only open one. With two or
    more open and none named, no pick: the open ones come back so the user is asked. Never the newest by itself."""
    where = f" in repo {repo_name}" if repo_name else ""
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no slice record yet, so no pull request. Open one: "
                          f"`{sg.command_for('pr', slug)}`.")
    branches = {rec["branch"]: rec for rec in (state.get("branches") or {}).values()
                if rec.get("slice") == slice_rec["slice"] and rec.get("repo") == repo_name}
    prs = sorted((rec for rec in (state.get("prs") or {}).values() if rec.get("branch") in branches
                  and not rec.get("release")), key=lambda rec: (rec.get("number") or 0, rec["pr"]))
    open_prs = [rec for rec in prs if rec.get("state") == "open"]
    if number is not None:
        named = [rec for rec in prs if rec.get("number") == number]
        if not named:
            raise EngineError(f"Refused: the log shows no pull request {number} for {slug}{where}. Open pull "
                              f"requests: {', '.join(str(rec['number']) for rec in open_prs) or 'none'}.")
        if named[-1].get("state") != "open":
            raise EngineError(f"Refused: the log shows pull request {number} as {named[-1].get('state')} already. "
                              "Nothing was merged or recorded.")
        return named[-1], branches[named[-1]["branch"]], open_prs
    if not open_prs:
        raise EngineError(f"Refused: the log shows no open pull request for {slug}{where}. Open one: "
                          f"`{sg.command_for('pr', slug)}`.")
    if len(open_prs) > 1:
        return None, None, open_prs
    return open_prs[0], branches[open_prs[0]["branch"]], open_prs


def changes_needed(project: Path, pr: dict) -> list[dict]:
    """The latest review.posted of each reviewer on this pull request that says changes-needed (2.0.0-alpha.28).

    Each reviewer's own lines are read through ``repo.by_user``; a later approve by the same reviewer lifts their
    changes-needed, another reviewer's does not. Only a review or a re-review counts (2.0.0-alpha.39): a thread reply
    is thread.recorded, never a review, so it never lifts anyone's changes-needed."""
    from crav1_2.event_types import REVIEW_KINDS  # noqa: PLC0415
    from crav1_2.repo import by_user, read_events  # noqa: PLC0415

    posted = [event for event in read_events(project) if event.get("type") == "review.posted"
              and (event.get("data") or {}).get("pr") == pr["pr"]
              and (event.get("data") or {}).get("kind") in REVIEW_KINDS]
    users = []
    for event in posted:
        if event.get("for") and event["for"] not in users:
            users.append(event["for"])
    blocking = []
    for user in users:
        # Per reviewer too (2.0.0-alpha.39): within one user's lines, each host login keeps its own latest review, so
        # one reviewer's approve never lifts another reviewer's changes-needed.
        latest: dict[str, dict] = {}
        for event in by_user(posted, user):
            latest[event["data"].get("reviewer") or user] = event
        for who, event in latest.items():
            if event["data"].get("verdict") == "changes-needed":
                blocking.append({"user": user, "reviewer": who, "head": event["data"].get("head"),
                                 "at": event.get("at")})
    return blocking


def _host_closed(project: Path, root: Path, slug: str, pr: dict, now: dict, yes: bool, name: str | None) -> dict:
    """A pull request merged or closed on the host itself: recorded, not refused (2.0.0-alpha.28; the first writer
    of pr.closed). The merge ticks as a merge through the engine does."""
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415

    number = pr["number"]
    merged = now["state"] == "merged" and bool(now.get("merge_commit"))
    kind = "pr.merged" if merged else "pr.closed"
    said = (f"Pull request {number} was merged on the host (merge commit {str(now.get('merge_commit'))[:12]})" if merged
            else f"Pull request {number} was {now['state']} on the host without a merge")
    if not yes:
        return {"wrote": False, "number": number, "host_state": now["state"],
                "text": f"{said}. Would record {kind} (seen on the host), not merge it again. Wrote nothing.\n",
                "ending": sg.preview_ending(slug, "merge")}
    if merged:
        event = sg.event("pr.merged", {"pr": pr["pr"], "commit": now["merge_commit"], "on": now_utc(), "seen": "host"})
    else:
        event = sg.event("pr.closed", {"pr": pr["pr"], "reason": f"{now['state']} on the host", "seen": "host"})
    append_events(project, [event], host_root=root)
    result = {"wrote": True, "number": number, "host_state": now["state"], "appended": [kind],
              "text": f"{said}. Recorded {kind}.\n",
              "ending": sg.ending("Switch to the base branch and remove the merged branch:", "tidy", slug) if merged
              else sg.ending("Open a new pull request when the work goes on:", "pr", slug)}
    if merged:
        result.update(_tick_after(project, slug, result, name, root))
        result.update(_runs_after(project, root, name, pr["into"], slug, result["ending"]))
    return result


def _runs_after(project: Path, root: Path, name: str | None, base: str, slug: str, ending: str) -> dict:
    """The pipeline-run check after a merge (2.0.0-alpha.30, C117, C118, point 9): read the runs on the base branch
    for the pipelines mapped to it. Read-only; the ending gets one line per pipeline, and a failed run names fix-bug.
    Nothing here is posted, so no outside text is made."""
    from crav1_2.env import after_merge, merge_ending  # noqa: PLC0415

    check = after_merge(project, root, name, base, slug)
    if check is None:
        return {}
    return {"pipeline_runs": check["rows"], "ending": merge_ending(check, ending)}


def _tick_after(project: Path, slug: str, result: dict, name: str | None, root: Path | None = None) -> dict:
    """After the merge: the safety-net tick (point 6), then the shared close-check (2.0.0-alpha.38).

    A task ticks when it is verified (``verify record``); the merge still ticks the merged branch's tasks that are
    unticked, as the safety net. Then ``close_check.run`` closes each kept security finding and full-fix bug
    nomination whose tasks are now both verified and merged."""
    from crav1_2 import close_check  # noqa: PLC0415
    from crav1_2.build_results import tick_word  # noqa: PLC0415

    ticked = tick_word(project, [slug], name, True)
    names = ticked.get("ticked") or []
    out: dict = {"ticked": []}
    if ticked.get("wrote"):
        handles = vm.task_handles(sg.slice_of(project, slug)[0])
        out = {"ticked": names, "appended": result["appended"] + ticked["appended"],
               "text": result["text"] + f"Ticked {', '.join(handles.get(task, task) for task in names)} (merged).\n"}
    closed = close_check.run(project, host_root=root)
    if closed["appended"] or closed["text"]:
        out.update(close_check.fold_into({"appended": out.get("appended", result["appended"]),
                                          "text": out.get("text", result["text"])}, closed))
    return out


def merge_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415

    number, flags = _merge_words(rest)
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    pr, branch, open_prs = _pick_pr(state, slice_rec, repo_name, slug, number)
    if pr is None:
        lines = [f"- pull request {rec['number']}: {(state.get('branches') or {}).get(rec['branch'], {}).get('name')}"
                 f" into {rec.get('into')}" for rec in open_prs]
        question = f"Which pull request? {len(open_prs)} are open for {slug}; say `pr <n>`."
        return {"wrote": False, "question": question, "open": [rec["number"] for rec in open_prs],
                "text": question + "\n" + "\n".join(lines) + "\nNothing was merged. Wrote nothing.\n",
                "ending": sg.ending("Name the pull request to merge:", "merge", f"{slug} pr <n>")}
    number = pr["number"]
    now = host_write.pr_state(root, number)
    if not now.get("ok"):
        raise _unreachable(now, "Nothing was merged or recorded; checks are never assumed green.")
    if now["state"] in ("merged", "closed"):
        return _host_closed(project, root, slug, pr, now, yes, name)
    if now["state"] != "open" or now["draft"]:
        raise EngineError(f"Refused: pull request {number} is {'a draft' if now['draft'] else now['state']}. "
                          "Only an open, ready pull request is merged.")
    blocking = changes_needed(project, pr)
    if blocking and "merge-anyway" not in flags:
        raise EngineError(f"Refused: pull request {number} has changes needed by "
                          + ", ".join(f"{row['reviewer']} ({str(row['at'])[:10]})" for row in blocking)
                          + ". Nothing was merged. Answer the review first, or merge anyway with its own yes: "
                            f"`{sg.command_for('merge', slug)} merge-anyway`.")
    head = now["head"]
    checks = host_read.host_word(root, "ci-status", [str(number)])
    if checks["read"] != "ok":
        raise EngineError(f"Refused: the checks on pull request {number} could not be read: {checks['reason']}. "
                          "Nothing was merged or recorded; checks are never assumed green.")
    waiting = [row for row in checks["checks"] if row["state"] not in GREEN]
    if waiting:
        failing = [row for row in waiting if row["state"] == "fail"]
        bug = (f"\nA failing check that is a bug: `{wt.command('build', 'fix-bug', slug, chr(34) + '<what fails>' + chr(34), 'seen-in-ci')}`."
               if failing else "")
        raise EngineError(f"Refused: pull request {number} has checks that are not green:\n"
                          + "\n".join(f"- {row['state']}: {row['name']}" for row in waiting)
                          + f"\nNothing was merged. When they pass, run the same words again: "
                            f"`{sg.command_for('merge', slug)}`." + bug)
    count = len(checks["checks"])
    seen = f"{count} check{'s' if count != 1 else ''} green" if count else "no checks on it"
    gate = _approval_gate(project, state, slice_rec, branch, root, slug, number)
    keep, why_keep = "keep-branch" in flags, "keep-branch was said"
    if not keep:
        into = host_write.prs_into(root, branch["name"])
        if not into.get("ok"):
            keep, why_keep = True, "the host list of pull requests into it could not be read"
        elif into["prs"]:
            keep = True
            why_keep = ("pull request " + ", ".join(str(row["number"]) for row in into["prs"])
                        + f" still goes into {branch['name']}")
    branch_text = f"keep the source branch ({why_keep})" if keep else "let the host delete the source branch"
    notes = []
    if blocking:
        notes.append("merge-anyway: the changes-needed review by "
                     + ", ".join(row["reviewer"] for row in blocking) + " is overridden by this yes")
    if "on-branch" in flags:
        notes.append("on-branch noted")
    met = _met_holds(state, slice_rec, pr, branch, flags)
    if met:
        notes.append("for-release meets the hold of " + ", ".join(
            f"question {handle(row['question'])} (waits for {row['waits_for']})" for row in met)
            + "; it is lifted as met")
    elif "for-release" in flags:
        notes.append("for-release noted; no hold of this spec waits for this release")
    note_text = "".join(f" {note[0].upper() + note[1:]}." for note in notes)
    gate_text = "".join(f"; {line}" for line in gate["lines"])
    if not yes:
        return {"wrote": False, "number": number, "head": head, "checks": checks["checks"], "keep_branch": keep,
                "blocking": blocking,
                "text": f"Would merge pull request {number} ({branch['name']} into {pr['into']}) with a merge commit, "
                        f"head {str(head)[:12]} pinned ({seen}{gate_text}), and {branch_text}.{note_text} Would "
                        "append pr.merged"
                        + ("" if keep else " and branch.deleted") + (" and question.unheld (met)" if met else "")
                        + (f" and {len(gate['events'])} approval.skipped (implied)" if gate["events"] else "")
                        + ", then tick the merged tasks. Wrote nothing.\n",
                "ending": sg.preview_ending(slug, "merge")}
    done = host_write.merge(root, number, head, delete_branch=not keep)
    if not done.get("ok"):
        raise _unreachable(done, "Nothing was merged or recorded.")
    if not done["merged"]:
        raise EngineError(f"Refused: the host did not merge pull request {number}: {done['reason']}. Nothing was "
                          "recorded, and the merge is not retried.")
    events = [sg.event("pr.merged", {"pr": pr["pr"], "commit": done["commit"], "on": now_utc(), "seen": "host"})]
    if done.get("branch_deleted") and not keep:
        events.append(sg.event("branch.deleted", {"branch": branch["branch"], "seen": "host"}))
    for question, scope in dict.fromkeys((row["question"], row["scope"]) for row in met):
        # A8 D12 (2.0.0-alpha.35): the release this hold waited for is merged, so the hold is met. Since
        # 2.0.0-alpha.47 only that hold is lifted (its scope); a hold of the same question this merge did not meet stays.
        events.append(sg.event("question.unheld", {"question": question, "how": "met", "scope": scope}))
    # C046: an implied approval at the merge is recorded with the merge, with its spec Trace line.
    events += gate["events"]
    if gate["trace"]:
        from crav1_2.approval_gate import write_trace  # noqa: PLC0415

        write_trace(project, slug, gate["trace"])
    append_events(project, events, host_root=root)
    result = {"wrote": True, "number": number, "commit": done["commit"], "keep_branch": keep,
              "appended": [e["type"] for e in events], "gate_lines": gate["lines"],
              "text": f"Merged pull request {number} with merge commit {done['commit'][:12]} ({seen}{gate_text})"
                      + (f"; kept {branch['name']} ({why_keep})" if keep else "") + ". Appended "
                      + ", ".join(e["type"] for e in events) + ".\n",
              "ending": sg.ending("Switch to the base branch and remove the merged branch:", "tidy", slug)}
    result.update(_tick_after(project, slug, result, name, root))
    result.update(_runs_after(project, root, repo_name, pr["into"], slug, result["ending"]))
    return result


def _approval_gate(project: Path, state: dict, slice_rec: dict | None, branch: dict, root: Path, slug: str,
                   number: int) -> dict:
    """The approval gate at the merge (C046, 1.x gate-skip.md): an open approval on the pull request's tasks is
    implied by a test-only, docs-only or chore-only change, else the merge stops with one card (wait, or skip with a
    typed reason through record-approval). The merge line carries every gate note of its tasks, earlier ones too."""
    from crav1_2 import approval_gate as ag  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415

    empty = {"lines": [], "events": [], "trace": []}
    if not slice_rec:
        return empty
    placed = vm._branch_names(state)[0]
    tasks = [task for task, name in placed.items() if name == branch.get("name")]
    if not tasks:
        return empty
    rows = ag.check(state, read_events(project), slice_rec["slice"], tasks, root)
    asked = [row for row in rows if row["result"] == "ask"]
    if asked:
        raise EngineError(f"Refused: an approval holds the tasks of pull request {number}, and the change is not "
                          "only tests, docs or chores. Nothing was merged.\n" + "".join(ag.card(row, "merge", slug)
                                                                                        for row in asked)
                          + f"Wait for the approval (`{wt.command('walk', 'record-approval', slug)}` records it), or "
                            f"skip it with the user's typed reason: `record-approval {slug} gate merge skip reason "
                            "\"<reason>\"`; then merge again.")
    on = now_utc()[:10]
    data = [ag.skipped_data(row, "merge", "implied", row["reason"], None, on) for row in rows]
    lines = ag.notes_for(state, tasks) + [row["line"] for row in rows]
    return {"lines": lines, "events": [sg.event("approval.skipped", item) for item in data],
            "trace": [ag.trace_entry(state, "merge", item) for item in data]}


def _met_holds(state: dict, slice_rec: dict | None, pr: dict, branch: dict, flags: set[str]) -> list[dict]:
    """With for-release: the live holds of this spec whose waits_for this merge meets (A8 D12, 2.0.0-alpha.35)."""
    from crav1_2 import holds as hl  # noqa: PLC0415

    if "for-release" not in flags or not slice_rec:
        return []
    names = tuple(name for name in (branch.get("name"), pr.get("into")) if name)
    return [row for row in hl.live_holds(state, slice_rec["slice"])
            if hl.waits_met(row.get("waits_for"), pr.get("number"), names)]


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
                          f"the log shows as merged; merge first: `{sg.command_for('merge', slug)}`.")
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
    end = wt.run_next("See which tasks are ready to build next:", "walk", "ready-check", slug)
    return {"wrote": True, "branch": branch, "base": base, "deleted": deleted, "text": text, "ending": end}
