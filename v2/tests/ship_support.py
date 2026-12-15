"""Temporary repos for the ship tests (2.0.0-alpha.22): the kit inside the source repo, or beside it.

Every remote is a local bare repo; nothing reaches a network. Each repo sets user.name and user.email.
"""

from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path

from support import remove, temp_dir

from crav1_2 import repos as repos_record
from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from test_add_show import run

SLUG = "feed-intake"
CODE = "sample-code"


def git(root: Path, *args: str, check: bool = True) -> str:
    env = {key: value for key, value in os.environ.items() if not key.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))}
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, env=env, check=False)
    if check and done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout


def new_repo(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q")
    git(root, "symbolic-ref", "HEAD", "refs/heads/main")
    git(root, "config", "user.name", "tester")
    git(root, "config", "user.email", "tester@example.test")
    git(root, "config", "commit.gpgsign", "false")


def bare(path: Path) -> Path:
    path.mkdir(parents=True)
    git(path, "init", "-q", "--bare")
    git(path, "symbolic-ref", "HEAD", "refs/heads/main")
    return path


def write(root: Path, files: dict[str, str]) -> None:
    for rel, body in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")


def commit_all(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD").strip()


def tree(root: Path) -> dict[str, bytes]:
    """Every file under root outside .git, with its bytes."""
    out = {}
    for path in root.rglob("*"):
        if path.is_file() and ".git" not in path.relative_to(root).parts and "__pycache__" not in path.parts:
            out[path.relative_to(root).as_posix()] = path.read_bytes()
    return out


class ShipCase(unittest.TestCase):
    """Set ``beside`` on a subclass to run the same tests with the kit in its own repo."""

    beside = False

    def setUp(self):
        self.tmp = temp_dir()
        self.addCleanup(lambda: remove(self.tmp))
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
        self.ok("ship", "branch", SLUG, "yes")

    # Helpers.
    def ok_in(self, cwd: Path, *args: str) -> dict:
        out = run(cwd, *args)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return json.loads(out.stdout)

    def ok(self, *args: str) -> dict:
        return self.ok_in(self.project, *args, *self.where)

    def refused(self, *args: str) -> str:
        out = run(self.project, *args, *self.where)
        self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
        self.assertTrue(out.stderr.startswith("Refused:"), out.stderr)
        return out.stderr

    def events(self) -> list[dict]:
        return load_jsonl((self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"), strict=True)

    def of(self, kind: str) -> list[dict]:
        return [event["data"] for event in self.events() if event["type"] == kind]

    def log_bytes(self) -> bytes:
        return (self.project / PROJECT_DIR / "events.jsonl").read_bytes()

    def clone(self, name: str = "other") -> Path:
        where = self.tmp / name
        git(self.tmp, "clone", "-q", str(self.remote), str(where))
        git(where, "config", "user.name", "person A")
        git(where, "config", "user.email", "person.a@example.com")
        git(where, "config", "commit.gpgsign", "false")
        return where
