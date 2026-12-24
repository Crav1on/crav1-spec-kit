"""Kit 2.0.0-alpha.6: readable references, scenarios, and todos.

Synthetic names only: sample-org, person B, person A.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import samples
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.ending import render_held
from crav1_2.link_to_spec import link_to_spec
from crav1_2.names import USER_DIR
from crav1_2.paths import PROJECT_DIR, TODOS_PERSONAL, TODOS_TEAM
from crav1_2.refs import Names, bare_codes, code_of, names_for, ref, short, spec_names, task_names
from crav1_2.repo import append_events, init_repo, read_events
from crav1_2.schema import validate_event
from crav1_2.show_sot import show_sot
from crav1_2.spec_views import STATUS_LINK

from support import SOT, SPECS, V2, make_2_0_spec, note_event, remove, temp_dir, ulid_n

SLUG = "sample-org-portal"
NOTE = "2026-11-25-outbound-channel"
QUOTE = "Agreed long term, likely before go-live, not in this slice."
SPEC = """# Sample-org portal

## Problem

Person A cannot sign in to the sample-org portal.

## Acceptance criteria

- AC1: Person A signs in with a work account.
- [ ] Failure case: a locked account sees a plain message.
- The page MUST NOT store the password.
- The sign-in page loads within 2 seconds.

## Constraints

