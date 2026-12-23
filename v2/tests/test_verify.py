"""verify show, record and next, and the verify.md view (2.0.0-alpha.24; C099, C101), in both setups.

The slice has three tasks, T3 after T2, recorded on ``feat/<slug>``. A task is built with ``ship commit ...
handover-file`` as the alpha.23 worker does; verify rows are ``verify.recorded`` events.
"""

from __future__ import annotations

import unittest

from build_support import OPEN_ITEMS, SAMPLE, SLUG, BuildCase, raw, write

from crav1_2 import event_types, schema
from crav1_2.build_plan import build_word
from crav1_2.names import COMMAND_PREFIX
from crav1_2.paths import spec_rel
from crav1_2.ship_git import commit_command
from crav1_2.verify import verify_word

SPEC = """# Feed intake

## Acceptance checks

- [ ] A nightly file is imported
- [ ] The rows are counted
- [x] An empty file is reported

### AC4: The import is reported
Given a finished import
When the report runs
Then it names the row count
"""


class VerifyCase(BuildCase):
    beside = False

    def build(self, handle: str, text: str = SAMPLE) -> str:
        """Build one task as the worker does; the short hash of its commit."""
        self.builds = getattr(self, "builds", 0) + 1
        write(self.code, {f"src/{handle.lower()}.py": f"print('{handle} {self.builds}')\n"})
        self.call(commit_command,SLUG, "files", f"src/{handle.lower()}.py", "message", f"Build {handle}",
                  "tasks", handle, "handover-file", self.handover_file(text, f"{handle}.md"), "yes")
        return self.head()

    def head(self) -> str:
        return self.of("commit.created")[-1]["commit"][:7]

    def verify(self, *words: str) -> dict:
        return self.call(verify_word, *words)

    def record(self, handle: str, result: str, how: str) -> dict:
        return self.verify("record", SLUG, handle, result, "how", how, "yes")

    def proof(self, handle: str, commit: str) -> str:
        return f"`python3 -m unittest tests.test_{handle.lower()}` passed on {self.branch} {commit}"

    def statuses(self) -> dict[str, str]:
        return {row["handle"]: row["text"] for row in self.verify("show", SLUG)["tasks"]}


