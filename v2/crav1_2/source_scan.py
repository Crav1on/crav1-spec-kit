"""`source scan`: committed changes made in the source outside the kit, read-only (2.0.0-alpha.15).

What is imported: commits the event log does not name as kit work, with the
files they changed in the source tree. How it is stored is the business of
``crav1_2.source_apply``: one SoT note per change that points at its commit.

- **Scope.** Every committed file in the source tree: code, build, test and
  CI/CD files, config and dependency files, documents and product binaries.
  A committed generated file is included. Left out: what git ignore rules
  match (a force-added file) unless a ``source.included`` path names it, and
  kit folders (the 2.0 project folder, the content root, ``.crav1/``, the 1.x
  and pre-alpha.25 content folders in ``names.REFUSED_CONTENT`` and the kit's own
  skill files under ``.claude/``, ``.cursor/``, ``.codex/``, ``.agents/``).
  Untracked and uncommitted files are never read: only commits are.
- **Manual or kit.** A commit is kit work only when a ``commit.created``
  event names it. Every other commit is manual. A merge commit brings in
  commits that are scanned on their own, so it is listed, not imported.
- **Position.** One per repo: the union of ``covered`` in every
  ``scan.done`` event, each hash covering its ancestors. The scan reads all
  visible branches (local heads, fetched remote refs, a detached HEAD) and
  lists each commit once by hash.
- **Rewritten history.** When a recorded commit is no longer reachable, a
  new commit whose content (``git patch-id``) matches an old one is the same
  work: it is not imported again.
- **Belonging.** A branch that the log created (``branch.created``) or that
  is named ``feature/``, ``feat/``, ``fix/``, ``bug/``, ``bugfix/`` or
  ``hotfix/`` names its spec. Otherwise a link recorded for the branch
  (``change.linked`` with a branch) decides, else a guess from the files
  touched and the SoT, which the skill asks about. A change is linked to
  every spec whose files it touches.

The scan asks nothing and writes nothing. Standard library only.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError
from crav1_2.names import CONTENT_ROOT, PROJECT_DIR, REFUSED_CONTENT, SPECS_DIR

# The project folder, the content root (2.0.0-alpha.25), the 1.x project folder, and the 1.x and pre-alpha.25
# content folders, each spelled once in crav1_2.names.
KIT_PREFIXES = (f"{PROJECT_DIR}/", f"{CONTENT_ROOT}/", ".crav1/", *(f"{folder}/" for folder in REFUSED_CONTENT))
AGENT_DIRS = (".claude/", ".cursor/", ".codex/", ".agents/")
WORK_PREFIXES = ("feature/", "feat/", "fix/", "bug/", "bugfix/", "hotfix/")
BASE_NAMES = {"main", "master", "develop", "dev", "trunk"}
STATUS = {"A": "added", "M": "modified", "D": "deleted", "R": "renamed", "C": "copied", "T": "type changed"}
FILE_QUOTE = re.compile(r"(added|modified|deleted|renamed|copied|type changed|changed): (?:.+ -> )?(.+)")
SHORT = 12
MAX_FILES = 300
MAX_BEHIND = 2000
_MERGE = (re.compile(r"^Merge branch '([^']+)'"), re.compile(r"^Merge remote-tracking branch '[^/']+/([^']+)'"),
          re.compile(r"^Merge pull request #\d+ from [^/\s]+/(\S+)"))
_TICK = re.compile(r"`([^`\s]+)`")
_BARE = re.compile(r"(?<![\w/.:-])((?:[\w.-]+/)+[\w.-]*)")
_WORD = re.compile(r"[a-z0-9]{4,}")
_STOP = {"with", "from", "that", "this", "into", "when", "must", "will", "have", "should", "main", "file", "files",
         "code", "test", "tests", "docs", "spec", "feature", "update", "change", "changes", "work"}


# Git.
def run(repo: Path, *args: str, stdin: str | None = None) -> tuple[int, str]:
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False,
                              timeout=120, input=stdin, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return done.returncode, done.stdout


def git(repo: Path, *args: str, stdin: str | None = None) -> str | None:
    code, out = run(repo, *args, stdin=stdin)
    return out if code == 0 else None


def top(repo: Path) -> Path:
    out = git(repo, "rev-parse", "--show-toplevel")
    if not out:
        raise EngineError("Refused: not a git work tree. Importing source changes reads commits.")
    return Path(out.strip())


def repo_name(repo: Path) -> str:
    url = (git(repo, "config", "--get", "remote.origin.url") or "").strip()
    name = url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1].removesuffix(".git") if url else ""
    return name or top(repo).name or "repo"


def is_base(name: str) -> bool:
    return name in BASE_NAMES or name.startswith("release/")


def refs(repo: Path) -> list[dict]:
    """Visible refs: local heads, fetched remote refs (not */HEAD), and a detached HEAD."""
    out = git(repo, "for-each-ref", "--format=%(objectname) %(objecttype) %(refname)", "refs/heads", "refs/remotes")
    rows = []
    for line in (out or "").splitlines():
        sha, kind, ref = line.split(" ", 2)
        if kind != "commit" or (ref.startswith("refs/remotes/") and ref.endswith("/HEAD")):
            continue
        if ref.startswith("refs/heads/"):
            rows.append({"ref": ref, "name": ref[len("refs/heads/"):], "local": True, "sha": sha})
        else:
            rows.append({"ref": ref, "name": ref[len("refs/remotes/"):].split("/", 1)[-1], "local": False, "sha": sha})
    if git(repo, "symbolic-ref", "-q", "HEAD") is None:
        head = (git(repo, "rev-parse", "--verify", "-q", "HEAD") or "").strip()
        if head:
            rows.append({"ref": "HEAD", "name": "HEAD", "local": True, "sha": head})
    return rows


def tips(repo: Path) -> list[str]:
    """The visible tips, each once: the position a scan covers."""
    return sorted({row["sha"] for row in refs(repo)})


def head(repo: Path) -> str | None:
    out = git(repo, "rev-parse", "--verify", "-q", "HEAD")
    return out.strip() if out else None


def current_branch(repo: Path) -> str:
    out = git(repo, "symbolic-ref", "--short", "-q", "HEAD")
    return out.strip() if out else "HEAD"


def resolve(repo: Path, names: list[str]) -> dict[str, str | None]:
    """Each name (a full or short hash) to its full commit hash, or None when it is not a commit here."""
    names = sorted(set(names))
    if not names:
        return {}
    out = git(repo, "cat-file", "--batch-check=%(objectname) %(objecttype)",
              stdin="".join(f"{name}^{{commit}}\n" for name in names)) or ""
    found: dict[str, str | None] = {}
    for name, line in zip(names, out.splitlines()):
        parts = line.split()
        found[name] = parts[0] if len(parts) == 2 and parts[1] == "commit" else None
    return found


def rev_list(repo: Path, include: list[str], exclude: list[str] = (), *extra: str) -> list[str]:
    if not include:
        return []
    lines = list(include) + [f"^{sha}" for sha in exclude]
    out = git(repo, "rev-list", *extra, "--stdin", stdin="\n".join(lines) + "\n")
    return (out or "").split()


def patch_ids(repo: Path, shas: list[str]) -> dict[str, str]:
    """The content key of each commit (``git patch-id --stable``). A commit with no diff has none."""
    if not shas:
        return {}
    diff = git(repo, "diff-tree", "--stdin", "-p", "-r", "--root", "--no-color", stdin="\n".join(shas) + "\n")
    if not diff:
        return {}
    out = git(repo, "patch-id", "--stable", stdin=diff) or ""
    keys = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2:
            keys[parts[1]] = parts[0]
    return keys


def changed_files(repo: Path, sha: str) -> list[dict]:
    out = git(repo, "diff-tree", "--no-commit-id", "-r", "-z", "--name-status", "-M", "--root", sha) or ""
    cells = out.split("\0")
    rows, index = [], 0
    while index < len(cells) and cells[index]:
        code = cells[index]
        letter = code[:1]
        if letter in ("R", "C"):
            rows.append({"status": STATUS[letter], "path": cells[index + 2], "from": cells[index + 1]})
            index += 3
        else:
            rows.append({"status": STATUS.get(letter, "changed"), "path": cells[index + 1]})
            index += 2
    return rows


def commit_info(repo: Path, shas: list[str]) -> dict[str, dict]:
    if not shas:
        return {}
    out = git(repo, "log", "--no-walk=unsorted", "--stdin", "--format=%H%x1f%an%x1f%aI%x1f%P%x1f%s%x1e",
              stdin="\n".join(shas) + "\n") or ""
    info = {}
    for record in out.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        sha, author, when, parents, subject = (record.split("\x1f") + [""] * 5)[:5]
        info[sha] = {"author": author, "iso": when, "parents": parents.split(), "subject": subject}
    return info


def ignored(repo: Path, paths: list[str]) -> set[str]:
    """Paths that git ignore rules match, even when the file was force-added and committed."""
    if not paths:
        return set()
    _code, out = run(repo, "check-ignore", "--no-index", "-z", "--stdin", stdin="\0".join(paths) + "\0")
    return {item for item in out.split("\0") if item}


# Scope.
def kit_path(path: str) -> bool:
    """A kit folder or a kit-generated file: never a source change."""
    if path.startswith(KIT_PREFIXES) or path + "/" in KIT_PREFIXES:
        return True
    if path.startswith(AGENT_DIRS):
        return any(part.startswith("crav1") for part in path.split("/")[1:])
    return False


def under(path: str, folder: str) -> bool:
    folder = folder.rstrip("/")
    return path == folder or path.startswith(folder + "/")


def scope(repo: Path, rows: list[dict], included: list[str]) -> tuple[list[dict], list[dict]]:
    """(in scope, left out with why) for one commit's changed files."""
    candidates = [row for row in rows if not kit_path(row["path"])]
    matched = ignored(repo, [row["path"] for row in candidates])
    keep, out = [], []
    for row in rows:
        if kit_path(row["path"]):
            out.append({"path": row["path"], "why": "kit file"})
        elif row["path"] in matched and not any(under(row["path"], item) for item in included):
            out.append({"path": row["path"], "why": "ignored"})
        else:
            keep.append(row)
    return keep, out


