"""The production guard (2.0.0-alpha.30): whole-word tokens, prod wins, and no data read past a production name."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from support import V2

from crav1_2 import env
from crav1_2.errors import EngineError


class GuardTest(unittest.TestCase):
    def test_prod_token_stops_before_data_read(self):
        reads = []
        for name in ("sample-app-prod", "prod", "sample_PRD.db", "eu/production", "sample live"):
            with self.subTest(name=name):
                with self.assertRaises(env.ProductionStop) as caught:
                    env.guarded_read(name, lambda: reads.append(name))
                self.assertTrue(caught.exception.message.startswith("Refused:"))
                self.assertIn("Nothing past its name was read", caught.exception.message)
        self.assertEqual(reads, [])
        self.assertEqual(env.guarded_read("sample-app-test", lambda: "read"), "read")

    def test_whole_word_only(self):
        for name in ("product-api", "reproduce", "prodigy-db", "livestock", "deliver", "prdx", "sample-app-test"):
            with self.subTest(name=name):
                self.assertFalse(env.is_production(name))
                self.assertFalse(env.verdict(name)["production"])
        self.assertEqual(env.tokens("Sample-App_PROD.db/eu west"), ["sample", "app", "prod", "db", "eu", "west"])

    def test_prod_wins_over_test(self):
        for name in ("test-prod", "prod_test", "sample.test.live", "uat/production", "dev prd test"):
            with self.subTest(name=name):
                self.assertTrue(env.is_production(name))
        out = env.guard_word(["test-prod", "product-api"])
        self.assertFalse(out["wrote"])
        self.assertEqual(out["production"], ["test-prod"])
        self.assertIn("- test-prod: production (the whole word `prod` marks production).", out["text"])
        self.assertIn("- product-api: not production", out["text"])
        self.assertTrue(out["ending"].startswith("Run next:"))

    def test_the_word_from_the_command_line(self):
        cli = [sys.executable, "-X", "utf8", "-m", "crav1_2", "env", "guard", "sample-live", "sample-stage"]
        done = subprocess.run(cli, text=True, capture_output=True, timeout=120, cwd=V2,
                              env={**os.environ, "PYTHONPATH": str(V2)})
        self.assertEqual(done.returncode, 0, done.stderr)
        out = json.loads(done.stdout)
        self.assertEqual(out["production"], ["sample-live"])
        with self.assertRaises(EngineError):
            env.guard_word([])


class Classes(unittest.TestCase):
    """C126 (owner decision 2026-12-26): explicit prod-only, shared and pre-prod classes; pre-prod is not prod."""

    def test_words_and_aliases_skip_note_lines(self):
        table = env.parse_words("# a note line: prod, live\n\ndev: dev, development\nstage: staging\n")
        self.assertEqual(table, {"dev": "dev", "development": "dev", "staging": "stage"})
        self.assertNotIn("a note line", " ".join(table))
        self.assertEqual(set(env.ALIASES.values()), {"dev", "test", "qa", "stage", "uat", "pre-prod", "prod", "live"})
        cases = {"sample-development": ["dev"], "app-testing": ["test"], "app-staging": ["stage"], "uat-db": ["uat"],
                 "app-preprod": ["pre-prod"], "app-prd": ["prod"], "sample live": ["live"], "device-api": []}
        for name, want in cases.items():
            with self.subTest(name=name):
                self.assertEqual(env.environment_words(name), want)
        self.assertEqual(env.PROD_TOKENS, ("prod", "production", "prd", "live"))

    def test_pre_prod_pair_is_not_production(self):
        for name in ("sample-pre-prod", "pre_prod", "pre.prod.db", "app-preprod"):
            with self.subTest(name=name):
                self.assertFalse(env.is_production(name))
                self.assertEqual(env.word_of(name), "pre-prod")
                self.assertEqual(env.guarded_read(name, lambda: "read"), "read")
                self.assertIn("pre-prod, not production", env.verdict(name)["why"])
        for name in ("pre-production", "prod-pre", "sample-pre-prod-prod"):
            with self.subTest(name=name):
                self.assertTrue(env.is_production(name))
                with self.assertRaises(env.ProductionStop):
                    env.guarded_read(name, lambda: self.fail("read past production"))
        out = env.guard_word(["sample-pre-prod", "pre-production"])
        self.assertEqual(out["production"], ["pre-production"])

    def test_classes_across_sources(self):
        self.assertEqual(env.classify([("name", "prod")])["class"], "prod-only")
        shared = env.classify([("name", "dev"), ("1.x marks.md line 3", "prod")])
        self.assertEqual((shared["class"], shared["production"]), ("shared", True))
        self.assertEqual(shared["sources"], "name says dev; 1.x marks.md line 3 says prod")
        self.assertEqual(env.classify([("name", "pre-prod"), ("tag", "dev")])["class"], "pre-prod")
        self.assertFalse(env.classify([("name", "pre-prod")])["production"])
        self.assertEqual(env.classify([("name", "dev"), ("tag", "test")])["class"], "taken")
        self.assertEqual(env.classify([("name", None)])["class"], "unmarked")
        self.assertEqual(env.CLASSES, ("prod-only", "shared", "pre-prod", "taken", "unmarked"))
        # Only prod, prod-only and shared trip the guard; pre-prod does not.
        self.assertEqual(env.TRIPS, ("prod-only", "shared"))
        with self.assertRaises(env.ProductionStop):
            env.guarded_read("sample-api-dev", lambda: self.fail("read past shared"), "shared")
        self.assertEqual(env.guarded_read("sample-app-pre-prod", lambda: "read", "pre-prod"), "read")

    def test_prod_only_has_no_twin(self):
        # A resource with a similar name elsewhere is not a twin: only this resource's own sources count.
        marks = [{"env": "sample-app-prod", "host": "azure", "kind": "resource-group", "source": "az group list"},
                 {"env": "sample-app-test", "host": "azure", "kind": "resource-group", "source": "az group list"}]
        env.resource_classes({}, marks)
        self.assertEqual([mark["class"] for mark in marks], ["prod-only", "taken"])
        # Another source on the same resource that says non-prod is a twin: shared, not prod-only.
        state = {"envs": {"azure\x1fresource-group\x1fsample-app-dev": {
            "env": "sample-app-dev", "host": "azure", "kind": "resource-group", "production": True,
            "source": "1.x marks.md line 3"}}}
        twin = [{"env": "sample-app-dev", "host": "azure", "kind": "resource-group", "source": "az group list"}]
        env.resource_classes(state, twin)
        self.assertEqual((twin[0]["class"], twin[0]["production"]), ("shared", True))


class Shape(unittest.TestCase):
    """C125: pre-prod, shared and prod-only resources are read for shape and connections only, after one yes."""

    def test_shape_keeps_names_and_keys_never_values(self):
        resource = {"name": "sample-app-pre-prod", "type": "Microsoft.Web/sites", "data": "row 1",
                    "settings": {"DB_PASSWORD": "hunter2-sample", "API_HOST": "api.example.com",
                                 "PLAN": "/subscriptions/0000/resourceGroups/rg/providers/x/plan", "MODE": "fast"},
                    "routes": ["/orders"], "timers": ["0 */5 * * * *"], "links": ["sample-db"],
                    "secrets": {"sample-key": "secret-value"}}
        shape = env.shape_of(resource)
        self.assertEqual(shape["setting_keys"], ["API_HOST", "DB_PASSWORD", "MODE", "PLAN"])
        self.assertEqual(shape["setting_values"], {"API_HOST": "api.example.com",
                                                   "PLAN": "/subscriptions/0000/resourceGroups/rg/providers/x/plan"})
        self.assertEqual(shape["secret_names"], ["sample-key"])
        self.assertEqual((shape["routes"], shape["timers"], shape["links"]), (["/orders"], ["0 */5 * * * *"],
                                                                             ["sample-db"]))
        text = json.dumps(shape)
        for value in ("hunter2-sample", "secret-value", "fast", "row 1"):
            self.assertNotIn(value, text)

    def test_shape_read_needs_the_one_yes(self):
        mark = {"env": "sample-app-prod", "host": "azure", "kind": "resource-group", "production": True,
                "source": "az group list", "class": "prod-only"}
        with self.assertRaises(env.ShapeStop):
            env.shape_read(mark, False)
        reads = env.environment_reads([mark])
        self.assertEqual((reads["read"], reads["stopped"], reads["pending"]), ([], ["sample-app-prod"],
                                                                               ["sample-app-prod"]))
        reads = env.environment_reads([mark], shape=True)
        self.assertEqual(reads["read"], [])  # production data is never read, even after the yes
        self.assertTrue(reads["shaped"][0]["shape_only"])
        self.assertEqual(env.environment_reads([mark], shape=False)["declined"], ["sample-app-prod"])


if __name__ == "__main__":
    unittest.main()
