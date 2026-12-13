"""1.218.0: fixes from a real-session review, plus one gap-and-fix path.

Synthetic fixtures only (contoso, feature/some-feature, partner A, person A).
No host or cloud is called: pipeline runs and approvals come from JSON files,
and the git repos are temporary.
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

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
DOCS = ROOT / "docs"
WALK_PROGRESS = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
BUILD_WALK = SK / "crav1-build-walk/scripts/build_walk.py"
BRANCH_RUN = SK / "crav1-build-walk/scripts/branch_run.py"
GIT = ["git", "-c", "user.name=person A", "-c", "user.email=a@example.com",
       "-c", "init.defaultBranch=main"]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(script: Path, *args: str, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    full_env = dict(os.environ)
    full_env.update(env or {})
    return subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True,
                          text=True, encoding="utf-8", check=False, cwd=cwd, env=full_env)


def js(script: Path, *args: str, cwd: Path | None = None, env: dict | None = None) -> dict:
    proc = run(script, *args, cwd=cwd, env=env)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"exit {proc.returncode}\n{proc.stderr}\n{proc.stdout}") from exc


def g(repo: Path, *args: str) -> str:
    return subprocess.run(GIT + ["-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="kit1218-"))


def read(rel: str) -> str:
    return (SK / rel).read_text(encoding="utf-8")


TASKS = """# Tasks

- [ ] T1 Add the orders note field (AC1)
- [ ] T2 Run the contoso migration (Runs live)
- [ ] T3 Show the note on the order page (AC2)
"""


class F1LiveYesStamp(unittest.TestCase):
    """A (live yes: …) note is progress: the tasks stamp does not change."""

    def setUp(self):
        self.wp = load(WALK_PROGRESS, "wp1218")

    def test_owner_strips_live_yes(self):
        rest = " Run the contoso migration (Runs live) (live yes: person A, 2026-11-30)"
        self.assertEqual(self.wp.task_progress_stripped(rest), " Run the contoso migration (Runs live)")

    def test_owner_strips_every_note(self):
        rest = " Add the field (live yes: person A, 2026-11-30) (PR 12, merged) (done)"
        self.assertEqual(self.wp.task_progress_stripped(rest), " Add the field")

    def test_walk_tasks_version_ignores_live_yes(self):
        marked = TASKS.replace("(Runs live)", "(Runs live) (live yes: person A, 2026-11-30)")
        before = self.wp.version_text(self.wp.normalize_text("tasks", TASKS))
        after = self.wp.version_text(self.wp.normalize_text("tasks", marked))
        self.assertEqual(before, after)

    def test_sentence_change_still_counts(self):
        edited = TASKS.replace("Run the contoso migration", "Run the contoso migration twice")
        self.assertNotEqual(self.wp.normalize_text("tasks", TASKS), self.wp.normalize_text("tasks", edited))

    def test_build_walk_and_branch_run_call_the_owner(self):
        bw = load(BUILD_WALK, "bw1218")
        br = load(BRANCH_RUN, "br1218")
        marked = TASKS.replace("(Runs live)", "(Runs live) (live yes: person A, 2026-11-30)")
        self.assertEqual(bw.tasks_hash(TASKS), bw.tasks_hash(marked))
        self.assertEqual(bw.tasks_hash(TASKS), self.wp.version_text(self.wp.normalize_text("tasks", marked)))
        line = "- [ ] T2 Run the contoso migration (Runs live)"
        self.assertEqual(br.task_stamp(line), br.task_stamp("- [x] T2 Run the contoso migration (Runs live)"
                                                             " (live yes: person A, 2026-11-30) (PR 4)"))
        self.assertNotIn("PROGRESS_NOTE", BRANCH_RUN.read_text(encoding="utf-8"))
        self.assertNotIn("LIVE_YES.sub(\"\", norm)", BUILD_WALK.read_text(encoding="utf-8"))


WALK_ENDING = SK / "crav1-tasks-ready-to-build/scripts/walk_ending.py"
VERIFY_TLDR = """# Verify

## TL;DR

| Status | Count | Tasks |
|--------|-------|-------|
| Implemented, verified | 1 | T1 |
| Implemented, verified, tick pending | 2 | T2, T3 |
| Not implemented | 1 | T4 |
"""


class F2VerifyResultLine(unittest.TestCase):
    """tick pending prints once, and the total counts each task once."""

    def setUp(self):
        self.we = load(WALK_ENDING, "we1218")

    def test_status_keys_unique(self):
        keys = [key for key, _label, _word in self.we.VERIFY_STATUSES]
        self.assertEqual(len(keys), len(set(keys)))

    def test_result_line_once(self):
        line = self.we.result_line(self.we.verify_counts(VERIFY_TLDR))
        # 1.222.0: verified first, and the tick-pending rows in words.
        self.assertEqual(line.count("waiting for their tick"), 1)
        self.assertEqual(line, "Result: 1 verified, 2 verified and waiting for their tick, 1 not implemented.")
        self.assertEqual(self.we.verify_total(self.we.verify_counts(VERIFY_TLDR)), 4)

    def test_old_label_still_reads_and_adds(self):
        text = VERIFY_TLDR + ""
        text = text.replace("| Not implemented | 1 | T4 |",
                            "| Implemented, verified on branch | 1 | T4 |")
        counts = self.we.verify_counts(text)
        self.assertEqual(counts["tick_pending"], 3)
        self.assertEqual(self.we.verify_total(counts), 4)
        self.assertEqual(self.we.status_key("Implemented, verified on branch"), "tick_pending")
        self.assertEqual(self.we.status_key("Implemented, verified"), "verified")


PIPELINE_RUN = SK / "crav1-merge-pr/scripts/pipeline_run.py"
VERIFY_PIPELINE_RUN = SK / "crav1-verify-build-against-spec/scripts/pipeline_run.py"
MERGE = "88c478c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6"
REPOS_MD = """# Repos

