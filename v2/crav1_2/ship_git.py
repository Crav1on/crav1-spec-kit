"""``ship``: the ship words, git side (2.0.0-alpha.22): branch, catch-up; and the ``commit`` word.

The host side (pr, merge, tidy) is ``crav1_2.ship_pr``; ``ship_word`` below dispatches both. From
2.0.0-alpha.28 ship no longer offers commit or push: the ``commit`` word (``commit_command``) runs
``commit_word`` and, with ``and-push``, ``push_word``. Its slug is optional: a commit needs no spec on any
work branch, while ``main``, ``master``, ``develop``, the default branch and ``release/*`` stay refused (owner
decision, point 11), and a task commit on ``spec/<slug>`` is refused (A8 D11).

Each word given without ``yes`` prints a short plain preview of exactly what it would do and writes
nothing (no file, no commit, no push, no event). The same words with ``yes`` at the end do it. The owner's
closing yes is the one approval, so no approval event is written. A refusal starts with ``Refused:`` and
says what to do next; every result ends with the engine's ``Run next:`` naming the next step.

- ``ship branch <slug> [spec]``: makes the work branch ``feat/<slug>`` (or ``spec/<slug>`` while only
  specifying) from the base branch, switches to it, and appends ``branch.created`` (C020, C089).
- ``commit [<slug>] files <path>... message "<text>" [item <id>] [tasks <task>...]``: stages only the
  named files and commits them with the repo's own identity; strips tool attribution lines; adds the work
  item mention in the repo's form (``AB#<id>`` on GitHub, ``#<id>`` on Azure DevOps); appends
  ``commit.created`` through ``source_apply.record_commit`` so the source-change import skips it. With
  ``handover-file <path>`` (2.0.0-alpha.23, one task named, the file outside every repo) the checked
  five-field handover goes on that ``commit.created``.
- ``commit [<slug>] and-push``: a plain push of the current branch, the upstream set on the first push. Refused on
  a base branch and when the remote branch has commits this one lacks (the next step is catch-up).
- ``ship catch-up <slug>``: brings the base branch in by merging, never rebasing or squashing (C006).
  Refused with a dirty tree; stops on a conflict and lists the files.

Every word takes ``repo <name>`` from the client repo record: the git work happens in that repo, while the
specs and the log stay where the kit lives. Without it the work happens in the kit's own repo. git runs
only as argument lists, never through a shell, each with a timeout; there is no force, no ``--no-verify``,
no amend and no rebase anywhere.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from crav1_2 import repos as repos_record
from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError, PathGuardError
from crav1_2.event_types import BRANCH_NAME, SLUG
from crav1_2.ids import new_id
from crav1_2.names import PLUGIN_ID, PROJECT_DIR
from crav1_2.paths import REPOS_JSON, normalize_rel

# commit and push moved to the commit word in 2.0.0-alpha.28 (commit_command below).
WORDS = ("branch", "catch-up", "pr", "merge", "tidy", "release")
# The skill and word a user types for each engine word (2.0.0-alpha.28). The engine words stay.
SKILL_WORDS = {"branch": ("ship", "new-branch"), "commit": ("commit", None), "push": ("commit", "and-push"),
               "catch-up": ("ship", "catch-up"), "pr": ("ship", "open-pr"), "merge": ("ship", "merge-pr"),
               "tidy": ("ship", "tidy-up"), "release": ("ship", "release-pr")}
BASE_NAMES = ("main", "master", "develop")
GIT_TIMEOUT = 60
NET_TIMEOUT = 120
# Never in a git command here: no force, no hook skip, no history rewrite, no forced branch delete.
REFUSED_GIT = ("--force", "--force-with-lease", "-f", "--no-verify", "-n", "--amend", "-D", "--squash",
               "rebase", "reset", "filter-branch", "replace")
USAGE = ("ship branch <slug> [spec] [from-branch <name>] | ship catch-up <slug> | ship pr <slug> title \"<text>\" "
         "body-file <path> [draft] | ship merge <slug> | ship tidy <slug> | ship release [<source>] [into <target>] "
         "[draft]; each takes [repo <name>], and yes at the end to do it. Commit and push: the commit word")
# Tool attribution lines (1.x finalize-commit, tool-trailers.md): a tool's Co-authored-by, "Generated with".
_TOOL_MAIL = re.compile(
    r"cursoragent@cursor\.com|cursor\[bot\]|@anthropic\.com|claude\[bot\]|copilot|aider|codex|openai\.com"
    r"|gemini-code-assist|gemini@google\.com|jules|devin|codeium\.com|amazon-q-developer|cline|ampcode\.com"
    r"|sourcegraph\.com|jetbrains-ai", re.I)
_TRAILER = re.compile(r"^\s*co-authored-by\s*:", re.I)
_TOOL_LINE = re.compile(r"^\s*(?:\W+\s*)?generated with\b|^\s*made-with\s*:\s*cursor|^\s*claude-session\s*:"
                        r"|^\s*amp-thread-id\s*:", re.I)
_ITEM = re.compile(r"^(?:AB)?#?(\d{1,9})$")


# git -------------------------------------------------------------------------


def git(root: Path, *args: str, timeout: int = GIT_TIMEOUT, stdin: str | None = None,
        check: bool = False) -> subprocess.CompletedProcess:
    """One git command in ``root``, as an argument list. The repo's own identity decides who commits."""
    for arg in args:
        if arg.split("=", 1)[0] in REFUSED_GIT:
            raise EngineError(f"Refused: git {arg} never runs here.")
    env = {key: value for key, value in os.environ.items() if not key.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_EDITOR="true", GIT_MERGE_AUTOEDIT="no")
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                              timeout=timeout, check=False, env=env, shell=False)
    except subprocess.TimeoutExpired as exc:
        raise EngineError(f"Refused: git {args[0]} gave no answer within {timeout} s. Nothing more was done.") from exc
    except OSError as exc:
        raise EngineError("Refused: git could not be started.") from exc
    if check and done.returncode != 0:
        raise EngineError(f"Refused: git {args[0]} failed: {_first(done.stderr) or _first(done.stdout)}")
    return done


