"""add-to-sot, this-session, and show-sot. Synthetic data only."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from datetime import datetime

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.cards import build_keep_card, card_problems
from crav1_2.paths import PROJECT_DIR, note_rel, sot_rel
from support import ONE_X_TREE, SOT, SPECS, SWAPPED, V2, temp_dir

SPEC = """## Constraints
- The feed to person B runs over the existing secure channel.

## Open questions
- Who gets the certificate-expiry alert, and how early?
  Blocks: T9
"""

ANSWER = "The certificate expiry alert goes to person A two weeks before it lapses."
FINDING = "The gateway stays on the current channel for this slice."
ASSISTANT = "Person B already signed the gateway change."
QUESTION = "Who gets the certificate-expiry alert, and how early?"


def run(repo, *args, stdin=None, env=None):
    base = {**os.environ, "PYTHONPATH": str(V2)}
    if env:
        base.update(env)
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
        cwd=repo,
        input=stdin,
        text=True,
        capture_output=True,
        env=base,
    )


def snapshot(repo):
    out = {}
    for path in repo.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            out[path.relative_to(repo).as_posix()] = path.read_bytes()
    return out


def changed(before, after):
    keys = set(before) | set(after)
    return sorted(key for key in keys if before.get(key) != after.get(key))


def init(repo):
    created = run(repo, "init")
    assert created.returncode == 0, created.stderr
    built = run(repo, "rebuild-views")
    assert built.returncode == 0, built.stderr


def git_identity(repo, name="tester"):
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", name], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "tester@example.com"], cwd=repo, check=True)


def body_of(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


class Capture(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init(self.root)
        git_identity(self.root)

    def test_session_chat_writes_one_note_one_event_and_the_index(self):
        staging = self.root / "staging"
        staging.mkdir()
        originals = []
        session ="Person A, 09:12: The outbound channel is agreed long term.\nPerson A: Not in this slice.\n"
        (staging / "session.md").write_text(session, encoding="utf-8")
        originals.append({"name": "session.md", "from": str(staging / "session.md")})
        payload = {
            "title": "Outbound messaging channel and gateway options",
            "date": "2026-11-25",
            "slug": "outbound-channel",
            "at": "2026-11-25T11:41:00+01:00",
            "extractor": {
                "passages": [
                    {
                        "kind": "chat",
                        "who": "person A",
                        "when": "09:12",
                        "quote": "The outbound channel is agreed long term.",
                    },
                    {"kind": "session", "who": "person A", "quote": "Not in this slice."},
                ],
                "know": [{
                    "heading": "Which options are realistic before go-live?",
                    "body": "The channel is agreed long term.",
                    "cites": [0, 1],
                }],
            },
            "originals": originals,
        }
        before = snapshot(self.root)
        dry = run(self.root, "add-to-sot", "from-session", "from-chat", "dry-run", "verbose", stdin=json.dumps(payload))
        preview = body_of(dry)
        self.assertTrue(preview["dry_run"])
        self.assertFalse(preview["wrote"])
        self.assertIn("The outbound channel is agreed long term.", preview["note_markdown"])
        self.assertEqual(preview["events"][0]["type"], "note.added")
        self.assertEqual(changed(before, snapshot(self.root)), [])
        result = run(self.root, "add-to-sot", "from-session", "from-chat", stdin=json.dumps(payload))
        written = body_of(result)
        self.assertTrue(written["wrote"])
        self.assertTrue(written["ending"].startswith("Run next:"))
        self.assertNotIn("\nNext:", "\n" + written["ending"])
        self.assertEqual(written["ending"].count("Also recorded:"), 1)
        note_id = "2026-11-25-outbound-channel"
        self.assertEqual(written["note_id"], note_id)
        # The gitignored snapshot cache is not part of what a word writes into the repo.
        diff = [rel for rel in changed(before, snapshot(self.root)) if rel != f"{PROJECT_DIR}/snapshot.json"]
        expected = [
            f"{PROJECT_DIR}/events.jsonl",
            sot_rel("index.md"),
            note_rel(note_id),
            # A new note's originals sit flat in its own folder, beside note.md (2.0.0-alpha.25).
            note_rel(note_id, "session.md"),
        ]
        self.assertEqual(diff, sorted(expected))
        events = [
            json.loads(line)
            for line in (self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "note.added")
        self.assertEqual(events[0]["data"]["kinds"], ["session", "chat"])
        self.assertEqual(events[0]["data"]["passages"], 2)
        self.assertEqual(len(events[0]["data"]["know"]), 1)
        self.assertIsNone(events[0]["data"]["from_sources"])
        note = (self.root / SOT / note_id / "note.md").read_text(encoding="utf-8")
        self.assertIn("## Know about this", note)
        self.assertIn("Cites: The outbound channel is agreed long… (p-001), Not in this slice (p-002)", note)
        self.assertIn("## Passages", note)
        self.assertIn('<a id="p-001"></a>', note)
        self.assertIn('<a id="p-002"></a>', note)
        index = (self.root / SOT / "index.md").read_text(encoding="utf-8")
        self.assertIn(note_id, index)
        self.assertIn("session, chat", index)
        self.assertEqual((self.root / note_rel(note_id, "session.md")).read_bytes(), session.encode())
        self.assertEqual(list((self.root / PROJECT_DIR /"sessions").glob("*.json")), [])
        markdown = {
            rel: data
            for rel, data in snapshot(self.root).items()
            if rel in {sot_rel(name) for name in ("index.md", "facts.md", "decisions.md", "assumptions.md")}
            or rel.endswith("/note.md")
        }
        for rel in markdown:
            (self.root / rel).unlink()
        rebuilt = run(self.root, "rebuild-views")
        self.assertEqual(rebuilt.returncode, 0, rebuilt.stderr)
        after = snapshot(self.root)
        for rel, data in markdown.items():
            self.assertEqual(after[rel], data, rel)

    def test_the_old_single_words_and_from_sources_are_refused(self):
        # 2.0.0-alpha.27: the capture words are two words joined by a hyphen; nothing maps the old ones.
        before = snapshot(self.root)
        for word in ("mail", "chat", "meeting", "session", "document", "fact", "from-sources"):
            refused = run(self.root, "add-to-sot", word, stdin="{}")
            self.assertEqual(refused.returncode, 2, word)
            self.assertIn(f"Refused: unknown word {word}.", refused.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse((V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot" / "references" / "from-sources.md").exists())

    def test_missing_word_stops_and_lists_the_words(self):
        # 2.0.0-alpha.29: no word and no input the script can read shows the words card once and writes nothing.
        before = snapshot(self.root)
        missing = run(self.root, "add-to-sot", "plain", stdin="")
        self.assertEqual(missing.returncode, 0, missing.stderr)
        for word in ("from-mail", "from-chat", "from-meeting", "from-session", "from-document", "add-fact",
                     "this-session", "dry-run"):
            self.assertIn(word, missing.stdout)
        self.assertEqual(missing.stdout.count("Card: Which word"), 1)
        self.assertNotIn("from-sources", missing.stdout)
        unknown = run(self.root, "add-to-sot", "banana")
        self.assertEqual(unknown.returncode, 2)
        self.assertIn("banana", unknown.stderr)
        self.assertEqual(changed(before, snapshot(self.root)), [])

    def test_show_sot_writes_nothing(self):
        payload = {
            "title": "Outbound messaging channel",
            "date": "2026-11-25",
            "slug": "outbound-channel",
            "extractor": {"passages": [{"kind": "fact", "who": "person A", "quote": "The feed stays on the current channel."}]},
        }
        self.assertEqual(run(self.root, "add-to-sot", "add-fact", stdin=json.dumps(payload)).returncode, 0)
        before = snapshot(self.root)
        shown = body_of(run(self.root, "show-sot"))
        self.assertFalse(shown["wrote"])
        self.assertIn("2026-11-25-outbound-channel", shown["text"])
        named = body_of(run(self.root, "show-sot", "none"))
        self.assertEqual(named["text"], shown["text"])
        self.assertFalse(named["wrote"])
        facts = body_of(run(self.root, "show-sot", "facts"))
        self.assertIn("(none)", facts["text"])
        about = body_of(run(self.root, "show-sot", "about-channel"))
        self.assertIn("The feed stays on the current channel.", about["text"])
        bad = run(self.root, "show-sot", "banana")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("about-<topic>", bad.stderr)
        self.assertEqual(changed(before, snapshot(self.root)), [])

    def test_secret_value_is_not_stored(self):
        payload = {
            "title": "A token arrived",
            "date": "2026-11-25",
            "slug": "token-arrived",
            "extractor": {
                "passages": [{
                    "kind": "document",
                    "who": "person A",
                    "quote": "The api_key=supersecretvalue must stay out of the note.",
                }]
            },
            "originals": [{"name": "mail.md", "text": "api_key=supersecretvalue\n"}],
        }
        result = body_of(run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload)))
        blob = b"".join(snapshot(self.root).values())
        self.assertNotIn(b"supersecretvalue", blob)
        note = (self.root / SOT / result["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("[redacted: secret]", note)
        self.assertIn("Redactions: secret", note)

    def test_a_binary_original_is_never_copied(self):
        staging = self.root / "staging"
        staging.mkdir()
        (staging / "screenshot-1.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00stand-in")
        before = snapshot(self.root)
        payload = {
            "title": "A screenshot",
            "date": "2026-11-25",
            "extractor": {"passages": [{"kind": "document", "who": "person A", "quote": "A line."}]},
            "originals": [{"name": "screenshot-1.png", "from": str(staging / "screenshot-1.png")}],
        }
        refused = run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("No binary is stored", refused.stderr)
        self.assertEqual(changed(before, snapshot(self.root)), [])

    def test_bad_original_name_is_refused(self):
        before = snapshot(self.root)
        payload = {
            "title": "Nope",
            "date": "2026-11-25",
            "extractor": {"passages": [{"kind": "document", "who": "person A", "quote": "A line."}]},
            "originals": [{"name": "../secret.txt", "text": "no"}],
        }
        refused = run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload))
        self.assertEqual(refused.returncode, 2)
        self.assertFalse((self.root.parent / "secret.txt").exists())
        self.assertEqual(changed(before, snapshot(self.root)), [])


class ThisSession(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.home = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(self.home, ignore_errors=True))
        init(self.root)
        git_identity(self.root)
        spec = self.root / SPECS / "person-b-feed" / "spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text(SPEC, encoding="utf-8")
        self.spec_bytes = spec.read_bytes()
        # The open question is on the log (2.0.0-alpha.35): add-to-sot never reads it from spec.md.
        from crav1_2.ids import new_id
        from crav1_2.repo import append_events
        from crav1_2.ship_git import event

        slice_id, self.question_id = new_id("slice"), new_id("question")
        append_events(self.root, [
            event("slice.created", {"slice": slice_id, "slug": "person-b-feed", "label": "Person B feed"}),
            event("question.opened", {"question": self.question_id, "slice": slice_id, "text": QUESTION})])
        self.setup_events = 2
        encoded = self.root.resolve().as_posix().replace("/", "-")
        folder = self.home / ".claude" / "projects" / encoded
        folder.mkdir(parents=True)
        line = {
            "type": "user",
            "message": {"role": "user", "content": ANSWER},
            "timestamp": "2026-11-26T10:02:00Z",
        }
        self.jsonl = folder / "sess.jsonl"
        self.jsonl.write_text(json.dumps(line) + "\n", encoding="utf-8")

    def _payload(self, **extra):
        payload = {
            "title": "Certificate alert",
            "date": "2026-11-26",
            "slug": "certificate-alert",
            "added_by": "person A",
            "vendor": "claude",
            "session_id": "sess-synthetic-1",
            "home": str(self.home),
            "at": "2026-11-26T10:05:00+01:00",
            "extractor": {
                "passages": [
                    {"kind": "session", "who": "user", "label": "finding", "quote": FINDING},
                    {
                        "kind": "session",
                        "who": "user",
                        "label": "answer",
                        "quote": ANSWER,
                        "answers": "who gets the certificate expiry alert",
                    },
                    {"kind": "session", "who": "assistant", "label": "decision", "quote": ASSISTANT},
                ]
            },
        }
        payload.update(extra)
        return payload

    def test_claude_checks_quotes_and_a_parked_run_resumes(self):
        parked = body_of(run(self.root, "add-to-sot", "this-session", stdin=json.dumps(self._payload())))
        self.assertFalse(parked["wrote"])
        self.assertIsNone(parked["ending"])
        self.assertEqual(parked["card"]["recommended"], "keep-all")
        self.assertTrue(parked["card"]["facts"])
        self.assertIn("(Recommended)", parked["card_text"])
        self.assertIn("unverified", parked["proposal"])
        self.assertFalse((self.root / note_rel("2026-11-26-certificate-alert")).exists())
        session = next((self.root / PROJECT_DIR /"sessions").glob("s-*.json"))
        stored = json.loads(session.read_text(encoding="utf-8"))
        self.assertEqual(stored["status"], "parked")
        self.jsonl.unlink()
        resumed = body_of(run(
            self.root,
            "add-to-sot",
            "this-session",
            "keep-all",
            stdin=json.dumps({"card": "keep-all"}),
        ))
        self.assertTrue(resumed["wrote"])
        self.assertTrue(resumed["ending"].startswith("Run next:"))
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}spec link-notes person-b-feed`", resumed["ending"])
        self.assertNotRegex(resumed["ending"], r"(?m)^Next:")
        self.assertEqual(resumed["ending"].count("Also recorded:"), 1)
        note = (self.root / SOT / resumed["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("Quotes: checked against the session file.", note)
        self.assertIn("· verified", note)
        self.assertIn("· unverified", note)
        self.assertIn("ai-summary", note)
        self.assertIn(f"answers: who gets the certificate expiry alert", note)
        self.assertIn("Captured from: live context", note)
        self.assertIn("Vendor: claude", note)
        events = [
            json.loads(line)
            for line in (self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        kinds = [event["type"] for event in events]
        self.assertEqual(kinds[self.setup_events], "note.added")
        self.assertIn("fact.cited", kinds)
        self.assertIn("answer.matched", kinds)
        matched = next(event for event in events if event["type"] == "answer.matched")
        self.assertEqual(matched["data"]["question"], self.question_id)
        self.assertEqual(matched["data"]["spec"], "person-b-feed")
        self.assertEqual((self.root / SPECS / "person-b-feed" / "spec.md").read_bytes(), self.spec_bytes)
        self.assertNotIn(b"Answered:", self.spec_bytes)
        ended = json.loads(session.read_text(encoding="utf-8"))
        self.assertEqual(ended["status"], "ended")
        again = self._payload(at="2026-11-26T18:00:00+01:00")
        again["extractor"]["passages"].append({
            "kind": "session", "who": "user", "label": "open", "quote": "Person A still owes the expiry owner.",
        })
        extended = body_of(run(self.root, "add-to-sot", "this-session", "keep-all", stdin=json.dumps(again)))
        self.assertEqual(extended["note_id"], resumed["note_id"])
        more = [
            json.loads(line)
            for line in (self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(more[-1]["type"], "note.extended")
        self.assertEqual(more[-1]["data"]["passages"], 1)
        text = (self.root / SOT / resumed["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertEqual(text.count(ANSWER), 1)
        self.assertIn("Person A still owes the expiry owner.", text)
        self.assertIn('<a id="p-004"></a>', text)

    def test_cursor_marks_quotes_unchecked_even_when_a_file_has_them(self):
        payload = self._payload(vendor="cursor", session_file=str(self.jsonl))
        result = body_of(run(self.root, "add-to-sot", "this-session", "keep-all", stdin=json.dumps(payload)))
        self.assertIsNone(result["card"]["recommended"])
        self.assertNotIn("facts", result["card"])
        self.assertIn("Missing fact", result["card_text"] if result["card_text"] else "Missing fact: " + result["card"]["missing_fact"])
        self.assertNotIn("(Recommended)", result.get("card_text") or "")
        note = (self.root / SOT / result["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("Quotes: not checked against a file.", note)
        self.assertNotIn("· verified", note)
        self.assertNotIn("· unverified", note)
        self.assertIn("ai-summary", note)
        events = (self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8")
        self.assertIn("answer.matched", events)
        self.assertNotIn("fact.cited", events)
        self.assertEqual((self.root / SPECS / "person-b-feed" / "spec.md").read_bytes(), self.spec_bytes)

    def test_codex_session_file_verifies_a_quote(self):
        quote = "Person A keeps the feed on the current channel."
        path = self.home / ".codex" / "sessions" / "2026" / "11" / "26" / "rollout.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"cwd": self.root.resolve().as_posix(), "text": quote}) + "\n", encoding="utf-8")
        payload = {
            "title": "Feed stays",
            "date": "2026-11-26",
            "slug": "feed-stays",
            "vendor": "codex",
            "home": str(self.home),
            "extractor": {"passages": [{"kind": "session", "who": "user", "label": "finding", "quote": quote}]},
        }
        result = body_of(run(self.root, "add-to-sot", "this-session", "keep-all", stdin=json.dumps(payload)))
        note = (self.root / SOT / result["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("Quotes: checked against the session file.", note)
        self.assertIn("· verified", note)

    def test_dry_run_and_stop_write_nothing(self):
        before = snapshot(self.root)
        dry = body_of(run(self.root, "add-to-sot", "this-session", "dry-run", "verbose", stdin=json.dumps(self._payload())))
        self.assertTrue(dry["dry_run"])
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}spec link-notes person-b-feed`", dry["ending"])
        self.assertNotIn("Also recorded:", dry["ending"])
        self.assertIn(ANSWER, dry["note_markdown"])
        self.assertIn("· verified", dry["note_markdown"])
        self.assertIn("· unverified", dry["note_markdown"])
        stopped = body_of(run(self.root, "add-to-sot", "this-session", "stop", stdin=json.dumps(self._payload())))
        self.assertFalse(stopped["wrote"])
        self.assertTrue(stopped["ending"].startswith("Run next: nothing needed now."))
        self.assertNotIn("Also recorded:", stopped["ending"])
        self.assertEqual(changed(before, snapshot(self.root)), [])

    def test_pick_some_keeps_the_numbered_line(self):
        result = body_of(run(
            self.root,
            "add-to-sot",
            "this-session",
            "pick-some",
            "2",
            stdin=json.dumps(self._payload()),
        ))
        note = (self.root / SOT / result["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn(ANSWER, note)
        self.assertNotIn(FINDING, note)
        self.assertNotIn(ASSISTANT, note)
        self.assertIn('<a id="p-001"></a>', note)
        self.assertNotIn("p-002", note)


class Cards(unittest.TestCase):
    def test_a_recommendation_needs_a_backing_fact(self):
        empty = build_keep_card([])
        self.assertIsNone(empty["recommended"])
        self.assertNotIn("facts", empty)
        self.assertEqual(card_problems(empty), [])
        backed = build_keep_card(["F-0001"])
        self.assertEqual(backed["recommended"], "keep-all")
        self.assertEqual(backed["facts"], ["F-0001"])
        self.assertEqual(card_problems(backed), [])
        self.assertEqual(len(backed["options"]), 3)
        for option in backed["options"]:
            self.assertRegex(option["word"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
            self.assertTrue(option["impact"])
            self.assertTrue(option["undo"])
        bare = dict(backed)
        bare.pop("facts")
        self.assertTrue(card_problems(bare))
        short = dict(empty)
        short["options"] = short["options"][:1]
        self.assertTrue(any("2 to 4" in problem for problem in card_problems(short)))


class MailCapture(unittest.TestCase):
    """Mail passages keep their day, the runner, the .eml, and real names."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init(self.root)
        git_identity(self.root)
        self.inbox = self.root / "inbox"
        self.inbox.mkdir()
        self.eml = self.inbox / "thread.eml"
        self.eml.write_text(
            "From: sample-org <sample-org@example.com>\n"
            "Date: Tue, 24 Nov 2026 15:57:00 +0100\n"
            "\n"
            "sample-org <sample-org@example.com> said the channel is agreed.\n"
            "api_key=supersecretvalue\n",
            encoding="utf-8",
        )
        self.quote = "sample-org <sample-org@example.com> said the channel is agreed."

    def _spec(self, slug):
        path = self.root / SPECS / slug / "spec.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("## Constraints\n- The channel stays.\n", encoding="utf-8")
        return path

    def _payload(self, **extra):
        payload = {
            "title": "Outbound channel",
            "date": "2026-11-24",
            "slug": "outbound-channel",
            "source": "inbox/thread.eml",
            "extractor": {
                "passages": [
                    {
                        "kind": "mail",
                        "who": "sample-org",
                        "when": "2026-11-24 15:57+01:00",
                        "quote": self.quote,
                    },
                    {
                        "kind": "mail",
                        "who": "sample-org",
                        "when": "09:12",
                        "quote": "The same-day line keeps the clock time.",
                    },
                ]
            },
        }
        payload.update(extra)
        return payload

    def test_mail_keeps_the_day_the_runner_the_file_and_the_names(self):
        spec = self._spec("person-b-feed")
        before_spec = spec.read_bytes()
        today = datetime.now().astimezone().date().isoformat()
        dry = body_of(run(self.root, "add-to-sot", "from-mail", "dry-run", stdin=json.dumps(self._payload())))
        self.assertFalse(dry["wrote"])
        self.assertTrue(dry["ending"].startswith("Run next:"))
        self.assertIn(f'`{kit_names.COMMAND_PREFIX}spec link-notes person-b-feed`', dry["ending"])
        self.assertNotIn("Pick one:", dry["ending"])
        self.assertNotRegex(dry["ending"], r"(?m)^Next:")
        self.assertFalse((self.root / SOT).exists() and any((self.root / SOT).rglob("thread.eml")))
        written = body_of(run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(self._payload())))
        self.assertTrue(written["wrote"])
        self.assertEqual(written["note_id"], "2026-11-24-outbound-channel")
        note = (self.root / SOT / written["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("Date: 2026-11-24 · Added: %s by tester" % today, note)
        if today != "2026-11-24":
            self.assertNotIn("Added: 2026-11-24 by", note)
        self.assertIn("sample-org, 2026-11-24 15:57+01:00", note)
        self.assertIn("sample-org, 09:12", note)
        self.assertIn(self.quote, note)
        self.assertIn("Originals: thread.eml", note)
        self.assertNotIn("[redacted: personal data]", note)
        copied = (self.root / note_rel(written["note_id"], "thread.eml")).read_text(encoding="utf-8")
        self.assertIn("sample-org", copied)
        self.assertIn("sample-org@example.com", copied)
        self.assertNotIn("supersecretvalue", copied)
        self.assertIn("[redacted: secret]", copied)
        stored = {
            rel: data
            for rel, data in snapshot(self.root).items()
            if rel.startswith(f"{SOT}/") or rel.startswith(f"{PROJECT_DIR}/")
        }
        blob = b"".join(stored.values())
        self.assertNotIn(b"supersecretvalue", blob)
        self.assertNotIn(b"[redacted: personal data]", blob)
        self.assertIn(b"supersecretvalue", (self.root / "inbox" / "thread.eml").read_bytes())
        self.assertEqual(spec.read_bytes(), before_spec)
        self.assertIn(f'`{kit_names.COMMAND_PREFIX}spec link-notes person-b-feed`', written["ending"])
        self.assertEqual(written["ending"].count("Also recorded:"), 1)
        event = json.loads((self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8").strip())
        self.assertEqual(event["data"]["added"], today)
        self.assertEqual(event["data"]["added_by"], "tester")
        self.assertEqual(event["data"]["date"], "2026-11-24")
        self.assertEqual(event["data"]["passage_list"][0]["when"], "2026-11-24 15:57+01:00")
        self.assertEqual(event["data"]["files"], ["thread.eml"])

    def test_eml_word_is_copied_when_the_extractor_omits_it(self):
        payload = self._payload()
        del payload["source"]
        written = body_of(run(
            self.root, "add-to-sot", "from-mail", "inbox/thread.eml", stdin=json.dumps(payload),
        ))
        copied = self.root / note_rel(written["note_id"], "thread.eml")
        self.assertTrue(copied.is_file())
        self.assertNotIn("supersecretvalue", copied.read_text(encoding="utf-8"))
        self.assertIn(f"{kit_names.COMMAND_PREFIX}spec link-notes", written["ending"])

    def test_added_by_cannot_be_a_speaker(self):
        before = snapshot(self.root)
        refused = run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(self._payload(added_by="SAMPLE-ORG")))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("not a speaker label", refused.stderr)
        self.assertEqual(changed(before, snapshot(self.root)), [])
        subprocess.run(["git", "config", "user.name", "sample-org"], cwd=self.root, check=True)
        after_rename = snapshot(self.root)
        again = run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(self._payload()))
        self.assertEqual(again.returncode, 2, again.stderr)
        self.assertIn("not a speaker label", again.stderr)
        self.assertEqual(changed(after_rename, snapshot(self.root)), [])
        named = body_of(run(
            self.root, "add-to-sot", "from-mail", stdin=json.dumps(self._payload(added_by="Sam Example")),
        ))
        note = (self.root / SOT / named["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("by Sam Example", note)
        self.assertNotIn("by sample-org", note)
        self.assertNotIn("by tester", note)

    def test_missing_runner_name_is_refused(self):
        root = temp_dir()
        home = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(home, ignore_errors=True))
        init(root)
        inbox = root / "inbox"
        inbox.mkdir()
        (inbox / "thread.eml").write_text("Hello from sample-org.\n", encoding="utf-8")
        payload = {
            "title": "Outbound channel",
            "date": "2026-11-24",
            "slug": "outbound-channel",
            "source": "inbox/thread.eml",
            "extractor": {
                "passages": [{
                    "kind": "mail",
                    "who": "sample-org",
                    "when": "2026-11-24 15:57",
                    "quote": "Hello from sample-org.",
                }]
            },
        }
        refused = run(
            root,
            "add-to-sot",
            "from-mail",
            stdin=json.dumps(payload),
            env={
                "HOME": str(home),
                "GIT_CONFIG_GLOBAL": str(home / "none"),
                "GIT_CONFIG_NOSYSTEM": "1",
            },
        )
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("git user.name", refused.stderr)
        self.assertFalse((root / SOT).exists() and any((root / SOT).rglob("note.md")))

    def test_run_next_asks_when_the_spec_is_not_clear(self):
        self._spec("gateway-options")
        self._spec("person-b-feed")
        vague = body_of(run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(self._payload())))
        ending = vague["ending"]
        self.assertTrue(ending.startswith("Run next:"))
        self.assertIn(f'`{kit_names.COMMAND_PREFIX}spec link-notes <spec-slug>`', ending)
        self.assertIn("Which spec should this mail go into? Pick one: gateway-options, person-b-feed.", ending)
        self.assertNotRegex(ending, r"(?m)^Next:")
        self.assertNotIn("edit ", ending)
        named = self._payload()
        named["extractor"]["passages"][0]["quote"] = "The person-b-feed channel is agreed."
        clear = body_of(run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(named)))
        self.assertIn(f'`{kit_names.COMMAND_PREFIX}spec link-notes person-b-feed`', clear["ending"])
        self.assertNotIn("Pick one:", clear["ending"])
        self.assertNotIn("<spec-slug>", clear["ending"])

    def test_fact_suggestion_has_no_file_and_names_are_not_redacted(self):
        from crav1_2.redact import redact_text

        self._spec("person-b-feed")
        text, kinds = redact_text("sample-org <sample-org@example.com> set api_key=supersecretvalue")
        self.assertIn("sample-org", text)
        self.assertIn("sample-org@example.com", text)
        self.assertNotIn("supersecretvalue", text)
        self.assertNotIn("[redacted: personal data]", text)
        self.assertEqual(kinds, ["secret"])
        payload = {
            "title": "Outbound channel",
            "date": "2026-11-24",
            "slug": "outbound-channel",
            "extractor": {"passages": [{
                "kind": "fact",
                "who": "sample-org",
                "quote": "sample-org keeps the channel on the current path.",
            }]},
        }
        written = body_of(run(self.root, "add-to-sot", "add-fact", stdin=json.dumps(payload)))
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}spec link-notes person-b-feed`", written["ending"])
        self.assertNotIn(".eml", written["ending"])
        note = (self.root / SOT / written["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn("sample-org keeps the channel", note)

    def test_instructions_keep_names_and_do_not_run_the_suggestion(self):
        skill = (V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot" / "SKILL.md").read_text(encoding="utf-8")
        capture = (V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot" / "references" / "capture.md").read_text(encoding="utf-8")
        agent = (V2 / "agents" / f"{kit_names.SKILL_PREFIX}source-extractor-agent.md").read_text(encoding="utf-8")
        self.assertIn("Do not run it.", skill)
        self.assertIn("personal data]", skill)
        self.assertIn("YYYY-MM-DD HH:MM", capture)
        self.assertIn("HH:MM", capture)
        self.assertIn("`source`", capture)
        self.assertIn("git config user.name", capture)
        self.assertNotIn("Use person A, person B", capture)
        self.assertIn("YYYY-MM-DD HH:MM", agent)
        self.assertIn("[redacted: personal data]", agent)
        self.assertNotIn("Use person A, person B, and person B.", agent)


class WordPick(unittest.TestCase):
    """2.0.0-alpha.29 (decision 30): with no word, the script picks the word the input plainly shows."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init(self.root)
        git_identity(self.root)
        (self.root / "inbox").mkdir()
        (self.root / "inbox" / "thread.eml").write_text(
            "From: sample-org <sample-org@example.com>\n"
            "Date: Tue, 24 Nov 2026 15:57:00 +0100\n"
            "Subject: The channel\n"
            "\n"
            "The channel is agreed for the feed.\n",
            encoding="utf-8",
        )

    def _payload(self):
        return {"title": "Channel agreed", "date": "2026-11-24", "slug": "channel-agreed",
                "source": "inbox/thread.eml",
                "extractor": {"passages": [{"kind": "mail", "who": "sample-org",
                                            "quote": "The channel is agreed for the feed."}]}}

    def test_mail_with_no_word_is_from_mail(self):
        dry = body_of(run(self.root, "add-to-sot", "dry-run", stdin=json.dumps(self._payload())))
        self.assertFalse(dry["wrote"])
        self.assertEqual(dry["picked"], "from-mail")
        self.assertIn("Captured as from-mail (picked from the input).", dry["ending"])
        written = body_of(run(self.root, "add-to-sot", stdin=json.dumps(self._payload())))
        self.assertTrue(written["wrote"])
        self.assertEqual(written["picked"], "from-mail")
        self.assertIn("Captured as from-mail (picked from the input).", written["ending"])
        event = json.loads((self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8").strip())
        self.assertEqual(event["data"]["kinds"], ["mail"])
        self.assertTrue((self.root / note_rel(written["note_id"], "thread.eml")).is_file())
        # The pick alone, from the file name: read-only.
        before = snapshot(self.root)
        picked = body_of(run(self.root, "add-to-sot", "pick-word", "inbox/thread.eml", stdin=""))
        self.assertEqual(picked["word"], "from-mail")
        self.assertEqual(changed(before, snapshot(self.root)), [])
        from crav1_2.intake import pick_word

        self.assertEqual(pick_word(None, {"text": "From: person A <a@example.com>\nSubject: hi\n\nBody."})[0],
                         "from-mail")

    def test_url_is_from_pr(self):
        from crav1_2.intake import pick_word

        for source in ("https://github.com/sample-org/sample-repo/pull/12",
                       "https://dev.azure.com/sample-org/sample-project/_git/sample-repo/pullrequest/7", "#12"):
            with self.subTest(source=source):
                self.assertEqual(pick_word(source, {})[0], "from-pr")
        before = snapshot(self.root)
        picked = body_of(run(self.root, "add-to-sot", "pick-word", "https://github.com/sample-org/sample-repo/pull/12",
                             stdin=""))
        self.assertEqual((picked["word"], picked["reason"]), ("from-pr", "a pull request URL"))
        self.assertEqual(changed(before, snapshot(self.root)), [])
        # The other plain inputs.
        self.assertEqual(pick_word(None, {"text": "[10:42] person A: we ship on Friday\n[10:43] person B: agreed"})[0],
                         "from-chat")
        self.assertEqual(pick_word(None, {"text": "Attendees: person A, person B\nAgenda\n- the feed"})[0],
                         "from-meeting")
        self.assertEqual(pick_word("notes.docx", {})[0], "from-document")
        self.assertEqual(pick_word(None, {"text": "The feed stays on the current channel."})[0], "add-fact")
        self.assertEqual(pick_word("this session", {})[0], "from-session")
        self.assertEqual(pick_word(str(self.root), {})[0], "import-repo")

    def test_unclear_input_shows_one_card(self):
        before = snapshot(self.root)
        payload = {"title": "Mixed", "extractor": {"passages": [
            {"kind": "chat", "who": "person A", "quote": "We ship on Friday."},
            {"kind": "document", "who": "person B", "quote": "The release note says Monday."}]}}
        shown = run(self.root, "add-to-sot", "plain", stdin=json.dumps(payload))
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertEqual(shown.stdout.count("Card: Which word for"), 1)
        self.assertIn("`from-chat`", shown.stdout)
        body = body_of(run(self.root, "add-to-sot", stdin=json.dumps(payload)))
        self.assertFalse(body["wrote"])
        self.assertIsNone(body["picked"])
        self.assertIsNone(body["ending"])
        self.assertEqual(changed(before, snapshot(self.root)), [])
        mixed = body_of(run(self.root, "add-to-sot", "pick-word", stdin=json.dumps(
            {"originals": [{"name": "thread.eml"}, {"name": "notes.docx"}]})))
        self.assertIsNone(mixed["word"])
        self.assertEqual(mixed["card_text"].count("Card: Which word for"), 1)


class Contradiction(unittest.TestCase):
    """2.0.0-alpha.29: a quote that contradicts an existing passage opens exactly one question naming both."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init(self.root)
        git_identity(self.root)

    def _events(self):
        text = (self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def test_contradicting_quote_opens_one_question(self):
        first = body_of(run(self.root, "add-to-sot", "add-fact", stdin=json.dumps({
            "title": "Export window", "date": "2026-11-20", "slug": "export-window",
            "extractor": {"passages": [{"who": "person A", "quote": "The export runs at 02:00."}]}})))
        target = f"{first['note_id']}#p-001"
        payload = {"title": "Export moved", "date": "2026-11-24", "slug": "export-moved", "extractor": {"passages": [
            {"kind": "chat", "who": "person B", "quote": "The export now runs at 03:00.", "contradicts": target},
            {"kind": "chat", "who": "person B", "quote": "The partner agreed."}]}}
        dry = body_of(run(self.root, "add-to-sot", "from-chat", "dry-run", "verbose", stdin=json.dumps(payload)))
        self.assertEqual([event["type"] for event in dry["events"]], ["note.added", "question.opened"])
        second = body_of(run(self.root, "add-to-sot", "from-chat", stdin=json.dumps(payload)))
        questions = [event["data"] for event in self._events() if event["type"] == "question.opened"]
        self.assertEqual(len(questions), 1)
        text = questions[0]["text"]
        self.assertIn(f"Note {second['note_id']} p-001", text)
        self.assertIn(f"note {first['note_id']} p-001", text)
        self.assertIn("The export now runs at 03:00.", text)
        self.assertIn("The export runs at 02:00.", text)
        self.assertIn("Recommended:", text)
        note = next(event for event in self._events() if event["type"] == "note.added"
                    and event["data"]["note"] == second["note_id"])["data"]
        self.assertNotIn("contradicts", note["passage_list"][0])
        refused = run(self.root, "add-to-sot", "from-chat", stdin=json.dumps({**payload, "slug": "other", "extractor": {
            "passages": [{"kind": "chat", "who": "person B", "quote": "No.", "contradicts": "2026-01-01-none#p-001"}]}}))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("not a passage in the SoT", refused.stderr)

    def test_note_marks_are_events(self):
        payload = {"title": "Feed owner", "date": "2026-11-24", "slug": "feed-owner",
                   "marks": [{"mark": "used_by", "value": "spec feed-intake"},
                             {"mark": "waiting_for", "value": "person B to confirm the window"}],
                   "extractor": {"passages": [{"who": "person A", "quote": "Person B owns the feed."}]}}
        result = body_of(run(self.root, "add-to-sot", "add-fact", stdin=json.dumps(payload)))
        marked = [event["data"] for event in self._events() if event["type"] == "note.marked"]
        self.assertEqual(marked, [
            {"note": result["note_id"], "mark": "used_by", "value": "spec feed-intake"},
            {"note": result["note_id"], "mark": "waiting_for", "value": "person B to confirm the window"}])
        note = next(event for event in self._events() if event["type"] == "note.added")["data"]
        for key in ("used_by", "later_for", "waiting_for", "marks"):
            self.assertNotIn(key, note)
        page = (self.root / note_rel(result["note_id"], "note.md")).read_text(encoding="utf-8")
        self.assertIn("Used by: spec feed-intake", page)
        self.assertIn("Waiting for: person B to confirm the window", page)
        bad = run(self.root, "add-to-sot", "add-fact", stdin=json.dumps({**payload, "marks": [
            {"mark": "blocked_by", "value": "x"}]}))
        self.assertEqual(bad.returncode, 2)
        self.assertIn("used_by, later_for or waiting_for", bad.stderr)


class OneX(unittest.TestCase):
    def test_v1_names_do_not_match_crav1_2(self):
        import re

        # 2.0.0-alpha.49: a 1.x name is told apart by what the 1.x tree holds, never by the prefix alone. Before the
        # swap-over the interim 2.0 prefix also keeps a 2.0 name out of the 1.x pattern; from it, the final 2.0 names
        # share the 1.x prefix, and the 1.x scripts read only the 1.x tree (v1/), which holds no 2.0 skill or agent.
        pattern = re.compile(r"crav1-[a-z]")
        self.assertIsNotNone(pattern.match("crav1-help"))
        one_x_skills = {path.name for path in (ONE_X_TREE / ".cursor" / "skills" / "crav1").iterdir()
                        if (path / "SKILL.md").is_file()}
        one_x_agents = {path.stem for path in (ONE_X_TREE / ".cursor" / "agents").glob("*.md")}
        self.assertIn("crav1-help", one_x_skills)
        self.assertIn("crav1-spec-reviewer-agent", one_x_agents)
        for name in (f"{kit_names.SKILL_PREFIX}add-to-sot", f"{kit_names.SKILL_PREFIX}what-do-we-know", f"{kit_names.SKILL_PREFIX}spec", f"{kit_names.SKILL_PREFIX}source-extractor-agent", f"{kit_names.SKILL_PREFIX}gap-finder-agent"):
            with self.subTest(name=name):
                self.assertNotIn(name, one_x_skills | one_x_agents, "a 2.0 name that is a 1.x skill or agent name")
                if not SWAPPED:
                    self.assertIsNone(pattern.match(name), name)
        for script in ("kit-lint.py", "gen-skill-docs.py", "sync-crav1-claude.py"):
            self.assertIn("crav1-[a-z]", (ONE_X_TREE / "scripts" / script).read_text(encoding="utf-8"), script)


if __name__ == "__main__":
    unittest.main()
