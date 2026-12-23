"""The /crav1-2-review-pr skill (2.0.0-alpha.24; C111 to C116; decision N shape), and release in the ship skill.

A decision tree on the first word that loads one reference. Nothing is posted without the user's one yes; the skill
never edits code, specs, tasks or verify.md while reviewing.
"""

from __future__ import annotations

import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from support import V2, remove, temp_dir

from crav1_2 import names
from test_install import run
from test_ship_skill import kit_lint

SKILL = V2 / "skills" / f"{names.SKILL_PREFIX}review-pr"
SHIP = V2 / "skills" / f"{names.SKILL_PREFIX}ship"
# 2.0.0-alpha.28: the final words; pr-status is new.
WORDS = ["review-pr", "re-review", "pr-status", "answer-threads"]
REFERENCES = sorted(f"{word}.md" for word in WORDS)


def texts() -> dict[str, str]:
    files = {"SKILL.md": (SKILL / "SKILL.md").read_text(encoding="utf-8")}
    for path in sorted((SKILL / "references").iterdir()):
        files[f"references/{path.name}"] = path.read_text(encoding="utf-8")
    return files


class SkillText(unittest.TestCase):
    def test_the_tree_names_every_reference_and_only_those(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"name: {names.SKILL_PREFIX}review-pr\n", text)
        named = sorted(set(re.findall(r"`references/([\w-]+\.md)`", text)))
        self.assertEqual(named, REFERENCES)
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()), REFERENCES)
        for word in WORDS:
            self.assertIn(f"| `{word}` | `references/{word}.md` |", text)
        self.assertIn("A bare pull request means `review-pr`.", text)
        self.assertIn("`re-review` takes `full-review`", text)
        self.assertIn("Never pick the newest pull request yourself.", text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])

    def test_sizes_and_the_load_size_check(self):
        lint = kit_lint()
        for name in REFERENCES:
            self.assertLessEqual((SKILL / "references" / name).stat().st_size, 6 * 1024, name)
        files = lint.read_first_files(str(SKILL))
        self.assertEqual(files, ["SKILL.md"])
        self.assertLessEqual(sum((SKILL / name).stat().st_size for name in files) + 6 * 1024, 15 * 1024)

    def test_no_literal_folder_no_links_no_next_line_no_tool_calls(self):
        for name, text in texts().items():
            with self.subTest(file=name):
                self.assertNotIn(names.DEFAULT_PROJECT_DIR, text)
                self.assertNotRegex(text, r"\]\((?!https?:)[^)]+\)")
                self.assertNotRegex(text, r"(?m)^Next:")
                self.assertNotRegex(text, r"`(?:git|gh|az|podman|docker) ")
        self.assertIn(names.PROJECT_DIR_TOKEN, texts()["SKILL.md"])

    def test_nothing_is_posted_without_a_yes(self):
        files = texts()
        self.assertIn("**Nothing is posted without a yes.**", files["SKILL.md"])
        for name in ("references/review-pr.md", "references/re-review.md"):
            with self.subTest(file=name):
                text = files[name]
                self.assertIn("nothing posted yet", text)
                self.assertIn("**post (Recommended)**", text)
                self.assertIn("**I'll post it myself**", text)
                self.assertIn("**do not post**", text)
                self.assertIn("`review posted <pr> verdict <verdict>", text)
        self.assertIn("never check out, commit or push in a review", files["SKILL.md"])
        self.assertIn("never edit code, `spec.md`, `plan.md`, `tasks.md` or `verify.md`", files["SKILL.md"])

    def test_alpha39_dedup_security_line_and_threads(self):
        """2.0.0-alpha.39: never repeat a point, the security line in chat only, threads and fixes as events."""
        files = texts()
        review = files["references/review-pr.md"]
        for needle in ("**Never repeat a point.**", "`Skipped point N`", "`Point N may repeat`",
                       "nothing new to post", "**The security line**", "in chat only", "Never put it",
                       "`review findings <pr> findings-file <path> yes`", "head <sha>"):
            self.assertIn(needle, review)
        self.assertIn("your own latest review or re-review", files["references/re-review.md"])
        fix = files["references/answer-threads.md"]
        for needle in ("`review nominate <pr>`", "`fix-item`", "`review thread <pr> <thread> reply \"<text>\" yes`",
                       "never record it with `review posted`"):
            self.assertIn(needle, fix)
        self.assertNotIn("kind reply", fix)
        self.assertIn("`Signed in as`", files["references/pr-status.md"])
        self.assertLessEqual(len(files["SKILL.md"].encode("utf-8")), 3000)

    def test_each_word_follows_the_plan(self):
        files = texts()
        review = files["references/review-pr.md"]
        for needle in ("`review pick <pr>`", "`review read <pr>`", "`review threads <pr> as-reviewer`",
                       "`review areas <pr>`", "no plan exists yet", "`review draft <pr> findings-file <path>`",
                       "outside the repository"):
            self.assertIn(needle, review)
        rereview = files["references/re-review.md"]
        for needle in ("Re-review reads only these", "since-last", "kind re-review", "Re-review at <sha>",
                       "`full-review`", "`review pick <pr> full`"):
            self.assertIn(needle, rereview)
        status = files["references/pr-status.md"]
        for needle in ("reads and writes nothing", "`review threads <pr>`", "`answer-threads`", "seen-in-ci"):
            self.assertIn(needle, status)
        fix = files["references/answer-threads.md"]
        for needle in ("`review fix-plan <pr>`", "Apply this fix plan?", "`commit <slug> files", "`commit <slug> and-push`",
                       "one commit per thread", "Never on a base branch", "A reply is never a review"):
            self.assertIn(needle, fix)
        self.assertIn("A later rework hands one area to one fresh reviewer worker", files["SKILL.md"])

    def test_help_and_manifest_name_the_skill_and_the_words(self):
        help_text = (V2 / "skills" / f"{names.SKILL_PREFIX}help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"`{names.COMMAND_PREFIX}review-pr`", help_text)
        self.assertIn("`review pick|read|areas|threads|fix-plan|draft|record|post|posted <pr>`", help_text)
        self.assertIn("`ship release [<source>] [into <target>]`", help_text)
        manifest = json.loads((V2 / "cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertIn("review-pr", manifest["description"])


class ShipSkillRelease(unittest.TestCase):
    def test_the_ship_skill_names_release(self):
        text = (SHIP / "SKILL.md").read_text(encoding="utf-8")
        # 2.0.0-alpha.30: the release text moved out of pr.md into release.md, with show-promotion.
        self.assertIn("| `release-pr`, `show-promotion` | `references/release.md` |", text)
        release = (SHIP / "references" / "release.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(release.encode("utf-8")), 6 * 1024)
        for needle in ("## release", "promotion lines", "Which branch is released into which?",
                       "**Yes, do it (Recommended)**", "never a duplicate", "from the record", "map-cicd"):
            self.assertIn(needle, release)
        self.assertNotIn("release-pr", (SHIP / "references" / "pr.md").read_text(encoding="utf-8"))
        self.assertNotIn("the 1.x file", release)


class Install(unittest.TestCase):
    def setUp(self):
        self.home = temp_dir()
        self.addCleanup(lambda: remove(self.home))

    def test_installed_for_cursor_and_claude_with_the_token_filled(self):
        done = run(self.home, "install")
        self.assertEqual(done.returncode, 0, done.stderr)
        skill = f"{names.SKILL_PREFIX}review-pr"
        for rel in ["SKILL.md", *(f"references/{name}" for name in REFERENCES)]:
            claude = self.home / names.CLAUDE_SKILLS / skill / rel
            cursor = self.home / names.CURSOR_PLUGIN / "skills" / skill / rel
            with self.subTest(file=rel):
                self.assertEqual(claude.read_bytes(), cursor.read_bytes())
                installed = claude.read_text(encoding="utf-8")
                self.assertNotIn(names.PROJECT_DIR_TOKEN, installed)
                self.assertEqual(installed, names.fill((SKILL / rel).read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
