"""Kit 2.0.0-alpha.5 session fixes. Synthetic names only."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.link_to_spec import link_to_spec
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events
from crav1_2.schema import validate_event
from crav1_2.show_sot import _broken
from crav1_2.spec_views import STATUS_LINK

from support import ONE_X_TREE, REPO, SOT, SPECS, V2, make_2_0_spec, note_event, temp_dir, ulid_n


def run(repo, *args, stdin=None, cwd=None):
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
        cwd=cwd or repo,
        input=stdin,
        text=True,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(V2)},
    )


def body_of(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def init(repo):
    created = run(repo, "init")
    assert created.returncode == 0, created.stderr


def git_identity(repo, name="Alex Example"):
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", name], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "alex@example.com"], cwd=repo, check=True)


THREAD = """From jordan@example.com Tue Nov 24 15:57:00 2026
From: Jordan Example <jordan@example.com>
Date: Tue, 24 Nov 2026 15:57:00 +0100
Subject: Channel

The channel is agreed long term.

From sam@example.com Fri Nov 20 09:04:00 2026
From: Sam Example <sam@example.com>
Date: Fri, 20 Nov 2026 09:04:00 +0000
Subject: Window

The window opens on Monday.
"""

BOTH = """From jordan@example.com Tue Nov 24 15:57:00 2026
From: Jordan Example <jordan@example.com>
Date: Tue, 24 Nov 2026 15:57:00 +0100

The shared line is in both messages.

From sam@example.com Fri Nov 20 09:04:00 2026
From: Sam Example <sam@example.com>
Date: Fri, 20 Nov 2026 09:04:00 +0000

