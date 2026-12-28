"""The checks each task needs (C071), through the real make-plan cut (``plan write``): the verify kinds, the named
checks, the rules for an algorithm, a change to what already works and an edge, the kept security checks, the kept
test suggestions, and the production rules with their lint. Synthetic names only."""

from __future__ import annotations

import unittest

from plan_fixtures import SLUG, git_repo, plan_payload, spec_payload
from support import SPECS, remove, snapshot, temp_dir

from crav1_2 import names
from crav1_2.errors import EngineError
from crav1_2.event_types import CHECKS
from crav1_2.plan import plan_word
from crav1_2.repo import init_repo, read_events
from crav1_2.spec_new import new_spec
from crav1_2.spec_steps import split_steps_word

LIMIT = "The nightly import finishes within 5 minutes for 10000 rows."


def make_spec(root, extra: dict | None = None) -> None:
    """The plan fixture's spec, with a stated limit under Constraints and any extra sections."""
    init_repo(root)
    body = spec_payload()
    body["sections"]["Constraints"] = [*body["sections"]["Constraints"], {"text": LIMIT}]
    for title, lines in (extra or {}).items():
        if title in body["sections"]:
            body["sections"][title] = [*body["sections"][title], *({"text": line} for line in lines)]
    new_spec(root, [SLUG, "yes"], body)
    # A section new_spec does not write (a spec's own Security section) is the author's own text, added by hand.
    added = "".join(f"\n## {title}\n\n" + "".join(f"- {line}\n" for line in lines)
                    for title, lines in (extra or {}).items() if title not in body["sections"])
    if added:
        path = root / SPECS / SLUG / "spec.md"
        path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n" + added, encoding="utf-8")
    split_steps_word(root, [SLUG, "yes"], {"steps": [{"outcome": "The import reads the feed"},
                                                     {"outcome": "The import retries"}]})


def task(label: str, checks: list[str], **over) -> dict:
    return {"label": label, "step": "S1", "covers": ["AC1"], "checks": checks, **over}


class Base(unittest.TestCase):
    extra: dict | None = None

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)
        make_spec(self.root, self.extra)

    def write(self, tasks: list[dict], yes: bool = True, **over) -> dict:
        payload = plan_payload(tasks=tasks, **over)
        return plan_word(self.root, ["write", SLUG, *(["yes"] if yes else [])], payload)

    def refused(self, tasks: list[dict], **over) -> str:
        before = snapshot(self.root)
        with self.assertRaises(EngineError) as caught:
            self.write(tasks, **over)
        self.assertEqual(before, snapshot(self.root), "a refused cut writes nothing")
        return str(caught.exception)

    def created(self) -> dict[str, dict]:
        return {event["data"]["label"]: event["data"] for event in read_events(self.root)
                if event["type"] == "task.created"}


