"""The spec lifecycle (2.0.0-alpha.32): slice.parked, slice.resumed and slice.retired, folded into a slice state.

Synthetic names only.
"""

from __future__ import annotations

import subprocess
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import spec_lifecycle as sl
from crav1_2.errors import EngineError, SchemaError
from crav1_2.fold import fold_events
from crav1_2.names import PROJECT_DIR
from crav1_2.schema import validate_event
from crav1_2.ulid import encode

from support import SOT, SPECS, remove, snapshot, temp_dir, ulid_n


def iid(kind: str, n: int) -> str:
    return f"{kind}_{encode(1_800_000_000_000 + n, 7 * n + 3)}"


FEED, STORE = iid("slice", 1), iid("slice", 2)
NOTE = "2026-12-11-feed-notes"


class Log:
    def __init__(self):
        self.n = 100
        self.last = None
        self.events: list[dict] = []

    def add(self, kind: str, data: dict) -> dict:
        self.n += 1
        event = validate_event({"v": 1, "id": ulid_n(self.n), "after": self.last,
                                "at": f"2026-12-09T00:{self.n - 100:02d}:00Z", "by": "engine", "for": "person A",
                                "type": kind, "data": data})
        self.last = event["id"]
        self.events.append(event)
        return event

    def state(self) -> dict:
        return fold_events(self.events)


def two_specs() -> Log:
    log = Log()
    log.add("slice.created", {"slice": FEED, "slug": "feed-intake", "label": "Feed intake"})
    log.add("slice.created", {"slice": STORE, "slug": "feed-store", "label": "Feed store"})
    return log


class Fold(unittest.TestCase):
    def test_park_resume_retire_fold_to_state(self):
        log = two_specs()
        self.assertEqual(sl.state_of(log.state(), "feed-intake"), "active")
        log.add("slice.parked", {"slice": FEED, "why": "Waiting for person A."})
        state = log.state()
        self.assertEqual(sl.state_of(state, "feed-intake"), "parked")
        self.assertFalse(sl.is_active(state, "feed-intake"))
        self.assertTrue(sl.is_active(state, "feed-store"))
        self.assertEqual(sl.state_line(state, "feed-intake"), "State: parked since 2026-12-09: Waiting for person A.")
        log.add("slice.resumed", {"slice": FEED})
        self.assertTrue(sl.is_active(log.state(), "feed-intake"))
        self.assertIsNone(sl.state_line(log.state(), "feed-intake"))
        log.add("slice.retired", {"slice": FEED, "how": "merged", "into": STORE})
        state = log.state()
        self.assertEqual(sl.state_of(state, "feed-intake"), "retired")
        self.assertFalse(sl.is_active(state, "feed-intake"))
        self.assertEqual([rec["slug"] for rec in sl.merged_from(state, STORE)], ["feed-intake"])
        self.assertIn("merged into feed-store", sl.state_line(state, "feed-intake"))
        # A retired spec stays retired: a later park or resume does not bring it back.
        log.add("slice.resumed", {"slice": FEED})
        log.add("slice.parked", {"slice": FEED})
        self.assertEqual(sl.state_of(log.state(), "feed-intake"), "retired")

    def test_merged_requires_into(self):
        log = two_specs()
        with self.assertRaises(SchemaError) as caught:
            log.add("slice.retired", {"slice": FEED, "how": "merged"})
        self.assertIn("needs into", caught.exception.message)
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "merged", "into": FEED})
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "retired", "into": STORE})
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "dropped"})
        log.add("slice.retired", {"slice": FEED, "how": "merged", "into": STORE})

    def test_converted_requires_note(self):
        log = two_specs()
        with self.assertRaises(SchemaError) as caught:
            log.add("slice.retired", {"slice": FEED, "how": "converted"})
        self.assertIn("needs note", caught.exception.message)
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "retired", "note": NOTE})
        log.add("slice.retired", {"slice": FEED, "how": "converted", "note": NOTE})
        self.assertIn(f"converted into note {NOTE}", sl.state_line(log.state(), "feed-intake"))

    def test_old_log_without_lifecycle_events_is_all_active(self):
        log = two_specs()
        state = log.state()
        self.assertTrue(all(sl.is_active(state, slug) for slug in ("feed-intake", "feed-store", "never-made")))
        # The slice records carry no new key when no lifecycle event names them: old logs fold as before.
        self.assertEqual(set(state["slices"][FEED]), {"slice", "slug", "label", "at"})

    def test_lifecycle_before_created_keeps_its_state(self):
        log = Log()
        log.add("slice.parked", {"slice": FEED})
        log.add("slice.created", {"slice": FEED, "slug": "feed-intake", "label": "Feed intake"})
        self.assertEqual(sl.state_of(log.state(), "feed-intake"), "parked")


