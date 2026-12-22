"""2.0.0-alpha.7: the read-only ready check matches the 1.x ready check.

Each synthetic slice in ready_fixtures.py runs through the 2.0 engine and
through the 1.x `walk_progress.py readiness` script (as its own process, on
a temporary copy, host lookups off). The two results must be equal.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from support import REPO, SPECS, V2, remove, temp_dir, ulid_n

import ready_fixtures as fx
from crav1_2.cli import main as cli_main
from crav1_2.paths import PROJECT_DIR
from crav1_2.ready_check import evaluate
from crav1_2.ready_compare import compare, find_one_x
from crav1_2.scenarios import scenarios_without_tests

ONE_X = REPO / ".cursor/skills/crav1/crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
USER = "person A"


def make_project(fixture: dict) -> Path:
    project = temp_dir()
    root = project / SPECS / fixture["slug"]
    for rel, text in fixture["files"].items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for rel, blob in (fixture.get("bytes") or {}).items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
    if fixture.get("events") or fixture.get("events_raw"):
        log = project / PROJECT_DIR / "events.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        lines = []
        for n, event in enumerate(fixture.get("events") or [], 1):
            lines.append(json.dumps({"v": 1, "id": ulid_n(n), "at": "2026-11-26T10:00:00+01:00", "by": "engine",
                                     "run": "s-0001", **event}))
        log.write_text("".join(line + "\n" for line in lines) + (fixture.get("events_raw") or ""), encoding="utf-8")
    return project


def snapshot(project: Path) -> dict:
    return {str(path.relative_to(project)): path.read_bytes() for path in sorted(project.rglob("*")) if path.is_file()}


ONE_X_READER_GONE = "2.0.0-alpha.34: the ready check reads the event log only (test_ready_events); removed next"


@unittest.skip(ONE_X_READER_GONE)
class Parity(unittest.TestCase):
    """Every fixture: the 2.0 result equals the 1.x result, and the fixture's own facts hold."""

    @classmethod
    def setUpClass(cls):
        cls.results = {}
        for fixture in fx.ALL:
            project = make_project(fixture)
            before = snapshot(project)
            try:
                cls.results[fixture["slug"]] = (compare(project, fixture["slug"], USER, script=ONE_X),
                                               before == snapshot(project))
            finally:
                remove(project)

    def check(self, fixture: dict) -> dict:
        out, unchanged = self.results[fixture["slug"]]
        self.assertTrue(unchanged, "the compare run changed a project file")
        self.assertEqual(out["differences"], [], out["text"])
        self.assertTrue(out["same"])
        expect = fixture["expect"]
        if "refused" in expect:
            self.assertFalse(out["two"]["ok"])
            self.assertFalse(out["one_x"]["ok"])
            self.assertIn(expect["refused"], out["two"]["message"])
            self.assertIn(expect.get("refused_1x", expect["refused"]), out["one_x"]["message"])
            return out
        two = out["two"]
        self.assertEqual(two["result"], expect["result"], two["text"])
        buckets = {row["task"]: row["bucket"] for row in two["tasks"]}
        self.assertEqual({task: buckets.get(task) for task in expect["buckets"]}, expect["buckets"], two["text"])
        for task, who in (expect.get("who") or {}).items():
            self.assertEqual(next(row["who"] for row in two["tasks"] if row["task"] == task), who)
        if "questions" in expect:
            self.assertEqual({q["question"]: q["holds"] for q in two["questions"]}, expect["questions"])
        self.assertEqual(len(two["problems"]), expect.get("problems", 0), two["problems"])
        return out

    def test_all_ready(self):
        out = self.check(fx.ALL_READY)
        self.assertTrue(out["two"]["run_next"].startswith("Run next:\n2 tasks can start."))
        self.assertIn("`/crav1-2-build build-branch contoso-all-ready`", out["two"]["run_next"])
        self.assertNotRegex(out["text"], r"(?m)^Next:")
        self.assertTrue(out["text"].rstrip().endswith("`/crav1-2-build build-branch contoso-all-ready`"))

    def test_waiting_on_a_merge(self):
        out = self.check(fx.MERGE_WAIT)
        rows = {row["task"]: row for row in out["two"]["tasks"]}
        self.assertEqual(rows["T1"]["reason"], "waits for PR 41 to merge")
        self.assertIn("PR 41", rows["T2"]["reason"])

    def test_waiting_on_an_approval(self):
        out = self.check(fx.APPROVAL)
        rows = {row["task"]: row for row in out["two"]["tasks"]}
        self.assertIn("approval needed", rows["T2"]["reason"])
        self.assertEqual(rows["T3"]["reason"], "held, waits on T2 (recorded)")

    def test_blocked_by_an_open_question(self):
        out = self.check(fx.QUESTION)
        question = out["two"]["questions"][0]
        self.assertEqual(question["who"], "person B")
        self.assertEqual(question["answers_in_sot"], [{"note": "2026-11-26-refund-call", "passage": "p-002"}])
        self.assertIn("The SoT has an answer", out["two"]["text"])
        self.assertIn("`/crav1-2-spec link-notes contoso-question`", out["two"]["run_next"])

    def test_question_without_blocks_holds_the_whole_slice(self):
        self.check(fx.WHOLE_SLICE)

    def test_same_branch_task_pushed_and_verified(self):
        out = self.check(fx.SAME_BRANCH)
        rows = {row["task"]: row for row in out["two"]["tasks"]}
        self.assertIn("PR 41", rows["T7"]["reason"])

    def test_task_merged_outside_the_walk(self):
        self.check(fx.MERGED_OUTSIDE)

    def test_broken_walk_progress_is_refused_by_both(self):
        self.check(fx.BROKEN_WALK)

    def test_tasks_file_without_task_lines(self):
        out = self.check(fx.BROKEN_TASKS)
        self.assertEqual(out["two"]["tasks"], [])
        self.assertIn("tasks.md", out["two"]["problems"][0])

    def test_broken_side_files(self):
        out = self.check(fx.BROKEN_SIDE_FILES)
        self.assertIn("events.jsonl", out["two"]["problems"][0])
        rows = {row["task"]: row for row in out["two"]["tasks"]}
        self.assertEqual(rows["T5"]["reason"], "T5 is in progress by person C since yesterday")

    def test_order_problems(self):
        self.check(fx.ORDER_PROBLEMS)

    def test_no_plan(self):
        self.check(fx.NO_PLAN)

    def test_own_claim_is_not_held(self):
        self.check(fx.OWN_CLAIM)

    def test_walk_progress_question_ids_as_1x_writes_them(self):
        # Both read the `id@hash=a` form 1.x writes. The step's stamps do not
        # match the files, so 1.x sees a reopened step: the one difference
        # left on purpose (2.0 does not judge stamp drift), and it is named.
        out, unchanged = self.results[fx.WALK_QUESTION_IDS["slug"]]
        self.assertTrue(unchanged)
        self.assertTrue(out["two"]["ok"], out["text"])
        self.assertTrue(out["one_x"]["ok"], out["text"])
        self.assertEqual(out["one_x"]["reopened"], ["tighten-spec"])
        self.assertEqual(out["one_x"]["tasks"], {"T1": {"bucket": "ready", "reason": "", "who": None}})
        self.assertEqual({row["task"]: row["bucket"] for row in out["two"]["tasks"]}, {"T1": "ready"})
        self.assertTrue(any("reopened walk steps (tighten-spec)" in item for item in out["differences"]))
        self.assertIn("Whether a later edit reopened a step", out["two"]["text"])
        self.assertIn("1.x result stands", out["text"])

    def test_repeated_task_id_reads_its_last_line(self):
        self.check(fx.DUPLICATE_IDS)

    def test_tasks_file_that_is_not_utf8_is_refused_by_both(self):
        self.check(fx.BAD_BYTES_TASKS)

    def test_branches_in_a_loop(self):
        out = self.check(fx.BRANCH_LOOP)
        rows = {row["task"]: row for row in out["two"]["tasks"]}
        self.assertTrue(rows["T1"]["reason"].startswith("in a loop: Loop: feat/contoso-branch-loop-store-contoso-orders"))


