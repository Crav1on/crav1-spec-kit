"""link-to-spec (link-notes): write-back, cards, endings, park, the sort, and the event fold.

Since 2.0.0-alpha.31 the fixture is a 2.0 spec: a slice.created for the slug and the template's status line.
Its open questions are question.opened events with by-id answer.matched, never spec lines. Synthetic names only.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.cards import card_problems
from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.lines import one_x_lines_unchanged, strip_owned
from crav1_2.link_to_spec import _backed, link_to_spec
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import init_repo, append_events, read_events, rebuild_views
from crav1_2.schema import origin_problem, validate_event
from crav1_2.spec_views import STATUS_LINK
from crav1_2.view_run import view_word

from support import SOT, SPECS, V2, VIEWS, make_2_0_spec, note_event, open_question, remove, temp_dir, ulid_n


SLUG = "person-b-feed"
NOTE = "2026-11-25-outbound-channel"
ALERT = "Who gets the certificate-expiry alert, and how early?"
WINDOW = "Which window does person B use for the weekly file?"
OUTBOUND = (
    "The outbound messaging channel is agreed long term, likely before go-live, "
    "and is not built in this slice."
)
SPEC = f"""# Person B feed

## Problem

The weekly file to person B has no named window.

## Acceptance criteria

- AC1: The feed to person B stays on the existing secure channel.

## Constraints
- The feed to person B runs over the existing secure channel.
- Security S2: inbound calls are accepted only from listed private networks.

{STATUS_LINK}
"""
PLAN_MD = """# Plan: person-b-feed

## Approach

1. Keep the feed on the current channel. (T1)

## Linter

ruff

## Risks
"""
TASKS = """# Tasks

- [ ] T1 Keep the feed (spec: AC1)
"""
QUOTE = "Agreed long term, likely before go-live, not in this slice."
ALERT_QUOTE = "The certificate expiry alert goes to person A two weeks before it lapses."
WINDOW_QUOTE = "Person B uses the Monday window for the weekly file."


def _passages():
    return [
        {
            "id": "p-001",
            "kind": "session",
            "who": "person A",
            "quote": QUOTE,
            "weak": "verbal",
            "label": "finding",
        },
        {
            "id": "p-002",
            "kind": "session",
            "who": "person A",
            "quote": ALERT_QUOTE,
            "label": "answer",
            "answers": ALERT,
        },
        {
            "id": "p-003",
            "kind": "session",
            "who": "person A",
            "quote": WINDOW_QUOTE,
            "label": "answer",
            "answers": WINDOW,
        },
    ]


def _event(n, kind, data, minute):
    return validate_event({
        "v": 1,
        "id": ulid_n(n),
        "at": f"2026-11-25T11:{minute:02d}:00+01:00",
        "by": "engine",
        "run": "s-0001",
        "type": kind,
        "data": data,
    })


class Repo(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        init_repo(self.root)
        folder = self.root / SPECS / SLUG
        folder.mkdir(parents=True)
        (folder / "plan.md").write_text(PLAN_MD, encoding="utf-8")
        (folder / "tasks.md").write_text(TASKS, encoding="utf-8")
        (self.root / "readme.md").write_text("person B feed\n", encoding="utf-8")
        note = note_event(1, passage_list=_passages(), kinds=["session"], title="Outbound")
        append_events(self.root, [validate_event(note)])
        self.slice = make_2_0_spec(self.root, SLUG, SPEC, "Person B feed")
        # The open questions are events, each matched by a passage of the note (by id).
        self.alert = open_question(self.root, self.slice, ALERT, 2, match=(NOTE, "p-002"))
        self.window = open_question(self.root, self.slice, WINDOW, 3, match=(NOTE, "p-003"))

    def questions(self):
        return fold_events(read_events(self.root))["questions"]

    def spec_path(self):
        return self.root / SPECS / SLUG / "spec.md"

    def tasks_path(self):
        return self.root / SPECS / SLUG / "tasks.md"

    def finder(self, items):
        return {"at": "2026-11-26T13:31:00+01:00", "finder": {"items": items}}

    def silent(self, **over):
        row = {
            "status": "silent",
            "note": NOTE,
            "passages": ["p-001"],
            "impact": 3,
            "uncertainty": 2,
            "holds": ["T1"],
            "section": "Constraints",
            "text": OUTBOUND,
            "who": "person A",
        }
        row.update(over)
        return row

    def low(self, text, **over):
        row = {
            "status": "vague",
            "note": NOTE,
            "passages": ["p-001"],
            "impact": 1,
            "uncertainty": 1,
            "holds": [],
            "section": "Constraints",
            "text": text,
            "who": "person A",
        }
        row.update(over)
        return row

    def drive(self, items, words):
        spec, logged = self.spec_path().read_text(encoding="utf-8"), len(read_events(self.root))
        result = link_to_spec(self.root, [SLUG], self.finder(items))
        for word in words:
            if result.get("ending"):
                break
            result = link_to_spec(self.root, word.split(), {})
        if not result.get("ending") and "\nCard: Write these " in result["card_text"]:
            # Answering from the batch card ends on the closing yes that lists every write (C003); nothing before it.
            self.assertFalse(result["wrote"])
            self.assertEqual(self.spec_path().read_text(encoding="utf-8"), spec)
            self.assertEqual(len(read_events(self.root)), logged)
            result = link_to_spec(self.root, ["yes"], {})
        return result

    def snapshot(self):
        found = {}
        for path in self.root.rglob("*"):
            if path.is_file():
                found[path.relative_to(self.root).as_posix()] = path.read_bytes()
        return found


def _status(root: Path) -> str:
    """The spec's generated status page, after a view run."""
    view_word(root)
    return (root / SPECS / SLUG / "status.md").read_text(encoding="utf-8")


