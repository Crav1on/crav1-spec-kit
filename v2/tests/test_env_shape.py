"""Pre-prod, shared and prod-only resources (C125): one yes or no card, then shape and connections only.

Host calls replay the hand-written fixtures through ``host_replay.replay_many``, so the real ``env read`` path runs:
the listing, the guard on every name, the card, the shape read through ``host_read.run_read_only`` (argument lists,
the read-only allow list, the timeouts). A marks line moved from 1.x is the second source that makes a resource
shared with prod. Both setups: the kit inside the source repo, and beside it. Every name is made up.
"""

from __future__ import annotations

import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import env, host_read
from crav1_2 import ship_git as sg
from crav1_2.errors import EngineError
from crav1_2.repo import append_events
from host_replay import replay_many
from ship_support import ShipCase
from test_env_read import LISTINGS, READ_ENVIRONMENT

LIST = [("azure-devops-environments", "sample"), ("azure-account-show", "signed-in"), ("azure-group-list", "shape")]
SHAPE = [("azure-resource-list", "shared"), ("azure-resource-list", "preprod"), ("azure-resource-list", "prod"),
         ("azure-resource-show", "sql"), ("azure-resource-show", "site"), ("azure-resource-show", "vault"),
         ("azure-resource-show", "logic"), ("azure-appsettings-names", "sample"),
         ("azure-keyvault-secret-names", "sample")]
LOGIN = [("azure-account-user", "person-b")]
# The reads the shape yes adds, each with a --query projection; nothing else may start.
SHAPE_READS = (("az", "resource", "list"), ("az", "resource", "show"), ("az", "keyvault", "secret"),
               ("az", "webapp", "config"))
SHARED = "1.x marks.md line 3"
READ_SHAPE = "Read for shape and connections only, after your yes"
HELD = {"sample-prod": "prod-only", "sample-app-dev": "shared", "sample-preprod": "pre-prod",
        "sample-app-prod": "prod-only"}


