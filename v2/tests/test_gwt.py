"""Audit item 7: the Given/When/Then parser reports problems with their line.

The phase 2 hook already parsed scenarios (2.0.0-alpha.8). These tests pin
the checks this build adds or sharpens: a missing Then, a duplicate id, an
unknown reference, and a malformed keyword, each with its line, in LF and
CRLF specs, through lint, the scenarios listing, and the read-only ready check.
Invented content and generic names only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from support import SPECS, V2, make_2_0_spec, remove, snapshot, temp_dir

from crav1_2.ready_check import evaluate
from crav1_2.scenarios import parse_spec, scenario_report, scenarios_without_tests

GOOD = """# Sample-org feed

## Constraints

- C1: The nightly window opens at 01:00.

## Acceptance checks

- The feed MUST keep every row.

### AC1: Person B sends the nightly file
Given the nightly window from C1 is open
And person B has a signed certificate
When person B sends the file
Then sample-org stores every row
But no row is sent twice

### AC2: A late file is accepted once
Given a file that arrived after the window
When person A accepts it as in AC1
Then the file is stored
And the late flag is set

### AC3: The file carries a <state> header
Given a file with a <state> header
When person B sends it
Then sample-org answers <reply>

Examples:
| state | reply |
| --- | --- |
| valid | accepted |
| broken | refused |
"""

BAD = """# Sample-org feed

## Acceptance checks

### AC1: Person B sends the nightly file
Given the nightly window is open
When person B sends the file

### AC2: Person A reads the report
Given a stored file
When person A opens the report
Then the rows from AC9 show

