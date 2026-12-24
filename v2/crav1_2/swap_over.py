"""swap-over (2.0.0-alpha.46): the project side of the 2.0.0 swap-over, rehearsed on scratch copies only.

    swap-over dry-run        what the swap-over would do; writes nothing
    swap-over apply [yes]    without yes the same preview; with yes the swap in one commit
    swap-over rollback [yes] without yes what it would undo; with yes the revert and the pin

``apply yes`` makes one commit that holds:

1. ``move-from-1x`` (``crav1_2.move_1x``, with no commit of its own) when 1.x files remain;
2. the engine stamp, refreshed;
3. ``lint``, whose findings are reported and never block the rename;
4. ``git mv`` of the project folder to its 2.0.0 name (``names.NEW_PROJECT_DIR``), with the lines that name the
   folder fixed: the first line of every generated view, the views ``.gitignore``, and the files in the folder
   other than the event logs (which are never rewritten).

The 1.x folder and the 2.0.0 project folder share a name (2.0.0-alpha.48, 1.3), so a ``.crav1/`` is told apart by
what it holds, never by its name (``one_x_folder``): 1.x record files and no 2.0 engine stamp or event log. A
confirmed 1.x folder is parked first as ``names.LEGACY_1X_PARKED``; ``move-from-1x`` extracts from there into the
2.0 folders, and once that succeeds the parked folder is removed in the same one commit. When the extraction
fails nothing is committed, the parked folder stays, the refusal names it, and ``rollback yes`` puts it back as
``.crav1/`` byte for byte.

The plan lists the rename first. In this alpha the engine still reads its folder as ``names.PROJECT_DIR``, and the 1.x
folder has to be emptied before the project folder can take its name, so the move, the stamp and the lint run
before the ``git mv``. 2.0.0, whose engine reads the new name, runs them after it.

``rollback yes`` reverts that commit with ``git revert`` (history is never rewritten), puts back the ignored files
the apply moved or removed (kept in a backup folder in the git folder), and pins the release the project was on
before the swap (``version_pin`` in the settings file, not committed, as ``update`` writes it).

Rehearsal only: in this alpha ``apply yes`` and ``rollback yes`` refuse outside a scratch copy, one whose git folder
holds ``names.SWAP_OVER_SCRATCH`` (the rehearsal writes it) or a test run with ``names.SWAP_OVER_OVERRIDE`` set to 1.
2.0.0 lifts this. No event type changes and no event is appended by the swap itself.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from crav1_2 import names
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError

WORD = "swap-over"
COMMIT_MESSAGE = "Swap the kit folder over to its 2.0 name"
# What the 1.x folder may still hold before the swap: the files move-from-1x reads and clears, and its .gitignore.
_ONE_X_KNOWN = (*names.MOVE_FILES, f"{names.LEGACY_1X_DIR}/todos.md", f"{names.LEGACY_1X_DIR}/todos.local.md",
                f"{names.LEGACY_1X_DIR}/.gitignore")
# The event logs are append-only: the swap moves them and never rewrites a line.
_LOGS = ("events.jsonl", "events.local.jsonl")
MANIFEST = "manifest.json"


def _git(repo: Path, *args: str, check: bool = False) -> subprocess.CompletedProcess:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, timeout=120, check=False,
                          stdin=subprocess.DEVNULL)
    if check and done.returncode != 0:
        raise EngineError(f"Refused: git {args[0]} failed: {(done.stderr or done.stdout).strip()}")
    return done


def _git_dir(repo: Path) -> Path | None:
    done = _git(repo, "rev-parse", "--absolute-git-dir")
    return Path(done.stdout.strip()) if done.returncode == 0 and done.stdout.strip() else None


def scratch(repo: Path) -> bool:
    """True on a scratch copy: the rehearsal's marker in the git folder, or the test-only override. 2.0.0 lifts this."""
    if os.environ.get(names.SWAP_OVER_OVERRIDE) == "1":
        return True
    git_dir = _git_dir(repo)
    return bool(git_dir and (git_dir / names.SWAP_OVER_SCRATCH).is_file())


def _files(repo: Path, folder: str) -> list[str]:
    base = repo / folder
    if not base.is_dir():
        return []
    return sorted(path.relative_to(repo).as_posix() for path in base.rglob("*") if path.is_file() or path.is_symlink())


# What a 2.0 project folder holds and a 1.x one never does (2.0.0-alpha.48): the engine stamp and the event logs.
_TWO_O = ("engine.json", *_LOGS)


