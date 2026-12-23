"""1.221.0: guided manual steps and walk endings, plain-words pull request
replies, the no-comment re-review approve, the verify stamp, outcome-worded
cards, Written: on every ending that writes, update-kit fixes, and the
maintainer session-review digest.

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
MANUAL = SK / "crav1-build-walk/scripts/manual_step.py"
BRANCH_RUN = SK / "crav1-build-walk/scripts/branch_run.py"
BUILD_WALK = SK / "crav1-build-walk/scripts/build_walk.py"
WALK_ENDING = SK / "crav1-tasks-ready-to-build/scripts/walk_ending.py"
GIT = ["git", "-c", "user.name=person A", "-c", "user.email=a@example.com", "-c", "init.defaultBranch=main"]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Neutral identity so scripts that commit pass on a machine with no global git config.
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "person A",
    "GIT_AUTHOR_EMAIL": "a@example.com",
    "GIT_COMMITTER_NAME": "person A",
    "GIT_COMMITTER_EMAIL": "a@example.com",
}


def run(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ, CRAV1_NO_HOST_LOOKUP="1", **GIT_IDENTITY)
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
    return Path(tempfile.mkdtemp(prefix="kit1221-"))


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


TASKS = """# Tasks
- [ ] T1 Add the retry policy (branch: feature/some-feature)
- [ ] T2 Store the orders key in the vault (manual) (branch: feature/some-feature)
- [ ] T3 Write the README (branch: feature/some-feature)
"""

STEPS = [
    {"kind": "setup", "what": "Sign in to the contoso subscription.", "why": "the later commands run as you",
     "where": "Azure portal, contoso-test (plan.md)", "run": "az login",
     "check": "az account show --query name -o tsv", "expect": "contoso-test",
     "otherwise": "another name: run az account set --subscription contoso-test, then check again",
     "mistake": "signing in to the wrong tenant", "docs": "https://learn.microsoft.com/cli/azure/"},
    {"kind": "action", "what": "Store the key.", "why": "the app reads it at start",
     "where": "key vault kv-contoso-test",
     "run": "az keyvault secret set --vault-name kv-contoso-test --name ORDERS-KEY --file key.txt",
     "expected": "a JSON block with the secret id, no errors"},
    {"kind": "verify", "what": "Check the secret is there.", "why": "it proves the step worked",
     "check": "az keyvault secret show --vault-name kv-contoso-test --name ORDERS-KEY --query id -o tsv",
     "expected": "one line, the secret id ending in /ORDERS-KEY/<version>",
     "otherwise": "SecretNotFound: the action did not run, do step 2 again"},
    {"kind": "resume", "what": "Tell the walk it is done.", "why": "the walk runs the checks",
     "run": "/crav1-build-walk orders-api feature/some-feature"},
]
for _step in STEPS:  # 1.226.0: every command names who runs it
    _step["owner"] = "you"
    if _step.get("check"):
        _step["check_owner"] = "the kit"


def slice_repo(tasks: str = TASKS) -> tuple[Path, Path]:
    repo = tmpdir()
    g(repo, "init", "-q")
    spec = repo / "docs/specs/orders-api"
    write(spec / "spec.md", "# Orders API\n\nSynced at: contoso-orders main abc1234 (2026-12-01)\n\n## Acceptance\n- Orders retry.\n")
    write(spec / "plan.md", "# Plan\nConnect to the contoso-test subscription in the Azure portal.\n")
    write(spec / "tasks.md", tasks)
    g(repo, "add", "-A")
    g(repo, "commit", "-qm", "init")
    return repo, spec


def with_steps(spec: Path) -> None:
    path = spec.parent.parent.parent / "steps.json"
    path.write_text(json.dumps(STEPS), encoding="utf-8")
    out = js(MANUAL, "draft", "--root", str(spec), "--task", "T2", "--steps", str(path), "--yes")
    assert out["wrote"], out


# ---------- A. guided manual steps ----------

class GuidedManualSteps(unittest.TestCase):
    def test_draft_lists_what_is_missing_and_never_writes_a_bare_step(self):
        _repo, spec = slice_repo()
        out = js(MANUAL, "draft", "--root", str(spec), "--task", "T2")
        self.assertFalse(out["wrote"])
        self.assertTrue(out["missing"])
        self.assertIn("setup: why", out["missing"])
        self.assertNotIn("Step setup", (spec / "tasks.md").read_text(encoding="utf-8"))

    def test_draft_writes_the_step_block_under_the_task(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        text = (spec / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("  - Step setup: Sign in to the contoso subscription.\n    - Why:", text)
        self.assertIn("    - Check: `az account show --query name -o tsv`", text)
        self.assertLess(text.index("Step resume"), text.index("T3 Write the README"))

    def test_checklist_is_sectioned_one_block_per_step_with_a_card(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        out = js(MANUAL, "checklist", "--root", str(spec), "--task", "T2", "--shell", "powershell")
        self.assertTrue(out["ready"])
        self.assertEqual(out["count"], 4)
        first = out["sections"][0]
        self.assertIn("What and why: Sign in to the contoso subscription, because the later commands run as you.", first)
        self.assertEqual(first.count("```powershell"), 2)  # the step, then its own check block
        self.assertIn("How do I do this? Say `how 1`.", first)
        self.assertIn("confirm by eye", out["sections"][1].lower())
        labels = [o["label"] for o in out["card"]["options"]]
        self.assertTrue(labels[0].endswith("(Recommended)"))
        self.assertIn("park it", labels[2])
        self.assertNotIn("yourself", out["text"])
        whole = js(MANUAL, "checklist", "--root", str(spec), "--task", "T2", "--mode", "whole")
        self.assertIn("When the whole task is done, say done", whole["text"])
        self.assertEqual(whole["text"].count("**Step "), 4)

    def test_how_gives_where_why_mistake_and_docs(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        out = js(MANUAL, "how", "--root", str(spec), "--task", "T2", "--step", "1")
        # 1.222.0: the how-to says where as "Where this happens:", after how to open the tool.
        for part in ("Where this happens: Azure portal", "A common mistake: signing in", "Docs: https://"):
            self.assertIn(part, out["text"])

    def test_step_result_moves_on_only_on_pass(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        bad = js(MANUAL, "step-result", "--root", str(spec), "--task", "T2", "--step", "1", "--outcome", "fail",
                 "--seen", "contoso-prod")
        self.assertFalse(bad["move_on"])
        self.assertIn("Seen: contoso-prod", bad["line"])
        self.assertIn("signing in to the wrong tenant", bad["line"])
        good = js(MANUAL, "step-result", "--root", str(spec), "--task", "T2", "--step", "setup", "--outcome", "pass")
        self.assertTrue(good["move_on"])
        self.assertEqual(good["next_step"], 2)

    def test_script_asks_before_every_step(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        for shell, ask in (("powershell", "Confirm-Step"), ("bash", "confirm_step")):
            out = js(MANUAL, "script", "--root", str(spec), "--task", "T2", "--shell", shell)
            text = out["text"]
            self.assertIn("Nothing runs in bulk", text)
            # login, its check, the action, the verify check: four asks, one per command.
            self.assertEqual(text.count(f"{ask} \""), 4, text)
            self.assertIn("type this in the chat: /crav1-build-walk", text)

    def test_park_goes_on_with_other_tasks_and_resume_asks_done_first(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        js(BRANCH_RUN, "start", "--root", str(spec), "--branch", "feature/some-feature", "--user", "person A", "--yes")
        js(BRANCH_RUN, "record", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T1",
           "--commit", "abcdef1234", "--tests", "green")
        after = load(BRANCH_RUN, "br1221_after").after(
            {"task": "T1", "next": "T2", "next_stop": {"kind": "manual", "line": "x"}, "tests": "green"})
        self.assertFalse(after["stop"])
        self.assertEqual(after["action"], "manual")
        parked = js(MANUAL, "park", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T2",
                    "--reason", "the vault needs partner A's access first", "--yes")
        self.assertEqual(parked["continue_with"], ["T3"])
        start = js(BRANCH_RUN, "start", "--root", str(spec), "--branch", "feature/some-feature", "--user", "person A")
        self.assertEqual(start["ask_done"], ["T2"])
        self.assertEqual(start["next_task"], "T3")
        resume = js(MANUAL, "resume", "--root", str(spec), "--branch", "feature/some-feature")
        labels = [o["label"] for o in resume["asks"][0]["card"]["options"]]
        self.assertEqual(labels[0], "Yes, it is done: run its checks and go on (Recommended)")
        self.assertEqual(len(labels), 3)

    def test_done_pass_ticks_and_later_records_waiting_on_check(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        later = js(MANUAL, "done", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T2",
                   "--checks", "later", "--check", "the app reads the key after the next deploy", "--yes")
        self.assertTrue(later["move_on"])
        progress = (spec / "build-progress/feature--some-feature.md").read_text(encoding="utf-8")
        self.assertIn("- Done waiting on check: T2: the app reads the key after the next deploy", progress)
        self.assertIn("- [ ] T2", (spec / "tasks.md").read_text(encoding="utf-8"))
        js(MANUAL, "done", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T2", "--checks", "pass", "--yes")
        self.assertIn("- [x] T2", (spec / "tasks.md").read_text(encoding="utf-8"))
        progress = (spec / "build-progress/feature--some-feature.md").read_text(encoding="utf-8")
        self.assertIn("- Manual done: T2, checks passed", progress)
        self.assertNotIn("Done waiting on check: T2", progress)
        fail = js(MANUAL, "done", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T3",
                  "--checks", "fail", "--seen", "no secret id")
        self.assertFalse(fail["move_on"])
        self.assertFalse(fail["wrote"])


class WalkEndingsFromLiveState(unittest.TestCase):
    def _ending(self, **state):
        mod = load(BRANCH_RUN, "br1221_end")
        base = {"slug": "orders-api", "branch": "feature/some-feature", "base": "develop"}
        base.update(state)
        return mod.ending(base)["ending"]

    def test_stop_comes_from_the_run_not_the_first_unticked_task(self):
        _repo, spec = slice_repo()
        with_steps(spec)
        js(BRANCH_RUN, "start", "--root", str(spec), "--branch", "feature/some-feature", "--user", "person A", "--yes")
        js(BRANCH_RUN, "record", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T1",
           "--commit", "abcdef1234", "--tests", "green")
        js(MANUAL, "done", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T2",
           "--checks", "later", "--check", "after the deploy", "--yes")
        out = js(BRANCH_RUN, "ending", "--root", str(spec), "--branch", "feature/some-feature")
        text = out["ending"]
        self.assertIn("with T3", text)
        self.assertNotIn("Stopped: T2", text)
        self.assertIn("Waiting on its check, not ticked yet", text)
        self.assertNotIn("Done,", text)

    def test_merged_pull_request_is_not_merged_again(self):
        text = self._ending(pr=71, pr_state="merged", built=[{"task": "T1", "title": "Add the retry policy"}])
        self.assertNotIn("Merge PR 71", text)
        self.assertIn("now that pull request 71 is merged", text)
        # 1.224.0: said once, in the Run next label, not again on the Built line.
        self.assertEqual(text.count("pull request 71 is merged"), 1)
        open_text = self._ending(pr=71, built=[{"task": "T1", "title": "Add it"}])
        self.assertIn("Merge pull request 71 into develop", open_text)

    def test_long_task_text_is_cut_and_each_task_listed_once(self):
        long = "Add the retry policy " + "with a very long explanation of the backoff " * 6
        text = self._ending(built=[{"task": "T1", "title": long, "commit": "abcdef1"},
                                   {"task": "T1", "title": long, "commit": "abcdef1"}])
        line = next(row for row in text.splitlines() if row.startswith("- ") and "(T1)" in row)
        self.assertLessEqual(len(line.split(" (T1)")[0]) - 2, 121)
        self.assertIn("…", line)
        self.assertEqual(text.count("(T1)"), 1)
        stop = "T5 has an open question: " + "which contoso region should hold the backups, " * 6
        stopped = self._ending(stop={"kind": "question", "line": stop})
        self.assertTrue(all(len(row) < 200 for row in stopped.splitlines()))

    def test_walk_task_lists_are_unique(self):
        bw = load(BUILD_WALK, "bw1221_norm")
        tasks = bw.normalize_tasks(["T3", {"id": 3, "title": "Again"}, "T4 Store it"])
        self.assertEqual([bw._task_token(t["id"]) for t in tasks], ["T3", "T4"])

    def test_branch_descriptions_say_shared_words_once(self):
        we = load(WALK_ENDING, "we1221")
        self.assertEqual(we.tasks_sentence(["T1 Add the retry policy", "T2 Add the retry policy"]), "Add the retry policy.")
        line = we.tasks_sentence(["T1 Deploy the orders API to TEST", "T2 Deploy the orders API to PROD"])
        self.assertEqual(line.count("Deploy the orders API"), 1)
        self.assertNotRegex(line, r"(\b\w+ \w+ \w+\b).*, and \1")

    def test_ending_offers_to_commit_its_own_files(self):
        repo, spec = slice_repo()
        spec_md = spec / "spec.md"
        spec_md.write_text(spec_md.read_text(encoding="utf-8").replace("abc1234 (2026-12-01)", "def5678 (2026-12-03)"),
                           encoding="utf-8")
        write(repo / "docs/notes/2026-12/2026-12-03-pr-contoso-orders-71.md", "# PR 71\n")
        write(spec / "build-progress/feature--some-feature.md", "# Build progress\n")
        bw = load(BUILD_WALK, "bw1221_own")
        files = bw.own_files(spec, 71)
        self.assertIn("docs/specs/orders-api/spec.md", files)
        self.assertIn("docs/notes/2026-12/2026-12-03-pr-contoso-orders-71.md", files)
        offer = bw.commit_own_offer(files, "feature/some-feature")
        self.assertEqual(len(offer["card"]["options"]), 2)
        self.assertTrue(offer["card"]["options"][0]["label"].endswith("(Recommended)"))
        done = js(BUILD_WALK, "commit-own", "--root", str(spec), "--branch", "feature/some-feature", "--pr", "71", "--yes")
        self.assertTrue(done["committed"])
        self.assertIn("Written:", done["written"])
        self.assertIn("not pushed", done["written"])
        self.assertEqual(g(repo, "status", "--porcelain"), "")

    def test_spec_change_beyond_synced_at_is_not_the_walk_own(self):
        _repo, spec = slice_repo()
        spec_md = spec / "spec.md"
        spec_md.write_text(spec_md.read_text(encoding="utf-8") + "- Orders time out after 30 seconds.\n", encoding="utf-8")
        bw = load(BUILD_WALK, "bw1221_own2")
        self.assertNotIn("docs/specs/orders-api/spec.md", bw.own_files(spec))


# ---------- B. pull request replies in plain words ----------

PLAIN = SK / "crav1-pr-status/scripts/plain_reply.py"
FIX_REVIEW = SK / "crav1-review-pr/scripts/fix_review.py"
KIT_LINT = ROOT / "scripts/kit-lint.py"

DRAFT = """Fixed in a1b2c3d (T12).

