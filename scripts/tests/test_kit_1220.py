"""1.220.0: write destinations, two-option cards, questions asked of you, pull
request follow-ups into the spec, and the walk and ready-check ending fixes.

Synthetic fixtures only (contoso, feature/some-feature, partner A, person A).
No host is called: CRAV1_NO_HOST_LOOKUP is set, and git repos are temporary.
"""
from __future__ import annotations

import ast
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
DOCS = ROOT / "docs"
WALK_PROGRESS = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
BUILD_WALK = SK / "crav1-build-walk/scripts/build_walk.py"
BRANCH_RUN = SK / "crav1-build-walk/scripts/branch_run.py"
CLAIMS = SK / "crav1-build-walk/scripts/claims.py"
REPO_SYNC = SK / "crav1-build-walk/scripts/repo_sync.py"
BUILD_MAP = SK / "crav1-tasks-ready-to-build/scripts/build_map.py"
PR_COMMON = SK / "crav1-open-pr/scripts/pr_common.py"
PR_POINTS = SK / "crav1-add-to-spec/scripts/pr_points.py"
ASKED = SK / "crav1-add-to-spec/scripts/asked_of_you.py"
ADD_ENDING = SK / "crav1-add-to-spec/scripts/ending.py"
DEST = SK / "crav1-finalize-commit/scripts/destinations.py"
PICK = SK / "crav1-finalize-commit/scripts/work_item_pick.py"
TICK = SK / "crav1-build-tasks/scripts/tick_only.py"
GIT = ["git", "-c", "user.name=person A", "-c", "user.email=a@example.com", "-c", "init.defaultBranch=main"]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ, CRAV1_NO_HOST_LOOKUP="1")
    return subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          encoding="utf-8", check=False, cwd=cwd, env=env)


def js(script: Path, *args: str, cwd: Path | None = None) -> dict:
    proc = run(script, *args, cwd=cwd)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"exit {proc.returncode}\n{proc.stderr}\n{proc.stdout}") from exc


