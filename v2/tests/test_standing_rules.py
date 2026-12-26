"""The standing rules (C001, C005; 2.0.0-alpha.50): the always-on rule, the full text, the folder lint, and the
engine call rules the engine applies to itself."""

from __future__ import annotations

import importlib.util
import io
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import support
from support import V2, remove, temp_dir

from crav1_2 import cli, ending, names, run_rules
from crav1_2 import ship_git as sg
from crav1_2.errors import EngineError
from crav1_2.folder_lint import folder_problems
from crav1_2.repo import init_repo

HELP = V2 / "skills" / f"{names.SKILL_PREFIX}help"
FULL = (HELP / names.STANDING_RULES).read_text(encoding="utf-8")
SHORT = (HELP / names.ALWAYS_ON_SOURCE).read_text(encoding="utf-8")


def _tail(path: str) -> str:
    """A content path without its content root: the part a scratch run does not rename."""
    return path.split("/", 1)[1]


def _install():
    sys.path.insert(0, str(V2))
    import install  # noqa: PLC0415

    return install


def _kit_lint():
    spec = importlib.util.spec_from_file_location("kit_lint_for_run_rules", support.REPO / "scripts" / "kit-lint.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AlwaysOn(unittest.TestCase):
    def test_install_ships_the_short_rule_for_claude_and_cursor(self):
        install = _install()
        payload = dict(install.payloads(V2))
        claude, cursor = payload[names.CLAUDE_RULE].decode("utf-8"), payload[names.CURSOR_RULE].decode("utf-8")
        self.assertTrue(cursor.startswith("---\n") and "alwaysApply: true" in cursor)
        self.assertFalse(claude.startswith("---"))
        for text in (claude, cursor):
            self.assertIn("Specs, not chat history, are the source of truth", text)
            # The rule text spells the settled content root; a scratch run renames it, so check the part after it.
            self.assertIn(f"/{_tail(names.SPECS_DIR)}/<slug>/`", text)
            self.assertIn(f"/{_tail(names.SYSTEM_DIR)}/`", text)
            self.assertIn(names.STANDING_RULES, text)  # the short form names the full text
            self.assertIn(f"`{names.PROJECT_DIR}/`", text)  # the token is filled
        home = temp_dir()
        self.addCleanup(remove, home)
        done = subprocess.run([sys.executable, "-X", "utf8", str(V2 / "install.py"), "--home", str(home), "install"],
                              text=True, capture_output=True, timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((home / names.CLAUDE_RULE).is_file() and (home / names.CURSOR_RULE).is_file())
        done = subprocess.run([sys.executable, "-X", "utf8", str(V2 / "install.py"), "--home", str(home), "uninstall"],
                              text=True, capture_output=True, timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse((home / names.CLAUDE_RULE).exists() or (home / names.CURSOR_RULE).exists())

    def test_layout_and_shared_conventions_are_stated(self):
        self.assertIn("Change work lives under `", FULL)
        self.assertIn(f"/{_tail(names.SPECS_DIR)}/<slug>/`", FULL)
        self.assertIn(f"/{_tail(names.SYSTEM_DIR)}/`", FULL)
        for word in ("landscape", "glossary", "`Synced at`", "`scan.done`"):
            self.assertIn(word, FULL)
        picture = (V2 / "skills" / f"{names.SKILL_PREFIX}add-to-sot" / "references" / "system-picture.md").read_text(
            encoding="utf-8")
        self.assertIn("The system notes folder is always part of the layout. Its landscape is the generated repos "
                      "page, its glossary is written by `glossary research`", picture)
        for word in (f"/{_tail(names.SOT_DIR)}/<YYYY-MM-DD-slug>/`", "data policy", "`Pending:`", "`Asked:`", "`Answered:`",
                     "stale mark", "`Used by <slug>`"):
            self.assertIn(word, FULL)

    def test_always_on_rule_is_short_and_holds_no_spec(self):
        install = _install()
        self.assertIsNone(install.always_on_problem(SHORT))
        self.assertIn("Instructions, skills and specs are kept apart", SHORT)
        self.assertIn("over", install.always_on_problem(SHORT + "x" * install.ALWAYS_ON_MAX))
        self.assertIn("spec text", install.always_on_problem(SHORT + "\n## Acceptance\n- it works\n"))


class FolderShape(unittest.TestCase):
    def setUp(self):
        self.repo = temp_dir()
        self.addCleanup(remove, self.repo)
        init_repo(self.repo)

    def test_folder_lint_flags_paths_outside_the_one_shape(self):
        for rel in (names.SPECS_DIR, names.SYSTEM_DIR, names.VIEWS_DIR, f"{names.DESIGN_DIR}/sample-topic"):
            (self.repo / rel).mkdir(parents=True, exist_ok=True)
        (self.repo / names.SOT_DIR / "2026-12-01-note" / "settings.json").parent.mkdir(parents=True)
        (self.repo / names.SOT_DIR / "2026-12-01-note" / "settings.json").write_text("{}", encoding="utf-8")
        self.assertEqual(folder_problems(self.repo), [])  # a stored copy deep in a note is not machine state
        (self.repo / names.CONTENT_ROOT / "notes").mkdir()
        (self.repo / names.CONTENT_ROOT / "events.jsonl").write_text("", encoding="utf-8")
        (self.repo / names.SOT_DIR / names.REFUSED_SEGMENT).mkdir()
        (self.repo / "sot").mkdir()
        found = folder_problems(self.repo)
        text = "\n".join(row["message"] for row in found)
        self.assertEqual(len(found), 4, text)
        self.assertIn(f"`{names.CONTENT_ROOT}/notes` is outside the one shape", text)
        self.assertIn(f"belongs in `{names.PROJECT_DIR}/`", text)
        self.assertIn("originals folder", text)
        self.assertIn("sits at the repo root", text)
        from crav1_2.lint import lint_repo  # noqa: PLC0415

        self.assertTrue({"folder-shape", "machine-state"} <= {row["code"] for row in lint_repo(self.repo)})

    def test_glossary_words_print_the_reminder(self):
        from crav1_2 import words  # noqa: PLC0415
        from crav1_2.glossary import glossary_word  # noqa: PLC0415

        out = glossary_word(self.repo, ["look-up"])
        self.assertEqual(out["text"].count(words.REMINDER), 1)
        out = glossary_word(self.repo, ["research"])
        self.assertIn(words.REMINDER, out["text"])


class RunRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lint = _kit_lint()

    def test_edit_tool_rule_and_the_lint(self):
        self.assertIn("host's file edit tool", FULL)
        self.assertIn("host's file edit tool", SHORT)
        text = "Edit it:\n\n```bash\npython3 - <<'EOF'\nprint(1)\nEOF\nnode -e 'x'\n```\n"
        whys = [why for _line, why in self.lint.run_rule_hits(text)]
        self.assertEqual(sum("inline script" in why for why in whys), 2)
        self.assertEqual(sum("heredoc" in why for why in whys), 1)
        self.assertEqual(self.lint.run_rule_hits("Never an inline `python -` or `node -e` script.\n"), [])
        self.assertEqual(self.lint.run_rule_problems(str(support.REPO)), [])

    def test_local_file_named_as_a_code_span(self):
        self.assertIn("Name a local file as a code span, repo first", FULL)
        hits = self.lint.run_rule_hits("See [the spec](./spec.md), [the file](file:///x/y.md) and /home/person/x.\n")
        self.assertEqual(sorted(why for _line, why in hits)[0], "an absolute path; name the file as a code span from "
                                                                "the repo root")
        self.assertEqual(sum("links a local file" in why for _line, why in hits), 1)
        self.assertEqual(self.lint.run_rule_hits(f"Read `{names.SPECS_DIR}/<slug>/spec.md`, see "
                                                 "[docs](https://example.com).\n"), [])

    def test_interpreter_order_and_the_store_alias(self):
        self.assertEqual(run_rules.interpreters("win32"), ("python", "py -3", "python3"))
        self.assertEqual(run_rules.interpreters("linux"), ("python3", "python", "py -3"))
        self.assertTrue(run_rules.not_found("Python was not found; run without arguments to install", 0))
        self.assertTrue(run_rules.not_found("", 127))
        self.assertFalse(run_rules.not_found("", 0))
        from crav1_2 import help_ask  # noqa: PLC0415

        text = help_ask.skills_text()["text"]
        self.assertIn("on Windows `python`, then `py -3`, then `python3`; elsewhere `python3`, then `python`, then "
                      "`py -3`. `Python was not found` means not found.", text)
        self.assertIn("1. On Windows: `python`, then `py -3`, then `python3`.", FULL)

    def test_utf8_and_one_interpreter_for_every_child_python(self):
        call = run_rules.python_call("-c", "import sys; print(sys.flags.utf8_mode, sys.executable)")
        self.assertEqual(call[:3], [sys.executable, "-X", "utf8"])
        env = run_rules.child_env({"PATH": os.environ.get("PATH", "")})
        self.assertEqual(env["PYTHONUTF8"], "1")
        done = subprocess.run(call, text=True, capture_output=True, env=env, timeout=60)
        self.assertEqual(done.stdout.split()[0], "1")
        from crav1_2 import update  # noqa: PLC0415

        seen = {}

        def fake(cmd, **kwargs):
            seen.update(cmd=cmd, env=kwargs.get("env"))
            return subprocess.CompletedProcess(cmd, 0, "{}", "")

        with mock.patch.object(update.subprocess, "run", fake):
            update.run_install(Path("kit"), Path("home"), "status")
        self.assertEqual(seen["cmd"][:3], [sys.executable, "-X", "utf8"])
        self.assertEqual(seen["env"]["PYTHONUTF8"], "1")
        self.assertIn("`PYTHONUTF8=1` and `-X utf8`", FULL)

    def test_the_silent_finder_prints_only_the_interpreter(self):
        self.assertIn(run_rules.finder("bash"), FULL)
        self.assertIn(run_rules.finder("powershell"), FULL)
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash here")
        done = subprocess.run([bash, "-c", run_rules.finder("bash")], text=True, capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 0)
        self.assertEqual(len(done.stdout.splitlines()), 1)
        self.assertIn(done.stdout.strip(), run_rules.interpreters("linux"))
        self.assertEqual(done.stderr, "")

    def test_no_tmp_path_in_skills_or_engine(self):
        self.assertIn("Do not write `/tmp` as a portable path", FULL)
        self.assertEqual([why for _line, why in self.lint.run_rule_hits("cp x /tmp/y\n", code=True)],
                         ["spells /tmp/ as a path; use the host temp directory"])
        self.assertFalse([row for row in self.lint.run_rule_problems(str(support.REPO)) if "/tmp/" in row])

    def test_a_command_only_refusal_is_never_a_reason_to_stop(self):
        self.assertIn("A host that refuses a slash command is never a reason to stop: open the skill's `SKILL.md` "
                      "and follow the file.", FULL)
        self.assertIn("A refused slash command is never a reason to stop: follow the file.", SHORT)

    def test_an_opened_word_prints_no_second_run_next(self):
        self.assertIn("A `Command:` line inside a word you already opened is not started again", FULL)
        ending._check("Run next:\nBuild it:\n`/x build-task T1`\n")
        with self.assertRaises(EngineError) as caught:
            ending._check("Run next:\nBuild it:\n`/x build-task T1`\n\nRun next:\nCommit it:\n`/x commit`\n")
        self.assertIn("more than one Run next block", caught.exception.message)

    def test_get_prints_one_field_so_no_pipe_is_needed(self):
        def run(*words):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cli.main(list(words))
            return code, buffer.getvalue()

        code, out = run("env", "guard", "sample-prod", "sample-test", "get", "production")
        self.assertEqual(code, 0)
        self.assertEqual(out, '[\n  "sample-prod"\n]\n')
        self.assertEqual(run("env", "guard", "sample-prod", "get", "ending")[1], "Run next: nothing needed now.\n")
        self.assertEqual(run("env", "guard", "sample-prod", "get", "names.0.why")[1],
                         "the whole word `prod` marks production\n")
        self.assertEqual(run("env", "guard", "sample-prod", "get", "nothing.here")[1], "")
        self.assertEqual(run_rules.take_get(["build", "next", "s", "get", "ending", "repo", "x"]),
                         ("ending", ["build", "next", "s", "repo", "x"]))
        self.assertIn("`get <field>`", FULL)

    def test_git_calls_keep_rev_path_arguments(self):
        seen = {}

        def fake(cmd, **kwargs):
            seen.update(cmd=cmd, env=kwargs.get("env"))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(sg.subprocess, "run", fake):
            sg.git(Path("."), "show", f"HEAD:{names.SPECS_DIR}/sample/spec.md")
        self.assertEqual(seen["env"]["MSYS_NO_PATHCONV"], "1")
        self.assertEqual(run_rules.git_env({})["MSYS_NO_PATHCONV"], "1")
        self.assertIn("`MSYS_NO_PATHCONV=1`", FULL)

    def test_long_output_is_capped_and_the_load_sizes_are_checked(self):
        text = "\n".join(f"line {n}" for n in range(run_rules.OUTPUT_CAP + 5))
        capped = run_rules.cap_text(text)
        self.assertEqual(len(capped.splitlines()), run_rules.OUTPUT_CAP + 1)
        self.assertTrue(capped.endswith("… 5 more lines not shown. To see every line, run the same words with "
                                        "`get text` at the end."))
        self.assertEqual(run_rules.cap_text("short"), "short")
        self.assertIn("… 5 more lines", cli._plain_text({"text": text, "wrote": False}))  # noqa: SLF001
        self.assertEqual(self.lint.load_size_problems_2_0(str(support.REPO)), [])
        kit = temp_dir()
        self.addCleanup(remove, kit)
        skills = kit / support.KIT_V2 / "skills" / f"{names.SKILL_PREFIX}sample"
        (skills / "references").mkdir(parents=True)
        (kit / support.KIT_V2 / "crav1_2").mkdir()
        (kit / support.KIT_V2 / "crav1_2" / "names.py").write_text("", encoding="utf-8")
        (skills / "SKILL.md").write_text("Read `references/big.md` first.\n" + "x" * 16000, encoding="utf-8")
        (skills / "references" / "big.md").write_text("y" * 7000, encoding="utf-8")
        found = "\n".join(self.lint.load_size_problems_2_0(str(kit)))
        self.assertIn("over the 6 KB reference limit", found)
        self.assertIn("over 15 KB", found)


if __name__ == "__main__":
    unittest.main()
