"""The path guard refuses anything outside the kit 2.0 list, and the 1.x line check."""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names
from crav1_2.errors import PathGuardError
from crav1_2.lines import one_x_lines_unchanged, owned_mark_lines
from crav1_2.paths import GITATTRIBUTES, PROJECT_DIR, classify, guarded_append, guarded_write
from crav1_2.repo import init_repo
from crav1_2.spec_edit import item_comment

from support import CONTENT, DESIGN, SOT, SPECS, SYSTEM, VIEWS, temp_dir

# The 1.x and pre-alpha.25 content folders, named from the engine's own list (never spelled here).
_OLD = dict(zip(("system", "specs", "architecture", "notes", "sources", "sot"), names.REFUSED_CONTENT))
_ORIGINALS = names.REFUSED_SEGMENT
NOTE = "2026-11-25-outbound-channel"
PNG = b"\x89PNG\r\n\x1a\n\x00\x00"


BEFORE = """## Constraints
- The feed to partner B runs over the existing secure channel.
- Security S2: inbound calls are accepted only from listed private networks.

## Open questions
- Who gets the certificate-expiry alert, and how early?
  Blocks: T9
"""

AFTER = f"""## Constraints
- The feed to partner B runs over the existing secure channel.
- The outbound messaging channel is not built in this slice. [src: F-0031 verbal] {item_comment('I-0017')}
  Full source: {SOT}/facts.md#F-0031
- Security S2: inbound calls are accepted only from listed private networks.

## Open questions
- Who gets the certificate-expiry alert, and how early?
  Blocks: T9
  See also: {SOT}/facts.md#F-0035 {item_comment('I-0021')}
"""


class Lines(unittest.TestCase):
    def test_owned_lines_do_not_count_as_a_1x_change(self):
        self.assertTrue(one_x_lines_unchanged(BEFORE, AFTER))
        changed = AFTER.replace("partner B", "partner C")
        self.assertFalse(one_x_lines_unchanged(BEFORE, changed))
        marked = AFTER.replace(
            "The outbound messaging channel is not built in this slice.",
            "**New:** The outbound messaging channel is not built in this slice.",
        )
        self.assertTrue(owned_mark_lines(marked))

    def test_crlf_only_is_not_a_change(self):
        self.assertTrue(one_x_lines_unchanged(BEFORE, BEFORE.replace("\n", "\r\n")))


class Classify(unittest.TestCase):
    def test_every_content_kind(self):
        expected = {
            f"{SOT}/index.md": f"{SOT}/index.md",
            f"{PROJECT_DIR}/repos.json": f"{PROJECT_DIR}/repos.json",
            f"{PROJECT_DIR}/starter.json": f"{PROJECT_DIR}/starter.json",
            f"{VIEWS}/ready.md": f"{VIEWS}/ready.md",
            f"{VIEWS}/.gitignore": f"{VIEWS}/.gitignore",
            f"{PROJECT_DIR}/sessions/s-0001.json": "session",
            f"{SYSTEM}/architecture.md": "system",
            f"{SYSTEM}/adr/0001-feed.md": "system",
            f"{SOT}/ai-notes/summary.md": "ai-note",
            f"{SOT}/{NOTE}/note.md": "note",
            f"{SOT}/{NOTE}/mail.md": "copy",
            f"{SPECS}/partner-b-feed/spec.md": "spec",
            f"{SPECS}/partner-b-feed/tasks.md": "spec",
            f"{SPECS}/partner-b-feed/verify.md": "view",
            f"{SPECS}/partner-b-feed/work-item.md": "view",
            f"{SPECS}/partner-b-feed/manual/setup.md": "spec-part",
            f"{SPECS}/partner-b-feed/adr/0001-feed.md": "spec-part",
            f"{SPECS}/partner-b-feed/ui/screens/home.md": "spec-part",
            f"{DESIGN}/partner-feed/reviews/r1.md": "design",
            f"{DESIGN}/partner-feed/exports/board.md": "design",
        }
        for rel, kind in expected.items():
            with self.subTest(rel=rel):
                self.assertEqual(classify(rel), kind)

    def test_the_old_content_folders_are_refused(self):
        for folder in names.REFUSED_CONTENT:
            for tail in ("index.md", "x.md", f"{NOTE}/note.md", "partner-b-feed/spec.md"):
                rel = f"{folder}/{tail}"
                with self.subTest(rel=rel), self.assertRaises(PathGuardError):
                    classify(rel)

    def test_any_originals_folder_is_refused(self):
        for rel in (
            f"{SOT}/{_ORIGINALS}/{NOTE}/a.md",
            f"{SOT}/{NOTE}/{_ORIGINALS}/a.md",
            f"{SYSTEM}/{_ORIGINALS}/a.md",
            f"{SOT}/ai-notes/{_ORIGINALS}/a.md",
            f"{SPECS}/partner-b-feed/manual/{_ORIGINALS}/a.md",
            f"{DESIGN}/partner-feed/exports/{_ORIGINALS}/a.md",
        ):
            with self.subTest(rel=rel), self.assertRaises(PathGuardError):
                classify(rel)


