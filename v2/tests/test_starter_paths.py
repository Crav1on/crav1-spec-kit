"""Paths no trial of alpha.18 exercised, the version-number rule and the counts (2.0.0-alpha.19): a suspected
secret in a stored file and each answer, an unanswered one, same-name stored files, four-part versions that are
not addresses, and the dropped-finds line. Every repo is built in the test; the fake key is assembled here."""

from __future__ import annotations

import json
import shutil
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import starter_fixtures as fx
from crav1_2.paths import STARTER_JSON, note_rel
from crav1_2.redact import IpLists, address_finds
from test_add_show import body_of, run
from test_starter_repos import make_repo

from support import temp_dir

VALUE = "Q" + "w3Rt" * 6
OPS = f"# Ops\nThe service restarts nightly.\nDB_PASSWORD={VALUE}\nKeep the logs.\n"
READMES = {f"docs/{part}/README.md": f"# {part.upper()}\nPart {part} of the sample.\n" for part in "abcd"}
READMES["docs/c/README.md"] += "Write to person@sample-company.org for access.\n"
READMES["guide/README.md"] = "# Guide\nRead the guide.\n"


class Base(unittest.TestCase):
    FILES: dict = {}

    def setUp(self):
        self.parent = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.parent, ignore_errors=True))
        self.root = self.parent / "sample"
        make_repo(self.root, self.FILES)
        self.assertEqual(run(self.root, "init").returncode, 0)

    def apply(self, payload: dict, *words: str):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def record(self) -> dict:
        return json.loads((self.root / STARTER_JSON).read_text(encoding="utf-8"))


class SuspectedSecret(Base):
    FILES = {"docs/ops.md": OPS}

    def payload(self, **over) -> dict:
        data = {"paths": ["docs"], "date": "2026-12-12",
                "verdicts": [{"path": "docs/", "verdict": "store", "reason": "how the service is run"}],
                "notes": [{"slug": "ops", "title": "Ops", "kinds": ["document"], "passages": [
                    {"kind": "document", "who": "ops page", "quote": "The service restarts nightly."}]}]}
        data.update(over)
        return data

    def copy(self) -> bytes:
        return (self.root / note_rel("2026-12-12-ops", "ops.md")).read_bytes()

    def test_secret_removes_it_at_its_place_and_nothing_else_changes(self):
        preview = body_of(self.apply(self.payload()))
        self.assertEqual([(item["id"], item["kind"], item["where"]) for item in preview["plan"]["flags"]],
                         [("1", "secret?", "docs/ops.md L3")])
        body_of(self.apply(self.payload(answers={"1": "secret"}), "yes"))
        self.assertEqual(self.copy().decode().splitlines(), ["# Ops", "The service restarts nightly.",
                                                             "DB_PASSWORD=[redacted: secret]", "Keep the logs."])

    def test_not_secret_keeps_the_bytes_and_is_counted_apart(self):
        done = body_of(self.apply(self.payload(answers={"1": "not-secret"}), "yes"))
        self.assertEqual(self.copy(), OPS.encode())
        self.assertIn("Marked not secret: 1", done["text"])

    def test_leave_out_leaves_the_file_out(self):
        preview = body_of(self.apply(self.payload(answers={"1": "leave-out"})))
        self.assertIn("ops.md: a text file left out at your answer", preview["text"])
        body_of(self.apply(self.payload(answers={"1": "leave-out"}), "yes"))
        self.assertEqual(fx.stored_copies(self.root), [])
        self.assertEqual(self.record()["stored"], [])

    def test_unanswered_the_file_is_cited_instead_and_the_yes_succeeds(self):
        raw = self.apply(self.payload())
        self.assertIn("1. secret? at docs/ops.md L3 (read the line: a credential or key that could work, or not); "
                      "no answer: the file is cited instead", body_of(raw)["text"])
        done = body_of(self.apply(self.payload(), "yes"))
        self.assertTrue(done["wrote"])
        self.assertIn("Cited instead, a secret? item had no answer: docs/ops.md", done["text"])
        self.assertEqual(self.record()["stored"], [])
        self.assertEqual(self.record()["verdicts"][0]["path"], "docs/")
        for path in self.root.rglob("*"):
            if path.is_file() and ".git" not in path.parts and path != self.root / "docs/ops.md":
                self.assertNotIn(VALUE.encode(), path.read_bytes(), path)