The retry now backs off for T12 and T13; pipeline run 4512 passed on feature/some-feature.
| T12 | Implemented, verified | tests green |
Ticked T12 and recorded verify in the specs repo.
T13: the timeout is 30 seconds now, see https://dev.azure.com/contoso/orders/_build/results?buildId=4512
Run next: /crav1-build-walk orders-api T14
"""


class PlainWordReplies(unittest.TestCase):
    def test_kit_bookkeeping_is_dropped_and_facts_stay(self):
        mod = load(PLAIN, "plain1221")
        clean = mod.plain(DRAFT)
        self.assertEqual(mod.hits(clean), [])
        for fact in ("Fixed in a1b2c3d.", "pipeline run 4512 passed on feature/some-feature",
                     "The timeout is 30 seconds now", "buildId=4512"):
            self.assertIn(fact, clean)
        for kit in ("T12", "Ticked", "specs repo", "Implemented, verified", "/crav1-", "Run next"):
            self.assertNotIn(kit, clean)

    def test_check_cli_exits_one_with_hits_and_clean_text(self):
        path = write(tmpdir() / "draft.md", DRAFT)
        proc = run(PLAIN, "check", "--file", str(path))
        self.assertEqual(proc.returncode, 1)
        out = json.loads(proc.stdout)
        whats = {hit["what"] for hit in out["hits"]}
        self.assertTrue({"a task id", "a tick", "the specs repo", "a kit command"} <= whats, whats)
        self.assertIn("Fixed in a1b2c3d.", out["clean"])
        ok = write(tmpdir() / "ok.md", "Thanks, fixed in a1b2c3d. Pipeline run 4512 passed.\n")
        self.assertEqual(run(PLAIN, "check", "--file", str(ok)).returncode, 0)

    def test_fix_reply_and_push_comment_are_plain(self):
        fix = load(FIX_REVIEW, "fix1221")
        text = fix.reply_body({"action": "fix", "needs_test": False}, "a1b2c3d4", "T12 ticked; the retry backs off now")
        self.assertIn("Fixed in a1b2c3d.", text)
        self.assertNotIn("T12", text)
        bw = load(BUILD_WALK, "bw1221_comment")
        body = bw.push_comment("feature/some-feature", 71, "T12 built and ticked, verify row added. Tests pass.")["body"]
        self.assertNotIn("T12", body)
        self.assertNotIn("verify row", body)

    def test_kit_lint_flags_a_reply_draft_with_kit_words(self):
        lint = load(KIT_LINT, "lint1221_reply")
        kit = tmpdir()
        import shutil
        shutil.copytree(SK, kit / ".cursor/skills/crav1", ignore=shutil.ignore_patterns("crav1-docs", "__pycache__"))
        self.assertEqual(lint.reply_draft_problems(str(kit)), [])
        ref = kit / ".cursor/skills/crav1/crav1-pr-status/references/output.md"
        ref.write_text(ref.read_text(encoding="utf-8") + "\nReply draft:\n\n```text\nDone, T12 is ticked.\n```\n",
                       encoding="utf-8")
        found = lint.reply_draft_problems(str(kit))
        self.assertTrue(any("kit-only words" in item and "T12" in item for item in found), found)


# ---------- C. a re-review with nothing new approves, no comment ----------

RE_REVIEW = SK / "crav1-review-pr/scripts/re_review.py"
ADO = SK / "crav1-review-pr/scripts/ado_threads.py"
GH = SK / "crav1-review-pr/scripts/gh_threads.py"


class QuietReReview(unittest.TestCase):
    def test_nothing_new_posts_no_comment_and_approves(self):
        out = js(RE_REVIEW, "post-plan", "--pr", "42", "--sha", "e" * 40, "--thread", "15",
                 "--thread-status", "active", "--new-findings", "0", "--questions", "0")
        self.assertTrue(out["quiet"])
        self.assertIsNone(out["comment"])
        self.assertIsNone(out["reply"])
        self.assertEqual(out["inline"], [])
        self.assertEqual(out["vote"], "approve")
        self.assertIn("ado_threads.py vote --pr 42 --vote approve", out["command"])
        labels = [o["label"] for o in out["card"]["options"]]
        self.assertEqual(labels[0], "Approve, no comment (Recommended)")
        self.assertEqual(len(labels), 2)

    def test_only_nits_approve_with_suggestions_and_like_is_optional(self):
        out = js(RE_REVIEW, "post-plan", "--pr", "42", "--sha", "e" * 40, "--new-findings", "0",
                 "--nits", "2", "--author-reply", "15:3")
        self.assertEqual(out["vote"], "approve-with-suggestions")
        self.assertTrue(out["like"]["optional"])
        self.assertIn("ado_threads.py like --pr 42 --thread 15 --comment 3", out["like"]["command"])
        gh = js(RE_REVIEW, "post-plan", "--pr", "42", "--sha", "e" * 40, "--new-findings", "0", "--nits", "1",
                "--host", "github")
        self.assertIn("gh_threads.py approve", gh["command"])

    def test_a_new_finding_or_question_still_posts(self):
        out = js(RE_REVIEW, "post-plan", "--pr", "42", "--sha", "e" * 40, "--thread", "15",
                 "--thread-status", "active", "--new-findings", "1", "--finding", "src/store.py:2")
        self.assertFalse(out["quiet"])
        self.assertEqual(out["reply"]["where"], "reply")
        asked = js(RE_REVIEW, "post-plan", "--pr", "42", "--sha", "e" * 40, "--new-findings", "0", "--questions", "1")
        self.assertFalse(asked["quiet"])

    def test_still_open_keeps_the_vote(self):
        out = js(RE_REVIEW, "post-plan", "--pr", "42", "--sha", "e" * 40, "--new-findings", "0", "--still-open", "1")
        self.assertTrue(out["quiet"])
        self.assertIsNone(out["vote"])
        self.assertIn("vote stays as it is", out["line"])

    def test_vote_and_like_preview_without_yes(self):
        vote = js(ADO, "vote", "--pr", "42", "--vote", "approve-with-suggestions", "--org", "https://dev.azure.com/contoso",
                  "--project", "orders", "--repo", "contoso-orders")
        self.assertFalse(vote["set"])
        self.assertIn("set-vote", vote["command"])
        self.assertIsNone(vote["comment"])
        gh = js(GH, "approve", "--repo", "contoso/orders", "--pr", "42")
        self.assertFalse(gh["set"])
        self.assertIn("--approve", gh["route"])
        like = load(GH, "gh1221").cmd_like(type("A", (), {"repo": "contoso/orders", "comment": "9", "yes": True})(),
                                           run=lambda route: "{}")
        self.assertTrue(like["set"])


# ---------- D. the verify stamp ignores ticks and Synced at ----------

VERIFY_ROWS = SK / "crav1-verify-build-against-spec/scripts/verify_rows.py"
VERIFY_MD = """# Verify