class ShapeInside(ShipCase):
    beside = False

    def setUp(self):
        super().setUp()
        # A marks line the move from 1.x brought over says the dev-named group is prod: the second source.
        append_events(self.project, [sg.event("env.marked", {"env": "sample-app-dev", "host": "azure",
                                                             "kind": "resource-group", "production": True,
                                                             "source": SHARED})])

    def read(self, pairs, *words):
        with replay_many(pairs) as fake:
            out = env.env_word(self.project, ["read", *self.where, *words])
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
            self.assertIsNotNone(kwargs.get("timeout"))
        return out, fake.hosts

    def line(self, out, start, after=None):
        """The first text line that starts so; with ``after``, the first one below the line that starts with it."""
        lines = out["text"].splitlines()
        if after:
            lines = lines[next(at for at, line in enumerate(lines) if line.startswith(after)) + 1:]
        return next(line for line in lines if line.startswith(start))

    def test_one_card_for_pre_prod_shared_and_prod_only_together(self):
        before = self.log_bytes()
        out, hosts = self.read(LIST + SHAPE)
        # Nothing past the names is read before the answer.
        self.assertTrue(all(tuple(call[:3]) in LISTINGS for call in hosts), hosts)
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual({row["env"]: row["class"] for row in out["shape_only"]}, HELD)
        card = out["card"]
        self.assertEqual(card["question"], env.SHAPE_QUESTION)
        self.assertEqual([option["word"] for option in card["options"]], ["shape", "no-shape"])
        self.assertTrue(card["options"][0]["impact"].startswith("Yes. Read these for shape and connections only."))
        self.assertTrue(card["options"][1]["impact"].startswith("No. List them as not read"))
        self.assertIn(env.SHAPE_QUESTION, out["text"])
        self.assertIn("- pre-prod: sample-preprod (Azure resource group): pre-prod (the name says preprod", out["text"])
        self.assertIn("- shared with prod: sample-app-dev (Azure resource group): shared with prod (the name says dev",
                      out["text"])
        prod_only = self.line(out, "- prod only: ")
        self.assertIn("sample-prod (Azure DevOps environment", prod_only)
        self.assertIn("sample-app-prod (Azure resource group", prod_only)
        self.assertIn("shape card", out["ending"])
        # A class with none says none; with no pre-prod, shared or prod-only resource there is no card.
        out, _ = self.read([LIST[0], LIST[1], ("azure-group-list", "sample")])
        self.assertIn("- pre-prod: none.", out["text"])
        self.assertIn("- shared with prod: sample-app-dev", out["text"])
        out, _ = self.read([("azure-account-show", "signed-in"), ("azure-group-list", "plain")])
        self.assertIsNone(out["card"])
        self.assertNotIn(env.SHAPE_QUESTION, out["text"])

    def test_no_lists_them_not_read_and_prod_only_stays_skipped(self):
        for words in (("no-shape",), ("no-shape", "yes")):
            with self.subTest(words=words):
                out, hosts = self.read(LIST + SHAPE + LOGIN, *words)
                self.assertTrue(all(tuple(call[:3]) in LISTINGS for call in hosts), hosts)
                self.assertFalse(any(tuple(call[:3]) in SHAPE_READS for call in hosts), hosts)
                self.assertIsNone(out["card"])
                self.assertEqual(out["shapes"], [])
                self.assertEqual({row["env"]: row["class"] for row in out["not_read"]}, HELD)
                self.assertEqual([row["env"] for row in out["skipped"]], ["sample-app-prod", "sample-prod"])
                not_read = self.line(out, "Not read (you said no to the shape read): ")
                for name in HELD:
                    self.assertIn(name, not_read)
                skipped = self.line(out, "Skipped (prod only, not read for shape): ")
                self.assertIn("sample-prod (Azure DevOps environment)", skipped)
                self.assertIn("sample-app-prod (Azure resource group)", skipped)
                self.assertNotIn("sample-preprod", skipped)
                self.assertNotIn("Seen in", out["text"])
        self.assertTrue(self.of("env.marked"))

    def test_yes_reads_shape_and_connections_only(self):
        before = self.log_bytes()
        detailed = []
        real_detail = env.env_detail

        def detail(mark):
            detailed.append(mark["env"])
            return real_detail(mark)

        with mock.patch.object(env, "env_detail", detail):
            out, hosts = self.read(LIST + SHAPE, "shape")
        # No full read ran for a pre-prod, shared or prod-only resource: only the shape read did.
        self.assertFalse(set(HELD) & set(detailed))
        self.assertIn("sample-app-dev", out["stopped"])
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        for call in hosts:
            self.assertTrue(tuple(call[:3]) in LISTINGS + SHAPE_READS, call)
            if tuple(call[:3]) in SHAPE_READS:
                self.assertIn("--query", call)
            if tuple(call[:3]) in SHAPE_READS[2:]:
                self.assertEqual(call[call.index("--query") + 1], "[].name")
        # Only the resource groups had their resources listed; the Azure DevOps environment shows name and kind.
        groups = [call[call.index("--resource-group") + 1] for call in hosts if tuple(call[:3]) == SHAPE_READS[0]]
        self.assertEqual(groups, ["sample-app-dev", "sample-preprod", "sample-app-prod"])
        shapes = {shape["env"]: shape for shape in out["shapes"]}
        self.assertEqual(set(shapes), set(HELD))
        self.assertEqual(shapes["sample-prod"]["resources"], [])
        func = shapes["sample-preprod"]["resources"][0]
        self.assertEqual((func["name"], func["type"]), ("sample-func", "Microsoft.Web/sites"))
        self.assertTrue(func["id"].endswith("/Microsoft.Web/sites/sample-func"))
        self.assertEqual(func["setting_keys"], ["defaultHostName", "serverFarmId", "httpsOnly",
                                                "FUNCTIONS_WORKER_RUNTIME", "SAMPLE_QUEUE_NAME"])
        self.assertEqual(func["hostnames"], ["sample-func.azurewebsites.net"])
        self.assertEqual([link.rsplit("/", 1)[-1] for link in func["links"]], ["sample-plan"])
        vault, flow = shapes["sample-app-prod"]["resources"]
        self.assertEqual(vault["secret_names"], ["sample-sql-login", "sample-queue-key-name"])
        self.assertEqual(flow["timers"], ["every-night"])
        self.assertEqual(flow["routes"], ["nightly-route"])
        self.assertEqual([link.rsplit("/", 1)[-1] for link in flow["links"]], ["sample-queue"])
        sql = shapes["sample-app-dev"]["resources"][0]
        self.assertEqual(sql["hostnames"], ["sample-sql.database.windows.net"])
        # A value that is neither a resource id nor a hostname is never shown.
        self.assertNotIn("key=value", out["text"])
        self.assertIn("setting keys defaultHostName, serverFarmId, httpsOnly, FUNCTIONS_WORKER_RUNTIME, "
                      "SAMPLE_QUEUE_NAME; hostnames sample-func.azurewebsites.net;", out["text"])
        self.assertIn("timers every-night; secret names none.", out["text"])
        self.assertIn("secret names sample-sql-login, sample-queue-key-name.", out["text"])
        self.assertIn("Skipped: nothing; every prod-only resource was read for shape.", out["text"])

    def test_full_read_and_shape_read_doors(self):
        out, _ = self.read(LIST + SHAPE)
        marks = {row["env"]: row for row in out["shape_only"]}
        # A full read never passes the guard for these classes; shared and prod-only are production.
        for name, stop in (("sample-app-dev", env.ProductionStop), ("sample-app-prod", env.ProductionStop),
                           ("sample-preprod", env.ShapeOnly)):
            with self.subTest(name=name), self.assertRaises(stop):
                env.guarded_read(name, lambda name=name: env._full_read(marks[name]))  # noqa: SLF001
        # The shape read runs only after the one yes, and only for these classes.
        with replay_many(SHAPE) as fake:
            for answer in (None, "no-shape", "yes"):
                with self.subTest(answer=answer), self.assertRaises(EngineError):
                    env.shape_read(self.project, marks["sample-preprod"], answer)
            with self.assertRaises(EngineError):
                env.shape_read(self.project, {**marks["sample-preprod"], "class": None}, "shape")
        self.assertEqual(fake.hosts, [])

    def test_shared_line_is_labelled_and_shows_both_sources(self):
        out, _ = self.read(LIST + SHAPE + LOGIN, "shape", "yes")
        line = self.line(out, "- sample-app-dev (Azure resource group): shared with prod", after=READ_SHAPE)
        self.assertIn("shared with prod (the name says dev (az group list); 1.x marks.md line 3 says prod)", line)
        self.assertIn("Shape and connections only.", line)
        self.assertNotIn("prod only", line)
        # A shared resource trips the production guard: its mark is production.
        mark = next(data for data in self.of("env.marked")
                    if data["env"] == "sample-app-dev" and data["source"] == "az group list")
        self.assertTrue(mark["production"])
        # The card and the not-read list carry the same label and both sources.
        out, _ = self.read(LIST + SHAPE, "no-shape")
        self.assertIn("sample-app-dev (Azure resource group): shared with prod (the name says dev (az group list); "
                      "1.x marks.md line 3 says prod)", self.line(out, "Not read (you said no"))

    def test_stopped_wording_matches_what_was_read(self):
        trips = ["sample-app-dev", "sample-prod", "sample-app-prod"]  # shared and prod-only trip the guard
        # After shape: every one of them has its shape printed, so none is said to have had only its name read.
        out, _ = self.read(LIST + SHAPE, "shape")
        text = out["text"]
        self.assertEqual(sorted(out["stopped"]), sorted(trips))
        self.assertNotIn("only the name was read", text)
        self.assertNotIn("only its name was read", text)
        self.assertNotIn("Stopped before any data read", text)
        line = self.line(out, "Never read in full: ")
        for name in trips:
            self.assertIn(name, line)
            self.assertIn(f"- {name} (", text.split(READ_SHAPE, 1)[1])  # its shape is printed below
        self.assertIn("are production, so after your yes only the shape was read (names, types, setting keys, "
                      "routes, timers, links and secret names; no live data, no value and no secret value was read).",
                      line)
        self.assertNotIn("sample-preprod", line)  # pre-prod is not production
        self.assertIn("- sample-app-prod (Azure resource group): production: only its shape was read; prod only",
                      text)
        # After no-shape, a bare yes, or no answer: only the names were read, and the output says so.
        for words in (("no-shape",), ("yes",), ()):
            with self.subTest(words=words):
                out, _ = self.read(LIST + SHAPE + LOGIN, *words)
                stopped = self.line(out, "Stopped before any data read: ")
                for name in trips:
                    self.assertIn(name, stopped)
                self.assertTrue(stopped.endswith("are production, so only the name was read."), stopped)
                self.assertNotIn("Never read in full", out["text"])
                self.assertNotIn("only its shape was read", out["text"])
                self.assertNotIn(READ_SHAPE, out["text"])
                self.assertIn("- sample-app-prod (Azure resource group): production: only its name was read; prod "
                              "only", out["text"])
                if words == ("yes",):
                    # A bare yes is still a no: the not-read list, never a shape read.
                    self.assertTrue(self.line(out, "Not read (the shape card was not answered): "))
                    self.assertEqual(out["shapes"], [])

    def test_prod_only_line_says_seen_in_host_prod(self):
        out, _ = self.read(LIST + SHAPE, "shape")
        for start, host in (("- sample-app-prod (Azure resource group): ", "Azure"),
                            ("- sample-prod (Azure DevOps environment): ", "Azure DevOps")):
            with self.subTest(host=host):
                line = self.line(out, start, after=READ_SHAPE)
                self.assertIn("prod only", line)
                self.assertIn(f"Seen in {host} prod.", line)
                self.assertIn("Shape and connections only.", line)
        for start in ("- sample-preprod (Azure resource group): ", "- sample-app-dev (Azure resource group): "):
            self.assertNotIn("Seen in", self.line(out, start, after=READ_SHAPE))


