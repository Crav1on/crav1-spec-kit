"""The client repo record, sot/repos.json (2.0.0-alpha.19), and the two setups: the kit inside the source repo,
and the kit in its own repo reading a sibling checkout. Every repo is built in the test."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import EVENT_LOGS, PROJECT_DIR
from crav1_2.repos import clean_url, plan_entries, slug, validate
from test_add_show import body_of, run

from support import snapshot, temp_dir

CODE = 'public static class Program { }\n'
QUOTE = "public static class Program { }"


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


def make_repo(root: Path, files: dict[str, str | bytes], *, remote: str | None = None) -> str:
    """A git repo with one commit holding ``files``. Returns the full commit."""
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q")
    git(root, "config", "user.name", "tester")
    git(root, "config", "user.email", "tester@example.test")
    for rel, data in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    if remote:
        git(root, "remote", "add", "origin", remote)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "fixture")
    return git(root, "rev-parse", "HEAD").strip()


def code_note(path: str = "src/Sample.App/Program.cs", repo: str | None = None) -> dict:
    passage = {"path": path, "lines": "L1", "quote": QUOTE}
    if repo:
        passage["repo"] = repo
    return {"slug": "code-read", "title": "What the code shows", "kinds": ["fact"], "passages": [passage]}


class Setups(unittest.TestCase):
    def setUp(self):
        self.parent = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.parent, ignore_errors=True))

    def apply(self, root: Path, payload: dict, *words: str):
        return run(root, "starter", "apply", *words, stdin=json.dumps(payload))

    def record(self, root: Path) -> dict:
        return json.loads((root / "sot" / "repos.json").read_text(encoding="utf-8"))

    def test_setup_one_the_kit_inside_the_source_repo(self):
        root = self.parent / "sample"
        commit = make_repo(root, {"src/Sample.App/Program.cs": CODE, "sample.sln": "﻿solution\n"})
        self.assertEqual(run(root, "init").returncode, 0)
        scan = body_of(run(root, "starter", "scan", "."))
        self.assertEqual(scan["repos"][0]["entry"], {"repo": "sample", "location": ".", "commit": commit})
        self.assertIn("- sample: ., commit " + commit[:12] + " (new)", scan["text"])
        preview = body_of(self.apply(root, {"paths": ["."], "date": "2026-12-12", "notes": [code_note()]}))
        self.assertIn("Repos (sot/repos.json):", preview["text"])
        self.assertFalse((root / "sot" / "repos.json").exists())
        body_of(self.apply(root, {"paths": ["."], "date": "2026-12-12", "notes": [code_note()]}, "yes"))
        self.assertEqual(self.record(root), {"v": 1, "repos": [{"commit": commit, "location": ".", "repo": "sample"}]})
        text = (root / "sot" / "repos.json").read_text(encoding="utf-8")
        self.assertEqual(text, '{\n  "repos": [\n    {"commit": "' + commit + '", "location": ".", "repo": "sample"}\n'
                               '  ],\n  "v": 1\n}\n')
        rerun = body_of(run(root, "starter", "scan", "."))["text"]
        self.assertIn(f"Skipped: {PROJECT_DIR}/ (kit record), sot/ (kit record)\n", rerun)  # its cache is no skip row
        listed = run(root, "repos", "list", "plain")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn(f"sample  .  -  {commit}", listed.stdout)
        events = [json.loads(line) for line in (root / EVENT_LOGS[0]).read_text().splitlines()]
        note = next(event for event in events if event["type"] == "note.added")
        self.assertEqual(note["data"]["located"], {"p-001": {"commit": commit, "repo": "sample"}})
        self.assertNotIn("repo", note["data"]["passage_list"][0])  # a note field, so an alpha.18 reader skips it

    def test_setup_two_the_kit_in_its_own_repo_reads_a_sibling_checkout(self):
        sample = self.parent / "sample"
        commit = make_repo(sample, {"src/Sample.App/Program.cs": CODE, "docs/architecture.md": "# Architecture\n"})
        kit = self.parent / "kit"
        make_repo(kit, {"README.md": "kit\n"})
        self.assertEqual(run(kit, "init").returncode, 0)
        before = snapshot(sample)
        payload = {"paths": ["../sample"], "date": "2026-12-12", "notes": [code_note()]}
        preview = body_of(self.apply(kit, payload))
        self.assertIn("- sample: ../sample, commit " + commit[:12] + " (new)", preview["text"])
        self.assertIn("everything else: cite, 2 files", preview["text"])
        body_of(self.apply(kit, payload, "yes"))
        self.assertEqual(self.record(kit)["repos"], [{"commit": commit, "location": "../sample", "repo": "sample"}])
        # Nothing is written into the source repo; its tree and its git status stay as they were.
        self.assertEqual(snapshot(sample), before)
        self.assertEqual(git(sample, "status", "--porcelain"), "")
        state = json.loads(run(kit, "show-sot", "facts").stdout)["text"]
        self.assertIn(QUOTE, state)
        self.assertNotIn("Broken pointers", state)  # read from the sibling checkout, not the kit repo
        self.assertIn("(../../sample/src/Sample.App/Program.cs#L1)", state)

    def test_a_remote_with_credentials_is_stored_without_them(self):
        root = self.parent / "svc"
        make_repo(root, {"a.txt": "a\n"}, remote="https://person:tok" + "en123@git.example.com/org/sample.git")
        self.assertEqual(run(root, "init").returncode, 0)
        scan = body_of(run(root, "starter", "scan", "."))
        entry = scan["repos"][0]["entry"]
        self.assertEqual(entry["url"], "https://git.example.com/org/sample.git")
        self.assertEqual(entry["repo"], "sample")  # the remote's last segment names it
        self.assertNotIn("token123", json.dumps(scan))

    def test_a_folder_with_no_git_has_no_commit(self):
        kit = self.parent / "kit"
        make_repo(kit, {"README.md": "kit\n"})
        plain = self.parent / "plain-docs"
        plain.mkdir()
        (plain / "guide.md").write_text("# Guide\nRun it.\n", encoding="utf-8")
        self.assertEqual(run(kit, "init").returncode, 0)
        scan = body_of(run(kit, "starter", "scan", "../plain-docs"))
        self.assertEqual(scan["repos"][0]["entry"], {"repo": "plain-docs", "location": "../plain-docs"})
        self.assertIn("no git commit, not pinned", scan["text"])

    def test_two_repos_in_one_run_and_a_name_clash(self):
        one = self.parent / "a" / "sample"
        two = self.parent / "b" / "sample"
        make_repo(one, {"src/Sample.App/Program.cs": CODE})
        make_repo(two, {"README.md": "# Sample\n"})
        kit = self.parent / "kit"
        make_repo(kit, {"README.md": "kit\n"})
        self.assertEqual(run(kit, "init").returncode, 0)
        scan = body_of(run(kit, "starter", "scan", "../a/sample", "../b/sample"))
        names = [item["entry"]["repo"] for item in scan["repos"]]
        self.assertEqual(names, ["sample", "sample-2"])
        self.assertIn("the name sample is taken, so this one is sample-2", scan["text"])
        paths = {row["path"] for row in scan["files"]} | {group["path"] for group in scan["inventory"]}
        self.assertIn("sample-2:./", paths)
        payload = {"paths": ["../a/sample", "../b/sample"], "date": "2026-12-12",
                   "notes": [code_note(repo="sample")],
                   "verdicts": [{"repo": "sample-2", "path": "README.md", "verdict": "store", "reason": "overview"}]}
        preview = self.apply(kit, payload)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        body_of(self.apply(kit, payload, "yes"))
        self.assertEqual([item["location"] for item in self.record(kit)["repos"]], ["../a/sample", "../b/sample"])
        unnamed = self.apply(kit, {**payload, "notes": [code_note()]})
        self.assertNotEqual(unnamed.returncode, 0)
        self.assertIn("name its repo (sample, sample-2)", unnamed.stderr)

    def test_check_names_a_broken_file_and_the_preview_and_yes_refuse_alike(self):
        root = self.parent / "sample"
        make_repo(root, {"src/Sample.App/Program.cs": CODE})
        self.assertEqual(run(root, "init").returncode, 0)
        payload = {"paths": ["."], "date": "2026-12-12", "notes": [code_note()]}
        body_of(self.apply(root, payload, "yes"))
        self.assertIn("is ok", run(root, "repos", "check", "plain").stdout)
        broken = '{"v": 1, "repos": [{"repo": "Sample App", "location": "."}]}\n'
        (root / "sot" / "repos.json").write_text(broken, encoding="utf-8")
        checked = run(root, "repos", "check", "plain")
        self.assertIn("entry 1 (Sample App) needs a repo name that is a lowercase slug.", checked.stdout)
        before = snapshot(root)
        preview, yes = self.apply(root, payload), self.apply(root, payload, "yes")
        self.assertNotEqual(preview.returncode, 0)
        self.assertEqual(preview.stderr, yes.stderr)
        self.assertIn("needs a repo name that is a lowercase slug", yes.stderr)
        self.assertEqual(snapshot(root), before)

    def test_remove_is_refused_while_a_passage_cites_the_entry(self):
        root = self.parent / "sample"
        make_repo(root, {"src/Sample.App/Program.cs": CODE})
        self.assertEqual(run(root, "init").returncode, 0)
        body_of(self.apply(root, {"paths": ["."], "date": "2026-12-12", "notes": [code_note()]}, "yes"))
        refused = run(root, "repos", "remove", "sample")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("1 note passage cite sample (2026-12-12-code-read#p-001)", refused.stderr)
        self.assertNotEqual(run(root, "repos", "remove", "other").returncode, 0)

    def test_an_alpha_18_project_without_the_record_gets_it_on_the_next_yes(self):
        root = self.parent / "sample"
        commit = make_repo(root, {"src/Sample.App/Program.cs": CODE})
        self.assertEqual(run(root, "init").returncode, 0)
        manifest = root / "sot" / "originals" / "2026-12-01-code-read" / "MANIFEST.tsv"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("source\tsha256\toutcome\tnote\tverdict\treason\nsrc/\t-\tcited\tcommit "
                            f"{commit[:12]}\tcite\t\n", encoding="utf-8")
        old = manifest.read_bytes()
        self.assertEqual(run(root, "repos", "list", "plain").stdout.strip(), "No repos recorded yet.")
        body_of(self.apply(root, {"paths": ["."], "date": "2026-12-12", "notes": [code_note()]}, "yes"))
        self.assertEqual(self.record(root)["repos"][0]["commit"], commit)
        self.assertEqual(manifest.read_bytes(), old)  # an alpha.18 manifest is never rewritten


class Units(unittest.TestCase):
    def test_names_urls_and_validation(self):
        self.assertEqual(slug("Sample.App.git"), "sample-app")
        self.assertEqual(clean_url("https://user:secret@git.example.com/org/sample"), "https://git.example.com/org/sample")
        self.assertEqual(clean_url("git@git.example.com:org/sample.git"), "git@git.example.com:org/sample.git")
        self.assertIsNone(validate({"v": 1, "repos": [{"repo": "a", "location": "."}]}))
        self.assertIn("40 hex", validate({"v": 1, "repos": [{"repo": "a", "location": ".", "commit": "abc"}]}))
        self.assertIn("unknown key branch",
                      validate({"v": 1, "repos": [{"repo": "a", "location": ".", "branch": "main"}]}))
        self.assertIn("credentials", validate({"v": 1, "repos": [{"repo": "a", "location": ".",
                                                                    "url": "https://u:p@example.com/x"}]}))
        self.assertIn("sorted", validate({"v": 1, "repos": [{"repo": "b", "location": "."},
                                                             {"repo": "a", "location": "../a"}]}))
        current = [{"repo": "sample", "location": ".", "commit": "a" * 40}]
        found = [{"entry": {"location": ".", "commit": "b" * 40}, "base": "sample", "shareable": True},
                 {"entry": {"location": "/elsewhere/sample"}, "base": "sample", "shareable": False}]
        planned = plan_entries(current, found)
        self.assertEqual([item["state"] for item in planned], ["updated", "new"])
        self.assertEqual(planned[1]["entry"]["repo"], "sample-2")


if __name__ == "__main__":
    unittest.main()
