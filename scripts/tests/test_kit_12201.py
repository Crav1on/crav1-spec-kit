"""1.220.1: git path lists go in batches, so a kit commit with many files stays
under the Windows command line limit of 32,767 characters (WinError 206).

Synthetic fixtures only (contoso, feature/some-feature, partner A, person A).
No host is called, and git repos are temporary.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
UPDATE_KIT = SK / "crav1-update-kit/scripts/update_kit.py"
WINDOWS_LIMIT = 32767
SKILL_DIR = ".cursor/skills/crav1/crav1-some-skill"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


UK = load(UPDATE_KIT, "crav1_update_kit_12201")
REAL_RUN = subprocess.run


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return REAL_RUN(["git", "-C", str(root), *args], capture_output=True, text=True, check=True)


def note_name(i: int) -> str:
    return f"references/contoso-feature-some-feature-partner-a-person-a-note-{i:04d}.md"


class WindowsLimit:
    """Stand-in for subprocess.run that fails like CreateProcess on Windows.

    A command line over 32,767 characters raises FileNotFoundError with
    WinError 206. Every command line length is recorded.
    """

    def __init__(self):
        self.lengths: list[int] = []
        self.git_calls: list[list[str]] = []

    def __call__(self, cmd, *args, **kwargs):
        line = subprocess.list2cmdline([str(part) for part in cmd])
        self.lengths.append(len(line))
        if cmd and cmd[0] == "git":
            self.git_calls.append([str(part) for part in cmd])
        if len(line) > WINDOWS_LIMIT:
            err = FileNotFoundError(2, "The filename or extension is too long")
            err.winerror = 206
            raise err
        return REAL_RUN(cmd, *args, **kwargs)


class KitRepo:
    """A project with the kit installed and a new release with many files."""

    def __init__(self, base: Path, normal: int, ignored: int):
        self.root, self.old, self.new = base / "repo", base / "old", base / "new"
        self.normal = [f"{SKILL_DIR}/{note_name(i)}" for i in range(normal)]
        self.ignored = [f"{SKILL_DIR}/hidden/{note_name(i)}" for i in range(ignored)]
        for tree in (self.old, self.new):
            (tree / SKILL_DIR).mkdir(parents=True)
            (tree / SKILL_DIR / "SKILL.md").write_text("old\n" if tree == self.old else "new\n", encoding="utf-8")
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        for key, value in (("user.email", "person-a@example.com"), ("user.name", "person A"),
                           ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            git(self.root, "config", key, value)
        (self.root / SKILL_DIR).mkdir(parents=True)
        (self.root / SKILL_DIR / "SKILL.md").write_text("old\n", encoding="utf-8")
        (self.root / ".crav1").mkdir()
        (self.root / ".crav1/.gitignore").write_text("*\n", encoding="utf-8")
        (self.root / ".gitignore").write_text(f"{SKILL_DIR}/hidden/\n", encoding="utf-8")
        (self.root / "app.txt").write_text("contoso app\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "start")
        # The apply step: every new release file is written into the project.
        kit_json = UK.kit_json_bytes(["cursor"])
        (self.new / UK.KIT_JSON).parent.mkdir(parents=True, exist_ok=True)
        (self.new / UK.KIT_JSON).write_bytes(kit_json)
        (self.root / UK.KIT_JSON).write_bytes(kit_json)
        for rel in [*self.normal, *self.ignored]:
            for tree in (self.new, self.root):
                path = tree / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"{rel}\n", encoding="utf-8")
        (self.root / SKILL_DIR / "SKILL.md").write_text("new\n", encoding="utf-8")
        (self.root / "app.txt").write_text("contoso app, edited by person A\n", encoding="utf-8")

    def committed(self) -> list[str]:
        out = git(self.root, "show", "--name-only", "--format=", "HEAD").stdout
        return [line for line in out.splitlines() if line]

    def head_count(self) -> int:
        return int(git(self.root, "rev-list", "--count", "HEAD").stdout.strip())


class PathBatches(unittest.TestCase):
    def test_caps_on_paths_and_characters(self):
        paths = [f"p{i:03d}" for i in range(200)]
        batches = UK.path_batches(paths)
        self.assertEqual([len(b) for b in batches], [80, 80, 40])
        self.assertEqual([p for b in batches for p in b], paths)
        long_paths = ["x" * 997 for _ in range(20)]
        batches = UK.path_batches(long_paths)
        self.assertTrue(all(sum(len(p) + 3 for p in b) <= UK.GIT_BATCH_CHARS for b in batches))
        self.assertEqual(sum(len(b) for b in batches), 20)

    def test_a_path_over_the_cap_is_a_batch_of_one(self):
        batches = UK.path_batches(["a", "y" * 7000, "b"])
        self.assertEqual(batches, [["a"], ["y" * 7000], ["b"]])

    def test_no_paths_runs_nothing(self):
        self.assertEqual(UK.path_batches([]), [])
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(UK, "git") as fake:
            result = UK.git_paths(Path(tmp), ["add"], [])
        fake.assert_not_called()
        self.assertEqual(result.returncode, 0)

    def test_stops_at_the_first_failed_batch(self):
        calls = []

        def fake(root, *args, check=True):
            calls.append(args)
            code = 128 if len(calls) == 2 else 0
            return subprocess.CompletedProcess(["git", *args], code, f"out{len(calls)}\n", f"err{len(calls)}\n")

        with mock.patch.object(UK, "git", fake):
            result = UK.git_paths(Path("."), ["add"], [f"p{i}" for i in range(300)])
        self.assertEqual(len(calls), 2)
        self.assertEqual(result.returncode, 128)
        self.assertEqual(result.stdout, "out1\nout2\n")

    def test_check_ignore_reads_every_batch(self):
        def fake(root, *args, check=True):
            paths = list(args[args.index("--") + 1:])
            hits = [p for p in paths if p.endswith("7")]
            return subprocess.CompletedProcess(["git", *args], 0 if hits else 1, "".join(h + "\n" for h in hits), "")

        with mock.patch.object(UK, "git", fake):
            found = UK._ignored(Path("."), [f"p{i}" for i in range(400)])
        self.assertEqual(found, {f"p{i}" for i in range(400) if str(i).endswith("7")})


class CommitManyFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = KitRepo(Path(self.tmp.name), normal=450, ignored=150)

    def tearDown(self):
        self.tmp.cleanup()

    def test_several_hundred_paths_in_one_commit(self):
        done = UK.commit_kit(self.repo.root, "1.220.0", "1.220.1", True,
                             old_root=self.repo.old, new_root=self.repo.new)
        self.assertEqual(done["message"], "Update CRAV1 kit v1.220.0 to v1.220.1")
        committed = set(self.repo.committed())
        expected = {*self.repo.normal, *self.repo.ignored, f"{SKILL_DIR}/SKILL.md", UK.KIT_JSON}
        self.assertEqual(committed, expected)
        self.assertGreater(len(committed), 600)
        self.assertEqual(done["left_uncommitted"], ["app.txt"])
        self.assertEqual(self.repo.head_count(), 2)

    def test_windows_limit_is_never_reached(self):
        joined = sum(len(path) + 1 for path in [*self.repo.normal, *self.repo.ignored])
        self.assertGreater(joined, WINDOWS_LIMIT, "the fixture must be over the limit unbatched")
        fake = WindowsLimit()
        with mock.patch.object(UK.subprocess, "run", fake):
            done = UK.commit_kit(self.repo.root, "1.220.0", "1.220.1", True,
                                 old_root=self.repo.old, new_root=self.repo.new)
        self.assertLess(max(fake.lengths), WINDOWS_LIMIT)
        self.assertEqual(len(self.repo.committed()), len(done["committed"]))
        self.assertEqual(len(done["committed"]), 602)
        adds = [call for call in fake.git_calls if call[1:2] == ["add"]]
        self.assertGreater(len(adds), 2, "the add went in more than one batch")
        for call in fake.git_calls:
            paths = call[call.index("--") + 1:] if "--" in call else []
            self.assertLessEqual(len(paths), UK.GIT_BATCH_PATHS)

    def test_the_fake_limit_does_fail_without_batches(self):
        fake = WindowsLimit()
        with mock.patch.object(UK.subprocess, "run", fake), \
                mock.patch.object(UK, "path_batches", lambda paths, *a, **k: [list(paths)] if paths else []):
            with self.assertRaises(UK.Refuse) as caught:
                UK.commit_kit(self.repo.root, "1.220.0", "1.220.1", True,
                              old_root=self.repo.old, new_root=self.repo.new)
        self.assertGreater(max(fake.lengths), WINDOWS_LIMIT)
        self.assertEqual(self.repo.head_count(), 1)
        self.assertIn("The filename or extension is too long", caught.exception.message)


class FailedCommitRefusesPlainly(unittest.TestCase):
    """Item C: a failed commit says nothing was committed and the files are written."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = KitRepo(Path(self.tmp.name), normal=120, ignored=30)
        # person A staged a kit file before the run; a failure leaves it staged.
        git(self.repo.root, "add", "--", self.repo.normal[0])

    def tearDown(self):
        self.tmp.cleanup()

    def staged(self) -> set[str]:
        return set(git(self.repo.root, "diff", "--cached", "--name-only").stdout.split())

    def check_refusal(self, message: str):
        self.assertTrue(message.startswith("Refused: the kit commit failed: "), message)
        self.assertIn("Nothing was committed.", message)
        self.assertIn("The updated kit files are written and left uncommitted.", message)
        self.assertNotIn("git add", message)
        self.assertNotIn("--force", message)
        self.assertEqual(self.repo.head_count(), 1)
        self.assertEqual(self.staged(), {self.repo.normal[0]})
        for rel in (self.repo.normal[-1], self.repo.ignored[-1], UK.KIT_JSON):
            self.assertTrue((self.repo.root / rel).is_file(), rel)

    def commit(self):
        with self.assertRaises(UK.Refuse) as caught:
            UK.commit_kit(self.repo.root, "1.220.0", "1.220.1", True,
                          old_root=self.repo.old, new_root=self.repo.new)
        return caught.exception.message

    def test_windows_error_206_on_the_commit(self):
        def fail_on_commit(cmd, *args, **kwargs):
            if list(cmd[:2]) == ["git", "commit"]:
                err = FileNotFoundError(2, "The filename or extension is too long")
                err.winerror = 206
                raise err
            return REAL_RUN(cmd, *args, **kwargs)

        with mock.patch.object(UK.subprocess, "run", fail_on_commit):
            message = self.commit()
        self.check_refusal(message)
        self.assertIn("The filename or extension is too long", message)

    def test_a_hook_that_rejects_the_commit(self):
        hook = self.repo.root / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\necho 'contoso hook: commit blocked' >&2\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        message = self.commit()
        self.check_refusal(message)
        self.assertIn("contoso hook: commit blocked", message)

    def test_a_failed_add_batch(self):
        real = UK.git_paths

        def fail_forced(root, args, paths, **kwargs):
            if args == ["add", "-f"]:
                return subprocess.CompletedProcess(["git", *args, "--"], 128, "", "fatal: partner A lock\n")
            return real(root, args, paths, **kwargs)

        with mock.patch.object(UK, "git_paths", fail_forced):
            message = self.commit()
        self.check_refusal(message)
        self.assertIn("fatal: partner A lock", message)

    def test_overlay_states_the_same_refusal(self):
        overlay = (SK / "crav1-update-kit/references/overlay.md").read_text(encoding="utf-8")
        self.assertIn("Refused: the kit commit failed: <reason>. Nothing was committed. "
                      "The updated kit files are written and left uncommitted.", overlay)
        self.assertIn("Do not stage the kit folders yourself with `git add`", overlay)
        self.assertNotRegex(overlay, r"(?i)\brun `?git add\b")
        skill = (SK / "crav1-update-kit/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("1.220.1", skill, "the new text lives in the branch reference")


class KitMergeBatches(unittest.TestCase):
    """Item B: finalize-commit's kit_merge.py stages and removes in the same batches."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        for key, value in (("user.email", "person-a@example.com"), ("user.name", "person A"),
                           ("commit.gpgsign", "false")):
            git(self.root, "config", key, value)
        self.gone = [f"{SKILL_DIR}/old/{note_name(i)}" for i in range(250)]
        self.added = [f"{SKILL_DIR}/{note_name(i)}" for i in range(350)]
        for rel in self.gone:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("old\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "start")
        for rel in self.added:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("new\n", encoding="utf-8")
        self.km = load(SK / "crav1-finalize-commit/scripts/kit_merge.py", "crav1_kit_merge_12201")

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_rm_stay_under_the_windows_limit(self):
        self.assertGreater(sum(len(p) + 1 for p in self.added), WINDOWS_LIMIT)
        fake = WindowsLimit()
        with mock.patch.object(self.km.subprocess, "run", fake):
            added = self.km.git_paths(self.root, ["add"], self.added, UK)
            removed = self.km.git_paths(self.root, ["rm", "-f", "--ignore-unmatch"], self.gone, UK)
        self.assertEqual((added.returncode, removed.returncode), (0, 0))
        self.assertLess(max(fake.lengths), WINDOWS_LIMIT)
        self.assertGreaterEqual(len(fake.git_calls), 5 + 4)
        cached = git(self.root, "diff", "--cached", "--name-status").stdout.splitlines()
        self.assertEqual(sum(line.startswith("A\t") for line in cached), 350)
        self.assertEqual(sum(line.startswith("D\t") for line in cached), 250)

    def test_a_failed_batch_is_returned(self):
        result = self.km.git_paths(self.root, ["add"], [*self.added[:100], "../outside-the-repo.md"], UK)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr.strip())


class NoUnboundedPathList(unittest.TestCase):
    """Item B: no kit script hands git a whole path list in one call."""

    # Fixed, short lists: a handful of folder names, never a file list.
    BOUNDED = {
        ("update_kit.py", "*specs"),
        ("sweep_progress.py", "*KIT_WRITE_DIRS"),
        ("walk_progress.py", "*paths"),  # _porcelain: "." or docs/notes and docs/sources
        # The batch helpers: one batch from path_batches per call.
        ("update_kit.py", "*batch"),
        ("kit_merge.py", "*batch"),
    }

    def test_star_lists_after_double_dash(self):
        import re

        pattern = re.compile(r"""["']--["']\s*,\s*(\*[A-Za-z_]+)""")
        found = set()
        for script in sorted(SK.glob("*/scripts/*.py")):
            for star in pattern.findall(script.read_text(encoding="utf-8")):
                found.add((script.name, star))
        self.assertEqual(found - self.BOUNDED, set(), "batch these with update_kit.path_batches")


if __name__ == "__main__":
    unittest.main()