| T# | Title | Status | Verify |
| --- | --- | --- | --- |
| T1 | Add retry | Implemented, verified, tick pending | tests green |
| T2 | Store the key | Implemented, verified, tick pending | checked by eye |
"""


class VerifyStamp(unittest.TestCase):
    def _repo(self):
        repo, spec = slice_repo("# Tasks\n- [ ] T1 Add retry (branch: feature/some-feature)\n"
                                "- [ ] T2 Store the key (branch: feature/other)\n")
        write(spec / "verify.md", VERIFY_MD)
        for task, branch, tip in (("T1", "feature/some-feature", "abcdef123456"), ("T2", "feature/other", "123456abcdef")):
            js(VERIFY_ROWS, "set", "--file", str(spec / "verify.md"), "--task", task, "--status",
               "Implemented, verified, tick pending", "--evidence", "tests green", "--branch", branch, "--tip", tip, "--yes")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "verify")
        tips = write(repo / "tips.json", json.dumps({"T1": "abcdef123456", "T2": "999999999999"}))
        return repo, spec, tips

    def test_ticks_notes_and_synced_at_do_not_move_the_stamp(self):
        vr = load(VERIFY_ROWS, "vr1221_stamp")
        _repo, spec = slice_repo()
        before = vr.spec_stamp(spec)
        tasks = spec / "tasks.md"
        tasks.write_text(tasks.read_text(encoding="utf-8").replace("- [ ] T1 Add the retry policy (branch: feature/some-feature)",
                                                                   "- [x] T1 Add the retry policy (branch: feature/some-feature) (PR 71) merged"),
                         encoding="utf-8")
        spec_md = spec / "spec.md"
        spec_md.write_text(spec_md.read_text(encoding="utf-8").replace("abc1234 (2026-12-01)", "def5678 (2026-12-03)"),
                           encoding="utf-8")
        self.assertEqual(vr.spec_stamp(spec), before)
        spec_md.write_text(spec_md.read_text(encoding="utf-8") + "- Orders time out after 30 seconds.\n", encoding="utf-8")
        self.assertNotEqual(vr.spec_stamp(spec), before)

    def test_tick_and_synced_at_alone_keep_rows(self):
        _repo, spec, tips = self._repo()
        tasks = spec / "tasks.md"
        tasks.write_text(tasks.read_text(encoding="utf-8").replace("- [ ] T1", "- [x] T1"), encoding="utf-8")
        spec_md = spec / "spec.md"
        spec_md.write_text(spec_md.read_text(encoding="utf-8").replace("abc1234 (2026-12-01)", "def5678 (2026-12-03)"),
                           encoding="utf-8")
        out = js(VERIFY_ROWS, "scope", "--file", str(spec / "verify.md"), "--tips-json", str(tips))
        self.assertFalse(out["stamp_moved"])
        self.assertEqual(out["kept"], ["T1"])
        self.assertEqual(out["rerun"], ["T2"])  # only the row whose tip moved

    def test_an_old_stamp_with_only_ignored_changes_is_not_a_full_rerun(self):
        repo, spec, tips = self._repo()
        verify = spec / "verify.md"
        # A stamp written by an older kit, before Synced at was ignored, then committed.
        verify.write_text(verify.read_text(encoding="utf-8").replace(
            load(VERIFY_ROWS, "vr1221_old").read_tips(verify.read_text(encoding="utf-8"))["stamp"], "0123456789ab"),
            encoding="utf-8")
        g(repo, "commit", "-qam", "old stamp")
        spec_md = spec / "spec.md"
        spec_md.write_text(spec_md.read_text(encoding="utf-8").replace("abc1234 (2026-12-01)", "def5678 (2026-12-03)"),
                           encoding="utf-8")
        out = js(VERIFY_ROWS, "scope", "--file", str(verify), "--tips-json", str(tips))
        self.assertFalse(out["stamp_moved"])

    def test_full_rerun_names_the_line_and_offers_scoped(self):
        _repo, spec, tips = self._repo()
        plan = spec / "plan.md"
        plan.write_text(plan.read_text(encoding="utf-8") + "- Orders time out after 30 seconds.\n", encoding="utf-8")
        out = js(VERIFY_ROWS, "scope", "--file", str(spec / "verify.md"), "--tips-json", str(tips))
        self.assertTrue(out["stamp_moved"])
        self.assertEqual(out["rerun"], ["T1", "T2"])
        # 1.222.0: the changed lines come grouped, with the rows each group touches.
        self.assertIn("1 other line in plan.md (may touch every row), such as `- Orders time out after 30 seconds.`",
                      out["kept_line"])
        self.assertEqual(out["moved_by"][0]["file"], "plan.md")
        self.assertEqual(out["scoped_rerun"], ["T2"])
        labels = [o["label"] for o in out["card"]["options"]]
        self.assertEqual(labels[0], "Verify all 2 rows again (Recommended)")
        self.assertIn("only the 1 row whose code moved", labels[1])


# ---------- E. outcome-worded decision cards ----------

GAP = SK / "crav1-fix-bug/scripts/gap_path.py"
UPDATE_KIT = SK / "crav1-update-kit/scripts/update_kit.py"
SCRIPT_WORDS = ("plan", "as read", "script")


def _no_script_words(test, labels):
    for label in labels:
        for word in SCRIPT_WORDS:
            test.assertNotRegex(label.lower(), rf"\b{word}\b", label)


class OutcomeCards(unittest.TestCase):
    def _threads(self, status: str, waiting: str = "you") -> Path:
        data = {"pr": "71", "you": "person A", "role": "author", "threads": [
            {"id": 104, "status": status, "path": "src/retry.py", "line": 4, "waiting_on": waiting,
             "comments": [{"by": "person B", "body": "Please add a backoff here."},
                          {"by": "person A", "body": "Good point, I'll fix that in this PR."}]},
            {"id": 105, "status": "active", "path": "src/store.py", "line": 2, "waiting_on": "you",
             "comments": [{"by": "person B", "body": "Please fix this: the function drops the last order."}]},
        ]}
        return write(tmpdir() / "threads.json", json.dumps(data))

    def test_fix_card_names_the_ask_and_says_outcomes(self):
        out = js(FIX_REVIEW, "plan", "--threads", str(self._threads("active")), "--you", "person A",
                 "--role", "author", "--pr", "71")
        card = out["card"]
        self.assertIn("asked for 2 changes", card["question"])
        labels = [o["label"] for o in card["options"]]
        self.assertEqual(labels, ["Make the 2 changes and draft the replies (Recommended)",
                                  "Leave it, the threads stay open", "Stop, nothing changes"])
        _no_script_words(self, labels)

    def test_promise_on_a_closed_thread_is_a_fix_to_lead_with(self):
        out = js(FIX_REVIEW, "plan", "--threads", str(self._threads("fixed", "")), "--you", "person A",
                 "--role", "author", "--pr", "71")
        row = next(r for r in out["rows"] if r["thread"] == "104")
        self.assertEqual(row["action"], "fix")
        self.assertTrue(row["contradiction"])
        self.assertEqual(out["contradictions"], ["104"])
        card = out["card"]
        self.assertIn("promised a change", card["question"])
        labels = [o["label"] for o in card["options"]]
        self.assertTrue(labels[0].startswith("Make "))
        self.assertIn("Leave it, the thread stays open with an unkept promise", labels)
        self.assertFalse(any("skip" in label.lower() or "follow" in label.lower() for label in labels))

    def test_reply_gap_and_update_cards_have_no_script_words(self):
        fix = load(FIX_REVIEW, "fix1221_card")
        _no_script_words(self, [o["label"] for o in fix.card_for("104", "71")["options"]])
        gap = load(GAP, "gap1221")
        source = GAP.read_text(encoding="utf-8")
        self.assertNotIn("Plan the new spec line", source)
        self.assertIn("then its tasks", source)
        uk = load(UPDATE_KIT, "uk1221_card")
        commit = uk.update_card(4, False, "develop")
        labels = [o["label"] for o in commit["options"]]
        self.assertEqual(labels[0], "Update the kit on develop and commit it, not pushed (Recommended)")
        self.assertEqual([o["word"] for o in commit["options"]], commit["words"])
        _no_script_words(self, labels)
        kit2 = uk.update_card(0, True)
        self.assertIn("user folder", kit2["options"][0]["label"])
        del gap

    def test_kit_lint_flags_a_script_word_label(self):
        lint = load(KIT_LINT, "lint1221_outcome")
        self.assertEqual(lint.outcome_card_problems(str(ROOT)), [])
        kit = tmpdir()
        import shutil
        shutil.copytree(SK, kit / ".cursor/skills/crav1", ignore=shutil.ignore_patterns("crav1-docs", "__pycache__"))
        ref = kit / ".cursor/skills/crav1/crav1-review-pr/references/fix.md"
        ref.write_text(ref.read_text(encoding="utf-8") + "\nCard: Go on?\n- **Follow the plan as read (Recommended)**: "
                       "does what the script says.\n- **Stop**: change nothing at all.\n", encoding="utf-8")
        found = lint.outcome_card_problems(str(kit))
        self.assertTrue(any("script word" in item for item in found), found)


# ---------- F. Written: on every ending that writes, and waits without --code-repo ----------

COMMIT_ENDING = SK / "crav1-finalize-commit/scripts/ending.py"
WALK_PROGRESS = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"


class WrittenEverywhere(unittest.TestCase):
    def test_finalize_commit_names_its_commit(self):
        proc = run(COMMIT_ENDING, "--branch", "feature/some-feature")
        self.assertIn("Written: a local commit on feature/some-feature (not pushed, only you).", proc.stdout)
        pushed = run(COMMIT_ENDING, "--branch", "feature/some-feature", "--pushed")
        self.assertIn("Written: origin/feature/some-feature (pushed, the team sees it).", pushed.stdout)
        failed = run(COMMIT_ENDING, "--branch", "feature/some-feature", "--failed")
        self.assertNotIn("Written:", failed.stdout)

    def test_walk_ending_and_verify_reply_take_written(self):
        state = write(tmpdir() / "state.json", json.dumps({"run": ["Go on:\n`/crav1-build-walk orders-api T3`"]}))
        proc = run(WALK_ENDING, "--json", str(state), "--written", "file:docs/specs/orders-api/verify.md")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.rstrip().endswith(
            "Written: `docs/specs/orders-api/verify.md` (specs repo, only you until you push)."), proc.stdout)

    def test_build_walk_endings_take_written(self):
        repo, spec = slice_repo()
        out = js(BUILD_WALK, "next", "--root", str(spec), "--branch", "feature/some-feature",
                 "--written", "file:docs/specs/orders-api/tasks.md")
        self.assertIn("Written: `docs/specs/orders-api/tasks.md`", out["ending"])
        # 1.224.0: a commit:, push: or file: flag is not trusted; git says what
        # the run committed since its start commit, per repo.
        start = g(repo, "rev-parse", "HEAD").strip()
        write(spec / "build-progress/feature--some-feature.md",
              f"# Build progress\n\nBranch: feature/some-feature\n\n## Run\n\nRun: whole branch\nRun yes: yes\n"
              f"Next task: T1\nSpecs start: {start}\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "Record the run")
        end = js(BRANCH_RUN, "ending", "--root", str(spec), "--branch", "feature/some-feature",
                 "--written", "commit:feature/some-feature")
        # 1.222.0: git names the branch the specs commit is really on.
        self.assertIn(f"Written:\n- {repo.name}: `docs/specs/orders-api/build-progress/feature--some-feature.md` "
                      "in a local commit on main (not pushed, only you).", end["ending"])


class WaitsWithoutCodeRepo(unittest.TestCase):
    def test_after_branch_wait_is_met_from_the_current_repo(self):
        repo, spec = slice_repo("# Tasks\n- [ ] T1 Add retry (branch: feature/some-feature)\n"
                                "- [ ] T2 Write the README (after: feature/some-feature) (branch: feature/docs)\n")
        g(repo, "checkout", "-q", "-b", "develop")
        g(repo, "checkout", "-q", "-b", "feature/some-feature")
        write(repo / "src/retry.py", "RETRY = 3\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "retry")
        g(repo, "checkout", "-q", "develop")
        g(repo, "merge", "-q", "--no-ff", "--no-edit", "feature/some-feature")
        wp = load(WALK_PROGRESS, "wp1221_wait")
        self.assertEqual(wp.wait_code_repo(spec, "feature/some-feature").resolve(), repo.resolve())
        stale = wp.stale_waits(spec, {}, None, "develop")
        self.assertEqual([(item["task"], item.get("branch")) for item in stale], [("T2", "feature/some-feature")])
        self.assertEqual(wp.unknown_wait_repos(spec), [])

    def test_a_branch_no_repo_holds_is_asked(self):
        _repo, spec = slice_repo("# Tasks\n- [ ] T1 Add retry (branch: feature/some-feature)\n"
                                 "- [ ] T2 Write the README (after: feature/elsewhere)\n")
        wp = load(WALK_PROGRESS, "wp1221_unknown")
        self.assertEqual(wp.unknown_wait_repos(spec), [{"task": "T2", "branch": "feature/elsewhere"}])
        self.assertEqual(wp.stale_waits(spec, {}, None, "develop"), [])


# ---------- G. update-kit session findings ----------

FLAGS = SK / "crav1-update-kit/scripts/flags.py"


class UpdateKitFindings(unittest.TestCase):
    def setUp(self):
        self.uk = load(UPDATE_KIT, "uk1221")

    def test_big_path_lists_go_to_a_file_and_small_ones_stay(self):
        many = {"files": {"counts": {"update": 300}, "update": [f".cursor/skills/crav1/x{i}.md" for i in range(300)],
                          "clash": [{"path": "a.md"}]},
                "card": {"question": "Update the kit on develop?"}, "kit2_line": None, "ending_args": []}
        slim = self.uk.slim_paths(many, "plan-test")
        self.assertNotIn("update", slim["files"])
        self.assertEqual(slim["files"]["counts"]["update"], 300)
        self.assertEqual(slim["files"]["clash"], [{"path": "a.md"}])
        self.assertIn("card", slim)
        stored = json.loads(Path(slim["paths_file"]).read_text(encoding="utf-8"))
        self.assertEqual(len(stored["files.update"]), 300)
        self.assertLess(len(json.dumps(slim)), 2000)
        self.assertEqual(self.uk.slim_paths(many, "plan-test", list_paths=True), many)
        small = {"files": {"update": ["a.md"]}, "touched": ["a.md"]}
        self.assertEqual(self.uk.slim_paths(small, "plan-test"), small)
        applied = self.uk.slim_paths({"touched": [f"p{i}" for i in range(80)]}, "apply-test")
        self.assertEqual(applied["touched_count"], 80)
        self.assertNotIn("touched", applied)

    def test_kit2_line_after_apply_is_now_and_was(self):
        flags = load(FLAGS, "flags1221")
        self.assertEqual(flags._kit2_note("2.0.0-alpha.10", "2.0.0-alpha.4", False, done=True),
                         " Now 2.0.0-alpha.10; was 2.0.0-alpha.4.")
        self.assertEqual(flags._kit2_note("2.0.0-alpha.10", "none", False, done=True),
                         " Now 2.0.0-alpha.10; was not installed.")
        self.assertIn("Will install", flags._kit2_note("2.0.0-alpha.10", "none", False))
        source = FLAGS.read_text(encoding="utf-8")
        self.assertIn("note = _kit2_note(target, current, warn, done=True)", source)

    def test_ending_says_updated_and_has_written(self):
        root = tmpdir()
        args = self.uk.ending_args(0, "Kit 2.0: updated 2.0.0-alpha.10 at user level, 3 files. Now 2.0.0-alpha.10; was 2.0.0-alpha.4.")
        self.assertEqual(args, ["--not-updated", "--kit2-updated"])
        text = self.uk.ending_text(root, 0, updated=False, kit2_updated=True)
        self.assertIn("Kit 2.0 updated in your user folder", text)
        self.assertNotIn("installed", text)
        self.assertIn("Written: `~/.crav1-2` (your user folder, only you).", text)
        first = self.uk.ending_text(root, 0, updated=False, kit2=True)
        self.assertIn("Kit 2.0 installed in your user folder", first)
        committed = self.uk.ending_text(root, 0, updated=True, files=12, committed_on="develop")
        self.assertIn("Written: a local commit on develop (not pushed, only you).", committed)
        written_only = self.uk.ending_text(root, 12, updated=True, files=12)
        self.assertIn("Written: 12 kit files in this repo (not committed, only you).", written_only)
        self.assertEqual(self.uk.ending_text(root, 0, updated=False), "Run next: nothing needed now.\n")

    def test_heads_up_has_no_agent_line_even_on_master(self):
        for branch in ("master", "main", "feature/some-feature"):
            text = self.uk.heads_up(branch, [])["text"]
            self.assertNotIn("Say merge", text)
            self.assertNotIn("develop", text)
            self.assertIn("Never rebase.", text)
            self.assertIn(f"until {branch} is merged into them", text)

    def test_fetch_has_its_own_help(self):
        proc = run(UPDATE_KIT, "fetch", "--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("update_kit.py fetch --tag vX.Y.Z", proc.stdout)
        self.assertNotIn("detect,resolve-target", proc.stdout)
        overlay = (SK / "crav1-update-kit/references/overlay.md").read_text(encoding="utf-8")
        self.assertIn("update_kit.py fetch --tag vX.Y.Z", overlay)


# ---------- H. maintainer session-review digest and checklist ----------

# 2.0.0-alpha.43 (C151): the session review is one plain script under scripts/, with no skill and no install.
MAINT = ROOT / "maintainer"
DIGEST = ROOT / "scripts/session_review.py"
REPORT = DIGEST
SESSION = ROOT / "scripts/tests/fixtures/session-1221.jsonl"
DUMMY_TERMS = "# dummy contoso-style map for tests only\nFabrikam => contoso\nAvery Sample => person A\navery => person-a\n"


class SessionDigest(unittest.TestCase):
    def setUp(self):
        self.dir = tmpdir()
        self.terms = write(self.dir / "terms.txt", DUMMY_TERMS)

    def digest(self, session=SESSION, *extra):
        out = self.dir / "digest.md"
        result = js(DIGEST, "--session", str(session), "--terms", str(self.terms), "--out", str(out), *extra)
        return result, (out.read_text(encoding="utf-8") if out.is_file() else "")

    def test_parser_pairs_results_groups_turns_and_skips_noise(self):
        mod = load(DIGEST, "digest1221_parse")
        events = mod.turns(mod.read_lines(SESSION))
        calls = [e for e in events if e["kind"] == "call"]
        plan = next(c for c in calls if c["id"] == "tu-plan-1")
        self.assertIn("repo_writes", plan["result"])
        denorm = next(c for c in calls if c["id"] == "tu-plan-2")
        self.assertIn("Refused: a drop-in plan", denorm["result"])  # from toolUseResult
        self.assertTrue(denorm["error"])
        self.assertEqual(plan["turn"], next(c for c in calls if c["id"] == "tu-read-1")["turn"])  # one turn
        self.assertFalse(any("Worker chatter" in (e.get("text") or "") for e in events))  # sidechain dropped

    def test_digest_keeps_kit_parts_and_drops_reads_and_test_logs(self):
        result, text = self.digest()
        self.assertTrue(result["ok"])
        counts = result["counts"]
        self.assertEqual(counts["calls"], 3)
        for key in ("errors", "overrides", "endings", "spec_edits", "push", "rebase"):
            self.assertGreaterEqual(counts[key], 1, key)
        self.assertNotIn("A long readme", text)
        self.assertNotIn("Ran 8 tests", text)
        self.assertIn("Result (error, retry):", text)
        self.assertIn("[--full output omitted", text)
        self.assertNotIn("FULL DUMP LINE", text)
        self.assertIn("### S1", text)
        self.assertIn("git pull --rebase", text)

    def test_term_map_and_generic_scrubber(self):
        _result, text = self.digest()
        for raw in ("Fabrikam", "fabrikam", "Avery", "avery.sample@", "build01", "10.20.30.40", "ghp_abcdefghij"):
            self.assertNotIn(raw, text)
        for placeholder in ("contoso-orders", "person@example.com", "host.example.com", "<ip>", "<token>",
                            "/home/<user>/"):
            self.assertIn(placeholder, text)
        mod = load(DIGEST, "digest1221_scrub")
        self.assertEqual(mod.scrub("token = abc123secret", []), "token = <secret>")
        self.assertIn("docs/specs/orders-api/spec.md", mod.scrub("docs/specs/orders-api/spec.md", []))

    def test_refuses_without_the_term_list(self):
        out = self.dir / "refused.md"
        proc = run(DIGEST, "--session", str(SESSION), "--out", str(out))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Refused", proc.stdout)
        self.assertFalse(out.exists())
        proc = run(DIGEST, "--session", str(SESSION), "--terms", str(self.dir / "missing.txt"), "--out", str(out))
        self.assertEqual(proc.returncode, 2)
        self.assertFalse(out.exists())

    def test_caps_and_size_target(self):
        lines = SESSION.read_text(encoding="utf-8").splitlines()
        big = []
        for n in range(200):
            big.append(json.dumps({"type": "assistant", "message": {"id": f"msg-r{n}", "role": "assistant", "content": [
                {"type": "tool_use", "id": f"tu-r{n}", "name": "Read", "input": {"file_path": f"src/f{n}.py"}}]}}))
            big.append(json.dumps({"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": f"tu-r{n}", "content": "x = 1\n" * 300}]}}))
        big.append(json.dumps({"type": "assistant", "message": {"id": "msg-k", "role": "assistant", "content": [
            {"type": "tool_use", "id": "tu-k", "name": "Bash", "input": {"command": "python3 x/crav1-build-walk/scripts/build_walk.py next"}}]}}))
        big.append(json.dumps({"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "tu-k", "content": "y" * 20000}]}}))
        session = write(self.dir / "big.jsonl", "\n".join(lines + big) + "\n")
        result, text = self.digest(session)
        self.assertGreaterEqual(result["ratio"], 20)
        self.assertIn("[truncated", text)
        small, _text = self.digest(session, "--budget", "1500")
        self.assertLessEqual(small["digest_bytes"], 1700)


class SessionReviewReport(unittest.TestCase):
    def test_known_findings_are_marked_and_regressions_are_new(self):
        out_dir = tmpdir()
        findings = write(out_dir / "findings.json", json.dumps({"session": "64cc14af06", "findings": [
            {"question": 1, "summary": "Ending named Merge PR 71 after it merged", "evidence": ["N1"],
             "severity": "medium", "known": "K2"},
            {"question": 4, "summary": "Rebase advice after a rejected push", "evidence": ["R1", "P1"],
             "severity": "high", "known": None},
            {"question": 6, "summary": "A full dump in the chat", "evidence": ["C3"], "severity": "low",
             "known": "K6", "regression": True},
        ]}))
        report = out_dir / "report.md"
        out = js(REPORT, "--findings", str(findings), "--known", str(MAINT / "known-and-queued.md"), "--out", str(report))
        self.assertEqual(out["known"], 1)
        self.assertEqual(out["new"], 2)
        text = report.read_text(encoding="utf-8")
        self.assertIn("| Q1 | Ending named Merge PR 71 after it merged | N1 | medium | known (K2, 1.221.0, fixed) |", text)
        self.assertIn("new (regression of K6)", text)
        self.assertIn("Escalate: yes.", text)
        self.assertIn("Q4", out["escalate"])
        quiet = write(out_dir / "quiet.json", json.dumps({"findings": [
            {"question": 2, "summary": "x", "evidence": ["N1"], "severity": "low", "known": "K1"}]}))
        calm = js(REPORT, "--findings", str(quiet), "--known", str(MAINT / "known-and-queued.md"), "--out", str(report))
        self.assertTrue(calm["escalate"].startswith("Escalate: no."))

    def test_checklist_is_fixed_and_known_list_has_ids(self):
        skill = run(DIGEST, "checklist").stdout
        for number, word in enumerate(("Stale waits", "Wrong next step", "Missing end writes", "Rebase advice",
                                       "Hand-edit endings", "Wasted turns", "Script usage errors",
                                       "Scripts that disagree", "Push and sync failures", "Skipped cards"), 1):
            self.assertIn(f"{number}. **{word}", skill)
        known = load(REPORT, "report1221").known_items((MAINT / "known-and-queued.md").read_text(encoding="utf-8"))
        self.assertIn("K1", known)
        self.assertTrue(all(item["state"] for item in known.values()))


class MaintainerInstall(unittest.TestCase):
    def setUp(self):
        self.uk = load(UPDATE_KIT, "uk1221_maint")
        self.home = tmpdir()

    def test_a_plain_install_skips_the_maintainer_folder(self):
        for path in ("scripts/session_review.py", "maintainer/README.md", "maintainer/known-and-queued.md"):
            self.assertFalse(self.uk.is_kit_path(path), path)
            self.assertFalse(self.uk.is_managed(path), path)
        self.assertEqual(self.uk.chosen_extras(self.home), [])
        self.assertFalse((self.home / ".claude/skills/crav1-session-review").exists())

    def test_with_maintainer_installs_user_level_and_is_saved(self):
        # 2.0.0-alpha.43 (C151): maintainer/ holds no skill any more, so the opt-in installs nothing; the choice is
        # still saved and removed as before.
        out = js(UPDATE_KIT, "maintainer", "--new", str(ROOT), "--home", str(self.home), "--yes")
        self.assertEqual(out["skills"], [])
        self.assertIn("No opt-in tools in this release.", out["line"])
        self.assertFalse((self.home / ".claude/skills/crav1-session-review").exists())
        self.assertEqual(self.uk.chosen_extras(self.home), ["maintainer"])
        removed = js(UPDATE_KIT, "maintainer", "--without", "--new", str(ROOT), "--home", str(self.home), "--yes")
        self.assertEqual(removed["removed"], [])
        self.assertEqual(self.uk.chosen_extras(self.home), [])

    def test_no_term_list_or_real_session_is_in_the_repo(self):
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.split()
        self.assertFalse([p for p in tracked if p.endswith(".jsonl") and "fixtures/session-1221" not in p])
        self.assertFalse([p for p in tracked if "term" in p.rsplit("/", 1)[-1].lower() and p.endswith((".txt", ".tsv"))])


# ---------- follow-up 1: a walk branch merges through the walk ----------

WALK_PROGRESS = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"


class WalkBranchMergesThroughTheWalk(unittest.TestCase):
    def test_own_merge_entry_names_the_walk_not_merge_pr(self):
        wp = load(WALK_PROGRESS, "wp1221_merge")
        order = [{"pr": 71, "owner": "yours", "branch": "feature/some-feature"},
                 {"pr": 82, "owner": "person B", "branch": "feature/other-feature"}]
        entry = wp.own_merge_entry(order, "orders-api")
        self.assertEqual(entry, "Merge your PR 71 first:\n`/crav1-build-walk orders-api feature/some-feature`")
        self.assertNotIn("/crav1-merge-pr", entry)
        single = wp.own_merge_entry([{"pr": 71, "owner": "yours", "branch": "feature/some-feature"}])
        self.assertEqual(single, "Merge your PR 71 first:\n`/crav1-build-walk feature/some-feature`")

    def test_walk_merge_steps_never_print_merge_pr(self):
        bw = load(BUILD_WALK, "bw1221_merge")
        for phase in ("open-pr", "merge-base", "merge-pr", "tick"):
            with self.subTest(phase=phase):
                out = bw.next_for(bw.prepare_state({"phase": phase, "branch": "feature/some-feature",
                                                    "tasks": ["T1"], "pr": 71, "slug": "orders-api"}))
                self.assertIn("/crav1-merge-pr", out["suppressed"])
                self.assertNotIn("/crav1-merge-pr", out["ending"])
                self.assertIn("/crav1-build-walk orders-api", out["ending"])

    def test_help_and_walk_rules_say_it(self):
        self.assertIn("never `/crav1-merge-pr`", (SK / "crav1-help/references/status.md").read_text(encoding="utf-8"))
        self.assertIn("never `/crav1-merge-pr`", (SK / "crav1-build-walk/references/common.md").read_text(encoding="utf-8"))


# ---------- follow-up 2: merge-pr records the walk merge ----------

class MergePrRecordsTheWalk(unittest.TestCase):
    def _walk(self):
        repo, spec = slice_repo()
        js(BUILD_WALK, "progress", "init", "--root", str(spec), "--branch", "feature/some-feature",
           "--tasks", "T1", "--yes")
        js(BUILD_WALK, "progress", "record", "--root", str(spec), "--branch", "feature/some-feature",
           "--step", "open-pr", "--result", "opened", "--pr", "71", "--yes")
        wp = load(WALK_PROGRESS, "wp1221_rec")
        wp.set_branch_run(spec, "feature/some-feature", "stopped before merge")
        return repo, spec

    def test_merge_is_recorded_in_the_walk_after_the_yes(self):
        repo, spec = self._walk()
        args = ("merge-pr-record", "--specs-repo", str(repo), "--branch", "feature/some-feature", "--pr", "71",
                "--sha", "abc1234def", "--date", "2026-12-03")
        preview = js(BUILD_WALK, *args)
        self.assertFalse(preview["wrote"])
        self.assertIn("Preview only", preview["line"])
        done = js(BUILD_WALK, *args, "--yes")
        self.assertTrue(done["wrote"])
        self.assertEqual(done["recorded"], ["docs/specs/orders-api/build-progress/feature--some-feature.md"])
        self.assertIn("recorded the merge of pull request 71", done["line"])
        self.assertEqual(done["run_next"],
                         ["Tick the verified tasks on feature/some-feature:\n`/crav1-build-walk feature/some-feature`"])
        log = (spec / "build-progress/feature--some-feature.md").read_text(encoding="utf-8")
        self.assertRegex(log, r"- Step: merge-pr\n  Done: \S+\n  Result: merged \(PR 71, merge commit abc1234def")
        self.assertRegex((spec / "walk-progress.md").read_text(encoding="utf-8"),
                         r"- Branch run: feature/some-feature: merged \(")
        again = js(BUILD_WALK, *args, "--yes")
        self.assertFalse(again["wrote"])
        self.assertIn("already recorded", again["line"])

    def test_a_branch_with_no_walk_writes_nothing(self):
        repo, _spec = slice_repo()
        out = js(BUILD_WALK, "merge-pr-record", "--specs-repo", str(repo), "--branch", "feature/other-feature",
                 "--pr", "72", "--yes")
        self.assertEqual((out["recorded"], out["line"]), ([], None))

    def test_merge_pr_loads_the_rule_only_after_a_walk_merge(self):
        skill = (SK / "crav1-merge-pr/SKILL.md").read_text(encoding="utf-8")
        after = (SK / "crav1-merge-pr/references/after-merge.md").read_text(encoding="utf-8")
        rule = (SK / "crav1-merge-pr/references/walk-merge.md").read_text(encoding="utf-8")
        self.assertNotIn("merge-pr-record", skill)
        self.assertIn("references/walk-merge.md", after)
        self.assertIn("merge-pr-record --specs-repo", rule)
        self.assertIn("no second card", rule)


# ---------- follow-up 3: the ending lists only ticked tasks as done ----------

TASK_STATE = SK / "crav1-tasks-ready-to-build/scripts/task_state.py"


class OnlyTickedIsDone(unittest.TestCase):
    WAIT = {"task": "T2", "checks": "deploy health check on contoso-test"}

    def test_lead_names_ticked_as_done_and_pending_as_waiting(self):
        bw = load(BUILD_WALK, "bw1221_done")
        state = bw.prepare_state({"phase": "next-task", "branch": "feature/some-feature", "tasks": ["T1"],
                                  "pr": 71, "slug": "orders-api", "verify_waits": [self.WAIT]})
        out = bw.next_for(state)
        lead = bw.lead_for("next-task", state)
        self.assertEqual(lead, "T1 is done on feature/some-feature; T2 waits on open verify checks before the tick.")
        self.assertIn("Waiting: the open verify checks for T2 (deploy health check on contoso-test)", out["ending"])
        only = bw.prepare_state({"phase": "next-task", "branch": "feature/some-feature", "tasks": [],
                                 "verify_waits": [self.WAIT]})
        self.assertEqual(bw.lead_for("next-task", only),
                         "T2 is merged on feature/some-feature and waits on open verify checks before the tick.")

    def test_state_keeps_a_tick_pending_task_out_of_done(self):
        _repo, spec = slice_repo("# Tasks\n- [x] T1 Add the retry policy (branch: feature/some-feature)\n"
                                 "- [ ] T2 Deploy the orders API (branch: feature/some-feature)\n")
        js(BUILD_WALK, "progress", "init", "--root", str(spec), "--branch", "feature/some-feature",
           "--tasks", "T1,T2", "--yes")
        js(BUILD_WALK, "progress", "record", "--root", str(spec), "--branch", "feature/some-feature",
           "--step", "build,verify,commit,open-pr,merge-base,merge-pr,tick", "--result", "done", "--yes")
        bw = load(BUILD_WALK, "bw1221_state")
        bw.tick_holds = lambda root, tasks: {"T2": dict(self.WAIT)} if any(
            bw._task_token(bw.normalize_task(t)["id"]) == "T2" for t in tasks) else {}
        state = bw.state_from_files(spec, "feature/some-feature")
        self.assertEqual(state["phase"], "next-task")
        self.assertEqual([bw._task_token(bw.normalize_task(t)["id"]) for t in state["tasks"]], ["T1"])
        lead = bw.lead_for(state["phase"], bw.prepare_state(state))
        self.assertTrue(lead.startswith("T1 is done on feature/some-feature; T2 waits"), lead)
        self.assertNotIn("T1 and T2 are done", lead)
        bw.tick_holds = lambda root, tasks: {}
        back = bw.state_from_files(spec, "feature/some-feature")
        self.assertEqual(back["phase"], "tick")

    def test_branch_run_and_manual_lines_say_waiting(self):
        mod = load(BRANCH_RUN, "br1221_wait")
        text = mod.ending({"slug": "orders-api", "branch": "feature/some-feature", "base": "develop",
                           "stop": {"kind": "next", "task": "T3"},
                           "waiting_check": [{"task": "T2", "label": "Store the key (T2)", "check": "after the deploy"}]})["ending"]
        self.assertIn("- Waiting on its check, not ticked yet: Store the key (T2) (after the deploy)", text)
        self.assertNotIn("Done,", text)
        source = MANUAL.read_text(encoding="utf-8")
        self.assertNotIn("is done and waits on its check", source)
        ts = TASK_STATE.read_text(encoding="utf-8")
        self.assertIn("is merged and waits on its tick", ts)


# ---------- follow-up 4: pipelines by name first, numbers in parentheses ----------

PIPELINE_RUN = SK / "crav1-merge-pr/scripts/pipeline_run.py"
CONTOSO_REPOS = """# Repos