class Kinds(Base):
    def test_vocabulary_keeps_every_earlier_kind_and_adds_the_1x_kinds(self):
        for word in ("unit", "integration", "e2e", "lint", "typecheck", "manual", "host-setup", "system", "browser",
                     "contract", "load", "speed", "accessibility", "ui", "golden", "property"):
            self.assertIn(word, CHECKS)
        for word in ("prod-write", "regression", "smoke", "chaos", "fuzz"):
            self.assertNotIn(word, CHECKS)

    def test_always_available_kinds_are_written_on_tasks(self):
        self.write([
            task("Read the partner feed", ["lint", "unit", "system"],
                 verify_note="unit: one row parses; unit: a blank row is skipped; system: one night imports"),
            task("Show the import result", ["lint", "browser"]),
            task("Hand the rows to the importer", ["lint", "integration"],
                 edge="the feed reader meets the importer"),
        ])
        made = self.created()
        self.assertEqual(made["Read the partner feed"]["checks"], ["lint", "unit", "system"])
        # A kind is one check or many: two named unit checks, one system check, on one task.
        self.assertEqual(made["Read the partner feed"]["verify_note"],
                         "unit: one row parses; unit: a blank row is skipped; system: one night imports")
        self.assertEqual(made["Show the import result"]["checks"], ["lint", "browser"])
        self.assertEqual(made["Hand the rows to the importer"]["checks"], ["lint", "integration"])
        # No edge on the first two, so no integration check is asked of them.
        self.assertNotIn("integration", made["Show the import result"]["checks"])

    def test_integration_only_when_an_edge_exists(self):
        text = self.refused([task("Read the partner feed", ["lint", "integration"])])
        self.assertIn("integration check but no edge", text)

    def test_a_named_check_needs_its_kind_in_checks(self):
        text = self.refused([task("Read the partner feed", ["lint", "unit"], verify_note="system: one night")])
        self.assertIn("names a system check in verify_note", text)

    def test_kinds_only_when_needed_are_written_on_tasks(self):
        self.write([
            task("Publish the row message", ["lint", "contract"],
                 verify_note="contract: the row message keeps its id and amount fields"),
            task("Import within the stated time", ["lint", "load", "speed"],
                 verify_note='load: "finishes within 5 minutes for 10000 rows"; speed: "within 5 minutes"'),
            task("Show the result screen", ["lint", "browser", "accessibility", "ui"],
                 verify_note="browser: the operator opens the result; accessibility: the table reads in order; "
                             "ui: an empty import shows No rows yet"),
            task("Match rows by key", ["lint", "unit", "golden", "property"],
                 algorithm="rows match by partner key, then by date",
                 verify_note="unit: one key matches; unit: corner case no rows; golden: the sample night; "
                             "property: every row matches at most once"),
        ])
        made = self.created()
        self.assertEqual(made["Publish the row message"]["checks"], ["lint", "contract"])
        self.assertEqual(made["Import within the stated time"]["checks"], ["lint", "load", "speed"])
        self.assertEqual(made["Show the result screen"]["checks"], ["lint", "browser", "accessibility", "ui"])
        self.assertEqual(made["Match rows by key"]["checks"], ["lint", "unit", "golden", "property"])

    def test_load_or_speed_needs_a_limit_the_spec_states(self):
        for kind in ("load", "speed"):
            for note in (None, f"{kind}: fast enough", f'{kind}: "within 2 minutes"'):
                over = {"verify_note": note} if note else {}
                text = self.refused([task("Import within a time", ["lint", kind], **over)])
                self.assertIn(f"{kind} check with no limit the spec states", text)
                self.assertIn("never invents a performance goal", text)

    def test_accessibility_comes_with_a_browser_check(self):
        text = self.refused([task("Read the table", ["lint", "unit", "accessibility"])])
        self.assertIn("accessibility check with no browser check", text)

    def test_contract_and_ui_name_their_check(self):
        for kind in ("contract", "ui"):
            text = self.refused([task("Share the shape", ["lint", kind])])
            self.assertIn(f"{kind} check with no {kind} item", text)


class StayOut(Base):
    def test_smoke_chaos_and_fuzzing_are_not_planned(self):
        for word in ("smoke", "chaos", "fuzz"):
            with self.assertRaises(EngineError) as caught:
                self.write([task("Read the partner feed", ["lint", word])])
            self.assertIn("checks must list words from", str(caught.exception))
        for label, note in (("Smoke test after deploy", None), ("Read the partner feed", "unit: chaos kill a node"),
                            ("Read the partner feed", "unit: fuzz the parser with random bytes")):
            over = {"verify_note": note} if note else {}
            text = self.refused([task(label, ["lint", "unit"], **over)])
            self.assertIn("stay out of a plan", text)
        self.assertNotIn("task.created", [event["type"] for event in read_events(self.root)])

    def test_a_property_check_for_an_algorithm_stays(self):
        self.write([task("Match rows by key", ["lint", "unit", "property"], algorithm="rows match by partner key",
                         verify_note="unit: one key matches; unit: two keys match; unit: corner case no rows; "
                                     "property: every row matches at most once")])
        self.assertIn("property", self.created()["Match rows by key"]["checks"])
        text = self.refused([task("Check any rows", ["lint", "unit", "property"])])
        self.assertIn("property check but no algorithm", text)


