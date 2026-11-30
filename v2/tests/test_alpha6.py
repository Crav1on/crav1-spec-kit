"""Kit 2.0.0-alpha.6: readable references, scenarios, and todos.

Synthetic names only: contoso, partner B, person A.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.ending import render_held
from crav1_2.link_to_spec import link_to_spec
from crav1_2.refs import Names, bare_codes, code_of, names_for, ref, short, spec_names, task_names
from crav1_2.repo import append_events, init_repo, read_events
from crav1_2.schema import validate_event
from crav1_2.show_sot import show_sot

from support import V2, note_event, remove, temp_dir, ulid_n

SLUG = "contoso-portal"
NOTE = "2026-11-25-outbound-channel"
QUOTE = "Agreed long term, likely before go-live, not in this slice."
SPEC = """# Contoso portal

## Problem

Person A cannot sign in to the contoso portal.

## Acceptance criteria

- AC1: Person A signs in with a work account.
- [ ] Failure case: a locked account sees a plain message.
- The page MUST NOT store the password.
- The sign-in page loads within 2 seconds.

## Constraints

- C2: Approval from person A before go-live.
- The feed to partner B runs over the existing secure channel.

## Open questions
- Who gets the certificate-expiry alert, and how early?
  - Blocks: none
"""
TASKS = """# Tasks

