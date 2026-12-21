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
from crav1_2.paths import EVENT_LOGS, NOTE_SLUG, STARTER_JSON, note_rel
from support import SOT
from test_add_show import body_of
from test_starter_apply import SECRET, SmallRepo, git

OPS = f"# Ops\nThe pipeline deploys nightly.\nDB_PASSWORD={SECRET}\n"


def events_of(root) -> list[dict]:
    return load_jsonl((root / EVENT_LOGS[0]).read_text(encoding="utf-8"))


def state_of(root) -> dict:
    return fold_events(events_of(root))


def stored_copies(root) -> list[str]:
    """Every stored copy as ``<note id>/<file>``: a file flat in a note folder, beside note.md (2.0.0-alpha.25)."""
    base = root / SOT
    if not base.is_dir():
        return []
    return sorted(path.relative_to(base).as_posix() for path in base.glob("*/*")
                  if path.is_file() and NOTE_SLUG.fullmatch(path.parent.name) and path.name != "note.md")


def record_of(root) -> dict:
    return json.loads((root / STARTER_JSON).read_text(encoding="utf-8"))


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
        self.assertEqual(stored_copies(self.root), [])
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


GUIDE = "# Guide\nRun the sample.\nThe sample runs nightly.\n"


class Reruns(SmallRepo):
    """Bug 2: a rerun applies or reports a changed or malformed know block and a late secret? answer."""

    FILES = {"docs/guide.md": GUIDE.encode(), "docs/ops.md": OPS.encode()}

    def payload(self, know=None, **over) -> dict:
        know = know if know is not None else [{"heading": "Running", "body": "One command runs it.", "cites": [0]}]
        data = {"paths": ["docs"], "date": "2026-12-14",
                "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}],
                "notes": [{"slug": "guide", "title": "Guide", "kinds": ["document"],
                           "passages": [{"kind": "document", "who": "guide", "quote": "Run the sample."}],
                           "know": know},
                          {"slug": "ops", "title": "Ops", "kinds": ["document"],
                           "passages": [{"kind": "document", "who": "ops page",
                                         "quote": "The pipeline deploys nightly."}]}]}
        data.update(over)
        return data

    def setUp(self):
        super().setUp()
        self.assertTrue(body_of(self.apply("yes", payload=self.payload()))["wrote"])
        self.first = len(events_of(self.root))

    def test_a_changed_know_block_replaces_the_earlier_one_in_the_same_note(self):
        changed = self.payload(know=[{"heading": "Running", "body": "Two commands run it.", "cites": [0]}])
        preview = body_of(self.apply(payload=changed))
        self.assertIn("Note 2026-12-14-guide (in the log; the yes adds to it): Guide, 1 know block replaced",
                      preview["text"])
        self.assertNotIn("guide-2", preview["text"])
        body_of(self.apply("yes", payload=changed))
        added = events_of(self.root)[self.first:]
        self.assertEqual([event["type"] for event in added], ["note.extended"])
        self.assertEqual(added[0]["data"]["know_replaced"], ["Running"])
        note = state_of(self.root)["notes"]["2026-12-14-guide"]
        self.assertEqual([(block["heading"], block["body"], block["cites"]) for block in note["know"]],
                         [("Running", "Two commands run it.", ["p-001"])])
        page = (self.root / note_rel("2026-12-14-guide")).read_text(encoding="utf-8")
        self.assertIn("Two commands run it.", page)
        self.assertNotIn("One command runs it.", page)
        # The same plan again writes nothing.
        again = body_of(self.apply("yes", payload=changed))
        self.assertFalse(again["wrote"])
        self.assertEqual(len(events_of(self.root)), self.first + 1)

    def test_a_new_know_block_is_added_and_a_malformed_one_is_refused(self):
        more = self.payload(know=[{"heading": "Running", "body": "One command runs it.", "cites": [0]},
                                  {"heading": "Schedule", "body": "Nightly."}])
        self.assertIn("1 know block added", body_of(self.apply(payload=more))["text"])
        broken = self.payload(know=[{"heading": "Running"}])
        for words in ((), ("yes",)):
            refused = self.apply(*words, payload=broken)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("Refused: the know block 1 in note guide has no body (it needs heading and body).",
                          refused.stderr)
        self.assertEqual(len(events_of(self.root)), self.first)

    def test_a_late_secret_answer_is_asked_again_and_written(self):
        plain = body_of(self.apply(payload=self.payload()))
        self.assertIn("1. secret? at docs/ops.md L3", plain["text"])
        self.assertIn("no answer: the file is cited instead", plain["text"])
        answered = self.payload(answers={"1": "secret"})
        preview = body_of(self.apply(payload=answered))
        self.assertIn("1. secret? at docs/ops.md L3", preview["text"])
        self.assertIn("answer: secret", preview["text"])
        body_of(self.apply("yes", payload=answered))
        copies = [rel for rel in stored_copies(self.root) if rel.endswith("/ops.md")]
        # The copy goes to the note already in the log (2.0.0-alpha.20 bug 3), not to a second ops note.
        self.assertEqual(copies, ["2026-12-14-ops/ops.md"])
        self.assertNotIn("note.added", [event["type"] for event in events_of(self.root)[self.first:]])
        text = (self.root / SOT / copies[0]).read_text(encoding="utf-8")
        self.assertIn("DB_PASSWORD=[redacted: secret]", text)
        self.assertNotIn(SECRET, text)

    def test_an_answer_with_no_item_is_said(self):
        preview = body_of(self.apply(payload=self.payload(answers={"1": "secret", "7": "secret"})))
        self.assertIn("Not applied:\n- answer 7: no item 7 in this plan; nothing is done with it", preview["text"])


