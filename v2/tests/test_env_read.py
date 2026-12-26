"""``env read`` (2.0.0-alpha.30, read-environment): names only, the guard on every name, marks after one yes.

Host calls replay the hand-written fixtures through ``host_replay.replay_many``, so the real path runs: argument
lists, the read-only guard, the timeouts. Both setups: the kit inside the source repo, and beside it.
"""

from __future__ import annotations

import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import env, generated, host_read
from crav1_2.errors import EngineError
from host_replay import replay_many
from ship_support import ShipCase

# The listing's az account show comes first, then (2.0.0-alpha.47) the Azure login read for the Azure marks.
GITHUB = [("github-environments", "sample"), ("azure-account-show", "signed-in"), ("azure-group-list", "sample"),
          ("github-viewer", "person-a"), ("azure-account-user", "person-a")]
AZURE = [("azure-devops-environments", "sample"), ("azure-account-show", "signed-in"),
         ("azure-group-list", "sample"), ("azure-account-user", "person-b")]
# The listing reads env read may start: names only, never a data read.
LISTINGS = (("az", "account", "show"), ("az", "group", "list"), ("az", "devops", "invoke"), ("gh", "api", "graphql"))


class ReadInside(ShipCase):
    beside = False

    def read(self, pairs, *words):
        with replay_many(pairs) as fake:
            out = env.env_word(self.project, ["read", *self.where, *words])
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
            self.assertIsNotNone(kwargs.get("timeout"))
        return out, fake.hosts

    def test_replayed_read_writes_marks(self):
        before = self.log_bytes()
        out, hosts = self.read(GITHUB)
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        self.assertIn("Wrote nothing.", out["text"])
        self.assertTrue(all(tuple(call[:3]) in LISTINGS for call in hosts), hosts)
        out, _ = self.read(GITHUB, "yes")
        self.assertTrue(out["wrote"])
        marks = {(mark["host"], mark["kind"], mark["env"]): mark for mark in self.of("env.marked")}
        self.assertEqual(sorted(marks), [
            ("azure", "resource-group", "product-api"), ("azure", "resource-group", "sample-app-dev"),
            ("azure", "resource-group", "sample-app-test"), ("azure", "subscription", "sample-subscription"),
            ("github", "environment", "production"), ("github", "environment", "staging")])
        self.assertTrue(marks[("github", "environment", "production")]["production"])
        self.assertFalse(marks[("azure", "resource-group", "product-api")]["production"])
        self.assertEqual(marks[("azure", "resource-group", "product-api")]["source"], "az group list")
        self.assertEqual(marks[("github", "environment", "staging")]["login"], "person-a")
        self.assertEqual(marks[("azure", "subscription", "sample-subscription")]["login"], "person-a@example.com")
        self.assertTrue(all(event.get("for") for event in self.events() if event["type"] == "env.marked"))
        page = (self.project / generated.ENV_VIEW).read_text(encoding="utf-8")
        self.assertRegex(page, r"\| production \| - \| - \| - \| yes \| \d{4}-")
        self.assertRegex(page, r"\| product-api \| - \| - \| - \| no \| \d{4}-")
        self.assertIn("map-cicd", out["ending"])
        # A rerun with nothing new appends nothing.
        before = self.log_bytes()
        out, _ = self.read(GITHUB, "yes")
        self.assertEqual(out["appended"], [])
        self.assertEqual(self.log_bytes(), before)
        # Azure DevOps environments when the repo is there.
        out, _ = self.read(AZURE, "yes")
        devops = [mark for mark in self.of("env.marked") if mark["host"] == "azure-devops"]
        self.assertEqual([(mark["env"], mark["production"]) for mark in devops],
                         [("sample-test", False), ("sample-prod", True)])

    def test_azure_env_marked_carries_login(self):
        # 2.0.0-alpha.47 (rollup 3.6): an Azure or Azure DevOps mark names the signed-in Azure login, read once.
        out, hosts = self.read(AZURE, "yes")
        self.assertTrue(out["wrote"])
        marks = [event for event in self.events() if event["type"] == "env.marked"]
        self.assertTrue(marks)
        self.assertEqual({event["data"]["host"] for event in marks}, {"azure", "azure-devops"})
        self.assertEqual({event["data"]["login"] for event in marks}, {"person-b@example.com"})
        self.assertTrue(all(event["for"] for event in marks))
        self.assertEqual(len([call for call in hosts if "user.name" in call]), 1)

    def test_azure_login_not_read_keeps_the_mark_without_one(self):
        # Signed out of Azure for the login read: the marks are kept, with no login and no made-up name.
        self.read([*AZURE[:3], ("azure-account-user", "not-signed-in")], "yes")
        marks = [event["data"] for event in self.events() if event["type"] == "env.marked"]
        self.assertTrue(marks)
        self.assertFalse([data for data in marks if "login" in data])

    def test_resource_group_named_prod_stops_before_data_read(self):
        pairs = [("github-environments", "sample"), ("azure-account-show", "signed-in"), ("azure-group-list", "prod"),
                 ("github-viewer", "person-a")]
        out, hosts = self.read(pairs, "yes")
        self.assertIn("prod", out["stopped"])
        self.assertIn("Stopped before any data read: prod, production are production", out["text"])
        # Only the listing reads ran, each asking for names alone; nothing read a resource, a setting or a row.
        self.assertTrue(all(tuple(call[:3]) in LISTINGS for call in hosts), hosts)
        for call in hosts:
            if call[0] == "az" and call[1] != "devops":
                self.assertIn("--query", call)
        mark = next(data for data in self.of("env.marked") if data["env"] == "prod")
        self.assertEqual((mark["kind"], mark["production"]), ("resource-group", True))
        with self.assertRaises(env.ProductionStop):
            env.guarded_read("prod", lambda: self.fail("a data read ran past a production name"))

    def test_naming_production_stops_and_lists_nothing(self):
        # C125: naming production, prod or live stops the read before it starts, even beside a non-prod word.
        before = self.log_bytes()
        for words in (("prod",), ("test", "live"), ("dev", "production", "yes")):
            with self.subTest(words=words):
                out, hosts = self.read(GITHUB, *words)
                self.assertEqual(hosts, [])
                self.assertEqual(out["marks"], [])
                self.assertFalse(out["wrote"])
                self.assertIn("Stopped: you named production", out["text"])
                self.assertIn("lists no resource", out["text"])
        self.assertEqual(self.log_bytes(), before)
        # A non-prod word keeps only the resources that say it; an unknown word is refused.
        out, _ = self.read([("azure-account-show", "signed-in"), ("azure-group-list", "classes")], "test")
        self.assertEqual([mark["env"] for mark in out["marks"]], ["sample-app-test"])
        with self.assertRaises(EngineError):
            self.read(GITHUB, "nightly")

    def test_one_shape_card_for_three_classes(self):
        # C125: one yes or no card for pre-prod, shared and prod-only together; a class with none says so.
        out, hosts = self.read([("azure-account-show", "signed-in"), ("azure-group-list", "classes")])
        classes = {mark["env"]: mark["class"] for mark in out["marks"]}
        self.assertEqual(classes, {"sample-subscription": "unmarked", "sample-app-test": "taken",
                                   "sample-app-pre-prod": "pre-prod", "sample-app-prod": "prod-only",
                                   "sample-api-dev": "taken"})
        self.assertEqual(out["text"].count("Card: Read these for shape and connections only?"), 1)
        self.assertIn("Pre-prod: sample-app-pre-prod. Shared with prod: none. Prod-only: sample-app-prod.",
                      out["text"])
        self.assertEqual(sorted(out["pending"]), ["sample-app-pre-prod", "sample-app-prod"])
        self.assertEqual(out["shaped"], [])
        self.assertTrue(all(tuple(call[:3]) in LISTINGS for call in hosts), hosts)
        # The pre-prod name is not production now (owner decision 2026-12-26); prod-only is.
        marks = {mark["env"]: mark for mark in out["marks"]}
        self.assertFalse(marks["sample-app-pre-prod"]["production"])
        self.assertTrue(marks["sample-app-prod"]["production"])
        self.assertEqual(out["stopped"], ["sample-app-prod"])

    def test_no_lists_them_not_read_and_prod_only_stays_skipped(self):
        out, _ = self.read([("azure-account-show", "signed-in"), ("azure-group-list", "classes"),
                            ("azure-account-user", "person-a")], "skip-shape", "yes")
        self.assertEqual(sorted(out["declined"]), ["sample-app-pre-prod", "sample-app-prod"])
        self.assertEqual(out["skipped"], ["sample-app-prod"])
        self.assertEqual(out["shaped"], [])
        self.assertIn("Not read, as you said no to the shape read: sample-app-pre-prod, sample-app-prod.",
                      out["text"])
        self.assertIn("Skipped: sample-app-prod (name says prod), prod only.", out["text"])
        self.assertNotIn("Card:", out["text"])
        marks = {data["env"]: data for data in self.of("env.marked")}
        self.assertEqual(marks["sample-app-prod"]["class"], "prod-only")

    def test_prod_only_line_after_the_yes(self):
        out, _ = self.read([("azure-account-show", "signed-in"), ("azure-group-list", "classes")], "read-shape")
        self.assertEqual(sorted(row["env"] for row in out["shaped"]), ["sample-app-pre-prod", "sample-app-prod"])
        self.assertTrue(all(row["shape_only"] for row in out["shaped"]))
        self.assertIn("- sample-app-prod (Azure resource group): Seen in Azure prod. prod only (name says prod). "
                      "Shape and connections only.", out["text"])
        self.assertIn("Seen in Azure pre-prod (name says pre-prod). Shape and connections only.", out["text"])
        self.assertIn("Stopped before any data read: sample-app-prod is production", out["text"])

    def test_shared_line_shows_both_sources(self):
        # A 1.x marks line said prod for a resource whose own name says dev: shared with prod, both sources shown.
        from crav1_2 import ship_git as sg  # noqa: PLC0415
        from crav1_2.repo import append_events  # noqa: PLC0415

        append_events(self.project, [sg.event("env.marked", {"env": "sample-api-dev", "host": "azure",
                                                             "kind": "resource-group", "production": True,
                                                             "source": "1.x marks.md line 3"})])
        out, _ = self.read([("azure-account-show", "signed-in"), ("azure-group-list", "classes"),
                            ("azure-account-user", "person-a")], "read-shape", "yes")
        line = next(line for line in out["text"].splitlines() if line.startswith("- sample-api-dev"))
        self.assertIn("shared with prod (name says dev; 1.x marks.md line 3 says prod)", line)
        self.assertIn("Seen in Azure dev. Shape and connections only.", line)
        self.assertIn("sample-api-dev", out["stopped"])  # shared trips the production guard
        mark = next(data for data in self.of("env.marked") if data["env"] == "sample-api-dev"
                    and data.get("class"))
        self.assertEqual((mark["class"], mark["production"]), ("shared", True))
        self.assertEqual(mark["sources"], "name says dev; 1.x marks.md line 3 says prod")
        # The next read keeps the other source, so the resource stays shared.
        again, _ = self.read([("azure-account-show", "signed-in"), ("azure-group-list", "classes")])
        self.assertEqual(next(m["class"] for m in again["marks"] if m["env"] == "sample-api-dev"), "shared")

    def test_signed_out_says_so_and_writes_nothing(self):
        before = self.log_bytes()
        pairs = [("github-environments", "not-signed-in"), ("azure-account-show-signed-out", "not-signed-in")]
        for words in ((), ("yes",)):
            out, hosts = self.read(pairs, *words)
            self.assertFalse(out["wrote"])
            self.assertEqual(out["appended"], [])
            self.assertIn("az is not signed in", out["text"])
            self.assertIn("gh is not signed in", out["text"])
            self.assertIn("Wrote nothing.", out["text"])
            self.assertIn("`az login` and `gh auth login`", out["ending"])
            # The same CLI is asked once: no group list after the account read said az is signed out.
            self.assertFalse(any(call[:3] == ["az", "group", "list"] for call in hosts))
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.of("env.marked"), [])

    def test_host_reads_off_start_nothing(self):
        before = self.log_bytes()
        with replay_many(GITHUB) as fake, mock.patch.dict("os.environ", {"CRAV1_NO_HOST_LOOKUP": "1"}):
            out = env.env_word(self.project, ["read", *self.where, "yes"])
        self.assertEqual(fake.hosts, [])
        self.assertFalse(out["wrote"])
        self.assertIn("host reads are off here", out["text"])
        self.assertEqual(self.log_bytes(), before)