@unittest.skip(ONE_X_READER_GONE)
class ReadOnly(unittest.TestCase):
    def setUp(self):
        self.project = make_project(fx.QUESTION)

    def tearDown(self):
        remove(self.project)

    def test_evaluate_writes_nothing(self):
        before = snapshot(self.project)
        out = evaluate(self.project, "contoso-question", USER)
        self.assertEqual(before, snapshot(self.project))
        self.assertEqual(out["wrote"], [])
        self.assertIn("Wrote nothing.", out["text"])

    def test_build_progress_that_is_not_utf8_is_a_problem(self):
        # 1.x stops on this file (a difference left on purpose); 2.0 skips it and says so.
        bad = self.project / SPECS / "contoso-question" / "build-progress" / "feat--contoso-x.md"
        bad.parent.mkdir(parents=True)
        bad.write_bytes(b"Branch: feat/contoso-x\n\xff\xfe\n")
        out = evaluate(self.project, "contoso-question", USER)
        self.assertEqual(out["problems"], ["build-progress/feat--contoso-x.md is not UTF-8, so it was skipped. "
                                           "1.x stops on this file."])

    def test_cli_words_and_refusals(self):
        env = dict(os.environ, PYTHONPATH=str(V2))
        run = lambda *words: subprocess.run([sys.executable, "-m", "crav1_2", *words, "repo", str(self.project)],  # noqa: E731
                                            capture_output=True, text=True, env=env)
        ok = run("ready-check", "contoso-question", "user", USER, "plain")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("Blocked", ok.stdout)
        self.assertIn("Refund in the right currency (T2)", ok.stdout)
        flag = run("ready-check", "contoso-question", "--compare-1x")
        self.assertEqual(flag.returncode, 2)
        self.assertIn("words, not flags", flag.stderr)
        missing = run("ready-check", "contoso-nothing-here")
        self.assertEqual(missing.returncode, 2)
        self.assertIn(f"no {SPECS}/contoso-nothing-here/", missing.stderr)
        two = run("ready-check", "contoso-question", "contoso-other")
        self.assertEqual(two.returncode, 2)

    def test_compare_finds_the_kit_scripts_and_says_the_same(self):
        self.assertEqual(find_one_x(self.project, home=self.project), ONE_X.resolve())
        code = None
        import contextlib
        import io
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = cli_main(["ready-check", "contoso-question", "compare-1x", "user", USER, "plain",
                             "repo", str(self.project)])
        self.assertEqual(code, 0)
        text = buffer.getvalue()
        self.assertIn("== Kit 1.x (walk_progress.py readiness) ==", text)
        self.assertIn("None. 2.0 and 1.x give the same result", text)


