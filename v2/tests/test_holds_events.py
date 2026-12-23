"""Holds as events (2.0.0-alpha.35, A2 D12, decision 42): question.held and question.unheld.

An open question with no hold blocks nothing. A hold names its scope: full holds every task of the spec, a spec
step (S2) only the tasks of that step. The planning-blocking finding writes a full hold (A4 D10), and merge-pr
for-release lifts the holds whose waits_for it meets (A8 D12). Open questions are read from the log, never from
spec.md. Host calls are replayed from host_fixtures. Synthetic names only.
"""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import holds, questions, ship_git
from crav1_2 import view_model as vm
from crav1_2.fold import fold_events
from crav1_2.ids import new_id
from crav1_2.ready_check import evaluate
from crav1_2.repo import append_events, read_events
from host_replay import replay_many
from ship_support import SLUG, ShipCase, git, write
from support import make_2_0_spec, open_question, remove, temp_dir
from test_critique import CritiqueCase
from test_ship_pr import GH_GREEN, GH_OPEN

import ready_event_fixtures as fx


def _evaluate(key: str) -> tuple[dict, dict]:
    fixture = fx.build_all()[key]
    project = fx.make_project(fixture)
    try:
        out = evaluate(project, fixture["slug"], fixture["user"], now=fx.NOW)
        state = fold_events(read_events(project))
    finally:
        remove(project)
    return out, state


def _buckets(out: dict) -> dict[str, str]:
    return {row["task"]: row["bucket"] for row in out["tasks"]}