# The log.
def recorded(events: list[dict]) -> dict:
    """What the log says about source changes, kit commits, branches and specs."""
    rec = {"covered": [], "kit": {}, "imported": {}, "included": [], "branch_links": {}, "commit_links": {},
           "kit_branches": {}, "slices": {}, "signal": None, "scans": 0}
    for event in events:
        kind, data = event["type"], event["data"]
        if kind == "scan.done":
            rec["covered"].extend(data["covered"])
            rec["scans"] += 1
        elif kind == "commit.created":
            rec["kit"][data["commit"]] = data
        elif kind == "change.imported":
            rec["imported"][data["commit"]] = data
        elif kind == "source.included" and data["path"] not in rec["included"]:
            rec["included"].append(data["path"])
        elif kind == "change.linked":
            if data.get("commit"):
                rec["commit_links"].setdefault(data["commit"], []).append(data["to"])
            elif data.get("branch"):
                rec["branch_links"][data["branch"]] = data["to"]
        elif kind == "branch.created":
            rec["kit_branches"][data["name"]] = data["slice"]
        elif kind == "slice.created":
            rec["slices"][data["slice"]] = data["slug"]
        elif kind == "repo.changed":
            rec["signal"] = data
    return rec


def _events(repo: Path) -> list[dict]:
    if not (repo / PROJECT_DIR / "engine.json").is_file():
        return []
    from crav1_2.repo import read_all_events  # noqa: PLC0415

    return read_all_events(repo)