- [ ] T1 Keep the feed (spec: AC1)
- [ ] T3 Add login page (spec: AC1)
"""


def run_cli(repo, *args, stdin=None):
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
        cwd=repo,
        input=stdin,
        text=True,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(V2)},
    )


def body_of(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


class Project(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        init_repo(self.root)
        folder = self.root / "docs" / "specs" / SLUG
        folder.mkdir(parents=True)
        (folder / "spec.md").write_text(SPEC, encoding="utf-8")
        (folder / "tasks.md").write_text(TASKS, encoding="utf-8")
        (folder / "plan.md").write_text("# Plan\n\n## Approach\n\n1. Keep the feed. (T1)\n", encoding="utf-8")

    def spec_path(self):
        return self.root / "docs" / "specs" / SLUG / "spec.md"


class ReadableRefs(Project):
    def test_name_first_then_code(self):
        task = ref("Add login page", "T3")
        constraint = ref("Approval from person A", "C2")
        self.assertEqual(f"{task} waits on {constraint}", "Add login page (T3) waits on Approval from person A (C2)")
        self.assertEqual(short("The outbound messaging channel is agreed long term", "F-0001"), "The outbound messaging channel is agreed… (F-0001)")
        self.assertEqual(ref("", "T9"), "Unnamed task (T9)")
        self.assertEqual(ref("Keep the feed (T1)", "T1"), "Keep the feed (T1)")
        self.assertEqual(short(None, "A-0002"), "Unnamed assumption (A-0002)")

    def test_codes_stay_typeable(self):
        self.assertEqual(code_of("T3"), "T3")
        self.assertEqual(code_of("t3"), "T3")
        self.assertEqual(code_of("Add login page (T3)"), "T3")
        self.assertEqual(code_of("Approval from person A (C2)"), "C2")
        self.assertEqual(code_of("Contoso sign-in (AC4)"), "AC4")
        self.assertIsNone(code_of("Add login page"))

    def test_bare_code_finder(self):
        self.assertEqual(bare_codes("Add login page (T3) waits on Approval from person A (C2)"), [])
        self.assertEqual(bare_codes("holds T3"), ["T3"])
        self.assertEqual(bare_codes("Run `/crav1-2-todo close td-ab12cd`"), [])
        self.assertEqual(bare_codes('<a id="p-001"></a>"Quote" (p-001)'), [])
        self.assertEqual(bare_codes("Card: C-0001"), ["C-0001"])

    def test_names_come_from_tasks_spec_and_log(self):
        self.assertEqual(task_names(TASKS), {"T1": "Keep the feed", "T3": "Add login page"})
        found = spec_names(SPEC)
        self.assertEqual(found["C2"], "Approval from person A before go-live")
        self.assertEqual(found["AC1"], "Person A signs in with a work account")
        names = names_for(self.root, spec=SLUG)
        self.assertEqual(names.ref("T3"), "Add login page (T3)")
        self.assertEqual(names.refs(["T1", "T3"]), "Keep the feed (T1), Add login page (T3)")
        self.assertEqual(Names().refs([]), "none")

    def test_held_ending_names_the_task(self):
        text = render_held([{
            "spec": SLUG, "question": "Who signs off?", "tasks": ["T3"],
            "task_names": {"T3": "Add login page"},
        }])
        self.assertIn("holds Add login page (T3).", text)
        self.assertEqual(bare_codes(text), [])

    def _note(self):
        passages = [{"id": "p-001", "kind": "chat", "who": "person A", "quote": QUOTE}]
        append_events(self.root, [validate_event(note_event(1, passage_list=passages, title="Outbound channel"))])

    def test_link_cards_endings_and_views_have_no_bare_code(self):
        self._note()
        finder = {"at": "2026-11-26T13:31:00+01:00", "finder": {"items": [{
            "status": "conflicting",
            "note": NOTE,
            "passages": ["p-001"],
            "impact": 2,
            "uncertainty": 2,
            "holds": ["Add login page (T3)"],
            "section": "Constraints",
            "text": "Can partner B's static address be listed before go-live?",
            "who": "person A",
        }]}}
        opened = link_to_spec(self.root, [SLUG], finder)
        card = opened["card_text"]
        self.assertIn("holds Add login page (T3)", card)
        self.assertIn("Why: Agreed long term, likely before go-live… (F-0001) is cited in the note", card)
        self.assertEqual(bare_codes(card), [], card)
        done = link_to_spec(self.root, ["ask-owner"], {})
        self.assertTrue(done["wrote"])
        self.assertEqual(bare_codes(done["ending"]), [], done["ending"])
        self.assertRegex(done["ending"], r"Also recorded: items .+ \(I-0001\)")
        tasks = (self.root / "docs" / "specs" / SLUG / "tasks.md").read_text(encoding="utf-8")
        self.assertRegex(tasks, r"Waits on: Can partner B's static address be… \(D-\d{4}\)")
        for word in ("none", "facts", "decisions", "assumptions", "about-partner"):
            text = show_sot(self.root, [word])["text"]
            self.assertEqual(bare_codes(text), [], f"{word}: {text}")
        decisions = show_sot(self.root, ["decisions"])["text"]
        self.assertIn("Affects:", decisions)
        self.assertIn("Add login page (T3)", decisions)
        note = (self.root / "sot" / NOTE / "note.md").read_text(encoding="utf-8")
        self.assertIn(f'"{QUOTE}" (p-001)', note)

    def test_add_to_sot_ending_and_keep_card(self):
        payload = {
            "title": "Contoso sign-in",
            "date": "2026-11-26",
            "slug": "contoso-sign-in",
            "added_by": "Alex Example",
            "extractor": {"passages": [{"kind": "fact", "who": "person A", "quote": "The portal keeps the work account."}]},
        }
        written = body_of(run_cli(self.root, "add-to-sot", "fact", stdin=json.dumps(payload)))
        self.assertIn("Also recorded: note Contoso sign-in (2026-11-26-contoso-sign-in).", written["ending"])
        self.assertEqual(bare_codes(written["ending"]), [], written["ending"])

    def test_lint_messages_name_the_item(self):
        from crav1_2.lint import lint_events

        self._note()
        fact = validate_event({
            "v": 1, "id": ulid_n(9), "at": "2026-11-25T12:00:00+01:00", "by": "engine", "run": "s-0002",
            "type": "fact.cited",
            "data": {"fact": "F-0009", "note": NOTE, "passage": "p-404", "quote": QUOTE, "weak": None},
        })
        findings = lint_events(read_events(self.root) + [fact], self.root)
        self.assertTrue(findings)
        for row in findings:
            self.assertEqual(bare_codes(row["message"]), [], row["message"])
        self.assertEqual(findings[0]["id"], "F-0009")


SWEDISH = """# Kontoso-portalen

## Acceptanskriterier

- Sidan MÅSTE visa ett enkelt felmeddelande.

### AC1: Person A loggar in med ett jobbkonto
Given ett jobbkonto för person A
When person A loggar in
Then visas startsidan

