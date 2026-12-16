"""verify deps (2.0.0-alpha.24; C100), in both setups.

Fake ``podman`` and ``docker`` executables in a temporary ``PATH`` print recorded-shaped JSON (podman one array,
docker one object a line) and log every call, so the tests can prove nothing was started, stopped or removed.
No real container runtime is called. The PATH holds only the fakes and a link to git.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import sys
import unittest
from pathlib import Path
from unittest import mock

from build_support import SLUG, BuildCase, write

from crav1_2 import verify_deps
from crav1_2.verify import verify_word

COMPOSE = """services:
  db:
    image: example.com/sample-db:1
    ports:
      - "55432:5432"
  cache:
    container_name: sample-cache
    ports:
      - 127.0.0.1:56379:6379/tcp
"""
PYPROJECT = """[project]
name = "sample-project"
urls = { home = "http://localhost:59999" }

[tool.pytest.ini_options]
addopts = "-q"
env = [
    "SAMPLE_URL=http://localhost:58080/health",
]

[tool.sample-search]
host = "127.0.0.1"
port = 59200
"""
FAKE = """#!{python}
import json, os, sys, time
name = os.path.basename(sys.argv[0])
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps([name] + sys.argv[1:]) + "\\n")
if os.environ.get("FAKE_SLEEP_" + name):
    time.sleep(float(os.environ["FAKE_SLEEP_" + name]))
