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
# The tools a fixture may answer: the hosts, and (2.0.0-alpha.23) the build launcher, matched by its command
# name, so a launcher set through CRAV1_RUN_LAUNCHER as a full path is answered too.
HOST_TOOLS = ("gh", "az", "crav1-run")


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


class ReplayMany:
    """Several fixture cases at once (2.0.0-alpha.22, the ship words).

    ``pairs`` is a list of (fixture, case). A host call takes the first unused pair whose fixture ``match``
    begins the command, else the last pair it matched; a call no pair matches fails, as in ``Replay``.
    ``git remote`` answers the first fixture's remote; every other git command runs for real, so ship tests
    work on temporary repos with a local bare remote. ``hosts`` collects every gh, az and launcher call.
    """

    def __init__(self, pairs: list[tuple[str, str]], real) -> None:
        self.entries = []
        for pair in pairs:
            # A third item (2.0.0-alpha.39) changes the case's stdout for this test only, as with_head does.
            name, which = pair[0], pair[1]
            data = fixture(name)
            case = data["cases"][which]
            if len(pair) > 2 and pair[2] is not None:
                case = {**case, "stdout": pair[2](json.loads(json.dumps(case.get("stdout"))))}
            self.entries.append({"match": tuple(data["match"]), "case": case, "used": False,
                                 "name": f"{name}:{which}"})
        self.remote = fixture(pairs[0][0])["remote"] if pairs else ""
        self.real = real
        self.calls: list[tuple[list[str], dict]] = []
        self.hosts: list[list[str]] = []

    def __call__(self, cmd, **kwargs):
        named = [Path(cmd[0]).name, *cmd[1:]]
        if named[:2] == ["git", "remote"]:
            self.calls.append((cmd, kwargs))
            return subprocess.CompletedProcess(cmd, 0, "origin\n" if len(named) == 2 else self.remote + "\n", "")
        if named[0] not in HOST_TOOLS:
            return self.real(cmd, **kwargs)
        self.calls.append((cmd, kwargs))
        self.hosts.append(named)
        hits = [entry for entry in self.entries if tuple(named[:len(entry["match"])]) == entry["match"]]
        fresh = [entry for entry in hits if not entry["used"]]
        entry = fresh[0] if fresh else (hits[-1] if hits else None)
        if entry is None:
            return subprocess.CompletedProcess(cmd, 1, "", "replay: no fixture for this call")
        entry["used"] = True
        out = entry["case"].get("stdout", "")
        text = out if isinstance(out, str) else json.dumps(out)
        return subprocess.CompletedProcess(cmd, int(entry["case"].get("exit", 0)), text, entry["case"].get("stderr", ""))


def with_head(sha: str):
    """A stdout change (2.0.0-alpha.39): the pull request read reports ``sha`` as its head, on either host."""

    def change(stdout):
        if isinstance(stdout, dict) and "headRefOid" in stdout:
            stdout["headRefOid"] = sha
        elif isinstance(stdout, dict) and "lastMergeSourceCommit" in stdout:
            stdout["lastMergeSourceCommit"] = {"commitId": sha}
        return stdout

    return change


@contextmanager
def replay_many(pairs: list[tuple[str, str]]):
    """Run the block with gh and az answered from the fixture cases; git runs for real except ``git remote``."""
    fake = ReplayMany(pairs, subprocess.run)
    with mock.patch.object(host_read.subprocess, "run", fake), \
            mock.patch.object(host_read.shutil, "which", lambda tool: f"/usr/bin/{tool}"), \
            mock.patch.dict(os.environ, {"CRAV1_HOST_TIMEOUT": ""}, clear=False):
        os.environ.pop("CRAV1_NO_HOST_LOOKUP", None)
        yield fake


@contextmanager
def replay(name: str, which: str):
    """Run the block with host calls answered from one fixture case. Yields the stand-in (its ``calls``)."""
    fake = Replay(name, which)
    with mock.patch.object(host_read.subprocess, "run", fake), \
            mock.patch.object(host_read.shutil, "which", lambda tool: f"/usr/bin/{tool}"), \
            mock.patch.dict(os.environ, {"CRAV1_HOST_TIMEOUT": ""}, clear=False):
        os.environ.pop("CRAV1_NO_HOST_LOOKUP", None)
        yield fake