def g(repo: Path, *args: str) -> str:
    return subprocess.run(GIT + ["-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="kit1220-"))


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# ---------- walk and ready-check endings (Thomas's items 1 to 5) ----------

class WaitingLinesNameTheRealThing(unittest.TestCase):
    def setUp(self):
        self.wp = load(WALK_PROGRESS, "wp1220_wait")

    def test_own_pull_request_is_named(self):
        rows = [{"task": "T5", "merge_wait": {"pr": 85, "branch": "feature/some-feature"}},
                {"task": "T6", "merge_wait": {"pr": 85, "branch": "feature/some-feature"}}]
        self.assertEqual(self.wp.merge_wait_lines(rows), ["Waiting: PR 85 to merge, then T5 and T6 are ticked."])

    def test_merged_pull_request_is_never_a_wait(self):
        rows = [{"task": "T5", "merge_wait": {"pr": 85, "branch": "feature/some-feature"}}]
        self.assertEqual(self.wp.merge_wait_lines(rows, merged=[85]), [])

    def test_branch_with_no_pull_request_yet(self):
        rows = [{"task": "T7", "merge_wait": {"pr": None, "branch": "feature/some-feature"}}]
        self.assertEqual(self.wp.merge_wait_lines(rows),
                         ["Waiting: feature/some-feature (no pull request yet) to merge, then T7 is ticked."])

    def test_prose_pull_request_is_not_a_wait(self):
        bm = load(BUILD_MAP, "bm1220_prose")
        tasks = [
            {"id": 3, "done": True, "rest": " Deploy the config after PR 73 is deployed", "deps": []},
            {"id": 4, "done": False, "rest": " Use the config (after: T3)", "deps": [3]},
        ]
        self.assertEqual(bm.dependency_open_prs(tasks), {})
        self.assertEqual(bm.task_pr_notes("Deploy after PR 73 is deployed"), [])
        self.assertEqual(bm.task_pr_notes("Store it (PR 71)"), [71])
        self.assertEqual(bm.task_pr_notes("Store it (PR 71, merged)"), [71])
        # The kit's own note still holds the next task while it is open.
        tasks[0]["rest"] = " Deploy the config (PR 73)"
        self.assertEqual(bm.dependency_open_prs(tasks), {4: 73})


class ClaimWarningsStayQuiet(unittest.TestCase):
    def setUp(self):
        self.cm = load(CLAIMS, "claims1220")

    def claim(self, tasks):
        return {"tasks": tasks, "user": "person A", "since_date": "2026-11-20", "stale": True, "age_days": 13}

    def test_merge_only_claims_get_one_short_line(self):
        out = self.cm.age_warnings([self.claim(["T23", "T24"]), self.claim(["T25"])], 3, set(),
                                   waiting_merge={"T23", "T24", "T25"})
        self.assertEqual(out, ["T23, T24 and T25 are verified and only wait on a merge."])

    def test_stuck_claim_keeps_its_warning_with_plural_verbs(self):
        out = self.cm.age_warnings([self.claim(["T23", "T24", "T25"])], 3, set(), waiting_merge={"T30"})
        self.assertEqual(len(out), 1)
        self.assertIn("Warning: T23, T24 and T25 have been in progress by person A", out[0])
        self.assertIn("They are not cleared", out[0])

    def test_single_task_stays_singular(self):
        out = self.cm.age_warnings([self.claim(["T9"])], 3, set())
        self.assertIn("Warning: T9 has been in progress", out[0])

    def test_claims_list_reads_merge_waits_from_files(self):
        root = tmpdir() / "orders-api"
        write(root / "verify.md", "| Task | Check | Status |\n| --- | --- | --- |\n"
                                  "| T23 | unit | Implemented, verified, tick pending |\n")
        write(root / "build-progress" / "feature--some-feature.md",
              "# Build progress\n\nTasks: T24\n\n- Step: build T24\n  Result: done\n\n- Step: wait-merge\n  Result: waiting (PR 9)\n")
        self.assertEqual(self.cm.merge_waiting_ids(root), {"T23", "T24"})

    def test_branch_names_compare_without_origin(self):
        self.assertTrue(self.cm.same_branch("origin/feature/some-feature", "feature/some-feature"))
        self.assertTrue(self.cm.is_own({"user": "person A", "branch": "`feature/some-feature`"}, "person A",
                                       "refs/heads/feature/some-feature"))


class ShortHeldList(unittest.TestCase):
    def setUp(self):
        self.bm = load(BUILD_MAP, "bm1220_short")

    def test_first_clause_without_system_checks(self):
        title = ("Drop the audit table (manual, prod, owner: person A); run the contoso check first, "
                 "then confirm with partner A")
        self.assertEqual(self.bm.short_title(title), "Drop the audit table")

    def test_long_clause_is_cut_at_a_word_and_never_ends_on_and(self):
        title = "Separate the keys for orders, billing, audit, receipts, payments, refunds and the contoso partner feed and more"
        short = self.bm.short_title(title)
        self.assertLessEqual(len(short), 80)
        self.assertFalse(short.endswith(" and"))
        self.assertTrue(title.startswith(short))

    def test_held_entry_is_id_and_short_title(self):
        task = {"id": 5, "full": "Store a retried order once; with the retry note and the system checks (AC1)", "done": False}
        built = {"branches": [{"name": "feature/some-feature", "tasks": [task], "wave": 1}]}
        rows = [{"task": "T5", "bucket": "waiting", "reason": "waits for PR 9 to merge"}]
        held = "\n".join(self.bm.report_by_branch(built, rows)["held_lines"])
        self.assertIn("  - Store a retried order once (T5) — waits for PR 9 to merge", held)
        self.assertNotIn("system checks", held)


class LeadLineGrammar(unittest.TestCase):
    def setUp(self):
        self.bw = load(BUILD_WALK, "bw1220_lead")

    def state(self, ids, pr=5):
        return {"branch": "feature/some-feature", "pr": pr, "tasks": [{"id": i, "title": ""} for i in ids]}

    def test_pull_request_stays_singular(self):
        self.assertEqual(self.bw.lead_for("merge-pr", self.state([21, 19])),
                         "PR 5 is open for T21 and T19, and its merge is next.")

    def test_task_list_takes_plural_verbs(self):
        self.assertEqual(self.bw.lead_for("wait-merge", self.state([43, 47], 73)),
                         "T43 and T47 are pushed to PR 73 and wait for its merge.")
        self.assertEqual(self.bw.lead_for("wait-merge", self.state([43], 73)),
                         "T43 is pushed to PR 73 and waits for its merge.")


TASKS_MERGED_WAIT = """# Tasks: orders-api

- [x] T1 Store a retried order once (PR 73, merged) (branch: feature/some-feature)
- [ ] T2 Show the retry note (after: PR 73) (branch: feature/other-feature)
- [ ] T3 Mention the receipts (branch: feature/other-feature), see the notes on PR 73 for context
"""


class MergedWaitIsMet(unittest.TestCase):
    def setUp(self):
        self.wp = load(WALK_PROGRESS, "wp1220_stale")

    def test_merged_pr_wait_is_stale_and_offered_for_clearing(self):
        root = write(tmpdir() / "orders-api" / "tasks.md", TASKS_MERGED_WAIT).parent
        found = self.wp.stale_waits(root, {"merged": [73]})
        self.assertEqual([(item["task"], item.get("pr")) for item in found], [("T2", 73)])
        card = found[0]["card"]
        self.assertGreaterEqual(len(card["options"]), 2)
        self.assertIn("tasks.md", card["options"][0])
        # The prose mention on T3 is not a wait.
        self.assertNotIn("T3", [item["task"] for item in found])

    def test_open_pr_wait_is_not_stale(self):
        root = write(tmpdir() / "orders-api" / "tasks.md", TASKS_MERGED_WAIT).parent
        self.assertEqual(self.wp.stale_waits(root, {"merged": []}), [])

    def test_merged_wait_does_not_hold(self):
        bm = load(BUILD_MAP, "bm1220_hold")
        tasks = [{"id": 2, "done": False, "rest": " Show the retry note (after: PR 73)"},
                 {"id": 3, "done": False, "rest": " Mention it, see PR 73 for context"}]
        self.assertEqual(bm.after_pr_holds(tasks, host_merged=[73]), {})
        self.assertEqual(bm.after_pr_holds(tasks, host_merged=[]), {2: 73})

    def test_clear_wait_preview_then_yes(self):
        root = write(tmpdir() / "orders-api" / "tasks.md", TASKS_MERGED_WAIT).parent
        preview = js(WALK_PROGRESS, "clear-wait", "--root", str(root), "--task", "T2", "--pr", "73")
        self.assertTrue(preview["needs_yes"])
        self.assertIn("Shown here only, nothing is written", preview["line"])
        self.assertIn("(after: PR 73)", (root / "tasks.md").read_text(encoding="utf-8"))
        done = js(WALK_PROGRESS, "clear-wait", "--root", str(root), "--task", "T2", "--pr", "73", "--yes")
        self.assertTrue(done["changed"])
        text = (root / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] T2 Show the retry note (branch: feature/other-feature)", text)
        self.assertIn("see the notes on PR 73 for context", text)

    def test_clear_keeps_other_waits(self):
        text = "- [ ] T4 Ship it (after: T2, PR 73) (branch: feature/x)\n"
        self.assertEqual(self.wp.clear_wait_text(text, "T4", 73), "- [ ] T4 Ship it (after: T2) (branch: feature/x)\n")

    def test_branch_merged_into_base(self):
        repo = tmpdir() / "code"
        repo.mkdir()
        g(repo, "init", "-q")
        write(repo / "a.txt", "a\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "base")
        g(repo, "branch", "develop")
        g(repo, "checkout", "-qb", "feature/some-feature")
        write(repo / "b.txt", "b\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "work")
        self.assertFalse(self.wp.branch_merged(repo, "feature/some-feature", "develop"))
        g(repo, "checkout", "-q", "develop")
        g(repo, "merge", "-q", "--no-ff", "--no-edit", "feature/some-feature")
        self.assertTrue(self.wp.branch_merged(repo, "feature/some-feature", "develop"))
        root = write(tmpdir() / "orders-api" / "tasks.md",
                     "- [ ] T8 Use the work (after: feature/some-feature)\n").parent
        found = self.wp.stale_waits(root, {}, code_repo=repo, base="develop")
        self.assertEqual([(i["task"], i.get("branch")) for i in found], [("T8", "feature/some-feature")])


class MergedWaitEndToEnd(unittest.TestCase):
    """The real case: a task held on a pull request merged two weeks earlier."""

    def test_recorded_merge_meets_the_wait_and_prose_does_not_block(self):
        repo = tmpdir()
        subprocess.run(GIT + ["init", "-q", str(repo)], check=True)
        root = repo / "docs/specs/orders-api"
        write(root / "spec.md", "# Orders API\n\n## Acceptance\n\n- AC1 Store a retried order once.\n- AC2 Show the retry note.\n")
        write(root / "plan.md", "# Plan: orders-api\n\n## Steps\n\n1. **Store.** Store a retried order once.\n")
        write(root / "tasks.md", "# Tasks: orders-api\n\n"
              "- [x] T1 Store a retried order once (spec: AC1) (PR 73, merged) (branch: feature/some-feature)\n"
              "- [ ] T2 Show the retry note (spec: AC2) (after: PR 73) (branch: feature/other-feature)\n")
        out = js(WALK_PROGRESS, "readiness", "--root", str(root), "--skip-sync", "--full")
        self.assertIn(73, out["pr_state"]["merged"])
        self.assertIn("T2", out["can_start"])
        self.assertNotIn("T2", out["held"])
        self.assertEqual([(i["task"], i["pr"]) for i in out["stale_waits"]], [("T2", 73)])
        self.assertIn("Met: T2 waits for PR 73, already merged", out["ending"])

    def test_recorded_merge_mark_only(self):
        wp = load(WALK_PROGRESS, "wp1220_rec")
        root = write(tmpdir() / "orders-api" / "tasks.md",
                     "- [x] T1 Store (PR 73, merged)\n- [x] T2 Note (PR 74) merged\n"
                     "- [ ] T3 Later, PR 75 is merged into develop\n").parent
        self.assertEqual(wp.recorded_merged_prs(root), [73, 74])


class ReadinessPerBranch(unittest.TestCase):
    def setUp(self):
        self.wp = load(WALK_PROGRESS, "wp1220_branch")

    def test_can_start_per_branch(self):
        rows = [{"task": "T1", "bucket": "ready", "task_branch": "feature/some-feature"},
                {"task": "T2", "bucket": "ready", "task_branch": "feature/other-feature"},
                {"task": "T3", "bucket": "ready", "claim": {"branch": "origin/feature/some-feature"}}]
        report = {"ready_branches": [{"branch": "feature/some-feature", "tasks": [{"id": "T4"}]}]}
        got = self.wp.branch_can_start(rows, report, "feature/some-feature", ["T1", "T2", "T3", "T4"])
        self.assertEqual(got, ["T1", "T3", "T4"])

    def test_lead_is_about_the_walked_branch(self):
        lead = self.wp.branch_lead([], "feature/some-feature", ["T1", "T3"])
        self.assertEqual(lead, "On feature/some-feature: T1 and T3 can start now.")
        self.assertNotIn("person B", lead)
        self.assertEqual(self.wp.branch_lead([], "feature/some-feature", []),
                         "On feature/some-feature: nothing can start now.")


# ---------- session review findings F1 to F8 ----------

PROGRESS = """# Build progress

Walk: build-walk
Slice: docs/specs/orders-api/
Branch: feature/some-feature
Owner: self
Tasks: Store a retried order once (T1)
Cut from: develop
Merge list: none

- Step: build T1
  Done: 2026-12-01T10:00:00+01:00
  Result: done

- Step: verify
  Done: 2026-12-01T10:10:00+01:00
  Result: done

- Step: commit
  Done: 2026-12-01T10:20:00+01:00
  Result: done
"""
OPEN_PR = """
- Step: open-pr
  Done: 2026-12-01T10:30:00+01:00
  Result: done (PR 41)
"""
MERGE_BASE = """
- Step: merge-base
  Done: 2026-12-01T10:40:00+01:00
  Result: done
"""


class F1MergeOnlyWhenAllBuilt(unittest.TestCase):
    def setUp(self):
        self.bw = load(BUILD_WALK, "bw1220_f1")

    def folder(self, tasks: str, progress: str) -> Path:
        root = tmpdir() / "orders-api"
        write(root / "tasks.md", tasks)
        write(root / "build-progress" / "feature--some-feature.md", progress)
        return root

    def test_unbuilt_task_is_next_not_the_merge(self):
        tasks = ("- [ ] T1 Store a retried order once (branch: feature/some-feature)\n"
                 "- [ ] T2 Show the retry note (branch: feature/some-feature)\n")
        state = self.bw.state_from_files(self.folder(tasks, PROGRESS + OPEN_PR + MERGE_BASE), "feature/some-feature")
        self.assertEqual(state["phase"], "build")
        self.assertEqual([t["id"] for t in state["tasks"]], ["T2"])

    def test_no_pull_request_means_open_pr(self):
        tasks = "- [ ] T1 Store a retried order once (branch: feature/some-feature)\n"
        state = self.bw.state_from_files(self.folder(tasks, PROGRESS + MERGE_BASE), "feature/some-feature")
        self.assertEqual(state["phase"], "open-pr")

    def test_all_built_with_pull_request_is_the_merge(self):
        tasks = "- [ ] T1 Store a retried order once (branch: feature/some-feature)\n"
        state = self.bw.state_from_files(self.folder(tasks, PROGRESS + OPEN_PR + MERGE_BASE), "feature/some-feature")
        self.assertEqual(state["phase"], "merge-pr")


class F2PushMergesOtherSlices(unittest.TestCase):
    def setUp(self):
        self.rs = load(REPO_SYNC, "rs1220_f2")
        base = tmpdir()
        self.origin = base / "origin.git"
        subprocess.run(GIT + ["init", "-q", "--bare", str(self.origin)], check=True)
        self.a, self.b = base / "a", base / "b"
        subprocess.run(GIT + ["clone", "-q", str(self.origin), str(self.a)], check=True, capture_output=True)
        write(self.a / "docs/specs/orders-api/spec.md", "# Orders\n")
        write(self.a / "docs/specs/billing/spec.md", "# Billing\n")
        g(self.a, "add", "-A")
        g(self.a, "commit", "-qm", "start")
        g(self.a, "push", "-q", "-u", "origin", "main")
        subprocess.run(GIT + ["clone", "-q", str(self.origin), str(self.b)], check=True, capture_output=True)
        for repo in (self.a, self.b):
            g(repo, "config", "user.name", "person A")
            g(repo, "config", "user.email", "a@example.com")

    def commit(self, repo: Path, rel: str, text: str):
        write(repo / rel, text)
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", f"change {rel}")

    def test_other_slice_commits_are_merged_and_pushed(self):
        self.commit(self.b, "docs/specs/billing/spec.md", "# Billing\n\nMore.\n")
        g(self.b, "push", "-q")
        self.commit(self.a, "docs/specs/orders-api/walk.md", "walk\n")
        out = self.rs.push_other_slices(self.a, self.a / "docs/specs/orders-api", "main")
        self.assertTrue(out["pushed"], out)
        self.assertTrue(out["merged"])
        self.assertIn("this slice is unchanged", out["line"])
        parents = g(self.a, "log", "-1", "--format=%P").split()
        self.assertEqual(len(parents), 2, "a merge commit, never a rebase")

    def test_this_slice_commits_stop(self):
        self.commit(self.b, "docs/specs/orders-api/spec.md", "# Orders\n\nChanged.\n")
        g(self.b, "push", "-q")
        self.commit(self.a, "docs/specs/orders-api/walk.md", "walk\n")
        out = self.rs.push_other_slices(self.a, self.a / "docs/specs/orders-api", "main")
        self.assertFalse(out["pushed"])
        self.assertTrue(out["stop"])
        self.assertIn("docs/specs/orders-api/spec.md", out["touches_slice"])


class F3CodeBehindNamedBranch(unittest.TestCase):
    def test_named_branch_is_compared(self):
        base = tmpdir()
        origin = base / "origin.git"
        subprocess.run(GIT + ["init", "-q", "--bare", str(origin)], check=True)
        a, b = base / "a", base / "b"
        subprocess.run(GIT + ["clone", "-q", str(origin), str(a)], check=True, capture_output=True)
        write(a / "x.txt", "x\n")
        g(a, "add", "-A")
        g(a, "commit", "-qm", "x")
        g(a, "push", "-q", "-u", "origin", "main")
        g(a, "checkout", "-qb", "feature/some-feature")
        g(a, "push", "-q", "-u", "origin", "feature/some-feature")
        subprocess.run(GIT + ["clone", "-q", "-b", "feature/some-feature", str(origin), str(b)], check=True, capture_output=True)
        write(b / "y.txt", "y\n")
        g(b, "add", "-A")
        g(b, "commit", "-qm", "y")
        g(b, "push", "-q")
        g(a, "checkout", "-q", "main")  # the checked-out branch is in step
        out = js(REPO_SYNC, "code-behind", "--repo", str(a), "--branch", "feature/some-feature")
        self.assertEqual(out["branch"], "feature/some-feature")
        self.assertEqual(out["state"], "behind")
        self.assertEqual(out["compared"], "named")
        done = js(REPO_SYNC, "code-behind", "--repo", str(a), "--branch", "feature/some-feature", "--yes")
        self.assertTrue(done.get("fast_forwarded"), done)
        self.assertEqual(g(a, "rev-parse", "feature/some-feature"), g(a, "rev-parse", "origin/feature/some-feature"))
        self.assertEqual(g(a, "rev-parse", "--abbrev-ref", "HEAD"), "main")


class F4GetEverywhere(unittest.TestCase):
    def test_pr_common_get(self):
        proc = run(PR_COMMON, "host", "--remote-url", "https://github.com/contoso/orders", "--get", "host")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "github")

    def test_branch_run_get(self):
        proc = run(BRANCH_RUN, "parse", "--args", "", "--get", "ok")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "true")

    def test_code_behind_get(self):
        repo = tmpdir()
        proc = run(REPO_SYNC, "code-behind", "--repo", str(repo), "--no-fetch", "--get", "state")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "no-repo")

    def test_pop_get_takes_the_field_anywhere(self):
        rs = load(REPO_SYNC, "rs1220_f4")
        self.assertEqual(rs.pop_get(["status", "--get", "sync.line", "--repo", "x"]),
                         (["status", "--repo", "x"], "sync.line"))
        self.assertEqual(rs.pop_get(["status", "--get=state"]), (["status"], "state"))


class F5WalkPullRequestPreview(unittest.TestCase):
    def test_branch_run_shows_the_draft_before_opening(self):
        # 1.222.0: the branch run is split by step; the stop before the merge is branch-run-merge.md.
        text = (SK / "crav1-build-walk/references/branch-run-merge.md").read_text(encoding="utf-8")
        self.assertIn("show the exact title and body", text)
        self.assertIn("write-destinations.md", text)
        self.assertIn("**Change something**", text)


class F6WorkItemPickSaved(unittest.TestCase):
    WORK_ITEMS = ("# Work items\n\nWork item: 52 — October billing\n"
                  "Work item: 53 — Receipts\n")

    def test_answer_is_saved_and_used(self):
        folder = tmpdir() / "orders-api"
        write(folder / "work-item.md", self.WORK_ITEMS)
        write(folder / "tasks.md", "# Tasks\n\n- [ ] T3 Store it\n- [ ] T4 Show it\n")
        progress = write(folder / "build-progress" / "feature--some-feature.md", "# Build progress\n\nBranch: feature/some-feature\n")
        asked = js(PICK, "--file", str(folder / "work-item.md"), "--task", "T3", "--progress", str(progress))
        self.assertEqual(asked["status"], "ask")
        self.assertIn("--remember <id or none> --yes", asked["remember_command"])
        both = js(PICK, "--file", str(folder / "work-item.md"), "--task", "T3", "--progress", str(progress),
                  "--remember", "52 - October billing", "--yes")
        self.assertEqual(both["status"], "one")
        self.assertEqual(both["remembered"]["value"], "52")
        self.assertIn("Work item answer: 52", progress.read_text(encoding="utf-8"))
        again = js(PICK, "--file", str(folder / "work-item.md"), "--task", "T4", "--progress", str(progress))
        self.assertEqual(again["status"], "one")
        self.assertEqual(again["from"], "this run's earlier answer")


class F8TickOnlyCleanExit(unittest.TestCase):
    def test_not_tick_only_exits_zero(self):
        folder = write(tmpdir() / "orders-api" / "tasks.md", "# Tasks\n\n- [ ] T3 Not built yet\n").parent
        proc = run(TICK, "--root", str(folder), "T3")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["code"], "not-tick-only")
        self.assertTrue(out["ok"])


