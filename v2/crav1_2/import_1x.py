"""`import-1x`: the one-time import of the 1.x record files (2.0.0-alpha.12, placement 5).

In a 2.0 repo four 1.x record files retire. They are read from each spec
folder under the content root (``<content root>/specs/<slug>/``, 2.0.0-alpha.25):

- ``<slug>/build-progress/<branch>.md`` -> branch.created, pr.opened,
  pr.merged (when git shows the merge commit), task.ticked for built tasks,
  verify.recorded for tasks a verify step passed;
- ``<slug>/walk-progress.md`` -> question.opened for each question
  the resolve step kept open (the step stamps themselves have no 2.0 event:
  2.0 reruns parts by content fingerprint);
- ``<slug>/claims.md`` -> claim.taken, held until the day after it
  started (a claim past its until is gone; a working session takes it again);
- ``.crav1/todos.md`` (team) and ``.crav1/todos.local.md`` (personal) ->
  todo.added and todo.closed. Personal todos go to the gitignored
  ``events.local.jsonl`` in the project folder, never to the committed log.

A 1.x ``tasks.md`` is read too (slice.created, task.created, task.ticked), so
the events above can name tasks by id; it then becomes its generated view.

Without ``yes`` the import shows what it would write and changes nothing.
With ``yes`` it appends the events through the engine, removes the record
files, writes the views, and, in a git repo, commits exactly those paths in
one commit. Items already in the log (same slug, task position, branch name,
pull request number, claim, or todo text) are reused, so a second run finds
nothing to do. No transition views are written under the old names.
"""

from __future__ import annotations

import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from crav1_2 import slice_read as sr
from crav1_2 import todos as todos_1x
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.generated import FAST_CHURN, is_generated
from crav1_2.ids import new_id
from crav1_2.paths import PROJECT_DIR, SPECS_DIR, guarded_remove

TEAM = ".crav1/todos.md"
PERSONAL = ".crav1/todos.local.md"
_BASE = re.compile(r"^(?:Base|Merges into|Into|Cut from):\s*`?([A-Za-z0-9][A-Za-z0-9._/-]*)`?\s*$", re.M | re.I)
_TITLE = re.compile(r"^#\s+(.+?)\s*$", re.M)
COMMIT_MESSAGE = "Import the 1.x record files into the events log and remove them"


class _Writer:
    """Appends through the engine (``yes``), or only counts what it would append (preview)."""

    def __init__(self, repo: Path, write: bool):
        self.repo = repo
        self.write = write
        self.lines: list[str] = []
        self.count = 0
        self.local = 0

    def add(self, kind: str, data: dict, why: str, *, local: bool = False) -> str | None:
        from crav1_2.event_types import CREATES
        from crav1_2.repo import append_typed

        self.count += 1
        self.local += 1 if local else 0
        self.lines.append(f"- {kind}: {why}" + (" (personal log)" if local else ""))
        made = CREATES.get(kind)
        if not self.write:
            return data.get(made[0]) or new_id(made[1]) if made else None
        out = append_typed(self.repo, kind, data, "engine", local=local)
        return out.get("item")


def _state(repo: Path) -> dict:
    from crav1_2.view_run import view_state

    return view_state(repo)


