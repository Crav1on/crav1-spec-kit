"""Notes own no files (2.0.0-alpha.19): the starter's own record, sot/starter.json, and reruns by commit or by
content hash. Every repo is built in the test."""

from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import EVENT_LOGS
from test_add_show import body_of, run
from test_starter_repos import CODE, QUOTE, git, make_repo

from support import snapshot, temp_dir

FILES = {
    "README.md": "# Sample\nThe sample explains itself.\n",
    "src/Sample.App/Program.cs": CODE,
    "src/Sample.App/Sample.App.csproj": '<Project><PropertyGroup><Version>1.2.3.4</Version></PropertyGroup></Project>\n',
    "tests/Sample.Tests/expected.txt": "recorded output\n",
}


class Record(unittest.TestCase):
    def setUp(self):
        self.parent = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.parent, ignore_errors=True))
        self.root = self.parent / "sample"
        self.commit = make_repo(self.root, FILES)
        self.assertEqual(run(self.root, "init").returncode, 0)

    def apply(self, payload: dict, *words: str, root: Path | None = None):
        return run(root or self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def record(self, root: Path | None = None) -> dict:
        return json.loads(((root or self.root) / "sot" / "starter.json").read_text(encoding="utf-8"))

    def test_no_verdicts_cites_everything_and_needs_no_note(self):
        payload = {"paths": ["."], "date": "2026-12-12"}
        preview = body_of(self.apply(payload))
        self.assertIn(f"Cited in place: 4 files in sample at {self.commit[:12]}", preview["text"])
        done = body_of(self.apply(payload, "yes"))
        self.assertTrue(done["wrote"])
        self.assertIn(f"Cited in place: 4 files in sample at {self.commit[:12]}", done["text"])
        self.assertIn("Recorded: sot/repos.json, sot/starter.json", done["text"])
        self.assertEqual(self.record(), {"files": [], "stored": [], "v": 1, "verdicts": []})
        self.assertFalse((self.root / "sot" / "originals").exists())
        # The same run again writes nothing.
        before = snapshot(self.root)
        again = body_of(self.apply(payload, "yes"))
        self.assertFalse(again["wrote"])
        self.assertEqual(snapshot(self.root), before)

    def test_one_folder_verdict_and_a_note_citing_two_folders_need_no_sources(self):
        payload = {"paths": ["."], "date": "2026-12-12",
                   "verdicts": [{"path": "src/", "verdict": "cite", "reason": "product source"}],
                   "notes": [{"slug": "how-it-runs", "title": "How it runs", "kinds": ["fact"], "passages": [
                       {"path": "src/Sample.App/Program.cs", "lines": "L1", "quote": QUOTE},
                       {"path": "tests/Sample.Tests/expected.txt", "lines": "L1", "quote": "recorded output"}]}]}
        body_of(self.apply(payload, "yes"))
        events = [json.loads(line) for line in (self.root / EVENT_LOGS[0]).read_text().splitlines()]
        note = next(event["data"] for event in events if event["type"] == "note.added")
        self.assertEqual(note["located"], {"p-001": {"commit": self.commit, "repo": "sample"},
                                           "p-002": {"commit": self.commit, "repo": "sample"}})
        self.assertEqual(note["files"], [])
        self.assertEqual(sum(1 for event in events if event["type"] == "fact.cited"), 2)
        self.assertEqual(self.record()["verdicts"],
                         [{"path": "src/", "reason": "product source", "repo": "sample", "verdict": "cite"}])

    def test_root_files_only_for_dot_slash_and_tests_keeps_its_own_verdict(self):
        verdicts = [{"path": "./", "verdict": "store", "reason": "root documents"},
                    {"path": "tests/", "verdict": "cite", "reason": "recorded outputs"}]
        note = {"slug": "overview", "title": "Overview", "kinds": ["document"],
                "passages": [{"kind": "document", "who": "readme", "quote": "The sample explains itself."}]}
        payload = {"paths": ["."], "date": "2026-12-12", "verdicts": verdicts, "notes": [note]}
        preview = body_of(self.apply(payload))["text"]
        self.assertIn("- ./: store, 1 file, root documents", preview)  # README.md only, never every path
        self.assertIn("- tests/: cite, 1 file, recorded outputs", preview)
        body_of(self.apply(payload, "yes"))
        self.assertEqual(self.record()["stored"][0]["copy"], "sot/originals/2026-12-12-overview/README.md")
        # The rerun keeps each verdict where it was given: tests/ has its own was:, the root its own.
        scan = body_of(run(self.root, "starter", "scan", "."))
        groups = {group["path"]: group for group in scan["inventory"]}
        self.assertEqual(groups["tests/Sample.Tests/"]["was"], {"cite": 1})
        self.assertEqual(groups["./"]["was"], {"store": 1})
        self.assertNotIn("was", groups["src/Sample.App/"])
        self.assertIn("Since the last run: 0 new, 0 changed, 4 unchanged, 0 gone.", scan["text"])
        # A new root file re-plans that file and nothing else.
        (self.root / "CHANGES.md").write_text("# Changes\nFirst release.\n", encoding="utf-8")
        git(self.root, "add", "CHANGES.md")
        git(self.root, "commit", "-qm", "changes")
        rerun = body_of(self.apply({"paths": ["."], "date": "2026-12-12"}))
        self.assertEqual([row["source"] for row in rerun["plan"]["originals"]], ["CHANGES.md"])
        self.assertEqual(rerun["plan"]["originals"][0]["verdict"], "store")
        self.assertIn("- kept from the last run: store, 2 files, root documents", rerun["text"])

    def test_a_git_rerun_compares_the_recorded_commit(self):
        body_of(self.apply({"paths": ["."], "date": "2026-12-12"}, "yes"))
        (self.root / "src/Sample.App/Program.cs").write_text("public static class Program { static void Main() {} }\n",
                                                            encoding="utf-8")
        git(self.root, "commit", "-qam", "main")
        scan = body_of(run(self.root, "starter", "scan", "."))
        self.assertIn("Since the last run: 0 new, 1 changed, 3 unchanged, 0 gone.", scan["text"])
        changed = [row["path"] for row in scan["files"] if row.get("state") == "changed"]
        self.assertEqual(changed, ["src/Sample.App/Program.cs"])
        body_of(self.apply({"paths": ["."], "date": "2026-12-12"}, "yes"))
        new = git(self.root, "rev-parse", "HEAD").strip()
        repos = json.loads((self.root / "sot" / "repos.json").read_text(encoding="utf-8"))
        self.assertEqual(repos["repos"][0]["commit"], new)

    def test_a_folder_with_no_git_compares_content_hashes(self):
        kit = self.parent / "kit"
        make_repo(kit, {"README.md": "kit\n"})
        self.assertEqual(run(kit, "init").returncode, 0)
        plain = self.parent / "handbook"
        (plain / "ops").mkdir(parents=True)
        (plain / "ops" / "run.md").write_text("# Run\nStart the service.\n", encoding="utf-8")
        (plain / "ops" / "stop.md").write_text("# Stop\nStop the service.\n", encoding="utf-8")
        payload = {"paths": ["../handbook"], "date": "2026-12-12"}
        done = body_of(self.apply(payload, "yes", root=kit))
        self.assertIn("Cited in place: 2 files in handbook not pinned: no git commit", done["text"])
        self.assertEqual([row["path"] for row in self.record(kit)["files"]], ["ops/run.md", "ops/stop.md"])
        (plain / "ops" / "stop.md").write_text("# Stop\nStop the service gently.\n", encoding="utf-8")
        scan = body_of(run(kit, "starter", "scan", "../handbook"))
        self.assertIn("Since the last run: 0 new, 1 changed, 1 unchanged, 0 gone.", scan["text"])
        self.assertEqual([row["path"] for row in scan["files"] if row.get("state") == "changed"], ["ops/stop.md"])

    def test_an_alpha_18_manifest_is_read_on_a_rerun_and_never_rewritten(self):
        folder = self.root / "sot" / "originals" / "2026-12-01-overview"
        folder.mkdir(parents=True)
        (folder / "README.md").write_text(FILES["README.md"], encoding="utf-8")
        import hashlib  # noqa: PLC0415

        sha = hashlib.sha256(FILES["README.md"].encode()).hexdigest()
        manifest = (f"source\tsha256\toutcome\tnote\tverdict\treason\nREADME.md\t{sha}\tstored\t\tstore\troot docs\n"
                    f"./\t-\tcited\tcommit {self.commit[:12]}\tcite\t\n")
        (folder / "MANIFEST.tsv").write_text(manifest, encoding="utf-8")
        preview = body_of(self.apply({"paths": ["."], "date": "2026-12-12"}))
        self.assertIn("- kept from the last run: store, 1 file, root docs", preview["text"])
        # ./ is the root files only: src/ and tests/ are new to the alpha.18 record, not unchanged.
        self.assertIn("Unchanged since the last run: 1 file", preview["text"])
        body_of(self.apply({"paths": ["."], "date": "2026-12-12"}, "yes"))
        self.assertEqual((folder / "MANIFEST.tsv").read_text(encoding="utf-8"), manifest)
        self.assertEqual(self.record()["verdicts"],
                         [{"path": "README.md", "reason": "root docs", "repo": "sample", "verdict": "store"}])


if __name__ == "__main__":
    unittest.main()
