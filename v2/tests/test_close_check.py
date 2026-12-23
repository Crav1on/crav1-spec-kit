"""The shared close-check (2.0.0-alpha.38; owner decision 2026-12-21 point 6, C091, C093), in both setups.

A kept security finding and a full-fix bug nomination close through one function, once every task that links
them is both verified and merged. It runs after ship merge and after verify record, reads the current user's rows
through ``repo.by_user``, and is idempotent. GitHub host calls are replayed from host_fixtures.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import close_check, ids, ship_git
from crav1_2.generated import SECURITY_VIEW
from crav1_2.repo import append_events, show_state
from crav1_2.verify import verify_word
from host_replay import replay_many
from ship_support import SLUG, ShipCase, git, write
from test_ship_pr import GH_GREEN, GH_OPEN

HOW = "`python3 -m unittest tests.test_app` passed"


class CloseCheck(ShipCase):
    beside = False

    def setUp(self):
        super().setUp()
        # One task on the work branch and its pull request open, as the merge rules tests set it up.
        self.ok_in(self.project, "task-add", SLUG, "Add the import", "yes")
        git(self.code, "switch", "-q", "main")
        git(self.code, "branch", "-q", "-d", f"feat/{SLUG}")
        self.ok("ship", "branch", SLUG, "yes")
        write(self.code, {"src/app.py": "print('change')\n"})
        self.ok("commit", SLUG, "files", "src/app.py", "message", "Sample change", "and-push", "yes")
        body = self.tmp / "body.md"
        body.write_text("The change.\n", encoding="utf-8")
        self.ship(GH_OPEN, "pr", SLUG, "title", "Sample change", "body-file", str(body), "yes")

    def ship(self, pairs, *words):
        with replay_many(pairs) as fake:
            out = ship_git.ship_word(self.project, [*words, *self.where])
        return out, fake.hosts

    def security_finding(self) -> str:
        review, finding = ids.new_id("review"), ids.new_id("finding")
        append_events(self.project, [
            ship_git.event("review.ran", {"review": review, "check": "security", "target": "system",
                                          "agent": "sample-security-agent"}),
            ship_git.event("finding.recorded", {"finding": finding, "review": review, "severity": "major",
                                                "text": "The import reads a token from the query string",
                                                "state": "kept"})])
        self.ok_in(self.project, "task-add", SLUG, "T1", "links", ids.handle(finding), "yes")
        return finding

    def full_fix(self) -> str:
        nomination = ids.new_id("nomination")
        append_events(self.project, [ship_git.event("nomination.recorded", {
            "nomination": nomination, "kind": "bug", "text": "The import drops the last row",
            "cause": "the loop stops one row early", "evidence": "`python3 -m unittest tests.test_rows` fails",
            "fix": "full", "test": "tests/test_rows.py::test_last_row"})])
        self.ok_in(self.project, "task-add", SLUG, "T1", "links", ids.handle(nomination), "yes")
        return nomination

    def merge(self) -> dict:
        return self.ship(GH_GREEN, "merge", SLUG, "yes")[0]

    def verify(self, how: str = HOW) -> dict:
        return verify_word(self.project, ["record", SLUG, "T1", "verified", "how", how, "yes", *self.where])

    def finding(self, finding: str) -> dict:
        return show_state(self.project)["findings"][finding]

    def page(self) -> str:
        return (self.project / SECURITY_VIEW).read_text(encoding="utf-8")

    def test_unlinked_finding_and_nomination_listed(self):
        # 2.0.0-alpha.47 (rollup 3.15): a kept finding or full-fix nomination no task links is named, with the
        # edit-task words that link it; once linked it is no longer listed.
        review, finding, nomination = ids.new_id("review"), ids.new_id("finding"), ids.new_id("nomination")
        slice_id = self.of("slice.created")[0]["slice"]
        append_events(self.project, [
            ship_git.event("review.ran", {"review": review, "check": "security", "target": "system",
                                          "agent": "sample-security-agent"}),
            ship_git.event("finding.recorded", {"finding": finding, "review": review, "severity": "major",
                                                "text": "The import logs the token", "state": "kept"}),
            ship_git.event("nomination.recorded", {"nomination": nomination, "kind": "bug", "slice": slice_id,
                                                   "text": "The import drops the last row", "fix": "full",
                                                   "cause": "the loop stops one row early",
                                                   "evidence": "`python3 -m unittest tests.test_rows` fails",
                                                   "test": "tests/test_rows.py::test_last_row"})])
        state = show_state(self.project)
        rows = close_check.unlinked(state)
        self.assertEqual([(row["handle"], row["kind"]) for row in rows],
                         [(ids.handle(finding), "finding"), (ids.handle(nomination), "nomination")])
        self.assertEqual(rows[1]["slug"], SLUG)
        from crav1_2 import names  # noqa: PLC0415

        walk = names.command("walk")
        self.assertEqual(close_check.link_command(rows[1]),
                         f"{walk} edit-task {SLUG} <T#> links {ids.handle(nomination)}")
        # The close-check line names both, after the merge and after a verify record, though nothing closes.
        merged = self.merge()
        self.assertIn("Not linked to a task that fixes it", merged["text"])
        done = self.verify()
        self.assertNotIn("finding.closed", done["appended"])
        self.assertIn("Not linked to a task that fixes it", done["text"])
        self.assertIn(f"{ids.handle(finding)} (finding)", done["text"])
        self.assertIn(f"{ids.handle(nomination)} (nomination)", done["text"])
        self.assertEqual(done["unlinked"], [ids.handle(finding), ids.handle(nomination)])
        # The design current-status names them too, with the edit-task Run next.
        from crav1_2 import design_views  # noqa: PLC0415

        topic = ids.new_id("design")
        append_events(self.project, [ship_git.event("design.opened", {"design": topic, "topic": "Sample topic"})])
        status = design_views.current_status(show_state(self.project), topic)
        self.assertIn("Not linked to a task yet (2)", status)
        self.assertIn(f"- {ids.handle(finding)} (finding): The import logs the token", status)
        self.assertIn("Run next:\nLink it to the task that fixes it", status)
        self.assertIn(f"`{walk} edit-task <slug> <T#> links {ids.handle(finding)}`", status)
        # Linked: no longer listed.
        self.ok_in(self.project, "task-add", SLUG, "T1", "links", ids.handle(nomination), "yes")
        self.assertEqual([row["kind"] for row in close_check.unlinked(show_state(self.project))], ["finding"])

    def test_security_finding_stays_open_after_merge_until_verified(self):
        finding = self.security_finding()
        out = self.merge()
        self.assertNotIn("finding.closed", out["appended"])
        self.assertIsNone(self.finding(finding).get("closed"))
        self.assertEqual(self.of("finding.closed"), [])
        done = self.verify()
        self.assertIn("finding.closed", done["appended"])
        self.assertEqual(self.of("finding.closed"), [{"finding": finding, "how": "verified-and-merged"}])
        self.assertIn(f"Closed {ids.handle(finding)} (verified and merged)", done["text"])
        page = self.page()
        closed_part = page.split("## Closed", 1)[1]
        self.assertIn(ids.handle(finding), closed_part)
        self.assertNotIn(ids.handle(finding), page.split("## Closed", 1)[0])

    def test_closes_when_verified_then_merged(self):
        finding = self.security_finding()
        # The row comes first (as a worker records it on the branch); the task is not merged yet.
        append_events(self.project, [ship_git.event("verify.recorded", {"task": self.task_id(), "result": "verified",
                                                                         "how": HOW})])
        self.assertEqual(close_check.run(self.project)["appended"], [])
        out = self.merge()
        self.assertIn("finding.closed", out["appended"])
        self.assertIsNotNone(self.finding(finding).get("closed"))

    def test_closes_when_merged_then_verified(self):
        finding = self.security_finding()
        self.merge()
        self.assertIsNone(self.finding(finding).get("closed"))
        done = self.verify()
        self.assertEqual(done["appended"][0], "verify.recorded")
        self.assertIn("finding.closed", done["appended"])
        self.assertEqual(self.finding(finding)["closed"]["how"], "verified-and-merged")

    def test_full_fix_nomination_closes_once(self):
        nomination = self.full_fix()
        self.merge()
        self.verify()
        self.assertEqual(self.of("nomination.closed"), [{"nomination": nomination, "how": "fixed"}])
        self.verify("`python3 -m unittest tests.test_rows` passed again")
        self.assertEqual(len(self.of("nomination.closed")), 1)

    def test_idempotent(self):
        self.security_finding()
        self.merge()
        self.verify()
        before = self.log_bytes()
        again = close_check.run(self.project)
        self.assertEqual((again["appended"], again["closed"]), ([], []))
        self.assertEqual(self.log_bytes(), before)

    def test_other_users_verify_does_not_close(self):
        finding = self.security_finding()
        self.merge()
        git(self.project, "config", "user.name", "person B")
        try:
            append_events(self.project, [ship_git.event("verify.recorded", {
                "task": self.task_id(), "result": "verified", "how": HOW})])
        finally:
            git(self.project, "config", "user.name", "tester")
        self.assertEqual(close_check.run(self.project)["appended"], [])
        self.assertIsNone(self.finding(finding).get("closed"))
        # The current user's own row closes it.
        self.verify("`python3 -m unittest tests.test_app` passed here")
        self.assertIsNotNone(self.finding(finding).get("closed"))

    def test_an_unlinked_finding_stays_open(self):
        review, finding = ids.new_id("review"), ids.new_id("finding")
        append_events(self.project, [
            ship_git.event("review.ran", {"review": review, "check": "security", "target": "system",
                                          "agent": "sample-security-agent"}),
            ship_git.event("finding.recorded", {"finding": finding, "review": review, "severity": "minor",
                                                "text": "No task fixes this one", "state": "kept"})])
        self.merge()
        self.verify()
        self.assertIsNone(self.finding(finding).get("closed"))

    def task_id(self) -> str:
        from crav1_2 import view_model as vm  # noqa: PLC0415

        state = show_state(self.project)
        return next(task for task, name in vm.task_handles(state).items() if name == "T1")


class CloseCheckBeside(CloseCheck):
    beside = True


if __name__ == "__main__":
    unittest.main()