class ReadBeside(ReadInside):
    beside = True


class AllowList(unittest.TestCase):
    def test_secret_reads_refused_by_allow_list(self):
        refused = (
            ["az", "keyvault", "secret", "list", "--vault-name", "sample-vault"],
            ["az", "webapp", "config", "appsettings", "list", "--name", "sample-app"],
            ["az", "storage", "account", "keys", "list", "--account-name", "sample"],
            ["az", "group", "delete", "--name", "sample-app-test"],
            ["az", "group", "create", "--name", "sample-app-test"],
            ["az", "account", "get-access-token"],
            ["az", "group", "list", "keyvault"],
            ["az", "devops", "invoke", "--area", "distributedtask", "--resource", "variablegroups",
             "--http-method", "GET"],
            ["az", "devops", "invoke", "--area", "distributedtask", "--resource", "environments",
             "--http-method", "POST"],
            ["gh", "api", "graphql", "-f", "query=mutation { deleteEnvironment }"],
            ["gh", "secret", "list"],
        )
        with mock.patch.object(host_read.subprocess, "run") as run:
            for cmd in refused:
                with self.subTest(cmd=" ".join(cmd[:4])):
                    with self.assertRaises(EngineError) as caught:
                        host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
                    self.assertTrue(caught.exception.message.startswith("Refused:"))
            run.assert_not_called()
            for read in env.reads({"host": "azure", "org": "sample-org", "project": "sample-project"}) + \
                    env.reads({"host": "github", "owner": "sample-org", "repo": "sample-repo"}):
                host_read.run_read_only(read["cmd"], cwd=support.V2, timeout=5)
        self.assertEqual(run.call_count, 6)
        for call in run.call_args_list:
            self.assertFalse(call.kwargs["shell"])


if __name__ == "__main__":
    unittest.main()