class SameNames(Base):
    FILES = READMES

    def test_four_readmes_in_one_note_two_notes_and_a_left_out_file(self):
        payload = {"paths": ["docs", "guide"], "date": "2026-12-12", "place": {"1": "work"},
                   "verdicts": [{"path": "docs/", "verdict": "store", "reason": "the parts"},
                                {"path": "guide/", "verdict": "store", "reason": "the guide"}],
                   "notes": [{"slug": "parts", "title": "Parts", "kinds": ["document"], "passages": [
                       {"kind": "document", "who": "part a", "quote": "Part a of the sample."}]},
                             {"slug": "guide", "title": "Guide", "kinds": ["document"], "passages": [
                       {"kind": "document", "who": "guide", "quote": "Read the guide."}]}]}
        names = {"docs/a/README.md": "README.md", "docs/b/README.md": "02-README.md",
                 "docs/c/README.md": "03-README.md", "docs/d/README.md": "04-README.md"}
        text = body_of(self.apply({**payload, "answers": {"1": "keep"}}))["text"]
        for source, name in names.items():
            self.assertIn(f"- {source}: stored as {note_rel('2026-12-12-parts', name)}\n", text)
        self.assertIn(f"- guide/README.md: stored as {note_rel('2026-12-12-guide', 'README.md')}\n", text)
        # Left out at an answer: the others keep the names the preview showed.
        left = {**payload, "answers": {"1": "leave-out"}}
        body_of(self.apply(left, "yes"))
        # The copies sit flat in the note's own folder, beside note.md (2.0.0-alpha.25).
        home = (self.root / note_rel("2026-12-12-parts")).parent
        self.assertEqual(sorted(path.name for path in home.iterdir()),
                         ["02-README.md", "04-README.md", "README.md", "note.md"])
        self.assertEqual((self.root / note_rel("2026-12-12-guide", "README.md")).read_text(),
                         READMES["guide/README.md"])
        copies = {row["path"]: row["copy"] for row in self.record()["stored"]}
        self.assertEqual(copies, {"docs/a/README.md": note_rel("2026-12-12-parts", "README.md"),
                                  "docs/b/README.md": note_rel("2026-12-12-parts", "02-README.md"),
                                  "docs/d/README.md": note_rel("2026-12-12-parts", "04-README.md"),
                                  "guide/README.md": note_rel("2026-12-12-guide", "README.md")})


class Versions(Base):
    FILES = {"src/Sample.App/Sample.App.csproj":
             '<Project>\n  <PackageReference Include="Sample.Lib" Version="11.3.2.1" />\n'
             '  <PropertyGroup><Version>11.3.2.1</Version></PropertyGroup>\n</Project>\n',
             "docs/ops.md": "# Ops\nConnect with ssh 11.3.2.1 from the jump host.\nMail person@sample-company.org.\n"
                            "Or person@sample-company.net.\n"}

    def test_a_version_number_is_not_an_address_and_a_real_one_still_is(self):
        for text in ('Version="11.3.2.1"', "<Version>11.3.2.1</Version>", '"version": "11.3.2.1"',
                     '[assembly: AssemblyVersion("11.3.2.1")]', "version 11.3.2.1", "v=11.3.2.1"):
            self.assertEqual(address_finds(text, IpLists()), [], text)
        self.assertEqual([item["address"] for item in address_finds("ssh 11.3.2.1", IpLists())], ["11.3.2.1"])
        self.assertEqual([item["address"] for item in address_finds('Version="1.2.3.4" host 11.3.2.1', IpLists())],
                         ["11.3.2.1"])
        scan = body_of(run(self.root, "starter", "scan", "."))
        groups = {group["path"]: group for group in scan["inventory"]}
        self.assertNotIn("candidates", groups["src/Sample.App/"])
        self.assertEqual(groups["docs/"]["candidates"]["address"], 1)

    def test_add_to_sot_follows_the_same_rule(self):
        quiet = {"title": "Build", "date": "2026-12-12", "slug": "build", "extractor": {
            "passages": [{"kind": "document", "who": "project file", "quote": "<Version>11.3.2.1</Version>"}]}}
        self.assertTrue(body_of(run(self.root, "add-to-sot", "from-document", stdin=json.dumps(quiet)))["wrote"])
        loud = {"title": "Ops", "date": "2026-12-12", "slug": "ops", "extractor": {
            "passages": [{"kind": "document", "who": "ops page", "quote": "Connect with ssh 11.3.2.1 today."}]}}
        waiting = body_of(run(self.root, "add-to-sot", "from-document", stdin=json.dumps(loud)))
        self.assertFalse(waiting["wrote"])
        self.assertEqual([item["address"] for item in waiting["addresses"]], ["11.3.2.1"])

    def test_the_dropped_finds_line_counts_files(self):
        text = body_of(self.apply({"paths": ["."], "date": "2026-12-12"}))["text"]
        self.assertIn("Not checked, nothing is copied: 0 secret and 2 personal candidates in 1 cited file.", text)


if __name__ == "__main__":
    unittest.main()
