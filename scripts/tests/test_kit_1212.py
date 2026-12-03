"""1.212.0: build-walk and related fixes from project-repo sessions.

Generic examples only: orders-api, person A, person B.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
BW = SK / "crav1-build-walk/scripts/build_walk.py"
TS = SK / "crav1-tasks-ready-to-build/scripts/task_state.py"
BM = SK / "crav1-tasks-ready-to-build/scripts/build_map.py"
WP = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_json(script: Path, *args: str, env: dict | None = None) -> tuple[int, dict]:
    full = dict(os.environ, CRAV1_NO_HOST_LOOKUP="1")
    full.update(env or {})
    proc = subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          encoding="utf-8", env=full)
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.returncode, {"raw": proc.stdout, "err": proc.stderr}


TASKS = """# Tasks: orders-api

- [ ] T5 Store a retried order once (spec: AC1) (branch: feat/orders-store)
- [ ] T6 Add the retry note (spec: AC2) (after: T5) (branch: feat/orders-store)
- [ ] T7 Add the build pipeline (spec: AC3) (after: T5) (branch: feat/orders-cicd)
"""

SPEC = "# Orders API\n\n## Acceptance\n\n- AC1 Store a retried order once.\n- AC2 Note the retry.\n- AC3 Build it.\n"
PLAN = ("# Plan: orders-api\n\n## Steps\n\n1. **Store.** Store a retried order once.\n\n"
        "## Risks\n\n- Do not deploy to PROD before the queue migration is done (T5).\n"
        "- The build pipeline needs the new agent pool (T7).\n")

PUSHED = """# Build progress

Walk: build-walk
Slice: docs/specs/orders-api/
Branch: feat/orders-store
Owner: self
Tasks: Store a retried order once (T5)
Cut from: develop
Merge list: none

- Step: build
  Done: 2026-11-28T10:00:00+01:00
  Result: done

- Step: verify
  Done: 2026-11-28T10:10:00+01:00
  Result: done

- Step: commit
  Done: 2026-11-28T10:20:00+01:00
  Result: done

- Step: open-pr
  Done: 2026-11-28T10:30:00+01:00
  Result: done (PR 41)