class Holds(unittest.TestCase):
    def test_question_without_hold_blocks_nothing(self):
        out, state = _evaluate("question_no_hold")
        self.assertEqual(out["result"], "ready", out["text"])
        self.assertEqual(_buckets(out), {"T1": "ready", "T2": "ready"})
        self.assertEqual(out["questions"], [])
        found = vm.task_states(state, "sample-question-open")
        self.assertEqual({row["state"] for row in found.values()}, {"ready"})
        # The question is still open on the log; it just holds nothing.
        self.assertEqual(len(questions.open_questions(state=state, slug="sample-question-open")), 1)

    def test_hold_scoped_to_part_b_holds_only_b(self):
        out, state = _evaluate("question_step")
        self.assertEqual(out["result"], "ready-partial", out["text"])
        self.assertEqual(_buckets(out), {"T1": "ready", "T2": "waiting", "T3": "waiting"})
        rows = {row["task"]: row for row in out["tasks"]}
        self.assertIn("held by question", rows["T2"]["reason"])
        self.assertEqual(rows["T2"]["who"], fx.B)
        self.assertEqual(rows["T3"]["reason"], "held, waits on T2 (recorded)")
        found = {row["handle"]: row for row in vm.task_states(state, "sample-question-step").values()}
        self.assertEqual((found["T2"]["state"], found["T2"]["kind"], found["T2"]["scope"]), ("held", "question", "S2"))
        self.assertEqual(found["T1"]["state"], "ready")
        self.assertEqual(len(out["questions"]), 1)

    def test_unheld_with_scope_lifts_one_scope(self):
        # 2.0.0-alpha.47 (rollup 3.4): question.unheld takes an optional scope; with it only that hold is lifted.
        from crav1_2.lint import lint_events  # noqa: PLC0415
        from crav1_2.schema import validate_event  # noqa: PLC0415
        from crav1_2.ulid import ulid  # noqa: PLC0415

        slice_id, question = new_id("slice"), new_id("question")
        made = [ship_git.event("slice.created", {"slice": slice_id, "slug": "sample-feature", "label": "Sample"}),
                ship_git.event("question.opened", {"question": question, "slice": slice_id, "text": "Ready?"}),
                ship_git.event("question.held", {"question": question, "scope": "full"}),
                ship_git.event("question.held", {"question": question, "scope": "S2"})]
        one = ship_git.event("question.unheld", {"question": question, "how": "met", "scope": "S2"})
        every = ship_git.event("question.unheld", {"question": question, "how": "lifted"})
        stray = ship_git.event("question.unheld", {"question": question, "how": "met", "scope": "S3"})
        for number, event in enumerate([*made, one, every, stray], 1):
            event["id"] = ulid(1_800_000_000_000 + number)  # in log order: one id per millisecond
            validate_event(event)
        state = fold_events([*made, one])
        self.assertEqual([hold["scope"] for hold in state["questions"][question]["holds"]], ["full"])
        self.assertEqual([(hold["scope"], hold["how"]) for hold in state["questions"][question]["lifted"]],
                         [("S2", "met")])
        self.assertEqual(lint_events([*made, one]), [])
        # Without scope every hold is lifted, as before.
        self.assertEqual(fold_events([*made, every])["questions"][question]["holds"], [])
        # A scope the question does not hold is a lint finding; a bad scope is refused by the shape.
        self.assertEqual([row["code"] for row in lint_events([*made, stray])], ["unresolved-id"])
        with self.assertRaises(Exception):
            validate_event(ship_git.event("question.unheld", {"question": question, "how": "met", "scope": "part"}))

    def test_unheld_releases_tasks(self):
        for how in ("lifted", "answered"):
            with self.subTest(how=how):
                log = fx.Log("sample-question-lift")
                log.task("T1", "Store the orders").task("T2", "Read the feed")
                asked = log.question("Which window does partner B use?")
                log.hold(asked, "full")
                project = fx.make_project({"log": log})
                try:
                    held = evaluate(project, log.slug, fx.A, now=fx.NOW)
                    self.assertEqual(_buckets(held), {"T1": "waiting", "T2": "waiting"})
                    self.assertEqual(held["result"], "not-ready")
                    self.assertIn(f"settle-questions {log.slug}`", held["run_next"])
                    later = fx.Log(log.slug)
                    later.events = []
                    if how == "answered":
                        later.add("question.answered", {"question": asked, "answer": "The Monday window."})
                    later.unhold(asked, how)
                    fx.write_log(project, later)
                    freed = evaluate(project, log.slug, fx.A, now=fx.NOW)
                    self.assertEqual(_buckets(freed), {"T1": "ready", "T2": "ready"}, freed["text"])
                    state = fold_events(read_events(project))
                    rec = state["questions"][asked]
                    self.assertEqual(rec["holds"], [])
                    self.assertEqual([row["how"] for row in rec["lifted"]], [how])
                finally:
                    remove(project)

    def test_an_answered_question_holds_nothing_even_before_unheld(self):
        log = fx.Log("sample-question-answered")
        log.task("T1", "Store the orders")
        asked = log.question("Which window does partner B use?")
        log.hold(asked, "full")
        log.add("question.answered", {"question": asked, "answer": "The Monday window."})
        project = fx.make_project({"log": log})
        try:
            self.assertEqual(_buckets(evaluate(project, log.slug, fx.A, now=fx.NOW)), {"T1": "ready"})
        finally:
            remove(project)

    def test_scope_and_how_are_checked(self):
        from crav1_2.errors import SchemaError
        from crav1_2.schema import validate_event

        base = {"v": 1, "id": "01J00000000000000000000001", "at": "2026-12-22T10:00:00Z", "by": "engine",
                "for": "person A"}
        question = new_id("question")
        for kind, data in (("question.held", {"question": question, "scope": "part-b"}),
                           ("question.held", {"question": question, "scope": "s2"}),
                           ("question.unheld", {"question": question, "how": "done"}),
                           ("task.changed", {"task": new_id("task"), "step": "2"})):
            with self.subTest(kind=kind, data=data), self.assertRaises(SchemaError):
                validate_event({**base, "type": kind, "data": data})
        ok = validate_event({**base, "type": "task.changed", "data": {"task": new_id("task"), "step": "S2"}})
        self.assertEqual(ok["data"]["step"], "S2")