### AC2: Person A exports the report
given a stored file
When person A exports the report
Then: the export starts
Then
"""


def lines_of(report, code):
    return sorted(row["line"] for row in report["problems"] if row["code"] == code)


class Parser(unittest.TestCase):
    def test_well_formed_scenarios_parse_to_plain_data(self):
        report = scenario_report(GOOD, "sample-org-feed")
        self.assertTrue(report["ok"], report["problems"])
        self.assertEqual([row["id"] for row in report["scenarios"]], ["AC1", "AC2", "AC3"])
        first = report["scenarios"][0]
        self.assertEqual(first["name"], "Person B sends the nightly file")
        self.assertEqual([step["keyword"] for step in first["steps"]], ["Given", "And", "When", "Then", "But"])
        self.assertEqual(first["steps"][0], {"keyword": "Given", "text": "the nightly window from C1 is open", "line": 12})
        self.assertEqual(report["scenarios"][2]["examples"]["rows"], [["valid", "accepted"], ["broken", "refused"]])
        # Plain data: the report survives a JSON round trip unchanged.
        self.assertEqual(json.loads(json.dumps(report)), report)
        self.assertEqual(report["text"], "3 scenarios, 0 problems.\n")

    def test_each_problem_is_reported_with_its_line(self):
        report = scenario_report(BAD, "sample-org-feed")
        self.assertFalse(report["ok"])
        self.assertEqual(lines_of(report, "scenario-then-missing"), [5])
        self.assertEqual(lines_of(report, "scenario-id-duplicate"), [14])
        self.assertEqual(lines_of(report, "scenario-ref-unknown"), [12])
        self.assertEqual(lines_of(report, "scenario-keyword"), [15, 17, 18])
        unknown = next(row for row in report["problems"] if row["code"] == "scenario-ref-unknown")
        self.assertIn("AC9", unknown["message"])
        self.assertEqual(unknown["id"], "AC2")
        keyword = {row["line"]: row["message"] for row in report["problems"] if row["code"] == "scenario-keyword"}
        self.assertIn("starts with given", keyword[15])
        self.assertIn("Write Given", keyword[15])
        self.assertIn("starts with Then:", keyword[17])
        self.assertIn("no step text", keyword[18])
        self.assertEqual([row["line"] for row in report["problems"]], sorted(row["line"] for row in report["problems"]))
        for row in report["problems"]:
            self.assertIn(f"- line {row['line']}: {row['message']} ({row['code']})", report["text"])

    def test_a_reference_to_a_known_id_is_fine(self):
        report = scenario_report(GOOD)
        self.assertEqual(lines_of(report, "scenario-ref-unknown"), [])
        text = GOOD.replace("as in AC1", "as in AC7").replace("from C1", "from C4")
        report = scenario_report(text)
        self.assertEqual(lines_of(report, "scenario-ref-unknown"), [12, 20])

    def test_crlf_specs_give_the_same_report(self):
        for text in (GOOD, BAD):
            lf = scenario_report(text, "sample-org-feed")
            crlf = scenario_report(text.replace("\n", "\r\n"), "sample-org-feed")
            self.assertEqual(lf, crlf)
        self.assertFalse(any("\r" in step["text"] for row in scenario_report(GOOD.replace("\n", "\r\n"))["scenarios"]
                             for step in row["steps"]))

    def test_steps_keep_their_lines(self):
        parsed = parse_spec(GOOD)
        steps = parsed["scenarios"][1].as_dict()["steps"]
        self.assertEqual([step["line"] for step in steps], [19, 20, 21, 22])


class Hooks(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        self.slice = self.root / SPECS / "sample-org-feed"
        self.slice.mkdir(parents=True)
        (self.slice / "tasks.md").write_text("- [ ] T1: Add the nightly import\n", encoding="utf-8")

    def _run(self, *args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
            cwd=self.root, text=True, capture_output=True,
            env={**os.environ, "PYTHONPATH": str(V2)},
        )

    def test_ready_check_lists_problems_and_writes_nothing(self):
        # 2.0.0-alpha.34: the scenarios listing reports the problems; the ready check reads the log only, so it
        # names where the listing lives and never reads the broken spec.
        (self.slice / "spec.md").write_bytes(BAD.replace("\n", "\r\n").encode("utf-8"))
        before = snapshot(self.root)
        problems = scenarios_without_tests(self.slice)["problems"]
        # The second AC2's only Given is malformed, so it also lacks a Given (scenario-steps).
        self.assertEqual(sorted({row["code"] for row in problems}), [
            "scenario-id-duplicate", "scenario-keyword", "scenario-ref-unknown", "scenario-steps",
            "scenario-then-missing",
        ])
        self.assertIn((5, "Person B sends the nightly file (AC1) has no Then step."),
                      {(row["line"], row["message"]) for row in problems})
        out = evaluate(self.root, "sample-org-feed", "person A")
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(out["wrote"], [])
        self.assertFalse(out["scenarios"]["checked"])
        self.assertNotIn("Scenario problems", out["text"])
        self.assertEqual(out["text"].count("Run next:"), 1)
        self.assertNotIn("Scenario problems", evaluate_good(self))

    def test_hook_on_a_clean_spec_has_no_problems(self):
        (self.slice / "spec.md").write_text(GOOD, encoding="utf-8")
        found = scenarios_without_tests(self.slice)
        self.assertEqual(found["problems"], [])
        self.assertEqual([row["id"] for row in found["scenarios"]], ["AC1", "AC2", "AC3"])

    def test_lint_and_the_scenarios_listing_report_the_lines(self):
        self.assertEqual(self._run("init").returncode, 0)
        # add-scenarios reads only a 2.0 spec (2.0.0-alpha.31): a slice in the log and the status line, kept in CRLF.
        make_2_0_spec(self.root, "sample-org-feed", BAD)
        path = self.slice / "spec.md"
        path.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
        linted = self._run("lint")
        self.assertEqual(linted.returncode, 1)
        body = json.loads(linted.stdout)
        self.assertIn("sample-org-feed line 12:", body["text"])
        self.assertIn("(scenario-ref-unknown)", body["text"])
        self.assertEqual(sorted({row["spec"] for row in body["findings"]}), ["sample-org-feed"])
        listed = json.loads(self._run("scenarios", "sample-org-feed").stdout)
        self.assertIn("scenario-then-missing", {row["code"] for row in listed["findings"]})
        self.assertFalse(listed["wrote"])


def evaluate_good(case: Hooks) -> str:
    (case.slice / "spec.md").write_text(GOOD, encoding="utf-8")
    return evaluate(case.root, "sample-org-feed", "person A")["text"]


if __name__ == "__main__":
    unittest.main()