class WriteBack(Repo):
    def test_check_5_item_lines_and_answers_close_in_the_log(self):
        before_spec = self.spec_path().read_text(encoding="utf-8")
        before_tasks = self.tasks_path().read_bytes()
        other = self.snapshot()
        result = self.drive(
            [self.silent(), self.low("The weekly file can wait.")],
            ["add-pointer", "accept-all", "close-all"],
        )
        self.assertTrue(result["wrote"])
        after = self.spec_path().read_text(encoding="utf-8")
        self.assertTrue(one_x_lines_unchanged(before_spec, after))
        self.assertEqual(strip_owned(before_spec), strip_owned(after))
        self.assertIn("[src: F-", after)
        self.assertIn("[asm: A-", after)
        # Answers close the questions in the log (2.0.0-alpha.31): no Answered line, no question in the spec.
        self.assertNotIn("Answered:", after)
        self.assertNotIn("Open questions", after)
        self.assertIn(STATUS_LINK, after.splitlines())
        self.assertIn(f"Full source: {SOT}/facts.md#F-", after)
        self.assertNotIn("**New:**", after)
        self.assertNotIn("\nNext:", "\n" + result["ending"])
        for line in after.splitlines():
            if "crav1-2:item" not in line or line.lstrip().startswith("- Blocks:"):  # kit-name literal: the stored item mark
                continue
            tags = sum(token in line for token in ("[src:", "[dec:", "[asm:"))
            if line.lstrip().startswith("- ") and "Blocks:" not in line:
                self.assertEqual(tags, 1, line)
        self.assertEqual(self.tasks_path().read_bytes(), before_tasks)
        questions = self.questions()
        self.assertEqual(questions[self.alert]["status"], "answered")
        self.assertEqual(questions[self.window]["status"], "answered")
        self.assertIn(ALERT_QUOTE, questions[self.alert]["answer"])
        answered = [event for event in result["events"] if event["type"] == "question.answered"]
        self.assertEqual(len(answered), 2)
        self.assertTrue(all(event["data"]["refs"] for event in answered), "each answer cites its fact")
        status = _status(self.root)
        self.assertIn("## Answered questions", status)
        self.assertIn(ALERT_QUOTE, status.split("## Answered questions", 1)[1])
        self.assertNotIn(ALERT_QUOTE, self.spec_path().read_text(encoding="utf-8"))
        for rel, data in other.items():
            if rel.startswith((f"{SOT}/", f"{VIEWS}/", f"{PROJECT_DIR}/", f"{SPECS}/")) or rel.startswith(".git/"):
                continue
            self.assertEqual((self.root / rel).read_bytes(), data, rel)

    def test_close_all_pick_some_and_skip(self):
        picked = self.drive([self.silent(holds=[])], ["add-pointer", "pick-some 2"])
        self.assertTrue(picked["wrote"])
        text = self.spec_path().read_text(encoding="utf-8")
        self.assertNotIn(WINDOW_QUOTE, text)
        self.assertNotIn("Answered:", text)
        questions = self.questions()
        self.assertEqual(questions[self.window]["status"], "answered")
        self.assertIn(WINDOW_QUOTE, questions[self.window]["answer"])
        self.assertEqual(questions[self.alert]["status"], "open")

    def test_skip_leaves_the_question_open_and_a_later_run_does_not_ask_again(self):
        skipped = self.drive([self.silent(holds=[])], ["add-pointer", "skip"])
        self.assertTrue(skipped["wrote"])
        text = self.spec_path().read_text(encoding="utf-8")
        self.assertNotIn("Answered:", text)
        self.assertEqual({rec["status"] for rec in self.questions().values()}, {"open"})
        again = link_to_spec(self.root, [SLUG], {})
        self.assertFalse(again["needs_finder"])
        self.assertEqual(again["card_text"], "")
        self.assertTrue(again["ending"].startswith("Run next:"))
        forced = link_to_spec(self.root, [SLUG, f"note-{NOTE}"], {})
        self.assertTrue(forced["needs_finder"])

    def test_assumption_batch_and_must_stays_a_source_item(self):
        must = "The feed MUST stay on the current channel."
        preview = link_to_spec(self.root, [SLUG, "dry-run"], self.finder([
            self.low("The weekly file can wait."),
            self.low("The Monday window can slip by one hour."),
            self.low(must),
        ]))
        questions = [card.split("Card: ", 1)[-1].splitlines()[0] for card in preview["cards"]]
        self.assertTrue(any(line.startswith("These ") and "assumptions" in line for line in questions))
        self.assertTrue(any("vague gap" in line for line in questions))
        self.assertNotIn("MUST", "\n".join(
            card for card in preview["cards"] if "assumptions" in card
        ))
        result = self.drive([
            self.low("The weekly file can wait."),
            self.low("The Monday window can slip by one hour."),
            self.low(must),
        ], ["use-proposed", "change-some 1", "skip"])
        text = self.spec_path().read_text(encoding="utf-8")
        self.assertIn("The weekly file can wait. [asm:", text)
        self.assertNotIn("The Monday window can slip", text)
        self.assertIn(f"{must} [src:", text)
        self.assertNotIn(f"{must} [asm:", text)
        for event in result["events"]:
            if event["type"] != "item.linked":
                continue
            self.assertIsNone(origin_problem(event["data"]["origin"], event["data"]["refs"]))
            if "MUST" in event["data"]["text"]:
                self.assertNotEqual(event["data"]["origin"], "asm")

    def test_question_becomes_event_not_spec_line(self):
        before = self.tasks_path().read_text(encoding="utf-8")
        before_spec = self.spec_path().read_text(encoding="utf-8")
        text = "Can person B's static address be listed without breaking Security S2?"
        result = self.drive([
            {
                "status": "conflicting",
                "note": NOTE,
                "passages": ["p-001"],
                "impact": 2,
                "uncertainty": 2,
                "holds": ["T1"],
                "section": "Constraints",
                "text": text,
                "who": "person A",
            },
        ], ["ask-owner", "skip"])
        self.assertTrue(result["wrote"])
        # The spec and the tasks file are untouched: no question line, no Blocks line, no Waits on line.
        self.assertEqual(self.spec_path().read_text(encoding="utf-8"), before_spec)
        self.assertEqual(self.tasks_path().read_text(encoding="utf-8"), before)
        opened = [event for event in result["events"] if event["type"] == "question.opened"]
        self.assertEqual(len(opened), 1)
        self.assertEqual(opened[0]["data"]["text"], text)
        self.assertEqual(opened[0]["data"]["slice"], self.slice)
        self.assertFalse([event for event in result["events"] if event["type"] == "item.linked"])
        decision = next(event for event in result["events"] if event["type"] == "decision.recorded")
        self.assertEqual(decision["data"]["affects"], ["T1"], "the task it holds is in the decision")
        status = _status(self.root)
        self.assertIn(text, status.split("## Open questions", 1)[1].split("## Answered questions", 1)[0])
        self.assertEqual(result["todo_candidates"], [{"text": f"Get an answer from person A: {text}", "spec": SLUG}])