class NoLinter(Base):
    def build_free(self, text: str) -> None:
        self.assertNotIn(names.command("build"), text)
        self.assertNotIn("build-task", text)

    def watched(self, call):
        """Run call while every subprocess the engine starts is recorded: nothing may install a tool."""
        import subprocess  # noqa: PLC0415
        from unittest import mock  # noqa: PLC0415

        seen: list[list[str]] = []
        real_run, real_popen = subprocess.run, subprocess.Popen

        def run(args, *rest, **kw):
            seen.append(list(args) if isinstance(args, (list, tuple)) else [str(args)])
            return real_run(args, *rest, **kw)

        def popen(args, *rest, **kw):
            seen.append(list(args) if isinstance(args, (list, tuple)) else [str(args)])
            return real_popen(args, *rest, **kw)

        with mock.patch.object(subprocess, "run", run), mock.patch.object(subprocess, "Popen", popen):
            out = call()
        for args in seen:
            self.assertEqual(args[0], "git", f"only git reads run, nothing installs: {args}")
        return out

    def test_no_linter_stops_before_build_until_the_user_chooses(self):
        tasks = [task("Read the partner feed", ["unit"])]
        for yes in (False, True):
            before = snapshot(self.root)
            with self.assertRaises(EngineError) as caught:
                self.watched(lambda: self.write(tasks, yes=yes, linter="none"))
            text = str(caught.exception)
            self.assertIn("no linter or checker for the code these tasks touch", text)
            self.assertIn("stops before Build", text)
            self.assertIn("add-one", text)
            self.assertIn("go-on-without", text)
            self.assertIn("nothing is installed", text)
            self.build_free(text)
            self.assertEqual(before, snapshot(self.root))

    def test_add_one_stops_and_installs_nothing(self):
        before = snapshot(self.root)
        with self.assertRaises(EngineError) as caught:
            self.watched(lambda: self.write([task("Read the partner feed", ["unit"])], linter="none",
                                            no_linter="add-one"))
        text = str(caught.exception)
        self.assertIn("the user adds a linter to the repo first; nothing is installed here", text)
        self.assertIn("run make-plan again with its name in linter", text)
        self.build_free(text)
        self.assertEqual(before, snapshot(self.root))

    def test_go_on_without_cuts_and_the_plan_says_none(self):
        before = set(snapshot(self.root))
        out = self.watched(lambda: self.write([task("Read the partner feed", ["unit"])], linter="none",
                                              no_linter="go-on-without"))
        self.assertTrue(out["wrote"])
        self.assertEqual(self.created()["Read the partner feed"]["checks"], ["unit"])
        plan = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        self.assertIn("No linter or checker covers the code these tasks touch; the user chose to go on without "
                      "one, and none was installed.", plan)
        self.assertNotIn("Lint with none", plan)
        self.build_free(out["text"] + out["ending"])
        added = set(snapshot(self.root)) - before
        self.assertTrue(all(rel.startswith(("crav1/", ".crav1")) or "/specs/" in rel or rel.startswith(SPECS)
                            for rel in added), f"only the plan, the views and the log are written: {added}")

    def test_go_on_without_refuses_a_lint_check_and_a_choice_needs_no_linter(self):
        text = self.refused([task("Read the partner feed", ["lint", "unit"])], linter="none",
                            no_linter="go-on-without")
        self.assertIn("has a lint check, but the repo has no linter", text)
        text = self.refused([task("Read the partner feed", ["lint", "unit"])], no_linter="go-on-without")
        self.assertIn("no_linter goes only with linter none", text)


class Algorithm(Base):
    extra = {"Constraints": ["The matching algorithm: rows match by partner key, then by date; a row with no key is "
                             "set aside."]}

    def test_an_algorithm_gets_several_named_checks_with_corner_cases(self):
        algorithm = "rows match by partner key, then by date"
        for note in (None, "unit: one key matches", "unit: one key matches; unit: two keys match; unit: by date"):
            over = {"verify_note": note} if note else {}
            text = self.refused([task("Match rows by key", ["lint", "unit"], algorithm=algorithm, **over)])
            self.assertIn("An algorithm gets at least 3 named checks", text)
            self.assertIn("corner cases", text)
        note = "unit: one key matches; unit: a later date wins; unit: corner case a row with no key is set aside"
        self.write([task("Match rows by key", ["lint", "unit"], algorithm=algorithm, verify_note=note)])
        self.assertEqual(self.created()["Match rows by key"]["verify_note"], note)

    def test_a_spec_algorithm_no_task_names_is_a_point_before_the_cut(self):
        out = self.write([task("Match rows by key", ["lint", "unit"])], yes=False)
        self.assertTrue(any(point.startswith("The spec states an algorithm (The matching algorithm: rows match")
                            for point in out["missed"]))
        named = self.write([task("Match rows by key", ["lint", "unit"], algorithm="rows match by key",
                                 verify_note="unit: a; unit: b; unit: corner case no key")], yes=False)
        self.assertFalse(any(point.startswith("The spec states an algorithm") for point in named["missed"]))


