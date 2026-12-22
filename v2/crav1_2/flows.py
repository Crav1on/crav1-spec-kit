"""Flows as data: a flow is an ordered set of parts that declare what they read and write.

A flow file lives in ``crav1_2/flows/<name>.yaml`` and is read with the small
YAML subset in ``crav1_2.flow_yaml``. The loader turns it into plain data and
the checker lists every problem:

- bad YAML (with the line), an empty flow, an unknown key,
- an unknown input kind, a read or write of a section no file declares,
- a write that no file in the flow owns (the SoT and decisions are read-only here),
- an ``after`` that names an unknown part, a repeated part id,
- two parts that write the same thing with no order between them,
- a cycle (through ``after`` or through one part reading what another writes).

Read-only. Nothing here writes a file, calls git, or asks a host.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError
from crav1_2.flow_yaml import FlowYamlError, parse
from crav1_2.refs import ref

FLOWS_DIR = Path(__file__).resolve().parent / "flows"
FLOW_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
STEP = re.compile(r"^crav1-[a-z0-9]+(?:-[a-z0-9]+)*$")
SPEC_ID = re.compile(r"^[A-Z]{1,3}\d+$")
TASK_ID = re.compile(r"^T\d+$")
NOTE_ID = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*$")
DEC_ID = re.compile(r"^D-\d{4,}$")
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.md$")

# Input kinds. ``file`` is the flow file kind that owns it; None means the
# event log owns it and a flow part may only read it.
KINDS = {
    "spec": {"file": "spec", "what": "a spec section, by heading"},
    "spec-id": {"file": "spec", "what": "a labelled spec line or scenario, by id (C2, AC1)"},
    "plan": {"file": "plan", "what": "a plan section, by heading"},
    "tasks": {"file": "tasks", "what": "the task rows, or one row (T3)"},
    # The open questions and their holds on the event log (2.0.0-alpha.35); log is a kind a flow part may write
    # (through the question words), though no flow file owns it.
    "questions": {"file": None, "log": True, "what": "the open questions on the event log, with their holds"},
    "sot": {"file": None, "what": "the SoT notes, or one note"},
    "decisions": {"file": None, "what": "the decisions, or one decision"},
}
FILE_KINDS = ("spec", "plan", "tasks")
SECTIONED = ("spec", "plan")
GROUPED = ("tasks", "sot", "decisions")
TOP_KEYS = ("flow", "name", "schema", "files", "parts")
FILE_KEYS = ("kind", "path", "sections", "aliases")
PART_KEYS = ("id", "name", "step", "reads", "writes", "after")
QUESTIONS_NAME = "Open questions"
WHOLE_NAMES = {
    "tasks": "Task rows",
    "sot": "SoT notes",
    "decisions": "Decisions",
}


class FlowError(EngineError):
    pass


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


# ---------------------------------------------------------------- inputs


def make_ref(kind: str, target: str, name: str) -> dict:
    return {"kind": kind, "target": target, "code": f"{kind}:{target}", "name": name}


def parse_ref(text: object, flow: dict | None = None) -> tuple[dict | None, str | None]:
    """One read or write as written in a flow file: ``kind:target`` or a bare kind.

    Returns the input and None, or None and the problem. ``questions`` is the
    spec's open questions on the event log (2.0.0-alpha.35), ``questions:all``.
    """
    if not isinstance(text, str) or not text.strip():
        return None, "a read or write must be text, such as spec:Constraints"
    raw = text.strip()
    kind, sep, target = raw.partition(":")
    kind = kind.strip()
    target = target.strip()
    if kind not in KINDS:
        return None, f"unknown input kind {kind} in {raw}. Kinds: {', '.join(KINDS)}"
    if kind == "questions":
        if target not in ("", "all"):
            return None, f"{raw}: questions takes no target"
        return make_ref("questions", "all", QUESTIONS_NAME), None
    if kind in SECTIONED:
        if not target:
            return None, f"{raw} needs a section heading, as in {kind}:Constraints"
        key = slug(target)
        if not key:
            return None, f"{raw} needs a section heading"
        entry = ((flow or {}).get("files") or {}).get(kind) or {}
        key = (entry.get("aliases") or {}).get(key, key)
        return make_ref(kind, key, _section_name(flow, kind, key) or target), None
    if kind == "spec-id":
        if not SPEC_ID.fullmatch(target):
            return None, f"{raw} needs an id such as C2 or AC1"
        return make_ref(kind, target, ""), None
    if not target or target == "all":
        return make_ref(kind, "all", WHOLE_NAMES[kind]), None
    pattern = {"tasks": TASK_ID, "sot": NOTE_ID, "decisions": DEC_ID}[kind]
    if not pattern.fullmatch(target):
        example = {"tasks": "T3", "sot": "2026-11-25-outbound-channel", "decisions": "D-0001"}[kind]
        return None, f"{raw}: one {kind} item looks like {example}"
    return make_ref(kind, target, ""), None


def _section_name(flow: dict | None, kind: str, key: str) -> str | None:
    if not flow:
        return None
    entry = (flow.get("files") or {}).get(kind)
    if not entry:
        return None
    return (entry.get("sections") or {}).get(key)


def overlaps(left: dict, right: dict) -> bool:
    """Static overlap: the same input, or a whole group and one of its items."""
    if left["code"] == right["code"]:
        return True
    if left["kind"] != right["kind"] or left["kind"] not in GROUPED:
        return False
    return left["target"] == "all" or right["target"] == "all"


def show_ref(item: dict) -> str:
    """Plain name first, the code in parentheses: ``Constraints (spec:constraints)``."""
    return ref(item.get("name") or "", item["code"])


def show_part(part: dict) -> str:
    return ref(part["name"], part["id"])


# ---------------------------------------------------------------- loading


def flow_names() -> list[str]:
    if not FLOWS_DIR.is_dir():
        return []
    return sorted(path.stem for path in FLOWS_DIR.glob("*.yaml") if FLOW_ID.fullmatch(path.stem))


def flow_path(name_or_path: str, repo: Path | None = None) -> Path:
    """A shipped flow by name, or a file path (relative paths resolve under the project)."""
    text = str(name_or_path or "").strip()
    if not text:
        raise FlowError("Refused: name a flow. Flows: " + ", ".join(flow_names()) + ".")
    looks_like_path = text.endswith((".yaml", ".yml")) or "/" in text or "\\" in text
    if not looks_like_path:
        if not FLOW_ID.fullmatch(text) or text not in flow_names():
            raise FlowError(f"Refused: there is no flow named {text}. Flows: " + ", ".join(flow_names()) + ".")
        return FLOWS_DIR / f"{text}.yaml"
    path = Path(text)
    if not path.is_absolute() and repo is not None:
        path = repo / path
    if not path.is_file():
        raise FlowError(f"Refused: there is no flow file at {text}.")
    return path


def read_flow_text(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FlowError(f"Refused: {path.name} is not UTF-8 (byte {exc.start}).") from exc
    except OSError as exc:
        raise FlowError(f"Refused: {path.name} cannot be read.") from exc


def check_text(text: str, source: str = "flow file") -> tuple[dict | None, list[str]]:
    """The flow and every problem found. Bad YAML gives no flow and one problem."""
    try:
        raw = parse(text, source)
    except FlowYamlError as exc:
        return None, [exc.message.replace("Refused: ", "", 1)]
    return build(raw, source)


def load(name_or_path: str, repo: Path | None = None) -> tuple[dict | None, list[str]]:
    path = flow_path(name_or_path, repo)
    flow, problems = check_text(read_flow_text(path), path.name)
    if flow is not None:
        flow["path"] = path
    return flow, problems


def load_clean(name_or_path: str, repo: Path | None = None) -> dict:
    """A flow with no problems, or a refusal that names the first problem."""
    flow, problems = load(name_or_path, repo)
    if problems or flow is None:
        first = problems[0] if problems else "the flow is empty"
        raise FlowError(f"Refused: the flow {name_or_path} has a problem: {first}. Run `flow check {name_or_path}`.")
    return flow


# ---------------------------------------------------------------- building and checking


def build(raw: object, source: str = "flow file") -> tuple[dict | None, list[str]]:
    problems: list[str] = []
    if raw is None:
        return None, ["the flow is empty"]
    if not isinstance(raw, dict):
        return None, ["the top of a flow file is a mapping with flow, name, files, and parts"]
    for key in raw:
        if key not in TOP_KEYS:
            problems.append(f"unknown key {key}. Keys: {', '.join(TOP_KEYS)}")
    flow_id = raw.get("flow")
    if not isinstance(flow_id, str) or not FLOW_ID.fullmatch(flow_id):
        problems.append("flow must be a hyphen-only id, such as tighten-and-plan")
        flow_id = "unnamed-flow"
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        problems.append("name must be a plain name")
        name = ""
    schema = raw.get("schema", "1")
    if schema != "1":
        problems.append(f"schema {schema} is not known. This engine reads flow schema 1")
    flow: dict = {"id": flow_id, "name": name.strip(), "files": {}, "parts": [], "order": [], "source": source}
    _files(raw.get("files"), flow, problems)
    parts_raw = raw.get("parts")
    if parts_raw is None or parts_raw == []:
        problems.append("the flow is empty: it has no parts")
        return flow, problems
    if not isinstance(parts_raw, list):
        problems.append("parts must be a list")
        return flow, problems
    _parts(parts_raw, flow, problems)
    _graph(flow, problems)
    return flow, problems


def _files(raw: object, flow: dict, problems: list[str]) -> None:
    if raw is None:
        problems.append("files must list the slice files the flow reads and writes")
        return
    if not isinstance(raw, list):
        problems.append("files must be a list")
        return
    for entry in raw:
        if not isinstance(entry, dict):
            problems.append("each file is a mapping with kind and path")
            continue
        for key in entry:
            if key not in FILE_KEYS:
                problems.append(f"unknown file key {key}. Keys: {', '.join(FILE_KEYS)}")
        kind = entry.get("kind")
        if kind not in FILE_KINDS:
            problems.append(f"unknown file kind {kind}. Kinds: {', '.join(FILE_KINDS)}")
            continue
        if kind in flow["files"]:
            problems.append(f"the file kind {kind} is listed twice")
            continue
        path = entry.get("path")
        if not isinstance(path, str) or not FILE_NAME.fullmatch(path):
            problems.append(f"the {kind} file path must be a file name such as {kind}.md")
            path = f"{kind}.md"
        sections: dict[str, str] = {}
        aliases: dict[str, str] = {}
        raw_sections = entry.get("sections")
        if kind in SECTIONED:
            if not isinstance(raw_sections, list) or not raw_sections:
                problems.append(f"the {kind} file must list its sections")
                raw_sections = []
            for heading in raw_sections:
                if not isinstance(heading, str) or not slug(heading):
                    problems.append(f"a {kind} section must be a heading")
                    continue
                key = slug(heading)
                if key in sections:
                    problems.append(f"the {kind} section {heading} is listed twice")
                sections[key] = heading.strip()
            raw_aliases = entry.get("aliases") or {}
            if not isinstance(raw_aliases, dict):
                problems.append(f"the {kind} aliases must be a mapping of old heading to section")
                raw_aliases = {}
            for old, new in raw_aliases.items():
                if not isinstance(new, str) or slug(new) not in sections:
                    problems.append(f"the alias {old} points at {new}, which is not a {kind} section")
                    continue
                aliases[slug(old)] = slug(new)
        else:
            if raw_sections is not None or entry.get("aliases") is not None:
                problems.append(f"the {kind} file has rows, not sections")
        flow["files"][kind] = {"kind": kind, "path": path, "sections": sections, "aliases": aliases}


def _parts(raw: list, flow: dict, problems: list[str]) -> None:
    seen: set[str] = set()
    for index, entry in enumerate(raw, 1):
        if not isinstance(entry, dict):
            problems.append(f"part {index} must be a mapping with id, name, reads, and writes")
            continue
        for key in entry:
            if key not in PART_KEYS:
                problems.append(f"part {index} has the unknown key {key}. Keys: {', '.join(PART_KEYS)}")
        pid = entry.get("id")
        if not isinstance(pid, str) or not FLOW_ID.fullmatch(pid):
            problems.append(f"part {index} needs a hyphen-only id")
            continue
        if pid in seen:
            problems.append(f"the part id {pid} is used twice")
            continue
        seen.add(pid)
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            problems.append(f"the part {pid} needs a plain name")
            name = ""
        part = {
            "id": pid,
            "name": name.strip(),
            "index": index,
            "step": None,
            "reads": [],
            "writes": [],
            "after": [],
        }
        shown = ref(part["name"], pid)
        step = entry.get("step")
        if step is not None:
            if not isinstance(step, str) or not STEP.fullmatch(step.lstrip("/")):
                problems.append(f"{shown}: step must be a kit skill name such as crav1-tighten-spec")
            else:
                part["step"] = step.lstrip("/")
        for key in ("reads", "writes"):
            values = entry.get(key)
            if values is None:
                problems.append(f"{shown} must declare {key}")
                continue
            if not isinstance(values, list):
                problems.append(f"{shown}: {key} must be a list")
                continue
            codes: set[str] = set()
            for value in values:
                item, problem = parse_ref(value, flow)
                if problem:
                    problems.append(f"{shown}: {problem}")
                    continue
                owner = _owner_problem(item, flow, key)
                if owner:
                    problems.append(f"{shown} {owner}")
                    continue
                if item["code"] in codes:
                    problems.append(f"{shown} lists {show_ref(item)} twice under {key}")
                    continue
                codes.add(item["code"])
                part[key].append(item)
        if not part["writes"] and isinstance(entry.get("writes"), list):
            problems.append(f"{shown} writes nothing. A part writes at least one input")
        after = entry.get("after")
        if after is not None:
            if isinstance(after, str):
                after = [after]
            if not isinstance(after, list) or any(not isinstance(item, str) for item in after):
                problems.append(f"{shown}: after must be a list of part ids")
            else:
                part["after"] = [item.strip() for item in after]
        flow["parts"].append(part)
    known = {part["id"] for part in flow["parts"]}
    for part in flow["parts"]:
        for other in part["after"]:
            if other not in known:
                problems.append(f"{show_part(part)} comes after {other}, which is not a part of this flow")
            elif other == part["id"]:
                problems.append(f"{show_part(part)} cannot come after itself")


def _owner_problem(item: dict, flow: dict, key: str) -> str | None:
    kind = item["kind"]
    owner = KINDS[kind]["file"]
    verb = "reads" if key == "reads" else "writes"
    if owner is None:
        if key == "writes" and not KINDS[kind].get("log"):
            return f"writes {show_ref(item)}, which no file in the flow owns (the event log holds it; a flow only reads it)"
        return None
    entry = flow["files"].get(owner)
    if entry is None:
        return f"{verb} {show_ref(item)}, which no file in the flow owns. Add a {owner} file under files"
    if kind in SECTIONED and item["target"] not in entry["sections"]:
        return f"{verb} {show_ref(item)}, which no file in the flow owns. Add the section to the {kind} file"
    return None


def _edges(flow: dict) -> dict[str, set[str]]:
    """part -> parts that must come after it. ``after`` edges and data edges."""
    edges: dict[str, set[str]] = {part["id"]: set() for part in flow["parts"]}
    known = set(edges)
    for part in flow["parts"]:
        for other in part["after"]:
            if other in known and other != part["id"]:
                edges[other].add(part["id"])
    for writer in flow["parts"]:
        for reader in flow["parts"]:
            if writer["id"] == reader["id"]:
                continue
            if any(overlaps(out, read) for out in writer["writes"] for read in reader["reads"]):
                edges[writer["id"]].add(reader["id"])
    return edges


def _graph(flow: dict, problems: list[str]) -> None:
    parts = {part["id"]: part for part in flow["parts"]}
    if not parts:
        return
    edges = _edges(flow)
    cycle = _find_cycle(edges, [part["id"] for part in flow["parts"]])
    if cycle:
        shown = " → ".join(show_part(parts[pid]) for pid in cycle)
        problems.append(f"a cycle: {shown}. A part cannot depend on itself through others")
        return
    reach = {pid: _reach(edges, pid) for pid in parts}
    listed = flow["parts"]
    for left_index, left in enumerate(listed):
        for right in listed[left_index + 1:]:
            shared = [out for out in left["writes"] if any(overlaps(out, other) for other in right["writes"])]
            if not shared:
                continue
            if right["id"] in reach[left["id"]] or left["id"] in reach[right["id"]]:
                continue
            problems.append(
                f"{show_part(left)} and {show_part(right)} both write {show_ref(shared[0])} with no order between them. "
                f"Add after: [{left['id']}] to {right['id']}"
            )
    flow["order"] = _topo(edges, listed)


def _reach(edges: dict[str, set[str]], start: str) -> set[str]:
    seen: set[str] = set()
    stack = list(edges.get(start, ()))
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        stack.extend(edges.get(pid, ()))
    return seen


def _find_cycle(edges: dict[str, set[str]], order: list[str]) -> list[str]:
    rank = {pid: index for index, pid in enumerate(order)}
    state: dict[str, int] = {}
    path: list[str] = []

    def visit(pid: str) -> list[str]:
        state[pid] = 1
        path.append(pid)
        for nxt in sorted(edges.get(pid, ()), key=lambda item: rank.get(item, 0)):
            if state.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt]
            if nxt not in state:
                found = visit(nxt)
                if found:
                    return found
        path.pop()
        state[pid] = 2
        return []

    for pid in order:
        if pid not in state:
            found = visit(pid)
            if found:
                return found
    return []


def _topo(edges: dict[str, set[str]], parts: list[dict]) -> list[str]:
    """Dependency order. Ties keep the order of the flow file."""
    rank = {part["id"]: part["index"] for part in parts}
    incoming = {pid: 0 for pid in rank}
    for targets in edges.values():
        for pid in targets:
            incoming[pid] += 1
    ready = sorted((pid for pid, count in incoming.items() if count == 0), key=rank.get)
    order = []
    while ready:
        pid = ready.pop(0)
        order.append(pid)
        for nxt in edges[pid]:
            incoming[nxt] -= 1
            if incoming[nxt] == 0:
                ready.append(nxt)
        ready.sort(key=rank.get)
    return order


def ordered_parts(flow: dict) -> list[dict]:
    by_id = {part["id"]: part for part in flow["parts"]}
    return [by_id[pid] for pid in flow["order"] if pid in by_id]


def find_part(flow: dict, word: str) -> dict:
    """A part by id, or by its readable form ``Plain name (id)``, or by its plain name."""
    text = str(word or "").strip()
    match = re.search(r"\(([a-z0-9]+(?:-[a-z0-9]+)*)\)\s*$", text)
    if match:
        text = match.group(1)
    for part in flow["parts"]:
        if part["id"] == text or part["name"].lower() == text.lower():
            return part
    known = ", ".join(show_part(part) for part in ordered_parts(flow))
    raise FlowError(f"Refused: {flow['id']} has no part named {word}. Parts: {known}.")


# ---------------------------------------------------------------- text


def show_text(flow: dict) -> str:
    lines = [f"Flow {ref(flow['name'], flow['id'])} (read-only, kit 2.0 engine)", ""]
    files = []
    for kind in FILE_KINDS:
        entry = flow["files"].get(kind)
        if not entry:
            continue
        if entry["sections"]:
            files.append(f"{entry['path']} ({', '.join(entry['sections'].values())})")
        else:
            files.append(f"{entry['path']} (task rows)")
    lines.append("Files: " + "; ".join(files) + ".")
    lines.append("Also read: the SoT notes and the decisions in the event log.")
    lines += ["", "Parts, in order:"]
    for number, part in enumerate(ordered_parts(flow), 1):
        lines.append(f"{number}. {show_part(part)}")
        lines.append("   Reads: " + (", ".join(show_ref(item) for item in part["reads"]) or "nothing"))
        lines.append("   Writes: " + ", ".join(show_ref(item) for item in part["writes"]))
        if part["after"]:
            by_id = {item["id"]: item for item in flow["parts"]}
            lines.append("   After: " + ", ".join(show_part(by_id[pid]) for pid in part["after"] if pid in by_id))
        if part["step"]:
            lines.append(f"   Done today by: `/{part['step']}` (1.x); in 2.0: `{wt.one_x(part['step'])}`")
    lines += ["", "Wrote nothing."]
    return "\n".join(lines) + "\n"


def check_report(name: str, flow: dict | None, problems: list[str]) -> str:
    title = ref(flow["name"], flow["id"]) if flow and flow.get("name") else name
    lines = [f"Flow check for {title} (read-only, kit 2.0 engine)", ""]
    if problems:
        lines.append(f"Result: {len(problems)} problem{'s' if len(problems) != 1 else ''}.")
        lines += [f"- {problem}." if not problem.endswith(".") else f"- {problem}" for problem in problems]
    else:
        parts = ordered_parts(flow)
        lines.append(f"Result: no problems. {len(parts)} parts, in order:")
        lines += [f"- {show_part(part)}" for part in parts]
    lines += ["", "Wrote nothing."]
    return "\n".join(lines) + "\n"
