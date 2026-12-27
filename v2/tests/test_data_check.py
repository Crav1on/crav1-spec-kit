"""The personal-data and secrets check (2.0.0-alpha.49, C031, decision 6): work and private contact details, postal
addresses, the not-legal-advice line, the note page that says a copy is no longer the untouched original, the import
hard cases, and the same check on drafts and on a posted review. Synthetic data only.
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import samples
from crav1_2 import add_to_sot as ats
from crav1_2 import host_write, ids, names, redact
from crav1_2.errors import EngineError
from crav1_2.names import TEMP_PREFIX
from crav1_2.paths import PROJECT_DIR, note_rel
from crav1_2.repo import append_events
from starter_fixtures import docx
from support import V2, temp_dir
from test_question_words import QuestionCase, event
from test_review import ReviewCase
from test_review_post import GH_P

ORG = samples.REDACTION_DOMAIN
MOBILE = "+46 70 123 45 67"
OFFICE = "+46 8 555 010 20"
WORK_MAIL = f"anna.berg@{ORG}"
PRIVATE_MAIL = "anna.berg77@gmail.com"
HOME = "Storgatan 12, 111 22 Stockholm"
OFFICE_ADDRESS = "12 Harbour Road, Springfield"
KEY = "AKIA" + "ABCDEFGHIJKLMNOP"  # an access-key shape, synthetic
BOX = "█" * 6


def run(repo, *args, stdin=None):
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=repo, input=stdin, text=True,
                          capture_output=True, env=env, timeout=120)


def ok(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def stored(root: Path) -> bytes:
    return b"".join(path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file() and ".git" not in path.parts)


class ImportCase(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", samples.GIT_USER], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", samples.GIT_EMAIL], cwd=self.root, check=True)
        ok(run(self.root, "init"))

    def capture(self, original: dict, quote: str, *words: str) -> dict:
        payload = {"title": "Supplier contact", "date": "2026-12-20", "slug": "supplier-contact",
                   "extractor": {"passages": [{"kind": "document", "who": "supplier sheet", "quote": quote}]},
                   "originals": [original]}
        return ok(run(self.root, "add-to-sot", "from-document", *words, stdin=json.dumps(payload)))

    def note(self, result: dict, name: str = "note.md") -> str:
        return (self.root / note_rel(result["note_id"], name)).read_text(encoding="utf-8")


SHEET = (f"Office: {OFFICE}, Mobile: {MOBILE}\n"
         f"Work email: {WORK_MAIL}\n"
         f"Private: {PRIVATE_MAIL}\n"
         f"Office address: {OFFICE_ADDRESS}\n"
         f"Home: {HOME}\n"
         "The depot is 2 minutes drive from the station.\n")


# The visible text on the whiteboard photo (synthetic): a work line, work contact details and private ones.
WHITEBOARD = ("Release board: ship Monday",
              f"Support desk: office {OFFICE}",
              f"Work email: {WORK_MAIL}",
              f"Anna after hours, mobile {MOBILE}",
              f"Private: {PRIVATE_MAIL}",
              f"Home: {HOME}")


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def png_with_text(lines: tuple[str, ...], width: int = 24, height: int = 6) -> bytes:
    """A real PNG (grey, 8-bit) whose text is in a PNG text chunk, so a test can read the text off the image."""
    rows = b"".join(b"\x00" + bytes((240 if (x + y) % 5 else 40) for x in range(width)) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + _chunk(b"tEXt", b"Comment\x00" + "\n".join(lines).encode("latin-1"))
            + _chunk(b"IDAT", zlib.compress(rows)) + _chunk(b"IEND", b""))


def png_chunk(data: bytes, kind: bytes) -> bytes:
    """The body of the first chunk of ``kind``, after checking the signature and every CRC."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    at, found = 8, None
    while at < len(data):
        size, = struct.unpack(">I", data[at:at + 4])
        name, body = data[at + 4:at + 8], data[at + 8:at + 8 + size]
        assert struct.unpack(">I", data[at + 8 + size:at + 12 + size])[0] == zlib.crc32(name + body) & 0xFFFFFFFF
        if name == kind and found is None:
            found = body
        at += 12 + size
    assert found is not None, f"no {kind!r} chunk"
    return found


