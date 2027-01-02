"""The engine run rules for files and paths (C005): kit files change with the host edit tool, a local file is named as
a code span, the temp folder is the host's, and a ``rev:path`` argument on Git Bash sets ``MSYS_NO_PATHCONV=1``.

kit-lint's run-rule check is tested on the kit and on a small sample kit. Synthetic names only.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts the engine on sys.path before crav1_2 imports
from crav1_2 import names, run_rules
from support import V2, remove, temp_dir

DOC = V2 / "docs" / "running-scripts.md"
RULE = V2 / "cursor-plugin" / "rules" / "always-on.mdc"


def kit_lint():
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("kit_lint_for_run_rules", support.REPO / "scripts" / "kit-lint.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sample_kit(test: unittest.TestCase, skill_text: str | None = None, reference: tuple[str, str] | None = None,
               engine_line: str | None = None) -> Path:
    """A kit tree with the real engine and one sample skill (and one engine file line) for a lint case."""
    kit = temp_dir()
    test.addCleanup(remove, kit)
    engine = kit if support.SWAPPED else kit / support.KIT_V2
    shutil.copytree(V2 / "crav1_2", engine / "crav1_2", ignore=shutil.ignore_patterns("__pycache__"))
    folder = engine / "skills" / (names.SKILL_PREFIX + "sample")
    (folder / "references").mkdir(parents=True)
    (folder / "SKILL.md").write_text(skill_text or "# sample\n\nRun `python -X utf8 -m crav1_2 lint`.\n",
                                     encoding="utf-8")
    if reference:
        (folder / "references" / reference[0]).write_text(reference[1], encoding="utf-8")
    if engine_line:
        (engine / "crav1_2" / "sample_tool.py").write_text(engine_line + "\n", encoding="utf-8")
    return kit


class EditTool(unittest.TestCase):
    def test_the_rule_is_in_the_always_on_rule_and_its_full_text(self):
        self.assertIn("Change a kit file with the host's file edit tool, never with an inline `python -`, `node -e` "
                      "or heredoc script.", RULE.read_text(encoding="utf-8"))
        full = (V2 / names.STANDING_RULES).read_text(encoding="utf-8")
        self.assertIn("Change a kit file with the host's file edit tool. Never change one with an inline script: no "
                      "`python -`, no `node -e` and no heredoc. The engine writes its own files through its path "
                      "guard.", full)
        self.assertIn("Change a kit file with the host's file edit tool.", DOC.read_text(encoding="utf-8"))

    def test_kit_lint_passes_the_kit_and_flags_an_inline_edit_script_in_a_skill(self):
        lint = kit_lint()
        self.assertEqual(lint.run_rule_2_0_problems(str(support.REPO)), [])
        self.assertEqual(lint.run_rule_2_0_problems(str(sample_kit(self))), [])
        for bad in ("Run `python -c \"open('a').write('b')\"` to fix it.", "Run `node -e \"fs.writeFileSync()\"`.",
                    "```bash\npython3 - <<'EOF'\nprint(1)\nEOF\n```", "Run `python3 -X utf8 - < fix.py`."):
            with self.subTest(bad=bad):
                found = lint.run_rule_2_0_problems(str(sample_kit(self, "# sample\n\n" + bad + "\n")))
                self.assertTrue(any("an inline script" in line for line in found), found)


class LocalFileNames(unittest.TestCase):
    def test_an_ending_refuses_a_link_a_file_address_and_an_absolute_path(self):
        from crav1_2.ending import _check, local_name_problem  # noqa: PLC0415
        from crav1_2.errors import EngineError  # noqa: PLC0415

        good = ("Run next:\nSee `crav1/specs/orders/spec.md` and `orders-api/src/orders.py`:\n"
                f"`/{names.SKILL_PREFIX}walk ready-check orders`\nAlso [the guide](https://example.com/a/b).\n")
        _check(good)
        self.assertIsNone(local_name_problem(good))
        # A file the user named outside every repo (a handover file in the temp folder) is shown as given.
        self.assertIsNone(local_name_problem("`commit <slug> ... handover-file /home/sample/tmp/handover.md`"))
        specs = names.SPECS_DIR.replace("/", "\\")
        for bad, why in (("See file:///home/sample/spec.md", "a file:// address"),
                         (f"See [the spec]({names.SPECS_DIR}/orders/spec.md)", "a link"),
                         (f"See `/home/sample/work/{names.SPECS_DIR}/orders/spec.md`", "an absolute path"),
                         (f"See /home/sample/work/{names.PROJECT_DIR}/events.jsonl", "an absolute path"),
                         (f"See C:\\work\\{specs}\\orders\\spec.md", "an absolute path")):
            with self.subTest(bad=bad):
                self.assertEqual(local_name_problem(bad), why)
                with self.assertRaises(EngineError) as caught:
                    _check("Run next:\n" + bad + f"\n`/{names.SKILL_PREFIX}walk ready-check orders`\n")
                self.assertIn(f"names a local file as {why}", caught.exception.message)

    def test_the_rule_says_code_span_repo_first_never_a_link(self):
        self.assertIn("Name a local file as a code span, the repo first when there are several; never a link, "
                      "`file://` or an absolute path.", RULE.read_text(encoding="utf-8"))
        full = (V2 / names.STANDING_RULES).read_text(encoding="utf-8")
        self.assertIn("When the work spans several repos, put the repo first, as in `orders-api/src/orders.py`. Never "
                      "name a local file as a link, a `file://` address or an absolute path.", full)


class TempFolder(unittest.TestCase):
    def test_the_temp_folder_is_the_hosts(self):
        import tempfile  # noqa: PLC0415

        folder = temp_dir()
        self.addCleanup(remove, folder)
        with mock.patch.object(tempfile, "tempdir", str(folder)):
            self.assertEqual(run_rules.temp_dir(), folder)

    def test_a_saved_copy_with_no_downloads_folder_goes_to_the_host_temp_folder(self):
        from crav1_2 import reports  # noqa: PLC0415

        project, scratch = temp_dir(), temp_dir()
        self.addCleanup(remove, project)
        self.addCleanup(remove, scratch)
        with mock.patch("crav1_2.export.downloads_folder", return_value=project / "no-such-folder"), \
                mock.patch.object(run_rules, "temp_dir", return_value=scratch):
            self.assertEqual(reports._outside_folder(project, None, []), scratch)  # noqa: SLF001

    def test_kit_lint_flags_tmp_in_a_skill_and_in_engine_code(self):
        lint = kit_lint()
        self.assertEqual(lint.run_rule_2_0_problems(str(sample_kit(self, engine_line="FOLDER = 'out'"))), [])
        found = lint.run_rule_2_0_problems(str(sample_kit(self, "# sample\n\nWrite it to /tmp/out.md.\n")))
        self.assertTrue(any("/tmp is not a portable path" in line for line in found), found)
        found = lint.run_rule_2_0_problems(str(sample_kit(self, engine_line='FOLDER = "/tmp/out"')))
        self.assertTrue(any("sample_tool.py:1: /tmp is not a portable path" in line for line in found), found)
        self.assertIn("Do not use `/tmp` as a portable path", DOC.read_text(encoding="utf-8"))


class GitBash(unittest.TestCase):
    BASH = {"MSYSTEM": "MINGW64", "PATH": "p"}

    def test_a_rev_path_argument_on_git_bash_sets_no_path_conversion(self):
        env = run_rules.git_env(["show", "HEAD:crav1/specs/orders/spec.md"], self.BASH)
        self.assertEqual(env["MSYS_NO_PATHCONV"], "1")
        self.assertEqual(run_rules.git_env(["show", ":2:spec.md"], self.BASH)["MSYS_NO_PATHCONV"], "1")
        self.assertIsNone(run_rules.git_env(["show", "HEAD:crav1/specs/orders/spec.md"], {"PATH": "p"}))
        for arg in ("--format=%H:%s", "C:\\work\\spec.md", "https://example.com/a", "crav1/specs/orders"):
            with self.subTest(arg=arg):
                self.assertIsNone(run_rules.git_env(["log", arg], self.BASH))

    def test_the_engine_git_calls_pass_it(self):
        from crav1_2 import import_1x, ship_git  # noqa: PLC0415

        seen = []

        def fake(cmd, **kwargs):
            seen.append(kwargs.get("env") or {})
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch.dict(os.environ, {"MSYSTEM": "MINGW64"}), mock.patch("subprocess.run", side_effect=fake):
            ship_git.git(Path("."), "show", "HEAD:crav1/specs/orders/spec.md")
            import_1x._git(Path("."), "show", "HEAD:events.jsonl")  # noqa: SLF001
            ship_git.git(Path("."), "status")
        self.assertEqual([env.get("MSYS_NO_PATHCONV") for env in seen], ["1", "1", None])
        self.assertIn("set `MSYS_NO_PATHCONV=1` for a command that passes a `rev:path` argument",
                      DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
