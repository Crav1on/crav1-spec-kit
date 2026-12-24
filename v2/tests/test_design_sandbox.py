"""The design sandbox (2.0.0-alpha.40, A3 D1 to D4, decision 48): one folder per topic, .md only, same on any branch.

A topic owns ``<design>/<topic>/``. Design state stays events, so the same topic gives the same files on main and on
a branch. Only kept reviews (``reviews/``) and exports (``exports/``) are written there, and both take only ``.md``:
a ``.pdf`` or ``.docx`` goes to the Downloads folder, never into git. No word or no topic shows the topic list or
the word card instead of refusing. Synthetic fixtures only: topic sample-topic.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.errors import PathGuardError
from crav1_2.paths import PROJECT_DIR, classify, guarded_write
from test_cli import snapshot
from test_design_record import Session

from support import DESIGN, VIEWS

TOPIC = f"{DESIGN}/sample-topic"
REVIEW = {"text": "The gateway has one owner and no failover test yet.\n"}


def git(root, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout


def topic_files(root) -> dict[str, bytes]:
    base = root / TOPIC
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(base.rglob("*")) if path.is_file()} if base.is_dir() else {}


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class Sandbox(Session):
    def keep_review(self) -> None:
        self.ok("critique", "keep-review", "sample-topic", "check-architecture", "yes", stdin=json.dumps(REVIEW))

    def test_same_topic_same_files_on_main_and_branch(self):
        self.decide()
        self.keep_review()
        self.ok("view")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "sample design")
        git(self.root, "branch", "-M", "main")
        on_main = topic_files(self.root)
        status_main = self.ok("design", "current-status", "sample-topic")
        designs_main = (self.root / VIEWS / "designs.md").read_bytes()
        self.assertEqual(sorted(on_main), [f"{TOPIC}/reviews/{name}" for name in
                                           sorted(path.name for path in (self.root / TOPIC / "reviews").iterdir())])
        git(self.root, "switch", "-q", "-c", "sample-branch")
        self.ok("view")
        self.assertEqual(topic_files(self.root), on_main)
        self.assertEqual(self.ok("design", "current-status", "sample-topic"), status_main)
        self.assertEqual((self.root / VIEWS / "designs.md").read_bytes(), designs_main)
        # Nothing the session does on the branch writes a file of its own for the topic: state is the log.
        self.ok("design", "park", "sample-topic", "--where", "Gateway decided on the branch.")
        self.assertEqual(topic_files(self.root), on_main)

    def test_topic_folder_holds_only_reviews_and_exports(self):
        self.decide()
        self.ask("Which region pair does the failover use?")
        self.ok("design", "park", "sample-topic", "--where", "Region pair is open.")
        self.keep_review()
        self.ok("design", "go-ahead", "sample-topic", "--accept-findings", "The region question stays open.")
        base = self.root / TOPIC
        self.assertEqual(sorted(path.name for path in base.iterdir()), ["reviews"])
        for name in ("state.json", "notes.md", "session.md", "decisions/d1.md"):
            with self.subTest(name=name), self.assertRaises(PathGuardError):
                classify(f"{TOPIC}/{name}")
        for part in ("reviews", "exports"):
            self.assertEqual(classify(f"{TOPIC}/{part}/sample.md"), "design")

    def test_exports_refuse_pdf_and_docx(self):
        before = snapshot(self.root)
        for name in ("exports/proposal.pdf", "exports/proposal.docx", "exports/proposal.md.pdf",
                     "reviews/review.txt", "exports/proposal"):
            with self.subTest(name=name):
                with self.assertRaises(PathGuardError) as caught:
                    guarded_write(self.root, f"{TOPIC}/{name}", b"Sample export.\n")
                message = str(caught.exception)
                self.assertTrue(message.startswith("Refused:"), message)
                self.assertIn("only .md in git", message)
                self.assertIn("Downloads folder, never into git", message)
                self.assertEqual(len(message.splitlines()), 1)
        self.assertEqual(snapshot(self.root), before)
        guarded_write(self.root, f"{TOPIC}/exports/proposal.md", b"# Sample proposal\n")
        self.assertTrue((self.root / TOPIC / "exports" / "proposal.md").is_file())

    def test_no_word_shows_topic_list_or_card(self):
        self.ok("design", "open", "other-topic", "--text", "Another end state.")
        log = (self.root / PROJECT_DIR / "events.jsonl").read_bytes()
        card = self.ok("design")
        self.assertIn("Design topics (2).", card)
        self.assertIn('- sample-topic (open): "', card)
        self.assertIn("- other-topic (open): \"Another end state.\"", card)
        self.assertIn(f"Card: Which word for {kit_names.COMMAND_PREFIX}design?", card)
        self.assertIn("`decide-question`", card)
        for word in ("open", "current-status", "park", "commit", "go-ahead"):
            with self.subTest(word=word):
                out = self.ok("design", word)
                self.assertTrue(out.startswith("Design topics (2). Name one: `design "), out)
                self.assertNotIn("Refused", out)
        self.assertEqual((self.root / PROJECT_DIR / "events.jsonl").read_bytes(), log)
        # An unknown sub-word is still refused, and a new topic still needs its end state.
        self.assertIn("Refused: design takes", self.no("design", "sample-word"))
        self.assertIn("needs its end state", self.no("design", "open", "third-topic"))


if __name__ == "__main__":
    unittest.main()