| Repo | Purpose | Status | URL | Merges into | Work items go to |
| --- | --- | --- | --- | --- | --- |
| orders-api | API | active | https://dev.azure.com/contoso/Orders/_git/orders-api | develop | |
"""


def specs_repo(repos: str = REPOS_MD) -> Path:
    root = tmpdir()
    (root / "docs/system").mkdir(parents=True)
    (root / "docs/system/repos.md").write_text(repos, encoding="utf-8")
    return root


def fixture(data: dict) -> str:
    path = tmpdir() / "az.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def build(run_id, sha, queued, status="inProgress", result=None, name="orders-ci"):
    return {"id": run_id, "buildNumber": f"20261203.{run_id}", "sourceVersion": sha, "queueTime": queued,
            "status": status, "result": result, "definition": {"name": name}}


class F3PipelineStarted(unittest.TestCase):
    """A run for the merge commit is matched by commit and queue time."""

    def started(self, data, *extra):
        return js(PIPELINE_RUN, "started", "--root", str(specs_repo()), "--commit", MERGE[:7],
                  "--branch", "develop", "--pipeline", "orders-ci", "--from-json", fixture(data), *extra)

    def test_match_by_commit_not_top_row(self):
        runs = [build(1, "aaaaaaa1111", "2026-12-03T10:05:00Z", "completed", "failed"),
                build(2, MERGE, "2026-12-03T10:01:00Z", "completed", "failed"),
                build(3, MERGE, "2026-12-03T10:04:00Z")]
        out = self.started({"runs": runs})
        self.assertEqual(out["run"], 3)
        self.assertEqual(out["state"], "running")
        self.assertFalse(out["failed"])
        # 1.221.0: the pipeline's name first, numbers in parentheses.
        self.assertEqual(out["line"], "orders-ci (run 3) for the merge (88c478c): running.")
        self.assertEqual(out["target"]["org"], "https://dev.azure.com/contoso")
        self.assertEqual(out["target"]["project"], "Orders")

    def test_missing_run_is_not_started_not_failed(self):
        out = self.started({"runs": [build(1, "bbbbbbb2222", "2026-12-03T10:05:00Z", "completed", "failed")]})
        self.assertEqual(out["state"], "not-started")
        self.assertFalse(out["failed"])
        self.assertIn("Not a failed check", out["line"])

    def test_no_login_is_unknown(self):
        out = self.started({"_error": "no-login"})
        self.assertEqual(out["state"], "unknown")
        self.assertFalse(out["failed"])
        self.assertIn("az has no login", out["line"])

    def test_failed_only_when_confirmed(self):
        out = self.started({"runs": [build(5, MERGE, "2026-12-03T10:05:00Z", "completed", "failed")]})
        self.assertEqual(out["state"], "failed")
        self.assertTrue(out["failed"])

    def test_other_pipeline_ignored(self):
        out = self.started({"runs": [build(5, MERGE, "2026-12-03T10:05:00Z", name="docs-ci")]})
        self.assertEqual(out["state"], "not-started")

    def test_verify_wrapper_runs_the_same_helper(self):
        out = js(VERIFY_PIPELINE_RUN, "started", "--root", str(specs_repo()), "--commit", MERGE,
                 "--from-json", fixture({"runs": [build(7, MERGE, "2026-12-03T10:05:00Z")]}))
        self.assertEqual(out["run"], 7)

    def test_docs_point_merge_and_verify_at_it(self):
        self.assertIn("references/pipeline-run.md", read("crav1-merge-pr/references/after-merge.md"))
        self.assertIn("pipeline_run.py started", read("crav1-merge-pr/references/after-merge.md"))
        self.assertIn("pipeline_run.py started", read("crav1-verify-build-against-spec/references/promotion.md"))


TIMELINE = {"records": [
    {"id": "s1", "type": "Stage", "name": "Build", "identifier": "build", "state": "completed",
     "result": "succeeded", "order": 1},
    {"id": "s2", "type": "Stage", "name": "Deploy to Test", "identifier": "deploy_test",
     "state": "inProgress", "order": 2},
    {"id": "c1", "type": "Checkpoint", "parentId": "s2", "state": "inProgress"},
    {"id": "a1", "type": "Checkpoint.Approval", "parentId": "c1", "state": "inProgress"},
]}


class F11PipelineRun(unittest.TestCase):
    """watch matches display names; approvals preflight; read-only enforced."""

    def setUp(self):
        self.root = str(specs_repo())

    def test_watch_stops_on_display_name(self):
        done = {"records": [dict(TIMELINE["records"][0]),
                            dict(TIMELINE["records"][1], state="completed", result="succeeded")]}
        data = {"run": build(9, MERGE, "2026-12-03T10:00:00Z"), "timeline": done}
        out = js(PIPELINE_RUN, "watch", "--root", self.root, "--run", "9", "--stop-on", "deploy to  test",
                 "--from-json", fixture(data))
        self.assertEqual(out["stop"], "stage Deploy to Test succeeded")

    def test_watch_identifier_is_not_the_name(self):
        data = {"run": build(9, MERGE, "2026-12-03T10:00:00Z"),
                "timeline": {"records": [TIMELINE["records"][0]]}}
        out = js(PIPELINE_RUN, "watch", "--root", self.root, "--run", "9", "--stop-on", "deploy_test",
                 "--from-json", fixture(data))
        self.assertIn("Stage names on this run: Build.", out["stop_on_unmatched"])

    def test_watch_stops_on_waiting_approval(self):
        data = {"run": build(9, MERGE, "2026-12-03T10:00:00Z"), "timeline": TIMELINE}
        out = js(PIPELINE_RUN, "watch", "--root", self.root, "--run", "9", "--stop-on", "Deploy to Prod",
                 "--from-json", fixture(data))
        self.assertEqual(out["stop"], "stage Deploy to Test waits for an approval")

    def approval(self, approver):
        return {"id": "ap1", "stageName": "Deploy to Test", "pipeline": {"owner": {"id": 9}},
                "steps": [{"assignedApprover": approver}],
                "_links": {"web": {"href": "https://dev.azure.com/contoso/Orders/_build/results?buildId=9"}}}

    def test_approvals_not_on_list(self):
        data = {"account": {"user": {"name": "person.a@contoso.com"}},
                "approvals": [self.approval({"displayName": "person B", "uniqueName": "person.b@contoso.com"})],
                "checks": [{"id": 4, "settings": {"approvers": [{"uniqueName": "person.a@contoso.com"}]}}]}
        out = js(PIPELINE_RUN, "approvals", "--root", self.root, "--run", "9", "--environment", "3",
                 "--from-json", fixture(data))
        self.assertEqual(out["state"], "not-on-list")
        self.assertIsNone(out["card"])
        self.assertIn("You are not on the approver list for Deploy to Test (person B)", out["line"])
        self.assertIn("fixed when the stage is created", out["line"])
        self.assertIn("added to the environment now", out["line"])

    def test_approvals_on_list_card_never_approves(self):
        data = {"account": {"user": {"name": "person.a@contoso.com"}},
                "approvals": [self.approval({"displayName": "person A", "uniqueName": "person.a@contoso.com"})]}
        out = js(PIPELINE_RUN, "approvals", "--root", self.root, "--run", "9", "--from-json", fixture(data))
        self.assertEqual(out["state"], "on-list")
        self.assertTrue(out["card"]["options"][0].endswith("(Recommended)"))
        self.assertIn("never approves", out["card"]["note"])

    def test_read_only_enforced(self):
        mod = load(PIPELINE_RUN, "pr1218")
        for bad in (["rest", "--method", "patch", "--url", "x"], ["pipelines", "run", "--id", "1"],
                    ["rest", "--method", "get", "--url", "x", "--body", "{}"],
                    ["rest", "--method", "get", "--url", "x", "--headers", "Authorization=Bearer x"],
                    ["rest", "--method", "get", "--method", "post", "--url", "x"]):
            with self.assertRaises(mod.ReadOnlyError):
                mod.check_read_only(bad)
        mod.check_read_only(["account", "show"])
        mod.check_read_only(["rest", "--method", "get", "--url", "https://dev.azure.com/contoso/Orders/_apis/x"])
        text = PIPELINE_RUN.read_text(encoding="utf-8")
        self.assertFalse('"--detect"' in text or "devops configure" in text.split('"""', 2)[2],
                         "pipeline_run.py must not detect or configure az defaults")

    def test_org_from_repos_md_or_args(self):
        two = REPOS_MD + "| billing | API | active | https://dev.azure.com/contoso/Billing/_git/billing | | |\n"
        root = str(specs_repo(two))
        out = js(PIPELINE_RUN, "started", "--root", root, "--commit", MERGE, "--from-json", fixture({"runs": []}))
        self.assertEqual(out["error"], "several-targets")
        out = js(PIPELINE_RUN, "started", "--root", root, "--repo", "billing", "--commit", MERGE,
                 "--from-json", fixture({"runs": []}))
        self.assertEqual(out["target"]["project"], "Billing")
        out = js(PIPELINE_RUN, "started", "--root", str(tmpdir()), "--org", "contoso", "--project", "Orders",
                 "--commit", MERGE, "--from-json", fixture({"runs": []}))
        self.assertEqual(out["target"]["org"], "https://dev.azure.com/contoso")


