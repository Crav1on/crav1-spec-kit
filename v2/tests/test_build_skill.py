"""The build skill (2.0.0-alpha.23; decision N, C086, C091, C093, C094, C096, C098).

A decision tree on the first word that loads one reference. The walk never builds a task in its own chat: one
fresh worker per task, one status line per task, never compacting.
"""

from __future__ import annotations

import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from support import V2, remove, temp_dir

from crav1_2 import names
from test_install import run
from test_ship_skill import kit_lint

SKILL = V2 / "skills" / f"{names.SKILL_PREFIX}build"
# 2.0.0-alpha.28: the final words; fix-item and fix-bug moved here from verify.
WORDS = ["build-task", "build-branch", "launch-build", "launch-result", "fix-item", "fix-bug", "build-change"]
# 2.0.0-alpha.37: the one shared root-cause page, read only when a word's reference sends the walk there.
# 2.0.0-alpha.38: the guided and host-setup pages, read only when build next or the task card names one.
SHARED = ["root-cause.md", "guided.md", "host-setup.md"]
REFERENCES = sorted([f"{word}.md" for word in WORDS] + SHARED)
WORKER = f"{names.SKILL_PREFIX}build-task-agent"


def texts() -> dict[str, str]:
    files = {"SKILL.md": (SKILL / "SKILL.md").read_text(encoding="utf-8")}
    for path in sorted((SKILL / "references").iterdir()):
        files[f"references/{path.name}"] = path.read_text(encoding="utf-8")
    return files


def negated(text: str, at: int) -> bool:
    """The words just before a match say never, not or nothing."""
    return bool(re.search(r"\b(never|not|nothing|no)\b[^.\n]*$", text[max(0, at - 60):at], re.IGNORECASE))