@unittest.skip(ONE_X_READER_GONE)
class Differences(unittest.TestCase):
    """A difference is named in plain words: plain name first, the id in parentheses."""

    def test_plain_words(self):
        from crav1_2.ready_compare import differences
        two = {"ok": True, "result": "ready", "counts": dict.fromkeys(("ready", "waiting", "waits_in_order", "blocked", "needs_verify", "done"), 0),
               "tasks": {"T2": {"bucket": "ready", "reason": "", "who": None}}, "questions": {}}
        one = {"ok": True, "result": "not-ready", "counts": dict(two["counts"], ready=0, blocked=1),
               "tasks": {"T2": {"bucket": "blocked", "reason": "cycle T2 → T2 (recorded)", "who": None}},
               "questions": {}, "reopened": ["tighten-spec"], "loop": False}
        found = differences(two, one, {"T2": "Add the route"})
        self.assertIn("Add the route (T2) is Ready now in 2.0 and Blocked in 1.x.", found)
        self.assertTrue(any(item.startswith("The result differs.") for item in found))
        self.assertTrue(any("reopened walk steps (tighten-spec)" in item for item in found))


class ScenarioHook(unittest.TestCase):
    def test_lists_scenarios_the_parser_found(self):
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        (root / "spec.md").write_text(
            "### AC1: Person A signs in\n"
            "Given a work account\n"
            "When person A signs in\n"
            "Then the start page shows\n",
            encoding="utf-8",
        )
        found = scenarios_without_tests(root)
        self.assertTrue(found["checked"])
        self.assertEqual(found["reason"], "")
        self.assertEqual(found["scenarios"], [{"id": "AC1", "title": "Person A signs in"}])
        empty_root = temp_dir()
        self.addCleanup(lambda: remove(empty_root))
        empty = scenarios_without_tests(empty_root)
        self.assertTrue(empty["checked"])
        self.assertEqual(empty["scenarios"], [])

    def test_reply_names_them(self):
        from crav1_2.ready_check import render
        text = render({
            "slug": "contoso-feed",
            "result": "ready",
            "counts": dict.fromkeys(("ready", "waiting", "waits_in_order", "blocked", "needs_verify", "done"), 0),
            "tasks": [],
            "questions": [],
            "warnings": [],
            "problems": [],
            "not_checked": ["Whether the host merged a pull request the slice waits on (2.0 reads local files only)."],
            "scenarios": {"checked": True, "reason": "", "scenarios": [{"id": "AC1", "title": "Person A signs in"}]},
            "read": [f"{SPECS}/contoso-feed/spec.md"],
            "run_next": "Run next:\nnothing\n",
        })
        self.assertIn("Scenarios without a test", text)
        self.assertIn("Person A signs in (AC1)", text)


if __name__ == "__main__":
    unittest.main()
