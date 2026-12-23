"""``review``: read a pull request and shape its review (2.0.0-alpha.24; C112, C113, decision N).

``review_word`` dispatches every ``review`` sub-word. This module holds the reading words, all read-only:

- ``review pick <pr>``: takes ``123``, ``pr82``, ``PR 82``, ``#82``, a GitHub or Azure DevOps pull request URL, or
  ``<repo> <n>``. No reference refuses and asks which one; it never picks the newest, and a branch name is not a
  pull request. A URL or ``<repo> <n>`` must match this remote or an entry of the client repo record. The pull request
  must be open (a draft counts); any other state stops and is named, never reopened. A host that is not signed in
  stops and names the CLI; it never falls back to the other host.
- ``review read <pr>``: the state, the checks (``ci-status``), the threads (``pr-threads``), and the diff read
  with git from the refs already on disk (the engine never fetches), capped at 400 lines; the slice's spec, plan,
  tasks and verify files found through the head branch's record in the log, and the verify rows of the tasks the
  branch carries. Added lines are scanned for secrets; a secret is a finding with its path and kind, never its value.
- ``review areas <pr>``: the changed files split into review areas by top folder (at most 8), each with the spec,
  task and verify lines that mention its files or the branch's tasks, and the fixed check list every review
  walks. Each area is a unit a later rework can hand to one fresh reviewer worker (decision N); none starts here.

Every word takes ``repo <name>`` from the client repo record as the ship words do: the git and host work happen in
that repo, the specs and the log stay where the kit lives.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import host_read, host_write
from crav1_2 import repos as repos_record
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError
from crav1_2.names import PROJECT_DIR
from crav1_2.paths import REPOS_JSON, spec_rel

# 2.0.0-alpha.39: thread (thread.recorded), nominate (thread fixes for fix-item) and findings (the review's findings
# as finding.recorded kind pr) write, after a yes.
WORDS = ("pick", "read", "areas", "threads", "fix-plan", "draft", "record", "post", "posted", "plain", "thread",
         "nominate", "findings")
READ_ONLY = ("pick", "read", "areas", "threads", "fix-plan", "draft", "record", "plain")
USAGE = ("review pick|read|areas|threads|fix-plan|record <pr> | review draft <pr> findings-file <path> | "
         "review findings <pr> findings-file <path> | review thread <pr> <thread> [reply \"<text>\"] | "
         "review nominate <pr> | "
         "review post <pr> body-file <path> [verdict <v>] [kind review|re-review] [head <sha>] | review posted <pr> "
         "[verdict <v>] [kind review|re-review] [head <sha>] | review plain (the text on stdin); <pr> is 123, pr82, "
         "PR 82, #82, a pull request URL or <repo> <n>; each takes [repo <name>], and post and posted take yes at the "
         "end")
PATCH_CAP = 400
MAX_AREAS = 8
ROOT_AREA = "(root)"
NO_PLAN = "no plan exists yet: the review checks against the tasks and the change"
_REF = re.compile(r"^(?:pr)?#?(\d{1,9})$", re.I)
CHECKS = ("spec and tasks", "tests", "secrets", "merge order")
# The kit's own record (the event log and its record commits) is never part of the change under review.
NOT_KIT = ("--", ".", f":(exclude){PROJECT_DIR}")


def review_word(project: Path, args: list[str]) -> dict:
    words = list(args)
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: review takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = words[0], words[1:]
    if word == "plain":
        # 2.0.0-alpha.28: the shared posted-text check, on text read from stdin. Every outside write runs it.
        import sys  # noqa: PLC0415

        from crav1_2.review_post import plain_word  # noqa: PLC0415

        # 2.0.0-alpha.42: `feature [<name>]` adds the positive check that the text says feature.
        if rest and rest[0] != "feature":
            raise EngineError("Refused: review plain takes the text on stdin, and only feature [<name>] as words.")
        feature = (" ".join(rest[1:]) or True) if rest else None
        return plain_word(sys.stdin.read(), feature)
    rest, name = sg.take_repo(rest)
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        if word in READ_ONLY:
            raise EngineError(f"Refused: review {word} only reads; it takes no yes.")
        rest = rest[:-1]
    if word in ("pick", "read", "areas"):
        number, name, rest = pr_ref(project, rest, name)
        return {"pick": pick_word, "read": read_word, "areas": areas_word}[word](project, number, name, rest)
    if word in ("threads", "fix-plan"):
        from crav1_2 import review_threads  # noqa: PLC0415  loaded only for these words

        number, name, rest = pr_ref(project, rest, name)
        return {"threads": review_threads.threads_word,
                "fix-plan": review_threads.fix_plan_word}[word](project, number, name, rest)
    if word in ("thread", "nominate"):
        from crav1_2 import review_threads  # noqa: PLC0415

        number, name, rest = pr_ref(project, rest, name)
        return {"thread": review_threads.thread_word,
                "nominate": review_threads.nominate_word}[word](project, number, name, rest, yes)
    from crav1_2 import review_post  # noqa: PLC0415  loaded only for these words

    number, name, rest = pr_ref(project, rest, name)
    return review_post.post_words(project, word, number, name, rest, yes)


# The pull request reference ------------------------------------------------------


def _known_repos(project: Path) -> list[dict]:
    try:
        return repos_record.read(project)
    except EngineError:
        return []


def _remote_place(root: Path) -> dict:
    """The host place of the repo's remote, read the way the host lookup reads it."""
    return host_read.host_of(host_read._remote_url(root))