The shared line is in both messages.
"""


class Alpha5(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init(self.root)
        git_identity(self.root)

    def _mail(self, name, text, **extra):
        inbox = self.root / "inbox"
        inbox.mkdir(exist_ok=True)
        path = inbox / name
        path.write_text(text, encoding="utf-8")
        payload = {
            "title": "Outbound channel",
            "date": "2026-11-28",
            "slug": "outbound-channel",
            "source": f"inbox/{name}",
            "extractor": extra.pop("extractor"),
        }
        payload.update(extra)
        return payload

    def test_capture_reference_has_a_field_table(self):
        text = (V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot" / "references" / "capture.md").read_text(encoding="utf-8")
        self.assertIn("## Passage fields", text)
        for field in ("kind", "who", "when", "quote", "label", "answers", "added_by", "source"):
            self.assertIn(f"`{field}`", text)
        self.assertIn("YYYY-MM-DD HH:MM", text)
        self.assertIn("Each message keeps its own date", text)

    def test_each_mail_message_keeps_its_own_date(self):
        payload = self._mail("thread.eml", THREAD, extractor={"passages": [
            {"kind": "mail", "who": "Jordan Example", "when": "2026-11-28 09:00", "quote": "The channel is agreed long term."},
            {"kind": "mail", "who": "Sam Example", "when": "2026-11-28 09:00", "quote": "The window opens on Monday."},
        ]})
        written = body_of(run(self.root, "add-to-sot", "from-mail", "verbose", stdin=json.dumps(payload)))
        note = (self.root / SOT / written["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("Jordan Example, 2026-11-24 15:57+01:00", note)
        self.assertIn("Sam Example, 2026-11-20 09:04+00:00", note)
        self.assertNotIn("Jordan Example, 2026-11-28", note)
        self.assertNotIn("Sam Example, 2026-11-28", note)

    def test_a_quote_in_two_messages_is_not_guessed(self):
        payload = self._mail("both.eml", BOTH, extractor={"passages": [
            {"kind": "mail", "who": "Jordan Example", "quote": "The shared line is in both messages."},
        ]})
        refused = run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(payload))
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("Candidates:", refused.stderr)
        self.assertIn("2026-11-24 15:57+01:00", refused.stderr)
        self.assertIn("2026-11-20 09:04+00:00", refused.stderr)
        self.assertFalse((self.root / SOT).exists() and any((self.root / SOT).rglob("note.md")))

    def test_add_to_sot_is_compact_unless_verbose_and_plain_is_text(self):
        quote = "The channel stays on the current path. " * 12
        passages = [
            {"kind": "fact", "who": "Jordan Example", "quote": f"{number} {quote}".strip()}
            for number in range(1, 25)
        ]
        payload = {"title": "Outbound channel", "date": "2026-11-28", "slug": "outbound-channel", "extractor": {"passages": passages}}
        compact = run(self.root, "add-to-sot", "add-fact", "dry-run", stdin=json.dumps(payload))
        full = run(self.root, "add-to-sot", "add-fact", "dry-run", "verbose", stdin=json.dumps(payload))
        self.assertEqual(compact.returncode, 0, compact.stderr)
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertLess(len(compact.stdout), 8000)
        self.assertGreater(len(full.stdout), len(compact.stdout))
        compact_body = json.loads(compact.stdout)
        full_body = json.loads(full.stdout)
        self.assertNotIn("note_markdown", compact_body)
        self.assertNotIn("events", compact_body)
        self.assertIn("ending", compact_body)
        self.assertGreater(compact_body["event_count"], 0)
        self.assertIn("note_markdown", full_body)
        self.assertIn("events", full_body)
        plain = run(self.root, "add-to-sot", "add-fact", "dry-run", "plain", stdin=json.dumps(payload))
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertTrue(plain.stdout.startswith("Run next:"))
        self.assertNotIn('"wrote"', plain.stdout)
        self.assertNotIn("note_markdown", plain.stdout)

    def test_placeholder_added_by_uses_the_real_runner_or_is_refused(self):
        payload = {
            "title": "Outbound channel",
            "date": "2026-11-28",
            "slug": "outbound-channel",
            "added_by": "person A",
            "extractor": {"passages": [{"kind": "fact", "who": "Jordan Example", "quote": "The channel is agreed long term."}]},
        }
        written = body_of(run(self.root, "add-to-sot", "add-fact", stdin=json.dumps(payload)))
        note = (self.root / SOT / written["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("by Alex Example", note)
        self.assertNotIn("by person A", note)
        subprocess.run(["git", "config", "user.name", "person A"], cwd=self.root, check=True)
        refused = run(self.root, "add-to-sot", "add-fact", stdin=json.dumps({
            "title": "Next channel",
            "date": "2026-11-28",
            "slug": "next-channel",
            "extractor": {"passages": [{"kind": "fact", "who": "Jordan Example", "quote": "The window opens on Monday."}]},
        }))
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("placeholder", refused.stderr)

    def test_show_sot_warns_about_broken_note_pointers(self):
        payload = {
            "title": "API channel",
            "date": "2026-11-28",
            "slug": "api-channel",
            "extractor": {"passages": [{"kind": "fact", "who": "Jordan Example", "quote": "The API stays on the current channel."}]},
        }
        written = body_of(run(self.root, "add-to-sot", "add-fact", stdin=json.dumps(payload)))
        healthy = body_of(run(self.root, "show-sot"))
        self.assertNotIn("Broken pointers", healthy["text"])
        about = body_of(run(self.root, "show-sot", "about-api"))
        self.assertTrue(about["text"].startswith("# About API\n"), about["text"])
        mixed = body_of(run(self.root, "show-sot", "about-API"))
        self.assertTrue(mixed["text"].startswith("# About API\n"), mixed["text"])
        note = self.root / SOT / written["note_id"] / "note.md"
        before = note.read_bytes()
        note.unlink()
        warned = body_of(run(self.root, "show-sot"))
        self.assertIn("note file is missing", warned["text"])
        self.assertFalse(note.exists())
        note.write_bytes(before)
        fact = {
            "v": 1,
            "id": ulid_n(50),
            "at": "2026-11-28T12:00:00+00:00",
            "by": "engine",
            "run": "s-0050",
            "type": "fact.cited",
            "data": {
                "fact": "F-0050",
                "note": written["note_id"],
                "passage": "p-999",
                "quote": "The API stays on the current channel.",
                "weak": None,
            },
        }
        appended = run(self.root, "append", stdin=json.dumps(validate_event(fact)) + "\n")
        self.assertEqual(appended.returncode, 0, appended.stderr)
        pointed = body_of(run(self.root, "show-sot"))
        self.assertIn("(p-999) is not in", pointed["text"])
        state = {"notes": {"2026-11-28-api-channel": {
            "note": "2026-11-28-api-channel",
            "passage_list": [{"id": "p-001", "quote": "The API stays."}],
            "know": [{"heading": "API", "body": "stays", "cites": ["p-999"]}],
        }}, "facts": {}}
        self.assertTrue(any("cite Unnamed passage (p-999)" in line for line in _broken(self.root, state)))

    def test_relative_source_resolves_under_the_project(self):
        inbox = self.root / "inbox"
        inbox.mkdir()
        (inbox / "thread.eml").write_text(
            "From: Jordan Example <jordan@example.com>\nDate: Tue, 24 Nov 2026 15:57:00 +0100\n\n"
            "The channel is agreed long term.\n",
            encoding="utf-8",
        )
        other = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(other, ignore_errors=True))
        (other / "inbox").mkdir()
        (other / "inbox" / "thread.eml").write_text("The working directory copy.\n", encoding="utf-8")
        (other / "inbox" / "only.eml").write_text(
            "From: Jordan Example <jordan@example.com>\nDate: Tue, 24 Nov 2026 15:57:00 +0100\n\n"
            "Only in the working directory.\n",
            encoding="utf-8",
        )
        payload = {
            "title": "Outbound channel",
            "date": "2026-11-24",
            "slug": "outbound-channel",
            "source": "inbox/thread.eml",
            "extractor": {"passages": [{
                "kind": "mail", "who": "Jordan Example", "quote": "The channel is agreed long term.",
            }]},
        }
        written = body_of(run(
            self.root, "add-to-sot", "from-mail", "repo", str(self.root),
            stdin=json.dumps(payload), cwd=other,
        ))
        copied = (self.root / SOT / written["note_id"] / "thread.eml").read_text(encoding="utf-8")
        self.assertIn("The channel is agreed long term.", copied)
        self.assertNotIn("working directory copy", copied)
        guessed = {
            "title": "Only here",
            "date": "2026-11-24",
            "slug": "only-here",
            "source": "inbox/only.eml",
            "extractor": {"passages": [{
                "kind": "mail", "who": "Jordan Example", "quote": "Only in the working directory.",
            }]},
        }
        refused = run(
            self.root, "add-to-sot", "from-mail", "repo", str(self.root),
            stdin=json.dumps(guessed), cwd=other,
        )
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("does not guess", refused.stderr)

    def test_low_value_passages_are_dropped(self):
        payload = {
            "title": "Outbound channel",
            "date": "2026-11-28",
            "slug": "outbound-channel",
            "extractor": {
                "passages": [
                    {"kind": "mail", "who": "Jordan Example", "quote": "The channel is agreed long term."},
                    {"kind": "mail", "who": "Jordan Example", "quote": "Sent from my iPhone"},
                    {"kind": "mail", "who": "Jordan Example", "quote": "Best regards, Jordan Example"},
                    {"kind": "mail", "who": "Jordan Example", "quote": "This message is confidential and may be privileged."},
                    {"kind": "mail", "who": "Jordan Example", "quote": ">"},
                ],
                "know": [{"heading": "What was agreed?", "body": "The channel is agreed long term.", "cites": [0, 1]}],
            },
        }
        written = body_of(run(self.root, "add-to-sot", "from-mail", "verbose", stdin=json.dumps(payload)))
        note = (self.root / SOT / written["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("The channel is agreed long term.", note)
        self.assertNotIn("Sent from my iPhone", note)
        self.assertNotIn("Best regards", note)
        self.assertNotIn("confidential", note)
        self.assertEqual(note.count('<a id="p-'), 1)
        self.assertIn("(p-001)", note.split("Cites: ", 1)[1])
        empty = run(self.root, "add-to-sot", "from-mail", stdin=json.dumps({
            "title": "Sign off",
            "date": "2026-11-28",
            "slug": "sign-off",
            "extractor": {"passages": [{"kind": "mail", "who": "Jordan Example", "quote": "Sent from my iPhone"}]},
        }))
        self.assertEqual(empty.returncode, 2, empty.stderr)
        self.assertIn("signature", empty.stderr)

    def test_covered_ending_links_a_held_question(self):
        slug = "weekly-file"
        spec = self.root / SPECS / slug
        spec.mkdir(parents=True)
        question = "Which window does partner B use for the weekly file?"
        # A 2.0 spec (2.0.0-alpha.31): link-notes refuses a 1.x folder. Since 2.0.0-alpha.35 the question and its
        # hold are events (question.held, scope full); no Blocks line is read.
        from crav1_2.ids import new_id
        from crav1_2.ship_git import event
        from support import open_question

        slice_id = make_2_0_spec(self.root, slug, "# Weekly file\n")
        asked = open_question(self.root, slice_id, question, 1)
        append_events(self.root, [event("task.created", {"task": new_id("task"), "slice": slice_id,
                                                         "label": "Name the window"}),
                                  event("question.held", {"question": asked, "scope": "full"})])
        quote = "Partner B uses the Monday window for the weekly file."
        append_events(self.root, [validate_event(note_event(passage_list=[{
            "id": "p-001", "kind": "mail", "who": "Jordan Example", "quote": quote,
        }]))])
        covered = link_to_spec(self.root, [slug], {
            "at": "2026-11-28T13:31:00+00:00",
            "finder": {"items": [{"status": "covered", "note": "2026-11-25-outbound-channel", "passages": ["p-001"]}]},
        })
        self.assertNotIn("nothing needed", covered["ending"])
        self.assertIn("holds Name the window (T1)", covered["ending"])
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}spec link-notes weekly-file`", covered["ending"])
        self.assertFalse(covered["wrote"])
        log = (self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("note.read", log)
        # The hold lifted: an open question with no hold blocks nothing, so the note is covered.
        append_events(self.root, [event("question.unheld", {"question": asked, "how": "lifted"})])
        settled = link_to_spec(self.root, [slug], {
            "at": "2026-11-28T13:32:00+00:00",
            "finder": {"items": [{"status": "covered", "note": "2026-11-25-outbound-channel", "passages": ["p-001"]}]},
        })
        self.assertEqual(settled["ending"], "Run next: nothing needed; the spec already covers this note.\n")
        self.assertIn("note.read", (self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8"))

    def test_skills_say_not_to_pipe_and_merges_use_a_merge_commit(self):
        for name in (f"{kit_names.SKILL_PREFIX}add-to-sot", f"{kit_names.SKILL_PREFIX}what-do-we-know", f"{kit_names.SKILL_PREFIX}spec", f"{kit_names.SKILL_PREFIX}help"):
            text = (V2 / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("Do not pipe or redirect the engine output", text, name)
        sentence = "Kit 2.0 merges never use squash."
        paths = [
            V2 / "README.md",
            V2 / "skills" / f"{kit_names.SKILL_PREFIX}help" / "SKILL.md",
            ONE_X_TREE / ".cursor/skills/crav1/crav1-finalize-commit/SKILL.md",
            ONE_X_TREE / ".cursor/skills/crav1/crav1-build-walk/SKILL.md",
            ONE_X_TREE / ".cursor/skills/crav1/crav1-merge-pr/SKILL.md",
            ONE_X_TREE / "docs/from-commit.md",
            ONE_X_TREE / "docs/from-build-walk.md",
        ]
        for path in paths:
            self.assertIn(sentence, path.read_text(encoding="utf-8"), str(path))
            self.assertIn("merge commit", path.read_text(encoding="utf-8"), str(path))


if __name__ == "__main__":
    unittest.main()