class ShapeBeside(ShapeInside):
    beside = True


class NamesOnly(unittest.TestCase):
    """The two secret-store listings the shape read may run are names-only; every other form stays refused."""

    def test_names_only_allowed_and_values_refused(self):
        vault = ["az", "keyvault", "secret", "list", "--vault-name", "sample-vault"]
        site = ["az", "webapp", "config", "appsettings", "list", "--ids", "/subscriptions/0/x"]
        refused = (vault, vault + ["--query", "[].value"], vault + ["--query", "[].name", "--query", "[]"],
                   vault + ["--query=[].name"], site, site + ["--query", "[]"],
                   ["az", "keyvault", "secret", "show", "--vault-name", "sample-vault", "--name", "a",
                    "--query", "[].name"],
                   ["az", "resource", "show", "--ids", "/subscriptions/0/x"],
                   ["az", "resource", "list", "--resource-group", "sample-app-prod"])
        with mock.patch.object(host_read.subprocess, "run") as run:
            for cmd in refused:
                with self.subTest(cmd=" ".join(cmd)):
                    with self.assertRaises(EngineError) as caught:
                        host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
                    self.assertTrue(caught.exception.message.startswith("Refused:"))
            run.assert_not_called()
            for cmd in (vault + ["--query", "[].name", "--output", "json"],
                        site + ["--query", "[].name", "--output", "json"],
                        ["az", "resource", "show", "--ids", "/subscriptions/0/x", "--query", env.SHAPE_QUERY],
                        ["az", "resource", "list", "--resource-group", "g", "--query", env.RESOURCE_LIST_QUERY]):
                host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
        self.assertEqual(run.call_count, 4)