def _same_place(one: dict, other: dict) -> bool:
    keys = ("host", "owner", "repo") if one.get("host") == "github" else ("host", "org", "project", "repo")
    return bool(one) and all(str(one.get(key) or "").lower() == str(other.get(key) or "").lower() for key in keys)


def pr_ref(project: Path, rest: list[str], name: str | None) -> tuple[int, str | None, list[str]]:
    """The pull request number, the repo name to use, and the words left. Refuses what is not a pull request."""
    words = list(rest)
    ask = (f"Refused: which pull request? Name it: `review pick <number>` (or its URL). The review never picks the "
           f"newest. Words: {USAGE}.")
    if not words:
        raise EngineError(ask)
    first = words[0]
    if first.lower() == "pr" and len(words) > 1 and words[1].isdigit():
        return int(words[1]), name, words[2:]
    match = _REF.fullmatch(first)
    if match:
        return int(match.group(1)), name, words[1:]
    known = _known_repos(project)
    if first.startswith(("http://", "https://")):
        place = host_read.host_of(first)
        number = re.search(r"/pull(?:request)?/(\d+)", first)
        if not place or not number:
            raise EngineError(f"Refused: {first} is not a GitHub or Azure DevOps pull request URL.")
        repo_name = name
        if name is None:
            here = _remote_place(sg.code_root(project, None)[0]) if sg.out(project, "rev-parse", "--show-toplevel") \
                else {}
            if not _same_place(place, here):
                entry = next((item for item in known if item["repo"].lower() == str(place.get("repo")).lower()), None)
                if entry is None:
                    raise EngineError(f"Refused: {first} is in {place.get('repo')}, but this remote is "
                                      f"{here.get('repo') or 'not on a known host'} and {REPOS_JSON} has no "
                                      f"{place.get('repo')}. Name a pull request of this repo, or add the repo first.")
                repo_name = entry["repo"]
        else:
            root, _ = sg.code_root(project, name)
            here = _remote_place(root)
            if not _same_place(place, here):
                raise EngineError(f"Refused: {first} is in {place.get('repo')}, but repo {name} is "
                                  f"{here.get('repo') or 'not on a known host'}. Name both the same way.")
        return int(number.group(1)), repo_name, words[1:]
    if len(words) > 1 and _REF.fullmatch(words[1]):
        entry = next((item for item in known if item["repo"] == first), None)
        if entry is None:
            names = ", ".join(item["repo"] for item in known) or "none recorded"
            raise EngineError(f"Refused: {first} is not this repo or a repo in {REPOS_JSON} (repos: {names}).")
        if name is not None and name != first:
            raise EngineError(f"Refused: the words name repo {first} and repo {name}. Name one.")
        return int(_REF.fullmatch(words[1]).group(1)), first, words[2:]
    if sg.out(project, "rev-parse", "--verify", "-q", f"refs/heads/{first}") or "/" in first:
        raise EngineError(f"Refused: {first} is a branch name, not a pull request. Name the pull request: "
                          "`review pick <number>`.")
    raise EngineError(ask)


