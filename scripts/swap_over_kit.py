#!/usr/bin/env python3
"""Kit-side swap-over rehearsal (2.0.0-alpha.46). Maintainer tooling: no skill, no install, never shipped.

    python3 scripts/swap_over_kit.py [checks install,lint,scratch] [modules test_a,test_b] [keep] [json]

On a temporary copy of this repo, never on the checkout itself, it rehearses the kit side of the 2.0.0 swap-over:

1. copies the tracked and untracked (not ignored) files into a new temporary git repo and commits them;
2. moves the 1.x trees into v1/ and v2/ to the root, renaming the 2.0 skill folders and agent files from the
   2.0 prefix to the final one, in the order of ``names.KIT_MOVES`` (1.x first, so the 1.x folders crav1-help and
   crav1-review-pr are out of the way before the 2.0 skills take those names);
3. renames the prefix and the plugin id in the moved engine names, the plugin file and the skill and agent text;
4. drops the kit2 flag and the install-kit2 / uninstall-kit2 cards from every moved 1.x update-kit copy (decision 26);
5. commits the swap in one commit;
6. runs the checks: ``install.py install dry-run`` (with a temporary home), the 1.x kit lint on v1/, and the
   scratch suite (``tests/scratch_run.py``, all modules or the ones named);
7. rolls back with ``git revert`` and checks the tree is the one it started from;
8. removes the copy (unless ``keep``) and checks the checkout was not changed.

It never writes to the checkout. The report says what each step found; a check that fails is reported, not hidden.
"""

from __future__ import annotations

import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "v2"))
from crav1_2 import names  # noqa: E402

CHECKS = ("install", "lint", "scratch")
IDENTITY = ("-c", "user.name=kit rehearsal", "-c", "user.email=rehearsal@example.com", "-c", "commit.gpgsign=false")
UPDATE_KIT = "crav1-update-kit"
# Every 1.x update-kit copy, as it sits once 1.x is in v1/.
UPDATE_KIT_COPIES = tuple(f"{names.V1_DIR}/{base}/{UPDATE_KIT}" for base in (
    ".claude/skills", ".cursor/skills/crav1", "plugins/crav1/skills", "vendors/copilot/.github/skills",
    "vendors/codex/.agents/skills"))
# The kit2 flag and its cards in the 1.x update-kit code (decision 26). Each patch must apply exactly once, so a 1.x
# change that moves the code shows up here instead of being skipped.
CODE_PATCHES = {
    "scripts/flags.py": (
        ('REGISTRY: dict[str, dict[str, str]] = {\n    "kit2": {\n        "description": "Install kit 2.0 at user level '
         'from the newest published v2.0.0 pre-release when this repo is updated.",\n        "status": "experimental",'
         '\n    },\n}\n', "REGISTRY: dict[str, dict[str, str]] = {}\n"),
        ('    if state.values.get("kit2") is True:\n        extra["kit2_line"] = _kit2_result(new_root, home, dry, '
         'warn=warn)\n    elif state.values.get("kit2") is False and _record_exists(home):\n        extra["kit2_line"] '
         '= OFFER\n', ""),
        ('choices=["flags-list", "flags-on", "flags-off", "uninstall-kit2"]',
         'choices=["flags-list", "flags-on", "flags-off"]'),
    ),
    "scripts/update_kit.py": (
        ('    if kit2_install:\n        return {\n            "commits": False,\n            "question": "Install kit 2.0 '
         'for this repo?",\n            "recommended": "install-kit2",\n            "words": ["install-kit2", "stop"],\n'
         '            "options": [\n                {"word": "install-kit2",\n                 "label": "Install kit '
         '2.0 in your user folder; this repo does not change (Recommended)",\n                 "result": "installs '
         'kit 2.0 in your user folder (only you); nothing is committed"},\n                {"word": "stop", "label": '
         '"Stop, nothing changes", "result": "installs nothing"},\n            ],\n        }\n', ""),
        ('    if state.present and not state.malformed and state.values.get("kit2") is True:\n        tree, warn, '
         'cleanup = kit2_release_tree(new_root, releases, url)\n', ""),
    ),
}
# The moved 1.x kit lint checks the kit2 install card's labels; with the card gone, that case goes too.
LINT_PATCH = (f"{names.V1_DIR}/scripts/kit-lint.py", 'for args in ((3, False, "develop"), (0, True, None)):',
              'for args in ((3, False, "develop"),):')
