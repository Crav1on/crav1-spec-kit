"""`import-1x`: the one-time import of the 1.x record files (2.0.0-alpha.12, placement 5).

In a 2.0 repo three 1.x record files retire. They are read from each spec
folder under the content root (``<content root>/specs/<slug>/``, 2.0.0-alpha.25):

- ``<slug>/build-progress/<branch>.md`` -> branch.created, pr.opened,
  pr.merged (when git shows the merge commit), task.ticked for built tasks,
  verify.recorded for tasks a verify step passed;
- ``<slug>/walk-progress.md`` -> question.opened for each question
  the resolve step kept open (the step stamps themselves have no 2.0 event:
  2.0 reruns parts by content fingerprint);
- ``<slug>/claims.md`` -> claim.taken, held until the day after it
  started (a claim past its until is gone; a working session takes it again);

The 1.x todo files are left alone (2.0.0-alpha.26): the import neither reads
nor removes them and writes no ``todo.*`` event. ``todo convert`` turns the
Markdown todos into the project folder's JSONL once, after its own yes.

A 1.x ``tasks.md`` is read too (slice.created, task.created, task.ticked), so
the events above can name tasks by id; it then becomes its generated view.

Without ``yes`` the import shows what it would write and changes nothing.
With ``yes`` it appends the events through the engine, removes the record
files, writes the views, and, in a git repo, commits exactly those paths in
one commit. Items already in the log (same slug, task position, branch name,
pull request number, or claim) are reused, so a second run finds
nothing to do. No transition views are written under the old names.
"""

from __future__ import annotations

import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from crav1_2 import slice_read as sr
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.generated import FAST_CHURN, is_generated
from crav1_2.ids import new_id
from crav1_2.paths import PROJECT_DIR, SPECS_DIR, guarded_remove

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
        self.slices: dict[str, str] = {}
        self.questions: dict[tuple[str, str], str] = {}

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


def _spec_folders(repo: Path, base: str) -> list[Path]:
    specs = repo / base
    return sorted(path for path in specs.iterdir() if path.is_dir() and not path.name.startswith("_")) \
        if specs.is_dir() else []


def record_files(repo: Path, base: str = SPECS_DIR) -> list[str]:
    """Every 1.x record file present, repo-relative: under the content root's specs, or (move-from-1x,
    2.0.0-alpha.43) under the 1.x specs folder ``base``."""
    found = []
    for folder in _spec_folders(repo, base):
        slug = folder.name
        for path in sorted((folder / "build-progress").glob("*.md")) if (folder / "build-progress").is_dir() else []:
            found.append(f"{base}/{slug}/build-progress/{path.name}")
        for name in ("walk-progress.md", "claims.md"):
            if (folder / name).is_file():
                found.append(f"{base}/{slug}/{name}")
    return found


def _authored_tasks(repo: Path, base: str = SPECS_DIR) -> list[str]:
    out = []
    for folder in _spec_folders(repo, base):
        path = folder / "tasks.md"
        if path.is_file() and not is_generated(path.read_text(encoding="utf-8", errors="replace")):
            out.append(f"{base}/{folder.name}/tasks.md")
    return out


def _slug_of(rel: str, base: str) -> tuple[str, str]:
    """(slug, the rest of the path inside the spec folder) of a path under ``base``."""
    slug, _sep, rest = rel[len(base) + 1:].partition("/")
    return slug, rest