def out(root: Path, *args: str) -> str:
    done = git(root, *args)
    return done.stdout.strip() if done.returncode == 0 else ""


def _first(text: str | None) -> str:
    for line in str(text or "").splitlines():
        if line.strip():
            return line.strip()[:300]
    return ""


# Where -----------------------------------------------------------------------


def take_repo(words: list[str]) -> tuple[list[str], str | None]:
    """``repo <name>`` out of the words, anywhere."""
    if "repo" not in words:
        return words, None
    at = words.index("repo")
    if at + 1 >= len(words):
        raise EngineError(f"Refused: repo takes a name from {REPOS_JSON}, as in `repo sample-repo`.")
    name = words[at + 1]
    rest = words[:at] + words[at + 2:]
    if "repo" in rest:
        raise EngineError("Refused: say repo once.")
    return rest, name


def code_root(project: Path, name: str | None) -> tuple[Path, str | None]:
    """The git work tree the word acts on, and the repo name to record (None for the kit's own repo)."""
    if name is None:
        top = out(project, "rev-parse", "--show-toplevel")
        if not top:
            raise EngineError("Refused: the project is not in a git work tree. Ship words commit and push with git.")
        return Path(top), None
    entries = repos_record.read(project)
    entry = next((item for item in entries if item["repo"] == name), None)
    if entry is None:
        known = ", ".join(item["repo"] for item in entries) or "none recorded"
        raise EngineError(f"Refused: there is no repo {name} in {REPOS_JSON} (repos: {known}). "
                          "Run `repos list`.")
    where = Path(entry["location"])
    where = where if where.is_absolute() else (Path(project) / where)
    top = out(where, "rev-parse", "--show-toplevel") if where.is_dir() else ""
    if not top:
        raise EngineError(f"Refused: repo {name} at {entry['location']} is not a git work tree here.")
    return Path(top), name


def remote(root: Path) -> str | None:
    names = out(root, "remote").split()
    if "origin" in names:
        return "origin"
    return names[0] if len(names) == 1 else None


def default_branch(root: Path, remote_name: str | None) -> str:
    if remote_name:
        head = out(root, "symbolic-ref", "--short", "-q", f"refs/remotes/{remote_name}/HEAD")
        if head.startswith(remote_name + "/"):
            return head[len(remote_name) + 1:]
        for name in BASE_NAMES:
            if out(root, "rev-parse", "--verify", "-q", f"refs/remotes/{remote_name}/{name}"):
                return name
    for name in BASE_NAMES:
        if out(root, "rev-parse", "--verify", "-q", f"refs/heads/{name}"):
            return name
    return "main"


