"""1.228.0: /crav1-review-pr re-reviews only when the earlier review is by the same reviewer.

Synthetic only: the repo is orders-api, the reviewers are reviewer-a and reviewer-b.
"""
from __future__ import annotations

import json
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


if __name__ == "__main__":
    unittest.main()