class Cards(Repo):
    def test_check_6_every_card_and_a_missing_fact(self):
        dry = link_to_spec(self.root, [SLUG, "dry-run"], self.finder([
            self.silent(),
            self.low("The weekly file can wait."),
        ]))
        self.assertGreaterEqual(len(dry["cards"]), 2)
        self.assertTrue(any("These 2 open questions have answers in the SoT" in card for card in dry["cards"]))
        shown = link_to_spec(self.root, [SLUG], self.finder([self.silent(), self.low("The weekly file can wait.")]))
        plan = json.loads((self.root / PROJECT_DIR /"sessions" / f"{shown['session']}.json").read_text(encoding="utf-8"))
        for card in plan["payload"]["plan"]["cards"]:
            self.assertEqual(card_problems(card["card"]), [])
            options = card["card"]["options"]
            self.assertTrue(2 <= len(options) <= 4)
            for option in options:
                self.assertTrue(option["impact"].strip())
                self.assertTrue(option["undo"].strip())
            self.assertIn("`skip`", card["card_text"])
            if card["card"]["recommended"]:
                self.assertTrue(card["card"]["facts"])
                self.assertIn("(Recommended)", card["card_text"])
        bare = _backed("What should the spec do with this silent gap?", [
            {"word": "add-pointer", "impact": "Write the line.", "undo": "Unlink it."},
            {"word": "leave-out", "impact": "Write nothing.", "undo": "Run it again."},
        ], "add-pointer", [], "person A", "No cited passage backs a recommendation for this gap.")
        self.assertIsNone(bare["recommended"])
        self.assertEqual(card_problems(bare), [])
        self.assertIn("person A could give it", bare["missing_fact"])
        from crav1_2.link_to_spec import _render
        rendered = _render(bare, "Proposed: a line")
        self.assertIn("Missing fact:", rendered)
        self.assertIn("could give it", rendered)
        self.assertNotIn("Recommended", rendered)
        self.assertTrue(card_problems({
            "question": "q",
            "options": bare["options"],
            "recommended": "add-pointer",
            "facts": [],
        }))


