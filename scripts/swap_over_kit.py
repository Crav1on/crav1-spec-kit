#!/usr/bin/env python3
"""Kit-side swap-over rehearsal (2.0.0-alpha.46). Maintainer tooling: no skill, no install, never shipped.

    python3 scripts/swap_over_kit.py [checks install,lint,root-lint,gate,scratch] [modules test_a,test_b] [keep] [json]
    python3 scripts/swap_over_kit.py preview [json]

``preview`` (2.0.0-alpha.48) lists the kit-side moves and the 2.0 tooling that stays at the root, and copies nothing.

On a temporary copy of this repo, never on the checkout itself, it rehearses the kit side of the 2.0.0 swap-over:

1. copies the tracked and untracked (not ignored) files into a new temporary git repo and commits them;
2. moves the 1.x trees into v1/ and v2/ to the root, renaming the 2.0 skill folders and agent files from the
   2.0 prefix to the final one, in the order of ``KIT_MOVES`` (1.x first, so the 1.x folders crav1-help and
   crav1-review-pr are out of the way before the 2.0 skills take those names); the 2.0 tooling in ``ROOT_TOOLING``
   comes back to the root ``scripts/`` (2.0.0-alpha.48), and a file that serves both lines stays in v1/ too; the
   1.x rule files in ``V1_RULE_FILES`` stay at the root and are copied into v1/ (kit 1.231.0);
3. renames the project folder, the prefix and the plugin id in the moved engine names (the user-level paths follow
   them), the plugin file and the skill and agent text (the project folder from 2.0.0-alpha.48);
   and rebuilds the token baseline from the renamed skill text (2.0.0-alpha.48);
4. drops the kit2 flag and the install-kit2 / uninstall-kit2 cards from every moved 1.x update-kit copy (decision 26);
5. commits the swap in one commit;
6. runs the checks: ``install.py install dry-run`` (with a temporary home), the 1.x kit lint on v1/, the 2.0 lint
   on the swapped root (``scripts/kit-lint.py .``), the cutover gate on it (``scripts/kit-lint.py . --gate``,
   2.0.0-alpha.49: reported, met only at 0 ``not yet`` rows), and the scratch suite (``tests/scratch_run.py``):
   by default the
   full suite, one process per module, four at a time under one time limit (2.0.0-alpha.48); ``modules`` runs only
   the ones named;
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
# The engine sits in v2/ before the swap-over and at the root after it (crav1_2.names.KIT_ENGINE_DIRS): root first.
sys.path.insert(0, str(next((ROOT / d for d in ("", "v2") if (ROOT / d / "crav1_2" / "names.py").is_file()),
                            ROOT / "v2")))
from crav1_2 import names  # noqa: E402

# The kit-side moves of the swap-over (2.0.0-alpha.46; out of the shipped engine names since 2.0.0-alpha.48, 3.9):
# (what, from, to), in the order they run. 1.x goes into v1/ first, so the 1.x skill folders crav1-help and
# crav1-review-pr are out of the way before the 2.0 skills take those names.
V1_DIR = "v1"
KIT_MOVES = (
    ("1.x Claude skills", ".claude/skills/crav1-*", f"{V1_DIR}/.claude/skills/crav1-*"),
    ("1.x Claude agents", ".claude/agents/crav1-*.md", f"{V1_DIR}/.claude/agents/crav1-*.md"),
    ("1.x Claude agent assets", ".claude/agent-assets/", f"{V1_DIR}/.claude/agent-assets/"),
    ("1.x Cursor skills", ".cursor/skills/crav1/", f"{V1_DIR}/.cursor/skills/crav1/"),
    ("1.x Cursor agents", ".cursor/agents/", f"{V1_DIR}/.cursor/agents/"),
    ("1.x Cursor agent assets", ".cursor/agent-assets/", f"{V1_DIR}/.cursor/agent-assets/"),
    ("1.x Cursor plugin", "plugins/crav1/", f"{V1_DIR}/plugins/crav1/"),
    ("1.x vendor copies", "vendors/", f"{V1_DIR}/vendors/"),
    ("1.x kit scripts", "scripts/", f"{V1_DIR}/scripts/"),
    ("1.x kit docs", "docs/", f"{V1_DIR}/docs/"),
    ("1.x changelog", "CHANGELOG.md", f"{V1_DIR}/CHANGELOG.md"),
    ("1.x readme", "README.md", f"{V1_DIR}/README.md"),
    ("2.0 skills", f"v2/skills/{names.SKILL_PREFIX}*", f"skills/{names.NEW_SKILL_PREFIX}*"),
    ("2.0 agents", f"v2/agents/{names.SKILL_PREFIX}*.md", f"agents/{names.NEW_SKILL_PREFIX}*.md"),
    ("2.0 engine", "v2/crav1_2/", "crav1_2/"),
    ("2.0 tests", "v2/tests/", "tests/"),
    ("2.0 docs", "v2/docs/", "docs/"),
    ("2.0 installer", "v2/install.py", "install.py"),
    ("2.0 Cursor plugin", "v2/cursor-plugin/", "cursor-plugin/"),
    ("2.0 changelog", "v2/CHANGELOG.md", "CHANGELOG.md"),
    ("2.0 readme", "v2/README.md", "README.md"),
)
# What the kit side drops from the moved 1.x update-kit copy (decision 26): the kit2 flag and its two cards.
KIT2_CARDS = ("install-kit2", "uninstall-kit2")
# The 2.0 kit tooling that stays at the root scripts/ once 1.x is in v1/ (2.0.0-alpha.48, 1.2): (file, both lines).
# A file that serves both lines is kept in v1/scripts/ as well; a 2.0-only file leaves v1/.
ROOT_TOOLING = (
    ("scripts/kit-lint.py", True),
    ("scripts/kit_dry_run.py", True),
    ("scripts/session_review.py", False),
    ("scripts/swap_over_kit.py", False),
    ("scripts/tests/test_kit_dry_run_v2.py", False),
    ("scripts/tests/test_old_name_lint.py", False),
    ("scripts/tests/test_parity_ledger_lint.py", False),
    ("scripts/tests/test_session_review.py", False),
    ("scripts/tests/test_swap_over_kit.py", False),
)

# gate (2.0.0-alpha.49, 2.13): the cutover gate on the swapped root, `scripts/kit-lint.py . --gate`. It is reported, and
# met only at 0 `not yet` rows; the rehearsal passes while it is counted, and 2.0.0 needs it met (release checklist 7).
CHECKS = ("install", "lint", "root-lint", "gate", "scratch")
GATE_FLAG = "--gate"  # kit-lint.py's GATE_FLAG
# The full scratch suite, one process per module (2.0.0-alpha.48): this many at a time, all under one time limit.
SCRATCH_WORKERS = 4
SCRATCH_LIMIT = 3300
IDENTITY = ("-c", "user.name=kit rehearsal", "-c", "user.email=rehearsal@example.com", "-c", "commit.gpgsign=false")
UPDATE_KIT = "crav1-update-kit"
# Every 1.x update-kit copy, as it sits once 1.x is in v1/.
UPDATE_KIT_COPIES = tuple(f"{V1_DIR}/{base}/{UPDATE_KIT}" for base in (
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
LINT_PATCH = (f"{V1_DIR}/scripts/kit-lint.py", 'for args in ((3, False, "develop"), (0, True, None)):',
              'for args in ((3, False, "develop"),):')
CARD_WORDS = tuple(KIT2_CARDS) + ("keep-kit2",)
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
    """``KIT_MOVES`` with git mv, in order. A move whose source is missing is reported."""
    done = []
    for what, src, dst in KIT_MOVES:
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
    done += root_tooling(copy)
    done += v1_rule_files(copy)
    return done


# The 1.x project instruction files stay at the root (the kit repo's own editor reads them) and are copied into v1/
# as well (kit 1.231.0), so a 1.x release made from v1/ still ships them and the 1.x update does not delete them.
V1_RULE_FILES = (".cursor/rules/crav1.mdc", ".claude/CLAUDE.md")


def v1_rule_files(copy: Path) -> list[dict]:
    """Copy each file in ``V1_RULE_FILES`` into v1/, keeping the root copy (kit 1.231.0)."""
    done = []
    for rel in V1_RULE_FILES:
        source = copy / rel
        if not source.is_file():
            done.append({"what": "1.x rule file (both places)", "from": rel, "to": f"{V1_DIR}/{rel}", "moved": 0,
                         "missing": True})
            continue
        (copy / V1_DIR / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, copy / V1_DIR / rel)
        done.append({"what": "1.x rule file (both places)", "from": rel, "to": f"{V1_DIR}/{rel}", "moved": 1,
                     "missing": False})
    return done


def root_tooling(copy: Path) -> list[dict]:
    """The 2.0 tooling back at the root scripts/ (2.0.0-alpha.48): a 2.0-only file with git mv out of v1/, a file
    that serves both lines copied, so v1/scripts/ keeps it too."""
    done = []
    for rel, both in ROOT_TOOLING:
        moved = copy / V1_DIR / rel
        if not moved.is_file():
            done.append({"what": "2.0 tooling", "from": f"{V1_DIR}/{rel}", "to": rel, "moved": 0, "missing": True})
            continue
        (copy / rel).parent.mkdir(parents=True, exist_ok=True)
        if both:
            shutil.copy2(moved, copy / rel)
        else:
            _git(copy, "mv", f"{V1_DIR}/{rel}", rel)
        done.append({"what": "2.0 tooling" + (" (both lines)" if both else ""), "from": f"{V1_DIR}/{rel}", "to": rel,
                     "moved": 1, "missing": False})
    return done


def renamed_names(copy: Path) -> dict:
    """The swapped copy's names as its own engine reads them (2.0.0-alpha.48): the folders and the user paths."""
    code = ("import json; from crav1_2 import names as n; print(json.dumps({k: getattr(n, k) for k in ("
            "'PROJECT_DIR', 'USER_DIR', 'SKILL_PREFIX', 'PLUGIN_ID', 'CURSOR_PLUGIN', 'ENGINE_HOME', "
            "'INSTALL_RECORD', 'CODEX_COMMAND_PREFIX')}))")
    env = {key: value for key, value in os.environ.items() if not key.startswith("CRAV1_2_")}
    done = subprocess.run([sys.executable, "-c", code], cwd=copy, capture_output=True, text=True, check=False,
                          env={**env, "PYTHONPATH": str(copy), "PYTHONDONTWRITEBYTECODE": "1"},
                          stdin=subprocess.DEVNULL, timeout=60)
    if done.returncode != 0:
        raise Rehearsal(f"the swapped engine names do not load: {done.stderr.strip()[-300:]}")
    return json.loads(done.stdout)