| Repo | Purpose | Status | URL | Merges into | Work items go to |
| --- | --- | --- | --- | --- | --- |
| contoso-api | API | active | https://dev.azure.com/contoso/Orders/_git/contoso-api | develop | |
"""
MERGE_SHA = "88c478c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6"


class PipelinesByName(unittest.TestCase):
    def _specs(self) -> Path:
        root = tmpdir()
        write(root / "docs/system/repos.md", CONTOSO_REPOS)
        return root

    def _fixture(self, data: dict) -> str:
        return str(write(tmpdir() / "az.json", json.dumps(data)))

    def test_label_leads_with_the_name(self):
        pr = load(PIPELINE_RUN, "pr1221_label")
        self.assertEqual(pr.pipeline_label("contoso-api-cd", 7, 359), "contoso-api-cd (pipeline 7, run 359)")
        self.assertEqual(pr.pipeline_label("contoso-api-cd", None, 359), "contoso-api-cd (run 359)")
        self.assertEqual(pr.pipeline_label(None, 7, 359), "pipeline name not read (pipeline 7, run 359)")
        self.assertEqual(pr.pipeline_label(), "the pipeline")

    def test_started_line_names_the_pipeline_first(self):
        run = {"id": 359, "buildNumber": "20261203.4", "sourceVersion": MERGE_SHA, "status": "completed",
               "result": "succeeded", "queueTime": "2026-12-03T10:04:00Z",
               "definition": {"id": 7, "name": "contoso-api-cd"}}
        out = js(PIPELINE_RUN, "started", "--root", str(self._specs()), "--commit", MERGE_SHA[:7],
                 "--from-json", self._fixture({"runs": [run]}))
        self.assertEqual(out["line"], "contoso-api-cd (pipeline 7, run 359) for the merge (88c478c): succeeded.")

    def test_watch_reads_the_name_when_only_the_id_is_known(self):
        data = {"run": {"id": 359, "status": "inProgress", "definition": {"id": 7}},
                "definition": {"id": 7, "name": "contoso-api-cd"},
                "timeline": {"records": [{"type": "Stage", "name": "Deploy TEST", "state": "inProgress", "order": 1}]}}
        out = js(PIPELINE_RUN, "watch", "--root", str(self._specs()), "--run", "359",
                 "--from-json", self._fixture(data))
        self.assertTrue(out["line"].startswith("contoso-api-cd (pipeline 7, run 359): running"), out["line"])
        self.assertNotRegex(out["line"], r"^Run \d")

    def test_approvals_card_and_lines_name_the_pipeline(self):
        approval = {"id": "a1", "stageName": "Deploy PROD",
                    "pipeline": {"id": 7, "name": "contoso-api-cd", "owner": {"id": 359}},
                    "steps": [{"assignedApprover": {"displayName": "person A", "uniqueName": "a@example.com"}}]}
        data = {"account": {"user": {"name": "a@example.com"}}, "approvals": [approval]}
        out = js(PIPELINE_RUN, "approvals", "--root", str(self._specs()), "--run", "359",
                 "--from-json", self._fixture(data))
        self.assertEqual(out["card"]["question"], "Approve Deploy PROD for contoso-api-cd (pipeline 7, run 359)?")
        none = js(PIPELINE_RUN, "approvals", "--root", str(self._specs()), "--run", "360",
                  "--from-json", self._fixture({"account": {"user": {"name": "a@example.com"}}, "approvals": [],
                                                "run": {"id": 360, "definition": {"id": 7, "name": "contoso-api-cd"}}}))
        self.assertEqual(none["line"], "contoso-api-cd (pipeline 7, run 360) has no approval waiting.")

    def test_history_lists_names_first(self):
        pr = load(PIPELINE_RUN, "pr1221_history")
        runs = [{"id": 359, "buildNumber": "20261203.4", "sourceVersion": MERGE_SHA, "status": "completed",
                 "result": "failed", "queueTime": "2026-12-03T10:04:00Z", "definition": {"id": 7, "name": "contoso-api-cd"}}]
        out = pr.history(runs, commit=MERGE_SHA[:7])
        self.assertEqual(out["listed"], ["contoso-api-cd (pipeline 7, run 359), commit 88c478c, queued 2026-12-03T10:04:00Z: failed"])

    def test_rules_and_examples_say_it(self):
        ending = (ROOT / "docs/reference/run-ending.md").read_text(encoding="utf-8")
        self.assertIn("## Pipelines in text (1.221.0)", ending)
        for path in (SK / "crav1-merge-pr/references/pipeline-run.md", SK / "crav1-pr-status/references/output.md",
                     SK / "crav1-tasks-ready-to-build/references/verify-behind.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"Pipeline run \d|pipeline \d+ run \d|Pipeline \S+ run \d", path.name)
        we = load(WALK_ENDING, "we1221_reason")
        reason = we.failed_reason("Tests fail at PR 7's tip abc1234: orders-ci (pipeline 6, run 251), 110 failed, "
                                  "173 passed. The retry test fails because the clock moved.")
        self.assertIn("because the clock moved", reason)


# ---------- follow-up 5: the mention style comes from work-item.md and the repo ----------

PICK = SK / "crav1-finalize-commit/scripts/work_item_pick.py"


class MentionStyle(unittest.TestCase):
    def _slice(self, line: str, remote: str | None):
        repo, spec = slice_repo()
        write(spec / "work-item.md", line + "\n")
        if remote:
            g(repo, "remote", "add", "origin", remote)
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "work item")
        return repo, spec

    def test_full_token_as_written_and_bare_id_from_the_repo(self):
        wi = load(PICK, "pick1221")
        _repo, spec = self._slice("Work item: AB#52 — Orders API", None)
        self.assertEqual(wi.mention_for(spec)["text"], "AB#52")
        _repo, spec = self._slice("Work item: 52", "https://github.com/contoso/specs.git")
        self.assertEqual(wi.mention_for(spec)["text"], "AB#52")
        _repo, spec = self._slice("Work item: 52", "https://dev.azure.com/contoso/Orders/_git/specs")
        self.assertEqual(wi.mention_for(spec)["text"], "#52")
        _repo, spec = self._slice("Work item: 52", None)
        self.assertIsNone(wi.mention_for(spec)["text"])
        _repo, spec = self._slice("# Work item\n\nAB#2 Orders CI/CD", None)
        self.assertEqual(wi.mention_for(spec)["text"], "AB#2")

    def test_cli_repo_flag_never_guesses_a_bare_hash(self):
        repo, spec = self._slice("Work item: 52", "https://github.com/contoso/specs.git")
        out = js(PICK, "--file", str(spec / "work-item.md"), "--repo", str(repo))
        self.assertEqual(out["text"], "AB#52")
        bare, spec2 = self._slice("Work item: 52", None)
        out = js(PICK, "--file", str(spec2 / "work-item.md"), "--repo", str(bare))
        self.assertNotIn("text", out)
        self.assertIn("no mention", out["no_text"])

    def test_walk_record_commit_takes_the_repo_style(self):
        repo, spec = self._slice("Work item: 52", "https://github.com/contoso/specs.git")
        js(BRANCH_RUN, "start", "--root", str(spec), "--branch", "feature/some-feature", "--user", "person A", "--yes")
        out = js(BRANCH_RUN, "record", "--root", str(spec), "--branch", "feature/some-feature", "--task", "T1",
                 "--commit", "abcdef1234", "--tests", "green", "--specs-repo", str(repo))
        self.assertTrue(out["committed"], out)
        body = g(repo, "log", "-1", "--format=%B")
        self.assertTrue(body.endswith("AB#52"), body)
        self.assertNotRegex(body, r"(?<!AB)#52")

    def test_commit_own_and_settle_add_the_mention(self):
        repo, spec = self._slice("Work item: AB#52", None)
        write(spec / "build-progress/feature--some-feature.md", "# Build progress\n")
        done = js(BUILD_WALK, "commit-own", "--root", str(spec), "--branch", "feature/some-feature", "--yes")
        self.assertTrue(done["committed"], done)
        self.assertTrue(g(repo, "log", "-1", "--format=%B").endswith("AB#52"))
        rs = load(SK / "crav1-build-walk/scripts/repo_sync.py", "rs1221")
        self.assertEqual(rs.with_mention(repo, ["docs/specs/orders-api/claims.md"], "Record the walk"),
                         "Record the walk\n\nAB#52")
        self.assertEqual(rs.with_mention(repo, ["docs/specs/orders-api/a.md", "docs/specs/other/b.md"], "Record"),
                         "Record")


# ---------- follow-up 6: merge the base in before the pull request opens ----------

class BaseBeforePullRequest(unittest.TestCase):
    def test_behind_branch_merges_the_base_before_open_pr(self):
        bw = load(BUILD_WALK, "bw1221_order")
        facts = {"owner": "self", "built": True, "verified": True, "dirty": False, "pr_open": False}
        self.assertEqual(bw.current_phase({**facts, "behind": True}), "merge-base")
        self.assertEqual(bw.current_phase({**facts, "behind": False}), "open-pr")
        self.assertEqual(bw.current_phase({**facts, "pr_open": True, "behind": True}), "merge-base")

    def test_state_checks_behind_before_the_pull_request(self):
        _repo, spec = slice_repo()
        code = tmpdir()
        g(code, "init", "-q")
        write(code / "README.md", "# contoso orders\n")
        g(code, "add", "-A")
        g(code, "commit", "-qm", "init")
        g(code, "branch", "develop")
        g(code, "checkout", "-q", "-b", "feature/some-feature")
        write(code / "retry.py", "RETRY = 3\n")
        g(code, "add", "-A")
        g(code, "commit", "-qm", "Add the retry policy")
        g(code, "checkout", "-q", "develop")
        write(code / "CHANGES.md", "- develop moved on\n")
        g(code, "add", "-A")
        g(code, "commit", "-qm", "Move develop on")
        g(code, "checkout", "-q", "feature/some-feature")
        js(BUILD_WALK, "progress", "init", "--root", str(spec), "--branch", "feature/some-feature",
           "--tasks", "T1", "--cut-from", "develop", "--yes")
        js(BUILD_WALK, "progress", "record", "--root", str(spec), "--branch", "feature/some-feature",
           "--step", "build,verify,commit", "--result", "done", "--yes")
        bw = load(BUILD_WALK, "bw1221_behind")
        state = bw.state_from_files(spec, "feature/some-feature", code_repo=code)
        self.assertEqual((state["phase"], state.get("before_pr"), state.get("behind_count")), ("merge-base", True, 1))
        lead = bw.lead_for(state["phase"], bw.prepare_state(state))
        self.assertIn("before the pull request opens", lead)
        self.assertNotIn("rebase", lead.lower())
        g(code, "merge", "--no-edit", "-q", "develop")
        after = bw.state_from_files(spec, "feature/some-feature", code_repo=code)
        self.assertEqual(after["phase"], "open-pr")

    def test_rules_say_merge_before_opening(self):
        steps = (SK / "crav1-build-walk/references/steps.md").read_text(encoding="utf-8")
        # 1.222.0: the branch run is split by step into branch-run*.md.
        branch_run = "\n".join(p.read_text(encoding="utf-8")
                               for p in sorted((SK / "crav1-build-walk/references").glob("branch-run*.md")))
        self.assertIn("merges the base in first (1.221.0)", steps)
        self.assertIn("before the pull request opens", branch_run)
        for text in (steps, branch_run):
            for line in text.lower().splitlines():
                if "rebase" in line:
                    self.assertRegex(line, r"never (a )?rebase")


class Release(unittest.TestCase):
    def test_version_stamped(self):
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 221, 0))
        self.assertIn("\n## 1.221.0 (2026-12-03)\n", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_no_rebase_advice_in_the_new_text(self):
        for path in (SK / "crav1-build-walk/references/manual-step.md", ROOT / "maintainer/README.md",
                     SK / "crav1-update-kit/references/heads-up.md"):
            text = path.read_text(encoding="utf-8").lower()
            for line in text.splitlines():
                if "rebase" in line:
                    self.assertRegex(line, r"never rebase|never a rebase|rebase mentions|rebase advice", line)


if __name__ == "__main__":
    unittest.main()
