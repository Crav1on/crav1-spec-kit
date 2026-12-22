"""2.0.0-alpha.34: the build map on request, look-ahead writes nothing, and the claims view flags a double claim.

- ``build map <slug>`` prints the event map (``task_states`` and the branches' ``base``); only ``build map <slug>
  yes`` writes ``crav1/views/build-map.md`` (C085, decision 16). No view rebuild writes it, and no plan or task
  view carries a branch or step mark.
- ``look-ahead`` is the flow-plan read (``flow show``, ``flow check``, ``flow plan``, ``parts``): it writes nothing.
- Claims stay events with ``crav1/views/claims.md`` (C095): two owners on one task after a union merge are flagged.
"""

from __future__ import annotations

import re
import unittest

from support import VIEWS, remove, snapshot

import flow_fixtures as ffx
import ready_event_fixtures as rfx
from build_support import BuildCase
from crav1_2 import claims as cl
from crav1_2 import generated as gen
from crav1_2 import view_model as vm
from crav1_2.build_plan import build_word
from crav1_2.fold import fold_events
from crav1_2.repo import read_events
from crav1_2.sot_views import render_claims
from ship_support import SLUG
from test_add_show import run


class BuildMap(BuildCase):
    beside = False

    def test_build_map_on_request_only(self):
        path = self.project / VIEWS / "build-map.md"
        self.ok("view")
        self.assertFalse(path.exists(), "a view rebuild does not write the build map")
        before = snapshot(self.project)
        shown = build_word(self.project, ["map", SLUG, *self.where])
        self.assertFalse(shown["wrote"])
        self.assertIn(f"build map {SLUG} yes", shown["ending"])
        self.assertIn("(T1 ready, T2 ready, T3 waiting)", shown["text"])
        self.assertEqual(snapshot(self.project), before)
        written = build_word(self.project, ["map", SLUG, *self.where, "yes"])
        self.assertEqual(written["wrote"], [f"{VIEWS}/build-map.md"])
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], gen.HEADER)
        self.assertIn(f"Wave 1: feat/{SLUG} (T1 ready, T2 ready, T3 waiting)", text)
        tasks_view = next(self.project.rglob("tasks.md")).read_text(encoding="utf-8")
        self.assertNotRegex(tasks_view, r"\((?:branch|step|map):", "plans write no branch or step marks")


class LookAhead(unittest.TestCase):
    def test_look_ahead_writes_nothing(self):
        project = ffx.make_project(ffx.FRESH)
        self.addCleanup(remove, project)
        ffx.finish_all(project, ffx.FRESH["slug"])
        before = snapshot(project)
        for words in (("flow", "show", "tighten-and-plan"), ("flow", "check", "tighten-and-plan"),
                      ("flow", "plan", "tighten-and-plan", ffx.FRESH["slug"]), ("parts", ffx.FRESH["slug"]),
                      ("flow", "next", "tighten-and-plan", ffx.FRESH["slug"], "user", "person A")):
            with self.subTest(words=words):
                done = run(project, *words)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("Run next:", done.stdout)
                self.assertEqual(snapshot(project), before, words)


class DoubleClaim(unittest.TestCase):
    def test_double_claim_after_union_merge_flagged(self):
        # Two branches each took a claim on T1 and their logs were merged by union: both lines load.
        log = rfx.Log("sample-double")
        log.task("T1", "Store the orders").task("T2", "Read the feed")
        log.branch("feat/sample-a", ("T1",)).branch("feat/sample-b", ("T1",), by=rfx.B)
        log.claim("feat/sample-a", ("T1",), rfx.A).claim("feat/sample-b", ("T1",), rfx.B)
        project = rfx.make_project({"log": log})
        self.addCleanup(remove, project)
        events = read_events(project)
        state = fold_events(events)
        view = render_claims(state, rfx.NOW)
        self.assertIn("## Double claims", view)
        self.assertRegex(view, r"T1 Store the orders · claimed by person A and person B · person A's claim stands")
        doubles = cl.double_claims(state, events, now=rfx.NOW)
        self.assertEqual([item["stands"]["owner"] for item in doubles], [rfx.A])
        # The task stays claimed for everyone but its two owners, so nobody else is offered it.
        states = vm.task_states(state, "sample-double", "person C", now=rfx.NOW)
        self.assertEqual({item["handle"]: item["state"] for item in states.values()}, {"T1": "claimed", "T2": "ready"})
        self.assertFalse(re.search(r"Double claims", render_claims(fold_events(events[:-1]), rfx.NOW)))


if __name__ == "__main__":
    unittest.main()