class Ending(Repo):
    def test_check_7_run_next_and_no_bookkeeping_card(self):
        opened = link_to_spec(self.root, [SLUG], self.finder([self.silent(holds=[])]))
        self.assertIsNone(opened["ending"])
        self.assertIn("Card:", opened["card_text"])
        self.assertNotIn("Run next:", opened["card_text"])
        self.assertNotIn("edit the file", opened["card_text"].lower())
        step = link_to_spec(self.root, ["add-pointer"], {})
        self.assertIsNone(step["ending"])
        self.assertIn("open questions have answers in the SoT", step["card_text"])
        closing = link_to_spec(self.root, ["skip"], {})
        self.assertIsNone(closing["ending"])  # the closing yes comes before the ending (C003)
        self.assertFalse(closing["wrote"])
        self.assertIn("\nCard: Write these ", closing["card_text"])
        done = link_to_spec(self.root, ["yes"], {})
        self.assertTrue(done["ending"].startswith("Run next:"))
        self.assertLessEqual(sum(line.startswith("Also recorded:") for line in done["ending"].splitlines()), 1)
        self.assertFalse(any(line.startswith("Next:") for line in done["ending"].splitlines()))
        self.assertNotIn("edit ", done["ending"].lower())


class Park(Repo):
    def test_check_8_resume_in_a_fresh_process(self):
        before = self.snapshot()
        parked = link_to_spec(self.root, [SLUG, "park"], self.finder([self.silent(holds=[])]))
        self.assertEqual(parked["parked"], parked["session"])
        self.assertIn("Card:", parked["card_text"])
        self.assertFalse(parked["wrote"])
        after_park = self.snapshot()
        for rel, data in before.items():
            self.assertEqual(after_park[rel], data, rel)
        self.assertTrue((self.root / PROJECT_DIR /"sessions" / f"{parked['session']}.json").is_file())
        with self.assertRaises(EngineError) as caught:
            link_to_spec(self.root, ["add-pointer"], {})
        self.assertIn("parked", caught.exception.message)
        fresh = _fresh(self.root, "resume")
        self.assertEqual(fresh["card_text"], parked["card_text"])
        self.assertFalse(fresh["wrote"])
        advanced = _fresh(self.root, "resume", "add-pointer")
        self.assertFalse(advanced["wrote"])
        self.assertIn("open questions have answers in the SoT", advanced["card_text"])
        closing = _fresh(self.root, "resume", "skip")
        self.assertFalse(closing["wrote"])  # the closing yes comes first (C003)
        self.assertIn("\nCard: Write these ", closing["card_text"])
        self.assertNotIn("crav1-2:item", self.spec_path().read_text(encoding="utf-8"))  # kit-name literal: the stored item mark
        written = _fresh(self.root, "resume", "yes")
        self.assertTrue(written["wrote"])
        self.assertTrue(written["ending"].startswith("Run next:"))
        self.assertIn("crav1-2:item", self.spec_path().read_text(encoding="utf-8"))  # kit-name literal: the stored item mark

    def test_dry_run_writes_nothing(self):
        before = self.snapshot()
        dry = link_to_spec(self.root, [SLUG, "dry-run"], self.finder([
            self.silent(), self.low("The weekly file can wait."),
        ]))
        self.assertTrue(dry["dry_run"])
        self.assertFalse(dry["wrote"])
        self.assertTrue(dry["cards"])
        self.assertTrue(dry["proposed_items"])
        self.assertEqual(dry["events"], [])
        self.assertIsNone(dry["ending"])
        self.assertEqual(self.snapshot(), before)
        cli = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "crav1_2", "link-to-spec", SLUG, "dry-run", "repo", str(self.root)],
            input=json.dumps(self.finder([self.silent(holds=[])])),
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONPATH": str(V2)},
        )
        self.assertEqual(cli.returncode, 0, cli.stderr)
        body = json.loads(cli.stdout)
        self.assertTrue(body["dry_run"])
        self.assertEqual(self.snapshot(), before)


