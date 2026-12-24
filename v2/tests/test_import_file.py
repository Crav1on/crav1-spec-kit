"""An edited export comes back through capture (2.0.0-alpha.44, C050, A11 D7).

The add-to-sot word ``import-file <file> [yes]`` reads a filled or edited export (``.md``, ``.docx``, or a known
format) back as one ``from-document`` note: only the lines the export did not have, with a flat secret-redacted
text copy beside ``note.md``. The binary is never copied into the repository. It offers the spec skill's ``link-notes``
and never edits a spec. Synthetic fixtures only; the sample key is not a real one.
"""

from __future__ import annotations

import json
import shutil
import unittest
import zipfile

import support
from crav1_2 import names, words
from test_export import SLUG, TODAY, ExportSession, git

ADDED = "The gateway must also fail over within one minute."
KEY = "AKIA" + "ABCDEFGHIJKLMNOP"  # synthetic, in the access-key shape the redactor knows


def edit_docx(source, target, line: str) -> None:
    """A copy of an exported .docx with one paragraph added before the section properties."""
    with zipfile.ZipFile(source) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    para = f'<w:p><w:r><w:t xml:space="preserve">{line}</w:t></w:r></w:p>'.encode("utf-8")
    parts["word/document.xml"] = parts["word/document.xml"].replace(b"<w:sectPr>", para + b"<w:sectPr>", 1)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class ImportFile(ExportSession):
    def setUp(self):
        super().setUp()
        # The capture records the person running it by name, never a placeholder like person A.
        git(self.root, "config", "user.name", "Alex Example")

    def imported(self, path, *more: str) -> dict:
        return json.loads(self.ok("add-to-sot", "import-file", str(path), *more))

    def notes(self) -> list[dict]:
        return [line for line in self.lines() if line["type"] == "note.added"]

    def proposal_docx(self):
        self.ok("export", "proposal", "sample-topic", "yes")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "proposal")
        edited = self.downloads / f"sample-topic-{TODAY}-short-2.docx"
        edit_docx(self.downloads / f"sample-topic-{TODAY}-short.docx", edited, f"{ADDED} Key {KEY}.")
        return edited

    def test_edited_export_comes_back_as_note(self):
        edited = self.proposal_docx()
        before = len(self.lines())
        preview = self.imported(edited)
        self.assertFalse(preview["wrote"])
        self.assertIn("1 changed line", preview["text"])
        self.assertEqual(len(self.lines()), before)
        out = self.imported(edited, "yes")
        self.assertTrue(out["wrote"])
        [note] = self.notes()
        data = note["data"]
        self.assertEqual(data["kinds"], ["document"])
        self.assertEqual(data["design"], self.design)  # linked into its design topic (the alpha.40 field)
        # Only the added line is a passage, and its secret is redacted before anything is written.
        [passage] = data["passage_list"]
        self.assertTrue(passage["quote"].startswith(f"{ADDED} Key [redacted"), passage["quote"])
        self.assertNotIn(KEY, json.dumps(self.lines()))
        folder = self.root / support.SOT / data["note"]
        self.assertEqual(sorted(path.name for path in folder.iterdir()),
                         ["note.md", f"sample-topic-{TODAY}-short-2.md"])
        copy = (folder / f"sample-topic-{TODAY}-short-2.md").read_text(encoding="utf-8")
        self.assertIn(ADDED, copy)
        self.assertIn("# Proposal: the sample topic feature", copy)
        self.assertNotIn(KEY, copy)
        # The export as it was sent has no line of its own to capture, so nothing is written.
        unchanged = self.downloads / f"sample-topic-{TODAY}-short.docx"
        again = self.imported(unchanged, "yes")
        self.assertFalse(again["wrote"])
        self.assertIn("no line the export did not have", again["text"])

    def test_import_ending_counts_the_new_lines(self):
        # 2.0.0-alpha.47 (rollup 3.13): the ending says how many lines the export did not have.
        template = (support.V2 / "crav1_2" / "templates" / "spec.md").read_text(encoding="utf-8")
        support.make_2_0_spec(self.root, SLUG, template.replace("# Change title", "# Partner feed"))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "sample spec")
        self.ok("export", "spec", SLUG, "as-md", "yes")
        path = self.downloads / f"{SLUG}-{TODAY}-feature.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n- A partner sees the last sync time.\n"
                        "- A partner can pause the sync.\n", encoding="utf-8")
        out = self.imported(path, "yes")
        self.assertEqual(out["new_lines"], 2)
        self.assertIn(f"Link the 2 new lines into the {SLUG} spec, card by card:", out["ending"])

    def test_import_offers_link_notes_never_edits_spec(self):
        template = (support.V2 / "crav1_2" / "templates" / "spec.md").read_text(encoding="utf-8")
        support.make_2_0_spec(self.root, SLUG, template.replace("# Change title", "# Partner feed"))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "sample spec")
        self.ok("export", "spec", SLUG, "as-md", "as-ears", "yes")
        specs = {rel: data for rel, data in support.snapshot(self.root).items() if rel.startswith(support.SPECS)}
        for name in (f"{SLUG}-{TODAY}-feature.md", f"{SLUG}-{TODAY}-requirements-ears.md"):
            path = self.downloads / name
            path.write_text(path.read_text(encoding="utf-8") + "\n- A partner sees the last sync time.\n",
                            encoding="utf-8")
            out = self.imported(path, "yes")
            with self.subTest(name=name):
                self.assertTrue(out["wrote"])
                self.assertIn("1 changed line", out["text"])
                self.assertEqual(out["ending"], words.run_next(
                    f"Link the 1 new line into the {SLUG} spec, card by card:", "spec", "link-notes", SLUG))
                self.assertEqual(out["new_lines"], 1)
                self.assertIn("No spec, plan or design was edited", out["text"])
        after = {rel: data for rel, data in support.snapshot(self.root).items() if rel.startswith(support.SPECS)}
        self.assertEqual(after, specs)
        self.assertEqual([line["type"] for line in self.lines() if line["type"].startswith(("slice", "spec", "item"))],
                         ["slice.created"])
        self.assertEqual(len(self.notes()), 2)
        self.assertTrue(all(note["data"].get("design") is None for note in self.notes()))

    def test_binary_never_copied_into_repo(self):
        edited = self.proposal_docx()
        kept = edited.read_bytes()
        self.imported(edited, "yes")
        self.assertEqual(edited.read_bytes(), kept)  # the file stays where it is, unchanged
        inside = [path.relative_to(self.root).as_posix() for path in self.root.rglob("*")
                  if path.is_file() and ".git" not in path.parts and path.suffix in (".docx", ".pdf")]
        self.assertEqual(inside, [])
        for path in self.root.rglob("*"):
            if path.is_file() and ".git" not in path.parts:
                self.assertNotIn(b"\x00", path.read_bytes(), path)
                self.assertFalse(path.read_bytes().startswith(b"PK\x03\x04"), path)
        self.assertTrue(all(not rel.endswith((".docx", ".pdf")) for rel in self.status()))
        # A PDF comes back only through a PDF tool; with none, nothing is written.
        pdf = self.downloads / f"sample-topic-{TODAY}-technical.pdf"
        if shutil.which("pdftotext") is None:
            count = len(self.lines())
            refused = self.no("add-to-sot", "import-file", str(pdf), "yes")
            self.assertIn("no faithful text form", refused)
            self.assertEqual(len(self.lines()), count)
        # A file of another kind is refused before anything is read.
        other = self.downloads / "sample.exe"
        other.write_bytes(b"MZ\x00\x00")
        self.assertIn("is not a file import-file reads", self.no("add-to-sot", "import-file", str(other)))
        self.assertIn(f"`{names.command('add-to-sot')}`", words.list_text())
        self.assertIn("`import-file <file>`", words.list_text())


if __name__ == "__main__":
    unittest.main()