REPO_SYNC = SK / "crav1-build-walk/scripts/repo_sync.py"
READY_REPO_SYNC = SK / "crav1-tasks-ready-to-build/scripts/repo_sync.py"


def specs_pair(slugs=("orders-note", "billing-retry")) -> tuple[Path, Path, Path]:
    """A bare origin, the user's clone, and a second clone that pushes."""
    base = tmpdir()
    origin = base / "origin.git"
    subprocess.run(GIT + ["init", "-q", "--bare", str(origin)], check=True)
    seed = base / "seed"
    subprocess.run(GIT + ["init", "-q", str(seed)], check=True)
    for slug in slugs:
        folder = seed / "docs/specs" / slug
        folder.mkdir(parents=True)
        (folder / "spec.md").write_text(f"# {slug}\n", encoding="utf-8")
        (folder / "tasks.md").write_text(TASKS, encoding="utf-8")
    g(seed, "add", "-A")
    g(seed, "commit", "-q", "-m", "seed")
    g(seed, "remote", "add", "origin", str(origin))
    g(seed, "push", "-q", "-u", "origin", "main")
    mine = base / "mine"
    subprocess.run(GIT + ["clone", "-q", str(origin), str(mine)], check=True)
    return origin, mine, seed


def push_change(seed: Path, rel: str, subject: str) -> None:
    path = seed / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(path.read_text(encoding="utf-8") + "more\n" if path.exists() else "new\n", encoding="utf-8")
    g(seed, "add", "-A")
    g(seed, "commit", "-q", "-m", subject)
    g(seed, "push", "-q", "origin", "main")


GIT_ENV = {"GIT_AUTHOR_NAME": "person A", "GIT_AUTHOR_EMAIL": "a@example.com",
           "GIT_COMMITTER_NAME": "person A", "GIT_COMMITTER_EMAIL": "a@example.com"}


class F4PullOtherSlices(unittest.TestCase):
    """Behind with only other slices' changes pulls; this slice's changes stop."""

    def status(self, mine: Path, *extra: str, script: Path = REPO_SYNC):
        return run(script, "status", "--repo", str(mine / "docs/specs/orders-note"), "--pull-other-slices",
                   *extra, env=GIT_ENV)

    def test_other_slices_only_pulls(self):
        _origin, mine, seed = specs_pair()
        push_change(seed, "docs/specs/billing-retry/tasks.md", "Add T4 to billing retry")
        push_change(seed, "docs/specs/billing-retry/spec.md", "Tighten billing retry AC2")
        proc = self.status(mine)
        out = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertFalse(out["stop"])
        self.assertEqual(out["state"], "in-step")
        self.assertEqual(out["pulled"]["commits"], 2)
        self.assertEqual(out["pulled"]["slices"], ["billing-retry"])
        self.assertTrue(out["pulled_line"].startswith("Pulled 2 commits from origin/main (another slice: billing-retry)"))
        self.assertIn("this slice is unchanged", out["pulled_line"])
        self.assertEqual(g(mine, "rev-parse", "HEAD"), g(seed, "rev-parse", "HEAD"))

    def test_this_slice_stops(self):
        _origin, mine, seed = specs_pair()
        push_change(seed, "docs/specs/orders-note/tasks.md", "Split T3")
        before = g(mine, "rev-parse", "HEAD")
        proc = self.status(mine, script=READY_REPO_SYNC)
        out = json.loads(proc.stdout)
        self.assertTrue(out["stop"])
        self.assertEqual(out["touches_slice"], ["docs/specs/orders-note/tasks.md"])
        self.assertIn("change this slice", out["line"])
        self.assertIn("git pull --no-rebase", out["ending"])
        self.assertEqual(g(mine, "rev-parse", "HEAD"), before)

    def test_without_flag_still_stops(self):
        _origin, mine, seed = specs_pair()
        push_change(seed, "docs/specs/billing-retry/tasks.md", "Add T4")
        out = json.loads(run(REPO_SYNC, "status", "--repo", str(mine)).stdout)
        self.assertTrue(out["stop"])

    def test_get_field(self):
        _origin, mine, seed = specs_pair()
        proc = self.status(mine, "--get", "state")
        self.assertEqual(proc.stdout.strip(), "in-step")

    def test_ready_check_stop_has_no_zero_counts(self):
        _origin, mine, seed = specs_pair()
        push_change(seed, "docs/specs/orders-note/tasks.md", "Split T3")
        out = js(WALK_PROGRESS, "readiness", "--root", str(mine / "docs/specs/orders-note"), env=GIT_ENV)
        self.assertTrue(out["stop"])
        self.assertIsNone(out["counts"])
        self.assertIn("Not counted", out["counts_note"])
        self.assertNotIn("| Slice |", out["reply"])
        self.assertIn("behind origin/main", out["reply"])

    def test_ready_check_pulls_other_slices_and_says_so(self):
        _origin, mine, seed = specs_pair()
        push_change(seed, "docs/specs/billing-retry/tasks.md", "Add T4 to billing retry")
        out = js(WALK_PROGRESS, "readiness", "--root", str(mine / "docs/specs/orders-note"), env=GIT_ENV)
        self.assertFalse(out["stop"])
        self.assertIn("Pulled 1 commit", out["pulled_line"])
        self.assertTrue(out["reply"].startswith("Pulled 1 commit"))