def one_x_folder(path: Path) -> bool:
    """True when ``path`` is a 1.x kit folder by its contents (2.0.0-alpha.48, 1.3), never by its name: at least one
    1.x record file (``names.MOVE_FILES``, the Markdown todos), only files the move from 1.x knows, and no 2.0 engine
    stamp or event log."""
    if not path.is_dir() or path.is_symlink():
        return False
    held = sorted(item.relative_to(path).as_posix() for item in path.rglob("*") if item.is_file() or item.is_symlink())
    known = {rel.split("/", 1)[1] for rel in _ONE_X_KNOWN}
    if any(rel in _TWO_O for rel in held):
        return False
    records = known - {".gitignore"}
    return any(rel in records for rel in held) and all(rel in known for rel in held)


def _parked(repo: Path) -> Path:
    return repo / names.LEGACY_1X_PARKED


def _one_x_left(repo: Path, folder: str = names.LEGACY_1X_DIR) -> bool:
    """1.x files remain when move-from-1x has something to do (its own preview says so)."""
    from crav1_2.move_1x import move_word  # noqa: PLC0415

    return not move_word(repo, [], one_x_dir=folder)["text"].startswith("Nothing to import")


def blockers(repo: Path) -> list[str]:
    """Why the swap cannot run here, in plain words; empty when it can."""
    out = []
    if not (repo / names.PROJECT_DIR / "engine.json").is_file():
        out.append(f"No {names.PROJECT_DIR}/ folder with an engine stamp here: run init first.")
    inside = _git(repo, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        return out + ["Not a git work tree: the swap-over is one commit."]
    if _git(repo, "rev-parse", "--verify", "-q", "HEAD").returncode != 0:
        out.append("No commit yet: the swap-over needs a commit to revert to.")
    status = _git(repo, "status", "--porcelain", "--untracked-files=all").stdout
    if status.strip():
        out.append("The work tree has changes: commit or stash them first, so the swap-over commit holds only the swap.")
    if _parked(repo).exists():
        out.append(f"{names.LEGACY_1X_PARKED}/ already exists: an earlier swap-over stopped after parking the 1.x "
                   "folder; roll it back first.")
    new = repo / names.NEW_PROJECT_DIR
    if names.NEW_PROJECT_DIR != names.PROJECT_DIR and new.exists() and not one_x_folder(new):
        stray = [rel for rel in _files(repo, names.NEW_PROJECT_DIR) if rel not in _ONE_X_KNOWN]
        out.append(f"{names.NEW_PROJECT_DIR}/ already exists and is not a 1.x folder (it holds "
                   + (", ".join(f"`{rel}`" for rel in stray[:5]) if stray else "no 1.x record file")
                   + "). Move or remove it first.")
    return out


def _new_name(rel: str) -> str:
    return names.NEW_PROJECT_DIR + rel[len(names.PROJECT_DIR):]


def _fixed(text: str) -> str:
    return text.replace(names.PROJECT_DIR + "/", names.NEW_PROJECT_DIR + "/")


def _line_files(repo: Path) -> list[str]:
    """Text files whose lines name the project folder: generated views (the ignored fast-churn ones too), the views
    .gitignore, and the files in the project folder other than the event logs. Paths as they are before the move."""
    from crav1_2.generated import SOT_IGNORE  # noqa: PLC0415
    from crav1_2.swap_preview import _generated  # noqa: PLC0415

    places = [*_generated(repo), SOT_IGNORE,
              *(rel for rel in _files(repo, names.PROJECT_DIR) if Path(rel).name not in _LOGS)]
    out = []
    for rel in places:
        if rel in out or not (repo / rel).is_file() or (repo / rel).is_symlink():
            continue
        try:
            text = (repo / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        if _fixed(text) != text:
            out.append(rel)
    return sorted(out)


def _ignored(repo: Path) -> list[str]:
    """The ignored files under the folders the swap touches (the project folder, the 1.x folder, the content root)."""
    folders = [folder for folder in (names.PROJECT_DIR, names.LEGACY_1X_DIR, names.CONTENT_ROOT)
               if (repo / folder).exists()]
    if not folders:
        return []
    done = _git(repo, "ls-files", "--others", "--ignored", "--exclude-standard", "-z", "--", *folders)
    return sorted(rel for rel in done.stdout.split("\0") if rel)


def _steps(repo: Path) -> dict:
    """The swap itself, with no commit: the move, the stamp, the lint, the rename and the line fixes."""
    from crav1_2 import stamp  # noqa: PLC0415
    from crav1_2.lint import lint_repo  # noqa: PLC0415
    from crav1_2.move_1x import move_word  # noqa: PLC0415

    moved = None
    # 1. Park a confirmed 1.x folder (by its contents), so the 2.0.0 project folder can take its name.
    parked = one_x_folder(repo / names.LEGACY_1X_DIR)
    if parked:
        os.rename(repo / names.LEGACY_1X_DIR, _parked(repo))
    # 2. Extract from the parked folder (or, with none, from the 1.x paths outside it) into the 2.0 folders.
    folder = names.LEGACY_1X_PARKED if parked else names.LEGACY_1X_DIR
    try:
        if _one_x_left(repo, folder):
            moved = move_word(repo, ["yes"], commit=False, one_x_dir=folder)
    except EngineError as exc:
        if parked:
            raise EngineError(f"{exc.message.rstrip()} Nothing was committed: the 1.x folder stays parked as "
                              f"{names.LEGACY_1X_PARKED}/; `{WORD} rollback yes` puts it back as "
                              f"{names.LEGACY_1X_DIR}/.") from exc
        raise
    # 3. The extraction succeeded: the parked folder goes in the same one commit.
    if parked:
        shutil.rmtree(_parked(repo))
    elif one_x_folder(repo / names.LEGACY_1X_DIR):
        shutil.rmtree(repo / names.LEGACY_1X_DIR)  # only the .gitignore a standalone move left
    stamp.refresh(repo)
    findings = lint_repo(repo)
    lines = _line_files(repo)
    _git(repo, "mv", names.PROJECT_DIR, names.NEW_PROJECT_DIR, check=True)
    for rel in lines:
        path = repo / _new_name(rel) if rel.startswith(names.PROJECT_DIR + "/") else repo / rel
        path.write_bytes(_fixed(path.read_text(encoding="utf-8")).encode("utf-8"))
    _git(repo, "add", "-A", check=True)
    return {"moved": moved, "lint": findings, "lines": lines}


def changes(repo: Path) -> dict:
    """What the swap-over commit would change, as ``git diff --name-status -M`` prints it, worked out on a throwaway
    copy of the repo (2.0.0-alpha.46). The repo itself is only read."""
    found = blockers(repo)
    if found:
        return {"name_status": None, "why": found}
    temp = Path(tempfile.mkdtemp(prefix=names.TEMP_PREFIX + "swap-"))
    try:
        copy = temp / repo.name
        shutil.copytree(repo, copy, symlinks=True)
        try:
            _steps(copy)
        except EngineError as exc:
            return {"name_status": None, "why": [exc.message]}
        done = _git(copy, "diff", "--cached", "--name-status", "-M", check=True)
        return {"name_status": done.stdout, "why": []}
    finally:
        shutil.rmtree(temp, ignore_errors=True)


def _previous(repo: Path) -> str | None:
    from crav1_2.stamp import read  # noqa: PLC0415

    current = read(repo)
    return current["version"] if current else None


def _backup(repo: Path, git_dir: Path, files: list[str]) -> Path:
    folder = git_dir / names.SWAP_OVER_BACKUP
    if folder.exists():
        shutil.rmtree(folder)
    for rel in files:
        target = folder / "files" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo / rel, target, follow_symlinks=False)
    return folder


def _apply(repo: Path) -> dict:
    if not scratch(repo):
        raise EngineError("Refused: in this release swap-over apply runs only on a scratch copy (the rehearsal marks "
                          "one); 2.0.0 runs it on a real project.")
    found = blockers(repo)
    if found:
        raise EngineError("Refused: " + " ".join(found))
    git_dir = _git_dir(repo)
    before = _git(repo, "rev-parse", "HEAD", check=True).stdout.strip()
    previous = _previous(repo)
    ignored = _ignored(repo)
    folder = _backup(repo, git_dir, ignored)
    # Written before the steps (2.0.0-alpha.48): a failed extraction leaves the parked folder for rollback.
    (folder / MANIFEST).write_text(json.dumps({"commit": None, "parent": before, "previous": previous,
                                               "ignored": ignored}, indent=2) + "\n", encoding="utf-8")
    done = _steps(repo)
    _git(repo, "commit", "-q", "-m", COMMIT_MESSAGE, check=True)
    commit = _git(repo, "rev-parse", "HEAD", check=True).stdout.strip()
    (folder / MANIFEST).write_text(json.dumps({"commit": commit, "parent": before, "previous": previous,
                                               "ignored": ignored}, indent=2) + "\n", encoding="utf-8")
    lint = done["lint"]
    text = [f"Swapped {names.PROJECT_DIR}/ to {names.NEW_PROJECT_DIR}/ in one commit ({commit[:7]}).",
            "Moved the 1.x files first: " + done["moved"]["text"].strip() if done["moved"] else
            "No 1.x files were left, so nothing was moved from 1.x.",
            f"Fixed the folder name in {len(done['lines'])} file{'s' if len(done['lines']) != 1 else ''}.",
            f"Lint: {len(lint)} finding{'s' if len(lint) != 1 else ''}." if lint else "Lint: no findings."]
    return {"wrote": True, "word": WORD, "commit": commit, "previous": previous, "moved_from_1x": bool(done["moved"]),
            "lines": done["lines"], "lint": lint, "text": "\n".join(text) + "\n",
            "ending": "Run next: check the swapped copy, then roll it back: "
                      f"`python -m crav1_2 {WORD} rollback yes`\n"}


def _manifest(repo: Path) -> tuple[Path, dict]:
    git_dir = _git_dir(repo)
    folder = git_dir / names.SWAP_OVER_BACKUP if git_dir else None
    if folder is None or not (folder / MANIFEST).is_file():
        raise EngineError("Refused: no swap-over to roll back here.")
    return folder, json.loads((folder / MANIFEST).read_text(encoding="utf-8"))


def _rollback(repo: Path) -> dict:
    from crav1_2 import settings  # noqa: PLC0415

    if not scratch(repo):
        raise EngineError("Refused: in this release swap-over rollback runs only on a scratch copy; 2.0.0 runs it on a "
                          "real project.")
    folder, manifest = _manifest(repo)
    commit = manifest["commit"]
    if commit is None:
        return _rollback_parked(repo, folder, manifest)
    if _git(repo, "merge-base", "--is-ancestor", commit, "HEAD").returncode != 0:
        raise EngineError(f"Refused: the swap-over commit {commit[:7]} is not on this branch.")
    if _git(repo, "status", "--porcelain").stdout.strip():
        raise EngineError("Refused: the work tree has changes: commit or stash them first.")
    _git(repo, "revert", "--no-edit", commit, check=True)
    # Every untracked file under the swapped folders goes, then the ignored files from before the apply come back.
    folders = [name for name in (names.PROJECT_DIR, names.NEW_PROJECT_DIR, names.CONTENT_ROOT) if (repo / name).exists()]
    left = _git(repo, "ls-files", "--others", "-z", "--", *folders).stdout.split("\0") if folders else []
    for rel in (rel for rel in left if rel):
        (repo / rel).unlink()
    for rel in manifest["ignored"]:
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(folder / "files" / rel, target, follow_symlinks=False)
    for name in folders:
        for path in sorted((repo / name).rglob("*"), key=lambda item: len(item.parts), reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        if (repo / name).is_dir() and not any((repo / name).iterdir()):
            (repo / name).rmdir()
    shutil.rmtree(folder)
    previous = manifest.get("previous")
    if previous:
        # Written as update writes the pin, not committed; straight to the file, so the reverted stamp stays as it was.
        (repo / names.PROJECT_DIR / "settings.json").write_bytes(
            settings.to_bytes({**settings.read(repo), "version_pin": previous}))
    reverted = _git(repo, "rev-parse", "HEAD", check=True).stdout.strip()
    return {"wrote": True, "word": WORD, "reverted": commit, "commit": reverted, "pinned": previous,
            "text": f"Reverted the swap-over commit {commit[:7]} in {reverted[:7]}, put back "
                    f"{len(manifest['ignored'])} ignored file{'s' if len(manifest['ignored']) != 1 else ''}"
                    + (f" and pinned {previous} in {names.PROJECT_DIR}/settings.json (not committed)." if previous
                       else ".") + "\n",
            "ending": rollback_ending(previous)}


def rollback_ending(previous: str | None) -> str:
    """The rollback's ending (2.0.0-alpha.49, 3.11): with a pin written, commit it so the pin holds for everyone."""
    if not previous:
        return "Run next: nothing. The scratch copy is back as it was before the swap-over.\n"
    return (f"Run next: commit `version_pin` in `{names.PROJECT_DIR}/settings.json` so the pin holds for everyone. "
            "The scratch copy is otherwise back as it was before the swap-over.\n")


def _rollback_parked(repo: Path, folder: Path, manifest: dict) -> dict:
    """After a failed extraction (2.0.0-alpha.48): nothing was committed; the parked 1.x folder goes back as it was."""
    parked = _parked(repo)
    if not parked.is_dir():
        raise EngineError(f"Refused: no {names.LEGACY_1X_PARKED}/ folder to put back.")
    if (repo / names.LEGACY_1X_DIR).exists():
        raise EngineError(f"Refused: {names.LEGACY_1X_DIR}/ exists again; move it away first.")
    os.rename(parked, repo / names.LEGACY_1X_DIR)
    shutil.rmtree(folder)
    head = _git(repo, "rev-parse", "HEAD", check=True).stdout.strip()
    return {"wrote": True, "word": WORD, "reverted": None, "commit": head, "pinned": None,
            "text": f"Put the parked {names.LEGACY_1X_PARKED}/ back as {names.LEGACY_1X_DIR}/; nothing had been "
                    "committed.\n",
            "ending": "Run next: nothing. The scratch copy is back as it was before the swap-over.\n"}


def _preview(repo: Path, word: str) -> dict:
    found = blockers(repo)
    one_x = not found and (one_x_folder(repo / names.LEGACY_1X_DIR) or _one_x_left(repo))
    diff = changes(repo) if not found else {"name_status": None, "why": found}
    parks = not found and one_x_folder(repo / names.LEGACY_1X_DIR)
    steps = [
        *([f"Park the 1.x {names.LEGACY_1X_DIR}/ folder (1.x by what it holds) as {names.LEGACY_1X_PARKED}/."]
          if parks else []),
        *([f"Move the 1.x files to 2.0 (move-from-1x), with no commit of its own"
           + (f", reading the parked {names.LEGACY_1X_PARKED}/, which then goes." if parks else ".")]
          if one_x else []),
        "Refresh the engine stamp.",
        "Run lint and report its findings.",
        f"git mv {names.PROJECT_DIR}/ {names.NEW_PROJECT_DIR}/ and fix the lines that name the folder.",
        "Make one commit.",
    ]
    lines = ["Swap-over dry run. Nothing was written.", ""]
    if found:
        lines += ["It cannot run here:", *(f"- {why}" for why in found)]
    else:
        lines += ["Steps:", *(f"{n}. {step}" for n, step in enumerate(steps, 1))]
        if diff["name_status"] is not None:
            count = len(diff["name_status"].splitlines())
            lines += ["", f"The commit would change {count} path{'s' if count != 1 else ''}:",
                      *(f"  {row}" for row in diff["name_status"].splitlines())]
        else:
            lines += ["", "The changes could not be worked out:", *(f"- {why}" for why in diff["why"])]
    allowed = scratch(repo)
    lines += ["", "This release runs the swap-over on scratch copies only; 2.0.0 runs it on a real project."
              + ("" if allowed else " This is not a scratch copy, so apply refuses here.")]
    ending = (f"Run next: swap this scratch copy over: `python -m crav1_2 {WORD} apply yes`\n" if allowed and not found
              else "Run next: nothing. This release renames nothing here; 2.0.0 runs the swap-over.\n")
    check_ending(ending)
    return {"wrote": False, "word": WORD, "dry_run": True, "blockers": found, "moves_from_1x": one_x,
            "steps": steps if not found else [], "name_status": diff["name_status"], "scratch": allowed,
            "text": "\n".join(lines) + "\n", "ending": ending}


def _rollback_preview(repo: Path) -> dict:
    _folder, manifest = _manifest(repo)
    lines = ["Swap-over rollback. Nothing was written.", "",
             f"It would revert {manifest['commit'][:7]} in a new commit, put back "
             f"{len(manifest['ignored'])} ignored file{'s' if len(manifest['ignored']) != 1 else ''}"
             + (f" and pin {manifest['previous']}." if manifest.get("previous") else ".")]
    ending = f"Run next: roll the swap-over back: `python -m crav1_2 {WORD} rollback yes`\n"
    check_ending(ending)
    return {"wrote": False, "word": WORD, "commit": manifest["commit"], "previous": manifest.get("previous"),
            "text": "\n".join(lines) + "\n", "ending": ending}


def swap_over_word(repo: Path, args: list[str]) -> dict:
    """``swap-over dry-run | apply [yes] | rollback [yes]``."""
    if args == ["dry-run"]:
        return _preview(repo, "dry-run")
    if args == ["apply"]:
        return _preview(repo, "apply")
    if args == ["apply", "yes"]:
        return _apply(repo)
    if args == ["rollback"]:
        return _rollback_preview(repo)
    if args == ["rollback", "yes"]:
        return _rollback(repo)
    raise EngineError(f"Refused: {WORD} takes dry-run, apply [yes] or rollback [yes].")