class ShapeQueryOnly(unittest.TestCase):
    """A resource read passes the allow list only with the shape read's own projection, asked once with --query."""

    SHOW = ["az", "resource", "show", "--ids", "/subscriptions/0/x"]
    LIST = ["az", "resource", "list", "--resource-group", "sample-preprod"]

    def test_the_engine_and_the_allow_list_use_the_same_projections(self):
        self.assertEqual(host_read.SHAPE_PROJECTIONS, {("az", "resource", "list"): env.RESOURCE_LIST_QUERY,
                                                       ("az", "resource", "show"): env.SHAPE_QUERY})
        self.assertEqual(env.RESOURCE_LIST_QUERY, "[].{name:name, type:type, id:id}")

    def test_the_shape_queries_pass(self):
        with mock.patch.object(host_read.subprocess, "run") as run:
            for cmd in (self.LIST + ["--query", env.RESOURCE_LIST_QUERY, "--output", "json"],
                        self.SHOW + ["--query", env.SHAPE_QUERY, "--output", "json"],
                        ["az", "resource", "show", "--query", env.SHAPE_QUERY, "--ids", "/subscriptions/0/x"]):
                with self.subTest(cmd=" ".join(cmd)[:60]):
                    host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
        self.assertEqual(run.call_count, 3)

    def test_any_other_query_is_refused_before_a_command_starts(self):
        show, listed = env.SHAPE_QUERY, env.RESOURCE_LIST_QUERY
        refused = []
        for base, allowed, other in ((self.SHOW, show, listed), (self.LIST, listed, show)):
            refused += [
                base,                                                   # no --query at all
                base + ["--query", "properties.connectionString"],      # a connection string
                base + ["--query", "properties"],                       # every property, values and all
                base + ["--query", "[]"], base + ["--query", "*"], base + ["--query", "@"],
                base + ["--query", "properties.siteConfig.appSettings[].value"],
                base + ["--query", "[].properties"],
                base + ["--query", other],                              # the other read's projection
                base + ["--query=properties.connectionString"],         # the equals form
                base + [f"--query={allowed}"],                          # the equals form, even with the shape one
                base + ["-q", allowed], base + ["-q", "properties"],    # the short form
                base + ["--query", allowed, "--query", "properties"],   # a doubled --query
                base + ["--query", "properties", "--query", allowed],
                base + ["--query", allowed, "-q", "properties"],
                base + ["--query", allowed + ".properties"],            # starts with the allowed one
                base + ["--query", allowed[:-1] + ", secrets: properties}"],
                base + ["--query", f"[{allowed}, properties]"],         # contains the allowed one
                base + ["--query"],                                     # a --query with no projection
                base + ["--quer", "properties", "--query", allowed],    # a shortened flag
            ]
        with mock.patch.object(host_read.subprocess, "run") as run:
            for cmd in refused:
                with self.subTest(cmd=" ".join(cmd)[:80]):
                    with self.assertRaises(EngineError) as caught:
                        host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
                    self.assertTrue(caught.exception.message.startswith("Refused:"))
            run.assert_not_called()

    def test_the_secret_store_refusals_still_hold(self):
        vault = ["az", "keyvault", "secret", "list", "--vault-name", "sample-vault"]
        site = ["az", "webapp", "config", "appsettings", "list", "--ids", "/subscriptions/0/x"]
        with mock.patch.object(host_read.subprocess, "run") as run:
            for cmd in (vault + ["--query", env.SHAPE_QUERY], site + ["--query", env.RESOURCE_LIST_QUERY],
                        vault + ["-q", "[].name"], site + ["--query", "[].value"],
                        ["az", "keyvault", "secret", "show", "--vault-name", "v", "--name", "a"],
                        ["az", "storage", "account", "keys", "list", "--query", "[].name"],
                        ["az", "resource", "show", "--ids", "/subscriptions/0/x", "--query", "[].name"]):
                with self.subTest(cmd=" ".join(cmd)[:60]), self.assertRaises(EngineError):
                    host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
            run.assert_not_called()


class SkillText(unittest.TestCase):
    TEXT = READ_ENVIRONMENT.read_text(encoding="utf-8")

    def test_card_no_and_shape_rules_are_in_the_path(self):
        for text in ("one yes or no card for all three classes together",
                     "**Yes. Read these for shape and connections only.** Run the same words with `shape` first",
                     "**No. List them as not read.** Run the same words with `no-shape` first",
                     "Shape means names, types, setting keys, routes, timers, links and secret names. A value is "
                     "shown only when it is a resource id or a hostname.",
                     "A no lists those resources as not read, and a declined prod-only resource stays in Skipped.",
                     "Its line is labelled `shared with prod` and shows both sources.",
                     "A prod-only line says `Seen in <host> prod.`, `prod only` and `Shape and connections only.`",
                     "Production data is never read."):
            with self.subTest(text=text[:40]):
                self.assertIn(text, self.TEXT)


if __name__ == "__main__":
    unittest.main()
