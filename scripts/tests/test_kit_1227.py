"""Kit 1.227.0: one session-screen template for every design-session result.

Synthetic fixtures only (topic sample-topic, neutral decisions and roles).
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
DESIGN = SK / "crav1-design-architecture/scripts/design_run.py"
RUN_ENDING = SK / "crav1-tasks-ready-to-build/scripts/run_ending.py"
PAGE = ROOT / "docs/reference/session-screen.md"
BUNDLED = [SK / "crav1-docs/reference/session-screen.md",
           ROOT / "plugins/crav1/skills/crav1-docs/reference/session-screen.md"]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SharedPage(unittest.TestCase):
    def test_page_exists_and_is_small(self):
        for path in [PAGE] + BUNDLED:
            self.assertTrue(path.is_file(), path)
            self.assertLess(path.stat().st_size, 6 * 1024, path)
        self.assertLess(PAGE.stat().st_size, 3 * 1024)

    def test_page_scope_and_samples(self):
        text = PAGE.read_text(encoding="utf-8")
        self.assertIn("session output only", text)
        self.assertIn("Every other output keeps Run next first", text)
        for state in ("open", "parked", "ended"):
            self.assertIn(f"**Design session {state}: sample-topic** · `design/sample-topic`", text)
        self.assertIn("Checkpoint: Settled Resilience level.", text)

    def test_run_ending_links_the_page(self):
        for path in (ROOT / "docs/reference/run-ending.md", SK / "crav1-docs/reference/run-ending.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("## Session output (1.227.0)", text)
            self.assertIn("(session-screen.md)", text)

    def test_glossary_names_the_status_line(self):
        text = (ROOT / "docs/concepts/glossary.md").read_text(encoding="utf-8")
        entry = next(p for p in text.split("\n\n") if p.startswith("**Design session.**"))
        self.assertIn("starts with the bold session status line", entry)

    def test_check_ending_accepts_a_status_line_first(self):
        mod = load(RUN_ENDING, "run_ending_1227")
        text = "\n".join([
            "**Design session open: sample-topic** · `design/sample-topic`", "",
            "Checkpoint: Settled Resilience level.", "",
            "Run next:", "Next decision:", "`/crav1-design-architecture sample-topic next`", "",
            "Other commands:", "Park:", "`/crav1-design-architecture sample-topic park`", "",
            "Decisions: 2 open, next: Where the API gateway runs", ""])
        self.assertEqual(mod.check_ending(text), [])


dr = load(DESIGN, "design_run_1227")

TOPIC = "sample-topic"
FIRST, SECOND, THIRD = "Resilience level", "Where the API gateway runs", "Who runs the network rules"
GOAL = {"ask": "move the API gateway", "end_goal": "The API gateway runs where it is easy to operate.",
        "drivers": ["One team runs the gateway."], "constraints": ["Test comes before production."],
        "criteria": ["Easy to operate", "Can be tried in test first"],
        "design": "gateway-first", "decisions": [FIRST, SECOND, THIRD]}
SETTLE = {"chosen": "Zone redundant", "options": [{"name": "Zone redundant"}, {"name": "Single zone"}],
          "why": "one zone may fail", "deciders": "person A", "end_state": "The gateway runs in two zones."}
LONG_Q = ("How long must gateway access logs be kept before they are deleted, and does the retention differ "
          "between test and production?")
STATUS_RE = re.compile(r"^\*\*Design session (open|parked|ended): (\S+)\*\* · `design/(\S+)`$")


def run(root, *args, inp=None):
    argv = ["--root", str(root)] + list(args)
    if inp is not None:
        f = Path(root) / ".input.json"
        f.write_text(json.dumps(inp), encoding="utf-8")
        argv += ["--input", str(f)]
    out = io.StringIO()
    with redirect_stdout(out):
        code = dr.main(argv)
    (Path(root) / ".input.json").unlink(missing_ok=True)
    return code, out.getvalue()


def commands_in(text: str) -> list[str]:
    return re.findall(r"^`([/$][^`]+)`$", text, re.M)


def run_next_commands(text: str) -> list[str]:
    lines = text.splitlines()
    start = lines.index("Run next:")
    found = []
    for line in lines[start + 1:]:
        if line == "Other commands:" or (line and not line.startswith("`") and not line.endswith(":")):
            break
        if line.startswith("`"):
            found.append(line)
    return found


class SessionScreens(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "docs/architecture").mkdir(parents=True)
        (self.root / "docs/architecture/spec.md").write_text("# Architecture\n\n## Confirmed\n\n- gateway runs.\n",
                                                             encoding="utf-8")
        self.ok("create", "--topic", TOPIC, inp=GOAL)
        self.ok("next", "--topic", TOPIC)  # the session stores the decision opened: Resilience level
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=SETTLE)
        self.ok("question", "--topic", TOPIC, "--decision", SECOND, "--text", f"{LONG_Q} (Platform owner)")

    def tearDown(self):
        self._tmp.cleanup()

    def ok(self, *args, inp=None):
        code, out = run(self.root, *args, inp=inp)
        self.assertEqual(code, 0, out)
        return json.loads(out) if out.strip().startswith("{") else out

    def assert_session(self, text: str, state: str, park: bool):
        first = text.splitlines()[0]
        found = STATUS_RE.match(first)
        self.assertTrue(found, first)
        self.assertEqual(found.groups(), (state, TOPIC, TOPIC))
        cmds = commands_in(text)
        self.assertEqual(len(cmds), len(set(cmds)), text)
        self.assertEqual(len(run_next_commands(text)), 1, text)
        self.assertEqual(sum(c.endswith(" park") for c in cmds), 1 if park else 0, text)
        self.assertEqual(text.count(SECOND), 1 if state != "ended" or "Decisions:" in text else 0, text)
        for gone in ("Where:", "Needs doing:", "Step:", "Session parked", "Session ended", "Waiting: nothing"):
            self.assertNotIn(gone, text)
        self.assertNotIn("…", text)
        # Each fact once: no line is repeated.
        lines = [ln for ln in text.splitlines() if ln.strip()]
        self.assertEqual(len(lines), len(set(lines)), text)

    def test_open_screen(self):
        text = self.ok("screen", "--topic", TOPIC)
        self.assert_session(text, "open", park=True)
        self.assertEqual(run_next_commands(text), [f"`/crav1-design-architecture {TOPIC} next`"])
        self.assertIn("Other commands:", text)
        self.assertIn(f"Decisions: 2 open, next: {SECOND}", text)
        self.assertIn(f"Last worked on: {FIRST} (settled)", text)
        self.assertIn("Waiting: Platform owner, asked ", text)
        self.assertIn(f"- {LONG_Q}", text)
        self.assertIn("Uncommitted: none.", text)
        self.assertIn("Proposal: none.", text)
        self.assertEqual(text, self.ok("resume", "--topic", TOPIC))

    def test_last_worked_on_left_out_when_it_is_the_next_decision(self):
        self.ok("next", "--topic", TOPIC)
        text = self.ok("screen", "--topic", TOPIC)
        self.assertNotIn("Last worked on", text)
        self.assertEqual(text.count(SECOND), 1)

    def test_reopened_screen(self):
        self.ok("end", "--topic", TOPIC)
        text = self.ok("reopen", "--topic", TOPIC)
        self.assert_session(text, "open", park=True)
        self.assertEqual(text, self.ok("screen", "--topic", TOPIC))

    def test_park_reply_and_parked_screen(self):
        reply = self.ok("park", "--topic", TOPIC)["screen"]
        self.assert_session(reply, "parked", park=False)
        # 1.230.0: reopen, since the plain command leaves a parked session parked.
        self.assertEqual(run_next_commands(reply), [f"`/crav1-design-architecture {TOPIC} reopen`"])
        self.assertIn("Open the session:", reply)
        self.assertIn(f"`/crav1-design-architecture {TOPIC} next`", reply.split("Other commands:")[1])
        self.assertEqual(reply.strip(), self.ok("screen", "--topic", TOPIC).strip())

    def test_end_reply_and_ended_screen(self):
        reply = self.ok("end", "--topic", TOPIC)
        self.assert_session(reply, "ended", park=False)
        self.assertEqual(commands_in(reply), [f"/crav1-design-architecture {TOPIC} reopen"])
        self.assertNotIn("Other commands:", reply)
        self.assertNotIn("Last worked on", reply)
        self.assertEqual(reply, self.ok("screen", "--topic", TOPIC))
        self.assertEqual(self.ok("close", "--topic", TOPIC), reply)

    def test_open_session_ending(self):
        text = self.ok("ending", "--topic", TOPIC, inp={"phase": "design", "checkpoint": f"Settled {FIRST}."})
        self.assert_session(text, "open", park=True)
        lines = text.splitlines()
        self.assertEqual(lines[2], f"Checkpoint: Settled {FIRST}.")
        self.assertEqual(lines[4], "Run next:")
        self.assertEqual(text.count(FIRST), 1)  # the checkpoint names it; Last worked on is left out
        self.assertIn(f"Decisions: 2 open, next: {SECOND}", text)

    def test_parked_ending(self):
        self.ok("park", "--topic", TOPIC)
        text = self.ok("ending", "--topic", TOPIC, inp={"phase": "design", "parked": True})
        self.assert_session(text, "parked", park=False)

    def test_questions_and_stages(self):
        for word in ("questions", "stages-list"):
            text = self.ok(word, "--topic", TOPIC)
            self.assertTrue(STATUS_RE.match(text.splitlines()[0]), text)
            self.assertEqual(run_next_commands(text), [f"`/crav1-design-architecture {TOPIC}`"])
            self.assertIn("Back to the session:", text)
            self.assertNotIn("These are the", text)

    def test_long_waiting_question_in_full(self):
        lines = dr._waiting_lines([{"text": f"{LONG_Q} (Platform owner)", "asked": "2026-12-09"},
                                   {"text": "Which network carries the traffic? (Platform owner)", "asked": "2026-12-09"}])
        self.assertEqual(lines, ["Waiting: Platform owner, asked 2026-12-09:", f"- {LONG_Q}",
                                 "- Which network carries the traffic?"])
        self.assertFalse(hasattr(dr, "_WAIT_MAX"))

    def test_every_decision_settled(self):
        for title in (SECOND, THIRD):
            self.ok("settle", "--topic", TOPIC, "--decision", title, inp=SETTLE)
        text = self.ok("screen", "--topic", TOPIC)
        self.assertIn("Decisions: every decision is settled.", text)
        self.assertEqual(run_next_commands(text), [f"`/crav1-design-architecture {TOPIC} stages`"])

    def test_no_topic_keeps_run_next_first(self):
        self.assertTrue(self.ok("screen").startswith("Run next:"))
        self.assertTrue(self.ok("screen", "--topic", "other-topic").startswith("Run next:"))

    def test_vendor_codex_prefix(self):
        out = subprocess.run([sys.executable, str(DESIGN), "--vendor", "codex", "--root", str(self.root),
                              "screen", "--topic", TOPIC], capture_output=True, text=True, check=True).stdout
        self.assertTrue(STATUS_RE.match(out.splitlines()[0]), out)
        self.assertIn(f"`$crav1-design-architecture {TOPIC} next`", out)
        self.assertNotIn("`/crav1-", out)


class SkillText(unittest.TestCase):
    OLD = ("starts with Run next and one reason", "`Run next` comes first, with one reason line",
           "Run next comes first, with one reason line", "stay near 120 characters",
           "Prints Session parked", "prints `Session parked`", "prints `Session ended`",
           "a checkpoint plus the status line")

    def test_no_kit_text_keeps_the_old_screen_shape(self):
        skill = SK / "crav1-design-architecture"
        paths = [skill / "SKILL.md", *sorted((skill / "references").glob("*.md")),
                 *sorted((SK / "crav1-docs").rglob("*.md")), ROOT / "docs/from-design-architecture.md",
                 ROOT / "docs/reference/skills/crav1-design-architecture.md"]
        for path in paths:
            text = path.read_text(encoding="utf-8")
            for old in self.OLD:
                # A dated 1.201.1 in-depth line records history; the current rule is what counts.
                hits = [ln for ln in text.splitlines() if old in ln and not ln.lstrip("- ").startswith("1.20")]
                self.assertEqual(hits, [], f"{path}: {old}")

    def test_session_page_points_at_the_shared_rule(self):
        text = (SK / "crav1-design-architecture/references/session.md").read_text(encoding="utf-8")
        self.assertIn("crav1-docs/reference/session-screen.md", text)
        self.assertNotIn("Step: <decision>", text)
        skill = (SK / "crav1-design-architecture/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("the session status line first, then the checkpoint, then `Run next`", skill)


CHECK = ROOT / "scripts/check-skill-docs-touched.py"


class MarkerCheck(unittest.TestCase):
    SKILL = ".cursor/skills/crav1/sample-skill"

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True).stdout

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, msg):
        self.git("add", "-A")
        self.git("-c", "user.name=Person A", "-c", "user.email=person-a@example.invalid", "commit", "-q", "-m", msg)

    def set_versions(self, marker, script):
        self.write(f"{self.SKILL}/SKILL.md", f"---\nname: sample-skill\n---\n\n<!-- Skill files: {marker} -->\n\n# Sample\n")
        self.write(f"{self.SKILL}/scripts/run.py", f'SKILL_VERSION = "{script}"\n')

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.git("init", "-q", "-b", "main")
        self.set_versions("1.200.0", "1.200.0")
        self.write(f"{self.SKILL}/references/session.md", "# Session\n")
        self.write(".cursor/skills/crav1/plain-skill/SKILL.md", "# Plain, no marker\n")
        self.commit("base")
        self.git("switch", "-q", "-c", "work")
        self.mod = load(CHECK, "check_skill_docs_1227")

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, base="main"):
        return self.mod.marker_check(base, "HEAD", cwd=str(self.root))

    def test_changed_files_without_a_bump_fail(self):
        self.write(f"{self.SKILL}/references/session.md", "# Session\n\nNew rule.\n")
        self.write(".cursor/skills/crav1/plain-skill/notes.md", "no marker, no rule\n")
        self.commit("change")
        problems, lines = self.check()
        self.assertEqual(problems, ["sample-skill"])
        self.assertIn("Skill files stays 1.200.0", "\n".join(lines))

    def test_mirror_change_counts(self):
        self.write("plugins/crav1/skills/sample-skill/scripts/run.py", 'SKILL_VERSION = "1.200.0"\n# mirror\n')
        self.commit("mirror")
        self.assertEqual(self.check()[0], ["sample-skill"])

    def test_bumped_marker_passes(self):
        self.write(f"{self.SKILL}/references/session.md", "# Session\n\nNew rule.\n")
        self.set_versions("1.201.0", "1.201.0")
        self.commit("change and bump")
        problems, lines = self.check()
        self.assertEqual(problems, [])
        self.assertIn("ok   sample-skill: Skill files 1.201.0 (was 1.200.0)", lines)

    def test_marker_and_script_version_differ(self):
        self.set_versions("1.201.0", "1.200.0")
        self.commit("half bump")
        problems, lines = self.check()
        self.assertEqual(problems, ["sample-skill"])
        self.assertIn("SKILL_VERSION 1.200.0", "\n".join(lines))

    def test_no_base_is_skipped_with_one_line(self):
        problems, lines = self.check(base="origin/missing")
        self.assertEqual(problems, [])
        self.assertEqual(len(lines), 1)
        self.assertIn("the base comparison is skipped", lines[0])
        proc = subprocess.run([sys.executable, str(CHECK), "origin/missing", "HEAD"], cwd=self.root,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_unchanged_skill_passes(self):
        self.write("README.md", "other\n")
        self.commit("other")
        self.assertEqual(self.check(), ([], []))

    def test_this_repo_markers_match(self):
        # 1.228.0: a later release bumps the marker; it must match the script and be 1.227.0 or newer.
        skill = (SK / "crav1-design-architecture/SKILL.md").read_text(encoding="utf-8")
        marker = re.search(r"<!-- Skill files: (\d+\.\d+\.\d+) -->", skill)
        self.assertIsNotNone(marker)
        self.assertEqual(marker.group(1), dr.SKILL_VERSION)
        self.assertGreaterEqual(tuple(int(n) for n in dr.SKILL_VERSION.split(".")), (1, 227, 0))


if __name__ == "__main__":
    unittest.main()
