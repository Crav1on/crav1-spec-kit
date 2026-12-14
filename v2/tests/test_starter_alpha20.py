"""The starter fixes of 2.0.0-alpha.20: cited-instead passages, reruns, verdict changes, the Bearer rule, the
redact list on stored copies, links inside quotes and the small items.

Synthetic fixtures built in the test; parties as roles; no binary committed; a secret is assembled at run time.
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.paths import EVENT_LOGS
from test_add_show import body_of
from test_starter_apply import SECRET, SmallRepo, git

OPS = f"# Ops\nThe pipeline deploys nightly.\nDB_PASSWORD={SECRET}\n"


def events_of(root) -> list[dict]:
    return load_jsonl((root / EVENT_LOGS[0]).read_text(encoding="utf-8"))


def state_of(root) -> dict:
    return fold_events(events_of(root))


class CitedInstead(SmallRepo):
    """Bug 1: a passage of a file that ends up cited instead keeps its location and gets its fact."""

    FILES = {"docs/ops.md": OPS.encode()}
    PAYLOAD = {"paths": ["docs"], "date": "2026-12-14",
               "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}],
               "notes": [{"slug": "ops", "title": "Ops", "kinds": ["document"],
                          "passages": [{"kind": "document", "who": "ops page",
                                        "quote": "The pipeline deploys nightly."}]}]}

    def test_a_store_downgraded_by_an_unanswered_secret_item_keeps_repo_path_lines_and_commit(self):
        preview = body_of(self.apply(payload=self.PAYLOAD))
        self.assertIn("docs/ops.md: store, cited instead: 1 secret? item with no answer", preview["text"])
        done = body_of(self.apply("yes", payload=self.PAYLOAD))
        self.assertTrue(done["wrote"])
        self.assertEqual(self.stored(), [])
        state = state_of(self.root)
        [note] = state["notes"].values()
        [passage] = note["passage_list"]
        self.assertEqual((passage["path"], passage["lines"]), ("docs/ops.md", "L2-L2"))
        self.assertTrue(passage.get("repo"))
        full = git(self.root, "rev-parse", "HEAD").strip()
        self.assertEqual(passage.get("commit"), full)
        added = next(event for event in events_of(self.root) if event["type"] == "note.added")
        self.assertEqual(added["data"]["located"][passage["id"]], {"commit": full, "repo": passage["repo"]})
        facts = [event["data"] for event in events_of(self.root) if event["type"] == "fact.cited"]
        self.assertEqual([(fact["passage"], fact["quote"]) for fact in facts],
                         [(passage["id"], "The pipeline deploys nightly.")])
        self.assertNotIn(SECRET, json.dumps(events_of(self.root)))


if __name__ == "__main__":
    unittest.main()