def is_base(name: str, default: str) -> bool:
    return name in (default, *BASE_NAMES) or name.startswith("release/")


def current(root: Path) -> str | None:
    """The current branch, or None for a detached head."""
    return out(root, "symbolic-ref", "--short", "-q", "HEAD") or None


def work_branch(root: Path, word: str) -> tuple[str, str, str | None]:
    """The current branch, the base, and the remote; refuses a detached head and a base branch."""
    name = current(root)
    if name is None:
        raise EngineError(f"Refused: the head is detached. Switch to the work branch first, then run ship {word} "
                          "again.")
    remote_name = remote(root)
    base = default_branch(root, remote_name)
    if is_base(name, base):
        raise EngineError(f"Refused: {name} is a base branch; implementation code is never committed or pushed "
                          f"there. Make a work branch first: `{command_for('branch', '<slug>')}`.")
    return name, base, remote_name


def dirty(root: Path) -> list[str]:
    lines = git(root, "status", "--porcelain", "--untracked-files=no").stdout.splitlines()
    return [line[3:] for line in lines if line.strip()]


# Log -------------------------------------------------------------------------


def event(kind: str, data: dict) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def slice_of(project: Path, slug: str) -> tuple[dict, dict | None]:
    """The folded state and the slice record for the slug (None when the slice has no record yet)."""
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415

    if not SLUG.fullmatch(slug or ""):
        raise EngineError(f"Refused: {slug} is not a slug. Words: {USAGE}.")
    require_init(project)
    state = show_state(project)
    return state, vm.slices_by_slug(state).get(slug)


def branch_record(state: dict, name: str, repo_name: str | None) -> dict | None:
    """The latest branch.created for this name and repo that is not deleted."""
    found = None
    for rec in sorted((state.get("branches") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["branch"])):
        if rec.get("name") == name and rec.get("repo") == repo_name and not rec.get("deleted"):
            found = rec
    return found


def task_refs(state: dict, slice_rec: dict | None, refs: list[str], slug: str) -> list[str]:
    """Task handles (T1) or ids of the slice, as task ids."""
    if not refs:
        return []
    tasks = vm.slice_tasks(state, slice_rec["slice"]) if slice_rec else []
    handles = vm.task_handles(state)
    by_ref = {task["task"]: task["task"] for task in tasks}
    by_ref.update({handles[task["task"]]: task["task"] for task in tasks})
    found = []
    for ref in refs:
        if ref not in by_ref:
            raise EngineError(f"Refused: {ref} is not a task of {slug}. Add it first: `task-add {slug} \"<label>\"`.")
        if by_ref[ref] not in found:
            found.append(by_ref[ref])
    return found


def command_for(word: str, *args: str) -> str:
    """The skill command a user types for one engine ship word (2.0.0-alpha.28: the final words)."""
    skill, text = SKILL_WORDS[word]
    return wt.command(skill, text, *args)


def ending(text: str, word: str, slug: str | None) -> str:
    done = f"Run next:\n{text}\n`{command_for(word, slug)}`\n"
    check_ending(done)
    return done


def preview_ending(slug: str | None, word: str) -> str:
    return ending("Say yes to do exactly this; the skill adds yes to the same words:", word, slug)


# Words -----------------------------------------------------------------------


def ship_word(project: Path, args: list[str]) -> dict:
    words = list(args)
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: ship takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = words[0], words[1:]
    rest, name = take_repo(rest)
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        rest = rest[:-1]
    if word == "release":
        from crav1_2.ship_release import release_word  # noqa: PLC0415  branches, not a slice (2.0.0-alpha.24)

        return release_word(project, rest, name, yes)
    if not rest:
        raise EngineError(f"Refused: ship {word} takes the slice slug next. Words: {USAGE}.")
    slug, rest = rest[0], rest[1:]
    if word in ("pr", "merge", "tidy"):
        from crav1_2.ship_pr import host_word  # noqa: PLC0415  the host side (ship_pr, host_write)

        return host_word(project, word, slug, rest, name, yes)
    handler = {"branch": branch_word, "catch-up": catch_up_word}[word]
    return handler(project, slug, rest, name, yes)


