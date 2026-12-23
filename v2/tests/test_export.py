"""The shared export (2.0.0-alpha.44, C050, A11 D7, decision 48, Folder Decision 3).

``export design|spec|plan <name> as-md|as-docx|as-pdf [yes]``: a ``.md`` is kept in git only in a design topic's
``exports/`` folder, through the path guard; a ``.pdf`` or ``.docx`` goes to the Downloads folder, never into the
repository and never staged. The closing note links every written file. The renderers are standard library only.
Synthetic fixtures: topic sample-topic, person A. The Downloads folder is the test-only override, never the home one.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree as ET

import support
from crav1_2 import export, names
from crav1_2.errors import EngineError, PathGuardError
from test_design_record import Session

TOPIC = f"{support.DESIGN}/sample-topic"
TODAY = date.today().isoformat()


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout


def pdf_problems(data: bytes) -> list[str]:
    """What makes ``data`` not a well-formed minimal PDF: the header, the cross-reference table, the trailer."""
    problems = []
    if not data.startswith(b"%PDF-1."):
        problems.append("no PDF header")
    if not data.rstrip().endswith(b"%%EOF"):
        problems.append("no %%EOF")
    start = re.search(rb"startxref\n(\d+)\n%%EOF", data)
    if not start or data[int(start.group(1)):int(start.group(1)) + 4] != b"xref":
        return problems + ["startxref does not point at the xref table"]
    table = data[int(start.group(1)):]
    count = int(re.match(rb"xref\n0 (\d+)\n", table).group(1))
    rows = re.findall(rb"(\d{10}) (\d{5}) ([nf]) \n", table)
    if len(rows) != count:
        problems.append("the xref table has the wrong size")
    for number, (offset, _gen, used) in enumerate(rows):
        if used == b"n" and not data[int(offset):].startswith(f"{number} 0 obj".encode()):
            problems.append(f"object {number} is not at its offset")
    if b"/Type /Catalog" not in data or b"/Type /Page " not in data:
        problems.append("no catalog or page")
    return problems


class ExportSession(Session):
    """A committed project with one decided topic, and a scratch Downloads folder that does not exist yet."""

    def setUp(self):
        super().setUp()
        self.downloads = support.temp_dir() / "Downloads"
        self.addCleanup(lambda: shutil.rmtree(self.downloads.parent, ignore_errors=True))
        patch = mock.patch.dict(os.environ, {names.DOWNLOADS_OVERRIDE: str(self.downloads)})
        patch.start()
        self.addCleanup(patch.stop)
        self.decide()
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "sample design")

    def status(self) -> list[str]:
        return [line[3:] for line in git(self.root, "status", "--porcelain", "--untracked-files=all").splitlines()]


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class ExportTest(ExportSession):
    def export(self, *words: str) -> str:
        return self.ok("export", "design", "sample-topic", *words, "plain")

    def test_md_in_git_binaries_in_downloads(self):
        preview = self.export("as-md", "as-docx", "as-pdf")
        self.assertIn("Wrote nothing.", preview)
        self.assertFalse((self.root / TOPIC).exists())
        self.assertFalse(self.downloads.exists())
        self.export("as-md", "as-docx", "as-pdf", "yes")
        self.assertEqual(sorted(path.relative_to(self.root).as_posix() for path in (self.root / TOPIC).rglob("*")
                                if path.is_file()), [f"{TOPIC}/exports/{TODAY}-design.md"])
        self.assertEqual(sorted(path.name for path in self.downloads.iterdir()),
                         [f"sample-topic-{TODAY}-design.docx", f"sample-topic-{TODAY}-design.pdf"])
        self.assertEqual([path for path in self.root.rglob("*") if path.suffix in (".pdf", ".docx")], [])
        text = (self.root / TOPIC / "exports" / f"{TODAY}-design.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# The sample topic feature: design\n"))
        self.assertIn("Managed gateway", text)

    def test_git_status_shows_only_md_after_export(self):
        before = self.lines()
        self.export("as-md", "as-docx", "as-pdf", "yes")
        shown = [line[3:] for line in git(self.root, "status", "--porcelain", "--untracked-files=all").splitlines()]
        self.assertEqual(shown, [f"{TOPIC}/exports/{TODAY}-design.md"])
        self.assertEqual(git(self.root, "diff", "--cached", "--name-only"), "")
        # No event: an export is not kit state.
        self.assertEqual(self.lines(), before)
        # A spec export has no exports folder in git (Folder Decision 3): every format goes to Downloads.
        support.make_2_0_spec(self.root, "sample-feature", "# Sample feature\n\n## Goals\n\n- Person A signs in.\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "sample spec")
        self.ok("export", "spec", "sample-feature", "as-md", "as-pdf", "yes")
        self.assertEqual(git(self.root, "status", "--porcelain", "--untracked-files=all"), "")
        self.assertIn(f"sample-feature-{TODAY}-feature.md", os.listdir(self.downloads))

    def test_note_names_downloads_paths_as_links(self):
        note = self.export("as-md", "as-docx", "as-pdf", "yes")
        for name in (f"sample-topic-{TODAY}-design.docx", f"sample-topic-{TODAY}-design.pdf"):
            path = (self.downloads / name).resolve()
            self.assertIn(f"- [{name}]({path.as_uri()}) · `{self.downloads / name}` (Downloads, outside git)", note)
        md = f"{TOPIC}/exports/{TODAY}-design.md"
        self.assertIn(f"[{TODAY}-design.md]({(self.root / md).resolve().as_uri()}) · `{md}` (in git, not staged)",
                      note)
        self.assertIn("outside git on purpose", note)
        self.assertIn("The Downloads folder", note)  # it was missing, so the note says it was made
        self.assertIn("Nothing was staged or committed.", note)

    def test_docx_and_pdf_are_valid_minimal_files(self):
        from crav1_2.starter_convert import word  # noqa: PLC0415  the capture's own reader

        text = "# The sample topic feature\n\n## Why\n\n- **Managed** gateway (no patching)\n\nCafé 1. A \\ path\n"
        docx = export.render_docx(text, "The sample topic feature")
        path = self.downloads.parent / "sample.docx"
        path.write_bytes(docx)
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(sorted(archive.namelist()),
                             sorted(["[Content_Types].xml", "_rels/.rels", "word/document.xml",
                                     "word/_rels/document.xml.rels", "word/styles.xml", "docProps/core.xml"]))
            for name in archive.namelist():
                ET.fromstring(archive.read(name))
        self.assertEqual(word(path)["text"],
                         "# The sample topic feature\n\n## Why\n\n- **Managed** gateway (no patching)\n\n"
                         "Café 1. A \\ path\n")
        self.assertEqual(export.render_docx(text, "x"), export.render_docx(text, "x"))  # no clock in the package
        pdf = export.render_pdf(text, "The sample topic feature")
        self.assertEqual(pdf_problems(pdf), [])
        self.assertIn(b"(Managed gateway \\(no patching\\)) Tj", pdf)
        self.assertIn("Café".encode("cp1252"), pdf)
        long = "\n".join(f"- Line {number} of a long export that needs more than one page." for number in range(200))
        many = export.render_pdf(long, "Long")
        self.assertEqual(pdf_problems(many), [])
        self.assertGreater(int(re.search(rb"/Count (\d+)", many).group(1)), 1)

    def test_export_refuses_binary_inside_repo(self):
        inside = self.root / "downloads"
        with mock.patch.dict(os.environ, {names.DOWNLOADS_OVERRIDE: str(inside)}):
            refused = self.no("export", "design", "sample-topic", "as-pdf", "yes")
        self.assertIn("is inside a repository", refused)
        self.assertFalse(inside.exists())
        self.assertFalse((self.root / TOPIC).exists())
        # The in-git target takes only .md, through the path guard.
        with self.assertRaises(EngineError):
            export.write_md_in_git(self.root, f"{TOPIC}/exports/{TODAY}-design.pdf", "x")
        with self.assertRaises(PathGuardError):
            export.write_md_in_git(self.root, f"{support.SPECS}/sample-feature/exports/x.md", "x")
        with self.assertRaises(EngineError):
            export.write_outside(self.root, self.root / "sample.pdf", b"%PDF-1.4")
        # A binary that git shows in an exports folder refuses the run before its ending.
        (self.root / TOPIC / "exports").mkdir(parents=True)
        (self.root / TOPIC / "exports" / "left.pdf").write_bytes(b"%PDF-1.4\n")
        refused = self.no("export", "design", "sample-topic", "as-docx", "yes")
        self.assertIn("git shows a non-.md export", refused)
        self.assertIn(f"{TOPIC}/exports/left.pdf", refused)


if __name__ == "__main__":
    unittest.main()