class F5ReviewPacket(unittest.TestCase):
    """The spec range is capped to the section; the packet has a size budget."""

    def setUp(self):
        self.wp = load(WALK_PROGRESS, "wp1218p")

    def test_range_capped_deep_in_a_long_section(self):
        lines = ["# Spec", "", "## Acceptance"] + [f"- filler line {i} about contoso orders" for i in range(3000)]
        lines[2500] = "- AC77 the note shows on the order page"
        rng = self.wp._spec_range(lines, "the note shows on the order page")
        self.assertIsNotNone(rng)
        start, end = rng
        self.assertLessEqual(end - start + 1, self.wp.SECTION_MAX_LINES)
        self.assertLessEqual(start, 2501)
        self.assertGreaterEqual(end, 2501)

    def test_short_section_still_starts_at_heading(self):
        lines = ["# Spec", "## Acceptance", "- AC1 add the note", "- AC2 show the note", "## Out of scope", "- x"]
        self.assertEqual(self.wp._spec_range(lines, "show the note"), (2, 4))

    def write_slice(self, tasks: int, filler: int) -> Path:
        root = tmpdir()
        spec = ["# Spec", "", "## Acceptance"]
        task_lines = ["# Tasks", ""]
        for n in range(1, tasks + 1):
            spec += [f"- filler {n}-{i} " + "contoso " * 12 for i in range(filler)]
            spec.append(f"- AC{n} marker{n} word{n} shows")
            task_lines.append(f"- [ ] T{n} Build part {n} (spec: marker{n} word{n} shows)")
        (root / "spec.md").write_text("\n".join(spec) + "\n", encoding="utf-8")
        (root / "tasks.md").write_text("\n".join(task_lines) + "\n", encoding="utf-8")
        (root / "plan.md").write_text("# Plan\n\n## Risks\n\n- none\n", encoding="utf-8")
        return root

    def test_packet_over_budget_is_an_index(self):
        root = self.write_slice(tasks=40, filler=80)
        out_file = tmpdir() / "packet.md"
        out = js(WALK_PROGRESS, "review-packet", "--root", str(root), "--tasks",
                 ",".join(f"T{n}" for n in range(1, 41)), "--out", str(out_file))
        self.assertTrue(out["index"])
        self.assertLess(out["packet_bytes"], 256 * 1024)
        self.assertLessEqual(out_file.stat().st_size, self.wp.PACKET_MAX_BYTES)
        text = out_file.read_text(encoding="utf-8")
        self.assertIn("## spec.md section index", text)
        self.assertNotIn("filler 3-5 ", text)
        self.assertIn("section index", out["line"].replace("an index", "section index"))

    def test_small_packet_keeps_text(self):
        root = self.write_slice(tasks=2, filler=3)
        out = js(WALK_PROGRESS, "review-packet", "--root", str(root), "--tasks", "T1,T2",
                 "--out", str(tmpdir() / "p.md"))
        self.assertFalse(out["index"])


WORK_ITEM_PICK = SK / "crav1-finalize-commit/scripts/work_item_pick.py"
WORK_ITEMS = """Work item: 52 — Order notes
Work item: 81 — Billing retry
Work item: 1234 — task: T3 Show the note
"""
CHAIN_TASKS = """# Tasks

## Order notes

- [ ] T1 Add the orders note field
- [ ] T3 Show the note on the order page

## Billing retry

- [ ] T5 Retry a failed charge

## Shared

- [ ] T7 Update the shared docs
"""


class F6WorkItemChain(unittest.TestCase):
    """Task -> Feature -> Spec; ask only when ambiguous, then remember for the run."""

    def setUp(self):
        self.root = tmpdir()
        (self.root / "work-item.md").write_text(WORK_ITEMS, encoding="utf-8")
        (self.root / "tasks.md").write_text(CHAIN_TASKS, encoding="utf-8")
        self.progress = self.root / "build-progress/feat--orders-note.md"
        self.progress.parent.mkdir()
        self.progress.write_text("Walk: build-walk\nBranch: feat/orders-note\nTasks: T3\n\n- Step: build\n"
                                 "  Done: 2026-12-03T10:00:00+00:00\n  Result: done\n", encoding="utf-8")

    def pick(self, *args):
        return js(WORK_ITEM_PICK, "--file", str(self.root / "work-item.md"), *args)

    def test_feature_from_task_heading_plus_task_item(self):
        out = self.pick("--task", "T3", "--host", "azure")
        self.assertEqual(out["status"], "one")
        self.assertEqual(out["mention"]["id"], "52")
        self.assertEqual(out["from"], "the task's heading in tasks.md")
        self.assertEqual(out["task_mentions"], [{"task": "T3", "id": "1234"}])
        self.assertEqual(out["text"], "#52 #1234")

    def test_feature_only_when_task_has_no_item(self):
        out = self.pick("--task", "T5", "--host", "github")
        self.assertEqual(out["text"], "AB#81")
        self.assertNotIn("task_mentions", out)

    def test_ambiguous_asks_then_remembers(self):
        out = self.pick("--task", "T7", "--progress", str(self.progress))
        self.assertEqual(out["status"], "ask")
        self.assertEqual(out["options"][-1], "No mention")
        need = self.pick("--remember", "81 - Billing retry", "--progress", str(self.progress))
        self.assertEqual(need["status"], "needs-yes")
        self.assertNotIn("Work item answer", self.progress.read_text(encoding="utf-8"))
        wrote = self.pick("--remember", "81 - Billing retry", "--progress", str(self.progress), "--yes")
        self.assertEqual(wrote["line"], "Work item answer: 81")
        text = self.progress.read_text(encoding="utf-8")
        self.assertLess(text.index("Work item answer: 81"), text.index("- Step: build"))
        again = self.pick("--task", "T7", "--progress", str(self.progress))
        self.assertEqual(again["status"], "one")
        self.assertEqual(again["mention"]["id"], "81")
        self.assertEqual(again["from"], "this run's earlier answer")

    def test_no_mention_answer_is_kept(self):
        self.pick("--remember", "No mention", "--progress", str(self.progress), "--yes")
        out = self.pick("--task", "T7", "--progress", str(self.progress))
        self.assertEqual(out["status"], "none")

    def test_tasks_on_two_features_ask(self):
        out = self.pick("--task", "T1", "--task", "T5")
        self.assertEqual(out["status"], "ask")

    def test_one_feature_is_the_spec(self):
        (self.root / "work-item.md").write_text("Work item: 52\n", encoding="utf-8")
        out = self.pick("--task", "T7", "--host", "azure")
        self.assertEqual(out["text"], "#52")

    def test_mark_and_docs(self):
        self.assertIn("work-item-answer", (DOCS / "reference/marks.yaml").read_text(encoding="utf-8"))
        self.assertIn("**The chain (1.218.0).**",
                      read("crav1-finalize-commit/branches/message-only/references/work-item-mention.md"))


VERIFY_ROWS = SK / "crav1-verify-build-against-spec/scripts/verify_rows.py"
VERIFY_MD = """# Verify

Date: 2026-11-30

## TL;DR

| | Count | Ids |
| --- | --- | --- |
| Implemented, verified | 0 | |
| Implemented, verified, tick pending | 0 | |
| Implemented, verify failed | 0 | |
| Not implemented | 3 | T1, T2, T3 |
| Claimed done, unverified | 0 | |
| Acceptance with no task | 0 | |

## Tasks — overview (dependency order)

| T# | Title | Status | Verify |
| --- | --- | --- | --- |
| T1 | Add the note | Not implemented | |
| T2 | Migrate | Not implemented | |
| T3 | Show the note | Not implemented | |

## Row tips

Written by `scripts/verify_rows.py`. A row whose branch and tip did not move is kept on the next verify.

Spec stamp: 000000000000

- T1: feature/some-feature aaaaaaaaaaaa
- T2: feature/some-feature bbbbbbbbbbbb
"""


