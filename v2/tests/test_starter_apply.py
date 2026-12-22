"""starter apply (2.0.0-alpha.14): preview, yes, two-pass, rerun, and add-to-sot's copies rule.

Synthetic fixtures built in the test; parties as roles; no binary committed.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import starter_fixtures as fx
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.paths import EVENT_LOGS, PROJECT_DIR, STARTER_JSON, note_rel, sot_rel
from test_add_show import body_of, run

from support import CONTENT, SOT, snapshot, temp_dir

# The client's own architecture page: a source the starter reads, never a kit content path.
ARCH = "docs/app-architecture.md"

SECRET = "Ab3Xy9Qz" * 5
PHONE = "+46 70 123 45 67"
EMAIL = "owner@sample-company.org"  # not a reserved example domain, so it is flagged
CHOICE = "Session state lives in a shared cache because several instances must see the same session."
ARCHITECTURE = (
    "# Architecture\n"
    f"{CHOICE}\n"
    f"Contact {EMAIL} for access.\n"
    f"On call: {PHONE}.\n"
    f"api_key={SECRET}\n"
)
VALUES = (SECRET, PHONE)
VERDICTS = [{"path": "docs/", "verdict": "store", "reason": "architecture documents a reader needs"},
            {"path": "docs/overview.docx", "verdict": "convert", "reason": "the overview as text"},
            {"path": "docs/sketch.png", "verdict": "leave-out"}]


def answer_for(flag: dict) -> str:
    return {"email": "keep", "secret?": "secret"}.get(flag["kind"], "redact")


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Starter(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.outside = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(self.outside, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        files = {
            ARCH: ARCHITECTURE.encode(),
            "docs/overview.docx": fx.docx(["The gateway runs managed."], heading="Overview"),
            "docs/sketch.png": fx.PNG,
            "src/app.py": b'print("ok")\n',
        }
        for rel, data in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (self.outside / "handbook.md").write_text("# Handbook\nKeep it short.\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "fixture")
        self.assertEqual(run(self.root, "init").returncode, 0)
        self.commit = git(self.root, "rev-parse", "--short=12", "HEAD").strip()

    def payload(self, **over) -> dict:
        data = {
            "paths": ["docs", "src", str(self.outside / "handbook.md")],
            "date": "2026-12-11",
            "notes": [
                {"slug": "architecture-doc", "title": "Architecture document", "kinds": ["document"],
                 "passages": [{"kind": "document", "who": "architecture document", "quote": CHOICE},
                              {"kind": "document", "who": "architecture document", "quote": f"Contact {EMAIL} for access."}],
                 "know": [{"heading": "Session state", "body": "A shared cache holds it.", "cites": [0]}]},
                {"slug": "code-read", "title": "What the code shows", "kinds": ["fact"],
                 "passages": [{"path": "src/app.py", "lines": "L1-L1", "quote": 'print("ok")'}]},
            ],
            "decisions": [{"note": "architecture-doc", "passage": 1, "question": "Where does session state live?",
                           "options": ["a shared cache"], "chosen": "a shared cache",
                           "why": "Several instances must see the same session", "original_date": "2025-03-04"}],
            # Tracked files are cited unless judged (2.0.0-alpha.18): the documents are stored, the Word file
            # converted and the sketch left out.
            "verdicts": VERDICTS,
        }
        data.update(over)
        return data

    def apply(self, *words: str, payload: dict | None = None):
        return run(self.root, "starter", "apply", *words, stdin=None if payload is None else json.dumps(payload))

    def answers(self, plan: dict) -> dict:
        """Email is a work contact (keep); a secret? item is a secret; everything else is redacted."""
        place = {flag["id"]: "work" for flag in plan["flags"] if flag["kind"] == "email"}
        return {"place": place, "answers": {flag["id"]: answer_for(flag) for flag in plan["flags"]}}

    def events(self) -> list[dict]:
        return load_jsonl((self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8"))

    def assert_no_values(self, *texts: str) -> None:
        blob = "".join(texts) + "".join(data.decode("utf-8", "replace") for rel, data in snapshot(self.root).items()
                                        if rel.startswith((f"{CONTENT}/", f"{PROJECT_DIR}/")))
        for value in VALUES:
            self.assertNotIn(value, blob)
        self.assertNotIn(str(self.outside), blob)

    def test_preview_writes_nothing_and_names_kind_and_place(self):
        before = snapshot(self.root)
        raw = self.apply(payload=self.payload())
        result = body_of(raw)
        self.assertFalse(result["wrote"])
        self.assertEqual(snapshot(self.root), before)
        text = result["text"]
        self.assertIn("Note 2026-12-11-architecture-doc: Architecture document, 2 passages", text)
        # The api_key line is a secret? item: unanswered, the file is cited instead (2.0.0-alpha.18).
        self.assertIn(f"- {ARCH}: store, cited instead: 1 secret? item with no answer", text)
        self.assertIn("- docs/overview.docx: converted to overview.md; word-for-word check passed", text)
        self.assertIn("- sketch.png: [Image left out: sketch.png, not viewed]", text)
        self.assertRegex(text, rf"Cited in place: 2 files in [a-z0-9-]+ at {self.commit}\n")
        self.assertNotIn("sha256", text)
        self.assertIn(f"- handbook.md: stored as {note_rel('2026-12-11-architecture-doc', 'handbook.md')}", text)
        self.assertIn("Where does session state live?: a shared cache (decided 2025-03-04", text)
        kinds = [(flag["kind"], flag["where"], flag["recommend"]) for flag in result["plan"]["flags"]]
        self.assertIn(("phone", f"{ARCH} L4", None), kinds)
        self.assertIn(("email", "note architecture-doc passage 2", None), kinds)
        self.assertIn(f"3. secret? at {ARCH} L5 (read the line: a credential or key that could work, "
                      "or not); no answer: the file is cited instead\n", text)
        answered = body_of(self.apply(payload=self.payload(answers={"3": "secret"})))["text"]
        self.assertIn(f"- {ARCH}: stored as {note_rel('2026-12-11-architecture-doc', 'app-architecture.md')}",
                      answered)
        self.assertIn("Not legal advice.", text)
        self.assertIn("No personal-data policy in the log yet", text)
        self.assert_no_values(raw.stdout, raw.stderr)

    def test_yes_refuses_an_unanswered_flag(self):
        before = snapshot(self.root)
        refused = self.apply("yes", payload=self.payload())
        self.assertEqual(refused.returncode, 2)
        self.assertIn("have no answer yet", refused.stderr)
        plan = body_of(self.apply(payload=self.payload()))["plan"]
        in_passage = next(flag["id"] for flag in plan["flags"] if flag["where"].startswith("note "))
        wrong = self.apply("yes", payload=self.payload(answers={in_passage: "leave-out"}))
        self.assertEqual(wrong.returncode, 2)
        self.assertIn("answer keep or redact", wrong.stderr)
        self.assertEqual(snapshot(self.root), before)

    def test_yes_writes_originals_notes_manifest_and_decisions(self):
        plan = body_of(self.apply(payload=self.payload()))["plan"]
        raw = self.apply("yes", payload=self.payload(**self.answers(plan)))
        result = body_of(raw)
        self.assertTrue(result["wrote"])
        # The copies sit flat in the note's own folder, beside note.md (2.0.0-alpha.25).
        home = (self.root / note_rel("2026-12-11-architecture-doc")).parent
        self.assertEqual(sorted(path.name for path in home.iterdir()),
                         ["app-architecture.md", "handbook.md", "note.md", "overview.md"])
        stored = (home / "app-architecture.md").read_text(encoding="utf-8")
        self.assertIn(CHOICE, stored)
        self.assertIn(EMAIL, stored)  # a work contact, kept at the answer
        self.assertIn("On call: [redacted: personal data].", stored)
        self.assertIn("api_key=[redacted: secret]", stored)
        self.assertTrue((home / "overview.md").read_text(encoding="utf-8").startswith("# Overview"))
        for path in (self.root / SOT).rglob("*"):
            if path.is_file():
                path.read_bytes().decode("utf-8")  # no binary stored
        # Notes own no files (2.0.0-alpha.19): no manifest; the starter's record holds verdicts and copies.
        self.assertFalse(list((self.root / CONTENT).rglob("MANIFEST.tsv")))
        record = json.loads((self.root / STARTER_JSON).read_text(encoding="utf-8"))
        self.assertEqual([(row["path"], row["verdict"]) for row in record["verdicts"]],
                         [("docs/", "store"), ("docs/overview.docx", "convert"), ("docs/sketch.png", "leave-out")])
        copies = {row["path"]: row["copy"] for row in record["stored"]}
        self.assertEqual(copies, {ARCH: note_rel("2026-12-11-architecture-doc", "app-architecture.md"),
                                  "docs/overview.docx": note_rel("2026-12-11-architecture-doc", "overview.md"),
                                  "handbook.md": note_rel("2026-12-11-architecture-doc", "handbook.md")})
        self.assertEqual(record["files"], [])  # a git repo needs no per-file hash
        events = self.events()
        notes = {event["data"]["note"]: event["data"] for event in events if event["type"] == "note.added"}
        self.assertNotIn("read_commit", notes["2026-12-11-code-read"])
        full = git(self.root, "rev-parse", "HEAD").strip()
        self.assertEqual(list(notes["2026-12-11-code-read"]["located"].values())[0]["commit"], full)
        self.assertEqual(notes["2026-12-11-architecture-doc"]["located"]["p-001"],
                         {"copy": note_rel("2026-12-11-architecture-doc", "app-architecture.md"), "lines": "L2-L2"})
        made = [event["data"] for event in events if event["type"] == "decision.made"]
        self.assertEqual(len(made), 1)
        # The decision's passage is not a fact; the contact line and the code line are, checked word for word.
        cited = sorted((event["data"]["note"], event["data"]["passage"]) for event in events
                       if event["type"] == "fact.cited")
        self.assertEqual(cited, [("2026-12-11-architecture-doc", "p-002"), ("2026-12-11-code-read", "p-001")])
        self.assertNotIn("design", made[0])
        self.assertEqual(made[0]["source"], "2026-12-11-architecture-doc#p-001")
        self.assertEqual(made[0]["no_alternative"], "alternatives not recorded in the source")
        decisions = (self.root / sot_rel("decisions.md")).read_text(encoding="utf-8")
        self.assertIn("decided 2025-03-04 (imported", decisions)
        self.assertIn("source: [2026-12-11-architecture-doc#p-001](2026-12-11-architecture-doc/note.md#p-001)",
                      decisions)
        self.assertIn("Result check: every original re-read and matches the plan.", result["text"])
        self.assertIn("Nothing is committed.", result["text"])
        self.assertEqual(git(self.root, "rev-parse", "--short=12", "HEAD").strip(), self.commit)
        self.assert_no_values(raw.stdout, raw.stderr)

        # A rerun finds nothing new and writes nothing.
        before = snapshot(self.root)
        again = body_of(self.apply("yes", payload={"paths": ["docs", "src", str(self.outside / "handbook.md")]}))
        self.assertFalse(again["wrote"])
        self.assertIn("Nothing new since the last run.", again["text"])
        self.assertEqual(snapshot(self.root), before)

        # A changed file goes into a new dated folder; the newer decision replaces the older one.
        (self.root / ARCH).write_text(
            "# Architecture\nSession state lives in a database because the cache was lost twice.\n", encoding="utf-8")
        git(self.root, "commit", "-qam", "newer")  # a store takes committed bytes (2.0.0-alpha.18)
        changed = {
            "paths": ["docs", "src"], "date": "2026-12-11",
            "notes": [{"slug": "architecture-doc", "title": "Architecture document", "kinds": ["document"],
                       "passages": [{"kind": "document", "who": "architecture document",
                                     "quote": "Session state lives in a database because the cache was lost twice."}]}],
            "decisions": [{"note": "architecture-doc", "passage": 1, "question": "Where does session state live?",
                           "options": ["a database"], "chosen": "a database", "why": "The cache was lost twice",
                           "original_date": "2026-06-01"}],
        }
        preview = body_of(self.apply(payload=changed))["text"]
        self.assertRegex(preview, rf"- {re.escape(ARCH)}: stored as {re.escape(SOT)}/[a-z0-9-]+/app-architecture\.md")
        self.assertNotIn("overview.docx", preview.split("Unchanged")[0])
        body_of(self.apply("yes", payload=changed))
        newer = (self.root / note_rel("2026-12-11-architecture-doc-2")).parent
        self.assertEqual(sorted(path.name for path in newer.iterdir()), ["app-architecture.md", "note.md"])
        state = fold_events(self.events())
        old = next(rec for rec in state["decisions"].values() if rec.get("chosen") == "a shared cache")
        self.assertTrue(old["superseded_by"])

    def test_two_pass_leaves_questions_in_temp_and_finishes(self):
        before = snapshot(self.root)
        raw = self.apply("two-pass", payload=self.payload())
        first = body_of(raw)
        folder = Path(first["folder"])
        self.addCleanup(lambda: shutil.rmtree(folder, ignore_errors=True))
        self.assertFalse(folder.resolve().is_relative_to(self.root.resolve()))
        self.assertEqual(snapshot(self.root), before)
        questions = (folder / "questions.md").read_text(encoding="utf-8")
        self.assertIn(f"phone at {ARCH} L4", questions)
        for value in VALUES + (EMAIL,):
            self.assertNotIn(value, questions + raw.stdout)
        answers = json.loads((folder / "answers.json").read_text(encoding="utf-8"))
        self.assertTrue(all(value is None for value in answers["answers"].values()))
        waiting = self.apply("yes", "from", str(folder))
        self.assertEqual(waiting.returncode, 2)
        self.assertIn("have no answer yet", waiting.stderr)
        kinds = {flag["id"]: flag for flag in body_of(self.apply(payload=self.payload()))["plan"]["flags"]}
        answers["answers"] = {key: answer_for(kinds[key]) if kinds[key]["kind"] == "secret?" else "redact"
                              for key in answers["answers"]}
        (folder / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
        done = body_of(self.apply("yes", "from", str(folder)))
        self.assertTrue(done["wrote"])
        stored = (self.root / note_rel("2026-12-11-architecture-doc", "app-architecture.md")).read_text(
            encoding="utf-8")
        self.assertNotIn(EMAIL, stored)
        shutil.rmtree(folder)
        gone = self.apply("yes", "from", str(folder))
        self.assertEqual(gone.returncode, 2)
        self.assertIn("Ask the questions again", gone.stderr)

    def test_a_decision_without_a_reason_is_refused_and_a_policy_is_an_event(self):
        decision = dict(self.payload()["decisions"][0], why="")
        refused = self.apply(payload=self.payload(decisions=[decision]))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("is a fact, not a decision", refused.stderr)
        policy = {"types": "email, phone", "mode": "auto-accept", "hosted": "a private host"}
        plan = body_of(self.apply(payload=self.payload(policy=policy)))["plan"]
        answers = {flag["id"]: answer_for(flag) if flag["kind"] == "secret?" else "redact"
                   for flag in plan["flags"] if not flag["answer"]}
        body_of(self.apply("yes", payload=self.payload(policy=policy, answers=answers)))
        policies = [event["data"] for event in self.events() if event["type"] == "policy.set"]
        self.assertEqual(policies, [policy])
        later = body_of(self.apply(payload=self.payload()))["text"]
        self.assertIn("Personal-data policy: email, phone; auto-accept; hosted: a private host.", later)
        self.assertFalse((self.root / ".claude").exists() or (self.root / ".cursor").exists())


class SourceBinaries(unittest.TestCase):
    """A tracked binary is cited like any tracked file (2.0.0-alpha.18); convert is a verdict. A binary with no
    commit to cite is converted or left out, as in alpha.17.

    Every binary is built here from bytes; none is committed to the kit.
    """

    LOGO = fx.PNG + b"logo"
    DRAFT = fx.PNG + b"draft"
    # A PDF header and trailer around no page: built here, never committed to the kit.
    PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"

    def setUp(self):
        self.root = temp_dir()
        self.outside = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(self.outside, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        files = {
            "web/app.js": b"document.title = 'Shop';\n",
            "web/assets/logo.png": self.LOGO,
            "docs/guide.docx": fx.docx(["Install with one command."], heading="Guide"),
            "docs/terms.pdf": self.PDF,
        }
        for rel, data in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "fixture")
        (self.root / "web" / "assets" / "draft.png").write_bytes(self.DRAFT)  # never committed
        (self.outside / "whiteboard.png").write_bytes(fx.PNG + b"board")
        self.assertEqual(run(self.root, "init").returncode, 0)
        self.commit = git(self.root, "rev-parse", "--short=12", "HEAD").strip()
        self.sha = hashlib.sha256(self.LOGO).hexdigest()

    def payload(self, **over) -> dict:
        data = {
            # The uncommitted draft is named directly, so it is taken as asked (2.0.0-alpha.17).
            "paths": ["web", "docs", "web/assets/draft.png", str(self.outside / "whiteboard.png")],
            "date": "2026-12-11",
            "notes": [
                {"slug": "code-read", "title": "What the code shows", "kinds": ["fact"],
                 "passages": [{"path": "web/app.js", "lines": "L1-L1", "quote": "document.title = 'Shop';"}]},
                {"slug": "guide", "title": "Guide", "kinds": ["document"],
                 "passages": [{"kind": "document", "who": "guide", "quote": "Install with one command."}]},
            ],
        }
        data.update(over)
        return data

    def apply(self, *words: str, payload: dict):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def rows(self, plan: dict) -> dict:
        return {row["source"]: row for row in plan["originals"]}

    def record(self) -> dict:
        return json.loads((self.root / STARTER_JSON).read_text(encoding="utf-8"))

    def sot_bytes(self) -> list[bytes]:
        return [data for rel, data in snapshot(self.root).items() if rel.startswith(f"{SOT}/")]

    def notes(self) -> dict:
        return {event["data"]["note"]: event["data"] for event in
                load_jsonl((self.root / EVENT_LOGS[0]).read_text(encoding="utf-8")) if event["type"] == "note.added"}

    def test_a_committed_image_is_cited_by_path_commit_and_sha256_and_never_copied(self):
        own = self.payload(verdicts=[{"path": "web/assets/logo.png", "verdict": "cite", "reason": "the logo"}])
        before = snapshot(self.root)
        preview = body_of(self.apply(payload=own))
        self.assertFalse(preview["wrote"])
        self.assertEqual(snapshot(self.root), before)  # the preview writes nothing
        self.assertIn("- web/assets/logo.png: cite, 1 file, the logo", preview["text"])
        logo = self.rows(preview["plan"])["web/assets/logo.png"]
        self.assertEqual((logo["outcome"], logo["sha256"]), ("cited", self.sha))
        self.assertNotIn("[Image left out: logo.png", preview["text"])

        result = body_of(self.apply("yes", payload=own))
        self.assertTrue(result["wrote"])
        self.assertIn({"path": "web/assets/logo.png", "reason": "the logo", "repo": self.name(), "verdict": "cite"},
                      self.record()["verdicts"])
        self.assertNotIn(self.LOGO, self.sot_bytes())
        for data in self.sot_bytes():
            data.decode("utf-8")  # the SoT still holds no binary
        self.assertFalse(list((self.root / CONTENT).rglob("logo.png")))
        self.assertNotIn("read_commit", self.notes()["2026-12-11-code-read"])
        self.assertIn(f"Cited in place: 4 files in {self.name()} at {self.commit}", result["text"])
        self.assertNotIn("SHA-256", result["text"])

        # A file cited in its own row and removed later is reported gone on a rerun.
        git(self.root, "rm", "-q", "web/assets/logo.png")
        git(self.root, "commit", "-qm", "drop the logo")
        again = body_of(self.apply(payload={"paths": ["web", "docs"]}))["text"]
        self.assertIn("Gone since the last run: web/assets/logo.png", again)

    def test_a_tracked_pdf_or_office_file_is_cited_by_default(self):
        preview = body_of(self.apply(payload=self.payload()))
        text = preview["text"]
        self.assertIn(f"Cited in place: 4 files in {self.name()} at {self.commit}", text)
        self.assertNotIn("converted", text)
        body_of(self.apply("yes", payload=self.payload()))
        # Nothing is stored, so no note folder holds a copy; the cited files are in no note at all.
        self.assertEqual(fx.stored_copies(self.root), [])
        self.assertEqual(self.record()["stored"], [])

    def name(self) -> str:
        return json.loads(run(self.root, "starter", "scan", "web").stdout)["repos"][0]["entry"]["repo"]

    def test_convert_is_a_verdict_and_a_failed_convert_is_cited_instead(self):
        converted = self.payload(verdicts=[{"path": "docs/", "verdict": "convert", "reason": "the guide as text"}])
        preview = body_of(self.apply(payload=converted))
        text, rows = preview["text"], self.rows(preview["plan"])
        self.assertIn("- docs/guide.docx: converted to guide.md; word-for-word check passed", text)
        # The PDF is converted when a PDF tool reads it, else cited instead; never stored as a binary.
        self.assertIn(rows["docs/terms.pdf"]["outcome"], ("converted", "cited"))
        if rows["docs/terms.pdf"]["outcome"] == "cited":
            self.assertIn("- docs/terms.pdf: convert, cited instead: ", text)
        body_of(self.apply("yes", payload=converted))
        home = (self.root / note_rel("2026-12-11-guide")).parent
        self.assertEqual((home / "guide.md").read_text(encoding="utf-8"), "# Guide\n\nInstall with one command.\n")
        self.assertFalse([path for path in home.iterdir() if path.suffix in (".docx", ".pdf")])
        for data in self.sot_bytes():
            data.decode("utf-8")  # no binary is stored
        self.assertNotIn(self.PDF, self.sot_bytes())

    def test_a_store_on_a_tracked_binary_is_cited_instead_and_the_yes_takes_it(self):
        stored = self.payload(verdicts=[{"path": "docs/guide.docx", "verdict": "store", "reason": "the guide"}])
        text = body_of(self.apply(payload=stored))["text"]
        self.assertIn("- docs/guide.docx: store, cited instead: a binary is never stored", text)
        self.assertTrue(body_of(self.apply("yes", payload=stored))["wrote"])
        self.assertEqual(self.record()["verdicts"], [{"path": "docs/guide.docx", "reason": "the guide",
                                                      "repo": self.name(), "verdict": "store"}])
        self.assertEqual(self.record()["stored"], [])

    def test_outcomes_hold_a_convert_result_only(self):
        for over in ({"docs/guide.docx": {"rule": "source"}}, {"docs/guide.docx": {"outcome": "cited"}},
                     {"web/assets/logo.png": {"outcome": "left-out", "description": "a logo"}}):
            refused = self.apply(payload=self.payload(outcomes=over))
            self.assertEqual(refused.returncode, 2, over)
        for source in ("web/assets/draft.png", "whiteboard.png"):  # untracked, and from outside the repo
            refused = self.apply(payload=self.payload(verdicts=[{"path": source, "verdict": "cite"}]))
            self.assertEqual(refused.returncode, 2, source)
            self.assertIn("has no commit to cite", refused.stderr)

    def test_a_tracked_image_is_cited_with_no_question(self):
        preview = body_of(self.apply(payload=self.payload()))
        self.assertIn(f"Cited in place: 4 files in {self.name()} at {self.commit}", preview["text"])
        self.assertEqual(preview["plan"]["flags"], [])

    def test_a_binary_with_no_commit_keeps_convert_or_leave_out(self):
        plan = body_of(self.apply(payload=self.payload()))
        board = self.rows(plan["plan"])["whiteboard.png"]
        self.assertEqual(board["outcome"], "left-out")
        self.assertIn("- whiteboard.png: [Image left out: whiteboard.png, not viewed]", plan["text"])
        for outcome in ("cited", "stored"):
            refused = self.apply(payload=self.payload(outcomes={"whiteboard.png": {"outcome": outcome}}))
            self.assertEqual(refused.returncode, 2, outcome)
        sketch = self.outside / "board.mmd"
        sketch.write_text("flowchart LR\n  Client --> Gateway\n", encoding="utf-8")
        converted = self.payload(outcomes={"whiteboard.png": {
            "outcome": "converted", "text_file": str(sketch), "name": "board.mmd", "labels": ["Client", "Gateway"]}})
        self.assertIn("- whiteboard.png: converted to board.mmd; all 2 labels present",
                      body_of(self.apply(payload=converted))["text"])

    def test_an_untracked_binary_is_left_out_and_a_changed_one_is_cited_in_place(self):
        (self.root / "web" / "assets" / "logo.png").write_bytes(self.LOGO + b"edited")  # not committed
        plan = body_of(self.apply(payload=self.payload()))
        rows = self.rows(plan["plan"])
        self.assertEqual(rows["web/assets/draft.png"]["outcome"], "left-out")
        self.assertEqual(rows["web/assets/logo.png"]["outcome"], "cited")
        body_of(self.apply("yes", payload=self.payload()))
        self.assertNotIn(self.DRAFT, self.sot_bytes())
        self.assertNotIn("draft.png", json.dumps(self.record()))  # left out: no copy and no verdict entry
        self.assertIn("- draft.png: [Image left out: draft.png, not viewed]", plan["text"])


class SmallRepo(unittest.TestCase):
    """A temporary git repo with a commit, files written by the test (2.0.0-alpha.17)."""

    FILES: dict[str, bytes] = {}

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        self.write(self.FILES)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "fixture")
        self.assertEqual(run(self.root, "init").returncode, 0)
        self.commit = git(self.root, "rev-parse", "--short=12", "HEAD").strip()

    def write(self, files: dict[str, bytes]) -> None:
        for rel, data in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def apply(self, *words: str, payload: dict, env: dict | None = None):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload), env=env)

    def rows(self, plan: dict) -> dict:
        return {row["source"]: row for row in plan["originals"]}

    def record(self) -> dict:
        return json.loads((self.root / STARTER_JSON).read_text(encoding="utf-8"))

    def stored(self) -> list[str]:
        return fx.stored_copies(self.root)


class PreviewChecks(SmallRepo):
    """The preview runs the checks the yes runs: copy names and the git identity."""

    FILES = {
        ".editorconfig": b"root = true\n",
        ".gitignore": b"*.tmp\n",
        "docs/guide.md": b"# Guide\nRun the sample.\n",
        "docs/old notes.md": b"# Old notes\n",
        "docs/Meeting notes.docx": fx.docx(["The sample runs nightly."], heading="Meeting"),
    }

    def payload(self, **over) -> dict:
        data = {"paths": ["."], "date": "2026-12-11", "notes": [
            {"slug": "guide", "title": "Guide", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "guide", "quote": "Run the sample."}]}]}
        data.update(over)
        return data

    def no_identity(self) -> dict:
        home = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(home, ignore_errors=True))
        (home / "empty").write_text("", encoding="utf-8")
        git(self.root, "config", "--unset", "user.name")
        return {"GIT_CONFIG_GLOBAL": str(home / "empty"), "GIT_CONFIG_SYSTEM": os.devnull, "HOME": str(home)}

    def test_a_store_on_a_name_the_copy_refuses_is_cited_instead_and_the_yes_takes_it(self):
        # ./ holds the root files only (2.0.0-alpha.19); docs/ has its own entry.
        payload = self.payload(verdicts=[{"path": "./", "verdict": "store", "reason": "every text, for the test"},
                                         {"path": "docs/", "verdict": "store", "reason": "every text, for the test"},
                                         {"path": "docs/Meeting notes.docx", "verdict": "convert"}])
        text = body_of(self.apply(payload=payload))["text"]
        # Both root files are cited instead: each is listed once, on its own line (2.0.0-alpha.20).
        self.assertIn("- ./: store, 0 files, every text, for the test", text)
        for rel in (".editorconfig", ".gitignore", "docs/old notes.md"):
            self.assertIn(f"- {rel}: store, cited instead: name cannot be copied", text)
            self.assertNotIn(f"{rel}: stored as", text)
        self.assertIn(f"- docs/guide.md: stored as {note_rel('2026-12-11-guide', 'guide.md')}", text)
        self.assertIn("- docs/Meeting notes.docx: converted to Meeting-notes.md", text)
        body_of(self.apply("yes", payload=payload))
        self.assertEqual([row["path"] for row in self.record()["stored"]], ["docs/Meeting notes.docx", "docs/guide.md"])
        self.assertEqual(self.stored(), ["2026-12-11-guide/Meeting-notes.md", "2026-12-11-guide/guide.md"])

    def test_a_missing_git_identity_shows_before_the_yes_and_the_yes_still_refuses(self):
        env = self.no_identity()
        before = snapshot(self.root)
        preview = body_of(self.apply(payload=self.payload(), env=env))
        self.assertIn("Before the yes:\n- added_by is the person running the command.", preview["text"])
        self.assertIn("set git user.name; do not use a speaker label or a placeholder", preview["text"])
        self.assertTrue(preview["plan"]["blockers"])
        self.assertEqual(snapshot(self.root), before)
        refused = self.apply("yes", payload=self.payload(), env=env)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("Refused: added_by is the person running the command. Pass it, or set git user.name.",
                      refused.stderr)
        self.assertEqual(snapshot(self.root), before)
        git(self.root, "config", "user.name", "person A")  # a placeholder is not a name
        self.assertIn("Before the yes:", body_of(self.apply(payload=self.payload(), env=env))["text"])
        git(self.root, "config", "user.name", "tester")
        clean = body_of(self.apply(payload=self.payload(), env=env))
        self.assertNotIn("Before the yes:", clean["text"])
        self.assertEqual(clean["plan"]["blockers"], [])
        self.assertTrue(body_of(self.apply("yes", payload=self.payload(), env=env))["wrote"])


class PeopleAnswers(SmallRepo):
    FILES = {"docs/net.md": b"# Network\nThe edge range is 203.5.6.7/24 today.\nAsk person@sample-company.org.\n"
                            b"The pool is 100.64.0.0/10, see person@example.com.\nindex 1111111..2222222 100644\n"}

    def payload(self, **over) -> dict:
        data = {"paths": ["docs"], "date": "2026-12-11", "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}], "notes": [
            {"slug": "network", "title": "Network", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "network page", "quote": "The pool is 100.64.0.0/10, see "
                                                                                "person@example.com."}]}]}
        data.update(over)
        return data

    def test_a_range_is_redacted_whole_and_not_personal_keeps_the_text(self):
        # 2.0.0-alpha.17 address lists: the address is an item to check (A1), not a flag, and redact is an answer.
        preview = body_of(self.apply(payload=self.payload()))
        flags = {flag["kind"]: flag for flag in preview["plan"]["flags"]}
        self.assertEqual(sorted(flags), ["email"])
        [item] = preview["plan"]["addresses"]
        self.assertEqual((item["id"], item["address"], item["places"], item["range"]),
                         ("A1", "203.5.6.7", ["docs/net.md L2"], "203.5.6.0/24"))
        self.assertIn("answer each by number: keep, redact, leave-out or not-personal", preview["text"])
        answers = {"A1": "redact", flags["email"]["id"]: "not-personal"}
        bad = self.apply("yes", payload=self.payload(answers={**answers, flags["email"]["id"]: "maybe"}))
        self.assertEqual(bad.returncode, 2)
        self.assertIn(f"Refused: answer {flags['email']['id']} is keep, redact, leave-out or not-personal.",
                      bad.stderr)
        done = body_of(self.apply("yes", payload=self.payload(answers=answers)))
        stored = (self.root / note_rel("2026-12-11-network", "net.md")).read_text(encoding="utf-8")
        self.assertIn("The edge range is [redacted: personal data] today.", stored)
        self.assertNotIn("/24", stored)
        self.assertIn("Ask person@sample-company.org.", stored)
        self.assertIn("100.64.0.0/10", stored)
        self.assertIn("index 1111111..2222222 100644", stored)
        self.assertIn("Marked not personal: 1", done["text"])
        self.assertIn("Added to the redact list: 203.5.6.7", done["text"])


class SecretPlaces(SmallRepo):
    FILES = {"docs/ops.md": f"# Ops\n**PR token:** may the pipeline use it.\nDB_PASSWORD={SECRET}\n".encode()}

    def test_a_secret_candidate_is_an_item_by_kind_and_line_never_the_value(self):
        payload = {"paths": ["docs"], "date": "2026-12-11", "verdicts": [
            {"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}], "notes": [
            {"slug": "ops", "title": "Ops", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "ops page", "quote": "**PR token:** may the pipeline use it."}]}]}
        raw = self.apply(payload=payload)
        preview = body_of(raw)
        self.assertEqual([(flag["id"], flag["kind"], flag["where"]) for flag in preview["plan"]["flags"]],
                         [("1", "secret?", "docs/ops.md L3")])
        done = self.apply("yes", payload={**payload, "answers": {"1": "secret"}})
        for text in (raw.stdout, raw.stderr, done.stdout, done.stderr):
            self.assertNotIn(SECRET, text)
        stored = (self.root / note_rel("2026-12-11-ops", "ops.md")).read_text(encoding="utf-8")
        self.assertIn("**PR token:** may the pipeline use it.\nDB_PASSWORD=[redacted: secret]\n", stored)


class FaithfulBytes(SmallRepo):
    NOTES = b"\xef\xbb\xbfLine one\r\nLine two\r\n"
    FILES = {"docs/notes.txt": NOTES, "docs/ops.md": f"# Ops\r\nDB_PASSWORD={SECRET}\r\n".encode()}
    PAYLOAD = {"paths": ["docs"], "date": "2026-12-11", "answers": {"1": "secret"}, "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}], "notes": [
        {"slug": "docs", "title": "Docs", "kinds": ["document"],
         "passages": [{"kind": "document", "who": "notes", "quote": "Line one"}]}]}

    def test_a_byte_order_mark_and_crlf_are_kept_and_the_recorded_hash_is_the_stored_file(self):
        body_of(self.apply("yes", payload=self.PAYLOAD))
        home = (self.root / note_rel("2026-12-11-docs")).parent
        self.assertEqual((home / "notes.txt").read_bytes(), self.NOTES)
        rows = {row["path"]: row for row in self.record()["stored"]}
        self.assertEqual(rows["docs/notes.txt"]["sha256"], hashlib.sha256((home / "notes.txt").read_bytes()).hexdigest())
        self.assertEqual((home / "ops.md").read_bytes(), b"# Ops\r\nDB_PASSWORD=[redacted: secret]\r\n")
        self.assertEqual(rows["docs/ops.md"]["copy"], note_rel("2026-12-11-docs", "ops.md"))

    def test_the_result_check_names_what_differs(self):
        from crav1_2 import add_to_sot as add_module  # noqa: PLC0415
        from crav1_2.errors import EngineError  # noqa: PLC0415
        from crav1_2.starter_apply import apply_word  # noqa: PLC0415

        real = add_module.build_note

        def tamper(*args, **kwargs):
            built = real(*args, **kwargs)
            built["originals"] = [(name, data + b"edited\n") for name, data in built["originals"]]
            return built

        before = snapshot(self.root)
        with mock.patch.object(add_module, "build_note", tamper):
            with self.assertRaises(EngineError) as caught:
                apply_word(self.root, ["yes"], json.loads(json.dumps(self.PAYLOAD)))
        self.assertEqual(snapshot(self.root), before)  # checked in memory: nothing was written
        message = caught.exception.message
        self.assertIn("Refused: the result check found an original that differs from its source: "
                      + note_rel("2026-12-11-docs", "notes.txt"), message)
        self.assertIn("differs from the plan: " + note_rel("2026-12-11-docs", "ops.md"), message)


class StarterViews(SmallRepo):
    LINES = ["The sample runs nightly.", "Runs keep seven days of logs.", "The gateway is managed.",
             "Alerts go to the on-call rota.", "Whether to keep logs longer is open."]
    FILES = {"docs/facts.md": ("# Facts\n" + "\n".join(LINES) + "\n").encode()}

    def payload(self) -> dict:
        passages = [{"kind": "fact", "who": "facts page", "quote": line} for line in self.LINES]
        passages[-1]["label"] = "open"  # an open point is not a fact
        return {"paths": ["docs"], "date": "2026-12-11", "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}], "notes": [
            {"slug": "facts", "title": "Facts", "kinds": ["fact"], "passages": passages}]}

    def links(self) -> list[str]:
        # The rollups sit beside the index; the dashboards are in the views folder (2.0.0-alpha.25).
        index = (self.root / sot_rel("index.md")).read_text(encoding="utf-8").split("## Notes")[0]
        found = re.findall(r"\]\(([\w./-]+\.md)\)", index)
        for rel in found:
            self.assertTrue((self.root / SOT / rel).resolve().is_file(), rel)
        return found

    def test_facts_are_listed_and_every_index_link_resolves(self):
        body_of(self.apply("yes", payload=self.payload()))
        facts = body_of(run(self.root, "show-sot", "facts"))["text"]
        self.assertNotIn("(none)", facts)
        for number, line in enumerate(self.LINES[:4], 1):
            self.assertIn(f"(2026-12-11-facts/note.md#p-00{number}) \"{line}\"", facts)
        self.assertNotIn(self.LINES[4], facts)
        self.assertEqual(self.links(), ["facts.md", "decisions.md", "assumptions.md"])
        self.assertEqual(run(self.root, "view").returncode, 0)
        # No todos view since 2.0.0-alpha.26; the feature list joins in 2.0.0-alpha.31; the build map is written
        # only on request since alpha.34, so the index does not link it.
        self.assertEqual(len(self.links()), 7)
        # A log written before facts were cited for starter notes still folds.
        events = [event for event in load_jsonl((self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"))
                  if event["type"] != "fact.cited"]
        self.assertEqual(fold_events(events)["facts"], {})
        self.assertIn("2026-12-11-facts", fold_events(events)["notes"])


class Untracked(SmallRepo):
    FILES = {"docs/tracked.md": b"# Tracked\nThe sample runs nightly.\n", ".gitignore": b"private/\n"}

    def payload(self, paths: list[str]) -> dict:
        return {"paths": paths, "date": "2026-12-11", "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}], "notes": [
            {"slug": "docs", "title": "Docs", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "docs", "quote": "The sample runs nightly."}]}]}

    def test_an_untracked_file_is_listed_apart_and_never_stored(self):
        self.write({"docs/draft.md": b"# Draft\n", "private/keep.md": b"# Kept out\n"})
        preview = body_of(self.apply(payload=self.payload(["."])))
        text = preview["text"]
        self.assertIn(f"- docs/tracked.md: stored as {note_rel('2026-12-11-docs', 'tracked.md')}", text)
        self.assertIn("Untracked files, not stored (add them to git and run again, or name the file in paths):\n"
                      "- docs/draft.md\n", text)
        self.assertEqual(text.count("docs/draft.md"), 1)
        self.assertIn("- private/: git-ignored", text)
        self.assertEqual(preview["plan"]["untracked"], ["docs/draft.md"])
        # Written between the preview and the yes, in a folder git does not know: never an original.
        self.write({"converted/sketch.mmd": b"flowchart LR\n  A --> B\n"})
        done = body_of(self.apply("yes", payload=self.payload(["."])))
        self.assertTrue(done["wrote"])
        self.assertEqual(self.stored(), ["2026-12-11-docs/tracked.md"])

    def test_a_file_named_in_paths_is_taken_as_asked(self):
        self.write({"docs/draft.md": b"# Draft\n"})
        preview = body_of(self.apply(payload=self.payload(["docs", "docs/draft.md"])))
        self.assertIn(f"- docs/draft.md: stored as {note_rel('2026-12-11-docs', 'draft.md')}", preview["text"])
        self.assertEqual(preview["plan"]["untracked"], [])

    def test_outside_git_the_walk_lists_everything(self):
        from crav1_2.starter_scan import scan  # noqa: PLC0415

        plain = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(plain, ignore_errors=True))
        (plain / "docs").mkdir()
        (plain / "docs" / "a.md").write_text("# A\n", encoding="utf-8")
        found = scan(plain, ["docs"])
        self.assertEqual([row["path"] for row in found["files"]], ["docs/a.md"])
        self.assertEqual(found["untracked"], [])


class FinalNames(SmallRepo):
    FILES = {f"docs/{part}/README.md": f"# {part.upper()}\nPart {part} of the sample.\n".encode() for part in "abcd"}
    FILES.update({"guide/README.md": b"# Guide\nRead the guide.\n"})

    def note(self, slug: str, quote: str) -> dict:
        return {"slug": slug, "title": slug.title(), "kinds": ["document"],
                "passages": [{"kind": "document", "who": slug, "quote": quote}]}

    def test_the_preview_shows_the_names_the_yes_writes_with_their_sources(self):
        payload = {"paths": ["docs", "guide"], "date": "2026-12-11", "verdicts": [
            {"path": "docs/", "verdict": "store", "reason": "the parts"},
            {"path": "guide/", "verdict": "store", "reason": "the guide"}], "notes": [
            self.note("docs", "Part a of the sample."),
            self.note("guide", "Read the guide.")]}
        text = body_of(self.apply(payload=payload))["text"]
        expected = {"docs/a/README.md": "README.md", "docs/b/README.md": "02-README.md",
                    "docs/c/README.md": "03-README.md", "docs/d/README.md": "04-README.md"}
        for source, name in expected.items():
            self.assertIn(f"- {source}: stored as {note_rel('2026-12-11-docs', name)}\n", text)
        # One counter per note; the full stored path shows the folder (2.0.0-alpha.20).
        self.assertIn(f"- guide/README.md: stored as {note_rel('2026-12-11-guide', 'README.md')}\n", text)
        done = body_of(self.apply("yes", payload=payload))
        self.assertEqual(self.stored(), sorted(["2026-12-11-docs/" + name for name in expected.values()]
                                               + ["2026-12-11-guide/README.md"]))
        rows = {row["path"]: row["copy"] for row in self.record()["stored"]}
        for source, name in expected.items():
            self.assertEqual(rows[source], note_rel("2026-12-11-docs", name))
            stored = (self.root / note_rel("2026-12-11-docs", name)).read_bytes()
            self.assertEqual(stored, self.FILES[source])
            self.assertIn(f"- {note_rel('2026-12-11-docs', name)} from {source}\n", done["text"])
        self.assertIn(f"- {note_rel('2026-12-11-guide', 'README.md')} from guide/README.md\n", done["text"])
        note = (self.root / note_rel("2026-12-11-docs")).read_text(encoding="utf-8")
        self.assertIn("README.md, 02-README.md, 03-README.md, 04-README.md", note)


class AddToSotOriginals(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        self.assertEqual(run(self.root, "init").returncode, 0)

    def test_a_word_original_is_converted_never_copied(self):
        staging = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(staging, ignore_errors=True))
        (staging / "minutes.docx").write_bytes(fx.docx(["Gateway stays managed."], heading="Minutes"))
        payload = {"title": "Minutes", "date": "2026-12-11", "slug": "minutes",
                   "extractor": {"passages": [{"kind": "document", "who": "minutes", "quote": "Gateway stays managed."}]},
                   "originals": [{"name": "minutes.docx", "from": str(staging / "minutes.docx")}]}
        written = body_of(run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload)))
        home = (self.root / note_rel(written["note_id"])).parent
        self.assertEqual(sorted(path.name for path in home.iterdir()), ["minutes.md", "note.md"])
        self.assertEqual((home / "minutes.md").read_text(encoding="utf-8"), "# Minutes\n\nGateway stays managed.\n")
        event = json.loads((self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(event["data"]["files"], ["minutes.md"])

    def test_an_old_note_still_renders_and_folds(self):
        old = {"v": 1, "id": "01KC0000000000000000000001", "at": "2026-11-25T11:41:00+01:00", "by": "engine",
               "run": "s-0001", "type": "note.added",
               "data": {"note": "2026-11-25-outbound-channel", "kinds": ["chat"], "date": "2026-11-25",
                        "files": ["screenshot-1.png"], "from_sources": None, "passages": 1,
                        "passage_list": [{"id": "p-001", "kind": "chat", "who": "person A", "quote": "Agreed."}]}}
        self.assertEqual(run(self.root, "append", stdin=json.dumps(old)).returncode, 0)
        folder = (self.root / note_rel("2026-11-25-outbound-channel")).parent
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "screenshot-1.png").write_bytes(fx.PNG)
        self.assertEqual(run(self.root, "rebuild-views").returncode, 0)
        note = (folder / "note.md").read_text(encoding="utf-8")
        self.assertIn("Originals: screenshot-1.png", note)
        self.assertEqual((folder / "screenshot-1.png").read_bytes(), fx.PNG)
        state = fold_events(load_jsonl((self.root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8")))
        self.assertEqual(state["notes"]["2026-11-25-outbound-channel"]["files"], ["screenshot-1.png"])


if __name__ == "__main__":
    unittest.main()
