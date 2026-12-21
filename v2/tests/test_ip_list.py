"""The project's IP allow list and redact list (2.0.0-alpha.17): `ip-list`, the starter's address items, and
add-to-sot's address check. Every fixture is built in the test; the samples are neutral addresses."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.errors import EngineError, PathGuardError
from crav1_2.paths import PROJECT_DIR, SETTINGS, guarded_write, note_rel
from crav1_2.redact import IpLists, check_addresses, range_for, redact_addresses, verdict
from crav1_2.settings import load_ip_lists
from test_add_show import body_of, run

from support import snapshot, temp_dir

PERSONAL = "[redacted: personal data]"
NET = ("# Network\n"
       "The edge host is 8.8.4.4 today.\n"
       "Docs use 203.0.113.7, loopback 127.0.0.1 and 2001:db8::7.\n"
       "The office LAN is 192.168.39.135 and the pool 100.64.1.2.\n")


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
        # The one settings file is settings.json since 2.0.0-alpha.26; the old name is no longer a write path.
        self.assertEqual(SETTINGS, f"{PROJECT_DIR}/settings.json")
        for rel in (f"{PROJECT_DIR}/crav1-kit-settings.json", "crav1-kit-settings.json", "settings.json",
                    f"{PROJECT_DIR}/other/x.json"):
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


class Rule(unittest.TestCase):
    def test_the_classification_order(self):
        lists = IpLists(allow=(range_net("8.8.4.0/24"),), redact=(range_net("9.9.9.9/32"), range_net("8.8.4.4/32")))
        import ipaddress

        def of(text):
            return verdict(ipaddress.ip_address(text), lists)

        for text in ("127.0.0.1", "169.254.1.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "192.0.2.1",
                     "198.51.100.7", "203.0.113.7", "2001:db8::7", "::1", "fe80::1", "8.8.4.4"):
            self.assertEqual(of(text), "never", text)  # 8.8.4.4 is in the allowed range: allow comes first
        self.assertEqual(of("9.9.9.9"), "redact")
        for text in ("10.1.2.3", "172.16.5.5", "192.168.39.135", "100.64.1.2", "fd12:3456::1"):
            self.assertEqual(of(text), "private", text)
        self.assertEqual(of("1.1.1.1"), "public")

    def test_a_redacted_token_takes_its_prefix_length_and_a_network_base_follows_its_address(self):
        lists = IpLists(redact=(range_net("8.8.4.0/32"),))
        self.assertEqual(redact_addresses("Range 8.8.4.0/24 here.", lists), (f"Range {PERSONAL} here.", 1))
        self.assertEqual([item["token"] for item in check_addresses("See 1.1.1.0/24.", IpLists())], ["1.1.1.0/24"])
        # A full stop ends the sentence, not the address; a version number is not an address.
        self.assertEqual([item["token"] for item in check_addresses("Host 1.1.1.1. And 2a01:4f8::1.", IpLists())],
                         ["1.1.1.1", "2a01:4f8::1"])
        self.assertEqual(check_addresses("Release 1.1.1.1.2 and 10.1.1.1.5 shipped.", IpLists()), [])
        self.assertEqual(range_for("192.168.39.135"), ("192.168.0.0/16", "the private block"))


def range_net(text):
    import ipaddress

    return ipaddress.ip_network(text)


STORE = [{"path": "docs/net.md", "verdict": "store", "reason": "the network page"}]


class StarterAddresses(Repo):
    FILES = {"docs/net.md": NET}

    def payload(self, answers: dict | None = None, quote: str = "The edge host is 8.8.4.4 today.") -> dict:
        # Tracked files are cited unless judged (2.0.0-alpha.18): the network page is stored.
        data = {"paths": ["docs"], "date": "2026-12-11", "verdicts": STORE, "notes": [
            {"slug": "network", "title": "Network", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "network page", "quote": quote}]}]}
        if answers:
            data["answers"] = answers
        return data

    def apply(self, *words: str, payload: dict):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def stored(self) -> str:
        return (self.root / note_rel("2026-12-11-network", "net.md")).read_text(encoding="utf-8")

    def test_a_public_address_is_kept_and_shown_with_the_four_answers_and_the_preview_writes_no_settings(self):
        preview = body_of(self.apply(payload=self.payload()))
        self.assertIn("Check these addresses (kept unless you answer;", preview["text"])
        self.assertIn("A1. 8.8.4.4 at docs/net.md L2, note network passage 1: keep once, allow address, "
                      "allow range 8.8.4.0/24, redact\n", preview["text"])
        # Documentation, loopback, private and shared addresses are never shown.
        for quiet in ("203.0.113.7", "127.0.0.1", "2001:db8::7", "192.168.39.135", "100.64.1.2"):
            self.assertNotIn(quiet, preview["text"])
        self.assertEqual([item["id"] for item in preview["plan"]["addresses"]], ["A1"])
        self.assertFalse(self.settings.exists())
        # A change previews again with answers; neither preview nor a stop writes the settings.
        again = body_of(self.apply(payload=self.payload({"A1": "allow address"})))
        self.assertIn("redact; answer: allow address", again["text"])
        self.assertFalse(self.settings.exists())
        done = body_of(self.apply("yes", payload=self.payload()))
        self.assertIn("8.8.4.4", self.stored())
        self.assertIn("Addresses checked: 1 kept, 0 redacted.", done["text"])
        self.assertFalse(self.settings.exists())  # no answer: kept once, nothing stored

    def test_allow_address_on_the_yes_adds_it_and_a_listed_address_is_not_shown_again(self):
        done = body_of(self.apply("yes", payload=self.payload({"A1": "allow address"})))
        self.assertIn("Added to the allow list: 8.8.4.4\n", done["text"])
        self.assertEqual(self.lists(), {"ip_allow": ["8.8.4.4"], "ip_redact": []})
        rerun = body_of(self.apply(payload=self.payload(quote="Again 8.8.4.4 here.")))
        self.assertNotIn("Check these addresses", rerun["text"])

    def test_allow_range_adds_the_computed_range_and_a_wrong_range_is_refused(self):
        wrong = self.apply(payload=self.payload({"A1": "allow range 8.8.0.0/16"}))
        self.assertEqual(wrong.returncode, 2)
        self.assertIn("Refused: answer A1 is keep once, allow address, allow range 8.8.4.0/24 or redact.", wrong.stderr)
        done = body_of(self.apply("yes", payload=self.payload({"A1": "allow range 8.8.4.0/24"})))
        self.assertIn("Added to the allow list: 8.8.4.0/24\n", done["text"])
        self.assertEqual(self.lists()["ip_allow"], ["8.8.4.0/24"])
        rerun = body_of(self.apply(payload=self.payload(quote="Neighbour 8.8.4.9 here.")))
        self.assertEqual(rerun["plan"]["addresses"], [])

    def test_keep_once_stores_nothing_and_the_address_shows_again_next_run(self):
        done = body_of(self.apply("yes", payload=self.payload({"A1": "keep once"})))
        self.assertNotIn("Added to the", done["text"])
        self.assertFalse(self.settings.exists())
        rerun = body_of(self.apply(payload=self.payload(quote="Again 8.8.4.4 here.")))
        # Asked again, in the new passage and in the copy the first yes stored (2.0.0-alpha.19).
        self.assertIn(f"A1. 8.8.4.4 at note network passage 1, {note_rel('2026-12-11-network', 'net.md')} L2:",
                      rerun["text"])

    def test_redact_removes_the_whole_token_with_its_prefix_and_adds_it_to_the_redact_list(self):
        (self.root / "docs/net.md").write_text(NET + "The resolver range is 8.8.4.0/24.\n", encoding="utf-8")
        git(self.root, "commit", "-qam", "range")
        preview = body_of(self.apply(payload=self.payload()))
        items = {item["address"]: item["id"] for item in preview["plan"]["addresses"]}
        self.assertEqual(sorted(items), ["8.8.4.0", "8.8.4.4"])
        done = body_of(self.apply("yes", payload=self.payload({items["8.8.4.0"]: "redact",
                                                                items["8.8.4.4"]: "redact"})))
        stored = self.stored()
        self.assertIn(f"The resolver range is {PERSONAL}.\n", stored)
        self.assertIn(f"The edge host is {PERSONAL} today.", stored)
        self.assertNotIn("/24", stored)
        self.assertIn("192.168.39.135", stored)  # private: kept
        self.assertEqual(self.lists(), {"ip_allow": [], "ip_redact": ["8.8.4.0", "8.8.4.4"]})
        self.assertIn("Added to the redact list: 8.8.4.0, 8.8.4.4", done["text"])
        self.assertIn("Addresses checked: 0 kept, 2 redacted.", done["text"])
        note = (self.root / note_rel("2026-12-11-network")).read_text(encoding="utf-8")
        self.assertNotIn("8.8.4.4", note)

    def test_a_redact_list_address_is_removed_without_a_question(self):
        self.ok("add", "redact", "range", "8.8.4.4")
        preview = body_of(self.apply(payload=self.payload()))
        self.assertEqual(preview["plan"]["addresses"], [])
        self.assertIn("Addresses on the redact list, removed: docs/net.md L2, note network passage 1", preview["text"])
        body_of(self.apply("yes", payload=self.payload()))
        self.assertIn(f"The edge host is {PERSONAL} today.", self.stored())

    def test_a_yes_that_fails_leaves_the_settings_unchanged(self):
        (self.root / "docs/net.md").write_text(NET + "Mail person@sample-company.org.\n", encoding="utf-8")
        git(self.root, "commit", "-qam", "mail")
        refused = self.apply("yes", payload=self.payload({"A1": "allow address"}))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("have no answer yet", refused.stderr)
        self.assertFalse(self.settings.exists())
        # A failure after the notes are written, at the result check: the lists are still not touched.
        from crav1_2.starter_apply import apply_word

        payload = self.payload({"A1": "allow address", "1": "keep"})
        with mock.patch("crav1_2.starter_write.result_problems", return_value="Refused: the result check failed."):
            with self.assertRaises(EngineError):
                apply_word(self.root, ["yes"], payload)
        self.assertFalse(self.settings.exists())


class CrossSkill(Repo):
    FILES = {"docs/net.md": NET}

    def note(self, quote: str, *words: str, **extra):
        payload = {"title": "Edge host", "date": "2026-12-11",
                   "extractor": {"passages": [{"kind": "document", "who": "ops page", "quote": quote}]}, **extra}
        return run(self.root, "add-to-sot", "from-document", *words, stdin=json.dumps(payload))

    def starter(self, *words: str, answers: dict | None = None):
        payload = {"paths": ["docs"], "date": "2026-12-11", "verdicts": STORE, "notes": [
            {"slug": "network", "title": "Network", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "network page", "quote": "The edge host is 8.8.4.4 today."}]}]}
        if answers:
            payload["answers"] = answers
        return body_of(run(self.root, "starter", "apply", *words, stdin=json.dumps(payload)))

    def test_add_to_sot_offers_the_four_answers_and_writes_nothing_before_an_answer(self):
        before = snapshot(self.root)
        card = body_of(self.note("The edge host is 8.8.4.4; docs use 203.0.113.7."))
        self.assertIs(card["wrote"], False)
        self.assertIn("A1. 8.8.4.4 at passage 1: keep once, allow address, allow range 8.8.4.0/24, redact",
                      card["card_text"])
        self.assertNotIn("203.0.113.7", card["card_text"])
        self.assertEqual(snapshot(self.root), before)

    def test_an_address_allowed_through_add_to_sot_is_not_shown_by_the_next_starter_run(self):
        done = body_of(self.note("The edge host is 8.8.4.4.", ip_answers={"A1": "allow address"}))
        self.assertIs(done["wrote"], True)
        self.assertIn("Added to the allow list: 8.8.4.4", done["ending"])
        self.assertEqual(self.lists()["ip_allow"], ["8.8.4.4"])
        self.assertEqual(self.starter()["plan"]["addresses"], [])

    def test_an_address_redacted_through_the_starter_is_redacted_by_add_to_sot(self):
        self.starter("yes", answers={"A1": "redact"})
        self.assertEqual(self.lists()["ip_redact"], ["8.8.4.4"])
        done = body_of(self.note("The edge host is 8.8.4.4/32 and the LAN 192.168.39.135.", "verbose"))
        self.assertIs(done["wrote"], True)
        quote = done["events"][0]["data"]["passage_list"][0]["quote"]
        self.assertEqual(quote, f"The edge host is {PERSONAL} and the LAN 192.168.39.135.")
        self.assertIn("Addresses redacted: 1.", done["ending"])

    def test_a_headless_add_to_sot_run_keeps_the_address_and_says_so(self):
        done = body_of(self.note("The edge host is 8.8.4.4.", "headless", "verbose"))
        self.assertIs(done["wrote"], True)
        self.assertEqual(done["events"][0]["data"]["passage_list"][0]["quote"], "The edge host is 8.8.4.4.")
        self.assertIn("Kept with no answer (headless run): 8.8.4.4.", done["ending"])
        self.assertFalse(self.settings.exists())

    def test_an_add_answer_writes_the_settings_only_when_the_note_is_written(self):
        dry = body_of(self.note("The edge host is 8.8.4.4.", "dry-run", ip_answers={"A1": "allow address"}))
        self.assertIs(dry["wrote"], False)
        self.assertFalse(self.settings.exists())
        unknown = self.note("The edge host is 8.8.4.4.", ip_answers={"A2": "keep once"})
        self.assertEqual(unknown.returncode, 2)
        self.assertIn("Refused: ip_answers has no address item A2.", unknown.stderr)
        self.assertFalse(self.settings.exists())

    def test_load_ip_lists_reads_the_same_file_both_skills_use(self):
        self.ok("add", "allow", "range", "8.8.4.4")
        self.assertEqual([str(net) for net in load_ip_lists(self.root).allow], ["8.8.4.0/24"])


if __name__ == "__main__":
    unittest.main()