# ---------- A: write destinations ----------

class A_Destinations(unittest.TestCase):
    def setUp(self):
        self.d = load(DEST, "dest1220")

    def test_phrases_name_what_where_and_who(self):
        self.assertEqual(self.d.line("file", "specs/orders-api/plan.md"),
                         "Writes to `specs/orders-api/plan.md` (specs repo, only you until you push).")
        self.assertEqual(self.d.line("comment", "71"), "Posts a comment on pull request 71 (the team sees it).")
        self.assertEqual(self.d.line("chat"), "Shown here only, nothing is written.")

    def test_commit_and_push_stay_distinct(self):
        self.assertIn("not pushed", self.d.line("commit", "feature/some-feature"))
        self.assertIn("origin", self.d.line("push", "feature/some-feature"))
        self.assertNotIn("origin", self.d.line("commit", "feature/some-feature"))

    def test_option_names_the_destination(self):
        self.assertEqual(self.d.option("file", "docs/specs/orders-api/tasks.md"), "Yes, write to tasks.md")

    def test_written_line_lists_every_place(self):
        out = js(DEST, "written", "--entry", "file:docs/specs/orders-api/tasks.md", "--entry", "comment:71", "--json")
        self.assertEqual(out["line"], "Written: `docs/specs/orders-api/tasks.md` (specs repo, only you until you push); "
                                      "a comment on pull request 71 (the team sees it).")
        self.assertEqual(out["who"], "the team")
        self.assertEqual(run(DEST, "written").stdout.strip(), "Written: nothing; shown here only.")

    def test_shared_ending_prints_written_last(self):
        helper = load(SK / "crav1-tasks-ready-to-build/scripts/run_ending.py", "run_ending1220")
        text = helper.compose("The spec changed.", [("Tighten the spec:", "/crav1-tighten-spec orders-api")],
                              uncommitted=1, written=["file:docs/specs/orders-api/spec.md", "commit:feature/some-feature"])
        lines = text.strip().split("\n")
        self.assertTrue(lines[0].startswith("Run next:"))
        self.assertEqual(lines[-1], "Written: `docs/specs/orders-api/spec.md` (specs repo, only you until you push); "
                                    "a local commit on feature/some-feature (not pushed, only you).")
        self.assertIn("Written: nothing; shown here only.", helper.compose("nothing needed now.", written=[]))
        self.assertNotIn("Written:", helper.compose("nothing needed now."))

    def test_unknown_kind_is_a_usage_error(self):
        self.assertEqual(run(DEST, "line", "--kind", "fax").returncode, 2)

    def test_reference_is_shipped(self):
        for base in (DOCS / "reference", SK / "crav1-docs/reference", ROOT / ".claude/skills/crav1-docs/reference"):
            self.assertTrue((base / "write-destinations.md").is_file(), base)