# Reading -------------------------------------------------------------------------


def _unreachable(found: dict, what: str) -> EngineError:
    host = host_read.HOST_NAME.get(found.get("host") or "", "the host")
    return EngineError(f"Refused: {host} could not be read: {found.get('reason')}. {what} Sign that host's CLI in "
                       "(gh auth login, or az login) and run the same words again; the other host is never tried.")


def open_pr(project: Path, number: int, name: str | None) -> dict:
    """The code root, the repo name and the pull request state; refuses one that is not open."""
    root, repo_name = sg.code_root(project, name)
    now = host_write.pr_state(root, number)
    if not now.get("ok"):
        raise _unreachable(now, "Nothing was read.")
    if now["state"] != "open":
        raise EngineError(f"Refused: pull request {number} is {now['state']}. A review reads an open pull request "
                          "(a draft counts); it is never reopened here.")
    return {"root": root, "repo": repo_name, "number": number, "pr": now, "host": now.get("host")}


# The review-pr skill word for an engine ending word (2.0.0-alpha.28: the final words).
SKILL_WORDS = {"review": "review-pr", "rereview": "re-review", "fix": "answer-threads", "status": "pr-status"}


def ending(text: str, word: str, number: int, name: str | None) -> str:
    where = f" repo {name}" if name else ""
    done = wt.run_next(text, "review-pr", SKILL_WORDS[word], str(number), *(["repo", name] if name else [])) \
        if word in SKILL_WORDS else f"Run next:\n{text}\n`review {word} {number}{where}`\n"
    check_ending(done)
    return done