def text_read_off(image: Path) -> list[str]:
    """What the extractor reads off the image, standing in for its view of the picture."""
    return png_chunk(image.read_bytes(), b"tEXt").split(b"\x00", 1)[1].decode("latin-1").split("\n")


class ContactDetails(ImportCase):
    """C031 lines 1300 and 1318: work details kept, private and unplaced ones removed, postal addresses found."""

    def test_work_details_kept_private_ones_redacted(self):
        result = self.capture({"name": "contacts.txt", "text": SHEET}, f"Call the office on {OFFICE}.")
        copy = self.note(result, "contacts.txt")
        for kept in (OFFICE, WORK_MAIL, OFFICE_ADDRESS, "2 minutes drive from the station"):
            self.assertIn(kept, copy)
        blob = stored(self.root)
        for gone in (MOBILE, PRIVATE_MAIL, HOME):
            self.assertNotIn(gone.encode(), blob)
        self.assertIn(f"Mobile: {redact.PERSONAL}", copy)
        self.assertIn(f"Home: {redact.PERSONAL}", copy)
        self.assertIn(f"Call the office on {OFFICE}.", self.note(result))  # an office phone in a quote stays
        self.assertEqual(result["personal"], 3)
        ending = result["ending"]
        self.assertIn("Removed, by kind and place: phone (private) in contacts.txt line 1; email (private) in "
                      "contacts.txt line 3; postal-address (private) in contacts.txt line 5.", ending)
        self.assertIn("Kept as work contact details: phone (work) in passage 1; phone (work) in contacts.txt line 1; "
                      "email (work) in contacts.txt line 2; postal-address (work) in contacts.txt line 4.", ending)

    def test_unplaced_detail_is_redacted_and_listed_without_a_question(self):
        result = self.capture({"name": "chat.txt", "text": f"Reach Anna on {MOBILE[:3]} 70 765 43 21.\n"
                                                           f"Switchboard {OFFICE}\n"}, "Reach Anna later.")
        self.assertNotIn(b"70 765 43 21", stored(self.root))
        self.assertIn(f"Switchboard {OFFICE}", self.note(result, "chat.txt"))
        self.assertIn("Removed, by kind and place: phone (unplaced) in chat.txt line 1.", result["ending"])
        self.assertIn("Kept as work contact details: phone (work) in chat.txt line 2.", result["ending"])
        self.assertFalse(result.get("card"))  # decision 6: nothing is asked per import
        self.assertFalse(result.get("card_text"))

    def test_postal_address_matching_is_precise(self):
        for text in ("It is 2 minutes drive from here.", "Section 4 lane changes.", "We met at 3 pm on Drive day.",
                     "Version 2 Road map", "Take 10 minutes walk to the old town."):
            with self.subTest(text=text):
                self.assertEqual(redact.contact_finds(text), [])
        for text, place in ((f"Office address: {OFFICE_ADDRESS}", "work"), (f"Home: {HOME}", "private"),
                            ("Lives at 221B Baker Street, London NW1 6XE", "unplaced"),
                            ("Visiting address Hauptstraße 5, 10115 Berlin", "work")):
            with self.subTest(text=text):
                finds = redact.contact_finds(text)
                self.assertEqual([(item["kind"], item["place"]) for item in finds], [("postal-address", place)])
                if place != "work":
                    self.assertTrue(redact.redact_personal(text)[0].endswith(redact.PERSONAL))

    def test_image_is_never_stored_and_its_text_is_checked(self):
        image = self.root / "whiteboard.png"
        image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
        payload = {"title": "Whiteboard", "date": "2026-12-20", "slug": "whiteboard",
                   "extractor": {"passages": [{"kind": "document", "who": "whiteboard", "quote": "Ship Monday."}]},
                   "originals": [{"name": "whiteboard.png", "from": "whiteboard.png"}]}
        refused = run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload))
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("No binary is stored", refused.stdout + refused.stderr)
        # The text read off the image is the copy, and the same policy runs on it.
        result = self.capture({"name": "whiteboard.txt", "text": f"Ship Monday. Call Anna, mobile {MOBILE}.\n"},
                              "Ship Monday.")
        self.assertNotIn(MOBILE, self.note(result, "whiteboard.txt"))
        folder = (self.root / note_rel(result["note_id"], "note.md")).parent
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["note.md", "whiteboard.txt"])
        self.assertNotIn(b"\x89PNG", stored(folder.parent))

    def test_text_read_off_a_png_is_checked_and_the_image_is_never_stored(self):
        """Line 1300, images. Decision 5: an image is kept as its visible text plus a description, never as a
        binary. The engine reads no pixels: the extractor reads the image and passes its visible text as quotes and
        a description in a know block (capture.md). Here the test stands in for the extractor and reads the text off
        a real PNG on disk, from the PNG's own text chunk."""
        outside = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(outside, ignore_errors=True))
        image = outside / "whiteboard.png"
        image.write_bytes(png_with_text(WHITEBOARD))
        read_off = text_read_off(image)
        self.assertEqual(read_off, list(WHITEBOARD))
        before = stored(self.root)
        # The image itself is never an original: refused, nothing written.
        refused = run(self.root, "add-to-sot", "from-document", stdin=json.dumps({
            "title": "Whiteboard", "date": "2026-12-20", "slug": "whiteboard",
            "extractor": {"passages": [{"kind": "document", "who": image.name, "quote": read_off[0]}]},
            "originals": [{"name": image.name, "from": str(image)}]}))
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("No binary is stored", refused.stdout + refused.stderr)
        self.assertEqual(stored(self.root), before)
        # The capture the skill gives for an image: its visible text as quotes, and a description naming it.
        passages = [{"kind": "document", "who": image.name, "quote": line} for line in read_off]
        know = [{"heading": image.name, "body": "A photo of the release whiteboard; the passages quote its "
                                               "visible text.", "cites": list(range(len(passages)))}]
        result = ok(run(self.root, "add-to-sot", "from-document", stdin=json.dumps({
            "title": "Whiteboard", "date": "2026-12-20", "slug": "whiteboard",
            "extractor": {"passages": passages, "know": know}})))
        note = self.note(result)
        blob = stored(self.root)
        for gone in (MOBILE, PRIVATE_MAIL, HOME):
            self.assertNotIn(gone.encode(), blob)
        self.assertIn(f"Anna after hours, mobile {redact.PERSONAL}", note)
        self.assertIn(f"Private: {redact.PERSONAL}", note)
        self.assertIn(f"Home: {redact.PERSONAL}", note)
        for kept in (f"Support desk: office {OFFICE}", f"Work email: {WORK_MAIL}", "Release board: ship Monday"):
            self.assertIn(kept, note)
        self.assertIn("Removed, by kind and place: phone (private) in passage 4; email (private) in passage 5; "
                      "postal-address (private) in passage 6.", result["ending"])
        self.assertIn("Kept as work contact details: phone (work) in passage 2; email (work) in passage 3.",
                      result["ending"])
        self.assertFalse(result.get("card"))  # decision 6: nothing is asked per item
        # The image bytes are nowhere in the repo; the note folder holds the note page only.
        data = image.read_bytes()
        self.assertNotIn(b"\x89PNG", blob)
        self.assertNotIn(png_chunk(data, b"IDAT"), blob)
        folder = (self.root / note_rel(result["note_id"], "note.md")).parent
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["note.md"])

    def test_policy_off_keeps_every_contact_detail(self):
        ok(run(self.root, "settings", "data-policy", "off", "yes"))
        result = self.capture({"name": "contacts.txt", "text": SHEET}, "Call the office.")
        copy = self.note(result, "contacts.txt")
        for kept in (MOBILE, PRIVATE_MAIL, HOME):
            self.assertIn(kept, copy)
        self.assertNotIn("Removed, by kind and place", result["ending"])
        self.assertNotIn("Not legal advice", result["ending"])