"""


# 1.220.0 (F1): with T6 still open on feat/orders-store the walk builds T6 and
# never offers the merge. The merge-phase tests put T6 on its own branch.
TASKS_ONE_ON_BRANCH = TASKS.replace("(after: T5) (branch: feat/orders-store)", "(after: T5) (branch: feat/orders-note)")


def spec_folder(tmp: str, progress: str | None = PUSHED, tasks: str = TASKS, verify: str | None = None) -> Path:
    root = Path(tmp) / "orders-api"
    write(root / "tasks.md", tasks)
    write(root / "spec.md", SPEC)
    write(root / "plan.md", PLAN)
    if progress is not None:
        write(root / "build-progress/feat--orders-store.md", progress)
    if verify is not None:
        write(root / "verify.md", verify)
    return root


class TaskRouteReadsBranchProgress(unittest.TestCase):
    """Item 7: `next --task` reads build-progress/<branch>.md first."""

    def test_pushed_task_routes_like_the_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp, tasks=TASKS_ONE_ON_BRANCH)
            code, by_task = run_json(BW, "next", "--root", str(root), "--task", "T5", "--user", "person A")
            self.assertEqual(code, 0, by_task)
            code, by_branch = run_json(BW, "next", "--root", str(root), "--branch", "feat/orders-store")
            self.assertEqual(code, 0, by_branch)
            self.assertNotIn("start", by_task)
            self.assertNotIn("starts as new work", by_task["lead"])
            self.assertEqual(by_task["phase"], by_branch["phase"])
            self.assertEqual(by_task["lead"], by_branch["lead"])
            self.assertIn(by_task["phase"], ("merge-base", "merge-pr"))

    def test_task_with_no_branch_mark_finds_the_progress_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            tasks = TASKS.replace("(spec: AC1) (branch: feat/orders-store)", "(spec: AC1)")
            root = spec_folder(tmp, tasks=tasks)
            found = load(TS, "ts_1212_route").walk_start(root, "T5", "person A")
            self.assertEqual(found["branch"], "feat/orders-store")
            self.assertEqual(found["phase"], "wait-merge")
            self.assertEqual(found["pr"], 41)

    def test_progress_pushed_join_rule(self):
        ts = load(TS, "ts_1212_join")
        text = PUSHED + ("\n- Step: start T6\n  Done: 2026-11-28T11:00:00+01:00\n"
                         "  Result: started (new task on this branch)\n")
        shown = ts.progress_pushed(text)
        self.assertEqual(shown["pushed"], ["T5"])
        self.assertEqual(shown["verified"], ["T5"])
        walks = load(BM, "bm_1212_join").progress_state(spec_folder(tempfile.mkdtemp(), progress=text))
        self.assertEqual(walks["feat/orders-store"]["pushed"], {5})

    def test_ready_check_does_not_offer_the_pushed_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            starts = load(TS, "ts_1212_ready").walk_starts(root, "person A")
            self.assertFalse(starts["T5"]["startable"])
            self.assertEqual(starts["T5"]["phase"], "wait-merge")


class SameBranchAfter(unittest.TestCase):
    """Item 4: a pushed, verified task on the same branch is done for `after:`."""

    def test_walk_starts_the_next_task_on_the_same_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            starts = load(TS, "ts_1212_same").walk_starts(root, "person A")
            self.assertTrue(starts["T6"]["startable"], starts["T6"])
            self.assertEqual(starts["T6"]["phase"], "build")
            # Another branch still waits for the merge.
            self.assertFalse(starts["T7"]["startable"])
            self.assertEqual(starts["T7"]["waits_on"], ["T5"])

    def test_not_verified_still_waits(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = PUSHED.replace("- Step: verify\n  Done: 2026-11-28T10:10:00+01:00\n  Result: done\n\n", "")
            root = spec_folder(tmp, progress=text)
            starts = load(TS, "ts_1212_unverified").walk_starts(root, "person A")
            self.assertFalse(starts["T6"]["startable"])

    def test_ready_check_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            wp = load(WP, "wp_1212_rows")
            rows = {row["task"]: row for row in wp.build_rows(root)}
            self.assertEqual(rows["T6"]["bucket"], "ready", rows["T6"])
            self.assertEqual(rows["T6"]["same_branch_done"], ["T5"])
            self.assertNotEqual(rows["T7"]["bucket"], "ready")
            wp.apply_task_branches(root, list(rows.values()))
            wp.apply_progress_waits(root, list(rows.values()))
            self.assertEqual(wp.apply_merge_deadlocks(list(rows.values())), [])
            wp.propagate_held(list(rows.values()), [wp._waiting(rows["T5"])] if rows["T5"].get("bucket") == "waiting" else [])
            self.assertEqual(rows["T6"]["bucket"], "ready")

    def test_ticked_dependency_with_an_open_pr_on_the_same_branch(self):
        bm = load(BM, "bm_1212_open")
        tasks = [
            {"id": 1, "done": True, "rest": "Land the README (PR 12) (branch: feat/orders-api)", "deps": [],
             "branch": "feat/orders-api"},
            {"id": 2, "done": False, "rest": "Delete the old queue (branch: feat/orders-api)", "deps": [1],
             "branch": "feat/orders-api"},
            {"id": 3, "done": False, "rest": "Write the note (branch: feat/orders-notes)", "deps": [1],
             "branch": "feat/orders-notes"},
        ]
        self.assertEqual(bm.dependency_open_prs(tasks, {}, None), {3: 12})


STALE = SK / "crav1-add-to-spec/scripts/stale_state_lines.py"
QUESTIONS = """# Orders API

## Open questions

- Which queue holds a retried order?
  - Possible answer: the main queue, waiting for person A.
- Which week does the cutover use?
  - The earlier date stands until person B answers.
- Who signs off the retry limit?
  - Waiting for person A's pick.
