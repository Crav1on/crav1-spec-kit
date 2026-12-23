"""The design proposal export (2.0.0-alpha.44, A11 D7, log 12-18 18:21, decision 48).

``/crav1-2-design export-proposal <topic>`` runs ``export proposal <topic> [yes]``: a short proposal for decision
makers outside the team and a technical one, each saying what, why, and what it mitigates or enables. Both ``.md``
files go to ``<design>/<topic>/exports/<YYYY-MM-DD>-short.md`` and ``-technical.md``; their ``.pdf`` and ``.docx``
go to the Downloads folder. Both say feature and pass the shared posted-text check. Synthetic fixtures only.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import unittest

import support
from crav1_2 import names, words
from crav1_2.review_post import feature_problems, plain_problems
from test_export import TODAY, TOPIC, ExportSession, git

EXPORTS = f"{TOPIC}/exports"
SHORT = f"{EXPORTS}/{TODAY}-short.md"
TECHNICAL = f"{EXPORTS}/{TODAY}-technical.md"
BINARIES = sorted(f"sample-topic-{TODAY}-{kind}{suffix}" for kind in ("short", "technical")
                  for suffix in (".pdf", ".docx"))


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class ProposalExport(ExportSession):
    def setUp(self):
        super().setUp()
        self.ask("Which region pair does the failover use?")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "open question")

    def export(self, *more: str) -> str:
        return self.ok("export", "proposal", "sample-topic", *more, "plain")

    def test_short_and_technical_md_in_exports(self):
        preview = self.export()
        self.assertIn("Would write 6 files:", preview)
        self.assertIn(f"`{words.command('design', 'export-proposal', 'sample-topic', 'yes')}`", preview)
        self.assertFalse((self.root / TOPIC).exists())
        self.export("yes")
        short = (self.root / SHORT).read_text(encoding="utf-8")
        technical = (self.root / TECHNICAL).read_text(encoding="utf-8")
        self.assertTrue(short.startswith("# Proposal: the sample topic feature\n"))
        self.assertTrue(technical.startswith("# Technical proposal: the sample topic feature\n"))
        for text in (short, technical):
            self.assertIn("## What\n", text)
            self.assertIn("Nobody owns patching a self-hosted gateway.", text)  # the why
        self.assertIn("## What it enables and what it mitigates\n", short)
        self.assertIn("- Mitigates, over self-hosted gateway: Nobody owns patching a self-hosted gateway.", short)
        self.assertIn("1 question is still open", short)
        self.assertIn("- Options weighed: Managed gateway, Self-hosted gateway.", technical)
        self.assertIn("- Which region pair does the failover use? (asked of platform owner)", technical)
        self.assertEqual(sorted(path.name for path in self.downloads.iterdir()), BINARIES)
        # A second run the same day takes the next free name; nothing is written over.
        self.export("yes")
        self.assertTrue((self.root / f"{EXPORTS}/{TODAY}-short-2.md").is_file())

    def test_no_binary_staged(self):
        before = self.lines()
        self.export("yes")
        self.assertEqual(sorted(self.status()), sorted([SHORT, TECHNICAL]))
        self.assertTrue(all(path.endswith(".md") for path in self.status()))
        self.assertEqual(git(self.root, "diff", "--cached", "--name-only"), "")
        git(self.root, "add", "-A")
        staged = git(self.root, "diff", "--cached", "--name-only").split()
        self.assertEqual(sorted(staged), sorted([SHORT, TECHNICAL]))
        self.assertEqual([name for name in staged if name.endswith((".pdf", ".docx"))], [])
        self.assertEqual(self.lines(), before)  # no event

    def test_note_names_downloads_paths(self):
        note = self.export("yes")
        for name in BINARIES:
            path = self.downloads / name
            self.assertIn(f"- [{name}]({path.resolve().as_uri()}) · `{path}` (Downloads, outside git)", note)
        for rel in (SHORT, TECHNICAL):
            self.assertIn(f"({(self.root / rel).resolve().as_uri()}) · `{rel}` (in git, not staged)", note)
        self.assertIn("outside git on purpose", note)
        self.assertIn("Run next: nothing needed now.", note)

    def test_short_proposal_passes_posted_text_check_and_says_feature(self):
        self.export("yes")
        for rel in (SHORT, TECHNICAL):
            text = (self.root / rel).read_text(encoding="utf-8")
            with self.subTest(rel=rel):
                self.assertEqual(plain_problems(text), [])
                self.assertEqual(feature_problems(text, "sample topic"), [])
                checked = subprocess.run(
                    [sys.executable, "-X", "utf8", "-m", "crav1_2", "review", "plain", "feature", "sample topic"],
                    cwd=self.root, input=text, text=True, capture_output=True,
                    env={**__import__("os").environ, "PYTHONPATH": str(support.V2)})
                self.assertEqual(checked.returncode, 0, checked.stderr)
                for word in ("spec", names.SKILL_PREFIX, names.PROJECT_DIR, names.DESIGN_DIR, "D-", "ST-"):
                    self.assertNotIn(word, text)
        # A line that would name a task handle is left out and counted, never posted; "spec" is worded "feature".
        self.decide(question="Who runs T12 for the gateway", options=["Platform", "Product"], chosen="Platform",
                    why="The platform team runs the spec gateway.")
        note = self.export("yes")
        self.assertIn("left out: ", note)
        again = (self.root / f"{EXPORTS}/{TODAY}-short-2.md").read_text(encoding="utf-8")
        self.assertNotIn("T12", again)
        self.assertIn("The platform team runs the feature gateway.", again)
        self.assertEqual(plain_problems(again), [])

    def test_nothing_else_written_in_topic_folder(self):
        before = support.snapshot(self.root)
        self.export("yes")
        after = support.snapshot(self.root)
        changed = sorted(rel for rel in after if before.get(rel) != after[rel])
        self.assertEqual(changed, sorted([SHORT, TECHNICAL]))
        self.assertEqual([rel for rel in before if rel not in after], [])
        self.assertEqual(sorted(path.relative_to(self.root / TOPIC).as_posix()
                                for path in (self.root / TOPIC).rglob("*")),
                         ["exports", f"exports/{TODAY}-short.md", f"exports/{TODAY}-technical.md"])


if __name__ == "__main__":
    unittest.main()
