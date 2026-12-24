"""swap-over (2.0.0-alpha.46): the project side of the 2.0.0 swap-over, rehearsed on scratch copies only.

Two scratch repos: a 2.0 repo with a spec and its generated views, and a repo that still has 1.x files (the
move-from-1x fixture). The dry run writes nothing; apply makes one commit; rollback reverts it and pins the release
before it, and the tree is back byte for byte. Synthetic names only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, swap_over
from crav1_2.version import ENGINE
from ship_support import commit_all, git, new_repo, write
from support import V2, make_2_0_spec, remove, temp_dir

import test_move_from_1x as one_x

SPEC = "# Feed intake\n\n## Problem\n\nThe partner feed arrives late.\n"


def run(repo: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    base = {key: value for key, value in os.environ.items() if key != names.SWAP_OVER_OVERRIDE}
    base["PYTHONPATH"] = str(V2)
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=repo, text=True,
                          capture_output=True, env={**base, **(env or {})}, timeout=300)


def files(root: Path) -> dict[str, bytes]:
    """Every file under root outside .git, with its bytes (ignored files included)."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(root).parts}


def make_2_0(root: Path) -> None:
    new_repo(root)
    assert run(root, "init").returncode == 0
    make_2_0_spec(root, "feed-intake", SPEC)
    done = run(root, "view")
    assert done.returncode == 0, done.stderr
    commit_all(root, "2.0 state")


def make_1x(root: Path) -> None:
    new_repo(root)
    git(root, "config", "user.name", "person A")
    assert run(root, "init").returncode == 0
    write(root, one_x.ONE_X)
    commit_all(root, "1.x state")


def mark_scratch(root: Path) -> None:
    git_dir = Path(git(root, "rev-parse", "--absolute-git-dir").strip())
    (git_dir / names.SWAP_OVER_SCRATCH).write_text("rehearsal\n", encoding="utf-8")


