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


# ---------- B. one yes ticks everything ----------

VERIFY_MD = """# Verify

Date: 2026-12-03

## TL;DR

| | Count | Ids |
| --- | --- | --- |
| Implemented, verified | 0 | |
| Implemented, verified, tick pending | 1 | T1 |
| Implemented, verify failed | 0 | |
| Not implemented | 1 | T2 |
| Claimed done, unverified | 0 | |
| Acceptance with no task | 0 | |

T1 passed; only the tick is left before T2 can start.

## Tasks — overview (dependency order)

| T# | Title | Status | Verify |
| --- | --- | --- | --- |
| T1 | Add the retry policy | Implemented, verified, tick pending | pass at abc1234 on feature/some-feature, PR 87 merged; tick pending |
| T2 | Write the README | Not implemented | |

## Gaps

- G1: T1 is not ticked in tasks.md (tick pending).
"""

MERGED_RECORD = """# Build progress

Branch: feature/some-feature
Owner: self
Tasks: T1 Add the retry policy

- Step: build T1
  Done: 2026-12-01
  Result: done

- Step: open-pr
  Done: 2026-12-01
  Result: done (PR 87)

- Step: merge-pr
  Done: 2026-12-02
  Result: merged (PR 87)
"""

TICK_TASKS = """# Tasks
- [ ] T1 Add the retry policy (branch: feature/some-feature)
- [ ] T2 Write the README (after: T1) (branch: feature/other-feature)
"""


def tick_fixture() -> tuple[Path, Path]:
    repo, root = slice_repo(TICK_TASKS, {"feature--some-feature.md": MERGED_RECORD})
    write(root / "verify.md", VERIFY_MD)
    g(repo, "add", "-A")
    g(repo, "commit", "-qm", "verify")
    return repo, root


class OneYesTick(unittest.TestCase):
    def test_tick_writes_row_counts_prose_gap_and_walk_record(self):
        _repo, root = tick_fixture()
        preview = js(VERIFY_ROWS, "tick", "--file", str(root / "verify.md"), "--task", "T1", "--merged", "yes")
        self.assertTrue(preview["offer"])
        option = preview["card"]["options"][0]
        for name in ("tasks.md", "verify.md", "build-progress/feature--some-feature.md"):
            self.assertIn(name, option)
        self.assertEqual(len(preview["card"]["options"]), 2)
        done = js(VERIFY_ROWS, "tick", "--file", str(root / "verify.md"), "--task", "T1", "--merged", "yes", "--yes")
        self.assertTrue(done["walk_recorded"], done)
        verify = (root / "verify.md").read_text(encoding="utf-8")
        self.assertIn("| T1 | Add the retry policy | Implemented, verified |", verify)
        self.assertRegex(verify, r"\| Implemented, verified, tick pending \| 0 \|")
        self.assertRegex(verify, r"\| Implemented, verified \| 1 \| T1 \|")
        for line in verify.splitlines():
            if "T1" in line:
                self.assertNotIn("only the tick is left", line)
        self.assertIn("closed: T1 ticked", verify)
        self.assertIn("- [x] T1", (root / "tasks.md").read_text(encoding="utf-8"))
        record = (root / "build-progress/feature--some-feature.md").read_text(encoding="utf-8")
        self.assertIn("- Step: tick T1", record)
        before = {name: (root / name).read_text(encoding="utf-8")
                  for name in ("tasks.md", "verify.md", "build-progress/feature--some-feature.md")}
        again = js(VERIFY_ROWS, "tick", "--file", str(root / "verify.md"), "--task", "T1", "--merged", "yes", "--yes")
        self.assertFalse(again.get("wrote"))
        for name, text in before.items():
            self.assertEqual((root / name).read_text(encoding="utf-8"), text, name)

    def test_verify_ending_has_no_tick_entry(self):
        _repo, root = tick_fixture()
        js(VERIFY_ROWS, "tick", "--file", str(root / "verify.md"), "--task", "T1", "--merged", "yes", "--yes")
        state = write(root.parent.parent.parent / "state.json", json.dumps({
            "root": str(root),
            "steps": [{"reason": "T1's tick is not recorded in the walk yet.", "label": "Record the tick:",
                       "command": "/crav1-build-walk orders-api feature/some-feature"}],
        }))
        text = run(SK / "crav1-tasks-ready-to-build/scripts/walk_ending.py", "--verify", str(state)).stdout
        self.assertNotIn("Record the tick", text)
        self.assertNotIn("build-walk orders-api feature/some-feature", text)

    def test_guided_tick_then_next_never_offers_it_again(self):
        tasks = ("# Tasks\n- [ ] T1 Store the orders key in the vault (manual) (branch: feature/some-feature)\n"
                 "- [ ] T2 Add the retry policy (after: T1) (branch: feature/some-feature)\n")
        repo, root = slice_repo(tasks)
        out = js(SK / "crav1-build-walk/scripts/manual_step.py", "done", "--root", str(root), "--branch",
                 "feature/some-feature", "--task", "T1", "--checks", "pass", "--yes")
        self.assertTrue(out["committed"], out)
        record = (root / "build-progress/feature--some-feature.md").read_text(encoding="utf-8")
        for step in ("build T1", "verify T1", "commit T1", "open-pr T1", "merge-base T1", "merge-pr T1", "tick T1"):
            self.assertIn(f"- Step: {step}\n", record)
        self.assertEqual(g(repo, "status", "--porcelain"), "")
        nxt = js(BUILD_WALK, "next", "--root", str(root), "--branch", "feature/some-feature", "--user", "person A")
        self.assertNotIn("T1", " ".join(str(task.get("id") if isinstance(task, dict) else task)
                                        for task in (nxt.get("tasks") or [])))
        self.assertNotIn("build Store the orders key", json.dumps(nxt))
        self.assertEqual(g(repo, "status", "--porcelain"), "")


# ---------- C. the kit's own writes do not reopen the plan review ----------

REVIEW_STEPS = ("tighten-spec", "resolve-open-questions", "plan-from-spec", "review-and-tighten-plan",
                "tasks-ready-to-build")

GUIDED = [
    {"kind": "action", "what": "Store the key.", "why": "the app reads it at start", "where": "key vault kv-contoso-test",
     "run": "az keyvault secret set --vault-name kv-contoso-test --name ORDERS-KEY --file key.txt",
     "expected": "a JSON block with the secret id, no errors"},
    {"kind": "verify", "what": "Check the secret is there.", "why": "it proves the step worked",
     "check": "az keyvault secret show --vault-name kv-contoso-test --name ORDERS-KEY --query id -o tsv",
     "expected": "one line, the secret id", "otherwise": "SecretNotFound: do the action again"},
    {"kind": "resume", "what": "Tell the walk it is done.", "why": "the walk runs the checks",
     "run": "/crav1-build-walk orders-api feature/some-feature"},
]


class KitWritesKeepPlanReview(unittest.TestCase):
    def fixture(self):
        tasks = ("# Tasks\n- [ ] T1 Add the retry policy (branch: feature/some-feature)\n"
                 "- [ ] T2 Store the orders key in the vault (manual) (after: T1) (branch: feature/some-feature)\n"
                 "- [ ] T3 Write the README (after: T1) (branch: feature/some-feature)\n")
        repo, root = slice_repo(tasks)
        write(root / "plan.md", "# Plan\n\nReviewed: 2026-12-01, P# open: 0\n\n## Risks\n")
        write(root / "verify.md", VERIFY_MD.replace("T2 | Write the README", "T2 | Store the orders key"))
        for index, step in enumerate(REVIEW_STEPS):
            result = "ready" if step == "tasks-ready-to-build" else "done"
            js(WALK, "record", "--root", str(root), "--slice", "docs/specs/orders-api", "--step", step,
               "--result", result, "--when", f"2026-12-01T09:{index:02d}:00+00:00", "--yes")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "plan reviewed")
        return repo, root

    def statuses(self, root):
        return {row["id"]: row["status"] for row in js(WALK, "resume", "--root", str(root), "--no-playbook")["steps"]}

    def test_guided_block_and_tick_keep_the_review_closed(self):
        _repo, root = self.fixture()
        steps = write(root.parent.parent.parent / "steps.json", json.dumps(GUIDED))
        drafted = js(SK / "crav1-build-walk/scripts/manual_step.py", "draft", "--root", str(root), "--task", "T2",
                     "--steps", str(steps), "--yes")
        self.assertTrue(drafted["wrote"], drafted)
        self.assertIn("- Step action:", (root / "tasks.md").read_text(encoding="utf-8"))
        js(VERIFY_ROWS, "tick", "--file", str(root / "verify.md"), "--task", "T1", "--merged", "yes", "--yes")
        self.assertIn("- [x] T1", (root / "tasks.md").read_text(encoding="utf-8"))
        status = self.statuses(root)
        self.assertEqual(status["review-and-tighten-plan"], "keep", status)
        out = readiness(root)
        self.assertNotIn("tighten-plan", out.get("ending") or "")

    def test_a_title_edit_reopens_and_names_the_task(self):
        _repo, root = self.fixture()
        text = (root / "tasks.md").read_text(encoding="utf-8")
        write(root / "tasks.md", text.replace("Write the README", "Write the README and the changelog"))
        status = self.statuses(root)
        self.assertEqual(status["review-and-tighten-plan"], "reopen", status)
        wp = load(WALK, "wp_1222_c")
        hits = [hit for hit in wp.reopened_hits(root) if hit["step"] == "review-and-tighten-plan"]
        self.assertEqual(hits[0]["changed_tasks"], ["T3"])
        self.assertRegex(hits[0]["reason"], r"(?i)tasks\.md changed \(T3\)")
        self.assertIn("T3", readiness(root).get("ending") or "")