CARD_WORDS = tuple(names.KIT2_CARDS) + ("keep-kit2",)
KIT2_SECTION = "## kit2 on an update"
KIT2_ROW = "| `kit2` |"
KIT2_SENTENCE = ("`flags-on kit2` turns on kit 2.0 for this repo. The update that follows installs it at user level "
                 "from the newest published `v2.0.0-*` pre-release.")


class Rehearsal(Exception):
    pass


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    done = subprocess.run(["git", *IDENTITY, *args], cwd=cwd, capture_output=True, text=True, check=False,
                          stdin=subprocess.DEVNULL, timeout=600)
    if check and done.returncode != 0:
        raise Rehearsal(f"git {args[0]} failed: {(done.stderr or done.stdout).strip()}")
    return done


def _source_state(source: Path) -> str:
    """What must not change in the checkout: HEAD, the status, and the bytes of every changed file."""
    head = _git(source, "rev-parse", "HEAD").stdout
    status = _git(source, "status", "--porcelain", "--untracked-files=all").stdout
    diff = _git(source, "diff", "HEAD", "--binary").stdout
    return head + status + diff


def copy_kit(source: Path, target: Path) -> str:
    """Copy the tracked and untracked (not ignored) files of the checkout into a new git repo; return its commit."""
    listed = _git(source, "ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout.split("\0")
    for rel in sorted({rel for rel in listed if rel}):
        path = source / rel
        if not (path.is_file() or path.is_symlink()):
            continue  # deleted in the work tree
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest, follow_symlinks=False)
    _git(target, "init", "-q")
    _git(target, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(target, "add", "-A")
    _git(target, "commit", "-q", "-m", "Kit before the swap-over")
    return _git(target, "rev-parse", "HEAD").stdout.strip()


def _expand(copy: Path, src: str, dst: str) -> list[tuple[str, str]]:
    if "*" not in src:
        return [(src.rstrip("/"), dst.rstrip("/"))] if (copy / src.rstrip("/")).exists() else []
    folder, pattern = src.rsplit("/", 1)
    before, after = pattern.split("*", 1)
    if not (copy / folder).is_dir():
        return []
    out = []
    for entry in sorted((copy / folder).iterdir()):
        if fnmatch.fnmatchcase(entry.name, pattern):
            middle = entry.name[len(before):len(entry.name) - len(after) if after else None]
            out.append((f"{folder}/{entry.name}", dst.replace("*", middle, 1)))
    return out


def move_layout(copy: Path) -> list[dict]:
    """``names.KIT_MOVES`` with git mv, in order. A move whose source is missing is reported."""
    done = []
    for what, src, dst in names.KIT_MOVES:
        pairs = _expand(copy, src, dst)
        if not pairs:
            done.append({"what": what, "from": src, "to": dst, "moved": 0, "missing": True})
            continue
        for old, new in pairs:
            if (copy / new).exists():
                raise Rehearsal(f"{what}: {new} is already there; the move would clash.")
            (copy / new).parent.mkdir(parents=True, exist_ok=True)
            _git(copy, "mv", old, new)
        done.append({"what": what, "from": src, "to": dst, "moved": len(pairs), "missing": False})
    v2 = copy / "v2"
    if v2.is_dir():
        left = sorted(path.relative_to(copy).as_posix() for path in v2.rglob("*") if path.is_file())
        if left:
            raise Rehearsal("v2/ still holds " + ", ".join(left[:5]))
        shutil.rmtree(v2)
    return done


def rename_text(copy: Path) -> list[str]:
    """The prefix and the plugin id in the moved engine names, the plugin file, and the skill and agent text."""
    changed = []
    patches = {
        f"{names.ENGINE_PACKAGE}/names.py": (
            (f'SKILL_PREFIX = "{names.SKILL_PREFIX}"', f'SKILL_PREFIX = "{names.NEW_SKILL_PREFIX}"'),
            (f'PLUGIN_ID = "{names.PLUGIN_ID}"', f'PLUGIN_ID = "{names.NEW_PLUGIN_ID}"'),
        ),
        "cursor-plugin/plugin.json": (
            (f'"name": "{names.PLUGIN_ID}"', f'"name": "{names.NEW_PLUGIN_ID}"'),
            (f'["{names.PLUGIN_ID}", ', f'["{names.NEW_PLUGIN_ID}", '),
        ),
    }
    for rel, pairs in patches.items():
        path = copy / rel
        text = path.read_text(encoding="utf-8")
        for old, new in pairs:
            if text.count(old) != 1:
                raise Rehearsal(f"{rel}: expected one {old!r}, found {text.count(old)}.")
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")
        changed.append(rel)
    for folder in ("skills", "agents"):
        for path in sorted((copy / folder).rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            new = text.replace(names.COMMAND_PREFIX, "/" + names.NEW_SKILL_PREFIX).replace(
                names.SKILL_PREFIX, names.NEW_SKILL_PREFIX)
            if new != text:
                path.write_text(new, encoding="utf-8")
                changed.append(path.relative_to(copy).as_posix())
    return changed


def _drop_md(text: str) -> str:
    out, skipping = [], False
    for line in text.split("\n"):
        if line.startswith("## "):
            skipping = line.strip() == KIT2_SECTION
        if skipping or KIT2_ROW in line or any(word in line for word in CARD_WORDS):
            continue
        out.append(line.replace(" " + KIT2_SENTENCE, "").replace(KIT2_SENTENCE, "")
                   .replace(" Example: `flags-on kit2`", "").replace("`flags-on kit2", "`flags-on <flag>"))
    return "\n".join(out)


def drop_kit2(copy: Path) -> list[str]:
    """The kit2 flag and its cards out of every moved 1.x update-kit copy (decision 26)."""
    changed = []
    for base in UPDATE_KIT_COPIES:
        folder = copy / base
        if not folder.is_dir():
            raise Rehearsal(f"{base} is missing after the move.")
        for rel, pairs in CODE_PATCHES.items():
            path = folder / rel
            text = path.read_text(encoding="utf-8")
            for old, new in pairs:
                if text.count(old) != 1:
                    raise Rehearsal(f"{base}/{rel}: a kit2 patch no longer applies ({old.splitlines()[0].strip()!r}).")
                text = text.replace(old, new)
            path.write_text(text, encoding="utf-8")
            changed.append(f"{base}/{rel}")
        for path in sorted(folder.rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            new = _drop_md(text)
            if new != text:
                path.write_text(new, encoding="utf-8")
                changed.append(path.relative_to(copy).as_posix())
    rel, old, new = LINT_PATCH
    path = copy / rel
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise Rehearsal(f"{rel}: the kit2 card lint patch no longer applies.")
    path.write_text(text.replace(old, new), encoding="utf-8")
    changed.append(rel)
    return changed


def clashes(copy: Path) -> list[str]:
    """Names the moved layout would hold twice: a 2.0 skill name that is also a 1.x folder outside v1/, or a path
    outside v1/ that still carries the 2.0 prefix."""
    out = []
    skills = {path.name for path in (copy / "skills").iterdir() if path.is_dir()} if (copy / "skills").is_dir() else set()
    for path in copy.rglob("*"):
        rel = path.relative_to(copy)
        if rel.parts[0] in (".git", names.V1_DIR) or "__pycache__" in rel.parts:
            continue
        if names.SKILL_PREFIX in path.name:
            out.append(f"{rel.as_posix()} still carries {names.SKILL_PREFIX}")
        if path.is_dir() and path.name in skills and rel.parts[0] != "skills":
            out.append(f"{rel.as_posix()} has the name of the 2.0 skill skills/{path.name}")
    return sorted(out)


def _check(copy: Path, home: Path, check: str, modules: list[str]) -> dict:
    env = {key: value for key, value in os.environ.items() if not key.startswith("CRAV1_2_")}
    env.update(HOME=str(home), PYTHONDONTWRITEBYTECODE="1")
    if check == "install":
        command = [sys.executable, "install.py", "install", "dry-run"]
    elif check == "lint":
        command = [sys.executable, f"{names.V1_DIR}/scripts/kit-lint.py", names.V1_DIR]
    else:
        command = [sys.executable, "tests/scratch_run.py", ".kit-scratch", "-q", *modules]
    done = subprocess.run(command, cwd=copy, capture_output=True, text=True, env=env, check=False,
                          stdin=subprocess.DEVNULL, timeout=3600)
    # The summary line is on stdout (the scratch run prints the unittest lines on stderr first).
    lines = (done.stderr + "\n" + done.stdout).strip().splitlines()
    out = {"check": check, "ok": done.returncode == 0, "code": done.returncode, "last": lines[-1] if lines else ""}
    if check == "install":
        out["old_names"] = (names.COMMAND_PREFIX in done.stdout or f"/{names.SKILL_PREFIX}" in done.stdout)
        out["ok"] = out["ok"] and not out["old_names"]
    if not out["ok"]:
        out["tail"] = lines[-30:]
    return out


def rehearse(source: Path = ROOT, checks: tuple[str, ...] = CHECKS, modules: list[str] | None = None,
             keep: bool = False, inspect=None) -> dict:
    """The whole rehearsal on a temporary copy. ``inspect(copy)`` runs after the checks, before the rollback."""
    before = _source_state(source)
    temp = Path(tempfile.mkdtemp(prefix="kit-swap-over-"))
    copy, home = temp / "kit", temp / "home"
    copy.mkdir()
    home.mkdir()
    report: dict = {"copy": str(copy), "checks": [], "ok": False}
    try:
        base = copy_kit(source, copy)
        base_tree = _git(copy, "rev-parse", "HEAD^{tree}").stdout.strip()
        report["moves"] = move_layout(copy)
        report["renamed_text"] = len(rename_text(copy))
        report["kit2_dropped"] = drop_kit2(copy)
        report["clashes"] = clashes(copy)
        _git(copy, "add", "-A")
        _git(copy, "commit", "-q", "-m", "Swap the kit over to 2.0")
        swap = _git(copy, "rev-parse", "HEAD").stdout.strip()
        report["changed_paths"] = len(_git(copy, "diff", "--name-only", base, swap).stdout.splitlines())
        report["checks"] = [_check(copy, home, check, modules or []) for check in checks]
        if inspect is not None:
            inspect(copy)
        _git(copy, "revert", "--no-edit", swap)
        report["rollback_clean"] = (_git(copy, "rev-parse", "HEAD^{tree}").stdout.strip() == base_tree
                                    and not _git(copy, "status", "--porcelain").stdout.strip())
        report["commits"] = _git(copy, "rev-list", "--count", "HEAD").stdout.strip()
        report["ok"] = (report["rollback_clean"] and not report["clashes"]
                        and not any(row["missing"] for row in report["moves"])
                        and all(row["ok"] for row in report["checks"]))
    except Rehearsal as exc:
        report["error"] = str(exc)
    finally:
        if not keep:
            shutil.rmtree(temp, ignore_errors=True)
        report["copy_removed"] = not temp.exists()
        report["source_unchanged"] = _source_state(source) == before
        report["ok"] = report["ok"] and report["source_unchanged"]
    return report


def text(report: dict) -> str:
    lines = ["Kit-side swap-over rehearsal, on a temporary copy only.", ""]
    if report.get("error"):
        lines.append(f"Stopped: {report['error']}")
    for row in report.get("moves", []):
        lines.append(f"- {row['what']}: {row['from']} -> {row['to']}"
                     + (" (not in this checkout)" if row["missing"] else f" ({row['moved']})"))
    if "kit2_dropped" in report:
        lines.append(f"kit2 flag and cards dropped in {len(report['kit2_dropped'])} 1.x update-kit files.")
        lines.append(f"Name clashes after the move: {len(report['clashes'])}")
        lines += [f"  {row}" for row in report["clashes"]]
    for row in report.get("checks", []):
        lines.append(f"Check {row['check']}: {'passed' if row['ok'] else 'failed'} ({row['last']})")
        lines += [f"  {line}" for line in row.get("tail", [])]
    if "rollback_clean" in report:
        lines.append(f"Rollback: {'clean' if report['rollback_clean'] else 'not clean'}")
    lines.append(f"Checkout unchanged: {'yes' if report['source_unchanged'] else 'NO'}")
    lines.append(f"Rehearsal: {'passed' if report['ok'] else 'not passed'}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    words = list(argv)
    checks, modules = CHECKS, []
    if "checks" in words:
        at = words.index("checks")
        checks = tuple(part for part in words[at + 1].split(",") if part)
        del words[at:at + 2]
    if "modules" in words:
        at = words.index("modules")
        modules = [part for part in words[at + 1].split(",") if part]
        del words[at:at + 2]
    keep, as_json = "keep" in words, "json" in words
    words = [word for word in words if word not in ("keep", "json")]
    if words or any(check not in CHECKS for check in checks):
        print("Refused: words are checks install,lint,scratch, modules <test_a,test_b>, keep and json.",
              file=sys.stderr)
        return 2
    report = rehearse(ROOT, checks, modules, keep)
    print(json.dumps(report, indent=2) if as_json else text(report), end="" if not as_json else "\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
