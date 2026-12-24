"""Reviews (2.0.0-alpha.33): review.ran, finding.recorded and finding.closed, and the finding id. Synthetic only."""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2 import event_types, ids
from crav1_2.errors import SchemaError
from crav1_2.fold import fold_events
from crav1_2.lint import lint_events
from crav1_2.schema import validate_event
from crav1_2.ulid import encode

from support import ulid_n


def iid(kind: str, n: int) -> str:
    return f"{kind}_{encode(1_800_000_000_000 + n, 7 * n + 3)}"


REVIEW, FINDING = iid("review", 1), iid("finding", 1)
PR = iid("pr", 1)


class Log:
    def __init__(self):
        self.n = 100
        self.last = None
        self.events: list[dict] = []

    def add(self, kind: str, data: dict) -> dict:
        self.n += 1
        event = validate_event({"v": 1, "id": ulid_n(self.n), "after": self.last,
                                "at": f"2026-12-22T00:{self.n - 100:02d}:00Z", "by": "engine", "for": "person A",
                                "type": kind, "data": data})
        self.last = event["id"]
        self.events.append(event)
        return event

    def state(self) -> dict:
        return fold_events(self.events)


def ran(review: str = REVIEW, check: str = "security") -> dict:
    return {"review": review, "check": check, "target": "system", "agent": f"{kit_names.SKILL_PREFIX}security-review-agent"}


def finding(state: str = "kept", **over) -> dict:
    return {"finding": FINDING, "review": REVIEW, "severity": "major", "text": "Uploads have no size limit.",
            "state": state, **over}


class ReviewFindings(unittest.TestCase):
    def test_finding_ids_number_as_FN(self):
        self.assertEqual(ids.KINDS["finding"], "FN")
        self.assertEqual(ids.KINDS["review"], "RV")
        made = ids.new_id("finding")
        self.assertTrue(ids.is_id(made, "finding"))
        self.assertRegex(ids.handle(made), r"^FN-[0-9A-HJKMNP-TV-Z]{4}$")
        self.assertRegex(ids.handle(ids.new_id("review")), r"^RV-")
        # F stays the fact: a finding never shows as a fact.
        self.assertEqual(ids.KINDS["fact"], "F")
        self.assertEqual(ids.kind_of(made), "finding")
        self.assertEqual(event_types.CREATES["review.ran"], ("review", "review"))
        self.assertEqual(event_types.CREATES["finding.recorded"], ("finding", "finding"))
        # Every review type is written by an engine word only; finding.closed by no user word at all.
        for kind in ("review.ran", "finding.recorded", "finding.closed"):
            self.assertIn(kind, event_types.ENGINE_WORD_ONLY)
        self.assertIn("2.0.0-alpha.38", event_types.ENGINE_WORDS["finding.closed"])

    def test_struck_then_kept_latest_wins(self):
        log = Log()
        log.add("review.ran", ran())
        log.add("finding.recorded", finding())
        log.add("finding.recorded", finding("struck", why="Already covered by the gateway limit."))
        state = log.state()
        self.assertEqual(state["findings"][FINDING]["state"], "struck")
        self.assertEqual(state["findings"][FINDING]["why"], "Already covered by the gateway limit.")
        log.add("finding.recorded", finding())
        state = log.state()
        rec = state["findings"][FINDING]
        self.assertEqual(rec["state"], "kept")
        self.assertNotIn("why", rec)
        self.assertEqual([row["state"] for row in rec["history"]], ["kept", "struck", "kept"])
        self.assertEqual(rec["first_at"], "2026-12-22T00:02:00Z")
        self.assertIsNone(rec["closed"])
        self.assertEqual(state["reviews"][REVIEW]["check"], "security")
        # A finding recorded again is its latest state, not an id clash.
        self.assertEqual([row for row in lint_events(log.events) if row.get("code") == "id-clash"], [])
        # The close-check's event (alpha.38) folds onto the finding and a later record keeps it.
        log.add("finding.closed", {"finding": FINDING, "how": "verified and merged"})
        log.add("finding.recorded", finding())
        self.assertEqual(log.state()["findings"][FINDING]["closed"]["how"], "verified and merged")

    def test_review_posted_fold_unchanged(self):
        log = Log()
        log.add("review.posted", {"pr": PR, "number": 87, "head": "1a2b3c4d", "reviewer": "person A",
                                  "verdict": "approve", "kind": "review"})
        log.add("review.ran", ran())
        state = log.state()
        reviews = state["prs"][PR]["reviews"]
        self.assertEqual([row["verdict"] for row in reviews], ["approve"])
        self.assertEqual(set(state["reviews"]), {REVIEW})
        self.assertEqual(event_types.KEYS["review.posted"],
                         ("pr", "repo", "number", "head", "reviewer", "verdict", "kind"))
        self.assertNotIn("review", state["prs"][PR])

    def test_bad_severity_refused(self):
        log = Log()
        log.add("review.ran", ran())
        for bad in (finding(severity="critical"), finding(state="open"), finding(blocks="build"),
                    finding("struck"), {**finding(), "finding": "FN-0001"}):
            with self.subTest(data=bad), self.assertRaises(SchemaError):
                log.add("finding.recorded", bad)
        for bad in ({**ran(), "check": "review-security"}, {**ran(), "target": "repo"},
                    {key: value for key, value in ran().items() if key != "agent"}):
            with self.subTest(data=bad), self.assertRaises(SchemaError):
                log.add("review.ran", bad)
        with self.assertRaises(SchemaError):
            log.add("finding.closed", {"finding": FINDING})
        self.assertEqual(len(log.events), 1)


if __name__ == "__main__":
    unittest.main()