# ---------- D. ending facts from git and the records ----------

class EndingFactsFromGit(unittest.TestCase):
    def walk_repo(self):
        base = tmpdir()
        g(base, "init", "-q", "--bare", "origin.git")
        repo = base / "repo"
        repo.mkdir()
        g(repo, "init", "-q")
        g(repo, "remote", "add", "origin", str(base / "origin.git"))
        root = repo / "docs/specs/orders-api"
        write(root / "spec.md", SPEC)
        write(root / "plan.md", "# Plan\n")
        write(root / "tasks.md", "# Tasks\n- [ ] T1 Add the retry policy (branch: feature/some-feature)\n"
                                 "- [ ] T2 Write the README (branch: feature/some-feature)\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "init")
        g(repo, "push", "-q", "-u", "origin", "main")
        js(BUILD_WALK, "progress", "init", "--root", str(root), "--branch", "feature/some-feature",
           "--tasks", "T1,T2", "--yes")
        self.assertIn("Specs start:", (root / "build-progress/feature--some-feature.md").read_text())
        js(BUILD_WALK, "progress", "record", "--root", str(root), "--branch", "feature/some-feature",
           "--step", "build T1", "--result", "done", "--yes")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "build T1")
        return repo, root

    def written(self, root):
        return js(BUILD_WALK, "next", "--root", str(root), "--branch", "feature/some-feature",
                  "--user", "person A").get("written_line") or ""

    def test_pushed_and_not_pushed_from_git(self):
        repo, root = self.walk_repo()
        line = self.written(root)
        self.assertIn("not pushed", line)
        g(repo, "push", "-q")
        line = self.written(root)
        self.assertIn("pushed", line)
        self.assertNotIn("not pushed", line)

    def test_written_keeps_only_what_git_cannot_see(self):
        run_ending = load(SK / "crav1-tasks-ready-to-build/scripts/run_ending.py", "re_1222_d")
        _repo, root = self.walk_repo()
        since = run_ending.specs_start((root / "build-progress/feature--some-feature.md").read_text())
        got = run_ending.git_written(root, since=since, extra=["commit:main", "comment:71", "file:x.md"])
        self.assertIn("comment:71", got)
        self.assertNotIn("file:x.md", got)
        self.assertEqual([item for item in got if item.startswith("commit:")], ["commit:main"])
        # Without a start commit (an older record) a passed file entry is kept.
        self.assertIn("file:x.md", run_ending.git_written(root, extra=["file:x.md"]))

    def test_lead_names_built_and_manual_ticked_tasks(self):
        br = load(BRANCH_RUN, "br_1222_d")
        state = {"slug": "orders-api", "branch": "feature/some-feature", "stop": {"kind": "merge"}, "pr": 87,
                 "built": [{"task": "T1", "title": "Add the retry policy", "commit": "abc1234", "tests": "green"}],
                 "ticked": [{"task": "T2", "title": "Store the orders key in the vault", "ticked": True}]}
        text = br.ending(state)["ending"]
        self.assertIn("Add the retry policy (T1)", text)
        self.assertIn("Store the orders key in the vault (T2): ticked", text)
        record = ("- Step: tick T5\n  Result: done\n\n## Manual\n\n- Manual done: T7, checks passed (2026-12-04)\n")
        self.assertEqual(br.ticked_in_record(record), ["T5", "T7"])

    def test_fixture_run_ticks_built_and_manual_task_and_git_says_written(self):
        """A real record: T1 built in the run, T2 (manual) ticked by its checks. No --written flag."""
        repo, root = self.walk_repo()
        tasks = (root / "tasks.md").read_text(encoding="utf-8").replace(
            "T2 Write the README", "T2 Store the orders key in the vault (manual)")
        write(root / "tasks.md", tasks.replace("- [ ] T1", "- [x] T1"))
        path = root / "build-progress/feature--some-feature.md"
        write(path, path.read_text(encoding="utf-8").rstrip("\n")
              + "\n\n## Run\n\nRun: whole branch\nRun yes: yes\nNext task: none\n"
              "- Built: T1, commit abc1234, tests green\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "T1 built")
        done = js(SK / "crav1-build-walk/scripts/manual_step.py", "done", "--root", str(root), "--branch",
                  "feature/some-feature", "--task", "T2", "--checks", "pass", "--yes")
        self.assertTrue(done.get("committed"), done)
        out = js(BRANCH_RUN, "ending", "--root", str(root), "--branch", "feature/some-feature")
        text = out["ending"]
        self.assertIn("(T1)", text)
        self.assertIn("Store the orders key in the vault (T2): ticked", text)
        self.assertIn("not pushed", text)
        # E: the ending reminds you to push a commit that exists only here.
        self.assertIn("Not pushed: the commit on main exists only on this machine until you run `git push`.", text)
        g(repo, "push", "-q")
        text = js(BRANCH_RUN, "ending", "--root", str(root), "--branch", "feature/some-feature")["ending"]
        self.assertNotIn("not pushed", text)
        self.assertNotIn("Not pushed:", text)
        self.assertIn("pushed", text)


class TickOnlyResult(unittest.TestCase):
    def test_result_and_ticked_agree_for_every_code(self):
        tasks = ("# Tasks\n- [ ] T1 Add the retry policy (PR 87, merged) (branch: feature/some-feature)\n"
                 "- [x] T2 Write the README (branch: feature/some-feature)\n"
                 "- [ ] T3 Add the export (branch: feature/some-feature)\n")
        _repo, root = slice_repo(tasks)
        seen = {}
        for args in (["T1"], ["T1", "--yes"], ["T2"], ["T3"], ["T9"]):
            out = js(TICK_ONLY, "--root", str(root), *args)
            seen[out["code"]] = out
            self.assertIn(out["result"], ("ticked", "needs-yes", "already-ticked", "not-ready"), out)
            self.assertEqual(out["result"] == "ticked", bool(out.get("ticked")), out)
        self.assertEqual(seen["needs-yes"]["result"], "needs-yes")
        self.assertEqual(seen["ticked"]["result"], "ticked")
        self.assertEqual(seen["already-ticked"]["result"], "already-ticked")


# ---------- E. one ordered Run next ----------

RUN_ENDING = SK / "crav1-tasks-ready-to-build/scripts/run_ending.py"
WALK_ENDING = SK / "crav1-tasks-ready-to-build/scripts/walk_ending.py"


def reviewed(repo: Path, root: Path) -> None:
    write(root / "plan.md", "# Plan\n\nReviewed: 2026-12-01, P# open: 0\n\n## Risks\n")
    for index, step in enumerate(REVIEW_STEPS):
        js(WALK, "record", "--root", str(root), "--slice", "docs/specs/orders-api", "--step", step,
           "--result", "ready" if step == "tasks-ready-to-build" else "done",
           "--when", f"2026-12-01T09:{index:02d}:00+00:00", "--yes")
    g(repo, "add", "-A")
    g(repo, "commit", "-qm", "plan reviewed")


class OneOrderedRunNext(unittest.TestCase):
    def setUp(self):
        self.we = load(WALK_ENDING, "we_1222_e")
        self.re = load(RUN_ENDING, "re_1222_e")

    def test_tick_step_comes_before_tighten_plan_in_one_numbered_list(self):
        tick = {"reason": "T1 passed; recording its tick frees T2.", "label": "Record the tick in the walk:",
                "command": "/crav1-build-walk orders-api feature/some-feature"}
        out = self.we.verify_reply("orders-api", counts={}, steps=[tick],
                                   catch_up={"plan_notes": ["Tasks.md changed (T3) after the plan review"],
                                             "uncommitted": ["verify.md"]})
        self.assertEqual(out.count("Run next:"), 1)
        self.assertNotIn("---", out)
        self.assertNotIn("Catch up first", out)
        order = [out.index(text) for text in ("1. T1 passed", "2. Tasks.md changed (T3)", "3. verify.md is not committed",
                                              "4. Until you push")]
        self.assertEqual(order, sorted(order))
        self.assertEqual(self.re.check_ending(out.split("Report:")[0]), [])

    def test_catch_up_first_only_for_a_blocking_step(self):
        steps = [{"reason": "T6 failed verify.", "label": "Fix T6:", "command": "/crav1-fix-build-gaps orders-api T6"},
                 {"reason": "verify.md has a row for T44.", "label": "Remove the T44 row:", "blocks": True,
                  "command": "/crav1-tasks-ready-to-build orders-api"}]
        text = self.we.ordered_run_next(steps)
        self.assertTrue(text.startswith("Run next:\n\n1. Catch up first: verify.md has a row for T44."), text)
        self.assertEqual(text.count("Catch up first"), 1)

    def test_verify_is_never_offered_by_its_own_ending(self):
        again = {"reason": "Check the rest.", "label": "Verify:", "command": "/crav1-verify-build-against-spec orders-api"}
        self.assertNotIn("verify-build-against-spec", self.we.ordered_run_next([again]))
        changed = dict(again, changed=True)
        self.assertIn("verify-build-against-spec", self.we.ordered_run_next([changed]))

    def test_two_run_next_blocks_fail_the_guard_and_the_lint(self):
        two = ("Run next:\n\n**Catch up first**\n\nSettle the plan:\n`/crav1-tighten-plan orders-api`\n\n"
               "Run next:\n\nRecord the tick:\n`/crav1-build-walk orders-api feature/some-feature`\n")
        self.assertTrue(any("second Run next" in p for p in self.re.check_ending(two)))
        lint = load(KIT_LINT, "lint_1222_e")
        self.assertEqual(lint.two_run_next_blocks("# Example\n\n```text\n" + two + "```\n"), [3])
        self.assertEqual(lint.ending_rule_problems(str(ROOT)), [])

    def test_ways_around_and_a_merged_write_are_flagged(self):
        lint = load(KIT_LINT, "lint_1222_e2")
        menu = ("There are three ways around it:\n1. Start T2 directly.\n"
                "2. Record PR 87 as merged in the spec.\n3. Report a bug.\n")
        hits = lint.ending_workaround_hits(menu, kit=str(ROOT))
        self.assertTrue(any("ways around" in hit for hit in hits), hits)
        self.assertTrue(any("as merged outside the merge steps" in hit for hit in hits), hits)
        self.assertTrue(lint.ending_workaround_hits(
            "Mark the Match line:\n`pr_common.py match-line --pr 87 --merged --yes`\n", kit=str(ROOT)))
        self.assertEqual(lint.ending_workaround_hits("Run next:\n\nRun T2:\n`/crav1-build-walk T2`\n", kit=str(ROOT)), [])


class RunNextAfterATick(unittest.TestCase):
    def test_the_task_that_became_ready_is_named_not_verify(self):
        repo, root = tick_fixture()
        reviewed(repo, root)
        js(VERIFY_ROWS, "tick", "--file", str(root / "verify.md"), "--task", "T1", "--merged", "yes", "--yes")
        out = js(BUILD_WALK, "next", "--root", str(root), "--branch", "feature/some-feature", "--user", "person A")
        self.assertIn("T2", out["ending"])
        self.assertNotIn("verify-build-against-spec", out["ending"])

    def test_nothing_ready_and_verify_current_names_the_ready_check(self):
        _repo, root = tick_fixture()  # no plan review: nothing can start yet
        js(VERIFY_ROWS, "tick", "--file", str(root / "verify.md"), "--task", "T1", "--merged", "yes", "--yes")
        out = js(BUILD_WALK, "next", "--root", str(root), "--branch", "feature/some-feature", "--user", "person A")
        self.assertNotIn("verify-build-against-spec", out["ending"])
        self.assertIn("/crav1-tasks-ready-to-build", out["ending"])


BUILT_RECORD = """# Build progress

Branch: feature/some-feature
Owner: self

## Run

Run: whole branch
Run yes: person A, 2026-12-01T09:00:00+00:00
Next task: none
- Built: T1, commit abc1234, tests green
- Built: T2, commit def5678, tests green

- Step: build T1
  Done: 2026-12-01
  Result: done

- Step: build T2
  Done: 2026-12-01
  Result: done
"""


class NoRunNextForWorkThatDoesNotExist(unittest.TestCase):
    def fixture(self, tasks: str, record: str):
        repo, root = slice_repo(tasks, {"feature--some-feature.md": record})
        g(repo, "config", "user.name", "person A")
        reviewed(repo, root)
        wp = load(WALK, "wp_1222_e")
        wp.set_branch_run(root, "feature/some-feature", "stopped before merge", "2026-12-01T10:00:00+00:00")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "walk stopped")
        return wp, root

    def test_stopped_before_merge_is_waiting_with_its_number(self):
        tasks = ("# Tasks\n- [ ] T1 Add the retry policy (branch: feature/some-feature)\n"
                 "- [ ] T2 Write the README (branch: feature/some-feature)\n")
        record = BUILT_RECORD + "\n- Step: open-pr\n  Done: 2026-12-01\n  Result: done (PR 87)\n"
        wp, root = self.fixture(tasks, record)
        self.assertEqual(wp.resume_walk_entries(root, "orders-api", user="person A"), [])
        self.assertEqual(wp.own_walk_merge_waits(root, user="person A"),
                         ["Waiting: feature/some-feature is built and waits for PR 87 to merge."])
        ending = readiness(root).get("ending") or ""
        self.assertNotIn("Continue the build walk", ending)
        # One Waiting line with the number; the ready check's own merge wait already says it.
        self.assertTrue([line for line in ending.splitlines() if line.startswith("Waiting:") and "PR 87" in line], ending)

    def test_all_ticked_branch_is_not_listed(self):
        tasks = ("# Tasks\n- [x] T1 Add the retry policy (branch: feature/some-feature)\n"
                 "- [x] T2 Write the README (branch: feature/some-feature)\n")
        wp, root = self.fixture(tasks, BUILT_RECORD)
        self.assertEqual(wp.resume_walk_entries(root, "orders-api", user="person A"), [])
        self.assertEqual(wp.own_walk_merge_waits(root, user="person A"), [])
        self.assertNotIn("Continue the build walk", readiness(root).get("ending") or "")

    def test_a_branch_with_an_open_task_is_still_offered(self):
        tasks = ("# Tasks\n- [ ] T1 Add the retry policy (branch: feature/some-feature)\n"
                 "- [ ] T2 Write the README (branch: feature/some-feature)\n"
                 "- [ ] T3 Add the export (branch: feature/some-feature)\n")
        wp, root = self.fixture(tasks, BUILT_RECORD)
        self.assertEqual(len(wp.resume_walk_entries(root, "orders-api", user="person A")), 1)