class F7VerifyRowsBatch(unittest.TestCase):
    """rerun writes a plan in one write; rerun-unchanged re-dates only unchanged rows."""

    def setUp(self):
        self.root = tmpdir()
        self.verify = self.root / "verify.md"
        self.verify.write_text(VERIFY_MD, encoding="utf-8")

    def plan(self, data) -> str:
        path = self.root / "plan.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def test_rerun_plan_one_write_header_skipped(self):
        rows = [["T#", "Status", "Evidence", "Branch", "Tip"],
                ["T1", "Implemented, verified", "unit tests pass", "feature/some-feature", "cccccccccccc"],
                {"task": "T3", "status": "Implemented, verified on branch", "evidence": "ui check at 1a2b3c4"}]
        preview = js(VERIFY_ROWS, "rerun", "--file", str(self.verify), "--plan", self.plan(rows))
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.verify.read_text(encoding="utf-8"), VERIFY_MD)
        out = js(VERIFY_ROWS, "rerun", "--file", str(self.verify), "--plan", self.plan(rows), "--yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["rows"], ["T1", "T3"])
        self.assertEqual(out["skipped"], ["T#"])
        text = self.verify.read_text(encoding="utf-8")
        self.assertIn("| T1 | Add the note | Implemented, verified | unit tests pass |", text)
        self.assertIn("| T3 | Show the note | Implemented, verified, tick pending | ui check at 1a2b3c4 |", text)
        self.assertIn("| Not implemented | 1 | T2 |", text)
        self.assertIn("- T1: feature/some-feature cccccccccccc", text)

    def test_rerun_missing_row_named(self):
        out = js(VERIFY_ROWS, "rerun", "--file", str(self.verify), "--plan",
                 self.plan([{"task": "T9", "status": "Not implemented", "evidence": ""}]), "--yes")
        self.assertFalse(out["wrote"])
        self.assertIn("T9 (no row)", out["line"])

    def test_rerun_unchanged_only_unchanged_rows(self):
        tips = self.root / "tips.json"
        tips.write_text(json.dumps({"T1": "aaaaaaaaaaaa1111", "T2": "dddddddddddd"}), encoding="utf-8")
        out = js(VERIFY_ROWS, "rerun-unchanged", "--file", str(self.verify), "--tips-json", str(tips),
                 "--stamp", "000000000000", "--date", "2026-12-03", "--yes")
        self.assertEqual(out["bumped"], ["T1"])
        self.assertIn("T2", out["left"])
        self.assertFalse(out["dated"])
        text = self.verify.read_text(encoding="utf-8")
        self.assertIn("Date: 2026-11-30", text)
        self.assertIn("- T2: feature/some-feature bbbbbbbbbbbb", text)

    def test_rerun_unchanged_dates_when_nothing_left(self):
        text = VERIFY_MD.replace("| T3 | Show the note | Not implemented | |\n", "").replace("T1, T2, T3", "T1, T2")
        self.verify.write_text(text, encoding="utf-8")
        tips = self.root / "tips.json"
        tips.write_text(json.dumps({"T1": "aaaaaaaaaaaa", "T2": "bbbbbbbbbbbb"}), encoding="utf-8")
        out = js(VERIFY_ROWS, "rerun-unchanged", "--file", str(self.verify), "--tips-json", str(tips),
                 "--stamp", "000000000000", "--date", "2026-12-03", "--yes")
        self.assertTrue(out["dated"])
        self.assertIn("Date: 2026-12-03", self.verify.read_text(encoding="utf-8"))

    def test_set_get_field(self):
        proc = run(VERIFY_ROWS, "set", "--file", str(self.verify), "--task", "T2", "--status",
                   "Implemented, verified", "--evidence", "ok", "--get", "line")
        self.assertEqual(proc.stdout.strip(), "Preview only. Add --yes to write the row.")


class F9GetField(unittest.TestCase):
    """--get prints one field; running-scripts.md names it."""

    def test_build_walk_next_get(self):
        data = tmpdir() / "next.json"
        data.write_text(json.dumps({"slug": "orders-note", "branch": "feature/some-feature", "phase": "build",
                                    "tasks": ["T1 Add the note"]}), encoding="utf-8")
        full = js(BUILD_WALK, "next", "--json", str(data))
        proc = run(BUILD_WALK, "next", "--json", str(data), "--get", "ending")
        self.assertEqual(proc.stdout.strip(), (full.get("ending") or "").strip())
        self.assertFalse(proc.stdout.lstrip().startswith("{"))

    def test_readiness_get(self):
        root = tmpdir() / "docs/specs/orders-note"
        root.mkdir(parents=True)
        (root / "spec.md").write_text("# orders-note\n", encoding="utf-8")
        (root / "tasks.md").write_text(TASKS, encoding="utf-8")
        full = js(WALK_PROGRESS, "readiness", "--root", str(root), "--skip-sync", "--full")
        proc = run(WALK_PROGRESS, "readiness", "--root", str(root), "--skip-sync", "--get", "result")
        self.assertEqual(proc.stdout.strip(), full["result"])
        proc = run(WALK_PROGRESS, "readiness", "--root", str(root), "--skip-sync", "--get", "counts.slug")
        self.assertEqual(proc.stdout.strip(), "orders-note")

    def test_running_scripts_doc(self):
        text = (DOCS / "reference/running-scripts.md").read_text(encoding="utf-8")
        for needle in ("build_walk.py next", "repo_sync.py status", "verify_rows.py set",
                       "walk_progress.py readiness", "--get", "MSYS_NO_PATHCONV=1"):
            self.assertIn(needle, text)


PR_COMMON = SK / "crav1-open-pr/scripts/pr_common.py"


class F10PrBodyRisks(unittest.TestCase):
    """The PR body lists only risks touching its tasks; the rest is one counted line."""

    def test_risks_scoped_to_this_pr(self):
        root = tmpdir()
        (root / "tasks.md").write_text(
            "# Tasks\n\n- [ ] T1 Add the note (branch: feature/some-feature)\n"
            "- [ ] T2 Migrate (branch: feature/other)\n", encoding="utf-8")
        risks = ["Contoso data may be large.", "Partner A API is slow.", "T1 needs a feature flag.",
                 "T2 needs a backup.", "Cache may go stale.", "Logs may hold personal data."]
        (root / "plan.md").write_text("# Plan\n\n## Risks\n\n" + "".join(f"- {r}\n" for r in risks), encoding="utf-8")
        out = js(PR_COMMON, "risks", "--root", str(root), "--branch", "feature/some-feature")
        # 1.219.0: the other risks are not in the body, not even as a count; they go to the chat.
        self.assertEqual(out["lines"], ["T1 needs a feature flag."])
        for slice_wide in ("Contoso data may be large.", "Cache may go stale."):
            self.assertNotIn(slice_wide, out["section"])
            self.assertIn(slice_wide, out["chat"])
        self.assertTrue(out["chat_line"].startswith("Not in the pull request body: 5 other risks"))


COMMIT_ENDING = SK / "crav1-finalize-commit/scripts/ending.py"


class F12PushedEnding(unittest.TestCase):
    """--pushed: in step with origin, no push entry."""

    def test_pushed_plain(self):
        out = run(COMMIT_ENDING, "--pushed", "--branch", "feature/some-feature").stdout
        self.assertTrue(out.startswith("Run next: nothing needed now."))
        self.assertIn("The branch (feature/some-feature) is in step with origin.", out)
        self.assertNotIn("git push", out)
        self.assertNotIn("Push", out)

    def test_pushed_with_pr_has_no_push_entry(self):
        out = run(COMMIT_ENDING, "--pushed", "--pr", "12").stdout
        self.assertNotIn("/crav1-open-pr pr12", out)
        self.assertIn("in step with origin", out)

    def test_pushed_feature_without_pr(self):
        out = run(COMMIT_ENDING, "--pushed", "--feature").stdout
        self.assertIn("`/crav1-open-pr`", out)
        self.assertNotIn("Push and open", out)

    def test_not_pushed_unchanged(self):
        out = run(COMMIT_ENDING).stdout
        self.assertIn("`git push`", out)


MERGE_BASE = SK / "crav1-build-walk/scripts/merge_base.py"


def code_pair(check_passes: bool = True) -> tuple[Path, Path, Path]:
    """origin, a code checkout on main, and a spec folder with a progress file."""
    base = tmpdir()
    origin = base / "origin.git"
    subprocess.run(GIT + ["init", "-q", "--bare", str(origin)], check=True)
    code = base / "code"
    subprocess.run(GIT + ["init", "-q", str(code)], check=True)
    (code / "check.py").write_text(f"import sys\nsys.exit({0 if check_passes else 3})\n", encoding="utf-8")
    (code / "app.txt").write_text("one\n", encoding="utf-8")
    g(code, "add", "-A")
    g(code, "commit", "-q", "-m", "Start the app")
    g(code, "remote", "add", "origin", str(origin))
    g(code, "push", "-q", "-u", "origin", "main")
    g(code, "checkout", "-q", "-b", "develop")
    g(code, "push", "-q", "-u", "origin", "develop")
    g(code, "checkout", "-q", "-b", "feature/some-feature")
    (code / "feature.txt").write_text("feature\n", encoding="utf-8")
    g(code, "add", "-A")
    g(code, "commit", "-q", "-m", "Add the feature")
    g(code, "push", "-q", "-u", "origin", "feature/some-feature")
    g(code, "checkout", "-q", "develop")
    (code / "base.txt").write_text("base\n", encoding="utf-8")
    g(code, "add", "-A")
    g(code, "commit", "-q", "-m", "Add the base change")
    g(code, "push", "-q", "origin", "develop")
    g(code, "checkout", "-q", "main")
    spec = base / "specs/docs/specs/orders-note"
    (spec / "build-progress").mkdir(parents=True)
    (spec / "plan.md").write_text(f"# Plan\n\n## Checks\n\nChecks: {sys.executable} check.py; in: .; setup: none\n",
                                  encoding="utf-8")
    (spec / "tasks.md").write_text(TASKS, encoding="utf-8")
    (spec / "spec.md").write_text("# orders-note\n", encoding="utf-8")
    (spec / "build-progress/feature--some-feature.md").write_text(
        "Walk: build-walk\nSlice: docs/specs/orders-note/\nBranch: feature/some-feature\nOwner: self\nTasks: T1\n"
        "Cut from: develop\nMerge list: none\n", encoding="utf-8")
    return origin, code, spec


class F13MergeBase(unittest.TestCase):
    """merge-base: incoming commits, a merge commit, checks, push, record, checkout."""

    def mb(self, cmd, code, spec, *extra):
        return js(MERGE_BASE, cmd, "--root", str(spec), "--branch", "feature/some-feature",
                  "--code-repo", str(code), "--base", "develop", *extra, env=GIT_ENV)

    def test_plan_lists_incoming_and_card(self):
        _o, code, spec = code_pair()
        out = self.mb("plan", code, spec)
        self.assertEqual(out["state"], "behind")
        self.assertRegex(out["incoming"][0], r"^Add the base change \([0-9a-f]{7}\)$")
        self.assertTrue(out["card"]["options"][0].endswith("(Recommended)"))
        self.assertIn("never a rebase", out["card"]["result"])
        self.assertEqual(out["checks"]["where"], ".")

    def test_run_needs_yes(self):
        _o, code, spec = code_pair()
        proc = run(MERGE_BASE, "run", "--root", str(spec), "--branch", "feature/some-feature",
                   "--code-repo", str(code), "--base", "develop")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["state"], "needs-yes")

    def test_run_merges_checks_pushes_records(self):
        _o, code, spec = code_pair()
        out = self.mb("run", code, spec, "--yes")
        self.assertEqual(out["state"], "merged", out)
        self.assertTrue(out["pushed"])
        sha = out["merge_commit"]
        self.assertTrue(out["line"].startswith(f"Merged develop into the branch ({sha})."))
        self.assertNotIn("rebase", out["line"].lower())
        parents = g(code, "rev-list", "--parents", "-n", "1", "HEAD").split()
        self.assertEqual(len(parents), 3)
        self.assertEqual(g(code, "rev-parse", "HEAD"), g(code, "rev-parse", "origin/feature/some-feature"))
        progress = (spec / "build-progress/feature--some-feature.md").read_text(encoding="utf-8")
        self.assertIn("- Step: merge-base", progress)
        self.assertIn(f"merged develop into the branch ({sha}), checks passed", progress)
        self.assertEqual(out["checkout"], "feature/some-feature")
        self.assertIn("You started on main.", out["checkout_line"])
        self.assertEqual(out["switch_card"]["command"], "git checkout main")

    def test_failed_checks_stop_before_push(self):
        _o, code, spec = code_pair(check_passes=False)
        before = g(code, "rev-parse", "origin/feature/some-feature")
        out = self.mb("run", code, spec, "--yes")
        self.assertEqual(out["state"], "checks-failed")
        self.assertFalse(out["pushed"])
        self.assertIn("exited 3", out["line"])
        self.assertIn("Stopped before the push", out["line"])
        self.assertEqual(g(code, "rev-parse", "origin/feature/some-feature"), before)
        self.assertNotIn("merge-base", (spec / "build-progress/feature--some-feature.md").read_text(encoding="utf-8"))

    def test_skip_checks(self):
        _o, code, spec = code_pair(check_passes=False)
        out = self.mb("run", code, spec, "--skip-checks", "--yes")
        self.assertEqual(out["state"], "merged")
        self.assertIn("Checks skipped", out["line"])

    def test_conflict_is_undone(self):
        _o, code, spec = code_pair()
        g(code, "checkout", "-q", "feature/some-feature")
        (code / "base.txt").write_text("other\n", encoding="utf-8")
        g(code, "add", "-A")
        g(code, "commit", "-q", "-m", "Clash")
        out = self.mb("run", code, spec, "--yes")
        self.assertEqual(out["state"], "conflict")
        self.assertEqual(out["files"], ["base.txt"])
        self.assertFalse((code / ".git/MERGE_HEAD").exists())

    def test_docs(self):
        self.assertIn("references/merge-base.md", read("crav1-build-walk/SKILL.md"))
        self.assertIn("Checks:", (DOCS / "specs/_template/plan.md").read_text(encoding="utf-8"))
        self.assertIn("**Checks** (1.218.0)", read("crav1-plan-from-spec/references/write.md"))
        self.assertIn("Checks line (1.218.0)", read("crav1-verify-build-against-spec/references/test-dependencies.md"))