def rename_text(copy: Path) -> list[str]:
    """The project folder, the prefix and the plugin id in the moved engine names, the plugin file, and the skill and
    agent text. Only in the copy: nothing real is renamed."""
    changed = []
    patches = {
        f"{names.ENGINE_PACKAGE}/names.py": (
            # The project folder (2.0.0-alpha.48, 1.3); the user-level folder, the engine home and the install
            # record follow it, and the Cursor plugin path follows the plugin id.
            (f'DEFAULT_PROJECT_DIR = "{names.DEFAULT_PROJECT_DIR}"', f'DEFAULT_PROJECT_DIR = "{names.NEW_PROJECT_DIR}"'),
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


def rebuild_baseline(copy: Path) -> str:
    """The token baseline rebuilt from the renamed skill text in the copy (2.0.0-alpha.48): the shorter prefix lowers
    every count, so the swap commit carries the rebuilt page. It only ever lowers or keeps a count."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("CRAV1_2_")}
    done = subprocess.run([sys.executable, "-m", f"{names.ENGINE_PACKAGE}.measure", "baseline", "write"], cwd=copy,
                          capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL, timeout=600,
                          env={**env, "PYTHONPATH": str(copy), "PYTHONDONTWRITEBYTECODE": "1"})
    if done.returncode != 0:
        raise Rehearsal(f"the token baseline was not rebuilt: {(done.stderr or done.stdout).strip()[-300:]}")
    return "docs/token-baseline.md"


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
        if rel.parts[0] in (".git", V1_DIR) or "__pycache__" in rel.parts:
            continue
        if names.SKILL_PREFIX in path.name:
            out.append(f"{rel.as_posix()} still carries {names.SKILL_PREFIX}")
        if path.is_dir() and path.name in skills and rel.parts[0] != "skills":
            out.append(f"{rel.as_posix()} has the name of the 2.0 skill skills/{path.name}")
    return sorted(out)


def scratch_modules(copy: Path, modules: list[str]) -> list[str]:
    """The modules the scratch check runs: the ones named, else every tests/test_*.py of the swapped copy."""
    return list(modules) or sorted(path.stem for path in (copy / "tests").glob("test_*.py"))


def commands(copy: Path, check: str, modules: list[str]) -> list[list[str]]:
    """The commands one check runs in the swapped copy (2.0.0-alpha.48): the scratch check one per module."""
    if check == "install":
        return [[sys.executable, "install.py", "install", "dry-run"]]
    if check == "lint":
        return [[sys.executable, f"{V1_DIR}/scripts/kit-lint.py", V1_DIR]]
    if check == "root-lint":
        return [[sys.executable, "scripts/kit-lint.py", "."]]
    if check == "gate":
        return [[sys.executable, "scripts/kit-lint.py", ".", GATE_FLAG]]
    return [[sys.executable, "tests/scratch_run.py", ".kit-scratch", "-q", module]
            for module in scratch_modules(copy, modules)]


def _scratch(copy: Path, env: dict, runs: list[list[str]]) -> dict:
    """Every module in its own process, SCRATCH_WORKERS at a time, all under the one SCRATCH_LIMIT."""
    import time  # noqa: PLC0415
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

    deadline = time.monotonic() + SCRATCH_LIMIT

    def one(command: list[str]) -> tuple[str, int, str]:
        left = deadline - time.monotonic()
        if left <= 0:
            return command[-1], -1, "not run: the time limit was reached"
        try:
            done = subprocess.run(command, cwd=copy, capture_output=True, text=True, env=env, check=False,
                                  stdin=subprocess.DEVNULL, timeout=left)
        except subprocess.TimeoutExpired:
            return command[-1], -1, "stopped: the time limit was reached"
        return command[-1], done.returncode, (done.stderr + "\n" + done.stdout).strip()

    with ThreadPoolExecutor(SCRATCH_WORKERS) as pool:
        results = list(pool.map(one, runs))
    failed = [name for name, code, _out in results if code != 0]
    tests = 0
    for _name, _code, out in results:
        found = [line for line in out.splitlines() if line.startswith("scratch run:")]
        if found and " tests, " in found[-1]:
            tests += int(found[-1].split(" tests, ")[0].rsplit(" ", 1)[-1])
    out = {"check": "scratch", "ok": not failed and bool(results), "code": 1 if failed else 0, "modules": len(results),
           "tests": tests, "failed": failed,
           "last": f"{len(results)} modules, {tests} tests, {len(failed)} failing module(s)"}
    if failed:
        out["tail"] = [f"{name}: " + " | ".join(text.splitlines()[-3:]) for name, _code, text in results
                       if name in failed][:40]
    return out


def gate_report(code: int, lines: list[str]) -> dict:
    """The gate check's row: counted when the lint printed its gate line; met only when it exited 0."""
    line = next((line for line in reversed(lines) if line.startswith("ledger gate:")), "")
    rows = 0 if " 0 not yet rows" in line else int(line.split(" not yet")[0].rsplit(" ", 1)[-1]) if line else None
    return {"ok": bool(line) and code in (0, 1), "met": bool(line) and code == 0, "rows": rows,
            "last": line or (lines[-1] if lines else "")}


def _check(copy: Path, home: Path, check: str, modules: list[str]) -> dict:
    env = {key: value for key, value in os.environ.items() if not key.startswith("CRAV1_2_")}
    env.update(HOME=str(home), PYTHONDONTWRITEBYTECODE="1")
    if check == "scratch":
        return _scratch(copy, env, commands(copy, check, modules))
    (command,) = commands(copy, check, modules)
    done = subprocess.run(command, cwd=copy, capture_output=True, text=True, env=env, check=False,
                          stdin=subprocess.DEVNULL, timeout=3600)
    # The summary line is on stdout (the scratch run prints the unittest lines on stderr first).
    lines = (done.stderr + "\n" + done.stdout).strip().splitlines()
    out = {"check": check, "ok": done.returncode == 0, "code": done.returncode, "last": lines[-1] if lines else ""}
    if check == "install":
        out["old_names"] = (names.COMMAND_PREFIX in done.stdout or f"/{names.SKILL_PREFIX}" in done.stdout)
        out["ok"] = out["ok"] and not out["old_names"]
    if check == "gate":
        out.update(gate_report(done.returncode, lines))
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
        report["renamed_names"] = renamed_names(copy)
        report["baseline"] = rebuild_baseline(copy)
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
        if row["check"] == "gate" and row["ok"]:
            lines.append(f"Check gate: {'met' if row['met'] else 'not met; 2.0.0 needs 0'} ({row['last']})")
            continue
        lines.append(f"Check {row['check']}: {'passed' if row['ok'] else 'failed'} ({row['last']})")
        lines += [f"  {line}" for line in row.get("tail", [])]
    if "rollback_clean" in report:
        lines.append(f"Rollback: {'clean' if report['rollback_clean'] else 'not clean'}")
    lines.append(f"Checkout unchanged: {'yes' if report['source_unchanged'] else 'NO'}")
    lines.append(f"Rehearsal: {'passed' if report['ok'] else 'not passed'}")
    return "\n".join(lines) + "\n"


def preview() -> dict:
    """The kit-side moves and the 2.0 tooling at the root, as the rehearsal runs them; nothing is copied."""
    moves = [{"what": what, "from": old, "to": new} for what, old, new in KIT_MOVES]
    tooling = [{"file": rel, "both_lines": both} for rel, both in ROOT_TOOLING]
    lines = ["Kit-side swap-over moves, in order. Nothing was copied or moved.", ""]
    lines += [f"- {row['what']}: {row['from']} -> {row['to']}" for row in moves]
    lines += ["", "2.0 tooling that stays at the root scripts/ (a file for both lines stays in v1/scripts/ too):"]
    lines += [f"- {row['file']}" + (" (both lines)" if row["both_lines"] else "") for row in tooling]
    lines += ["", "1.x rule files that stay at the root and are copied into v1/ too (kit 1.231.0):"]
    lines += [f"- {rel} -> {V1_DIR}/{rel}" for rel in V1_RULE_FILES]
    return {"moves": moves, "tooling": tooling, "rule_files": list(V1_RULE_FILES), "text": "\n".join(lines) + "\n"}


def main(argv: list[str]) -> int:
    words = list(argv)
    if words[:1] == ["preview"]:
        if words[1:] not in ([], ["json"]):
            print("Refused: preview takes only json.", file=sys.stderr)
            return 2
        shown = preview()
        print(json.dumps(shown, indent=2) if words[1:] else shown["text"], end="\n" if words[1:] else "")
        return 0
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
        print("Refused: words are preview, checks install,lint,root-lint,gate,scratch, modules <test_a,test_b>, keep and "
              "json.",
              file=sys.stderr)
        return 2
    report = rehearse(ROOT, checks, modules, keep)
    print(json.dumps(report, indent=2) if as_json else text(report), end="" if not as_json else "\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
