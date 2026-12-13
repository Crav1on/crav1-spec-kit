"""1.217.0: a merge deletes the source branch, except a stacked base.

Synthetic fixtures only (contoso, feature/some-feature, person A). No host is
called: the open pull requests come from JSON files, and the git repos are
temporary.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
PR_COMMON = SK / "crav1-open-pr/scripts/pr_common.py"
MERGE_PR_SHIM = SK / "crav1-merge-pr/scripts/pr_common.py"
CLAIMS = SK / "crav1-build-walk/scripts/claims.py"
MSS = SK / "crav1-add-to-spec/scripts/merged_since_sync.py"
GIT = ["git", "-c", "user.name=person A", "-c", "user.email=a@example.com"]
SOURCE = "feature/some-feature"


def js(script: Path, *args: str) -> dict:
    proc = subprocess.run([sys.executable, "-X", "utf8", str(script), *args],
                          capture_output=True, text=True, encoding="utf-8", check=False)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(proc.stderr + proc.stdout) from exc


def read(rel: str) -> str:
    return (SK / rel).read_text(encoding="utf-8")


def g(repo: Path, *args: str) -> str:
    return subprocess.run(GIT + ["-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def commit(repo: Path, name: str) -> str:
    (repo / f"{name.replace('/', '-')}.py").write_text(name + "\n", encoding="utf-8")
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", name)
    return g(repo, "rev-parse", "--short=7", "HEAD")


def open_prs(rows: list[dict]) -> str:
    path = Path(tempfile.mkdtemp()) / "open-prs.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return str(path)


def check(*args: str, rows: list[dict] | None = None, script: Path = PR_COMMON) -> dict:
    extra = ["--from-json", open_prs(rows)] if rows is not None else []
    return js(script, "branch-check", "--source", SOURCE, "--pr", "11", *args, *extra)


GITHUB_STACKED = [
    {"number": 12, "url": "https://github.com/contoso/app/pull/12",
     "headRefName": "feature/next-step", "baseRefName": SOURCE},
]
GITHUB_OTHER = [
    {"number": 13, "url": "https://github.com/contoso/app/pull/13",
     "headRefName": "feature/other", "baseRefName": "develop"},
]
AZURE_STACKED = {"value": [
    {"pullRequestId": 21, "status": "active", "sourceRefName": "refs/heads/feature/next-step",
     "targetRefName": f"refs/heads/{SOURCE}"},
]}


class BranchCheckDeletes(unittest.TestCase):
    """The delete case: no open pull request uses the source branch as its base."""

    def test_github_delete(self):
        out = check("--host", "github", rows=GITHUB_OTHER)
        self.assertEqual((out["action"], out["reason"]), ("delete", "none"))
        self.assertEqual(out["flag"], "--delete-branch")
        self.assertEqual(out["show"], f"Branch: delete {SOURCE} after the merge.")
        self.assertEqual(out["ending"], f"Branch: deleted {SOURCE} after the merge.")
        self.assertIn(f"git push origin --delete {SOURCE}", out["ending_if_still_there"])

    def test_azure_delete_sets_the_complete_flag(self):
        out = check("--host", "azure", rows=[])
        self.assertEqual(out["action"], "delete")
        self.assertEqual(out["flag"], "--delete-source-branch true")

    def test_closed_stacked_pr_does_not_keep(self):
        rows = [dict(GITHUB_STACKED[0], state="CLOSED")]
        self.assertEqual(check("--host", "github", rows=rows)["action"], "delete")

    def test_merge_pr_shim_runs_the_same_check(self):
        out = check("--host", "github", rows=[], script=MERGE_PR_SHIM)
        self.assertEqual(out["flag"], "--delete-branch")


class BranchCheckKeepsStackedBase(unittest.TestCase):
    """The stacked-base keep: another open pull request uses the source branch as its base."""

    def test_github_stacked_base_is_kept(self):
        out = check("--host", "github", rows=GITHUB_STACKED + GITHUB_OTHER)
        self.assertEqual((out["action"], out["reason"]), ("keep", "stacked-base"))
        self.assertEqual(out["flag"], "")
        self.assertEqual([s["number"] for s in out["stacked"]], [12])
        self.assertEqual(out["show"], f"Branch: keep {SOURCE}, because PR 12 (feature/next-step) "
                                      "is still open and uses it as its base.")
        self.assertEqual(out["ending"], f"Branch: kept {SOURCE}, because PR 12 (feature/next-step) is still open "
                                        "and uses it as its base. Delete it after that pull request merges or moves "
                                        "to another base.")
        self.assertNotIn("ending_if_still_there", out)

    def test_azure_stacked_base_passes_false(self):
        out = check("--host", "azure", rows=AZURE_STACKED)
        self.assertEqual((out["action"], out["reason"]), ("keep", "stacked-base"))
        self.assertEqual(out["flag"], "--delete-source-branch false")
        self.assertIn("PR 21 (feature/next-step)", out["ending"])

    def test_two_stacked_prs_are_both_named(self):
        rows = GITHUB_STACKED + [{"number": 14, "headRefName": "feature/third-step", "baseRefName": SOURCE}]
        out = check("--host", "github", rows=rows)
        self.assertIn("PR 12 (feature/next-step) and PR 14 (feature/third-step) are still open "
                      "and use it as their base", out["ending"])
        self.assertIn("after those pull requests merge or move to another base", out["ending"])


class BranchCheckKeepsOthers(unittest.TestCase):
    def test_base_branches_are_kept(self):
        for name in ("develop", "main", "master", "release/2026-12"):
            out = js(PR_COMMON, "branch-check", "--source", name, "--host", "github", "--from-json", open_prs([]))
            self.assertEqual((out["action"], out["reason"]), ("keep", "base-branch"), name)
            self.assertIn("it is a base branch, not a work branch", out["ending"])

    def test_protect_and_keep_branch(self):
        out = check("--host", "github", "--protect", SOURCE, rows=[])
        self.assertEqual(out["reason"], "base-branch")
        out = check("--host", "azure", "--keep", rows=[])
        self.assertEqual((out["reason"], out["flag"]), ("asked", "--delete-source-branch false"))
        self.assertIn("you asked to keep it", out["ending"])

    def test_unreadable_list_keeps(self):
        sys.path.insert(0, str(PR_COMMON.parent))
        try:
            import pr_common  # noqa: PLC0415
        finally:
            sys.path.pop(0)
        out = pr_common.plan_source_branch(SOURCE, "github", None, 11, why="gh is not signed in")
        self.assertEqual((out["action"], out["reason"]), ("keep", "not-checked"))
        self.assertIn("could not be read", out["ending"])
        self.assertIn("gh is not signed in", out["ending"])

    def test_script_deletes_nothing_itself(self):
        src = PR_COMMON.read_text(encoding="utf-8")
        for banned in ('"push"', '"--delete"', '"branch", "-d"', '"branch", "-D"', "pr merge"):
            self.assertNotIn(banned, src)


class DeletedBranchStillCounts(unittest.TestCase):
    """After the merge deleted the branch, claims prune and merged-since-sync find it through the merge commit."""

    def setUp(self):
        top = Path(tempfile.mkdtemp())
        self.origin = top / "origin"
        self.origin.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "develop", str(self.origin)], check=True)
        commit(self.origin, "base")
        self.work = top / "app"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.work)], check=True)
        g(self.origin, "checkout", "-q", "-b", SOURCE)
        self.first = commit(self.origin, "step1")
        commit(self.origin, "step2")
        g(self.work, "fetch", "-q", "origin")
        g(self.origin, "checkout", "-q", "develop")
        g(self.origin, "merge", "-q", "--no-ff", SOURCE, "-m", f"Merge pull request #11 from contoso/{SOURCE}")
        self.merge = g(self.origin, "rev-parse", "HEAD")
        g(self.origin, "branch", "-q", "-D", SOURCE)  # the host deleted the source branch
        self.root = top / "docs" / "specs" / "some-feature"
        self.root.mkdir(parents=True)
        (self.root / "tasks.md").write_text("# Tasks\n\n- [ ] T5 Step (after: )\n", encoding="utf-8")
        (self.root / "claims.md").write_text(
            f"# Claims\n\nIn progress: {SOURCE}, T5, person A, since 2026-11-30T09:00:00+01:00\n", encoding="utf-8")
        (self.root / "spec.md").write_text(
            f"# Some feature\nSynced at: app {SOURCE}@{self.first}, 2026-11-30\n\n## Problem\n", encoding="utf-8")

    def test_prune_without_the_merge_keeps_the_claim(self):
        out = js(CLAIMS, "prune", "--root", str(self.root), "--code-repo", str(self.work), "--base", "develop",
                 "--dry-run")
        self.assertIsNone(out["line"], out)

    def test_prune_with_the_merge_clears_the_claim(self):
        out = js(CLAIMS, "prune", "--root", str(self.root), "--code-repo", str(self.work), "--base", "develop",
                 "--merged", f"{SOURCE}={self.merge}")
        self.assertEqual(out["line"], "Cleared 1 finished claim: T5 (PR 11).")
        claims = self.root / "claims.md"  # the last claim gone removes the file
        self.assertFalse(claims.is_file() and "T5" in claims.read_text(encoding="utf-8"))

    def test_merged_since_sync_finds_the_deleted_branch(self):
        spec = str(self.root / "spec.md")
        before = js(MSS, "check", "--spec", spec, "--code-repo", str(self.work), "--base", "develop")
        self.assertNotEqual(before["offer"], "take-in")
        out = js(MSS, "check", "--spec", spec, "--code-repo", str(self.work), "--base", "develop",
                 "--merged", f"{SOURCE}={self.merge}")
        self.assertEqual(out["offer"], "take-in", out)
        self.assertIn(f"PR 11 merged at {self.merge[:7]}", out["question"])


class MergeSkillText(unittest.TestCase):
    def test_github_merge_deletes_the_branch(self):
        skill = read("crav1-merge-pr/SKILL.md")
        self.assertIn("gh pr merge <n-or-url> --merge --delete-branch", skill)
        self.assertIn("When the branch check says `keep`, leave out `--delete-branch`.", skill)
        self.assertIn("Read `references/source-branch.md` before the merge command, every run.", skill)
        self.assertIn("Never delete a branch another open pull request uses as its base.", skill)
        self.assertIn("`keep-branch`", skill)
        self.assertIn("Branch: <the branch check's show line>", skill)
        self.assertNotIn("No branch delete unless the user asked", skill)
        self.assertNotIn("Do not pass `--squash`, `--rebase`, `--admin`, `--auto`, or `--delete-branch`.", skill)
        source = read("crav1-merge-pr/references/source-branch.md")
        self.assertIn("scripts/pr_common.py branch-check --source <source> --pr <n>", source)
        self.assertIn("`feature/some-feature` is the base of another open pull request in the contoso repo", source)
        self.assertIn("Never delete that branch.", source)
        self.assertIn("Not knowing is a keep, never a delete.", source)
        self.assertIn("merge develop into the branch", source)
        github = read("crav1-merge-pr/references/github.md")
        self.assertIn("gh pr list --base <source> --state open", github)
        self.assertIn("read `gh pr view <n-or-url> --json state,mergeCommit` before you call it a failed merge",
                      github)

    def test_azure_complete_carries_the_flag(self):
        az = read("crav1-merge-pr/references/azure-devops.md")
        self.assertIn("az repos pr update --org <org-url> --id <n> --status completed --squash false "
                      "--delete-source-branch true --detect false --output json", az)
        self.assertIn("`--delete-source-branch false`", az)
        self.assertIn("az repos pr list --target-branch refs/heads/<source> --status active", az)
        self.assertNotIn("`--bypass-policy-reason`, `--delete-source-branch`", az)
        fallback = read("crav1-merge-pr/references/fallback.md")
        self.assertIn('"deleteSourceBranch": true', fallback)
        self.assertIn("gh pr merge <n> --merge --delete-branch", fallback)
        self.assertNotIn("unless the user asked in this turn", fallback)

    def test_after_merge_ending_names_the_branch(self):
        after = read("crav1-merge-pr/references/after-merge.md")
        self.assertIn("Branch: deleted feature/some-feature after the merge.", after)
        self.assertIn("Branch: kept feature/some-feature, because PR 12 (feature/next-step) is still open", after)
        self.assertIn("git ls-remote --heads <remote> <source>", after)
        self.assertIn("--merged <source>=<merge commit>", after)
        self.assertIn("merge develop into the branch", after)
        self.assertNotIn("No `--delete-branch`", after)
        self.assertNotIn("git rebase", after)

    def test_walk_card_says_delete(self):
        common = read("crav1-build-walk/references/yes-cards.md")  # 1.222.0: moved from common.md
        self.assertIn("merge PR 71 now with a merge commit and delete its branch", common)
        self.assertIn("is still open and uses it as its base", common)
        self.assertIn("deletes the work branch, except a branch another open pull request uses as its base",
                      read("crav1-build-walk/references/steps.md"))

    def test_other_pr_skills_still_do_not_merge(self):
        self.assertIn("No merge (`gh pr merge`", read("crav1-open-pr/SKILL.md"))
        self.assertIn("Does not merge.", read("crav1-review-pr/SKILL.md"))


class Release(unittest.TestCase):
    def test_version_stamped(self):
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 217, 0))
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("\n## 1.217.0 (2026-12-01)\n", changelog)
        section = changelog.split("\n## 1.217.0 (2026-12-01)\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("test_kit_1217.py", section)
        self.assertIn("--delete-source-branch", section)
        self.assertNotIn("rebase develop", section)


if __name__ == "__main__":
    unittest.main()
