"""The words table (2.0.0-alpha.27): one table for every skill, word, card and ending."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

from support import V2

from crav1_2 import cards, names, words
from crav1_2.errors import EngineError

SKILLS = V2 / "skills"
# A word is a hyphenated multi-word name (2.0.0-alpha.47, 3.1): two or more lowercase words, digits allowed. One
# hyphen at least, so a word is never misread as prose.
_WORD = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)+$")
# The names 2.0.0-alpha.47 restored, and the shortened ones they replace (no alias).
RESTORED = {"what-do-we-know": ("where-we-stand", "report-feature-short", "report-feature-full",
                                "report-change-short", "report-change-full", "report-build-short",
                                "report-build-full"),
            "misc": ("move-from-1x",)}
REPLACED = {"what-do-we-know": ("where-stand", "report-feature", "report-change", "report-build"),
            "misc": ("move-from",)}


# The spec lifecycle words (2.0.0-alpha.32): one reference, references/lifecycle.md.
LIFECYCLE = ("park-spec", "resume-spec", "retire-spec", "merge-specs", "convert-spec", "split-steps")


def skill_md_words(text: str) -> set[str]:
    """The first-column words of the words table in a SKILL.md (`## Words` or `## First word`)."""
    found: set[str] = set()
    section = re.search(r"^## (?:Words|First word)\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not section:
        return found
    for line in section.group(1).splitlines():
        if not line.startswith("|") or set(line) <= set("|- "):
            continue
        first = line.split("|")[1]
        for code in re.findall(r"`([^`]+)`", first):
            token = code.split()[0]
            if not token.startswith(("/", "<", "(")):
                found.add(token)
    return found


def run(*args):
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], text=True, capture_output=True,
                          env=env, timeout=120, cwd=V2)


class WordsTableTest(unittest.TestCase):
    def test_the_roster_is_thirteen_skills(self):
        self.assertEqual(words.SKILL_NAMES, ("add-to-sot", "spec", "walk", "design", "build", "verify", "ship",
                                             "commit", "review", "review-pr", "what-do-we-know", "help", "misc"))
        # 2.0.0-alpha.28: every word is final; ship commit and push moved to the commit skill.
        self.assertEqual([row for row in words.WORDS if not row.final], [])
        self.assertEqual([row.word for row in words.rows("ship")],
                         ["new-branch", "catch-up", "open-pr", "release-pr", "merge-pr", "tidy-up",
                          "show-promotion", "sync-boards"])  # sync-boards: 2.0.0-alpha.45
        self.assertEqual([row.word for row in words.rows("commit")], ["and-push"])
        self.assertTrue(all(row.skill in words.SKILL_NAMES for row in words.WORDS))
        # No skill prefix is spelled in words.py (the commands come from names.command). The 1.x map is the one
        # exception: its keys are the 1.x commands themselves, which from the swap-over share the final prefix.
        # 2.0.0-alpha.49: told apart by what the string is, a key of the 1.x maps, never by the prefix alone.
        import ast  # noqa: PLC0415

        one_x = set(words.ONE_X) | set(words.ONE_X_ELSEWHERE)
        self.assertTrue(one_x)
        spelled = {node.value for node in ast.walk(ast.parse((V2 / "crav1_2" / "words.py").read_text(encoding="utf-8")))
                   if isinstance(node, ast.Constant) and isinstance(node.value, str) and names.SKILL_PREFIX in node.value}
        self.assertEqual(spelled - one_x, set(), "a skill prefix spelled outside the 1.x map")
        self.assertTrue(all(key.startswith("/crav1-") for key in one_x), "the 1.x map holds 1.x commands only")

    def test_split_rule_and_the_edit_task_example(self):
        # 2.0.0-alpha.49 (3.2): user words live in this table, engine sub-words in the CLI usage text.
        self.assertIn("live in this table. The engine sub-words a skill word runs", words.__doc__)
        self.assertIn("``cli._usage``", words.__doc__)
        readme = (V2 / "README.md").read_text(encoding="utf-8")
        self.assertIn("the engine sub-words they run (`report <what> short|full <target>`, `import-1x`) live in the "
                      "engine's usage text (`crav1_2/cli.py`)", readme)
        for engine_word in ("report", "import-1x"):
            self.assertNotIn(engine_word, {row.word for row in words.WORDS})
        # 3.20: a new `after` replaces the task's waits, so the example names every wait.
        edit = (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "edit-task.md").read_text(encoding="utf-8")
        self.assertIn('"T3 waits on T1 and T2": `after T1 T2`', edit)
        self.assertNotIn("waits on T1 too", edit)

    def test_every_skill_md_word_is_in_the_table(self):
        checked = 0
        for folder in sorted(SKILLS.iterdir()):
            name = folder.name[len(names.SKILL_PREFIX):]
            self.assertIn(name, words.shipped(), f"{folder.name} is not a skill of the words table")
            listed = skill_md_words((folder / "SKILL.md").read_text(encoding="utf-8"))
            table = {row.word for row in words.rows(name)}
            options = {option for row in words.rows(name) for option in row.options}
            with self.subTest(skill=name):
                self.assertEqual(listed - table - options, set(), f"{folder.name}: SKILL.md words not in the table")
                built = {row.word for row in words.rows(name, built_only=True)}
                self.assertEqual(built - listed, set(), f"{folder.name}: built words its SKILL.md does not list")
            checked += 1
        self.assertEqual(checked, 13)  # commit ships from 2.0.0-alpha.28, review from 2.0.0-alpha.33

    def test_the_skill_folders_are_the_shipped_roster(self):
        folders = sorted(path.name for path in SKILLS.iterdir() if path.is_dir())
        self.assertEqual(folders, sorted(names.SKILL_PREFIX + name for name in words.shipped()))
        self.assertEqual(len(folders), 13)
        self.assertEqual([row.name for row in words.SKILLS if row.arrives], [])
        for name in words.shipped():
            if name == "help":
                continue
            text = (SKILLS / (names.SKILL_PREFIX + name) / "SKILL.md").read_text(encoding="utf-8")
            with self.subTest(skill=name):
                self.assertIn(f"`python -X utf8 -m crav1_2 words card {name} plain`", text)
                if words.rows(name):
                    # A word already in the invocation answers its question; the skill does not ask for it.
                    self.assertIn("Do not ask", text)

    def test_help_lists_the_table(self):
        text = (SKILLS / (names.SKILL_PREFIX + "help") / "SKILL.md").read_text(encoding="utf-8")
        block = text.split("<!-- words list: start -->\n", 1)[1].split("<!-- words list: end -->", 1)[0]
        self.assertEqual(block, words.list_text())

    def test_words_are_hyphenated_multi_word_names(self):
        for row in words.WORDS:  # no exemption since 2.0.0-alpha.28
            with self.subTest(skill=row.skill, word=row.word):
                self.assertRegex(row.word, _WORD)
        for bad in ("guide", "move-", "-from", "Move-from", "1x-move", "move from"):
            self.assertNotRegex(bad, _WORD)
        self.assertRegex("move-from-1x", _WORD)

    def test_restored_readable_words(self):
        # 2.0.0-alpha.47 (3.1): the nine briefed names are back, with no argument where one was folded in.
        for name, restored in RESTORED.items():
            listed = {row.word: row for row in words.rows(name)}
            for text in restored:
                with self.subTest(word=text):
                    self.assertIn(text, listed)
                    self.assertTrue(listed[text].built)
                    self.assertNotIn("short|full", listed[text].args)
            for text in REPLACED[name]:
                self.assertNotIn(text, listed, f"{text} is gone, with no alias")
        self.assertEqual(words.word("misc", "move-from-1x").args, "")
        self.assertEqual(words.word("misc", "move-from-1x").engine, "import-1x [with-designs] [yes]")
        self.assertEqual(words.word("what-do-we-know", "where-we-stand").engine,
                         "known read <slug> lens where-we-stand")
        self.assertEqual(words.word("what-do-we-know", "report-change-full").engine, "report change full <change>")
        self.assertNotIn("short", words.REPORT_OPTIONS)
        self.assertNotIn("full", words.REPORT_OPTIONS)
        self.assertEqual({row.word for row in words.rows("what-do-we-know") if row.word.startswith("report-playbook")},
                         {"report-playbook-short", "report-playbook-full"})
        # The skill text and the help list name the new words, never the old ones.
        listing = words.list_text() + "".join(
            (SKILLS / (names.SKILL_PREFIX + name) / "SKILL.md").read_text(encoding="utf-8") for name in RESTORED)
        for text in ("`where-stand", "`move-from 1x", "`move-from`", "`report-feature <", "`report-change <",
                     "`report-build <"):
            self.assertNotIn(text, listing)
        self.assertIn("`move-from-1x`", listing)
        self.assertIn("`where-we-stand <slug>`", listing)

    def test_words_unique_per_skill(self):
        for name in words.SKILL_NAMES:
            listed = [row.word for row in words.rows(name)]
            self.assertEqual(len(listed), len(set(listed)), name)
            options = [option for row in words.rows(name) for option in row.options]
            self.assertFalse(set(listed) & set(options), f"{name}: an option word is also a word")

    def test_no_word_card_comes_from_the_table(self):
        card = cards.no_word_card("walk")
        self.assertEqual(card, words.card_text("walk"))
        for row in words.rows("walk", built_only=True):
            self.assertIn(f"`{row.word}", card)
        spec = cards.no_word_card("spec")
        self.assertIn("link-notes", spec)
        self.assertIn("`new-spec <slug>`", spec)  # built in 2.0.0-alpha.31
        self.assertIn("`and-push [<slug>]`", cards.no_word_card("commit"))
        self.assertIn("`check-architecture [<target>]`", cards.no_word_card("review"))  # built in 2.0.0-alpha.33
        shown = run("words", "card", "misc", "plain")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertEqual(shown.stdout, words.card_text("misc"))
        listed = run("words", "list", "plain")
        self.assertEqual(listed.stdout, words.list_text())
        bad = run("words", "card", "nothing")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("Refused: no skill is named nothing", bad.stderr)

    def test_run_next_names_only_built_words(self):
        out = json.loads(run("words", "run-next", "walk", "ready-check", "demo").stdout)
        self.assertEqual(out["command"], names.command("walk") + " ready-check demo")
        # One short reason on its own line, then the command alone in its code span.
        self.assertEqual(out["ending"], "Run next:\n" + words.word("walk", "ready-check").description + "\n`"
                         + names.command("walk") + " ready-check demo`\n")
        # Every word is built since 2.0.0-alpha.31 (new-spec was the last), and every skill ships since alpha.33 (review
        # was the last); a skill that has not arrived is still refused.
        later_skill = words.Skill("later", "Later.", arrives="2.0.0-alpha.99")
        with mock.patch.object(words, "SKILLS", words.SKILLS + (later_skill,)):
            with self.assertRaises(EngineError) as later:
                words.command("later")
            self.assertIn("arrives in 2.0.0-alpha.99", later.exception.message)
        self.assertEqual(words.command("review", "check-plan", "demo"), names.command("review") + " check-plan demo")
        with mock.patch.object(words, "WORDS", words.WORDS + (words._row("spec", "later-word", "", (), "Later.", "",
                                                                          None),)):
            with self.assertRaises(EngineError) as caught:
                words.command("spec", "later-word")
            self.assertIn("not built yet", caught.exception.message)
        self.assertEqual(words.one_x("/crav1-tasks-ready-to-build", "demo"), names.command("walk") + " ready-check demo")
        self.assertEqual(words.one_x("crav1-tighten-spec", "demo"), names.command("spec") + " demo")
        self.assertEqual(words.built_to_final("starter"), names.command("add-to-sot") + " import-repo")
        for old, (skill, word) in words.BUILT_TO_FINAL.items():
            with self.subTest(old=old):
                self.assertIn(skill, words.shipped())
                if word is not None:
                    self.assertTrue(words.word(skill, word).built)
        for old, (skill, word) in words.ONE_X.items():
            with self.subTest(old=old):
                self.assertTrue(words.one_x(old).startswith(names.command(skill)))

    def test_no_engine_string_names_a_1x_command(self):
        # Only the 1.x map itself, the read-only 1.x paths and the slice parser's own constants spell one.
        allowed = {"names.py": ("LEGACY_",), "words.py": ('    "/crav1-',), "slice_read.py": ("_JUMP_OPEN",),
                   "paths.py": ("OLD_SETTINGS",)}
        one_x = re.compile(r"/crav1-(?!2-)[a-z]")
        found = []
        for path in sorted((V2 / "crav1_2").rglob("*.py")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if not one_x.search(line) or line.strip().startswith("#"):
                    continue
                if any(line.startswith(mark) or mark in line for mark in allowed.get(path.name, ())):
                    continue
                found.append(f"{path.name}:{number}")
        self.assertEqual(found, [])
        # A command word the engine prints names a shipped skill and, when one follows, one of its built words.
        prefixed = re.compile(r"\{COMMAND_PREFIX\}([a-z-]+)(?: ([a-z][a-z-]*))?")
        for path in sorted((V2 / "crav1_2").rglob("*.py")):
            for skill, word in prefixed.findall(path.read_text(encoding="utf-8")):
                with self.subTest(file=path.name, skill=skill, word=word):
                    self.assertIn(skill, words.shipped())
                    if word:
                        self.assertTrue(words.word(skill, word).built)

    def test_show_sot_writes_nothing_with_views_on(self):
        from support import note_event, remove, snapshot, temp_dir  # noqa: PLC0415
        from crav1_2.repo import append_events, init_repo  # noqa: PLC0415
        from crav1_2.view_run import views_on  # noqa: PLC0415

        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
        init_repo(root)
        append_events(root, [note_event(1)])
        env = {**os.environ, "PYTHONPATH": str(V2)}
        shown = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "view"], cwd=root, env=env,
                               capture_output=True, text=True, timeout=120)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertTrue(views_on(root))
        append_events(root, [note_event(2)])  # the views are behind the log now; a refresh would write them
        before = snapshot(root)
        for args in (["show-sot"], ["show-sot", "facts"], ["show-state"]):
            done = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=root, env=env,
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(snapshot(root), before, args)

    def test_reminder_text_is_exact(self):
        self.assertEqual(words.REMINDER, "A feature is the capability the product gains, and a spec is the "
                                         "document that describes it.")

    def test_spec_skill_words_in_table(self):
        """2.0.0-alpha.31: the spec skill's words are built, and its SKILL.md and references follow the table.
        2.0.0-alpha.32 adds the lifecycle words, which share one reference."""
        built = {row.word: row for row in words.rows("spec", built_only=True)}
        # 2.0.0-alpha.44 adds export-spec (decision 10), with its own reference.
        self.assertEqual(list(built), ["new-spec", "from-notes", "link-notes", "add-scenarios", *LIFECYCLE,
                                       "export-spec"])
        self.assertEqual(built["from-notes"].options, ("all-unread",))
        self.assertEqual(built["new-spec"].built, "2.0.0-alpha.31")
        self.assertEqual(built["new-spec"].engine, "spec new-spec <slug>")
        self.assertEqual(built["link-notes"].args, "[<slug>]")
        self.assertEqual(built["add-scenarios"].options, ("dry-run", "convert-all", "pick-some", "skip"))
        self.assertTrue(all(built[word].built == "2.0.0-alpha.32" for word in LIFECYCLE))
        folder = SKILLS / (names.SKILL_PREFIX + "spec")
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(skill_md_words(text), set(built))
        for word in built:
            ref = "lifecycle" if word in LIFECYCLE else word
            self.assertIn(f"`references/{ref}.md`", text)
            self.assertTrue((folder / "references" / f"{ref}.md").is_file(), word)
        lifecycle = (folder / "references" / "lifecycle.md").read_text(encoding="utf-8")
        for word in LIFECYCLE:
            self.assertIn(f"`{word} {built[word].args}`", lifecycle)
        self.assertEqual(sorted(path.name for path in (folder / "references").iterdir()),
                         ["add-scenarios.md", "export-spec.md", "from-notes.md", "lifecycle.md", "link-notes.md",
                          "new-spec.md"])
        export_ref = (folder / "references" / "export-spec.md").read_text(encoding="utf-8")
        for option in built["export-spec"].options:
            self.assertIn(f"`{option}`", export_ref)
        for option in built["add-scenarios"].options + built["link-notes"].options:
            self.assertIn(f"`{option}`", (folder / "references" / "add-scenarios.md").read_text(encoding="utf-8")
                          + (folder / "references" / "link-notes.md").read_text(encoding="utf-8"))
        # The verify fix offer that alpha.27 gated on the table now names the built word.
        self.assertEqual(words.command("spec", "new-spec", "partner-feed"), f"{names.COMMAND_PREFIX}spec new-spec "
                                                                            "partner-feed")
        self.assertIn("new-spec", words.card_text("spec"))
        self.assertNotIn(words.REMINDER, text + "".join(
            path.read_text(encoding="utf-8") for path in (folder / "references").iterdir()))


if __name__ == "__main__":
    unittest.main()