# ---------- F. the ready check and next never hang on the host ----------

FALLBACK = "Host not reached, used the recorded state."


def host_env(bin_dir: Path | None, timeout: int | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("CRAV1_NO_HOST_LOOKUP", "CRAV1_HOST_TIMEOUT")}
    env.update(IDENTITY)
    if bin_dir is not None:
        env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    if timeout:
        env["CRAV1_HOST_TIMEOUT"] = str(timeout)
    else:
        env["CRAV1_NO_HOST_LOOKUP"] = "1"
    return env


def timed(script: Path, *args: str, env: dict) -> tuple[float, dict]:
    import time
    began = time.monotonic()
    proc = subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          encoding="utf-8", check=False, env=env, timeout=120)
    took = time.monotonic() - began
    try:
        return took, json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"exit {proc.returncode}\n{proc.stderr}\n{proc.stdout}") from exc


@unittest.skipIf(os.name == "nt", "the silent host is a POSIX shell script")
class HostNeverAnswers(unittest.TestCase):
    TIMEOUT = 2

    def fixture(self):
        record = TITLE_RECORD + "\n- Step: open-pr\n  Done: 2026-12-01\n  Result: done (PR 87)\n"
        repo, root = slice_repo(TITLE_TASKS, {"feature--some-feature.md": record})
        g(repo, "remote", "add", "origin", "https://github.com/contoso/orders-api.git")
        bin_dir = tmpdir()
        # A CLI whose child keeps the output pipe open and never answers.
        for name in ("gh", "az"):
            write(bin_dir / name, "#!/bin/sh\nsleep 60 &\nwait\n").chmod(0o755)
        return root, bin_dir

    def test_ready_check_falls_back_within_the_timeout(self):
        root, bin_dir = self.fixture()
        args = ("readiness", "--root", str(root), "--skip-sync", "--user", "person A")
        base, _ = timed(WALK, *args, env=host_env(None))
        took, out = timed(WALK, *args, env=host_env(bin_dir, self.TIMEOUT))
        self.assertLessEqual(took - base, self.TIMEOUT + 1.5, (base, took))
        self.assertIn(FALLBACK, out.get("ending") or "")
        self.assertEqual(out.get("host_fallback"), FALLBACK)
        self.assertEqual(out["counts"]["ready"], 0, out["counts"])  # the recorded open PR 87 still holds

    def test_next_task_falls_back_within_the_timeout(self):
        root, bin_dir = self.fixture()
        args = ("next", "--root", str(root), "--task", "T2", "--user", "person A")
        base, _ = timed(BUILD_WALK, *args, env=host_env(None))
        took, out = timed(BUILD_WALK, *args, env=host_env(bin_dir, self.TIMEOUT))
        self.assertLessEqual(took - base, self.TIMEOUT + 1.5, (base, took))
        self.assertEqual(out["phase"], "cannot-start", out.get("lead"))
        many_took, many = timed(BUILD_WALK, "next", "--root", str(root), "--tasks", "T2,T3", "--user", "person A",
                                env=host_env(bin_dir, self.TIMEOUT))
        self.assertLessEqual(many_took - base, self.TIMEOUT + 1.5, (base, many_took))
        self.assertEqual([row["phase"] for row in many["tasks"]], ["held", "held"])
        # The branch's own next asks the host about PR 87: one wait, then the line.
        args = ("next", "--root", str(root), "--branch", "feature/some-feature", "--user", "person A")
        base, _ = timed(BUILD_WALK, *args, env=host_env(None))
        took, out = timed(BUILD_WALK, *args, env=host_env(bin_dir, self.TIMEOUT))
        self.assertLessEqual(took - base, self.TIMEOUT + 1.5, (base, took))
        self.assertEqual(out.get("host_fallback"), FALLBACK)
        self.assertTrue(out["ending"].rstrip().endswith(FALLBACK), out["ending"])


