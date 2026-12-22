"""build change and the fix-item queue's nominated items (2.0.0-alpha.37; A6 D6 = A, A7 D3, C086, C103).

``build change`` builds a change under an existing spec, or writes a new one-sentence spec first through ``spec
new-spec``. A nominated finding from a replayed pull request review is listed and taken by ``fix-item`` (``verify
fix``), one fresh worker per item, and is never closed as fixed by a user word.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import test_review as pr_review
from build_support import SLUG, BuildCase

from crav1_2 import nominate, spec_new
from crav1_2.build_plan import build_word
from crav1_2.names import COMMAND_PREFIX
from crav1_2.paths import spec_rel
from crav1_2.verify import verify_word
from crav1_2.verify_fix import FIX_RULE

NEW = "export-names"


class BuildChange(BuildCase):
    def test_build_change_without_spec_writes_one_sentence_spec_first(self):
        change = "Exports keep long file names whole."
        before, trees = self.log_bytes(), self.trees()
        preview = self.call(build_word, "change", NEW, change)
        self.assertFalse(preview["wrote"])
        self.assertIn(f"No spec at {spec_rel(NEW)} yet.", preview["text"])
        self.assertIn(f"Would write the one-sentence spec {spec_rel(NEW)} first through spec new-spec", preview["text"])
        self.assertEqual((self.log_bytes(), self.trees()), (before, trees))
        done = self.call(build_word, "change", NEW, change, "yes")
        self.assertTrue(done["spec_written"])
        self.assertEqual(done["handle"], "T1")
        spec = (self.project / spec_rel(NEW)).read_text(encoding="utf-8")
        self.assertIn(change, spec)
        self.assertTrue(spec_new.is_2_0_spec(self.project, NEW))
        types = [event["type"] for event in self.events()]
        self.assertLess(types.index("note.added", len(types) - 4), types.index("task.created", len(types) - 2))
        slice_id = next(row["slice"] for row in self.of("slice.created") if row["slug"] == NEW)
        task = self.of("task.created")[-1]
        self.assertEqual((task["slice"], task["label"]), (slice_id, change))
        self.assertIn(f"`{COMMAND_PREFIX}build build-task {NEW} T1`", done["ending"])
        self.assertIn("spec slug", self.refused(build_word, "change", "Not A Slug", change, "yes"))

    def test_build_change_under_existing_spec(self):
        write_spec = self.project / spec_rel(SLUG)
        write_spec.parent.mkdir(parents=True, exist_ok=True)
        write_spec.write_text("# Feed intake\n\nThe nightly import.\n", encoding="utf-8")
        spec_before = write_spec.read_bytes()
        preview = self.call(build_word, "change", SLUG, "Log the row count")
        self.assertIn(f"Would add T4 Log the row count to the spec {SLUG}", preview["text"])
        done = self.call(build_word, "change", SLUG, "Log the row count", "yes")
        self.assertFalse(done["spec_written"])
        self.assertEqual(done["handle"], "T4")
        self.assertEqual(write_spec.read_bytes(), spec_before)  # the spec is not touched
        self.assertEqual([row["slug"] for row in self.of("slice.created")], [SLUG])
        self.assertEqual(self.of("task.created")[-1]["label"], "Log the row count")
        self.assertIn(f"`{COMMAND_PREFIX}build build-task {SLUG} T4`", done["ending"])
        self.assertIn("already has this task", self.refused(build_word, "change", SLUG, "Log the row count", "yes"))


class BuildChangeBeside(BuildChange):
    beside = True


class NominatedFinding(pr_review.ReviewCase):
    def test_nominated_finding_built_by_fix_item(self):
        # The replayed pull request review: one thread waits on the author.
        plan, _hosts = self.review(["open", "threads"], "fix-plan", "41")
        row = next(item for item in plan["rows"] if item["kind"] == "fix")
        before = self.log_bytes()
        added = nominate.nominate_word(self.project, ["add", "thread", row["text"], "spec", SLUG, "ref",
                                                     f"pull request 41, thread {row['thread']}", "yes", *self.where])
        self.assertEqual(len(self.log_bytes()) > len(before), True)
        listed = nominate.nominate_word(self.project, ["list", SLUG])
        self.assertEqual(listed["nominations"], [added["nomination"]])
        out = verify_word(self.project, ["fix", SLUG, *self.where])
        self.assertEqual(out["item"], added["handle"])
        self.assertEqual(out["queue"][-1], added["handle"])  # nominations come after the tasks
        self.assertIn(f"Fix F1: {added['handle']} ", out["text"])
        self.assertIn("(nominated thread)", out["text"])
        self.assertIn(f"Ref: pull request 41, thread {row['thread']}", out["text"])
        self.assertIn(f"Fix on: {pr_review.BRANCH}", out["text"])
        self.assertIn(FIX_RULE, out["text"])
        self.assertIn("One fresh worker per item", out["text"])
        self.assertIn("shared close-check (2.0.0-alpha.38)", out["text"])
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG}`", out["ending"])
        self.assertIn(f"1 item nominated: `{COMMAND_PREFIX}build fix-item {SLUG}`", out["ending"])
        named = verify_word(self.project, ["fix", SLUG, added["handle"], *self.where])
        self.assertEqual(named["item"], added["handle"])
        self.assertEqual([event for event in self.of_type("nomination.closed")], [])

    def of_type(self, kind: str) -> list[dict]:
        from crav1_2.events import load_jsonl  # noqa: PLC0415
        from crav1_2.paths import PROJECT_DIR  # noqa: PLC0415

        text = (self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        return [event for event in load_jsonl(text) if event["type"] == kind]


class NominatedFindingAzure(NominatedFinding):
    HOST = pr_review.AZ


if __name__ == "__main__":
    unittest.main()
