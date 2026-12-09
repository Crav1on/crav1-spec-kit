"""1.214.0: /crav1-review-pr re-reviews from the SHA on the PR note.

Synthetic repos only: contoso-platform and contoso-tools. No real names.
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
SCRIPT = ROOT / ".cursor/skills/crav1/crav1-review-pr/scripts/re_review.py"
SKILL = ROOT / ".cursor/skills/crav1/crav1-review-pr"


REVIEWER = "reviewer-a"


def run_json(*args: str) -> tuple[int, dict]:
    # 1.228.0: a re-review needs the same reviewer, so these runs name the one on the note.
    if args and args[0] in ("plan", "sha") and "--reviewer" not in args:
        args = (*args, "--reviewer", REVIEWER)
    proc = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *args], capture_output=True, text=True,
                          encoding="utf-8")
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.returncode, {"raw": proc.stdout, "err": proc.stderr}


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Kit the Maintainer", "-c", "user.email=kit@crav1.local",
         "commit", "-m", message],
        check=True, capture_output=True, text=True, encoding="utf-8",
    )
    return git(repo, "rev-parse", "HEAD")


def init_repo(folder: Path) -> None:
    subprocess.run(["git", "init", "-b", "main", str(folder)], check=True, capture_output=True, text=True)
    git(folder, "config", "user.name", "Kit the Maintainer")
    git(folder, "config", "user.email", "kit@crav1.local")
    git(folder, "config", "commit.gpgsign", "false")


STORE = '''def save_order(row):
    return row
'''
CALLER = '''from store import save_order

def run_batch(row):
    return save_order(row)
'''
TEST = '''from store import save_order

def test_save_order():
    assert save_order({"n": 1})["n"] == 1
'''
SETTINGS = '{ "entry": "save_order" }\n'
OTHER = '''def lane_tool(row):
    return row
'''


def seed(repo: Path, fillers: int) -> None:
    write(repo / "src/store.py", STORE)
    write(repo / "src/caller.py", CALLER)
    write(repo / "tests/test_store.py", TEST)
    write(repo / "config/settings.json", SETTINGS)
    for number in range(fillers):
        write(repo / f"src/filler_{number}.py", f"def filler_{number}(row):\n    return row\n")
    commit(repo, "add the contoso-platform store")


def feature(repo: Path, fillers: int) -> tuple[str, str]:
    """Return (reviewed sha, head sha) after a main merge and one own commit.

    `src/batch_note.py` is the branch's own commit before the review, so the
    later merge of main is a real merge and not a fast-forward.
    """
    git(repo, "checkout", "-b", "feat/store-note")
    write(repo / "src/batch_note.py", "def batch_note(row):\n    return row\n")
    for number in range(fillers):
        write(repo / f"src/filler_{number}.py", f"def filler_{number}(row):\n    return row + 1\n")
    reviewed = commit(repo, "note the fillers")
    git(repo, "checkout", "main")
    write(repo / "src/other.py", OTHER)
    commit(repo, "add lane_tool on main")
    git(repo, "checkout", "feat/store-note")
    subprocess.run(["git", "-C", str(repo), "merge", "main", "-m", "Merge branch 'main' into feat/store-note"],
                   check=True, capture_output=True, text=True)
    write(repo / "src/store.py", "def save_order(row):\n    return {'saved': row}\n")
    head = commit(repo, "extend save_order")
    return reviewed, head


def note_text(sha: str | None, with_review: bool = True) -> str:
    reviewed = f"- Reviewed: {sha} | 2026-12-01 | full review | reviewer: {REVIEWER}\n" if sha else ""
    drafted = "\n## Comment as drafted, 2026-12-01\n\n````markdown\nA first look.\n````\n" if with_review and not sha else ""
    return (
        "---\nkind: pull request\n---\n\n# PR 42 contoso-platform\n\n## PR record\n\n"
        "- Point: src/store.py:2 | open | the author | from review-pr 2026-12-01 | save_order drops the row\n"
        "- Point: src/caller.py:4 | open | the author | from review-pr 2026-12-01 | caller still wraps the old return\n"
        "- Point: general | open | the author | from review-pr 2026-12-01 | Is the batch cut-off documented?\n"
        f"{reviewed}"
        "- State: active | 2026-12-01\n"
        f"{drafted}"
    )


class ShaLookup(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.note = self.tmp / "2026-12-01-pr-contoso-platform-42.md"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_full_sha_is_where_the_next_run_starts(self):
        sha = "a" * 40
        self.note.write_text(note_text(sha), encoding="utf-8")
        code, payload = run_json("sha", "--note", str(self.note))
        self.assertEqual(code, 0)
        self.assertEqual(payload["mode"], "re-review")
        self.assertEqual(payload["reviewed_sha"], sha)
        self.assertTrue(payload["earlier_review"])

    def test_missing_sha_falls_back_to_a_full_review(self):
        self.note.write_text(note_text(None), encoding="utf-8")
        code, payload = run_json("sha", "--note", str(self.note))
        self.assertEqual(code, 0)
        self.assertEqual(payload["mode"], "full")
        self.assertIsNone(payload["reviewed_sha"])
        # 1.228.0: with no Reviewed line there is no recorded reviewer either.
        self.assertIn("does not say who reviewed", payload["reason"])

    def test_a_short_sha_does_not_count(self):
        text = note_text(None).replace(
            "## PR record\n",
            "## PR record\n\n- Reviewed: abc1234 | 2026-12-01 | full review\n",
        )
        self.note.write_text(text, encoding="utf-8")
        _code, payload = run_json("sha", "--note", str(self.note))
        self.assertIsNone(payload["reviewed_sha"])
        self.assertEqual(payload["mode"], "full")

    def test_no_earlier_review_is_a_first_review(self):
        self.note.write_text("# PR 42\n\n## PR record\n\n- State: active | 2026-12-01\n", encoding="utf-8")
        _code, payload = run_json("sha", "--note", str(self.note))
        self.assertEqual(payload["mode"], "first")
        self.assertFalse(payload["earlier_review"])


class RangeAndTouched(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "contoso-platform"
        self.repo.mkdir()
        init_repo(self.repo)
        seed(self.repo, 8)
        self.reviewed, self.head = feature(self.repo, 8)
        self.note = self.tmp / "note.md"
        self.note.write_text(note_text(self.reviewed), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_range_leaves_out_the_merged_target(self):
        code, payload = run_json("range", "--repo", str(self.repo), "--from", self.reviewed, "--to", self.head, "--base", "main")
        self.assertEqual(code, 0, payload)
        self.assertTrue(payload["reachable"])
        self.assertIn("src/store.py", payload["files"])
        self.assertNotIn("src/other.py", payload["files"])
        self.assertIn("src/other.py", payload["excluded_files"])
        self.assertTrue(payload["excluded_merges"])
        self.assertIn("main", payload["excluded_merges"][0]["subject"])

    def test_touched_search_finds_callers_tests_and_config(self):
        code, payload = run_json("touched", "--repo", str(self.repo), "--from", self.reviewed, "--to", self.head, "--base", "main")
        self.assertEqual(code, 0, payload)
        by_path = {row["path"]: row for row in payload["touched_old"]}
        self.assertIn("save_order", payload["symbols"])
        self.assertEqual(by_path["src/caller.py"]["why"], "caller")
        self.assertEqual(by_path["tests/test_store.py"]["why"], "test")
        self.assertEqual(by_path["config/settings.json"]["why"], "config")
        self.assertNotIn("src/other.py", by_path)
        self.assertNotIn("src/store.py", by_path)

    def test_small_area_stays_a_re_review(self):
        code, payload = run_json(
            "plan", "--note", str(self.note), "--repo", str(self.repo), "--to", self.head, "--base", "main",
            "--date", "2026-12-01", "--yes",
        )
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["mode"], "re-review")
        self.assertEqual(
            payload["coverage"],
            f"re-reviewed from {self.reviewed} to {self.head}, plus {payload['touched_old_count']} touched old files",
        )
        self.assertGreaterEqual(payload["touched_old_count"], 3)
        self.assertIn(payload["coverage"], self.note.read_text(encoding="utf-8"))
        self.assertIn(self.head, self.note.read_text(encoding="utf-8"))
        self.assertIn("reviewers on the pull request do not", payload["lands"]["line"])
        done = [row for row in payload["points"] if str(row["mark"]).startswith("done ")]
        anchors = {row["anchor"] for row in done}
        self.assertIn("src/store.py:2", anchors)
        caller = next(row for row in payload["points"] if row["anchor"] == "src/caller.py:4")
        self.assertEqual(caller["mark"], "open")
        general = next(row for row in payload["points"] if row["anchor"] == "general")
        self.assertEqual(general["note"], "unchanged")

    def test_develop_merge_is_left_out_too(self):
        git(self.repo, "checkout", "main")
        git(self.repo, "checkout", "-b", "develop")
        write(self.repo / "src/lane.py", "def lane_tool(row):\n    return row\n")
        commit(self.repo, "lane tool on develop")
        git(self.repo, "checkout", "feat/store-note")
        subprocess.run(
            ["git", "-C", str(self.repo), "merge", "develop", "-m", "Merge branch 'develop' into feat/store-note"],
            check=True, capture_output=True, text=True,
        )
        head = git(self.repo, "rev-parse", "HEAD")
        code, payload = run_json("range", "--repo", str(self.repo), "--from", self.head, "--to", head, "--base", "main")
        self.assertEqual(code, 0, payload)
        self.assertNotIn("src/lane.py", payload["files"])
        self.assertTrue(any("src/lane.py" in row["files"] for row in payload["excluded_merges"]))


class SizeFallback(unittest.TestCase):
    def test_half_the_pull_request_or_more_is_a_full_review(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            repo = tmp / "contoso-tools"
            repo.mkdir()
            init_repo(repo)
            seed(repo, 0)
            reviewed, head = feature(repo, 0)
            note = tmp / "note.md"
            note.write_text(note_text(reviewed), encoding="utf-8")
            code, payload = run_json("size", "--repo", str(repo), "--from", reviewed, "--to", head, "--base", "main")
            self.assertEqual(code, 0, payload)
            self.assertEqual(payload["mode"], "full")
            self.assertIn("touched area", payload["reason"])
            self.assertIn("of", payload["reason"])
            code, plan = run_json("plan", "--note", str(note), "--repo", str(repo), "--to", head, "--base", "main", "--date", "2026-12-01")
            self.assertEqual(plan["mode"], "full")
            self.assertTrue(plan["coverage"].startswith("full review because"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_unreachable_sha_is_a_full_review(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            repo = tmp / "contoso-platform"
            repo.mkdir()
            init_repo(repo)
            seed(repo, 0)
            reviewed, head = feature(repo, 0)
            git(repo, "reset", "--hard", reviewed)
            note = tmp / "note.md"
            # The abandoned head is still in the object store, and it is not an ancestor.
            note.write_text(note_text(head), encoding="utf-8")
            code, payload = run_json("plan", "--note", str(note), "--repo", str(repo), "--to", reviewed, "--base", "main")
            self.assertEqual(code, 0, payload)
            self.assertEqual(payload["mode"], "full")
            self.assertIn("not an ancestor", payload["reason"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_full_word_forces_a_full_review(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            repo = tmp / "contoso-platform"
            repo.mkdir()
            init_repo(repo)
            seed(repo, 8)
            reviewed, head = feature(repo, 8)
            note = tmp / "note.md"
            note.write_text(note_text(reviewed), encoding="utf-8")
            _code, payload = run_json(
                "plan", "--note", str(note), "--repo", str(repo), "--to", head, "--base", "main", "--full",
            )
            self.assertEqual(payload["mode"], "full")
            self.assertIn("full", payload["reason"])
            self.assertEqual(payload["coverage"], "full review because the word full was given")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_unknown_sha_is_a_full_review(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            repo = tmp / "contoso-platform"
            repo.mkdir()
            init_repo(repo)
            seed(repo, 0)
            note = tmp / "note.md"
            missing = "b" * 40
            note.write_text(note_text(missing), encoding="utf-8")
            head = git(repo, "rev-parse", "HEAD")
            _code, payload = run_json("plan", "--note", str(note), "--repo", str(repo), "--to", head, "--base", "main")
            self.assertEqual(payload["mode"], "full")
            self.assertIn("not in this repo", payload["reason"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class RecordAndPost(unittest.TestCase):
    def test_record_writes_only_the_note(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            note = tmp / "docs/notes/2026-12/2026-12-01-pr-contoso-tools-7.md"
            note.parent.mkdir(parents=True)
            note.write_text(note_text("c" * 40), encoding="utf-8")
            coverage = "re-reviewed from " + "c" * 40 + " to " + "d" * 40 + ", plus 2 touched old files"
            code, payload = run_json(
                "record", "--note", str(note), "--sha", "d" * 40, "--coverage", coverage,
                "--date", "2026-12-01", "--yes",
            )
            self.assertEqual(code, 0, payload)
            text = note.read_text(encoding="utf-8")
            self.assertIn(f"- Reviewed: {'d' * 40} | 2026-12-01 | {coverage}", text)
            self.assertNotIn("c" * 40 + " | 2026-12-01 | full review", text)
            self.assertIn("src/store.py:2 | open |", text)
            self.assertIn("PR note on disk", payload["line"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_reply_when_the_old_thread_is_open(self):
        sha = "e" * 40
        _code, payload = run_json(
            "post-plan", "--pr", "42", "--sha", sha, "--thread", "15", "--thread-status", "active",
            "--finding", "src/store.py:2",
        )
        self.assertEqual(payload["opens_with"], f"Re-review at {sha}")
        self.assertEqual(payload["reply"]["where"], "reply")
        self.assertEqual(payload["reply"]["thread"], "15")
        self.assertTrue(payload["never_edit_old_comment"])
        self.assertEqual(payload["inline"][0]["path"], "src/store.py")
        self.assertIn("thread 15", payload["reply"]["lands"])
        self.assertIn("src/store.py:2", payload["inline"][0]["lands"])

    def test_new_comment_when_the_thread_is_resolved_or_missing(self):
        sha = "f" * 40
        for status in ("resolved", "fixed", "closed", "missing"):
            _code, payload = run_json(
                "post-plan", "--pr", "42", "--sha", sha, "--thread", "15", "--thread-status", status,
                "--link", "https://github.com/contoso/contoso-platform/pull/42#issuecomment-1",
            )
            self.assertEqual(payload["reply"]["where"], "top-level comment", status)
            self.assertIn("linking the old review", payload["reply"]["lands"])
            self.assertIn("issuecomment-1", payload["reply"]["links_old"])
        _code, missing = run_json("post-plan", "--pr", "7", "--sha", sha)
        self.assertEqual(missing["reply"]["where"], "top-level comment")


class Release(unittest.TestCase):
    def test_version_stamped(self):
        # 1.216.0: a later release moves the newest heading; 1.214.0 stays released.
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 214, 0))
        self.assertIn("\n## 1.214.0 (2026-12-01)\n", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


class SkillText(unittest.TestCase):
    def test_the_command_is_the_re_review(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        re_review = (SKILL / "references/re-review.md").read_text(encoding="utf-8")
        posting = (SKILL / "references/posting.md").read_text(encoding="utf-8")
        choice = (SKILL / "references/choice-words.md").read_text(encoding="utf-8")
        walk = (ROOT / "docs/from-review-pr.md").read_text(encoding="utf-8")
        self.assertIn("`full`", choice)
        self.assertIn("re-reviewed from", re_review)
        self.assertIn("Re-review at", posting)
        self.assertIn("scripts/re_review.py", re_review)
        self.assertIn("new top-level thread", posting)
        self.assertIn("`parentCommentId` 0", posting)
        self.assertNotIn("as a reply in the earlier comment's thread", posting)
        self.assertIn("read again from the current head commit", (SKILL / "references/comment-layout.md").read_text(encoding="utf-8"))
        self.assertIn("/crav1-review-pr", walk)
        self.assertIn("/crav1-pr-status", walk)
        self.assertIn("thread-only", walk)
        self.assertIn("who sees it", (SKILL / "references/output.md").read_text(encoding="utf-8"))
        self.assertIn("- Reviewed:", (SKILL / "references/notes.md").read_text(encoding="utf-8"))
        self.assertIn("full", skill)


if __name__ == "__main__":
    unittest.main()
