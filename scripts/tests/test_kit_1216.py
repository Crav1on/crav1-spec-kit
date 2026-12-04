"""1.216.0: /crav1-review-pr fix plans threads, drafts replies, and classifies pushback.

Synthetic notes only. No real company, project, or person names.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".cursor/skills/crav1/crav1-review-pr/scripts/fix_review.py"
SKILL = ROOT / ".cursor/skills/crav1/crav1-review-pr"
SHA = "abc1234def5678901234567890abc1234def5678"


def run_json(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPT), *args],
        capture_output=True, text=True, encoding="utf-8",
    )
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.returncode, {"raw": proc.stdout, "err": proc.stderr}


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


NOTE = """---
kind: pull request
---

# PR 42 sample-orders

## PR record

- Point: src/store.py:12 | open | the author | from review-pr 2026-12-01 | save_order drops the row
- Point: src/export.py:4 | open | the author | deliberate; from review-pr 2026-12-01 | the export stays out of this pull request
- Point: src/store.py:30 | open | the author | from review-pr 2026-12-01 | the empty-row test is already present
- Point: general | waiting on the author | the author | to decision; from review-pr 2026-12-01 | Should we keep the old cutoff?
- Point: src/note.py:2 | waiting on you | the author | from review-pr 2026-12-01 | Is the batch note documented?
- State: active | 2026-12-01
"""


def threads() -> dict:
    return {
        "you": "the author",
        "role": "author",
        "pr": "42",
        "author": "the author",
        "threads": [
            {
                "id": "104",
                "status": "active",
                "path": "src/store.py",
                "line": 12,
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "Please fix the drop and add a test."}],
            },
            {
                "id": "105",
                "status": "active",
                "path": "src/other.py",
                "line": 1,
                "waiting_on": "the reviewer",
                "comments": [{"by": "the reviewer", "body": "I will look at this later."}],
            },
            {
                "id": "106",
                "status": "active",
                "path": "src/store.py",
                "line": 2,
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "Please rebase onto develop."}],
            },
            {
                "id": "107",
                "status": "active",
                "path": "src/export.py",
                "line": 4,
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "Please add the export in this pull request."}],
            },
            {
                "id": "108",
                "status": "active",
                "path": "src/store.py",
                "line": 30,
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "There is no test for the empty row."}],
            },
            {
                "id": "109",
                "status": "active",
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "Should we keep the old cutoff?"}],
            },
            {
                "id": "110",
                "status": "active",
                "path": "src/note.py",
                "line": 2,
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "Is the batch note documented?"}],
            },
            {
                "id": "111",
                "status": "resolved",
                "path": "src/store.py",
                "line": 12,
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "Please fix the drop."}],
            },
            {
                "id": "112",
                "status": "active",
                "path": "src/lane.py",
                "line": 8,
                "waiting_on": "you",
                "comments": [{"by": "the reviewer", "body": "While you are here, rewrite the whole lane module."}],
            },
        ],
    }


class Plan(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.threads = self.tmp / "threads.json"
        self.note = self.tmp / "2026-12-01-pr-sample-orders-42.md"
        write(self.threads, json.dumps(threads()))
        write(self.note, NOTE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def plan(self, extra: list[str] | None = None) -> dict:
        code, payload = run_json(
            "plan", "--threads", str(self.threads), "--note", str(self.note),
            "--you", "the author", "--role", "author", "--pr", "42", *(extra or []),
        )
        self.assertEqual(code, 0, payload)
        return payload

    def test_one_row_per_thread_and_it_stops_for_a_yes(self):
        payload = self.plan()
        self.assertTrue(payload["awaiting_yes"])
        self.assertEqual([row["thread"] for row in payload["rows"]], [str(n) for n in range(104, 113)])
        self.assertIn("until a yes", payload["line"])
        self.assertFalse(payload["push"]["now"])
        self.assertIn("merge develop into the branch", payload["push"]["line"])
        self.assertNotIn("rebase", payload["push"]["line"].lower())
        self.assertNotIn("rebase", payload["table"].lower())

    def test_actions(self):
        by_id = {row["thread"]: row for row in self.plan()["rows"]}
        fix = by_id["104"]
        self.assertEqual(fix["action"], "fix")
        self.assertTrue(fix["needs_test"])
        self.assertTrue(fix["commit"])
        self.assertIn("test", fix["commit_subject"])
        self.assertIn("waiting on you", fix["why"])
        self.assertEqual(by_id["105"]["action"], "skip")
        self.assertIn("not waiting", by_id["105"]["why"])
        self.assertEqual(by_id["106"]["action"], "pushback")
        self.assertEqual(by_id["106"]["pushback_kind"], "history")
        self.assertNotIn("rebase", by_id["106"]["why"].lower())
        self.assertIn("merge develop into the branch", by_id["106"]["why"])
        self.assertEqual(by_id["107"]["action"], "pushback")
        self.assertEqual(by_id["107"]["pushback_kind"], "left-out")
        self.assertFalse(by_id["107"]["commit"])
        self.assertEqual(by_id["108"]["action"], "pushback")
        self.assertEqual(by_id["108"]["pushback_kind"], "mismatch")
        decision = by_id["109"]
        self.assertEqual(decision["action"], "decision")
        self.assertFalse(decision["commit"])
        self.assertEqual(decision["handoff_kind"], "add-to-spec")
        self.assertEqual(decision["handoff"], "/crav1-add-to-spec pr42 candidates")
        question = by_id["110"]
        self.assertEqual(question["action"], "decision")
        self.assertTrue(question["open_question"])
        self.assertIsNone(question["handoff"])
        self.assertEqual(by_id["111"]["action"], "skip")
        self.assertIn("closed", by_id["111"]["why"])
        self.assertEqual(by_id["112"]["action"], "pushback")
        self.assertEqual(by_id["112"]["pushback_kind"], "outside")

    def test_a_reviewer_who_promised_code_is_a_fix(self):
        promised = {
            "you": "the reviewer",
            "role": "reviewer",
            "pr": "42",
            "author": "the author",
            "threads": [{
                "id": "120",
                "status": "active",
                "path": "src/store.py",
                "line": 40,
                "waiting_on": "the author",
                "comments": [
                    {"by": "the author", "body": "The empty row is still open."},
                    {"by": "the reviewer", "body": "I'll add a test for the empty row."},
                ],
            }],
        }
        path = self.tmp / "promise.json"
        write(path, json.dumps(promised))
        code, payload = run_json(
            "plan", "--threads", str(path), "--you", "the reviewer", "--role", "reviewer", "--pr", "42",
        )
        self.assertEqual(code, 0, payload)
        row = payload["rows"][0]
        self.assertEqual(row["action"], "fix")
        self.assertTrue(row["needs_test"])
        self.assertTrue(row["commit"])
        self.assertIn("promised", row["why"])
        code, suggested = run_json(
            "suggest", "--threads", str(path), "--you", "the reviewer", "--role", "reviewer", "--pr", "42",
        )
        self.assertEqual(code, 0, suggested)
        self.assertTrue(suggested["suggest"])
        self.assertEqual(suggested["command"], "/crav1-review-pr fix pr42")
        self.assertEqual(suggested["label"], "Threads are waiting on you.")


class Replies(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.threads = self.tmp / "threads.json"
        self.note = self.tmp / "note.md"
        write(self.threads, json.dumps(threads()))
        write(self.note, NOTE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def reply(self, thread: str, sha: str | None = SHA, edit: str | None = None) -> tuple[int, dict]:
        args = ["reply", "--threads", str(self.threads), "--note", str(self.note), "--thread", thread, "--pr", "42"]
        if sha:
            args.extend(["--sha", sha])
        if edit:
            args.extend(["--edit", edit])
        return run_json(*args)

    def test_fix_reply_names_the_commit_and_stays_kit_neutral(self):
        code, payload = self.reply("104")
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["text"], "Fixed in abc1234.\n\nA test covers the change.\n")
        self.assertNotIn("rebase", payload["text"].lower())
        self.assertNotIn("/crav1", payload["text"])
        self.assertNotIn("spec.md", payload["text"])
        self.assertEqual(payload["where"], "reply")
        self.assertTrue(payload["never_edit_other"])
        self.assertEqual(payload["card"]["question"], "Post this reply in thread 104?")
        # 1.221.0: the label says the outcome.
        self.assertEqual(payload["card"]["options"][0]["label"], "Post the reply in thread 104 (Recommended)")
        self.assertIn("drop the second line", payload["card"]["hint"])
        self.assertIn("reviewers on the pull request see it", payload["lands"])
        self.assertIn("not edited", payload["lands"])
        self.assertIn("thread 104", payload["lands"])

    def test_drop_the_second_line_redrafts(self):
        code, payload = self.reply("104", edit="drop the second line")
        self.assertEqual(code, 0, payload)
        self.assertTrue(payload["applied"])
        self.assertEqual(payload["text"], "Fixed in abc1234.\n")
        self.assertNotIn("A test covers", payload["text"])

    def test_pushback_reply_disagrees_and_never_says_rebase(self):
        code, payload = self.reply("106", sha=None)
        self.assertEqual(code, 0, payload)
        self.assertIn("I'll merge develop into the branch.", payload["text"])
        self.assertNotIn("rebase", payload["text"].lower())
        self.assertNotIn("Fixed in", payload["text"])
        self.assertEqual(payload["action"], "pushback")

    def test_a_decision_is_not_a_reply(self):
        code, payload = self.reply("109")
        self.assertNotEqual(code, 0)
        self.assertEqual(payload["error"], "no-reply")
        self.assertIn("do not change the code", payload["line"].lower())

    def test_a_short_sha_is_refused(self):
        code, payload = self.reply("104", sha="abc")
        self.assertNotEqual(code, 0)
        self.assertEqual(payload["error"], "sha")


class NoteAndSuggest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.threads = self.tmp / "threads.json"
        self.note = self.tmp / "docs/notes/2026-12/2026-12-01-pr-sample-orders-42.md"
        write(self.threads, json.dumps(threads()))
        write(self.note, NOTE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_note_preview_does_not_write(self):
        before = self.note.read_text(encoding="utf-8")
        code, payload = run_json(
            "note", "--note", str(self.note), "--threads", str(self.threads),
            "--sha", f"104={SHA}", "--date", "2026-12-01",
        )
        self.assertEqual(code, 0, payload)
        self.assertFalse(payload["written"])
        self.assertEqual(self.note.read_text(encoding="utf-8"), before)
        self.assertIn("Preview only", payload["line"])
        self.assertIn("reviewers on the pull request do not", payload["line"])
        self.assertIn(self.note.as_posix(), payload["line"])

    def test_note_records_fixes_and_does_not_close_a_decision(self):
        code, payload = run_json(
            "note", "--note", str(self.note), "--threads", str(self.threads),
            "--sha", f"104={SHA}", "--replied", "104", "--replied", "106",
            "--date", "2026-12-01", "--yes",
        )
        self.assertEqual(code, 0, payload)
        text = self.note.read_text(encoding="utf-8")
        self.assertIn("## Fix record, 2026-12-01", text)
        self.assertIn(
            "- Fix: thread 104 | fix | abc1234 | replied | The thread asks for a code change, and it is waiting on you.",
            text,
        )
        self.assertIn("- Fix: thread 106 | pushback | - | replied |", text)
        self.assertIn("- Fix: thread 109 | decision | - | handed off |", text)
        self.assertIn("- Fix: thread 105 | skip | - | left |", text)
        self.assertIn("- Point: src/store.py:12 | done abc1234 |", text)
        self.assertIn("- Point: general | waiting on the author |", text)
        self.assertIn("- Point: src/note.py:2 | waiting on you |", text)
        self.assertIn("Wrote the fix record", payload["line"])
        self.assertIn("you and the next /crav1-review-pr", payload["line"])
        code, again = run_json(
            "note", "--note", str(self.note), "--threads", str(self.threads),
            "--sha", f"104={SHA}", "--replied", "104", "--date", "2026-12-01", "--yes",
        )
        self.assertEqual(code, 0, again)
        self.assertEqual(self.note.read_text(encoding="utf-8").count("## Fix record, 2026-12-01"), 1)

    def test_suggest_for_the_author_and_not_for_a_reviewer_with_nothing_owed(self):
        code, author = run_json(
            "suggest", "--threads", str(self.threads), "--note", str(self.note),
            "--you", "the author", "--role", "author", "--pr", "42",
        )
        self.assertEqual(code, 0, author)
        self.assertTrue(author["suggest"])
        self.assertEqual(author["line"], "Threads are waiting on you.\n`/crav1-review-pr fix pr42`")
        reviewer = {
            "you": "the reviewer",
            "role": "reviewer",
            "pr": "42",
            "author": "the author",
            "threads": [{
                "id": "130",
                "status": "active",
                "waiting_on": "the author",
                "comments": [{"by": "the reviewer", "body": "Please fix the drop and add a test."}],
            }],
        }
        path = self.tmp / "reviewer.json"
        write(path, json.dumps(reviewer))
        code, quiet = run_json("suggest", "--threads", str(path), "--you", "the reviewer", "--role", "reviewer")
        self.assertEqual(code, 0, quiet)
        self.assertFalse(quiet["suggest"])
        self.assertIsNone(quiet["line"])

    def test_suggest_from_the_note_when_threads_wait_on_the_author(self):
        code, payload = run_json("suggest", "--note", str(self.note), "--role", "author", "--pr", "42")
        self.assertEqual(code, 0, payload)
        self.assertTrue(payload["suggest"])
        self.assertEqual(payload["command"], "/crav1-review-pr fix pr42")
        code, quiet = run_json("suggest", "--note", str(self.note), "--you", "the reviewer", "--role", "reviewer", "--pr", "42")
        self.assertEqual(code, 0, quiet)
        # The note says "waiting on you", which is the signed-in reader, and also
        # "waiting on the author". A reviewer still sees the "waiting on you" line.
        self.assertTrue(quiet["suggest"])

    def test_codex_vendor_prefix(self):
        code, payload = run_json(
            "suggest", "--threads", str(self.threads), "--role", "author", "--pr", "42", "--vendor", "codex",
        )
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["command"], "$crav1-review-pr fix pr42")


class ReleaseText(unittest.TestCase):
    def test_version_and_the_fix_word(self):
        # 1.217.0: a later release moves the newest heading; 1.216.0 stays released.
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 216, 0))
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("\n## 1.216.0 (2026-12-01)\n", changelog)
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        fix = (SKILL / "references/fix.md").read_text(encoding="utf-8")
        choice = (SKILL / "references/choice-words.md").read_text(encoding="utf-8")
        self.assertIn("`fix`", choice)
        self.assertIn("scripts/fix_review.py", fix)
        self.assertIn("merge develop into the branch", fix)
        self.assertIn("drop the second line", fix)
        self.assertIn("code-branch.md", fix)
        self.assertIn("## Fix record", fix)
        self.assertIn("/crav1-add-to-spec", fix)
        self.assertIn("open question", fix)
        self.assertNotIn("git rebase", fix)
        help_modes = (ROOT / ".cursor/skills/crav1/crav1-help/references/modes.md").read_text(encoding="utf-8")
        status = (ROOT / ".cursor/skills/crav1/crav1-pr-status/references/output.md").read_text(encoding="utf-8")
        output = (SKILL / "references/output.md").read_text(encoding="utf-8")
        self.assertIn("/crav1-review-pr fix", help_modes)
        self.assertIn("/crav1-review-pr fix", status)
        self.assertIn("/crav1-review-pr fix", output)
        self.assertIn("fix", skill)


if __name__ == "__main__":
    unittest.main()
