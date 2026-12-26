"""The checks each task needs and the prod-write lint (C071), and what plan check reads and refuses (C068).

Owner decision 2026-12-26: the 1.x verify kinds join the 2.0 checks vocabulary, beside the prod-write lint.
Synthetic names only."""

from __future__ import annotations

import copy
import os
import unittest

from plan_fixtures import SLUG, git_repo, make_spec, plan_payload
from support import SPECS, SYSTEM, V2, remove, snapshot, temp_dir

from crav1_2 import ids, names, plan_checks
from crav1_2.errors import EngineError
from crav1_2.event_types import CHECKS
from crav1_2.plan import plan_word
from crav1_2.repo import append_events, read_events, show_state
from crav1_2.ship_git import event
from crav1_2.tests_suggest import suggest_word
from crav1_2 import view_model as vm

LIMIT = "The import finishes within 30 minutes"


def build(label: str, checks: list[str], **more) -> dict:
    return {"label": label, "step": "S1", "covers": ["AC1"], "checks": checks, **more}


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)
        make_spec(self.root)
        # A second sentence-level constraint with a stated limit, added through the spec text the plan reads.
        path = self.root / SPECS / SLUG / "spec.md"
        path.write_text(path.read_text(encoding="utf-8") + f"\n<!-- stated limit -->\n{LIMIT}.\n", encoding="utf-8")

    def write(self, tasks=None, yes=True, **over) -> dict:
        payload = plan_payload(**over)
        if tasks is not None:
            payload["tasks"] = tasks
        return plan_word(self.root, ["write", SLUG, *(["yes"] if yes else [])], payload)

    def refused(self, tasks=None, **over) -> str:
        with self.assertRaises(EngineError) as caught:
            self.write(tasks, **over)
        return str(caught.exception)

    def plan_text(self) -> str:
        return (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")


class Kinds(Base):
    def test_no_linter_stops_before_build_and_installs_nothing(self):
        before = snapshot(self.root)
        message = self.refused(linter=None)
        self.assertIn("names no linter", message)
        self.assertIn("go on without one", message)
        self.assertIn("Nothing is installed.", message)
        for word in ("pip", "npm", "install ruff", "make build"):
            self.assertNotIn(word, message, "the stop names no build or install command")
        self.assertEqual(before, snapshot(self.root), "the stop writes nothing")
        tasks = [build("Read the partner feed", ["unit"])]
        out = self.write(tasks, linter="none")
        self.assertTrue(out["wrote"])
        self.assertIn("No linter: the user chose to go on without one; nothing is installed.", self.plan_text())

    def test_always_kinds_and_integration_only_with_an_edge(self):
        for word in ("unit", "system", "browser", "integration"):
            self.assertIn(word, CHECKS)
        self.assertIn("edge", self.refused([build("Read the feed", ["lint", "integration"])]))
        self.assertIn("no integration check",
                      self.refused([build("Read the feed", ["lint", "unit"], edge="the reader meets the store")]))
        # A kind is one check or many: one task names several kinds and no count per kind is asked.
        out = self.write([build("Read the feed", ["lint", "unit", "system", "browser", "integration"],
                                edge="the reader meets the store")])
        self.assertEqual(out["tasks"][0]["checks"], ["lint", "unit", "system", "browser", "integration"])
        self.assertIn("edge: the reader meets the store", self.plan_text())

    def test_when_needed_kinds_need_their_reason(self):
        for word in ("contract", "load", "speed", "accessibility", "ui", "golden", "property"):
            self.assertIn(word, CHECKS)
        self.assertIn("quotes no limit", self.refused([build("Time the import", ["lint", "load"])]))
        self.assertIn("quotes no limit", self.refused([build("Time the import", ["lint", "speed"],
                                                             limit="The import finishes within 5 minutes")]))
        self.assertIn("with no browser check", self.refused([build("Check the page", ["lint", "accessibility"])]))
        out = self.write([build("Time the import", ["lint", "speed", "load"], limit=LIMIT),
                          build("Check the page", ["lint", "browser", "accessibility", "ui", "golden", "contract"])])
        self.assertTrue(out["wrote"])
        self.assertIn(f'limit: "{LIMIT}"', self.plan_text())

    def test_algorithm_gets_several_named_checks_with_a_corner_case(self):
        algo = build("Rank the feed rows", ["lint", "unit", "property"], algorithm="the row ranking")
        self.assertIn("several named checks", self.refused([{**algo, "verify": "unit: ranks two rows"}]))
        self.assertIn("corner case", self.refused([{**algo, "verify": "unit: a; unit: b; property: c"}]))
        good = {**algo, "verify": "unit: ranks two rows; property: the order is stable; corner case: an empty feed "
                                  "gives no rows"}
        self.assertTrue(self.write([good])["wrote"])
        self.assertIn("corner case: an empty feed gives no rows", self.plan_text())

    def test_regression_for_working_behaviour_and_integration_where_parts_meet(self):
        self.assertIn("regression check",
                      self.refused([build("Change the reader", ["lint", "unit"], touches="the nightly import")]))
        self.assertIn("names no working behaviour", self.refused([build("Change the reader",
                                                                         ["lint", "regression"])]))
        out = self.write([build("Change the reader", ["lint", "unit", "regression", "integration"],
                                touches="the nightly import", edge="the reader meets the retry")])
        self.assertTrue(out["wrote"])
        self.assertIn("touches: the nightly import", self.plan_text())

    def test_smoke_chaos_and_fuzz_stay_out_and_property_stays(self):
        for word in ("smoke", "chaos", "fuzz"):
            with self.subTest(word=word):
                message = self.refused([build("Shake the import", ["lint", word])])
                self.assertIn("stay out of a plan", message)
                self.assertNotIn(word, CHECKS)
        self.assertTrue(self.write([build("Rank rows", ["lint", "property"])])["wrote"])


class Security(Base):
    def test_security_checks_map_to_a_task_or_stop_on_a_clash(self):
        review = ids.new_id("review")
        finding = ids.new_id("finding")
        append_events(self.root, [event("review.ran", {"review": review, "check": "security", "target": "spec",
                                                       "ref": SLUG, "agent": "security-critic"}),
                                  event("finding.recorded", {"finding": finding, "review": review,
                                                             "severity": "major", "state": "kept",
                                                             "text": "The feed secret must not be logged."})])
        key = ids.handle(finding)
        self.assertTrue(self.write(yes=False)["card_text"])  # the preview shows it before a map is asked
        self.assertIn(f"security check {key}", self.refused())
        self.assertIn("Settle it in the spec first", self.refused(security={key: "clash"}))
        self.assertTrue(self.write(security={key: "#1"})["wrote"])
        self.assertIn(f"- {key}: mapped to T1", self.plan_text())


class Suggestions(Base):
    def test_kept_suggestion_keeps_its_kind_and_a_dismissed_one_is_not_planned(self):
        suggest_word(self.root, [SLUG, "keep", "A property check: the retry never runs twice", "where", "AC2"],
                     None, True)
        suggest_word(self.root, [SLUG, "dismiss", "A load test of the import"], None, True)
        state = show_state(self.root)
        rows = sorted((state.get("suggestions") or {}).values(), key=lambda rec: rec.get("position", 0))
        kept, gone = (ids.handle(rows[0]["suggestion"]), ids.handle(rows[1]["suggestion"]))
        task = build("Retry once", ["lint", "unit"], suggestions=[kept])
        self.assertIn("keeps its named kind", self.refused([task]))
        self.assertIn("dismissed test suggestion", self.refused([{**task, "suggestions": [gone]}]))
        out = self.write([{**task, "checks": ["lint", "unit", "property"]}])
        self.assertTrue(out["wrote"])
        self.assertIn(f"suggestions: {kept}", self.plan_text())


class ProdWrite(Base):
    def test_prod_check_only_reads_and_a_prod_write_is_its_own_task(self):
        reader = build("Read the feed", ["lint", "unit"], verify="unit: reads rows; prod: read the health endpoint")
        self.assertTrue(self.write([reader], yes=False))
        bad = {**reader, "verify": "unit: reads rows; prod: post a test order to the prod database"}
        self.assertIn("verifies on prod with more than a read", self.refused([bad]))
        seed = build("Seed the prod lookup table", ["prod-write"], verify="seed the lookup rows into production db")
        self.assertIn("names no owner", self.refused([reader, seed]))
        self.assertIn("its own task", self.refused([reader, {**seed, "checks": ["prod-write", "lint", "unit"],
                                                             "owner": "Person B"}]))
        preview = self.write([reader, {**seed, "owner": "Person B"}], yes=False)
        self.assertIn("Writes to production: T2 Seed the prod lookup table (owner: Person B)", preview["card_text"])
        self.assertIn("your own yes", preview["card_text"])
        self.write([reader, {**seed, "owner": "Person B"}])
        risks = self.plan_text().split("## Risks", 1)[1]
        self.assertIn("T2 Seed the prod lookup table writes to production (owner: Person B)", risks)
        lint = plan_word(self.root, ["lint", SLUG], None)
        self.assertEqual(lint["problems"], [])
        self.assertTrue(lint["text"].endswith("Lint: 0 problems.\n"))

    def test_lint_flags_a_prod_write_without_owner_or_risks_and_ends_with_the_count(self):
        reader = build("Read the feed", ["lint", "unit"], verify="unit: reads rows")
        seed = build("Seed the prod lookup table", ["prod-write"], owner="Person B")
        self.write([reader, seed])
        path = self.root / SPECS / SLUG / "plan.md"
        text = path.read_text(encoding="utf-8")
        text = "\n".join(line for line in text.splitlines() if "writes to production" not in line) + "\n"
        text = text.replace("- T1 (lint, unit): unit: reads rows",
                            "- T1 (lint, unit): unit: reads rows; update the rows in the prod database")
        path.write_text(text, encoding="utf-8")
        before = snapshot(self.root)
        lint = plan_word(self.root, ["lint", SLUG], None)
        self.assertEqual(before, snapshot(self.root), "lint is read-only")
        self.assertEqual(len(lint["problems"]), 2, lint["text"])
        self.assertTrue(lint["problems"][0].startswith("Prod verify: T1 verifies on prod with more than a read"))
        self.assertIn("Prod write: T2 is a prod-write task without a Risks line", lint["problems"][1])
        self.assertTrue(lint["text"].endswith("Lint: 2 problems.\n"))

    def test_lint_reads_each_item_and_flags_only_a_prod_target_that_writes(self):
        never = ("unit: main.prod.bicepparam compiles; PROD-like data in the test feed; contract: the prod schema "
                 "shape; integration: the reader writes to the store; build-params for main.prod.bicepparam; "
                 "local compile of the job; prod: read the version")
        self.assertEqual(plan_checks.prod_write_items(never), [])
        self.assertEqual(plan_checks.prod_write_items("unit: reads; prod: delete the test rows in production"),
                         ["prod: delete the test rows in production"])
        tasks = [{"handle": "T1", "label": "Read the feed", "checks": ["lint", "unit"]},
                 {"handle": "T2", "label": "Drop the old rows by hand", "checks": ["manual"]}]
        plan = ("# Plan\n\n## Checks\n\n- T1 (lint, unit): " + never + "\n\n## Risks\n\n- None named.\n")
        steps = {"T2": "# Guided steps\n\n1. Drop the old rows in the prod database\n   Check: `read the count`\n"}
        lines = plan_checks.lint_lines(plan, tasks, steps)
        self.assertEqual(lines, ["Prod write: T2 is a manual prod task that changes data without an owner: and a "
                                 "Risks line. It needs an owner, the user's yes and a Risks line.",
                                 "Lint: 1 problem."])
        manual = {"label": "Drop the old rows by hand", "step": "S1", "covers": ["S1"], "checks": ["manual"],
                  "steps": ["Drop the old rows in the prod database"]}
        self.assertIn("changes production data and names no owner",
                      self.refused([build("Read the feed", ["lint", "unit"]), manual]))
        self.write([build("Read the feed", ["lint", "unit"]), {**manual, "owner": "Person B"}])
        self.assertIn("T2 Drop the old rows by hand writes to production (owner: Person B)", self.plan_text())
        self.assertEqual(plan_word(self.root, ["lint", SLUG], None)["problems"], [])


class PlanCheckReads(Base):
    def test_no_slug_takes_the_latest_edited_spec_and_several_ask_which(self):
        make_spec(self.root, "feed-export", init=False)
        first, second = (self.root / SPECS / SLUG / "spec.md", self.root / SPECS / "feed-export" / "spec.md")
        os.utime(first, ns=(2_000_000_000_000_000_000, 2_000_000_000_000_000_000))
        os.utime(second, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
        out = plan_word(self.root, ["check"], None)
        self.assertEqual(out["slug"], SLUG)
        self.assertTrue(out["text"].startswith(f"Using {SLUG}, the latest edited spec (also: feed-export)."))
        self.assertEqual(plan_word(self.root, ["check", "feed-export"], None)["slug"], "feed-export")
        os.utime(second, ns=(2_000_000_000_000_000_000, 2_000_000_000_000_000_000))
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, ["check"], None)
        self.assertIn("several specs could be planned (feed-export, feed-intake)", str(caught.exception))

    def test_reads_adrs_and_the_diagram_and_stops_on_a_contradiction(self):
        adr = self.root / SPECS / SLUG / "adr" / "0001-feed-reader.md"
        adr.parent.mkdir(parents=True)
        adr.write_text("# Feed reader\n\nStatus: accepted\n\nAC1 is read by one reader module.\n", encoding="utf-8")
        diagram = self.root / SYSTEM / "diagrams" / f"{SLUG}.md"
        diagram.parent.mkdir(parents=True, exist_ok=True)
        diagram.write_text("# Feed\n\nThe reader feeds step S2.\n", encoding="utf-8")
        out = plan_word(self.root, ["check", SLUG], None)
        self.assertEqual(len(out["read"]), 2)
        self.assertIn("Also read:", out["text"])
        diagram.write_text("# Feed\n\nThe exporter covers AC7 and step S9.\n", encoding="utf-8")
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, ["check", SLUG], None)
        message = str(caught.exception)
        self.assertIn("it names AC7, which the spec does not have", message)
        self.assertIn("The spec is the source of truth", message)
        self.assertIn("Tighten the spec first", message)

    def test_a_kept_open_question_becomes_its_own_risk_with_no_question_about_it(self):
        slice_id = vm.slices_by_slug(show_state(self.root))[SLUG]["slice"]
        append_events(self.root, [event("question.opened", {"question": ids.new_id("question"), "slice": slice_id,
                                                           "text": "Which partner sends the second feed?"})])
        out = self.write()
        risks = self.plan_text().split("## Risks", 1)[1]
        self.assertRegex(risks, r"- Question Q-\w{4} is kept open and does not block a first demo: Which partner "
                                r"sends the second feed\?")
        self.assertNotIn("park", out["card_text"].lower())

    def test_refuses_code_and_invented_endpoints_and_goals(self):
        plan = copy.deepcopy(plan_payload()["plan"])
        for line, said in (("def read_feed(): return rows", "start a new chat with the plan"),
                           ("Serve GET /api/feed for the operator", "names an endpoint"),
                           ("The import answers in 200 ms", "names a performance goal")):
            with self.subTest(line=line):
                before = snapshot(self.root)
                message = self.refused(plan={**plan, "approach": [line]})
                self.assertIn(said, message)
                self.assertEqual(before, snapshot(self.root))
        self.assertTrue(self.write(plan={**plan, "approach": ["Finish the import within 30 minutes, as stated."]})
                        ["wrote"])

    def test_make_plan_text_says_what_it_never_does(self):
        refs = V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references"
        self.assertIn("`make-plan-checks.md`", (refs / "make-plan.md").read_text(encoding="utf-8"))
        text = (refs / "make-plan-checks.md").read_text(encoding="utf-8")
        for rule in ("never writes application code", "start a new chat with the plan",
                     "not a substitute for the files", "does not run check-security, review-pr or suggest-tests",
                     "`plan lint <slug> plain`", "Lint: N problems.", '"linter": "none"'):
            self.assertIn(rule, text)


if __name__ == "__main__":
    unittest.main()