def branch_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    """A work branch for the slice from the base branch, and its branch.created."""
    from crav1_2.repo import append_events  # noqa: PLC0415

    words, spec, source = list(rest), False, None
    while words:
        word = words.pop(0)
        if word == "spec" and not spec:
            spec = True
        elif word == "from-branch" and source is None and words:
            source = words.pop(0)
            if not BRANCH_NAME.fullmatch(source) or ".." in source:
                raise EngineError(f"Refused: {source} is not a branch name.")
        else:
            raise EngineError("Refused: ship branch takes the slug, then optional spec (a specify-only branch) and "
                              "from-branch <name> (start from that branch; the pull request goes into it).")
    state, slice_rec = slice_of(project, slug)
    root, repo_name = code_root(project, name)
    branch = f"{'spec' if spec else 'feat'}/{slug}"
    remote_name = remote(root)
    base = default_branch(root, remote_name)
    here = current(root)
    if out(root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}"):
        raise EngineError(f"Refused: {branch} already exists. Switch to it, or name the work by another slug.")
    start = here if here and is_base(here, base) else base
    if source is not None:
        # from-branch (2.0.0-alpha.28): a branch stacked on another work branch; that branch is its base.
        start = base = source
    if not out(root, "rev-parse", "--verify", "-q", f"refs/heads/{start}"):
        raise EngineError(f"Refused: there is no local {start} branch to start {branch} from.")
    tasks = []
    if slice_rec:
        taken = {task for rec in (state.get("branches") or {}).values() for task in rec.get("tasks") or []}
        tasks = [task["task"] for task in vm.slice_tasks(state, slice_rec["slice"])
                 if not task.get("removed") and not task.get("done") and task["task"] not in taken]
    appends = ([] if slice_rec else ["slice.created"]) + ["branch.created"]
    text = (f"Would make {branch} from {start}{' in repo ' + repo_name if repo_name else ''}, switch to it, and "
            f"append {', then '.join(appends)} (base {base}, {len(tasks)} open task{'s' if len(tasks) != 1 else ''}).")
    if not yes:
        return {"wrote": False, "branch": branch, "base": base, "text": text + " Wrote nothing.\n",
                "ending": preview_ending(slug, "branch")}
    git(root, "switch", "-c", branch, start, check=True)
    events = []
    slice_id = slice_rec["slice"] if slice_rec else new_id("slice")
    if not slice_rec:
        events.append(event("slice.created", {"slice": slice_id, "slug": slug, "label": slug.replace("-", " ")}))
    data = {"branch": new_id("branch"), "name": branch, "base": base, "slice": slice_id, "tasks": tasks}
    if repo_name:
        data["repo"] = repo_name
    events.append(event("branch.created", data))
    append_events(project, events)
    return {"wrote": True, "branch": branch, "base": base, "appended": appends,
            "text": f"Made {branch} from {start} and switched to it. Appended {', '.join(appends)}.\n",
            "ending": ending("When the work is done, commit the named files:", "commit", slug)}


# commit ------------------------------------------------------------------------


def clean_message(text: str) -> tuple[str, list[str]]:
    """The message without tool attribution lines (C108), and the lines taken out."""
    kept, dropped = [], []
    for line in text.replace("\r\n", "\n").split("\n"):
        tool = (_TRAILER.match(line) and _TOOL_MAIL.search(line)) or _TOOL_LINE.match(line)
        (dropped if tool else kept).append(line)
    while kept and not kept[-1].strip():
        kept.pop()
    return "\n".join(kept).strip("\n"), [line.strip() for line in dropped]


def mention(root: Path, item: str) -> str:
    """The work item mention in the repo's form: AB#<id> on GitHub, #<id> on Azure DevOps (C107)."""
    from crav1_2.host_read import host_of  # noqa: PLC0415

    if item.startswith(("AB#", "#")) and _ITEM.fullmatch(item):
        return item
    match = _ITEM.fullmatch(item)
    if not match:
        raise EngineError(f"Refused: {item} is not a work item id. Give the number, as in `item 52`.")
    urls = [line.split()[1] for line in out(root, "remote", "-v").splitlines() if line.endswith("(fetch)")]
    hosts = {host_of(url).get("host") for url in urls}
    if hosts == {"github"}:
        return f"AB#{match.group(1)}"
    if hosts == {"azure"}:
        return f"#{match.group(1)}"
    raise EngineError("Refused: the git remotes do not say GitHub or Azure DevOps, so the mention has no form. "
                      "Give it in full, as in `item AB#52` or `item #52`.")


