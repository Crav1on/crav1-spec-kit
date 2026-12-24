"""2.0.0-alpha.8: the rerun planner, content fingerprints, and the part walk record.

Three synthetic slices: contoso-fresh (no events), contoso-changed (one section
changes after every part finished), and partner-b-feed (a finding names a part).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.errors import EngineError, SchemaError
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events, part_key
from crav1_2.lint import lint_events, lint_repo
from crav1_2.parts import (
    fingerprint,
    item_block,
    part_finish,
    part_reopen,
    parts_view,
    plan,
    sections,
)
from crav1_2.paths import PROJECT_DIR
from crav1_2.ready_check import evaluate
from crav1_2.refs import bare_codes
from crav1_2.repo import read_events, rebuild_views
from crav1_2.schema import validate_event
from crav1_2.views import view_files
from support import SPECS, V2, fact_event, note_event, remove, ulid_n

import flow_fixtures as fx
import ready_event_fixtures

FLOW = "tighten-and-plan"


def rerun_ids(out: dict) -> list[str]:
    return [row["part"] for row in out["rerun"]]


def snapshot(project) -> dict:
    return {
        path.relative_to(project).as_posix(): path.read_bytes()
        for path in sorted(project.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def run(cwd, *args):
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
        cwd=cwd, text=True, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(V2)},
    )


def part_event(n: int, kind: str, data: dict, at: str = "2026-11-27T10:00:00+01:00") -> dict:
    return {"v": 1, "id": ulid_n(n), "at": at, "by": "engine", "run": "s-0002", "type": kind, "data": data}


class Fingerprints(unittest.TestCase):
    def test_content_not_line_ends_or_trailing_space(self):
        self.assertEqual(fingerprint("a\r\nb\r\n"), fingerprint("a\nb\n"))
        self.assertEqual(fingerprint("a  \nb\n\n"), fingerprint("a\nb"))
        self.assertNotEqual(fingerprint("a\nb"), fingerprint("a\nc"))
        self.assertEqual(fingerprint(None), "absent")
        self.assertRegex(fingerprint(""), r"^[0-9a-f]{16}$")

    def test_sections_and_items(self):
        found = sections(fx.SPEC_1X, {"acceptance-criteria": "acceptance-checks"})
        self.assertIn("acceptance-checks", found)
        self.assertIn("Given the day's orders", found["acceptance-checks"])
        self.assertNotIn("- C1:", found["acceptance-checks"])
        block, section = item_block(fx.SPEC, "AC1")
        self.assertTrue(block.startswith("### AC1: Partner B gets the daily feed"))
        self.assertEqual(section, "acceptance-checks")
        block, section = item_block(fx.SPEC, "C2")
        self.assertEqual(block.strip(), "- C2: The file is under 20 MB.")
        self.assertEqual(section, "constraints")
        self.assertEqual(item_block(fx.SPEC, "C9"), (None, None))

    def test_a_heading_inside_a_fence_is_text(self):
        text = "## Goals\n```text\n## Constraints\n```\n- one\n## Constraints\n- two\n"
        found = sections(text)
        self.assertIn("## Constraints", found["goals"])
        self.assertEqual(found["constraints"].strip(), "- two")


class FreshSlice(unittest.TestCase):
    def setUp(self):
        self.project = fx.make_project(fx.FRESH, init=False)
        self.addCleanup(remove, self.project)

    def test_first_run_runs_every_part_in_order_and_writes_nothing(self):
        before = snapshot(self.project)
        out = plan(self.project, FLOW, "contoso-fresh")
        self.assertEqual(rerun_ids(out), fx.ORDER)
        self.assertEqual(out["skipped"], [])
        self.assertTrue(all(row["reason"] == "it has not finished on this spec yet" for row in out["rerun"]))
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}walk contoso-fresh`", out["text"])  # 2.0.0-alpha.34: the walk runs the parts
        self.assertEqual(snapshot(self.project), before)

    def test_writes_need_init(self):
        with self.assertRaises(EngineError) as caught:
            part_finish(self.project, FLOW, "contoso-fresh", "tighten-scope")
        self.assertIn("run init first", caught.exception.message)

    def test_parts_lists_not_run_yet(self):
        out = parts_view(self.project, "contoso-fresh")
        self.assertIn("- Cut the tasks (cut-tasks): not run yet.", out["text"])
        self.assertIn("Source: no event log yet", out["text"])


class ChangedSection(unittest.TestCase):
    slug = "contoso-changed"

    def setUp(self):
        self.project = fx.make_project(fx.CHANGED)
        self.addCleanup(remove, self.project)
        fx.finish_all(self.project, self.slug)

    def test_nothing_changed_reruns_nothing(self):
        out = plan(self.project, FLOW, self.slug)
        self.assertEqual(out["rerun"], [])
        self.assertEqual([row["part"] for row in out["skipped"]], fx.ORDER)
        self.assertIn("Rerun: none.", out["text"])
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}walk ready-check contoso-changed`", out["text"])

    def test_one_changed_section_reruns_its_readers_and_their_downstream(self):
        fx.edit(self.project, self.slug, "spec.md", "under 20 MB", "under 10 MB")
        out = plan(self.project, FLOW, self.slug)
        self.assertEqual(rerun_ids(out), ["tighten-constraints", "code-check", "plan-approach", "cut-tasks", "review-plan"])
        reasons = {row["part"]: row["reason"] for row in out["rerun"]}
        self.assertEqual(reasons["tighten-constraints"],
                         "it reads Constraints (spec:constraints), which changed since it finished")
        self.assertEqual(reasons["cut-tasks"],
                         "it reads Approach (plan:approach), which Plan the approach and risks (plan-approach) writes")
        self.assertEqual([row["part"] for row in out["skipped"]],
                         ["tighten", "tighten-scope", "tighten-checks", "patch-catalog", "settle-questions"])

    def test_the_1x_heading_alias_is_read(self):
        fx.edit(self.project, self.slug, "spec.md", "Then partner B gets one file", "Then partner B gets two files")
        out = plan(self.project, FLOW, self.slug)
        self.assertEqual(rerun_ids(out), ["tighten-checks", "code-check", "plan-approach", "cut-tasks", "review-plan"])
        self.assertIn("Acceptance checks (spec:acceptance-checks)", out["rerun"][0]["reason"])

    def test_touching_the_file_or_another_section_reruns_nothing(self):
        path = self.project / SPECS / self.slug / "spec.md"
        stat = path.stat()
        os.utime(path, (stat.st_atime + 3600, stat.st_mtime + 3600))
        self.assertEqual(plan(self.project, FLOW, self.slug)["rerun"], [])
        fx.edit(self.project, self.slug, "spec.md", "approves the file layout", "approves the layout")
        self.assertEqual(plan(self.project, FLOW, self.slug)["rerun"], [])

    def test_crlf_and_lf_give_the_same_fingerprint(self):
        path = self.project / SPECS / self.slug / "spec.md"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(plan(self.project, FLOW, self.slug)["rerun"], [])

    def test_changed_words_name_the_input(self):
        out = plan(self.project, FLOW, self.slug, changed_words=["Constraints"])
        self.assertEqual(rerun_ids(out), ["tighten-constraints", "code-check", "plan-approach", "cut-tasks", "review-plan"])
        self.assertEqual(out["rerun"][0]["reason"], "it reads Constraints (spec:constraints), which changed")
        self.assertEqual(out["changed"], ["spec:constraints"])
        by_id = plan(self.project, FLOW, self.slug, changed_words=["C2"])
        self.assertEqual(rerun_ids(by_id), ["tighten-constraints", "code-check", "plan-approach", "cut-tasks", "review-plan"])
        self.assertIn("Changed: The file is under 20 MB (spec-id:C2).", by_id["text"])
        two = plan(self.project, FLOW, self.slug, changed_words=["Open", "questions", "T2"])
        self.assertEqual(two["changed"], ["questions:all", "tasks:T2"])
        self.assertEqual(rerun_ids(two), ["settle-questions", "cut-tasks", "review-plan"])
        sot = plan(self.project, FLOW, self.slug, changed_words=["sot"])
        self.assertEqual(rerun_ids(sot), fx.ORDER)  # the SoT is read early, so every part after it reruns
        with self.assertRaises(EngineError) as caught:
            plan(self.project, FLOW, self.slug, changed_words=["Budget"])
        self.assertIn("Budget is not an input", caught.exception.message)

    def test_a_new_note_reruns_its_readers(self):
        from crav1_2.repo import append_events

        append_events(self.project, [note_event(90)])
        out = plan(self.project, FLOW, self.slug)
        self.assertEqual(rerun_ids(out)[:3], ["tighten", "tighten-scope", "tighten-checks"])
        self.assertIn("SoT notes (sot:all), which changed since it finished", out["rerun"][0]["reason"])


class FindingNamesAPart(unittest.TestCase):
    slug = "partner-b-feed"

    def setUp(self):
        self.project = fx.make_project(fx.FINDING)
        self.addCleanup(remove, self.project)
        fx.finish_all(self.project, self.slug)

    def test_a_finding_reruns_that_part_and_its_dependents_only(self):
        before = snapshot(self.project)
        out = plan(self.project, FLOW, self.slug, finding_words=["tighten-checks", "Acceptance", "checks"])
        self.assertEqual(rerun_ids(out), ["tighten-checks", "code-check", "plan-approach", "cut-tasks", "review-plan"])
        self.assertEqual(out["finding"], {"part": "tighten-checks", "what": "spec:acceptance-checks"})
        self.assertEqual(out["rerun"][0]["reason"],
                         "the finding names it: it touched Acceptance checks (spec:acceptance-checks)")
        self.assertEqual([row["part"] for row in out["skipped"]],
                         ["tighten", "tighten-scope", "tighten-constraints", "patch-catalog", "settle-questions"])
        self.assertEqual(snapshot(self.project), before)

    def test_a_finding_on_one_output_follows_only_that_output(self):
        out = plan(self.project, FLOW, self.slug, finding_words=["Tighten the goals and scope (tighten-scope)", "Non-goals"])
        self.assertEqual(rerun_ids(out), ["tighten-scope"])
        wide = plan(self.project, FLOW, self.slug, finding_words=["tighten-scope", "Problem"])
        self.assertEqual(rerun_ids(wide), ["tighten-scope", "tighten-checks", "tighten-constraints", "code-check",
                                           "patch-catalog", "settle-questions", "plan-approach", "cut-tasks", "review-plan"])

    def test_a_finding_must_name_a_known_part_and_what_it_touches(self):
        for words, needle in (
            (["nope", "Goals"], "has no part named nope"),
            (["settle-questions", "Constraints"], "does not read or write Constraints (spec:constraints)"),
            (["settle-questions"], "names the part and what it touched"),
        ):
            with self.subTest(words=words):
                with self.assertRaises(EngineError) as caught:
                    plan(self.project, FLOW, self.slug, finding_words=words)
                self.assertIn(needle, caught.exception.message)

    def test_reopen_records_the_finding_and_the_plan_follows_it(self):
        out = part_reopen(self.project, FLOW, self.slug, ["settle-questions", "questions"])
        self.assertEqual(out["event"]["type"], "part.reopened")
        self.assertEqual(out["event"]["data"]["finding"], {"part": "settle-questions", "what": "questions:all"})
        self.assertEqual(out["event"]["data"]["reason"], "a finding touched Open questions (questions:all)")
        planned = plan(self.project, FLOW, self.slug)
        self.assertEqual(rerun_ids(planned), ["settle-questions", "cut-tasks", "review-plan"])
        self.assertTrue(planned["rerun"][0]["reason"].startswith("it was reopened: a finding touched"))
        shown = parts_view(self.project, self.slug)["text"]
        self.assertIn("Settle the open questions (settle-questions): reopened", shown)
        self.assertIn("Finding: Settle the open questions (settle-questions) touched Open questions "
                      "(questions:all).", shown)
        # Finishing it again without changing what it writes leaves the rest untouched.
        part_finish(self.project, FLOW, self.slug, "settle-questions")
        self.assertEqual(rerun_ids(plan(self.project, FLOW, self.slug)), [])
        # When it does change what it writes, its readers rerun.
        part_reopen(self.project, FLOW, self.slug, ["settle-questions", "questions"])
        # The open questions are on the log (2.0.0-alpha.35): a question opened on the spec is what changed.
        from crav1_2.ids import new_id
        from crav1_2.repo import append_events
        from crav1_2.ship_git import event

        slice_id = new_id("slice")
        append_events(self.project, [
            event("slice.created", {"slice": slice_id, "slug": self.slug, "label": "Partner B feed"}),
            event("question.opened", {"slice": slice_id, "question": new_id("question"),
                                      "text": "Who is told when the certificate is about to expire?"})])
        part_finish(self.project, FLOW, self.slug, "settle-questions")
        after = plan(self.project, FLOW, self.slug)
        self.assertEqual(rerun_ids(after), ["cut-tasks", "review-plan"])
        self.assertEqual(after["rerun"][0]["reason"],
                         "it reads Open questions (questions:all), which changed since it finished")

    def test_reopen_with_a_reason_only(self):
        out = part_reopen(self.project, FLOW, self.slug, ["cut-tasks", "because", "partner", "B", "split", "the", "file"])
        self.assertEqual(out["event"]["data"]["reason"], "partner B split the file")
        self.assertNotIn("finding", out["event"]["data"])
        self.assertEqual(rerun_ids(plan(self.project, FLOW, self.slug)), ["cut-tasks", "review-plan"])

    def test_the_write_words_refuse_unknown_parts_and_write_nothing(self):
        before = snapshot(self.project)
        for call in (
            lambda: part_finish(self.project, FLOW, self.slug, "nope"),
            lambda: part_reopen(self.project, FLOW, self.slug, ["nope", "Goals"]),
            lambda: part_reopen(self.project, FLOW, self.slug, ["cut-tasks"]),
            lambda: part_finish(self.project, "no-such-flow", self.slug, "cut-tasks"),
            lambda: part_finish(self.project, FLOW, "no-such-slice", "cut-tasks"),
        ):
            with self.assertRaises(EngineError):
                call()
        self.assertEqual(snapshot(self.project), before)
        for args in (("part-finish", FLOW, self.slug, "nope"), ("part-reopen", FLOW, self.slug, "nope", "Goals")):
            done = run(self.project, *args)
            self.assertEqual(done.returncode, 2)
            self.assertIn("has no part named nope", done.stderr)
        self.assertEqual(snapshot(self.project), before)

    def test_finish_and_reopen_in_the_same_second_fold_in_order(self):
        for _ in range(5):
            part_reopen(self.project, FLOW, self.slug, ["cut-tasks", "because", "again"])
            part_finish(self.project, FLOW, self.slug, "cut-tasks")
            rec = fold_events(read_events(self.project))["parts"][part_key(FLOW, self.slug, "cut-tasks")]
            self.assertEqual(rec["state"], "finished")


class Events(unittest.TestCase):
    def setUp(self):
        self.project = fx.make_project(fx.FINDING)
        self.addCleanup(remove, self.project)

    def test_new_kinds_append_fold_and_load(self):
        fx.finish_all(self.project, "partner-b-feed")
        part_reopen(self.project, FLOW, "partner-b-feed", ["plan-approach", "Risks"])
        events = load_jsonl((self.project / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8"))
        self.assertEqual([event["type"] for event in events], ["part.finished"] * len(fx.ORDER) + ["part.reopened"])
        finished = events[1]["data"]  # tighten-scope; tighten comes first since 2.0.0-alpha.34
        self.assertEqual(list(finished), ["flow", "spec", "part", "inputs", "outputs"])
        self.assertEqual(sorted(finished["inputs"]), ["sot:all", "spec:goals", "spec:non-goals", "spec:problem"])
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{16}|absent", value) for value in finished["inputs"].values()))
        state = fold_events(events)
        rec = state["parts"][part_key(FLOW, "partner-b-feed", "plan-approach")]
        self.assertEqual(rec["state"], "reopened")
        self.assertEqual(rec["reopened"]["finding"], {"part": "plan-approach", "what": "plan:risks"})
        self.assertTrue(rec["inputs"])
        self.assertEqual(lint_repo(self.project), [])
        reversed_state = fold_events(list(reversed(events)))
        self.assertEqual(reversed_state["parts"], state["parts"])

    def test_part_started_folds(self):
        events = [validate_event(part_event(1, "part.started", {"flow": FLOW, "spec": "partner-b-feed",
                                                                 "part": "cut-tasks"}))]
        rec = fold_events(events)["parts"][part_key(FLOW, "partner-b-feed", "cut-tasks")]
        self.assertEqual(rec["state"], "started")
        self.assertEqual(lint_events(events), [])

    def test_old_logs_load_and_views_are_unchanged(self):
        old = [validate_event(note_event()), fact_event()]
        state = fold_events(old)
        self.assertEqual(state["parts"], {})
        finished = validate_event(part_event(5, "part.finished", {
            "flow": FLOW, "spec": "partner-b-feed", "part": "cut-tasks",
            "inputs": {"tasks:all": "0123456789abcdef"}, "outputs": {"tasks:all": "absent"},
        }))
        self.assertEqual(view_files(fold_events(old)), view_files(fold_events(old + [finished])))
        log = self.project / PROJECT_DIR /"events.jsonl"
        log.write_text("".join(json.dumps(event) + "\n" for event in old), encoding="utf-8")
        first = rebuild_views(self.project)
        pages = {rel: (self.project / rel).read_bytes() for rel in first["wrote"]}
        with log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(finished) + "\n")
        second = rebuild_views(self.project)
        self.assertEqual(first["wrote"], second["wrote"])
        self.assertEqual(pages, {rel: (self.project / rel).read_bytes() for rel in second["wrote"]})

    def test_schema_refuses_bad_part_events(self):
        good = {"flow": FLOW, "spec": "partner-b-feed", "part": "cut-tasks",
                "inputs": {"tasks:all": "0123456789abcdef"}, "outputs": {"tasks:all": "absent"}}
        cases = [
            ("part.finished", {**good, "inputs": {"tasks:all": "nothex"}}, "fingerprint"),
            ("part.finished", {**good, "inputs": {"wiki:home": "absent"}}, "input code"),
            ("part.finished", {**good, "outputs": {}}, "outputs is empty"),
            ("part.finished", {**good, "extra": 1}, "unknown data field"),
            ("part.finished", {**good, "part": "Cut Tasks"}, "part has the wrong id shape"),
            ("part.reopened", {"flow": FLOW, "spec": "partner-b-feed", "part": "cut-tasks"}, "missing data field reason"),
            ("part.reopened", {"flow": FLOW, "spec": "partner-b-feed", "part": "cut-tasks", "reason": "x",
                               "finding": {"part": "cut-tasks"}}, "finding needs"),
            ("part.started", {"flow": FLOW, "spec": "Partner B", "part": "cut-tasks"}, "spec has the wrong id shape"),
        ]
        for kind, data, needle in cases:
            with self.subTest(kind=kind, needle=needle):
                with self.assertRaises(SchemaError) as caught:
                    validate_event(part_event(9, kind, data))
                self.assertIn(needle, caught.exception.message)

    def test_ready_check_is_the_same_with_part_events_in_the_log(self):
        # 2.0.0-alpha.34: on an event-log fixture; part events never change a task's state.
        fixture = ready_event_fixtures.build_all()["all_ready"]
        project = ready_event_fixtures.make_project(fixture)
        self.addCleanup(remove, project)
        before = evaluate(project, fixture["slug"], "person A")
        part = ready_event_fixtures.Log(fixture["slug"])
        part.events = []
        part.add("part.started", {"flow": FLOW, "spec": fixture["slug"], "part": "cut-tasks"})
        part.add("part.finished", {"flow": FLOW, "spec": fixture["slug"], "part": "cut-tasks",
                                   "inputs": {"spec:scope": "a" * 16}, "outputs": {"tasks:all": "b" * 16}})
        ready_event_fixtures.write_log(project, part)
        after = evaluate(project, fixture["slug"], "person A")
        self.assertEqual(len(read_events(project)), len(fixture["log"].events) + 2)
        for key in ("result", "counts", "tasks", "can_start", "held", "questions", "warnings", "problems"):
            self.assertEqual(before[key], after[key], key)


class EndingsAndReferences(unittest.TestCase):
    """Every command's text ends with exactly one Run next block, and names parts plain name first."""

    def setUp(self):
        self.project = fx.make_project(fx.FRESH, fx.FINDING)
        self.addCleanup(remove, self.project)
        fx.finish_all(self.project, "partner-b-feed")
        broken = self.project / "broken.yaml"
        broken.write_text("flow: b\nname: B\nfiles: []\nparts: []\n", encoding="utf-8")

    def outputs(self) -> dict[str, str]:
        calls = {
            "flow show": ("flow", "show", FLOW),
            "flow check": ("flow", "check", FLOW),
            "flow check problems": ("flow", "check", "broken.yaml"),
            "flow plan fresh": ("flow", "plan", FLOW, "contoso-fresh"),
            "flow plan none": ("flow", "plan", FLOW, "partner-b-feed"),
            "flow plan finding": ("flow", "plan", FLOW, "partner-b-feed", "finding", "plan-approach", "Risks"),
            "flow plan changed": ("flow", "plan", FLOW, "partner-b-feed", "changed", "Constraints", "plain"),
            "parts": ("parts", "partner-b-feed"),
            "part-reopen": ("part-reopen", FLOW, "partner-b-feed", "cut-tasks", "because", "partner", "B", "asked"),
            "part-finish": ("part-finish", FLOW, "partner-b-feed", "cut-tasks"),
        }
        out = {}
        for label, args in calls.items():
            done = run(self.project, *args)
            self.assertIn(done.returncode, (0, 1), f"{label}: {done.stderr}")
            out[label] = done.stdout
        return out

    def test_one_run_next_block_and_plain_names_first(self):
        part_ids = set(fx.ORDER)
        for label, text in self.outputs().items():
            with self.subTest(command=label):
                lines = text.splitlines()
                self.assertEqual(sum(1 for line in lines if line.startswith("Run next:")), 1, text)
                self.assertFalse(any(line.startswith("Next:") for line in lines), text)
                self.assertLessEqual(sum(1 for line in lines if line.startswith("Also recorded:")), 1)
                run_next = text[text.index("Run next:"):]
                self.assertNotIn("Wrote nothing", run_next)
                self.assertEqual(bare_codes(text), [], text)
                for part in part_ids:
                    for match in re.finditer(rf"(?<![\w-]){re.escape(part)}(?![\w-])", text):
                        before = text[:match.start()]
                        if re.search(r"`/[a-z0-9-]+ $", before):
                            continue  # a command word that shares the part's name (2.0.0-alpha.35: settle-questions)
                        self.assertTrue(before.endswith("("), f"{part} is shown without its name in {label}")
                        self.assertRegex(before[:-1], r"[A-Za-z]\s$")
                for code in re.finditer(r"\((?:spec|plan|tasks|sot|decisions|spec-id):[^)]+\)", text):
                    self.assertRegex(text[:code.start()], r"[A-Za-z0-9]\s$")

    def test_read_only_commands_write_nothing(self):
        before = snapshot(self.project)
        for args in (("flow", "show", FLOW), ("flow", "check", FLOW), ("parts", "partner-b-feed"),
                     ("flow", "plan", FLOW, "partner-b-feed", "changed", "Goals")):
            done = run(self.project, *args)
            self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(snapshot(self.project), before)


if __name__ == "__main__":
    unittest.main()
