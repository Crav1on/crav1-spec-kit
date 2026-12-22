"""The read-only ready check (since 2.0.0-alpha.7) on the event log only (2.0.0-alpha.34).

Until alpha.33 every synthetic 1.x slice also ran through the 1.x ready check to compare. The check reads the
folded log since alpha.34; its rules are proved in ``test_ready_events`` on event-log fixtures. These tests cover
what is left here: it writes nothing, its words and refusals, the scenario listing helpers, and that the 1.x
compare word is gone everywhere.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest

from support import V2, remove, snapshot, temp_dir

import ready_event_fixtures as fx
from crav1_2.ready_check import evaluate
from crav1_2.scenarios import scenarios_without_tests

USER = "person A"


class ReadOnly(unittest.TestCase):
    def setUp(self):
        fixture = fx.build_all()["approval"]
        self.slug = fixture["slug"]
        self.project = fx.make_project(fixture)

    def tearDown(self):
        remove(self.project)

    def test_evaluate_writes_nothing(self):
        before = snapshot(self.project)
        out = evaluate(self.project, self.slug, USER)
        self.assertEqual(before, snapshot(self.project))
        self.assertEqual(out["wrote"], [])
        self.assertIn("Wrote nothing.", out["text"])

    def test_cli_words_and_refusals(self):
        env = dict(os.environ, PYTHONPATH=str(V2))
        run = lambda *words: subprocess.run([sys.executable, "-m", "crav1_2", *words, "repo", str(self.project)],  # noqa: E731
                                            capture_output=True, text=True, env=env)
        ok = run("ready-check", self.slug, "user", USER, "plain")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("Waiting", ok.stdout)
        self.assertIn("Open the firewall (T2)", ok.stdout)
        flag = run("ready-check", self.slug, "--user")
        self.assertEqual(flag.returncode, 2)
        self.assertIn("words, not flags", flag.stderr)
        missing = run("ready-check", "sample-nothing-here")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("sample-nothing-here has no spec in the event log", missing.stderr)
        two = run("ready-check", self.slug, "sample-other")
        self.assertEqual(two.returncode, 2)
        gone = run("ready-check", self.slug, "compare" + "-1x")
        self.assertEqual(gone.returncode, 2)
        self.assertIn("optional words: user.", gone.stderr)


class NoCompare(unittest.TestCase):
    def test_no_compare_1x_anywhere(self):
        """The 1.x compare is gone from the engine, the skills and the tests (2.0.0-alpha.34)."""
        word = re.compile("compare" + "-1x|ready" + "_compare")
        hits = []
        for folder in ("crav1_2", "skills", "tests"):
            for path in sorted((V2 / folder).rglob("*")):
                if not path.is_file() or "__pycache__" in path.parts or path.suffix in (".pyc",):
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
                hits += [f"{path.relative_to(V2)}:{n}" for n, line in enumerate(text.splitlines(), 1)
                         if word.search(line)]
        self.assertEqual(hits, [])
        self.assertFalse((V2 / "crav1_2" / ("ready" + "_compare.py")).exists())


class ScenarioHook(unittest.TestCase):
    def test_lists_scenarios_the_parser_found(self):
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        (root / "spec.md").write_text(
            "### AC1: Person A signs in\n"
            "Given a work account\n"
            "When person A signs in\n"
            "Then the start page shows\n",
            encoding="utf-8",
        )
        found = scenarios_without_tests(root)
        self.assertTrue(found["checked"])
        self.assertEqual(found["reason"], "")
        self.assertEqual(found["scenarios"], [{"id": "AC1", "title": "Person A signs in"}])
        empty_root = temp_dir()
        self.addCleanup(lambda: remove(empty_root))
        empty = scenarios_without_tests(empty_root)
        self.assertTrue(empty["checked"])
        self.assertEqual(empty["scenarios"], [])

    def test_reply_names_them(self):
        from crav1_2.ready_check import render
        text = render({
            "slug": "sample-feed",
            "result": "ready",
            "counts": dict.fromkeys(("ready", "waiting", "waits_in_order", "blocked", "needs_verify", "done"), 0),
            "tasks": [],
            "questions": [],
            "warnings": [],
            "problems": [],
            "not_checked": ["Whether the host merged a pull request the spec waits on."],
            "scenarios": {"checked": True, "reason": "", "scenarios": [{"id": "AC1", "title": "Person A signs in"}]},
            "read": ["events.jsonl"],
            "run_next": "Run next:\nnothing\n",
        })
        self.assertIn("Scenarios without a test", text)
        self.assertIn("Person A signs in (AC1)", text)


if __name__ == "__main__":
    unittest.main()