class LegalNote(ImportCase):
    """C031 line 1310: the not-legal-advice line with the hosted place, once, above the list, on the import path."""

    def test_note_with_hosted_place_once_above_the_list(self):
        result = self.capture({"name": "contacts.txt", "text": SHEET}, "Call the office.", "dry-run")
        ending = result["ending"]
        self.assertEqual(ending.count("Not legal advice."), 1)
        self.assertIn("Not legal advice. This repo is hosted nowhere yet (no git remote);", ending)
        self.assertLess(ending.index("Not legal advice."), ending.index("Removed, by kind and place:"))
        self.assertLess(ending.index("Not legal advice."), ending.index("Kept as work contact details:"))
        subprocess.run(["git", "remote", "add", "origin", f"https://github.com/{samples.ORG}/{samples.REPO}.git"],
                       cwd=self.root, check=True)
        hosted = self.capture({"name": "contacts.txt", "text": SHEET}, "Call the office.", "dry-run")["ending"]
        self.assertIn("Not legal advice. This repo is hosted on GitHub;", hosted)
        self.assertNotIn(samples.REPO, hosted)  # the service only, never the owner or repo name

    def test_no_note_when_nothing_is_listed(self):
        result = self.capture({"name": "plain.txt", "text": "The feed runs nightly.\n"}, "The feed runs nightly.",
                              "dry-run")
        self.assertNotIn("Not legal advice", result["ending"])
        self.assertIn("Data policy is on:", result["ending"])


