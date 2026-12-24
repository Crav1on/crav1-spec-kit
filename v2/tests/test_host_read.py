"""Audit item 8: ci-status and pr-threads, read-only host reads.

Recorded JSON fixtures for GitHub and Azure DevOps (sample-org, person A,
person B) and an unreadable host. No test needs a network: the live path is
driven through a stand-in for subprocess.run.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from support import V2, remove, snapshot, temp_dir
from crav1_2 import names as kit_names  # noqa: E402

from crav1_2 import host_read
from crav1_2.cli import main as cli_main
from crav1_2.errors import EngineError

FIXTURES = Path(__file__).resolve().parent / "host_fixtures"


def run(repo, *args, env=None):
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
        cwd=repo, text=True, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(V2), **(env or {})},
    )


def body_of(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


class Recorded(unittest.TestCase):
    """from-file: the recorded CLI output gives the short result."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))

    def read(self, *words):
        return body_of(run(self.root, *words))

    def test_github_pull_request_checks(self):
        out = self.read("ci-status", "41", "from-file", str(FIXTURES / "github-pr-checks.json"))
        self.assertEqual(out["read"], "ok")
        self.assertEqual(out["host"], "github")
        self.assertEqual(out["target"], {"pr": 41})
        self.assertEqual(out["checks"][0], {
            "name": "CI / unit", "state": "pass", "required": True,
            "link": "https://github.com/sample-org/feed/actions/runs/101/job/1",
        })
        self.assertEqual([(row["name"], row["state"], row["required"]) for row in out["checks"]], [
            ("CI / unit", "pass", True), ("CI / lint", "fail", True),
            ("Preview / deploy-preview", "pending", False), ("Docs / docs", "skipped", False),
        ])
        self.assertIsNone(out["checks"][3]["link"])
        self.assertEqual(out["counts"], {"fail": 1, "pending": 1, "cancelled": 0, "pass": 1, "skipped": 1})
        self.assertIn("- fail: CI / lint (required)", out["text"])
        self.assertEqual(out["ending"], f"Run next:\nSee what blocks the pull request:\n`{kit_names.COMMAND_PREFIX}review-pr pr-status 41`\n")
        self.assertFalse(out["wrote"])

    def test_github_branch_runs_keep_the_latest_per_workflow(self):
        out = self.read("ci-status", "branch", "feature/some-feature", "from-file",
                        str(FIXTURES / "github-branch-runs.json"))
        self.assertEqual(out["target"], {"branch": "feature/some-feature"})
        self.assertEqual([(row["name"], row["state"], row["required"]) for row in out["checks"]],
                         [("CI", "pass", None), ("Preview", "pending", None)])
        self.assertEqual(out["ending"], "Run next: nothing needed now.\n")

    def test_github_threads(self):
        out = self.read("pr-threads", "https://github.com/sample-org/feed/pull/41", "from-file",
                        str(FIXTURES / "github-pr-threads.json"))
        self.assertEqual(out["target"], {"pr": 41, "url": "https://github.com/sample-org/feed/pull/41"})
        self.assertEqual(out["threads"][0], {
            "id": "PRRT_sample-org1", "author": "person-a", "login": "person-a", "file": "src/feed/import.py",
            "line": 42, "first_line": "The retry count should come from settings.", "resolved": False,
            "declined": False,
        })
        self.assertEqual([row["resolved"] for row in out["threads"]], [False, False, True])
        self.assertEqual(out["threads"][2]["line"], 7)
        self.assertEqual(out["counts"], {"open": 2, "resolved": 1})
        self.assertIn("open, person-a on src/feed/import.py:42: The retry count", out["text"])
        self.assertIn(f"{kit_names.COMMAND_PREFIX}review-pr review-pr 41", out["ending"])

    def test_azure_policies_name_required_and_link(self):
        out = self.read("ci-status", "7", "from-file", str(FIXTURES / "azure-pr-policies.json"))
        self.assertEqual(out["host"], "azure")
        self.assertEqual([(row["name"], row["state"], row["required"]) for row in out["checks"]], [
            ("Build: feed-ci", "pass", True), ("Minimum number of reviewers", "fail", True),
            ("Build: feed-smoke", "pending", False), ("Comment requirements", "skipped", False),
        ])
        self.assertEqual(out["checks"][0]["link"], "https://dev.azure.com/sample-org/Feed/_build/results?buildId=3101")
        self.assertIsNone(out["checks"][1]["link"])

    def test_azure_branch_runs(self):
        out = self.read("ci-status", "branch", "feature/some-feature", "from-file",
                        str(FIXTURES / "azure-branch-runs.json"))
        self.assertEqual([(row["name"], row["state"]) for row in out["checks"]],
                         [("feed-ci", "fail"), ("feed-smoke", "pending")])
        self.assertEqual(out["checks"][0]["link"], "https://dev.azure.com/sample-org/Feed/_build/results?buildId=3201")

    def test_azure_threads_skip_system_comments(self):
        out = self.read("pr-threads", "7", "from-file", str(FIXTURES / "azure-pr-threads.json"))
        self.assertEqual([(row["id"], row["resolved"]) for row in out["threads"]], [(7, False), (9, False), (8, True)])
        self.assertEqual(out["threads"][0], {
            "id": 7, "author": "Person A", "login": None, "file": "/src/feed/import.py", "line": 42,
            "first_line": "The retry count should come from settings.", "resolved": False, "declined": False,
        })
        self.assertEqual(out["threads"][1]["line"], 7)
        self.assertEqual(out["threads"][2]["first_line"], "Typo in the window time.")
        self.assertIsNone(out["threads"][2]["file"])

    def test_unreadable_host_is_a_result_not_a_failed_check(self):
        result = run(self.root, "ci-status", "41", "from-file", str(FIXTURES / "unreadable.json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)
        self.assertEqual(out["read"], "host-unreadable")
        self.assertEqual(out["error"], "not-signed-in")
        self.assertEqual(out["checks"], [])
        self.assertEqual(out["counts"]["fail"], 0)
        self.assertIn("gh is not signed in", out["reason"])
        self.assertIn("This is not a failed check", out["text"])
        self.assertEqual(out["ending"], "Run next:\nSign the host CLI in, then read again:\n`gh auth login`\n")
        threads = body_of(run(self.root, "pr-threads", "41", "from-file", str(FIXTURES / "unreadable.json")))
        self.assertEqual(threads["read"], "host-unreadable")
        self.assertEqual(threads["threads"], [])

    def test_plain_prints_the_text_and_one_run_next(self):
        result = run(self.root, "ci-status", "41", "from-file", str(FIXTURES / "github-pr-checks.json"), "plain")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Run next:"), 1)
        self.assertIn("CI / lint", result.stdout)

    def test_neither_word_writes_a_file(self):
        before = snapshot(self.root)
        for name in sorted(FIXTURES.glob("*.json")):
            data = json.loads(name.read_text(encoding="utf-8"))
            if "cases" in data:
                continue  # replay fixtures (2.0.0-alpha.21), not recordings: test_host_fixtures.py replays them
            for word in ("ci-status", "pr-threads"):
                if word == "pr-threads" and "threads" not in data and "error" not in data:
                    continue
                if word == "ci-status" and "threads" in data:
                    continue
                target = ["branch", "feature/some-feature"] if "runs" in data else ["41"]
                result = run(self.root, word, *target, "from-file", str(name))
                self.assertEqual(result.returncode, 0, (name.name, word, result.stderr))
                self.assertFalse(json.loads(result.stdout)["wrote"])
        self.assertEqual(snapshot(self.root), before)

    def test_refusals(self):
        bad = run(self.root, "ci-status")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("takes one pull request", bad.stderr)
        self.assertEqual(run(self.root, "pr-threads", "branch", "main").returncode, 2)
        self.assertEqual(run(self.root, "ci-status", "branch", "a;rm").returncode, 2)
        self.assertEqual(run(self.root, "ci-status", "41", "--from-file", "x.json").returncode, 2)
        missing = run(self.root, "ci-status", "41", "from-file", str(FIXTURES / "github-pr-threads.json"))
        self.assertEqual(missing.returncode, 2)
        self.assertIn("has no checks", missing.stderr)


class FakeRun:
    """Stands in for subprocess.run. Records every call; answers from the recorded fixtures."""

    def __init__(self, answers: dict[tuple[str, ...], object], remote: str):
        self.calls: list[tuple[object, dict]] = []
        self.answers = answers
        self.remote = remote

    def __call__(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        name = [Path(cmd[0]).name, *cmd[1:]]
        if name[:2] == ["git", "remote"]:
            out = "origin\n" if len(name) == 2 else self.remote + "\n"
            return subprocess.CompletedProcess(cmd, 0, out, "")
        for prefix, answer in self.answers.items():
            if tuple(name[:len(prefix)]) == prefix and (prefix[-1] != "checks" or "--required" not in name):
                code = 1 if prefix[:3] == ("gh", "pr", "checks") else 0
                return subprocess.CompletedProcess(cmd, code, json.dumps(answer), "")
            if prefix == ("gh", "pr", "checks", "--required") and "--required" in name:
                return subprocess.CompletedProcess(cmd, 1, json.dumps(answer), "")
        return subprocess.CompletedProcess(cmd, 1, "", "unexpected")


class Live(unittest.TestCase):
    """The host path, with subprocess.run replaced: argument lists only, read-only, timeouts."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        os.environ.pop("CRAV1_NO_HOST_LOOKUP", None)

    def _drive(self, fake, word, *words):
        with mock.patch.object(host_read.subprocess, "run", fake), \
                mock.patch.object(host_read.shutil, "which", lambda name: f"/usr/bin/{name}"), \
                mock.patch.dict(os.environ, {"CRAV1_HOST_TIMEOUT": ""}, clear=False):
            os.environ.pop("CRAV1_NO_HOST_LOOKUP", None)
            return host_read.host_word(self.root, word, list(words))

    def _fixture(self, name):
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

    def test_every_call_is_a_read_only_argument_list_without_a_shell(self):
        gh = self._fixture("github-pr-checks.json")
        cases = [
            ("https://github.com/sample-org/feed.git", {("gh", "pr", "checks"): gh["checks"],
                                                     ("gh", "pr", "checks", "--required"): gh["required"]},
             "ci-status", ["41"]),
            ("https://github.com/sample-org/feed.git", {("gh", "run", "list"): self._fixture("github-branch-runs.json")["runs"]},
             "ci-status", ["branch", "feature/some-feature"]),
            ("https://github.com/sample-org/feed.git", {("gh", "api", "graphql"): self._fixture("github-pr-threads.json")["threads"]},
             "pr-threads", ["41"]),
            ("https://dev.azure.com/sample-org/Feed/_git/feed", {("az", "repos", "pr", "policy", "list"): self._fixture("azure-pr-policies.json")["policies"]},
             "ci-status", ["7"]),
            ("https://dev.azure.com/sample-org/Feed/_git/feed", {("az", "pipelines", "runs", "list"): self._fixture("azure-branch-runs.json")["runs"]},
             "ci-status", ["branch", "feature/some-feature"]),
            ("https://dev.azure.com/sample-org/Feed/_git/feed", {("az", "devops", "invoke"): self._fixture("azure-pr-threads.json")["threads"]},
             "pr-threads", ["7"]),
        ]
        for remote, answers, word, words in cases:
            fake = FakeRun(answers, remote)
            out = self._drive(fake, word, *words)
            self.assertEqual(out["read"], "ok", (word, words, out))
            self.assertEqual(out["source"], "host")
            recorded = self.read_recorded(word, words, remote)
            key = "checks" if word == "ci-status" else "threads"
            self.assertEqual(out[key], recorded[key], (word, words))
            for cmd, kwargs in fake.calls:
                self.assertIsInstance(cmd, list)
                self.assertTrue(all(isinstance(part, str) for part in cmd))
                self.assertIs(kwargs.get("shell"), False)
                self.assertIn("timeout", kwargs)
                named = (Path(cmd[0]).name, *cmd[1:])
                self.assertTrue(any(named[:len(p)] == p for p in host_read.READ_ONLY), named)
                self.assertNotIn("mutation", " ".join(cmd))
            hosts = [cmd for cmd, _ in fake.calls if Path(cmd[0]).name in {"gh", "az"}]
            self.assertTrue(hosts)
            if Path(hosts[0][0]).name == "az" and "invoke" in hosts[0]:
                self.assertEqual(hosts[0][hosts[0].index("--http-method") + 1], "GET")

    def read_recorded(self, word, words, remote):
        host = "github" if "github" in remote else "azure"
        names = {("ci-status", "github", "41"): "github-pr-checks.json",
                 ("ci-status", "github", "branch"): "github-branch-runs.json",
                 ("pr-threads", "github", "41"): "github-pr-threads.json",
                 ("ci-status", "azure", "7"): "azure-pr-policies.json",
                 ("ci-status", "azure", "branch"): "azure-branch-runs.json",
                 ("pr-threads", "azure", "7"): "azure-pr-threads.json"}
        name = names[(word, host, words[0])]
        return host_read.host_word(self.root, word, [*words, "from-file", str(FIXTURES / name)])

    def test_the_module_never_uses_a_shell(self):
        source = Path(host_read.__file__).read_text(encoding="utf-8")
        self.assertNotIn("shell=True", source)
        self.assertNotIn("os.system", source)
        self.assertNotIn("os.popen", source)
        self.assertIn("shell=False", source)
        cli_source = (V2 / "crav1_2" / "cli.py").read_text(encoding="utf-8")
        self.assertNotIn("shell=True", cli_source)

    def test_only_read_only_commands_start(self):
        for cmd in (["gh", "pr", "merge", "41"], ["az", "repos", "pr", "update", "--id", "7"],
                    ["gh", "api", "graphql", "-f", "query=mutation { x }"],
                    ["az", "devops", "invoke", "--http-method", "POST"], ["sh", "-c", "gh pr checks 41"]):
            with self.assertRaises(EngineError):
                host_read.run_read_only(cmd, cwd=self.root, timeout=1)
        with self.assertRaises(EngineError):
            host_read.run_read_only("gh pr checks 41", cwd=self.root, timeout=1)

    def test_timeout_says_so_plainly(self):
        def slow(cmd, **kwargs):
            if Path(cmd[0]).name == "git":
                out = "origin\n" if len(cmd) == 2 else "https://github.com/sample-org/feed.git\n"
                return subprocess.CompletedProcess(cmd, 0, out, "")
            raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])
        out = self._drive(slow, "ci-status", "41")
        self.assertEqual(out["read"], "host-unreadable")
        self.assertEqual(out["error"], "timeout")
        self.assertEqual(out["reason"], "gh gave no answer within 8 s")
        self.assertEqual(out["checks"], [])

    def test_missing_cli_no_remote_and_lookup_off(self):
        fake = FakeRun({}, "https://github.com/sample-org/feed.git")
        with mock.patch.object(host_read.subprocess, "run", fake), \
                mock.patch.object(host_read.shutil, "which", lambda name: None):
            out = host_read.host_word(self.root, "pr-threads", ["41"])
        self.assertEqual((out["read"], out["error"]), ("host-unreadable", "cli-missing"))
        self.assertIn("gh is not installed", out["reason"])
        other = FakeRun({}, "https://git.example/sample-org/feed.git")
        out = self._drive(other, "ci-status", "41")
        self.assertEqual(out["error"], "no-host")
        with mock.patch.dict(os.environ, {"CRAV1_NO_HOST_LOOKUP": "1"}):
            out = host_read.host_word(self.root, "ci-status", ["41"])
        self.assertEqual(out["error"], "lookup-off")

    def test_not_signed_in_is_classified(self):
        def denied(cmd, **kwargs):
            if Path(cmd[0]).name == "git":
                out = "origin\n" if len(cmd) == 2 else "https://dev.azure.com/sample-org/Feed/_git/feed\n"
                return subprocess.CompletedProcess(cmd, 0, out, "")
            return subprocess.CompletedProcess(cmd, 1, "", "ERROR: Please run 'az login' to setup account.")
        out = self._drive(denied, "pr-threads", "7")
        self.assertEqual(out["error"], "not-signed-in")
        self.assertIn("`az login`", out["ending"])

    def test_cli_word_in_process_never_writes(self):
        before = snapshot(self.root)
        buffer = io.StringIO()
        with redirect_stdout(buffer), mock.patch.dict(os.environ, {"CRAV1_NO_HOST_LOOKUP": "1"}):
            code = cli_main(["ci-status", "41", "repo", str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(buffer.getvalue())["read"], "host-unreadable")
        self.assertEqual(snapshot(self.root), before)


if __name__ == "__main__":
    unittest.main()