class Regression(Base):
    def test_touching_what_already_works_gets_a_regression_check(self):
        touches = "the nightly import already reads the partner feed"
        text = self.refused([task("Read a second feed", ["lint", "unit"], touches=touches,
                                  verify_note="unit: the second feed parses")])
        self.assertIn("touches behaviour that already works", text)
        self.assertIn("names no regression check", text)
        self.write([task("Read a second feed", ["lint", "unit"], touches=touches,
                         verify_note="unit: the second feed parses; unit: regression the first feed still imports")])
        made = self.created()["Read a second feed"]
        self.assertIn("regression", made["verify_note"])
        self.assertNotIn("regression", made["checks"], "regression is a named check, never a kind")

    def test_two_parts_meeting_get_an_integration_check(self):
        edge = "the feed reader meets the importer"
        text = self.refused([task("Hand the rows over", ["lint", "unit"], edge=edge)])
        self.assertIn("two parts that meet", text)
        self.assertIn("gets an integration check", text)
        self.write([task("Hand the rows over", ["lint", "unit", "integration"], edge=edge,
                         verify_note="integration: the importer takes every row the reader hands it")])
        self.assertIn("integration", self.created()["Hand the rows over"]["checks"])

    def test_regression_is_not_a_kind(self):
        with self.assertRaises(EngineError) as caught:
            self.write([task("Read the partner feed", ["lint", "regression"])])
        self.assertIn("checks must list words from", str(caught.exception))


class Security(Base):
    extra = {"Security": ["Check: the feed password never reaches the import log."]}

    def setUp(self):
        super().setUp()
        from crav1_2 import ids  # noqa: PLC0415
        from crav1_2.repo import append_events  # noqa: PLC0415
        from crav1_2.ulid import ulid  # noqa: PLC0415

        review, self.finding = ids.new_id("review"), ids.new_id("finding")
        self.handle = ids.handle(self.finding)
        at = "2026-12-28T09:00:00Z"
        append_events(self.root, [
            {"v": 1, "id": ulid(), "at": at, "by": "engine", "type": "review.ran",
             "data": {"review": review, "check": "security", "target": "spec", "ref": SLUG, "agent": "check-security"}},
            {"v": 1, "id": ulid(), "at": at, "by": "engine", "type": "finding.recorded",
             "data": {"finding": self.finding, "review": review, "severity": "major", "state": "kept",
                      "text": "Check: each feed row is checked against the partner's signature."}}])

    def links(self) -> dict[str, list[str]]:
        from crav1_2.fold import fold_events  # noqa: PLC0415

        state = fold_events(read_events(self.root))
        return {rec["label"]: rec.get("links") or [] for rec in state["tasks"].values()}

    def test_each_kept_security_check_maps_to_a_task(self):
        tasks = [task("Read the partner feed", ["lint", "unit"]),
                 task("Check each row's signature", ["lint", "unit"])]
        preview = self.write(tasks, yes=False)
        self.assertIn("Kept security checks, each mapped to a task (the trace):", preview["card_text"])
        self.assertIn(f"{self.handle} (Check: each feed row is checked against the partner's signature.): no task "
                      "yet", preview["card_text"])
        self.assertIn("SEC1 (Check: the feed password never reaches the import log.): no task yet",
                      preview["card_text"])
        text = self.refused(tasks)
        self.assertIn("has no task. Map it to a task of this cut (#N) or to the task that already proves it "
                      "(covered by T#)", text)
        out = self.write(tasks, security={self.handle: "#2", "SEC1": "#1"})
        self.assertIn(f"{self.handle} (Check: each feed row is checked against the partner's signature.): T2",
                      out["card_text"])
        self.assertIn("SEC1 (Check: the feed password never reaches the import log.): T1", out["card_text"])
        # The finding is linked to its task: the trace the close-check reads, so it closes once T2 is done.
        self.assertEqual(self.links()["Check each row's signature"], [self.finding])
        self.assertEqual(self.links()["Read the partner feed"], [])

    def test_covered_by_a_task_that_already_proves_it(self):
        self.write([task("Read the partner feed", ["lint", "unit"])], security={self.handle: "#1", "SEC1": "#1"})
        out = self.write([task("Read the partner feed", ["lint", "unit"]), task("Show the import result",
                                                                               ["lint", "browser"])],
                         security={"SEC1": "covered by T1"}, yes=False)
        self.assertIn("SEC1 (Check: the feed password never reaches the import log.): covered by T1",
                      out["card_text"])
        # The finding linked on the first cut is covered by that task on the next one, with no entry.
        self.assertIn(f"{self.handle} (Check: each feed row is checked against the partner's signature.): covered by "
                      "T1", out["card_text"])
        text = self.refused([task("Show the import result", ["lint", "browser"])],
                            security={"SEC1": "covered by T9"})
        self.assertIn("which is not a task of this cut (#N) or covered by a task of the spec (covered by T#)", text)

    def test_a_clash_with_a_non_goal_goes_to_tighten_spec(self):
        tasks = [task("Read the partner feed", ["lint", "unit"])]
        for yes in (False, True):
            before = snapshot(self.root)
            with self.assertRaises(EngineError) as caught:
                self.write(tasks, yes=yes, security={self.handle: "clash: no live streaming", "SEC1": "#1"})
            text = str(caught.exception)
            self.assertIn("clashes with the non-goal \"No live streaming of the feed.\"", text)
            self.assertIn(f"It is not encoded as a task: send it to tighten-spec, `{names.command('spec')} {SLUG}`",
                          text)
            self.assertNotIn(names.command("walk"), text)
            self.assertEqual(before, snapshot(self.root))
        text = self.refused(tasks, security={self.handle: "clash: a goal the spec does not have", "SEC1": "#1"})
        self.assertIn("names no non-goal", text)