class FromTheLog(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        from crav1_2.repo import init_repo
        from ship_support import new_repo

        new_repo(self.root)
        init_repo(self.root)

    def test_open_questions_read_from_log_not_spec(self):
        spec_text = "# Weekly file\n\n## Open questions\n- Which window does partner B use?\n  - Blocks: T1\n"
        slice_id = make_2_0_spec(self.root, "weekly-file", spec_text)
        state = fold_events(read_events(self.root))
        real_read_text, real_read_bytes, real_open = Path.read_text, Path.read_bytes, Path.open

        def guard(method):
            def wrapped(path, *args, **kwargs):
                if Path(path).name == "spec.md":
                    raise AssertionError(f"a question reader opened {path}")
                return method(path, *args, **kwargs)
            return wrapped

        passages = [{"id": "p-001", "quote": "Partner B uses the Monday window for the weekly file."}]
        with mock.patch.object(Path, "read_text", guard(real_read_text)), \
                mock.patch.object(Path, "read_bytes", guard(real_read_bytes)), \
                mock.patch.object(Path, "open", guard(real_open)):
            # The spec's Open questions line is not a question: only the log is.
            self.assertEqual(questions.open_questions(self.root), [])
            self.assertEqual(holds.held_matches(self.root, passages), [])
        asked = open_question(self.root, slice_id, "Which window does partner B use?", 1)
        append_events(self.root, [ship_git.event("task.created", {"task": new_id("task"), "slice": slice_id,
                                                                  "label": "Name the window"}),
                                  ship_git.event("question.held", {"question": asked, "scope": "full"})])
        with mock.patch.object(Path, "read_text", guard(real_read_text)), \
                mock.patch.object(Path, "read_bytes", guard(real_read_bytes)), \
                mock.patch.object(Path, "open", guard(real_open)):
            found = questions.open_questions(self.root)
            self.assertEqual([(row["id"], row["spec"]) for row in found], [(asked, "weekly-file")])
            self.assertEqual(found[0]["holds"][0]["scope"], "full")
            self.assertEqual(questions.open_questions(self.root, slug="other-spec"), [])
            matched = holds.held_matches(self.root, passages)
            self.assertEqual([(row["spec"], row["tasks"]) for row in matched], [("weekly-file", ["T1"])])
        self.assertEqual(state["questions"], {})


class BlockingFinding(CritiqueCase):
    def test_blocking_finding_writes_full_hold(self):
        out = self.record("architecture_spec", "feed-intake")
        self.assertIn("question.held", out["appended"])
        state = self.state()
        question = next(iter(state["questions"].values()))
        self.assertEqual([hold["scope"] for hold in question["holds"]], ["full"])
        held = [event for event in read_events(self.root) if event["type"] == "question.held"]
        self.assertEqual(len(held), 1)
        self.assertTrue(held[0]["for"])
        self.assertEqual(held[0]["data"]["question"], question["question"])


class ForRelease(ShipCase):
    beside = False

    def setUp(self):
        super().setUp()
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
            return ship_git.ship_word(self.project, [*words, *self.where])

    def test_for_release_lifts_met_holds(self):
        slice_id = self.of("branch.created")[-1]["slice"]
        met, other, plain = new_id("question"), new_id("question"), new_id("question")
        append_events(self.project, [
            ship_git.event("question.opened", {"question": met, "slice": slice_id, "text": "Is the partner ready?"}),
            ship_git.event("question.held", {"question": met, "scope": "full",
                                             "waits_for": f"the merge of feat/{SLUG}"}),
            ship_git.event("question.opened", {"question": other, "slice": slice_id, "text": "Who signs it?"}),
            ship_git.event("question.held", {"question": other, "scope": "full", "waits_for": "person B's yes"}),
            ship_git.event("question.opened", {"question": plain, "slice": slice_id, "text": "Which window?"}),
            ship_git.event("question.held", {"question": plain, "scope": "S2"})])
        before = self.log_bytes()
        preview = self.ship(GH_GREEN, "merge", SLUG, "for-release")
        self.assertFalse(preview["wrote"])
        self.assertIn("question.unheld (met)", preview["text"])
        self.assertEqual(self.log_bytes(), before)
        done = self.ship(GH_GREEN, "merge", SLUG, "for-release", "yes")
        self.assertIn("question.unheld", done["appended"])
        unheld = [event for event in self.events() if event["type"] == "question.unheld"]
        self.assertEqual([(event["data"]["question"], event["data"]["how"], event["data"]["scope"])
                          for event in unheld], [(met, "met", "full")])
        self.assertTrue(all(event["for"] for event in unheld))
        state = fold_events(read_events(self.project))
        self.assertEqual(state["questions"][met]["holds"], [])
        self.assertEqual(len(state["questions"][other]["holds"]), 1)
        self.assertEqual(len(state["questions"][plain]["holds"]), 1)

    # 2.0.0-alpha.47 (rollup 3.4): a release merge lifts only the holds it meets, by number or branch name.
    def test_release_merge_lifts_only_the_matching_hold(self):
        slice_id = self.of("branch.created")[-1]["slice"]
        question = new_id("question")
        append_events(self.project, [
            ship_git.event("question.opened", {"question": question, "slice": slice_id, "text": "Is it ready?"}),
            ship_git.event("question.held", {"question": question, "scope": "full",
                                             "waits_for": f"the merge of feat/{SLUG}"}),
            ship_git.event("question.held", {"question": question, "scope": "S2",
                                             "waits_for": "the merge of feat/other-feature"})])
        done = self.ship(GH_GREEN, "merge", SLUG, "for-release", "yes")
        unheld = [event["data"] for event in self.events() if event["type"] == "question.unheld"]
        self.assertEqual(unheld, [{"question": question, "how": "met", "scope": "full"}])
        self.assertIn("question.unheld", done["appended"])
        state = fold_events(read_events(self.project))
        self.assertEqual([hold["scope"] for hold in state["questions"][question]["holds"]], ["S2"])
        self.assertEqual([hold["scope"] for hold in state["questions"][question]["lifted"]], ["full"])
        self.assertEqual(holds.live_holds(state, slice_id)[0]["scope"], "S2")

    def test_unrelated_hold_stays_after_release_merge(self):
        slice_id = self.of("branch.created")[-1]["slice"]
        bare, other = new_id("question"), new_id("question")
        append_events(self.project, [
            ship_git.event("question.opened", {"question": bare, "slice": slice_id, "text": "Is the partner ready?"}),
            ship_git.event("question.held", {"question": bare, "scope": "full", "waits_for": "the release"}),
            ship_git.event("question.opened", {"question": other, "slice": slice_id, "text": "Which release?"}),
            ship_git.event("question.held", {"question": other, "scope": "full",
                                             "waits_for": "pull request 4100 in sample-repo"})])
        preview = self.ship(GH_GREEN, "merge", SLUG, "for-release")
        self.assertNotIn("question.unheld", preview["text"])
        self.assertIn("no hold of this spec waits for this release", preview["text"])
        done = self.ship(GH_GREEN, "merge", SLUG, "for-release", "yes")
        self.assertNotIn("question.unheld", done["appended"])
        state = fold_events(read_events(self.project))
        self.assertEqual(len(state["questions"][bare]["holds"]), 1)
        self.assertEqual(len(state["questions"][other]["holds"]), 1)

    def test_merge_without_for_release_lifts_nothing(self):
        slice_id = self.of("branch.created")[-1]["slice"]
        met = new_id("question")
        append_events(self.project, [
            ship_git.event("question.opened", {"question": met, "slice": slice_id, "text": "Is the partner ready?"}),
            ship_git.event("question.held", {"question": met, "scope": "full", "waits_for": "the release"})])
        done = self.ship(GH_GREEN, "merge", SLUG, "yes")
        self.assertNotIn("question.unheld", done["appended"])

    def test_waits_met_rule(self):
        self.assertFalse(holds.waits_met("the next release", 41))  # 2.0.0-alpha.47: a bare release is not met
        self.assertTrue(holds.waits_met("the release into main", 41, ("feat/sample", "main")))
        self.assertTrue(holds.waits_met("pull request 41 in sample-repo", 41))
        self.assertTrue(holds.waits_met("PR #41", 41))
        self.assertFalse(holds.waits_met("pull request 410", 41))
        self.assertTrue(holds.waits_met("the merge of feat/sample into main", None, ("feat/sample",)))
        self.assertFalse(holds.waits_met("person B's yes", 41, ("feat/sample",)))
        self.assertFalse(holds.waits_met(None, 41))


class ForReleaseBeside(ForRelease):
    beside = True


if __name__ == "__main__":
    unittest.main()