class VerdictChange(SmallRepo):
    """Bug 3: a verdict change on a rerun adds the copy to the note that cites the file, never a duplicate."""

    FILES = {"docs/guide.md": GUIDE.encode(), "src/app.py": b'print("ok")\n'}

    def payload(self, verdicts=None) -> dict:
        return {"paths": ["."], "date": "2026-12-14", "verdicts": verdicts or [],
                "notes": [{"slug": "guide", "title": "Guide", "kinds": ["document"],
                           "passages": [{"path": "docs/guide.md", "lines": "L2", "quote": "Run the sample."}],
                           "know": [{"heading": "Running", "body": "One command runs it.", "cites": [0]}]}]}

    def test_cite_to_store_adds_the_copy_to_the_note_and_points_its_passage_at_it(self):
        body_of(self.apply("yes", payload=self.payload()))
        first = len(events_of(self.root))
        self.assertEqual(stored_copies(self.root), [])
        store = self.payload([{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}])
        preview = body_of(self.apply(payload=store))
        self.assertIn("- docs/: store, 1 file, documents a reader needs", preview["text"])
        self.assertIn("Note 2026-12-14-guide (in the log; the yes adds to it): Guide, 1 stored copy, 1 passage now "
                      "pointing at the copy", preview["text"])
        self.assertNotIn("guide-2", preview["text"])
        done = body_of(self.apply("yes", payload=store))
        self.assertIn("Added to the note in the log: 2026-12-14-guide", done["text"])
        self.assertEqual(stored_copies(self.root), ["2026-12-14-guide/guide.md"])
        copy = note_rel("2026-12-14-guide", "guide.md")
        added = events_of(self.root)[first:]
        self.assertEqual([event["type"] for event in added], ["note.extended"])
        self.assertEqual(added[0]["data"]["files"], ["guide.md"])
        self.assertEqual(added[0]["data"]["located"], {"p-001": {"copy": copy, "lines": "L2-L2"}})
        [passage] = state_of(self.root)["notes"]["2026-12-14-guide"]["passage_list"]
        self.assertEqual(passage["copy"], copy)
        page = (self.root / note_rel("2026-12-14-guide")).read_text(encoding="utf-8")
        self.assertIn("Originals: guide.md", page)
        self.assertEqual([(row["path"], row["copy"]) for row in record_of(self.root)["stored"]],
                         [("docs/guide.md", copy)])
        again = body_of(self.apply("yes", payload=store))
        self.assertFalse(again["wrote"])
        self.assertEqual(len(events_of(self.root)), first + 1)


if __name__ == "__main__":
    unittest.main()