class NextForManyTasks(unittest.TestCase):
    TASKS = ("# Tasks\n- [ ] T18 Add the retry policy (branch: feature/some-feature)\n"
             "- [ ] T33 Write the README (after: T18) (branch: feature/some-feature)\n"
             "- [ ] T34 Add the export (after: ) (branch: feature/other-feature)\n"
             "- [ ] T62 Add the audit log (after: T34) (branch: feature/other-feature)\n")

    def test_four_tasks_one_readiness_pass(self):
        _repo, root = slice_repo(self.TASKS)
        out = js(BUILD_WALK, "next", "--root", str(root), "--tasks", "T18,T33,T34,T62", "--user", "person A")
        self.assertEqual(out["readiness_passes"], 1, out)
        phases = {row["task"]: row["phase"] for row in out["tasks"]}
        self.assertEqual(phases, {"T18": "build", "T33": "held", "T34": "build", "T62": "held"})
        self.assertEqual([row["task"] for row in out["tasks"]], ["T18", "T33", "T34", "T62"])
        self.assertEqual(out["tasks"][0]["command"], "/crav1-build-walk orders-api T18")
        every = js(BUILD_WALK, "next", "--root", str(root), "--all", "--user", "person A")
        self.assertEqual(every["readiness_passes"], 1)
        self.assertEqual(len(every["tasks"]), 4)

    def test_the_pass_is_reused_until_a_spec_file_changes(self):
        ts = load(TASK_STATE, "ts_1222_f")
        _repo, root = slice_repo(self.TASKS)
        before = ts.STARTS_PASSES[0]
        for task in ("T18", "T33", "T34", "T62"):
            ts.walk_start(root, task, "person A")
        self.assertEqual(ts.STARTS_PASSES[0] - before, 1)
        write(root / "tasks.md", self.TASKS.replace("- [ ] T18", "- [x] T18"))
        self.assertEqual(ts.walk_start(root, "T33", "person A")["phase"], "build")
        self.assertEqual(ts.STARTS_PASSES[0] - before, 2)


class PrRegexLint(unittest.TestCase):
    def test_lint_flags_a_whole_text_pr_regex(self):
        lint = load(KIT_LINT, "lint_1222_a")
        hit = 'PRS = re.compile(r"\\b(?:PR|pull request)\\s+#?(\\d+)", re.I)\n'
        self.assertEqual(lint.whole_text_pr_hits(hit), [1])
        self.assertEqual(lint.whole_text_pr_hits('pr = task_state.pr_of(text)\n'), [])
        self.assertEqual(lint.pr_regex_problems(str(ROOT)), [])


# ---------- G. guided steps state the exact expected result ----------

MANUAL = SK / "crav1-build-walk/scripts/manual_step.py"

QUERY_STEPS = [
    {"kind": "setup", "what": "Open a query window on the contoso-test database.", "why": "the checks run there",
     "where": "server sql-contoso-test, database orders (plan.md)", "run": "sqlcmd -S sql-contoso-test -d orders",
     "expected": "a 1> prompt, no login error"},
    {"kind": "pre-check", "what": "Count the rows the migration touches.", "why": "it shows the starting state",
     "check": "SELECT 'orders' t, COUNT(*) n FROM orders UNION ALL SELECT 'order_lines', COUNT(*) FROM order_lines",
     "expected": "two rows: orders and order_lines; any count is fine",
     "otherwise": "table missing: the write hasn't happened yet, wait and rerun"},
    {"kind": "action", "what": "Add the retry column.", "why": "the retry policy stores its count there",
     "where": "the same query window", "run": "ALTER TABLE orders ADD retry_count int NULL",
     "expected": "Commands completed successfully, no errors"},
    {"kind": "wait", "what": "Wait for the replica to catch up.", "why": "the app reads the replica",
     "expected": "the replica lag in the portal shows 0 seconds"},
    {"kind": "verify", "what": "Check the column is there.", "why": "it proves the step worked",
     "check": "SELECT COUNT(*) FROM sys.columns WHERE name = 'retry_count'",
     "expected": "one row with the value 1 (0 or 1 is fine before the wait, only 1 after it)",
     "otherwise": "0: the action did not run, do step 3 again; column already there before step 3: "
                  "the step was already done, skip to verify"},
    {"kind": "resume", "what": "Tell the walk it is done.", "why": "the walk runs the checks",
     "run": "/crav1-build-walk orders-api feature/some-feature"},
]


def manual_fixture(steps):
    tasks = ("# Tasks\n- [ ] T2 Add the retry column on contoso-test (manual) (branch: feature/some-feature)\n")
    _repo, root = slice_repo(tasks)
    path = write(root.parent.parent.parent / "steps.json", json.dumps(steps))
    return root, path