- C2: Approval from person A before go-live.
- The feed to person B runs over the existing secure channel.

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
        input=stdin if stdin is not None else "",
        text=True,
        timeout=120,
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
        folder = self.root / SPECS / SLUG
        folder.mkdir(parents=True)
        # A 2.0 spec (2.0.0-alpha.31): the template's status line and a slice.created for the slug.
        self.slice = make_2_0_spec(self.root, SLUG, SPEC, "Sample-org portal")
        (folder / "tasks.md").write_text(TASKS, encoding="utf-8")
        (folder / "plan.md").write_text("# Plan\n\n## Approach\n\n1. Keep the feed. (T1)\n", encoding="utf-8")

    def spec_path(self):
        return self.root / SPECS / SLUG / "spec.md"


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
        self.assertEqual(code_of("Sample-org sign-in (AC4)"), "AC4")
        self.assertIsNone(code_of("Add login page"))

    def test_bare_code_finder(self):
        self.assertEqual(bare_codes("Add login page (T3) waits on Approval from person A (C2)"), [])
        self.assertEqual(bare_codes("holds T3"), ["T3"])
        self.assertEqual(bare_codes(f"Run `{kit_names.COMMAND_PREFIX}todo close td-ab12cd`"), [])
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

    def test_same_task_code_in_two_specs_keeps_each_name(self):
        other = self.root / SPECS / "person-b-feed"
        other.mkdir(parents=True)
        (other / "tasks.md").write_text("# Tasks\n\n- [ ] T1 Send the weekly file\n", encoding="utf-8")
        names = names_for(self.root)
        self.assertEqual(names.ref("T1"), "Unnamed task (T1)")
        self.assertEqual(names.ref("T1", SLUG), "Keep the feed (T1)")
        self.assertEqual(names.ref("T1", "person-b-feed"), "Send the weekly file (T1)")
        self.assertEqual(names.ref("T3"), "Add login page (T3)")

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
            "text": "Can person B's static address be listed before go-live?",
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
        # The question is an event on the status page (2.0.0-alpha.31): no spec item, no Waits on line.
        self.assertRegex(done["ending"], r"Also recorded: open questions Can person B's static address be… \(Q-\w{4}\)")
        tasks = (self.root / SPECS / SLUG / "tasks.md").read_text(encoding="utf-8")
        self.assertNotIn("Waits on:", tasks)
        for word in ("none", "facts", "decisions", "assumptions", "about-partner"):
            text = show_sot(self.root, [word])["text"]
            self.assertEqual(bare_codes(text), [], f"{word}: {text}")
        decisions = show_sot(self.root, ["decisions"])["text"]
        self.assertIn("Affects:", decisions)
        self.assertIn("Add login page (T3)", decisions)
        note = (self.root / SOT / NOTE / "note.md").read_text(encoding="utf-8")
        self.assertIn(f'"{QUOTE}" (p-001)', note)

    def test_add_to_sot_ending_and_keep_card(self):
        payload = {
            "title": "Sample-org sign-in",
            "date": "2026-11-26",
            "slug": "sample-org-sign-in",
            "added_by": "tester",
            "extractor": {"passages": [{"kind": "fact", "who": "person A", "quote": "The portal keeps the work account."}]},
        }
        written = body_of(run_cli(self.root, "add-to-sot", "add-fact", stdin=json.dumps(payload)))
        self.assertIn("Also recorded: note Sample-org sign-in (2026-11-26-sample-org-sign-in).", written["ending"])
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
    def test_add_scenarios_refuses_1x_spec(self):
        old = self.root / SPECS / "old-portal"
        old.mkdir(parents=True)
        (old / "spec.md").write_text(SPEC, encoding="utf-8")
        before = (old / "spec.md").read_bytes()
        refused = run_cli(self.root, "scenarios", "old-portal")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("1.x spec folder", refused.stderr)
        self.assertIn("new-spec", refused.stderr)
        self.assertEqual((old / "spec.md").read_bytes(), before)
        # The 2.0 fixture is listed, and its card words are the table's options.
        listed = body_of(run_cli(self.root, "scenarios", SLUG, stdin="{}"))
        self.assertFalse(listed["wrote"])
        from crav1_2 import words  # noqa: PLC0415
        from crav1_2.scenarios import _CARD_WORDS, _WORDS  # noqa: PLC0415

        self.assertEqual(_CARD_WORDS, {"convert-all", "pick-some", "skip"})
        self.assertEqual(_WORDS, "Words: <spec-slug>, " + ", ".join(words.word("spec", "add-scenarios").options) + ".")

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
        self.assertIn(f"{USER_DIR}/engine/crav1_2/templates/spec.md", listed)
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
            "# Sample-org portal\n\n## Acceptance checks\n\n- AC1: Person A signs in.\n\n"
            "### AC1: Person A signs out\nGiven a signed-in person A\nWhen person A signs out\nThen the start page shows\n\n"
            "### Person B reads the feed\nGiven a feed\nWhen person B reads it\nThen the rows show\n\n"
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
                "then": ["the sample-org portal shows the start page"],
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
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}spec sample-org-portal`", done["ending"])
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


def git(repo, *args):
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise AssertionError(proc.stderr or proc.stdout)
    return proc.stdout


class Todos(Project):
    def setUp(self):
        super().setUp()
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.com")

    def todo(self, *words, stdin=None):
        return body_of(run_cli(self.root, "todo", *words, stdin=json.dumps(stdin) if stdin is not None else None))

    def test_personal_is_default_gitignored_team_is_committed(self):
        personal = self.todo("add", stdin={"text": "Ask person B about the Monday window"})
        self.assertEqual(personal["todo"]["scope"], "personal")
        team = self.todo("add", "team", stdin={"text": "Check the sample-org feed window"})
        self.assertEqual(team["todo"]["scope"], "team")
        self.assertIn("(td-", team["ending"])
        self.assertEqual(bare_codes(team["ending"]), [])
        status = git(self.root, "status", "--porcelain", "-uall", PROJECT_DIR)
        self.assertIn(TODOS_TEAM, status)
        self.assertNotIn("todos.local.jsonl", status)
        self.assertIn("todos.local.jsonl", git(self.root, "check-ignore", TODOS_PERSONAL))
        self.assertIn("todos.jsonl merge=union",
                      (self.root / PROJECT_DIR / ".gitattributes").read_text(encoding="utf-8").splitlines())
        local = (self.root / TODOS_PERSONAL).read_text(encoding="utf-8")
        self.assertIn("Ask person B about the Monday window", local)
        self.assertNotIn("Check the sample-org feed window", local)
        for line in local.splitlines():
            self.assertEqual(set(json.loads(line)) >= {"id", "op", "at"}, True, line)

    def test_nothing_is_written_under_the_1x_folder(self):
        folder = self.root / ".crav1"
        folder.mkdir()
        (folder / ".gitignore").write_text("*\n", encoding="utf-8")
        self.todo("add", "team", stdin={"text": "Check the sample-org feed window"})
        self.todo("add", stdin={"text": "Read the person B thread"})
        self.assertEqual(sorted(path.name for path in folder.iterdir()), [".gitignore"])
        self.assertEqual((folder / ".gitignore").read_text(encoding="utf-8"), "*\n")
        status = git(self.root, "status", "--porcelain", "-uall", PROJECT_DIR)
        self.assertIn(TODOS_TEAM, status)
        self.assertNotIn("todos.local.jsonl", status)

    def test_team_file_never_takes_a_person_or_customer_name(self):
        append_events(self.root, [validate_event(note_event(1, passage_list=[
            {"id": "p-001", "kind": "mail", "who": "Jordan Example", "quote": QUOTE},
        ]))])
        for text in (
            "Ask Jordan Example about the window",
            "Ask Jordan about the window",
            "Mail jordan@example.com about the window",
            "Ping @jordan about the window",
            f"Ask {samples.GIT_USER} about the window",  # the git user name is a person name here
        ):
            refused = run_cli(self.root, "todo", "add", "team", stdin=json.dumps({"text": text}))
            self.assertEqual(refused.returncode, 2, text)
            self.assertIn("keep it personal", refused.stderr)
        self.assertFalse((self.root / TODOS_TEAM).exists())
        allowed = self.todo("add", "team", stdin={"text": "Ask person A and person B about the sample-org window"})
        self.assertTrue(allowed["wrote"])
        personal = self.todo("add", stdin={"text": "Ask Jordan Example about the window"})
        self.assertTrue(personal["wrote"])
        team_text = (self.root / TODOS_TEAM).read_text(encoding="utf-8")
        self.assertNotIn("Jordan", team_text)
        self.assertNotIn("Alex", team_text)
        (self.root / "readme.md").write_text("sample-org\n", encoding="utf-8")
        git(self.root, "add", "readme.md")
        git(self.root, "commit", "-q", "--author", "Mark Example <mark@example.com>", "-m", "readme")
        git(self.root, "commit", "-q", "--allow-empty", "--author", "Build Bot <bot@example.com>", "-m", "ci")
        plain = self.todo("add", "team", stdin={"text": "Mark the release and build step #1 of the sample-org feed"})
        self.assertTrue(plain["wrote"])
        self.assertNotIn("pr", plain["todo"])
        named = run_cli(self.root, "todo", "add", "team", stdin=json.dumps({"text": "Ask Mark Example about the window"}))
        self.assertEqual(named.returncode, 2)

    def test_reminders_at_session_start_and_under_endings(self):
        self.todo("add", stdin={"text": "Ask person B about the Monday window", "remind": "2026-11-20"})
        self.todo("add", stdin={"text": "Read the sample-org thread", "remind": "2099-01-01"})
        start = self.todo("reminders", "2026-11-30")
        self.assertIn("Reminders:", start["text"])
        self.assertIn("Ask person B about the Monday window (td-", start["text"])
        self.assertIn("10 days ago", start["text"])
        self.assertNotIn("sample-org thread", start["text"])
        self.assertEqual(bare_codes(start["text"]), [])
        quiet = self.todo("reminders", "2026-11-01")
        self.assertEqual(quiet["text"], "")
        for words in (["reminders"], ["list"]):
            # stdin stays open, as in an agent shell. The command must not wait on it.
            proc = subprocess.Popen(
                [sys.executable, "-X", "utf8", "-m", "crav1_2", "todo", *words],
                cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env={**os.environ, "PYTHONPATH": str(V2)},
            )
            timer = threading.Timer(60, proc.kill)
            timer.start()
            try:
                out = proc.stdout.read()
                proc.wait()
            finally:
                timer.cancel()
                proc.stdin.close()
                proc.stdout.close()
            self.assertEqual(proc.returncode, 0, words)
            self.assertIn(b'"wrote": false', out)
        listing = body_of(run_cli(self.root, "scenarios", SLUG, stdin=json.dumps({})))
        self.assertIsNone(listing["ending"])
        payload = {
            "title": "Sample-org window",
            "date": "2026-11-26",
            "slug": "sample-org-window",
            "added_by": "tester",
            "extractor": {"passages": [{"kind": "fact", "who": "person A", "quote": "The window opens on Monday."}]},
        }
        written = body_of(run_cli(self.root, "add-to-sot", "add-fact", stdin=json.dumps(payload)))
        self.assertTrue(written["ending"].startswith("Run next:"))
        self.assertIn("Reminders:\n- Ask person B about the Monday window (td-", written["ending"])
        self.assertLess(written["ending"].index("Also recorded:"), written["ending"].index("Reminders:"))
        self.assertNotRegex(written["ending"], r"(?m)^Next:")

    def test_auto_pickup_is_one_question_at_the_ending_added_on_yes(self):
        payload = {
            "title": "Sample-org window",
            "date": "2026-11-26",
            "slug": "sample-org-window",
            "added_by": "tester",
            "extractor": {"passages": [
                {"kind": "chat", "who": "person A", "quote": "The window opens on Monday."},
                {"kind": "chat", "who": "person A", "label": "todo", "quote": "Send person B the window times."},
                {"kind": "chat", "who": "person A", "label": "open", "quote": "Who owns the expiry alert?"},
            ]},
        }
        written = body_of(run_cli(self.root, "add-to-sot", "from-chat", stdin=json.dumps(payload)))
        ending = written["ending"]
        self.assertEqual(ending.count("Card:"), 1)
        self.assertIn("Card: Add 2 todos from this run to your personal list?", ending)
        self.assertIn("**Add All (Recommended)** (`add-all`)", ending)
        self.assertFalse((self.root / TODOS_PERSONAL).exists())
        pickup = written["todo_pickup"]
        self.assertEqual([row["text"] for row in pickup["todos"]], ["Send person B the window times.", "Who owns the expiry alert?"])
        added = self.todo("pickup", "pick-some", "1", stdin={"todos": pickup["todos"]})
        self.assertEqual(len(added["added"]), 1)
        local = (self.root / TODOS_PERSONAL).read_text(encoding="utf-8")
        self.assertIn("Send person B the window times.", local)
        self.assertIn('"auto":true', local)
        self.assertNotIn("Who owns the expiry alert?", local)
        again = body_of(run_cli(self.root, "add-to-sot", "from-chat", stdin=json.dumps(dict(payload, slug="sample-org-window-2"))))
        self.assertIn("Card: Add 1 todo from this run", again["ending"])
        skipped = self.todo("pickup", "skip", stdin={"todos": again["todo_pickup"]["todos"]})
        self.assertFalse(skipped["wrote"])

    def test_auto_close_on_task_tick_pr_merge_and_approval(self):
        task = self.todo("add", "team", stdin={"text": "Add login page (T3) after the review"})
        self.assertEqual(task["todo"]["task"], "T3")
        self.assertEqual(task["todo"]["spec"], SLUG)
        pr = self.todo("add", stdin={"text": "Watch PR #12 for the sample-org feed"})
        self.assertEqual(pr["todo"]["pr"], 12)
        approval = self.todo("add", stdin={"text": "Chase the go-live sign-off", "spec": SLUG, "approval": "Go-live of the sample-org portal (C2)"})
        listing = self.todo("list")
        self.assertNotIn("done:", listing["text"])
        tasks = self.root / SPECS / SLUG / "tasks.md"
        tasks.write_text(TASKS.replace("- [ ] T3", "- [x] T3"), encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "work")
        git(self.root, "checkout", "-q", "-b", "feature")
        (self.root / "readme.md").write_text("sample-org\n", encoding="utf-8")
        git(self.root, "add", "readme.md")
        git(self.root, "commit", "-q", "-m", "feature")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--no-ff", "feature", "-m", "Merge pull request #12 from sample-org/feature")
        spec = self.spec_path()
        spec.write_text(spec.read_text(encoding="utf-8") + (
            "\n## Approval needed\n\n- Go-live of the sample-org portal (C2)\n  - Person: person A\n  - Holds: T3\n"
            "  - Approved: person A, 2026-11-29, mail, \"Yes, go ahead.\" (accepted by tester 2026-11-30)\n"
        ), encoding="utf-8")
        before = (self.root / TODOS_TEAM).read_bytes()
        shown = self.todo("list")
        self.assertIn("done: task Add login page (T3) is ticked", shown["text"])
        self.assertIn("done: pull request #12 is merged", shown["text"])
        self.assertIn("done: approval Go-live of the sample-org portal (C2) is recorded", shown["text"])
        self.assertEqual((self.root / TODOS_TEAM).read_bytes(), before)
        swept = self.todo("sweep")
        self.assertEqual(sorted(swept["closed"]), sorted([task["todo"]["id"], pr["todo"]["id"], approval["todo"]["id"]]))
        closes = [json.loads(line) for line in (self.root / TODOS_TEAM).read_text(encoding="utf-8").splitlines()]
        self.assertIn({"id": task["todo"]["id"], "op": "close", "why": "task Add login page (T3) is ticked"},
                      [{key: row[key] for key in ("id", "op", "why") if key in row} for row in closes])
        self.assertEqual(self.todo("sweep")["closed"], [])

    def test_move_offer_close_reopen_and_remind(self):
        work = self.todo("add", "team", stdin={"text": "Add a retry for the person B feed", "spec": SLUG})
        ident = work["todo"]["id"]
        listing = self.todo("list")
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}misc move-todo {ident}`", listing["text"])
        card = self.todo("move", ident)
        self.assertFalse(card["wrote"])
        self.assertEqual([option["word"] for option in card["card"]["options"]], ["to-spec", "to-plan", "keep-todo"])
        self.assertIn("Missing fact:", card["card_text"])
        self.assertEqual(bare_codes(card["card_text"]), [], card["card_text"])
        kept = self.todo("move", ident, "keep-todo")
        self.assertFalse(kept["wrote"])
        moved = self.todo("move", ident, "to-spec")
        self.assertIn(f'`{kit_names.COMMAND_PREFIX}add-to-sot add-fact "Add a retry for the person B feed"`', moved["ending"])
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}spec link-notes {SLUG}`", moved["ending"])
        self.assertNotIn("Add a retry", self.spec_path().read_text(encoding="utf-8"))
        self.assertEqual(self.todo("list")["todos"][0]["status"], "moved")
        reopened = self.todo("reopen", f"Add a retry for the person B feed ({ident})")
        self.assertTrue(reopened["wrote"])
        self.todo("remind", ident, "2026-12-02")
        closed = self.todo("close", ident, stdin={"why": "the feed retries already"})
        self.assertIn(f"closed Add a retry for the person B feed ({ident})", closed["ending"])
        state = self.todo("list")["todos"][0]
        self.assertEqual((state["status"], state["remind"]), ("closed", "2026-12-02"))
        refused = run_cli(self.root, "todo", "close", "td-zzzzzz")
        self.assertEqual(refused.returncode, 2)

    def test_parallel_sessions_append_without_losing_a_line(self):
        script = (
            "import sys, json\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "from pathlib import Path\n"
            "from crav1_2.todos import add_todo\n"
            "for n in range(6):\n"
            "    add_todo(Path(sys.argv[2]), {'text': f'Session {sys.argv[3]} todo {n}'}, scope=sys.argv[4])\n"
        )
        procs = [
            subprocess.Popen([sys.executable, "-c", script, str(V2), str(self.root), str(n), "team" if n % 2 else "personal"])
            for n in range(6)
        ]
        for proc in procs:
            self.assertEqual(proc.wait(timeout=120), 0)
        from crav1_2.todos import fold, read_records

        todos = fold(read_records(self.root))
        self.assertEqual(len(todos), 36)
        for rel in (TODOS_TEAM, TODOS_PERSONAL):
            text = (self.root / rel).read_text(encoding="utf-8")
            self.assertTrue(text.endswith("\n"), rel)
            for line in text.splitlines():
                self.assertIsInstance(json.loads(line)["id"], str)

    def test_link_to_spec_offers_its_open_question_as_a_todo(self):
        append_events(self.root, [validate_event(note_event(1, passage_list=[
            {"id": "p-001", "kind": "chat", "who": "person A", "quote": QUOTE},
        ]))])
        finder = {"at": "2026-11-26T13:31:00+01:00", "finder": {"items": [{
            "status": "conflicting", "note": NOTE, "passages": ["p-001"], "impact": 2, "uncertainty": 2,
            "holds": [], "section": "Constraints", "who": "person A",
            "text": "Can person B's static address be listed before go-live?",
        }]}}
        opened = body_of(run_cli(self.root, "link-to-spec", SLUG, stdin=json.dumps(finder)))
        self.assertNotIn("todo_pickup", opened)
        done = body_of(run_cli(self.root, "link-to-spec", "ask-owner", stdin="{}"))
        self.assertIn("Card: Add 1 todo from this run to your personal list?", done["ending"])
        self.assertEqual(done["todo_pickup"]["todos"][0]["spec"], SLUG)
        self.assertIn("Get an answer from person A:", done["todo_pickup"]["todos"][0]["text"])
        self.assertNotIn("todo_candidates", done)

    def test_only_the_two_jsonl_todo_files_are_appended(self):
        from crav1_2.errors import PathGuardError
        from crav1_2.paths import guarded_todo_append, guarded_write

        line = b'{"at":"2026-11-30T10:00:00+00:00","id":"td-abcdef","op":"add","text":"x"}\n'
        for rel in (".crav1/kit.json", ".crav1/todos.md", ".crav1/.gitignore", f"{PROJECT_DIR}/events.jsonl"):
            with self.subTest(rel=rel), self.assertRaises(PathGuardError):
                guarded_todo_append(self.root, rel, line)
        for bad in (b"free text\n", b"[1, 2]\n", b'{"op": "add"}\n', b'{"id": ""}\n', line[:-1]):
            with self.subTest(bad=bad), self.assertRaises(PathGuardError):
                guarded_todo_append(self.root, TODOS_TEAM, bad)
        self.assertFalse((self.root / TODOS_TEAM).exists())
        guarded_todo_append(self.root, TODOS_TEAM, line)
        self.assertEqual((self.root / TODOS_TEAM).read_bytes(), line)
        for rel in (TODOS_TEAM, ".crav1/todos.md"):
            with self.subTest(rel=rel), self.assertRaises(PathGuardError):
                guarded_write(self.root, rel, b"# overwrite\n")


class ReviewFixes(Project):
    """Regressions for the review of this build."""

    def test_crlf_spec_keeps_every_other_line_byte_for_byte(self):
        from crav1_2.scenarios import scenarios_command

        crlf = self.spec_path().read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8")  # the 2.0 fixture
        self.spec_path().write_bytes(crlf)
        proposal = {"proposals": [{"check": 1, "name": "Person A signs in", "given": ["an account"], "when": ["person A signs in"], "then": ["the start page shows"]}]}
        card = scenarios_command(self.root, [SLUG], proposal)
        scenarios_command(self.root, [SLUG, "pick-some", "1"], dict(proposal, spec_hash=card["spec_hash"]))
        after = self.spec_path().read_bytes()
        self.assertNotIn(b"- AC1:", after)
        self.assertEqual(after.count(b"\n"), after.count(b"\r\n"))
        kept = [line for line in crlf.split(b"\r\n") if not line.startswith(b"- AC1:")]
        rest = after.split(b"\r\n")
        for line in kept:
            self.assertIn(line, rest)

    def test_continuation_lines_and_fenced_text(self):
        from crav1_2.scenarios import parse_spec, scenarios_command

        text = (
            "# Sample-org portal\n\n## Acceptance criteria\n\n"
            "- AC1: Person A sees the start page<!-- crav1-2:item I-0001 -->\n"  # kit-name literal: the stored item mark
            "- The user sees the menu\n  after sign-in\n  - and the menu is shown\n\n"
            "```text\n- literal example line\n```\n\n## Open questions\n- none\n\n" + STATUS_LINK + "\n"
        )
        self.spec_path().write_text(text, encoding="utf-8")
        parsed = parse_spec(text)
        offered = [row for row in parsed["statements"] if not row["owned"]]
        self.assertEqual([row["text"] for row in offered], ["The user sees the menu after sign-in - and the menu is shown"])
        proposal = {"proposals": [{"check": 1, "name": "The menu shows", "given": ["a signed-in user"], "when": ["the page loads"], "then": ["the menu is shown"]}]}
        card = scenarios_command(self.root, [SLUG], proposal)
        self.assertEqual(card["proposed"][0]["id"], "AC2")
        done = scenarios_command(self.root, [SLUG, "convert-all"], dict(proposal, spec_hash=card["spec_hash"]))
        after = self.spec_path().read_text(encoding="utf-8")
        self.assertNotIn("after sign-in", after)
        self.assertNotIn("and the menu is shown\n", after.replace("Then the menu is shown\n", ""))
        self.assertIn("```text\n- literal example line\n```", after)
        self.assertEqual(done["findings"], [])

    def test_bad_todo_lines_are_skipped_not_fatal(self):
        bad = [
            '{"id":"td-aaaaaa","op":"add","at":"2026-11-30T10:00:00+00:00","text":"a","remind":20261201}',
            '{"id":"td-bbbbbb","op":"add","at":"2026-11-30T10:00:00+00:00","text":"b","spec":5}',
            '{"id":"td-cccccc","op":"add","at":"2026-11-30T10:00:00+00:00","text":"c","pr":"abc"}',
            'not json at all',
            '{"id":"td-dddddd","op":"add","at":"2026-11-30T10:00:00+00:00","text":"Read the sample-org thread","remind":"2026-11-01"}',
        ]
        (self.root / TODOS_TEAM).write_text("\n".join(bad) + "\n", encoding="utf-8")
        listing = body_of(run_cli(self.root, "todo", "list"))
        self.assertEqual([row["id"] for row in listing["todos"]], ["td-dddddd"])
        self.spec_path().write_text("# X\n\n## Acceptance checks\n\n- The page MUST NOT store a password.\n\n"
                                    + STATUS_LINK + "\n", encoding="utf-8")
        ended = body_of(run_cli(self.root, "scenarios", SLUG, stdin="{}"))
        self.assertIn("Read the sample-org thread (td-dddddd)", ended["ending"])

    def test_symlinked_todo_file_is_refused(self):
        (self.root / ".claude").mkdir()
        target = self.root / ".claude" / "CLAUDE.md"
        target.write_text("project rules\n", encoding="utf-8")
        try:
            (self.root / TODOS_TEAM).symlink_to(Path("..") / ".claude" / "CLAUDE.md")
        except (OSError, NotImplementedError):
            self.skipTest("no symlinks here")
        refused = run_cli(self.root, "todo", "add", "team", stdin=json.dumps({"text": "Check the sample-org window"}))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("symlink", refused.stderr)
        self.assertEqual(target.read_text(encoding="utf-8"), "project rules\n")

    def test_only_a_real_approved_line_closes_a_todo_and_old_close_counts(self):
        from crav1_2.todos import add_todo, load, todo_command

        spec = self.spec_path()
        spec.write_text(spec.read_text(encoding="utf-8") + (
            "\n## approval needed\n\n- Go-live of the sample-org portal (C2)\n  - Person: person A\n"
            "  - Approved: waiting for the partner\n"
        ), encoding="utf-8")
        todo = add_todo(self.root, {"text": "Chase the sign-off", "spec": SLUG, "approval": "C2"}, at="2026-11-30T10:00:00+00:00")
        self.assertEqual(load(self.root)[todo["id"]]["status"], "open")
        spec.write_text(spec.read_text(encoding="utf-8") + (
            '  - Approved: person B, 2026-11-29, mail, "Yes." (accepted by tester 2026-11-30)\n'
        ), encoding="utf-8")
        self.assertEqual(load(self.root)[todo["id"]]["status"], "open")
        todo_command(self.root, ["close", todo["id"]], {"at": "2026-11-30T09:00:00+00:00"})
        self.assertEqual(load(self.root)[todo["id"]]["status"], "closed")

    def test_long_unclosed_comment_and_line_separator(self):
        import time

        started = time.monotonic()
        bare_codes("<!--" * 20000)
        self.assertLess(time.monotonic() - started, 2.0)
        refused = run_cli(self.root, "todo", "add", stdin=json.dumps({"text": "Ask person B about it"}))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("one line", refused.stderr)


if __name__ == "__main__":
    unittest.main()
