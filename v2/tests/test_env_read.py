"""``env read`` (2.0.0-alpha.30, read-environment): names only, the guard on every name, marks after one yes.

Host calls replay the hand-written fixtures through ``host_replay.replay_many``, so the real path runs: argument
lists, the read-only guard, the timeouts. Both setups: the kit inside the source repo, and beside it.
"""

from __future__ import annotations

import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import env, generated, host_read, names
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
# The path the read-environment word follows (C125: the request stop, the card and the shape rules).
READ_ENVIRONMENT = support.V2 / "skills" / f"{names.SKILL_PREFIX}add-to-sot" / "references" / "read-environment.md"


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

    def test_request_naming_production_stops_before_any_listing(self):
        # C125: the request that starts the read names production, prod or live: the read stops and lists no
        # resource, even beside a non-prod word, and with yes it still writes nothing.
        before = self.log_bytes()
        for words in (("for", "prod"), ("for", "test", "and", "prod"), ("for", "dev", "production"),
                      ("for", "Live",), ("for", "test-prod", "yes")):
            with self.subTest(words=words):
                out, hosts = self.read(GITHUB, *words)
                self.assertEqual(hosts, [])
                self.assertEqual(out["marks"], [])
                self.assertFalse(out["wrote"])
                self.assertEqual(out["appended"], [])
                self.assertIn("Stopped: the request names production", out["text"])
                self.assertIn("no resource is listed and nothing was read", out["text"])
                self.assertNotIn("sample-app-dev", out["text"])
                self.assertTrue(out["ending"].startswith("Run next:"))
        self.assertEqual(self.log_bytes(), before)
        # A request that names only non-prod words reads as before; product is not production.
        out, hosts = self.read(GITHUB, "for", "test", "and", "dev", "product")
        self.assertNotIn("request_stop", out)
        self.assertTrue(hosts)
        self.assertIn("sample-app-dev", [mark["env"] for mark in out["marks"]])
        with self.assertRaises(EngineError):
            env.env_word(self.project, ["read", "for"])
        with self.assertRaises(EngineError):
            env.env_word(self.project, ["read", "test", "prod"])

    def test_environment_words_and_aliases_in_the_read(self):
        # C126: the real read marks each name through the one word table, aliases and all; whole words only, and qa
        # is not an environment word of the read.
        pairs = [("azure-account-show", "signed-in"), ("azure-group-list", "words")]
        out, _hosts = self.read(pairs)
        words = {mark["env"]: mark["words"] for mark in out["marks"]}
        self.assertEqual({name: words[name] for name in words if name != "sample-subscription"}, {
            "sample-dev": ["dev"], "sample-development": ["dev"], "sample-test": ["test"],
            "sample-testing": ["test"], "sample-stage": ["stage"], "sample-staging": ["stage"],
            "sample-uat": ["uat"], "sample-preprod": ["pre-prod"], "sample-pre-prod": ["pre-prod"],
            "sample-prod": ["prod"], "sample-production": ["prod"], "sample-prd": ["prod"], "sample-live": ["live"],
            "sample-device": [], "sample-protest": [], "sample-backstage": [], "sample-qa": []})
        self.assertEqual(sorted(out["stopped"]), ["sample-live", "sample-prd", "sample-prod", "sample-production"])

    def test_request_hash_lines_still_stop_on_production(self):
        # C126 keeps the C125 stop: the request is the user's own words, not a list with comments, so a request line
        # that starts with `#` and names production stops the read before any host is asked, like any other line.
        pairs = [("azure-account-show", "signed-in"), ("azure-group-list", "plain")]
        before = self.log_bytes()
        for words in (("for", "test\n# prod comes later"), ("for", "# check prod config"),
                      ("for", "#", "live", "yes"), ("for", "dev\n  # production next")):
            with self.subTest(words=words):
                out, hosts = self.read(pairs, *words)
                self.assertEqual(hosts, [])
                self.assertIn(out["request_stop"], ("prod", "live", "production"))
                self.assertEqual(out["marks"], [])
                self.assertFalse(out["wrote"])
                self.assertEqual(out["appended"], [])
                self.assertIn("Stopped: the request names production", out["text"])
        self.assertEqual(self.log_bytes(), before)
        # A `#` request line that names no production word reads as before.
        out, hosts = self.read(pairs, "for", "test\n# dev later")
        self.assertNotIn("request_stop", out)
        self.assertTrue(hosts)
        self.assertIn("sample-app-test", [mark["env"] for mark in out["marks"]])
        out, hosts = self.read(pairs, "for", "test\nprod")
        self.assertEqual((out["request_stop"], hosts), ("prod", []))

    def test_hash_lines_are_ignored_only_in_word_lists(self):
        # C126: a list of environment words or marks lines that carries comments drops its `#` lines and blank lines;
        # the request text is never read that way, so the same text names production as a request.
        self.assertEqual(env.word_lines("dev\n\n  # prod\nuat"), ["dev", "uat"])
        self.assertIsNone(env.production_token(" ".join(env.word_lines("dev\n\n  # prod\nuat"))))
        self.assertEqual(env.request_stop(["dev\n\n  # prod\nuat"]), "prod")
        self.assertEqual(env.request_stop(["# check prod config"]), "prod")
        self.assertIsNone(env.request_stop(["test\n# dev later"]))

    def earlier_marks(self):
        """Marks lines the move from 1.x brought over: a second source on some of the listed resources."""
        from crav1_2 import ship_git as sg  # noqa: PLC0415
        from crav1_2.repo import append_events  # noqa: PLC0415

        rows = [("sample-api-prod", "azure", "resource-group", False, "1.x marks.md line 4"),
                # The same name on another host, and a similar name on the same host: neither is a twin.
                ("sample-web-prod", "github", "environment", False, "1.x marks.md line 5"),
                ("sample-web-prod-old", "azure", "resource-group", False, "1.x marks.md line 6")]
        append_events(self.project, [sg.event("env.marked", {"env": name, "host": host, "kind": kind,
                                                             "production": production, "source": source})
                                     for name, host, kind, production, source in rows])

    CLASSES = [("azure-account-show", "signed-in"), ("azure-group-list", "classes")]

    def test_every_resource_has_one_of_five_classes(self):
        # C126: across sources, the real read gives every resource exactly one class: prod-only, shared with prod,
        # pre-prod, taken or unmarked, printed on its mark line and returned with its mark.
        self.earlier_marks()
        out, _hosts = self.read(self.CLASSES)
        classes = {mark["env"]: mark["class"] for mark in out["marks"]}
        self.assertEqual(classes, {"sample-subscription": "unmarked", "sample-app-prod": "prod-only",
                                   "sample-app-dev": "taken", "sample-api-prod": "shared",
                                   "sample-preprod": "pre-prod", "sample-app-test": "taken",
                                   "sample-tools": "unmarked", "sample-web-prod": "prod-only"})
        self.assertEqual(set(classes.values()), set(env.CLASSES))
        text = out["text"]
        self.assertIn("- sample-app-test (Azure resource group): not production; taken (the name says test "
                      "(az group list)).", text)
        self.assertIn("- sample-tools (Azure resource group): not production; unmarked (no source names an "
                      "environment).", text)
        self.assertIn("- sample-subscription (Azure subscription): not production; unmarked", text)
        self.assertIn("- sample-api-prod (Azure resource group): production: only its name was read; shared with "
                      "prod (the name says prod (az group list); 1.x marks.md line 4 says not prod)", text)
        self.assertIn("- sample-preprod (Azure resource group): pre-prod (the name says preprod (az group list)): "
                      "never read in full", text)
        self.assertIn("- sample-app-prod (Azure resource group): production: only its name was read; prod only (the "
                      "name says prod (az group list); no non-prod twin)", text)
        # Taken and unmarked are not held for the shape card; the other three are.
        self.assertEqual(sorted(row["env"] for row in out["shape_only"]),
                         ["sample-api-prod", "sample-app-prod", "sample-preprod", "sample-web-prod"])

    def test_prod_only_needs_no_non_prod_twin(self):
        # C126: prod-only means only production marks and no non-prod twin. A twin is another source on this same
        # resource that says non-prod; a similar name elsewhere (sample-app-dev beside sample-app-prod, the same name
        # on another host, a longer name on the same host) is not a twin.
        self.earlier_marks()
        out, _hosts = self.read(self.CLASSES)
        marks = {mark["env"]: mark for mark in out["marks"]}
        self.assertEqual((marks["sample-app-prod"]["class"], marks["sample-app-prod"]["twins"]), ("prod-only", []))
        self.assertEqual((marks["sample-web-prod"]["class"], marks["sample-web-prod"]["twins"]), ("prod-only", []))
        self.assertEqual((marks["sample-api-prod"]["class"], marks["sample-api-prod"]["twins"]),
                         ("shared", ["1.x marks.md line 4 says not prod"]))
        self.assertIn("- sample-web-prod (Azure resource group): production: only its name was read; prod only (the "
                      "name says prod (az group list); no non-prod twin)", out["text"])
        # Both stay production: a full read never passes the guard for them.
        held = {row["env"]: row for row in out["shape_only"]}
        for name in ("sample-app-prod", "sample-api-prod", "sample-web-prod"):
            with self.subTest(name=name), self.assertRaises(env.ProductionStop):
                env.guarded_read(name, lambda name=name: env._full_read(held[name]))  # noqa: SLF001
        self.assertEqual(sorted(out["stopped"]), ["sample-api-prod", "sample-app-prod", "sample-web-prod"])

    def test_pre_prod_pair_is_pre_prod_and_never_read_in_full(self):
        # C126: in the real read, `pre-prod` (and `pre_prod`) is pre-prod, not production: it does not trip the guard,
        # and it is held for the shape read, never read in full. `pre-production` and `prod-pre` are production.
        pairs = [("azure-account-show", "signed-in"), ("azure-group-list", "pre-prod-pair"),
                 ("azure-account-user", "person-b")]
        out, hosts = self.read(pairs)
        self.assertTrue(all(tuple(call[:3]) in LISTINGS for call in hosts), hosts)
        production = {mark["env"]: mark["production"] for mark in out["marks"]}
        self.assertEqual({name: production[name] for name in ("sample-pre-prod", "sample_pre_prod",
                                                              "sample-pre-production", "sample-prod-pre")},
                         {"sample-pre-prod": False, "sample_pre_prod": False, "sample-pre-production": True,
                          "sample-prod-pre": True})
        self.assertEqual(sorted(out["stopped"]), ["sample-pre-production", "sample-prod-pre"])
        held = {row["env"]: row for row in out["shape_only"]}
        self.assertEqual({name: row["class"] for name, row in held.items()},
                         {"sample-pre-prod": "pre-prod", "sample_pre_prod": "pre-prod",
                          "sample-pre-production": "prod-only", "sample-prod-pre": "prod-only"})
        self.assertIn("- sample-pre-prod (Azure resource group): pre-prod (the name says pre-prod (az group list)): "
                      "never read in full, for shape and connections only after one yes.", out["text"])
        self.assertIn("- pre-prod: sample-pre-prod (Azure resource group)", out["text"])
        # A full read never passes the guard for a pre-prod resource: it is shape and connections only.
        with self.assertRaises(env.ShapeOnly):
            env.guarded_read("sample-pre-prod", lambda: env._full_read(held["sample-pre-prod"]))  # noqa: SLF001
        with self.assertRaises(env.ProductionStop):
            env.guarded_read("sample-pre-production", lambda: self.fail("a data read ran past a production name"))
        # With yes, the marks say so: pre-prod is not production.
        self.read(pairs, "no-shape", "yes")
        marks = {data["env"]: data["production"] for data in self.of("env.marked")}
        self.assertEqual((marks["sample-pre-prod"], marks["sample-pre-production"], marks["sample-prod-pre"]),
                         (False, True, True))

    def test_boards_lines_appended_once_per_project(self):
        # C126: on an Azure DevOps repo the read appends the Azure Boards task type line and its done-state line
        # once per project; a rerun reads nothing more and appends neither again.
        def pairs(states):
            return [AZURE[0], ("azure-boards-type-states", states), *AZURE[1:]]

        def states_reads(hosts):
            return [call for call in hosts if "workItemTypeStates" in call]

        before = self.log_bytes()
        out, hosts = self.read(pairs("agile"))
        self.assertEqual(self.log_bytes(), before)
        (call,) = states_reads(hosts)
        self.assertEqual(call[call.index("--http-method") + 1], "GET")
        self.assertEqual(call[call.index("--query") + 1], env.DONE_QUERY)
        self.assertIn("type=User Story", call)
        self.assertIn("Azure Boards task type (sample-org/sample-project): User Story", out["text"])
        self.assertIn("Azure Boards task done state (sample-org/sample-project): Closed", out["text"])
        self.assertIn("and 1 boards.lined (the Azure Boards lines of sample-org/sample-project).", out["text"])
        # The first yes appends both lines in one boards.lined, with the Azure login.
        out, _ = self.read(pairs("agile"), "yes")
        self.assertEqual(out["appended"].count("boards.lined"), 1)
        self.assertEqual(self.of("boards.lined"), [{"project": "sample-org/sample-project", "task_type": "User Story",
                                                    "done_state": "Closed", "source": env.BOARDS_SOURCE,
                                                    "login": "person-b@example.com"}])
        self.assertIn("Appended 1 boards.lined (the Azure Boards lines of sample-org/sample-project).", out["text"])
        # A rerun: the lines come from the log, the done state is not read again, and nothing more is appended.
        before = self.log_bytes()
        out, hosts = self.read(pairs("scrum"), "yes")
        self.assertEqual(states_reads(hosts), [])
        self.assertNotIn("boards.lined", out["appended"])
        self.assertEqual(self.log_bytes(), before)
        self.assertIn("Azure Boards task done state (sample-org/sample-project): Closed", out["text"])
        self.assertIn("The Azure Boards lines of sample-org/sample-project are already in the log; they are appended "
                      "once per project.", out["text"])
        self.assertEqual(len(self.of("boards.lined")), 1)

    def test_boards_lines_wait_for_a_done_state_and_take_the_chosen_type(self):
        # C126: the task type is the one boards where recorded; with no done state read, nothing is appended, and
        # a later read appends the lines once. A GitHub repo has no Azure Boards lines.
        from crav1_2 import boards  # noqa: PLC0415

        chosen = {"area": None, "iteration": None, "child_type": "Product Backlog Item"}
        with mock.patch.object(boards, "chosen", lambda project: chosen):
            out, hosts = self.read([AZURE[0], ("azure-boards-type-states", "none"), *AZURE[1:]], "yes")
            self.assertNotIn("boards.lined", out["appended"])
            self.assertIn("Not read: the done state of Product Backlog Item in sample-org/sample-project (the project "
                          "shows no done state for Product Backlog Item)", out["text"])
            self.assertIn("type=Product Backlog Item", next(call for call in hosts if "workItemTypeStates" in call))
            out, _ = self.read([AZURE[0], ("azure-boards-type-states", "scrum"), *AZURE[1:]], "yes")
        self.assertEqual(out["appended"], ["boards.lined"])
        self.assertIn("Every mark was already in the log: appended no env.marked. Appended 1 boards.lined",
                      out["text"])
        self.assertEqual([(data["task_type"], data["done_state"]) for data in self.of("boards.lined")],
                         [("Product Backlog Item", "Done")])
        out, hosts = self.read(GITHUB)
        self.assertIsNone(out["boards"])
        self.assertFalse([call for call in hosts if "workItemTypeStates" in call])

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