class ChangedCopies(ImportCase):
    """C031 line 1314: the note page (the note folder's README) notes each redaction by kind and says the copy is no
    longer the untouched original. Nothing is asked first (decision 6)."""

    def test_note_page_says_the_copy_is_not_the_untouched_original(self):
        text = SHEET + f"api_key={KEY}\n"
        result = self.capture({"name": "contacts.txt", "text": text}, "Call the office.")
        note = self.note(result)
        self.assertIn("Changed copies (each is no longer the untouched original):\n- contacts.txt: not the untouched "
                      "original; redacted by kind: access-key, email, phone, postal-address", note)
        self.assertNotIn(KEY, note + self.note(result, "contacts.txt"))
        added = [json.loads(line) for line in (self.root / PROJECT_DIR / "events.jsonl").read_text(
            encoding="utf-8").splitlines() if '"note.added"' in line][-1]
        self.assertEqual(added["data"]["copies_changed"],
                         [{"file": "contacts.txt", "redacted": ["access-key", "email", "phone", "postal-address"]}])
        # The page is rebuilt from the log with the same lines.
        (self.root / note_rel(result["note_id"], "note.md")).unlink()
        ok(run(self.root, "rebuild-views"))
        self.assertIn("- contacts.txt: not the untouched original; redacted by kind:", self.note(result))

    def test_redacted_copy_carries_its_own_readme_note_by_kind(self):
        """Line 1314: the README note is written into the redacted text copy itself, as its last line (README.md is
        a stored copy name in a note folder, so no separate README is written). By kind, never the value; every
        source line keeps its number; nothing is asked first (decision 6)."""
        text = SHEET + f"api_key={KEY}\n"
        result = self.capture({"name": "contacts.txt", "text": text}, "Call the office.")
        self.assertFalse(result.get("card"))
        path = self.root / note_rel(result["note_id"], "contacts.txt")
        note_line = ("Import note: this copy is no longer the untouched original; redacted by kind: access-key, "
                     "email, phone, postal-address. The removed values are not kept.")
        lines = path.read_text(encoding="utf-8").split("\n")
        self.assertEqual(lines[-3:], ["", note_line, ""])
        self.assertEqual(len(lines) - 3, len(text.splitlines()))  # the source lines come first, each in its place
        self.assertEqual(lines[2], f"Private: {redact.PERSONAL}")
        self.assertEqual(lines[6], "api_key=[redacted: access-key]")
        for value in (KEY, MOBILE, PRIVATE_MAIL, HOME):
            self.assertNotIn(value, note_line)
        # Views are rebuilt from the log; the copy keeps its note, and the note page's list comes back.
        (self.root / note_rel(result["note_id"], "note.md")).unlink()
        ok(run(self.root, "rebuild-views"))
        self.assertEqual(path.read_text(encoding="utf-8").split("\n")[-2], note_line)
        self.assertIn("- contacts.txt: not the untouched original; redacted by kind: access-key, email, phone, "
                      "postal-address", self.note(result))

    def test_copy_note_on_a_copy_with_crlf_or_no_last_line_break(self):
        crlf = self.capture({"name": "crlf.txt", "text": f"Mobile: {MOBILE}\r\nSee you.\r\n"}, "See you.")
        self.assertTrue((self.root / note_rel(crlf["note_id"], "crlf.txt")).read_bytes().endswith(
            b"See you.\r\n\r\nImport note: this copy is no longer the untouched original; redacted by kind: phone. "
            b"The removed values are not kept.\r\n"))
        bare = self.capture({"name": "bare.txt", "text": f"Mobile: {MOBILE}"}, "Mobile.")
        self.assertEqual(self.note(bare, "bare.txt"), f"Mobile: {redact.PERSONAL}\n\nImport note: this copy is no "
                         "longer the untouched original; redacted by kind: phone. The removed values are not kept.\n")

    def test_untouched_copy_is_not_listed(self):
        result = self.capture({"name": "plain.txt", "text": "The feed runs nightly.\n"}, "The feed runs nightly.")
        self.assertNotIn("Changed copies", self.note(result))
        self.assertNotIn("Import note", self.note(result, "plain.txt"))