class A_DestinationLint(unittest.TestCase):
    def setUp(self):
        self.kl = load(ROOT / "scripts/kit-lint.py", "kitlint1220")

    def test_write_card_without_destination_fails(self):
        hits = self.kl.card_hits("Save the changes?", [("Yes", "go ahead with the change now"), ("Not now", "nothing changes at all")])
        self.assertTrue(any("does not say where it lands" in h for h in hits), hits)

    def test_write_card_with_destination_passes(self):
        hits = self.kl.card_hits("Write the plan?", [("Yes, write to plan.md", "writes the steps to plan.md in the specs repo"),
                                                    ("Not now", "nothing is written at all")])
        self.assertEqual(hits, [])

    def test_post_card_names_the_pull_request(self):
        hits = self.kl.card_hits("Post this comment?", [("Post it", "post the text exactly as shown on pull request 71"),
                                                       ("Not now", "post nothing and keep the draft")])
        self.assertEqual(hits, [])


# ---------- B: two options, always ----------

class B_TwoOptions(unittest.TestCase):
    def setUp(self):
        self.kl = load(ROOT / "scripts/kit-lint.py", "kitlint1220b")

    def test_one_option_card_fails(self):
        hits = self.kl.card_hits("Keep the queue?", [("Keep it", "the queue stays as it is now")])
        self.assertTrue(any("one option" in h for h in hits), hits)

    def test_skill_text_has_no_one_option_card(self):
        problems = [p for p in self.kl.card_wording_problems(str(ROOT)) if "one option" in p]
        self.assertEqual(problems, [])

    def test_no_script_prints_a_one_option_card(self):
        found = []
        for path in sorted(SK.glob("crav1-*/scripts/*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Dict):
                    continue
                for key, value in zip(node.keys, node.values):
                    if (isinstance(key, ast.Constant) and key.value in ("options", "words")
                            and isinstance(value, (ast.List, ast.Tuple)) and len(value.elts) == 1):
                        found.append(f"{path.relative_to(SK)}:{node.lineno}")
        self.assertEqual(found, [])

    def test_rule_is_written_down(self):
        cards = (DOCS / "reference/question-cards.md").read_text(encoding="utf-8")
        self.assertIn("## Two options, always (1.220.0)", cards)
        self.assertIn("never skipped", cards)
        rules = (DOCS / "reference/standing-rules.md").read_text(encoding="utf-8")
        self.assertIn("never skipped for having one choice", rules)
        mdc = (ROOT / ".cursor/rules/crav1.mdc").read_text(encoding="utf-8")
        self.assertIn("2 to 4", mdc)

    def test_closing_yes_skills_name_two_options(self):
        self.assertIn("at least two options", (SK / "crav1-design-ui/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("**Not now**", (SK / "crav1-model-data/references/manual-flow.md").read_text(encoding="utf-8"))
        self.assertIn("**Not now**", (SK / "crav1-open-pr/references/existing-pr.md").read_text(encoding="utf-8"))


# ---------- C: questions asked of you ----------

SOURCE_EN = """Hi team,

Can you confirm the cut-off time for contoso orders?
@person B, could you share the queue name?
> Did you see the old mail?
Partner A asked whether the retry is safe? We think so.
"""
SOURCE_DE = """Hallo,

kannst du bitte die Uhrzeit für den Abschluss bestätigen? Wir brauchen das und die Liste.
"""


class C_AskedOfYou(unittest.TestCase):
    def setUp(self):
        self.ask = load(ASKED, "asked1220")

    def test_finds_questions_to_you_only(self):
        out = self.ask.detect(SOURCE_EN, "person A")
        self.assertEqual([h["question"] for h in out["asked"]], ["Can you confirm the cut-off time for contoso orders?"])
        self.assertEqual(out["line"], "Asked of you: 1 question in the source.")

    def test_your_name_counts(self):
        out = self.ask.detect("@person A, what is the queue name?\n", "person A")
        self.assertEqual(out["count"], 1)

    def test_card_has_two_options_and_never_sends(self):
        hit = self.ask.detect(SOURCE_EN, "person A")["asked"][0]
        options = hit["card"]["options"]
        self.assertEqual(len(options), 2)
        self.assertIn("(Recommended)", options[0])
        self.assertIn("never sent", options[0])
        self.assertEqual(hit["card"]["question"].count("?"), 1)

    def test_source_language_is_kept(self):
        out = self.ask.detect(SOURCE_DE, "person A")
        self.assertEqual(out["language"], "de")
        self.assertEqual(out["count"], 1)
        self.assertIn("German", out["asked"][0]["card"]["options"][0])

    def test_ending_lists_asked_of_you_and_written(self):
        folder = tmpdir()
        source = write(folder / "mail.md", SOURCE_EN)
        detect = folder / "asked.json"
        detect.write_text(run(ASKED, "detect", "--source", str(source), "--user", "person A").stdout, encoding="utf-8")
        out = js(ADD_ENDING, "--slug", "orders-api", "--changed", "--asked-of-you", str(detect),
                 "--written", "file:docs/specs/orders-api/spec.md")
        ending = out["ending"]
        self.assertTrue(ending.startswith("Run next:"))
        self.assertIn('Asked of you:\n1. "Can you confirm the cut-off time for contoso orders?" (line 3)', ending)
        self.assertTrue(ending.endswith("Written: `docs/specs/orders-api/spec.md` (specs repo, only you until you push)."))
        self.assertEqual(len(out["cards"]), 1)

    def test_logic_lives_in_a_branch_reference(self):
        skill = (SK / "crav1-add-to-spec/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("read `references/asked-of-you.md` only when it finds one", skill)
        ref = (SK / "crav1-add-to-spec/references/asked-of-you.md").read_text(encoding="utf-8")
        self.assertIn("never sent", ref)
        self.assertIn("ask draft", ref)


# ---------- D: pull request follow-ups reach the spec and plan ----------

NOTE = """---
title: PR 71 orders-api
kind: pr
used_by: [orders-api]
---

## PR record

- Point: src/orders/audit.py:12 | open | person A | thread 104 | Restructure the audit write path
- Point: general | follow-up | person A | thread 105; in spec orders-api 2026-11-30 | Already taken in
- Point: general | follow-up | person A | thread 106 | Rename the queue later
"""


class D_FollowUpsToSpec(unittest.TestCase):
    def setUp(self):
        self.pc = load(PR_COMMON, "pc1220")

    def test_follow_up_that_changes_code_is_tagged_to_spec(self):
        line = "- Point: src/orders/audit.py:12 | open | person A | thread 104 | Restructure the audit write path"
        self.assertEqual(self.pc.mark_follow_up(line, changes_code=True),
                         "- Point: src/orders/audit.py:12 | follow-up | person A | thread 104; to spec | Restructure the audit write path")
        self.assertNotIn("to spec", self.pc.mark_follow_up(line, changes_code=False))

    def test_pr_points_follow_up_plans_then_writes(self):
        repo = tmpdir()
        note = write(repo / "docs/notes/2026-12/2026-12-03-pr-orders-api-71.md", NOTE)
        planned = js(PR_POINTS, "follow-up", "--note", str(note), "--thread", "104", "--changes-code")
        self.assertEqual(planned["status"], "planned")
        self.assertIn("| open |", note.read_text(encoding="utf-8"))
        written = js(PR_POINTS, "follow-up", "--note", str(note), "--thread", "104", "--changes-code", "--yes")
        self.assertEqual(written["status"], "written")
        self.assertIn("thread 104; to spec | Restructure", note.read_text(encoding="utf-8"))

    def test_pending_lists_follow_ups_not_in_spec(self):
        repo = tmpdir()
        (repo / ".git").mkdir()
        write(repo / "docs/specs/orders-api/spec.md", "# Orders\n\n- Branch: feature/some-feature (PR 71)\n")
        write(repo / "docs/notes/2026-12/2026-12-03-pr-orders-api-71.md", NOTE)
        out = js(PR_POINTS, "pending", "--root", str(repo), "--slug", "orders-api")
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["notes"][0]["points"][0]["text"], "Rename the queue later")
        self.assertEqual(out["commands"], ["/crav1-add-to-spec pr71 candidates"])
        self.assertIn("Warning: the notes for pull request 71 hold 1 follow-up point not yet in this spec", out["line"])
        empty = js(PR_POINTS, "pending", "--root", str(repo), "--slug", "billing")
        self.assertEqual(empty["count"], 0)
        self.assertIsNone(empty["line"])

    def test_pr_status_names_add_to_spec_first(self):
        offers = (SK / "crav1-pr-status/references/offers.md").read_text(encoding="utf-8")
        self.assertIn("--changes-code", offers)
        self.assertIn("This is the same card, not a second one.", offers)
        output = (SK / "crav1-pr-status/references/output.md").read_text(encoding="utf-8")
        first = output.index("/crav1-add-to-spec pr<n> candidates` first")
        self.assertLess(first, output.index("`/crav1-ado-sync` second"))

    def test_tighten_spec_warns_through_a_reference(self):
        skill = (SK / "crav1-tighten-spec/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("read `references/pr-follow-ups.md` only when", skill)
        ref = (SK / "crav1-tighten-spec/references/pr-follow-ups.md").read_text(encoding="utf-8")
        self.assertIn("pr_points.py pending", ref)
        self.assertIn("/crav1-add-to-spec pr71 candidates", ref)


class NoRebaseAndRelease(unittest.TestCase):
    def test_new_text_never_says_rebase_as_an_instruction(self):
        for rel in ("docs/reference/write-destinations.md", ".cursor/skills/crav1/crav1-add-to-spec/references/asked-of-you.md",
                    ".cursor/skills/crav1/crav1-tighten-spec/references/pr-follow-ups.md"):
            self.assertNotIn("rebase", (ROOT / rel).read_text(encoding="utf-8").lower(), rel)

    def test_version_stamped(self):
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 220, 0))
        self.assertIn("\n## 1.220.0 (2026-12-03)\n", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
