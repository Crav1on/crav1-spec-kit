"""update-kit, the vendors and the flags (2.0.0-alpha.43, C143 to C146).

A scratch home directory and a local kit source: the release tag is fetched from a bare repo on disk (the replay of
the tag fetch), so no network is used and no real home is touched. Synthetic names only.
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
from crav1_2 import names, update, words
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.repo import append_events, init_repo
from crav1_2.ship_git import event
from crav1_2.version import ENGINE
from ship_support import git, new_repo
from support import KIT_V2, SWAPPED, V2, make_2_0_spec, remove, temp_dir

SLUG = "feed-intake"


def engine(cwd: Path, home: Path, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(V2), "HOME": str(home)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=cwd, env=env, text=True,
                          capture_output=True, timeout=600)


def files_under(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()
            and ".git" not in path.relative_to(root).parts}


@unittest.skipUnless(shutil.which("git"), "the tag fetch goes through git")
class UpdateKit(unittest.TestCase):
    def setUp(self):
        self.tmp = temp_dir()
        self.addCleanup(lambda: remove(self.tmp))
        self.home = self.tmp / "home"
        self.home.mkdir()
        # The kit source: a checkout of this kit's v2/ tree with a release tag, and its bare origin.
        self.kit = self.tmp / "kit"
        new_repo(self.kit)
        # The kit layout this suite runs in (2.0.0-alpha.48): v2/ before the swap-over, the root after it.
        layout = self.kit if SWAPPED else self.kit / KIT_V2
        shutil.copytree(V2, layout, ignore=shutil.ignore_patterns("__pycache__", "tests", ".git", "v1"),
                        dirs_exist_ok=True)
        git(self.kit, "add", "-A")
        git(self.kit, "commit", "-q", "-m", "kit")
        git(self.kit, "tag", "v" + ENGINE)
        self.origin = self.tmp / "origin.git"
        git(self.tmp, "clone", "-q", "--bare", str(self.kit), str(self.origin))
        git(self.kit, "remote", "add", "origin", str(self.origin))
        first = subprocess.run([sys.executable, str(names.kit_engine_dir(self.kit) / names.KIT_INSTALLER), "--home", str(self.home),
                                "install"], capture_output=True, text=True, timeout=600)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.project = self.tmp / "work"
        new_repo(self.project)
        init_repo(self.project)

    def record(self) -> dict:
        return json.loads((self.home / names.INSTALL_RECORD).read_text(encoding="utf-8"))

    def test_to_version_installs_at_user_level_and_sets_pin(self):
        self.assertEqual(self.record()["source"], str(self.origin))
        (self.home / names.INSTALL_RECORD).unlink()
        (self.home / names.USER_DIR / "install.py").unlink()
        record = {"version": "2.0.0-alpha.40", "engine": "2.0.0-alpha.40", "files": {}, "source": str(self.origin),
                  "vendors": ["claude", "cursor"]}
        (self.home / names.INSTALL_RECORD).write_text(json.dumps(record), encoding="utf-8")
        before_home = files_under(self.home)
        before_project = files_under(self.project)
        shown = engine(self.project, self.home, "update", "kit", "to-version", ENGINE)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        preview = json.loads(shown.stdout)
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["target"], ENGINE)
        self.assertIn(f"from the tag v{ENGINE}", preview["text"])
        self.assertEqual(files_under(self.home), before_home)
        self.assertEqual(files_under(self.project), before_project)
        done = engine(self.project, self.home, "update", "kit", "to-version", ENGINE, "yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        out = json.loads(done.stdout)
        self.assertEqual(out["installed"], ENGINE)
        self.assertEqual(self.record()["version"], ENGINE)
        self.assertTrue((self.home / names.CLAUDE_SKILLS / (names.SKILL_PREFIX + "misc") / "SKILL.md").is_file())
        self.assertTrue((self.home / names.USER_DIR / "install.py").is_file())
        settings = json.loads((self.project / names.PROJECT_DIR / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["version_pin"], ENGINE)
        # Only the pin changed in the project: no fetch into it, no commit, no push.
        changed = {rel for rel, data in files_under(self.project).items() if before_project.get(rel) != data}
        self.assertEqual(changed, {f"{names.PROJECT_DIR}/settings.json"})
        self.assertEqual(git(self.project, "rev-list", "--all", "--count").strip(), "0")
        # With no to-version the newest release tag is taken; an unknown one is refused.
        newest = json.loads(engine(self.project, self.home, "update", "kit").stdout)
        self.assertEqual(newest["target"], ENGINE)
        missing = engine(self.project, self.home, "update", "kit", "to-version", "2.0.0-alpha.99")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("no release tag v2.0.0-alpha.99", missing.stderr)

    def test_a_settled_update_is_one_line_and_the_default_is_stated(self):
        from crav1_2 import cards  # noqa: PLC0415

        # The install record and the pin already say this version: one line, no card, no yes asked (C003).
        (self.project / names.PROJECT_DIR / "settings.json").write_text(
            json.dumps({"version_pin": ENGINE}) + "\n", encoding="utf-8")
        settled = json.loads(engine(self.project, self.home, "update", "kit").stdout)
        self.assertTrue(settled["settled"])
        self.assertIn(f"Already settled: kit {ENGINE} is already installed and pinned here (the install record",
                      settled["text"])
        self.assertNotIn("Card:", settled["text"])
        self.assertEqual(settled["ending"], "Run next: nothing needed now.\n")
        # Another pin: the newest tag is the obvious default, picked and stated, then one outcome card.
        (self.project / names.PROJECT_DIR / "settings.json").write_text(
            json.dumps({"version_pin": "2.0.0-alpha.40"}) + "\n", encoding="utf-8")
        shown = engine(self.project, self.home, "update", "kit", "plain")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(f"Using {ENGINE} as the version: the newest release tag.", shown.stdout)
        self.assertIn(f"{cards.NO_TOOL_LINE}\nCard: Install kit {ENGINE}?\n", shown.stdout)
        self.assertEqual(cards.text_problems(shown.stdout), [])
        named = json.loads(engine(self.project, self.home, "update", "kit", "to-version", ENGINE).stdout)
        self.assertNotIn("Using ", named["text"])  # a named version is not a default
        # A flag already on is settled too: one line and no yes.
        update.flags_word(self.project, "flag-on", ["early-words", "yes"])
        again = update.flags_word(self.project, "flag-on", ["early-words"])
        self.assertTrue(again["text"].startswith("Already settled: the flag early-words is already on for you"))
        self.assertNotIn("ending", again)

    def test_mismatch_warns_in_update_kit_and_ready_check(self):
        (self.project / names.PROJECT_DIR / "settings.json").write_text(
            json.dumps({"version_pin": "2.0.0-alpha.40"}) + "\n", encoding="utf-8")
        preview = json.loads(engine(self.project, self.home, "update", "kit").stdout)
        self.assertIn("Warning: this project pins kit 2.0.0-alpha.40", preview["text"])
        self.assertIsNotNone(update.pin_warning(self.project))
        slice_id = make_2_0_spec(self.project, SLUG, "# Feed intake\n\n## Goal\n\nTake the feed in.\n")
        append_events(self.project, [event("task.created", {"task": new_id("task"), "slice": slice_id,
                                                             "label": "Read the feed"})])
        ready = engine(self.project, self.home, "ready-check", SLUG)
        self.assertEqual(ready.returncode, 0, ready.stderr)
        out = json.loads(ready.stdout)
        self.assertEqual(len(out["warnings"]), 1)
        self.assertIn(f"pins kit 2.0.0-alpha.40, but kit {ENGINE} runs here", out["warnings"][0])
        self.assertIn(words.command("misc", "update-kit"), out["warnings"][0])
        self.assertIn("Warning: This project pins kit 2.0.0-alpha.40", out["text"])
        # A pin that matches the engine warns nowhere.
        (self.project / names.PROJECT_DIR / "settings.json").write_text(
            json.dumps({"version_pin": ENGINE}) + "\n", encoding="utf-8")
        self.assertEqual(json.loads(engine(self.project, self.home, "ready-check", SLUG).stdout)["warnings"], [])

    def test_add_vendor_codex_lists_dollar_commands(self):
        preview = update.vendor_word(self.home, "add-vendor", ["codex"])
        self.assertFalse(preview["wrote"])
        self.assertFalse((self.home / names.CODEX_SKILLS).exists())
        self.assertEqual(preview["commands"], [names.CODEX_COMMAND_PREFIX + name for name in words.shipped()])
        self.assertTrue(all(command.startswith("$" + names.SKILL_PREFIX) for command in preview["commands"]))
        done = update.vendor_word(self.home, "add-vendor", ["codex", "yes"])
        self.assertEqual(done["vendors"], ["claude", "codex", "cursor"])
        self.assertEqual(self.record()["vendors"], ["claude", "codex", "cursor"])
        skill = self.home / names.CODEX_SKILLS / (names.SKILL_PREFIX + "help") / "SKILL.md"
        text = skill.read_text(encoding="utf-8")
        self.assertIn(names.CODEX_COMMAND_PREFIX, text)
        self.assertNotIn(names.COMMAND_PREFIX, text)
        listed = sorted(path.name for path in (self.home / names.CODEX_SKILLS).iterdir())
        self.assertEqual(listed, sorted(names.SKILL_PREFIX + name for name in words.shipped()))
        self.assertTrue(any(rel.startswith(names.CODEX_SKILLS + "/") for rel in self.record()["files"]))
        # The Claude Code copy keeps its slash commands; a later install keeps Codex.
        claude = self.home / names.CLAUDE_SKILLS / (names.SKILL_PREFIX + "help") / "SKILL.md"
        self.assertIn(names.COMMAND_PREFIX, claude.read_text(encoding="utf-8"))
        again = subprocess.run([sys.executable, str(V2 / "install.py"), "--home", str(self.home), "install"],
                               capture_output=True, text=True, timeout=600)
        self.assertEqual(json.loads(again.stdout)["vendors"], ["claude", "codex", "cursor"])
        gone = update.vendor_word(self.home, "remove-vendor", ["codex", "yes"])
        self.assertEqual(gone["vendors"], ["claude", "cursor"])
        self.assertEqual([path for path in (self.home / names.CODEX_SKILLS).rglob("*") if path.is_file()]
                         if (self.home / names.CODEX_SKILLS).exists() else [], [])
        with self.assertRaises(EngineError):
            update.vendor_word(self.home, "add-vendor", ["copilot"])

    def test_flag_on_off_round_trip(self):
        local = self.project / names.PROJECT_DIR / "settings.local.json"
        shown = update.flags_word(self.project, "flag-on", ["early-words"])
        self.assertFalse(shown["wrote"])
        self.assertFalse(local.exists())
        update.flags_word(self.project, "flag-on", ["early-words", "yes"])
        self.assertEqual(json.loads(local.read_text(encoding="utf-8")), {"flags": ["early-words"]})
        listed = json.loads(engine(self.project, self.home, "update", "flags").stdout)
        self.assertEqual(listed["flags"], ["early-words"])
        self.assertIn("`early-words`", listed["text"])
        self.assertIn("already on", update.flags_word(self.project, "flag-on", ["early-words", "yes"])["text"])
        update.flags_word(self.project, "flag-off", ["early-words", "yes"])
        self.assertEqual(json.loads(local.read_text(encoding="utf-8")), {})
        self.assertEqual(update.flags_word(self.project, "flags", [])["flags"], [])
        # The 1.x kit2 flag is not touched (C147), and a flag never goes into the shared settings file.
        with self.assertRaises(EngineError):
            update.flags_word(self.project, "flag-on", [names.LEGACY_1X_KIT2_FLAG, "yes"])
        from crav1_2 import settings  # noqa: PLC0415

        self.assertIn("personal", settings.problem(json.dumps({"flags": ["early-words"]})))
        self.assertIsNone(settings.problem(json.dumps({"flags": ["early-words"]}), local=True))
        self.assertFalse((self.project / names.PROJECT_DIR / "settings.json").exists())


@unittest.skipUnless(shutil.which("git"), "the tag fetch goes through git")
class FetchLayout(unittest.TestCase):
    """2.0.0-alpha.48 (1.2): a release tag keeps its installer at the kit root from 2.0.0, in v2/ before it."""

    def test_update_accepts_root_or_v2_install(self):
        tmp = temp_dir()
        self.addCleanup(lambda: remove(tmp))
        for n, folder in enumerate(("", KIT_V2, None)):
            source = tmp / f"source-{n}"
            new_repo(source)
            base = source / folder if folder else source
            base.mkdir(parents=True, exist_ok=True)
            (base / (names.KIT_INSTALLER if folder is not None else "README.md")).write_text("# kit\n",
                                                                                              encoding="utf-8")
            git(source, "add", "-A")
            git(source, "commit", "-q", "-m", "kit")
            git(source, "tag", update.TAG_PREFIX + "2.0.0")
            into = tmp / f"into-{n}"
            into.mkdir()
            if folder is None:
                with self.assertRaises(EngineError) as caught:
                    update.fetch(str(source), "2.0.0", into)
                self.assertIn(names.KIT_INSTALLER, caught.exception.message)
                continue
            kit = update.fetch(str(source), "2.0.0", into)
            self.assertEqual(kit, (into / "kit" / folder) if folder else into / "kit")
            self.assertTrue((kit / names.KIT_INSTALLER).is_file())
        # Root first: a tree with both takes the root one.
        both = tmp / "both"
        (both / KIT_V2).mkdir(parents=True)
        for base in (both, both / KIT_V2):
            (base / names.KIT_INSTALLER).write_text("\n", encoding="utf-8")
        self.assertEqual(names.kit_engine_dir(both), both)


if __name__ == "__main__":
    unittest.main()