def _state(repo: Path, events: list[dict]) -> dict:
    from crav1_2.fold import fold_events  # noqa: PLC0415

    return fold_events(events)


def _match(full: str, names: dict[str, object]) -> str | None:
    """The recorded name (short or full) that is this commit, if any."""
    for name in names:
        if full.startswith(name):
            return name
    return None


# Specs.
def specs(repo: Path, rec: dict) -> dict[str, dict]:
    """Every spec folder under the content root, and slice slugs from the log, with the paths their text names."""
    from crav1_2.slice_read import parse_tasks  # noqa: PLC0415

    out: dict[str, dict] = {}
    base = repo / SPECS_DIR
    folders = sorted(path for path in base.iterdir() if path.is_dir()) if base.is_dir() else []
    for folder in folders:
        texts = {name: _read(folder / name) for name in ("spec.md", "plan.md", "tasks.md")}
        if not any(texts.values()):
            continue
        tasks = parse_tasks(texts["tasks.md"]) if texts["tasks.md"] else []
        out[folder.name] = {
            "slug": folder.name, "exists": True, "plan": bool(texts["plan.md"]) or bool(tasks),
            "tasks": [{"id": f"T{task['id']}", "text": task["rest"] or "", "tokens": _tokens(task["rest"] or "")}
                      for task in tasks],
            "tokens": _tokens("\n".join(text for text in texts.values() if text)),
        }
    for slug in rec["slices"].values():
        out.setdefault(slug, {"slug": slug, "exists": False, "plan": False, "tasks": [], "tokens": set()})
    return out


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def _tokens(text: str) -> set[str]:
    found = set(_TICK.findall(text)) | set(_BARE.findall(text))
    tokens = set()
    for item in found:
        item = item.strip().strip(".,;:()").removeprefix("./")
        if not item or "://" in item or item.startswith(("-", "/")) or " " in item:
            continue
        if "/" in item or re.search(r"\.[A-Za-z0-9]{1,6}$", item):
            tokens.add(item)
    return tokens


