"""Audit item 6: mail capture uses the engine's one date and signature parser.

Invented content and generic names only (sample-org, person A, person B).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.intake import stamp_mail_passages
from crav1_2.mail_parse import format_when, mail_view, read_messages, split_body
from crav1_2.paths import note_rel

import mail_fixtures as fx
from support import V2, snapshot, temp_dir


def run(repo, *args, stdin=None):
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


class MailParser(unittest.TestCase):
    """The parser on its own: split, dates, and dropped lines."""

    def test_fifteen_messages_with_their_own_dates(self):
        messages = read_messages(fx.thread())
        self.assertEqual(len(messages), 15)
        self.assertEqual([message.when for message in messages], fx.WHENS)
        self.assertEqual(messages[8].date_problem, "the message has no Date header")
        self.assertEqual({message.who for message in messages}, {"Person A", "Person B", "Person C"})

    def test_signature_boilerplate_and_quoted_history_are_left_out(self):
        messages = read_messages(fx.thread())
        own = [paragraph for message in messages for paragraph in message.paragraphs]
        signature = [line for message in messages for line in message.signature]
        boilerplate = [line for message in messages for line in message.boilerplate]
        for line in fx.SIGNATURE_LINES:
            self.assertIn(line, signature)
            self.assertFalse(any(line in paragraph for paragraph in own), line)
        self.assertEqual(sorted(boilerplate), sorted(fx.BOILERPLATE_LINES))
        self.assertFalse(any(paragraph.startswith(">") for paragraph in own))
        self.assertNotIn("Sent: Thursday, November 19, 2026 9:00 AM", " ".join(own))
        # A wrapped paragraph is one line, so one passage can quote it whole.
        self.assertIn("The late file is accepted this once. Please send future files before 05:00.", own)

    def test_crlf_and_lf_mails_agree(self):
        lf = mail_view(fx.thread("\n"), "inbox/thread.eml")
        crlf = mail_view(fx.thread("\r\n"), "inbox/thread.eml")
        self.assertEqual(lf, crlf)
        self.assertFalse(any("\r" in p for m in crlf["messages"] for p in m["paragraphs"]))

    def test_a_thanks_that_opens_a_message_does_not_swallow_it(self):
        own, signature, _boiler, _quoted = split_body("Thanks!\n\nThe retry count is three.\n")
        self.assertEqual(own, ["The retry count is three."])
        self.assertEqual(signature, ["Thanks!"])
        own, signature, _boiler, _quoted = split_body("Thanks, this works.\nRegards,\nPerson A\nSample-org\n")
        self.assertEqual(own, ["Thanks, this works."])
        self.assertEqual(signature, ["Regards,", "Person A", "Sample-org"])

    def test_a_long_tail_after_a_sign_off_is_not_a_signature(self):
        body = "Hi.\nBest,\n" + "\n".join(f"Step {n} of the sample-org runbook." for n in range(1, 9)) + "\n"
        own, signature, _boiler, _quoted = split_body(body)
        self.assertEqual(signature, ["Best,"])
        self.assertIn("Step 8 of the sample-org runbook.", own[-1])

    def test_dates(self):
        self.assertEqual(format_when("Tue, 24 Nov 2026 15:57:00 +0100"), "2026-11-24 15:57+01:00")
        self.assertEqual(format_when("Tue, 24 Nov 2026 15:57:00 -0000"), "2026-11-24 15:57")
        self.assertEqual(format_when("Thursday, November 19, 2026 9:00 AM"), "2026-11-19 09:00")
        self.assertIsNone(format_when("next Tuesday"))
        self.assertIsNone(format_when(None))

    def test_unreadable_date_is_named_not_guessed(self):
        raw = b"From: Person A <a@sample-org.example>\nDate: sometime soon\n\nThe window moves.\n"
        [message] = read_messages(raw)
        self.assertIsNone(message.when)
        self.assertEqual(message.date_problem, "the message's Date header cannot be read")

    def test_secret_values_never_reach_the_extractor(self):
        raw = b"From: Person A <a@sample-org.example>\nDate: Tue, 24 Nov 2026 15:57:00 +0100\n\napi_key=supersecretvalue for the feed\n"
        view = mail_view(raw, "inbox/key.eml")
        self.assertNotIn("supersecretvalue", json.dumps(view))
        passages = [{"kind": "mail", "who": "Person A", "quote": view["messages"][0]["paragraphs"][0]}]
        stamped, _map, report = stamp_mail_passages(passages, raw, "2026-11-28")
        self.assertEqual(stamped[0]["when"], "2026-11-24 15:57+01:00")
        self.assertEqual(report["unmatched"], [])


class MailCaptureUsesTheParser(unittest.TestCase):
    """mail-messages and add-to-sot agree, because both go through one parser."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.assertEqual(run(self.root, "init").returncode, 0)
        subprocess.run(["git", "init"], cwd=self.root, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "tester"], cwd=self.root, check=True)
        (self.root / "inbox").mkdir()

    def _write(self, name, data):
        (self.root / "inbox" / name).write_bytes(data)
        return f"inbox/{name}"

    def _payload(self, source, passages, know=None):
        extractor = {"passages": passages}
        if know is not None:
            extractor["know"] = know
        return {"title": "Feed window", "date": "2026-11-28", "slug": "feed-window",
                "source": source, "extractor": extractor}

    def _capture(self, source, passages, know=None, *words):
        payload = self._payload(source, passages, know)
        return body_of(run(self.root, "add-to-sot", "from-mail", *words, stdin=json.dumps(payload)))

    def _extractor_from_view(self, view):
        """What a model would return from mail-messages: one passage per paragraph, no time."""
        passages = []
        for message in view["messages"]:
            for paragraph in message["paragraphs"]:
                passages.append({"kind": "mail", "who": message["who"], "quote": paragraph})
        return passages

    def test_mail_messages_is_read_only_and_ends_with_run_next(self):
        source = self._write("thread.eml", fx.thread())
        before = snapshot(self.root)
        view = body_of(run(self.root, "mail-messages", source))
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(view["wrote"])
        self.assertEqual(len(view["messages"]), 15)
        self.assertEqual(view["undated"], [9])
        self.assertTrue(view["ending"].startswith("Run next:"))
        self.assertEqual(view["ending"].count("Run next:"), 1)
        plain = run(self.root, "mail-messages", source, "plain")
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn("15 messages", plain.stdout)
        refused = run(self.root, "mail-messages")
        self.assertEqual(refused.returncode, 2)

    def test_same_stamps_and_drops_through_the_single_parser(self):
        source = self._write("thread.eml", fx.thread())
        view = body_of(run(self.root, "mail-messages", source))
        passages = self._extractor_from_view(view)
        # The model also sent signature lines and wrong times; the script decides.
        passages.append({"kind": "mail", "who": "Person A", "quote": "Person A | Sample-org data team"})
        passages.append({"kind": "mail", "who": "Person A", "quote": "Sample-org data team"})
        passages.append({"kind": "mail", "who": "Person B", "quote": "Sent from my iPhone"})
        for passage in passages:
            passage["when"] = "2026-11-28 09:00"
        agreed = next(i for i, p in enumerate(passages) if "agreed long term" in p["quote"])
        signature = next(i for i, p in enumerate(passages) if p["quote"] == "Sample-org data team")
        know = [{"heading": "What was agreed?", "body": "The channel is agreed long term.",
                 "cites": [signature, agreed]}]
        result = self._capture(source, passages, know, "dry-run", "verbose")
        stored = result["events"][0]["data"]["passage_list"]
        expected = {}
        for message in view["messages"]:
            for paragraph in message["paragraphs"]:
                expected[paragraph] = message["when"]
        self.assertEqual({row["quote"] for row in stored}, set(expected))
        for row in stored:
            self.assertEqual(row.get("when"), expected[row["quote"]], row["quote"])
        report = result["mail"]
        self.assertEqual(report["messages"], 15)
        self.assertEqual(report["stamped"], len(expected) - 1)
        self.assertEqual([row["message"] for row in report["undated"]], [9])
        self.assertEqual(sorted(row["quote"] for row in report["dropped"]),
                         ["Person A | Sample-org data team", "Sample-org data team"])
        self.assertEqual(report["unmatched"], [])
        self.assertIn("No time set: message 9", result["mail_text"])
        # The know block's cite on a dropped signature line is gone; the other one moved with its passage.
        know_block = result["events"][0]["data"]["know"][0]
        by_id = {row["id"]: row["quote"] for row in stored}
        self.assertEqual([by_id[cite] for cite in know_block["cites"]],
                         ["The old list is closed. The channel is agreed long term."])

    def test_crlf_and_lf_capture_the_same_passages(self):
        lf = self._write("lf.eml", fx.thread("\n"))
        crlf = self._write("crlf.eml", fx.thread("\r\n"))
        passages = self._extractor_from_view(body_of(run(self.root, "mail-messages", lf)))
        one = self._capture(lf, passages, None, "dry-run", "verbose")
        two = self._capture(crlf, passages, None, "dry-run", "verbose")
        self.assertEqual(one["events"][0]["data"]["passage_list"], two["events"][0]["data"]["passage_list"])
        self.assertEqual(one["mail"], two["mail"])

    def test_a_quote_whose_message_has_no_date_is_reported_not_guessed(self):
        source = self._write("thread.eml", fx.thread())
        passages = [{"kind": "mail", "who": "Person A", "when": "2026-11-20 08:00",
                     "quote": "The support queue is staffed on weekdays only."}]
        result = self._capture(source, passages, None, "verbose")
        self.assertTrue(result["wrote"])
        stored = result["events"][0]["data"]["passage_list"][0]
        self.assertNotIn("when", stored)
        self.assertEqual(result["mail"]["undated"][0]["message"], 9)
        self.assertEqual(result["mail"]["undated"][0]["why"], "the message has no Date header")
        note = (self.root / note_rel(result["note_id"])).read_text(encoding="utf-8")
        self.assertNotIn("2026-11-20 08:00", note)
        self.assertNotIn("2026-11-28", note.split("Added:", 1)[1].split("\n", 1)[1])

    def test_a_quote_the_parser_cannot_find_is_reported(self):
        source = self._write("thread.eml", fx.thread())
        passages = [{"kind": "mail", "who": "Person A", "when": "09:12", "quote": "A line that is not in the mail."}]
        result = self._capture(source, passages, None, "dry-run", "verbose")
        self.assertEqual(result["mail"]["unmatched"], [{"quote": "A line that is not in the mail.", "when_given": "09:12"}])
        self.assertIn("Not found in the mail file", result["mail_text"])
        self.assertIn("not checked", result["mail_text"])

    def test_only_signature_passages_are_refused(self):
        source = self._write("thread.eml", fx.thread())
        payload = self._payload(source, [{"kind": "mail", "who": "Person A", "quote": "Person A | Sample-org data team"}])
        refused = run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(payload))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("signature", refused.stderr)


class SkillTextLeavesParsingToTheScript(unittest.TestCase):
    def test_extractor_and_capture_text_do_not_ask_the_model_to_date_or_drop(self):
        agent = (V2 / "agents" / f"{kit_names.SKILL_PREFIX}source-extractor-agent.md").read_text(encoding="utf-8")
        capture = (V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot" / "references" / "capture.md").read_text(encoding="utf-8")
        for text in (agent, capture):
            self.assertNotIn("Date header", text)
            self.assertNotIn("Omit a signature", text)
            self.assertNotIn("Do not send those passages", text)
        self.assertIn("mail-messages", capture)
        self.assertIn("Do not set `when` on a mail passage", agent)


if __name__ == "__main__":
    unittest.main()
