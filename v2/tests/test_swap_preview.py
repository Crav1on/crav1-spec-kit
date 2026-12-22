"""swap-preview (2.0.0-alpha.21): what the swap-over would rename, read-only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from support import V2, remove, snapshot, temp_dir

from crav1_2 import names
from crav1_2.repo import append_events, init_repo
from support import note_event


def run(repo, *args, env=None):
    # No git identity: HOME points at the empty repo folder's parent and the git config is ignored.
    base = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    base.update({"PYTHONPATH": str(V2), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                 "HOME": str(repo.parent)})
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=repo, text=True,
                          capture_output=True, env={**base, **(env or {})}, timeout=120)


class SwapPreviewTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        self.repo = self.root / "project"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        init_repo(self.repo)
        append_events(self.repo, [note_event(1)])

    def test_lists_the_renames_and_writes_nothing(self):
        before = snapshot(self.repo)
        tree_before = sorted(path.relative_to(self.repo).as_posix() for path in self.repo.rglob("*"))
        done = run(self.repo, "swap-preview")
        self.assertEqual(done.returncode, 0, done.stderr)
        body = json.loads(done.stdout)
        self.assertEqual(snapshot(self.repo), before)
        self.assertEqual(sorted(path.relative_to(self.repo).as_posix() for path in self.repo.rglob("*")), tree_before)
        self.assertFalse(body["wrote"])
        self.assertEqual(body["project"]["folder"], names.PROJECT_DIR)
        self.assertEqual(body["project"]["to"], ".crav1")
        self.assertTrue(body["project"]["present"])
        self.assertIn(f"{names.PROJECT_DIR}/events.jsonl", body["project"]["files"])
        self.assertIn({"from": names.SKILL_PREFIX + "help", "to": "crav1-help"}, body["skills"])
        self.assertIn({"from": names.COMMAND_PREFIX + "walk", "to": "/crav1-walk"}, body["commands"])
        self.assertIn({"from": names.SKILL_PREFIX + "gap-finder-agent.md", "to": "crav1-gap-finder-agent.md"},
                      body["agents"])
        self.assertEqual(body["plugin"], {"from": "crav1-2", "to": "crav1"})
        self.assertEqual(body["package"], {"from": "crav1_2", "to": "crav1_2"})
        self.assertIn({"from": f"~/{names.USER_DIR}/engine/", "to": "~/.crav1/engine/"}, body["install"])
        self.assertIn({"from": "~/.cursor/plugins/local/crav1-2/", "to": "~/.cursor/plugins/local/crav1/"},
                      body["install"])
        self.assertIn({"from": f"~/.claude/skills/{names.SKILL_PREFIX}*/", "to": "~/.claude/skills/crav1-*/"},
                      body["install"])
        tokens = {row["file"]: row["tokens"] for row in body["tokens"]}
        self.assertIn(f"skills/{names.SKILL_PREFIX}help/SKILL.md", tokens)
        self.assertEqual({what for what, _old, _new in names.RENAMES}, {row["what"] for row in body["renames"]})
        # 2.0.0-alpha.27: the folds are listed, and only folders that exist are renamed.
        self.assertIn({"from": names.COMMAND_PREFIX + "flow-plan", "to": "/crav1-walk look-ahead"}, body["folds"])
        self.assertIn({"from": names.SKILL_PREFIX + "walk", "to": "crav1-walk"}, body["skills"])
        self.assertTrue(all((V2 / "skills" / row["from"]).is_dir() for row in body["skills"]))
        self.assertNotIn(names.SKILL_PREFIX + "flow-plan", {row["from"] for row in body["skills"]})
        self.assertTrue(body["ending"].startswith("Run next:"))

    def test_plain_text(self):
        before = snapshot(self.repo)
        done = run(self.repo, "swap-preview", "plain")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(snapshot(self.repo), before)
        text = done.stdout
        self.assertIn("Nothing was written.", text)
        self.assertIn(f"Project folder: {names.PROJECT_DIR}/ -> .crav1/", text)
        self.assertIn(f"{names.COMMAND_PREFIX}help -> /crav1-help", text)
        self.assertIn("Plugin id: crav1-2 -> crav1", text)
        self.assertIn("Engine package: crav1_2 (unchanged)", text)
        self.assertIn(names.PROJECT_DIR_TOKEN + " tokens to fill:", text)
        # One line per skill, agent and token file; commit ships from 2.0.0-alpha.28, review and its three agents from
        # 2.0.0-alpha.33.
        self.assertLess(len(text.splitlines()), 80)

    def test_no_project_folder_and_a_stray_word(self):
        empty = self.root / "empty"
        empty.mkdir()
        done = run(empty, "swap-preview", "plain")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("(not in this project yet)", done.stdout)
        self.assertEqual(list(empty.iterdir()), [])
        refused = run(empty, "swap-preview", "now")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("swap-preview takes no words", refused.stderr)


if __name__ == "__main__":
    unittest.main()