class ImportHardCases(ImportCase):
    """C031 line 1321: temp files outside the repo, unviewable images, partial extracts and black-boxed text on the
    add-to-sot path (headless two-pass is the starter's: test_starter_apply.py::Starter::
    test_two_pass_leaves_questions_in_temp_and_finishes)."""

    def test_convert_temp_folder_is_outside_the_repo_and_removed(self):
        source = self.root / "overview.docx"
        source.write_bytes(docx(["The feed runs nightly."]))
        made = []
        real = tempfile.mkdtemp

        def record(*args, **kwargs):
            path = real(*args, **kwargs)
            made.append(Path(path))
            return path

        payload = {"title": "Overview", "date": "2026-12-20", "slug": "overview",
                   "extractor": {"passages": [{"kind": "document", "who": "overview", "quote": "The feed runs nightly."}]},
                   "originals": [{"name": "overview.docx", "from": "overview.docx"}]}
        with mock.patch.object(tempfile, "mkdtemp", side_effect=record):
            result = ats.add_to_sot(self.root, ["from-document"], payload)
        self.assertTrue(result["wrote"])
        temp = [path for path in made if path.name.startswith(TEMP_PREFIX)]
        self.assertTrue(temp)
        for path in temp:
            self.assertFalse(path.resolve().is_relative_to(self.root.resolve()))
            self.assertFalse(path.exists())  # removed at the end
        # Removed when the conversion fails too.
        made.clear()
        source.write_bytes(b"PK\x03\x04\x00\x00not a real archive")
        with mock.patch.object(tempfile, "mkdtemp", side_effect=record), self.assertRaises(EngineError):
            ats.add_to_sot(self.root, ["from-document"], {**payload, "slug": "overview-two"})
        self.assertTrue(made)
        self.assertFalse(any(path.exists() for path in made))

    def test_unviewable_image_is_left_out_never_guessed(self):
        image = self.root / "sketch.png"
        image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
        before = stored(self.root)
        payload = {"title": "Sketch", "date": "2026-12-20", "slug": "sketch",
                   "extractor": {"passages": [{"kind": "document", "who": "sketch", "quote": "Not viewed."}]},
                   "originals": [{"name": "sketch.png", "from": "sketch.png"}]}
        refused = run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload))
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("leave it out and give its name and a description", refused.stdout + refused.stderr)
        self.assertEqual(stored(self.root), before)

    def test_partial_extract_lists_what_was_left_out(self):
        original = {"name": "report.txt", "text": "Page 1: the feed runs nightly.\n",
                    "left_out": [{"part": "page 3", "why": "a scan with no text layer"},
                                 {"part": "appendix B", "why": "a table the extract could not read"}]}
        result = self.capture(original, "Page 1: the feed runs nightly.")
        self.assertIn("- report.txt: not the untouched original; left out: page 3 (a scan with no text layer); "
                      "appendix B (a table the extract could not read)", self.note(result))
        self.assertIn("Left out of report.txt (a partial extract): page 3 (a scan with no text layer); appendix B "
                      "(a table the extract could not read).", result["ending"])
        bad = {**original, "left_out": [{"part": "page 2", "why": f"Anna's mobile {MOBILE}"}]}
        refused = run(self.root, "add-to-sot", "from-document", stdin=json.dumps({
            "title": "Report", "date": "2026-12-20", "slug": "report-two", "originals": [bad],
            "extractor": {"passages": [{"kind": "document", "who": "report", "quote": "Page 1."}]}}))
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("carries personal data or a secret", refused.stdout + refused.stderr)

    def test_black_boxed_text_is_never_copied(self):
        original = {"name": "letter.txt", "text": f"The contract value is {BOX} {BOX} per year.\n"}
        result = self.capture(original, f"The value is {BOX} per year.", "dry-run")
        self.assertIn("Blacked out in the source: 2 places, never copied, marked `[redacted in source]`.",
                      result["ending"])
        result = self.capture(original, f"The value is {BOX} per year.")
        copy = self.note(result, "letter.txt")
        self.assertEqual(copy, "The contract value is [redacted in source] per year.\n")
        self.assertIn('"The value is [redacted in source] per year."', self.note(result))
        self.assertIn("blacked out in the source: 1 place, marked [redacted in source]", self.note(result))
        self.assertNotIn(BOX.encode(), stored(self.root))


