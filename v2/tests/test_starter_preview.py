"""The starter's preview and yes (2.0.0-alpha.18): the verdict table, the stored count, one check for both, the
true event count, the second-stage load, and a one-line span in starter check.

Every fixture is built here in a temporary git repo with a commit; no file is committed to the kit.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import EVENT_LOGS, NOTE_SLUG, STARTER_JSON
from crav1_2.starter_check import check
from crav1_2.starter_verdict import STORE_MAX_BYTES
from test_add_show import body_of, run

from support import SOT, temp_dir

VALUE = "Q7" * 10


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Repo(unittest.TestCase):
    FILES = {
        "src/Sample.App/Program.cs": b"class Program {}\n",
        "src/Sample.App/Sample.App.csproj": b"<Project/>\n",
        "tests/Sample.Tests/Recorded/output-01.txt": b"recorded output\n",
        "docs/arch.md": b"# Architecture\nThe app reads the contract.\n",
        "docs/decisions.md": b"# Decisions\nWe chose the contract first.\n",
        "sample.sln": b"\xef\xbb\xbfMicrosoft Visual Studio Solution File\r\n",
        "README.md": b"# Sample\n",
    }

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        for rel, data in self.FILES.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_bytes(data)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "fixture")
        self.assertEqual(run(self.root, "init").returncode, 0)
        self.commit = git(self.root, "rev-parse", "--short=12", "HEAD").strip()

    def payload(self, verdicts: list[dict], **over) -> dict:
        data = {"paths": ["."], "date": "2026-12-12", "verdicts": verdicts, "notes": [
            {"slug": "architecture", "title": "Architecture", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "architecture page", "quote": "The app reads the contract."}]}]}
        data.update(over)
        return data

    def apply(self, *words: str, payload: dict):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def originals(self) -> list[Path]:
        """Every stored copy: a file flat in a note folder, beside note.md."""
        return sorted(path for path in (self.root / SOT).glob("*/*")
                      if path.is_file() and NOTE_SLUG.fullmatch(path.parent.name) and path.name != "note.md")

    def outcomes(self) -> dict:
        """What the yes wrote per planned file: stored when the starter's record holds a copy, else cited."""
        record = json.loads((self.root / STARTER_JSON).read_text(encoding="utf-8"))
        return {row["path"]: "stored" for row in record["stored"]}

    def log_lines(self) -> int:
        path = self.root / EVENT_LOGS[0]
        return len([line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()])


class Table(Repo):
    VERDICTS = [{"path": "docs/", "verdict": "store", "reason": "architecture and decisions"},
                {"path": "src/", "verdict": "cite", "reason": "product source"}]

    def test_the_preview_shows_the_verdict_lines_and_the_stored_count_the_yes_writes(self):
        preview = body_of(self.apply(payload=self.payload(self.VERDICTS)))
        text = preview["text"]
        block = text.split("Verdicts:\n", 1)[1].split("\n\n", 1)[0]
        size = len(self.FILES["docs/arch.md"]) + len(self.FILES["docs/decisions.md"])
        self.assertEqual(block.splitlines(), [
            "- docs/: store, 2 files, architecture and decisions",
            "- src/: cite, 2 files, product source",
            "- everything else: cite, 3 files",
            f"Stored: 2 files, {size} B"])
        self.assertEqual(preview["plan"]["stored"], {"files": 2, "bytes": size})
        body_of(self.apply("yes", payload=self.payload(self.VERDICTS)))
        written = self.originals()
        self.assertEqual(len(written), 2)
        self.assertEqual(sum(path.stat().st_size for path in written), size)

    def test_a_changed_verdict_shows_what_it_was(self):
        body_of(self.apply("yes", payload=self.payload(self.VERDICTS)))
        cited = [{"path": "docs/", "verdict": "cite", "reason": "read in place after all"}]
        text = body_of(self.apply(payload=self.payload(cited)))["text"]
        self.assertIn("- docs/: cite, 2 files, read in place after all (was: store)", text)


