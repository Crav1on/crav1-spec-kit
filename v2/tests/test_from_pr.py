"""add-to-sot from-pr (2.0.0-alpha.29): a pull request read-only through host_read, captured under the existing
kinds. Host calls replay from host_fixtures/; no test starts gh or az. Synthetic data only."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2 import host_read, schema, words
from crav1_2.errors import EngineError
from crav1_2.paths import PROJECT_DIR, note_rel
from crav1_2.pr_capture import from_pr
from host_replay import replay_many
from support import V2, temp_dir

GITHUB = "https://github.com/sample-org/sample-repo/pull/12"


class FromPr(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "Alex Example"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "alex@example.com"], cwd=self.root, check=True)
        from crav1_2.repo import init_repo

        init_repo(self.root)

    def events(self):
        text = (self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def test_from_pr_uses_existing_kinds(self):
        with replay_many([("github-pr-capture", "open")]) as fake:
            result = from_pr(self.root, ["from-pr", GITHUB], {})
        # Read-only: one allow-listed graphql read, an argument list, no mutation, never a shell.
        self.assertEqual(len(fake.hosts), 1)
        self.assertEqual(fake.hosts[0][:3], ["gh", "api", "graphql"])
        self.assertFalse(any("mutation" in part for part in fake.hosts[0]))
        for cmd, kwargs in fake.calls:
            self.assertFalse(kwargs.get("shell"))
        self.assertTrue(result["wrote"])
        self.assertEqual(result["pr"], {"host": "github", "number": 12, "url": GITHUB})
        note = next(event for event in self.events() if event["type"] == "note.added")["data"]
        self.assertEqual(note["kinds"], ["document", "chat"])
        self.assertEqual(note["date"], "2026-11-20")
        kinds = {passage["quote"]: passage["kind"] for passage in note["passage_list"]}
        self.assertEqual(kinds["Adds the retry setting for the feed import."], "document")
        self.assertEqual(kinds["The retry count comes from settings, as agreed in the planning chat."], "document")
        self.assertEqual(kinds["Can you confirm the retry window is 15 minutes?"], "chat")
        self.assertEqual(kinds["The default stays at 3 retries."], "chat")
        chat = next(passage for passage in note["passage_list"] if passage["quote"].startswith("Agreed"))
        self.assertEqual((chat["who"], chat["when"]), ("person-a", "2026-11-20 10:07Z"))
        self.assertEqual(note["files"], ["pr-12.md"])
        copy = (self.root / note_rel(result["note_id"], "pr-12.md")).read_text(encoding="utf-8")
        self.assertIn("## Description", copy)
        self.assertIn("person-b, 2026-11-20 10:05Z: The default stays at 3 retries.", copy)
        # The pull request record and thread status stay events: no pr.* event and no status in the note.
        self.assertFalse(any(event["type"].startswith("pr.") for event in self.events()))
        self.assertNotIn("isResolved", copy)

    def test_azure_pr_reads_with_get_only(self):
        url = "https://dev.azure.com/sample-org/sample-project/_git/sample-repo/pullrequest/7"
        with replay_many([("azure-pr-capture", "pr"), ("azure-pr-capture", "threads")]) as fake:
            result = from_pr(self.root, ["from-pr", url, "dry-run"], {})
        self.assertFalse(result["wrote"])
        self.assertEqual([named[:3] for named in fake.hosts], [["az", "devops", "invoke"]] * 2)
        for named in fake.hosts:
            self.assertEqual(named[named.index("--http-method") + 1], "GET")
        self.assertEqual([named[named.index("--resource") + 1] for named in fake.hosts],
                         ["pullRequests", "pullRequestThreads"])
        note = result["events"][0]["data"]
        self.assertEqual(note["kinds"], ["document", "chat"])
        quotes = [passage["quote"] for passage in note["passage_list"]]
        self.assertIn("Does the window hold on Sundays?", quotes)
        self.assertNotIn("Policy status changed.", quotes)  # a system comment is not a passage
        self.assertFalse((self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8").strip())

    def test_unreadable_pr_writes_nothing(self):
        before = support.snapshot(self.root)
        with replay_many([("github-pr-capture", "not-found")]):
            with self.assertRaises(EngineError) as caught:
                from_pr(self.root, ["from-pr", "https://github.com/sample-org/sample-repo/pull/99"], {})
        self.assertIn("could not be read", caught.exception.message)
        self.assertEqual(support.snapshot(self.root), before)

    def test_from_file_recording(self):
        data = json.loads((Path(__file__).parent / "host_fixtures" / "github-pr-capture.json").read_text("utf-8"))
        recorded = self.root / "recorded.json"
        recorded.write_text(json.dumps({"host": "github", "remote": data["remote"],
                                        "pr": data["cases"]["open"]["stdout"]}), encoding="utf-8")
        result = from_pr(self.root, ["from-pr", "12", "dry-run", "from-file", "recorded.json"], {})
        self.assertEqual(result["pr"]["number"], 12)
        self.assertEqual(result["threads"], 2)

    def test_no_code_change_or_pr_kind(self):
        self.assertEqual(schema.KINDS, ("mail", "chat", "meeting", "session", "document", "fact"))
        self.assertNotIn("code-change", schema.KINDS)
        self.assertNotIn("pr", schema.KINDS)
        self.assertNotIn("from-pr", words.KIND_WORDS)
        self.assertIn(("gh", "api", "graphql"), host_read.READ_ONLY)
        self.assertEqual(words.word("add-to-sot", "from-pr").built, "2.0.0-alpha.29")
        skill = (V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`from-pr`", skill)


if __name__ == "__main__":
    unittest.main()
