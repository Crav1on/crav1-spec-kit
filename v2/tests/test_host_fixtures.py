"""Hand-written host fixtures for the GitHub and Azure DevOps write side (2.0.0-alpha.21).

Reads replay through the existing parsers in host_read (ci-status, pr-threads)
with the host call stubbed. The write side (create, view, merge, complete) has
no parser yet; ship (2.0.0-alpha.22) builds it, so these tests check that each
fixture loads and has the fields ship will need. Every fixture is checked for
token-looking values and for addresses outside the documentation ranges.
"""

from __future__ import annotations

import ipaddress
import json
import re
import unittest
from urllib.parse import urlparse

from support import remove, temp_dir

from crav1_2 import host_read, redact
from host_replay import FIXTURES, case, fixture, replay

WRITE_SIDE = (
    "github-pr-create.json", "github-pr-view.json", "github-pr-checks-cases.json", "github-review-threads.json",
    "github-pr-merge.json", "azure-pr-create.json", "azure-pr-show.json", "azure-pr-policies-cases.json",
    "azure-pr-threads-cases.json", "azure-pr-complete.json",
    # 2.0.0-alpha.24: the review words.
    "github-pr-view-signed-out.json", "azure-pr-show-signed-out.json", "github-pr-review.json",
    "github-pr-comment.json", "github-viewer.json", "github-pr-author.json", "azure-pr-thread-create.json",
)
# The fields ship will read, per fixture and stdout shape.
GH_VIEW_FIELDS = ("number", "url", "state", "isDraft", "mergeable", "mergeStateStatus", "headRefName", "baseRefName",
                  "headRefOid", "mergeCommit", "mergedAt", "closedAt", "reviewDecision")
AZ_PR_FIELDS = ("pullRequestId", "status", "isDraft", "mergeStatus", "sourceRefName", "targetRefName",
                "lastMergeSourceCommit")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
