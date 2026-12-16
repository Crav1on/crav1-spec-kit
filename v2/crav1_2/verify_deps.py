"""``verify deps``: what the tests need, and whether each is running (2.0.0-alpha.24; C100). Read-only.

- **Local dependencies.** The repository's own files name them: the compose files (``compose.yaml``,
  ``compose.yml``, ``docker-compose.yml``, ``docker-compose.yaml``: service names and host ports) and
  ``.env.example`` (a ``<NAME>_PORT=<number>`` line), then the test configuration: every ``[tool.*]`` table of
  ``pyproject.toml``, ``pytest.ini``, ``tox.ini``, the ``[tool:pytest]`` section of ``setup.cfg``, and a plain
  ``.ini``, ``.cfg`` or ``.toml`` file at the root that the README or the test docs name. There a local
  ``host:port`` (``localhost``, ``127.0.0.1``, ``::1`` or a compose service; also inside a URL, whose user name
  and password are never printed) or a ``port = <number>`` key next to a service or host name is a dependency,
  named by its service or tool, else by its host and port. A small line reader of the plain table and key form
  reads them (no ``tomllib``); what it cannot read is skipped. A remote address is not a local dependency, and a
  name or port already found is listed once. For each, a container is looked for with **podman** first
  and **docker** second, each found with ``shutil.which`` and run as an argument list with a 10-second timeout:
  ``<runtime> ps -a --format json`` (podman prints one JSON array, docker one object a line; both are read).
  States: ``running``, ``stopped``, ``no-container``, ``no-runtime``. With no runtime, the port is checked with
  a local socket connect (127.0.0.1 only, 1-second timeout).
- **Live host.** A task label that names an address (``http://`` or ``https://``) gets the documented health
  command for the user to run or confirm. The engine starts, restarts or refreshes nothing.

It prints one line per dependency, a ``BLOCKER:`` line first when one is down, and a ``Run next:``. Nothing is
written. A test skipped for a missing dependency is the model's to notice in the test output.
"""

from __future__ import annotations

import json
import re
import shutil
import socket
import subprocess
from pathlib import Path

from crav1_2 import claims as cl
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError

COMPOSE_FILES = ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml")
ENV_FILE = ".env.example"
RUNTIMES = ("podman", "docker")
TIMEOUT = 10
PORT_TIMEOUT = 1.0
LOCAL = "127.0.0.1"
RUNNING, STOPPED, NO_CONTAINER, NO_RUNTIME = "running", "stopped", "no-container", "no-runtime"
_ENV_PORT = re.compile(r"^\s*(?:export\s+)?([A-Za-z][A-Za-z0-9]*)_PORT\s*=\s*['\"]?(\d{1,5})['\"]?\s*$")
_ADDRESS = re.compile(r"https?://[^\s`'\")]+")
# The test configuration (2.0.0-alpha.24): which sections of each file are read; any other file reads them all.
CONFIG_FILES = ("pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg")
CONFIG_SECTIONS = {"pyproject.toml": lambda section: section.startswith("tool."),
                   "setup.cfg": lambda section: section == "tool:pytest"}
TEST_DOCS = ("README.md", "README.rst", "README.txt", "README", "TESTING.md", "CONTRIBUTING.md",
             "docs/testing.md", "tests/README.md")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "[::1]")
_SECTION = re.compile(r"^\[\[?\s*([^\[\]]+?)\s*\]\]?\s*(?:#.*)?$")
_KEY = re.compile(r"^([A-Za-z0-9_.\"'-]+)\s*[=:]\s*(.*)$")
_HOST_PORT = re.compile(r"(?:([A-Za-z][A-Za-z0-9+.-]*)://)?(?:[^\s/@'\"]+@)?"
                        r"(\[[0-9A-Fa-f:]+\]|[A-Za-z0-9_][A-Za-z0-9_.-]*):(\d{1,5})(?!\d)")