class GuidedStepsSayTheExactResult(unittest.TestCase):
    def test_a_step_with_a_check_and_no_expected_line_is_refused(self):
        steps = [dict(s) for s in QUERY_STEPS]
        del steps[1]["expected"]
        root, path = manual_fixture(steps)
        out = js(MANUAL, "draft", "--root", str(root), "--task", "T2", "--steps", str(path), "--yes")
        self.assertFalse(out["wrote"], out)
        self.assertEqual(out["code"], "expected")
        self.assertTrue(any(m.startswith("pre-check: expected") for m in out["missing"]), out["missing"])
        self.assertIn("no output expected, success is no error", out["line"])
        self.assertNotIn("Step pre-check", (root / "tasks.md").read_text(encoding="utf-8"))

    def test_a_check_with_no_otherwise_is_refused(self):
        steps = [dict(s) for s in QUERY_STEPS]
        del steps[4]["otherwise"]
        root, path = manual_fixture(steps)
        out = js(MANUAL, "draft", "--root", str(root), "--task", "T2", "--steps", str(path))
        self.assertIn("verify: otherwise (what a different result means and what to do instead)", out["missing"])

    def test_every_section_says_what_passes_and_what_else_means(self):
        root, path = manual_fixture(QUERY_STEPS)
        self.assertTrue(js(MANUAL, "draft", "--root", str(root), "--task", "T2", "--steps", str(path), "--yes")["wrote"])
        text = (root / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("    - Expected: one row with the value 1 (0 or 1 is fine", text)
        self.assertIn("    - Otherwise: 0: the action did not run", text)
        out = js(MANUAL, "checklist", "--root", str(root), "--task", "T2", "--mode", "whole")
        self.assertEqual(out["count"], 6)
        self.assertNotIn("confirm by eye, then say done", out["text"].lower())
        sections = out["sections"]
        self.assertIn("Expected: two rows: orders and order_lines; any count is fine.", sections[1])
        self.assertIn("Anything else: table missing: the write hasn't happened yet, wait and rerun.", sections[1])
        self.assertIn("confirm by eye that you see this: Commands completed successfully, no errors.", sections[2])
        self.assertIn("0 or 1 is fine", sections[4])
        self.assertIn("skip to verify", sections[4])
        for section in sections[:-1]:
            self.assertRegex(section, r"Expected: |you see this: ", section)

    def test_a_failed_check_says_what_was_expected_and_what_to_do(self):
        root, path = manual_fixture(QUERY_STEPS)
        js(MANUAL, "draft", "--root", str(root), "--task", "T2", "--steps", str(path), "--yes")
        out = js(MANUAL, "step-result", "--root", str(root), "--task", "T2", "--step", "verify", "--outcome", "fail",
                 "--seen", "0")
        self.assertFalse(out["move_on"])
        self.assertIn("Expected: one row with the value 1", out["line"])
        self.assertIn("What to do: 0: the action did not run, do step 3 again", out["line"])

    def test_the_step_by_step_script_says_the_expected_result(self):
        root, path = manual_fixture(QUERY_STEPS)
        js(MANUAL, "draft", "--root", str(root), "--task", "T2", "--steps", str(path), "--yes")
        out = js(MANUAL, "script", "--root", str(root), "--task", "T2", "--shell", "bash")
        self.assertIn("Confirm by eye. Expected: Commands completed successfully, no errors.", out["text"])
        self.assertNotIn("Confirm by eye that this step is done", out["text"])

    def test_the_1221_expect_spelling_still_reads(self):
        tasks = ("# Tasks\n- [ ] T2 Add the retry column (manual) (branch: feature/some-feature)\n"
                 "  - Step action: Add the column.\n    - Why: the policy needs it\n    - Where: contoso-test\n"
                 "    - Run: `ALTER TABLE orders ADD retry_count int NULL`\n    - Expect: no errors\n")
        _repo, root = slice_repo(tasks)
        steps = load(MANUAL, "ms_1222_g").parse_steps(tasks, "T2")
        self.assertEqual(steps[0]["expect"], "no errors")
        self.assertNotIn("action: expected", load(MANUAL, "ms_1222_g2").missing_fields(steps))

    def test_lint_flags_a_guided_step_with_no_expected_result(self):
        lint = load(KIT_LINT, "lint_1222_g")
        bad = ("- [ ] T7 Store the key (manual)\n  - Step verify: Check it.\n    - Check: `az group show`\n"
               "  - Step resume: Say done.\n    - Run: `/crav1-build-walk`\n")
        self.assertEqual(lint.guided_step_hits(bad), [(2, "verify")])
        good = bad.replace("    - Check: `az group show`\n", "    - Check: `az group show`\n    - Expected: one row\n")
        self.assertEqual(lint.guided_step_hits(good), [])
        self.assertEqual(lint.guided_step_problems(str(ROOT)), [])


# ---------- H. guided-step how-to text is beginner-proof ----------

HOW_STEPS = [
    {"kind": "setup", "what": "Get the latest code.", "why": "the seed script is in the repo",
     "where": "Git Bash on your laptop", "run": "git pull",
     "expected": "Already up to date, or a list of changed files",
     "otherwise": "a merge conflict: stop and ask person A"},
    {"kind": "action", "what": "Run the seed.", "why": "the tests need rows", "where": "Git Bash",
     "run": "./seed.sh contoso-test", "expected": "Seeded 3 tables, no errors"},
    {"kind": "verify", "what": "Check the rows.", "why": "it proves the seed ran",
     "where": "server sql-contoso-test, database orders",
     "check": "SELECT COUNT(*) FROM orders", "expected": "one row, any count above 0",
     "otherwise": "0: the seed did not run, do step 2 again"},
    {"kind": "resume", "what": "Tell the walk it is done.", "why": "the walk runs the checks",
     "run": "/crav1-build-walk orders-api feature/some-feature"},
]
for _step in GUIDED + QUERY_STEPS + HOW_STEPS:  # 1.226.0: every command names who runs it
    _step["owner"] = "you"
    if _step.get("check"):
        _step["check_owner"] = "the kit"


class HowToIsBeginnerProof(unittest.TestCase):
    def how(self, step):
        root, path = manual_fixture(HOW_STEPS)
        write(root / "spec.md", "# Orders API\n\nSynced at: contoso-orders main abc1234 (2026-12-01)\n")
        self.assertTrue(js(MANUAL, "draft", "--root", str(root), "--task", "T2", "--steps", str(path), "--yes")["wrote"])
        return js(MANUAL, "how", "--root", str(root), "--task", "T2", "--step", step)["text"]

    def test_golden_how_to_for_a_step_that_names_a_tool(self):
        text = self.how("1")
        golden = (ROOT / "scripts/tests/goldens/how-to-1222.txt").read_text(encoding="utf-8")
        self.assertEqual(text + "\n", golden)
        self.assertIn("Open Git Bash: press the Windows key, type Git Bash, press Enter.", text)
        self.assertIn("`cd <the folder where you cloned contoso-orders>`", text)
        self.assertIn("It worked when you see: Already up to date", text)
        self.assertIn("If you see something else: a merge conflict: stop and ask person A.", text)
        # Not the what and why again.
        self.assertNotIn("the seed script is in the repo", text)
        self.assertNotIn("Get the latest code", text)

    def test_commands_come_in_order_after_open_and_cd(self):
        text = self.how("action")
        open_at, cd_at, run_at = text.index("Open Git Bash"), text.index("cd <"), text.index("./seed.sh")
        self.assertLess(open_at, cd_at)
        self.assertLess(cd_at, run_at)
        self.assertIn("If you see an error or anything else: copy the exact message into the chat", text)

    def test_a_query_step_says_how_to_open_a_query_window(self):
        text = self.how("verify")
        self.assertIn("Open a query window on server sql-contoso-test, database orders", text)
        self.assertIn("press F5 (Execute): `SELECT COUNT(*) FROM orders`", text)
        self.assertNotIn("cd <", text)
        self.assertIn("It worked when you see: one row, any count above 0.", text)

    def test_a_step_with_commands_and_no_named_tool_opens_a_terminal(self):
        step = {"kind": "action", "what": "Store the key.", "why": "x", "where": "key vault kv-contoso-test",
                "run": ["az keyvault secret set --vault-name kv-contoso-test --name K --file k.txt"],
                "expect": "a JSON block, no errors"}
        text = load(MANUAL, "ms_1222_h").how_text(step, 2, 4)
        self.assertIn("Open a terminal: on Windows press the Windows key, type PowerShell, press Enter", text)
        self.assertIn("It worked when you see: a JSON block, no errors.", text)


# ---------- I. a walk or verify start loads only the rules the run needs ----------

WALK_SKILL = SK / "crav1-build-walk"
VERIFY_SKILL = SK / "crav1-verify-build-against-spec"
ROUTE_TASKS = ("# Tasks\n- [ ] T1 Add the retry policy (branch: feature/some-feature)\n"
               "- [ ] T2 Store the orders key in the vault (manual) (after: T1) (branch: feature/some-feature)\n"
               "- [ ] T3 Write the README (branch: feature/other-feature)\n")
# Bytes the model reads before the first write of a whole-branch walk: SKILL.md, the route output,
# the fetch, the files route lists, and the start preview. 1.221.0 read about 34 KB of rules alone.
START_BUDGET = 18_000  # 1.222.0 measured about 15.4 KB on this fixture
RULES_BUDGET = 13_000  # SKILL.md plus the files route lists: about 11.4 KB


def route(root, *args):
    return js(BUILD_WALK, "route", "--root", str(root), *args)


class RouteListsOnlyWhatTheRunNeeds(unittest.TestCase):
    def test_a_branch_run_reads_common_and_branch_run_only(self):
        _repo, root = slice_repo(ROUTE_TASKS)
        out = route(root, "--branch", "feature/some-feature", "--user", "person A")
        self.assertEqual(out["route"], "branch-run")
        files = [item["file"] for item in out["read_now"]]
        self.assertEqual(files, ["references/common.md", "references/branch-run.md"])
        for item in out["read_now"]:
            self.assertTrue(item["first_step"], item)
        later = [item["file"] for item in out["later"]]
        for name in ("branch-run-tasks.md", "branch-run-merge.md", "manual-step.md", "sync.md", "ending.md"):
            self.assertIn(f"references/{name}", later)
        self.assertIn("repo_sync.py status", out["first"])
        self.assertLess(out["read_now_bytes"], 8_000)
        self.assertIn("Read only these 2 files now", out["line"])

    def test_a_manual_task_and_another_owner_are_read_now(self):
        _repo, root = slice_repo(ROUTE_TASKS)
        write(root / "claims.md", "# Claims\n\nIn progress: feature/some-feature, T1, person B, "
                                  "since 2026-12-01T09:00:00+01:00\n")
        out = route(root, "--task", "T2", "--user", "person A")
        files = [item["file"] for item in out["read_now"]]
        self.assertEqual(out["route"], "task")
        self.assertIn("references/start-task.md", files)
        self.assertIn("references/manual-step.md", files)
        self.assertIn("references/other-owner.md", files)
        self.assertNotIn("references/branch-run.md", files)

    def test_no_branch_or_task_is_the_grouping_start(self):
        _repo, root = slice_repo(ROUTE_TASKS)
        out = route(root)
        self.assertEqual([i["file"] for i in out["read_now"]], ["references/common.md", "references/grouping.md"])

    def test_every_file_route_can_name_exists_and_has_a_first_step(self):
        bw = load(BUILD_WALK, "bw_1222_i")
        _repo, root = slice_repo(ROUTE_TASKS)
        write(root / "build-progress/feature--some-feature.md", "Walk: build-walk\nBranch: feature/some-feature\n"
                                                                "Owner: other\n\n## Manual\n- Parked: T2, waiting on you: x (2026-12-01)\n")
        names = set()
        for args in ((None, None), ("feature/some-feature", None), (None, "T2"), (None, "T1")):
            out = bw.route_for(root, args[0], args[1], "person A")
            names |= {i["file"] for i in out["read_now"]} | {i["file"] for i in out["later"]}
        for rel in sorted(names):
            path = WALK_SKILL / rel
            self.assertTrue(path.is_file(), rel)
            self.assertIn("\nFirst step: ", path.read_text(encoding="utf-8"), rel)

    def test_common_is_short_and_every_walk_and_verify_reference_is_under_6_kb(self):
        self.assertLess((WALK_SKILL / "references/common.md").stat().st_size, 2_600)
        for folder in (WALK_SKILL, VERIFY_SKILL):
            for path in (folder / "references").glob("*.md"):
                self.assertLessEqual(path.stat().st_size, 6 * 1024, path.name)
        skill = (WALK_SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("read only the files in `read_now`", skill)
        self.assertNotIn("Otherwise read [references/common.md]", skill)


class GoldenWalkStart(unittest.TestCase):
    def test_bytes_read_before_the_first_write_stay_under_budget(self):
        repo, root = slice_repo(ROUTE_TASKS)
        steps: list[tuple[str, int]] = []

        def read_file(path: Path):
            steps.append((path.name, len(path.read_bytes())))

        def call(script: Path, *args: str):
            proc = run(script, *args, cwd=repo)
            steps.append((script.name + " " + args[0], len(proc.stdout.encode("utf-8"))))
            return proc

        read_file(WALK_SKILL / "SKILL.md")                                            # 1
        out = json.loads(call(BUILD_WALK, "route", "--root", str(root), "--branch", "feature/some-feature",
                              "--user", "person A").stdout)                           # 2
        call(WALK_SKILL / "scripts/repo_sync.py", "status", "--repo", str(root), "--pull-other-slices")  # 3
        for item in out["read_now"]:                                                  # 4-5
            read_file(WALK_SKILL / item["file"])
        call(WALK_SKILL / "scripts/branch_run.py", "plan", "--root", str(root), "--branch",
             "feature/some-feature", "--user", "person A")                            # 6
        before = (root / "claims.md").exists(), g(repo, "status", "--porcelain")
        call(WALK_SKILL / "scripts/branch_run.py", "start", "--root", str(root), "--branch",
             "feature/some-feature", "--user", "person A")                            # 7: the preview, no write
        self.assertEqual(before, ((root / "claims.md").exists(), g(repo, "status", "--porcelain")))
        self.assertLessEqual(len(steps), 10)
        total = sum(size for _name, size in steps)
        self.assertLessEqual(total, START_BUDGET, steps)
        rules = sum(size for name, size in steps if name.endswith(".md"))
        self.assertLessEqual(rules, RULES_BUDGET, steps)


class VerifyListsItsReferences(unittest.TestCase):
    def test_refs_names_only_what_the_spec_needs(self):
        _repo, root = slice_repo(ROUTE_TASKS)
        out = js(VERIFY_ROWS, "refs", "--root", str(root))
        now = [item["file"] for item in out["now"]]
        self.assertEqual(now, ["references/work-branches.md"])
        for name in ("host-setup-task.md", "promotion.md", "ui-checks.md", "live-host.md", "scoped-verify.md"):
            self.assertIn(f"references/{name}", out["skip"])
        self.assertEqual(out["before_tests"], "references/test-dependencies.md")
        self.assertIn("Skip on this run", out["line"])

    def test_marks_in_the_spec_add_their_files(self):
        tasks = ROUTE_TASKS + "- [ ] T4 Set the branch policy (host setup) verify: ui (branch: feature/some-feature)\n"
        _repo, root = slice_repo(tasks)
        write(root / "verify.md", "# Verify\n\n| T# | Status |\n| --- | --- |\n| T1 | Implemented, verified, tick pending |\n")
        now = [item["file"] for item in js(VERIFY_ROWS, "refs", "--root", str(root))["now"]]
        for name in ("host-setup-task.md", "ui-checks.md", "scoped-verify.md", "tick-pending.md"):
            self.assertIn(f"references/{name}", now)

    def test_skill_says_to_read_only_what_refs_lists(self):
        text = (VERIFY_SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("verify_rows.py refs --root <spec folder>", text)
        self.assertIn("never open a file in `skip`", text)


class OutputIsCapped(unittest.TestCase):
    def test_next_payload_cuts_long_fields_and_says_how_to_see_more(self):
        bw = load(BUILD_WALK, "bw_1222_cap")
        payload = {"ok": True, "ending": "x " * 2000, "because": "y " * 2000, "rows": list(range(40))}
        out = bw.cap_payload(payload)
        self.assertEqual(out["ending"], payload["ending"])  # printed as is, never cut
        self.assertLess(len(out["because"]), 1300)
        self.assertEqual(len(out["rows"]), 25)
        self.assertIn("--get <field>", out["more"])
        self.assertIn("--full", out["more"])
        self.assertNotIn("more", bw.cap_payload({"ok": True, "line": "short"}))

    def test_ready_check_brief_stays_under_its_cap(self):
        wp = load(WALK, "wp_1222_cap")
        ending = "Run next:\n\n`/crav1-build-walk orders-api T3`\n" + "branch line\n" * 400
        brief = {"ok": True, "ending": ending, "reply": "Ready.\n\n" + ending,
                 "reopen_cards": [{"step": f"s{i}", "text": "z" * 80} for i in range(30)]}
        out = wp.cap_brief(brief)
        self.assertEqual(out["reply"], brief["reply"])
        self.assertEqual(out["ending"], brief["ending"])  # printed as is, never cut
        self.assertEqual(len(out["reopen_cards"]), 10)
        self.assertIn("--get <field>", out["more"])
        small = {"ok": True, "ending": "Run next:", "reply": "Run next:"}
        self.assertEqual(wp.cap_brief(small), small)


class LoadSizeLint(unittest.TestCase):
    def kit(self, ref_bytes: int, read_first: bool = False) -> Path:
        kit = tmpdir()
        folder = kit / ".cursor/skills/crav1/crav1-some-skill"
        line = ("Read [references/big.md](references/big.md) once.\n" if read_first else
                "Read `references/big.md` only when a task needs it.\n")
        write(folder / "SKILL.md", "---\nname: crav1-some-skill\n---\n\n" + line + "x" * 3000 + "\n")
        write(folder / "references/big.md", "# Big\n\n" + "y" * ref_bytes + "\n")
        return kit

    def test_a_reference_over_6_kb_is_flagged_unless_in_the_baseline(self):
        lint = load(KIT_LINT, "lint_1222_i")
        kit = self.kit(7_000)
        hits = lint.load_size_problems(str(kit), baseline={})
        self.assertTrue(any("crav1-some-skill/references/big.md" in h and "6 KB" in h for h in hits), hits)
        size = (kit / ".cursor/skills/crav1/crav1-some-skill/references/big.md").stat().st_size
        self.assertEqual(lint.load_size_problems(str(kit), {"crav1-some-skill/references/big.md": size}), [])
        grew = lint.load_size_problems(str(kit), {"crav1-some-skill/references/big.md": size - 10})
        self.assertTrue(any("grew past" in h for h in grew), grew)

    def test_a_read_first_list_over_15_kb_is_flagged(self):
        lint = load(KIT_LINT, "lint_1222_i2")
        kit = self.kit(14_000, read_first=True)
        base = {"crav1-some-skill/references/big.md": 20_000}
        hits = lint.load_size_problems(str(kit), baseline=base)
        self.assertTrue(any("read-first list" in h for h in hits), hits)
        quiet = self.kit(14_000, read_first=False)
        self.assertEqual(lint.load_size_problems(str(quiet), baseline=base), [])

    def test_the_kit_itself_is_clean(self):
        lint = load(KIT_LINT, "lint_1222_i3")
        self.assertEqual(lint.load_size_problems(str(ROOT)), [])
        self.assertEqual(lint.read_first_files(str(WALK_SKILL)), ["SKILL.md"])


# ---------- J. small session nits ----------

class J1ObservationCardHasNoRecommended(unittest.TestCase):
    CARD = ("Card: What did step 5's verify query show just now?\n"
            "- **No rows yet{rec}** (`none`): the step is shown again with what to do instead.\n"
            "- **One row for contoso** (`one`): the check passes and the walk goes on.\n")

    def test_kit_lint_flags_recommended_on_a_what_did_card(self):
        lint = load(KIT_LINT, "lint_1222_j1")
        hits = lint.card_text_hits(self.CARD.format(rec=" (Recommended)"))
        self.assertTrue(any("what the user saw" in why for _line, why in hits), hits)
        self.assertEqual([h for h in lint.card_text_hits(self.CARD.format(rec="")) if "saw" in h[1]], [])

    def test_a_normal_card_may_still_recommend(self):
        lint = load(KIT_LINT, "lint_1222_j1b")
        text = ("Card: Merge PR 71 into develop?\n"
                "- **Merge it (Recommended)** (`yes`): merges pull request 71 into develop on origin.\n"
                "- **Not now** (`no`): nothing is merged and the walk stops here.\n")
        self.assertEqual([h for h in lint.card_text_hits(text) if "saw" in h[1]], [])

    def test_the_kit_itself_is_clean(self):
        lint = load(KIT_LINT, "lint_1222_j1c")
        self.assertEqual([p for p in lint.card_wording_problems(str(ROOT)) if "saw" in p], [])


def verify_args(root: Path, cmd: str, scratch: Path) -> list[str]:
    """The arguments of one verify_rows.py subcommand on the tick fixture."""
    vf = str(root / "verify.md")
    plan = write(scratch / "plan.json", json.dumps([{"task": "T2", "status": "Not implemented",
                                                      "evidence": "no retry code in src/"}]))
    state = write(scratch / "state.json", json.dumps({"T1": {"status": "tick pending", "evidence": "tests pass"},
                                                       "T2": {"status": "not implemented", "evidence": "no code"}}))
    tips = write(scratch / "tips.json", json.dumps({"T1": "abc1234"}))
    return {
        "refs": ["--root", str(root)],
        "scope": ["--file", vf, "--tips-json", str(tips)],
        "set": ["--file", vf, "--task", "T2", "--status", "Not implemented", "--evidence", "no code", "--yes"],
        "plan": ["--file", vf, "--from-state", str(state), "--out", str(scratch / "out.json")],
        "rerun": ["--file", vf, "--plan", str(plan), "--yes"],
        "rerun-unchanged": ["--file", vf, "--tips-json", str(tips), "--date", "2026-12-04", "--yes"],
        "tick": ["--file", vf, "--task", "T1", "--merged", "yes"],
    }[cmd]


class J2GetOnEverySubcommand(unittest.TestCase):
    def test_each_subcommand_with_get_line_exits_0(self):
        for cmd in ("refs", "scope", "set", "plan", "rerun", "rerun-unchanged", "tick"):
            with self.subTest(cmd=cmd):
                _repo, root = tick_fixture()
                proc = run(VERIFY_ROWS, cmd, *verify_args(root, cmd, tmpdir()), "--get", "line")
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertNotIn("usage:", proc.stderr)
                self.assertFalse(proc.stdout.lstrip().startswith("{"), proc.stdout)
                self.assertTrue(proc.stdout.strip(), cmd)

    def test_a_failed_run_still_prints_why(self):
        _repo, root = tick_fixture()
        proc = run(VERIFY_ROWS, "set", "--file", str(root / "verify.md"), "--task", "T9",
                   "--status", "Not implemented", "--evidence", "x", "--get", "line")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("T9 has no row", json.loads(proc.stdout)["line"])


class J3PlanFromState(unittest.TestCase):
    def test_a_full_rerun_needs_no_plan_script(self):
        _repo, root = tick_fixture()
        scratch = tmpdir()
        state = write(scratch / "state.json", json.dumps({
            "T1": {"status": "verified", "evidence": "pytest tests/test_retry.py passes", "tip": "def5678"},
            "T2": ["Not implemented", "no README in the repo"]}))
        out = js(VERIFY_ROWS, "plan", "--file", str(root / "verify.md"), "--from-state", str(state),
                 "--out", str(scratch / "plan.json"))
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["all_rows"])
        self.assertEqual(out["line"], "Plan for 2 rows (every row).")
        self.assertIn("--all-rows --yes", out["rerun"])
        plan = json.loads((scratch / "plan.json").read_text(encoding="utf-8"))["rows"]
        self.assertEqual([(r["task"], r["status"]) for r in plan],
                         [("T1", "Implemented, verified"), ("T2", "Not implemented")])
        self.assertEqual(plan[0]["tip"], "def5678")
        done = js(VERIFY_ROWS, "rerun", "--file", str(root / "verify.md"), "--plan", str(scratch / "plan.json"),
                  "--all-rows", "--yes")
        self.assertEqual(done["rows"], ["T1", "T2"])
        text = (root / "verify.md").read_text(encoding="utf-8")
        self.assertIn("| T1 | Add the retry policy | Implemented, verified | pytest tests/test_retry.py passes |", text)

    def test_rows_without_a_result_or_evidence_are_left_out_and_named(self):
        _repo, root = tick_fixture()
        scratch = tmpdir()
        state = write(scratch / "state.json", json.dumps([{"task": "T1", "status": "looks fine", "evidence": "x"},
                                                          {"task": "T2", "status": "not implemented"}]))
        out = js(VERIFY_ROWS, "plan", "--file", str(root / "verify.md"), "--from-state", str(state),
                 "--out", str(scratch / "plan.json"))
        self.assertFalse(out["ok"])
        self.assertEqual(out["unknown"], ["T1 (looks fine)"])
        self.assertEqual(out["no_evidence"], ["T2"])
        partial = write(scratch / "partial.json", json.dumps({"T2": {"status": "not implemented", "evidence": "no code"}}))
        out = js(VERIFY_ROWS, "plan", "--file", str(root / "verify.md"), "--from-state", str(partial),
                 "--out", str(scratch / "plan.json"))
        self.assertFalse(out["all_rows"])
        self.assertNotIn("--all-rows", out["rerun"])
        self.assertEqual(out["line"], "Plan for 1 row. Left out, no result given: T1.")


SCOPE_SPEC = """# Orders API

## Branches
- Branch: feature/some-feature (PR 101)
- Branch: feature/other-feature

## Acceptance
- Orders retry three times.
"""

SCOPE_VERIFY = """# Verify

| T# | Title | Status | Verify |
| --- | --- | --- | --- |
| T1 | Add the retry policy | Implemented, verified | tests green |
| T2 | Write the README | Implemented, verified | checked by eye |
| T3 | Store the orders key | Implemented, verified | tests green |
"""


class J4ScopeSaysWhatChanged(unittest.TestCase):
    def _repo(self):
        repo, root = slice_repo("# Tasks\n- [ ] T1 Add the retry policy (branch: feature/some-feature)\n"
                                "- [ ] T2 Write the README (branch: feature/other-feature)\n"
                                "- [ ] T3 Store the orders key (branch: feature/other-feature)\n", spec=SCOPE_SPEC)
        write(root / "verify.md", SCOPE_VERIFY)
        for task, branch in (("T1", "feature/some-feature"), ("T2", "feature/other-feature"),
                             ("T3", "feature/other-feature")):
            js(VERIFY_ROWS, "set", "--file", str(root / "verify.md"), "--task", task, "--status",
               "Implemented, verified", "--evidence", "tests green", "--branch", branch, "--tip", "abcdef123456", "--yes")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "verify")
        tips = write(tmpdir() / "tips.json", json.dumps({"T1": "abcdef123456", "T2": "abcdef123456",
                                                          "T3": "abcdef123456"}))
        return root, tips

    def edit(self, root: Path, name: str, old: str, new: str) -> None:
        path = root / name
        path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")

    def test_a_branch_line_alone_recommends_the_scoped_rerun(self):
        root, tips = self._repo()
        self.edit(root, "spec.md", "- Branch: feature/some-feature (PR 101)",
                  "- Branch: feature/some-feature (PR 101, waits for review)")
        out = js(VERIFY_ROWS, "scope", "--file", str(root / "verify.md"), "--tips-json", str(tips))
        self.assertTrue(out["stamp_moved"])
        self.assertEqual([(c["group"], c["count"], c["rows"]) for c in out["changes"]], [("Branch lines", 1, ["T1"])])
        self.assertEqual(out["card"]["background"], "Since the last verify: 1 Branch line (touches T1).")
        self.assertEqual(out["card"]["options"][0]["label"], "Verify only T1 again (Recommended)")
        self.assertEqual(out["card"]["options"][1]["label"], "Verify all 3 rows again")
        self.assertEqual(out["scoped_rerun"], ["T1"])
        self.assertTrue(out["scoped_moves_stamp"])

    def test_a_task_moved_to_another_branch_is_a_branch_line_for_that_row(self):
        root, tips = self._repo()
        self.edit(root, "tasks.md", "T3 Store the orders key (branch: feature/other-feature)",
                  "T3 Store the orders key (branch: feature/some-feature)")
        out = js(VERIFY_ROWS, "scope", "--file", str(root / "verify.md"), "--tips-json", str(tips))
        self.assertEqual([(c["group"], c["rows"]) for c in out["changes"]], [("Branch lines", ["T3"])])
        self.assertEqual(out["card"]["options"][0]["label"], "Verify only T3 again (Recommended)")

    def test_mixed_changes_are_grouped_with_counts_and_rows(self):
        root, tips = self._repo()
        self.edit(root, "spec.md", "- Branch: feature/some-feature (PR 101)", "- Branch: feature/some-feature (PR 102)")
        self.edit(root, "spec.md", "- Orders retry three times.", "- Orders retry five times.")
        self.edit(root, "tasks.md", "T2 Write the README", "T2 Write the README and the runbook")
        self.edit(root, "plan.md", "# Plan\n", "# Plan\n\n- Orders time out after 30 seconds.\n")
        out = js(VERIFY_ROWS, "scope", "--file", str(root / "verify.md"), "--tips-json", str(tips))
        self.assertEqual(out["card"]["background"],
                         "Since the last verify: 1 Branch line (touches T1); 1 task line (touches T2); "
                         "1 acceptance line (may touch every row); 1 other line in plan.md (may touch every row), "
                         "such as `- Orders time out after 30 seconds.`.")
        self.assertEqual(out["card"]["question"], "Which rows should verify check again?")
        self.assertEqual(out["card"]["options"][0]["label"], "Verify all 3 rows again (Recommended)")
        self.assertFalse(out["scoped_moves_stamp"])
        self.assertTrue(out["kept_line"].endswith("So every row is verified again."))


CLAIMS = SK / "crav1-build-walk/scripts/claims.py"

STOPPED_RECORD = """# Build progress

Branch: feature/some-feature
Owner: self
Tasks: T3, T4

- Step: build T3
  Done: 2026-11-27
  Result: done

- Step: build T4
  Done: 2026-11-27
  Result: done

- Step: open-pr
  Done: 2026-11-27
  Result: done (PR 101)
"""


class J5ClaimThatWaitsOnAMergeIsNotStale(unittest.TestCase):
    def root(self, state: str = "stopped before merge") -> Path:
        root = tmpdir() / "orders-api"
        write(root / "claims.md", "# Claims\n\nIn progress: feature/some-feature, T3, T4, person A, "
                                  "since 2026-11-27T09:00:00+00:00\n")
        write(root / "build-progress/feature--some-feature.md", STOPPED_RECORD)
        write(root / "walk-progress.md", "# Walk progress\n\n## Branch runs\n\n"
                                         f"- Branch run: feature/some-feature: {state} (2026-11-27T10:00:00+00:00). "
                                         "Log: build-progress/feature--some-feature.md\n")
        return root

    def test_a_branch_stopped_before_merge_says_it_waits_for_its_pull_request(self):
        cm = load(CLAIMS, "claims_1222_j5")
        root = self.root()
        self.assertEqual(cm.merge_waiting_branches(root), {"feature/some-feature": 101})
        out = js(CLAIMS, "list", "--root", str(root), "--now", "2026-12-04T09:00:00+00:00")
        self.assertEqual(out["warnings"], ["T3 and T4 wait for PR 101."])

    def test_a_running_branch_keeps_its_warning(self):
        root = self.root("running, T3 done, next T4")
        out = js(CLAIMS, "list", "--root", str(root), "--now", "2026-12-04T09:00:00+00:00")
        self.assertEqual(len(out["warnings"]), 1)
        self.assertIn("over the 3-day mark", out["warnings"][0])

    def test_the_ready_check_uses_the_same_line(self):
        wp = load(WALK, "wp_1222_j5")
        cm = load(CLAIMS, "claims_1222_j5b")
        claim = {"tasks": ["T3", "T4"], "branch": "feature/some-feature", "user": "person A",
                 "since_date": "2026-11-27", "stale": True, "age_days": 7}
        out = cm.age_warnings([claim], 3, set(), set(), {"feature/some-feature": 101})
        self.assertEqual(out, ["T3 and T4 wait for PR 101."])
        root = self.root()
        # Pin the claim's age so it is past the 3-day mark whatever today is.
        write(root / "claims.md", "# Claims\n\nIn progress: feature/some-feature, T3, T4, person A, "
                                  "since 2020-01-01T09:00:00+00:00\n")
        self.assertEqual(wp.apply_claims(root, [])["warnings"], ["T3 and T4 wait for PR 101."])


WALK_ENDING = SK / "crav1-tasks-ready-to-build/scripts/walk_ending.py"


class J6ResultLineReadsPlainly(unittest.TestCase):
    def test_golden_result_line(self):
        we = load(WALK_ENDING, "we_1222_j6")
        counts = {"tick_pending": 7, "verified": 45, "not_implemented": 16}
        self.assertEqual(we.result_line(counts),
                         "Result: 45 verified, 7 verified and waiting for their tick, 16 not implemented.")
        self.assertEqual(we.result_line({"tick_pending": 1}), "Result: 1 verified and waiting for its tick.")

    def test_a_changed_row_reads_the_same_way(self):
        we = load(WALK_ENDING, "we_1222_j6b")
        lines = we.verify_changes({"T6": ("not_implemented", "")}, {"T6": ("tick_pending", "tests pass")})
        self.assertEqual(lines, ["T6 verified and waiting for its tick: tests pass"])


class J7NoHtmlInChatTables(unittest.TestCase):
    def test_kit_lint_flags_br_in_a_table_or_card(self):
        lint = load(KIT_LINT, "lint_1222_j7")
        table = ("| Change | What |\n| --- | --- |\n"
                 "| T7 | Add the retry test<br>Drop the old check |\n")
        self.assertEqual(lint.chat_html_hits(table), [(3, "<br>")])
        card = ("Card: Write these 2 changes?\n"
                "- **Yes, write tasks.md (Recommended)**: writes T7<br/>T8 to `tasks.md` (specs repo, only you).\n")
        self.assertEqual(lint.chat_html_hits(card), [(2, "<br/>")])
        plain = "| T7 | Add the retry test; drop the old check |\n"
        self.assertEqual(lint.chat_html_hits(plain), [])
        self.assertEqual(lint.chat_html_hits("Never put `<br>` in a cell."), [])  # quoted rule text

    def test_a_skill_file_with_br_fails_and_the_kit_is_clean(self):
        lint = load(KIT_LINT, "lint_1222_j7b")
        kit = tmpdir()
        write(kit / ".cursor/skills/crav1/crav1-some-skill/references/reply.md",
              "# Reply\n\n| Id | Changes |\n| --- | --- |\n| P1 | one<br>two |\n")
        hits = lint.chat_html_problems(str(kit))
        self.assertTrue(any("crav1-some-skill/references/reply.md:5" in h for h in hits), hits)
        self.assertEqual(lint.chat_html_problems(str(ROOT)), [])


ADDED_QUESTIONS = SK / "crav1-add-to-spec/scripts/added_questions.py"
QUESTION_SPEC = SPEC + "\n## Open questions\n- Which partner A queue name do we use?\n  - Blocks: none\n"


class J8AddedQuestionGetsBlocks(unittest.TestCase):
    def fixture(self):
        repo, root = slice_repo("# Tasks\n- [ ] T1 Add the retry policy (branch: feature/some-feature)\n",
                                spec=QUESTION_SPEC)
        reviewed(repo, root)
        # add-to-spec adds a question in this run; it names T1 and has no Blocks: line yet.
        write(root / "spec.md", QUESTION_SPEC.replace(
            "## Open questions\n", "## Open questions\n- Should T1 also retry on 503 answers?\n"))
        return root

    def test_decided_without_waiting_writes_blocks_none_and_leaves_the_walk_ready(self):
        root = self.fixture()
        held = readiness(root)
        self.assertNotIn("T1", held["can_start"])
        self.assertIn("Should T1 also retry", json.dumps(held["gates"]))
        said = write(tmpdir() / "input.md", "Decided in the call: we go ahead without waiting for the answers.\n")
        out = js(ADDED_QUESTIONS, "check", "--root", str(root), "--input", str(said))
        self.assertEqual(out["questions"], ["Should T1 also retry on 503 answers?"])  # the committed one is not asked
        card = out["cards"][0]
        self.assertEqual(card["default"], "none")
        self.assertEqual(card["options"][0]["label"], "None, the work goes ahead (Recommended)")
        self.assertEqual([o["label"] for o in card["options"][1:]], ["Hold T1", "Hold the whole slice"])
        done = js(ADDED_QUESTIONS, "write", "--root", str(root), "--question", "Should T1 also retry",
                  "--blocks", card["default"], "--yes")
        self.assertTrue(done["wrote"], done)
        self.assertIn("- Should T1 also retry on 503 answers?\n  - Blocks: none\n",
                      (root / "spec.md").read_text(encoding="utf-8"))
        after = readiness(root)
        self.assertIn("T1", after["can_start"])
        self.assertIn(after["result"], ("ready", "ready-partial"))
        self.assertEqual(js(ADDED_QUESTIONS, "check", "--root", str(root))["questions"], [])

    def test_without_a_go_ahead_the_card_asks_and_none_is_still_an_answer(self):
        root = self.fixture()
        card = js(ADDED_QUESTIONS, "check", "--root", str(root))["cards"][0]
        self.assertEqual(card["options"][0]["label"], "Hold T1 (Recommended)")
        self.assertIn("none", [o["word"] for o in card["options"]])
        preview = js(ADDED_QUESTIONS, "write", "--root", str(root), "--question", "Should T1", "--blocks", "none")
        self.assertFalse(preview["wrote"])
        self.assertNotIn("503 answers?\n  - Blocks:", (root / "spec.md").read_text(encoding="utf-8"))
        bad = run(ADDED_QUESTIONS, "write", "--root", str(root), "--question", "Should T1", "--blocks", "later")
        self.assertEqual(bad.returncode, 2)


if __name__ == "__main__":
    unittest.main()
