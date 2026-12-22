"""The system notes' one writer (2.0.0-alpha.29, A1 D11, A2 D5) and add-to-sot system-picture. Synthetic data."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, system_notes
from crav1_2.errors import EngineError
from crav1_2.paths import PROJECT_DIR, system_rel
from crav1_2.system_notes import PICTURE, write_system_page
from support import SOT, SYSTEM, V2, temp_dir

PICTURE_JSON = {"components": [{"name": "Feed importer", "what": "reads the partner files"},
                               {"name": "Reports", "what": "shows the daily totals"}],
                "links": [{"from": "Feed importer", "to": "Reports", "how": "nightly table"}],
                "mermaid": "flowchart LR\n  Feed_importer --> Reports"}


def run(repo, *args, stdin=None, env=None):
    base = {**os.environ, "PYTHONPATH": str(V2), **(env or {})}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=repo, input=stdin, text=True,
                          capture_output=True, env=base, timeout=120)


def ok(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


class SystemNotes(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "Alex Example"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "alex@example.com"], cwd=self.root, check=True)
        ok(run(self.root, "init"))

    def files(self):
        return sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*")
                      if path.is_file() and ".git" not in path.parts and PROJECT_DIR not in path.parts)

    def test_writes_only_under_sot_system(self):
        self.assertEqual(PICTURE, f"{names.SYSTEM_DIR}/picture.md")
        before = set(self.files())
        result = ok(run(self.root, "add-to-sot", "system-picture", stdin=json.dumps({"picture": PICTURE_JSON})))
        self.assertTrue(result["wrote"])
        self.assertEqual(result["picture"], PICTURE)
        page = (self.root / PICTURE).read_text(encoding="utf-8")
        self.assertIn("- **Feed importer**: reads the partner files", page)
        self.assertIn("- Feed importer → Reports: nightly table", page)
        self.assertIn("```mermaid\nflowchart LR", page)
        new = set(self.files()) - before
        outside = [rel for rel in new if not rel.startswith(SOT + "/")]
        self.assertEqual(outside, [])
        system = [rel for rel in new if rel.startswith(SYSTEM + "/")]
        self.assertEqual(system, [PICTURE])
        note = (self.root / SOT / result["note_id"] / "note.md").read_text(encoding="utf-8")
        self.assertIn(PICTURE, note)  # the note points at the picture
        # dry-run writes nothing.
        before = {rel: (self.root / rel).read_bytes() for rel in self.files()}
        dry = ok(run(self.root, "add-to-sot", "system-picture", "dry-run",
                     stdin=json.dumps({"picture": PICTURE_JSON, "slug": "system-picture-again"})))
        self.assertFalse(dry["wrote"])
        self.assertEqual({rel: (self.root / rel).read_bytes() for rel in self.files()}, before)

    def test_refuses_docs_system_and_root_sot(self):
        old_system, root_sot = names.REFUSED_CONTENT[0], names.REFUSED_CONTENT[-1]  # the 1.x folder, a root SoT
        for rel in (f"{old_system}/picture.md", f"{root_sot}/system/picture.md", f"{SOT}/picture.md",
                    f"{SYSTEM}/../picture.md", "/tmp/picture.md", f"{SYSTEM}/picture.txt",
                    f"{names.SPECS_DIR}/demo/spec.md"):
            with self.subTest(rel=rel):
                with self.assertRaises(EngineError):
                    write_system_page(self.root, rel, "# Picture\n")
        self.assertFalse((self.root / old_system).exists())
        self.assertFalse((self.root / root_sot).exists())
        bad = run(self.root, "add-to-sot", "system-picture", stdin=json.dumps({"picture": {
            "components": [{"name": "A"}], "links": [{"from": "A", "to": "B"}]}}))
        self.assertEqual(bad.returncode, 2)
        self.assertIn("is not a component", bad.stderr)
        self.assertFalse((self.root / PICTURE).exists())

    def test_confirmed_section_kept(self):
        page = self.root / PICTURE
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# System picture\n\n## Confirmed\n\n- The importer runs at night. (person A)\n\n"
                        "## Components\n\n- old\n", encoding="utf-8")
        ok(run(self.root, "add-to-sot", "system-picture", stdin=json.dumps({"picture": PICTURE_JSON})))
        text = page.read_text(encoding="utf-8")
        self.assertIn("## Confirmed\n\n- The importer runs at night. (person A)\n\n", text)
        self.assertIn("- **Reports**: shows the daily totals", text)
        self.assertNotIn("- old", text)
        # A body that brings its own Confirmed section does not replace the hand-written one.
        write_system_page(self.root, PICTURE, "# P\n\n## Confirmed\n\n- something else\n")
        self.assertIn("- The importer runs at night. (person A)", page.read_text(encoding="utf-8"))
        self.assertNotIn("something else", page.read_text(encoding="utf-8"))
        # Go-ahead keeps its rule through the same writer: a change under Confirmed is refused.
        arch = system_rel("architecture.md")
        (self.root / arch).write_text("# Architecture\n\n## Confirmed\n\n- kept\n", encoding="utf-8")
        with self.assertRaises(Exception) as caught:
            write_system_page(self.root, arch, "# Architecture\n\n## Confirmed\n\n- changed\n", kind="goahead")
        self.assertIn("Confirmed", str(caught.exception))

    def test_scratch_content_root_honoured(self):
        root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        env = {"CRAV1_2_PROJECT_DIR_FOR_TESTS": ".kit-scratch", "CRAV1_2_CONTENT_ROOT_FOR_TESTS": "kit-scratch-content"}
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "Alex Example"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "alex@example.com"], cwd=root, check=True)
        ok(run(root, "init", env=env))
        result = ok(run(root, "add-to-sot", "system-picture", stdin=json.dumps({"picture": PICTURE_JSON}), env=env))
        self.assertEqual(result["picture"], "kit-scratch-content/sot/system/picture.md")
        self.assertTrue((root / "kit-scratch-content" / "sot" / "system" / "picture.md").is_file())
        self.assertFalse((root / names.DEFAULT_CONTENT_ROOT).exists())
        # The default content root's system folder is outside the scratch one: refused.
        code = ("import sys; from pathlib import Path; from crav1_2.system_notes import write_system_page\n"
                "try:\n    write_system_page(Path(sys.argv[1]), sys.argv[2], '# P\\n')\n"
                "except Exception as exc:\n    print(type(exc).__name__)\n")
        default_page = f"{names.DEFAULT_CONTENT_ROOT}/{names.REFUSED_CONTENT[-1]}/system/picture.md"
        out = subprocess.run([sys.executable, "-c", code, str(root), default_page], text=True, capture_output=True,
                             env={**os.environ, "PYTHONPATH": str(V2), **env}, timeout=60)
        self.assertEqual(out.stdout.strip(), "EngineError", out.stderr)
        self.assertFalse((root / names.DEFAULT_CONTENT_ROOT).exists())

    def test_repos_page_and_goahead_use_the_one_writer(self):
        from crav1_2 import design_goahead, starter_write, view_run  # noqa: F401

        for module in ("design_goahead", "view_run", "starter_write"):
            text = (V2 / "crav1_2" / f"{module}.py").read_text(encoding="utf-8")
            with self.subTest(module=module):
                self.assertIn("write_system_page", text)
        self.assertTrue(hasattr(system_notes, "write_system_page"))


if __name__ == "__main__":
    unittest.main()
