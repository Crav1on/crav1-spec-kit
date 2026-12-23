"""The report words in outside wording (2.0.0-alpha.42, C142, decision 10).

Six words: report-feature, report-change and report-build, each short and full. Each reads through the shared read.
A report says feature, never spec, carries no kit word, task handle, kit path or kit bookkeeping, and passes the
posted-text check with its positive feature check. It is printed in chat; nothing is written in git. Both setups;
synthetic names only.
"""

from __future__ import annotations

import re
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, reports, review_post
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.paths import spec_rel, system_rel
from crav1_2.repo import append_events
from crav1_2.system_notes import picture_body
from known_support import KnownCase, ev
from ship_support import SLUG, git, write
from support import V2, snapshot

SPEC = ("# Feed intake\n\n## Problem\n\nThe partner feed arrives late, so the morning numbers are wrong.\n\n"
        "## Users and journeys\n\n- Partner team: sends the feed every night.\n- Analysts: read the morning numbers.\n\n"
        "## Acceptance checks\n\n- A failed pull is tried again inside the retry window of 30 minutes.\n"
        "- The spec for this lives in `crav1/specs/feed-intake/spec.md` and T1 covers it.\n"
        "- The gateway keeps the feed until the store has it.\n- The analysts see the numbers by 07:00.\n\n"
        "## Constraints\n\n- No change to the partner's side.\n")
PLAN = "# Plan\n\n## Approach\n\nPull, retry, store.\n\n## Built pieces\n\n- Puller: fetches the feed.\n- Retrier: tries again.\n"
PICTURE = {"title": "System picture",
           "components": [{"name": "gateway", "what": "pulls the partner feed"}, {"name": "store", "what": "keeps it"}],
           "links": [{"from": "gateway", "to": "store", "how": "writes rows"}]}
CACHE = f"{names.PROJECT_DIR}/snapshot.json"
WORDS = [(kind, depth) for kind in reports.TYPES for depth in reports.DEPTHS]
SPEC_WORD = re.compile(r"(?<![\w-])(specs?|slices?|SoT)(?![\w-])", re.I)


