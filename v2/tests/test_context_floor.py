"""The context floor (2.0.0-alpha.23, decision N): CRAV1_CONTEXT_TOKENS in build next, in both setups.

Unset prints no line; a usable number prints the Context line; below 32000 it warns; a value that is not a whole
number of at least 1000 is treated as unset with one note. A task whose starting input is over a quarter of the
usable context waits as too big for this setup. Read-only: the log and the trees stay as they were.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

from build_support import OPEN_ITEMS, SLUG, BuildCase, write

from crav1_2 import context_floor as cf
from crav1_2.build_plan import build_word, starting_tokens
from crav1_2.ship_git import ship_word

WIDE = "\n".join([f"done: {'d' * 190}", f"checked: {'c' * 190}", f"decided: {'e' * 190}",
                  f"watch: {'w' * 190}", "left: none"]) + "\n"


class Floor(BuildCase):
    beside = False

    def next(self, tokens: str | None) -> dict:
        env = {key: value for key, value in os.environ.items() if key != cf.ENV}
        if tokens is not None:
            env[cf.ENV] = tokens
        with mock.patch.dict(os.environ, env, clear=True):
            return self.call(build_word, "next", SLUG)

    def context_lines(self, out: dict) -> list[str]:
        return [line for line in out["text"].splitlines() if line.startswith("Context:")]

    def waiting(self, out: dict) -> dict[str, str]:
        return {row["handle"]: row["why"] for row in out["waiting"]}

    def ready(self, out: dict) -> list[str]:
        return [row["handle"] for entry in out["branches"] for row in entry["tasks"]]

    def test_unset_prints_no_line(self):
        out = self.next(None)
        self.assertEqual(self.context_lines(out), [])
        self.assertIsNone(out["context"])
        self.assertEqual(self.next("")["context"], None)

    def test_the_plain_line_and_the_warning(self):
        self.assertEqual(self.context_lines(self.next("64000")), ["Context: 64000 tokens usable."])
        warn = ("Context: 24000 tokens usable; below the floor of 32000: tasks must be smaller. Split a task before "
                "building (`build split`).")
        self.assertEqual(self.context_lines(self.next("24000")), [warn])
        self.assertIn("below the floor of 32000", self.context_lines(self.next("31999"))[0])
        self.assertEqual(self.context_lines(self.next("32000")), ["Context: 32000 tokens usable."])
        self.assertEqual(cf.CONTEXT_FLOOR_TOKENS, 32000)
        self.assertEqual(cf.INPUT_SHARE, 0.25)

    def test_bad_values_are_unset_with_one_note(self):
        for value in ("abc", "0", "500", "-5", "1e5", "32000.5"):
            with self.subTest(value=value):
                out = self.next(value)
                lines = self.context_lines(out)
                self.assertEqual(len(lines), 1, lines)
                self.assertIn("treated as unset", lines[0])
                self.assertIsNone(out["context"])
                self.assertEqual(self.ready(out), ["T1", "T2"])
        with mock.patch.dict(os.environ, {cf.ENV: "abc"}):
            self.assertIsNone(cf.usable_context())

    def test_a_long_handover_chain_waits_at_the_quarter_share(self):
        write(self.code, {"src/t2.py": "print('t2')\n"})
        self.call(ship_word, "commit", SLUG, "files", "src/t2.py", "message", "Build T2", "tasks", "T2",
                  "handover-file", self.handover_file(WIDE, "t2.md"), "yes")
        before, files = self.log_bytes(), self.trees()
        state = self.state()
        short = starting_tokens(self.project, state, SLUG, self.task("T1"))
        long = starting_tokens(self.project, state, SLUG, self.task("T3"))
        self.assertGreater(long, short + 150)  # T3 carries T2's handover
        at_limit = self.next(str(long * 4))  # exactly a quarter: not over it
        self.assertEqual(self.ready(at_limit), ["T1", "T3"])
        over = self.next(str(long * 4 - 4))
        self.assertEqual(self.ready(over), ["T1"])
        self.assertEqual(self.waiting(over)["T3"],
                         f"too big for this setup (its starting input is about {long} tokens, over a quarter of the "
                         f"{long * 4 - 4} usable): split it")
        self.assertIn("Waiting: T3 Report the import result: too big for this setup", over["ending"])
        self.assertEqual(self.ready(self.next(None)), ["T1", "T3"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), files)

    def test_an_overrun_task_is_listed_with_the_split_hint(self):
        self.call(build_word, "stop", SLUG, "T2", "reason", "overrun", "handover-file",
                  self.handover_file(OPEN_ITEMS, "t2.md"), "yes")
        out = self.next("64000")
        self.assertIn("too big for the last worker: split it: `build split", self.waiting(out)["T2"])

    def test_the_command_line_reads_the_setting(self):
        from test_add_show import run  # noqa: PLC0415

        done = run(self.project, "build", "next", SLUG, "plain", *self.where, env={cf.ENV: "24000"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("below the floor of 32000", done.stdout)


class FloorBeside(Floor):
    beside = True


if __name__ == "__main__":
    unittest.main()
