"""starter scan's inventory (2.0.0-alpha.18): groups and facts by script, no kind guesses.

Every fixture is built here in a temporary git repo with a commit; no file is committed to the kit.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import repos, starter_record
from crav1_2.paths import REPOS_JSON, STARTER_JSON, note_rel
from crav1_2.starter_scan import MAX_GROUPS, scan
from test_add_show import body_of, run

from support import temp_dir


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Repo(unittest.TestCase):
    FILES: dict[str, bytes] = {}

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        self.write(self.FILES)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "fixture")

    def write(self, files: dict[str, bytes]) -> None:
        for rel, data in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def groups(self, result: dict) -> dict:
        return {group["path"]: group for group in result["inventory"]}


class Groups(Repo):
    FILES = {
        "src/Sample.App/Sample.App.csproj": b'<Project Sdk="Microsoft.NET.Sdk">\n</Project>\n',
        "src/Sample.App/Program.cs": b"class Program {}\n",
        "src/Sample.App/Views/Main.axaml": b"<Window/>\n",
        "src/Sample.App/Views/Other.axaml": b"<Window/>\n",
        "tests/Sample.Tests/Recorded/output-01.txt": b"recorded output\n",
        "docs/app-architecture.md": b"# Architecture\nThe app reads the contract.\n",
        "sample.sln": b"\xef\xbb\xbfMicrosoft Visual Studio Solution File, Format Version 12.00\r\n",
        ".editorconfig": b"root = true\n",
        "README.md": b"# Sample\n",
        ".gitignore": b"private/\n",
    }

    def test_groups_cut_at_two_levels_and_root_files_are_one_group(self):
        result = body_of(run(self.root, "starter", "scan", "."))
        groups = self.groups(result)
        self.assertEqual(list(groups), ["./", "docs/", "src/Sample.App/", "tests/Sample.Tests/"])
        app = groups["src/Sample.App/"]
        self.assertEqual((app["files"], app["text"], app["binary"]), (4, 4, 0))
        self.assertEqual(app["ext"], {".axaml": 2, ".cs": 1, ".csproj": 1})
        self.assertEqual(app["bytes"], sum(len(data) for rel, data in self.FILES.items()
                                           if rel.startswith("src/Sample.App/")))
        root = groups["./"]
        self.assertEqual(root["files"], 4)
        self.assertEqual(root["ext"], {"(none)": 2, ".md": 1, ".sln": 1})
        self.assertIn("src/Sample.App/  4 files  ", result["text"])
        self.assertIn(".axaml 2, .cs 1, .csproj 1  all text", result["text"])
        self.assertEqual(result["load"], ["judge.md"])

    def test_tracked_files_are_plain_rows_with_no_kind_word(self):
        rows = {row["path"]: row for row in scan(self.root, ["."], full=True)["files"]}
        for rel in ("src/Sample.App/Sample.App.csproj", "sample.sln", "tests/Sample.Tests/Recorded/output-01.txt",
                    "docs/app-architecture.md", ".editorconfig"):
            row = rows[rel]
            self.assertEqual((row["origin"], row["committed"], row["text"], row["skip"]), ("tracked", True, True, None))
            self.assertNotIn("kind", row, rel)
            self.assertNotIn("format", row, rel)
            self.assertEqual(row["sha256"], hashlib.sha256(self.FILES[rel]).hexdigest())
        self.assertEqual(rows["sample.sln"]["encoding"], "utf-8-bom")
        printed = body_of(run(self.root, "starter", "scan", "."))
        for word in ("code", "config", "document", "fixture"):
            self.assertNotIn(f'"{word}"', str(printed["inventory"]))

    def test_untracked_and_ignored_files_are_not_in_the_inventory(self):
        self.write({"docs/draft.md": b"# Draft\n", "private/keep.md": b"# Kept out\n"})
        result = body_of(run(self.root, "starter", "scan", "."))
        self.assertEqual(self.groups(result)["docs/"]["files"], 1)
        self.assertNotIn("private/", self.groups(result))
        self.assertEqual(result["untracked"], ["docs/draft.md"])
        self.assertEqual(result["skipped"], [{"path": "private/", "skip": "git-ignored"}])
        self.assertIn("Untracked, never written: 1 file", result["text"])
        self.assertNotIn("docs/draft.md", [row["path"] for row in result["files"]])


class Split(Repo):
    FILES = {f"src/Big.App/Part{part}/File{number:03d}.cs": b"class A {}\n" for part in "ab" for number in range(110)}
    FILES.update({"src/Big.App/Root.cs": b"class R {}\n", "src/Small.App/One.cs": b"class O {}\n"})

    def test_a_group_over_200_files_splits_one_level_deeper(self):
        groups = self.groups(body_of(run(self.root, "starter", "scan", ".")))
        self.assertEqual(sorted(groups), ["src/Big.App/", "src/Big.App/Parta/", "src/Big.App/Partb/",
                                          "src/Small.App/"])
        self.assertEqual(groups["src/Big.App/"]["files"], 1)
        self.assertEqual(groups["src/Big.App/Parta/"]["files"], 110)


class Cap(Repo):
    FILES = {f"area{number:03d}/file.txt": f"{number}\n".encode() for number in range(MAX_GROUPS + 5)}

    def test_the_printed_inventory_caps_at_120_groups(self):
        result = body_of(run(self.root, "starter", "scan", "."))
        self.assertEqual(len(result["inventory"]), MAX_GROUPS + 5)
        lines = [line for line in result["text"].splitlines() if line.startswith("area")]
        self.assertEqual(len(lines), MAX_GROUPS)
        self.assertIn("... and 5 more groups (cited unless judged)", result["text"])


class Rerun(Repo):
    FILES = {"docs/a.md": b"# A\n", "docs/b.md": b"# B\n", "src/app.py": b"print('ok')\n"}

    def test_a_rerun_marks_new_changed_unchanged_and_carries_was(self):
        # The client repo record and the starter's record as an earlier yes left them (2.0.0-alpha.19): the
        # commit it read, the verdicts it was given, and the two files it stored, b.md under an older hash.
        commit = git(self.root, "rev-parse", "HEAD").strip()
        name = scan(self.root, ["."])["repos"][0]["entry"]["repo"]
        (self.root / REPOS_JSON).parent.mkdir(parents=True)
        (self.root / REPOS_JSON).write_bytes(repos.to_bytes([{"commit": commit, "location": ".", "repo": name}]))
        stored = [{"copy": note_rel("2026-12-11-docs", "a.md"), "path": "docs/a.md", "repo": name,
                   "sha256": hashlib.sha256(b"# A\n").hexdigest()},
                  {"copy": note_rel("2026-12-11-docs", "b.md"), "path": "docs/b.md", "repo": name, "sha256": "0" * 64}]
        verdicts = [{"path": "docs/a.md", "reason": "architecture notes", "repo": name, "verdict": "store"},
                    {"path": "docs/b.md", "reason": "architecture notes", "repo": name, "verdict": "store"},
                    {"path": "src/", "reason": "product source", "repo": name, "verdict": "cite"}]
        (self.root / STARTER_JSON).write_bytes(starter_record.to_bytes(
            {**starter_record.empty(), "stored": stored, "verdicts": verdicts}))
        self.write({"docs/c.md": b"# C\n", "src/app.py": b"print('changed')\n"})
        git(self.root, "add", "-A", "docs", "src")
        git(self.root, "commit", "-qm", "more")
        result = scan(self.root, ["docs", "src"], full=True)
        rows = {row["path"]: row for row in result["files"]}
        self.assertEqual(rows["docs/a.md"]["state"], "unchanged")
        self.assertEqual(rows["docs/b.md"]["state"], "changed")
        self.assertEqual(rows["docs/c.md"]["state"], "new")
        self.assertEqual(rows["src/app.py"]["state"], "changed")
        self.assertEqual(rows["docs/a.md"]["was"], {"verdict": "store", "reason": "architecture notes"})
        self.assertEqual(rows["src/app.py"]["was"], {"verdict": "cite", "reason": "product source"})
        self.assertNotIn("was", rows["docs/c.md"])
        docs = self.groups(result)["docs/"]
        self.assertEqual((docs["new"], docs["changed"], docs["unchanged"], docs["was"]), (1, 1, 1, {"store": 2}))
        self.assertIn("rerun.md", result["load"])
        self.assertIn("Since the last run: 1 new, 2 changed, 1 unchanged, 0 gone.", result["text"])
        self.assertIn("new 1, changed 1  was: store", result["text"])


class OutsideGit(unittest.TestCase):
    def test_the_walk_outside_git_still_skips_dependency_folders(self):
        plain = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(plain, ignore_errors=True))
        for rel in ("docs/a.md", "node_modules/lib/index.js", "bin/Debug/app.dll", "src/app.py"):
            (plain / rel).parent.mkdir(parents=True, exist_ok=True)
            (plain / rel).write_text("x\n", encoding="utf-8")
        result = scan(plain, ["."], full=True)
        self.assertEqual(sorted(row["path"] for row in result["files"]), ["docs/a.md", "src/app.py"])
        self.assertEqual({row["path"]: row["skip"] for row in result["skipped"]},
                         {"bin/": "generated output", "node_modules/": "dependencies"})
        self.assertEqual({row["origin"] for row in result["files"]}, {"walked"})


if __name__ == "__main__":
    unittest.main()
