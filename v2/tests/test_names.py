"""Every kit 2.0 name in one module (2.0.0-alpha.21): crav1_2.names."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

from support import V2

from crav1_2 import names, paths, repo, snapshot, stamp


def _run_with(value: str) -> subprocess.CompletedProcess:
    env = {**os.environ, names.TEST_OVERRIDE: value, "PYTHONPATH": str(V2)}
    code = "from crav1_2 import names, paths; print(names.PROJECT_DIR, paths.PROJECT_DIR, names.INSTALL_RECORD)"
    return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)


class NamesTest(unittest.TestCase):
    def test_todays_names(self):
        # The names as they are pinned for the kit layout this test runs in (2.0.0-alpha.48): today's in the v2/ tree,
        # the 2.0.0 names once the swap-over moved the engine to the kit root (the kit rehearsal checks that copy).
        swapped = V2.name != names.KIT_ENGINE_DIRS[-1]
        pinned = ((".crav1", "crav1-", "crav1") if swapped  # kit-name literal: the names after the swap-over
                  else (".crav1-2", "crav1-2-", "crav1-2"))  # kit-name literal: the test is about the name
        self.assertEqual((names.DEFAULT_PROJECT_DIR, names.SKILL_PREFIX, names.PLUGIN_ID), pinned)
        self.assertEqual(names.COMMAND_PREFIX, "/" + pinned[1])
        self.assertEqual(names.ENGINE_PACKAGE, "crav1_2")
        self.assertEqual(names.command("todo"), "/" + pinned[1] + "todo")

    def test_paths_reads_the_names_module(self):
        self.assertIs(paths.PROJECT_DIR, names.PROJECT_DIR)
        self.assertEqual(names.USER_DIR, names.PROJECT_DIR)
        for rel in (repo.EVENTS, repo.ATTR, repo.ENGINE_JSON, snapshot.SNAPSHOT, stamp.STAMP, paths.SETTINGS,
                    paths.SETTINGS_LOCAL):
            self.assertTrue(rel.startswith(names.PROJECT_DIR + "/"), rel)

    def test_install_paths(self):
        self.assertEqual(names.CURSOR_PLUGIN, ".cursor/plugins/local/" + names.PLUGIN_ID)
        self.assertEqual(names.CLAUDE_SKILLS, ".claude/skills")
        self.assertEqual(names.CLAUDE_AGENTS, ".claude/agents")
        self.assertEqual(names.ENGINE_HOME, names.USER_DIR + "/engine")
        self.assertEqual(names.INSTALL_RECORD, names.USER_DIR + "/installed.json")

    def test_rename_table(self):
        table = {what: (old, new) for what, old, new in names.RENAMES}
        self.assertEqual(table["project folder"], (names.PROJECT_DIR + "/", ".crav1/"))
        self.assertEqual(table["command word"], (names.COMMAND_PREFIX + "<x>", "/crav1-<x>"))
        self.assertEqual(table["plugin id"], (names.PLUGIN_ID, "crav1"))
        # Decision C: the Python package keeps its name.
        self.assertEqual(table["engine package"], ("crav1_2", "crav1_2"))
        # 2.0.0-alpha.27: one fold row per retired skill, to its final skill and word.
        folds = [(old, new) for what, old, new in names.RENAMES if what == "fold"]
        self.assertEqual(len(folds), 8)
        self.assertIn((names.COMMAND_PREFIX + "starter", "/crav1-add-to-sot import-repo"), folds)
        self.assertIn((names.COMMAND_PREFIX + "ready-check", "/crav1-walk ready-check"), folds)
        self.assertIn((names.COMMAND_PREFIX + "todo", "/crav1-misc"), folds)

    def test_fill_replaces_the_token(self):
        self.assertEqual(names.fill("Read {{PROJECT_DIR}}/events.jsonl."), f"Read {names.PROJECT_DIR}/events.jsonl.")
        self.assertEqual(names.fill("no token"), "no token")

    def test_override_for_tests(self):
        done = _run_with(".kit-scratch")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.split(), [".kit-scratch", ".kit-scratch", ".kit-scratch/installed.json"])

    def test_override_refuses_a_bad_name(self):
        for value in ("kit-scratch", ".crav1", ".claude", "../up", ".Kit"):
            with self.subTest(value=value):
                done = _run_with(value)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(names.TEST_OVERRIDE, done.stderr)


if __name__ == "__main__":
    unittest.main()