class SkillText(unittest.TestCase):
    def test_the_tree_names_every_reference_and_only_those(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"name: {names.SKILL_PREFIX}build\n", text)
        named = sorted(set(re.findall(r"`references/([\w-]+\.md)`", text)))
        present = sorted(path.name for path in (SKILL / "references").iterdir())
        self.assertEqual(named, REFERENCES, "a reference the tree names is missing, or one is not named")
        self.assertEqual(present, REFERENCES)
        for word in WORDS:
            self.assertIn(f"| `{word}` | `references/{word}.md` |", text)
        self.assertIn("Any other word, or none: run `python -X utf8 -m crav1_2 words card build plain`", text)
        self.assertIn("Do not ask which word it was.", text)
        self.assertIn("`seen-in-ci`", text)
        self.assertIn(f"`{names.COMMAND_PREFIX}build <word> <slug> [branch|task|range]`", text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])

    def test_sizes_and_the_load_size_check(self):
        lint = kit_lint()
        for name in REFERENCES:
            size = (SKILL / "references" / name).stat().st_size
            self.assertLessEqual(size, 6 * 1024, name)
            self.assertLessEqual(size, lint.REF_MAX, name)
        files = lint.read_first_files(str(SKILL))
        self.assertEqual(files, ["SKILL.md"])  # the tree reads one reference, only for its word
        self.assertLessEqual(sum((SKILL / name).stat().st_size for name in files), lint.READ_FIRST_MAX)
        self.assertLessEqual(sum((SKILL / name).stat().st_size for name in files) + 6 * 1024, 15 * 1024)

    def test_no_literal_folder_no_links_no_next_line_no_tool_calls(self):
        for name, text in texts().items():
            with self.subTest(file=name):
                self.assertNotIn(names.DEFAULT_PROJECT_DIR, text)
                self.assertNotRegex(text, r"\]\((?!https?:)[^)]+\)")
                self.assertNotRegex(text, r"(?m)^Next:")
                self.assertNotRegex(text, r"`(?:git|gh|az|crav1-run) ")
                self.assertNotIn("--squash", text)
                self.assertNotIn("agents/", text)  # the walk never reads the worker's file
        self.assertIn(names.PROJECT_DIR_TOKEN, texts()["SKILL.md"])

    def test_the_walk_never_builds_a_task_itself(self):
        files = texts()
        top = files["SKILL.md"]
        self.assertIn("**The walk never builds a task in its own chat.**", top)
        self.assertIn(f"`{WORKER}` worker", top)
        self.assertIn("one fresh worker per task", top)
        self.assertIn("keeps one line per task", top)
        self.assertIn("No sub-agents here.", top)
        self.assertIn("build nothing, and offer `launch-build`", top)
        for name in ("references/build-task.md", "references/build-branch.md"):
            text = files[name]
            with self.subTest(file=name):
                self.assertIn(f"`{WORKER}` worker", text)
                self.assertIn("fresh", text)
                self.assertIn("`build handover show <slug> <T>`", text)
        self.assertIn("Never build a task in this chat. Never run two tasks in one worker.",
                      files["references/build-branch.md"])
        self.assertIn("Do not build in this chat", files["references/build-task.md"])
        # Nothing tells the walk to build, implement or run the tasks itself, or several in one chat.
        bad = re.compile(r"(implement|build|code) (the|each|every) task (yourself|here|in this chat)|"
                         r"(run|build) (all|the) tasks in (one|this|the same) chat|in the same chat", re.IGNORECASE)
        for name, text in files.items():
            for found in bad.finditer(text):
                self.assertTrue(negated(text, found.start()), f"{name}: {found.group(0)}")

    def test_never_compact(self):
        for name, text in texts().items():
            for found in re.finditer(r"compact\w*|summari[sz]\w*", text, re.IGNORECASE):
                with self.subTest(file=name, at=found.start()):
                    self.assertTrue(negated(text, found.start()), f"{name}: {found.group(0)}")
        self.assertIn("Never compact.", texts()["SKILL.md"])
        self.assertIn("say that nothing is compacted", texts()["references/build-branch.md"])

    def test_each_word_follows_the_plan(self):
        files = texts()
        task = files["references/build-task.md"]
        for needle in ("`build next <slug> task <T>`", "`claim take <slug> branch <name> tasks <T>`",
                       "`build live <slug> <T> approve yes`", "dry run", "`build tick`",
                       "ticks what is still unticked as the safety net", f"`{kit_names.COMMAND_PREFIX}commit and-push`",
                       f"`{kit_names.COMMAND_PREFIX}ship open-pr`", "below the floor"):
            self.assertIn(needle.replace(f"{kit_names.COMMAND_PREFIX}", names.COMMAND_PREFIX), task)
        branch = files["references/build-branch.md"]
        for needle in ("Build every open task on <branch>, in this order?", "`build next <slug> branch <name>` again",
                       "Resume.", "`build result <slug> branch <name> no-run`",
                       # 2.0.0-alpha.38: the build verifies itself with no card, then push and pull request.
                       "`verify after-build <slug> branch <name>`", "Do not ask a card", "Never open a draft",
                       "Do not open, merge or edit their "
                       "pull request", "Another branch's tasks are never built here", "`Waiting:`", "Never merges",
                       "`build split <slug> <T> into", "needs_yes", "needs_fix", "needs_ready", "needs_dependency",
                       "permission_refused", "blocked", "failed", "overrun"):
            self.assertIn(needle, branch)
        launch = files["references/launch-build.md"]
        for needle in ("the default path is the walk here", "120 minutes", "`claim list <slug>`",
                       "running in the background", "the next item can start", "Do not poll"):
            self.assertIn(needle, launch)
        result = files["references/launch-result.md"]
        for needle in ("`build status <slug> [branch <name>]`", "`build result <slug> [branch <name>]`",
                       "two lines", "`build tick <slug>`", "`build launch <slug> branch <name>` again"):
            self.assertIn(needle, result)
        # fix-item and fix-bug (2.0.0-alpha.28) route over the verify fix and bug reads only.
        fix = files["references/fix-item.md"]
        # 2.0.0-alpha.37: one fix word for verify gaps and nominations, and the settled rule text.
        for needle in ("`verify fix <slug> [<T>|<NM-xxxx>]`", "the smallest change that removes the confirmed cause",
                       "never weakens the failing check", "quotes the failure", "repository tests", "base branch",
                       "One item per worker and per turn", "One fresh worker per item", "the open nominations, "
                       "oldest first", "`references/root-cause.md`", "shared close-check (2.0.0-alpha.38)"):
            self.assertIn(needle, fix)
        self.assertNotIn("smallest fix only", fix.casefold())
        change = files["references/build-change.md"]
        for needle in ("`build change <slug> \"<change>\"`", "one-sentence spec", "`spec new-spec`",
                       "**Yes, do it (Recommended)**", "`build-task <slug> <T>`", "one fresh worker"):
            self.assertIn(needle, change)
        bug = files["references/fix-bug.md"]
        for needle in ("never go hunting", "options-only question", "`Bug`, `Seen`, `Breaks`, `Lane`, `Why`",
                       "**Specify**", "**Plan**", "**Build**", "**CI check**", "Do not start the lane",
                       "write nothing", "`seen-in-ci`", "`ci`", "`references/root-cause.md`", "meeting"):
            self.assertIn(needle, bug)
        self.assertNotIn("Start nothing", bug)  # 2.0.0-alpha.37: the build lane goes on to the root cause
        cause = files["references/root-cause.md"]
        for needle in ("never reaches the fix options", "Reproduce it, or cite the evidence",
                       "Name the cause in one line", "**Full (Recommended)**", "**Now**", "**In steps**",
                       "full test \"<the regression test>\"", "shared close-check (2.0.0-alpha.38)",
                       "both verified and merged", "`fix-bug`", "`fix-item`", "pull request review",
                       "review finding that is a bug", "meeting"):
            self.assertIn(needle, cause)

    def test_help_names_the_skill_and_the_words(self):
        text = (V2 / "skills" / f"{names.SKILL_PREFIX}help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"`{names.COMMAND_PREFIX}build`", text)
        self.assertIn(f"`{WORKER}`", text)
        self.assertIn("`build live <slug> <T> mark|approve`", text)
        self.assertIn("`claim take|release|prune|list <slug>`", text)


class Install(unittest.TestCase):
    def setUp(self):
        self.home = temp_dir()
        self.addCleanup(lambda: remove(self.home))

    def test_installed_for_cursor_and_claude_with_the_token_filled(self):
        done = run(self.home, "install")
        self.assertEqual(done.returncode, 0, done.stderr)
        json.loads(done.stdout)
        skill = f"{names.SKILL_PREFIX}build"
        for rel in ["SKILL.md", *(f"references/{name}" for name in REFERENCES)]:
            claude = self.home / names.CLAUDE_SKILLS / skill / rel
            cursor = self.home / names.CURSOR_PLUGIN / "skills" / skill / rel
            with self.subTest(file=rel):
                self.assertEqual(claude.read_bytes(), cursor.read_bytes())
                installed = claude.read_text(encoding="utf-8")
                self.assertNotIn(names.PROJECT_DIR_TOKEN, installed)
                self.assertEqual(installed, names.fill((SKILL / rel).read_text(encoding="utf-8")))
        self.assertIn(f"~/{names.PROJECT_DIR}/engine", (self.home / names.CLAUDE_SKILLS / skill / "SKILL.md")
                      .read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