def _hits(path: str, tokens: set[str]) -> int:
    best = 0
    for token in tokens:
        if path == token.rstrip("/"):
            return 2
        if "/" in token and under(path, token):
            best = max(best, 1)
        elif "/" not in token and path.rsplit("/", 1)[-1] == token:
            best = max(best, 1)
    return best


def spec_from_branch(name: str, slugs: list[str]) -> tuple[str | None, str | None]:
    """(spec slug, rest) for a feature, fix or bug branch; (None, rest) when no spec matches."""
    prefix = next((item for item in WORK_PREFIXES if name.startswith(item)), None)
    if prefix is None:
        return None, None
    rest = name[len(prefix):]
    matches = [slug for slug in slugs if rest == slug or rest.startswith((slug + "-", slug + "/"))]
    return (max(matches, key=len) if matches else None), rest


# The scan.
def scan(repo: Path) -> dict:
    repo = top(repo)
    events = _events(repo)
    rec = recorded(events)
    name = repo_name(repo)
    visible = refs(repo)
    now = sorted({row["sha"] for row in visible})
    base = {"repo": name, "tips": now, "head": head(repo), "included": rec["included"], "position": rec["scans"] > 0}
    if not rec["scans"]:
        return {**base, "changes": [], "kit": [], "merges": [], "no_source": [], "rewritten": [], "gone": [],
                "questions": [], "load": ["start.md"],
                "text": f"No starting position yet: run {wt.built_to_final('starter')}, or `source start`, first.\n"}
    reachable = set(rev_list(repo, now))
    names = resolve(repo, rec["covered"] + list(rec["kit"]) + list(rec["imported"]))
    boundary = sorted({full for full in (names.get(sha) for sha in rec["covered"]) if full})
    fresh = rev_list(repo, now, boundary, "--topo-order", "--reverse")
    info = commit_info(repo, fresh)
    gone = sorted(sha for sha in set(rec["covered"]) | set(rec["kit"]) | set(rec["imported"])
                  if names.get(sha) is None or names[sha] not in reachable)
    same = _rewritten(repo, rec, names, gone, now, [sha for sha in fresh if len(info[sha]["parents"]) < 2])
    branch_of = _branches(repo, visible, boundary, fresh, info)
    state = _state(repo, events)
    known = specs(repo, rec)
    sot_paths = _sot_paths(state, rec)
    changes, kit, merges, no_source, rewritten = [], [], [], [], []
    for sha in fresh:
        item = info[sha]
        short = sha[:SHORT]
        if len(item["parents"]) > 1:
            merges.append(short)
            continue
        if _match(sha, rec["kit"]):
            kit.append(short)
            continue
        if sha in same:
            rewritten.append({"commit": short, "same_as": same[sha]["old"][:SHORT], "was": same[sha]["was"]})
            continue
        files = changed_files(repo, sha)
        keep, left = scope(repo, files, rec["included"])
        if not keep:
            no_source.append({"commit": short, "left_out": left})
            continue
        change = {"commit": short, "full": sha, "author": item["author"], "date": item["iso"][:10],
                  "when": _when(item["iso"]), "subject": item["subject"], "branch": branch_of.get(sha, "HEAD"),
                  "files": keep[:MAX_FILES], "more_files": max(0, len(keep) - MAX_FILES), "left_out": left}
        change.update(belongs(change, known, rec, state, sot_paths))
        changes.append(change)
    questions = _questions(changes)
    # A covered tip missing from this clone: its rewritten copies may come back with nothing to match.
    missing = [sha for sha in rec["covered"] if names.get(sha) is None]
    return {**base, "changes": changes, "kit": kit, "merges": merges, "no_source": no_source,
            "rewritten": rewritten, "gone": [sha[:SHORT] for sha in gone], "questions": questions,
            "load": _load(changes, questions, bool(rewritten or (missing and changes)))}