def _commit_words(rest: list[str]) -> dict:
    keys = {"files": [], "message": None, "item": None, "tasks": [], "handover-file": None, "and-push": False}
    current_key = None
    for word in rest:
        if word == "and-push" and not keys["and-push"] and not str(current_key).endswith("-value"):
            keys["and-push"] = True
            current_key = None
            continue
        if word in ("files", "tasks") and not keys[word]:
            current_key = word
            continue
        if word in ("message", "item", "handover-file") and keys[word] is None and current_key != (word + "-value"):
            current_key = word + "-value"
            continue
        if current_key in ("files", "tasks"):
            keys[current_key].extend(part for part in word.split(",") if part) if current_key == "tasks" \
                else keys[current_key].append(word)
        elif current_key in ("message-value", "item-value", "handover-file-value"):
            key = current_key[:-6]
            if keys[key] is not None:
                raise EngineError(f"Refused: say {key} once, with its text in quotes.")
            keys[key] = word
            current_key = None
        else:
            raise EngineError(f"Refused: commit takes files <path>..., message \"<text>\", then optional item "
                              f"<id>, tasks <task>... and and-push. Got {word}.")
    if keys["and-push"] and not keys["files"] and keys["message"] is None and not keys["tasks"] \
            and keys["item"] is None and keys["handover-file"] is None:
        return keys  # and-push alone: push only, nothing to commit
    if not keys["files"]:
        raise EngineError("Refused: name the files to commit: files <path>.... Nothing else is staged.")
    if not keys["message"] or not keys["message"].strip():
        raise EngineError("Refused: give the commit message: message \"<subject>\".")
    return keys


def _paths(root: Path, files: list[str]) -> list[str]:
    rels = []
    for raw in files:
        path = Path(raw)
        if path.is_absolute():
            try:
                raw = path.resolve().relative_to(root.resolve()).as_posix()
            except ValueError as exc:
                raise EngineError(f"Refused: {raw} is outside the repo {root.name}.") from exc
        try:
            rel = normalize_rel(raw)
        except PathGuardError as exc:
            raise EngineError(f"Refused: {raw} is outside the repo or not a plain path.") from exc
        if rel == ".git" or rel.startswith(".git/") or any(ch in rel for ch in "*?[]"):
            raise EngineError(f"Refused: {raw} is not a file path ship may stage.")
        full = (root / rel)
        try:
            full.resolve().relative_to(root.resolve())
        except ValueError as exc:
            raise EngineError(f"Refused: {raw} leads outside the repo.") from exc
        if full.is_dir():
            raise EngineError(f"Refused: {raw} is a folder. Name the files, one by one.")
        if rel not in rels:
            rels.append(rel)
    changed = set(git(root, "status", "--porcelain", "-z", "--untracked-files=all", "--", *rels).stdout.split("\0"))
    names = {entry[3:] for entry in changed if len(entry) > 3}
    unchanged = [rel for rel in rels if rel not in names]
    if unchanged:
        raise EngineError(f"Refused: {', '.join(unchanged)} has no change to commit, or is ignored.")
    return rels


COMMIT_KEYS = ("files", "message", "item", "tasks", "handover-file", "and-push")
COMMIT_USAGE = ("commit [<slug>] files <path>... message \"<text>\" [item <id>] [tasks <task>...] "
                "[handover-file <path>] [and-push] | commit [<slug>] and-push; each takes [repo <name>], and yes at "
                "the end to do it")
_WORK_ITEM = re.compile(r"^Work item:\s*((?:AB)?#?\d{1,9})\s*$", re.M)
_SLUG_BRANCH = re.compile(r"^(?:feat|spec|fix)/([a-z0-9]+(?:-[a-z0-9]+)*)$")


def commit_command(project: Path, args: list[str]) -> dict:
    """``commit`` (2.0.0-alpha.28): the files you name, committed in the house style; ``and-push`` pushes after.

    The slug is optional: with none, the branch name gives it when it is ``feat/<slug>``, ``spec/<slug>`` or
    ``fix/<slug>`` of a recorded spec, and else the commit has no spec at all. Base branches stay refused.
    """
    words, name = take_repo(list(args))
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words = words[:-1]
    slug = None
    if words and words[0] not in COMMIT_KEYS:
        slug = words.pop(0)
        if not SLUG.fullmatch(slug):
            raise EngineError(f"Refused: {slug} is not a slug. Words: {COMMIT_USAGE}.")
    return commit_word(project, slug, words, name, yes)