def _commit_here(root: Path, ref: str | None) -> bool:
    return bool(ref) and bool(sg.out(root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"))


def refs(ctx: dict) -> dict:
    """The base and head refs the diff reads, from what is on disk; notes when something is missing."""
    root, pr = ctx["root"], ctx["pr"]
    remote_name = sg.remote(root) or "origin"
    notes, base, head = [], None, None
    for ref in (f"refs/remotes/{remote_name}/{pr.get('base')}", f"refs/heads/{pr.get('base')}"):
        if pr.get("base") and _commit_here(root, ref):
            base = ref
            break
    if _commit_here(root, pr.get("head")):
        head = pr["head"]
    else:
        for ref in (f"refs/remotes/{remote_name}/{pr.get('branch')}", f"refs/heads/{pr.get('branch')}"):
            if pr.get("branch") and _commit_here(root, ref):
                head = ref
                break
        if head:
            notes.append(f"The host's head {str(pr.get('head'))[:12]} is not here; read {head} as it is on disk. "
                         f"`git fetch {remote_name} {pr.get('branch')}` brings the host's.")
    if base is None:
        notes.append(f"The base {pr.get('base')} is not here: `git fetch {remote_name} {pr.get('base')}` brings it.")
    if head is None:
        notes.append(f"The head {pr.get('branch')} is not here: `git fetch {remote_name} {pr.get('branch')}` brings "
                     "it.")
    return {"base": base, "head": head, "notes": notes,
            "head_sha": sg.out(root, "rev-parse", f"{head}^{{commit}}") if head else None}


def changed_files(root: Path, base: str, head: str) -> list[dict]:
    rows = []
    for line in sg.out(root, "diff", "--numstat", f"{base}...{head}", *NOT_KIT).splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            added, removed, path = parts
            rows.append({"path": path, "added": int(added) if added.isdigit() else 0,
                         "removed": int(removed) if removed.isdigit() else 0})
    return rows


def patch(root: Path, base: str, head: str) -> dict:
    """The patch capped at PATCH_CAP lines, the files it cut, and the secrets in the added lines (kind and path)."""
    from crav1_2.redact import secret_kinds  # noqa: PLC0415

    lines = sg.out(root, "diff", f"{base}...{head}", *NOT_KIT).splitlines()
    shown, cut_files, secrets, path = lines[:PATCH_CAP], [], [], None
    for index, line in enumerate(lines):
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
            if index >= PATCH_CAP and path not in cut_files:
                cut_files.append(path)
            continue
        if index >= PATCH_CAP and path and path not in cut_files:
            cut_files.append(path)
        if line.startswith("+") and path:
            for kind in secret_kinds(line[1:]):
                if (path, kind) not in secrets:
                    secrets.append((path, kind))
    return {"lines": shown, "more": max(0, len(lines) - PATCH_CAP), "cut_files": cut_files,
            "secrets": [{"path": item[0], "kind": item[1]} for item in secrets]}


def slice_files(project: Path, state: dict, branch: str | None, repo_name: str | None) -> dict:
    """The head branch's record, its slice and the slice files, from the log."""
    record = sg.branch_record(state, branch, repo_name) if branch else None
    if record is None and branch:
        record = next((rec for rec in (state.get("branches") or {}).values() if rec.get("name") == branch), None)
    if record is None:
        return {"record": None, "slug": None, "files": {}, "tasks": []}
    slug = next((slug for slug, rec in vm.slices_by_slug(state).items() if rec["slice"] == record.get("slice")), None)
    files = {}
    if slug:
        for name in ("spec.md", "plan.md", "tasks.md", "verify.md"):
            rel = spec_rel(slug, name)
            files[name] = rel if (Path(project) / rel).is_file() else None
    return {"record": record, "slug": slug, "files": files, "tasks": list(record.get("tasks") or [])}


def verify_lines(project: Path, state: dict, found: dict) -> list[str]:
    if not found["slug"] or not found["tasks"]:
        return []
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2.verify import row_line, task_rows  # noqa: PLC0415

    rows = task_rows(state, found["record"]["slice"], cl.ordered_events(project))
    return [row_line(row) for row in rows if row["task"] in found["tasks"]]


def gather(project: Path, number: int, name: str | None) -> dict:
    from crav1_2.repo import show_state  # noqa: PLC0415

    ctx = open_pr(project, number, name)
    state = show_state(project)
    ctx["state"] = state
    ctx["refs"] = refs(ctx)
    base, head = ctx["refs"]["base"], ctx["refs"]["head"]
    ctx["files"] = changed_files(ctx["root"], base, head) if base and head else []
    ctx["slice"] = slice_files(project, state, ctx["pr"].get("branch"), ctx["repo"])
    return ctx


# Words ---------------------------------------------------------------------------


def _head_line(ctx: dict) -> str:
    pr = ctx["pr"]
    kind = "a draft" if pr.get("draft") else "open"
    where = f" in repo {ctx['repo']}" if ctx["repo"] else ""
    return (f"Pull request {ctx['number']}{where} on {host_read.HOST_NAME.get(ctx['host'], 'the host')}: {kind}, "
            f"{pr.get('branch')} into {pr.get('base')}, head {str(pr.get('head') or '?')[:12]}.")


def pick_word(project: Path, number: int, name: str | None, rest: list[str]) -> dict:
    full = "full" in rest
    extra = [word for word in rest if word != "full"]
    if extra:
        raise EngineError(f"Refused: review pick takes the pull request, then optional full. Got {extra[0]}.")
    ctx = open_pr(project, number, name)
    lines = [_head_line(ctx)]
    out = {"wrote": False, "number": number, "repo": ctx["repo"], "host": ctx["host"], "state": ctx["pr"]["state"],
           "draft": ctx["pr"]["draft"], "head": ctx["pr"].get("head"), "branch": ctx["pr"].get("branch"),
           "base": ctx["pr"].get("base")}
    plan = _rereview(project, ctx, full)
    out["rereview"] = plan
    lines += plan["lines"]
    out["text"] = "\n".join(lines) + "\n"
    word = "rereview" if plan and plan.get("mode") == "re-review" else "review"
    out["ending"] = ending("Read it, then review it against the spec, the tasks and the verify report:", word,
                           number, ctx["repo"])
    return out


def _rereview(project: Path, ctx: dict, full: bool) -> dict:
    """The re-review plan (C115), from the review record."""
    from crav1_2.review_post import rereview_plan  # noqa: PLC0415

    return rereview_plan(project, ctx, full)


def read_word(project: Path, number: int, name: str | None, rest: list[str]) -> dict:
    if rest:
        raise EngineError(f"Refused: review read takes the pull request only. Got {rest[0]}.")
    ctx = gather(project, number, name)
    root, base, head = ctx["root"], ctx["refs"]["base"], ctx["refs"]["head"]
    checks = host_read.host_word(root, "ci-status", [str(number)])
    threads = host_read.host_word(root, "pr-threads", [str(number)])
    lines = [_head_line(ctx), *ctx["refs"]["notes"]]
    lines.append("Checks: " + (checks["text"].strip() if checks["read"] == "ok" else f"not read ({checks['reason']})."))
    lines.append("Threads: " + (threads["text"].strip() if threads["read"] == "ok"
                                else f"not read ({threads['reason']})."))
    found = patch(root, base, head) if base and head else {"lines": [], "more": 0, "cut_files": [], "secrets": []}
    commits = sg.out(root, "log", "--format=%h %s", f"{base}..{head}", *NOT_KIT).splitlines() if base and head else []
    lines.append(f"Commits ({len(commits)}):")
    lines += [f"- {line}" for line in commits]
    lines.append(f"Files ({len(ctx['files'])}):")
    lines += [f"- {row['path']} +{row['added']} -{row['removed']}" for row in ctx["files"]]
    sl = ctx["slice"]
    if sl["slug"]:
        lines.append(f"Slice {sl['slug']} (from the branch record):")
        lines += [f"- {name_}: {rel or 'none'}" for name_, rel in sl["files"].items()]
        if not sl["files"].get("plan.md"):
            lines.append(NO_PLAN.capitalize() + ".")
        verify = verify_lines(project, ctx["state"], sl)
        lines.append("Verify rows of the branch's tasks:" if verify else "Verify rows: none for the branch's tasks.")
        lines += [f"- {line}" for line in verify]
    else:
        lines.append(f"The log has no branch record for {ctx['pr'].get('branch')}, so no slice is read; "
                     + NO_PLAN + ".")
        verify = []
    for item in found["secrets"]:
        lines.append(f"Finding (blocker): a secret ({item['kind']}) is added in {item['path']}; the value is not "
                     "shown. Remove it and rotate it.")
    if base and head:
        lines.append(f"Patch (`git diff {base}...{head}`):")
        lines += found["lines"]
        if found["more"]:
            lines.append(f"{found['more']} more lines: " + "; ".join(f"`git diff {base}...{head} -- {path}`"
                                                                     for path in found["cut_files"]))
    return {"wrote": False, "number": number, "repo": ctx["repo"], "host": ctx["host"], "pr": ctx["pr"],
            "checks": checks.get("checks", []), "checks_read": checks["read"], "threads": threads.get("threads", []),
            "threads_read": threads["read"], "commits": commits, "files": ctx["files"], "slice": sl["slug"],
            "slice_files": sl["files"], "plan": bool(sl["files"].get("plan.md")), "verify": verify,
            "secrets": found["secrets"], "patch_lines": len(found["lines"]), "more": found["more"],
            "notes": ctx["refs"]["notes"], "text": "\n".join(lines) + "\n",
            "ending": ending("Split the change into review areas:", "areas", number, ctx["repo"])}


def areas(files: list[dict]) -> list[dict]:
    """Review areas by top folder; root files form one area; at most MAX_AREAS, the rest merged into other."""
    groups: dict[str, list[str]] = {}
    for row in files:
        top = row["path"].split("/", 1)[0] if "/" in row["path"] else ROOT_AREA
        groups.setdefault(top, []).append(row["path"])
    names = sorted(groups, key=lambda key: (-len(groups[key]), key))
    if len(names) > MAX_AREAS:
        keep, rest = names[:MAX_AREAS - 1], names[MAX_AREAS - 1:]
        merged = [path for key in rest for path in groups[key]]
        groups = {key: groups[key] for key in keep} | {"other": merged}
        names = keep + ["other"]
    return [{"name": key, "files": groups[key]} for key in names]


def _mentions(project: Path, rels: list[str], files: list[str], handles: list[str]) -> list[str]:
    words = {Path(path).name for path in files} | set(files)
    task_re = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(h) for h in handles) + r")(?![\w-])") if handles \
        else None
    out = []
    for rel in rels:
        path = Path(project) / rel
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if any(word in line for word in words) or (task_re and task_re.search(line)):
                out.append(f"{rel}:{number}: {line.strip()[:140]}")
    return out[:8]


