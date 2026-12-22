"""The feature list and the reminder (2.0.0-alpha.31).

``<content root>/views/features.md`` lists each 2.0 spec; the reminder prints once when a spec starts and is the
first line under the title of the spec's status page, and nowhere else. Synthetic names only.
"""

from __future__ import annotations

import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated
from crav1_2.errors import EngineError
from crav1_2.paths import guarded_view_write, view_rel
from crav1_2.repo import init_repo
from crav1_2.review_post import check_plain, plain_problems
from crav1_2.spec_new import new_spec
from crav1_2.view_run import view_word
from crav1_2.words import REMINDER

from support import SPECS, VIEWS, remove, temp_dir

FEATURES = f"{VIEWS}/features.md"


def payload(sentence: str, title: str) -> dict:
    return {"sentence": sentence, "title": title,
            "answers": [{"question": "Which window does partner B use?", "answer": "The Monday window."}],
            "sections": {"Goals": [{"text": "Send the file in the Monday window.", "from": [1]}]}}


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        for args in (["init", "-q", "-b", "main"], ["config", "user.name", "Alex Example"],
                     ["config", "user.email", "alex@example.com"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        init_repo(self.root)

    def read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")


class FeatureList(Base):
    def test_features_lists_each_2_0_spec(self):
        new_spec(self.root, ["partner-feed", "yes"], payload("Partner B gets the weekly file.", "Partner B weekly file"))
        new_spec(self.root, ["expiry-alert", "yes"], payload("Person A hears of expiry early.", "Expiry alert"))
        old = self.root / SPECS / "old-feed"
        old.mkdir(parents=True)
        (old / "spec.md").write_text("# Old feed\n\n## Constraints\n- The window is unnamed.\n", encoding="utf-8")
        view_word(self.root)
        self.assertIn(FEATURES, generated.SOT_VIEWS)
        text = self.read(FEATURES)
        self.assertTrue(generated.is_generated(text))
        rows = [line for line in text.splitlines() if line.startswith("| ") and "---" not in line][1:]
        self.assertEqual(len(rows), 2, "one row per 2.0 spec; the 1.x folder is not a feature")
        self.assertTrue(rows[0].startswith("| Expiry alert | expiry-alert | [spec](../specs/expiry-alert/spec.md)"))
        self.assertIn("[status](../specs/partner-feed/status.md)", rows[1])
        self.assertIn("no branch yet · no tasks yet", rows[1])
        self.assertNotIn("old-feed", text)
        # Every link resolves from the views folder.
        for row in rows:
            for target in [part.split(")")[0] for part in row.split("](")[1:]]:
                self.assertTrue((self.root / VIEWS / target).resolve().is_file(), target)
        # A hand edit is treated like any other generated view: an authored file is never overwritten.
        (self.root / FEATURES).write_text("# Features\n\nmy list\n", encoding="utf-8")
        with self.assertRaises(EngineError):
            guarded_view_write(self.root, view_rel("features.md"),
                               generated.wrap("# Features\n", None).encode("utf-8"))


class Reminder(Base):
    def test_reminder_on_status_page_once(self):
        new_spec(self.root, ["partner-feed", "yes"], payload("Partner B gets the weekly file.", "Partner B weekly file"))
        view_word(self.root)
        status = self.read(f"{SPECS}/partner-feed/status.md")
        _upto, body = generated.split(status)
        lines = body.split("\n")
        self.assertEqual(lines[0], "# Status: Partner B weekly file")
        self.assertEqual(lines[2], REMINDER, "the first line under the title")
        self.assertEqual(status.count(REMINDER), 1)
        for name in ("tasks.md", "verify.md"):
            self.assertNotIn(REMINDER, self.read(f"{SPECS}/partner-feed/{name}"))

    def test_reminder_printed_at_spec_start(self):
        preview = new_spec(self.root, ["partner-feed"], payload("Partner B gets the file.", "Partner B weekly file"))
        self.assertNotIn(REMINDER, preview["text"] + preview["ending"])
        started = new_spec(self.root, ["partner-feed", "yes"], payload("Partner B gets the file.",
                                                                       "Partner B weekly file"))
        printed = started["text"] + started["ending"]
        self.assertEqual(printed.count(REMINDER), 1)
        self.assertTrue(started["text"].startswith(REMINDER))

    def test_reminder_absent_from_spec_and_outside_text(self):
        new_spec(self.root, ["partner-feed", "yes"], payload("Partner B gets the weekly file.", "Partner B weekly file"))
        view_word(self.root)
        self.assertNotIn(REMINDER, self.read(f"{SPECS}/partner-feed/spec.md"))
        self.assertNotIn(REMINDER, self.read(FEATURES))
        # Outside text (a pull request body, a review) refuses it: it names the kit's word spec.
        self.assertTrue(plain_problems(REMINDER))
        with self.assertRaises(EngineError):
            check_plain(f"This change adds the weekly file.\n{REMINDER}\n", "the pull request body")
        check_plain("This change adds the weekly file feature.\n", "the pull request body")


if __name__ == "__main__":
    unittest.main()