_DOCUMENTED = re.compile(r"(?<![\w./-])([A-Za-z0-9_][\w.-]*\.(?:ini|cfg|toml))(?![\w/-])")


# Reading the repository's files -----------------------------------------------------


def _ports(value: str) -> int | None:
    """The host port of a compose port entry: "8080:80", "127.0.0.1:5432:5432/tcp", 6379."""
    text = value.strip().strip("'\"").split("/", 1)[0]
    parts = text.split(":")
    host = parts[-2] if len(parts) >= 2 else parts[0]
    return int(host) if host.isdigit() else None


def compose_services(text: str) -> list[dict]:
    """Service names, container names and host ports from a compose file (the plain block form only)."""
    out: list[dict] = []
    in_services = False
    current = None
    service_indent = None
    in_ports = False
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.split(" #", 1)[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        stripped = line.strip()
        if indent == 0:
            in_services = stripped == "services:"
            current = None
            continue
        if not in_services:
            continue
        if service_indent is None:
            service_indent = indent
        if indent == service_indent and stripped.endswith(":"):
            current = {"name": stripped[:-1].strip("'\""), "ports": [], "container": None}
            out.append(current)
            in_ports = False
            continue
        if current is None:
            continue
        key = stripped.split(":", 1)[0]
        if indent > service_indent and key == "ports" and not stripped.startswith("-"):
            in_ports = True
            continue
        if key == "container_name" and not stripped.startswith("-"):
            current["container"] = stripped.split(":", 1)[1].strip().strip("'\"") or None
            in_ports = False
            continue
        if in_ports and stripped.startswith("- "):
            port = _ports(stripped[2:])
            if port:
                current["ports"].append(port)
            continue
        if not stripped.startswith("-"):
            in_ports = False
    return out


def _read(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8", errors="replace") if path.is_file() else None
    except OSError:
        return None


def documented_files(root: Path) -> list[str]:
    """Plain ``.ini``, ``.cfg`` or ``.toml`` files at the root that the README or the test docs name."""
    out: list[str] = []
    for doc in TEST_DOCS:
        for name in _DOCUMENTED.findall(_read(root / doc) or ""):
            if name not in out and name not in CONFIG_FILES and (root / name).is_file():
                out.append(name)
    return out


def _sections(text: str, keep) -> list[tuple[str, list[str]]]:
    """(section, lines) for each section ``keep(section)`` accepts; plain table and key form only."""
    out: list[tuple[str, list[str]]] = [("", [])]
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        header = _SECTION.match(line)
        if header:
            out.append((header.group(1).strip().replace('"', "").replace("'", ""), []))
        else:
            out[-1][1].append(line)
    return [(name, lines) for name, lines in out if keep(name)]


def config_services(text: str, keep, local: set[str]) -> list[dict]:
    """Local host-and-port pairs a configuration file names: ``host:port`` (also in a URL, never its user name or
    password) and a ``port = <number>`` key next to a service or host name. Remote addresses are left out."""
    out: list[dict] = []
    for section, lines in _sections(text, keep):
        keys: dict[str, str] = {}
        for line in lines:
            key = _KEY.match(line)
            if key:
                keys.setdefault(key.group(1).strip("\"'").lower(), key.group(2).strip().strip("\"',"))
            for scheme, host, port in _HOST_PORT.findall(line):
                if host.lower() in local and 0 < int(port) < 65536:
                    scheme = scheme.split("+", 1)[0].lower()
                    name = host.lower() if host.lower() in local - set(LOCAL_HOSTS) else (
                        scheme if scheme and scheme not in ("http", "https") else f"{host}:{port}")
                    out.append({"name": name, "ports": [int(port)], "container": None})
        port, host = keys.get("port", ""), keys.get("host", "")
        service = keys.get("service") or keys.get("name")
        if port.isdigit() and 0 < int(port) < 65536 and (host.lower() in local or (not host and service)):
            tool = section.split(".")[1] if section.startswith("tool.") and "." in section else ""
            name = service or tool or f"{host}:{port}"
            out.append({"name": name, "ports": [int(port)], "container": None})
    return out


def dependencies(root: Path) -> list[dict]:
    """Every dependency the repository's own files name: name, where it is named, host ports, container name."""
    out: list[dict] = []
    seen: set[str] = set()
    for name in COMPOSE_FILES:
        path = root / name
        if path.is_file():
            for service in compose_services(path.read_text(encoding="utf-8", errors="replace")):
                if service["name"] not in seen:
                    seen.add(service["name"])
                    out.append({**service, "file": name})
    env = root / ENV_FILE
    if env.is_file():
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            match = _ENV_PORT.match(line)
            if match:
                name = match.group(1).lower()
                if name not in seen:
                    seen.add(name)
                    out.append({"name": name, "ports": [int(match.group(2))], "container": None, "file": ENV_FILE})
    # pyproject.toml [tool.*] tables and the test configuration (2.0.0-alpha.24). Same name or port: listed once.
    local = set(LOCAL_HOSTS) | {dep["name"].lower() for dep in out if dep["file"] in COMPOSE_FILES}
    ports = {port for dep in out for port in dep["ports"]}
    for name in (*CONFIG_FILES, *documented_files(root)):
        text = _read(root / name)
        if text is None:
            continue
        for dep in config_services(text, CONFIG_SECTIONS.get(name, lambda _section: True), local):
            if dep["name"] not in seen and not set(dep["ports"]) & ports:
                seen.add(dep["name"])
                ports.update(dep["ports"])
                out.append({**dep, "file": name})
    return out


# Asking the container runtime ----------------------------------------------------------


def _containers(stdout: str) -> list[dict]:
    """podman prints a JSON array; docker prints one JSON object a line. Names, compose service and state."""
    text = stdout.strip()
    if not text:
        return []
    try:
        found = json.loads(text)
        items = found if isinstance(found, list) else [found]
    except json.JSONDecodeError:
        items = []
        for line in text.splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            items.append(item)
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        names = item.get("Names") or item.get("Name") or []
        names = [part.strip().lstrip("/") for part in names.split(",")] if isinstance(names, str) else \
            [str(part).lstrip("/") for part in names]
        labels = item.get("Labels") or {}
        if isinstance(labels, str):
            labels = dict(pair.split("=", 1) for pair in labels.split(",") if "=" in pair)
        state = str(item.get("State") or item.get("Status") or "").lower()
        out.append({"names": names, "service": (labels or {}).get("com.docker.compose.service"),
                    "running": state.startswith(("running", "up"))})
    return out


def ask_runtime() -> tuple[str | None, list[dict] | None, list[str]]:
    """(runtime, containers, notes): podman first, docker second. None when no runtime answered."""
    notes = []
    for runtime in RUNTIMES:
        path = shutil.which(runtime)
        if not path:
            continue
        try:
            done = subprocess.run([path, "ps", "-a", "--format", "json"], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=TIMEOUT,
                                  check=False, shell=False)
        except subprocess.TimeoutExpired:
            notes.append(f"{runtime} gave no answer within {TIMEOUT} s")
            continue
        except OSError:
            notes.append(f"{runtime} could not be started")
            continue
        if done.returncode != 0:
            notes.append(f"{runtime} ps failed: {sg._first(done.stderr) or 'no message'}")
            continue
        return runtime, _containers(done.stdout), notes
    return None, None, notes


def port_open(port: int) -> bool:
    """A local socket connect to 127.0.0.1 only, with a 1-second timeout."""
    try:
        with socket.create_connection((LOCAL, port), timeout=PORT_TIMEOUT):
            return True
    except OSError:
        return False


def state_of(dep: dict, runtime: str | None, containers: list[dict] | None) -> dict:
    if runtime is None:
        ports = [f"port {port} {'listening' if port_open(port) else 'closed'}" for port in dep["ports"]]
        return {"state": NO_RUNTIME, "detail": ", ".join(ports) or "no port to check"}
    name = dep["name"]
    mine = [item for item in containers or []
            if item["service"] == name or (dep["container"] and dep["container"] in item["names"])
            or any(part == name or re.search(rf"(?:^|[-_]){re.escape(name)}(?:[-_]\d+)?$", part)
                   for part in item["names"])]
    if not mine:
        return {"state": NO_CONTAINER, "detail": runtime}
    running = [item for item in mine if item["running"]]
    picked = (running or mine)[0]
    return {"state": RUNNING if running else STOPPED, "detail": f"{runtime} {picked['names'][0] if picked['names'] else name}",
            "container": picked["names"][0] if picked["names"] else name}


def _start_hint(dep: dict, found: dict, runtime: str | None) -> str:
    if found["state"] == STOPPED:
        return f"`{runtime} start {found['container']}`"
    if found["state"] == NO_CONTAINER and dep["file"] in COMPOSE_FILES:
        return f"`{runtime} compose -f {dep['file']} up -d {dep['name']}`"
    return "start it as the repository's docs say"


# The word --------------------------------------------------------------------------


def live_lines(state: dict, slice_id: str) -> list[str]:
    handles = vm.task_handles(state)
    out = []
    for task in vm.slice_tasks(state, slice_id):
        if task.get("removed"):
            continue
        for address in _ADDRESS.findall(vm.label(state, task["task"])):
            out.append(f"Live: {handles.get(task['task'])} names {address}; run or confirm its health check "
                       f"yourself: `curl -fsS {address}`. The engine starts and refreshes nothing.")
    return out


def deps_word(project: Path, rest: list[str], name: str | None) -> dict:
    if len(rest) != 1:
        raise EngineError("Refused: verify deps takes the slice slug, then optional repo <name>.")
    slug = rest[0]
    state, slice_rec = sg.slice_of(project, slug)
    root, _repo_name = sg.code_root(project, name)
    deps = dependencies(root)
    lines, down, rows = [], [], []
    runtime, containers, notes = ask_runtime() if deps else (None, None, [])
    for dep in deps:
        found = state_of(dep, runtime, containers)
        ports = ", ".join(str(port) for port in dep["ports"]) or "no port"
        lines.append(f"{dep['name']} ({dep['file']}, port {ports}): {found['state']} ({found['detail']})")
        is_down = found["state"] in (STOPPED, NO_CONTAINER) or (
            found["state"] == NO_RUNTIME and "closed" in found["detail"])
        rows.append({"name": dep["name"], "file": dep["file"], "ports": dep["ports"], "state": found["state"],
                     "detail": found["detail"], "down": is_down})
        if is_down:
            down.append((dep, found))
    if not deps:
        lines.append("No dependency files: the repository has no " + ", ".join(COMPOSE_FILES) + " or "
                     + ENV_FILE + ".")
    lines += [f"Note: {note}." for note in notes]
    if slice_rec:
        lines += live_lines(state, slice_rec["slice"])
    if down:
        names = ", ".join(dep["name"] for dep, _found in down)
        lines.insert(0, f"BLOCKER: {names} {'is' if len(down) == 1 else 'are'} not running; the tests that need "
                        f"{'it' if len(down) == 1 else 'them'} cannot pass yet.")
        lines += [f"To start {dep['name']}: {_start_hint(dep, found, runtime)} (the engine runs nothing)."
                  for dep, found in down]
        ending = cl.run_next([("Answer once per dependency that is down: start, skip or stop. A test skipped for "
                               "it goes to Skipped tests with the date, never to verified. After start, check "
                               "again:", f"verify deps {slug}")])
    else:
        ending = cl.run_next([("Every dependency is ready; see each task's status:", f"verify show {slug}")])
    return {"wrote": False, "slug": slug, "runtime": runtime, "dependencies": rows,
            "down": [dep["name"] for dep, _found in down], "text": "\n".join(lines) + "\n", "ending": ending}