def _run(repo: Path, write: bool, base: str = SPECS_DIR, writer: "_Writer | None" = None,
         state: dict | None = None) -> dict:
    files = record_files(repo, base)
    authored = _authored_tasks(repo, base)
    writer = writer or _Writer(repo, write)
    kept: list[str] = []
    notes: list[str] = []
    if not files and not authored:
        return {"files": [], "authored": [], "writer": writer, "kept": kept, "notes": notes, "slice_of": {},
                "task_of": {}, "state": state}
    state = state if state is not None else _state(repo)
    slugs = sorted({_slug_of(rel, base)[0] for rel in files + authored if rel.startswith(base + "/")})
    slice_of: dict[str, str] = {}
    task_of: dict[tuple[str, str], str] = {}
    for slug in slugs:
        slice_of[slug] = _slice(repo, state, slug, writer, base)
        for number, task in enumerate(vm.slice_tasks(state, slice_of[slug]), 1):
            task_of[(slug, f"T{number}")] = task["task"]
        rel = f"{base}/{slug}/tasks.md"
        if rel in authored:
            _tasks(repo, slug, slice_of[slug], state, task_of, writer, base)
    branch_of = {rec.get("name"): rec["branch"] for rec in (state.get("branches") or {}).values()}
    for rel in files:
        slug, rest = _slug_of(rel, base)
        text = (repo / rel).read_text(encoding="utf-8")
        if rest.startswith("build-progress/"):
            _progress(repo, rel, slug, text, state, slice_of, task_of, branch_of, writer, notes)
        elif rest == "walk-progress.md":
            if not _walk(rel, slug, text, state, slice_of, writer, notes):
                kept.append(rel)
        elif rest == "claims.md":
            _claims(slug, text, state, slice_of, task_of, branch_of, writer, notes)
    return {"files": files, "authored": authored, "writer": writer, "kept": kept, "notes": notes,
            "slice_of": slice_of, "task_of": task_of, "state": state, "branch_of": branch_of}


def slice_for(repo: Path, state: dict, slug: str, writer: _Writer, base: str = SPECS_DIR) -> str:
    """The slice of a spec slug: the one the log knows, else a new slice.created named from its spec title."""
    return _slice(repo, state, slug, writer, base)


def _slice(repo: Path, state: dict, slug: str, writer: _Writer, base: str = SPECS_DIR) -> str:
    existing = vm.slices_by_slug(state).get(slug)
    if existing:
        return existing["slice"]
    made = getattr(writer, "slices", {})
    if slug in made:
        return made[slug]
    spec = repo / base / slug / "spec.md"
    title = None
    if spec.is_file():
        match = _TITLE.search(spec.read_text(encoding="utf-8", errors="replace"))
        title = match.group(1).strip() if match else None
    label = title or slug.replace("-", " ").capitalize()
    made[slug] = writer.add("slice.created", {"slug": slug, "label": label}, f"slice {label} ({slug})")
    writer.slices = made
    return made[slug]


def _tasks(repo, slug, slice_id, state, task_of, writer, base: str = SPECS_DIR) -> None:
    # A 1.x task with no (after:) waits on the task just before it (the 1.x ready check's rule, sr.parse_tasks);
    # the import writes that wait as an explicit after_tasks, since 2.0 never infers a wait from order (A5 P17).
    rows = sr.parse_tasks((repo / base / slug / "tasks.md").read_text(encoding="utf-8"))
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
            writer.questions[(slice_of[slug], text_q)] = writer.add(
                "question.opened", {"slice": slice_of[slug], "text": text_q}, f"question \"{text_q}\"")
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


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    # A rev:path argument on Git Bash runs with MSYS_NO_PATHCONV=1 (C005, crav1_2/run_rules.py).
    from crav1_2.run_rules import git_env  # noqa: PLC0415

    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, timeout=60, check=False,
                          env=git_env(list(args)))


def _commit(repo: Path, paths: list[str], message: str = COMMIT_MESSAGE) -> str | None:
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
    done = _git(repo, "commit", "-q", "-m", message, "--", *keep)
    if done.returncode != 0:
        raise EngineError(f"Refused: git commit failed: {done.stderr.strip() or done.stdout.strip()}")
    short = _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    # The kit names its commit (commit.created, 2.0.0-alpha.15) in a record commit of its own.
    from crav1_2.source_apply import commit_record
    commit_record(repo)
    return short


def import_word(repo: Path, words: list[str]) -> dict:
    """`import-1x [with-designs] [yes]`: since 2.0.0-alpha.43 the whole move from 1.x (``crav1_2.move_1x``), which
    imports the record files above as one of its parts."""
    from crav1_2.move_1x import move_word  # noqa: PLC0415

    return move_word(repo, words)