class SameChecks(Repo):
    FILES = {**Repo.FILES,
             "docs/old notes.md": b"# Old notes\n",
             "docs/large.md": b"# Large\n" + b"x" * STORE_MAX_BYTES,
             "docs/ops.md": f"# Ops\napi_key={VALUE}\n".encode()}

    def test_the_preview_and_the_yes_refuse_and_take_the_same_things(self):
        payload = self.payload([{"path": "docs/", "verdict": "store", "reason": "documents"}])
        preview = body_of(self.apply(payload=payload))
        planned = {row["source"]: row["outcome"] for row in preview["plan"]["originals"]}
        self.assertEqual({key: planned[key] for key in ("docs/old notes.md", "docs/large.md", "docs/ops.md")},
                         {"docs/old notes.md": "cited", "docs/large.md": "cited", "docs/ops.md": "cited"})
        self.assertEqual(preview["plan"]["blockers"], [])
        done = body_of(self.apply("yes", payload=payload))
        self.assertTrue(done["wrote"])
        written = self.outcomes()
        for source, outcome in planned.items():
            self.assertEqual(written.get(source, "cited"), outcome, source)


class Events(Repo):
    def test_events_is_the_number_of_lines_appended_to_the_log(self):
        before = self.log_lines()
        payload = self.payload([{"path": "docs/", "verdict": "store", "reason": "documents"}],
                               questions=[{"text": "Is the contract versioned?", "where": "docs/arch.md"}])
        done = body_of(self.apply("yes", payload=payload))
        self.assertEqual(done["events"], self.log_lines() - before)
        self.assertGreater(done["events"], 2)  # a note, a fact, a question and the starting position
        self.assertIn(f"Events appended to the log: {done['events']}", done["text"])


class Load(Repo):
    def test_the_preview_loads_candidates_and_addresses_only_when_they_have_items(self):
        stored = [{"path": "docs/", "verdict": "store", "reason": "documents"}]
        self.assertEqual(body_of(self.apply(payload=self.payload(stored)))["load"], [])
        (self.root / "docs" / "ops.md").write_text(f"# Ops\napi_key={VALUE}\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "ops")
        self.assertEqual(body_of(self.apply(payload=self.payload(stored)))["load"], ["candidates.md"])
        (self.root / "docs" / "net.md").write_text("# Net\nThe edge host is 8.8.4.4 today.\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "net")
        self.assertEqual(body_of(self.apply(payload=self.payload(stored)))["load"], ["candidates.md", "addresses.md"])
        cited = self.payload([])
        self.assertEqual(body_of(self.apply(payload=cited))["load"], [])


class OneLineSpan(Repo):
    def test_starter_check_takes_one_line_as_a_span_of_one(self):
        result = check(self.root, {
            "quotes": [{"path": "docs/arch.md", "lines": "L2","quote": "The app reads the contract."}],
            "code": [{"path": "src/Sample.App/Program.cs", "lines": "L1", "commit": self.commit}]})
        self.assertTrue(result["ok"], result["problems"])
        result = check(self.root, {
            "quotes": [{"path": "docs/arch.md", "lines": "L9999", "quote": "The app reads the contract."}],
            "code": [{"path": "src/Sample.App/Program.cs", "lines": "L9999", "commit": self.commit}]})
        self.assertEqual([problem["what"] for problem in result["problems"]],
                         ["quote 1: L9999-L9999 is past the end of the file, which has 2 lines",
                          "the line span is outside the file"])

    def test_a_code_passage_on_one_line_is_written_as_a_span(self):
        payload = self.payload([], notes=[{"slug": "code-read", "title": "Code", "kinds": ["fact"],
                                           "passages": [
            {"path": "src/Sample.App/Program.cs", "lines": "L1", "quote": "class Program {}"}]}])
        body_of(self.apply("yes", payload=payload))
        events = [json.loads(line) for line in (self.root / EVENT_LOGS[0]).read_text(encoding="utf-8").splitlines()]
        added = next(event["data"] for event in events if event["type"] == "note.added")
        self.assertEqual(added["passage_list"][0]["lines"], "L1-L1")


if __name__ == "__main__":
    unittest.main()
