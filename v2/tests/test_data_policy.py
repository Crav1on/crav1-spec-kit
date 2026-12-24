"""The data policy (2.0.0-alpha.29, decision 6): add-to-sot removes phone numbers and mail addresses by default and
keeps names. Synthetic data only."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import samples
from crav1_2 import redact, settings
from crav1_2.paths import PROJECT_DIR, SETTINGS, note_rel
from support import V2, temp_dir

MOBILE = "+46 70 123 45 67"
MAIL = samples.REDACTION_MAIL  # the one redaction-test domain


def run(repo, *args, stdin=None):
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=repo, input=stdin, text=True,
                          capture_output=True, env=env, timeout=120)


def ok(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


class DataPolicy(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "tester"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "tester@example.com"], cwd=self.root, check=True)
        ok(run(self.root, "init"))

    def capture(self, *words):
        chat = f"[10:42] Jordan Example: call me on {MOBILE}\n[10:43] Jordan Example: or mail {MAIL}\n"
        payload = {"title": "Support contact", "date": "2026-11-24", "slug": "support-contact",
                   "extractor": {"passages": [
                       {"kind": "chat", "who": "Jordan Example", "when": "10:42", "quote": f"Call me on {MOBILE}."},
                       {"kind": "chat", "who": "Jordan Example", "when": "10:43", "quote": f"Or mail {MAIL}."}]},
                   "originals": [{"name": "chat.txt", "text": chat}]}
        return ok(run(self.root, "add-to-sot", "from-chat", *words, stdin=json.dumps(payload)))

    def stored(self) -> bytes:
        blob = b""
        for path in sorted(self.root.rglob("*")):
            if path.is_file() and ".git" not in path.parts:
                blob += path.read_bytes()
        return blob

    def test_mobile_number_in_chat_redacted_by_default(self):
        result = self.capture()
        note = (self.root / note_rel(result["note_id"], "note.md")).read_text(encoding="utf-8")
        copy = (self.root / note_rel(result["note_id"], "chat.txt")).read_text(encoding="utf-8")
        for text in (note, copy):
            self.assertIn("[redacted: personal data]", text)
            self.assertIn("Jordan Example", text)  # names stay
        blob = self.stored()
        self.assertNotIn(MOBILE.encode(), blob)
        self.assertNotIn(MAIL.encode(), blob)
        self.assertEqual(result["personal"], 4)
        # An example-domain address is a placeholder, not a person: it stays.
        self.assertEqual(redact.redact_personal("Write to person-a@example.com.")[1], 0)

    def test_policy_off_keeps_numbers(self):
        preview = ok(run(self.root, "settings", "data-policy", "off"))
        self.assertFalse(preview["wrote"])
        self.assertFalse((self.root / SETTINGS).exists())
        self.assertIn("`settings data-policy off`", preview["ending"])
        ok(run(self.root, "settings", "data-policy", "off", "yes"))
        self.assertFalse(settings.data_policy_on(self.root))
        self.assertEqual(json.loads((self.root / SETTINGS).read_text(encoding="utf-8"))["data_policy"], "off")
        result = self.capture()
        note = (self.root / note_rel(result["note_id"], "note.md")).read_text(encoding="utf-8")
        self.assertIn(MOBILE, note)
        self.assertIn(MAIL, (self.root / note_rel(result["note_id"], "chat.txt")).read_text(encoding="utf-8"))
        self.assertNotIn("Data policy", result["ending"])
        # The key is shared and checked: a person's local file may not set it, and only on or off is read.
        self.assertIsNotNone(settings.problem('{"data_policy": "maybe"}'))
        self.assertIsNotNone(settings.problem('{"data_policy": "off"}', local=True))
        self.assertEqual(settings.DEFAULTS["data_policy"], "on")

    def test_ending_says_how_to_turn_off(self):
        dry = self.capture("dry-run")
        self.assertFalse(dry["wrote"])
        self.assertEqual(dry["ending"].count("Data policy is on:"), 1)
        self.assertIn("removed 4 phone numbers or mail addresses; names stay.", dry["ending"])
        self.assertIn("To keep them in later captures, turn it off: `settings data-policy off`.", dry["ending"])
        # Decision 6: every capture ending says the policy is on, even when it removed nothing.
        plain = ok(run(self.root, "add-to-sot", "add-fact", "dry-run", stdin=json.dumps({
            "extractor": {"passages": [{"who": "person A", "quote": "The feed stays on the current channel."}]}})))
        self.assertIn("Data policy is on: phone numbers and mail addresses are removed; names stay.", plain["ending"])
        self.assertFalse((self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8").strip())


class StarterSharesTheShapes(unittest.TestCase):
    def test_phone_and_mail_moved_to_redact(self):
        from crav1_2.starter_scan import people_spans

        text = f"Call {MOBILE} or mail {MAIL}; card 4111 1111 1111 1111."
        shared = redact.personal_spans(text)
        self.assertEqual(sorted(kind for kind, _start, _end in shared), ["email", "phone"])
        kinds = sorted(kind for kind, _start, _end in people_spans(text))
        self.assertEqual(kinds, ["card", "email", "phone"])


if __name__ == "__main__":
    unittest.main()