class Views(Repo):
    def test_check_9_sot_rebuilds_from_the_log(self):
        self.drive([self.silent(), self.low("The weekly file can wait.")], ["add-pointer", "accept-all", "close-all"])
        # The SoT pages and the generated dashboards both rebuild from the log alone.
        folders = (self.root / SOT, self.root / VIEWS)

        def pages():
            return {path.relative_to(self.root).as_posix(): path.read_bytes()
                    for folder in folders for path in folder.rglob("*.md")}

        before = pages()
        self.assertTrue(before)
        self.assertTrue(any(rel.startswith(f"{SOT}/") for rel in before))
        for folder in folders:
            for path in folder.rglob("*.md"):
                path.unlink()
        rebuild_views(self.root)
        self.assertEqual(before, pages())

    def test_two_streams_fold_the_same_in_any_order(self):
        self.drive([self.silent(holds=[])], ["add-pointer", "close-all"])
        left = read_events(self.root)
        right = [
            validate_event(note_event(
                40,
                note="2026-11-26-weekly-window",
                title="Weekly window",
                date="2026-11-26",
                passage_list=[{
                    "id": "p-001", "kind": "chat", "who": "person B",
                    "quote": "The window is Monday.",
                }],
            )),
            _event(41, "note.read", {"note": "2026-11-26-weekly-window", "spec": SLUG}, 41),
        ]
        right[1]["at"] = "2026-11-26T18:00:00+01:00"
        right[1]["run"] = "s-0041"
        right[1] = validate_event(right[1])
        master = random.Random(20261126)
        base = json.dumps(fold_events(left + right), sort_keys=True)
        for trial in range(12):
            rng = random.Random(master.randrange(2**32))
            shuffled = list(left + right)
            rng.shuffle(shuffled)
            folded = json.dumps(fold_events(shuffled), sort_keys=True)
            self.assertEqual(base, folded, f"trial {trial}")
            self.assertEqual(base, json.dumps(fold_events(right + left), sort_keys=True))


class Guard(Repo):
    def test_a_1x_mark_is_refused_and_words_are_checked(self):
        with self.assertRaises(EngineError) as caught:
            link_to_spec(self.root, [SLUG], self.finder([self.silent(text="**New:** the channel moved")]))
        self.assertIn("1.x mark", caught.exception.message)
        # No slug is the sort over every 2.0 spec (2.0.0-alpha.31), not a refusal.
        sort = link_to_spec(self.root, [], {})
        self.assertTrue(sort["needs_finder"])
        self.assertEqual(sort["finder_input"]["mode"], "sort")
        with self.assertRaises(EngineError):
            link_to_spec(self.root, [SLUG, "none", f"note-{NOTE}"], {})
        with self.assertRaises(EngineError):
            link_to_spec(self.root, [SLUG, "resume", "park"], self.finder([self.silent()]))
        weekly = "# Weekly file\n\n## Constraints\n- The window is unnamed.\n\n" + STATUS_LINK + "\n"
        make_2_0_spec(self.root, "weekly-file", weekly)
        other = self.root / SPECS / "weekly-file"
        covered = link_to_spec(self.root, ["weekly-file"], {
            "at": "2026-11-26T13:31:00+01:00",
            "finder": {"items": [{"status": "covered", "note": NOTE, "passages": ["p-001"]}]},
        })
        self.assertEqual(
            covered["ending"],
            "Run next: nothing needed; the spec already covers this note.\n",
        )
        self.assertNotIn("Also recorded:", covered["ending"])
        self.assertEqual((other / "spec.md").read_text(encoding="utf-8"), weekly)
        kinds = {event["type"] for event in covered["events"]}
        self.assertIn("fact.cited", kinds)
        self.assertIn("note.read", kinds)

    def test_link_notes_refuses_1x_spec_folder(self):
        old = self.root / SPECS / "old-feed"
        old.mkdir(parents=True)
        one_x = "# Old feed\n\n## Constraints\n- The window is unnamed.\n\n## Open questions\n- Who signs off?\n"
        (old / "spec.md").write_text(one_x, encoding="utf-8")
        before = self.snapshot()
        for payload in ({}, self.finder([self.silent(holds=[], spec="old-feed")])):
            with self.assertRaises(EngineError) as caught:
                link_to_spec(self.root, ["old-feed"], payload)
            self.assertIn("1.x spec folder", caught.exception.message)
            self.assertIn("the log has no slice", caught.exception.message)
            self.assertIn("new-spec", caught.exception.message)
        # A slice in the log is not enough: the spec must keep the template's status line.
        make_2_0_spec(self.root, "old-feed", one_x + "\n" + STATUS_LINK + "\n")
        (old / "spec.md").write_text(one_x, encoding="utf-8")
        with self.assertRaises(EngineError) as status:
            link_to_spec(self.root, ["old-feed"], {})
        self.assertIn("has no status line", status.exception.message)
        self.assertEqual((old / "spec.md").read_text(encoding="utf-8"), one_x)
        # The sort never offers a 1.x folder, and a finder item cannot name one.
        sort = link_to_spec(self.root, [], {})
        self.assertEqual([row["spec"] for row in sort["finder_input"]["specs"]], [SLUG])
        with self.assertRaises(EngineError) as named:
            link_to_spec(self.root, [], self.finder([self.silent(holds=[], spec="old-feed")]))
        self.assertIn("not a 2.0 spec", named.exception.message)
        self.assertEqual(before[f"{SPECS}/{SLUG}/spec.md"], self.spec_path().read_bytes())


