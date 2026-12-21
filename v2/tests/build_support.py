"""Temporary repos for the claim and build tests (2.0.0-alpha.23), in both setups.

The same two setups as the ship tests (``ship_support``): the kit inside the source repo, or the kit in its own
repo beside the code repo (``repo sample-code`` from the SoT ``repos.json``). Three tasks are added (T3 after T2)
before ``ship branch`` records ``feat/<slug>`` with them. Every remote is a local bare repo; nothing reaches a
network. The engine words run in this process, so host and launcher calls can be replayed.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from support import remove, temp_dir

from crav1_2 import repos as repos_record
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events, show_state
from crav1_2.ulid import ulid
from ship_support import CODE, SLUG, bare, commit_all, git, new_repo, tree, write
from test_add_show import run

SAMPLE = """done: added `claim take|release` in claims.py; new word in cli.py
checked: tests/test_claims.py 14 passed
decided: refuse 2nd claim on same task (plan C094) rather than warn
watch: claims read the log via view_model.task_state, not ready_check
left: none
"""
OPEN_ITEMS = """done: started the parser in src/app.py
checked: none
decided: none
watch: the parser needs the sample file
left:
- one test fails: `python3 -m unittest tests.test_app -k parse`
"""


class BuildCase(unittest.TestCase):
    """Set ``beside`` on a subclass to run the same tests with the kit in its own repo."""

    beside = False

    def setUp(self):
        self.tmp = temp_dir()
        self.addCleanup(lambda: remove(self.tmp))
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: remove(self.outside))
        self.remote = bare(self.tmp / "remote.git")
        if self.beside:
            self.project = self.tmp / "kit"
            self.code = self.tmp / "code"
            new_repo(self.project)
            new_repo(self.code)
            self.ok_in(self.project, "init")
            entry = {"repo": CODE, "location": "../code"}
            (self.project / repos_record.REPOS).parent.mkdir(parents=True, exist_ok=True)
            (self.project / repos_record.REPOS).write_bytes(repos_record.to_bytes([entry]))
            commit_all(self.project, "kit")
            write(self.code, {"src/app.py": "print('app')\n", "README.md": "Sample\n"})
            commit_all(self.code, "base")
            self.where = ["repo", CODE]
        else:
            self.project = self.code = self.tmp / "work"
            new_repo(self.project)
            self.ok_in(self.project, "init")
            write(self.code, {"src/app.py": "print('app')\n", "README.md": "Sample\n"})
            commit_all(self.code, "base")
            self.where = []
        git(self.code, "remote", "add", "origin", str(self.remote))
        git(self.code, "push", "-q", "-u", "origin", "main")
        self.ok_in(self.project, "task-add", SLUG, "Add the nightly import", "yes")
        self.ok_in(self.project, "task-add", SLUG, "Check the import rows", "yes")
        self.ok_in(self.project, "task-add", SLUG, "Report the import result", "after", "T2", "yes")
        self.ok("ship", "branch", SLUG, "yes")
        self.branch = f"feat/{SLUG}"

    # Helpers.
    def ok_in(self, cwd: Path, *args: str) -> dict:
        out = run(cwd, *args)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return json.loads(out.stdout)

    def ok(self, *args: str) -> dict:
        return self.ok_in(self.project, *args, *self.where)

    def cli_refused(self, *args: str) -> str:
        out = run(self.project, *args, *self.where)
        self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
        self.assertTrue(out.stderr.startswith("Refused:"), out.stderr)
        return out.stderr

    def call(self, func, *words: str) -> dict:
        """One engine word in this process, with the setup's repo words."""
        return func(self.project, [*words, *self.where])

    def refused(self, func, *words: str) -> str:
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.call(func, *words)
        self.assertTrue(caught.exception.message.startswith("Refused:"), caught.exception.message)
        self.assertEqual(self.log_bytes(), before)
        return caught.exception.message

    def events(self) -> list[dict]:
        return load_jsonl((self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"), strict=True)

    def of(self, kind: str) -> list[dict]:
        return [event["data"] for event in self.events() if event["type"] == kind]

    def log_bytes(self) -> bytes:
        return (self.project / PROJECT_DIR / "events.jsonl").read_bytes()

    def trees(self) -> tuple[dict, dict]:
        return tree(self.project), tree(self.code)

    def state(self) -> dict:
        return show_state(self.project)

    def task(self, handle: str) -> str:
        state = self.state()
        return next(task for task, name in vm.task_handles(state).items() if name == handle)

    def as_person(self, person: str, events: list[dict]) -> None:
        """Append events written by another person: git user.name is theirs while the line is written."""
        git(self.project, "config", "user.name", person)
        try:
            append_events(self.project, events)
        finally:
            git(self.project, "config", "user.name", "tester")

    def handover_file(self, text: str = SAMPLE, name: str = "handover.md") -> str:
        path = self.outside / name
        path.write_text(text, encoding="utf-8")
        return str(path)


def raw(kind: str, data: dict, at: str | None = None) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": at or now_utc(), "by": "engine", "type": kind, "data": data}


__all__ = ["BuildCase", "CODE", "SLUG", "SAMPLE", "OPEN_ITEMS", "raw", "git", "write", "commit_all", "subprocess"]