class DraftCheck(QuestionCase):
    """C031 lines 1323 and 1324: the check runs on a reply or question draft through the real draft words; a secret
    is always removed and is never a choice; personal data follows the data policy, including when it is off."""

    def add_asked(self) -> str:
        made = ids.new_id("asked")
        append_events(self.root, [event("asked.opened", {"asked": made, "text": "Who do we call about the feed?",
                                                         "who": "person B"})])
        return made

    def reply(self, made: str, answer: str) -> dict:
        return ok(run(self.root, "question", "reply", "to", "person B",
                      stdin=json.dumps({"answers": {ids.handle(made): answer}})))

    def test_reply_draft_secret_removed_and_private_details_redacted(self):
        made = self.add_asked()
        out = self.reply(made, f"Call the office on {OFFICE} or Anna on mobile {MOBILE}; the key is api_key={KEY}.")
        draft = out["draft"]
        self.assertNotIn(KEY, draft + out["text"])
        self.assertNotIn(MOBILE, draft + out["text"])
        self.assertIn(OFFICE, draft)
        self.assertIn("api_key=[redacted: access-key]", draft)
        self.assertIn("Secrets removed from the reply (always, never a choice), by kind: access-key line 6.",
                      out["text"])
        self.assertIn("Personal data removed from the reply under the data policy: private phone line 6.", out["text"])
        self.assertIn("Work contact details kept in the reply: phone line 6.", out["text"])

    def test_unplaced_detail_in_a_draft_is_redacted_and_listed_not_asked(self):
        made = self.add_asked()
        out = self.reply(made, f"Write to {WORK_MAIL} about it.")
        self.assertNotIn(WORK_MAIL, out["draft"])
        self.assertIn("Personal data removed from the reply under the data policy: unplaced email line 6.",
                      out["text"])
        self.assertNotIn("card_text", out)

    def test_policy_off_keeps_personal_data_but_never_a_secret(self):
        made = self.add_asked()
        ok(run(self.root, "settings", "data-policy", "off", "yes"))
        out = self.reply(made, f"Anna is on mobile {MOBILE}; the key is api_key={KEY}.")
        self.assertIn(MOBILE, out["draft"])
        self.assertNotIn(KEY, out["draft"])
        self.assertNotIn("Personal data removed", out["text"])
        self.assertIn("Secrets removed from the reply", out["text"])

    def test_question_draft_and_research_request_are_checked(self):
        secret_q = ids.new_id("question")
        append_events(self.root, [event("question.opened", {
            "question": secret_q, "slice": self.slice, "who": "person B",
            "text": f"Can Anna on mobile {MOBILE} share the token: {KEY}?"})])
        out = ok(run(self.root, "question", "draft", "all-open", "as-mail", "to", "person B"))
        self.assertNotIn(KEY, out["draft"])
        self.assertNotIn(MOBILE, out["draft"])
        self.assertIn("Secrets removed from the draft", out["text"])
        research = ok(run(self.root, "question", "research", ids.handle(secret_q), "yes"))
        self.assertNotIn(KEY, research["draft"])
        opened = [json.loads(line) for line in (self.root / PROJECT_DIR / "events.jsonl").read_text(
            encoding="utf-8").splitlines() if research["question"] in line][-1]
        self.assertNotIn(KEY, opened["data"]["text"])
        self.assertNotIn(MOBILE, opened["data"]["text"])


