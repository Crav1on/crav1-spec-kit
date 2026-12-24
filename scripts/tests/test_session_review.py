"""2.0.0-alpha.43 (C151; A11 D4, 2026-12-20): the session review is plain kit tooling under scripts/.

One script, scripts/session_review.py, with digest, checklist and report. It has no skill and no install: neither
v2/install.py nor the 1.x maintainer opt-in copies it, and the maintainer folder holds no skill.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/session_review.py"
SESSION = ROOT / "scripts/tests/fixtures/session-1221.jsonl"
KNOWN = ROOT / "maintainer/known-and-queued.md"
TERMS = "Fabrikam => sample-org\nAvery Sample => person A\navery => person-a\n"


def run(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *args], cwd=cwd, capture_output=True,
                          text=True, timeout=300)


class SessionReview(unittest.TestCase):
    def test_session_review_is_a_plain_script_not_installed(self):
        self.assertTrue(SCRIPT.is_file())
        # No skill anywhere: not in maintainer/, not in the 1.x or 2.0 skill trees.
        self.assertFalse((ROOT / "maintainer/crav1-session-review").exists())
        self.assertEqual(sorted(path.name for path in (ROOT / "maintainer").iterdir()),
                         ["README.md", "known-and-queued.md"])
        self.assertFalse(list(ROOT.glob("**/skills/*session-review*")))
        self.assertFalse((ROOT / "v2/skills").joinpath("crav1-2-session-review").exists())
        # v2/install.py never copies it: no installed path names it, and an install into a scratch home has no copy.
        with tempfile.TemporaryDirectory() as home:
            done = subprocess.run([sys.executable, str(ROOT / "v2/install.py"), "--home", home, "install", "dry-run"],
                                  capture_output=True, text=True, timeout=300)
            self.assertEqual(done.returncode, 0, done.stderr)
            files = json.loads(done.stdout)["files"]
            self.assertFalse([rel for rel in files if "session" in rel.rsplit("/", 1)[-1] and "review" in rel])
            self.assertFalse([rel for rel in files if rel.startswith("scripts/") or "/scripts/session" in rel])
        # It works as one script: digest, checklist and report, and the old flag-only calls still pick the step.
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            (base / "terms.txt").write_text(TERMS, encoding="utf-8")
            digest = run("digest", "--session", str(SESSION), "--terms", str(base / "terms.txt"),
                         "--out", str(base / "digest.md"))
            self.assertEqual(digest.returncode, 0, digest.stderr)
            self.assertIn("# Session digest (anonymised)", (base / "digest.md").read_text(encoding="utf-8"))
            same = run("--session", str(SESSION), "--terms", str(base / "terms.txt"), "--out", str(base / "d2.md"))
            self.assertEqual(same.returncode, 0, same.stderr)
            checklist = run("checklist")
            self.assertEqual(checklist.returncode, 0)
            self.assertIn("1. **Stale waits.**", checklist.stdout)
            self.assertIn("10. **Skipped cards or drafts.**", checklist.stdout)
            (base / "findings.json").write_text(json.dumps({"session": "D1", "findings": [
                {"question": 4, "summary": "A rebase was advised", "evidence": ["C1"], "severity": "high",
                 "known": None, "regression": False}]}), encoding="utf-8")
            report = run("report", "--findings", str(base / "findings.json"), "--known", str(KNOWN),
                         "--out", str(base / "report.md"))
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertTrue((base / "report.md").is_file())
            self.assertEqual(run().returncode, 2)
        # The docs point at the script, not at a skill.
        readme = (ROOT / "maintainer/README.md").read_text(encoding="utf-8")
        self.assertIn("scripts/session_review.py", readme)
        self.assertNotIn("/crav1-session-review", readme)


if __name__ == "__main__":
    unittest.main()