TICK_ONLY = SK / "crav1-build-tasks/scripts/tick_only.py"
SWEEP = SK / "crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py"


class F14Small(unittest.TestCase):
    """needs-yes exits 0; help quotes the script; the map keeps generated-only edits out."""

    def test_walk_progress_needs_yes_exits_zero(self):
        root = tmpdir() / "orders-note"
        root.mkdir()
        (root / "spec.md").write_text("# orders-note\n", encoding="utf-8")
        proc = run(WALK_PROGRESS, "cover", "--root", str(root))
        self.assertEqual(proc.returncode, 0, proc.stdout)
        out = json.loads(proc.stdout)
        self.assertEqual(out["code"], "needs-yes")
        self.assertTrue(out["needs_yes"])

    def test_sweep_needs_yes_exits_zero(self):
        text = SWEEP.read_text(encoding="utf-8")
        self.assertIn('"needs_yes": True', text)
        self.assertNotIn('fail("needs-yes"', text)

    def test_other_scripts_need_yes_exit_zero(self):
        for rel in ("crav1-build-tasks/scripts/tick_only.py", "crav1-record-approval/scripts/approval_needed.py",
                    "crav1-resolve-open-questions/scripts/playbook_store.py"):
            self.assertIn("needs_yes", read(rel), rel)

    def test_help_quotes_readiness_counts(self):
        text = read("crav1-help/references/status.md")
        self.assertIn("readiness --root <spec-folder> --skip-sync --get counts", text)
        self.assertIn("never your own count", text)

    def test_generated_only_map_change_is_put_back(self):
        wp = load(WALK_PROGRESS, "wp1218m")
        repo = tmpdir()
        subprocess.run(GIT + ["init", "-q", str(repo)], check=True)
        committed = ("# Build map\n\n```mermaid\nflowchart LR\n  classDef todo fill:#000\n```\n\n"
                     "## Ready\n\n### feature/some-feature\n\n- Tasks:\n  - Add the note (T1)\n"
                     "- Done at 1a2b3c4 on 2026-11-30\n")
        (repo / "build-map.md").write_text(committed, encoding="utf-8")
        g(repo, "add", "-A")
        g(repo, "commit", "-q", "-m", "Add the map")
        restyled = committed.replace("fill:#000", "fill:#1e3a8a").replace("1a2b3c4", "9f8e7d6").replace(
            "2026-11-30", "2026-12-03")
        (repo / "build-map.md").write_text(restyled, encoding="utf-8")
        self.assertTrue(wp.keep_committed_map(repo, repo / "build-map.md", restyled))
        self.assertEqual((repo / "build-map.md").read_text(encoding="utf-8"), committed)
        self.assertEqual(g(repo, "status", "--porcelain"), "")
        real = committed.replace("Add the note (T1)", "Add the note (T1)\n  - Show the note (T3)")
        (repo / "build-map.md").write_text(real, encoding="utf-8")
        self.assertFalse(wp.keep_committed_map(repo, repo / "build-map.md", real))
        self.assertEqual((repo / "build-map.md").read_text(encoding="utf-8"), real)


