"""1.222.0 (run 1): a walk record's pull request from its own fields only,
merged state from git, one-yes ticks during verify, the kit's own writes do
not reopen the plan review, ending facts from git and the records, one
ordered Run next, and a ready check that never hangs on the host.

Synthetic fixtures only (contoso, feature/some-feature, partner A, person A).
No host is called: CRAV1_NO_HOST_LOOKUP is set, and git repos are temporary.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
TASK_STATE = SK / "crav1-tasks-ready-to-build/scripts/task_state.py"
BUILD_MAP = SK / "crav1-tasks-ready-to-build/scripts/build_map.py"
WALK = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
BUILD_WALK = SK / "crav1-build-walk/scripts/build_walk.py"
BRANCH_RUN = SK / "crav1-build-walk/scripts/branch_run.py"
PR_COMMON = SK / "crav1-open-pr/scripts/pr_common.py"
VERIFY_ROWS = SK / "crav1-verify-build-against-spec/scripts/verify_rows.py"
TICK_ONLY = SK / "crav1-build-tasks/scripts/tick_only.py"
KIT_LINT = ROOT / "scripts/kit-lint.py"

IDENTITY = {"GIT_AUTHOR_NAME": "person A", "GIT_AUTHOR_EMAIL": "a@example.com",
            "GIT_COMMITTER_NAME": "person A", "GIT_COMMITTER_EMAIL": "a@example.com"}
GIT = ["git", "-c", "init.defaultBranch=main"]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(script: Path, *args: str, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    full = dict(os.environ, CRAV1_NO_HOST_LOOKUP="1", **IDENTITY)
    full.update(env or {})
    return subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          encoding="utf-8", check=False, cwd=cwd, env=full)


def js(script: Path, *args: str, cwd: Path | None = None, env: dict | None = None) -> dict:
    proc = run(script, *args, cwd=cwd, env=env)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"exit {proc.returncode}\n{proc.stderr}\n{proc.stdout}") from exc


def g(repo: Path, *args: str) -> str:
    env = dict(os.environ, **IDENTITY)
    return subprocess.run(GIT + ["-C", str(repo), *args], capture_output=True, text=True, check=True,
                          env=env).stdout.strip()


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="kit1222-"))


SPEC = "# Orders API\n\n## Acceptance\n- Orders retry.\n"

TITLE_TASKS = """# Tasks
- [x] T1 Set up the test stage, carries PR 87's merge (branch: feature/some-feature)
- [ ] T2 Add the retry policy (after: T1) (branch: feature/other-feature)
- [ ] T3 Write the README (after: T1) (branch: feature/other-feature)
"""

TITLE_RECORD = """# Build progress

Branch: feature/some-feature
Owner: self
Tasks: T1 Set up the test stage, carries PR 87's merge

- Step: build T1
  Done: 2026-12-01
  Result: done
