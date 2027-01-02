"""The engine run rules (C005): a kit script runs the same way on every host.

The interpreter order with the Store alias case, UTF-8 and one interpreter for the run, and the silent finders.
Nothing here depends on the host the tests run on: the order and the finders are tested for Windows and elsewhere
with stand-in commands. Synthetic names only.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts the engine on sys.path before crav1_2 imports
from crav1_2 import help_ask, names, run_rules, update
from support import V2, remove, temp_dir

DOC = V2 / "docs" / "running-scripts.md"
WALK = V2 / "skills" / (names.SKILL_PREFIX + "walk")
ALIAS = "Python was not found; run without arguments to install from the Microsoft Store."


def _probe(works: dict[str, tuple[int | None, str]]):
    tried = []

    def probe(candidate: str) -> tuple[int | None, str]:
        tried.append(candidate)
        return works.get(candidate, (None, ""))

    return probe, tried


_NAME = r"``?(python3|python|py -3)``?"
# A written order: two or more interpreter names joined by ", then" (one or two backticks, as in Markdown or a
# docstring).
_CHAIN = re.compile(_NAME.replace("(", "(?:", 1) + r"(?:,\s+then\s+" + _NAME.replace("(", "(?:", 1) + r")+")


def _pick_order(os_name: str | None) -> tuple[str, ...]:
    """The order ``run_rules.pick`` really tries, with stand-in interpreters that are all missing."""
    probe, tried = _probe({})
    assert run_rules.pick(probe, os_name) is None
    return tuple(tried)


def _written_orders(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """Each order written in ``text``, with the system the words just before it name: ``nt`` for Windows,
    ``posix`` for elsewhere (the one named last wins), ``?`` when neither is named."""
    found = []
    for match in _CHAIN.finditer(text):
        before = text[max(0, match.start() - 80):match.start()].lower()
        windows, elsewhere = before.rfind("windows"), before.rfind("elsewhere")
        system = "?" if windows == elsewhere == -1 else ("nt" if windows > elsewhere else "posix")
        found.append((system, tuple(re.findall(_NAME, match.group()))))
    return found


def _order_problems(name: str, text: str, both: bool) -> list[str]:
    """Where the order written in ``text`` is not the order ``pick`` tries; with ``both``, each system must be
    written at least once."""
    actual = {"nt": _pick_order("nt"), "posix": _pick_order("posix")}
    written = _written_orders(text)
    problems = [f"{name}: {system} order written as {names}, pick tries {actual.get(system)}"
                for system, names in written if actual.get(system) != names]
    if both:
        problems += [f"{name}: no {system} order written" for system in actual
                     if system not in {found for found, _names in written}]
    return problems


def _finder_problems(doc: str) -> list[str]:
    """Where the silent finders on the page try another order than ``pick``: the first list is elsewhere, the
    ones after it are Windows."""
    actual = {"nt": _pick_order("nt"), "posix": _pick_order("posix")}
    problems = []
    for shell, lists in (("bash", [tuple(shlex.split(found)) for found in re.findall(r"candidates=\(([^)]*)\)", doc)]),
                         ("powershell", [tuple(re.findall(r'"([^"]+)"', found))
                                         for found in re.findall(r"\$candidates = @\(([^)]*)\)", doc)])):
        if len(lists) < 2:
            problems.append(f"{shell}: finder lists not found")
            continue
        if lists[0] != actual["posix"]:
            problems.append(f"{shell}: elsewhere {lists[0]}, pick tries {actual['posix']}")
        problems += [f"{shell}: Windows {found}, pick tries {actual['nt']}" for found in lists[1:]
                     if found != actual["nt"]]
    return problems


def _host_line_problems(line: str, os_name: str | None) -> list[str]:
    """Where the list-skills interpreter line names another order than ``pick`` tries on that system."""
    names = tuple(re.findall(r"`(python3|python|py -3)`", line))
    actual = _pick_order(os_name)
    return [] if names == actual else [f"list-skills ({os_name}): {names}, pick tries {actual}"]


class InterpreterOrder(unittest.TestCase):
    def test_python_first_on_windows_python3_first_elsewhere_then_py(self):
        self.assertEqual(run_rules.order("nt"), ("python", "py -3", "python3"))
        self.assertEqual(run_rules.order("posix"), ("python3", "python", "py -3"))
        probe, tried = _probe({"python": (0, ""), "python3": (0, ""), "py -3": (0, "")})
        self.assertEqual(run_rules.pick(probe, "nt"), "python")
        self.assertEqual(tried, ["python"])
        probe, tried = _probe({"python": (0, ""), "python3": (0, ""), "py -3": (0, "")})
        self.assertEqual(run_rules.pick(probe, "posix"), "python3")
        probe, tried = _probe({"py -3": (0, "")})
        self.assertEqual(run_rules.pick(probe, "posix"), "py -3")
        self.assertEqual(tried, ["python3", "python", "py -3"])
        probe, _tried = _probe({})
        self.assertIsNone(run_rules.pick(probe, "nt"))

    def test_the_store_alias_message_means_not_found_and_the_next_one_is_tried(self):
        self.assertTrue(run_rules.not_found(9009, ALIAS))
        self.assertTrue(run_rules.not_found(None, ""))
        self.assertFalse(run_rules.not_found(0, "Python 3.12.1"))
        # On Windows `python` is the Store alias here: `py -3` is picked, never stopped on.
        probe, tried = _probe({"python": (9009, ALIAS), "py -3": (0, ""), "python3": (0, ALIAS)})
        self.assertEqual(run_rules.pick(probe, "nt"), "py -3")
        self.assertEqual(tried, ["python", "py -3"])
        # Elsewhere a `python3` that prints the alias message with exit 0 is still not found.
        probe, _tried = _probe({"python3": (0, ALIAS), "python": (0, "")})
        self.assertEqual(run_rules.pick(probe, "posix"), "python")

    def test_list_skills_names_the_order_for_this_host(self):
        self.assertIn("On this host the interpreter is `python`; when it is missing, `py -3`, then `python3`.",
                      run_rules.host_lines("nt")[0])
        self.assertIn("On this host the interpreter is `python3`; when it is missing, `python`, then `py -3`.",
                      run_rules.host_lines("posix")[0])
        text = help_ask.skills_text()["text"]
        for line in run_rules.host_lines():
            self.assertIn(line, text)
        self.assertIn("`Python was not found` from the Windows Store alias means not found", text)

    def test_the_ready_check_and_the_run_rules_page_state_the_order(self):
        ready = (WALK / "references" / "ready-check.md").read_text(encoding="utf-8")
        # The Store alias rule is its own Windows sentence, right after the Windows order; the order elsewhere
        # follows it and ends with a period.
        self.assertIn("On Windows try `python`, then `py -3`, then `python3`. On Windows, the Store alias message "
                      "`Python was not found` means not found, so try the next one. Elsewhere try `python3`, then "
                      "`python`, then `py -3`. Set", ready)
        self.assertNotIn("the other name", ready)
        self.assertNotIn("`py -3`; the Store alias", ready)
        sentences = re.split(r"(?<=\.)\s+", ready)
        alias = [s for s in sentences if "Store alias" in s]
        self.assertEqual(alias, ["On Windows, the Store alias message `Python was not found` means not found, so "
                                 "try the next one."])
        self.assertTrue(sentences[sentences.index(alias[0]) - 1].endswith(
            "On Windows try `python`, then `py -3`, then `python3`."))
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("On Windows the interpreter is `python`, then `py -3`, then `python3`. Elsewhere it is "
                      "`python3`, then `python`, then `py -3`.", doc)
        out = help_ask.ask("which python interpreter on windows store alias not found")
        self.assertTrue(any(row["cite"].startswith("docs/running-scripts.md:") for row in out["answers"]),
                        out["answers"])

    def test_the_written_order_is_the_order_pick_tries(self):
        ready = (WALK / "references" / "ready-check.md").read_text(encoding="utf-8")
        doc = DOC.read_text(encoding="utf-8")
        problems = _order_problems("ready-check.md", ready, both=True)
        problems += _order_problems("docs/running-scripts.md", doc, both=True)
        problems += _order_problems("run_rules.py docstring", run_rules.__doc__, both=True)
        problems += _finder_problems(doc)
        for os_name in ("nt", "posix"):
            problems += _host_line_problems(run_rules.host_lines(os_name)[0], os_name)
        text = help_ask.skills_text()["text"]
        host = [line for line in text.splitlines() if "On this host the interpreter is" in line]
        self.assertEqual(len(host), 1, text)
        problems += _host_line_problems(host[0], None)
        # Any other skill text that writes the order must write the same one.
        for path in sorted((V2 / "skills").rglob("*.md")):
            problems += _order_problems(str(path.relative_to(V2)), path.read_text(encoding="utf-8"), both=False)
        self.assertEqual(problems, [])
        self.assertIn(("nt", ("python", "py -3", "python3")), _written_orders(ready))

    def test_the_written_order_check_fails_when_either_side_changes(self):
        ready = (WALK / "references" / "ready-check.md").read_text(encoding="utf-8")
        doc = DOC.read_text(encoding="utf-8")
        # pick changes and the words do not.
        with mock.patch.object(run_rules, "WINDOWS_ORDER", ("python", "python3", "py -3")):
            self.assertTrue(_order_problems("ready-check.md", ready, both=True))
            self.assertTrue(_order_problems("docs/running-scripts.md", doc, both=True))
            self.assertTrue(_order_problems("run_rules.py docstring", run_rules.__doc__, both=True))
            self.assertTrue(_finder_problems(doc))
        with mock.patch.object(run_rules, "OTHER_ORDER", ("python", "python3", "py -3")):
            self.assertTrue(_order_problems("ready-check.md", ready, both=True))
            self.assertTrue(_finder_problems(doc))
        # The words change and pick does not.
        wrong = ("On Windows try `python`, then `python3`, then `py -3`. Elsewhere try `python3`, then `python`, "
                 "then `py -3`.")
        self.assertTrue(_order_problems("wrong", wrong, both=True))
        self.assertTrue(_order_problems("half", "On Windows try `python`, then `py -3`, then `python3`.", both=True))
        self.assertTrue(_finder_problems(doc.replace('candidates=(python "py -3" python3)',
                                                     'candidates=(python python3 "py -3")')))
        self.assertTrue(_host_line_problems("On this host the interpreter is `python`; when it is missing, "
                                            "`python3`, then `py -3`.", "nt"))


class Utf8AndOneInterpreter(unittest.TestCase):
    def test_a_script_the_engine_starts_runs_with_its_own_interpreter_and_utf8(self):
        command = run_rules.script_command(Path("kit") / "install.py", "--home", "h")
        self.assertEqual(command[:3], [sys.executable, "-X", "utf8"])
        env = run_rules.script_env({"PATH": "p"})
        self.assertEqual(env, {"PATH": "p", "PYTHONUTF8": "1"})
        self.assertEqual(run_rules.engine_call("python3"), "python3 -X utf8 -m crav1_2")

    def test_update_runs_the_installer_with_the_same_interpreter_and_utf8(self):
        seen = {}

        def fake(cmd, **kwargs):
            seen.update(cmd=cmd, env=kwargs.get("env"))
            return subprocess.CompletedProcess(cmd, 0, stdout='{"ok": true}', stderr="")

        with mock.patch.object(update.subprocess, "run", side_effect=fake):
            self.assertEqual(update.run_install(Path("kit"), Path("home"), "install"), {"ok": True})
        self.assertEqual(seen["cmd"][:3], [sys.executable, "-X", "utf8"])
        self.assertEqual(seen["cmd"][3:], [str(Path("kit") / "install.py"), "--home", "home", "install"])
        self.assertEqual(seen["env"]["PYTHONUTF8"], "1")

    def test_the_rules_say_pythonutf8_and_the_same_interpreter(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("Set UTF-8 for the process: `PYTHONUTF8=1` and `-X utf8`. Use the same interpreter for every "
                      "kit script in a run", doc)
        ready = (WALK / "references" / "ready-check.md").read_text(encoding="utf-8")
        self.assertIn("Set `PYTHONUTF8=1` as well as `-X utf8`, and use that same interpreter for every kit script in "
                      "the run", ready)


def _stub(folder: Path, name: str, body: str) -> None:
    path = folder / name
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


@unittest.skipUnless(shutil.which("bash") and os.name != "nt", "runs the bash finder with stand-in commands")
class SilentFinder(unittest.TestCase):
    def setUp(self):
        self.bin = temp_dir()
        self.addCleanup(remove, self.bin)
        # Only the stand-ins and the tools the finder itself uses are on the path.
        for tool in ("uname",):
            found = shutil.which(tool)
            if found:
                os.symlink(found, self.bin / tool)

    def _find(self, **env: str) -> subprocess.CompletedProcess:
        script = run_rules.BASH_FINDER + "\ncrav1_python\necho \"utf8=${PYTHONUTF8:-}\"\n"
        return subprocess.run([shutil.which("bash"), "--noprofile", "--norc", "-c", script], text=True,
                              capture_output=True, timeout=60, env={"PATH": str(self.bin), **env})

    def test_the_bash_finder_skips_the_store_alias_silently_and_sets_utf8(self):
        _stub(self.bin, "python3", f"echo '{ALIAS}'; exit 0")
        _stub(self.bin, "python", "exit 0")
        done = self._find()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, "python\nutf8=1\n")
        self.assertNotIn("Python was not found", done.stdout + done.stderr)

    def test_the_bash_finder_puts_python_first_on_windows(self):
        _stub(self.bin, "python3", "exit 0")
        _stub(self.bin, "python", "exit 0")
        self.assertEqual(self._find(OS="Windows_NT").stdout, "python\nutf8=1\n")
        self.assertEqual(self._find().stdout, "python3\nutf8=1\n")

    def test_the_bash_finder_fails_quietly_when_none_runs(self):
        _stub(self.bin, "python3", f"echo '{ALIAS}'; exit 9")
        done = self._find()
        self.assertEqual(done.stdout, "utf8=\n")
        self.assertEqual(done.stderr, "")

    def test_the_page_carries_both_finders_as_the_engine_holds_them(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("```bash\n" + run_rules.BASH_FINDER + "```", doc)
        self.assertIn("```powershell\n" + run_rules.POWERSHELL_FINDER + "```", doc)
        power = run_rules.POWERSHELL_FINDER
        self.assertLess(power.index('@("python", "py -3", "python3")'), power.index("foreach"))
        self.assertIn('if ($out -match "Python was not found") { continue }', power)
        self.assertIn('$env:PYTHONUTF8 = "1"', power)


if __name__ == "__main__":
    unittest.main()