def _when(iso: str) -> str:
    """A passage time: YYYY-MM-DD HH:MM with its zone."""
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})(?::\d{2})?(Z|[+-]\d{2}:\d{2})?", iso)
    if not match:
        return ""
    zone = match.group(3) or ""
    return f"{match.group(1)} {match.group(2)}{'+00:00' if zone == 'Z' else zone}"


def _rewritten(repo: Path, rec: dict, names: dict, gone: list[str], now: list[str], fresh: list[str]) -> dict:
    """New commits that are a rewritten copy of recorded work, matched by content."""
    if not gone or not fresh:
        return {}
    old: dict[str, dict] = {}
    for table, was in ((rec["kit"], "kit"), (rec["imported"], "imported")):
        for sha, data in table.items():
            if data.get("content"):
                old.setdefault(data["content"], {"old": sha, "was": was})
    still = [names[sha] for sha in gone if names.get(sha)]
    # Old commits still in this clone, newest first; deleted branches pile up until git cleans them, so cap it.
    behind = rev_list(repo, still, now)[:MAX_BEHIND]
    for sha, key in patch_ids(repo, behind).items():
        was = "kit" if _match(sha, rec["kit"]) else "imported" if _match(sha, rec["imported"]) else "covered"
        old.setdefault(key, {"old": sha, "was": was})
    return {sha: old[key] for sha, key in patch_ids(repo, fresh).items() if key in old}


def _branches(repo: Path, visible: list[dict], boundary: list[str], fresh: list[str], info: dict) -> dict[str, str]:
    """The branch each new commit belongs to: a feature, fix or bug branch first, a base branch last,
    local before remote."""
    wanted = set(fresh)
    order = sorted(visible, key=lambda row: (is_base(row["name"]), not row["name"].startswith(WORK_PREFIXES),
                                             row["name"] == "HEAD", not row["local"], row["name"]))
    owner: dict[str, str] = {}
    for row in order:
        for sha in rev_list(repo, [row["sha"]], boundary):
            if sha in wanted:
                owner.setdefault(sha, row["name"])
    # A work branch merged and gone: its merge commit's message names it.
    for sha in fresh:
        item = info[sha]
        if len(item["parents"]) < 2:
            continue
        named = next((match.group(1) for pattern in _MERGE if (match := pattern.match(item["subject"]))), None)
        if not named or is_base(named):
            continue
        for inner in rev_list(repo, [item["parents"][1]], [item["parents"][0], *boundary]):
            if inner in wanted and is_base(owner.get(inner, "HEAD")):
                owner[inner] = named
    return owner


def _sot_paths(state: dict, rec: dict) -> dict[str, set[str]]:
    """Paths earlier imported changes touched, and the specs those changes were linked to."""
    out: dict[str, set[str]] = {}
    for sha, data in rec["imported"].items():
        targets = {to.split(":", 1)[1].split("/", 1)[0] for to in rec["commit_links"].get(sha, [])
                   if to.startswith(("spec:", "feature:"))}
        note = state["notes"].get(data["note"]) or {}
        for passage in note.get("passage_list") or []:
            match = FILE_QUOTE.fullmatch(str(passage.get("quote") or ""))
            if match and targets:
                out.setdefault(match.group(2), set()).update(targets)
    return out


def file_quote(row: dict) -> str:
    """The passage that lists one changed file in an imported change's note."""
    if row.get("from"):
        return f"{row['status']}: {row['from']} -> {row['path']}"
    return f"{row['status']}: {row['path']}"


