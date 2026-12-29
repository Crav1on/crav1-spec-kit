"""The folder lint (C001, Folder Decisions 1-3): ``lint`` checks the project's folders against the one shape the path
guard writes. The content root holds only its four parts, machine state sits in the project folder, and a 1.x or
pre-alpha.25 content folder, a root SoT folder, any other folder under the content root and any ``originals`` folder
are flagged. Every path the lint flags is one the guard refuses to write. Synthetic data only."""

from __future__ import annotations

import json
import shutil
import unittest

from support import make_2_0_spec, temp_dir
from test_cli import run

from crav1_2 import names, paths
from crav1_2.errors import PathGuardError
from crav1_2.repo import init_repo


def _put(root, rel: str, text: str = "x\n") -> None:
    path = root / rel / "page.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class FolderLint(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init_repo(self.root)

    def lint(self) -> tuple[int, list[dict], str]:
        done = run(self.root, "lint")
        body = json.loads(done.stdout)
        return done.returncode, [row for row in body["findings"] if row["code"] == "folder"], body["text"]

    def test_the_parts_are_exactly_the_four_folders(self):
        self.assertEqual(names.CONTENT_PARTS, ("sot", "views", "specs", "design"))
        self.assertEqual(names.CONTENT_ROOT + "/" + names.CONTENT_PARTS[0], names.SOT_DIR)

    def test_the_allowed_shape_passes(self):
        make_2_0_spec(self.root, "feed-intake", "# Feed intake\n")
        self.assertEqual(run(self.root, "rebuild-views").returncode, 0)
        _put(self.root, f"{names.SOT_DIR}/2026-12-20-partner-call")
        _put(self.root, names.SYSTEM_DIR)
        _put(self.root, f"{names.DESIGN_DIR}/checkout/reviews")
        _put(self.root, f"{names.SPECS_DIR}/feed-intake/adr")
        self.assertTrue((self.root / names.PROJECT_DIR).is_dir())
        code, found, text = self.lint()
        self.assertEqual(found, [], text)
        self.assertEqual(code, 0, text)
        self.assertEqual(paths.folder_problems(self.root), [])

    def test_old_folders_and_a_root_sot_are_flagged(self):
        self.assertIn("sot", names.REFUSED_CONTENT)
        for rel in names.REFUSED_CONTENT:
            _put(self.root, rel)
        code, found, text = self.lint()
        self.assertEqual(code, 1)
        self.assertEqual(sorted(row["path"] for row in found), sorted(names.REFUSED_CONTENT))
        for row in found:
            self.assertIn(f"keeps its content under {names.CONTENT_ROOT}/", row["message"])
            self.assertIn(f"{names.command('misc')} move-from-1x", row["message"])
            self.assertIn(row["message"], text)

    def test_other_folders_under_the_content_root_are_flagged(self):
        for name in ("sources", "system", "notes"):
            _put(self.root, f"{names.CONTENT_ROOT}/{name}")
        (self.root / names.CONTENT_ROOT / "events.jsonl").write_text("", encoding="utf-8")
        code, found, _text = self.lint()
        self.assertEqual(code, 1)
        self.assertEqual(sorted(row["path"] for row in found),
                         [f"{names.CONTENT_ROOT}/{name}" for name in ("events.jsonl", "notes", "sources", "system")])
        self.assertTrue(all(f"machine state goes in {names.PROJECT_DIR}/" in row["message"] for row in found))

    def test_an_originals_folder_is_flagged_anywhere_under_the_content_root(self):
        note = f"{names.SOT_DIR}/2026-12-20-partner-call/{names.REFUSED_SEGMENT}"
        design = f"{names.DESIGN_DIR}/checkout/exports/{names.REFUSED_SEGMENT}"
        _put(self.root, note)
        _put(self.root, design)
        code, found, _text = self.lint()
        self.assertEqual(code, 1)
        self.assertEqual(sorted(row["path"] for row in found), sorted([note, design]))
        self.assertTrue(all("sit flat in their note folder" in row["message"] for row in found))

    def test_every_flagged_folder_is_one_the_guard_refuses(self):
        flagged = [*names.REFUSED_CONTENT, f"{names.CONTENT_ROOT}/sources", f"{names.CONTENT_ROOT}/system",
                   f"{names.SOT_DIR}/2026-12-20-partner-call/{names.REFUSED_SEGMENT}"]
        for rel in flagged:
            _put(self.root, rel)
        self.assertEqual(sorted(row["path"] for row in paths.folder_problems(self.root)), sorted(flagged))
        for rel in flagged:
            with self.subTest(rel=rel), self.assertRaises(PathGuardError):
                paths.classify(f"{rel}/page.md")
        # The allowed parts stay writable: the guard was not loosened to match.
        for rel in (paths.spec_rel("feed-intake"), paths.system_rel("picture.md"),
                    paths.note_rel("2026-12-20-partner-call")):
            with self.subTest(rel=rel):
                paths.classify(rel)

    def test_the_lint_writes_nothing(self):
        _put(self.root, names.REFUSED_CONTENT[0])
        before = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*"))
        self.lint()
        self.assertEqual(sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*")), before)


if __name__ == "__main__":
    unittest.main()
