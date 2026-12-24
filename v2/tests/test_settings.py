"""The one settings file (2.0.0-alpha.26): keys, the personal local file, and the one-time move of the old file."""

from __future__ import annotations

import json
import unittest

from support import remove, temp_dir

from crav1_2 import settings
from crav1_2.errors import EngineError, PathGuardError
from crav1_2.paths import OLD_SETTINGS, PROJECT_DIR, SETTINGS, SETTINGS_LOCAL, guarded_write
from crav1_2.repo import init_repo
from crav1_2.snapshot import IGNORE, IGNORE_TEXT, OLD_IGNORE_TEXTS, ensure_ignore


class SettingsCase(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        init_repo(self.root)

    def put(self, rel: str, data: dict) -> None:
        (self.root / rel).write_text(json.dumps(data), encoding="utf-8")

    def test_unknown_key_is_refused_by_name(self):
        self.assertIn("unknown key colour", settings.problem(json.dumps({"colour": "blue"})))
        with self.assertRaises(PathGuardError) as caught:
            guarded_write(self.root, SETTINGS, b'{"colour": "blue", "ip_allow": []}\n')
        self.assertIn("colour", caught.exception.message)
        self.assertFalse((self.root / SETTINGS).exists())
        self.put(SETTINGS, {"ip_allow": [], "colour": "blue"})
        with self.assertRaises(EngineError) as caught:
            settings.read(self.root)
        self.assertIn("unknown key colour", caught.exception.message)
        # A bad version pin is named too; null is fine.
        self.assertIn("version_pin", settings.problem(json.dumps({"version_pin": "soon"})))
        self.assertIsNone(settings.problem(json.dumps({"version_pin": None})))
        self.assertIsNone(settings.problem(json.dumps({"version_pin": "2.0.0-alpha.26"})))

    def test_commit_style_defaults_to_house(self):
        self.assertEqual(settings.commit_style(self.root), "house")
        self.put(SETTINGS, {"ip_allow": ["203.0.113.7"], "ip_redact": []})
        found = settings.effective(self.root)
        self.assertEqual(found["commit_style"], "house")
        self.assertEqual(found["chain"], {"method": "merge"})
        self.assertIsNone(found["version_pin"])
        self.assertEqual(found["ip_allow"], ["203.0.113.7"])
        self.put(SETTINGS, {"commit_style": "plain"})
        self.assertEqual(settings.commit_style(self.root), "plain")
        # The personal file wins for a personal key.
        self.put(SETTINGS_LOCAL, {"commit_style": "short-lines"})
        self.assertEqual(settings.commit_style(self.root), "short-lines")
        self.assertIn("commit_style", settings.problem(json.dumps({"commit_style": "Not a word"})))

    def test_chain_method_must_be_merge(self):
        self.assertIsNone(settings.problem(json.dumps({"chain": {"method": "merge"}})))
        for bad in ({"method": "squash"}, {"method": "rebase"}, {}, {"method": "merge", "delete": True}, "merge"):
            with self.subTest(chain=bad):
                self.assertIn("chain", settings.problem(json.dumps({"chain": bad})))
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, SETTINGS, b'{"chain": {"method": "squash"}}\n')

    def test_local_file_takes_only_personal_keys(self):
        guarded_write(self.root, SETTINGS_LOCAL, b'{\n  "commit_style": "house"\n}\n')
        self.assertEqual(settings.read_local(self.root), {"commit_style": "house"})
        for key, value in (("ip_allow", ["203.0.113.7"]), ("chain", {"method": "merge"}), ("version_pin", None)):
            with self.subTest(key=key):
                text = json.dumps({key: value})
                self.assertIn(f"has {key}, which is not a personal key", settings.problem(text, local=True))
                with self.assertRaises(PathGuardError):
                    guarded_write(self.root, SETTINGS_LOCAL, text.encode("utf-8"))
        self.put(SETTINGS_LOCAL, {"ip_redact": []})
        with self.assertRaises(EngineError) as caught:
            settings.effective(self.root)
        self.assertIn("ip_redact", caught.exception.message)
        # The local file is git-ignored, as are the personal todos and the glossary list.
        ignored = (self.root / IGNORE).read_bytes().decode("utf-8").splitlines()
        for name in ("settings.local.json", "todos.local.jsonl", "glossary-list.md", "events.local.jsonl"):
            self.assertIn(name, ignored)

    def test_old_ignore_text_upgrades(self):
        for old in OLD_IGNORE_TEXTS:
            with self.subTest(old=old):
                (self.root / IGNORE).write_bytes(old)
                self.assertTrue(ensure_ignore(self.root))
                self.assertEqual((self.root / IGNORE).read_bytes(), IGNORE_TEXT)
        (self.root / IGNORE).write_bytes(b"something else\n")
        self.assertFalse(ensure_ignore(self.root))

    def test_move_reads_once_and_removes_after_identical_readback(self):
        old = {"ip_allow": ["203.0.113.7", "198.51.100.0/24"], "ip_redact": ["198.51.100.9"]}
        self.put(OLD_SETTINGS, old)
        # Readers never read the old file silently: one line names the move word.
        for reader in (settings.read, settings.load_ip_lists, settings.effective):
            with self.subTest(reader=reader.__name__), self.assertRaises(EngineError) as caught:
                reader(self.root)
            self.assertIn("`settings move`", caught.exception.message)
            self.assertEqual(caught.exception.message.count("\n"), 0)
        before = (self.root / OLD_SETTINGS).read_bytes()
        preview = settings.settings_word(self.root, ["move"])
        self.assertFalse(preview["wrote"])
        self.assertIn("2 in ip_allow, 1 in ip_redact", preview["text"])
        self.assertIn("settings move", preview["ending"])
        self.assertFalse((self.root / SETTINGS).exists())
        self.assertEqual((self.root / OLD_SETTINGS).read_bytes(), before)
        done = settings.settings_word(self.root, ["move", "yes"])
        self.assertTrue(done["moved"])
        self.assertFalse((self.root / OLD_SETTINGS).exists())
        stored = settings.read(self.root)
        self.assertEqual(sorted(stored["ip_allow"]), sorted(old["ip_allow"]))
        self.assertEqual(stored["ip_redact"], old["ip_redact"])
        text = (self.root / SETTINGS).read_text(encoding="utf-8")
        self.assertEqual(json.loads(text), {"ip_allow": sorted(old["ip_allow"]), "ip_redact": old["ip_redact"]})
        # A second run finds nothing to move.
        again = settings.settings_word(self.root, ["move", "yes"])
        self.assertFalse(again["moved"])
        self.assertIn("Nothing to move", again["text"])
        # Both files with different lists: refused, nothing changes.
        self.put(OLD_SETTINGS, {"ip_allow": [], "ip_redact": []})
        files = {rel: (self.root / rel).read_bytes() for rel in (SETTINGS, OLD_SETTINGS)}
        with self.assertRaises(EngineError) as caught:
            settings.settings_word(self.root, ["move", "yes"])
        self.assertIn("differ", caught.exception.message)
        self.assertEqual({rel: (self.root / rel).read_bytes() for rel in files}, files)

    def test_the_old_name_is_not_a_write_path(self):
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, OLD_SETTINGS, b'{"ip_allow": [], "ip_redact": []}\n')
        self.assertTrue(SETTINGS.startswith(PROJECT_DIR + "/") and SETTINGS_LOCAL.startswith(PROJECT_DIR + "/"))


if __name__ == "__main__":
    unittest.main()