class SkillText(unittest.TestCase):
    """The read-environment path the skill follows carries the C125 rules the engine enforces."""

    def test_boards_lines_once_per_project_are_in_the_path(self):
        # C126: the path states the Azure Boards lines the read appends once per project.
        self.assertIn("appends the Azure Boards task type line and the done-state line once per project, as one "
                      "`boards.lined`", self.TEXT)
        self.assertIn("A later read prints the lines from the log and never appends them again.", self.TEXT)

    def test_five_classes_and_the_twin_rule_are_in_the_path(self):
        # C126: the path states the five classes and the twin rule that classify enforces.
        self.assertIn("Every resource gets exactly one class, the stricter first: prod-only, shared with prod, "
                      "pre-prod, taken or unmarked.", self.TEXT)
        self.assertIn("Prod-only means only production marks and no non-prod twin.", self.TEXT)
        self.assertIn("A similar name elsewhere is not a twin.", self.TEXT)

    TEXT = READ_ENVIRONMENT.read_text(encoding="utf-8")

    def test_request_words_go_after_for_and_production_stops(self):
        self.assertIn("Pass the environment words of the user's own request after `for`", self.TEXT)
        self.assertIn("When the request names production, prod or live, the engine stops before any host is asked: "
                      "it lists no resource", self.TEXT)
        self.assertIn("even when the request also names a non-prod word such as test or dev", self.TEXT)

    def test_word_table_and_hash_lines_are_in_the_path(self):
        # C126: the path states the word table, that a `#` request line still counts, and where the `#` line rule
        # applies, as the engine enforces them (test_request_hash_lines_still_stop_on_production).
        self.assertIn("The environment words come from one table, each with its aliases: dev (`development`), test "
                      "(`testing`), stage (`staging`), uat, pre-prod (`preprod`), prod (`production`, `prd`) and live. "
                      "A word counts only whole: `device` is not dev.", self.TEXT)
        self.assertIn("Every line of the request counts: a request line that starts with `#` is still part of the "
                      "request and still stops the read when it names production. The `#` line rule applies only to "
                      "a list of environment words or marks lines that carries comments.", self.TEXT)
        self.assertNotIn("a line that starts with `#` is ignored", self.TEXT)

    def test_pre_prod_pair_rule_is_in_the_guard_text(self):
        # C126: the path states the pre-prod pair the guard enforces (test_env_guard.py).
        self.assertIn("The pair `pre` then `prod` (`pre-prod`, `pre_prod`, `pre.prod`) is pre-prod, not production; "
                      "`pre-production` and `prod-pre` are production.", self.TEXT)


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