class Show(VerifyCase):
    def test_each_status_word(self):
        self.assertEqual(self.statuses(), {"T1": "not built", "T2": "not built", "T3": "waiting"})
        waiting = next(row for row in self.verify("show", SLUG)["tasks"] if row["handle"] == "T3")
        self.assertEqual(waiting["notes"], ["waits on T2 (not built)"])
        one = self.build("T1")
        self.assertEqual(self.statuses()["T1"], "claimed done, unverified")
        self.record("T1", "verified", self.proof("T1", one))
        self.assertEqual(self.statuses()["T1"], "verified")
        two = self.build("T2")
        self.assertEqual(self.statuses()["T3"], "not built")
        self.record("T2", "failed", self.proof("T2", two))
        self.assertEqual(self.statuses()["T2"], "failed")
        self.record("T2", "unverified", "`python3 -m unittest tests.test_t2` could not run")
        self.assertEqual(self.statuses()["T2"], "claimed done, unverified")

    def test_a_downstream_task_keeps_its_status_and_names_the_failed_one(self):
        self.build("T2")
        three = self.build("T3")
        self.record("T2", "failed", "`python3 -m unittest tests.test_t2` failed")
        self.record("T3", "verified", self.proof("T3", three))
        rows = {row["handle"]: row for row in self.verify("show", SLUG)["tasks"]}
        self.assertEqual(rows["T3"]["status"], "verified")
        self.assertEqual(rows["T3"]["notes"], ["depends on T2 (failed)"])
        self.assertIn("depends on T2 (failed)", self.verify("show", SLUG)["text"])

    def test_stopped_is_a_stop_not_a_verify_result(self):
        self.call(build_word, "stop", SLUG, "T1", "reason", "needs_fix", "handover-file",
                  self.handover_file(OPEN_ITEMS, "stop.md"), "yes")
        self.assertEqual(self.statuses()["T1"], "stopped: needs_fix")
        # A later build commit makes it built again: claimed done, unverified.
        self.build("T1")
        self.assertEqual(self.statuses()["T1"], "claimed done, unverified")
        # A build commit after a verify row makes the row old.
        self.record("T1", "verified", self.proof("T1", self.head()))
        self.build("T1")
        self.assertEqual(self.statuses()["T1"], "claimed done, unverified")

    def test_tldr_lines_full_table_and_branch(self):
        one = self.build("T1")
        self.record("T1", "verified", self.proof("T1", one))
        out = self.verify("show", SLUG)
        self.assertIn("TL;DR: 1 verified (T1); 1 not built (T2); 1 waiting (T3).", out["text"])
        for line in out["text"].splitlines():
            self.assertLessEqual(len(line), 120, line)
        full = self.verify("show", SLUG, "full")["text"]
        self.assertIn("| Task | Status | Unit | How | Date | Notes |", full)
        self.assertIn("| T1 Add the nightly import | verified | done |", full)  # ticked at verify (alpha.38)
        self.assertEqual(len(self.verify("show", SLUG, "branch", self.branch)["tasks"]), 3)
        self.assertIn("no task of", self.refused(verify_word, "show", SLUG, "branch", "feat/other"))
        self.assertTrue(out["ending"].startswith("Run next:"))

    def test_changes_since_the_last_row_acceptance_with_no_task_and_dropped_rows(self):
        out = self.verify("show", SLUG)
        self.assertIn("the slice has no spec.md", out["text"])
        one = self.build("T1")
        self.record("T1", "verified", self.proof("T1", one))
        self.ok_in(self.project, "task-add", SLUG, "Count the rows (A2)", "yes")
        self.as_person("tester", [raw("item.renamed", {"item": self.task("T2"), "label": "Check the rows"})])
        (self.project / spec_rel(SLUG)).write_text(SPEC, encoding="utf-8")
        out = self.verify("show", SLUG)
        self.assertEqual(out["changed"][0], "tasks: added T4; renamed T2")
        self.assertIn("spec: spec.md has edits not committed", out["changed"])
        self.assertEqual(out["no_task"], ["A1", "A3", "AC4"])
        self.assertIn("Acceptance with no task: A1 A nightly file is imported;", out["text"])
        two = self.build("T2")
        self.record("T2", "verified", self.proof("T2", two))
        self.as_person("tester", [raw("task.removed", {"task": self.task("T2")})])
        out = self.verify("show", SLUG)
        self.assertEqual(out["dropped"], ["T2"])
        self.assertNotIn("T2", [row["handle"] for row in out["tasks"]])
        self.assertIn("Rows dropped from the counts", out["text"])

    def test_read_only_words_leave_the_log_and_trees_alone(self):
        self.build("T1")
        before, trees = self.log_bytes(), self.trees()
        for words in (("show", SLUG), ("show", SLUG, "full"), ("next", SLUG)):
            self.verify(*words)
            self.ok("verify", *words)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), trees)
        self.assertIn("only reads", self.refused(verify_word, "show", SLUG, "yes"))
        self.assertIn("verify takes a word", self.refused(verify_word, "look", SLUG))


class Record(VerifyCase):
    def test_refusals(self):
        one = self.build("T1")
        good = self.proof("T1", one)
        cases = {
            "how is empty": ("T1", "verified", ""),
            "at most 300": ("T1", "verified", "`make test` " + "x" * 300),
            "must name a command or a file": ("T1", "verified", "it works now"),
            "not a task of": ("T9", "verified", good),
            "nothing to verify": ("T2", "verified", "`make test` passed"),
            "names the branch and the commit": ("T1", "verified", "`make test` passed"),
            "build stop": ("T1", "unverified", "stopped: needs_fix in `make test`"),
        }
        for said, (handle, result, how) in cases.items():
            with self.subTest(said=said):
                self.assertIn(said, self.refused(verify_word, "record", SLUG, handle, result, "how", how, "yes"))
        self.as_person("tester", [raw("task.removed", {"task": self.task("T3")})])
        self.assertIn("removed", self.refused(verify_word, "record", SLUG, "T3", "failed", "how", good, "yes"))
        self.assertIn("verify record", self.refused(verify_word, "record", SLUG, "T1", "passed", "how", good))

    def test_preview_writes_nothing_then_yes_appends_one_row_and_a_repeat_appends_nothing(self):
        one = self.build("T1")
        how = self.proof("T1", one)
        before = self.log_bytes()
        preview = self.verify("record", SLUG, "T1", "verified", "how", how)
        self.assertFalse(preview["wrote"])
        self.assertIn("Would record T1 as verified", preview["text"])
        self.assertEqual(self.log_bytes(), before)
        done = self.record("T1", "verified", how)
        self.assertEqual(done["appended"], ["verify.recorded", "task.ticked"])
        self.assertEqual(self.of("verify.recorded")[-1], {"task": self.task("T1"), "result": "verified", "how": how})
        # A task ticks when it is verified (2.0.0-alpha.38, owner decision point 6).
        self.assertTrue(self.state()["tasks"][self.task("T1")]["done"])
        self.assertEqual(self.of("task.ticked"), [{"task": self.task("T1"), "seen": "verify"}])
        self.assertIn("Would record T1 as verified: " + how + "; T1 ticks done (verified)", preview["text"])
        after = self.log_bytes()
        again = self.record("T1", "verified", how)
        self.assertFalse(again["wrote"])
        self.assertIn("Nothing new to record", again["text"])
        self.assertEqual(self.log_bytes(), after)

    def test_failed_may_be_recorded_for_any_task_of_the_slice(self):
        self.record("T2", "failed", "`python3 -m unittest tests.test_t2` failed: no build yet")
        self.assertEqual(self.statuses()["T2"], "failed")

    def test_the_log_stays_readable_by_an_alpha_23_engine(self):
        one = self.build("T1")
        self.record("T1", "verified", self.proof("T1", one))
        self.record("T1", "failed", "`python3 -m unittest tests.test_t1` failed")
        for event in self.events():
            self.assertIn(event["type"], event_types.TYPES)
            schema.validate_event(event)
        for data in self.of("verify.recorded"):
            self.assertLessEqual(set(data), {"task", "result", "how", "handover"})