# A URL may point at the hosts themselves or at example.com; an email only at example.com.
_HOSTS = ("github.com", "dev.azure.com", "example.com")
_URL = re.compile(r"https?://[^\s\"'<>)]+")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
_DOCUMENTATION = tuple(ipaddress.ip_network(net) for net in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32"))


def _host_ok(host: str) -> bool:
    host = host.lower()
    return (any(host == name or host.endswith("." + name) for name in _HOSTS)
            or host.endswith(".visualstudio.com"))


class FixtureSafety(unittest.TestCase):
    def test_no_token_and_no_outside_address(self):
        files = sorted(FIXTURES.glob("*.json"))
        self.assertGreaterEqual(len(files), len(WRITE_SIDE))
        for path in files:
            text = path.read_text(encoding="utf-8")
            with self.subTest(fixture=path.name):
                self.assertEqual(redact.secret_kinds(text), [])
                for item in redact.address_finds(text, redact.IpLists()):
                    ip = ipaddress.ip_address(item["address"])
                    self.assertTrue(any(ip.version == net.version and ip in net for net in _DOCUMENTATION), item)
                for url in _URL.findall(text):
                    self.assertTrue(_host_ok(urlparse(url).hostname or ""), url)
                for match in _EMAIL.finditer(text):
                    if match.group(0).startswith("git@") and _host_ok(match.group(1)):
                        continue  # an SSH remote such as git@github.com:sample-org/sample-repo.git
                    self.assertTrue(match.group(1).lower().endswith("example.com"), match.group(0))

    def test_the_check_catches_a_token_and_an_address(self):
        self.assertNotEqual(redact.secret_kinds('{"token": "ghp_' + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8" + '"}'), [])
        found = redact.address_finds("host 8.8.8.8", redact.IpLists())
        ip = ipaddress.ip_address(found[0]["address"])
        self.assertFalse(any(ip.version == net.version and ip in net for net in _DOCUMENTATION))
        self.assertFalse(_host_ok("sample-org.example.net"))

    def test_write_side_fixtures_say_they_are_samples(self):
        for name in WRITE_SIDE:
            with self.subTest(fixture=name):
                data = fixture(name)
                self.assertIn("Hand-written sample output", data["_sample"])
                self.assertIn(data["host"], ("github", "azure"))
                self.assertTrue(data["cases"])
                self.assertEqual(list(data["command"][:len(data["match"])]), data["match"])
                self.assertEqual(data["command"][0], {"github": "gh", "azure": "az"}[data["host"]])
                for which, row in data["cases"].items():
                    self.assertIsInstance(row["exit"], int, which)
                    self.assertIn("stdout", row, which)


class ReadsReplay(unittest.TestCase):
    """Fixtures for calls host_read already makes, replayed through its parsers with the call stubbed."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))

    def _word(self, name, which, word, *words):
        with replay(name, which) as fake:
            out = host_read.host_word(self.root, word, list(words))
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
            self.assertIsNotNone(kwargs.get("timeout"))
        self.assertFalse(out["wrote"])
        self.assertEqual(out["read"], "ok", out.get("reason"))
        return out

    def test_github_checks(self):
        expect = {"all-green": {"pass": 2, "fail": 0, "pending": 0},
                  "one-failing": {"pass": 1, "fail": 1, "pending": 0},
                  "one-pending": {"pass": 1, "fail": 0, "pending": 1}}
        for which, counts in expect.items():
            with self.subTest(case=which):
                out = self._word("github-pr-checks-cases", which, "ci-status", "41")
                self.assertEqual(out["host"], "github")
                self.assertEqual({key: out["counts"][key] for key in counts}, counts)

    def test_azure_policies(self):
        expect = {"approved": {"pass": 2, "fail": 0, "pending": 0},
                  "rejected": {"pass": 1, "fail": 1, "pending": 0},
                  "running": {"pass": 1, "fail": 0, "pending": 1}}
        for which, counts in expect.items():
            with self.subTest(case=which):
                out = self._word("azure-pr-policies-cases", which, "ci-status", "41")
                self.assertEqual(out["host"], "azure")
                self.assertEqual({key: out["counts"][key] for key in counts}, counts)
                self.assertTrue(all(row["required"] for row in out["checks"]))

    def test_github_threads(self):
        out = self._word("github-review-threads", "one-unresolved", "pr-threads", "41")
        self.assertEqual(out["counts"], {"open": 1, "resolved": 1})
        self.assertEqual(out["threads"][0]["id"], "PRRT_sample0001")
        out = self._word("github-review-threads", "all-resolved", "pr-threads", "41")
        self.assertEqual(out["counts"], {"open": 0, "resolved": 1})

    def test_azure_threads(self):
        out = self._word("azure-pr-threads-cases", "active-and-fixed", "pr-threads", "41")
        # The system comment thread is not a review thread.
        self.assertEqual(out["counts"], {"open": 1, "resolved": 1})
        self.assertEqual(out["threads"][0]["file"], "/src/sample/module.py")
        out = self._word("azure-pr-threads-cases", "all-fixed", "pr-threads", "41")
        self.assertEqual(out["counts"], {"open": 0, "resolved": 1})

    def test_a_write_call_never_runs_through_the_read_path(self):
        for argv in (["gh", "pr", "merge", "41", "--merge"], ["gh", "pr", "create"],
                     ["az", "repos", "pr", "update", "--id", "41", "--status", "completed"]):
            with self.subTest(argv=argv), replay("github-pr-merge", "merge-commit") as fake:
                with self.assertRaises(host_read.EngineError):
                    host_read.run_read_only(argv, cwd=self.root, timeout=5)
                self.assertEqual(fake.calls, [])


class WriteSideFields(unittest.TestCase):
    """No parser yet (ship builds it in 2.0.0-alpha.22): each case loads and has what ship will read."""

    def test_github_create(self):
        self.assertRegex(case("github-pr-create", "created")["stdout"].strip(),
                         r"^https://github\.com/sample-org/sample-repo/pull/\d+$")
        refused = case("github-pr-create", "already-exists")
        self.assertNotEqual(refused["exit"], 0)
        self.assertIn("already exists", refused["stderr"])

    def test_github_view_states(self):
        states = {}
        for which, row in fixture("github-pr-view")["cases"].items():
            view = row["stdout"]
            for field in GH_VIEW_FIELDS:
                self.assertIn(field, view, f"{which}: {field}")
            states[which] = (view["state"], view["isDraft"], view["mergeable"])
        self.assertEqual(states["open-mergeable"], ("OPEN", False, "MERGEABLE"))
        self.assertEqual(states["open-not-mergeable"], ("OPEN", False, "CONFLICTING"))
        self.assertEqual(states["draft"], ("OPEN", True, "MERGEABLE"))
        self.assertEqual(states["merged"][0], "MERGED")
        self.assertEqual(states["closed"][0], "CLOSED")
        self.assertEqual(fixture("github-pr-view")["cases"]["open-blocked"]["stdout"]["mergeStateStatus"], "BLOCKED")
        self.assertRegex(fixture("github-pr-view")["cases"]["merged"]["stdout"]["mergeCommit"]["oid"], _COMMIT)

    def test_github_merge(self):
        data = fixture("github-pr-merge")
        self.assertIn("--merge", data["command"])
        self.assertNotIn("--squash", data["command"])
        done = data["cases"]["merge-commit"]
        self.assertEqual(done["exit"], 0)
        self.assertEqual(done["view_after"]["state"], "MERGED")
        self.assertRegex(done["view_after"]["mergeCommit"]["oid"], _COMMIT)
        for which in ("refused-checks", "refused-protection"):
            refused = data["cases"][which]
            self.assertNotEqual(refused["exit"], 0, which)
            self.assertTrue(refused["stderr"].strip(), which)
            self.assertEqual(refused["view_after"]["state"], "OPEN", which)
            self.assertIsNone(refused["view_after"]["mergeCommit"], which)

    def test_azure_create_and_show(self):
        created = case("azure-pr-create", "created")["stdout"]
        for field in (*AZ_PR_FIELDS, "url", "repository", "createdBy"):
            self.assertIn(field, created)
        self.assertEqual(created["status"], "active")
        states = {}
        for which, row in fixture("azure-pr-show")["cases"].items():
            for field in (*AZ_PR_FIELDS, "lastMergeCommit", "closedDate", "completionOptions"):
                self.assertIn(field, row["stdout"], f"{which}: {field}")
            states[which] = (row["stdout"]["status"], row["stdout"]["isDraft"])
        self.assertEqual(states, {"active": ("active", False), "active-by-person-a": ("active", False),
                                  "draft": ("active", True),
                                  "completed": ("completed", False), "abandoned": ("abandoned", False)})

    def test_azure_complete(self):
        data = fixture("azure-pr-complete")
        self.assertEqual(data["command"][data["command"].index("--squash") + 1], "false")
        done = data["cases"]["merge-commit"]["stdout"]
        for field in (*AZ_PR_FIELDS, "lastMergeCommit", "completionOptions"):
            self.assertIn(field, done)
        self.assertEqual(done["status"], "completed")
        self.assertFalse(done["completionOptions"]["squashMerge"])
        self.assertEqual(done["completionOptions"]["mergeStrategy"], "noFastForward")
        self.assertRegex(done["lastMergeCommit"]["commitId"], _COMMIT)
        refused = data["cases"]["refused-policy"]
        self.assertNotEqual(refused["exit"], 0)
        self.assertIn("policy", refused["stderr"])

    def test_every_case_is_json(self):
        for name in WRITE_SIDE:
            for which, row in fixture(name)["cases"].items():
                with self.subTest(fixture=name, case=which):
                    json.dumps(row)


if __name__ == "__main__":
    unittest.main()