class Sort(Repo):
    """link-notes with no slug (2.0.0-alpha.31): the finder sorts each item onto a 2.0 spec; one card."""

    OTHER = "expiry-alert"
    OTHER_SPEC = ("# Expiry alert\n\n## Problem\n\nNobody hears that the certificate lapses.\n\n## Constraints\n\n-\n\n"
                  + STATUS_LINK + "\n")

    def setUp(self):
        super().setUp()
        make_2_0_spec(self.root, self.OTHER, self.OTHER_SPEC, "Expiry alert")
        for n, (note, quote) in enumerate((("2026-11-26-weekly-window", "Person B sends the file on Mondays."),
                                           ("2026-11-27-expiry", "The alert goes out two weeks before expiry.")),
                                          start=20):
            append_events(self.root, [validate_event(note_event(
                n, note=note, title=note[11:], date=note[:10], kinds=["chat"],
                passage_list=[{"id": "p-001", "kind": "chat", "who": "person A", "quote": quote}]))])

    def sorted_items(self):
        return [
            self.silent(holds=[], spec=SLUG),
            self.silent(holds=[], spec=SLUG, note="2026-11-26-weekly-window",
                        text="Person B sends the weekly file on Mondays.", impact=2),
            self.silent(holds=[], spec=self.OTHER, note="2026-11-27-expiry",
                        text="The alert goes out two weeks before the certificate expires."),
        ]

    def test_three_notes_sorted_onto_two_specs_with_one_card(self):
        packet = link_to_spec(self.root, [], {})
        self.assertTrue(packet["needs_finder"])
        self.assertEqual(len(packet["notes"]), 3)
        self.assertEqual(sorted(row["spec"] for row in packet["finder_input"]["specs"]), [self.OTHER, SLUG])
        # park and resume keep working in the sort.
        parked = link_to_spec(self.root, ["park"], self.finder(self.sorted_items()))
        self.assertTrue(parked["parked"])
        self.assertIn("Card: Sort these 3 lines onto 2 specs?", parked["card_text"])
        self.assertIn(f"{self.OTHER} · Constraints:", parked["card_text"])
        done = link_to_spec(self.root, ["resume", "accept-all"], {})
        self.assertTrue(done["wrote"], "one card covers the whole sort")
        asked = [event for event in done["events"] if event["type"] == "card.asked"]
        self.assertEqual(len(asked), 1)
        self.assertIn(OUTBOUND, self.spec_path().read_text(encoding="utf-8"))
        self.assertIn("Person B sends the weekly file on Mondays.", self.spec_path().read_text(encoding="utf-8"))
        other = (self.root / SPECS / self.OTHER / "spec.md").read_text(encoding="utf-8")
        self.assertIn("The alert goes out two weeks before the certificate expires. [src: F-", other)
        self.assertNotIn(OUTBOUND, other)
        linked = {event["data"]["spec"] for event in done["events"] if event["type"] == "item.linked"}
        self.assertEqual(linked, {SLUG, self.OTHER})
        self.assertIn(f"on {self.OTHER}, {SLUG}", done["ending"])
        # Rerunning reads only unread notes: the first note still has matched answers waiting on its spec.
        again = link_to_spec(self.root, [], {})
        self.assertEqual([row["note"] for row in again["notes"]], [NOTE])
        reads = {(event["data"]["note"], event["data"]["spec"]) for event in read_events(self.root)
                 if event["type"] == "note.read"}
        self.assertNotIn((NOTE, SLUG), reads)
        self.assertIn((NOTE, self.OTHER), reads)
        self.assertIn(("2026-11-27-expiry", SLUG), reads)

    def test_item_without_spec_is_left_for_new_spec(self):
        lonely = "Payroll needs a calendar of pay dates."
        items = [self.silent(holds=[], spec=SLUG),
                 self.silent(holds=[], spec=None, note="2026-11-27-expiry", text=lonely)]
        before_other = (self.root / SPECS / self.OTHER / "spec.md").read_bytes()
        dry = link_to_spec(self.root, ["dry-run"], self.finder(items))
        self.assertEqual(len(dry["cards"]), 1)
        self.assertNotIn(lonely, dry["cards"][0])
        self.assertEqual([row["text"] for row in dry["for_new_spec"]], [lonely])
        opened = link_to_spec(self.root, [], self.finder(items))
        done = link_to_spec(self.root, ["accept-all"], {})
        self.assertTrue(done["wrote"])
        self.assertNotIn(lonely, self.spec_path().read_text(encoding="utf-8"))
        self.assertEqual((self.root / SPECS / self.OTHER / "spec.md").read_bytes(), before_other)
        self.assertNotIn(lonely, json.dumps([event["data"] for event in done["events"]]))
        self.assertEqual(done["for_new_spec"], [{"note": "2026-11-27-expiry", "passages": ["p-001"], "text": lonely}])
        self.assertTrue(done["ending"].startswith("Run next:"))
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}spec new-spec <slug>`", done["ending"])
        self.assertEqual(sum(line.startswith("Also recorded:") for line in done["ending"].splitlines()), 1)
        self.assertIn("Card:", opened["card_text"])
        # Only the left item: no card, nothing written into a spec, the same offer.
        only = link_to_spec(self.root, [f"note-2026-11-27-expiry"], self.finder([items[1]]))
        self.assertFalse(only["cards"])
        self.assertIn("new-spec", only["ending"])
        self.assertEqual((self.root / SPECS / self.OTHER / "spec.md").read_bytes(), before_other)


class FinderShape(Repo):
    def test_note_prefix_is_a_note_id(self):
        opened = link_to_spec(self.root, [SLUG], self.finder([self.silent(note=f"note-{NOTE}")]))
        self.assertIn("Card:", opened["card_text"])
        self.assertIsNone(opened["ending"])
        with self.assertRaises(EngineError) as caught:
            link_to_spec(self.root, [SLUG], self.finder([self.silent(note="note-not-a-date")]))
        self.assertIn("a finder item needs a note id", caught.exception.message)

    def test_covered_dry_run_returns_an_ending(self):
        make_2_0_spec(self.root, "weekly-file", "# Weekly file\n\n## Constraints\n- The window is unnamed.\n")
        before = self.snapshot()
        dry = link_to_spec(self.root, ["weekly-file", "dry-run"], {
            "at": "2026-11-26T13:31:00+01:00",
            "finder": {"items": [{"status": "covered", "note": f"note-{NOTE}", "passages": ["p-001"]}]},
        })
        self.assertTrue(dry["dry_run"])
        self.assertFalse(dry["wrote"])
        self.assertEqual(dry["cards"], [])
        self.assertEqual(
            dry["ending"],
            "Run next: nothing needed; the spec already covers this note.\n",
        )
        self.assertFalse(any(line.startswith("Next:") for line in dry["ending"].splitlines()))
        self.assertEqual(self.snapshot(), before)

    # 2.0.0-alpha.9 replaced the file-based finder input (finder_files) with a script result.
    # The agent's output contract, from "Return one JSON object" to the end, is frozen. 2.0.0-alpha.31 adds `spec`
    # per item (the sort) and points see-also at the spec's open questions from the log.
    # 2.0.0-alpha.48 (1.4): only the sample label in the example changed (person B); the shape is the same.
    CONTRACT_SHA = "f391d7cb14ea3567"

    def test_finder_input_is_a_short_script_result(self):
        extra = "\n## Payroll calendar\n\nThe payroll calendar lists pay dates for the year.\n"
        self.spec_path().write_text(SPEC + extra, encoding="utf-8")
        packet = link_to_spec(self.root, [SLUG], {})
        self.assertTrue(packet["needs_finder"])
        self.assertNotIn("finder_files", packet)
        self.assertNotIn("spec_markdown", packet)
        finder = packet["finder_input"]
        blob = json.dumps(finder, ensure_ascii=False)
        self.assertLess(len(blob), 4000)
        self.assertNotIn("pay dates", blob)  # a section that shares no word is a title only

        def strings(value):
            if isinstance(value, str):
                yield value
            elif isinstance(value, dict):
                for item in value.values():
                    yield from strings(item)
            elif isinstance(value, list):
                for item in value:
                    yield from strings(item)

        self.assertFalse([text for text in strings(finder) if "\n" in text], "no file body, only single lines")
        spec_lines = {line.strip() for line in (SPEC + extra).splitlines()}
        for row in finder["candidates"]:
            self.assertTrue(row["reason"])
            if row["line"] is None and row["quote"] is not None:
                # An open question is an event, not a spec line (2.0.0-alpha.31): the candidate quotes its text.
                self.assertIn(row["quote"], (ALERT, WINDOW))
            elif row["quote"] is not None:
                self.assertIn(row["quote"], spec_lines, "a candidate quotes one spec line as it is")
        self.assertEqual([row["text"] for row in finder["open_questions"]], [ALERT, WINDOW])
        self.assertNotIn("Open questions", finder["sections"]["spec.md"])
        self.assertEqual(finder["counts"]["passages"], 3)
        self.assertEqual(finder["counts"]["open_tasks"], 1)
        self.assertEqual([row["id"] for row in finder["open_tasks"]], ["T1"])
        self.assertIn("Constraints", finder["sections"]["spec.md"])
        self.assertIn("Risks", finder["sections"]["plan.md"])
        self.assertEqual([q["kind"] for q in finder["open_questions"]], ["none", "none"])
        quotes = [passage["quote"] for note in finder["notes"] for passage in note["passages"]]
        self.assertIn(QUOTE, quotes)
        answered = [row for row in finder["candidates"] if row["passage"] == "p-002"]
        self.assertTrue(any(row["reason"].startswith("answers this open question") for row in answered))
        silent = [row for row in finder["candidates"] if row["passage"] == "p-001"]
        self.assertEqual(silent[0]["reason"], "no spec line shares its words")

    def test_model_use_is_recorded_next_to_wrote(self):
        packet = link_to_spec(self.root, [SLUG], {})
        keys = list(packet)
        self.assertEqual(keys[keys.index("wrote") + 1], "model_use")
        use = packet["model_use"]
        self.assertEqual(use["raw_files"], 0, "the link command hands the model no file")
        self.assertEqual(use["echo"], 0)
        self.assertEqual(use["judgment"], 0)
        self.assertGreater(use["script_result"], 0)
        self.assertEqual(use["estimate"], "characters / 4, rounded up")
        body = {key: value for key, value in packet.items() if key != "model_use"}
        self.assertEqual(use["script_result"], (len(json.dumps(body, ensure_ascii=False, separators=(",", ":"))) + 3) // 4)
        finder = self.finder([self.silent(holds=[])])
        shown = link_to_spec(self.root, [SLUG], finder)
        self.assertEqual(shown["model_use"]["raw_files"], 0)
        self.assertEqual(shown["model_use"]["judgment"],
                         (len(json.dumps(finder["finder"], ensure_ascii=False, separators=(",", ":"))) + 3) // 4)
        self.assertGreater(shown["model_use"]["echo"], 0)

    def test_raw_files_counts_files_a_reply_hands_over(self):
        from crav1_2.measure import measured
        spec = self.spec_path()
        old_style = measured({"wrote": False, "finder_files": {"spec": str(spec)}})
        self.assertEqual(old_style["model_use"]["raw_files"], (len(spec.read_text(encoding="utf-8")) + 3) // 4)
        self.assertGreater(old_style["model_use"]["raw_files"], 0)

    def test_the_agent_contract_is_unchanged(self):
        import hashlib
        agent = (V2 / "agents" / f"{kit_names.SKILL_PREFIX}gap-finder-agent.md").read_text(encoding="utf-8")
        # The read text folded into link-notes.md in 2.0.0-alpha.31.
        read = (V2 / "skills" / f"{kit_names.SKILL_PREFIX}spec" / "references" / "link-notes.md").read_text(encoding="utf-8")
        tail = agent[agent.index("Return one JSON object and no other text."):]
        self.assertEqual(hashlib.sha256(tail.encode("utf-8")).hexdigest()[:16], self.CONTRACT_SHA)
        self.assertIn("YYYY-MM-DD-slug", agent)
        self.assertIn('"spec": "person-b-feed"', agent)
        self.assertIn("send `null`", agent)
        self.assertNotIn("1.x spec", agent)
        self.assertIn("Do not write the `note-` prefix", agent)
        self.assertIn("`finder_input`", agent)
        self.assertNotIn("Read each path", agent)
        self.assertIn("finder_input", read)
        self.assertNotIn("finder_files", read)

    def test_holds_must_name_a_task_in_tasks_md(self):
        with self.assertRaises(EngineError) as caught:
            link_to_spec(self.root, [SLUG], self.finder([self.silent(holds=["T99"])]))
        self.assertIn("holds names T99", str(caught.exception))


def _fresh(root: Path, *words) -> dict:
    code = (
        "import json,sys\n"
        "from pathlib import Path\n"
        "from crav1_2.link_to_spec import link_to_spec\n"
        "root = Path(sys.argv[1])\n"
        "print(json.dumps(link_to_spec(root, sys.argv[2:], {})))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code, str(root), *words],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(V2)},
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stderr or proc.stdout)
    return json.loads(proc.stdout)


if __name__ == "__main__":
    unittest.main()