class Next(VerifyCase):
    def next(self) -> dict:
        return self.verify("next", SLUG)

    def test_each_state_and_the_order(self):
        out = self.next()
        self.assertEqual(out["text"], "Result: 2 not built (T1, T2); 1 waiting (T3).\n")
        self.assertIn(f"`{COMMAND_PREFIX}build build-branch {SLUG} {self.branch}`", out["ending"])
        self.assertIn("Waiting: T3 Report the import result: waits on T2 (not built)", out["ending"])
        one = self.build("T1")
        out = self.next()
        self.assertIn(f"Fix T1 (claimed done, unverified)", out["ending"])
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG} T1`", out["ending"])
        two = self.build("T2")
        self.record("T2", "failed", self.proof("T2", two))
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG} T1`", self.next()["ending"])  # first in the order
        self.record("T1", "verified", self.proof("T1", one))
        out = self.next()
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG} T2`", out["ending"])
        self.assertTrue(out["text"].startswith("Result: 1 verified (T1); 1 not merged yet (T1)"))
        self.record("T2", "verified", self.proof("T2", two))
        self.assertIn(f"`{COMMAND_PREFIX}build build-branch {SLUG} {self.branch}`", self.next()["ending"])
        three = self.build("T3")
        self.record("T3", "verified", self.proof("T3", three))
        out = self.next()
        self.assertIn(f"`{COMMAND_PREFIX}ship open-pr {SLUG}`", out["ending"])
        self.assertIn("Waiting: T1 Add the nightly import: verified and ticked; its pull request is not merged yet",
                      out["ending"])
        branch = self.state()["branches"]
        bid = next(iter(branch))
        pr = raw("pr.opened", {"pr": "pr_01KAAAAAAAAAAAAAAAAAAAAAAA", "number": 7, "branch": bid, "into": "main"})
        merged = raw("pr.merged", {"pr": "pr_01KAAAAAAAAAAAAAAAAAAAAAAA", "commit": "a" * 40,
                                   "on": "2026-12-16T10:00:00Z", "seen": "host"})
        self.as_person("tester", [pr, merged])
        out = self.next()
        self.assertEqual(out["ending"], "Run next: Nothing needed now.\n")
        for state in (out,):
            self.assertNotIn("verify show", state["ending"])  # never verify again as the next step
        ticked = len(self.of("task.ticked"))
        self.next()
        self.assertEqual(len(self.of("task.ticked")), ticked)  # next never ticks; verify record did, seen verify
        self.assertEqual({row["seen"] for row in self.of("task.ticked")}, {"verify"})


class View(VerifyCase):
    def test_verify_md_shows_statuses_counts_and_units(self):
        one = self.build("T1")
        self.build("T2")
        self.record("T1", "verified", self.proof("T1", one))
        self.record("T2", "failed", "`python3 -m unittest tests.test_t2` failed")
        text = (self.project / spec_rel(SLUG, "verify.md")).read_text(encoding="utf-8")
        self.assertIn("TL;DR: 1 verified (T1); 1 failed (T2); 1 not built (T3).", text)
        self.assertIn("| Task | Result | How | Date | Status | Unit |", text)
        self.assertIn(f"| T1 Add the nightly import | verified | {self.proof('T1', one)} |", text)
        self.assertIn("| verified | done |", text)  # ticked at verify (alpha.38)
        self.assertIn("| not built; depends on T2 (failed) | not started |", text)
        self.assertNotIn("Next:", text)

    def test_views_on_no_hand_edit_card_and_an_old_view_is_rebuilt(self):
        self.ok_in(self.project, "view")
        one = self.build("T1")
        self.record("T1", "verified", self.proof("T1", one))
        out = self.ok("verify", "show", SLUG)
        self.assertNotIn("hand_edits", out)
        rel = self.project / spec_rel(SLUG, "verify.md")
        lines = rel.read_text(encoding="utf-8").splitlines()
        old = "\n".join(lines[:2] + ["# Verify: feed intake", "", "| Task | Result | How | Date |",
                                     "| --- | --- | --- | --- |"]) + "\n"
        rel.write_text(old, encoding="utf-8")
        out = self.ok("verify", "show", SLUG)
        self.assertNotIn("hand_edits", out)
        self.assertIn("| Status | Unit |", rel.read_text(encoding="utf-8"))

    def view_text(self) -> str:
        return (self.project / spec_rel(SLUG, "verify.md")).read_text(encoding="utf-8")

    def no_task_lines(self, text: str) -> list[str]:
        return [line for line in text.splitlines() if line.startswith("Acceptance with no task:")]

    def test_verify_md_lists_the_acceptance_with_no_task_as_verify_show_does(self):
        (self.project / spec_rel(SLUG)).write_text(SPEC, encoding="utf-8")
        self.ok_in(self.project, "task-add", SLUG, "Count the rows (A2)", "yes")
        self.ok_in(self.project, "view")
        text = self.view_text()
        shown = self.no_task_lines(self.verify("show", SLUG)["text"])
        self.assertEqual(shown, ["Acceptance with no task: A1 A nightly file is imported; A3 An empty file is "
                                 "reported; AC4 The import is reported."])
        self.assertEqual(self.no_task_lines(text), shown)
        lines = text.splitlines()
        at = lines.index(shown[0])
        self.assertTrue(lines[at - 2].startswith("TL;DR: "))
        self.assertEqual(lines[at + 2], "| Task | Result | How | Date | Status | Unit |")
        self.assertNotIn("Next:", text)
        # Rebuilt twice, the same bytes.
        again = self.ok_in(self.project, "view")
        self.assertNotIn(spec_rel(SLUG, "verify.md"), again["wrote"])
        self.assertEqual(self.view_text(), text)
        # Every item named by a task: no line, in the view or in verify show.
        self.ok_in(self.project, "task-add", SLUG, "Cover A1, A3 and AC4", "yes")
        self.ok_in(self.project, "view")
        self.assertEqual(self.no_task_lines(self.view_text()), [])
        self.assertEqual(self.no_task_lines(self.verify("show", SLUG)["text"]), [])

    def test_no_spec_md_keeps_the_view_as_it_was(self):
        self.ok_in(self.project, "view")
        lines = self.view_text().splitlines()
        self.assertEqual(self.no_task_lines("\n".join(lines)), [])
        at = next(index for index, line in enumerate(lines) if line.startswith("TL;DR: "))
        self.assertEqual(lines[at + 1:at + 3], ["", "| Task | Result | How | Date | Status | Unit |"])

    def test_the_acceptance_line_is_never_a_hand_edit(self):
        self.ok_in(self.project, "view")
        (self.project / spec_rel(SLUG)).write_text(SPEC, encoding="utf-8")
        out = self.ok("verify", "show", SLUG)  # the first command after spec.md is written
        self.assertNotIn("hand_edits", out)
        self.assertEqual(len(self.no_task_lines(self.view_text())), 1)
        one = self.build("T1")
        self.record("T1", "verified", self.proof("T1", one))
        out = self.ok("verify", "show", SLUG)
        self.assertNotIn("hand_edits", out)
        # spec.md changes after the view was written: rebuilt, not a hand edit.
        (self.project / spec_rel(SLUG)).write_text(SPEC.replace("The rows are counted", "The rows add up"),
                                                   encoding="utf-8")
        out = self.ok("verify", "show", SLUG)
        self.assertNotIn("hand_edits", out)
        self.assertIn("A2 The rows add up", self.view_text())
        self.assertEqual(self.no_task_lines(self.view_text()),
                         self.no_task_lines(self.verify("show", SLUG)["text"]))


class ShowBeside(Show):
    beside = True


class RecordBeside(Record):
    beside = True


class NextBeside(Next):
    beside = True


class ViewBeside(View):
    beside = True


if __name__ == "__main__":
    unittest.main()
