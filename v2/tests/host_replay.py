"""Replay hand-written host fixtures through the engine's host-call path (2.0.0-alpha.21).

A fixture file in ``host_fixtures/`` with ``cases`` holds, per case, what one
``gh`` or ``az`` call prints: ``exit``, ``stdout`` (JSON or text) and
``stderr``. ``replay(name, case)`` stands in for ``subprocess.run`` inside
``crav1_2.host_read`` only, so the real path still runs: argument lists, the
read-only guard, timeouts. No test starts a real host tool.
"""

from __future__ import annotations

import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from crav1_2 import host_read

FIXTURES = Path(__file__).resolve().parent / "host_fixtures"


def fixture(name: str) -> dict:
    """One fixture file by name, with or without ``.json``."""
    path = FIXTURES / (name if name.endswith(".json") else name + ".json")
    return json.loads(path.read_text(encoding="utf-8"))


def case(name: str, which: str) -> dict:
    return fixture(name)["cases"][which]


class Replay:
    """A stand-in for subprocess.run: git remote answers the fixture's remote; the fixture's call answers its case."""

    def __init__(self, name: str, which: str) -> None:
        data = fixture(name)
        self.match = tuple(data["match"])
        self.remote = data["remote"]
        self.case = data["cases"][which]
        self.calls: list[tuple[list[str], dict]] = []

    def __call__(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        named = [Path(cmd[0]).name, *cmd[1:]]
        if named[:2] == ["git", "remote"]:
            return subprocess.CompletedProcess(cmd, 0, "origin\n" if len(named) == 2 else self.remote + "\n", "")
        if tuple(named[:len(self.match)]) == self.match:
            out = self.case.get("stdout", "")
            text = out if isinstance(out, str) else json.dumps(out)
            return subprocess.CompletedProcess(cmd, int(self.case.get("exit", 0)), text, self.case.get("stderr", ""))
        return subprocess.CompletedProcess(cmd, 1, "", "replay: no fixture for this call")


@contextmanager
def replay(name: str, which: str):
    """Run the block with host calls answered from one fixture case. Yields the stand-in (its ``calls``)."""
    fake = Replay(name, which)
    with mock.patch.object(host_read.subprocess, "run", fake), \
            mock.patch.object(host_read.shutil, "which", lambda tool: f"/usr/bin/{tool}"), \
            mock.patch.dict(os.environ, {"CRAV1_HOST_TIMEOUT": ""}, clear=False):
        os.environ.pop("CRAV1_NO_HOST_LOOKUP", None)
        yield fake