"""


class StaleStateStableQuestionId(unittest.TestCase):
    """Item 1: the stale-state check matches a question by a stable id, not its number."""

    def removed_first(self, tmp: str) -> Path:
        path = Path(tmp) / "spec.md"
        # The first question was removed after the list was numbered.
        text = QUESTIONS.replace("- Which queue holds a retried order?\n  - Possible answer: the main queue, "
                                 "waiting for person A.\n", "")
        path.write_text(text, encoding="utf-8")
        return path

    def test_question_words_flag_only_that_questions_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.removed_first(tmp)
            code, out = run_json(STALE, "--spec", str(path), "--question", "Which week does the cutover use?",
                                 "--decision", "week 50", "--date", "2026-11-29")
            self.assertEqual(code, 0, out)
            texts = [row["text"] for row in out["notes"]]
            self.assertEqual(texts, ["- The earlier date stands until person B answers."])
            self.assertEqual(out["gone"], [])

    def test_stable_id_matches_after_a_removal(self):
        qb = load(SK / "crav1-tasks-ready-to-build/scripts/question_blocks.py", "qb_1212")
        key = qb.question_stable_key("Who signs off the retry limit?")
        with tempfile.TemporaryDirectory() as tmp:
            path = self.removed_first(tmp)
            code, out = run_json(STALE, "--spec", str(path), "--question", key, "--decision", "person A",
                                 "--date", "2026-11-29")
            self.assertEqual(code, 0, out)
            self.assertEqual([row["text"] for row in out["notes"]], ["- Waiting for person A's pick."])
            self.assertEqual(out["notes"][0]["key"], key)

    def test_a_bare_display_number_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.removed_first(tmp)
            code, out = run_json(STALE, "--spec", str(path), "--changed", "Q2", "--decision", "x",
                                 "--date", "2026-11-29")
            self.assertNotEqual(code, 0)
            self.assertFalse(out.get("ok", True))
            self.assertIn("--question", out["message"])

    def test_removed_question_is_gone_not_another_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.removed_first(tmp)
            code, out = run_json(STALE, "--spec", str(path), "--question", "Which queue holds a retried order?",
                                 "--decision", "the main queue", "--date", "2026-11-29")
            self.assertEqual(code, 0, out)
            self.assertEqual(out["notes"], [])
            self.assertEqual(out["gone"], ["Which queue holds a retried order?"])

    def test_an_id_the_bullet_carries_still_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spec.md"
            path.write_text(QUESTIONS.replace("- Who signs off the retry limit?", "- Who signs off the retry limit? (Q7)"),
                            encoding="utf-8")
            code, out = run_json(STALE, "--spec", str(path), "--changed", "Q7", "--decision", "person A",
                                 "--date", "2026-11-29")
            self.assertEqual(code, 0, out)
            self.assertEqual([row["text"] for row in out["notes"]], ["- Waiting for person A's pick."])


class DraftStaysOnTheWalkedSpec(unittest.TestCase):
    """Item 2: a spec on the command scopes the open-questions draft to that spec."""

    def test_ask_branch_scopes_to_the_named_spec(self):
        text = (SK / "crav1-show-or-ask-open-questions/branches/ask/BRANCH.md").read_text(encoding="utf-8")
        self.assertIn("One spec stays one spec (1.212.0)", text)
        self.assertIn("It never adds questions from other specs.", text)
        self.assertIn("`all-specs`", text)

    def test_choice_word_and_shared_scope(self):
        skill = (SK / "crav1-show-or-ask-open-questions/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("- `all-specs`: a repo-wide sweep.", skill)
        scope = (SK / "crav1-add-to-spec/references/scope.md").read_text(encoding="utf-8")
        self.assertIn("**Spec and person, or spec and topic (1.212.0).** Only that spec's questions", scope)

    def test_ready_check_names_the_spec_on_the_command(self):
        wp = load(WP, "wp_1212_ask")
        self.assertEqual(wp._command_with_slug("/crav1-show-or-ask-open-questions", "orders-api"),
                         "/crav1-show-or-ask-open-questions orders-api")


WE = SK / "crav1-tasks-ready-to-build/scripts/walk_ending.py"
SWEDISH_STEP = ("**Lagra ordern.** Lagra en ombeställd order en gång så att den inte dubbleras. "
                "Kön ska också visa när det är klart.")


class KitOutputStaysEnglish(unittest.TestCase):
    """Item 3: a summary line is never copied from a plan in another language."""

    def test_branch_summary_line_is_english(self):
        we = load(WE, "we_1212")
        names = ["Lagra en ombeställd order (T5)", "Visa kön för ordern (T6)"]
        block = we.branch_block("feat/orders-store", names, slug="orders-api", about=SWEDISH_STEP)
        lines = block.splitlines()
        self.assertEqual(lines[1], "Builds the open tasks below.")
        self.assertNotIn("ombeställd order en gång", block)
        # The task names keep their own words.
        self.assertIn("- Lagra en ombeställd order (T5)", block)
        self.assertEqual(we.about_sentence(SWEDISH_STEP, names=names), "Builds the open tasks below.")

    def test_english_text_with_a_place_name_is_kept(self):
        we = load(WE, "we_1212_en")
        about = "Deploy the orders API to the Malmö and Göteborg data centres."
        self.assertFalse(we.not_english(about))
        self.assertIn("Malmö", we.about_sentence(about))
        self.assertTrue(we.not_english(SWEDISH_STEP))

    def test_rule_is_written_down(self):
        rules = (ROOT / "docs/reference/standing-rules.md").read_text(encoding="utf-8")
        self.assertIn("Kit output stays in English (1.212.0)", rules)
        ending = (ROOT / "docs/reference/run-ending.md").read_text(encoding="utf-8")
        self.assertIn("Kit output stays in English (1.212.0)", ending)
        drafting = (SK / "crav1-show-or-ask-open-questions/references/drafting.md").read_text(encoding="utf-8")
        self.assertIn("the summary lines and the ending stay in English (1.212.0)", drafting)


CLAIMS = SK / "crav1-build-walk/scripts/claims.py"
OLD_TASKS = ("# Tasks\n\n- [ ] T3 Add the queue (branch: feat/orders-store)\n"
             "- [ ] T5 Store a retried order once (branch: feat/orders-store)\n")
NEW_TASKS = ("# Tasks\n\n- [ ] T3 Add the queue (branch: feat/orders-store)\n"
             "- [ ] T5 Store a retried order once, with its retry id (branch: feat/orders-store)\n")


class ClaimedEditsSurvive(unittest.TestCase):
    """Item 5: an approved edit to a claimed line is not put back by preserve."""

    def folder(self, tmp: str) -> Path:
        root = Path(tmp) / "orders-api"
        write(root / "tasks.md", NEW_TASKS)
        write(root / "claims.md", "# Claims\n\nIn progress: feat/orders-store, T3, T5, person A, "
                                  "since 2026-11-29T09:00:00+01:00\n")
        write(Path(tmp) / "before.md", OLD_TASKS)
        return root

    def test_reclaimed_line_without_approval_comes_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.folder(tmp)
            code, out = run_json(CLAIMS, "preserve", "--before", str(Path(tmp) / "before.md"),
                                 "--after", str(root / "tasks.md"), "--root", str(root))
            self.assertEqual(code, 0, out)
            self.assertIn("- [ ] T5 Store a retried order once (branch: feat/orders-store)", out["text"])

    def test_approved_edit_stays_after_reclaim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.folder(tmp)
            code, out = run_json(CLAIMS, "preserve", "--before", str(Path(tmp) / "before.md"),
                                 "--after", str(root / "tasks.md"), "--root", str(root),
                                 "--approved", "T5", "--write")
            self.assertEqual(code, 0, out)
            self.assertEqual(out["accepted"], ["T5"])
            self.assertEqual((root / "tasks.md").read_text(encoding="utf-8"), NEW_TASKS)
            self.assertEqual(out["line"], "Kept your approved edit: T5.")

    def test_other_claimed_lines_still_come_back(self):
        cm = load(CLAIMS, "claims_1212")
        after = NEW_TASKS.replace("T3 Add the queue", "T3 Add the queue and the dead-letter queue")
        out = cm.preserve_claimed(OLD_TASKS, after, ["T3", "T5"], ["T5"])
        self.assertIn("- [ ] T3 Add the queue (branch: feat/orders-store)", out["text"])
        self.assertIn("with its retry id", out["text"])
        self.assertEqual(out["kept"], ["T3"])
        self.assertEqual(out["line"], "Kept claimed tasks: T3. Kept your approved edit: T5.")

    def test_safe_flow_is_documented(self):
        text = (SK / "crav1-build-walk/references/claims.md").read_text(encoding="utf-8")
        self.assertIn("**Release, edit, preserve, re-claim.**", text)
        self.assertIn("Re-claiming before `preserve` puts the old line back.", text)
        for skill in ("crav1-plan-from-spec", "crav1-tighten-plan", "crav1-tighten-and-plan-ready-to-build"):
            self.assertIn("--write [--approved <T#>]`", (SK / skill / "SKILL.md").read_text(encoding="utf-8"), skill)


PRC = SK / "crav1-open-pr/scripts/pr_common.py"


class PrBodyKeepsRisks(unittest.TestCase):
    """Item 6: the PR body has a Risks / before merge part from plan.md and the walk."""

    def test_risks_for_this_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            code, out = run_json(PRC, "risks", "--root", str(root), "--branch", "feat/orders-store",
                                 "--note", "Merge after the orders-db pull request.")
            self.assertEqual(code, 0, out)
            # 1.218.0: the risks that are not this branch's tasks are one counted line.
            self.assertEqual(out["lines"], ["Do not deploy to PROD before the queue migration is done (T5).",
                                            "Merge after the orders-db pull request.",
                                            "1 other risk in plan.md covers the rest of the slice, "
                                            "not this pull request's tasks."])
            self.assertTrue(out["section"].startswith("### Risks / before merge\n- Do not deploy to PROD"))
            # The other branch's risk is its own.
            code, other = run_json(PRC, "risks", "--root", str(root), "--branch", "feat/orders-cicd")
            self.assertEqual(other["lines"][0], "The build pipeline needs the new agent pool (T7).")

    def test_release_gate_and_no_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            tasks = TASKS.replace("(after: T5) (branch: feat/orders-cicd)",
                                  "(after: T5) (after-release: main) (branch: feat/orders-cicd)")
            root = spec_folder(tmp, tasks=tasks)
            pc = load(PRC, "prc_1212")
            self.assertIn("T7 waits for the first release to main and a prod yes.",
                          pc.risk_lines(root, "feat/orders-cicd"))
            write(root / "plan.md", "# Plan\n\n## Risks\n\n- \n")
            self.assertIsNone(pc.risks_section(pc.risk_lines(root, "feat/orders-store")))

    def test_draft_rules_name_the_part(self):
        text = (SK / "crav1-open-pr/references/draft.md").read_text(encoding="utf-8")
        self.assertIn("### Risks / before merge", text)
        self.assertIn("scripts/pr_common.py risks --root <spec-folder> --branch <head>", text)
        self.assertNotIn("no risks, merge order", text)


MERGED_STEP = ("\n- Step: merge-pr\n  Done: 2026-11-28T12:00:00+01:00\n"
               "  Result: merged (PR 41, merge commit 1a2b3c4d)\n")
VERIFY_HEAD = "# Verify\n\n## Tasks — overview (dependency order)\n\n| T# | Title | Status | Verify |\n| --- | --- | --- | --- |\n"


def bw_main(bw, *argv: str) -> dict:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        bw.main(list(argv))
    return json.loads(out.getvalue())


class TickWaitsForVerify(unittest.TestCase):
    """Item 8: a merged task with open verify checks is Waiting only, never `Tick T#`."""

    def test_open_checks_are_waiting_not_run_next(self):
        with tempfile.TemporaryDirectory() as tmp:
            verify = VERIFY_HEAD + "| T5 | Store | Claimed done, unverified | deploy health check on TEST |\n"
            root = spec_folder(tmp, progress=PUSHED + MERGED_STEP, verify=verify)
            tick = load(SK / "crav1-build-tasks/scripts/tick_only.py", "tick_1212")
            self.assertEqual(tick.tick_check(root, 5)["code"], "not-tick-only")
            first = run_json(BW, "next", "--root", str(root), "--branch", "feat/orders-store")[1]
            again = run_json(BW, "next", "--root", str(root), "--branch", "feat/orders-store")[1]
            for out in (first, again):
                self.assertEqual(out["phase"], "wait-verify", out)
                self.assertNotIn("Tick T5", out["ending"])
                self.assertNotIn("Run next:", out["ending"])
                self.assertIn("Waiting: the open verify checks for T5 (deploy health check on TEST)", out["ending"])
                self.assertIn("merged in PR 41", out["ending"])
            self.assertEqual(first["ending"], again["ending"])

    def test_passing_verify_still_offers_the_tick(self):
        with tempfile.TemporaryDirectory() as tmp:
            verify = VERIFY_HEAD + "| T5 | Store | Implemented, verified, tick pending | tests at 1a2b3c4 |\n"
            root = spec_folder(tmp, progress=PUSHED + MERGED_STEP, verify=verify)
            out = run_json(BW, "next", "--root", str(root), "--branch", "feat/orders-store")[1]
            self.assertEqual(out["phase"], "tick")
            self.assertIn("Tick T5, now that PR 41 is merged:", out["ending"])

    def test_only_the_blocked_task_waits(self):
        with tempfile.TemporaryDirectory() as tmp:
            progress = PUSHED.replace("Tasks: Store a retried order once (T5)",
                                      "Tasks: Store a retried order once (T5), Add the retry note (T6)")
            verify = (VERIFY_HEAD + "| T5 | Store | Implemented, verified, tick pending | tests |\n"
                      "| T6 | Note | Claimed done, unverified | smoke test after deploy |\n")
            root = spec_folder(tmp, progress=progress + MERGED_STEP, verify=verify)
            out = run_json(BW, "next", "--root", str(root), "--branch", "feat/orders-store")[1]
            self.assertEqual(out["phase"], "tick")
            self.assertIn("Tick T5, now that PR 41 is merged:", out["ending"])
            self.assertNotIn("Tick T5 and T6", out["ending"])
            self.assertIn("Waiting: the open verify checks for T6 (smoke test after deploy)", out["ending"])


class MergedOutsideTheWalk(unittest.TestCase):
    """Item 9: the walk reads the PR state and offers to record the merge."""

    def setUp(self):
        self.bw = load(BW, "bw_1212_outside")

    def test_merged_on_the_host_offers_one_yes_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            verify = VERIFY_HEAD + "| T5 | Store | Implemented, verified, tick pending | tests |\n"
            root = spec_folder(tmp, tasks=TASKS_ONE_ON_BRANCH, verify=verify)
            calls = []

            def merged(where, pr):
                calls.append(pr)
                return {"state": {"state": "merged", "sha": "1a2b3c4d", "date": "2026-11-29"}}

            self.bw.HOST_LOOKUP = merged
            out = bw_main(self.bw, "next", "--root", str(root), "--branch", "feat/orders-store")
            self.assertEqual(calls, [41])
            self.assertEqual(out["phase"], "record-merge")
            self.assertIn("PR 41 is merged on the host", out["lead"])
            self.assertEqual([o["word"] for o in out["card"]["options"]], ["record-merge", "stop"])
            self.assertTrue(out["card"]["options"][0]["label"].endswith("(Recommended)"))
            self.assertIn("progress record-merge", out["record_merge"]["command"])
            self.assertNotIn("Merge PR 41", out["ending"])
            before = (root / "build-progress/feat--orders-store.md").read_text(encoding="utf-8")
            preview = bw_main(self.bw, "progress", "record-merge", "--root", str(root),
                              "--branch", "feat/orders-store", "--pr", "41")
            self.assertFalse(preview["wrote"])
            self.assertEqual((root / "build-progress/feat--orders-store.md").read_text(encoding="utf-8"), before)
            wrote = bw_main(self.bw, "progress", "record-merge", "--root", str(root), "--branch", "feat/orders-store",
                            "--pr", "41", "--sha", "1a2b3c4d", "--date", "2026-11-29", "--yes")
            self.assertTrue(wrote["wrote"], wrote)
            text = (root / "build-progress/feat--orders-store.md").read_text(encoding="utf-8")
            self.assertIn("- Step: merge-pr", text)
            self.assertIn("merged (PR 41, merge commit 1a2b3c4d, merged on host 2026-11-29)", text)
            after = bw_main(self.bw, "next", "--root", str(root), "--branch", "feat/orders-store")
            self.assertEqual(after["phase"], "tick")

    def test_open_on_the_host_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp, tasks=TASKS_ONE_ON_BRANCH)
            self.bw.HOST_LOOKUP = lambda where, pr: {"state": {"state": "open"}}
            out = bw_main(self.bw, "next", "--root", str(root), "--branch", "feat/orders-store")
            self.assertIn(out["phase"], ("merge-base", "merge-pr"))
            self.assertNotIn("card", out)

    def test_other_owner_merge_recorded_is_the_tick(self):
        info = {"owner": "other", "steps": [{"step": "comment", "result": "done"},
                                            {"step": "merge-pr", "result": "merged (PR 41, merged on host)"}]}
        self.assertEqual(self.bw.phase_from_progress(info), "tick")


class Release(unittest.TestCase):
    def test_version_stamped(self):
        # 1.215.0: a later release moves the newest heading; 1.212.0 stays released.
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 212, 0))
        self.assertIn("\n## 1.212.0 (2026-11-29)\n", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
