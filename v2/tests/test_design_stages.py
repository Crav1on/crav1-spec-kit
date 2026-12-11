"""Stages on request (2.0.0-alpha.16): the fold fix and the stage words.

Synthetic fixtures only: topic sample-topic, parties as roles.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.fold import fold_events
from test_design_record import D1, D2, DESIGN, Log, iid, made

STAGE = iid("stage", 1)
STAGE2 = iid("stage", 2)
D3 = iid("decision", 3)
RETENTION = "Log retention"


def staged(*reads: str) -> Log:
    """One topic, the gateway decision and a retention decision, and one settled stage that reads ``reads``."""
    log = Log()
    log.add("design.opened", {"design": DESIGN, "topic": "sample-topic", "end_state": "The gateway fails over."})
    log.add("decision.made", made())
    log.add("decision.made", made(D3, question=RETENTION, options=["90 days", "1 year"], chosen="90 days",
                                  why="The security owner asks for 90 days."))
    log.add("stage.defined", {"stage": STAGE, "design": DESIGN, "label": "Gateway in test",
                              "reads": list(reads or [D1])})
    return log


def stage(log: Log, sid: str = STAGE) -> dict:
    return fold_events(log.events)["stages"][sid]


class Fold(unittest.TestCase):
    def test_26_a_stage_is_open_then_settled(self):
        log = staged()
        self.assertEqual(stage(log)["state"], "open")
        log.add("stage.settled", {"stage": STAGE})
        self.assertEqual((stage(log)["state"], stage(log)["needs_look"]), ("settled", []))

    def test_27_a_rename_does_not_reopen_a_stage(self):
        # Regression: the alpha.15 fold moved a renamed decision, so this stage showed needs-look.
        log = staged()
        log.add("stage.settled", {"stage": STAGE})
        log.add("item.renamed", {"item": D1, "label": "Gateway placement"})
        state = fold_events(log.events)
        self.assertEqual(state["stages"][STAGE]["state"], "settled")
        self.assertEqual(state["decisions"][D1]["label"], "Gateway placement")

    def test_28_a_new_pick_reopens_and_a_new_read_and_settle_clear_it(self):
        log = staged()
        log.add("stage.settled", {"stage": STAGE})
        log.add("decision.made", made(D2, chosen="Self-hosted gateway", replaces=D1,
                                      why="The managed gateway cannot keep logs in the region."))
        log.add("decision.superseded", {"decision": D1, "by": D2})
        self.assertEqual((stage(log)["state"], stage(log)["needs_look"]), ("needs-look", [D1]))
        log.add("stage.changed", {"stage": STAGE, "reads": [D2]})
        # New reads need a new settle.
        self.assertEqual(stage(log)["state"], "open")
        log.add("stage.settled", {"stage": STAGE})
        self.assertEqual((stage(log)["state"], stage(log)["needs_look"]), ("settled", []))

    def test_29_a_wording_only_replacement_keeps_the_stage_settled(self):
        log = staged()
        log.add("stage.settled", {"stage": STAGE})
        log.add("decision.made", made(D2, chosen="managed gateway", replaces=D1,
                                      why="Nobody on the team owns patching a self-hosted gateway."))
        log.add("decision.superseded", {"decision": D1, "by": D2})
        self.assertEqual(stage(log)["state"], "settled")

    def test_30_a_replacement_the_stage_does_not_read_leaves_it(self):
        log = staged(D1)
        log.add("stage.settled", {"stage": STAGE})
        log.add("decision.made", made(D2, question=RETENTION, options=["90 days", "1 year"], chosen="1 year",
                                      why="Audit asks for a year.", replaces=D3))
        log.add("decision.superseded", {"decision": D3, "by": D2})
        self.assertEqual(stage(log)["state"], "settled")

    def test_31_legacy_decisions_move_as_before(self):
        log = Log()
        log.add("design.opened", {"design": DESIGN, "topic": "sample-topic"})
        log.add("decision.recorded", {"decision": "D-0001", "card": "C-0001", "chosen": "keep-current-rule",
                                      "over": ["ask-security-owner"], "accepting": "no change",
                                      "facts": ["F-0001"], "affects": ["T1"], "check": "T1 keeps the rule"},
                by="engine")
        log.add("stage.defined", {"stage": STAGE, "design": DESIGN, "label": "Gateway in test", "reads": ["D-0001"]})
        log.add("stage.settled", {"stage": STAGE})
        log.add("item.renamed", {"item": "D-0001", "label": "Current rule"})
        self.assertEqual(stage(log)["state"], "settled")
        log.add("decision.superseded", {"decision": "D-0001", "by": "D-0002"}, by="engine")
        self.assertEqual((stage(log)["state"], stage(log)["needs_look"]), ("needs-look", ["D-0001"]))
        log.add("stage.settled", {"stage": STAGE})
        log.add("decision.recorded", {"decision": "D-0001", "card": "C-0001", "chosen": "ask-security-owner",
                                      "over": ["keep-current-rule"], "accepting": "T1 waits",
                                      "facts": ["F-0001"], "affects": ["T1"], "check": "T1 waits"}, by="engine")
        self.assertEqual(stage(log)["needs_look"], ["D-0001"])

    def test_a_real_end_state_change_reopens_settled_stages_and_the_same_text_does_not(self):
        log = staged()
        log.add("stage.defined", {"stage": STAGE2, "design": DESIGN, "label": "Gateway in production",
                                  "reads": [D3]})
        log.add("stage.settled", {"stage": STAGE})
        log.add("design.opened", {"design": DESIGN, "topic": "sample-topic", "end_state": "the gateway  FAILS over."})
        self.assertEqual(stage(log)["state"], "settled")
        log.add("design.opened", {"design": DESIGN, "topic": "sample-topic",
                                  "end_state": "The gateway fails over across two regions."})
        self.assertEqual((stage(log)["state"], stage(log)["end_state_changed"]), ("needs-look", True))
        # A stage that was never settled stays open.
        self.assertEqual(stage(log, STAGE2)["state"], "open")
        log.add("stage.settled", {"stage": STAGE})
        self.assertEqual(stage(log)["state"], "settled")


if __name__ == "__main__":
    unittest.main()
