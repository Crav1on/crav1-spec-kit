"""The content root (2.0.0-alpha.25): every human-readable path sits under one folder named in crav1_2.names.

Every content helper resolves under ``CONTENT_ROOT`` (and follows the test-only override), the path guard
allows the new layout and refuses the 1.x and pre-alpha.25 folders and any ``originals`` folder, and the
starter and a capture write redacted copies flat in the note's own folder. Synthetic data only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest

from support import SOT, V2, temp_dir

from crav1_2 import design, design_goahead, generated, names, paths, repos, starter_record
from crav1_2.errors import PathGuardError
from crav1_2.repo import init_repo
from test_add_show import body_of, run
from test_starter_apply import SmallRepo

_OLD = dict(zip(("system", "specs", "architecture", "notes", "sources", "sot"), names.REFUSED_CONTENT))


def _run_with(value: str) -> subprocess.CompletedProcess:
    env = {**os.environ, names.CONTENT_ROOT_OVERRIDE: value, "PYTHONPATH": str(V2)}
    code = ("from crav1_2 import names, paths; "
            "print(names.CONTENT_ROOT, paths.SOT_DIR, paths.VIEWS_DIR, paths.SPECS_DIR, paths.ARCH_SPEC)")
    return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)


class Helpers(unittest.TestCase):
    def test_every_content_path_is_under_the_content_root(self):
        root = names.CONTENT_ROOT + "/"
        self.assertEqual(names.DEFAULT_CONTENT_ROOT, "crav1")
        for rel in (names.SOT_DIR, names.SYSTEM_DIR, names.AI_NOTES_DIR, names.VIEWS_DIR, names.SPECS_DIR,
                    names.DESIGN_DIR, paths.sot_rel("index.md"), paths.note_rel("2026-12-21-a"),
                    paths.note_rel("2026-12-21-a", "mail.md"), paths.view_rel("ready.md"),
                    paths.system_rel("architecture.md"), paths.spec_rel("sample-slice"),
                    paths.spec_rel("sample-slice", "tasks.md"), paths.spec_dir("sample-slice"), paths.ARCH_SPEC,
                    design.DESIGNS,
                    design.DECISIONS, design_goahead.DESIGNS, generated.SOT_IGNORE, *generated.SOT_VIEWS,
                    *generated.FAST_CHURN):
            with self.subTest(rel=rel):
                self.assertTrue(rel.startswith(root), rel)
        # The two script-owned records are machine state in the project folder (2.0.0-alpha.26).
        self.assertEqual(paths.REPOS_JSON, names.PROJECT_DIR + "/repos.json")
        self.assertEqual(paths.STARTER_JSON, names.PROJECT_DIR + "/starter.json")
        self.assertFalse(hasattr(repos, "REPOS") or hasattr(starter_record, "STARTER"))
        self.assertEqual(generated.REPOS_VIEW, names.SYSTEM_DIR + "/repos.md")
        self.assertEqual(names.SYSTEM_DIR, names.SOT_DIR + "/system")
        self.assertEqual(names.AI_NOTES_DIR, names.SOT_DIR + "/ai-notes")
        self.assertEqual(paths.ARCH_SPEC, names.SYSTEM_DIR + "/architecture.md")

    def test_the_override_moves_every_part(self):
        done = _run_with("kit-scratch-content")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.split(), [
            "kit-scratch-content", "kit-scratch-content/sot", "kit-scratch-content/views",
            "kit-scratch-content/specs", "kit-scratch-content/sot/system/architecture.md"])

    def test_the_override_refuses_a_bad_name(self):
        for value in ("docs", "sot", ".hidden", "Upper", "../up", "a/b"):
            with self.subTest(value=value):
                done = _run_with(value)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(names.CONTENT_ROOT_OVERRIDE, done.stderr)

    def test_the_old_paths_are_named_once(self):
        # 2.0.0-alpha.34: the 1.x spec folder and the tuple went with the 1.x compare; the ready check reads the log.
        # 2.0.0-alpha.43: the 1.x spec folder is named again, as an import-only constant that only the move from 1.x
        # reads (there is no runtime path map).
        self.assertFalse(hasattr(names, "LEGACY_1X"))
        self.assertEqual(names.LEGACY_1X_SPECS, "/".join(("docs", "specs")))
        readers = sorted(path.name for path in (V2 / "crav1_2").rglob("*.py")
                         if "LEGACY_1X_SPECS" in path.read_text(encoding="utf-8") or "MOVE_FROM" in
                         path.read_text(encoding="utf-8"))
        self.assertEqual(readers, ["move_1x.py", "names.py", "paths.py"])
        self.assertEqual((names.LEGACY_1X_PROMOTION, names.LEGACY_1X_SOURCES, names.LEGACY_1X_NOTES),
                         ("docs/environments/promotion.md", "docs/sources", "docs/notes"))
        # 2.0.0-alpha.30: release-pr takes its pair from promotion.lined; the 1.x file is named only for the import.
        self.assertFalse(hasattr(paths, "PROMOTION"))
        self.assertFalse(hasattr(paths, "ORIGINALS"))
        self.assertFalse(hasattr(paths, "MANIFEST"))


class Guard(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init_repo(self.root)

    def test_the_new_layout_is_allowed(self):
        for rel in (f"{names.SYSTEM_DIR}/x.md", f"{names.AI_NOTES_DIR}/x.md", f"{names.VIEWS_DIR}/ready.md",
                    f"{names.SPECS_DIR}/s/spec.md", f"{names.SPECS_DIR}/s/adr/001.md",
                    f"{names.DESIGN_DIR}/t/exports/p.md", f"{names.DESIGN_DIR}/t/reviews/r.md",
                    f"{names.SPECS_DIR}/s/manual/guide.md", f"{names.SPECS_DIR}/s/ui/screen.md",
                    f"{names.SPECS_DIR}/s/work-item.md", f"{SOT}/environments.md", f"{names.VIEWS_DIR}/features.md",
                    f"{SOT}/2026-12-21-sample/note.md", f"{SOT}/2026-12-21-sample/mail.md"):
            with self.subTest(rel=rel):
                paths.classify(rel)

    def test_the_old_folders_and_any_originals_folder_are_refused(self):
        refused = (f"{_OLD['system']}/x.md", f"{_OLD['specs']}/s/spec.md", f"{_OLD['architecture']}/spec.md",
                   f"{_OLD['sot']}/index.md", f"{SOT}/{names.REFUSED_SEGMENT}/x/a.md",
                   f"{_OLD['notes']}/2026-12/note.md", f"{_OLD['sources']}/a/b.md",
                   f"{_OLD['sot']}/{names.REFUSED_SEGMENT}/2026-12-21-sample/a.md",
                   f"{SOT}/2026-12-21-sample/{names.REFUSED_SEGMENT}/a.md", f"{names.VIEWS_DIR}/other.md",
                   f"{names.DESIGN_DIR}/t/p.md", f"{SOT}/2026-12-21-sample/nested/a.md", f"{SOT}/loose.md")
        for rel in refused:
            with self.subTest(rel=rel):
                with self.assertRaises(PathGuardError):
                    paths.classify(rel)
                with self.assertRaises(PathGuardError):
                    paths.guarded_write(self.root, rel, b"no\n")
                self.assertFalse((self.root / rel).exists())

    def test_go_ahead_writes_the_new_targets_only(self):
        self.assertTrue(paths.ADR_FILE.fullmatch(f"{names.SYSTEM_DIR}/adr/0001-sample-choice.md"))
        self.assertTrue(paths.ADR_FILE.fullmatch(f"{names.SPECS_DIR}/sample-slice/adr/0001-sample-choice.md"))
        for rel in (f"{_OLD['system']}/adr/0001-sample-choice.md", f"{_OLD['architecture']}/spec.md"):
            with self.subTest(rel=rel):
                with self.assertRaises(PathGuardError):
                    paths.guarded_goahead_write(self.root, rel, b"# no\n")

    def test_a_copy_in_a_note_folder_is_text_only(self):
        paths.guarded_write(self.root, f"{SOT}/2026-12-21-sample/mail.md", b"Sample mail.\n")
        with self.assertRaises(PathGuardError):
            paths.guarded_write(self.root, f"{SOT}/2026-12-21-sample/shot.png", b"\x89PNG\r\n\x1a\n\x00")


class Copies(SmallRepo):
    # The guide holds no secret: an unanswered secret item makes the starter cite the file instead of storing it.
    # The capture test below proves the redaction of a stored copy.
    FILES = {"docs/guide.md": b"# Guide\nRun the sample.\n"}

    def _flat(self, note_id: str) -> list[str]:
        folder = self.root / SOT / note_id
        self.assertTrue(folder.is_dir())
        self.assertFalse(any(part == names.REFUSED_SEGMENT for path in (self.root / names.CONTENT_ROOT).rglob("*")
                             for part in path.relative_to(self.root).parts))
        self.assertFalse((self.root / _OLD["sot"]).exists())
        return sorted(path.name for path in folder.iterdir())

    def test_the_starter_writes_redacted_copies_flat_in_the_note_folder(self):
        payload = {"paths": ["docs"], "date": "2026-12-21",
                   "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}],
                   "notes": [{"slug": "guide", "title": "Guide", "kinds": ["document"],
                              "passages": [{"kind": "document", "who": "guide", "quote": "Run the sample."}]}]}
        done = self.apply("yes", payload=payload)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self._flat("2026-12-21-guide"), ["guide.md", "note.md"])
        copy = (self.root / SOT / "2026-12-21-guide" / "guide.md").read_text(encoding="utf-8")
        self.assertEqual(copy, "# Guide\nRun the sample.\n")
        record = json.loads((self.root / paths.STARTER_JSON).read_text(encoding="utf-8"))
        self.assertEqual([item["copy"] for item in record["stored"]], [f"{SOT}/2026-12-21-guide/guide.md"])

    def test_a_capture_writes_its_redacted_copy_flat_in_the_note_folder(self):
        payload = {"title": "Sample mail", "date": "2026-12-21", "slug": "sample-mail",
                   "at": "2026-12-21T10:00:00+01:00",
                   "extractor": {"passages": [{"kind": "mail", "who": "person A", "quote": "The sample runs nightly."}]},
                   "originals": [{"name": "mail.md", "text": "The sample runs nightly.\napi_key=supersecretvalue123\n"}]}
        done = run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(payload))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue(body_of(done)["wrote"])
        self.assertEqual(self._flat("2026-12-21-sample-mail"), ["mail.md", "note.md"])
        copy = (self.root / SOT / "2026-12-21-sample-mail" / "mail.md").read_text(encoding="utf-8")
        self.assertIn("The sample runs nightly.", copy)
        self.assertNotIn("supersecretvalue123", copy)


if __name__ == "__main__":
    unittest.main()