GAP = SK / "crav1-fix-bug/scripts/gap_path.py"
ADD_ENDING = SK / "crav1-add-to-spec/scripts/ending.py"
GAP_SPEC = """# orders-note

## Goals

- Staff can add a note to an order.

## Non-goals

- Notes are never shown to the customer on the receipt.

## Acceptance criteria

- [ ] AC1 Staff add a note to an order.
- [ ] AC2 The note shows on the order page.

## Open questions

- none
"""
GAP_TASKS = """# Tasks

- [ ] T1: Add the orders note field in orders_api/notes.py (verify: test — notes unit test) (spec: AC1)
- [x] T2: Store the note in the contoso orders table (verify: test — storage test) (spec: AC1)
- [ ] T3: Show the note on the order page (verify: ui — order page shows note) (spec: AC2) (after: T1)
"""


class AGapPath(unittest.TestCase):
    """Is it real? Add as work? On yes the kit writes the rows itself."""

    def setUp(self):
        self.root = tmpdir() / "orders-note"
        self.root.mkdir()
        (self.root / "spec.md").write_text(GAP_SPEC, encoding="utf-8")
        (self.root / "tasks.md").write_text(GAP_TASKS, encoding="utf-8")

    def check(self, text, *extra):
        return js(GAP, "check", "--root", str(self.root), "--text", text, *extra)

    def decide(self, text, klass, *extra):
        return js(GAP, "decide", "--root", str(self.root), "--text", text, "--class", klass, *extra)

    # 1. Is it real? One test per class.
    def test_check_covered_by_open_task(self):
        out = self.check("The note does not show on the order page")
        self.assertEqual(out["suggested"], "covered")
        self.assertEqual(out["suggested_task"], "T3")
        self.assertIn("Root cause check: covered", out["line"])

    def test_check_covered_by_named_file(self):
        out = self.check("Saving fails with a null error", "--file", "src/orders_api/notes.py")
        self.assertEqual(out["suggested_task"], "T1")

    def test_check_works_as_designed(self):
        out = self.check("Notes are not shown to the customer on the receipt")
        self.assertEqual(out["suggested"], "works-as-designed")
        self.assertIn("Non-goals", out["reason"])

    def test_check_not_ours(self):
        out = self.check("Push failed: 503 service unavailable from the host during an outage")
        self.assertEqual(out["suggested"], "not-ours")
        self.assertIn("503", out["outside"])

    def test_check_real_gap(self):
        out = self.check("Deleting an order leaves its notes behind in partner A export")
        self.assertEqual(out["suggested"], "real-gap")
        self.assertEqual(out["covered"], [])

    def test_check_is_read_only(self):
        before = (self.root / "tasks.md").read_text(encoding="utf-8"), (self.root / "spec.md").read_text(encoding="utf-8")
        self.check("Deleting an order leaves its notes behind")
        after = (self.root / "tasks.md").read_text(encoding="utf-8"), (self.root / "spec.md").read_text(encoding="utf-8")
        self.assertEqual(before, after)

    # 2. Add as work? Only real-gap has a card.
    def test_decide_covered_open_runs_build_tasks(self):
        out = self.decide("The note does not show", "covered", "--task", "T3")
        self.assertIsNone(out["card"])
        self.assertIn("Already covered by T3", out["line"])
        self.assertIn("`/crav1-build-tasks orders-note T3`", out["ending"])

    def test_decide_covered_done_goes_to_verify(self):
        out = self.decide("The note is not stored", "covered", "--task", "T2")
        self.assertIn("/crav1-verify-build-against-spec orders-note", out["ending"])

    def test_decide_works_as_designed_and_not_ours(self):
        for klass, start in (("works-as-designed", "Works as designed"), ("not-ours", "Not a kit or project issue")):
            out = self.decide("x", klass, "--why", "the spec rules it out")
            self.assertIsNone(out["card"])
            self.assertTrue(out["line"].startswith(start))
            self.assertEqual(out["ending"], "Run next: nothing needed now.\n")

    def test_decide_real_gap_card_small_fix_recommended(self):
        out = self.decide("Deleting an order fails to delete its notes", "real-gap", "--why", "nothing deletes notes",
                          "--branch", "feature/some-feature")
        card = out["card"]
        self.assertEqual(card["question"], "Add as work?")
        self.assertEqual(card["options"][0],
                         "Add it as a small fix: 1 task row in tasks.md on feature/some-feature (Recommended)")
        self.assertEqual(card["options"][-1], "Not now, add nothing")
        self.assertEqual(card["words"][0], "small-fix")
        self.assertEqual(len(card["options"]), 3)

    def test_decide_real_gap_spec_change_recommended(self):
        out = self.decide("Users can attach a file to a note; this is a new requirement", "real-gap")
        self.assertEqual(out["size"], "spec")
        self.assertTrue(out["card"]["options"][0].startswith("Add it as a spec change"))
        self.assertTrue(out["card"]["options"][0].endswith("(Recommended)"))

    # 3. On yes the kit writes the rows itself.
    def test_add_small_fix_needs_yes_then_writes_rows(self):
        args = ["add", "--root", str(self.root), "--size", "small", "--title", "Delete the notes with the order",
                "--title", "Test that no note is left", "--branch", "feature/some-feature", "--spec-ref", "AC1"]
        preview = js(GAP, *args)
        self.assertTrue(preview["needs_yes"])
        self.assertEqual((self.root / "tasks.md").read_text(encoding="utf-8"), GAP_TASKS)
        out = js(GAP, *args, "--yes")
        self.assertEqual(out["rows"], ["T4", "T5"])
        text = (self.root / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] T4: Delete the notes with the order (verify: test — a test that shows the fix) "
                      "(spec: AC1) (branch: feature/some-feature)", text)
        self.assertIn("- [ ] T5: Test that no note is left", text)
        self.assertIn("(after: T4) (branch: feature/some-feature)", text)
        self.assertEqual(out["ending"], "Run next:\n\nBuild the fix:\n`/crav1-build-tasks orders-note T4`\n")
        self.assertTrue(text.startswith(GAP_TASKS))

    def test_add_spec_change_writes_line(self):
        out = js(GAP, "add", "--root", str(self.root), "--size", "spec",
                 "--line", "AC3 Deleting an order deletes its notes.", "--yes")
        spec = (self.root / "spec.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] AC2 The note shows on the order page.\n- [ ] AC3 Deleting an order deletes its notes.\n", spec)
        self.assertIn("## Open questions", spec)
        self.assertIn("`/crav1-plan-from-spec orders-note`", out["ending"])

    def test_add_to_spec_ending_says_whether_it_creates_work(self):
        out = js(ADD_ENDING, "--slug", "orders-note", "--creates-work")
        self.assertTrue(out["ending"].startswith("The new spec line creates work: no task covers it yet."))
        out = js(ADD_ENDING, "--slug", "orders-note", "--covered-by", "T3")
        self.assertTrue(out["ending"].startswith("No new work: T3 already covers the new spec line."))
        card = self.decide("AC3 Deleting an order deletes its notes", "real-gap", "--spec-added")["card"]
        # 1.221.0: the label says the outcome; the command is named in the card's why.
        self.assertIn("plan-from-spec", card["why"])
        self.assertTrue(any("Turn the new spec line into tasks next" in option for option in card["options"]))

    def test_fix_bug_f8_rule(self):
        text = read("crav1-fix-bug/SKILL.md")
        self.assertIn("one read-only look at `tasks.md`", text)
        self.assertIn("Run next `/crav1-build-tasks <slug> T<n>`", text)
        self.assertIn("Never send a missing row to `/crav1-plan-from-spec`", text)

    def test_every_skill_points_at_the_one_page_not_up_front(self):
        pointers = {
            "crav1-build-walk/references/common.md": "then, not before",
            "crav1-build-walk/references/branch-run.md": "gap-path.md",
            "crav1-add-to-spec/SKILL.md": "gap-path.md",
            "crav1-verify-build-against-spec/references/next-plan.md": "gap-path.md",
            "crav1-fix-bug/SKILL.md": "gap-path.md",
            "crav1-review-pr/references/first-section.md": "gap-path.md",
            "crav1-tasks-ready-to-build/references/claims-and-sync.md": "then, not before",
        }
        for rel, needle in pointers.items():
            self.assertIn(needle, read(rel), rel)
        page = (DOCS / "reference/gap-path.md").read_text(encoding="utf-8")
        for needle in ("## 1. Is it real?", "## 2. Add as work?", "## 3. On yes", "never ask the user to edit"):
            self.assertIn(needle, page)
        # The page is loaded only when a gap turns up: no SKILL.md tells you to read it first.
        for skill in ("crav1-build-walk", "crav1-verify-build-against-spec", "crav1-review-pr", "crav1-tasks-ready-to-build"):
            self.assertNotIn("gap-path.md", read(f"{skill}/SKILL.md"), skill)


