"""Clickable citations in show-sot (2.0.0-alpha.19): permalinks by host, local links relative to the rendered
file, links to stored copies, and plain text when no link can be formed. The render reads no file."""

from __future__ import annotations

import builtins
import json
import shutil
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.citations import cite, permalink, web_url
from crav1_2.paths import REPOS_JSON, note_rel
from crav1_2.views import render_facts
from test_add_show import body_of, run
from test_starter_repos import CODE, QUOTE, make_repo

from support import SOT, temp_dir

C = "0123456789abcdef0123456789abcdef01234567"
PASSAGE = {"id": "p-001", "quote": QUOTE, "path": "src/Sample.App/Program.cs", "lines": "L10-L14",
           "repo": "sample", "commit": C}


def entry(**over) -> list[dict]:
    return [{"repo": "sample", "location": "../sample", **over}]


class Links(unittest.TestCase):
    def test_permalinks_by_host_from_https_and_ssh_remotes(self):
        path = "src/Sample.App/Program.cs"
        for url in ("https://github.com/org/sample.git", "git@github.com:org/sample.git"):
            self.assertEqual(permalink(url, C, path, "L10-L14"), f"https://github.com/org/sample/blob/{C}/{path}#L10-L14")
        for url in ("https://gitlab.com/org/sample", "ssh://git@gitlab.com/org/sample.git"):
            self.assertEqual(permalink(url, C, path, "L10-L14"), f"https://gitlab.com/org/sample/-/blob/{C}/{path}#L10-14")
        azure = f"https://dev.azure.com/org/project/_git/sample?path=/{path}&version=GC{C}&line=10&lineEnd=15"
        for url in ("https://dev.azure.com/org/project/_git/sample", "git@ssh.dev.azure.com:v3/org/project/sample"):
            self.assertTrue(permalink(url, C, path, "L10-L14").startswith(azure), url)
        self.assertEqual(web_url("https://person@git.example.com/org/sample.git"), "https://git.example.com/org/sample")
        self.assertIsNone(permalink("https://git.example.com/org/sample", C, path, "L10-L14"))

    def test_a_citation_per_kind_of_record(self):
        github = entry(url="https://github.com/org/sample", commit=C)
        self.assertEqual(cite(PASSAGE, github, SOT),
                         f"[src/Sample.App/Program.cs:L10-L14](https://github.com/org/sample/blob/{C}/"
                         "src/Sample.App/Program.cs#L10-L14)")
        # A local repo, relative to the SoT's facts.md (two folders below the project root since 2.0.0-alpha.25):
        # the kit beside it, and the kit inside it.
        self.assertEqual(SOT.count("/"), 1)
        self.assertEqual(cite(PASSAGE, entry(), SOT),
                         "[src/Sample.App/Program.cs:L10-L14](../../../sample/src/Sample.App/Program.cs#L10)")
        self.assertEqual(cite(PASSAGE, [{"repo": "sample", "location": "."}], SOT),
                         "[src/Sample.App/Program.cs:L10-L14](../../src/Sample.App/Program.cs#L10)")
        self.assertEqual(cite(PASSAGE, [{"repo": "sample", "location": "."}], f"{SOT}/2026-12-12-code-read"),
                         "[src/Sample.App/Program.cs:L10-L14](../../../src/Sample.App/Program.cs#L10)")
        # A repo with no git: no commit on the passage, a local link.
        no_git = {key: value for key, value in PASSAGE.items() if key != "commit"}
        self.assertEqual(cite(no_git, entry(url="https://github.com/org/sample"), SOT),
                         "[src/Sample.App/Program.cs:L10-L14](../../../sample/src/Sample.App/Program.cs#L10)")
        self.assertEqual(cite(PASSAGE, entry(url="https://git.example.com/org/sample"), SOT),
                         "src/Sample.App/Program.cs:L10-L14")
        # A stored copy sits flat in its note folder (2.0.0-alpha.25).
        stored = {"id": "p-002", "quote": "x", "kind": "document", "who": "readme",
                  "copy": note_rel("2026-12-12-overview", "README.md"), "copy_lines": "L2-L2"}
        self.assertEqual(cite(stored, None, SOT), "[README.md:L2-L2](2026-12-12-overview/README.md#L2)")
        self.assertEqual(cite(stored, None, f"{SOT}/2026-12-12-overview"), "[README.md:L2-L2](README.md#L2)")
        # No record, an invalid one, or a passage from before 2.0.0-alpha.19.
        self.assertEqual(cite(PASSAGE, None, SOT), "sample:src/Sample.App/Program.cs:L10-L14")
        self.assertEqual(cite(PASSAGE, [{"repo": "other", "location": "."}], SOT),
                         "sample:src/Sample.App/Program.cs:L10-L14")
        self.assertIsNone(cite({"id": "p-001", "quote": "x", "path": "src/a.py", "lines": "L1-L1"}, entry(), SOT))

    def test_the_render_reads_no_file(self):
        state = {"facts": {"F-0001": {"fact": "F-0001", "note": "2026-12-12-code-read", "passage": "p-001",
                                      "quote": QUOTE, "weak": None}},
                 "notes": {"2026-12-12-code-read": {"note": "2026-12-12-code-read", "passage_list": [PASSAGE]}}}
        with mock.patch.object(builtins, "open", side_effect=AssertionError("a file read")), \
                mock.patch.object(Path, "read_bytes", side_effect=AssertionError("a file read")):
            text = render_facts(state, None, entry(url="https://github.com/org/sample", commit=C))
        self.assertIn(f" · cited: [src/Sample.App/Program.cs:L10-L14](https://github.com/org/sample/blob/{C}/", text)


