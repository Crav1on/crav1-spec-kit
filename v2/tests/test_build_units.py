"""build stop and build split (2.0.0-alpha.23, decision N), and the unit status after them, in both setups."""

from __future__ import annotations

import unittest

from build_support import OPEN_ITEMS, SAMPLE, SLUG, BuildCase, raw, write
from support import SPECS

from crav1_2 import handover
from crav1_2 import view_model as vm
from crav1_2.build_plan import build_word
from crav1_2.claims import ordered_events
from crav1_2.paths import PROJECT_DIR
from crav1_2.ship_git import commit_command


class Units(BuildCase):
    beside = False

    def status(self, handle: str) -> dict:
        state = self.state()
        return handover.unit_statuses(state, ordered_events(self.project))[self.task(handle)]

    def stop(self, handle: str, reason: str, *extra: str, text: str = OPEN_ITEMS) -> dict:
        return self.call(build_word, "stop", SLUG, handle, "reason", reason, "handover-file",
                         self.handover_file(text, f"{handle}-{reason}.md"), *extra)

    def test_stop_for_each_reason_and_the_status_after(self):
        self.assertEqual(self.status("T1")["word"], "not started")
        for reason in handover.STOP_REASONS:
            before = self.log_bytes()
            preview = self.stop("T1", reason)
            self.assertFalse(preview["wrote"])
            self.assertEqual(self.log_bytes(), before)
            out = self.stop("T1", reason, "yes")
            self.assertEqual(out["appended"], ["verify.recorded"])
            recorded = self.of("verify.recorded")[-1]
            self.assertEqual((recorded["result"], recorded["how"]), ("unverified", f"stopped: {reason}"))
            self.assertEqual(recorded["handover"], OPEN_ITEMS.rstrip("\n"))
            self.assertEqual(self.status("T1")["text"], f"stopped: {reason}")
        self.assertIn("build split", out["ending"])

    def test_needs_yes_is_waiting_with_the_item_card_and_the_yes_to_record(self):
        # C046: needs_yes is waiting, not blocked; with no approval item the card offers write the item or leave it.
        out = self.stop("T1", "needs_yes", "yes")
        self.assertIn("Waiting, not blocked: T1 needs a person's yes", out["text"])
        self.assertIn("**write the item** (Recommended)", out["text"])
        self.assertIn("**leave it**", out["text"])
        self.assertIn(f"`question draft {SLUG} as-mail`", out["ending"])
        self.assertIn(f"`question approval {SLUG} request \"<role>\" holds T1`", out["ending"])
        # With an approval that holds the task, Waiting names that person's yes and Run next records it.
        from crav1_2.ids import new_id
        from crav1_2.repo import append_events
        from crav1_2.ship_git import event

        slice_id = self.state()["tasks"][self.task("T1")]["slice"]
        append_events(self.project, [event("approval.requested", {"approval": new_id("approval"),
                                                                  "role": "security lead",
                                                                  "holds": [self.task("T1")], "slice": slice_id})])
        again = self.stop("T1", "needs_yes", "yes")
        self.assertIn("Waiting, not blocked: T1 waits for the yes of security lead.", again["text"])
        self.assertNotIn("write the item", again["text"])
        self.assertIn(f"`question approval {SLUG}`", again["ending"])

    def test_built_then_stopped_then_built_again(self):
        write(self.code, {"src/app.py": "print('one')\n"})
        self.call(commit_command,SLUG, "files", "src/app.py", "message", "T1", "tasks", "T1",
                  "handover-file", self.handover_file(), "yes")
        self.assertEqual(self.status("T1")["word"], "built")
        self.stop("T1", "needs_fix", "yes")
        self.assertEqual(self.status("T1")["text"], "stopped: needs_fix")
        write(self.code, {"src/app.py": "print('two')\n"})
        self.call(commit_command,SLUG, "files", "src/app.py", "message", "T1 again", "tasks", "T1",
                  "handover-file", self.handover_file(OPEN_ITEMS, "open.md"), "yes")
        self.assertEqual(self.status("T1")["text"], "stopped: open items")
        self.as_person("tester", [raw("task.ticked", {"task": self.task("T1"), "seen": "host"})])
        self.assertEqual(self.status("T1")["word"], "done")

    def test_stop_refusals(self):
        self.assertIn("not a stop reason", self.refused(build_word, "stop", SLUG, "T1", "reason", "tired",
                                                        "handover-file", self.handover_file(), "yes"))
        self.assertIn("not a task of", self.refused(build_word, "stop", SLUG, "T9", "reason", "failed",
                                                    "handover-file", self.handover_file(), "yes"))
        inside = self.project / "handover.md"
        inside.write_text(SAMPLE, encoding="utf-8")
        self.assertIn("never committed", self.refused(build_word, "stop", SLUG, "T1", "reason", "failed",
                                                      "handover-file", str(inside), "yes"))
        inside.unlink()
        self.as_person("tester", [raw("task.ticked", {"task": self.task("T2"), "seen": "host"})])
        self.assertIn("done", self.refused(build_word, "stop", SLUG, "T2", "reason", "failed", "handover-file",
                                           self.handover_file(), "yes"))
        self.assertIn("handover-file", self.refused(build_word, "stop", SLUG, "T1", "reason", "failed", "yes"))

    def test_split_moves_the_waits_and_removes_the_old_task(self):
        self.stop("T2", "overrun", "yes")
        old_t2, t3 = self.task("T2"), self.task("T3")
        before = self.log_bytes()
        preview = self.call(build_word, "split", SLUG, "T2", "into", "Check the header rows", "Check the body rows")
        self.assertFalse(preview["wrote"])
        self.assertIn("T3 will wait on T5", preview["text"])
        self.assertEqual(self.log_bytes(), before)
        out = self.call(build_word, "split", SLUG, "T2", "into", "Check the header rows", "Check the body rows", "yes")
        self.assertEqual(out["appended"], ["task.created", "task.created", "task.changed", "task.removed"])
        created = self.of("task.created")[-2:]
        self.assertEqual([item["label"] for item in created], ["Check the header rows", "Check the body rows"])
        self.assertNotIn("after_tasks", created[0])  # T2 itself waited on nothing
        self.assertEqual(created[1]["after_tasks"], [created[0]["task"]])
        self.assertEqual(self.of("task.changed")[-1], {"task": t3, "after_tasks": [created[1]["task"]]})
        self.assertEqual(self.of("task.removed")[-1], {"task": old_t2, "replaced_by": created[0]["task"]})
        state = self.state()
        self.assertEqual(state["tasks"][t3]["after_tasks"], [created[1]["task"]])
        word, why = vm.task_state(state, state["tasks"][old_t2], vm.task_handles(state))
        self.assertEqual((word, why), ("removed", "replaced by T4"))
        # The tasks view rebuilds from the log with the new tasks in it.
        view = (self.project / SPECS / SLUG / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("Check the body rows", view)
        self.ok_in(self.project, "rebuild-views")

    def test_split_keeps_the_old_waits_on_the_first_new_task(self):
        out = self.call(build_word, "split", SLUG, "T3", "into", "Report part one", "Report part two", "yes")
        first = self.of("task.created")[-2]
        self.assertEqual(first["after_tasks"], [self.of("task.created")[1]["task"]])
        self.assertEqual(out["moved"], [])

    def test_split_refusals(self):
        self.assertIn("two or more", self.refused(build_word, "split", SLUG, "T2", "into", "Only one", "yes"))
        self.assertIn("repeats", self.refused(build_word, "split", SLUG, "T2", "into", "Same", "same", "yes"))
        self.assertIn("already has", self.refused(build_word, "split", SLUG, "T2", "into", "Add the nightly import",
                                                  "Other", "yes"))
        self.as_person("tester", [raw("task.ticked", {"task": self.task("T3"), "seen": "host"})])
        self.assertIn("done", self.refused(build_word, "split", SLUG, "T3", "into", "A", "B", "yes"))
        write(self.code, {"src/app.py": "print('one')\n"})
        self.call(commit_command,SLUG, "files", "src/app.py", "message", "T1", "tasks", "T1",
                  "handover-file", self.handover_file(), "yes")
        self.assertIn("is built", self.refused(build_word, "split", SLUG, "T1", "into", "A", "B", "yes"))

    def test_the_command_line_words(self):
        out = self.ok("build", "stop", SLUG, "T1", "reason", "blocked", "handover-file", self.handover_file(), "yes")
        self.assertTrue(out["wrote"])
        self.assertTrue((self.project / PROJECT_DIR / "events.jsonl").is_file())
        self.assertIn("build takes a word", self.cli_refused("build", "nothing"))


class UnitsBeside(Units):
    beside = True


if __name__ == "__main__":
    unittest.main()