sys.stdout.write(open(os.environ["FAKE_OUT_" + name], encoding="utf-8").read())
"""


def podman_json(db: str | None, cache: str | None) -> str:
    items = []
    if db:
        items.append({"Names": ["sample-db-1"], "State": db, "Labels": {"com.docker.compose.service": "db"}})
    if cache:
        items.append({"Names": ["sample-cache"], "State": cache, "Labels": None})
    return json.dumps(items)


def docker_json(db: str | None, cache: str | None) -> str:
    lines = []
    if db:
        lines.append(json.dumps({"Names": "sample_db_1", "State": db,
                                 "Labels": "com.docker.compose.project=sample,com.docker.compose.service=db"}))
    if cache:
        lines.append(json.dumps({"Names": "sample-cache", "State": cache, "Labels": ""}))
    return "\n".join(lines) + ("\n" if lines else "")


class Deps(BuildCase):
    beside = False

    def setUp(self):
        super().setUp()
        self.bin = self.outside / "bin"
        self.bin.mkdir()
        os.symlink(shutil.which("git"), self.bin / "git")
        self.log = self.outside / "calls.log"
        self.log.write_text("", encoding="utf-8")
        self.env = {"PATH": str(self.bin), "FAKE_LOG": str(self.log)}

    def runtime(self, name: str, out: str, sleep: float | None = None) -> None:
        path = self.bin / name
        path.write_text(FAKE.format(python=sys.executable), encoding="utf-8")
        path.chmod(0o755)
        (self.outside / f"{name}.json").write_text(out, encoding="utf-8")
        self.env[f"FAKE_OUT_{name}"] = str(self.outside / f"{name}.json")
        if sleep:
            self.env[f"FAKE_SLEEP_{name}"] = str(sleep)

    def deps(self) -> dict:
        before = self.log_bytes()
        with mock.patch.dict(os.environ, self.env):
            out = self.call(verify_word, "deps", SLUG)
        self.assertEqual(self.log_bytes(), before)
        for call in self.calls():
            self.assertEqual(call[1:], ["ps", "-a", "--format", "json"], call)  # never start, stop or rm
        return out

    def calls(self) -> list[list[str]]:
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def states(self, out: dict) -> dict[str, str]:
        return {row["name"]: row["state"] for row in out["dependencies"]}

    def compose(self) -> None:
        write(self.code, {"compose.yaml": COMPOSE})

    def test_the_four_states_for_each_runtime(self):
        self.compose()
        for name, shape in (("podman", podman_json), ("docker", docker_json)):
            for db, cache, want in (("running", "running", {"db": "running", "cache": "running"}),
                                    ("exited", "running", {"db": "stopped", "cache": "running"}),
                                    (None, "running", {"db": "no-container", "cache": "running"})):
                with self.subTest(runtime=name, db=db):
                    for path in self.bin.iterdir():
                        if path.name != "git":
                            path.unlink()
                    self.runtime(name, shape(db, cache))
                    out = self.deps()
                    self.assertEqual(out["runtime"], name)
                    self.assertEqual(self.states(out), want)
                    if want["db"] == "running":
                        self.assertNotIn("BLOCKER", out["text"])
                        self.assertIn("`verify show feed-intake`", out["ending"])
                    else:
                        self.assertTrue(out["text"].startswith("BLOCKER: db is not running"), out["text"])
                        self.assertIn("start, skip or stop", out["ending"])
                        self.assertIn("Skipped tests", out["ending"])
        self.assertIn("db (compose.yaml, port 55432)", out["text"])
        self.assertIn(f"`docker compose -f compose.yaml up -d db`", out["text"])

    def test_podman_is_preferred(self):
        self.compose()
        self.runtime("podman", podman_json("running", "running"))
        self.runtime("docker", docker_json("exited", "exited"))
        out = self.deps()
        self.assertEqual(out["runtime"], "podman")
        self.assertEqual([call[0] for call in self.calls()], ["podman"])

    def test_a_runtime_that_times_out_falls_to_the_next(self):
        self.compose()
        self.runtime("podman", podman_json("running", "running"), sleep=3)
        self.runtime("docker", docker_json("running", "running"))
        with mock.patch.object(verify_deps, "TIMEOUT", 1):
            out = self.deps()
        self.assertEqual(out["runtime"], "docker")
        self.assertIn("podman gave no answer within 1 s", out["text"])

    def test_no_runtime_checks_the_local_port(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]
        closed = socket.socket()
        closed.bind(("127.0.0.1", 0))
        free = closed.getsockname()[1]
        closed.close()
        write(self.code, {".env.example": f"DB_PORT={port}\nCACHE_PORT={free}\nAPP_NAME=sample\n"})
        out = self.deps()
        self.assertEqual(self.states(out), {"db": "no-runtime", "cache": "no-runtime"})
        self.assertIn(f"port {port} listening", out["text"])
        self.assertIn(f"port {free} closed", out["text"])
        self.assertEqual(out["down"], ["cache"])
        self.assertEqual(self.calls(), [])

    def test_no_dependency_files(self):
        self.runtime("podman", podman_json("running", None))
        out = self.deps()
        self.assertEqual(out["dependencies"], [])
        self.assertIn("No dependency files", out["text"])
        self.assertIn("`verify show feed-intake`", out["ending"])
        self.assertEqual(self.calls(), [])  # nothing to look for: the runtime is not asked

    def test_a_live_address_gets_the_health_command_and_nothing_runs(self):
        self.ok_in(self.project, "task-add", SLUG, "Check https://example.com/health after deploy", "yes")
        out = self.deps()
        self.assertIn("Live: T4 names https://example.com/health", out["text"])
        self.assertIn("`curl -fsS https://example.com/health`", out["text"])

    def test_a_tool_section_names_a_local_port(self):
        write(self.code, {"pyproject.toml": PYPROJECT})
        self.runtime("podman", podman_json("running", None))
        out = self.deps()
        self.assertEqual([(row["name"], row["file"], row["ports"]) for row in out["dependencies"]],
                         [("localhost:58080", "pyproject.toml", [58080]), ("sample-search", "pyproject.toml", [59200])])
        self.assertIn("localhost:58080 (pyproject.toml, port 58080): no-container (podman)", out["text"])
        self.assertNotIn("59999", out["text"])  # [project] is not a [tool.*] table
        self.assertTrue(out["text"].startswith("BLOCKER: localhost:58080, sample-search are not running"))
        self.assertIn("start it as the repository's docs say", out["text"])

    def test_pytest_ini_tox_ini_setup_cfg_and_a_documented_file(self):
        write(self.code, {
            "pytest.ini": "[pytest]\naddopts = -q -p no:cacheprovider\nenv =\n    CACHE_URL=redis://localhost:56380/0\n",
            "tox.ini": "[testenv]\nsetenv =\n    DATABASE_URL = postgresql+psycopg://sample:s3cret@127.0.0.1:55433/sample\n",
            "setup.cfg": "[metadata]\nurl = http://localhost:58082\n\n[tool:pytest]\nbase_url = http://localhost:58081\n",
            "README.md": "Tests read `test-settings.ini`; see also config/other.ini.\n",
            "test-settings.ini": "[search]\nhost = localhost\nport = 59201\n",
            "config/other.ini": "[x]\nurl = http://localhost:58083\n",
        })
        self.runtime("docker", docker_json("running", None))
        out = self.deps()
        self.assertEqual([(row["name"], row["file"], row["ports"]) for row in out["dependencies"]],
                         [("redis", "pytest.ini", [56380]), ("postgresql", "tox.ini", [55433]),
                          ("localhost:58081", "setup.cfg", [58081]), ("localhost:59201", "test-settings.ini", [59201])])
        self.assertEqual(out["runtime"], "docker")
        for secret in ("s3cret", "sample:", "psycopg", "58082", "58083"):
            self.assertNotIn(secret, out["text"])
        self.assertIn("postgresql (tox.ini, port 55433): no-container (docker)", out["text"])

    def test_a_compose_service_named_again_is_listed_once(self):
        self.compose()
        write(self.code, {"pyproject.toml": "[tool.sample]\ndb_url = \"postgresql://db:5432/sample\"\n"
                                            "cache = \"localhost:56379\"\nsearch = \"localhost:59202\"\n"})
        self.runtime("podman", podman_json("running", "running"))
        out = self.deps()
        self.assertEqual([row["name"] for row in out["dependencies"]], ["db", "cache", "localhost:59202"])

    def test_a_remote_address_is_not_a_local_dependency(self):
        write(self.code, {"tox.ini": "[testenv]\nsetenv =\n    DB = postgresql://sample:pw@db.example.com:5432/x\n"
                                     "    API = http://203.0.113.7:8080\n",
                          "pyproject.toml": "[tool.sample]\nhost = \"db.example.com\"\nport = 5432\n"})
        self.runtime("podman", podman_json("running", None))
        out = self.deps()
        self.assertEqual(out["dependencies"], [])
        self.assertIn("No dependency files", out["text"])
        self.assertNotIn("pw", out["text"])

    def test_an_odd_or_unreadable_file_is_skipped(self):
        (self.code / "pyproject.toml").write_bytes(b"\xff\xfe[tool.x\n port = = \n\x00[[tool.\n= localhost:\n")
        (self.code / "setup.cfg").write_bytes(b"[tool:pytest\nurl: localhost:99999\n")
        (self.code / "pytest.ini").mkdir()
        write(self.code, {"README.md": "See `missing.toml` and `tox.ini`.\n"})
        self.runtime("podman", podman_json("running", None))
        out = self.deps()
        self.assertEqual(out["dependencies"], [])
        self.assertIn("No dependency files", out["text"])

    def test_read_only(self):
        self.compose()
        self.runtime("podman", podman_json("exited", None))
        trees = self.trees()
        self.deps()
        self.assertEqual(self.trees(), trees)
        self.assertIn("only reads", self.refused(verify_word, "deps", SLUG, "yes"))


class DepsBeside(Deps):
    beside = True


if __name__ == "__main__":
    unittest.main()