@unittest.skipUnless(shutil.which("git"), "the swap-over commits through git")
class SwapOver(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))

    def repo(self, kind: str) -> Path:
        root = self.root / kind
        (make_2_0 if kind == "two" else make_1x)(root)
        mark_scratch(root)
        return root

    def word(self, root: Path, *words: str) -> dict:
        done = run(root, "swap-over", *words)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_dry_run_writes_nothing(self):
        for kind in ("two", "one-x"):
            with self.subTest(kind=kind):
                root = self.repo(kind)
                before, head = files(root), git(root, "rev-parse", "HEAD")
                body = self.word(root, "dry-run")
                self.assertFalse(body["wrote"])
                self.assertEqual(body["blockers"], [])
                self.assertEqual(body["moves_from_1x"], kind == "one-x")
                self.assertIn(f"R100\t{names.PROJECT_DIR}/events.jsonl\t.crav1/events.jsonl"
                              if kind == "two" else f"{names.PROJECT_DIR}/engine.json\t.crav1/engine.json",
                              body["name_status"])
                self.assertTrue(body["ending"].startswith("Run next:"))
                self.assertIn("swap-over apply yes", body["ending"])
                # apply without yes is the same preview; both write nothing, git included.
                self.assertFalse(self.word(root, "apply")["wrote"])
                self.assertEqual(files(root), before)
                self.assertEqual(git(root, "rev-parse", "HEAD"), head)
                self.assertEqual(git(root, "status", "--porcelain"), "")
        # Kit beside the project: the same dry run with repo <path> last.
        beside = self.word(self.root, "dry-run", "repo", str(self.root / "two"))
        self.assertEqual(beside["blockers"], [])

    def test_apply_one_commit_on_2_0_repo(self):
        root = self.repo("two")
        head = git(root, "rev-parse", "HEAD").strip()
        body = self.word(root, "apply", "yes")
        self.assertTrue(body["wrote"])
        self.assertFalse(body["moved_from_1x"])
        self.assertEqual(git(root, "rev-list", "--count", f"{head}..HEAD").strip(), "1")
        self.assertEqual(git(root, "log", "-1", "--format=%s"), "Swap the kit folder over to its 2.0 name\n")
        self.assertEqual(git(root, "status", "--porcelain"), "")
        self.assertFalse((root / names.PROJECT_DIR).exists())
        stamp = json.loads((root / ".crav1" / "engine.json").read_text(encoding="utf-8"))
        self.assertEqual(stamp["engine"], ENGINE)
        # Every line that named the folder names the new one; the event log is moved, never rewritten.
        for rel, data in files(root).items():
            self.assertNotIn((names.PROJECT_DIR + "/").encode("utf-8"), data, rel)
        view = (root / names.SPECS_DIR / "feed-intake" / "status.md").read_text(encoding="utf-8")
        self.assertTrue(view.startswith("<!-- generated from .crav1/events.jsonl"))
        self.assertIn(f"{names.SPECS_DIR}/feed-intake/status.md", body["lines"])
        self.assertIn("R100\t" + names.PROJECT_DIR + "/events.jsonl\t.crav1/events.jsonl",
                      git(root, "show", "--name-status", "-M", "--format=", "HEAD"))
        self.assertEqual(body["lint"], [])
        self.assertTrue(body["ending"].startswith("Run next:"))

    def test_apply_runs_move_from_1x_when_1x_files_remain(self):
        root = self.repo("one-x")
        head = git(root, "rev-parse", "HEAD").strip()
        body = self.word(root, "apply", "yes")
        self.assertTrue(body["moved_from_1x"])
        # One commit holds the move and the swap: no import commit and no record commit of the move's own.
        self.assertEqual(git(root, "rev-list", "--count", f"{head}..HEAD").strip(), "1")
        self.assertEqual(git(root, "status", "--porcelain"), "")
        changed = git(root, "show", "--name-status", "--no-renames", "--format=", "HEAD")
        self.assertIn(f"D\t{names.LEGACY_1X_SPECS}/{one_x.SLUG}/spec.md", changed)
        self.assertIn(f"A\t{names.SPECS_DIR}/{one_x.SLUG}/spec.md", changed)
        self.assertIn(f"D\t{names.LEGACY_1X_KIT}", changed)
        # The 1.x folder shares the new name: its .gitignore gives way to the 2.0 one at the same path.
        self.assertIn(f"M\t{names.LEGACY_1X_DIR}/.gitignore", changed)
        self.assertIn(f"D\t{names.LEGACY_1X_DIR}/todos.md", changed)
        self.assertIn("A\t.crav1/events.jsonl", changed)
        # No 1.x file that 2.0 reads is left, and the new folder is the 2.0 one.
        for rel in (names.LEGACY_1X_SPECS, names.LEGACY_1X_NOTES, names.LEGACY_1X_KIT, names.LEGACY_1X_CHAIN):
            self.assertFalse((root / rel).exists(), rel)
        self.assertTrue((root / ".crav1" / "engine.json").is_file())
        events = [json.loads(line) for line in (root / ".crav1" / "events.jsonl").read_text(encoding="utf-8")
                  .splitlines() if line.strip()]
        self.assertIn("slice.created", {event["type"] for event in events})
        self.assertNotIn("commit.created", {event["type"] for event in events})
        self.assertTrue(all(event.get("for") for event in events))

    def test_rollback_restores_tree_byte_for_byte(self):
        for kind in ("two", "one-x"):
            with self.subTest(kind=kind):
                root = self.repo(kind)
                before, tree = files(root), git(root, "rev-parse", "HEAD^{tree}")
                applied = self.word(root, "apply", "yes")
                self.assertFalse(self.word(root, "rollback")["wrote"])
                body = self.word(root, "rollback", "yes")
                self.assertEqual(body["reverted"], applied["commit"])
                self.assertEqual(body["pinned"], ENGINE)
                # History is kept: the swap commit and its revert are both there.
                self.assertEqual(git(root, "log", "-1", "--format=%s").strip(),
                                 'Revert "Swap the kit folder over to its 2.0 name"')
                self.assertEqual(git(root, "rev-parse", "HEAD^{tree}"), tree)
                after = files(root)
                settings = f"{names.PROJECT_DIR}/settings.json"
                pinned = json.loads(after.pop(settings))
                self.assertEqual(pinned.pop("version_pin"), ENGINE)
                was = json.loads(before.pop(settings)) if settings in before else {}
                self.assertEqual({key: value for key, value in pinned.items() if value != []},
                                 {key: value for key, value in was.items() if value != []})
                self.assertEqual(after, before)
                # The pin is the one change left, uncommitted, as update writes it.
                self.assertEqual([line[3:] for line in git(root, "status", "--porcelain").splitlines()],
                                 [settings])
                refused = run(root, "swap-over", "rollback", "yes")
                self.assertEqual(refused.returncode, 2)
                self.assertIn("no swap-over to roll back", refused.stderr)
                self.assertEqual(body["ending"], swap_over.rollback_ending(ENGINE))

    def test_rollback_ending_says_commit_the_pin(self):
        # 2.0.0-alpha.49 (3.11): the pin is written, not committed; the ending says to commit it for everyone.
        ending = swap_over.rollback_ending("2.0.0-alpha.48")
        self.assertTrue(ending.startswith(f"Run next: commit `version_pin` in `{names.PROJECT_DIR}/settings.json` "
                                          "so the pin holds for everyone."), ending)
        self.assertEqual(ending.count("Run next:"), 1)
        self.assertEqual(swap_over.rollback_ending(None),
                         "Run next: nothing. The scratch copy is back as it was before the swap-over.\n")
        readme = (V2 / "README.md").read_text(encoding="utf-8")
        line = next(line for line in readme.splitlines() if line.startswith("- To roll back, run `swap-over rollback"))
        self.assertIn("Commit `version_pin` in `settings.json` so the pin holds for everyone.", line)

    def test_apply_refused_outside_scratch(self):
        root = self.root / "real"
        make_2_0(root)
        before, head = files(root), git(root, "rev-parse", "HEAD")
        body = self.word(root, "dry-run")
        self.assertFalse(body["scratch"])
        self.assertIn("apply refuses here", body["text"])
        self.assertIn("2.0.0 runs the swap-over", body["ending"])
        for words in (("apply", "yes"), ("rollback", "yes")):
            refused = run(root, "swap-over", *words)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("only on a scratch copy", refused.stderr)
        self.assertEqual(files(root), before)
        self.assertEqual(git(root, "rev-parse", "HEAD"), head)
        stray = run(root, "swap-over", "now")
        self.assertEqual(stray.returncode, 2)
        self.assertIn("swap-over takes dry-run, apply [yes] or rollback [yes]", stray.stderr)
        # A dirty tree is a blocker even on a scratch copy.
        mark_scratch(root)
        (root / "loose.txt").write_text("loose\n", encoding="utf-8")
        self.assertTrue(self.word(root, "dry-run")["blockers"])
        self.assertEqual(run(root, "swap-over", "apply", "yes").returncode, 2)


