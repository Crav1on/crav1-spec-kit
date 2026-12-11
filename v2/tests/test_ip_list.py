"""The project's IP allow list and redact list (2.0.0-alpha.17): `ip-list`, the starter's address items, and
add-to-sot's address check. Every fixture is built in the test; the samples are neutral addresses."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.errors import PathGuardError
from crav1_2.paths import PROJECT_DIR, SETTINGS, guarded_write
from test_add_show import run

from support import snapshot, temp_dir


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Repo(unittest.TestCase):
    FILES: dict[str, str] = {}
    INIT = True

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        for rel, text in self.FILES.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        if self.FILES:
            git(self.root, "add", "-A")
            git(self.root, "commit", "-qm", "fixture")
        if self.INIT:
            self.assertEqual(run(self.root, "init").returncode, 0)

    @property
    def settings(self) -> Path:
        return self.root / SETTINGS

    def ip(self, *words: str):
        return run(self.root, "ip-list", *words, "plain")

    def ok(self, *words: str) -> str:
        done = self.ip(*words)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def lists(self) -> dict:
        return json.loads(self.settings.read_text(encoding="utf-8"))


class Subcommands(Repo):
    INIT = False

    def test_list_on_a_missing_file_prints_both_lists_empty_and_writes_nothing(self):
        before = snapshot(self.root)
        out = self.ok("list")
        self.assertEqual(out, f"Allow list ({SETTINGS}):\n(none)\nRedact list ({SETTINGS}):\n(none)\n")
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(self.settings.exists())

    def test_add_allow_address_creates_the_file_in_its_format(self):
        self.assertIn("Added 8.8.4.4 to the allow list.", self.ok("add", "allow", "8.8.4.4"))
        self.assertEqual(self.settings.read_bytes(),
                         b'{\n  "ip_allow": [\n    "8.8.4.4"\n  ],\n  "ip_redact": []\n}\n')
        self.assertEqual(self.ok("list"), f"Allow list ({SETTINGS}):\n- 8.8.4.4\nRedact list ({SETTINGS}):\n(none)\n")

    def test_add_redact_address_stores_ipv6_compressed_lower_case(self):
        self.assertIn("Added 2001:4860:4860::8888 to the redact list.",
                      self.ok("add", "redact", "2001:4860:4860:0:0:0:0:8888"))
        self.ok("add", "redact", "8.8.4.4")
        self.assertEqual(self.lists(), {"ip_allow": [], "ip_redact": ["2001:4860:4860::8888", "8.8.4.4"]})

    def test_add_range_works_out_the_cidr_and_says_which_rule(self):
        cases = [("allow", "192.168.39.135", "192.168.0.0/16", "the private block"),
                 ("allow", "10.1.2.3", "10.0.0.0/8", "the private block"),
                 ("allow", "172.16.5.5", "172.16.0.0/12", "the private block"),
                 ("allow", "fd12:3456::1", "fc00::/7", "the unique-local block"),
                 ("redact", "8.8.4.4", "8.8.4.0/24", "the surrounding /24"),
                 ("redact", "2A01:4F8:C0C:1::1", "2a01:4f8:c0c:1::/64", "the surrounding /64")]
        for which, address, entry, rule in cases:
            out = self.ok("add", which, "range", address)
            self.assertIn(f"Added {entry} to the {which} list: {rule} that holds", out)
        self.assertEqual(self.lists(), {
            "ip_allow": ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"],
            "ip_redact": ["2a01:4f8:c0c:1::/64", "8.8.4.0/24"]})
        self.check_format()

    def test_a_duplicate_is_a_no_op_that_says_so_and_a_covering_range_is_allowed(self):
        self.ok("add", "allow", "8.8.4.4")
        before = self.settings.read_bytes()
        self.assertEqual(self.ok("add", "allow", "8.8.4.4"), "8.8.4.4 is already on the allow list. Nothing written.\n")
        self.assertEqual(self.settings.read_bytes(), before)
        self.ok("add", "allow", "range", "8.8.4.4")
        self.assertEqual(self.lists()["ip_allow"], ["8.8.4.0/24", "8.8.4.4"])

    def test_remove_from_each_list(self):
        self.ok("add", "allow", "8.8.4.4")
        self.ok("add", "redact", "range", "192.168.39.135")
        self.assertIn("Removed 8.8.4.4 from the allow list.", self.ok("remove", "allow", "8.8.4.4"))
        self.assertIn("Removed 192.168.0.0/16 from the redact list.", self.ok("remove", "redact", "192.168.0.0/16"))
        self.assertEqual(self.lists(), {"ip_allow": [], "ip_redact": []})

    def test_refusals_name_the_problem_and_leave_the_file_unchanged(self):
        for value in ("8.8.4", "example.com", "8.8.4.0/24", "999.1.1.1"):
            done = self.ip("add", "allow", value)
            self.assertEqual(done.returncode, 2, value)
            self.assertIn(f"Refused: {value} is not an IP address.", done.stderr)
        self.assertFalse(self.settings.exists())
        self.ok("add", "redact", "8.8.4.4")
        missing = self.ip("remove", "allow", "8.8.4.4")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("Refused: 8.8.4.4 is not on the allow list.", missing.stderr)
        for word in (["add"], ["add", "deny", "8.8.4.4"], ["remove", "allow"], ["list", "extra"]):
            self.assertEqual(self.ip(*word).returncode, 2, word)
        for corrupt, problem in (("{bad\n", "is not valid JSON"),
                                 ('{"ip_allow": [], "ip_block": []}\n', "has an unknown key ip_block"),
                                 ('{"ip_allow": ["8.8.4"]}\n', "which is not an address or a range"),
                                 ('{"ip_allow": ["8.8.4.4/24"]}\n', "which is not an address or a range")):
            self.settings.write_text(corrupt, encoding="utf-8")
            for words in (["list"], ["add", "allow", "1.1.1.1"], ["remove", "allow", "8.8.4.4"]):
                done = self.ip(*words)
                self.assertEqual(done.returncode, 2, (corrupt, words))
                self.assertIn(f"Refused: {SETTINGS} ", done.stderr)
                self.assertIn(problem, done.stderr)
                self.assertEqual(self.settings.read_text(encoding="utf-8"), corrupt)

    def test_the_guarded_write_allows_the_settings_file_and_nothing_beside_it(self):
        guarded_write(self.root, SETTINGS, b'{\n  "ip_allow": [],\n  "ip_redact": []\n}\n')
        self.assertTrue(self.settings.is_file())
        for rel in (f"{PROJECT_DIR}/settings.json", "crav1-kit-settings.json", f"{PROJECT_DIR}/other/x.json"):
            with self.assertRaises(PathGuardError, msg=rel):
                guarded_write(self.root, rel, b"{}\n")
            self.assertFalse((self.root / rel).exists())
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, SETTINGS, b'{"ip_allow": ["not an address"]}\n')

    def check_format(self):
        text = self.settings.read_bytes().decode("utf-8")
        self.assertTrue(text.endswith("}\n") and not text.endswith("\n\n") and "\r" not in text)
        data = json.loads(text)
        self.assertEqual(list(data), sorted(data))
        for key, items in data.items():
            self.assertEqual(items, sorted(items), key)
            for item in items:
                self.assertIn(f'\n    "{item}"', text)


if __name__ == "__main__":
    unittest.main()
