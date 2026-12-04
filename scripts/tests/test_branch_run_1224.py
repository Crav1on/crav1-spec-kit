"""1.224.0: build-walk `record` keeps the walk steps, commits only what it wrote,
keeps a stopped-before-merge line, and the walk ending reads git per repo."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_branch_run_1155 as brt  # noqa: E402

br = brt.br
BRANCH = "feat/orders-cicd"

VERIFY = """# Verify

| T# | Title | Status | Verify |
| --- | --- | --- | --- |
| T2 | Add the build pipeline | Not implemented | not run |
| T3 | Add the test stage | Not implemented | not run |
"""

STEPS = """
- Step: build T2
  Done: 2026-12-04T09:00:00+00:00
  Result: done
  Content stamp: normalized

- Step: verify T2
  Done: 2026-12-04T09:10:00+00:00
  Result: done (checks passed)
  Content stamp: normalized
"""


def git(repo: Path, *args: str) -> str:
    return brt.git(repo, *args).stdout


def clone(base: Path, name: str) -> Path:
    bare = base / f"{name}.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
    work = base / name
    subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
    for key, value in (("user.email", "person-a@example.com"), ("user.name", "person A"),
                       ("commit.gpgsign", "false")):
        brt.git(work, "config", key, value)
    return work


class RecordBase(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.repo = clone(self.base, "contoso-specs")
        self.root = brt.write_slice(self.repo)
        (self.root / "verify.md").write_text(VERIFY, encoding="utf-8")
        brt.git(self.repo, "checkout", "-b", BRANCH)
        brt.git(self.repo, "add", "-A")
        brt.git(self.repo, "commit", "-m", "Start")
        br.start(self.root, BRANCH, "person A", yes=True)
        self.progress = br.progress_path(self.root, BRANCH)
        # The walk appends its steps after the `## Run` section.
        self.progress.write_text(self.progress.read_text(encoding="utf-8").rstrip("\n") + "\n" + STEPS,
                                 encoding="utf-8")
        brt.git(self.repo, "add", "-A")
        brt.git(self.repo, "commit", "-m", "Claim and steps")

    def code_commit(self, name: str) -> str:
        (self.repo / f"{name}.txt").write_text(name, encoding="utf-8")
        brt.git(self.repo, "add", f"{name}.txt")
        brt.git(self.repo, "commit", "-m", f"Build {name}")
        return git(self.repo, "rev-parse", "HEAD").strip()


class RecordKeepsWalkSteps(RecordBase):
    def test_every_step_and_the_header_survive_two_records(self):
        before = self.progress.read_text(encoding="utf-8")
        header = before.split("## Run", 1)[0]
        out = br.record(self.root, BRANCH, "T2", self.code_commit("T2"), "green", self.repo)
        self.assertTrue(out["ok"] and out["committed"], out)
        out = br.record(self.root, BRANCH, "T3", self.code_commit("T3"), "green", self.repo)
        self.assertTrue(out["ok"] and out["committed"], out)
        text = self.progress.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(header), text)
        for block in STEPS.strip().split("\n\n"):
            self.assertIn(block, text)
        self.assertEqual(text.count("- Step:"), 2)
        self.assertEqual(text.count("## Run"), 1)
        self.assertRegex(text, r"- Built: T2, commit [0-9a-f]{12}, tests green\n- Built: T3, commit [0-9a-f]{12}, tests green")
        self.assertIn("Next task: T5", text)
        self.assertEqual(br.load_run(self.root, BRANCH)["next"], "T5")
        # The committed file is the same: nothing was dropped on the way in.
        rel = self.progress.relative_to(self.repo).as_posix()
        self.assertEqual(git(self.repo, "show", f"HEAD:{rel}"), text)

    def test_run_section_is_refreshed_in_place(self):
        lines = ["# Build progress", "", "Branch: feat/x", "", "## Run", "", "Run: whole branch",
                 "Run yes: person A, 2026-12-04", "Next task: T2", "", "- Step: build T1", "  Result: done",
                 "", "## Manual", "", "- Manual done: T7, checks passed (2026-12-04)"]
        path = self.base / "p.md"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        run = br.parse_run(path.read_text(encoding="utf-8"))
        run["built"].append({"task": "T2", "commit": "abc1234", "tests": "green"})
        run["next"] = "T3"
        br.write_run(path, run, "feat/x")
        text = path.read_text(encoding="utf-8")
        self.assertLess(text.index("## Run"), text.index("- Step: build T1"))
        self.assertIn("- Built: T2, commit abc1234, tests green\n\n- Step: build T1\n  Result: done", text)
        self.assertIn("## Manual\n\n- Manual done: T7", text)
        self.assertNotIn("Next task: T2", text)


class RecordCommitsOnlyItsOwnLines(RecordBase):
    def test_unrelated_edits_stay_out_of_the_commit_and_unstaged(self):
        wp = br.walk_mod()
        # Another walk's status line, an unrelated claims edit, and another task's verify row.
        wp.set_branch_run(self.root, "feat/orders-dev-switch", "running, next T7", "2026-12-04T08:00:00+00:00")
        claims = self.root / "claims.md"
        claims.write_text(claims.read_text(encoding="utf-8") + "\n<!-- person B note -->\n", encoding="utf-8")
        verify = self.root / "verify.md"
        verify.write_text(verify.read_text(encoding="utf-8")
                          .replace("| T3 | Add the test stage | Not implemented | not run |",
                                   "| T3 | Add the test stage | Claimed done, unverified | person B says done |")
                          .replace("| T2 | Add the build pipeline | Not implemented | not run |",
                                   "| T2 | Add the build pipeline | Implemented, verified, tick pending | "
                                   "tests at a1b2c3d on feat/orders-cicd |"), encoding="utf-8")
        sha = self.code_commit("T2")
        brt.git(self.repo, "add", str(claims))  # something already staged stays out too
        out = br.record(self.root, BRANCH, "T2", sha, "green", self.repo)
        self.assertTrue(out["ok"] and out["committed"], out)
        changed = git(self.repo, "show", "--name-only", "--format=", "HEAD").split()
        spec = "docs/specs/orders-api"
        self.assertEqual(sorted(changed), sorted([f"{spec}/build-progress/feat--orders-cicd.md",
                                                  f"{spec}/walk-progress.md", f"{spec}/verify.md"]))
        self.assertEqual(sorted(out["files"]), sorted(changed))
        committed_wp = git(self.repo, "show", f"HEAD:{spec}/walk-progress.md")
        self.assertIn("feat/orders-cicd: running, T2 done, next T3", committed_wp)
        self.assertNotIn("feat/orders-dev-switch", committed_wp)
        committed_verify = git(self.repo, "show", f"HEAD:{spec}/verify.md")
        self.assertIn("| T2 | Add the build pipeline | Implemented, verified, tick pending |", committed_verify)
        self.assertIn("| T3 | Add the test stage | Not implemented | not run |", committed_verify)
        # The unrelated edits are still in the tree, not staged and not lost.
        self.assertIn("feat/orders-dev-switch", (self.root / "walk-progress.md").read_text(encoding="utf-8"))
        self.assertIn("Claimed done, unverified", verify.read_text(encoding="utf-8"))
        staged = git(self.repo, "diff", "--cached", "--name-only").split()
        self.assertEqual(staged, [f"{spec}/claims.md"])
        unstaged = sorted(git(self.repo, "diff", "--name-only").split())
        self.assertEqual(unstaged, [f"{spec}/verify.md", f"{spec}/walk-progress.md"])

    def test_clean_tree_commits_everything_record_wrote(self):
        out = br.record(self.root, BRANCH, "T2", self.code_commit("T2"), "green", self.repo)
        self.assertTrue(out["committed"], out)
        self.assertEqual(git(self.repo, "status", "--porcelain").strip(), "")


class RecordKeepsStoppedBeforeMerge(RecordBase):
    def stopped(self, state: str, commit: bool = True) -> None:
        br.walk_mod().set_branch_run(self.root, BRANCH, state, "2026-12-04T10:00:00+00:00")
        if commit:
            brt.git(self.repo, "add", "-A")
            brt.git(self.repo, "commit", "-m", "Stopped before merge")

    def status(self) -> str:
        return br.current_status(self.root, BRANCH)["state"]

    def test_late_built_row_keeps_the_line_and_leaves_nothing_dirty(self):
        self.stopped("stopped before merge, PR open")
        out = br.record(self.root, BRANCH, "T2", self.code_commit("T2"), "green", self.repo)
        self.assertTrue(out["ok"] and out["committed"], out)
        self.assertEqual(self.status(), "stopped before merge, PR open")
        self.assertIn("stopped before merge, PR open", out["status_line"])
        self.assertNotIn("running", (self.root / "walk-progress.md").read_text(encoding="utf-8"))
        self.assertIn("- Built: T2", self.progress.read_text(encoding="utf-8"))
        self.assertEqual(git(self.repo, "status", "--porcelain").strip(), "")

    def test_an_uncommitted_held_line_is_committed_with_the_progress_update(self):
        self.stopped("stopped before merge, PR open", commit=False)
        out = br.record(self.root, BRANCH, "T2", self.code_commit("T2"), "green", self.repo)
        self.assertTrue(out["committed"], out)
        rel = (self.root / "walk-progress.md").relative_to(self.repo).as_posix()
        self.assertIn("feat/orders-cicd: stopped before merge, PR open", git(self.repo, "show", f"HEAD:{rel}"))
        self.assertIn(rel, out["files"])
        self.assertEqual(git(self.repo, "status", "--porcelain").strip(), "")

    def test_the_records_pr_field_holds_a_plain_stopped_line(self):
        text = self.progress.read_text(encoding="utf-8").replace("Owner: self", "Owner: self\nPR: 87", 1)
        self.assertIn("PR: 87", text)
        self.progress.write_text(text, encoding="utf-8")
        self.stopped("stopped before merge")
        br.record(self.root, BRANCH, "T2", self.code_commit("T2"), "green", self.repo)
        self.assertEqual(self.status(), "stopped before merge")

    def test_a_run_with_no_pull_request_still_moves_on(self):
        self.stopped("running, next T2")
        br.record(self.root, BRANCH, "T2", self.code_commit("T2"), "green", self.repo)
        self.assertEqual(self.status(), "running, T2 done, next T3")

    def test_run_state_holds_only_merged_and_stopped_with_a_pr(self):
        self.assertEqual(br.run_state("T3", "T2", "stopped before merge, PR open"), "stopped before merge, PR open")
        self.assertEqual(br.run_state("T3", "T2", "merged"), "merged")
        self.assertEqual(br.run_state("T3", "T2", "stopped before merge", pr=87), "stopped before merge")
        self.assertEqual(br.run_state("T3", "T2", "stopped before merge"), "running, T2 done, next T3")
        self.assertEqual(br.run_state(None, "T2"), "stopped before merge")


SPEC_DIR = "docs/specs/orders-api"
OWN = [f"{SPEC_DIR}/build-progress/feat--orders-cicd.md", f"{SPEC_DIR}/claims.md", f"{SPEC_DIR}/walk-progress.md"]


def spans(paths: list[str]) -> str:
    return ", ".join(f"`{p}`" for p in paths)


class EndingFromGitAfterLastWrite(unittest.TestCase):
    """Item 3: Written and Uncommitted are read from git when the ending is composed."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.repo = clone(self.base, "contoso-specs")
        self.root = brt.write_slice(self.repo)
        brt.git(self.repo, "checkout", "-b", BRANCH)
        brt.git(self.repo, "add", "-A")
        brt.git(self.repo, "commit", "-m", "Start")
        brt.git(self.repo, "push", "-u", "origin", BRANCH)
        br.start(self.root, BRANCH, "person A", yes=True)
        brt.git(self.repo, "add", "-A")
        brt.git(self.repo, "commit", "-m", "Claim the branch")

    def ending(self) -> str:
        code, out = brt.cli("ending", "--root", str(self.root), "--branch", BRANCH)
        self.assertEqual(code, 0, out)
        return out["ending"]

    def tail(self, text: str) -> str:
        return text[text.index("Written:"):]

    def test_not_pushed_then_pushed(self):
        self.assertEqual(self.tail(self.ending()),
                         f"Written:\n- contoso-specs: {spans(OWN)} in a local commit on {BRANCH} (not pushed, only you).\n"
                         f"Not pushed: the commit on {BRANCH} exists only on this machine until you run `git push`.")
        brt.git(self.repo, "push")
        self.assertEqual(self.tail(self.ending()),
                         f"Written:\n- contoso-specs: {spans(OWN)} on origin/{BRANCH} (pushed, the team sees it).")

    def test_a_write_after_the_first_draft_is_in_the_recomputed_lines(self):
        brt.git(self.repo, "push")
        (self.root / "verify.md").write_text("# Verify\n", encoding="utf-8")
        draft = self.ending()
        self.assertIn(f"Uncommitted:\n- contoso-specs: `{SPEC_DIR}/verify.md` (not committed, only you).", draft)
        self.assertNotIn("not pushed", draft)
        # The own-files commit and a push happen after that draft.
        brt.git(self.repo, "add", "-A")
        brt.git(self.repo, "commit", "-m", "Commit the walk's own files")
        local = self.ending()
        self.assertNotIn("Uncommitted:", local)
        self.assertIn(f"- contoso-specs: {spans(OWN)} on origin/{BRANCH} (pushed, the team sees it); "
                      f"`{SPEC_DIR}/verify.md` in a local commit on {BRANCH} (not pushed, only you).", local)
        brt.git(self.repo, "push")
        final = self.ending()
        self.assertEqual(self.tail(final),
                         f"Written:\n- contoso-specs: {spans(OWN + [SPEC_DIR + '/verify.md'])} on origin/{BRANCH} "
                         "(pushed, the team sees it).")
        for text in (draft, local, final):
            self.assertNotIn("Correction", text)
            self.assertEqual(br.ending_mod_run().check_ending(text), [])

    def test_a_flag_git_can_see_is_ignored_and_one_it_cannot_is_kept(self):
        code, out = brt.cli("ending", "--root", str(self.root), "--branch", BRANCH,
                            "--written", "push:feat/orders-cicd", "--written", "comment:87")
        text = out["ending"]
        self.assertIn("in a local commit on feat/orders-cicd (not pushed, only you)", text)
        self.assertNotIn("(pushed, the team sees it)", text)
        self.assertIn("- Elsewhere: a comment on pull request 87 (the team sees it).", text)