def _spec_context(project: Path, state: dict, slug: str | None, branch: str) -> tuple[str | None, dict | None]:
    """The spec the commit belongs to: the slug said, else the one the branch name gives, else none."""
    if slug is None:
        match = _SLUG_BRANCH.fullmatch(branch)
        if match and match.group(1) in vm.slices_by_slug(state):
            slug = match.group(1)
    return slug, (vm.slices_by_slug(state).get(slug) if slug else None)


def work_item(project: Path, slug: str | None) -> str | None:
    """The ``Work item: <id>`` line of a spec's work-item file, when it has one."""
    if not slug:
        return None
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    path = Path(project) / spec_rel(slug, "work-item.md")
    try:
        found = _WORK_ITEM.search(path.read_text(encoding="utf-8")) if path.is_file() else None
    except (OSError, UnicodeError):
        return None
    return found.group(1) if found else None


def commit_word(project: Path, slug: str | None, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415
    from crav1_2.settings import commit_style  # noqa: PLC0415
    from crav1_2.source_apply import record_commit  # noqa: PLC0415

    keys = _commit_words(rest)
    if keys["and-push"] and not keys["files"]:
        return push_word(project, slug, [], name, yes)
    require_init(project)
    state = show_state(project)
    root, repo_name = code_root(project, name)
    branch, _base, _remote = work_branch(root, "commit")
    slug, slice_rec = _spec_context(project, state, slug, branch)
    if keys["tasks"] and branch.startswith("spec/"):
        raise EngineError(f"Refused: {branch} is a spec branch: it carries spec work only, never a task's commit. "
                          f"Make the work branch for the tasks: `{command_for('branch', slug)}`.")
    if keys["tasks"] and slice_rec is None:
        raise EngineError("Refused: tasks belong to a spec, and this commit has none. Name the spec first: "
                          "commit <slug> files <path>... tasks <task>....")
    files = _paths(root, keys["files"])
    tasks = task_refs(state, slice_rec, keys["tasks"], slug)
    message, dropped = clean_message(keys["message"])
    item = keys["item"] or work_item(project, slug)
    if item:
        message = message + ("\n" if "\n" in message else "\n\n") + mention(root, item)
    style = commit_style(project)
    if not message.strip():
        raise EngineError("Refused: the message is empty once tool lines are taken out.")
    kit_top = Path(out(project, "rev-parse", "--show-toplevel") or project)
    same_repo = root.resolve() == kit_top.resolve()
    handover, warnings = _handover(keys["handover-file"], tasks, files, [root, kit_top, Path(project)])
    lines = [f"Branch: {branch}{' in repo ' + repo_name if repo_name else ''}.",
             f"Spec: {slug}." if slice_rec else "Spec: none; a plain commit.",
             f"Style: {style} (from settings).", "Files (only these are staged):"]
    lines += [f"- {rel}" for rel in files]
    lines += ["Message:", *("    " + line for line in message.split("\n"))]
    if dropped:
        lines.append("Taken out of the message (tool lines): " + "; ".join(dropped))
    if handover:
        lines += ["Handover (stored on commit.created):", *("    " + line for line in handover.split("\n"))]
        lines += warnings
    lines.append("Appends commit.created" + (" and commits that one log line in a record commit." if same_repo
                                             else "; the kit's log line goes in with a later kit commit."))
    if keys["and-push"]:
        lines.append("Then pushes the branch (and-push): it catches up first, by merging, never forced.")
    if not yes:
        result = {"wrote": False, "branch": branch, "files": files, "message": message, "style": style,
                  "slug": slug, "and_push": keys["and-push"],
                  "text": "Would commit:\n" + "\n".join(lines) + "\nWrote nothing.\n",
                  "ending": preview_ending(slug, "push" if keys["and-push"] else "commit")}
        if handover:
            result.update(handover=handover, warnings=warnings)
        return result
    git(root, "add", "--", *files, check=True)
    done = git(root, "commit", "-q", "--only", "-F", "-", "--", *files, stdin=message + "\n")
    if done.returncode != 0:
        raise EngineError(f"Refused: git commit failed: {_first(done.stderr) or _first(done.stdout)}. "
                          "Nothing was recorded.")
    commit = out(root, "rev-parse", "HEAD")
    if same_repo:
        made = record_commit(project, commit, tasks, handover=handover)
        record = None
        if made["wrote"]:
            record = commit_record_only(project, made["commit"])
    else:
        made = record_commit(project, commit, tasks, source=root, handover=handover)
        record = None
    text = f"Committed {commit[:12]} on {branch}: {len(files)} file{'s' if len(files) != 1 else ''}. "
    text += "Appended commit.created" + (" with the handover" if handover else "")
    text += f", in record commit {record}.\n" if record else ".\n"
    result = {"wrote": True, "commit": commit, "branch": branch, "files": files, "record_commit": record,
              "style": style, "slug": slug, "appended": ["commit.created"] if made["wrote"] else [], "text": text,
              "ending": ending("Push the branch:", "push", slug)}
    if handover:
        result["text"] += "".join(line + "\n" for line in warnings)
        result.update(handover=handover, warnings=warnings)
    if keys["and-push"]:
        pushed = push_word(project, slug, [], name, True)
        result.update(pushed=pushed, text=result["text"] + pushed["text"], ending=pushed["ending"])
    return result


def _handover(raw: str | None, tasks: list[str], files: list[str], roots: list[Path]) -> tuple[str | None, list[str]]:
    """The checked handover block from a file outside every repo, and warning lines (2.0.0-alpha.23)."""
    if raw is None:
        return None, []
    from crav1_2 import handover as ho  # noqa: PLC0415

    if len(tasks) != 1:
        raise EngineError("Refused: a handover belongs to one task. Name exactly one: tasks <task> handover-file "
                          "<path>.")
    path, text = ho.read_file(raw)
    ho.outside_repos(path, roots, raw)
    block = ho.check(text)
    missing = [name for name in ho.named_files(block)
               if not any(rel == name or rel.endswith("/" + name) or name.endswith("/" + rel) for rel in files)]
    warnings = [f"Warning: done: names {name}, which is not among the committed files." for name in missing]
    return block, warnings


def commit_record_only(project: Path, short: str) -> str | None:
    """Commit the one log line of a kit commit in a record commit that holds only the events log."""
    log = f"{PROJECT_DIR}/events.jsonl"
    git(project, "add", "--", log, check=True)
    done = git(project, "commit", "-q", "--only", "-m", f"{PLUGIN_ID}: record kit commit {short}", "--", log)
    if done.returncode != 0:
        raise EngineError(f"Refused: the record commit failed: {_first(done.stderr) or _first(done.stdout)}")
    return out(project, "rev-parse", "--short=12", "HEAD")


# push --------------------------------------------------------------------------


def push_word(project: Path, slug: str | None, rest: list[str], name: str | None, yes: bool) -> dict:
    if rest:
        raise EngineError("Refused: commit and-push takes an optional slug, then optional repo <name> and yes.")
    if slug:
        slice_of(project, slug)
    else:
        from crav1_2.repo import require_init  # noqa: PLC0415

        require_init(project)
    root, repo_name = code_root(project, name)
    branch, _base, remote_name = work_branch(root, "push")
    if remote_name is None:
        raise EngineError("Refused: the repo has no remote (or several and none is origin). Add origin first.")
    listed = git(root, "ls-remote", "--heads", remote_name, f"refs/heads/{branch}", timeout=NET_TIMEOUT)
    if listed.returncode != 0:
        raise EngineError(f"Refused: the remote {remote_name} could not be read ({_first(listed.stderr)}). "
                          "Nothing was pushed.")
    there = listed.stdout.split()[0] if listed.stdout.strip() else None
    if there and git(root, "merge-base", "--is-ancestor", there, "HEAD").returncode != 0:
        raise EngineError(f"Refused: {remote_name}/{branch} has commits this branch does not have. Catch up by "
                          f"merging first, never force: `{command_for('catch-up', slug)}`.")
    upstream = out(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    first = not upstream
    head = out(root, "rev-parse", "HEAD")
    if there == head:
        return {"wrote": False, "branch": branch, "text": f"{branch} is already on {remote_name}. Nothing to push.\n",
                "ending": ending("Open or update its pull request:", "pr", slug)}
    what = f"Would push {branch} to {remote_name}" + (" and set its upstream (first push)" if first else "")
    what += f"{' in repo ' + repo_name if repo_name else ''}. A plain push: never forced."
    if not yes:
        return {"wrote": False, "branch": branch, "remote": remote_name, "first": first,
                "text": what + " Wrote nothing.\n", "ending": preview_ending(slug, "push")}
    args = ["push", "-q", *(["-u"] if first else []), remote_name, f"refs/heads/{branch}:refs/heads/{branch}"]
    done = git(root, *args, timeout=NET_TIMEOUT)
    if done.returncode != 0:
        raise EngineError(f"Refused: git push failed: {_first(done.stderr)}. If the remote moved, catch up by "
                          "merging, never force.")
    return {"wrote": True, "branch": branch, "remote": remote_name, "first": first,
            "text": f"Pushed {branch} to {remote_name}" + (", upstream set" if first else "") + ".\n",
            "ending": ending("Open or update its pull request:", "pr", slug)}


# catch-up ----------------------------------------------------------------------


def catch_up_word(project: Path, slug: str, rest: list[str], name: str | None, yes: bool) -> dict:
    if rest:
        raise EngineError("Refused: ship catch-up takes the slug, then optional repo <name> and yes.")
    slice_of(project, slug)
    root, repo_name = code_root(project, name)
    branch = current(root)
    if branch is None:
        raise EngineError("Refused: the head is detached. Switch to the branch to catch up first.")
    remote_name = remote(root)
    base = default_branch(root, remote_name)
    changed = dirty(root)
    if changed:
        raise EngineError("Refused: the work tree has changes that are not committed: " + ", ".join(changed[:8])
                          + ". Commit them (or put them aside) first; catch-up merges into a clean tree.")
    sources = []
    if remote_name:
        sources.append(f"{remote_name}/{branch}")
        if base != branch:
            sources.append(f"{remote_name}/{base}")
    elif base != branch:
        sources.append(base)
    if not sources:
        raise EngineError("Refused: there is nothing to catch up from: no remote, and this is the base branch.")
    where = f"{' in repo ' + repo_name if repo_name else ''}"
    if not yes:
        fetch = f"fetch {remote_name}, then " if remote_name else ""
        return {"wrote": False, "branch": branch, "from": sources,
                "text": f"Would {fetch}merge {' and '.join(sources)} into {branch}{where}, by merge only (no "
                        "rebase, no squash). Stops on a conflict. Wrote nothing.\n",
                "ending": preview_ending(slug, "catch-up")}
    if remote_name:
        fetched = git(root, "fetch", "-q", remote_name, timeout=NET_TIMEOUT)
        if fetched.returncode != 0:
            raise EngineError(f"Refused: git fetch failed: {_first(fetched.stderr)}. Nothing was merged.")
    merged = []
    for source in sources:
        if not out(root, "rev-parse", "--verify", "-q", source):
            continue
        if git(root, "merge-base", "--is-ancestor", source, "HEAD").returncode == 0:
            continue
        done = git(root, "merge", "--no-edit", "--no-ff", source)
        if done.returncode != 0:
            conflicts = out(root, "diff", "--name-only", "--diff-filter=U").splitlines()
            if not conflicts:
                raise EngineError(f"Refused: git merge failed: {_first(done.stderr) or _first(done.stdout)}.")
            return {"wrote": True, "stopped": True, "branch": branch, "from": source, "conflicts": conflicts,
                    "text": f"Stopped: merging {source} into {branch} has conflicts in:\n"
                            + "\n".join(f"- {path}" for path in conflicts)
                            + "\nNothing was settled for you. Settle each file, then commit the merge.\n",
                    "ending": ending("Settle the files, then commit the merge with them named:", "commit", slug)}
        merged.append(source)
    text = (f"Merged {' and '.join(merged)} into {branch}{where} (merge commit "
            f"{out(root, 'rev-parse', '--short=12', 'HEAD')}).\n" if merged
            else f"{branch}{where} is already caught up.\n")
    return {"wrote": bool(merged), "branch": branch, "merged": merged, "text": text,
            "ending": ending("Push the branch:", "push", slug) if merged
            else ending("Open or update its pull request:", "pr", slug)}
