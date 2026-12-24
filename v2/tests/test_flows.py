"""2.0.0-alpha.8: the flow file format, its YAML subset, the loader, and the checker."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.flow_yaml import FlowYamlError, parse
from crav1_2.flows import FLOWS_DIR, check_text, flow_names, load, load_clean, ordered_parts, parse_ref
from support import V2, remove, temp_dir

from flow_fixtures import ORDER

HEAD = """flow: sample-org-flow
name: Sample-org flow
files:
  - kind: spec
    path: spec.md
    sections: [Goals, Constraints, Open questions]
  - kind: plan
    path: plan.md
    sections: [Approach]
  - kind: tasks
    path: tasks.md
"""


def flow_text(parts: str) -> str:
    return HEAD + "parts:\n" + parts


def problems_of(text: str) -> list[str]:
    _flow, problems = check_text(text, "test.yaml")
    return problems


def run(cwd, *args):
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
        cwd=cwd, text=True, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(V2)},
    )


class YamlSubset(unittest.TestCase):
    def test_reads_the_subset(self):
        text = (
            "---\n"
            "# a comment\n"
            "name: 'Person A''s flow'  # trailing comment\n"
            "quoted: \"a # not a comment\"\n"
            "items: [spec:Goals, 'plan:Risks', tasks]\n"
            "nested:\n"
            "  - id: one\n"
            "    reads:\n"
            "      - spec:Goals\n"
            "  - id: two\n"
            "    reads: []\n"
            "same:\n"
            "- a\n"
            "- b\n"
        )
        self.assertEqual(parse(text), {
            "name": "Person A's flow",
            "quoted": "a # not a comment",
            "items": ["spec:Goals", "plan:Risks", "tasks"],
            "nested": [{"id": "one", "reads": ["spec:Goals"]}, {"id": "two", "reads": []}],
            "same": ["a", "b"],
        })

    def test_crlf_and_a_bom_read_the_same(self):
        text = "flow: a\nparts:\n  - id: b\n"
        self.assertEqual(parse(text), parse("\ufeff" + text.replace("\n", "\r\n")))

    def test_refusals_name_the_line(self):
        cases = {
            "a: 1\n\tb: 2\n": "line 2",
            "a: |\n  text\n": "block text",
            "a: &x 1\n": "anchors",
            "a: {b: 1}\n": "flow mappings",
            "a: 'open\n": "not closed",
            "a: 1\na: 2\n": "repeated",
            "a:\n  - b\n    c: 1\n": "line 3",
            "just text\n": "key: value",
            "a: 1\n---\nb: 2\n": "one document",
            "a: [x, [y]]\n": "nested flow lists",
        }
        for text, needle in cases.items():
            with self.subTest(text=text):
                with self.assertRaises(FlowYamlError) as caught:
                    parse(text, "bad.yaml")
                self.assertIn("bad.yaml line", caught.exception.message)
                self.assertIn(needle, caught.exception.message)


class Loader(unittest.TestCase):
    def test_the_shipped_flow_is_valid(self):
        self.assertIn("tighten-and-plan", flow_names())
        self.assertTrue((FLOWS_DIR / "tighten-and-plan.yaml").is_file())
        flow, problems = load("tighten-and-plan")
        self.assertEqual(problems, [])
        self.assertEqual([part["id"] for part in ordered_parts(flow)], ORDER)
        settle = next(part for part in flow["parts"] if part["id"] == "settle-questions")
        # The open questions are on the event log (2.0.0-alpha.35), not a spec section.
        self.assertEqual([item["code"] for item in settle["writes"]], ["questions:all"])
        self.assertNotIn("open-questions", flow["files"]["spec"]["sections"])
        self.assertEqual(flow["files"]["spec"]["aliases"], {"acceptance-criteria": "acceptance-checks"})
        item, problem = parse_ref("spec:Acceptance criteria", flow)
        self.assertIsNone(problem)
        self.assertEqual((item["code"], item["name"]), ("spec:acceptance-checks", "Acceptance checks"))

    def test_a_valid_flow_with_after_and_ids(self):
        text = flow_text(
            "  - id: tighten\n    name: Tighten\n    reads: [spec:Goals, spec-id:AC1, decisions:D-0001]\n"
            "    writes: [spec:Constraints]\n"
            "  - id: plan\n    name: Plan\n    reads: [spec:Constraints, sot:2026-11-25-outbound-channel]\n"
            "    writes: [plan:Approach]\n"
            "  - id: later\n    name: Later\n    after: [plan]\n    reads: [tasks:T3]\n    writes: [tasks]\n"
        )
        flow, problems = check_text(text)
        self.assertEqual(problems, [])
        self.assertEqual(flow["order"], ["tighten", "plan", "later"])

    def test_bad_yaml_is_one_problem_with_the_line(self):
        problems = problems_of(flow_text("  - id: a\n\tname: A\n"))
        self.assertEqual(len(problems), 1)
        self.assertIn("test.yaml line", problems[0])

    def test_unknown_part_reference(self):
        problems = problems_of(flow_text(
            "  - id: a\n    name: A\n    after: [nope]\n    reads: [spec:Goals]\n    writes: [spec:Constraints]\n"
        ))
        self.assertTrue(any("nope, which is not a part" in item for item in problems), problems)

    def test_cycle_through_data_and_through_after(self):
        data = problems_of(flow_text(
            "  - id: a\n    name: Part A\n    reads: [spec:Goals]\n    writes: [spec:Constraints]\n"
            "  - id: b\n    name: Part B\n    reads: [spec:Constraints]\n    writes: [spec:Goals]\n"
        ))
        self.assertTrue(any(item.startswith("a cycle: Part A (a) → Part B (b) → Part A (a)") for item in data), data)
        after = problems_of(flow_text(
            "  - id: a\n    name: Part A\n    after: [b]\n    reads: []\n    writes: [spec:Goals]\n"
            "  - id: b\n    name: Part B\n    after: [a]\n    reads: []\n    writes: [plan:Approach]\n"
        ))
        self.assertTrue(any("a cycle" in item for item in after), after)

    def test_duplicate_writer_needs_an_order(self):
        body = (
            "  - id: a\n    name: Part A\n    reads: [spec:Goals]\n    writes: [tasks]\n"
            "  - id: b\n    name: Part B\n{after}    reads: [plan:Approach]\n    writes: [tasks:T3]\n"
        )
        problems = problems_of(flow_text(body.format(after="")))
        self.assertTrue(any("both write" in item and "no order" in item for item in problems), problems)
        self.assertEqual(problems_of(flow_text(body.format(after="    after: [a]\n"))), [])

    def test_undeclared_input_kind_and_unowned_writes(self):
        problems = problems_of(flow_text(
            "  - id: a\n    name: Part A\n    reads: [wiki:Home, spec:Unknown]\n"
            "    writes: [decisions, sot, spec:Constraints]\n"
        ))
        joined = "\n".join(problems)
        self.assertIn("unknown input kind wiki", joined)
        self.assertIn("reads Unknown (spec:unknown), which no file in the flow owns", joined)
        self.assertIn("writes Decisions (decisions:all), which no file in the flow owns", joined)
        self.assertIn("writes SoT notes (sot:all), which no file in the flow owns", joined)

    def test_a_flow_without_the_file_owns_nothing_there(self):
        text = "flow: f\nname: F\nfiles:\n  - kind: spec\n    path: spec.md\n    sections: [Goals]\n" \
               "parts:\n  - id: a\n    name: A\n    reads: []\n    writes: [plan:Approach]\n"
        self.assertTrue(any("Add a plan file" in item for item in problems_of(text)))

    def test_empty_flow(self):
        self.assertEqual(problems_of(""), ["the flow is empty"])
        self.assertTrue(any("no parts" in item for item in problems_of(HEAD + "parts: []\n")))
        self.assertTrue(any("no parts" in item for item in problems_of(HEAD)))

    def test_unknown_keys_and_missing_declarations(self):
        problems = problems_of(flow_text("  - id: a\n    name: A\n    colour: blue\n    writes: [spec:Goals]\n"))
        joined = "\n".join(problems)
        self.assertIn("unknown key colour", joined)
        self.assertIn("must declare reads", joined)

    def test_load_clean_refuses_a_broken_flow_and_an_unknown_name(self):
        project = temp_dir()
        self.addCleanup(remove, project)
        (project / "bad.yaml").write_text(flow_text("  - id: a\n    name: A\n    reads: [wiki:x]\n    writes: [tasks]\n"),
                                         encoding="utf-8")
        with self.assertRaises(Exception) as caught:
            load_clean("bad.yaml", project)
        self.assertIn("unknown input kind wiki", caught.exception.message)
        with self.assertRaises(Exception) as unknown:
            load_clean("no-such-flow")
        self.assertIn("Flows: tighten-and-plan", unknown.exception.message)


class Commands(unittest.TestCase):
    def setUp(self):
        self.project = temp_dir()
        self.addCleanup(remove, self.project)

    def test_check_a_path_with_problems_exits_one(self):
        (self.project / "flows").mkdir()
        (self.project / "flows" / "broken.yaml").write_text(
            flow_text("  - id: a\n    name: Part A\n    reads: [spec:Goals]\n    writes: [spec:Constraints]\n"
                      "  - id: b\n    name: Part B\n    reads: [spec:Constraints]\n    writes: [spec:Goals]\n"),
            encoding="utf-8")
        done = run(self.project, "flow", "check", "flows/broken.yaml")
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("Result: 1 problem.", done.stdout)
        self.assertIn("a cycle", done.stdout)
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}walk look-ahead check flows/broken.yaml`", done.stdout)

    def test_show_and_check_the_shipped_flow(self):
        shown = run(self.project, "flow", "show", "tighten-and-plan")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("1. Walk the sharp issues, one at a time (tighten)", shown.stdout)
        self.assertIn("2. Tighten the goals and scope (tighten-scope)", shown.stdout)
        self.assertIn("5. Check the spec against committed code (code-check)", shown.stdout)
        self.assertIn("6. Propose the catalog's spec patches (patch-catalog)", shown.stdout)
        self.assertIn("Writes: Open questions (questions:all)", shown.stdout)
        checked = run(self.project, "flow", "check", "tighten-and-plan")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertIn("Result: no problems. 10 parts", checked.stdout)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_flow_show_names_no_1x_command(self):
        # 2.0.0-alpha.47 (2.1): a part names only its 2.0 word, from the words table, never the 1.x step.
        shown = run(self.project, "flow", "show", "tighten-and-plan")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertNotIn("(1.x)", shown.stdout)
        self.assertNotIn("/crav1-tighten", shown.stdout)
        self.assertIn(f"   Done by: `{kit_names.COMMAND_PREFIX}", shown.stdout)

    def test_word_refusals(self):
        for args, needle in (
            (("flow",), "show, check, plan, or next"),
            (("flow", "run", "tighten-and-plan"), "show, check, plan, or next"),
            (("flow", "next", "tighten-and-plan"), "the flow and the spec slug"),
            (("flow", "show"), "one flow name"),
            (("flow", "show", "nope"), "no flow named nope"),
            (("flow", "plan", "tighten-and-plan"), "the flow and the slug"),
            (("parts",), "one slug"),
            (("flow", "--check"), "options are words"),
        ):
            with self.subTest(args=args):
                done = run(self.project, *args)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertIn(needle, done.stderr)


if __name__ == "__main__":
    unittest.main()
