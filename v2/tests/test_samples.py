"""The 2.0 tests use only the listed samples (2.0.0-alpha.48, 1.4): ``samples.py`` and ``CONTRIBUTING.md``.

It scans every text file under ``v2/tests/`` (fixtures and host fixtures included) for the git user names that tests
set, which must be listed, and for the old labels the sample-name pass replaced. The old labels are held as short
SHA-256 prefixes, so this test does not spell them either.
"""

from __future__ import annotations

import hashlib
import re
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import samples
from crav1_2 import intake

HERE = Path(__file__).resolve().parent
# The old company label, the two partner labels, the private block and the old git user name (lower case).
OLD_LABELS = {"11f0b04eda61baeb", "23ec71574f028b60", "c7192cbb3151758a", "93997fe8a8121085", "2f0d40d63c01e4e5"}
_TOKEN = re.compile(r"[a-z0-9.]+(?:/\d+)?")
_GIT_USER = re.compile(r"""user\.name["']?\s*,\s*["']([^"']+)["']|user\.name=([^"'\s]+(?: [A-Z][^"'\s]*)?)""")


def _texts():
    for path in sorted(HERE.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        try:
            yield path, path.read_text(encoding="utf-8")
        except UnicodeError:
            continue


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class Samples(unittest.TestCase):
    def test_tests_use_only_listed_samples(self):
        found_labels, found_users = [], []
        for path, text in _texts():
            rel = path.relative_to(HERE).as_posix()
            for number, line in enumerate(text.splitlines(), 1):
                words = [word.strip(".") for word in _TOKEN.findall(line.lower())]
                pairs = [f"{a} {b}" for a, b in zip(words, words[1:])]
                hits = {_digest(word) for word in words + pairs} & OLD_LABELS
                if hits:
                    found_labels.append(f"{rel}:{number}")
                for match in _GIT_USER.finditer(line):
                    user = match.group(1) or match.group(2)
                    if user not in samples.GIT_USERS and not user.startswith(("{", "<", "-")):
                        found_users.append(f"{rel}:{number}: {user}")
        self.assertEqual(found_labels, [])
        self.assertEqual(found_users, [])

    def test_the_listed_names_are_documented_and_usable(self):
        self.assertFalse(intake.is_placeholder_name(samples.GIT_USER))
        self.assertTrue(intake.is_placeholder_name(samples.PERSON_A))
        self.assertNotIn(samples.REDACTION_DOMAIN.rsplit(".", 1)[-1], ("com", "org", "net"))
        self.assertEqual(support.TEST_USER, samples.PERSON_A)
        # CONTRIBUTING.md sits at the kit root: the parent of v2/ before the swap-over, the root after it.
        root = next(base for base in (HERE.parent, HERE.parents[1]) if (base / "CONTRIBUTING.md").is_file())
        contributing = (root / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for name in samples.SAMPLES:
            self.assertIn(f"`{name}`", contributing)


if __name__ == "__main__":
    unittest.main()