def areas_word(project: Path, number: int, name: str | None, rest: list[str]) -> dict:
    if rest:
        raise EngineError(f"Refused: review areas takes the pull request only. Got {rest[0]}.")
    ctx = gather(project, number, name)
    sl, state = ctx["slice"], ctx["state"]
    handles = [vm.task_handles(state).get(task, task) for task in sl["tasks"]]
    rels = [rel for rel in sl["files"].values() if rel]
    found = areas(ctx["files"])
    lines = [_head_line(ctx), *ctx["refs"]["notes"], f"{len(found)} review area{'s' if len(found) != 1 else ''}:"]
    for area in found:
        area["lines"] = _mentions(project, rels, area["files"], handles)
        lines.append(f"## {area['name']} ({len(area['files'])} file{'s' if len(area['files']) != 1 else ''})")
        lines += [f"- {path}" for path in area["files"]]
        lines += [f"  {line}" for line in area["lines"]] or ["  (no spec, task or verify line names these files)"]
    order = _merge_order(state, sl, ctx)
    checks = [f"- spec and tasks: {sl['slug'] or 'no slice recorded'}"
              + ("" if sl["files"].get("plan.md") else f"; {NO_PLAN}"),
              "- tests: does each changed behaviour have a test", "- secrets: no secret added (review read scans)",
              f"- merge order: {order}"]
    lines += ["Every review walks:", *checks]
    lines.append("Each area is one unit; a later rework hands one area to one fresh reviewer worker with a handover.")
    return {"wrote": False, "number": number, "repo": ctx["repo"], "areas": found, "checks": list(CHECKS),
            "merge_order": order, "plan": bool(sl["files"].get("plan.md")), "text": "\n".join(lines) + "\n",
            "ending": ending("Review each area against the spec, the tasks and the verify report:", "review", number,
                             ctx["repo"])}


def _merge_order(state: dict, sl: dict, ctx: dict) -> str:
    record = sl["record"]
    if not record:
        return "the kit has none"
    others = []
    for pr in (state.get("prs") or {}).values():
        branch = (state.get("branches") or {}).get(pr.get("branch")) or {}
        if pr.get("state") == "open" and branch.get("slice") == record.get("slice") and \
                branch.get("branch") != record.get("branch") and pr.get("number") != ctx["number"]:
            others.append(f"#{pr['number']} {branch.get('name')}")
    return ("other open branches of the slice: " + ", ".join(sorted(others))) if others else "the kit has none"