class Guard(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.root, ignore_errors=True))
        init_repo(self.root)
        spec = self.root / SPECS / "partner-b-feed" / "spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text(BEFORE, encoding="utf-8")

    def test_refuses_the_forbidden_list(self):
        for rel in (
            ".cursor/skills/crav1/crav1-help/SKILL.md",
            ".claude/CLAUDE.md",
            ".crav1/kit.json",
            f"{_OLD['notes']}/2026-11/note.md",
            f"{_OLD['sources']}/{NOTE}/README.md",
            f"{_OLD['system']}/repos.md",
            f"{_OLD['specs']}/partner-b-feed/spec.md",
            f"{_OLD['architecture']}/spec.md",
            f"{_OLD['sot']}/index.md",
            f"{_OLD['sot']}/{NOTE}/note.md",
            # The records left the SoT for the project folder (2.0.0-alpha.26): no fallback path.
            f"{SOT}/repos.json",
            f"{SOT}/starter.json",
            ".gitattributes",
            "src/app.py",
            "README.md",
            f"{CONTENT}/README.md",
            f"{VIEWS}/other.md",
            f"{SOT}/other.md",
            f"{SPECS}/partner-b-feed/notes.md",
            f"{DESIGN}/partner-feed/notes.md",
            f"{SOT}/not-a-date/note.md",
            f"{PROJECT_DIR}/secret.txt",
        ):
            with self.assertRaises(PathGuardError, msg=rel):
                guarded_write(self.root, rel, b"no\n")
            self.assertFalse((self.root / rel).exists(), rel)

    def test_spec_write_allows_only_2_0_lines(self):
        rel = f"{SPECS}/partner-b-feed/spec.md"
        guarded_write(self.root, rel, AFTER.encode("utf-8"))
        self.assertEqual((self.root / rel).read_text(encoding="utf-8"), AFTER)
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, rel, AFTER.replace("partner B", "partner C").encode())
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, rel, AFTER.replace("The outbound", "**New:** The outbound").encode())
        missing = self.root / SPECS / "other-feed"
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{SPECS}/other-feed/spec.md", AFTER.encode())
        self.assertFalse(missing.exists())

    def test_events_are_append_only_and_views_are_allowed(self):
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{PROJECT_DIR}/events.jsonl", b'{"v":1}\n')
        guarded_append(self.root, f"{PROJECT_DIR}/events.jsonl", '{"kept":true}\n'.encode())
        self.assertEqual((self.root / PROJECT_DIR /"events.jsonl").read_bytes(), b'{"kept":true}\n')
        guarded_write(self.root, f"{SOT}/index.md", b"# SoT index\n")
        guarded_write(self.root, f"{VIEWS}/ready.md", b"# Ready\n")
        guarded_write(self.root, f"{SOT}/{NOTE}/note.md", "# Note\n".encode())
        self.assertEqual((self.root / SOT / "index.md").read_bytes(), b"# SoT index\n")
        self.assertEqual((self.root / VIEWS / "ready.md").read_bytes(), b"# Ready\n")
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{SOT}/{NOTE}/note.md", b"**New:** no\n")
        self.assertEqual((self.root / PROJECT_DIR /".gitattributes").read_bytes(), GITATTRIBUTES)

    def test_note_folder_takes_flat_text_copies_only(self):
        home = f"{SOT}/2026-12-11-architecture-doc"
        guarded_write(self.root, f"{home}/note.md", "# Note\n".encode())
        guarded_write(self.root, f"{home}/architecture.md", "# Architecture\n".encode())
        self.assertEqual((self.root / home / "architecture.md").read_text(encoding="utf-8"), "# Architecture\n")
        refused = {
            f"{home}/screenshot.png": PNG,
            f"{home}/latin.txt": b"caf\xe9\n",
            f"{SOT}/not-a-date/a.md": b"no\n",
            f"{SOT}/a.md": b"no\n",
            SOT: b"no\n",
            f"{home}/sub/a.md": b"no\n",
            f"{home}/{_ORIGINALS}/a.md": b"no\n",
            f"{SOT}/{_ORIGINALS}/2026-12-11-architecture-doc/a.md": b"no\n",
            f"{home}/.hidden": b"no\n",
            f"{home}/../../../outside.md": b"no\n",
        }
        for rel, data in refused.items():
            with self.assertRaises(PathGuardError, msg=rel):
                guarded_write(self.root, rel, data)
        self.assertEqual(sorted(path.name for path in (self.root / home).iterdir()), ["architecture.md", "note.md"])
        self.assertFalse((self.root / SOT / _ORIGINALS).exists())
        self.assertFalse((self.root.parent / "outside.md").exists())

    def test_note_folders_refuse_binary_copies(self):
        # Before 2.0.0-alpha.25 an older note folder took a binary original such as a screenshot; now every
        # copy in a note folder is UTF-8 text.
        guarded_write(self.root, f"{SOT}/{NOTE}/note.md", "# Note\n".encode())
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{SOT}/{NOTE}/screenshot-1.png", PNG)
        self.assertFalse((self.root / SOT / NOTE / "screenshot-1.png").exists())

    def test_copies_through_a_symlink_are_refused(self):
        inside = self.root / "elsewhere"
        inside.mkdir()
        (self.root / SOT).mkdir(parents=True, exist_ok=True)
        (self.root / SOT / "2026-12-11-linked").symlink_to(inside, target_is_directory=True)
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{SOT}/2026-12-11-linked/a.md", b"no\n")
        self.assertEqual(list(inside.iterdir()), [])
        outside = temp_dir()
        self.addCleanup(lambda: __import__("shutil").rmtree(outside, ignore_errors=True))
        (self.root / SOT / "2026-12-11-out").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{SOT}/2026-12-11-out/a.md", b"no\n")
        self.assertEqual(list(outside.iterdir()), [])

    def test_symlink_escape_is_refused(self):
        outside = temp_dir()
        self.addCleanup(lambda: __import__("shutil").rmtree(outside, ignore_errors=True))
        link = self.root / PROJECT_DIR /"sessions"
        link.rmdir()
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{PROJECT_DIR}/sessions/s-0001.json", b"{}\n")
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