"""


def slice_repo(tasks: str, records: dict | None = None, spec: str = SPEC) -> tuple[Path, Path]:
    repo = tmpdir()
    g(repo, "init", "-q")
    root = repo / "docs/specs/orders-api"
    write(root / "spec.md", spec)
    write(root / "plan.md", "# Plan\n")
    write(root / "tasks.md", tasks)
    for name, text in (records or {}).items():
        write(root / "build-progress" / name, text)
    g(repo, "add", "-A")
    g(repo, "commit", "-qm", "init")
    return repo, root


def readiness(root: Path, *extra: str) -> dict:
    return js(WALK, "readiness", "--root", str(root), "--skip-sync", "--user", "person A", "--full", *extra)


# ---------- A. a walk record's pull request from its own PR field ----------

class RecordPullRequest(unittest.TestCase):
    def setUp(self):
        self.ts = load(TASK_STATE, "ts_1222_a")

    def test_title_is_not_the_records_pull_request(self):
        self.assertIsNone(self.ts.pr_of(TITLE_RECORD))

    def test_open_pr_result_wins_over_a_title(self):
        text = ("# Build progress\n\nBranch: feature/some-feature\nTasks: T4 Follow up on PR 12\n\n"
                "- Step: build T4\n  Result: done\n\n- Step: open-pr\n  Result: done (PR 87)\n\n"
                "- Step: wait-merge\n  Result: take in develop after PR 12; waits\n")
        self.assertEqual(self.ts.pr_of(text), 87)

    def test_pr_line_and_merge_steps(self):
        self.assertEqual(self.ts.pr_of("Branch: x\nPR: 41\nTasks: T1 PR 9\n"), 41)
        self.assertEqual(self.ts.pr_of("Branch: x\n\n- Step: merge-pr\n  Result: merged (PR 52)\n"), 52)
        self.assertIsNone(self.ts.pr_of("Branch: x\n\n- Step: build T1\n  Result: done, see PR 9\n"))

    def test_progress_state_has_no_pr_and_holds_nothing(self):
        _repo, root = slice_repo(TITLE_TASKS, {"feature--some-feature.md": TITLE_RECORD})
        bm = load(BUILD_MAP, "bm_1222_a")
        walk = bm.progress_state(root)["feature/some-feature"]
        self.assertIsNone(walk["pr"])
        tasks = bm.parse_tasks((root / "tasks.md").read_text(encoding="utf-8"))
        self.assertEqual(bm.dependency_open_prs(tasks, bm.progress_state(root)), {})

    def test_ready_check_and_next_task_agree(self):
        _repo, root = slice_repo(TITLE_TASKS, {"feature--some-feature.md": TITLE_RECORD})
        out = readiness(root)
        self.assertEqual(out["counts"]["ready"], 2, out["counts"])
        self.assertNotIn("PR 87", json.dumps(out.get("held") or []))
        self.assertEqual(out["disagree"], [])
        rows = {row["task"]: row for row in out.get("rows") or [] if isinstance(row, dict) and row.get("task")}
        for task in ("T2", "T3"):
            phase = js(BUILD_WALK, "next", "--root", str(root), "--task", task, "--user", "person A")["phase"]
            self.assertEqual(phase, "build")
            if rows:
                self.assertEqual(rows[task]["bucket"], "ready")

    def test_a_real_open_pull_request_holds_both_the_same_way(self):
        record = TITLE_RECORD + "\n- Step: open-pr\n  Done: 2026-12-01\n  Result: done (PR 87)\n"
        _repo, root = slice_repo(TITLE_TASKS, {"feature--some-feature.md": record})
        out = readiness(root)
        self.assertEqual(out["counts"]["ready"], 0, out["counts"])
        for task in ("T2", "T3"):
            got = js(BUILD_WALK, "next", "--root", str(root), "--task", task, "--user", "person A")
            self.assertEqual(got["phase"], "cannot-start", got.get("lead"))
            self.assertEqual(got["walk_start"]["record"], "build-progress/feature--some-feature.md")
        self.assertEqual(out["disagree"], [])

    def test_disagreement_names_the_record(self):
        wp = load(WALK, "wp_1222_a")
        _repo, root = slice_repo(TITLE_TASKS, {"feature--some-feature.md":
                                               TITLE_RECORD + "\n- Step: open-pr\n  Result: done (PR 87)\n"})
        lines = wp.disagree_lines(root, [{"task": "T2", "walk_start": "build", "bucket": "waiting", "pr": 87}])
        self.assertEqual(len(lines), 1)
        self.assertIn("build-progress/feature--some-feature.md", lines[0])
        self.assertNotIn("ways around", lines[0])

    def test_unmarked_match_line_merged_in_git_is_not_held(self):
        spec = SPEC + "\n## Match\n\n- Branch: feature/some-feature (PR 87)\n"
        tasks = TITLE_TASKS.replace("carries PR 87's merge", "test stage").replace(
            "(branch: feature/some-feature)", "(PR 87) (branch: feature/some-feature)")
        record = TITLE_RECORD + "\n- Step: open-pr\n  Result: done (PR 87)\n"
        repo, root = slice_repo(tasks, {"feature--some-feature.md": record}, spec=spec)
        g(repo, "checkout", "-q", "-b", "develop")
        g(repo, "checkout", "-q", "-b", "feature/some-feature")
        write(repo / "src/stage.txt", "stage\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "test stage")
        g(repo, "checkout", "-q", "develop")
        g(repo, "merge", "--no-ff", "-q", "-m", "Merge pull request #87 from contoso/feature/some-feature",
          "feature/some-feature")
        out = readiness(root)
        self.assertEqual(out["counts"]["ready"], 2, out["counts"])
        self.assertEqual([item["pr"] for item in out["match_updates"]], [87])
        card = out["match_updates"][0]["card"]
        self.assertGreaterEqual(len(card["options"]), 2)
        self.assertIn("(Recommended)", card["options"][0])
        self.assertEqual(js(BUILD_WALK, "next", "--root", str(root), "--task", "T2",
                            "--user", "person A")["phase"], "build")
        # The card's write, after the yes: the Match line says merged.
        done = js(PR_COMMON, "match-line", "--spec", str(root / "spec.md"), "--head", "feature/some-feature",
                  "--pr", "87", "--merged", "--yes")
        self.assertTrue(done["written"], done)
        self.assertIn("- Branch: feature/some-feature (PR 87, merged)", (root / "spec.md").read_text())
        self.assertEqual(readiness(root)["match_updates"], [])

    def test_a_pr_number_in_another_repo_is_not_merged(self):
        spec = SPEC + "\n## Match\n\n- Branch: feature/some-feature (PR 87)\n"
        repo, root = slice_repo(TITLE_TASKS.replace("carries PR 87's merge", "test stage"), spec=spec)
        g(repo, "checkout", "-q", "-b", "develop")
        g(repo, "commit", "-q", "--allow-empty", "-m", "Merge pull request #87 from contoso/feature/unrelated")
        wp = load(WALK, "wp_1222_a2")
        self.assertEqual(wp.git_merged_prs(root), [])


class PrRegexLint(unittest.TestCase):
    def test_lint_flags_a_whole_text_pr_regex(self):
        lint = load(KIT_LINT, "lint_1222_a")
        hit = 'PRS = re.compile(r"\\b(?:PR|pull request)\\s+#?(\\d+)", re.I)\n'
        self.assertEqual(lint.whole_text_pr_hits(hit), [1])
        self.assertEqual(lint.whole_text_pr_hits('pr = task_state.pr_of(text)\n'), [])
        self.assertEqual(lint.pr_regex_problems(str(ROOT)), [])


if __name__ == "__main__":
    unittest.main()
