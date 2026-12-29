"""The spec and feature reminder (C001, vault 2026-12-18 22:59-23:09), each place through its real command.

Inside the kit the unit is a spec; documents for outside readers say feature. The exact reminder prints in the
glossary words, in help, when a spec is started, on the spec's status page, in next steps, and where a spec meets
the document an outside reader gets (the report's note and the export's closing note), and never inside that
document. Synthetic names only."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, paths
from crav1_2.paths import spec_rel, system_rel
from crav1_2.system_notes import picture_body
from crav1_2.words import REMINDER
from known_support import SLUG, KnownCase
from ship_support import write
from support import temp_dir
from test_cli import run
from test_export import ExportSession
from test_glossary_words import MEANING
from test_reports import PICTURE, PLAN, SPEC

EXACT = "A feature is the capability the product gains, and a spec is the document that describes it."


class GlossaryWords(KnownCase):
    beside = False

    def test_the_reminder_is_the_exact_sentence(self):
        self.assertEqual(REMINDER, EXACT)

    def test_look_up_prints_the_reminder_once(self):
        for words in ((), ("retry", "window"), ("nightly", "cutoff"), ("as-file",)):
            with self.subTest(words=words):
                out = self.cli("glossary", "look-up", *words)
                self.assertEqual(out["text"].count(EXACT), 1)
        # The glossary page and its working copy stay the glossary: the reminder is printed, not written.
        self.assertNotIn(EXACT, (self.project / paths.GLOSSARY_LIST).read_text(encoding="utf-8"))
        self.assertNotIn(EXACT, (self.project / system_rel("glossary.md")).read_text(encoding="utf-8"))

    def test_research_terms_prints_the_reminder_once(self):
        preview = self.cli("glossary", "research", "cutoff", stdin=json.dumps({"meanings": [MEANING]}))
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["text"].count(EXACT), 1)
        done = self.cli("glossary", "research", "cutoff", "yes", stdin=json.dumps({"meanings": [MEANING]}))
        self.assertTrue(done["wrote"])
        self.assertEqual(done["text"].count(EXACT), 1)
        self.assertNotIn(EXACT, (self.project / system_rel("glossary.md")).read_text(encoding="utf-8"))
        nothing = self.cli("glossary", "research")
        self.assertEqual(nothing["text"].count(EXACT), 1)


class ReportNote(KnownCase):
    beside = False

    def test_the_report_note_has_the_reminder_and_the_report_says_feature(self):
        write(self.project, {spec_rel(SLUG): SPEC, spec_rel(SLUG, "plan.md"): PLAN,
                             system_rel("picture.md"): picture_body(PICTURE)})
        for depth in ("short", "full"):
            with self.subTest(depth=depth):
                out = self.cli("report", "feature", depth, SLUG)
                self.assertEqual(out["note"].count(EXACT), 1)
                self.assertNotIn(EXACT, out["report"])
                self.assertIn("feature", out["report"].lower())


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class ExportNote(ExportSession):
    def test_the_export_closing_note_has_the_reminder_and_the_files_do_not(self):
        support.make_2_0_spec(self.root, "partner-feed", (support.V2 / names.ENGINE_PACKAGE / "templates" /
                                                          "spec.md").read_text(encoding="utf-8"))
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "sample spec"], cwd=self.root, check=True)
        for words in (("design", "sample-topic", "as-md"), ("spec", "partner-feed", "as-ears")):
            with self.subTest(words=words):
                out = self.ok("export", *words, "yes", "plain")
                self.assertEqual(out.count(EXACT), 1)
        exported = [*(self.root / names.DESIGN_DIR).rglob("*.md"), *self.downloads.iterdir()]
        self.assertTrue(exported)
        for path in exported:
            self.assertNotIn(EXACT, path.read_text(encoding="utf-8", errors="replace"))


class KeptPlaces(unittest.TestCase):
    """The places built before stay: help, next steps, spec start and the status page."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        for args in (["init", "-q", "-b", "main"], ["config", "user.name", "tester"],
                     ["config", "user.email", "tester@example.com"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        self.assertEqual(run(self.root, "init").returncode, 0)

    def text(self, *words: str, stdin: str | None = None) -> dict:
        done = run(self.root, *words, stdin=stdin)
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        return json.loads(done.stdout)

    def test_help_next_step_spec_start_and_status_page(self):
        for words in (("guide", "skills"), ("guide", "names"), ("guide", "next")):
            with self.subTest(words=words):
                self.assertIn(EXACT, self.text(*words)["text"])
        body = {"sentence": "Person B gets the weekly file.", "title": "Person B weekly file",
                "answers": [{"question": "Which window does person B use?", "answer": "The Monday window."}],
                "sections": {"Goals": [{"text": "Send the file in the Monday window.", "from": [1]}]}}
        started = self.text("spec", "new-spec", "partner-feed", "yes", stdin=json.dumps(body))
        self.assertTrue(started["text"].startswith(EXACT))
        self.assertEqual(run(self.root, "view").returncode, 0)
        status = (self.root / spec_rel("partner-feed", "status.md")).read_text(encoding="utf-8")
        self.assertEqual(status.count(EXACT), 1)
        self.assertNotIn(EXACT, (self.root / spec_rel("partner-feed")).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