class ReviewPostCheck(ReviewCase):
    """C031 line 1322: the check runs on the drafted review and on the posted text before the record is saved,
    through `review draft` and `review post`; secrets are always removed and named by kind, never by value."""

    HOST = GH_P

    def setUp(self):
        super().setUp()
        self.host_head = self.first
        self.body = self.tmp / "review.md"
        self.body.write_text(f"I read the change.\n\nVerdict: Changes needed\n\nBugs\n- The config holds "
                             f"api_key={KEY}; ask Anna on mobile {MOBILE}.\n  src/sample/module.py:1\n",
                             encoding="utf-8")

    def sent(self, fake_calls) -> str:
        return "".join(str(kwargs.get("input") or kwargs.get("stdin_text") or "") for _cmd, kwargs in fake_calls)

    def test_post_removes_the_secret_and_private_number_before_posting(self):
        from host_replay import replay_many  # noqa: PLC0415
        from crav1_2 import review  # noqa: PLC0415

        preview, _ = self.review(["open", "viewer", "post"], "post", "41", "body-file", str(self.body))
        self.assertNotIn(KEY, preview["body"] + preview["text"])
        self.assertNotIn(MOBILE, preview["body"])
        self.assertIn("api_key=[redacted: access-key]", preview["body"])
        self.assertIn("Secrets removed from the review (always, never a choice), by kind: access-key line 6.",
                      preview["text"])
        with replay_many(self.pairs("open", "viewer", "post")) as fake:
            done = review.review_word(self.project, ["post", "41", "body-file", str(self.body), "yes"])
        self.assertTrue(done["wrote"])
        sent = self.sent(fake.calls)
        self.assertIn("[redacted: access-key]", sent)
        self.assertNotIn(KEY, sent)
        self.assertNotIn(MOBILE, sent)
        self.assertEqual(len(self.of("review.posted")), 1)

    def test_posted_text_from_the_host_is_checked_by_kind(self):
        echoed = {"ok": True, "posted": True, "text": f"I read the change.\nThe token: {KEY}\n"}
        with mock.patch.object(host_write, "post_comment", return_value=echoed):
            done, _ = self.review(["open", "viewer"], "post", "41", "body-file", str(self.body), "yes")
        self.assertIn("Secrets removed from the posted text on the host (always, never a choice), by kind: "
                      "access-key line 2.", done["text"])
        self.assertIn("Edit the comment on the host to remove them.", done["text"])
        self.assertNotIn(KEY, done["text"])

    def test_policy_off_keeps_the_number_but_never_the_secret(self):
        from crav1_2 import settings  # noqa: PLC0415

        settings.settings_word(self.project, ["data-policy", "off", "yes"])
        preview, _ = self.review(["open", "viewer", "post"], "post", "41", "body-file", str(self.body))
        self.assertIn(MOBILE, preview["body"])
        self.assertNotIn(KEY, preview["body"])

    def test_review_draft_block_is_checked(self):
        findings = self.tmp / "findings.md"
        findings.write_text(f"bug: src/sample/module.py:1 The config holds password={KEY}.\n", encoding="utf-8")
        out, _ = self.review(["open", "threads"], "draft", "41", "findings-file", str(findings))
        self.assertNotIn(KEY, out["block"] + out["text"])
        self.assertIn("password=[redacted: access-key]", out["block"])
        self.assertTrue(any(line.startswith("Secrets removed from the review block") for line in out["data_check"]))


CAPTURE_GUIDE = f"skills/{names.SKILL_PREFIX}add-to-sot/references/capture.md"
DRAFTS_GUIDE = f"skills/{names.SKILL_PREFIX}walk/references/drafts.md"
REVIEW_GUIDE = f"skills/{names.SKILL_PREFIX}review-pr/references/review-pr.md"