def _utc(when: datetime) -> str:
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _merge_commit(repo: Path, number: int) -> tuple[str, str] | None:
    """(commit, UTC time) of the merge of pull request ``number``, from git. None when git does not show it."""
    try:
        out = subprocess.run(
            ["git", "log", "--all", "--format=%H %cI %s"], cwd=repo, capture_output=True, text=True,
            timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    pattern = re.compile(rf"\b(?:pull request|PR) #{number}\b|\(#{number}\)\s*$", re.I)
    for line in out.stdout.splitlines() if out.returncode == 0 else []:
        commit, _, rest = line.partition(" ")
        when, _, subject = rest.partition(" ")
        if pattern.search(subject):
            # Git prints a UTC time with a trailing Z; Python 3.10 reads only +00:00.
            when = when[:-1] + "+00:00" if when.endswith("Z") else when
            try:
                return commit, _utc(datetime.fromisoformat(when))
            except ValueError:
                return None
    return None


def record_files(repo: Path) -> list[str]:
    """Every 1.x record file present, repo-relative."""
    found = []
    specs = repo / SPECS_DIR
    for folder in sorted(path for path in specs.iterdir() if path.is_dir()) if specs.is_dir() else []:
        slug = folder.name
        for path in sorted((folder / "build-progress").glob("*.md")) if (folder / "build-progress").is_dir() else []:
            found.append(f"{SPECS_DIR}/{slug}/build-progress/{path.name}")
        for name in ("walk-progress.md", "claims.md"):
            if (folder / name).is_file():
                found.append(f"{SPECS_DIR}/{slug}/{name}")
    for rel in (TEAM, PERSONAL):
        if (repo / rel).is_file():
            found.append(rel)
    return found


def _authored_tasks(repo: Path) -> list[str]:
    out = []
    specs = repo / SPECS_DIR
    for folder in sorted(path for path in specs.iterdir() if path.is_dir()) if specs.is_dir() else []:
        path = folder / "tasks.md"
        if path.is_file() and not is_generated(path.read_text(encoding="utf-8", errors="replace")):
            out.append(f"{SPECS_DIR}/{folder.name}/tasks.md")
    return out


def _run(repo: Path, write: bool) -> dict:
    files = record_files(repo)
    authored = _authored_tasks(repo)
    writer = _Writer(repo, write)
    kept: list[str] = []
    notes: list[str] = []
    if not files and not authored:
        return {"files": [], "authored": [], "writer": writer, "kept": kept, "notes": notes}
    state = _state(repo)
    slugs = sorted({rel[len(SPECS_DIR) + 1 :].split("/")[0] for rel in files + authored
                    if rel.startswith(SPECS_DIR + "/")})
    slice_of: dict[str, str] = {}
    task_of: dict[tuple[str, str], str] = {}
    for slug in slugs:
        slice_of[slug] = _slice(repo, state, slug, writer)
        for number, task in enumerate(vm.slice_tasks(state, slice_of[slug]), 1):
            task_of[(slug, f"T{number}")] = task["task"]
        rel = f"{SPECS_DIR}/{slug}/tasks.md"
        if rel in authored:
            _tasks(repo, slug, slice_of[slug], state, task_of, writer)
    branch_of = {rec.get("name"): rec["branch"] for rec in (state.get("branches") or {}).values()}
    for rel in files:
        parts = rel.split("/")
        if rel in (TEAM, PERSONAL):
            continue
        slug = parts[2]
        text = (repo / rel).read_text(encoding="utf-8")
        if parts[3] == "build-progress":
            _progress(repo, rel, slug, text, state, slice_of, task_of, branch_of, writer, notes)
        elif parts[3] == "walk-progress.md":
            if not _walk(rel, slug, text, state, slice_of, writer, notes):
                kept.append(rel)
        elif parts[3] == "claims.md":
            _claims(slug, text, state, slice_of, task_of, branch_of, writer, notes)
    if any(rel in (TEAM, PERSONAL) for rel in files):
        _todos(repo, state, slice_of, writer)
    return {"files": files, "authored": authored, "writer": writer, "kept": kept, "notes": notes}


def _slice(repo: Path, state: dict, slug: str, writer: _Writer) -> str:
    existing = vm.slices_by_slug(state).get(slug)
    if existing:
        return existing["slice"]
    spec = repo / SPECS_DIR / slug / "spec.md"
    title = None
    if spec.is_file():
        match = _TITLE.search(spec.read_text(encoding="utf-8", errors="replace"))
        title = match.group(1).strip() if match else None
    label = title or slug.replace("-", " ").capitalize()
    return writer.add("slice.created", {"slug": slug, "label": label}, f"slice {label} ({slug})")


def _tasks(repo, slug, slice_id, state, task_of, writer) -> None:
    rows = sr.parse_tasks((repo / SPECS_DIR / slug / "tasks.md").read_text(encoding="utf-8"))
    done = {task: rec for task, rec in (state.get("tasks") or {}).items()}
    for row in rows:
        key = (slug, f"T{row['id']}")
        if key in task_of:
            continue
        after = [task_of[(slug, f"T{dep}")] for dep in row["deps"] if (slug, f"T{dep}") in task_of]
        data = {"slice": slice_id, "label": row["name"] or f"Task {row['id']}"}
        if after:
            data["after_tasks"] = after
        task_of[key] = writer.add("task.created", data, f"T{row['id']} {data['label']}")
        if row["ticked"] and not (done.get(task_of[key]) or {}).get("done"):
            writer.add("task.ticked", {"task": task_of[key], "seen": "user"}, f"T{row['id']} ticked")


def _branch(name, base, slug, tasks, state, slice_of, branch_of, writer) -> str:
    if name in branch_of:
        return branch_of[name]
    branch_of[name] = writer.add(
        "branch.created",
        {"name": name, "base": base, "slice": slice_of[slug], "tasks": tasks},
        f"branch {name}",
    )
    return branch_of[name]


def _progress(repo, rel, slug, text, state, slice_of, task_of, branch_of, writer, notes) -> None:
    name, walk = sr.walk_state(repo / rel, text)
    head = text.split("\n- Step:", 1)[0]
    base_match = _BASE.search(head)
    base = base_match.group(1) if base_match else "main"
    tasks = [task_of[(slug, f"T{n}")] for n in sorted(walk["tasks"]) if (slug, f"T{n}") in task_of]
    branch = _branch(name, base, slug, tasks, state, slice_of, branch_of, writer)
    prs = {rec.get("number"): rec for rec in (state.get("prs") or {}).values() if rec.get("branch") == branch}
    number = walk.get("pr")
    if number:
        pr = prs.get(number)
        pr_id = pr["pr"] if pr else writer.add(
            "pr.opened", {"number": number, "branch": branch, "into": base}, f"pull request {number} from {name}")
        if walk["merged"] and not (pr or {}).get("merged"):
            merge = _merge_commit(repo, number)
            if merge:
                writer.add("pr.merged", {"pr": pr_id, "commit": merge[0], "on": merge[1], "seen": "git"},
                           f"pull request {number} merged ({merge[0][:7]})")
            else:
                notes.append(f"Pull request {number} is merged in `{rel}`, but git shows no merge commit for it, "
                             "so no merge event was written. The chain records it when it next sees the merge.")
    tasks_state = state.get("tasks") or {}
    for n in sorted(walk["built"]):
        task = task_of.get((slug, f"T{n}"))
        if task and not (tasks_state.get(task) or {}).get("done") and not writer_ticked(writer, n, slug):
            writer.add("task.ticked", {"task": task, "seen": "walk"}, f"T{n} built on {name}")
    for n in sorted(walk["verified"]):
        task = task_of.get((slug, f"T{n}"))
        if task and not (tasks_state.get(task) or {}).get("verify"):
            writer.add("verify.recorded", {"task": task, "result": "verified", "how": f"verify step on {name} (1.x)"},
                       f"T{n} verified on {name}")


def writer_ticked(writer: _Writer, number: int, slug: str) -> bool:
    return f"- task.ticked: T{number} ticked" in writer.lines


def _walk(rel, slug, text, state, slice_of, writer, notes) -> bool:
    try:
        parsed = sr.parse_walk_progress(text)
    except EngineError as exc:
        notes.append(f"Kept `{rel}`: {exc.message}")
        return False
    known = {rec.get("text") for rec in (state.get("questions") or {}).values() if rec.get("slice") == slice_of[slug]}
    step = parsed["steps"].get("resolve-open-questions") or {}
    for row in step.get("question_rows") or []:
        text_q = row["text"].strip()
        if text_q and text_q not in known:
            known.add(text_q)
            writer.add("question.opened", {"slice": slice_of[slug], "text": text_q}, f"question \"{text_q}\"")
    others = [name for name in parsed["steps"] if name != "resolve-open-questions"]
    if others:
        notes.append(f"`{rel}`: {len(others)} walk step stamp{'s' if len(others) != 1 else ''} not carried over; "
                     "2.0 reruns parts by content fingerprint.")
    return True


def _claims(slug, text, state, slice_of, task_of, branch_of, writer, notes) -> None:
    held = {(rec.get("owner"), tuple(rec.get("tasks") or [])) for rec in (state.get("claims") or {}).values()}
    for claim in sr.claims_held(text):
        tasks = [task_of[(slug, task)] for task in claim["tasks"] if (slug, task) in task_of]
        if not tasks:
            notes.append(f"A claim on {', '.join(claim['tasks'])} names no task the log knows; it was skipped.")
            continue
        if (claim["user"], tuple(tasks)) in held:
            continue
        branch = _branch(claim["branch"], "main", slug, tasks, state, slice_of, branch_of, writer)
        until = (date.fromisoformat(claim["since_date"]) + timedelta(days=1)).isoformat() + "T00:00:00Z"
        writer.add("claim.taken", {"branch": branch, "tasks": tasks, "owner": claim["user"], "until": until},
                   f"claim by {claim['user']} on {', '.join(claim['tasks'])} until {until}")


def _todos(repo: Path, state: dict, slice_of: dict, writer: _Writer) -> None:
    known = {(rec.get("text"), bool(rec["todo"] in (state.get("personal_items") or [])))
             for rec in (state.get("todos") or {}).values()}
    slices = {slug: rec["slice"] for slug, rec in vm.slices_by_slug(state).items()} | slice_of
    for todo in sorted(todos_1x.fold(todos_1x.read_records(repo)).values(), key=lambda rec: rec["id"]):
        local = todo["scope"] == "personal"
        text = " ".join(str(todo.get("text") or "").split())
        if not text or (text, local) in known:
            continue
        data: dict = {"text": text}
        if todo.get("spec") in slices:
            data["slice"] = slices[todo["spec"]]
        if todo.get("remind"):
            data["remind"] = todo["remind"]
        made = writer.add("todo.added", data, f"todo \"{text}\"", local=local)
        if todo["status"] in ("closed", "moved", "done"):
            why = todo.get("why") or ("moved to the spec" if todo["status"] == "moved" else "closed in 1.x")
            writer.add("todo.closed", {"todo": made, "why": str(why)}, "closed", local=local)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, timeout=60, check=False)


