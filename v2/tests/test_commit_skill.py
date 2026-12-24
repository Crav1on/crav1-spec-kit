"""The commit skill and the commit word (2.0.0-alpha.28; owner decision point 11, A8 D11).

The commit word commits the named files with or without a spec, in the commit style from the settings, and
pushes with and-push. main, master and develop stay refused, with the branch named; a task commit on a spec
branch is refused. Ship offers no commit and no push any more. Both setups: the kit inside the source repo and
beside it. Every remote is a local bare repo.
"""

from __future__ import annotations

import json
import unittest

from support import V2

from crav1_2 import names, ship_git, words
from crav1_2.paths import SETTINGS_LOCAL, spec_rel
from ship_support import SLUG, ShipCase, git, write

SKILL = V2 / "skills" / f"{names.SKILL_PREFIX}commit"
SHIP = V2 / "skills" / f"{names.SKILL_PREFIX}ship"


class Inside(ShipCase):
    beside = False

    def task(self, label: str) -> None:
        self.ok_in(self.project, "task-add", SLUG, label, "yes")

    def test_commit_without_spec_on_feature_branch(self):
        # On feat/<slug> the branch name gives the spec, and its work item mention.
        item = self.project / spec_rel(SLUG, "work-item.md")
        item.parent.mkdir(parents=True, exist_ok=True)
        item.write_text("Work item: AB#52\n", encoding="utf-8")
        write(self.code, {"src/app.py": "print('spec')\n"})
        out = self.ok("commit", "files", "src/app.py", "message", "Use the spec", "yes")
        self.assertEqual(out["slug"], SLUG)
        self.assertEqual(git(self.code, "log", "-1", "--format=%B", out["commit"]).strip().splitlines()[-1], "AB#52")
        # Any other work branch: no spec at all, a plain commit.
        git(self.code, "switch", "-q", "-c", "work/readme")
        write(self.code, {"README.md": "Plain change\n"})
        preview = self.ok("commit", "files", "README.md", "message", "Tidy the readme")
        self.assertFalse(preview["wrote"])
        self.assertIn("Spec: none; a plain commit.", preview["text"])
        self.assertIsNone(preview["slug"])
        out = self.ok("commit", "files", "README.md", "message", "Tidy the readme", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(git(self.code, "show", "--name-only", "--format=", out["commit"]).split(), ["README.md"])
        self.assertNotIn("AB#52", git(self.code, "log", "-1", "--format=%B", out["commit"]))
        recorded = self.of("commit.created")[-1]
        self.assertEqual((recorded["branch"], recorded["tasks"]), ("work/readme", []))
        self.assertTrue(out["ending"].startswith("Run next:"))
        self.assertIn(f"{names.COMMAND_PREFIX}commit and-push", out["ending"])

    def test_commit_refused_on_main_master_develop(self):
        for name in ("main", "master", "develop"):
            with self.subTest(branch=name):
                git(self.code, "switch", "-q", *(["-c"] if name != "main" else []), name)
                write(self.code, {"src/app.py": f"print('{name}')\n"})
                said = self.refused("commit", "files", "src/app.py", "message", "Direct", "yes")
                self.assertIn(f"Refused: {name} is a base branch", said)
                self.assertIn(f"{names.COMMAND_PREFIX}ship new-branch", said)
                self.assertIn(name, self.refused("commit", SLUG, "and-push", "yes"))
                git(self.code, "checkout", "--", "src/app.py")
        self.assertEqual(self.of("commit.created"), [])

    def test_task_commit_refused_on_spec_branch(self):
        self.task("Add the nightly import")
        self.ok("ship", "branch", SLUG, "spec", "yes")
        self.assertEqual(git(self.code, "branch", "--show-current").strip(), f"spec/{SLUG}")
        write(self.code, {"src/app.py": "print('task')\n"})
        said = self.refused("commit", SLUG, "files", "src/app.py", "message", "Build T1", "tasks", "T1", "yes")
        self.assertIn(f"spec/{SLUG} is a spec branch", said)
        self.assertEqual(self.of("commit.created"), [] if not self.beside else self.of("commit.created"))
        # Spec work without tasks is a plain commit there.
        out = self.ok("commit", "files", "src/app.py", "message", "Spec notes", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["slug"], SLUG)
        self.assertEqual(self.of("commit.created")[-1]["tasks"], [])

    def test_commit_style_from_settings(self):
        write(self.code, {"src/app.py": "print('style')\n"})
        words_ = ("commit", SLUG, "files", "src/app.py", "message", "Styled")
        self.assertEqual(self.ok(*words_)["style"], "house")
        self.assertIn("Style: house (from settings).", self.ok(*words_)["text"])
        (self.project / SETTINGS_LOCAL).write_text(json.dumps({"commit_style": "short-lines"}) + "\n",
                                                   encoding="utf-8")
        preview = self.ok(*words_)
        self.assertEqual(preview["style"], "short-lines")
        self.assertIn("Style: short-lines (from settings).", preview["text"])
        self.assertEqual(self.ok(*words_, "yes")["style"], "short-lines")

    def test_and_push_commits_then_pushes(self):
        write(self.code, {"src/app.py": "print('pushed')\n"})
        out = self.ok("commit", SLUG, "files", "src/app.py", "message", "Pushed", "and-push", "yes")
        self.assertTrue(out["pushed"]["wrote"])
        self.assertEqual(git(self.remote, "rev-parse", f"feat/{SLUG}"), git(self.code, "rev-parse", "HEAD"))
        self.assertIn(f"{names.COMMAND_PREFIX}ship open-pr {SLUG}", out["ending"])
        again = self.ok("commit", SLUG, "and-push", "yes")
        self.assertFalse(again["wrote"])
        self.assertIn("Nothing to push", again["text"])


class Beside(Inside):
    beside = True


class Skill(unittest.TestCase):
    def test_ship_offers_no_commit_or_push(self):
        self.assertNotIn("commit", ship_git.WORDS)
        self.assertNotIn("push", ship_git.WORDS)
        self.assertEqual({row.word for row in words.rows("ship")} & {"commit", "push"}, set())
        self.assertEqual(sorted(path.name for path in (SHIP / "references").iterdir()),
                         ["boards.md", "branch.md", "merge.md", "pr.md", "release.md"])  # boards.md: alpha.45
        ship = (SHIP / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"`{names.COMMAND_PREFIX}commit and-push`", ship)
        self.assertNotIn("| `commit`", ship)
        with self.assertRaises(Exception) as caught:
            ship_git.ship_word(V2, ["commit", SLUG])
        self.assertIn("ship takes a word", str(caught.exception))
        # The commit skill holds the commit reference now.
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"name: {names.SKILL_PREFIX}commit\n", text)
        self.assertIn("| `and-push` | `references/commit.md` |", text)
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()), ["commit.md"])
        reference = (SKILL / "references" / "commit.md").read_text(encoding="utf-8")
        for needle in ("A commit needs no spec", "`main`, `master`, `develop`", "spec branch", "`Style:`",
                       "`house`", "Work item: <id>", "never forced"):
            self.assertIn(needle, reference)
        self.assertIsNone(words.skill("commit").arrives)
        self.assertEqual(words.one_x("/crav1-finalize-commit", SLUG), f"{names.COMMAND_PREFIX}commit {SLUG}")


if __name__ == "__main__":
    unittest.main()
