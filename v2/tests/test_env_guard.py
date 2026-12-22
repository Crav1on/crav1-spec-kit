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


if __name__ == "__main__":
    unittest.main()
