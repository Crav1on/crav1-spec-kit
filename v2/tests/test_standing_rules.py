"""The always-on rule and its full text (C001): install writes the short standing rules for Cursor and Claude Code,
filled with the real content root and project folder, and copies the full text beside the engine, where the help
words read it. The rule says that specs are the source of truth, that the layout always includes the system notes,
what the folder shape is, and that instructions, skills and specs are kept apart; install refuses a rule that holds a
spec or grows past the short form. Synthetic data only."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import unittest

from support import V2, temp_dir
from test_cli import run as engine
from test_install import INSTALL, run

from crav1_2 import names

# The full 2.0 paths the rule names, spelled out for the default content root (the strict path check).
SPEC_FOLDER = "`crav1/specs/<slug>/`"
SYSTEM_NOTES = "`crav1/sot/system/`"
FULL_TEXT = V2 / names.STANDING_RULES


def _installer():
    spec = importlib.util.spec_from_file_location("kit_install_for_rules", INSTALL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Installed(unittest.TestCase):
    """The rule as a user receives it: from the real install, at the paths each host loads in every session."""

    @classmethod
    def setUpClass(cls):
        cls.home = temp_dir()
        done = run(cls.home, "install")
        assert done.returncode == 0, done.stderr
        cls.claude = (cls.home / names.CLAUDE_RULE).read_text(encoding="utf-8")
        cls.cursor = (cls.home / names.CURSOR_RULE).read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.home, ignore_errors=True)

    def test_both_hosts_load_the_same_rule_in_every_session(self):
        self.assertEqual(names.CLAUDE_RULE, f".claude/rules/{names.PLUGIN_ID}.md")
        self.assertEqual(names.CURSOR_RULE, f"{names.CURSOR_PLUGIN}/rules/{names.PLUGIN_ID}.mdc")
        head, body = self.cursor[4:].split("\n---\n", 1)
        self.assertTrue(self.cursor.startswith("---\n"))
        self.assertIn("alwaysApply: true", head.splitlines())
        self.assertEqual(body.lstrip("\n"), self.claude)
        self.assertFalse(self.claude.startswith("---"))
        self.assertNotIn("{{", self.claude)
        # The user's own Claude Code instructions file is never written.
        self.assertFalse((self.home / ".claude" / "CLAUDE.md").exists())
        record = json.loads((self.home / names.INSTALL_RECORD).read_text(encoding="utf-8"))
        self.assertIn(names.CLAUDE_RULE, record["files"])
        self.assertIn(names.CURSOR_RULE, record["files"])

    def test_the_rule_says_specs_are_the_source_of_truth_with_the_full_path(self):
        self.assertIn("Specs, not chat history, are the source of truth.", self.claude)
        self.assertIn(f"Change work lives in its spec folder, `{names.SPECS_DIR}/<slug>/`.", self.claude)
        if names.CONTENT_ROOT == names.DEFAULT_CONTENT_ROOT:
            self.assertIn(SPEC_FOLDER, self.claude)
        self.assertIn("A 1.x spec is still read, and never written.", self.claude)

    def test_the_rule_says_the_layout_always_includes_the_system_notes(self):
        self.assertIn(f"The layout always includes the system notes, `{names.SYSTEM_DIR}/`.", self.claude)
        if names.CONTENT_ROOT == names.DEFAULT_CONTENT_ROOT:
            self.assertIn(SYSTEM_NOTES, self.claude)
        self.assertIn("the landscape, the glossary and a repo's read state live in the skills that write them",
                      self.claude)

    def test_the_rule_names_the_folder_shape_and_its_lint(self):
        parts = ", ".join(f"`{part}/`" for part in names.CONTENT_PARTS[:-1]) + f" and `{names.CONTENT_PARTS[-1]}/`"
        self.assertIn(f"The visible kit root is `{names.CONTENT_ROOT}/`, with {parts} only.", self.claude)
        self.assertIn(f"Machine state is in `{names.PROJECT_DIR}/`.", self.claude)
        self.assertIn("`python -X utf8 -m crav1_2 lint` flags any other folder.", self.claude)

    def test_the_rule_keeps_instructions_skills_and_specs_apart(self):
        self.assertIn("Instructions, skills and specs are kept apart.", self.claude)
        self.assertIn("Never put a whole spec in always-on instructions", self.claude)
        template = (V2 / names.ENGINE_PACKAGE / "templates" / "spec.md").read_text(encoding="utf-8")
        for line in template.splitlines():
            if line.startswith(("#", "Status: ", "Given ", "When ", "Then ")):
                with self.subTest(line=line):
                    self.assertNotIn(line, self.claude.splitlines())
        self.assertEqual([line for line in self.claude.splitlines() if line.startswith("#")],
                         ["# Kit 2.0 standing rules"])

    def test_the_rule_is_short_and_points_to_the_full_text(self):
        lines = self.claude.splitlines()
        installer = _installer()
        self.assertLessEqual(len(lines), installer.RULE_MAX_LINES)
        full = FULL_TEXT.read_text(encoding="utf-8")
        self.assertGreater(len(full), 2 * len(self.claude))
        where = f"~/{names.ENGINE_HOME}/{names.STANDING_RULES}"
        self.assertIn(f"The full text, with the detail, is `{where}`.", self.claude)
        self.assertIn("ask-kit", self.claude)
        installed = self.home / names.ENGINE_HOME / names.STANDING_RULES
        self.assertEqual(installed.read_text(encoding="utf-8"), full)

    def test_uninstall_removes_the_rule(self):
        home = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(home, ignore_errors=True))
        self.assertEqual(run(home, "install").returncode, 0)
        done = run(home, "uninstall")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse((home / names.CLAUDE_RULE).exists())
        self.assertFalse((home / names.CURSOR_RULE).exists())


class FilledWithTheRealRoot(unittest.TestCase):
    def test_the_tokens_follow_the_content_root_and_project_folder(self):
        home = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(home, ignore_errors=True))
        env = {**os.environ, names.TEST_OVERRIDE: ".kit-scratch", names.CONTENT_ROOT_OVERRIDE: "kit-scratch-content"}
        done = subprocess.run([sys.executable, "-X", "utf8", str(INSTALL), "--home", str(home), "install"],
                              text=True, capture_output=True, env=env, timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr)
        text = (home / names.CLAUDE_RULE).read_text(encoding="utf-8")
        self.assertIn("`kit-scratch-content/specs/<slug>/`", text)
        self.assertIn("`kit-scratch-content/sot/system/`", text)
        self.assertIn("`.kit-scratch/`", text)
        self.assertIn("`~/.kit-scratch/engine/docs/standing-rules.md`", text)
        self.assertNotIn(SPEC_FOLDER, text)
        self.assertNotIn("{{", text)


class Refused(unittest.TestCase):
    """Install refuses a rule that holds a spec or outgrows the short form, and writes nothing."""

    def kit(self, body: str):
        root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        rule = root / names.ALWAYS_ON_SOURCE
        rule.parent.mkdir(parents=True)
        rule.write_text("---\nalwaysApply: true\n---\n\n" + body, encoding="utf-8")
        template = root / names.ENGINE_PACKAGE / "templates" / "spec.md"
        template.parent.mkdir(parents=True)
        shutil.copyfile(V2 / names.ENGINE_PACKAGE / "templates" / "spec.md", template)
        return root

    def test_a_rule_with_a_whole_spec_is_refused(self):
        installer = _installer()
        spec = (V2 / names.ENGINE_PACKAGE / "templates" / "spec.md").read_text(encoding="utf-8")
        for body in (spec, "# Rules\n\n## Acceptance checks\n\n- one\n",
                     "# Rules\n\n### AC1: A person signs in\nGiven an account\n"):
            with self.subTest(body=body[:30]), self.assertRaises(SystemExit) as caught:
                installer.always_on(self.kit(body))
            self.assertIn("never put a spec in always-on instructions", str(caught.exception))

    def test_a_long_rule_is_refused(self):
        installer = _installer()
        body = "# Rules\n\n" + "".join(f"- rule {n}\n" for n in range(installer.RULE_MAX_LINES))
        with self.assertRaises(SystemExit) as caught:
            installer.always_on(self.kit(body))
        self.assertIn("the short form keeps to", str(caught.exception))

    def test_the_kit_rule_passes(self):
        installer = _installer()
        written = dict(installer.always_on(V2))
        self.assertEqual(set(written), {names.CLAUDE_RULE, names.CURSOR_RULE})


class FullText(unittest.TestCase):
    def test_the_full_text_holds_each_short_rule(self):
        full = FULL_TEXT.read_text(encoding="utf-8")
        for words in ("Specs, not chat history, are the source of truth.", SPEC_FOLDER, SYSTEM_NOTES,
                      "A 1.x spec folder is still read", "## Instructions, skills and specs are kept apart",
                      "Never put a whole spec in always-on instructions.", "## The folder shape",
                      "`python -X utf8 -m crav1_2 lint` runs the folder lint",
                      "Claude Code into your user rules folder, `~/.claude/rules/`",
                      "for Cursor into the kit plugin's `rules/` folder",
                      f"installed beside the engine as `{names.STANDING_RULES}`"):
            with self.subTest(words=words):
                self.assertIn(words, full)
        self.assertNotIn(names.STANDING_RULES.rsplit("/", 1)[-1], names.DOCS_SKIPPED)

    def test_ask_kit_quotes_the_full_text(self):
        project = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(project, ignore_errors=True))
        done = engine(project, "guide", "ask", "whole", "spec", "always-on", "instructions", "plain")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(names.STANDING_RULES, done.stdout)
        self.assertIn("Never put a whole spec in always-on instructions.", done.stdout)

    def test_the_spec_skill_says_specs_are_the_source_of_truth(self):
        text = (V2 / "skills" / f"{names.SKILL_PREFIX}spec" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Specs, not chat history, are the source of truth: change work lives in its spec folder, "
                      "`crav1/specs/<slug>/`.", text)


def _skill(name: str, rel: str = "SKILL.md") -> str:
    return (V2 / "skills" / f"{names.SKILL_PREFIX}{name}" / rel).read_text(encoding="utf-8")


class WritingRules(unittest.TestCase):
    """The system picture, landscape, glossary and read-state rules live in the skills that write them: each one is
    in the reference its skill routes the writing word to."""

    ROUTES = (
        ("add-to-sot", "| `system-picture` | `references/system-picture.md` |", "references/system-picture.md",
         ("When the page already exists, read it first and send the whole picture: the parts and links already "
          "there, plus what is new. Do not drop a part the user did not take out.",
          "It lives in one page, `crav1/sot/system/picture.md`, and nothing else writes there.")),
        ("spec", "| `from-notes [<notes>] [repos <name>...]` | `references/from-notes.md` |", "references/from-notes.md",
         ("That page is the landscape, `crav1/sot/system/landscape.md`: the bundle's inputs, repos, features and "
          "assumptions, written through the system notes' one writer; a hand-written `## Confirmed` section in it "
          "stays as it is.",)),
        ("what-do-we-know", "| `research-terms [<terms>]` |", "references/glossary.md",
         ("A missing glossary page is written on the first yes, through the system notes' one writer, and a row "
          "whose meaning a source states is never rewritten.",
          "A meaning no source states is marked **to be researched**.")),
        ("add-to-sot", "| `import-changes` | `references/import-changes.md`", "references/import-changes.md",
         ("how far the source is read, the 1.x `Synced at` line, is the `scan.done` events in the log",
          "never rewrites an earlier one", "No `Synced at` line is written in a spec, a note or the repos page.")),
        ("add-to-sot", "| `import-repo` | `references/import-repo.md`", "references/import-repo.md",
         ("records the repo's starting position as one `scan.done`, the 2.0 form of a 1.x `Synced at` line",
          "No `Synced at` line is written.")),
    )

    def test_each_writing_rule_is_where_the_writing_skill_reaches_it(self):
        for skill, route, rel, rules in self.ROUTES:
            with self.subTest(skill=skill, rel=rel):
                self.assertIn(route, _skill(skill))
                text = _skill(skill, rel)
                for rule in rules:
                    self.assertIn(rule, text)

    def test_the_glossary_page_is_written_when_missing_and_a_stated_row_stays(self):
        from crav1_2 import glossary  # noqa: PLC0415
        from crav1_2.repo import init_repo  # noqa: PLC0415

        project = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(project, ignore_errors=True))
        init_repo(project)
        self.assertFalse((project / glossary.GLOSSARY).exists())
        page, changed = glossary.write_rows(project, [{"term": "Cutoff", "meaning": "The last hour a file counts.",
                                                       "source": "a note"}])
        self.assertEqual((page, changed), (glossary.GLOSSARY, ["Cutoff"]))
        self.assertTrue(glossary.GLOSSARY.startswith(names.SYSTEM_DIR + "/"))
        before = (project / page).read_bytes()
        self.assertEqual(glossary.write_rows(project, [{"term": "cutoff", "meaning": "Another meaning.",
                                                        "source": "a later note"}]), (None, []))
        self.assertEqual((project / page).read_bytes(), before)

    def test_the_landscape_page_keeps_a_hand_written_confirmed_section(self):
        from crav1_2.paths import system_rel  # noqa: PLC0415
        from crav1_2.repo import init_repo  # noqa: PLC0415
        from crav1_2.spec_from_notes import LANDSCAPE, landscape_body  # noqa: PLC0415
        from crav1_2.system_notes import write_system_page  # noqa: PLC0415

        project = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(project, ignore_errors=True))
        init_repo(project)
        rel = system_rel(LANDSCAPE)
        self.assertEqual(rel, f"{names.SYSTEM_DIR}/landscape.md")
        page = project / rel
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# Landscape\n\n## Confirmed\n\n- The feed comes from person B only.\n", encoding="utf-8")
        proposal = {"inputs": {}, "specs": [], "assumptions": []}
        write_system_page(project, rel, landscape_body("r-0001", {"repos": []}, proposal))
        text = page.read_text(encoding="utf-8")
        self.assertIn("Written once for the bundle r-0001 by from-notes.", text)
        self.assertIn("## Confirmed\n\n- The feed comes from person B only.\n", text)


if __name__ == "__main__":
    unittest.main()
