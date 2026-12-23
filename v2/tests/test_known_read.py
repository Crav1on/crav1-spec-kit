"""``known read`` (2.0.0-alpha.41, C135, decision 54): one shared read of every area, each hit with its source.

Both setups: the kit inside the source repo, and beside it (code read through ``repo <name>``). Nothing is
written. Synthetic names only.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import known
from crav1_2.errors import EngineError
from known_support import CODE_FILE, KnownCase
from support import V2, snapshot


class ReadInside(KnownCase):
    beside = False

    def test_reads_specs_sot_system_code_and_log(self):
        out = self.read("retry", "window")
        self.assertFalse(out["wrote"])
        self.assertEqual(out["terms"], ["retry", "window"])
        for area in ("sot", "specs", "system", "glossary", "code", "log"):
            with self.subTest(area=area):
                self.assertTrue(out["hits"][area], out["text"])
        self.assertIn("retry window of 30 minutes", " ".join(row["text"] for row in out["hits"]["specs"]))
        self.assertIn("Who owns the retry window?", " ".join(row["text"] for row in out["hits"]["log"]))
        self.assertIn("Keep the retry window in the gateway", out["text"])
        self.assertIn("Answer from: SoT notes, specs, system notes, the glossary, code, the event log.", out["text"])
        # The code area never reads the kit's own content folder or project folder.
        self.assertTrue(all(not row["source"].split(":")[-2].startswith(("crav1/", ".crav1"))
                            for row in out["hits"]["code"]), out["hits"]["code"])
        # A target is matched whole and with its hyphens as spaces.
        self.assertEqual(known.terms_of("retry-window"), ["retry-window", "retry window"])
        with self.assertRaises(EngineError):
            known.known_word(self.project, ["look", "retry", *self.where])

    def test_every_hit_names_its_source(self):
        out = self.read("retry", "window")
        for area, rows in out["hits"].items():
            for row in rows:
                with self.subTest(area=area, source=row["source"]):
                    self.assertTrue(row["source"])
                    self.assertIn(f"`{row['source']}`", out["text"])
                    if area in ("specs", "system", "glossary", "code"):
                        path, number = row["source"].rsplit(":", 1)
                        if self.beside and area == "code":
                            name, path = path.split(":", 1)
                            base = self.code
                        else:
                            base = self.project if area != "code" else self.code
                        line = (base / path).read_text(encoding="utf-8").splitlines()[int(number) - 1]
                        self.assertIn("retry", line.lower())
                    elif area == "log":
                        self.assertIn(row["id"], row["source"])
                    elif area == "sot":
                        self.assertIn("2026-11-25-retry-window", row["source"])

    def test_known_read_writes_nothing(self):
        env = {**os.environ, "PYTHONPATH": str(V2)}
        turned = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "view"], cwd=self.project,
                                env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(turned.returncode, 0, turned.stderr)
        # The views are behind the log now: a refresh would write them, and known read must not.
        from crav1_2.repo import append_events  # noqa: PLC0415
        from support import note_event  # noqa: PLC0415

        append_events(self.project, [note_event(5, note="2026-11-25-later-note", title="Later note")])
        before, code_before = snapshot(self.project), snapshot(self.code)
        for words in (["retry", "window"], ["retry-window"], ["gateway"]):
            out = self.cli("known", "read", *words)
            self.assertFalse(out["wrote"])
            self.assertIn("Read-only: wrote nothing.", out["text"])
        self.assertEqual(snapshot(self.project), before)
        self.assertEqual(snapshot(self.code), code_before)

    def test_beside_reads_code_repo(self):
        out = self.read("retry", "window")
        code = out["hits"]["code"]
        self.assertTrue(code)
        expected = f"sample-code:{CODE_FILE}:1" if self.beside else f"{CODE_FILE}:1"
        self.assertIn(expected, [row["source"] for row in code])


class ReadBeside(ReadInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
