"""1.228.0: /crav1-review-pr re-reviews only when the earlier review is by the same reviewer.

Synthetic only: the repo is orders-api, the reviewers are reviewer-a and reviewer-b.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
RE_REVIEW = SK / "crav1-review-pr/scripts/re_review.py"
REVIEW_PR = SK / "crav1-review-pr"


def run_json(script: Path, *args: str) -> dict:
    proc = subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          encoding="utf-8")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"raw": proc.stdout, "err": proc.stderr}


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          encoding="utf-8")
    return done.stdout.strip()


def make_repo(folder: Path) -> tuple[str, str]:
    """A small orders-api repo: (reviewed sha, head sha) on a feature branch with one small change."""
    subprocess.run(["git", "init", "-b", "main", str(folder)], check=True, capture_output=True, text=True)
    git(folder, "config", "user.name", "Kit Test")
    git(folder, "config", "user.email", "kit@test.local")
    git(folder, "config", "commit.gpgsign", "false")
    (folder / "src").mkdir()
    for number in range(8):
        (folder / f"src/part_{number}.py").write_text(f"def part_{number}(row):\n    return row\n", encoding="utf-8")
    (folder / "src/orders.py").write_text("def place_order(row):\n    return row\n", encoding="utf-8")
    git(folder, "add", "-A")
    git(folder, "commit", "-m", "seed orders-api")
    git(folder, "checkout", "-b", "feat/orders")
    for number in range(8):
        (folder / f"src/part_{number}.py").write_text(f"def part_{number}(row):\n    return row + 1\n", encoding="utf-8")
    git(folder, "add", "-A")
    git(folder, "commit", "-m", "change the parts")
    reviewed = git(folder, "rev-parse", "HEAD")
    (folder / "src/orders.py").write_text("def place_order(row):\n    return {'placed': row}\n", encoding="utf-8")
    git(folder, "add", "-A")
    git(folder, "commit", "-m", "wrap place_order")
    return reviewed, git(folder, "rev-parse", "HEAD")


def note_text(sha: str | None, reviewer: str | None = None, drafted: str | None = None) -> str:
    line = ""
    if sha:
        line = f"- Reviewed: {sha} | 2026-12-02 | full review" + (f" | reviewer: {reviewer}" if reviewer else "") + "\n"
    history = f"\n## Comment as drafted, {drafted}\n\n````markdown\nA first look.\n````\n" if drafted else ""
    return (
        "---\nkind: pull request\n---\n\n# PR 42 orders-api\n\n## PR record\n\n"
        "- Point: src/orders.py:2 | open | the author | from review-pr 2026-12-02 | place_order drops the row\n"
        f"{line}"
        "- State: active | 2026-12-02\n"
        f"{history}"
    )


class ReviewerCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "orders-api"
        self.repo.mkdir()
        self.reviewed, self.head = make_repo(self.repo)
        self.note = self.tmp / "2026-12-02-pr-orders-api-42.md"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def plan(self, *extra: str) -> dict:
        return run_json(RE_REVIEW, "plan", "--note", str(self.note), "--repo", str(self.repo), "--to", self.head,
                        "--base", "main", "--date", "2026-12-09", *extra)

    def test_1_same_reviewer_is_a_re_review(self):
        self.note.write_text(note_text(self.reviewed, "reviewer-a"), encoding="utf-8")
        payload = self.plan("--reviewer", "reviewer-a")
        self.assertTrue(payload["ok"], payload)
        self.assertEqual(payload["mode"], "re-review")
        self.assertEqual(payload["reviewer_check"], "same")
        self.assertNotIn("earlier_review_line", payload)
        self.assertTrue(payload["coverage"].startswith("re-reviewed from"))

    def test_2_another_reviewer_is_a_full_review(self):
        self.note.write_text(note_text(self.reviewed, "reviewer-a"), encoding="utf-8")
        payload = self.plan("--reviewer", "reviewer-b")
        self.assertEqual(payload["mode"], "full")
        self.assertEqual(payload["reason"], "the earlier review was by another reviewer")
        self.assertEqual(payload["reviewer_check"], "other")
        self.assertEqual(payload["coverage"], "full review because the earlier review was by another reviewer")
        self.assertEqual(payload["earlier_review_date"], "2026-12-02")
        self.assertEqual(payload["earlier_review_line"], "Earlier review by another reviewer on 2026-12-02")
        self.assertEqual(payload["points"], [])

    def test_3_old_note_without_a_reviewer_is_unknown(self):
        self.note.write_text(note_text(self.reviewed), encoding="utf-8")
        payload = self.plan("--reviewer", "reviewer-a")
        self.assertEqual(payload["mode"], "full")
        self.assertEqual(payload["reviewer_check"], "unknown")
        self.assertEqual(payload["reason"], "the earlier review does not say who reviewed")
        self.assertEqual(payload["earlier_review_line"], "Earlier review by another reviewer on 2026-12-02")

    def test_4_no_reviewer_given_is_unknown(self):
        self.note.write_text(note_text(self.reviewed, "reviewer-a"), encoding="utf-8")
        payload = self.plan()
        self.assertEqual(payload["mode"], "full")
        self.assertEqual(payload["reviewer_check"], "unknown")
        self.assertIn("earlier_review_line", payload)

    def test_5_no_earlier_review_is_a_first_review(self):
        self.note.write_text("# PR 42 orders-api\n\n## PR record\n\n- State: active | 2026-12-02\n", encoding="utf-8")
        payload = self.plan("--reviewer", "reviewer-a")
        self.assertEqual(payload["mode"], "first")
        self.assertNotIn("earlier_review_line", payload)

    def test_6_full_word_with_another_reviewer_keeps_the_line(self):
        self.note.write_text(note_text(self.reviewed, "reviewer-a"), encoding="utf-8")
        payload = self.plan("--reviewer", "reviewer-b", "--full")
        self.assertEqual(payload["mode"], "full")
        self.assertEqual(payload["reason"], "the word full was given")
        self.assertEqual(payload["earlier_review_line"], "Earlier review by another reviewer on 2026-12-02")

    def test_7_reviewer_is_written_and_kept(self):
        self.note.write_text(note_text(self.reviewed, "reviewer-a"), encoding="utf-8")
        payload = self.plan("--reviewer", "reviewer-b", "--yes")
        self.assertTrue(payload["written"])
        text = self.note.read_text(encoding="utf-8")
        self.assertIn(f"- Reviewed: {self.head} | 2026-12-09 | full review because the earlier review was by "
                      "another reviewer | reviewer: reviewer-b", text)
        self.assertEqual(text.count("- Reviewed:"), 1)
        again = self.plan("--yes")
        self.assertTrue(again["written"])
        self.assertIn("| reviewer: reviewer-b\n", self.note.read_text(encoding="utf-8"))
        record = run_json(RE_REVIEW, "record", "--note", str(self.note), "--sha", self.head,
                          "--coverage", "full review", "--date", "2026-12-09", "--yes")
        self.assertTrue(record["ok"], record)
        self.assertTrue(record["reviewed"].endswith("| reviewer: reviewer-b"))
        self.assertIn(f"- Reviewed: {self.head} | 2026-12-09 | full review | reviewer: reviewer-b",
                      self.note.read_text(encoding="utf-8"))
        record = run_json(RE_REVIEW, "record", "--note", str(self.note), "--sha", self.head,
                          "--coverage", "full review", "--date", "2026-12-09", "--reviewer", "reviewer-a", "--yes")
        self.assertTrue(record["reviewed"].endswith("| reviewer: reviewer-a"))

    def test_8_case_and_spaces_are_ignored(self):
        self.note.write_text(note_text(self.reviewed, "Reviewer-A"), encoding="utf-8")
        payload = self.plan("--reviewer", "  reviewer-a ")
        self.assertEqual(payload["reviewer_check"], "same")
        self.assertEqual(payload["mode"], "re-review")

    def test_9_old_three_field_line_still_parses(self):
        self.note.write_text(note_text(self.reviewed), encoding="utf-8")
        payload = run_json(RE_REVIEW, "sha", "--note", str(self.note))
        self.assertEqual(payload["reviewed_sha"], self.reviewed)
        self.assertEqual(payload["reviewer_check"], "unknown")
        self.assertEqual(payload["mode"], "full")
        same = self.tmp / "same.md"
        same.write_text(note_text(self.reviewed, "reviewer-a"), encoding="utf-8")
        payload = run_json(RE_REVIEW, "sha", "--note", str(same), "--reviewer", "reviewer-a")
        self.assertEqual(payload["reviewed_sha"], self.reviewed)
        self.assertEqual(payload["mode"], "re-review")

    def test_date_falls_back_to_the_newest_review_heading(self):
        self.note.write_text(note_text(None, drafted="2026-12-03"), encoding="utf-8")
        payload = self.plan("--reviewer", "reviewer-b")
        self.assertEqual(payload["mode"], "full")
        self.assertEqual(payload["earlier_review_line"], "Earlier review by another reviewer on 2026-12-03")
        bare = self.tmp / "bare.md"
        bare.write_text("# PR 42\n\n## PR record\n\n- Point: general | open | the author | from review-pr | A point\n",
                        encoding="utf-8")
        payload = run_json(RE_REVIEW, "sha", "--note", str(bare), "--reviewer", "reviewer-b")
        self.assertEqual(payload["earlier_review_line"], "Earlier review by another reviewer.")


class ReviewerSkillText(unittest.TestCase):
    def test_10_same_reviewer_rule_and_handles(self):
        re_review = (REVIEW_PR / "references/re-review.md").read_text(encoding="utf-8")
        choice = (REVIEW_PR / "references/choice-words.md").read_text(encoding="utf-8")
        self.assertIn("by the same reviewer", re_review)
        self.assertIn("Never add a handle", re_review)
        self.assertIn("[--reviewer <id>]", re_review)
        self.assertIn("earlier_review_line", re_review)
        self.assertIn("by the same reviewer", choice)
        self.assertIn("| reviewer: <id>", (REVIEW_PR / "references/notes.md").read_text(encoding="utf-8"))
        self.assertIn("same reviewer", (REVIEW_PR / "references/comment-as-posted.md").read_text(encoding="utf-8"))

    def test_no_new_always_loaded_text(self):
        skill = (REVIEW_PR / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("reviewer:", skill)
        self.assertNotIn("Skill files:", skill)


FIX_REVIEW = SK / "crav1-review-pr/scripts/fix_review.py"


def agreed_note(status: str = "agreed", tags: str = "thread 104", anchor: str = "src/orders.py:12",
                text: str = "Keep the retry count in one place") -> str:
    return (
        "# PR 42 orders-api\n\n## PR record\n\n"
        f"- Point: {anchor} | {status} | the author | {tags} | {text}\n"
        "- State: active | 2026-12-02\n"
    )


class AgreedPointsOnTheNote(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.note = self.tmp / "2026-12-02-pr-orders-api-42.md"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def suggest(self, role: str, text: str) -> dict:
        self.note.write_text(text, encoding="utf-8")
        return run_json(FIX_REVIEW, "suggest", "--note", str(self.note), "--role", role, "--pr", "42")

    def test_11_author_agreed_point_offers_fix(self):
        out = self.suggest("author", agreed_note())
        self.assertTrue(out["suggest"], out)
        self.assertEqual(out["command"], "/crav1-review-pr fix pr42")
        self.assertNotIn("run_next", out)

    def test_12_reviewer_role_does_not(self):
        out = self.suggest("reviewer", agreed_note())
        self.assertFalse(out["suggest"], out)

    def test_13_agreed_decision_candidate_goes_to_the_spec_first(self):
        out = self.suggest("author", agreed_note(tags="thread 104; to decision",
                                                 text="Decision: retry limit; keep three tries"))
        self.assertTrue(out["suggest"])
        self.assertEqual(out["run_next"], [
            {"label": "Take the retry limit decision into the spec and plan:",
             "command": "/crav1-add-to-spec pr42 candidates"},
            {"label": "Then make the agreed change on the PR branch:", "command": "/crav1-review-pr fix pr42"},
        ])
        self.assertEqual(out["command"], "/crav1-review-pr fix pr42")
        self.assertEqual(out["line"], "Take the retry limit decision into the spec and plan:\n"
                                      "`/crav1-add-to-spec pr42 candidates`\n\n"
                                      "Then make the agreed change on the PR branch:\n`/crav1-review-pr fix pr42`")

    def test_14_agreed_spec_candidate_same_order(self):
        out = self.suggest("author", agreed_note(tags="to spec", anchor="general",
                                                 text="Order export format. Use one file per day"))
        commands = [step["command"] for step in out["run_next"]]
        self.assertEqual(commands, ["/crav1-add-to-spec pr42 candidates", "/crav1-review-pr fix pr42"])
        self.assertEqual(out["run_next"][0]["label"], "Take the order export format decision into the spec and plan:")

    def test_14b_candidate_already_in_a_spec_has_no_run_next(self):
        out = self.suggest("author", agreed_note(tags="to spec; in spec orders-retry 2026-12-03"))
        self.assertTrue(out["suggest"])
        self.assertNotIn("run_next", out)

    def test_15_done_point_is_not_on_you(self):
        out = self.suggest("author", agreed_note(status="done abc1234", tags="to decision"))
        self.assertFalse(out["suggest"])
        self.assertNotIn("run_next", out)
        for status in ("declined", "follow-up", "done host"):
            self.assertFalse(self.suggest("author", agreed_note(status=status))["suggest"], status)

    def test_18_agreed_code_not_checked_counts(self):
        out = self.suggest("author", agreed_note(status="agreed (code not checked)"))
        self.assertTrue(out["suggest"])


class AgreedPointsOnThreads(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.note = self.tmp / "2026-12-02-pr-orders-api-42.md"
        self.note.write_text(agreed_note(), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def threads(self, status: str) -> Path:
        path = self.tmp / f"threads-{status}.json"
        data = {"you": "the author", "role": "author", "pr": "42", "author": "the author", "threads": [{
            "id": "104", "status": status, "path": "src/orders.py", "line": 12,
            "comments": [
                {"by": "reviewer-a", "body": "The retry count is set in two places."},
                {"by": "the author", "body": "Agreed, good catch."},
            ]}]}
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def suggest(self, status: str, role: str = "author") -> dict:
        return run_json(FIX_REVIEW, "suggest", "--threads", str(self.threads(status)), "--note", str(self.note),
                        "--role", role)

    def test_16_latest_comment_by_the_author(self):
        out = self.suggest("active")
        self.assertTrue(out["suggest"], out)
        row = out["rows"][0]
        self.assertTrue(row["on_you"])
        self.assertEqual(row["action"], "fix")
        self.assertEqual(row["why"], "Agreed in the thread; the change is not in the code yet.")
        self.assertEqual(out["command"], "/crav1-review-pr fix pr42")

    def test_17_resolved_thread_is_still_a_fix(self):
        out = self.suggest("fixed")
        row = out["rows"][0]
        self.assertEqual(row["action"], "fix")
        self.assertTrue(row["commit"])
        self.assertTrue(out["suggest"])

    def test_reviewer_role_on_threads_is_unchanged(self):
        out = self.suggest("fixed", role="reviewer")
        self.assertFalse(out["suggest"])
        self.assertEqual(out["rows"][0]["action"], "skip")

    def test_agreed_point_without_a_thread_still_counts(self):
        self.note.write_text(agreed_note(anchor="general", tags="-", text="Document the retry count"),
                             encoding="utf-8")
        out = self.suggest("fixed")
        self.assertEqual(out["rows"][0]["action"], "skip")
        self.assertTrue(out["suggest"])


class AgreedSkillText(unittest.TestCase):
    def test_19_callers_count_agreed_and_pass_role(self):
        status_out = (SK / "crav1-pr-status/references/output.md").read_text(encoding="utf-8")
        suggest_line = next(line for line in status_out.splitlines() if "fix_review.py suggest" in line)
        self.assertIn("agreed", suggest_line)
        self.assertIn("run_next", status_out)
        for rel in ("crav1-review-pr/references/output.md", "crav1-review-pr/references/fix.md",
                    "crav1-help/references/modes.md"):
            text = (SK / rel).read_text(encoding="utf-8")
            self.assertIn("Pass `--role", text, rel)
            self.assertIn("run_next", text, rel)
            self.assertIn("agreed", text, rel)


DESIGN_SKILL = SK / "crav1-design-architecture"
TOPIC = "sample-topic"


def load_design():
    import importlib.util
    spec = importlib.util.spec_from_file_location("design_run_1228", DESIGN_SKILL / "scripts/design_run.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cmd(word: str = "") -> str:
    return f"/crav1-design-architecture {TOPIC} {word}".rstrip()


class DesignSessionRelief(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dr = load_design()

    def screen(self, status: str, next_open: bool, questions: bool = False, waiting: bool = False) -> str:
        facts = {"topic": TOPIC, "status": status, "decisions_open": 2 if next_open else 0,
                 "decisions_total": 3, "next_decision": "Where the gateway runs" if next_open else "",
                 "commands": self.dr.session_commands(TOPIC, status, next_open, questions, waiting)}
        return self.dr.session_screen(facts)

    def test_20_open_session_lists_only_questions_and_park(self):
        commands = self.dr.session_commands(TOPIC, "open", True, True, False)
        self.assertEqual(commands, [("Next decision", cmd("next")), ("Show open questions", cmd("questions")),
                                    ("Park", cmd("park"))])
        other = self.screen("open", True, questions=True).split("Other commands:")[1]
        self.assertNotIn("Edit the proposal", other)
        self.assertNotIn("Write stages", other)
        self.assertIn("Park:", other)
        self.assertEqual(self.dr.session_commands(TOPIC, "open", True, False, False),
                         [("Next decision", cmd("next")), ("Park", cmd("park"))])

    def test_21_every_decision_settled(self):
        commands = self.dr.session_commands(TOPIC, "open", False, False, False)
        self.assertEqual(commands, [("Write stages", cmd("stages")), ("Review go-ahead", cmd("go-ahead")),
                                    ("Park", cmd("park"))])
        text = self.screen("open", False)
        self.assertEqual(text.split("Run next:\n")[1].split("\n")[:2], ["Write stages:", f"`{cmd('stages')}`"])
        self.assertNotIn("Edit the proposal", text)
        self.assertIn("Review go-ahead:", text)

    def test_22_waiting_on_people(self):
        commands = self.dr.session_commands(TOPIC, "open", True, True, True)
        self.assertEqual(commands, [("Ask the open questions", "/crav1-show-or-ask-open-questions"),
                                    ("Park", cmd("park"))])
        self.assertNotIn("Edit the proposal", self.screen("open", True, questions=True, waiting=True))

    def test_23_parked_and_ended_unchanged(self):
        self.assertEqual(self.dr.session_commands(TOPIC, "parked", True, True, False), [
            ("Next decision", cmd("next")), ("Show open questions", cmd("questions")),
            ("Edit the proposal", cmd("proposal")), ("Write stages", cmd("stages"))])
        self.assertEqual(self.dr.session_commands(TOPIC, "parked", False, False, False), [
            ("Write stages", cmd("stages")), ("Edit the proposal", cmd("proposal")),
            ("Review go-ahead", cmd("go-ahead"))])
        self.assertEqual(self.dr.session_commands(TOPIC, "parked", True, True, True), [
            ("Ask the open questions", "/crav1-show-or-ask-open-questions"), ("Edit the proposal", cmd("proposal"))])
        self.assertEqual(self.dr.session_commands(TOPIC, "ended", True, True, False),
                         [("Reopen the topic", cmd("reopen"))])
        parked = self.screen("parked", True, questions=True)
        self.assertIn(f"Run next:\nOpen the session:\n`{cmd('reopen')}`", parked)  # 1.230.0: reopen
        self.assertIn("Edit the proposal:", parked)
        self.assertNotIn("Park:", parked)
        ended = self.screen("ended", False)
        self.assertIn(f"Run next:\nReopen the topic:\n`{cmd('reopen')}`", ended)
        self.assertNotIn("Other commands:", ended)

    def test_24_text_and_markers(self):
        session = (DESIGN_SKILL / "references/session.md").read_text(encoding="utf-8")
        flow = (DESIGN_SKILL / "references/flow.md").read_text(encoding="utf-8")
        # The required new sentence says "do not recommend going on", so check the old ones are gone.
        self.assertNotIn("When other decisions can still be made, recommend going on", session)
        self.assertNotIn("Recommend stop only", session)
        self.assertIn("After a decision, do not recommend going on or stopping.", session)
        self.assertNotIn("talking points on a card", flow)
        self.assertIn("What do you want to talk through?", flow)
        self.assertIn("Index line every turn", flow)
        # A later release moves the marker on; it never goes back below 1.228.0.
        marker = re.search(r"<!-- Skill files: (\d+\.\d+\.\d+) -->", (DESIGN_SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(marker.group(1), self.dr.SKILL_VERSION)
        self.assertGreaterEqual(tuple(int(n) for n in self.dr.SKILL_VERSION.split(".")), (1, 228, 0))
        page = (ROOT / "docs/reference/session-screen.md").read_text(encoding="utf-8")
        self.assertIn("| Other commands | questions, Park |", page)
        self.assertNotIn("sample-topic proposal", page)


if __name__ == "__main__":
    unittest.main()
