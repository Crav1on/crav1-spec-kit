"""Stages on request (2.0.0-alpha.16): the fold fix and the stage words.

Synthetic fixtures only: topic sample-topic, parties as roles.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.fold import fold_events
from crav1_2.ids import handle
from test_design_record import D1, D2, DESIGN, Log, Session, iid, made

from support import VIEWS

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


class Words(Session):
    """The stage words through the engine, on a scratch project."""

    def setUp(self):
        super().setUp()
        self.ok("view")
        self.decide()
        self.gateway = self.last_decision()
        self.decide(question=RETENTION, options=["90 days", "1 year"], chosen="90 days",
                    why="The security owner asks for 90 days.")
        self.retention = self.last_decision()

    def define(self, label: str = "Gateway in test", reads: str | None = None) -> str:
        self.ok("design", "stage", "sample-topic", "--label", label, "--reads", reads or handle(self.gateway))
        return [line for line in self.lines() if line["type"] == "stage.defined"][-1]["data"]["stage"]

    def status(self) -> list[str]:
        return self.ok("design", "current-status", "sample-topic").splitlines()

    def test_28_a_new_pick_shows_needs_look_and_change_then_settle_clears_it(self):
        sid = self.define()
        self.assertEqual(self.lines()[-1]["by"], "design")
        out = self.ok("design", "stage-settle", handle(sid))
        self.assertEqual(out, f"Settled Stage 1, Gateway in test ({handle(sid)}).\n")
        self.decide(options=["Self-hosted gateway", "Managed gateway"], chosen="Self-hosted gateway",
                    why="The managed gateway cannot keep logs in the region.", replaces=handle(self.gateway))
        newer = self.last_decision()
        line = (f"- Stage 1, Gateway in test ({handle(sid)}): needs another look: {handle(self.gateway)} "
                "changed its pick after you settled it")
        self.assertIn(line, self.status())
        self.assertIn(f"is replaced by {handle(newer)}", self.no("design", "stage-settle", handle(sid)))
        self.ok("design", "stage-change", handle(sid), "--reads", handle(newer))
        self.assertIn(f"- Stage 1, Gateway in test ({handle(sid)}): open", self.status())
        self.ok("design", "stage-settle", handle(sid))
        self.assertIn(f"- Stage 1, Gateway in test ({handle(sid)}): settled", self.status())

    def test_32_stage_refuses_no_reads_a_replaced_decision_and_an_unknown_topic(self):
        before = self.lines()
        self.assertIn("needs the name", self.no("design", "stage", "sample-topic", "--reads", handle(self.gateway)))
        self.assertIn("at least one decision", self.no("design", "stage", "sample-topic", "--label", "Gateway in test"))
        self.assertIn("at least one decision", self.no("design", "stage", "sample-topic", "--label", "Gateway in test",
                                                       "--reads", " , "))
        self.assertIn("no design topic", self.no("design", "stage", "other-topic", "--label", "Gateway in test",
                                                 "--reads", handle(self.gateway)))
        self.decide(options=["Self-hosted gateway", "Managed gateway"], chosen="Self-hosted gateway",
                    why="The managed gateway cannot keep logs in the region.", replaces=handle(self.gateway))
        newer = self.last_decision()
        before = self.lines()
        err = self.no("design", "stage", "sample-topic", "--label", "Gateway in test", "--reads",
                      handle(self.gateway))
        self.assertIn(f"{handle(self.gateway)} is replaced by {handle(newer)}", err)
        self.assertIn("unknown-ref", self.no("design", "stage", "sample-topic", "--label", "x", "--reads",
                                             "unknown-ref"))
        self.assertEqual(self.lines(), before)

    def test_33_the_stages_section_shows_only_when_stages_exist(self):
        self.assertFalse(any(line.startswith("Stages") for line in self.status()))
        designs = (self.root / VIEWS / "designs.md").read_text(encoding="utf-8")
        self.assertNotIn("### Stages", designs)
        one = self.define()
        two = self.define("Gateway in production", f"{handle(self.gateway)},{handle(self.retention)}")
        self.ok("design", "stage-settle", handle(one))
        self.ok("design", "stage-settle", handle(two))
        self.decide(question=RETENTION, options=["90 days", "1 year"], chosen="1 year", why="Audit asks for a year.",
                    replaces=handle(self.retention))
        first = f"- Stage 1, Gateway in test ({handle(one)}): settled"
        second = (f"- Stage 2, Gateway in production ({handle(two)}): needs another look: {handle(self.retention)} "
                  "changed its pick after you settled it")
        status = self.status()
        at = status.index("Stages (2)")
        self.assertEqual(status[at + 1:at + 3], [first, second])
        designs = (self.root / VIEWS / "designs.md").read_text(encoding="utf-8").splitlines()
        at = designs.index("### Stages")
        self.assertEqual(designs[at + 1:at + 3], [first, second])

    def test_a_rename_through_append_keeps_the_stage_settled(self):
        sid = self.define()
        self.ok("design", "stage-settle", handle(sid))
        self.ok("append", "item.renamed", "--item", self.gateway, "--label", "Gateway placement", "--by", "design")
        self.assertIn(f"- Stage 1, Gateway in test ({handle(sid)}): settled", self.status())


class SkillText(unittest.TestCase):
    def test_32_the_skill_never_suggests_staging(self):
        text = (support.V2 / "skills" / f"{kit_names.SKILL_PREFIX}design" / "SKILL.md").read_text(encoding="utf-8")
        mentions = [line for line in text.splitlines() if "stage" in line.lower()]
        # The words-table row (only from the user's words) and the never-steer line, nothing else.
        self.assertEqual(len(mentions), 2, mentions)
        self.assertTrue(mentions[0].startswith("| the user asks for stages"))
        self.assertIn("do not suggest stages", mentions[1])


if __name__ == "__main__":
    unittest.main()
