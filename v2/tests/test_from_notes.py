"""spec from-notes (2.0.0-alpha.32): captured notes and named repos become one spec per feature, one card, one
fresh worker each. The workers are replayed from from_notes_fixtures/bundle.json. Synthetic names only.
"""

from __future__ import annotations

import copy
import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import repos as rp
from crav1_2 import spec_from_notes as fn
from crav1_2.errors import EngineError
from crav1_2.paths import REPOS_JSON, guarded_write
from crav1_2.repo import append_events, init_repo, read_events
from crav1_2.spec_new import is_2_0_spec, spec_word
from crav1_2.names import SYSTEM_DIR

from support import SPECS, note_event, remove, snapshot, temp_dir

FIXTURE = json.loads((Path(__file__).parent / "from_notes_fixtures" / "bundle.json").read_text(encoding="utf-8"))
CALL, OPS = "2026-12-18-partner-call", "2026-12-19-ops-notes"
WORDS = ["from-notes", CALL, OPS, "repos", "app"]


def passages(*quotes: str) -> list[dict]:
    return [{"id": f"p-{number:03d}", "kind": "chat", "who": "person A", "quote": quote}
            for number, quote in enumerate(quotes, 1)]


class Bundle(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        for args in (["init", "-q", "-b", "main"], ["config", "user.name", "Alex Example"],
                     ["config", "user.email", "alex@example.com"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        init_repo(self.root)
        append_events(self.root, [
            note_event(1, note=CALL, date=CALL[:10], title="Partner call", passage_list=passages(
                "Partner B sends the weekly file on Monday.", "It must stay on the secure channel.",
                "Someone should hear about a late file.")),
            note_event(2, note=OPS, date=OPS[:10], title="Ops notes", passage_list=passages(
                "Files vanish after the run; keep them a week.", "A weekly report would help."))])
        for name, readme in (("app", "# App service\nTakes in partner files.\n"),
                             ("legacy", "# Legacy\nLEGACY-ONLY-TEXT\n")):
            folder = self.root / "checkouts" / name
            folder.mkdir(parents=True)
            (folder / "README.md").write_text(readme, encoding="utf-8")
            (folder / "src").mkdir()
        guarded_write(self.root, REPOS_JSON, rp.to_bytes([{"repo": "app", "location": "checkouts/app"},
                                                          {"repo": "legacy", "location": "checkouts/legacy"}]))

    def run_word(self, args: list[str], payload: dict | None = None) -> dict:
        return spec_word(self.root, args, payload)

    def proposal(self) -> dict:
        return {"proposal": copy.deepcopy(FIXTURE["proposal"])}

    def start(self) -> dict:
        return self.run_word([*WORDS, "yes"], self.proposal())

    def land(self, run: str, workers: dict) -> dict:
        return self.run_word(["from-notes", "land", run], {"workers": workers})

    def test_bundle_becomes_several_specs_with_one_card(self):
        before = snapshot(self.root)
        packet = self.run_word(WORDS)["packet"]
        self.assertEqual([note["note"] for note in packet["notes"]], [CALL, OPS])
        self.assertEqual([repo["repo"] for repo in packet["repos"]], ["app"])
        self.assertIn("src/", packet["repos"][0]["entries"])
        shown = self.run_word(WORDS, self.proposal())
        self.assertFalse(shown["wrote"])
        self.assertEqual(snapshot(self.root), before, "the packet and the card write nothing")
        card = shown["card_text"]
        self.assertEqual(card.count("Card:"), 1, "one card covers the whole bundle")
        self.assertTrue(card.startswith("Card: Start 2 specs from 2 notes and 1 repos"))
        for text in (f"note {CALL}: intent", f"note {OPS}: context", "repo app: context", "feed-intake",
                     "feed-store", "Features (later, suggested only):", "feed-report",
                     "Question: Who is told about a late file?", "1. Partner B sends one file a week.",
                     "- app (checkouts/app): feed-intake"):
            self.assertIn(text, card)
        self.assertEqual(card.count("Question:"), 1, "only the mushy slug gets a question")
        started = self.start()
        self.assertEqual(list(started["packets"]), ["feed-intake", "feed-store"], "one worker packet per v0 spec")
        self.assertEqual(started["later"], ["feed-report"])
        self.assertEqual(started["waiting"], ["feed-alerts"])
        intake = started["packets"]["feed-intake"]
        self.assertEqual([row["ref"] for row in intake["passages"]], [f"{CALL}#p-001", f"{CALL}#p-002"])
        self.assertEqual([repo["repo"] for repo in intake["repos"]], ["app"])
        self.assertEqual(intake["code"], "partial")
        page = (self.root / SYSTEM_DIR / "landscape.md").read_text(encoding="utf-8")
        self.assertIn("| app | checkouts/app | feed-intake |", page)
        self.assertIn("| Feed report | feed-report | later |  |", page)
        self.assertFalse((self.root / SPECS / "feed-intake" / "spec.md").exists(), "a spec waits for its worker")
        landed = self.land(started["run"], FIXTURE["workers"])
        self.assertEqual(landed["landed"], ["feed-intake", "feed-store"])
        self.assertIn("Suggested for later, not walked: feed-report.", landed["text"])
        self.assertIn("Waiting for an answer: feed-alerts", landed["text"])
        for slug in ("feed-intake", "feed-store"):
            self.assertTrue(is_2_0_spec(self.root, slug), slug)
        intake_spec = (self.root / SPECS / "feed-intake" / "spec.md").read_text(encoding="utf-8")
        self.assertIn(f"- Take in partner B's file in the Monday window. ([p-001](../../sot/{CALL}/note.md#p-001))",
                      intake_spec)
        self.assertIn(f"Partner B's weekly file is taken in on Monday. ([p-001](../../sot/{CALL}/note.md#p-001))",
                      intake_spec, "with no Problem line the sentence is the problem, linked to its first passage")
        store_spec = (self.root / SPECS / "feed-store" / "spec.md").read_text(encoding="utf-8")
        self.assertIn(f"Files are lost after the run today. ([p-001](../../sot/{OPS}/note.md#p-001))", store_spec)
        log = read_events(self.root)
        self.assertTrue(all(event.get("for") for event in log), "every event has a for")
        self.assertEqual(sorted(event["data"]["slug"] for event in log if event["type"] == "slice.created"),
                         ["feed-intake", "feed-store"])
        used = {(event["data"]["note"], event["data"]["value"]) for event in log if event["type"] == "note.marked"}
        self.assertEqual(used, {(CALL, "spec feed-intake"), (OPS, "spec feed-store")})
        self.assertFalse((self.root / SPECS / "feed-report").exists(), "a later spec is suggested, not written")

    def test_bad_handover_skips_only_that_spec(self):
        started = self.start()
        workers = copy.deepcopy(FIXTURE["workers"])
        workers["feed-store"]["handover"] = FIXTURE["bad_handover"]
        landed = self.land(started["run"], workers)
        self.assertEqual(landed["landed"], ["feed-intake"])
        self.assertIn("left:", landed["skipped"]["feed-store"])
        self.assertEqual(landed["pending"], ["feed-store"])
        self.assertTrue((self.root / SPECS / "feed-intake" / "spec.md").is_file())
        self.assertFalse((self.root / SPECS / "feed-store").exists(), "a bad handover writes nothing for its slug")
        self.assertNotIn("feed-store", [event["data"].get("slug") for event in read_events(self.root)])
        self.assertIn("from-notes land " + started["run"], landed["ending"])
        again = self.land(started["run"], {"feed-store": FIXTURE["workers"]["feed-store"]})
        self.assertEqual(again["landed"], ["feed-store"])
        self.assertEqual(again["pending"], [])

    def test_unnamed_checkout_never_read(self):
        seen: list[Path] = []
        real = fn.read_repo

        def spy(location: Path) -> dict:
            seen.append(location)
            return real(location)

        with mock.patch.object(fn, "read_repo", side_effect=spy):
            packet = self.run_word(WORDS)["packet"]
            self.assertEqual(seen, [(self.root / "checkouts" / "app").resolve()])
            self.assertNotIn("LEGACY-ONLY-TEXT", json.dumps(packet))
            seen.clear()
            no_repos = self.run_word(["from-notes", CALL])["packet"]
            self.assertEqual((seen, no_repos["repos"]), ([], []), "with no repo named, no checkout is read")
        with self.assertRaises(EngineError) as caught:
            self.run_word(["from-notes", CALL, "repos", "other"])
        self.assertIn("not in the client repo record", caught.exception.message)

    def test_rerun_skips_existing_specs(self):
        started = self.start()
        self.land(started["run"], FIXTURE["workers"])
        before = {slug: (self.root / SPECS / slug / "spec.md").read_bytes() for slug in ("feed-intake", "feed-store")}
        card = self.run_word(WORDS, self.proposal())["card_text"]
        self.assertIn("Features (already a spec, skipped):", card)
        rerun = self.start()
        self.assertEqual(rerun["packets"], {}, "a rerun walks no slug that has a spec")
        self.assertEqual(sorted(rerun["skipped"]), ["feed-intake", "feed-store"])
        stale = self.land(started["run"], FIXTURE["workers"])
        self.assertEqual(stale["landed"], [])
        for slug, data in before.items():
            self.assertEqual((self.root / SPECS / slug / "spec.md").read_bytes(), data)
        self.assertEqual(sum(1 for event in read_events(self.root) if event["type"] == "slice.created"), 2)


if __name__ == "__main__":
    unittest.main()