class Suggestions(Base):
    extra = {"Dismissed test suggestions": ["Import the feed a hundred times in a row."]}

    def suggest(self, word: str, text: str, where: str | None = None) -> None:
        from crav1_2.tests_suggest import suggest_word  # noqa: PLC0415

        suggest_word(self.root, [SLUG, word, text, *(["where", where] if where else [])], None, True)

    def test_a_kept_suggestion_maps_to_a_task_and_keeps_its_kind(self):
        self.suggest("keep", "A unit check that a failed import retries once", "AC2")
        retry = {"label": "Retry a failed import once", "step": "S2", "covers": ["AC2"]}
        first = task("Read the partner feed", ["lint", "unit"])
        preview = self.write([first], yes=False)
        self.assertIn("Kept test suggestions that are acceptance lines, each with its task and kind:",
                      preview["card_text"])
        self.assertIn("A unit check that a failed import retries once (AC2, unit): no task yet", preview["card_text"])
        text = self.refused([first])
        self.assertIn("is an acceptance line with no task", text)
        text = self.refused([first, {**retry, "checks": ["lint", "system"]}])
        self.assertIn("names unit, but no task that covers AC2 has it in checks", text)
        self.assertIn("keeps its named kind", text)
        out = self.write([first, {**retry, "checks": ["lint", "unit"]}])
        self.assertIn("A unit check that a failed import retries once (AC2, unit): T2", out["card_text"])
        self.assertEqual(self.created()["Retry a failed import once"]["checks"], ["lint", "unit"])

    def test_a_kept_suggestion_that_is_no_acceptance_line_is_only_a_point(self):
        self.suggest("keep", "A browser check of the import page", "src/feed/page.py")
        out = self.write([task("Read the partner feed", ["lint", "unit"])])
        self.assertNotIn("Kept test suggestions that are acceptance lines", out["card_text"])
        self.assertTrue(any("A browser check of the import page" in point for point in out["missed"]))

    def test_a_dismissed_suggestion_is_not_planned(self):
        self.suggest("dismiss", "Retry the import a hundred times", "AC2")
        preview = self.write([task("Read the partner feed", ["lint", "unit"])], yes=False)
        self.assertIn("Dismissed test suggestions, not planned:", preview["card_text"])
        self.assertIn("- Retry the import a hundred times (SG-", preview["card_text"])
        self.assertIn("- Import the feed a hundred times in a row. (spec)", preview["card_text"])
        self.assertFalse(any("hundred" in point for point in preview["missed"]))
        for row in (task("Retry the import a hundred times", ["lint", "unit"]),
                    task("Read the partner feed", ["lint", "unit"],
                         verify_note="unit: one row parses; unit: retry the import a hundred times"),
                    task("Import the feed a hundred times in a row", ["lint", "unit"])):
            text = self.refused([row])
            self.assertIn("A dismissed suggestion is not planned", text)