### AC2: Ett låst konto
Givet ett låst konto
När person A loggar in
Så visas ett meddelande
"""


class Scenarios(Project):
    def test_template_has_scenarios_rules_and_limits(self):
        from crav1_2.scenarios import TEMPLATE, parse_spec, lint_scenarios, spec_template

        text = spec_template()
        parsed = parse_spec(text)
        self.assertEqual([item.id for item in parsed["scenarios"]], ["AC1", "AC2"])
        self.assertEqual([row["kind"] for row in parsed["statements"]], ["rule", "limit"])
        outline = parsed["scenarios"][1]
        self.assertEqual(outline.examples["header"], ["state", "message"])
        self.assertEqual(len(outline.examples["rows"]), 2)
        self.assertEqual(lint_scenarios(text), [])
        printed = body_of(run_cli(self.root, "spec-template"))
        self.assertEqual(printed["text"], text)
        from install import payloads

        listed = [rel for rel, _data in payloads(V2)]
        self.assertIn(".crav1-2/engine/crav1_2/templates/spec.md", listed)
        self.assertTrue(TEMPLATE.is_file())

    def test_parser_reads_ids_steps_and_keeps_english_keywords(self):
        from crav1_2.scenarios import lint_scenarios, parse_spec, ready_check_rows

        parsed = parse_spec(SWEDISH)
        first = parsed["scenarios"][0].as_dict()
        self.assertEqual(first["id"], "AC1")
        self.assertEqual(first["name"], "Person A loggar in med ett jobbkonto")
        self.assertEqual([step["keyword"] for step in first["steps"]], ["Given", "When", "Then"])
        self.assertEqual(parsed["statements"][0]["kind"], "rule")
        findings = lint_scenarios(SWEDISH, "kontoso")
        codes = {row["code"] for row in findings}
        self.assertIn("scenario-keyword", codes)
        self.assertTrue(all(row.get("id") != "AC1" for row in findings), findings)
        self.assertTrue(any("Keywords stay English" in row["message"] for row in findings))
        rows = ready_check_rows(SWEDISH)
        self.assertEqual([row["id"] for row in rows], ["AC1", "AC2"])
        self.assertTrue(all(row["test"] is None for row in rows))

    def test_lint_flags_duplicate_and_missing_ids(self):
        from crav1_2.scenarios import lint_scenarios

        text = (
            "# Contoso portal\n\n## Acceptance checks\n\n- AC1: Person A signs in.\n\n"
            "### AC1: Person A signs out\nGiven a signed-in person A\nWhen person A signs out\nThen the start page shows\n\n"
            "### Partner B reads the feed\nGiven a feed\nWhen partner B reads it\nThen the rows show\n\n"
            "Given a loose step\n\n"
            "### AC3: Wrong order\nThen it shows\nWhen it runs\nGiven a start\n\n"
            "### AC4: Data\nGiven a <kind> account\nWhen person A signs in\nThen it says <result>\n\n"
            "Examples:\n| kind | result |\n| --- | --- |\n| locked |\n"
        )
        findings = lint_scenarios(text, SLUG)
        codes = [row["code"] for row in findings]
        self.assertEqual(codes.count("scenario-id-duplicate"), 1)
        self.assertEqual(codes.count("scenario-id-missing"), 2)
        self.assertIn("scenario-steps", codes)
        self.assertIn("scenario-examples", codes)
        duplicate = next(row for row in findings if row["code"] == "scenario-id-duplicate")
        self.assertEqual(duplicate["id"], "AC1")
        self.assertIn("Person A signs out (AC1)", duplicate["message"])
        for row in findings:
            self.assertEqual(bare_codes(row["message"]), [], row["message"])
        (self.spec_path()).write_text(text, encoding="utf-8")
        linted = run_cli(self.root, "lint")
        self.assertEqual(linted.returncode, 1)
        self.assertIn("scenario-id-duplicate", linted.stdout)

    def _proposals(self):
        return {"proposals": [
            {
                "check": 1,
                "name": "Person A signs in with a work account",
                "given": ["a work account for person A"],
                "when": ["person A signs in"],
                "then": ["the contoso portal shows the start page"],
            },
            {
                "check": 2,
                "name": "A blocked account sees why",
                "given": ["a work account that is <state>"],
                "when": ["person A signs in"],
                "then": ["the page says <message>"],
                "examples": {"header": ["state", "message"], "rows": [["locked", "Your account is locked"], ["expired", "Your password has expired"]]},
            },
        ]}

    def test_listing_offers_only_behaviour_checks(self):
        from crav1_2.scenarios import scenarios_command

        listing = scenarios_command(self.root, [SLUG], {})
        self.assertTrue(listing["needs_proposal"])
        self.assertEqual([row["kind"] for row in listing["statements"]], ["behaviour", "behaviour", "rule", "limit"])
        self.assertIn("1. Person A signs in with a work account (AC1)", listing["text"])
        self.assertEqual(bare_codes(listing["text"]), [], listing["text"])
        with self.assertRaises(Exception) as caught:
            scenarios_command(self.root, [SLUG], {"proposals": [{
                "check": 3, "name": "No password", "given": ["x"], "when": ["y"], "then": ["z"],
            }]})
        self.assertIn("MUST rules and limits stay plain statements", str(caught.exception))

    def test_card_then_convert_all_keeps_other_lines(self):
        from crav1_2.lines import one_x_lines_unchanged
        from crav1_2.scenarios import lint_scenarios, parse_spec, scenarios_command

        before = self.spec_path().read_bytes()
        card = scenarios_command(self.root, [SLUG, "dry-run"], self._proposals())
        self.assertTrue(card["dry_run"])
        self.assertEqual(self.spec_path().read_bytes(), before)
        self.assertIsNone(card["card"]["recommended"])
        self.assertIn("Missing fact:", card["card_text"])
        words = [option["word"] for option in card["card"]["options"]]
        self.assertEqual(words, ["convert-all", "pick-some", "skip"])
        self.assertIn("### AC2: A blocked account sees why", card["card_text"])
        self.assertEqual(bare_codes(card["card_text"]), [], card["card_text"])
        stale = dict(self._proposals(), spec_hash="0" * 16)
        with self.assertRaises(Exception):
            scenarios_command(self.root, [SLUG, "convert-all"], stale)
        self.assertEqual(self.spec_path().read_bytes(), before)
        done = scenarios_command(self.root, [SLUG, "convert-all"], dict(self._proposals(), spec_hash=card["spec_hash"]))
        self.assertTrue(done["wrote"])
        after = self.spec_path().read_text(encoding="utf-8")
        parsed = parse_spec(after)
        self.assertEqual([item.id for item in parsed["scenarios"]], ["AC1", "AC2"])
        self.assertEqual(lint_scenarios(after), [])
        self.assertNotIn("- AC1: Person A signs in", after)
        self.assertIn("- The page MUST NOT store the password.", after)
        self.assertIn("- The sign-in page loads within 2 seconds.", after)
        self.assertIn("Examples:\n| state | message |\n| --- | --- |\n| locked | Your account is locked |", after)
        old_lines = before.decode("utf-8").splitlines()
        kept = [line for line in old_lines if not line.startswith(("- AC1:", "- [ ] Failure case"))]
        self.assertEqual([line for line in after.splitlines() if line in kept and line.strip()], [line for line in kept if line.strip()])
        self.assertFalse(one_x_lines_unchanged(before.decode("utf-8"), after))
        self.assertTrue(done["ending"].startswith("Run next:"))
        self.assertIn("`/crav1-tighten-spec contoso-portal`", done["ending"])
        self.assertEqual(done["ending"].count("Also recorded:"), 1)
        self.assertEqual(bare_codes(done["ending"]), [], done["ending"])
        again = scenarios_command(self.root, [SLUG], {})
        self.assertFalse(again["needs_proposal"])

    def test_pick_some_and_skip_over_the_cli(self):
        card = body_of(run_cli(self.root, "scenarios", SLUG, stdin=json.dumps(self._proposals())))
        before = self.spec_path().read_bytes()
        skipped = body_of(run_cli(self.root, "scenarios", SLUG, "skip", stdin=json.dumps(dict(self._proposals(), spec_hash=card["spec_hash"]))))
        self.assertFalse(skipped["wrote"])
        self.assertEqual(self.spec_path().read_bytes(), before)
        picked = body_of(run_cli(
            self.root, "scenarios", SLUG, "pick-some", "2",
            stdin=json.dumps(dict(self._proposals(), spec_hash=card["spec_hash"])),
        ))
        self.assertTrue(picked["wrote"])
        after = self.spec_path().read_text(encoding="utf-8")
        self.assertIn("- AC1: Person A signs in with a work account.", after)
        self.assertIn("### AC2: A blocked account sees why", after)
        refused = run_cli(self.root, "scenarios", SLUG, "--yes")
        self.assertEqual(refused.returncode, 2)


if __name__ == "__main__":
    unittest.main()
