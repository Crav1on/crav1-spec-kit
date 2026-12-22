"""The shared slice parser (2.0.0-alpha.9): its rules, parity with the readers it
replaced, and each known disagreement with the new reading named as the correct one.

Generic names only (contoso, person A, partner B).
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import flow_fixtures
import legacy_readers as old
import ready_fixtures
from support import remove
from test_link import PLAN_MD as LINK_PLAN, SPEC as LINK_SPEC, TASKS as LINK_TASKS
from test_ready_check import make_project
from test_ready_sweep import slice_for

from crav1_2 import holds, parts, questions, refs, slice_parse as sp, slice_read as sr, spec_edit
from crav1_2.ready_check import evaluate

SWEEP_SEEDS = range(200)


def corpus() -> list[tuple[str, dict]]:
    """Every existing slice fixture: the ready-check slices, the flow slices,
    the link slice, and the seeded sweep slices."""
    out = [(fx["slug"], fx["files"]) for fx in ready_fixtures.ALL]
    out += [(fx["slug"], fx["files"]) for fx in flow_fixtures.ALL]
    out.append(("link", {"spec.md": LINK_SPEC, "plan.md": LINK_PLAN, "tasks.md": LINK_TASKS}))
    for seed in SWEEP_SEEDS:
        made = slice_for(seed)
        out.append((f"seed-{seed}", made.get("files", made)))
    return [(name, files) for name, files in out if all(isinstance(v, str) for v in files.values())]


CORPUS = corpus()


# ---------------------------------------------------------------- the parser's own rules


class Rules(unittest.TestCase):
    TASKS = (
        "# Tasks\n\n"
        "- [x] T1: Add the order table (PR 41, merged)\n"
        "- [ ]  T2: Add the refund route (after: T1) (verify: unit — refund route test) (branch: feat/contoso-feed)\n"
        "- [ ] T3: Close what T2's PR 12 left open (after: T2, PR 9)\n"
        "  - note under T3\n"
        "```\n- [ ] T9: an example row\n```\n"
    )

    def test_crlf_and_lf_read_the_same(self):
        spec = "## Open questions\n\n- Which window does partner B use?\n  - Blocks: T2\n"
        plan = "# Plan\n\nReviewed: 2026-11-20, P# open: 1\n\n## Risks\n\n- T2 waits for the release.\n"
        lf = sp.parse_slice(spec, plan, self.TASKS)
        crlf = sp.parse_slice(*(text.replace("\n", "\r\n") for text in (spec, plan, self.TASKS)))
        self.assertEqual(lf, crlf)
        self.assertEqual(sp.task_rows(self.TASKS.replace("\n", "\r")), sp.task_rows(self.TASKS))
        self.assertEqual(sp.section_lines(plan.replace("\n", "\r\n"), "Risks"), ["", "- T2 waits for the release."])

    def test_rows_and_their_marks(self):
        rows = sp.task_rows(self.TASKS)
        self.assertEqual([row.id for row in rows], ["T1", "T2", "T3"])
        one, two, three = rows
        self.assertTrue(one.ticked and one.pr_merged)
        self.assertEqual(one.pr, 41)
        self.assertEqual(two.line, 4)
        self.assertEqual(two.after, ["T1"])
        self.assertEqual(two.verify, "unit — refund route test")
        self.assertEqual(two.branch_mark, "feat/contoso-feed")
        self.assertEqual(three.after, ["T2"])
        self.assertEqual(three.after_prs, [9])

    def test_a_task_id_in_a_title_is_not_a_pull_request_number(self):
        three = sp.task_rows(self.TASKS)[2]
        self.assertEqual(three.pr_notes, [])
        self.assertIsNone(three.pr)
        record = "# Build progress\n\nBranch: feat/contoso-feed\nTasks: T2 carries PR 87's merge, T3 closes T2's PR 12\n\n- Step: build T2\n  Result: done (T2: route)\n"
        self.assertIsNone(sp.record_pr(record))
        self.assertEqual(sp.record_pr(record + "- Step: open-pr\n  Result: opened PR 91\n"), 91)
        self.assertEqual(sp.record_pr("PR: 77\n" + record), 77)

    def test_a_hold_or_wait_naming_a_missing_task_is_reported(self):
        tasks = "- [ ] T1: Add the table\n- [ ] T2: Add the route (after: T7)\n"
        spec = "## Open questions\n\n- Which window?\n  - Blocks: T9\n- Which currency?\n  - Blocks: T1\n"
        found = sp.parse_slice(spec, "", tasks)["missing"]
        self.assertEqual(found, [
            {"kind": "after", "task": "T2", "line": 2, "missing": "T7"},
            {"kind": "blocks", "question": "Which window?", "line": 3, "missing": "T9"},
        ])
        self.assertEqual(sp.parse_slice(spec, "", None)["missing"], [], "no tasks.md: nothing to check against")

    def test_an_open_question_without_blocks_is_reported_as_such(self):
        spec = "## Open questions\n\n- Which window does partner B use?\n- Which currency?\n  - Blocks: none (later phase)\n"
        first, second = sp.questions(spec)
        self.assertEqual((first.kind, first.blocks, first.tasks), ("missing", None, []))
        self.assertEqual((second.kind, second.reason), ("none", "later phase"))
        self.assertEqual(sp.parse_slice(spec, "", "")["questions"][0]["kind"], "missing")

    def test_blocks_values(self):
        cases = {
            "T1, T2": ("tasks", ["T1", "T2"]),
            "T1,T2": ("tasks", ["T1", "T2"]),
            "T3 <!-- crav1-2:item I-0004 -->": ("tasks", ["T3"]),
            "none": ("none", []),
            "None (later phase)": ("none", []),
            "the whole slice": ("whole", []),
            "whole slice": ("whole", []),
            "later, maybe": ("unparsed", []),
        }
        for value, (kind, tasks) in cases.items():
            with self.subTest(value=value):
                self.assertEqual(sp.blocks_reading(value)[:2], (kind, tasks))

    def test_answered_questions_and_quotes(self):
        spec = (
            "## Open questions\n\n"
            "- How long do we keep refunds?\n  - Answered: 90 days, person B, 2026-11-20.\n  - Blocks: T3\n"
            "- The note says:\n  > Which header row?\n  - Blocks: T4\n"
        )
        kept, quoted = sp.questions(spec)
        self.assertTrue(kept.answered)
        self.assertEqual(quoted.quote, ["Which header row?"])
        self.assertEqual([item.text for item in sp.questions(spec, answered=False)], ["The note says:"])

    def test_sections(self):
        plan = "# Plan\n\n## Risks (from review)\n\n- risk one\n\n### Detail\n\n- inner\n\n# Appendix\n\n- outside\n\n## Risks of rollout\n\n- other\n"
        self.assertEqual(sp.section_lines(plan, "Risks"), ["", "- risk one", "", "### Detail", "", "- inner", ""])
        self.assertTrue(sp.title_matches("Risks: rollout", "Risks"))
        self.assertFalse(sp.title_matches("Risks of rollout", "Risks"))
        self.assertEqual([item.title for item in sp.sections(plan)], ["Risks (from review)", "Risks of rollout"])
        self.assertEqual(sp.reviewed("Reviewed: 2026-11-20, P# open: 2\n"), {"line": 1, "open": 2})
        self.assertIsNone(sp.reviewed("# Plan\n"))

    def test_output_is_short_json(self):
        result = sp.parse_slice(LINK_SPEC, LINK_PLAN, LINK_TASKS)
        blob = json.dumps(result)
        self.assertEqual(json.loads(blob), result)
        self.assertEqual(result["tasks"][0]["id"], "T1")


# ---------------------------------------------------------------- parity on the existing fixtures


class Parity(unittest.TestCase):
    """Old and new readings agree on every existing fixture, apart from the named disagreements."""

    def each(self):
        for name, files in CORPUS:
            yield name, files.get("spec.md") or "", files.get("plan.md") or "", files.get("tasks.md")

    def test_parse_tasks(self):
        for name, _spec, _plan, tasks in self.each():
            if tasks is None:
                continue
            new = [{k: v for k, v in task.items() if k not in ("name", "pr_notes")} for task in sr.parse_tasks(tasks)]
            self.assertEqual(old.parse_tasks(tasks), new, name)
            self.assertEqual(old.task_branch_marks(tasks), sr.task_branch_marks(tasks), name)

    def test_task_rows_for_names_gates_edits_and_todos(self):
        for name, _spec, _plan, tasks in self.each():
            if tasks is None:
                continue
            rows = sp.task_rows(tasks)
            self.assertEqual(list(dict.fromkeys(old.task_name_ids(tasks))), list(refs.task_names(tasks)), name)
            self.assertEqual(old.gate_ids(tasks), [row.id for row in rows if not row.ticked], name)
            top = [row.id for row in rows if sp.lines_of(tasks)[row.line - 1].startswith("- ")]
            self.assertEqual(old.edit_task_ids(tasks), top, name)
            for row in rows:
                self.assertEqual(old.todo_ticked(tasks, row.id), any(r.id == row.id and r.ticked for r in rows), name)
            # parts read a `* [ ]` star bullet; the ready check never did (see Disagreements).
            star = [line for line in tasks.splitlines() if line.lstrip().startswith("* [")]
            if not star:
                self.assertEqual(list(dict.fromkeys(old.parts_task_ids(tasks))), list(parts.task_blocks(tasks)), name)

    def test_plan_sections_and_review_line(self):
        for name, spec, plan, _tasks in self.each():
            self.assertEqual(old.reviewed_open(plan), (sp.reviewed(plan) or {}).get("open"), name)
            self.assertEqual(old.gate_risks(plan).strip("\n"), "\n".join(sp.section_lines(plan, "Risks")).strip("\n"), name)
            for text in (spec, plan):
                # parts only fingerprints a body, and a fingerprint trims edge blank lines.
                self.assertEqual([(title, parts.normalize(body)) for title, body in old.parts_section_titles(text)],
                                 [(s.title, parts.normalize("\n".join(s.lines))) for s in sp.sections(text)], name)
                self.assertEqual({key: parts.fingerprint(body) for key, body in parts.sections(text).items()},
                                 {parts.slugify(title): parts.fingerprint(body)
                                  for title, body in reversed(old.parts_section_titles(text)) if parts.slugify(title)}, name)
                lines = spec_edit._split(text)[0]
                for item in sp.sections(text):
                    self.assertEqual(old.edit_section_span(lines, item.title), spec_edit._section_span(lines, item.title), name)
                    self.assertEqual(old.section(text, "## " + item.title), sr.section(text, "## " + item.title), name)

    def test_open_questions_in_the_ready_check(self):
        for name, spec, _plan, tasks in self.each():
            ids = None if tasks is None else [f"T{task['id']}" for task in sr.parse_tasks(tasks)]
            for resolve in (True, False):
                new = [{key: q[key] for key in ("text", "mark", "tasks", "reason", "blocks_slice")}
                       for q in sr.open_questions(spec, ids, resolve)]
                self.assertEqual(old.open_question_marks(spec, ids, resolve), new, name)

    def test_open_questions_for_add_to_sot_and_holds(self):
        for name, spec, _plan, tasks in self.each():
            answered = {item.text for item in sp.questions(spec) if item.answered}
            self.assertEqual([q for q in old.question_section(spec) if q not in answered], questions._section(spec), name)
            parsed = {item.text: item for item in sp.questions(spec)}
            rows = None if tasks is None else sp.task_rows(tasks)
            open_rows = {row.id for row in rows or [] if not row.ticked}
            before = {row["question"]: row["tasks"] for row in old.questions_holding_tasks(spec, tasks)}
            after = {row["question"]: row["tasks"] for row in holds.questions_holding_tasks(spec, tasks)}
            for text in set(before) | set(after):
                item = parsed[text]
                if before.get(text) == after.get(text):
                    continue
                # Every difference is one of the named disagreements.
                with self.subTest(fixture=name, question=text):
                    if item.answered:
                        self.assertNotIn(text, after)  # an answered sub-bullet holds nothing
                    elif item.kind in ("whole", "unparsed"):
                        self.assertEqual(after[text], [row.id for row in rows or [] if not row.ticked])
                    else:
                        self.assertEqual(item.kind, "missing")
                        self.assertTrue(set(after.get(text, [])) <= open_rows)  # only open rows, not ids on open lines

    def test_pull_request_numbers(self):
        for name, files in CORPUS:
            for rel, body in files.items():
                if rel.startswith("build-progress/"):
                    self.assertEqual(old.file_pr(body), sr.file_pr(body), name)
                    self.assertEqual(old.walk_pr(body), sp.record_pr(body), name)
            for task in sr.parse_tasks(files.get("tasks.md")):
                # Only the row's own `(PR n)` notes stay; numbers in prose or `(after: PR n)` go.
                self.assertTrue(set(task["pr_notes"]) <= set(old.task_pr_numbers(task["rest"])), name)
                self.assertEqual(task["pr_notes"], sp.pr_notes(task["rest"]), name)

    def test_todo_pull_request(self):
        for text in ("Watch PR #12 for the contoso feed", "Mark step #1", "Ask about pull request 7 today"):
            named = sp.named_prs(text)
            self.assertEqual(old.todo_pr(text), named[0] if named else None)


# ---------------------------------------------------------------- known disagreements


class Disagreements(unittest.TestCase):
    """Each case the audit (or this run) found where two readers disagreed. The new reading is the correct one."""

    def ready(self, files: dict) -> dict:
        fixture = {"slug": "contoso-feed", "files": files}
        project = make_project(fixture)
        self.addCleanup(lambda: remove(project))
        out = evaluate(project, "contoso-feed", "person A")
        return {row["task"]: row["bucket"] for row in out["tasks"] if row.get("task")}

    PLAN = "# Plan\n\nReviewed: 2026-11-20, P# open: 0\n"

    @unittest.skip("2.0.0-alpha.34: the ready check reads the event log only; moved to the parser next")
    def test_two_spaces_after_the_box_is_a_task(self):
        # Correct: the new reading, as 1.x task_order.py reads it since 1.219.0.
        tasks = "# Tasks\n\n- [ ] T1: Add the table\n- [ ]  T2: Add the refund route (after: T1)\n"
        self.assertEqual([t["id"] for t in old.parse_tasks(tasks)], [1])
        self.assertEqual([t["id"] for t in sr.parse_tasks(tasks)], [1, 2])
        self.assertEqual(self.ready({"spec.md": "# S\n", "plan.md": self.PLAN, "tasks.md": tasks}),
                         {"T1": "ready", "T2": "waits-in-order"})

    def test_a_number_in_task_prose_is_not_the_tasks_pull_request(self):
        # Correct: the new reading, the row's own `(PR n)` note only (1.x 1.220.0).
        rest = "Close what PR 12 left open (after: PR 11) (PR 14)"
        self.assertEqual(old.task_pr_numbers(rest), [12, 11, 14])
        self.assertEqual(sp.pr_notes(rest), [14])

    def test_a_walk_record_without_a_pr_field_names_no_pull_request(self):
        # Correct: the new reading, the record's own fields only (1.x task_state.pr_of, 1.222.0).
        record = "# Build progress\n\nBranch: feat/contoso-a\nTasks: T2 carries PR 87's merge\n\n- Step: build T2\n  Result: done\n"
        self.assertEqual(old.file_pr(record), 87)
        self.assertEqual(old.walk_pr(record), 87)
        self.assertIsNone(sr.file_pr(record))

    def test_whole_slice_holds_every_open_task(self):
        # Correct: the new reading, which agrees with the ready check (it blocks the whole slice).
        spec = "## Open questions\n\n- Which window?\n  - Blocks: the whole slice\n"
        tasks = "- [x] T1: Add the table\n- [ ] T2: Add the route\n- [ ] T3: Add the mail\n"
        self.assertEqual(old.questions_holding_tasks(spec, tasks), [])
        self.assertEqual(holds.questions_holding_tasks(spec, tasks), [{"question": "Which window?", "tasks": ["T2", "T3"]}])

    def test_an_id_inside_after_on_an_open_line_is_not_an_open_task(self):
        # Correct: the new reading. T1 is ticked; `(after: T1)` on open T2 does not reopen it.
        spec = "## Open questions\n\n- Does T1 need a header row?\n"
        tasks = "- [x] T1: Add the table\n- [ ] T2: Add the route (after: T1)\n"
        self.assertEqual(old.questions_holding_tasks(spec, tasks), [{"question": "Does T1 need a header row?", "tasks": ["T1"]}])
        self.assertEqual(holds.questions_holding_tasks(spec, tasks), [])

    def test_an_answered_question_takes_no_answer_and_holds_nothing(self):
        # Correct: the new reading. questions.py offered it; holds.py missed the `  - Answered:` sub-bullet.
        spec = "## Open questions\n\n- How long do we keep refunds?\n  - Answered: 90 days, person B, 2026-11-20.\n  - Blocks: T2\n"
        tasks = "- [ ] T2: Add the route\n"
        self.assertEqual(old.question_section(spec), ["How long do we keep refunds?"])
        self.assertEqual(questions._section(spec), [])
        self.assertEqual(len(old.questions_holding_tasks(spec, tasks)), 1)
        self.assertEqual(holds.questions_holding_tasks(spec, tasks), [])

    @unittest.skip("2.0.0-alpha.34: the ready check reads the event log only; moved to the parser next")
    def test_the_engines_own_blocks_line_holds_its_task_not_the_slice(self):
        # Correct: the new reading. link-to-spec writes `  - Blocks: T2 <!-- crav1-2:item ... -->`;
        # the old ready-check reader saw an unparsed line and blocked the whole slice.
        spec = "# S\n\n## Open questions\n\n- Which window?\n  - Blocks: T2 <!-- crav1-2:item I-0001 -->\n"
        tasks = "# Tasks\n\n- [ ] T1: Add the table\n- [ ] T2: Add the route\n"
        self.assertEqual(old.open_question_marks(spec, ["T1", "T2"], True)[0]["mark"], "unparsed")
        self.assertEqual(self.ready({"spec.md": spec, "plan.md": self.PLAN, "tasks.md": tasks}),
                         {"T1": "ready", "T2": "blocked"})

    def test_a_blocks_line_without_a_dash_is_read(self):
        # Correct: the new reading. holds.py read `  Blocks: T9`; the ready check did not.
        spec = "## Open questions\n\n- Who gets the alert?\n  Blocks: T2\n"
        self.assertEqual(old.open_question_marks(spec, ["T1", "T2"], True)[0]["mark"], "missing")
        self.assertEqual(sr.open_questions(spec, ["T1", "T2"], True)[0]["tasks"], ["T2"])

    def test_a_risks_heading_with_a_note(self):
        # Correct: the new reading. The audit says the trailing-note heading is a risk section for
        # section() and outside the literal split; the evidence is the other way round: the literal
        # split read `## Risks (from review)` and `### Risks`, section() read neither.
        plan = "# Plan\n\n## Risks (from review)\n\n- T2 waits for the release.\n\n## Approach\n\n### Risks\n\n- not a plan risk\n"
        self.assertEqual(old.section(plan, "## Risks"), [])
        self.assertIn("- T2 waits for the release.", old.gate_risks(plan))
        self.assertEqual(sp.section_lines(plan, "Risks"), ["", "- T2 waits for the release.", ""])
        literal = "# Plan\n\n## Approach\n\n### Risks\n\n- not a plan risk\n"
        self.assertIn("not a plan risk", old.gate_risks(literal))
        self.assertEqual(sp.section_lines(literal, "Risks"), [])

    def test_a_star_bullet_or_a_fenced_row_is_not_a_task(self):
        # Correct: the new reading. parts.py read `* [ ] T2`; the ready check read a row inside a code fence.
        tasks = "* [ ] T2 a star bullet\n```\n- [ ] T3: an example\n```\n- [ ] T4: Add the mail\n"
        self.assertEqual(old.parts_task_ids(tasks), ["T2", "T4"])
        self.assertEqual([t["id"] for t in old.parse_tasks(tasks)], [3, 4])
        self.assertEqual([row.id for row in sp.task_rows(tasks)], ["T4"])
        self.assertEqual(list(parts.task_blocks(tasks)), ["T4"])

    def test_a_level_one_heading_ends_a_section(self):
        # Correct: the new reading, the flow parts' rule. The old section() ran past `# Appendix`.
        spec = "## Constraints\n\n- one\n\n# Appendix\n\n- two\n"
        self.assertIn("- two", old.section(spec, "## Constraints"))
        self.assertNotIn("- two", sr.section(spec, "## Constraints"))


if __name__ == "__main__":
    unittest.main()
