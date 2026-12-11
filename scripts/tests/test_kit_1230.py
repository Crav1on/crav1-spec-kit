"""Kit 1.230.0: fixes from a maintainer review of one 1.x design session.

Synthetic fixtures only (topic sample-topic, neutral decisions and roles).
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
DESIGN_SKILL = SK / "crav1-design-architecture"
DESIGN = DESIGN_SKILL / "scripts/design_run.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


dr = load(DESIGN, "design_run_1230")

TOPIC = "sample-topic"
FIRST, SECOND, THIRD = "Resilience level", "Where the API gateway runs", "Who runs the network rules"
GOAL = {"ask": "move the API gateway", "end_goal": "The API gateway runs where it is easy to operate.",
        "drivers": ["One team runs the gateway."], "constraints": ["Test comes before production."],
        "criteria": ["Easy to operate"], "design": "gateway-first", "decisions": [FIRST, SECOND, THIRD]}
SETTLE = {"chosen": "Zone redundant", "options": [{"name": "Zone redundant"}, {"name": "Single zone"}],
          "why": "one zone may fail", "deciders": "person A", "end_state": "The gateway runs in two zones."}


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


def run_next_command(text: str) -> str:
    lines = text.splitlines()
    start = lines.index("Run next:")
    return next(line.strip("`") for line in lines[start + 1:] if line.startswith("`"))


class DesignCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "docs/architecture").mkdir(parents=True)
        (self.root / "docs/architecture/spec.md").write_text("# Architecture\n\n## Confirmed\n\n- gateway runs.\n",
                                                             encoding="utf-8")
        self.ok("create", "--topic", TOPIC, inp=GOAL)

    def tearDown(self):
        self._tmp.cleanup()

    def ok(self, *args, inp=None):
        code, out = run(self.root, *args, inp=inp)
        self.assertEqual(code, 0, out)
        return json.loads(out) if out.strip().startswith("{") else out

    def status(self) -> str:
        return dr.load_session(self.root, TOPIC)["status"]

    def follow(self, command: str):
        """Run a printed command the way the skill routes it: the word after the topic picks the move."""
        words = command.split()
        self.assertEqual(words[:2], ["/crav1-design-architecture", TOPIC], command)
        word = words[2] if len(words) > 2 else ""
        move = dr.cmd_route(type("A", (), {"word": word, "idea": "", "headless": False})()) if word else "screen"
        return self.ok(move, "--topic", TOPIC)


# ---------- 1. Opening a parked session ----------

class ParkedRunNextOpens(DesignCase):
    def test_run_next_on_the_parked_screen_unparks(self):
        screen = self.ok("park", "--topic", TOPIC)["screen"]
        self.assertEqual(self.status(), "parked")
        command = run_next_command(screen)
        self.assertEqual(command, f"/crav1-design-architecture {TOPIC} reopen")
        out = self.follow(command)
        self.assertEqual(self.status(), "open")
        self.assertTrue(out.startswith(f"**Design session open: {TOPIC}**"), out)
        self.assertEqual(dr.Topic(self.root, TOPIC).design("gateway-first")["status"], "open")

    def test_parked_screen_never_recommends_a_move_that_leaves_it_parked(self):
        self.ok("park", "--topic", TOPIC)
        for screen in (self.ok("screen", "--topic", TOPIC), self.ok("resume", "--topic", TOPIC),
                       self.ok("ending", "--topic", TOPIC, inp={"phase": "design", "parked": True})):
            self.assertEqual(self.status(), "parked")
            command = run_next_command(screen)
            self.follow(command)
            self.assertNotEqual(self.status(), "parked", command)
            self.ok("park", "--topic", TOPIC)

    def test_the_plain_command_still_leaves_it_parked(self):
        self.ok("park", "--topic", TOPIC)
        self.follow(f"/crav1-design-architecture {TOPIC}")
        self.assertEqual(self.status(), "parked")


if __name__ == "__main__":
    unittest.main()