class ShowSot(unittest.TestCase):
    def setUp(self):
        self.parent = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.parent, ignore_errors=True))
        self.sample = self.parent / "sample"
        self.commit = make_repo(self.sample, {"src/Sample.App/Program.cs": CODE, "README.md": "# Sample\nIt runs.\n"},
                                remote="https://github.com/org/sample.git")
        self.kit = self.parent / "kit"
        make_repo(self.kit, {"README.md": "kit\n"})
        self.assertEqual(run(self.kit, "init").returncode, 0)
        payload = {"paths": ["../sample"], "date": "2026-12-12",
                   "verdicts": [{"path": "README.md", "verdict": "store", "reason": "explains the sample"}],
                   "notes": [{"slug": "overview", "title": "Overview", "kinds": ["document"],
                              "passages": [{"kind": "document", "who": "readme", "quote": "It runs."},
                                           {"path": "src/Sample.App/Program.cs", "lines": "L1", "quote": QUOTE}]}]}
        body_of(run(self.kit, "starter", "apply", "yes", stdin=json.dumps(payload)))

    def facts(self) -> str:
        return body_of(run(self.kit, "show-sot", "facts"))["text"]

    def test_facts_link_to_the_permalink_and_the_stored_copy(self):
        text = self.facts()
        self.assertIn(f"cited: [src/Sample.App/Program.cs:L1-L1](https://github.com/org/sample/blob/{self.commit}/"
                      "src/Sample.App/Program.cs#L1)", text)
        self.assertIn("cited: [README.md:L2-L2](2026-12-12-overview/README.md#L2)", text)
        note = (self.kit / note_rel("2026-12-12-overview")).read_text(encoding="utf-8")
        self.assertIn(f"(https://github.com/org/sample/blob/{self.commit}/src/Sample.App/Program.cs#L1)", note)

    def test_a_missing_or_broken_record_renders_plain_text_without_an_error(self):
        (self.kit / REPOS_JSON).write_text("{not json", encoding="utf-8")
        self.assertIn("cited: sample:src/Sample.App/Program.cs:L1-L1", self.facts())
        (self.kit / REPOS_JSON).unlink()
        self.assertIn("cited: sample:src/Sample.App/Program.cs:L1-L1", self.facts())


if __name__ == "__main__":
    unittest.main()