def _commit(repo: Path, paths: list[str]) -> str | None:
    """Commit exactly ``paths`` in one commit. None when this is not a git work tree."""
    inside = _git(repo, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        return None
    keep = []
    for rel in paths:
        tracked = _git(repo, "ls-files", "--error-unmatch", "--", rel).returncode == 0
        ignored = _git(repo, "check-ignore", "-q", "--", rel).returncode == 0
        if tracked or ((repo / rel).exists() and not ignored):
            keep.append(rel)
    if not keep:
        return None
    added = _git(repo, "add", "-A", "--", *keep)
    if added.returncode != 0:
        raise EngineError(f"Refused: git add failed: {added.stderr.strip()}")
    done = _git(repo, "commit", "-q", "-m", COMMIT_MESSAGE, "--", *keep)
    if done.returncode != 0:
        raise EngineError(f"Refused: git commit failed: {done.stderr.strip() or done.stdout.strip()}")
    short = _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    # The kit names its commit (commit.created, 2.0.0-alpha.15) in a record commit of its own.
    from crav1_2.source_apply import commit_record
    commit_record(repo)
    return short


def import_word(repo: Path, words: list[str]) -> dict:
    """`import-1x` shows what would be imported; `import-1x yes` does it in one commit."""
    from crav1_2.repo import require_init
    from crav1_2.view_run import log_tip, view_state, write_views

    require_init(repo)
    if words not in ([], ["yes"]):
        raise EngineError("Refused: import-1x takes no other words than yes.")
    write = words == ["yes"]
    run = _run(repo, write)
    writer = run["writer"]
    if not run["files"] and not run["authored"]:
        return {"wrote": [], "events": 0, "text": "Nothing to import: no 1.x record files are left.\n"}
    if not write:
        lines = [f"The import would write {writer.count} event{'s' if writer.count != 1 else ''} "
                 f"({writer.local} to the personal log) and remove {len(run['files'])} 1.x file"
                 f"{'s' if len(run['files']) != 1 else ''}:", *writer.lines, "", "Files it removes:",
                 *[f"- `{rel}`" for rel in run["files"] if rel not in run["kept"]], *run["notes"], "",
                 "Import the 1.x record files now?",
                 "1. Import them into the log, remove them and commit both in one commit (Recommended): "
                 "`python -m crav1_2 import-1x yes`",
                 "2. Keep the 1.x files for now: nothing changes"]
        return {"wrote": [], "events": writer.count, "text": "\n".join(lines) + "\n"}
    removed = []
    for rel in run["files"]:
        if rel in run["kept"]:
            continue
        guarded_remove(repo, rel)
        removed.append(rel)
    views = write_views(repo, view_state(repo), upto=log_tip(repo), replace_1x=set(run["authored"]))
    paths = [f"{PROJECT_DIR}/events.jsonl", f"{PROJECT_DIR}/.gitignore", f"{PROJECT_DIR}/engine.json", *removed,
             *[rel for rel in views["wrote"] if rel not in FAST_CHURN]]
    commit = _commit(repo, sorted(set(paths)))
    lines = [f"Imported {writer.count} event{'s' if writer.count != 1 else ''} "
             f"({writer.local} to the personal log) and removed {len(removed)} 1.x file"
             f"{'s' if len(removed) != 1 else ''}.", *run["notes"]]
    lines.append(f"Committed both in one commit ({commit}), then recorded it as kit work in a record commit "
                 "that holds only the log line (commit.created)." if commit else
                 "Not a git work tree, so nothing was committed.")
    return {"wrote": views["wrote"], "removed": removed, "events": writer.count, "commit": commit,
            "text": "\n".join(lines) + "\n"}