class SkillText(unittest.TestCase):
    """The C031 skill text the engine relies on (2.0.0-alpha.49): each sentence must stay in its guide. The
    partial-extract case only works when the extractor passes ``left_out`` and keeps blacked-out characters."""

    def guide(self, rel: str) -> str:
        return (V2 / rel).read_text(encoding="utf-8")

    def assert_sentences(self, rel: str, sentences: tuple[str, ...]) -> None:
        text = self.guide(rel)
        for sentence in sentences:
            with self.subTest(guide=rel, sentence=sentence[:60]):
                self.assertIn(sentence, text)

    def test_capture_guide_tells_the_extractor_to_pass_left_out_and_keep_blacked_out_text(self):
        self.assert_sentences(CAPTURE_GUIDE, (
            "Text the source already blacked out is never copied: give the block characters as you read them, or "
            "write `[redacted in source]` where the box was.",
            "When your text of a file is a partial extract, give the skipped parts on that original as `left_out`: "
            '`[{"part": "page 3", "why": "a scan with no text layer"}]`.',
            "The note page and the ending list them. A part names no person and no value.",
        ))

    def test_capture_guide_left_out_example_is_what_the_engine_takes(self):
        text = self.guide(CAPTURE_GUIDE)
        example = text.split("as `left_out`: `", 1)[1].split("`", 1)[0]
        parts = json.loads(example)
        self.assertEqual(ats._left_out({"name": "report.txt", "left_out": parts}),
                         [{"part": "page 3", "why": "a scan with no text layer"}])
        # The block characters the guide asks for are the ones the engine replaces.
        self.assertEqual(redact.redact_black_boxes(f"value {BOX}\n")[0], "value [redacted in source]\n")

    def test_capture_guide_work_and_private_details_legal_line_and_changed_copies(self):
        self.assert_sentences(CAPTURE_GUIDE, (
            "Under the data policy, on by default, it also replaces each private phone number, mail address and "
            "postal address with `[redacted: personal data]` in the quotes, the know blocks and the copies.",
            "A work email, an office phone and an office address stay.",
            "One it cannot place as work or private is removed too; nothing is asked.",
            "When the policy removes or keeps anything, the ending prints `Not legal advice.` once, with where the "
            "repo is hosted, above the lists `Removed, by kind and place:` and `Kept as work contact details:`. "
            "Print them as they are.",
            "The note page lists each copy that is no longer the untouched original, by kind, under "
            "`Changed copies`.",
        ))

    def test_drafts_guide_runs_the_check_on_the_draft(self):
        self.assert_sentences(DRAFTS_GUIDE, (
            "Before that, the engine runs the personal-data and secrets check on the draft.",
            "A secret is always removed and is never a choice.",
            "Under the data policy (on unless `settings data-policy off` turned it off), a private phone number, "
            "mail address or postal address is removed, and so is one it cannot place as work or private; a work "
            "one stays.",
            "Nothing is asked about an item: the lines under the draft name each removal by kind and line, never "
            "the value. Print them with the draft. Do not put a removed value back.",
        ))

    def test_review_guide_runs_the_check_on_the_draft_the_post_and_the_posted_text(self):
        self.assert_sentences(REVIEW_GUIDE, (
            "`review draft` and `review post` run the personal-data and secrets check on the block, and "
            "`review post` runs it on the posted text the host returns, before the review is recorded.",
            "A secret is always removed, never a choice, and named by kind only. Personal data follows the data "
            "policy.",
            "Show the `Secrets removed` and `Personal data removed` lines; when the posted text on the host still "
            "holds one, tell the user to edit the comment there.",
        ))


class SharedShapes(unittest.TestCase):
    def test_data_check_secret_always_personal_by_policy(self):
        text = f"token: {KEY}\nmobile {MOBILE}\n"
        on, finds_on = redact.data_check(text, True)
        off, finds_off = redact.data_check(text, False)
        self.assertNotIn(KEY, on + off)
        self.assertNotIn(MOBILE, on)
        self.assertIn(MOBILE, off)
        self.assertEqual([item["kind"] for item in finds_off], ["access-key"])
        self.assertTrue(all(KEY not in json.dumps(item) and MOBILE not in json.dumps(item) for item in finds_on))


if __name__ == "__main__":
    unittest.main()
