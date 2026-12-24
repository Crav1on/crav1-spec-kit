"""Importing source changes made outside the kit (2.0.0-alpha.15).

Synthetic repos built in the test; parties as roles; no binary fixture is committed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from test_add_show import run

from support import SOT, SPECS, temp_dir

from crav1_2 import names

PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00"
LOGIN_SPEC = "# Login\n\nThe form lives in `src/login/`.\n"
LOGIN_TASKS = "# Tasks\n\n- [ ] T1 Build the form in `src/login/form.py`\n- [ ] T2 Add the session check\n"
BILLING_SPEC = "# Billing\n\nPayments live in `src/billing/`.\n"


def git(root: Path, *args: str) -> str:
    # The repo's own user.name decides the author, not a name set for the shell running the tests.
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))}
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True, env=env).stdout


class Repo(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "symbolic-ref", "HEAD", "refs/heads/main")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        git(self.root, "config", "commit.gpgsign", "false")
        self.ok("init")
        self.write({"src/app.py": "print('app')\n", ".gitignore": "build/\nlocal.txt\n",
                    f"{SPECS}/login/spec.md": LOGIN_SPEC, f"{SPECS}/login/tasks.md": LOGIN_TASKS,
                    f"{SPECS}/billing/spec.md": BILLING_SPEC})
        self.commit("base")
        self.ok("source", "start", "yes")

    # Helpers.
    def ok(self, *args: str, stdin: str | None = None) -> dict:
        out = run(self.root, *args, stdin=stdin)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return json.loads(out.stdout)

    def refused(self, *args: str, stdin: str | None = None) -> str:
        out = run(self.root, *args, stdin=stdin)
        self.assertEqual(out.returncode, 2, out.stdout)
        return out.stderr

    def write(self, files: dict[str, object]) -> None:
        for rel, body in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(body, bytes):
                path.write_bytes(body)
            else:
                path.write_text(body, encoding="utf-8")

    def commit(self, message: str, files: dict[str, object] | None = None, *, force: tuple[str, ...] = ()) -> str:
        if files:
            self.write(files)
        git(self.root, "add", "-A")
        for rel in force:
            git(self.root, "add", "-f", rel)
        git(self.root, "commit", "-q", "-m", message)
        return git(self.root, "rev-parse", "HEAD").strip()

    def branch(self, name: str, start: str = "main") -> None:
        git(self.root, "checkout", "-q", "-b", name, start)

    def events(self) -> list[dict]:
        return load_jsonl((self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8"))

    def of(self, kind: str) -> list[dict]:
        return [event["data"] for event in self.events() if event["type"] == kind]

    def plan(self, payload: dict | None = None) -> dict:
        return self.ok("source", "apply", stdin=json.dumps(payload) if payload is not None else None)

    def apply_yes(self, payload: dict | None = None) -> dict:
        return self.ok("source", "apply", "yes", stdin=json.dumps(payload) if payload is not None else None)

    def change(self, plan: dict, sha: str) -> dict:
        return next(item for item in plan["plan"]["changes"] if item["commit"] == sha[:12])


class ManualOrKit(Repo):
    def test_manual_commits_are_imported_and_kit_commits_are_skipped(self):
        manual = self.commit("Tune the app", {"src/app.py": "print('tuned')\n"})
        kit = self.commit("Kit task", {"src/other.py": "x = 1\n"})
        recorded = self.ok("source", "commit-created", "tasks", "login/T2")
        self.assertTrue(recorded["wrote"])
        self.assertEqual(self.of("commit.created")[-1],
                         {"commit": kit[:12], "branch": "main", "tasks": ["login/T2"],
                          "content": self.of("commit.created")[-1]["content"]})
        plan = self.plan()
        self.assertEqual([item["commit"] for item in plan["plan"]["changes"]], [manual[:12]])
        self.assertEqual(plan["plan"]["kit"], [kit[:12]])
        self.assertIn("Kit commits skipped", plan["text"])
        self.assertFalse(self.ok("source", "commit-created", kit)["wrote"])

    def test_kit_work_with_no_record_is_manual(self):
        # A commit on a kit branch that the log does not name is manual work.
        self.branch("feature/login-form")
        sha = self.commit("Form by hand", {"src/login/form.py": "form = True\n"})
        plan = self.plan()
        self.assertEqual(self.change(plan, sha)["main"], "login")


class Scope(Repo):
    def test_ignored_untracked_and_kit_files_are_left_out_and_generated_and_binary_files_are_in(self):
        self.write({"local.txt": "never committed\n", "scratch.py": "untracked\n"})
        (self.root / "scratch.py").unlink()
        # The content root and every old content folder (1.x docs folders, the pre-alpha.25 SoT) are kit folders.
        kit_files = {f"{SOT}/hand.md": "kit\n", **{f"{folder}/hand.md": "kit\n" for folder in names.REFUSED_CONTENT}}
        sha = self.commit("Mixed", {"src/api_pb2.py": "# generated\n", "assets/logo.png": PNG,
                                    "build/out.txt": "built\n", ".crav1/todos.md": "- kit\n", **kit_files},
                          force=("build/out.txt",))
        (self.root / "untracked.py").write_text("not committed\n", encoding="utf-8")
        change = self.change(self.plan(), sha)
        paths = [row["path"] for row in change["files"]]
        self.assertEqual(sorted(paths), ["assets/logo.png", "src/api_pb2.py"])
        left = {row["path"]: row["why"] for row in change["left_out"]}
        for path, why in {"build/out.txt": "ignored", ".crav1/todos.md": "kit file",
                          f"{PROJECT_DIR}/events.jsonl": "kit file", **dict.fromkeys(kit_files, "kit file")}.items():
            self.assertEqual(left.pop(path), why, path)
        self.assertEqual(left, {})
        plan = self.plan()
        self.assertIn("added: assets/logo.png", plan["text"])
        self.assertNotIn("untracked.py", plan["text"])
        self.assertNotIn("local.txt", plan["text"])
        result = self.apply_yes()
        note = result["notes"][0]
        page = (self.root / SOT / note / "note.md").read_text(encoding="utf-8")
        self.assertIn("added: assets/logo.png", page)
        # The binary is listed like any other file and never copied.
        copies = [path for path in (self.root / SOT).rglob("*") if path.is_file() and path.read_bytes() == PNG]
        self.assertEqual(copies, [])
        self.assertFalse(any(path.name == names.REFUSED_SEGMENT for path in (self.root / SOT).rglob("*")))

    def test_a_commit_with_only_kit_files_imports_nothing(self):
        sha = self.commit("Notes by hand", {f"{SPECS}/login/plan.md": "# Plan\n"})
        plan = self.plan()
        self.assertEqual(plan["plan"]["changes"], [])
        self.assertEqual(plan["plan"]["no_source"][0]["commit"], sha[:12])

    def test_the_include_list_adds_a_committed_path_on_later_scans(self):
        self.commit("Tool", {"build/tools/run.sh": "echo run\n"}, force=("build/tools/run.sh",))
        self.assertIn("committed files only", self.refused("source", "include", "build/missing"))
        self.assertIn("kit folder", self.refused("source", "include", f"{SOT}/x.md"))
        for folder in names.REFUSED_CONTENT:
            self.assertIn("kit folder", self.refused("source", "include", f"{folder}/x.md"))
        preview = self.ok("source", "include", "build/tools")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.of("source.included"), [])
        self.assertTrue(self.ok("source", "include", "build/tools", "yes")["wrote"])
        self.assertEqual(self.of("source.included"), [{"path": "build/tools"}])
        sha = self.commit("Tool again", {"build/tools/run.sh": "echo run twice\n"}, force=("build/tools/run.sh",))
        change = self.change(self.plan(), sha)
        self.assertEqual([row["path"] for row in change["files"]], ["build/tools/run.sh"])
        self.assertFalse(self.ok("source", "include", "build/tools", "yes")["wrote"])


class Position(Repo):
    def test_each_commit_once_across_branches_and_nothing_twice(self):
        self.branch("feature/login")
        sha = self.commit("Form", {"src/login/form.py": "form = 1\n"})
        self.branch("copy-of-login", "feature/login")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--no-ff", "-m", "Merge branch 'feature/login'", "feature/login")
        git(self.root, "update-ref", "refs/remotes/origin/feature/login", sha)
        plan = self.plan()
        commits = [item["commit"] for item in plan["plan"]["changes"]]
        self.assertEqual(commits, [sha[:12]])
        self.assertEqual(self.change(plan, sha)["branch"], "feature/login")
        self.assertEqual(len(plan["plan"]["merges"]), 1)
        self.apply_yes()
        again = self.plan()
        self.assertEqual(again["plan"]["changes"], [])
        self.assertIn("Nothing new since the last scan.", again["text"])
        done = self.of("scan.done")
        self.assertEqual((len(done), done[-1]["imported"]), (2, 1))

    def test_unpushed_and_remote_commits_are_both_read(self):
        local = self.commit("Local work", {"src/app.py": "print('local')\n"})
        other = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(other, ignore_errors=True))
        git(other, "clone", "-q", str(self.root), ".")
        git(other, "config", "user.name", "teammate")
        git(other, "config", "user.email", "teammate@example.test")
        git(other, "checkout", "-q", "-b", "fix/login-typo")
        (other / "src" / "login").mkdir(parents=True)
        (other / "src" / "login" / "form.py").write_text("typo = 0\n", encoding="utf-8")
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "Typo")
        pushed = git(other, "rev-parse", "HEAD").strip()
        git(self.root, "fetch", "-q", str(other), "fix/login-typo:refs/remotes/origin/fix/login-typo")
        plan = self.plan()
        self.assertEqual(sorted(item["commit"] for item in plan["plan"]["changes"]), sorted([local[:12], pushed[:12]]))
        self.assertEqual(self.change(plan, pushed)["branch"], "fix/login-typo")
        self.assertEqual(self.change(plan, pushed)["author"], "teammate")

    def test_rewritten_history_falls_back_to_content(self):
        self.branch("feature/login")
        old = self.commit("Form", {"src/login/form.py": "form = 1\n"})
        self.apply_yes()
        git(self.root, "commit", "-q", "--amend", "-m", "Form, reworded")
        new = git(self.root, "rev-parse", "HEAD").strip()
        self.assertNotEqual(old, new)
        plan = self.plan()
        self.assertEqual(plan["plan"]["changes"], [])
        self.assertEqual(plan["plan"]["rewritten"], [{"commit": new[:12], "same_as": old[:12], "was": "imported"}])
        self.assertIn("History was rewritten", plan["text"])


class Belonging(Repo):
    def test_a_feature_branch_decides_the_main_spec_and_each_touched_spec_is_linked(self):
        self.branch("feature/login-form")
        sha = self.commit("Form and fee", {"src/login/form.py": "form = 1\n", "src/billing/fee.py": "fee = 2\n"})
        change = self.change(self.plan(), sha)
        self.assertEqual((change["main"], change["how"]), ("login", "branch name"))
        links = {link["to"]: link["role"] for link in change["links"]}
        self.assertEqual(links, {"spec:login": "main", "spec:billing": "extra", "task:login/T1": "main"})
        self.assertTrue(any("billing: no plan yet" in note for note in change["notes"]))
        self.apply_yes()
        linked = sorted(item["to"] for item in self.of("change.linked"))
        self.assertEqual(linked, ["spec:billing", "spec:login", "task:login/T1"])
        imported = self.of("change.imported")[0]
        self.assertEqual((imported["commit"], imported["branch"]), (sha[:12], "feature/login-form"))
        self.assertEqual(len(imported["content"]), 40)

    def test_an_unnamed_branch_uses_a_guess_then_the_recorded_link(self):
        self.branch("wip/payments")
        first = self.commit("Fee", {"src/billing/fee.py": "fee = 2\n"})
        plan = self.plan()
        change = self.change(plan, first)
        self.assertEqual((change["main"], change["how"], change["guess"]), ("billing", "guess", True))
        self.assertEqual(plan["plan"]["waiting"], ["1"])
        self.assertIn("Best guess: spec:billing", plan["text"])
        self.assertIn("no answer yet", self.refused("source", "apply", "yes"))
        self.apply_yes({"branches": {"wip/payments": "spec:billing"}})
        self.assertIn({"branch": "wip/payments", "to": "spec:billing"}, self.of("change.linked"))
        second = self.commit("Fee again", {"src/app.py": "print('fee')\n"})
        change = self.change(self.plan(), second)
        self.assertEqual((change["main"], change["how"], change["guess"]), ("billing", "recorded link", False))

    def test_no_spec_yet_points_at_the_branch_and_the_sot(self):
        self.branch("feature/reports")
        sha = self.commit("Report", {"src/reports/monthly.py": "report = 1\n"})
        plan = self.plan()
        change = self.change(plan, sha)
        self.assertIsNone(change["main"])
        self.assertEqual(change["no_spec"]["suggested"], "reports")
        self.assertIn("No spec yet for branch feature/reports", plan["text"])
        self.assertIn("no-spec.md", plan["plan"]["load"])


class PreviewAndYes(Repo):
    def test_preview_writes_nothing_and_yes_writes_entries_and_events_and_never_a_spec(self):
        self.branch("feature/login")
        sha = self.commit("Form posts to the old endpoint", {"src/login/form.py": "post('/v1')\n"})
        head = git(self.root, "rev-parse", "HEAD").strip()
        specs = {rel: (self.root / rel).read_bytes() for rel in (f"{SPECS}/login/spec.md",
                                                                 f"{SPECS}/login/tasks.md",
                                                                 f"{SPECS}/billing/spec.md")}
        before = support.snapshot(self.root)
        payload = {"disagreements": [{"commit": sha[:12], "spec": "login", "text": "The spec says /v2.",
                                      "answer": "implementation"}],
                   "summaries": {sha[:12]: "Posts the login form."}}
        plan = self.plan(payload)
        self.assertIn("Recommended: the implementation takes precedence.", plan["text"])
        self.assertIn("Warning:", plan["text"])
        after = support.snapshot(self.root)
        self.assertEqual({key: value for key, value in before.items() if not key.startswith(".git/")},
                         {key: value for key, value in after.items() if not key.startswith(".git/")})
        result = self.apply_yes(payload)
        self.assertTrue(result["wrote"])
        note = result["notes"][0]
        self.assertTrue(note.endswith(f"-manual-{sha[:12]}"))
        page = (self.root / SOT / note / "note.md").read_text(encoding="utf-8")
        self.assertIn(f"Commit {sha[:12]} by tester on branch feature/login", page)
        self.assertIn("added: src/login/form.py", page)
        self.assertIn("Posts the login form.", page)
        added = [event for event in self.events() if event["type"] == "note.added"][-1]["data"]
        self.assertEqual(added["read_commit"], sha[:12])
        question = self.of("question.opened")[-1]
        self.assertIn(f"(note {note})", question["text"])
        self.assertIn("Recommended: the implementation takes precedence.", question["text"])
        self.assertEqual(len(self.of("question.answered")), 1)
        for rel, data in specs.items():
            self.assertEqual((self.root / rel).read_bytes(), data, rel)
        self.assertEqual(git(self.root, "rev-parse", "HEAD").strip(), head)
        self.assertEqual(self.of("scan.done")[-1]["imported"], 1)
        self.assertNotIn("ending", result)  # the implementation wins: no code change to name

    def test_spec_answer_names_the_build_fix_word(self):
        # 2.0.0-alpha.29: the spec takes precedence, so the ending names the build fix word for the code. The
        # import still writes fact notes only; the change itself is nominated (2.0.0-alpha.37, test_nominate).
        self.branch("feature/login")
        sha = self.commit("Form posts to the old endpoint", {"src/login/form.py": "post('/v1')\n"})
        payload = {"disagreements": [{"commit": sha[:12], "spec": "login", "text": "The spec says /v2.",
                                      "answer": "spec"}]}
        result = self.apply_yes(payload)
        self.assertTrue(result["ending"].startswith("Run next:\n"))
        self.assertIn(f"`{names.COMMAND_PREFIX}build fix-item login`", result["ending"])
        added = [event for event in self.events() if event["type"] == "note.added"][-1]["data"]
        self.assertEqual(added["kinds"], ["fact"])

    def test_a_disagreement_must_name_a_linked_spec(self):
        self.branch("feature/login")
        sha = self.commit("Form", {"src/login/form.py": "form = 1\n"})
        payload = {"disagreements": [{"commit": sha[:12], "spec": "reports", "text": "Off."}]}
        self.assertIn("checked per linked spec", self.refused("source", "apply", stdin=json.dumps(payload)))

    def test_a_misshaped_payload_is_refused(self):
        self.commit("Hand work", {"src/app.py": "print('x')\n"})
        self.assertIn("are objects", self.refused("source", "apply", stdin=json.dumps({"branches": ["wip"]})))
        self.assertIn("no field", self.refused("source", "apply", stdin=json.dumps({"answers": {}})))
        self.assertIn("spec:<slug>", self.refused("source", "apply",
                                                  stdin=json.dumps({"branches": {"wip/x": "login"}})))

    def test_skip_covers_a_commit_without_importing_it(self):
        sha = self.commit("Throwaway", {"src/app.py": "print('x')\n"})
        result = self.apply_yes({"skip": [sha[:12]]})
        self.assertEqual(result["notes"], [])
        self.assertEqual(self.of("change.imported"), [])
        self.assertEqual(self.plan()["plan"]["changes"], [])

    def test_signal_writes_repo_changed_once_and_imports_nothing(self):
        self.assertIn("Nothing to signal", self.ok("source", "signal")["text"])
        sha = self.commit("Hand work", {"src/app.py": "print('hand')\n"})
        self.assertFalse(self.ok("source", "signal")["wrote"])
        self.assertTrue(self.ok("source", "signal", "yes")["wrote"])
        self.assertEqual(self.of("repo.changed")[-1]["head"], sha[:12])
        self.assertIn("Already signalled", self.ok("source", "signal", "yes")["text"])
        self.assertEqual(self.of("change.imported"), [])


class FirstRun(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "guide.md").write_text("# Guide\nThe app keeps sessions short.\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "start")

    def test_the_starter_writes_the_starting_position(self):
        payload = {"paths": ["docs"], "notes": [{"slug": "guide", "title": "Guide", "kinds": ["document"],
                                                 "passages": [{"kind": "document", "who": "guide",
                                                               "quote": "The app keeps sessions short."}]}]}
        preview = run(self.root, "starter", "apply", stdin=json.dumps(payload))
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn(f"Starting position for {names.COMMAND_PREFIX}add-to-sot import-changes", json.loads(preview.stdout)["text"])
        out = run(self.root, "starter", "apply", "yes", stdin=json.dumps(payload))
        self.assertEqual(out.returncode, 0, out.stderr)
        events = load_jsonl((self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8"))
        done = [event["data"] for event in events if event["type"] == "scan.done"]
        head = git(self.root, "rev-parse", "HEAD").strip()
        self.assertEqual(done, [{"repo": self.root.name, "covered": [head], "imported": 0}])
        scan = json.loads(run(self.root, "source", "scan").stdout)
        self.assertTrue(scan["position"])
        self.assertEqual(scan["changes"], [])

    def test_without_a_position_the_import_says_to_start(self):
        self.assertEqual(run(self.root, "init").returncode, 0)
        out = json.loads(run(self.root, "source", "apply").stdout)
        self.assertIn("No starting position yet", out["text"])
        self.assertIn("start.md", out["plan"]["load"])
        refused = run(self.root, "source", "apply", "yes")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("no starting position", refused.stderr)

    def test_append_refuses_the_engine_word_types(self):
        self.assertEqual(run(self.root, "init").returncode, 0)
        out = run(self.root, "append", "scan.done", "--repo", "app", "--covered", "a" * 40, "--imported", "0",
                  "--by", "engine")
        self.assertEqual(out.returncode, 2)
        self.assertIn("source apply yes", out.stderr)


if __name__ == "__main__":
    unittest.main()