def belongs(change: dict, known: dict[str, dict], rec: dict, state: dict, sot_paths: dict) -> dict:
    """Where one change belongs: the main spec and how it was found, every spec it touches, tasks, notes."""
    branch = change["branch"]
    slugs = sorted(slug for slug, spec in known.items() if spec["exists"])
    scores: dict[str, int] = {}
    for row in change["files"]:
        for slug in slugs:
            hit = _hits(row["path"], known[slug]["tokens"])
            for spec_slug in sot_paths.get(row["path"], ()):
                if spec_slug == slug:
                    hit = max(hit, 1)
            if hit:
                scores[slug] = scores.get(slug, 0) + hit
    main, how, suggested = None, None, None
    slice_id = rec["kit_branches"].get(branch)
    named, rest = spec_from_branch(branch, slugs)
    recorded_link = rec["branch_links"].get(branch)
    if slice_id and rec["slices"].get(slice_id):
        main, how = rec["slices"][slice_id], "kit branch"
    elif named:
        main, how = named, "branch name"
    elif recorded_link and recorded_link != "none":
        main, how = recorded_link.split(":", 1)[1].split("/", 1)[0], "recorded link"
    elif recorded_link == "none":
        how = "recorded: no spec"
    elif rest is not None:
        how, suggested = "branch name, no spec yet", rest
    elif scores:
        main = max(sorted(scores), key=lambda slug: scores[slug])
        how = "guess"
    links = []
    if main:
        links.append({"to": f"spec:{main}", "role": "main", "why": how})
    for slug in sorted(scores, key=lambda item: (-scores[item], item)):
        if slug != main:
            links.append({"to": f"spec:{slug}", "role": "extra", "why": f"touches {scores[slug]} of its paths"})
    notes = []
    for link in list(links):
        slug = link["to"].split(":", 1)[1]
        spec = known.get(slug) or {"exists": False, "plan": False, "tasks": []}
        if spec["tasks"]:
            for task in spec["tasks"]:
                if any(_hits(row["path"], task["tokens"]) for row in change["files"]):
                    links.append({"to": f"task:{slug}/{task['id']}", "role": link["role"], "why": "task names a path"})
            if not any(item["to"].startswith(f"task:{slug}/") for item in links):
                notes.append(f"{slug}: planned, but no task names these files; linked to the spec.")
        elif spec["exists"]:
            notes.append(f"{slug}: no plan yet. Make a plan that covers this work: {wt.one_x('crav1-plan-from-spec', slug)}")
        else:
            notes.append(f"{slug}: known in the log, no spec folder yet.")
    out = {"main": main, "how": how, "links": links, "notes": notes, "guess": how == "guess"}
    if not main:
        out["no_spec"] = {"branch": branch, "suggested": suggested, "governing": governing(change, state)}
    return out


def governing(change: dict, state: dict) -> list[dict]:
    """SoT decisions and notes that probably govern a change with no spec: shared words with its branch and paths."""
    words = set(_WORD.findall(change["branch"].lower()))
    for row in change["files"]:
        words |= set(_WORD.findall(row["path"].lower()))
    words -= _STOP
    if not words:
        return []
    found = []
    for did, rec in state.get("decisions", {}).items():
        if rec.get("missing") or rec.get("replaced_by") or rec.get("superseded_by"):
            continue
        text = " ".join(str(rec.get(key) or "") for key in ("question", "chosen", "why", "accepting"))
        score = len(words & set(_WORD.findall(text.lower())))
        if score:
            found.append((score, {"ref": did, "kind": "decision", "label": str(rec.get("question") or rec.get("chosen") or did)}))
    for nid, rec in state.get("notes", {}).items():
        text = " ".join([str(rec.get("title") or "")] + [str(p.get("quote") or "") + " " + str(p.get("path") or "")
                                                          for p in rec.get("passage_list") or []])
        score = len(words & set(_WORD.findall(text.lower())))
        if score:
            found.append((score, {"ref": nid, "kind": "note", "label": str(rec.get("title") or nid)}))
    found.sort(key=lambda pair: (-pair[0], pair[1]["ref"]))
    return [item for _score, item in found[:5]]


def _questions(changes: list[dict]) -> list[dict]:
    """One question per guess: per branch on a work branch, per commit on a base branch or a detached HEAD."""
    questions, seen = [], {}
    for change in changes:
        if not change["guess"]:
            continue
        per_commit = is_base(change["branch"]) or change["branch"] == "HEAD"
        key = change["commit"] if per_commit else change["branch"]
        if key in seen:
            seen[key]["commits"].append(change["commit"])
            continue
        item = {"id": str(len(questions) + 1), "kind": "guess", "answer_in": "links" if per_commit else "branches",
                "key": key, "guess": f"spec:{change['main']}", "commits": [change["commit"]]}
        seen[key] = item
        questions.append(item)
    return questions


def _load(changes: list[dict], questions: list[dict], rewritten: bool) -> list[str]:
    load = []
    if questions:
        load.append("guess.md")
    if any(change["links"] for change in changes):
        load.append("compare.md")
    if any("no plan yet" in note for change in changes for note in change["notes"]):
        load.append("no-plan.md")
    if any(not change["main"] for change in changes):
        load.append("no-spec.md")
    if rewritten:
        load.append("rewritten.md")
    return load