class ReportsInside(KnownCase):
    beside = False

    def setUp(self):
        super().setUp()
        write(self.project, {spec_rel(SLUG): SPEC, spec_rel(SLUG, "plan.md"): PLAN,
                             system_rel("picture.md"): picture_body(PICTURE)})
        second = new_id("task")
        append_events(self.project, [
            ev("task.created", {"task": second, "slice": self.slice_id, "label": "Store the feed rows",
                                "after_tasks": [self.task]}),
            ev("verify.recorded", {"task": self.task, "result": "verified", "how": "ran the retry test"})])

    def report(self, kind: str, depth: str, *extra: str) -> dict:
        target = "feat/" + SLUG if kind == "change" else SLUG
        return reports.report_word(self.project, [kind, depth, target, *extra, *self.where])

    def test_report_says_feature_and_has_no_kit_words(self):
        for kind, depth in WORDS:
            with self.subTest(word=f"report-{kind} {depth}"):
                out = self.report(kind, depth)
                text = out["report"]
                self.assertEqual(out["text"], text)
                self.assertRegex(text, r"(?i)\bfeature\b")
                self.assertIsNone(SPEC_WORD.search(text), text)
                self.assertEqual(review_post.plain_problems(text), [], text)
                for bookkeeping in ("Run next", "Wrote", "Read-only", names.PROJECT_DIR, names.CONTENT_ROOT + "/",
                                    "FN-", "T1", "task_", "slice_", names.CONTENT_ROOT + ":"):
                    self.assertNotIn(bookkeeping, text, (kind, depth, bookkeeping))
                # No inline code span: only the Mermaid fences use backticks.
                self.assertIsNone(re.search(r"(?<!`)`[^`\n]+`(?!`)", text), text)
                # What the kit has to say goes to the user, outside the report.
                self.assertIn("shared read", out["note"])
                self.assertNotIn(out["note"].strip(), text)
        full = self.report("feature", "full")
        self.assertIn("The analysts see the numbers by 07:00.", full["report"])
        self.assertGreaterEqual(full["dropped"], 1)
        self.assertNotIn("covers it", full["report"])
        self.assertIn("left out", full["note"])
        self.assertTrue(full["sources"])
        # Through the engine word, as the skill runs it.
        shown = self.cli("report", "feature", "short", SLUG)
        self.assertIn("Feed intake", shown["report"])

    def test_report_passes_posted_text_check(self):
        for kind, depth in WORDS:
            with self.subTest(word=f"report-{kind} {depth}"):
                text = self.report(kind, depth)["report"]
                self.assertEqual(review_post.feature_problems(text, "Feed intake"), [], text)
                done = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "review", "plain", "feature",
                                       "Feed", "intake"], input=text, text=True, capture_output=True,
                                      cwd=self.project, env={"PYTHONPATH": str(V2), "PATH": "/usr/bin:/bin"},
                                      timeout=120)
                self.assertEqual(done.returncode, 0, done.stderr)
        # The positive check refuses text that names the capability without saying feature.
        self.assertTrue(review_post.feature_problems("# Feed intake: report\n\nIt pulls the feed.\n", "Feed intake"))
        self.assertTrue(review_post.feature_problems("It pulls the feed.\n"))
        with self.assertRaises(EngineError):
            review_post.check_plain("# Feed intake: report\n", "the report", feature="Feed intake")
        review_post.check_plain("# Feed intake: feature report\n", "the report", feature="Feed intake")
        # Without the feature word the shared check is as before.
        review_post.check_plain("It pulls the feed.\n", "the reply")

    def test_short_and_full_shapes(self):
        for kind in reports.TYPES:
            with self.subTest(kind=kind):
                short = self.report(kind, "short")["report"].splitlines()
                full = self.report(kind, "full")["report"].splitlines()
                self.assertTrue(short[0].startswith("# "))
                self.assertTrue(short[2].startswith("Verdict: "), short)
                self.assertFalse([line for line in short if line.startswith("## ")], short)
                self.assertLessEqual(len(short), 10, short)
                self.assertTrue(full[2].startswith("Verdict: "), full)
                self.assertGreaterEqual(len([line for line in full if line.startswith("## ")]), 2, full)
                self.assertGreater(len(full), len(short))
        feature = self.report("feature", "full")["report"]
        for heading in ("## Context (C4 level 1)", "## Containers (C4 level 2)", "## Components (C4 level 3)"):
            self.assertIn(heading, feature)
        self.assertEqual(feature.count("```mermaid"), 3)
        self.assertIn('p1["Partner team"] --> f["Feed intake feature"]', feature)
        self.assertIn("c1 -->|writes rows| c2", feature)
        # Level 3 only when the plan describes the built pieces.
        write(self.project, {spec_rel(SLUG, "plan.md"): "# Plan\n\n## Approach\n\nPull, retry, store.\n"})
        plain = self.report("feature", "full")["report"]
        self.assertNotIn("C4 level 3", plain)
        self.assertIn("## Containers (C4 level 2)", plain)
        # The build in dependency order: the store part comes after the one it waits on.
        build = self.report("build", "full")["report"]
        order = build.split("## Dependency order", 1)[1]
        self.assertLess(order.index("Keep the retry window in the gateway: built and checked"),
                        order.index("Store the feed rows"))
        self.assertIn("(after Keep the retry window in the gateway)", order)
        change = self.report("change", "full")["report"]
        self.assertIn("## What changed", change)
        self.assertIn("for the Feed intake feature", change)
        with self.assertRaises(EngineError):
            reports.report_word(self.project, ["playbook", "full", SLUG])

    def test_report_writes_nothing_in_git(self):
        before = snapshot(self.project)
        status = git(self.project, "status", "--porcelain")
        for kind, depth in WORDS:
            out = self.report(kind, depth)
            self.assertFalse(out["wrote"])
            self.assertIn("Nothing was written in git.", out["note"])
        self.cli("report", "build", "full", SLUG)
        after = snapshot(self.project)
        self.assertEqual({path for path in set(before) | set(after) if before.get(path) != after.get(path)} - {CACHE},
                         set())
        self.assertEqual(git(self.project, "status", "--porcelain"), status)
        # A saved copy goes outside the repository, and nothing else is written.
        outside = self.tmp / "downloads"
        outside.mkdir()
        saved = self.report("feature", "short", "save-copy", "to", str(outside))
        self.assertTrue(saved["wrote"])
        [path] = saved["saved"]
        self.assertTrue(path.startswith(str(outside)))
        self.assertRegex(path, rf"{SLUG}-report-feature-short-\d{{4}}-\d{{2}}-\d{{2}}\.md$")
        self.assertIn("file://", saved["note"])
        self.assertEqual(git(self.project, "status", "--porcelain"), status)
        with self.assertRaises(EngineError):
            self.report("feature", "short", "save-copy", "to", str(self.project))


class ReportsBeside(ReportsInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
