"""starter scan, convert and check (2.0.0-alpha.14). Synthetic fixtures built in the test."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import starter_fixtures as fx
from crav1_2 import repos, starter_convert, starter_record
from crav1_2.paths import REPOS_JSON, STARTER_JSON, note_rel
from crav1_2.redact import IpLists, address_finds, check_addresses
from crav1_2.starter_check import check
from crav1_2.starter_scan import people_finds, people_spans, scan
from test_add_show import body_of, run

from support import temp_dir

SECRET = "Ab3Xy9Qz" * 5
# The client's own architecture page: a source the scan reads, never a kit content path.
ARCH = "docs/app-architecture.md"


def found_problems(result):
    """starter check exits 1 when it finds a problem (2.0.0-alpha.20), with the same JSON."""
    assert result.returncode == 1, result.stderr
    return json.loads(result.stdout)
ARCHITECTURE = (
    "# Architecture\n"
    "Session state lives in a shared cache.\n"
    "Contact: owner@sample-company.org or +46 70 123 45 67.\n"
    "Refunds go to GB82 WEST 1234 5698 7654 32.\n"
    "Test card 4111 1111 1111 1111 only.\n"
    "The gateway is at 203.5.6.7, release 1.2.3, on 2026-12-11.\n"
    "Person B was born 1990-04-12. Their number is 123-45-6789.\n"
)
VALUES = ("owner@sample-company.org", "+46 70 123 45 67", "GB82 WEST", "4111 1111", "203.5.6.7", "1990-04-12",
          "123-45-6789", SECRET)


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Fixture(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        files = {
            ARCH: ARCHITECTURE.encode(),
            "docs/copy-of-architecture.md": ARCHITECTURE.encode(),
            "docs/flow.mmd": b"flowchart LR\n  Client --> Gateway\n",
            "docs/design.docx": fx.docx(["The gateway runs managed."], heading="Design"),
            "docs/photo.txt": fx.PNG,
            "src/app.py": f'DATABASE_PASSWORD = "{SECRET}"\nprint("ok")\n'.encode(),
            "node_modules/lib/index.js": b"module.exports = 1;\n",
            "package-lock.json": b"{}\n",
            "dist/bundle.js": b"var a=1;\n",
            "static/app.min.js": b"var a=1;\n",
            "tests/fixtures/sample.json": b'{"mail": "fixture@sample-company.org"}\n',
            "private/notes.md": b"ignored\n",
            ".gitignore": b"private/\n",
        }
        for rel, data in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "fixture")

    def files(self, result: dict) -> dict:
        return {row["path"]: row for row in result["files"]}


class Scan(Fixture):
    def test_rows_hold_facts_hashes_and_no_kind(self):
        result = body_of(run(self.root, "starter", "scan", "."))
        rows = {row["path"]: row for row in scan(self.root, ["."], full=True)["files"]}
        arch = rows[ARCH]
        self.assertNotIn("kind", arch)
        self.assertNotIn("format", arch)
        self.assertEqual(arch["sha256"], hashlib.sha256(ARCHITECTURE.encode()).hexdigest())
        self.assertTrue(arch["text"])
        self.assertEqual(rows["docs/copy-of-architecture.md"]["duplicate_of"], ARCH)
        self.assertEqual(arch["also_at"], ["docs/copy-of-architecture.md"])
        self.assertEqual(rows["docs/design.docx"]["format"], "word")
        self.assertTrue(rows["docs/design.docx"]["convertible"])
        self.assertEqual(rows["docs/photo.txt"]["format"], "image")
        self.assertFalse(rows["docs/photo.txt"]["text"])
        for rel in ("docs/flow.mmd", "src/app.py", "package-lock.json", "static/app.min.js", "dist/bundle.js",
                    "node_modules/lib/index.js", "tests/fixtures/sample.json"):
            # Tracked files are listed as they are: no kind, no skip by name or folder (2.0.0-alpha.18).
            self.assertNotIn("kind", rows[rel], rel)
            self.assertIsNone(rows[rel]["skip"], rel)
        skips = {row["path"]: row["skip"] for row in result["skipped"]}
        self.assertEqual(skips, {"private/": "git-ignored"})
        self.assertEqual(result["commit"], git(self.root, "rev-parse", "--short=12", "HEAD").strip())
        self.assertEqual(result["load"], ["judge.md", "binaries.md"])

    def test_candidates_are_counted_never_placed_or_shown(self):
        raw = run(self.root, "starter", "scan", ".")
        result = body_of(raw)
        rows = {row["path"]: row for row in scan(self.root, ["."], full=True)["files"]}
        self.assertEqual(rows["src/app.py"]["candidates"], {"secret": 1})
        self.assertEqual(rows[ARCH]["candidates"], {"personal": 6, "address": 1})
        self.assertEqual(rows["tests/fixtures/sample.json"]["candidates"], {"personal": 1})
        docs = next(group for group in result["inventory"] if group["path"] == "docs/")
        self.assertEqual(docs["candidates"], {"secret": 0, "personal": 12, "address": 2})
        self.assertNotIn("people", json.dumps(result))
        for value in VALUES:
            self.assertNotIn(value, raw.stdout + raw.stderr, value)

    def test_no_false_hit_on_plain_prose(self):
        prose = "Release 1.2.3 shipped on 2026-12-11 at 10:30. Order 12345678 is open. See section 4.1.2.\n"
        self.assertEqual(people_finds(prose), [])
        self.assertEqual(people_finds("IBAN GB00 WEST 1234 5698 7654 32 is wrong.\n"), [])
        self.assertEqual(people_finds("Card 4111 1111 1111 1112 fails Luhn.\n"), [])

    def test_addresses_that_point_at_no_one_are_not_flagged(self):
        for text in ("100.64.0.0/10", "fd7a:115c:a1e0::/48", "fd7a:115c:a1e0::1", "127.0.0.1", "169.254.1.1",
                     "198.51.100.7", "2001:db8::1", "10.20.0.0/16", "netmask 255.255.255.0", "person@example.com",
                     "host@build.example", "a@x.test", "ops@mail.example.org", "index 1111111..2222222 100644",
                     "Use Foo::Bar and A::B here.", "fe80::1"):
            self.assertEqual(people_finds(text + "\n"), [], text)
            # The shared address rule (2.0.0-alpha.17) shows none of these to check either.
            self.assertEqual(check_addresses(text + "\n", IpLists()), [], text)

    def test_what_can_point_at_someone_is_still_flagged(self):
        text = ("Host 203.5.6.7 and 192.168.1.5 and 2a01:4f8:c0c:1::1 and 10.20.0.5/16.\n"
                "Mail person@sample-company.org. Card 4111 1111 1111 1111. IBAN GB82 WEST 1234 5698 7654 32.\n")
        kinds = {item["kind"] for item in people_finds(text)}
        # Addresses are no longer personal-data finds (2.0.0-alpha.17): public ones are checked, private ones kept.
        self.assertEqual(kinds, {"email", "card", "iban"})
        self.assertEqual([item["address"] for item in check_addresses(text, IpLists())],
                         ["203.5.6.7", "2a01:4f8:c0c:1::1"])
        tokens = [item["token"] for item in address_finds("Range 203.5.6.7/24 here.", IpLists())]
        self.assertEqual(tokens, ["203.5.6.7/24"])
        self.assertEqual(people_spans("Range 203.5.6.7/24 here."), [])

    def test_the_record_marks_new_changed_unchanged_and_gone(self):
        # The client repo record and the starter's record as an earlier yes left them (2.0.0-alpha.19): it read
        # a commit that still held docs/removed.md and stored two docs files, flow.mmd under an older hash.
        (self.root / "docs" / "removed.md").write_text("# Removed\n", encoding="utf-8")
        git(self.root, "add", "docs/removed.md")
        git(self.root, "commit", "-qm", "removed later")
        commit = git(self.root, "rev-parse", "HEAD").strip()
        name = scan(self.root, ["."])["repos"][0]["entry"]["repo"]
        (self.root / REPOS_JSON).parent.mkdir(parents=True)
        (self.root / REPOS_JSON).write_bytes(repos.to_bytes([{"commit": commit, "location": ".", "repo": name}]))
        note = "2026-12-11-architecture-doc"
        stored = [{"copy": note_rel(note, "app-architecture.md"), "path": ARCH, "repo": name,
                   "sha256": hashlib.sha256(ARCHITECTURE.encode()).hexdigest()},
                  {"copy": note_rel(note, "flow.mmd"), "path": "docs/flow.mmd", "repo": name, "sha256": "0" * 64}]
        (self.root / STARTER_JSON).write_bytes(starter_record.to_bytes({**starter_record.empty(), "stored": stored}))
        git(self.root, "rm", "-q", "docs/removed.md")
        (self.root / "src" / "app.py").write_text("print('changed')\n", encoding="utf-8")
        (self.root / "src" / "new.py").write_text("print('new')\n", encoding="utf-8")
        git(self.root, "add", "src/new.py")  # tracked, not committed; an untracked file is listed apart
        result = scan(self.root, ["docs", "src"], full=True)
        rows = self.files(result)
        self.assertEqual(rows[ARCH]["state"], "unchanged")
        self.assertEqual(rows["docs/flow.mmd"]["state"], "changed")  # its stored hash differs
        self.assertEqual(rows["docs/design.docx"]["state"], "unchanged")  # cited, and the same since the commit
        self.assertEqual(rows["src/app.py"]["state"], "changed")
        self.assertEqual(rows["src/new.py"]["state"], "new")
        self.assertEqual(result["gone"], ["docs/removed.md"])
        self.assertIn("rerun.md", result["load"])

    def test_a_file_outside_the_repo_is_named_not_located(self):
        outside = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(outside, ignore_errors=True))
        (outside / "minutes.md").write_text("Minutes.\n", encoding="utf-8")
        result = scan(self.root, [str(outside / "minutes.md")])
        self.assertEqual(result["files"][0]["path"], "minutes.md")
        self.assertFalse(result["files"][0]["inside"])
        self.assertNotIn(str(outside), json.dumps(result))


class Convert(Fixture):
    def setUp(self):
        super().setUp()
        self.out = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.out, ignore_errors=True))

    def test_word_to_markdown_with_tracked_changes_and_comments(self):
        source = self.root / "docs" / "review.docx"
        source.write_bytes(fx.docx(["First line.", f"api_key={SECRET}"], heading="Review", inserted="Added.",
                                   deleted="Removed.", comment=("reviewer", "2026-12-01T10:00:00Z", "Check this.")))
        raw = run(self.root, "starter", "convert", "docs/review.docx", "--out", str(self.out / "review.md"))
        result = body_of(raw)
        self.assertTrue(result["converted"])
        text = (self.out / "review.md").read_text(encoding="utf-8")
        self.assertEqual(text.split("\n\n")[:2], ["# Review", "First line."])
        self.assertIn("Added.", text)
        self.assertNotIn("Removed.", text)
        self.assertEqual(result["tracked_changes"], 2)
        self.assertEqual(result["comments"], [{"author": "reviewer", "date": "2026-12-01T10:00:00Z", "text": "Check this."}])
        self.assertEqual(result["secrets"], ["secret"])
        self.assertNotIn(SECRET, raw.stdout)

    def test_spreadsheet_slides_and_the_out_folder(self):
        (self.root / "docs" / "plan.xlsx").write_bytes(fx.xlsx({"Owners": [["Area", "Role"], ["Gateway", "platform"]],
                                                                "Dates": [["Go-live", "2027-01-15"]]}))
        sheets = body_of(run(self.root, "starter", "convert", "docs/plan.xlsx", "--out", str(self.out / "plan.csv")))
        names = [Path(path).name for path in sheets["outputs"]]
        self.assertEqual(names, ["plan-01-owners.csv", "plan-02-dates.csv"])
        self.assertEqual((self.out / "plan-01-owners.csv").read_text(encoding="utf-8"), "Area,Role\nGateway,platform\n")
        (self.root / "docs" / "deck.pptx").write_bytes(fx.pptx([["Goals", "Fail over in a minute"], ["Next"]]))
        deck = body_of(run(self.root, "starter", "convert", "docs/deck.pptx"))
        text = Path(deck["outputs"][0]).read_text(encoding="utf-8")
        self.addCleanup(lambda: shutil.rmtree(Path(deck["outputs"][0]).parent, ignore_errors=True))
        self.assertEqual(text, "## Slide 1\n\nGoals\n\nFail over in a minute\n\n## Slide 2\n\nNext\n")
        self.assertFalse(Path(deck["outputs"][0]).resolve().is_relative_to(self.root.resolve()))
        inside = run(self.root, "starter", "convert", "docs/deck.pptx", "--out", "docs/deck.md")
        self.assertEqual(inside.returncode, 2)
        self.assertIn("outside the repo", inside.stderr)
        self.assertFalse((self.root / "docs" / "deck.md").exists())

    def test_pdf_without_a_tool_and_an_image_are_not_converted(self):
        (self.root / "docs" / "scan.pdf").write_bytes(b"%PDF-1.4\n%synthetic\n")
        with mock.patch.object(starter_convert, "pdf_tool", return_value=None):
            result = starter_convert.convert(self.root, "docs/scan.pdf", str(self.out / "scan.txt"))
        self.assertFalse(result["converted"])
        self.assertIn("no PDF tool", result["reason"])
        image = body_of(run(self.root, "starter", "convert", "docs/photo.txt", "--out", str(self.out / "p.md")))
        self.assertFalse(image["converted"])
        self.assertIn("image", image["reason"])


class Check(Fixture):
    def test_quotes_docx_labels_and_svg(self):
        converted = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(converted, ignore_errors=True))
        good = converted / "design.md"
        starter_convert.convert(self.root, "docs/design.docx", str(good))
        bad = converted / "bad.md"
        bad.write_text("# Design\n\nThe gateway runs self-hosted.\n", encoding="utf-8")
        result = check(self.root, {
            "quotes": [{"path": ARCH, "lines": "L2-L2", "quote": "Session state lives in a shared cache."},
                       {"path": ARCH, "lines": "L1-L1", "quote": "Session state lives"},
                       {"path": ARCH, "quote": "Not in the file."}],
            "docx": [{"source": "docs/design.docx", "converted": str(good)},
                     {"source": "docs/design.docx", "converted": str(bad)}],
        })
        self.assertEqual([(p["check"], p["what"]) for p in result["problems"]], [
            ("quote", "quote 2 is not at the cited lines"), ("quote", "quote 3 is not in the source"),
            ("docx", "the converted text differs at word 4")])
        labels = converted / "labels.txt"
        labels.write_text("Client\nGateway\nDatabase\n", encoding="utf-8")
        missing = found_problems(run(self.root, "starter", "check", "--labels", str(labels), "docs/flow.mmd"))
        self.assertEqual(missing["problems"][0]["what"], "1 of 3 labels are missing")
        svg = converted / "unsafe.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
                       '<script>alert(1)</script><image xlink:href="https://example.test/x.png"/>'
                       '<rect onclick="x()"/></svg>', encoding="utf-8")
        whats = {p["what"] for p in found_problems(run(self.root, "starter", "check", "--svg", str(svg)))["problems"]}
        self.assertEqual(whats, {"has a script element", "links outside the file", "has an onclick handler"})
        clean = converted / "clean.svg"
        clean.write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect id="a"/><use href="#a"/></svg>', encoding="utf-8")
        self.assertTrue(body_of(run(self.root, "starter", "check", "--svg", str(clean)))["ok"])
        broken = converted / "broken.svg"
        broken.write_text("<svg><rect></svg>", encoding="utf-8")
        self.assertEqual(check(self.root, {"svg": [str(broken)]})["problems"][0]["what"], "not well-formed XML")

    def test_code_citations_decisions_and_dates(self):
        commit = git(self.root, "rev-parse", "--short", "HEAD").strip()
        result = check(self.root, {
            "code": [{"path": "src/app.py", "lines": "L1-L2", "commit": commit},
                     {"path": "src/app.py", "lines": "L1-L9", "commit": commit},
                     {"path": "src/gone.py", "commit": commit},
                     {"path": "src/app.py", "commit": "0" * 12}],
            "decisions": [{"question": "Where does session state live?", "chosen": "a shared cache", "source": "a#p-001"},
                          {"question": "where does session state  live?", "chosen": "a database", "source": "b#p-002"},
                          {"question": "Which gateway?", "chosen": "managed"}],
            "dates": [{"text": "Signed 03/04/2025.", "where": "a#p-001"}, {"text": "Signed 13/04/2025 and 2025-03-04.",
                                                                             "where": "a#p-002"}],
        })
        self.assertEqual([(p["check"], p["where"], p["what"]) for p in result["problems"]], [
            ("code", f"src/app.py L1-L9 @ {commit}", "the line span is outside the file"),
            ("code", f"src/gone.py @ {commit}", "the path does not exist at that commit"),
            ("code", f"src/app.py @ {'0' * 12}", "the commit does not exist"),
            ("decisions", "a#p-001, b#p-002", "two decisions on one question"),
            ("dates", "a#p-001", "03/04/2025 reads two ways (day/month or month/day)"),
        ])
        self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