READS = "system: read the health endpoint on production; system: read the version on production"
WRITE = "prod-write; system: post one message to production"
RISK = "Task #2 posts one message to production; Person B says yes before it runs."


class Prod(Base):
    def first(self) -> dict:
        return task("Read the partner feed", ["lint", "unit", "system"], verify_note=f"unit: one row parses; {READS}")

    def plan(self, risks: list[str]) -> dict:
        return {"constraints": ["Standard library only."], "approach": ["One reader module."], "risks": risks}

    def test_a_prod_check_may_only_read(self):
        out = self.write([self.first()])
        self.assertIn("Prod lint before the cut:\nLint: 0 problems.", out["card_text"])
        self.assertEqual(self.created()["Read the partner feed"]["verify_note"], f"unit: one row parses; {READS}")
        writes = task("Read the partner feed again", ["lint", "system"],
                      verify_note="system: read the health endpoint on production; system: post one message to "
                                  "production")
        preview = self.write([writes], yes=False)
        self.assertIn("- Prod verify: T2 verifies on production with more than a read (system: post one message to "
                      "production)", preview["card_text"])
        self.assertIn("Lint: 1 problem.", preview["card_text"])
        text = self.refused([writes])
        self.assertIn("verifies on production with more than a read", text)
        self.assertIn("Lint: 1 problem. Nothing was written.", text)

    def test_a_prod_write_is_its_own_task_with_owner_yes_and_risks_line(self):
        out = self.write([self.first(), task("Post the first message", ["lint", "system"], verify_note=WRITE,
                                             owner="Person B")], plan=self.plan([RISK]), yes=False)
        self.assertIn("Writes to production, each its own task; your yes on this card is your yes for each one:\n"
                      "- T2 Post the first message (owner: Person B)", out["card_text"])
        self.assertIn("Lint: 0 problems.", out["card_text"])
        self.write([self.first(), task("Post the first message", ["lint", "system"], verify_note=WRITE,
                                       owner="Person B")], plan=self.plan([RISK]))
        made = self.created()["Post the first message"]
        self.assertEqual((made["owner"], made["verify_note"]), ("Person B", WRITE))
        plan = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        self.assertIn("- T2 posts one message to production; Person B says yes before it runs.", plan)

    def test_a_prod_write_task_needs_its_owner_and_risks_line(self):
        for owner, risks, missing in ((None, [RISK], "without an owner:."), ("Person B", [], "without a Risks line."),
                                      (None, [], "without an owner: and a Risks line.")):
            row = task("Post the first message", ["lint", "system"], verify_note=WRITE,
                       **({"owner": owner} if owner else {}))
            text = self.refused([self.first(), row], plan=self.plan(risks or ["The partner may change columns."]))
            self.assertIn(f"Prod write: T2 is a prod-write task {missing}", text)
            self.assertIn("Lint: 1 problem.", text)

    def test_each_item_is_read_and_only_a_prod_target_that_writes_is_flagged(self):
        edge = "the reader meets the production store"
        flagged = (("integration: delete rows in production", ["lint", "integration"], {"edge": edge}),
                   ("lint: delete rows in production", ["lint", "unit"], {}),
                   ("system: what-if delete rows in production", ["lint", "system"], {}),
                   ("system: dry-run then delete rows in production", ["lint", "system"], {}))
        for note, checks, over in flagged:
            text = self.refused([task("Clean the rows", checks, verify_note=note, **over)])
            self.assertIn(f"verifies on production with more than a read ({note})", text)
        never = (task("Clean the rows", ["lint", "unit"], verify_note="unit: delete rows in production"),
                 task("Share the shape", ["lint", "contract"],
                      verify_note="contract: post the message shape to production"),
                 task("Build the script", ["lint", "system"],
                      verify_note="system: compile the reader against production"),
                 task("Seed the copy", ["lint", "integration"], edge="the loader meets the copy",
                      verify_note="integration: load rows into PROD-like tables"),
                 task("Write main.prod.bicepparam with the new values", ["manual"]))
        out = self.write(list(never), yes=False)
        self.assertIn("Prod lint before the cut:\nLint: 0 problems.", out["card_text"])
        self.write(list(never))

    def lint_now(self) -> dict:
        return plan_word(self.root, ["lint", SLUG], None)

    def test_a_pure_compile_or_build_item_is_never_flagged(self):
        pure = ("system: compile the project locally", "system: bicep build main.bicep",
                "system: build-params for the local template", "system: compile the reader against production")
        rows = [task(f"Build step {n}", ["lint", "system"], verify_note=note) for n, note in enumerate(pure, 1)]
        out = self.write(rows, yes=False)
        self.assertIn("Prod lint before the cut:\nLint: 0 problems.", out["card_text"])
        self.write(rows)
        self.assertEqual({self.created()[row["label"]]["verify_note"] for row in rows}, set(pure))
        self.assertEqual(self.lint_now()["text"], "Lint: 0 problems.\n")

    def test_a_compile_or_build_item_that_writes_to_production_is_flagged(self):
        from crav1_2.repo import append_typed  # noqa: PLC0415

        compound = ("system: compile then delete rows in production",
                    "system: bicep build then update the production database",
                    "system: compile and drop the old rows in production",
                    "system: compile the delete script against production")
        for note in compound:
            row = task("Build and clean", ["lint", "system"], verify_note=note)
            preview = self.write([row], yes=False)
            self.assertIn(f"verifies on production with more than a read ({note})", preview["card_text"])
            self.assertIn("Lint: 1 problem.", preview["card_text"])
            text = self.refused([row])
            self.assertIn(f"verifies on production with more than a read ({note})", text)
        # A task added after the cut is read by plan lint as the spec is now.
        self.write([self.first()])
        self.assertEqual(self.lint_now()["text"], "Lint: 0 problems.\n")
        slice_id = self.created()["Read the partner feed"]["slice"]
        append_typed(self.root, "task.created", {"slice": slice_id, "label": "Build and clean", "checks": ["system"],
                                                 "verify_note": compound[1]}, "hand")
        later = self.lint_now()["text"]
        self.assertIn(f"verifies on production with more than a read ({compound[1]})", later)
        self.assertIn("Lint: 1 problem.", later)

    def test_a_manual_prod_task_that_changes_data_needs_owner_and_risks(self):
        row = task("Drop the old rows in production by hand", ["manual"], steps=["Open the production console"])
        text = self.refused([row])
        self.assertIn("Prod write: T1 is a manual task that writes to production without an owner: and a Risks line",
                      text)
        self.write([{**row, "owner": "Person B"}],
                   plan=self.plan(["Task #1 drops the old rows in production; Person B says yes first."]))
        self.assertEqual(self.created()["Drop the old rows in production by hand"]["owner"], "Person B")

    def test_plan_lint_and_the_repo_lint_read_the_spec_as_it_is_now(self):
        import os  # noqa: PLC0415
        import subprocess  # noqa: PLC0415
        import sys  # noqa: PLC0415

        from crav1_2.lint import lint_repo  # noqa: PLC0415
        from support import V2  # noqa: PLC0415

        self.write([self.first(), task("Post the first message", ["lint", "system"], verify_note=WRITE,
                                       owner="Person B")], plan=self.plan([RISK]))
        clean = plan_word(self.root, ["lint", SLUG], None)
        self.assertEqual((clean["ok"], clean["text"]), (True, "Lint: 0 problems.\n"))
        self.assertIn("review-plan", clean["ending"])
        self.assertEqual([row for row in lint_repo(self.root) if row["code"].startswith("prod-")], [])
        # The Risks line is taken out of plan.md by hand: the lint names the production write again.
        path = self.root / SPECS / SLUG / "plan.md"
        path.write_text(path.read_text(encoding="utf-8").replace("- T2 posts one message to production; Person B "
                                                                 "says yes before it runs.", "- None named."),
                        encoding="utf-8")
        env = {**os.environ, "PYTHONPATH": str(V2)}
        done = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "plan", "lint", SLUG, "plain"],
                              cwd=self.root, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Prod write: T2 is a prod-write task without a Risks line.", done.stdout)
        self.assertIn("Lint: 1 problem.", done.stdout)
        found = [row for row in lint_repo(self.root) if row["code"].startswith("prod-")]
        self.assertEqual([(row["code"], row["spec"]) for row in found], [("prod-write", SLUG)])
        self.assertIn("without a Risks line", found[0]["message"])

    def test_the_lint_counts_every_problem(self):
        from crav1_2.plan_checks import lint_line, prod_problems  # noqa: PLC0415

        rows = [{"handle": "T1", "checks": ["system"], "verify_note": "system: post one message to production"},
                {"handle": "T2", "checks": ["system"], "verify_note": WRITE}]
        problems = prod_problems(rows, [])
        self.assertEqual(len(problems), 2)
        self.assertEqual(lint_line(problems), "Lint: 2 problems.")
        self.assertEqual(lint_line([]), "Lint: 0 problems.")