@unittest.skipUnless(shutil.which("git"), "the swap-over commits through git")
class OneXFolders(unittest.TestCase):
    """2.0.0-alpha.48 (1.3): a .crav1/ folder or a crav1 plugin is 1.x by what it holds, never by its name."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))

    def repo(self) -> Path:
        root = self.root / "one-x"
        make_1x(root)
        mark_scratch(root)
        return root

    def test_one_x_detected_by_contents_not_name(self):
        from crav1_2.swap_over import one_x_folder  # noqa: PLC0415

        cases = {
            "kit-only": {"kit.json": "{}"},
            "todos-and-ignore": {"todos.md": "# Team todos\n", ".gitignore": "flags.local.json\n"},
            "two-o": {"engine.json": "{}", "events.jsonl": ""},
            "mixed": {"kit.json": "{}", "events.jsonl": ""},
            "ignore-only": {".gitignore": "x\n"},
            "stray": {"kit.json": "{}", "notes.txt": "x\n"},
        }
        for name, held in cases.items():
            # Every case sits in a folder named like the 1.x folder: the name decides nothing.
            folder = self.root / name / names.LEGACY_1X_DIR
            folder.mkdir(parents=True)
            for rel, text in held.items():
                (folder / rel).write_text(text, encoding="utf-8")
        found = {name: one_x_folder(self.root / name / names.LEGACY_1X_DIR) for name in cases}
        self.assertEqual(found, {"kit-only": True, "todos-and-ignore": True, "two-o": False, "mixed": False,
                                 "ignore-only": False, "stray": False})
        # A folder with another name and 1.x contents is 1.x too; a missing one is not.
        other = self.root / "elsewhere"
        other.mkdir()
        (other / "chain.json").write_text("{}", encoding="utf-8")
        self.assertTrue(one_x_folder(other))
        self.assertFalse(one_x_folder(self.root / "missing"))

    def test_2_0_crav1_not_treated_as_1x(self):
        root = self.root / "two"
        make_2_0(root)
        mark_scratch(root)
        # A .crav1/ that holds 2.0 files (an engine stamp and a log) is a 2.0 folder, never parked or cleared.
        write(root, {f"{names.LEGACY_1X_DIR}/engine.json": "{}\n", f"{names.LEGACY_1X_DIR}/events.jsonl": "",
                     f"{names.LEGACY_1X_DIR}/kit.json": "{}\n"})
        commit_all(root, "a 2.0 folder under the 2.0.0 name")
        before, head = files(root), git(root, "rev-parse", "HEAD")
        body = json.loads(run(root, "swap-over", "dry-run").stdout)
        self.assertTrue(any("is not a 1.x folder" in why for why in body["blockers"]), body["blockers"])
        self.assertFalse(body["moves_from_1x"])
        refused = run(root, "swap-over", "apply", "yes")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("is not a 1.x folder", refused.stderr)
        self.assertEqual((files(root), git(root, "rev-parse", "HEAD")), (before, head))
        self.assertFalse((root / names.LEGACY_1X_PARKED).exists())

    def test_one_x_parked_as_crav1x_then_extracted(self):
        from crav1_2 import settings, swap_over  # noqa: PLC0415

        root = self.repo()
        body = json.loads(run(root, "swap-over", "dry-run").stdout)
        self.assertTrue(body["steps"][0].startswith(f"Park the 1.x {names.LEGACY_1X_DIR}/ folder"), body["steps"])
        self.assertIn(f"reading the parked {names.LEGACY_1X_PARKED}/", body["steps"][1])
        done = swap_over._steps(root)
        # The move read the parked folder: its settings files are the ones it removed, and the chain arrived.
        removed = done["moved"]["removed"]
        self.assertIn(names.PARKED_KIT, removed)
        self.assertIn(names.PARKED_CHAIN, removed)
        self.assertNotIn(names.LEGACY_1X_KIT, removed)
        self.assertFalse((root / names.LEGACY_1X_PARKED).exists())
        moved_settings = json.loads((root / names.NEW_PROJECT_DIR / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(moved_settings.get("chain"), {"method": "merge"})
        self.assertTrue(settings is not None)
        staged = git(root, "diff", "--cached", "--name-status", "--no-renames")
        self.assertNotIn(names.LEGACY_1X_PARKED + "/", staged)
        self.assertIn(f"D\t{names.LEGACY_1X_KIT}", staged)

    def test_crav1x_removed_in_cutover_commit(self):
        root = self.repo()
        head = git(root, "rev-parse", "HEAD").strip()
        body = json.loads(run(root, "swap-over", "apply", "yes").stdout)
        self.assertTrue(body["moved_from_1x"])
        self.assertEqual(git(root, "rev-list", "--count", f"{head}..HEAD").strip(), "1")
        self.assertFalse((root / names.LEGACY_1X_PARKED).exists())
        changed = git(root, "show", "--name-status", "--no-renames", "--format=", "HEAD")
        self.assertNotIn(names.LEGACY_1X_PARKED + "/", changed)
        self.assertIn(f"D\t{names.LEGACY_1X_KIT}", changed)
        self.assertIn(f"D\t{names.LEGACY_1X_DIR}/todos.md", changed)
        self.assertEqual(git(root, "status", "--porcelain"), "")

    def test_failed_extraction_keeps_crav1x_and_commits_nothing(self):
        root = self.repo()
        write(root, {names.LEGACY_1X_CHAIN: "{not json\n"})
        commit_all(root, "a broken 1.x chain file")
        before, head = files(root), git(root, "rev-parse", "HEAD")
        refused = run(root, "swap-over", "apply", "yes")
        self.assertEqual(refused.returncode, 2)
        self.assertIn(f"parked as {names.LEGACY_1X_PARKED}/", refused.stderr)
        self.assertIn("Nothing was committed", refused.stderr)
        self.assertEqual(git(root, "rev-parse", "HEAD"), head)
        self.assertTrue((root / names.LEGACY_1X_PARKED / "kit.json").is_file())
        self.assertFalse((root / names.LEGACY_1X_DIR).exists())
        # Rollback puts the 1.x folder back byte for byte, and nothing else changed.
        back = json.loads(run(root, "swap-over", "rollback", "yes").stdout)
        self.assertIsNone(back["reverted"])
        self.assertEqual(files(root), before)
        self.assertEqual(git(root, "rev-parse", "HEAD"), head)
        self.assertEqual(git(root, "status", "--porcelain"), "")

    def test_plugin_named_crav1_with_2_0_record_is_not_1x(self):
        from unittest import mock  # noqa: PLC0415

        import install  # noqa: PLC0415  the installer beside the engine package

        home = self.root / "home"
        plugin = home / ".cursor" / "plugins" / "local" / names.NEW_PLUGIN_ID
        manifest = plugin / ".cursor-plugin" / "plugin.json"
        manifest.parent.mkdir(parents=True)
        record = home / names.INSTALL_RECORD
        record.parent.mkdir(parents=True)
        rel = f".cursor/plugins/local/{names.NEW_PLUGIN_ID}/.cursor-plugin/plugin.json"
        # A 1.* version is 1.x, a 2.* version is 2.0, and with no readable version the record decides.
        for version, recorded, one_x in ((None, True, False), (None, False, True), ("2.0.0", False, False),
                                         ("2.0.0", True, False), ("1.230.0", True, True)):
            body = {"name": names.NEW_PLUGIN_ID, **({"version": version} if version else {})}
            manifest.write_text(json.dumps(body), encoding="utf-8")
            record.write_text(json.dumps({"files": {rel: "0" * 64} if recorded else {}}), encoding="utf-8")
            self.assertEqual(bool(install.one_x_installs(home)), one_x, (version, recorded))
        # The user-level cutover step on a scratch home: once the 2.0 plugin folder takes the name, a confirmed
        # 1.x plugin there is parked as crav1x. While today's plugin id differs, the real step changes nothing.
        if names.PLUGIN_ID != names.NEW_PLUGIN_ID:
            self.assertEqual(install.park_one_x_plugin(home, False), [])
        final = f".cursor/plugins/local/{names.NEW_PLUGIN_ID}"
        with mock.patch.object(install.names, "CURSOR_PLUGIN", final):
            self.assertEqual(install.park_one_x_plugin(home, True), [{"from": final, "to": final[:-len(
                names.NEW_PLUGIN_ID)] + names.LEGACY_1X_USER_PARKED}])
            self.assertTrue(plugin.is_dir())
            install.park_one_x_plugin(home, False)
        self.assertFalse(plugin.exists())
        self.assertTrue((plugin.with_name(names.LEGACY_1X_USER_PARKED) / ".cursor-plugin" / "plugin.json").is_file())


if __name__ == "__main__":
    unittest.main()
