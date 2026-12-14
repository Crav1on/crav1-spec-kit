"""Snapshot cache (rebuildable, gitignored, never changes output) and the `log` word."""

from __future__ import annotations

import json
import os
import shutil
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids, snapshot
from crav1_2.fold import fold_events
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events, init_repo, read_events
from test_cli import run

from support import fact_event, note_event, temp_dir


class Cache(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init_repo(self.root)
        self.cache = self.root / PROJECT_DIR /"snapshot.json"
        self.log = self.root / PROJECT_DIR /"events.jsonl"

    def test_cache_is_gitignored_and_rebuilt_after_a_write(self):
        self.assertEqual((self.root / PROJECT_DIR /".gitignore").read_bytes(), b"snapshot.json\nevents.local.jsonl\n")
        append_events(self.root, [note_event(1)])
        self.assertTrue(self.cache.is_file())
        payload = json.loads(self.cache.read_text(encoding="utf-8"))
        self.assertEqual(payload["upto"], read_events(self.root)[0]["id"])
        self.cache.unlink()
        append_events(self.root, [fact_event(2)])
        payload = json.loads(self.cache.read_text(encoding="utf-8"))
        self.assertEqual(payload["upto"], read_events(self.root)[1]["id"])

    def test_deleting_the_cache_changes_no_output_and_reads_write_nothing(self):
        append_events(self.root, [note_event(1)])
        run(self.root, "append", "task.created", "--slice", ids.new_id("slice"), "--label", "Feed intake", "--by", "engine")
        run(self.root, "append", "todo.added", "--text", "Ask partner A", "--by", "hand")
        with_cache = [run(self.root, word).stdout for word in ("show-state", "log", "lint")]
        self.cache.unlink()
        log_bytes = self.log.read_bytes()
        without = [run(self.root, word).stdout for word in ("show-state", "log", "lint")]
        self.assertEqual(with_cache, without)
        self.assertFalse(self.cache.exists())
        self.assertEqual(self.log.read_bytes(), log_bytes)

    def test_the_cache_is_used_when_new_lines_chain_on(self):
        append_events(self.root, [note_event(1)])
        payload = json.loads(self.cache.read_text(encoding="utf-8"))
        payload["state"]["marker"] = "from the cache"
        self.cache.write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(snapshot.load_state(self.root)["marker"], "from the cache")
        # A line that does not chain on from upto (as after a union merge) folds the whole log.
        line = json.dumps(dict(fact_event(2), after=None)) + "\n"
        with self.log.open("a", encoding="utf-8") as handle:
            handle.write(line)
        state = snapshot.load_state(self.root)
        self.assertNotIn("marker", state)
        self.assertEqual(state, json.loads(json.dumps(fold_events(read_events(self.root)))))

    def test_a_broken_or_old_cache_is_ignored(self):
        append_events(self.root, [note_event(1)])
        expected = json.loads(json.dumps(fold_events(read_events(self.root))))
        for text in ("not json", json.dumps({"engine": "2.0.0-alpha.1"}), "{}"):
            self.cache.write_text(text, encoding="utf-8")
            self.assertEqual(snapshot.load_state(self.root), expected)


class Log(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init_repo(self.root)

    def test_log_prints_chain_order_without_duplicates(self):
        append_events(self.root, [note_event(1), fact_event(2)])
        log = self.root / PROJECT_DIR /"events.jsonl"
        first, second = log.read_text(encoding="utf-8").splitlines()
        # Lines out of file order, the first one repeated (a union merge can do both).
        log.write_text("\n".join([second, first, first]) + "\n", encoding="utf-8")
        before = log.read_bytes()
        out = run(self.root, "log")
        self.assertEqual(out.returncode, 0, out.stderr)
        rows = [row for row in out.stdout.splitlines() if row.startswith("- ")]
        self.assertEqual(len(rows), 2)
        self.assertIn("note.added", rows[0])
        self.assertIn("fact.cited", rows[1])
        self.assertIn("1 repeated lines skipped", out.stdout)
        self.assertEqual(log.read_bytes(), before)

    def test_empty_log_and_extra_words(self):
        self.assertIn("empty", run(self.root, "log").stdout)
        self.assertEqual(run(self.root, "log", "all").returncode, 2)

    def test_old_alpha_logs_load_unchanged(self):
        log = self.root / PROJECT_DIR /"events.jsonl"
        text = "".join(json.dumps(item) + "\n" for item in (note_event(1), fact_event(2)))
        log.write_text(text, encoding="utf-8")
        for word in ("show-state", "log", "lint"):
            out = run(self.root, word)
            self.assertIn(out.returncode, (0, 1), out.stderr)
        self.assertEqual(log.read_text(encoding="utf-8"), text)
        self.assertIn("F-0031", json.loads(run(self.root, "show-state").stdout)["facts"])
        self.assertEqual(os.listdir(self.root / PROJECT_DIR).count("snapshot.json"), 0)


if __name__ == "__main__":
    unittest.main()
