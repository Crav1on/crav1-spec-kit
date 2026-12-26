"""read-live-now (2.0.0-alpha.41, C136, A10 D6): read-environment runs first, then the answer cites the page.

Host calls replay the hand-written fixtures through ``host_replay.replay_many``, so the real path runs: argument
lists, the read-only guard, the timeouts. Production stops at its name. Nothing is read live without the word.
Both setups; synthetic names only.
"""

from __future__ import annotations

import re
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import env, known
from crav1_2.generated import ENV_VIEW
from host_replay import replay_many
from known_support import KnownCase
from test_env_read import GITHUB, LISTINGS

PROD = [("github-environments", "sample"), ("azure-account-show", "signed-in"), ("azure-group-list", "prod"),
        ("github-viewer", "person-a")]


class LiveInside(KnownCase):
    beside = False

    def live(self, pairs, *words):
        with replay_many(pairs) as fake:
            out = self.read("environments", *words)
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
            self.assertIsNotNone(kwargs.get("timeout"))
        self.assertTrue(all(tuple(call[:3]) in LISTINGS for call in fake.hosts), fake.hosts)
        return out, fake.hosts

    def test_read_live_now_runs_read_environment_first(self):
        # Without the word nothing is read live, and the answer offers it.
        before = self.log_bytes()
        out, hosts = self.live(GITHUB)
        self.assertEqual(hosts, [])
        self.assertNotIn("live", out)
        self.assertIn(known.LIVE_OFFER, out["text"])
        # With it, read-environment runs before the saved page is read and cited.
        order = []
        real_read, real_live = env.read_word, known.read_live

        def reading(*args, **kwargs):
            order.append("read-environment")
            return real_read(*args, **kwargs)

        def citing(*args, **kwargs):
            order.append("cite")
            return real_live(*args, **kwargs)

        with mock.patch.object(env, "read_word", reading), mock.patch.object(known, "read_live", citing):
            out, hosts = self.live(GITHUB, "read-live-now")
        self.assertEqual(order, ["read-environment", "cite"])
        self.assertTrue(hosts)
        self.assertTrue(out["live"]["ran"])
        self.assertEqual(out["areas"][:1], [])  # nothing saved yet: no row to cite
        text = out["text"]
        self.assertLess(text.index("Read live first, through read-environment"), text.index("Nothing in the"))
        self.assertIn("The new marks are not saved yet: say yes to save them", text)
        self.assertIn("yes", out["ending"])
        # The preview wrote nothing.
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        self.assertFalse((self.project / ENV_VIEW).exists())
        # A bare yes without the word is refused: it is no consent to a live read.
        from crav1_2.errors import EngineError  # noqa: PLC0415

        with self.assertRaises(EngineError):
            self.read("environments", "yes")

    def test_read_live_now_goes_through_guarded_read(self):
        # 2.0.0-alpha.47 (rollup 3.15): every environment's read goes through env.guarded_read, once per environment,
        # and a production name stops before its read runs.
        real_guard = env.guarded_read
        guarded, detailed = [], []
        real_detail = env.env_detail

        def guard(name, read, *cls):
            # The class of a prod-only or shared resource goes through the same door (C126).
            guarded.append(name)
            return real_guard(name, read, *cls)

        def detail(mark):
            detailed.append(mark["env"])
            return real_detail(mark)

        with mock.patch.object(env, "guarded_read", guard), mock.patch.object(env, "env_detail", detail):
            out, _hosts = self.live(PROD, "read-live-now")
        names = [mark["env"] for mark in out["live"]["marks"]]
        self.assertTrue(names)
        self.assertEqual(sorted(guarded), sorted(names))  # one call per environment
        self.assertEqual(len(guarded), len(set(guarded)))
        production = {mark["env"] for mark in out["live"]["marks"] if mark["production"]}
        self.assertEqual(production, {"prod", "production"})
        self.assertFalse(production & set(detailed))  # stopped before its read ran
        self.assertEqual(sorted(detailed), sorted(set(names) - production))
        self.assertEqual(sorted(out["live"]["stopped"]), sorted(production))

    def test_stops_at_production_resource(self):
        out, hosts = self.live(PROD, "read-live-now", "yes")
        self.assertIn("prod", out["live"]["stopped"])
        self.assertIn("production", out["live"]["stopped"])
        self.assertIn("Stopped before any data read: prod, production are production", out["text"])
        for call in hosts:
            if call[0] == "az" and call[1] != "devops":
                self.assertIn("--query", call)
        with self.assertRaises(env.ProductionStop):
            env.guarded_read("prod", lambda: self.fail("a data read ran past a production name"))
        marks = {data["env"]: data for data in self.of("env.marked")}
        self.assertTrue(marks["prod"]["production"])
        self.assertTrue(all(event.get("for") for event in self.events() if event["type"] == "env.marked"))

    def test_cites_environments_md_with_date(self):
        out, _hosts = self.live(GITHUB, "read-live-now", "yes")
        self.assertTrue(out["wrote"])
        self.assertTrue((self.project / ENV_VIEW).is_file())
        self.assertEqual(out["areas"][0], "live")
        rows = out["hits"]["live"]
        self.assertTrue(rows)
        page = (self.project / ENV_VIEW).read_text(encoding="utf-8").splitlines()
        for row in rows:
            path, number = row["source"].rsplit(":", 1)
            self.assertEqual(path, ENV_VIEW)
            self.assertRegex(row["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertIn(row["date"], page[int(number) - 1])
            self.assertIn(f"(read {row['date']})", row["text"])
        self.assertIn(f"Cited from `{ENV_VIEW}`, each row with the date it was last read.", out["text"])
        self.assertTrue(re.search(r"production: production yes \(read \d{4}-", out["text"]), out["text"])
        # Later, with no live read, the saved page is cited with its date when the question names it.
        with replay_many(GITHUB) as fake:
            later = self.read("staging")
        self.assertEqual(fake.hosts, [])
        self.assertTrue(later["hits"]["live"])
        self.assertTrue(all(row["date"] for row in later["hits"]["live"]))


class LiveBeside(LiveInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