GOLDEN_STOPPED_BEFORE_MERGE = """Run next:

Merge pull request 87 into develop, after your yes:
`/crav1-build-walk orders-api feature/some-feature`

---

**feature/other-feature**
Add the export.
1 open task:
- Add the export (T20)

Run T20:
`/crav1-build-walk orders-api T20`

Built on feature/some-feature:
- Add the retry policy (T18): commit abc1234, tests green
- Write the README (T19): commit bcd2345, tests none

Before the merge:
- person A approves the merge first"""


class PullRequestFactOnce(unittest.TestCase):
    """Item 4: the ending says the pull request is open and merges next once."""

    STATE = {"slug": "orders-api", "branch": "feature/some-feature", "pr": 87, "base": "develop",
             "stop": {"kind": "merge"},
             "built": [{"task": "T18", "title": "Add the retry policy", "commit": "abc1234def", "tests": "green"},
                       {"task": "T19", "title": "Write the README", "commit": "bcd2345efa", "tests": "none"}],
             "ready_branches": [{"branch": "feature/other-feature", "tasks": ["T20 Add the export"]}],
             "notes": ["person A approves the merge first"]}

    def test_golden_stopped_before_merge(self):
        text = br.ending(dict(self.STATE))["ending"]
        self.assertEqual(text, GOLDEN_STOPPED_BEFORE_MERGE)
        self.assertEqual(text.count("87"), 1)
        self.assertNotIn("PR ", text)
        self.assertNotIn("is open", text)

    def test_merged_says_it_once(self):
        text = br.ending({**self.STATE, "pr_state": "merged"})["ending"]
        self.assertEqual(text.count("pull request 87 is merged"), 1)
        self.assertIn("Built on feature/some-feature:\n", text)


