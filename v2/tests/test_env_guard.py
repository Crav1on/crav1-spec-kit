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

    def test_environment_words_come_from_one_table(self):
        # C126: the seven environment words and their aliases, through the one table; whole words only.
        self.assertEqual(env.ENV_WORDS, {"dev": ("dev", "development"), "test": ("test", "testing"),
                                         "stage": ("stage", "staging"), "uat": ("uat",), "pre-prod": ("preprod",),
                                         "prod": ("prod", "production", "prd"), "live": ("live",)})
        self.assertEqual(env.PROD_TOKENS, ("prod", "production", "prd", "live"))
        for word, aliases in env.ENV_WORDS.items():
            for alias in aliases:
                with self.subTest(alias=alias):
                    self.assertEqual(env.verdict(f"Sample-{alias.upper()}-db")["words"], [word])
                    self.assertEqual(env.is_production(f"sample-{alias}"), word in ("prod", "live"))
        self.assertEqual(env.verdict("sample-pre-prod")["words"], ["pre-prod"])
        for name in ("sample-device", "sample-protest", "sample-backstage", "sample-equator", "sample-qa"):
            with self.subTest(name=name):
                self.assertEqual(env.verdict(name)["words"], [])
        self.assertEqual(env.verdict("uat-testing-prod")["words"], ["uat", "test", "prod"])
        out = env.guard_word(["sample-testing", "sample-device"])
        self.assertIn("- sample-testing: not production (no whole word marks production (prod, production, prd, "
                      "live)). Environment words: test.", out["text"])
        self.assertNotIn("Environment words", out["text"].splitlines()[1])

    def test_pre_prod_pair_is_pre_prod_not_production(self):
        # C126: the pair `pre` then `prod` is pre-prod, not production, written with `-`, `_`, `.` or a space;
        # `pre-production` and `prod-pre` are production. Order matters.
        for name in ("pre-prod", "sample-pre-prod", "pre_prod", "pre.prod", "Sample-PRE-PROD", "eu/pre prod"):
            with self.subTest(name=name):
                self.assertFalse(env.is_production(name))
                self.assertIsNone(env.production_token(name))
                self.assertIn("it says pre-prod, which is not production", env.verdict(name)["why"])
                self.assertEqual(env.guarded_read(name, lambda: "read"), "read")
        for name in ("pre-production", "sample_pre_production", "prod-pre", "sample-prod-pre", "pre-prod-live"):
            with self.subTest(name=name):
                self.assertTrue(env.is_production(name))
                with self.assertRaises(env.ProductionStop):
                    env.guarded_read(name, lambda: self.fail("a data read ran past a production name"))
        out = env.guard_word(["sample-pre-prod", "sample-pre-production", "sample-prod-pre"])
        self.assertEqual(out["production"], ["sample-pre-production", "sample-prod-pre"])
        self.assertIn("- sample-pre-prod: not production (it says pre-prod", out["text"])

    def test_the_word_from_the_command_line(self):
        cli = [sys.executable, "-X", "utf8", "-m", "crav1_2", "env", "guard", "sample-live", "sample-stage"]
        done = subprocess.run(cli, text=True, capture_output=True, timeout=120, cwd=V2,
                              env={**os.environ, "PYTHONPATH": str(V2)})
        self.assertEqual(done.returncode, 0, done.stderr)
        out = json.loads(done.stdout)
        self.assertEqual(out["production"], ["sample-live"])
        with self.assertRaises(EngineError):
            env.guard_word([])


if __name__ == "__main__":
    unittest.main()
