"""1.229.0: scripts/changelog.py adds, edits, updates, reads and checks changelog headings.

Synthetic only: a temporary git repo with made-up changelog sections.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/changelog.py"

ONE_X = (
    "# Changelog\n"
    "\n"
    "Notable changes. Version matches the plugin file.\n"
    "\n"
    "## 1.3.0 (2026-01-03)\n"
    "\n"
    "Third release.\n"
    "\n"
    "- **One.** First point.\n"
    "\n"
    "## 1.2.0 (2026-01-02)\n"
    "\n"
    "Second release.\n"
    "\n"
    "## 1.1.0 (2026-01-01)\n"
    "\n"
    "First release.\n"
)

TWO = (
    "# Changelog\n"
    "\n"
    "## 2.0.0-alpha.5 (unreleased)\n"
    "\n"
    "Fifth alpha.\n"
    "\n"
    "## 2.0.0-alpha.4 (2026-01-04)\n"
    "\n"
    "Fourth alpha.\n"
    "\n"
    "## 2.0.0-alpha.3 (unreleased)\n"
    "\n"
    "Third alpha.\n"
)


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          encoding="utf-8")
    return done.stdout.strip()


class ChangelogRepo(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="changelog-test-"))
        self.repo = self.tmp / "kit"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True, capture_output=True)
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "commit.gpgsign", "false")
        git(self.repo, "config", "tag.gpgsign", "false")
        self.write("CHANGELOG.md", ONE_X)
        self.write("v2/CHANGELOG.md", TWO)
        self.plugin("1x", "1.3.0")
        self.plugin("2.0", "2.0.0-alpha.5")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "start")
        for tag in ("v1.1.0", "v1.2.0", "v1.3.0", "v2.0.0-alpha.4"):
            git(self.repo, "tag", tag)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    # helpers

    def write(self, rel: str, text: str | bytes) -> Path:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        return path

    def plugin(self, line: str, version: str) -> None:
        rel = "plugins/crav1/.cursor-plugin/plugin.json" if line == "1x" else "v2/cursor-plugin/plugin.json"
        self.write(rel, json.dumps({"name": "x", "version": version}, indent=2) + "\n")

    def notes(self, text: str, name: str = "notes.md") -> str:
        path = self.tmp / name
        path.write_bytes(text.encode("utf-8"))
        return str(path)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *args, "--root", str(self.repo)],
                              capture_output=True, text=True, encoding="utf-8")

    def raw(self, rel: str = "CHANGELOG.md") -> bytes:
        return (self.repo / rel).read_bytes()


class ReadTest(ChangelogRepo):
    def test_lists_headings_newest_first_with_tags(self):
        done = self.run_cli("read", "--line", "2.0")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        rows = [line.split() for line in done.stdout.splitlines()[1:]]
        self.assertEqual(rows, [
            ["2.0.0-alpha.5", "unreleased", "tag:", "no"],
            ["2.0.0-alpha.4", "2026-01-04", "tag:", "yes"],
            ["2.0.0-alpha.3", "unreleased", "tag:", "no"],
        ])

    def test_one_section(self):
        done = self.run_cli("read", "--line", "1x", "--version", "1.2.0")
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout, "## 1.2.0 (2026-01-02)\n\nSecond release.\n\n")

    def test_read_changes_nothing(self):
        before = self.raw()
        self.run_cli("read", "--line", "1x")
        self.assertEqual(self.raw(), before)

    def test_unknown_version_refused(self):
        done = self.run_cli("read", "--line", "1x", "--version", "9.9.9")
        self.assertEqual(done.returncode, 2)
        self.assertIn("no heading for version 9.9.9", done.stdout)

    def test_line_is_required(self):
        done = self.run_cli("read")
        self.assertEqual(done.returncode, 2)
        self.assertIn("--line", done.stderr)


class AddTest(ChangelogRepo):
    def test_adds_unreleased_section_under_preamble(self):
        done = self.run_cli("add", "1.4.0", "--line", "1x", "--notes", self.notes("\nFourth release.\n\n- A point.\n\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(len(done.stdout.strip().splitlines()), 1)
        want = ONE_X.replace("## 1.3.0", "## 1.4.0 (unreleased)\n\nFourth release.\n\n- A point.\n\n## 1.3.0", 1)
        self.assertEqual(self.raw().decode(), want)

    def test_adds_prerelease_on_two(self):
        done = self.run_cli("add", "2.0.0-alpha.6", "--line", "2.0", "--notes", self.notes("Sixth.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertTrue(self.raw("v2/CHANGELOG.md").decode().startswith(
            "# Changelog\n\n## 2.0.0-alpha.6 (unreleased)\n\nSixth.\n\n## 2.0.0-alpha.5 (unreleased)\n"))

    def test_release_is_higher_than_its_prerelease(self):
        done = self.run_cli("add", "2.0.0", "--line", "2.0", "--notes", self.notes("Release.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_alpha_ten_is_higher_than_alpha_five(self):
        done = self.run_cli("add", "2.0.0-alpha.10", "--line", "2.0", "--notes", self.notes("Tenth.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_keeps_crlf(self):
        crlf = ONE_X.replace("\n", "\r\n")
        self.write("CHANGELOG.md", crlf)
        done = self.run_cli("add", "1.4.0", "--line", "1x", "--notes", self.notes("Fourth.\n- B.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        data = self.raw()
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertIn(b"## 1.4.0 (unreleased)\r\n\r\nFourth.\r\n- B.\r\n\r\n## 1.3.0", data)

    def assertRefused(self, done: subprocess.CompletedProcess, words: str, rel: str, before: bytes) -> None:
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertIn("refused:", done.stdout)
        self.assertIn(words, done.stdout)
        self.assertEqual(self.raw(rel), before)

    def test_refuses_existing_version(self):
        before = self.raw()
        done = self.run_cli("add", "1.2.0", "--line", "1x", "--notes", self.notes("x\n"))
        self.assertRefused(done, "already has a heading", "CHANGELOG.md", before)

    def test_refuses_version_not_higher(self):
        before = self.raw()
        done = self.run_cli("add", "1.2.5", "--line", "1x", "--notes", self.notes("x\n"))
        self.assertRefused(done, "not higher than the newest heading 1.3.0", "CHANGELOG.md", before)

    def test_refuses_lower_prerelease(self):
        before = self.raw("v2/CHANGELOG.md")
        done = self.run_cli("add", "2.0.0-alpha.4.1", "--line", "2.0", "--notes", self.notes("x\n"))
        self.assertRefused(done, "not higher", "v2/CHANGELOG.md", before)

    def test_refuses_version_of_other_line(self):
        before = self.raw()
        done = self.run_cli("add", "1.4.0-alpha.1", "--line", "1x", "--notes", self.notes("x\n"))
        self.assertRefused(done, "does not match the 1.x line", "CHANGELOG.md", before)
        before = self.raw("v2/CHANGELOG.md")
        done = self.run_cli("add", "3.0.0", "--line", "2.0", "--notes", self.notes("x\n"))
        self.assertRefused(done, "does not match the 2.0 line", "v2/CHANGELOG.md", before)

    def test_refuses_empty_notes(self):
        before = self.raw()
        done = self.run_cli("add", "1.4.0", "--line", "1x", "--notes", self.notes("\n\n"))
        self.assertRefused(done, "is empty", "CHANGELOG.md", before)

    def test_refuses_missing_notes_file(self):
        before = self.raw()
        done = self.run_cli("add", "1.4.0", "--line", "1x", "--notes", str(self.tmp / "missing.md"))
        self.assertRefused(done, "cannot read notes file", "CHANGELOG.md", before)

    def test_refuses_notes_with_section_heading(self):
        before = self.raw()
        done = self.run_cli("add", "1.4.0", "--line", "1x", "--notes", self.notes("x\n\n## 1.5.0\n"))
        self.assertRefused(done, "level-2 heading", "CHANGELOG.md", before)


class EditTest(ChangelogRepo):
    def test_replace_notes_keeps_heading_and_rest(self):
        done = self.run_cli("edit", "1.2.0", "--line", "1x", "--notes", self.notes("New words.\n\n- New point.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.raw().decode(),
                         ONE_X.replace("Second release.\n", "New words.\n\n- New point.\n"))

    def test_replace_notes_of_last_section(self):
        done = self.run_cli("edit", "1.1.0", "--line", "1x", "--notes", self.notes("Only.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.raw().decode(), ONE_X.replace("First release.\n", "Only.\n"))

    def test_append_paragraph_gets_blank_line(self):
        done = self.run_cli("edit", "1.2.0", "--line", "1x", "--append", self.notes("Tests: one.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.raw().decode(),
                         ONE_X.replace("Second release.\n", "Second release.\n\nTests: one.\n"))

    def test_append_list_item_continues_list(self):
        done = self.run_cli("edit", "1.3.0", "--line", "1x", "--append", self.notes("- **Two.** Second point.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.raw().decode(), ONE_X.replace(
            "- **One.** First point.\n", "- **One.** First point.\n- **Two.** Second point.\n"))

    def test_edit_keeps_crlf_elsewhere(self):
        crlf = ONE_X.replace("\n", "\r\n")
        self.write("CHANGELOG.md", crlf)
        done = self.run_cli("edit", "1.2.0", "--line", "1x", "--notes", self.notes("New.\n"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.raw(), crlf.replace("Second release.", "New.").encode())

    def test_refuses_unknown_version(self):
        before = self.raw()
        done = self.run_cli("edit", "1.9.0", "--line", "1x", "--notes", self.notes("x\n"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("no heading for version 1.9.0", done.stdout)
        self.assertEqual(self.raw(), before)

    def test_notes_and_append_are_exclusive(self):
        done = self.run_cli("edit", "1.2.0", "--line", "1x", "--notes", self.notes("a\n"), "--append",
                            self.notes("b\n", "b.md"))
        self.assertEqual(done.returncode, 2)


class UpdateTest(ChangelogRepo):
    def test_released_then_unreleased_round_trip(self):
        before = self.raw("v2/CHANGELOG.md")
        done = self.run_cli("update", "2.0.0-alpha.5", "--released", "2026-02-01", "--line", "2.0")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("(unreleased) -> (2026-02-01)", done.stdout)
        self.assertEqual(self.raw("v2/CHANGELOG.md"),
                         before.replace(b"## 2.0.0-alpha.5 (unreleased)", b"## 2.0.0-alpha.5 (2026-02-01)"))
        done = self.run_cli("update", "2.0.0-alpha.5", "--unreleased", "--line", "2.0")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.raw("v2/CHANGELOG.md"), before)

    def test_keeps_crlf_and_no_final_newline(self):
        data = ONE_X.replace("\n", "\r\n").rstrip("\r\n").encode()
        self.write("CHANGELOG.md", data)
        done = self.run_cli("update", "1.3.0", "--unreleased", "--line", "1x")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.raw(), data.replace(b"## 1.3.0 (2026-01-03)", b"## 1.3.0 (unreleased)"))

    def test_same_state_writes_nothing(self):
        done = self.run_cli("update", "1.3.0", "--released", "2026-01-03", "--line", "1x")
        self.assertEqual(done.returncode, 0)
        self.assertIn("nothing changed", done.stdout)

    def test_refuses_unknown_version(self):
        before = self.raw()
        done = self.run_cli("update", "1.0.9", "--released", "2026-01-03", "--line", "1x")
        self.assertEqual(done.returncode, 2)
        self.assertIn("no heading for version 1.0.9", done.stdout)
        self.assertEqual(self.raw(), before)

    def test_refuses_bad_dates(self):
        before = self.raw()
        for bad in ("2026-1-3", "2026-02-30", "yesterday", "2026-01-03x"):
            done = self.run_cli("update", "1.3.0", "--released", bad, "--line", "1x")
            self.assertEqual(done.returncode, 2, bad)
            self.assertIn("not a date", done.stdout)
        self.assertEqual(self.raw(), before)

    def test_needs_released_or_unreleased(self):
        done = self.run_cli("update", "1.3.0", "--line", "1x")
        self.assertEqual(done.returncode, 2)


class CheckTest(ChangelogRepo):
    def check(self, *args: str) -> subprocess.CompletedProcess:
        return self.run_cli("check", *args)

    def test_clean_repo_passes_both_lines(self):
        done = self.check()
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("ok", done.stdout)

    def test_check_changes_nothing(self):
        self.write("v2/CHANGELOG.md", TWO.replace("2.0.0-alpha.4 (2026-01-04)", "2.0.0-alpha.4 (unreleased)"))
        before = (self.raw(), self.raw("v2/CHANGELOG.md"))
        self.check()
        self.assertEqual((self.raw(), self.raw("v2/CHANGELOG.md")), before)

    def test_unreleased_with_tag(self):
        self.write("v2/CHANGELOG.md", TWO.replace("2.0.0-alpha.4 (2026-01-04)", "2.0.0-alpha.4 (unreleased)"))
        done = self.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("v2/CHANGELOG.md:7: 2.0.0-alpha.4 is marked (unreleased) but tag v2.0.0-alpha.4 exists",
                      done.stdout)
        self.assertEqual(done.stdout.count("\n"), 2)

    def test_allowed_list_may_stay_unreleased_with_tag(self):
        git(self.repo, "tag", "v2.0.0-alpha.3")
        done = self.check("--line", "2.0")
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_newest_unreleased_with_tag_is_found(self):
        git(self.repo, "tag", "v2.0.0-alpha.5")
        done = self.check("--line", "2.0")
        self.assertEqual(done.returncode, 1)
        self.assertIn("2.0.0-alpha.5 is marked (unreleased)", done.stdout)

    def test_dated_without_tag(self):
        git(self.repo, "tag", "-d", "v1.2.0")
        done = self.check("--line", "1x")
        self.assertEqual(done.returncode, 1)
        self.assertIn("CHANGELOG.md:11: 1.2.0 is dated (2026-01-02) but tag v1.2.0 does not exist", done.stdout)

    def test_newest_dated_without_tag_is_allowed(self):
        git(self.repo, "tag", "-d", "v1.3.0")
        done = self.check("--line", "1x")
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_plugin_version_differs(self):
        self.plugin("1x", "1.2.0")
        done = self.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("newest heading 1.3.0 differs from plugins/crav1/.cursor-plugin/plugin.json version 1.2.0",
                      done.stdout)

    def test_plugin_version_differs_two(self):
        self.plugin("2.0", "2.0.0-alpha.4")
        done = self.check("--line", "2.0")
        self.assertEqual(done.returncode, 1)
        self.assertIn("v2/cursor-plugin/plugin.json version 2.0.0-alpha.4", done.stdout)

    def test_order(self):
        swapped = ONE_X.replace("## 1.2.0 (2026-01-02)", "## 1.0.5 (2026-01-02)")
        self.write("CHANGELOG.md", swapped)
        git(self.repo, "tag", "v1.0.5")
        done = self.check("--line", "1x")
        self.assertEqual(done.returncode, 1)
        self.assertIn("1.1.0 is not older than 1.0.5 above it", done.stdout)

    def test_prerelease_order(self):
        text = TWO.replace("## 2.0.0-alpha.4 (2026-01-04)", "## 2.0.0-alpha.40 (2026-01-04)")
        self.write("v2/CHANGELOG.md", text)
        git(self.repo, "tag", "v2.0.0-alpha.40")
        done = self.check("--line", "2.0")
        self.assertEqual(done.returncode, 1)
        self.assertIn("2.0.0-alpha.40 is not older than 2.0.0-alpha.5", done.stdout)

    def test_duplicate(self):
        self.write("CHANGELOG.md", ONE_X + "\n## 1.1.0 (2026-01-01)\n\nAgain.\n")
        done = self.check("--line", "1x")
        self.assertEqual(done.returncode, 1)
        self.assertIn("duplicate version 1.1.0 (first at line 15)", done.stdout)

    def test_heading_form(self):
        bad = {
            "## 1.2.0 - 2026-01-02": "does not match '## <version> (YYYY-MM-DD)'",
            "## 1.2.0 (Jan 2, 2026)": "does not match '## <version> (YYYY-MM-DD)'",
            "## 1.2.0": "does not match '## <version> (YYYY-MM-DD)'",
            "## 1.2.0 (2026-02-30)": "has a date that does not exist",
            "## Unreleased": "does not match '## <version> (YYYY-MM-DD)'",
        }
        for heading, words in bad.items():
            with self.subTest(heading=heading):
                self.write("CHANGELOG.md", ONE_X.replace("## 1.2.0 (2026-01-02)", heading))
                done = self.check("--line", "1x")
                self.assertEqual(done.returncode, 1, done.stdout)
                self.assertIn(f"CHANGELOG.md:11: heading '{heading}' ", done.stdout)
                self.assertIn(words, done.stdout)

    def test_version_not_on_its_line(self):
        self.write("CHANGELOG.md", ONE_X.replace("## 1.1.0 (2026-01-01)", "## 1.1.0-beta.1 (2026-01-01)"))
        git(self.repo, "tag", "v1.1.0-beta.1")
        done = self.check("--line", "1x")
        self.assertEqual(done.returncode, 1)
        self.assertIn("version 1.1.0-beta.1 does not match the 1.x line", done.stdout)

    def test_heading_inside_code_fence_is_not_a_heading(self):
        self.write("CHANGELOG.md", ONE_X.replace("First release.\n", "First release.\n\n```text\n## not a heading\n```\n"))
        done = self.check("--line", "1x")
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_historic_exceptions_on_1x(self):
        text = ONE_X.replace("## 1.1.0 (2026-01-01)", "## 1.148.0 (2026-01-01)") \
                    .replace("## 1.2.0 (2026-01-02)", "## 1.149.0 (2026-01-02)") \
                    .replace("## 1.3.0 (2026-01-03)", "## 1.150.0 (2026-01-03)") + "\n## 1.0.0\n\nFirst.\n"
        self.write("CHANGELOG.md", text)
        self.plugin("1x", "1.150.0")
        git(self.repo, "tag", "v1.149.0")
        done = self.check("--line", "1x")
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_each_problem_one_line(self):
        self.plugin("1x", "1.0.0")
        git(self.repo, "tag", "-d", "v1.1.0")
        self.write("v2/CHANGELOG.md", TWO.replace("2.0.0-alpha.4 (2026-01-04)", "2.0.0-alpha.4 (unreleased)"))
        done = self.check()
        self.assertEqual(done.returncode, 1)
        lines = done.stdout.splitlines()
        self.assertEqual(len(lines), 4, done.stdout)
        self.assertEqual(lines[-1], "changelog check: 3 problem(s)")


class KitChangelogsTest(unittest.TestCase):
    """The kit's own changelogs: every heading parses on its line."""

    def test_kit_headings_parse(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("changelog_under_test", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        for line in ("1x", "2.0"):
            doc = mod.Doc(ROOT / mod.LINES[line]["changelog"])
            self.assertTrue(doc.headings, line)
            for h in doc.headings:
                ok = h.valid or (h.state == "" and h.version in mod.ALLOWED_UNDATED.get(line, set()))
                self.assertTrue(ok, f"{line}: {h.text}")


if __name__ == "__main__":
    unittest.main()