class WrittenAndUncommittedPerRepo(unittest.TestCase):
    """Item 5: one short group per repo, the repo named first."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.specs = clone(self.base, "contoso-specs")
        self.root = brt.write_slice(self.specs)
        progress = br.progress_path(self.root, BRANCH)
        progress.parent.mkdir(parents=True, exist_ok=True)
        progress.write_text("# Build progress\n\nWalk: build-walk\nBranch: feat/orders-cicd\nOwner: self\n"
                            "Cut from: main\n\n## Run\n\nRun: whole branch\nRun yes: person A, 2026-12-04\n"
                            "Next task: T3\n", encoding="utf-8")
        brt.git(self.specs, "checkout", "-b", BRANCH)
        brt.git(self.specs, "add", "-A")
        brt.git(self.specs, "commit", "-m", "Start")
        brt.git(self.specs, "push", "-u", "origin", BRANCH)
        self.start = git(self.specs, "rev-parse", "HEAD").strip()
        for name in ("spec.md", "plan.md"):
            path = self.root / name
            path.write_text(path.read_text(encoding="utf-8") + "\nRetry three times.\n", encoding="utf-8")
        brt.git(self.specs, "commit", "-am", "Write the retry count in the spec and plan")
        brt.git(self.specs, "push")
        self.code = clone(self.base, "contoso-app")
        (self.code / "README.md").write_text("# App\n", encoding="utf-8")
        brt.git(self.code, "add", "-A")
        brt.git(self.code, "commit", "-m", "Start")
        brt.git(self.code, "push", "-u", "origin", "main")
        brt.git(self.code, "checkout", "-b", BRANCH)
        notes = self.code / "docs/notes/2026-12/retry.md"
        notes.parent.mkdir(parents=True)
        notes.write_text("# Retry notes\n", encoding="utf-8")
        brt.git(self.code, "add", "-A")
        brt.git(self.code, "commit", "-m", "Note the retry choice")
        self.state = self.base / "state.json"
        self.state.write_text('{"specs_start": "%s"}' % self.start, encoding="utf-8")

    def ending(self) -> str:
        code, out = brt.cli("ending", "--root", str(self.root), "--branch", BRANCH,
                            "--code-repo", str(self.code), "--json", str(self.state))
        self.assertEqual(code, 0, out)
        return out["ending"]

    def assert_groups_apart(self, block: str) -> None:
        for line in block.splitlines()[1:]:
            self.assertFalse("contoso-app" in line and "contoso-specs" in line, line)
            self.assertFalse("docs/specs/" in line and "docs/notes/" in line, line)

    def test_golden_written_two_repos(self):
        text = self.ending()
        tail = text[text.index("Written:"):]
        self.assertEqual(tail, (
            "Written:\n"
            f"- contoso-specs: `{SPEC_DIR}/plan.md`, `{SPEC_DIR}/spec.md` on origin/{BRANCH} (pushed, the team sees it).\n"
            f"- contoso-app: `docs/notes/2026-12/retry.md` in a local commit on {BRANCH} (not pushed, only you).\n"
            f"Not pushed: the commit on {BRANCH} in contoso-app exists only on this machine until you run `git push`."))
        self.assert_groups_apart(tail.split("\nNot pushed:")[0])

    def test_golden_uncommitted_two_repos(self):
        (self.root / "verify.md").write_text("# Verify\n", encoding="utf-8")
        (self.code / "docs/notes/2026-12/todo.md").write_text("# To do\n", encoding="utf-8")
        text = self.ending()
        block = text[text.index("Uncommitted:"):]
        self.assertEqual(block, (
            "Uncommitted:\n"
            f"- contoso-specs: `{SPEC_DIR}/verify.md` (not committed, only you).\n"
            "- contoso-app: `docs/notes/2026-12/todo.md` (not committed, only you)."))
        self.assert_groups_apart(block)
        self.assertEqual(br.ending_mod_run().check_ending(text), [])

    def test_one_repo_is_still_named_first(self):
        code, out = brt.cli("ending", "--root", str(self.root), "--branch", BRANCH, "--json", str(self.state))
        tail = out["ending"][out["ending"].index("Written:"):]
        self.assertTrue(tail.startswith("Written:\n- contoso-specs: "), tail)
        self.assertNotIn("(specs repo", tail)
        self.assertNotIn("Not pushed:", tail)


if __name__ == "__main__":
    unittest.main()