RUN_ENDING = SK / "crav1-tasks-ready-to-build/scripts/run_ending.py"


class CommitsInText(unittest.TestCase):
    """A commit is named by what it did, short hash in parentheses at the end."""

    def test_commit_phrase(self):
        re_mod = load(RUN_ENDING, "re1218")
        self.assertEqual(re_mod.commit_phrase("merged base into the branch", MERGE), "Merged base into the branch (88c478c).")
        self.assertEqual(re_mod.commit_phrase("88c478c Add the orders note"), "Add the orders note (88c478c).")
        self.assertEqual(re_mod.commit_phrase("Add the orders note"), "Add the orders note.")

    def test_rule_and_lines(self):
        self.assertIn("## Commits in text (1.218.0)", (DOCS / "reference/run-ending.md").read_text(encoding="utf-8"))
        self.assertIn("last reviewed commit ({sha[:7]})", read("crav1-review-pr/scripts/re_review.py"))


class Release(unittest.TestCase):
    def test_version_stamped(self):
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 218, 0))
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("\n## 1.218.0 (2026-12-03)\n", changelog)
        section = changelog.split("\n## 1.218.0 (2026-12-03)\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("test_kit_1218.py", section)
        self.assertIn("Add as work?", section)
        self.assertNotIn("rebase the", section)

    def test_no_v2_change_and_worktrees_ignored(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(".claude/worktrees/", ignore)
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", ".claude/worktrees"], capture_output=True,
                                 text=True, check=False).stdout.strip()
        self.assertEqual(tracked, "")


if __name__ == "__main__":
    unittest.main()
