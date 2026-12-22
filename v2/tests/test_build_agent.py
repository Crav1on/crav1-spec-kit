"""The crav1-2-build-task-agent worker (2.0.0-alpha.23, decision N): one task in one isolated run.

Its rules are text: one task, the base guard, quiet tool output, the five-field handover written outside the
repository, the overrun stop (never compact), and one status block. It never pushes, merges, ticks or edits the
log. The engine's own cap on what it shows a worker (build handover show) is checked here too.
"""

from __future__ import annotations

import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from support import V2, remove, temp_dir

from crav1_2 import handover, names
from test_build_skill import negated
from test_install import run

NAME = f"{names.SKILL_PREFIX}build-task-agent"
AGENT = V2 / "agents" / f"{NAME}.md"
STATUSES = ("done", "blocked", "needs_yes", "needs_fix", "needs_ready", "needs_dependency", "permission_refused",
            "failed", "overrun")


def text() -> str:
    return AGENT.read_text(encoding="utf-8")


class AgentText(unittest.TestCase):
    def test_front_matter_name_and_size(self):
        body = text()
        self.assertTrue(body.startswith(f"---\nname: {NAME}\n"))
        front = body.split("---")[1]
        for line in ("description: >-", "model: inherit", "readonly: false"):
            self.assertIn(line, front)
        self.assertTrue(NAME.startswith(names.SKILL_PREFIX))
        self.assertLessEqual(len(body.encode("utf-8")), 6 * 1024)
        self.assertNotIn(names.DEFAULT_PROJECT_DIR, body)
        self.assertIn(names.PROJECT_DIR_TOKEN, body)

    def test_the_sections_in_order(self):
        body = text()
        heads = re.findall(r"(?m)^## \d+\. (.+)$", body)
        self.assertEqual(heads, ["Role", "Input", "Task card", "Base guard", "Work", "Commit", "Handover", "Overrun",
                                 "Other stops", "End"])
        self.assertEqual(re.findall(r"(?m)^## (\d+)\. ", body), [str(number) for number in range(1, 11)])

    def test_task_card_section_present(self):
        # A6 D7 (2.0.0-alpha.37): one task card for the worker, printed by build handover show.
        body = text()
        card = body.split("## 3. Task card\n", 1)[1].split("\n## 4. ", 1)[0]
        for needle in ("`# Task card: T3 <label>`", "`covers`", "`checks`", "`files`", "`waits`", "spec lines",
                       "task handle"):
            self.assertIn(needle, card)
        self.assertIn("the **task card**", body)
        self.assertIn("`Not built here`", card)  # a guided or host-setup task is not a build worker's
        self.assertIn("the smallest change that removes the confirmed cause", body)
        self.assertNotIn("smallest fix only", body.casefold())

    def test_root_cause_line_on_resume(self):
        body = text()
        card = body.split("## 3. Task card\n", 1)[1].split("\n## 4. ", 1)[0]
        self.assertIn("**On resume**, when the task came from a bug, the card adds the root-cause line", card)
        self.assertIn("`Root cause (NM-1JA6): <the cause>`", card)
        self.assertIn("regression test", card)

    def test_every_status_word_and_the_stop_reasons(self):
        body = text()
        for word in STATUSES:
            self.assertIn(word, body)
        self.assertEqual(set(handover.STOP_REASONS) - {"overrun"}, set(STATUSES) - {"done", "overrun"})
        for word in handover.STOP_REASONS:
            self.assertIn("reason overrun" if word == "overrun" else f"`{word}`", body)
        for line in ("STATUS:", "TASK:", "COMMIT:", "PHASE:"):
            self.assertIn(line, body)
        self.assertIn("implement | verify | fix | done", body)

    def test_the_handover_fields_and_rules(self):
        body = text()
        for field in handover.FIELDS:
            self.assertRegex(body, rf"(?m)^{field}: ")
        self.assertIn("**outside the repository**", body)
        self.assertIn("Do not invent observations", body)
        self.assertIn("`build handover check <path>`", body)
        self.assertIn("handover-file <path> yes", body)
        self.assertIn("about 12 lines", body)

    def test_quiet_output_and_the_engine_cap(self):
        body = text()
        self.assertIn("**Keep tool output quiet.**", body)
        self.assertIn("failures-only", body)
        self.assertIn("never a whole large file", body)
        self.assertEqual(handover.SHOW_BYTES, 6000)  # build handover show stops there (test_handover proves it)

    def test_overrun_and_never_compact(self):
        body = text()
        self.assertIn("Never compact.", body)
        self.assertIn("`build stop <slug> <T> reason overrun handover-file <path> yes`", body)
        self.assertIn("`STATUS: overrun`", body)
        self.assertIn("`build split`", body)
        for found in re.finditer(r"compact\w*|summari[sz]\w*", body, re.IGNORECASE):
            self.assertTrue(negated(body, found.start()), found.group(0))

    def test_base_guard_and_one_task(self):
        body = text()
        self.assertIn("stop with `STATUS: blocked`, reason \"on base branch <b>\"", body)
        self.assertIn("You complete **one** task", body)
        self.assertIn("never start another task, never launch another agent", body)

    def test_never_pushes_merges_ticks_or_edits_the_log(self):
        body = text()
        for word in ("ship push", "and-push", "ship pr", "ship merge", "ship tidy", "build tick", "build result",
                     "build launch", "claim take", "git push", "--force"):
            self.assertNotIn(word, body)
        for found in re.finditer(r"\b(push|merge|tick|edit)\w*", body, re.IGNORECASE):
            line = body[body.rfind("\n", 0, found.start()) + 1:body.find("\n", found.end())]
            if line.startswith(("description:", "  ")):
                continue
            with self.subTest(line=line):
                self.assertTrue(negated(body, found.start()) or "never" in line.lower(), line)
        self.assertIn("never push, never open or merge a pull request", body)
        self.assertIn("never edit or tick anything the engine owns (the events log", body)


class Install(unittest.TestCase):
    def test_installed_to_both_agent_paths(self):
        home = temp_dir()
        self.addCleanup(lambda: remove(home))
        done = run(home, "install")
        self.assertEqual(done.returncode, 0, done.stderr)
        json.loads(done.stdout)
        claude = home / names.CLAUDE_AGENTS / f"{NAME}.md"
        cursor = home / names.CURSOR_PLUGIN / "agents" / f"{NAME}.md"
        self.assertEqual(claude.read_bytes(), cursor.read_bytes())
        installed = claude.read_text(encoding="utf-8")
        self.assertNotIn(names.PROJECT_DIR_TOKEN, installed)
        self.assertEqual(installed, names.fill(text()))
        self.assertIn(f"~/{names.PROJECT_DIR}/engine", installed)


if __name__ == "__main__":
    unittest.main()