class SkillText(unittest.TestCase):
    def read(self) -> str:
        from support import V2  # noqa: PLC0415

        return (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "make-plan.md").read_text(encoding="utf-8")

    def test_make_plan_names_the_kinds(self):
        text = self.read()
        for word in ("`unit`", "`system`", "`browser`", "`integration`", "`contract`", "`load`", "`speed`",
                     "`accessibility`", "`ui`", "`golden`", "`property`", "`verify_note`", "`edge`"):
            self.assertIn(word, text)
        self.assertIn("A kind is one check or many", text)
        self.assertIn("Smoke after deploy, chaos and fuzzing for its own sake stay out", text)
        self.assertIn("A property check for an algorithm stays.", text)

    def test_make_plan_names_the_no_linter_stop(self):
        text = self.read()
        for words in ("**No linter.**", "never install one", "set `linter` to `none`", "the cut stops before Build",
                      "names no build command", "`add-one`", "`go-on-without`", "`no_linter`"):
            self.assertIn(words, text)

    def test_make_plan_names_the_algorithm_regression_and_edge_rules(self):
        text = self.read()
        for words in ("`algorithm`", "at least three named checks", "corner cases of the behaviour the spec states",
                      "`touches`", "gets a regression check", "Regression is a named check, not a kind",
                      "**Two parts that meet** are named in `edge` and get an `integration` check"):
            self.assertIn(words, text)
        self.assertIn("The guided and host-setup runs come in a later version.", text)

    def test_make_plan_names_the_kept_and_dismissed_suggestions(self):
        text = self.read()
        for words in ("**Kept test suggestions**", "is already an acceptance line", "keeps the kind the suggestion "
                      "names", "`## Dismissed test suggestions`, is not planned"):
            self.assertIn(words, text)

    def test_make_plan_names_the_prod_rule_and_the_lint(self):
        text = self.read()
        for words in ("**Production verify.**", "A check on production may only read: health, version, config, or "
                      "that a resource exists", "`prod-write` as one item of its `verify_note`, its `owner`, the "
                      "user's yes on the card, and a Risks line", "**The prod lint** reads each `;` item",
                      "`integration:` items included", "`main.prod.bicepparam`", "`PROD-like`",
                      "a local compile item that is purely a compile or build step are never flagged",
                      "`plan lint <slug> plain`", "`Lint: N problems.`"):
            self.assertIn(words, text)

    def test_make_plan_names_the_security_mapping(self):
        text = self.read()
        for words in ("**Kept security checks**", "`crav1/sot/system/security.md`", "`## Security` section",
                      '`{"FN-1JA6": "#2"}`', '`{"SEC1": "covered by T1"}`', "The yes is refused while a check has no "
                      "task", "`clash: <the non-goal>`", "names tighten-spec"):
            self.assertIn(words, text)


class HelpAndEvents(unittest.TestCase):
    def test_the_help_names_plan_lint_and_the_plan_write_keys(self):
        import contextlib  # noqa: PLC0415
        import io  # noqa: PLC0415

        from crav1_2 import cli  # noqa: PLC0415

        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            cli._usage()
        text = out.getvalue()
        self.assertIn("plan lint <slug> reads the spec's plan as it is now", text)
        self.assertIn("ends with `Lint: N problems.`", text)
        self.assertIn('{"plan", "linter"?, "no_linter"?, "missed"?, "security"?, "tasks"}', text)

    def test_events_md_names_verify_note_and_owner_on_task_created(self):
        from support import V2  # noqa: PLC0415

        text = (V2 / "docs" / "flows" / "events.md").read_text(encoding="utf-8")
        row = next(line for line in text.splitlines() if "| `task.created` |" in line)
        self.assertIn("`verify_note` (the task's named checks, items split by `;`, C071)", row)
        self.assertIn("`owner` (who owns a production write, C071)", row)


if __name__ == "__main__":
    unittest.main()
