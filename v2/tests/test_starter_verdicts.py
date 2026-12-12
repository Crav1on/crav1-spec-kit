"""The starter's verdicts (2.0.0-alpha.18): citation-first, the mechanical store check, manifest columns, reruns.

Every fixture is built here in a temporary git repo with a commit; no file is committed to the kit.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import starter_fixtures as fx
from crav1_2.paths import EVENT_LOGS
from crav1_2.starter_verdict import STORE_MAX_BYTES
from test_add_show import body_of, run

from support import snapshot, temp_dir

PROTO = "src/Sample.Contracts/proto/sample/v1/sample.proto"
SLN = b"\xef\xbb\xbfMicrosoft Visual Studio Solution File, Format Version 12.00\r\n"
FIXTURES = {f"tests/Sample.Tests/Recorded/output-{number:02d}.txt": f"recorded output {number}\n".encode()
            for number in range(1, 21)}


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Repo(unittest.TestCase):
    FILES: dict[str, bytes] = {
        PROTO: b'syntax = "proto3";\npackage sample.v1;\n',
        "src/Sample.App/Sample.App.csproj": b'<Project Sdk="Microsoft.NET.Sdk">\n</Project>\n',
        "src/Sample.App/sample.service": b"[Unit]\nDescription=Sample\n",
        "src/Sample.App/Program.cs": b"class Program {}\n",
        "sample.sln": SLN,
        ".editorconfig": b"root = true\n",
        "docs/architecture.md": b"# Architecture\nThe app reads the contract.\n",
        "docs/decisions/one.md": b"# One\nWe chose the contract first.\n",
        "docs/drafts/scratch.md": b"# Scratch\nNot for readers.\n",
        **FIXTURES,
    }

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

    def payload(self, verdicts: list[dict] | None = None, **over) -> dict:
        data = {"paths": ["."], "date": "2026-12-12", "notes": [
            {"slug": "architecture", "title": "Architecture", "kinds": ["document"], "sources": ["docs/"],
             "passages": [{"kind": "document", "who": "architecture page", "quote": "The app reads the contract."}]},
            {"slug": "code-read", "title": "What the code shows", "kinds": ["fact"], "sources": ["src/", "./"],
             "passages": [{"path": PROTO, "lines": "L1-L1", "quote": 'syntax = "proto3";'}]}]}
        if verdicts is not None:
            data["verdicts"] = verdicts
        data.update(over)
        return data

    def apply(self, *words: str, payload: dict):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def stored(self) -> list[str]:
        base = self.root / "sot" / "originals"
        return sorted(path.relative_to(base).as_posix() for path in base.rglob("*")
                      if path.is_file() and path.name != "MANIFEST.tsv")

    def manifest(self, note: str) -> list[list[str]]:
        lines = (self.root / "sot/originals" / note / "MANIFEST.tsv").read_text(encoding="utf-8").splitlines()
        return [line.split("\t") for line in lines]

    def verdict_block(self, text: str) -> str:
        return text.split("Verdicts:\n", 1)[1].split("\nStored: ", 1)[0]


class CitationFirst(Repo):
    def test_no_verdicts_cites_everything_and_stores_nothing(self):
        preview = body_of(self.apply(payload=self.payload()))
        self.assertEqual(self.verdict_block(preview["text"]), f"- everything else: cite, {len(self.FILES)} files")
        self.assertNotIn("stored as", preview["text"])
        self.assertIn("\nStored: 0 files, 0 B\n", preview["text"])
        self.assertTrue(body_of(self.apply("yes", payload=self.payload()))["wrote"])
        self.assertEqual(self.stored(), [])
        rows = {cells[0]: cells[1:] for cells in self.manifest("2026-12-12-code-read")[1:]}
        for group in ("src/", "tests/"):
            self.assertEqual(rows[group], ["-", "cited", f"commit {self.commit}", "cite", ""], group)
        for rel in ("sample.sln", ".editorconfig"):
            sha = hashlib.sha256(self.FILES[rel]).hexdigest()
            self.assertEqual(rows[rel], [sha, "cited", f"commit {self.commit}", "cite", ""], rel)
        docs = {cells[0]: cells[1:] for cells in self.manifest("2026-12-12-architecture")[1:]}
        self.assertEqual(docs["docs/"], ["-", "cited", f"commit {self.commit}", "cite", ""])
        # The contract, the project, the unit file, the solution with its byte-order mark, the editor settings
        # and the twenty recorded outputs are all read in place: nothing is copied.
        for data in self.FILES.values():
            self.assertNotIn(data, [value for rel, value in snapshot(self.root).items() if rel.startswith("sot/")])

    def test_a_folder_store_with_a_file_cite_and_the_most_specific_entry_wins(self):
        verdicts = [{"path": "docs/", "verdict": "store", "reason": "architecture and decisions"},
                    {"path": "docs/drafts/", "verdict": "cite", "reason": "drafts, not for readers"},
                    {"path": "docs/decisions/one.md", "verdict": "cite"}]
        preview = body_of(self.apply(payload=self.payload(verdicts)))
        self.assertEqual(self.verdict_block(preview["text"]).splitlines(), [
            "- docs/: store, 1 file, architecture and decisions",
            "- docs/drafts/: cite, 1 file, drafts, not for readers",
            "- docs/decisions/one.md: cite, 1 file",
            f"- everything else: cite, {len(self.FILES) - 3} files"])
        body_of(self.apply("yes", payload=self.payload(verdicts)))
        self.assertEqual(self.stored(), ["2026-12-12-architecture/architecture.md"])
        stored = (self.root / "sot/originals/2026-12-12-architecture/architecture.md").read_bytes()
        self.assertEqual(stored, self.FILES["docs/architecture.md"])
        rows = {cells[0]: cells[1:] for cells in self.manifest("2026-12-12-architecture")[1:]}
        self.assertEqual(rows["docs/architecture.md"], [hashlib.sha256(stored).hexdigest(), "stored", "", "store",
                                                        "architecture and decisions"])
        self.assertEqual(rows["docs/drafts/"], ["-", "cited", f"commit {self.commit}", "cite",
                                                "drafts, not for readers"])

    def test_verdicts_are_checked(self):
        for verdicts, words in (
                ([{"path": "docs", "verdict": "store", "reason": "x"}], "end it with /"),
                ([{"path": "docs/", "verdict": "keep"}], "cite, store, convert or leave-out"),
                ([{"path": "docs/", "verdict": "store"}], "needs a one-line reason"),
                ([{"path": "docs/", "verdict": "store", "reason": "token=" + "Ab3Xy9Qz" * 3}], "carries"),
                ([{"path": "docs/", "verdict": "cite"}, {"path": "docs/", "verdict": "store", "reason": "x"}],
                 "two verdicts"),
                ([{"path": "docs/", "verdict": "cite", "why": "x"}], "no field why")):
            refused = self.apply(payload=self.payload(verdicts))
            self.assertEqual(refused.returncode, 2, verdicts)
            self.assertIn(words, refused.stderr)


class StoreChecks(Repo):
    FILES = {**Repo.FILES,
             "docs/old notes.md": b"# Old notes\n",
             "docs/large.md": b"# Large\n" + b"x" * STORE_MAX_BYTES,
             "docs/overview.docx": fx.docx(["The gateway runs managed."], heading="Overview"),
             "docs/sketch.png": fx.PNG}

    def test_a_store_the_check_refuses_is_cited_with_the_reason_and_the_yes_succeeds(self):
        verdicts = [{"path": "docs/", "verdict": "store", "reason": "documents"},
                    {"path": ".editorconfig", "verdict": "store", "reason": "editor settings"}]
        preview = body_of(self.apply(payload=self.payload(verdicts)))
        block = self.verdict_block(preview["text"])
        for line in ("- .editorconfig: store, cited instead: name cannot be copied",
                     "- docs/old notes.md: store, cited instead: name cannot be copied",
                     f"- docs/large.md: store, cited instead: over the {STORE_MAX_BYTES}-byte store limit",
                     "- docs/overview.docx: store, cited instead: a binary is never stored",
                     "- docs/sketch.png: store, cited instead: a binary is never stored"):
            self.assertIn(line, block)
        done = body_of(self.apply("yes", payload=self.payload(verdicts)))
        self.assertTrue(done["wrote"])
        self.assertEqual([rel.split("/", 1)[1] for rel in self.stored()],
                         ["architecture.md", "one.md", "scratch.md"])
        rows = {cells[0]: cells[1:] for cells in self.manifest("2026-12-12-architecture")[1:]}
        self.assertEqual(rows["docs/large.md"][1:4], [
            "cited", f"cited instead: over the {STORE_MAX_BYTES}-byte store limit; commit {self.commit}", "store"])

    def test_convert_works_for_a_word_file(self):
        verdicts = [{"path": "docs/overview.docx", "verdict": "convert", "reason": "the overview as text"}]
        preview = body_of(self.apply(payload=self.payload(verdicts)))
        self.assertIn("- docs/overview.docx: converted to overview.md; word-for-word check passed", preview["text"])
        body_of(self.apply("yes", payload=self.payload(verdicts)))
        self.assertEqual(self.stored(), ["2026-12-12-architecture/overview.md"])


class NoCommit(Repo):
    def test_a_file_from_outside_the_repo_keeps_the_old_defaults(self):
        outside = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(outside, ignore_errors=True))
        (outside / "handbook.md").write_text("# Handbook\nKeep it short.\n", encoding="utf-8")
        (outside / "board.png").write_bytes(fx.PNG)
        payload = self.payload(paths=[".", str(outside / "handbook.md"), str(outside / "board.png")])
        preview = body_of(self.apply(payload=payload))
        block = self.verdict_block(preview["text"])
        self.assertIn("- handbook.md: store (outside the repo, no commit to cite)", block)
        self.assertIn("- board.png: leave-out (outside the repo, no commit to cite)", block)
        self.assertIn("- board.png: [Image left out: board.png, not viewed]", preview["text"])
        body_of(self.apply("yes", payload=payload))
        # The code note owns ./, which holds every path no deeper source owns.
        self.assertEqual(self.stored(), ["2026-12-12-code-read/handbook.md"])


class Reruns(Repo):
    VERDICTS = [{"path": "docs/", "verdict": "store", "reason": "architecture and decisions"}]

    def test_a_rerun_on_the_same_commit_reuses_verdicts_and_writes_nothing(self):
        first = body_of(self.apply(payload=self.payload(self.VERDICTS)))
        body_of(self.apply("yes", payload=self.payload(self.VERDICTS)))
        log = (self.root / EVENT_LOGS[0]).read_text(encoding="utf-8")
        before = snapshot(self.root)
        again = body_of(self.apply(payload=self.payload(self.VERDICTS)))
        self.assertEqual(self.verdict_block(again["text"]), self.verdict_block(first["text"]))
        self.assertIn("Unchanged, skipped: 2 notes", again["text"])
        self.assertIn("Nothing new since the last run.", again["text"])
        self.assertEqual(again["plan"]["notes"], [])
        done = body_of(self.apply("yes", payload=self.payload(self.VERDICTS)))
        self.assertFalse(done["wrote"])
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual((self.root / EVENT_LOGS[0]).read_text(encoding="utf-8"), log)
        # With no verdicts at all, the earlier ones are kept: the stored documents stay stored.
        kept = body_of(self.apply(payload=self.payload()))
        self.assertIn("- kept from the last run: store, 3 files, architecture and decisions",
                      self.verdict_block(kept["text"]))

    def test_a_changed_file_starts_from_its_earlier_verdict(self):
        body_of(self.apply("yes", payload=self.payload(self.VERDICTS)))
        self.write({"docs/architecture.md": b"# Architecture\nThe app reads the contract twice.\n"})
        git(self.root, "commit", "-qam", "newer")
        payload = self.payload(notes=[{"slug": "architecture", "title": "Architecture", "kinds": ["document"],
                                       "sources": ["docs/architecture.md"], "passages": [
                                           {"kind": "document", "who": "architecture page",
                                            "quote": "The app reads the contract twice."}]}])
        preview = body_of(self.apply(payload=payload))
        decided = {item["source"]: item for item in preview["plan"]["notes"][0]["originals"]}
        self.assertEqual((decided["docs/architecture.md"]["verdict"], decided["docs/architecture.md"]["outcome"]),
                         ("store", "stored"))
        self.assertIn("- kept from the last run: store, 3 files, architecture and decisions", preview["text"])
        body_of(self.apply("yes", payload=payload))
        self.assertIn("2026-12-12-architecture-2/architecture.md", self.stored())

    def test_an_alpha17_manifest_with_four_columns_still_reads(self):
        folder = self.root / "sot" / "originals" / "2026-12-11-architecture"
        folder.mkdir(parents=True)
        sha = hashlib.sha256(self.FILES["docs/architecture.md"]).hexdigest()
        (folder / "MANIFEST.tsv").write_text("source\tsha256\toutcome\tnote\n"
                                             f"docs/architecture.md\t{sha}\tstored\t\n"
                                             f"src/\t-\tcited\tcommit {self.commit}\n", encoding="utf-8")
        preview = body_of(self.apply(payload=self.payload()))
        self.assertIn("Unchanged since the last run: ", preview["text"])
        self.assertIn("- kept from the last run: store, 1 file", preview["text"])
        self.assertNotIn("docs/architecture.md: stored", preview["text"])


if __name__ == "__main__":
    unittest.main()