SENTENCE = "Person B gets the weekly file over the secure channel."


class Repo(unittest.TestCase):
    """A synthetic project with two 2.0 specs, each with one task."""

    def setUp(self):
        from crav1_2.repo import append_events, init_repo  # noqa: PLC0415
        from crav1_2.spec_new import new_spec  # noqa: PLC0415

        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        for args in (["init", "-q", "-b", "main"], ["config", "user.name", "tester"],
                     ["config", "user.email", "tester@example.com"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        init_repo(self.root)
        for slug, title in (("feed-intake", "Feed intake"), ("feed-store", "Feed store")):
            new_spec(self.root, [slug, "yes"], {"sentence": SENTENCE, "title": title})
            slice_id = self.slices()[slug]
            append_events(self.root, [{"v": 1, "id": ulid_n(len(self.events()) + 900), "at": "2026-12-20T10:00:00Z",
                                       "by": "engine", "type": "task.created",
                                       "data": {"task": iid("task", len(self.events()) + 1), "slice": slice_id,
                                                "label": f"Write the {slug} runbook"}}])

    def events(self) -> list[dict]:
        from crav1_2.repo import read_events  # noqa: PLC0415

        return read_events(self.root)

    def state(self) -> dict:
        return fold_events(self.events())

    def slices(self) -> dict[str, str]:
        from crav1_2 import view_model as vm  # noqa: PLC0415

        return {slug: rec["slice"] for slug, rec in vm.slices_by_slug(self.state()).items()}

    def word(self, *args: str) -> dict:
        from crav1_2.spec_new import spec_word  # noqa: PLC0415

        return spec_word(self.root, list(args), None)

    def views(self) -> dict[str, str]:
        from crav1_2.view_run import bodies, view_state  # noqa: PLC0415

        return bodies(view_state(self.root))


class Words(Repo):
    def test_parked_spec_skipped_by_views_and_ready_check(self):
        from crav1_2 import ready_check  # noqa: PLC0415
        from crav1_2.build_plan import build_word  # noqa: PLC0415
        from crav1_2.link_to_spec import link_to_spec  # noqa: PLC0415
        from crav1_2.verify import verify_word  # noqa: PLC0415

        before = snapshot(self.root)
        preview = self.word("park", "feed-intake", "why", "Waiting for person A")
        self.assertFalse(preview["wrote"])
        self.assertEqual(snapshot(self.root), before, "without yes nothing is written")
        self.assertIn('park-spec feed-intake why "Waiting for person A"', preview["ending"])
        done = self.word("park", "feed-intake", "why", "Waiting for person A", "yes")
        self.assertEqual(done["appended"], ["slice.parked"])
        changed = {rel for rel, data in snapshot(self.root).items() if before.get(rel) != data}
        self.assertTrue(changed and all(rel.startswith(PROJECT_DIR + "/") for rel in changed), changed)
        self.assertTrue(all(event.get("for") for event in self.events()), "every event has a for")
        views = self.views()
        ready = next(text for rel, text in views.items() if rel.endswith("/ready.md"))
        self.assertNotIn("feed-intake runbook", ready)
        self.assertIn("feed-store runbook", ready)
        features = next(text for rel, text in views.items() if rel.endswith("/features.md"))
        rows = [line for line in features.splitlines() if line.startswith("| Feed")]
        self.assertEqual([row.split(" | ")[1] for row in rows], ["feed-store", "feed-intake"], "parked sorts last")
        self.assertIn("parked since", rows[1])
        status = views[f"{SPECS}/feed-intake/status.md"]
        self.assertIn("State: parked since", status.split("## Branches")[0], "the state is at the top")
        self.assertNotIn("State:", views[f"{SPECS}/feed-store/status.md"].split("## Branches")[0])
        with mock.patch.object(ready_check, "slice_root", side_effect=AssertionError("read a spec file")):
            answer = ready_check.evaluate(self.root, "feed-intake")
        self.assertEqual(answer["result"], "parked")
        self.assertEqual(answer["can_start"], [])
        self.assertEqual(answer["read"], [f"{PROJECT_DIR}/events.jsonl"])
        self.assertIn("resume-spec feed-intake", answer["run_next"])
        # 2.0.0-alpha.34: an active spec's check reads the event log only, too.
        with mock.patch.object(ready_check, "slice_root", side_effect=AssertionError("read a spec file")):
            active = ready_check.evaluate(self.root, "feed-store")
        self.assertNotEqual(active["result"], "parked")
        self.assertEqual(active["read"], [f"{PROJECT_DIR}/events.jsonl"])
        for call in (lambda: build_word(self.root, ["next", "feed-intake"]),
                     lambda: verify_word(self.root, ["show", "feed-intake"]),
                     lambda: link_to_spec(self.root, ["feed-intake"], {})):
            with self.assertRaises(EngineError) as caught:
                call()
            self.assertIn("is parked", caught.exception.message)
            self.assertIn("resume-spec feed-intake", caught.exception.message)
        with self.assertRaises(EngineError):
            self.word("park", "feed-intake", "yes")

    def test_resume_brings_it_back(self):
        from crav1_2 import ready_check  # noqa: PLC0415

        self.word("park", "feed-intake", "yes")
        with self.assertRaises(EngineError):
            self.word("resume", "feed-store", "yes")
        done = self.word("resume", "feed-intake", "yes")
        self.assertEqual(done["appended"], ["slice.resumed"])
        self.assertTrue(sl.is_active(self.state(), "feed-intake"))
        ready = next(text for rel, text in self.views().items() if rel.endswith("/ready.md"))
        self.assertIn("feed-intake runbook", ready)
        resumed = ready_check.evaluate(self.root, "feed-intake")
        self.assertNotEqual(resumed["result"], "parked")
        self.assertIn("feed-intake runbook (T1)", resumed["text"])  # its tasks come from the log
        self.assertIn("ready-check feed-intake", done["ending"])

    def test_resume_lists_waiting_notes(self):
        from crav1_2.repo import append_events  # noqa: PLC0415

        append_events(self.root, [
            {"v": 1, "id": ulid_n(990), "at": "2026-12-20T11:00:00Z", "by": "engine", "type": "note.marked",
             "data": {"note": "2026-12-20-partner-call", "mark": "waiting_for", "value": "spec feed-intake"}},
            {"v": 1, "id": ulid_n(991), "at": "2026-12-20T11:01:00Z", "by": "engine", "type": "note.marked",
             "data": {"note": "2026-12-20-other-call", "mark": "waiting_for", "value": "feed-intake-v2"}}])
        self.word("park", "feed-intake", "yes")
        before = snapshot(self.root)
        preview = self.word("resume", "feed-intake")
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual([row["note"] for row in preview["waiting_notes"]], ["2026-12-20-partner-call"])
        done = self.word("resume", "feed-intake", "yes")
        self.assertIn("2026-12-20-partner-call", done["text"])
        self.assertIn("link-notes feed-intake note-2026-12-20-partner-call", done["ending"])
        self.assertEqual(done["appended"], ["slice.resumed"], "the notes are offered, never folded in")
        self.assertFalse([event for event in self.events() if event["type"].startswith(("passage.", "note.linked"))])

    def test_retire_lists_links_to_fix_and_deletes_nothing(self):
        other = self.root / SPECS / "feed-store" / "spec.md"
        other.write_text(other.read_text(encoding="utf-8") + "\nSee [the intake](../feed-intake/spec.md#goals).\n",
                         encoding="utf-8")
        note = self.root / SOT / "2026-12-20-design-call" / "note.md"
        note.parent.mkdir(parents=True)
        note.write_text("# Design call\n\nThe [intake spec](../../specs/feed-intake/spec.md) covers it.\n"
                        "Unrelated: [store](../../specs/feed-store/spec.md).\n", encoding="utf-8")
        before = snapshot(self.root)
        preview = self.word("retire", "feed-intake", "why", "Folded into the store")
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual([(row["file"], row["line"]) for row in preview["links_to_fix"]],
                         [(f"{SPECS}/feed-store/spec.md", len(other.read_text(encoding="utf-8").splitlines())),
                          (f"{SOT}/2026-12-20-design-call/note.md", 3)])
        done = self.word("retire", "feed-intake", "why", "Folded into the store", "yes")
        self.assertIn("Links to fix (2; this run edits none of them)", done["text"])
        after = snapshot(self.root)
        changed = {rel for rel in set(before) | set(after) if before.get(rel) != after.get(rel)}
        self.assertTrue(all(rel.startswith(PROJECT_DIR + "/") for rel in changed), changed)
        for rel, data in before.items():
            if rel.startswith(f"{SPECS}/feed-intake/"):
                self.assertEqual(after.get(rel), data, f"{rel} is unchanged")
        state = self.state()
        self.assertFalse(sl.is_active(state, "feed-intake"))
        self.assertEqual(state["slices"][self.slices()["feed-intake"]]["retired"]["how"], "retired")
        with self.assertRaises(EngineError):
            self.word("resume", "feed-intake", "yes")


class MergeConvertSteps(Repo):
    def test_merge_specs_records_into_and_keeps_both_histories(self):
        slices = self.slices()
        old_log = self.events()
        before = snapshot(self.root)
        preview = self.word("merge", "feed-intake", "into", "feed-store")
        self.assertFalse(preview["wrote"])
        self.assertIn("merge-specs feed-intake into feed-store", preview["ending"])
        self.assertEqual(snapshot(self.root), before)
        with self.assertRaises(EngineError):
            self.word("merge", "feed-intake", "into", "feed-intake", "yes")
        done = self.word("merge", "feed-intake", "into", "feed-store", "yes")
        self.assertEqual(done["appended"], ["slice.retired"])
        log = self.events()
        self.assertEqual(log[:len(old_log)], old_log, "the merged spec's events are untouched")
        last = log[-1]
        self.assertEqual(last["data"], {"slice": slices["feed-intake"], "how": "merged", "into": slices["feed-store"]})
        self.assertTrue(last.get("for"))
        state = self.state()
        self.assertFalse(sl.is_active(state, "feed-intake"))
        self.assertTrue(sl.is_active(state, "feed-store"))
        # Both histories stay: the merged spec keeps its task and its files.
        from crav1_2 import view_model as vm  # noqa: PLC0415

        self.assertEqual(len(vm.slice_tasks(state, slices["feed-intake"])), 1)
        after = snapshot(self.root)
        for rel, data in before.items():
            if rel.startswith(f"{SPECS}/"):
                self.assertEqual(after.get(rel), data, rel)
        views = self.views()
        self.assertIn("Merged from: feed-intake", views[f"{SPECS}/feed-store/status.md"])
        self.assertIn("merged into feed-store", views[f"{SPECS}/feed-intake/status.md"])
        with self.assertRaises(EngineError):
            self.word("merge", "feed-intake", "into", "feed-store", "yes")

    def test_convert_spec_writes_one_note(self):
        notes_before = {event["data"]["note"] for event in self.events() if event["type"] == "note.added"}
        spec_before = (self.root / SPECS / "feed-intake" / "spec.md").read_bytes()
        preview = self.word("convert", "feed-intake")
        self.assertFalse(preview["wrote"])
        self.assertIn(f"Problem: {SENTENCE}", preview["passages"])
        done = self.word("convert", "feed-intake", "yes")
        added = [event["data"]["note"] for event in self.events() if event["type"] == "note.added"
                 and event["data"]["note"] not in notes_before]
        self.assertEqual(added, [done["note_id"]], "one note")
        note = (self.root / SOT / done["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn(SENTENCE, note)
        retired = [event for event in self.events() if event["type"] == "slice.retired"]
        self.assertEqual([event["data"]["how"] for event in retired], ["converted"])
        self.assertEqual(retired[0]["data"]["note"], done["note_id"])
        self.assertEqual((self.root / SPECS / "feed-intake" / "spec.md").read_bytes(), spec_before)
        self.assertFalse(sl.is_active(self.state(), "feed-intake"))

    def test_split_steps_writes_steps_a_plan_can_group_by(self):
        from crav1_2.spec_steps import steps  # noqa: PLC0415

        path = self.root / SPECS / "feed-store" / "spec.md"
        body = {"steps": [{"outcome": "Person B's file arrives in the Monday window."},
                          {"outcome": "A late file is reported the same day."},
                          {"outcome": "Each file is kept for a week."}]}
        before = path.read_bytes()
        preview = spec_word_with(self.root, ["split-steps", "feed-store"], body)
        self.assertFalse(preview["wrote"])
        self.assertIn("Card: Write these 3 steps", preview["card_text"])
        self.assertEqual(path.read_bytes(), before)
        spec_word_with(self.root, ["split-steps", "feed-store", "yes"], body)
        found = steps(path.read_text(encoding="utf-8"))
        self.assertEqual([(step["id"], step["outcome"]) for step in found],
                         [("S1", "Person B's file arrives in the Monday window."),
                          ("S2", "A late file is reported the same day."), ("S3", "Each file is kept for a week.")])
        # Split S2, merge S1 and S3, keep nothing else: the ids never move, and new ones take the next number.
        again = {"steps": [{"outcome": "The file arrives and is kept for a week.", "from": ["S1", "S3"]},
                           {"outcome": "A late file is reported.", "from": ["S2"]},
                           {"outcome": "The report names the missing file.", "from": ["S2"]}]}
        done = spec_word_with(self.root, ["split-steps", "feed-store", "yes"], again)
        self.assertEqual(done["change"]["split"], ["S2"])
        self.assertEqual(done["change"]["merged"], ["S1", "S3"])
        found = steps(path.read_text(encoding="utf-8"))
        self.assertEqual([step["id"] for step in found], ["S4", "S5", "S6"])
        self.assertEqual(found[0]["from"], ["S1", "S3"])
        # A plan groups tasks by these ids: every task names one step id the spec has.
        plan = {"S4": ["T1"], "S5": ["T2"], "S6": ["T3"]}
        self.assertEqual(set(plan), {step["id"] for step in found})
        # Removing the highest step never hands its id out again.
        spec_word_with(self.root, ["split-steps", "feed-store", "yes"],
                       {"steps": [{"id": "S4", "outcome": "The file arrives and is kept for a week."},
                                  {"id": "S5", "outcome": "A late file is reported."}]})
        spec_word_with(self.root, ["split-steps", "feed-store", "yes"],
                       {"steps": [{"id": "S4", "outcome": "The file arrives and is kept for a week."},
                                  {"outcome": "The report goes to person B."}]})
        self.assertEqual([step["id"] for step in steps(path.read_text(encoding="utf-8"))], ["S4", "S7"])
        with self.assertRaises(EngineError):
            spec_word_with(self.root, ["split-steps", "feed-store", "yes"], {"steps": [{"id": "S9", "outcome": "x"}]})

    def test_split_steps_keeps_other_lines(self):
        from crav1_2.lines import one_x_lines_unchanged  # noqa: PLC0415

        path = self.root / SPECS / "feed-intake" / "spec.md"
        before = path.read_text(encoding="utf-8")
        self.assertIn("## Steps", before, "the template has the section")
        spec_word_with(self.root, ["split-steps", "feed-intake", "yes"],
                       {"steps": [{"outcome": "The file arrives."}, {"outcome": "The file is checked."}]})
        after = path.read_text(encoding="utf-8")
        self.assertTrue(one_x_lines_unchanged(before, after))
        added = [line for line in after.splitlines() if line not in before.splitlines()]
        self.assertEqual(len(added), 3, added)  # the highest-id comment and two step lines, all owned
        self.assertEqual([line for line in before.splitlines() if line not in after.splitlines()], [])
        # A spec written before the template had Steps gets the section before Constraints, heading owned.
        other = self.root / SPECS / "feed-store" / "spec.md"
        text = other.read_text(encoding="utf-8")
        start = text.index("## Steps")
        old = text[:start] + text[text.index("## Constraints"):]
        other.write_text(old, encoding="utf-8")
        spec_word_with(self.root, ["split-steps", "feed-store", "yes"], {"steps": [{"outcome": "The file arrives."}]})
        new = other.read_text(encoding="utf-8")
        self.assertTrue(one_x_lines_unchanged(old, new))
        self.assertLess(new.index("## Steps"), new.index("## Constraints"))
        from crav1_2.spec_steps import steps  # noqa: PLC0415

        self.assertEqual([step["id"] for step in steps(new)], ["S1"])
        self.word("park", "feed-store", "yes")
        with self.assertRaises(EngineError) as caught:
            spec_word_with(self.root, ["split-steps", "feed-store", "yes"], {"steps": [{"outcome": "Later."}]})
        self.assertIn("resume-spec feed-store", caught.exception.message)


def spec_word_with(root, args: list[str], payload: dict) -> dict:
    from crav1_2.spec_new import spec_word  # noqa: PLC0415

    return spec_word(root, args, payload)


class Docs(unittest.TestCase):
    def test_lifecycle_words_table_renders(self):
        # 2.0.0-alpha.49 (3.20): one Markdown table, no blank line inside it, so every word renders as a row.
        from support import V2  # noqa: PLC0415

        from crav1_2 import names  # noqa: PLC0415

        lines = (V2 / "skills" / f"{names.SKILL_PREFIX}spec" / "references" / "lifecycle.md").read_text(
            encoding="utf-8").split("\n")
        start = lines.index("| Word | Engine | What it does |")
        end = next(i for i in range(start, len(lines)) if not lines[i].startswith("|"))
        self.assertEqual(lines[end], "", "the table ends at a blank line")
        self.assertTrue(lines[end + 1] and not lines[end + 1].startswith("|"), "no table row after the blank line")
        rows = [line.split(" | ")[0].strip("| `").split(" ")[0] for line in lines[start + 2:end]]
        self.assertEqual(rows, ["park-spec", "resume-spec", "retire-spec", "merge-specs", "convert-spec",
                                "split-steps"])


if __name__ == "__main__":
    unittest.main()
