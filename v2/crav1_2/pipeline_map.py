"""Pipeline YAML to promotion lines (2.0.0-alpha.30, ``env map``): a line parser, standard library only.

``scan(root)`` reads ``.github/workflows/*.yml|yaml``, the root ``azure-pipelines*.yml|yaml``, and the YAML files
those name (a local reusable workflow, an Azure template, an ``extends`` template). For each job that deploys to an
environment it takes the environment (``environment: <name>`` or its ``name:`` form), the branches that run it (the
push or CI trigger, narrowed by a job or stage condition on ``refs/heads/<branch>``), and the stage order from
``needs`` or ``dependsOn`` (an Azure stage with no ``dependsOn`` waits for the one before it). The order is the
dense rank of the deploying jobs' depths, from 1.

A value given through ``${{ }}``, ``$( )`` or ``$[ ]`` is replaced only by a literal the YAML itself passes (a
reusable workflow's ``with:``, a template's ``parameters:`` or their declared default). Anything else is kept as
written and listed as unresolved, never guessed. A file that cannot be read or parsed is listed, never fatal.

The parser takes the subset pipelines use: block mappings and lists, ``- key: value`` items, flow lists and simple
flow mappings, quoted and plain scalars, block text (``|`` and ``>``), comments, anchors (dropped) and one
document. Every scalar stays text.
"""

from __future__ import annotations

import re
from pathlib import Path

GITHUB_DIR = ".github/workflows"
AZURE_GLOB = ("azure-pipelines*.yml", "azure-pipelines*.yaml")
MAX_BYTES = 512 * 1024
MAX_DEPTH = 6
_EXPR = re.compile(r"\$\{\{\s*(?:parameters|inputs)(?:\.([A-Za-z_][\w-]*)|\[\s*'([^']+)'\s*\])\s*\}\}")
_UNRESOLVED = re.compile(r"\$\{\{|\$\(|\$\[")
_REF = re.compile(r"refs/heads/([A-Za-z0-9][A-Za-z0-9._/*-]*)")
_GH_REF_NAME = re.compile(r"github\.ref_name\s*==\s*'([^']+)'")
_AZ_BRANCH_NAME = re.compile(r"Build\.SourceBranchName'?\]?\s*,\s*'([^']+)'")


class YamlError(Exception):
    def __init__(self, line: int, message: str) -> None:
        super().__init__(f"line {line}: {message}")


# Parser -----------------------------------------------------------------------


def _strip_comment(text: str) -> str:
    quote = None
    for at, char in enumerate(text):
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"" and (at == 0 or text[at - 1] in " \t:[{,-"):
            quote = char
        elif char == "#" and (at == 0 or text[at - 1] in " \t"):
            return text[:at].rstrip()
    return text.rstrip()


def _lines(text: str) -> list[tuple[int, int, str]]:
    """(line number, indent, content) per meaningful line; block text is folded into its key's line."""
    raw = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[tuple[int, int, str]] = []
    at = 0
    while at < len(raw):
        line = raw[at].replace("\t", "  ")
        at += 1
        content = _strip_comment(line)
        if not content.strip() or content.strip() in ("---", "..."):
            continue
        indent = len(content) - len(content.lstrip(" "))
        body = content.strip()
        if re.search(r"(?:^|:\s|^-\s)[|>][+-]?\d*$", body) or body in ("|", ">"):
            block = []
            while at < len(raw):
                nxt = raw[at].replace("\t", "  ")
                if nxt.strip() and len(nxt) - len(nxt.lstrip(" ")) <= indent:
                    break
                block.append(nxt.strip())
                at += 1
            body = re.sub(r"[|>][+-]?\d*$", "", body).rstrip() + " " + _quote("\n".join(block).strip())
        out.append((at, indent, body))
    return out


def _quote(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def _split_key(text: str) -> tuple[str, str] | None:
    """``key: value`` split at the first colon outside quotes, brackets and ``${{ }}``; None for a plain scalar."""
    depth, quote = 0, None
    for at, char in enumerate(text):
        if quote:
            if char == quote:
                quote = None
            continue
        if char in "'\"" and at == 0:
            quote = char
        elif char in "[{(":
            depth += 1
        elif char in "]})":
            depth -= 1
        elif char == ":" and depth == 0 and (at + 1 == len(text) or text[at + 1] == " "):
            return _scalar(text[:at].strip()), text[at + 1:].strip()
    return None


def _split_flow(inner: str) -> list[str]:
    parts, depth, quote, start = [], 0, None, 0
    for at, char in enumerate(inner):
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char in "[{(":
            depth += 1
        elif char in "]})":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(inner[start:at].strip())
            start = at + 1
    tail = inner[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _scalar(text: str):
    text = re.sub(r"^&\S+\s*", "", text.strip())
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return text[1:-1].replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if text.startswith("[") and text.endswith("]"):
        return [_scalar(part) for part in _split_flow(text[1:-1])]
    if text.startswith("{") and text.endswith("}") and not text.startswith("{{"):
        out = {}
        for part in _split_flow(text[1:-1]):
            pair = _split_key(part)
            if pair:
                out[pair[0]] = _scalar(pair[1]) if pair[1] else None
        return out
    if text in ("", "~", "null"):
        return None
    return text


class _Reader:
    def __init__(self, lines: list[tuple[int, int, str]]) -> None:
        self.lines = lines
        self.at = 0

    def block(self, indent: int):
        if self.at >= len(self.lines):
            return None
        _number, here, body = self.lines[self.at]
        if body == "-" or body.startswith("- "):
            return self.sequence(here)
        return self.mapping(here)

    def mapping(self, indent: int) -> dict:
        out: dict = {}
        while self.at < len(self.lines):
            number, here, body = self.lines[self.at]
            if here < indent or (here == indent and (body == "-" or body.startswith("- "))):
                break
            if here > indent:
                raise YamlError(number, "this line is deeper than its mapping")
            pair = _split_key(body)
            if pair is None:
                raise YamlError(number, "expected key: value")
            key, value = pair
            self.at += 1
            out[key if isinstance(key, str) else str(key)] = self._value(value, indent)
        return out

    def _value(self, value: str, indent: int):
        value = re.sub(r"^&\S+\s*", "", value)
        if value:
            return _scalar(value)
        if self.at < len(self.lines):
            _number, here, body = self.lines[self.at]
            if here > indent:
                return self.block(here)
            if here == indent and (body == "-" or body.startswith("- ")):
                return self.sequence(here)
        return None

    def sequence(self, indent: int) -> list:
        out: list = []
        while self.at < len(self.lines):
            number, here, body = self.lines[self.at]
            if here != indent or not (body == "-" or body.startswith("- ")):
                if here > indent:
                    raise YamlError(number, "this line is deeper than its list")
                break
            item = body[1:].strip()
            if not item:
                self.at += 1
                if self.at < len(self.lines) and self.lines[self.at][1] > indent:
                    out.append(self.block(self.lines[self.at][1]))
                else:
                    out.append(None)
                continue
            inner = indent + len(body) - len(item)
            if _split_key(item) is not None and not item.startswith(("[", "{", '"', "'")):
                # `- key: value` starts a mapping at the item's own column.
                self.lines[self.at] = (number, inner, item)
                out.append(self.mapping(inner))
            elif item.startswith("- "):
                self.lines[self.at] = (number, inner, item)
                out.append(self.sequence(inner))
            else:
                self.at += 1
                out.append(_scalar(item))
        return out


def parse(text: str):
    lines = _lines(text)
    if not lines:
        return None
    reader = _Reader(lines)
    value = reader.block(lines[0][1])
    if reader.at < len(lines):
        raise YamlError(lines[reader.at][0], "this line is outside the document's top block")
    return value


# Reading files ----------------------------------------------------------------


def _load(root: Path, rel: str, problems: list[str]):
    path = (root / rel)
    try:
        resolved = path.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        problems.append(f"{rel}: outside the repo, not read")
        return None
    if not resolved.is_file():
        problems.append(f"{rel}: no such file here")
        return None
    data = resolved.read_bytes()
    if len(data) > MAX_BYTES:
        problems.append(f"{rel}: larger than {MAX_BYTES // 1024} KB, not read")
        return None
    try:
        return parse(data.decode("utf-8-sig"))
    except (UnicodeError, YamlError, RecursionError) as exc:
        problems.append(f"{rel}: not read as YAML ({exc})")
        return None


def _rel_of(base: str, ref: str) -> str | None:
    """A file a pipeline names, repo-relative. A file in another repo (``@repo`` or ``owner/repo/...``) is None."""
    ref = ref.strip()
    if "@" in ref or _UNRESOLVED.search(ref):
        return None
    if ref.startswith("./"):
        return ref[2:]
    if ref.startswith("/"):
        return ref.lstrip("/")
    folder = base.rsplit("/", 1)[0] if "/" in base else ""
    parts = []
    for part in (folder + "/" + ref if folder else ref).split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    return "/".join(parts)


def _subst(value, params: dict):
    """``${{ parameters.x }}`` / ``${{ inputs.x }}`` replaced by a literal the YAML passes; the rest left as written."""
    if isinstance(value, str):
        def one(match):
            name = match.group(1) or match.group(2)
            given = params.get(name)
            return given if isinstance(given, str) and not _UNRESOLVED.search(given) else match.group(0)
        return _EXPR.sub(one, value)
    if isinstance(value, list):
        return [_subst(item, params) for item in value]
    if isinstance(value, dict):
        return {key: _subst(item, params) for key, item in value.items()}
    return value


def _declared(doc, key: str) -> dict:
    """The defaults a template or reusable workflow declares for its parameters or inputs."""
    out = {}
    found = doc.get(key) if isinstance(doc, dict) else None
    if isinstance(found, list):
        for row in found:
            if isinstance(row, dict) and isinstance(row.get("name"), str) and isinstance(row.get("default"), str):
                out[row["name"]] = row["default"]
    elif isinstance(found, dict):
        for name, row in found.items():
            if isinstance(row, dict) and isinstance(row.get("default"), str):
                out[name] = row["default"]
            elif isinstance(row, str) and key == "parameters":
                out[name] = row
    return out


def _env_name(value) -> str | None:
    if isinstance(value, dict):
        value = value.get("name")
    return value.strip() if isinstance(value, str) and value.strip() else None


def _narrow(text) -> list[str] | None:
    """The branches a condition names on refs/heads/<branch>; None when it names none."""
    if not isinstance(text, str):
        return None
    found = _REF.findall(text) + _GH_REF_NAME.findall(text) + _AZ_BRANCH_NAME.findall(text)
    out = []
    for name in found:
        if name not in out:
            out.append(name)
    return out or None


def _list(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


# GitHub -----------------------------------------------------------------------


def _gh_branches(doc: dict) -> tuple[list[str], bool]:
    """(branches, reusable only) from a workflow's ``on``."""
    on = doc.get("on", doc.get("true"))
    if isinstance(on, str):
        on = {on: None}
    elif isinstance(on, list):
        on = {item: None for item in on if isinstance(item, str)}
    if not isinstance(on, dict):
        return ["*"], False
    if set(on) == {"workflow_call"}:
        return [], True
    push = on.get("push")
    if "push" in on and isinstance(push, dict):
        branches = _list(push.get("branches"))
        tags = _list(push.get("tags"))
        if branches:
            return branches, False
        if tags:
            return [f"tag {tag}" for tag in tags], False
    return ["*"], False


def _depths(graph: dict[str, list[str]]) -> dict[str, int]:
    depth: dict[str, int] = {}

    def walk(name: str, seen: tuple) -> int:
        if name in depth:
            return depth[name]
        if name in seen:
            return 1
        parents = [walk(parent, seen + (name,)) for parent in graph.get(name, []) if parent in graph]
        depth[name] = 1 + max(parents, default=0)
        return depth[name]

    for name in graph:
        walk(name, ())
    return depth


def _github(root: Path, rel: str, doc: dict, problems: list[str]) -> list[dict]:
    branches, reusable = _gh_branches(doc)
    if reusable:
        return []
    jobs = doc.get("jobs") if isinstance(doc.get("jobs"), dict) else {}
    graph = {name: _list((job or {}).get("needs")) for name, job in jobs.items() if isinstance(job, dict)}
    depth = _depths(graph)
    found = []
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        own = _narrow(job.get("if")) or branches
        uses = job.get("uses")
        if isinstance(uses, str) and uses.startswith("./"):
            called = _rel_of(rel, uses)
            inner = _load(root, called, problems) if called else None
            if not isinstance(inner, dict):
                continue
            call = inner.get("on").get("workflow_call") if isinstance(inner.get("on"), dict) else None
            given = job.get("with") if isinstance(job.get("with"), dict) else {}
            params = {**_declared(call if isinstance(call, dict) else {}, "inputs"),
                      **{key: value for key, value in given.items() if isinstance(value, str)}}
            inner_jobs = inner.get("jobs") if isinstance(inner.get("jobs"), dict) else {}
            inner_graph = {key: _list((value or {}).get("needs")) for key, value in inner_jobs.items()
                           if isinstance(value, dict)}
            inner_depth = _depths(inner_graph)
            for key, value in inner_jobs.items():
                env = _env_name(_subst((value or {}).get("environment"), params)) if isinstance(value, dict) else None
                if env:
                    narrowed = _narrow(_subst(value.get("if"), params)) or own
                    found.append({"env": env, "branches": narrowed, "depth": depth[name] + inner_depth[key] - 1,
                                  "source": called})
            continue
        env = _env_name(job.get("environment"))
        if env:
            found.append({"env": env, "branches": own, "depth": depth[name], "source": None})
    return found


# Azure Pipelines --------------------------------------------------------------


def _az_branches(doc: dict) -> list[str]:
    trigger = doc.get("trigger")
    if trigger is None or trigger == "none":
        return ["*"]
    if isinstance(trigger, (str, list)):
        return _list(trigger) or ["*"]
    if isinstance(trigger, dict):
        include = _list((trigger.get("branches") or {}).get("include")) if isinstance(trigger.get("branches"), dict) \
            else _list(trigger.get("branches"))
        if include:
            return include
        tags = (trigger.get("tags") or {}).get("include") if isinstance(trigger.get("tags"), dict) else None
        if _list(tags):
            return [f"tag {tag}" for tag in _list(tags)]
    return ["*"]


class _Azure:
    def __init__(self, root: Path, problems: list[str]) -> None:
        self.root = root
        self.problems = problems

    def _template(self, base: str, item: dict, key: str, params: dict, depth: int) -> tuple[list, str | None]:
        """The ``key`` list of a template an item names, with its parameters filled in; (items, the file)."""
        ref = item.get("template")
        rel = _rel_of(base, _subst(ref, params)) if isinstance(ref, str) else None
        if rel is None or depth > MAX_DEPTH:
            self.problems.append(f"{base}: template {ref} is in another repo or not plain; not read")
            return [], None
        doc = _load(self.root, rel, self.problems)
        if not isinstance(doc, dict):
            return [], None
        given = {k: v for k, v in (item.get("parameters") or {}).items() if isinstance(v, str)} \
            if isinstance(item.get("parameters"), dict) else {}
        merged = {**_declared(doc, "parameters"), **{k: _subst(v, params) for k, v in given.items()}}
        return [(entry, rel, merged) for entry in _list_of(doc.get(key))], rel

    def stages(self, base: str, items: list, params: dict, depth: int = 0, cond: list | None = None) -> list:
        """Flatten stage items: templates, ``${{ if }}`` inserts. Each is (stage, file, params, narrowed)."""
        out = []
        for item in items:
            if not isinstance(item, dict):
                continue
            if "template" in item and "stage" not in item:
                rows, _rel = self._template(base, item, "stages", params, depth + 1)
                for entry, rel, merged in rows:
                    out += self.stages(rel, [entry], merged, depth + 1, cond)
                continue
            inserts = [key for key in item if key.startswith("${{")]
            if inserts:
                for key in inserts:
                    narrowed = _narrow(_subst(key, params))
                    out += self.stages(base, _list_of(item[key]), params, depth, narrowed or [key])
                continue
            out.append((item, base, params, cond))
        return out

    def jobs(self, base: str, items: list, params: dict, depth: int = 0, cond: list | None = None) -> list:
        out = []
        for item in items:
            if not isinstance(item, dict):
                continue
            if "template" in item and "job" not in item and "deployment" not in item:
                rows, _rel = self._template(base, item, "jobs", params, depth + 1)
                for entry, rel, merged in rows:
                    out += self.jobs(rel, [entry], merged, depth + 1, cond)
                continue
            inserts = [key for key in item if key.startswith("${{")]
            if inserts:
                for key in inserts:
                    narrowed = _narrow(_subst(key, params))
                    out += self.jobs(base, _list_of(item[key]), params, depth, narrowed or [key])
                continue
            out.append((item, base, params, cond))
        return out


def _list_of(value) -> list:
    return value if isinstance(value, list) else []


def _azure(root: Path, rel: str, doc: dict, problems: list[str]) -> list[dict]:
    reader = _Azure(root, problems)
    params = _declared(doc, "parameters")
    branches = _az_branches(doc)
    stages_raw = doc.get("stages")
    extends = doc.get("extends")
    if stages_raw is None and isinstance(extends, dict) and isinstance(extends.get("template"), str):
        rows, _file = reader._template(rel, extends, "stages", params, 1)
        stages = []
        for entry, file, merged in rows:
            stages += reader.stages(file, [entry], merged, 1)
    elif stages_raw is None and isinstance(doc.get("jobs"), list):
        stages = [({"stage": "default", "jobs": doc["jobs"], "dependsOn": []}, rel, params, None)]
    else:
        stages = reader.stages(rel, _list_of(stages_raw), params)
    names = []
    graph: dict[str, list[str]] = {}
    for at, (stage, _file, _params, _cond) in enumerate(stages):
        name = str(stage.get("stage") or f"stage-{at + 1}")
        names.append(name)
        if "dependsOn" in stage:
            graph[name] = _list(stage.get("dependsOn"))
        else:
            graph[name] = [names[at - 1]] if at else []
    depth = _depths(graph)
    found = []
    for at, (stage, file, stage_params, cond) in enumerate(stages):
        stage = _subst(stage, stage_params)
        stage_branches = cond or _narrow(stage.get("condition")) or branches
        for job, job_file, job_params, job_cond in reader.jobs(file, _list_of(stage.get("jobs")), stage_params):
            job = _subst(job, job_params)
            env = _env_name(job.get("environment"))
            if env:
                found.append({"env": env, "branches": job_cond or _narrow(job.get("condition")) or stage_branches,
                              "depth": depth[names[at]], "source": job_file if job_file != rel else None})
    return found


# Lines ------------------------------------------------------------------------


def pipelines(root: Path) -> list[str]:
    """The pipeline files here, repo-relative and sorted."""
    root = Path(root)
    found = []
    folder = root / GITHUB_DIR
    if folder.is_dir():
        found += [f"{GITHUB_DIR}/{path.name}" for path in folder.iterdir()
                  if path.is_file() and path.suffix.lower() in (".yml", ".yaml")]
    for pattern in AZURE_GLOB:
        found += [path.name for path in root.glob(pattern) if path.is_file()]
    return sorted(set(found))


def unresolved_fields(env: str, branch: str) -> list[str]:
    return [field for field, value in (("env", env), ("branch", branch)) if _UNRESOLVED.search(value)]


def scan(root: Path) -> dict:
    """Every promotion line the pipeline YAML here gives, and the files it could not read."""
    root = Path(root)
    problems: list[str] = []
    lines: dict[tuple[str, str, str], dict] = {}
    files = pipelines(root)
    for rel in files:
        doc = _load(root, rel, problems)
        if not isinstance(doc, dict):
            continue
        found = _github(root, rel, doc, problems) if rel.startswith(GITHUB_DIR + "/") else \
            _azure(root, rel, doc, problems)
        if not found:
            continue
        ranks = {depth: at for at, depth in enumerate(sorted({row["depth"] for row in found}), start=1)}
        for row in found:
            for branch in row["branches"] or ["*"]:
                key = (rel, row["env"], branch)
                line = {"pipeline": rel, "env": row["env"], "branch": branch, "order": ranks[row["depth"]]}
                if row["source"]:
                    line["source"] = row["source"]
                gaps = unresolved_fields(row["env"], branch)
                if gaps:
                    line["unresolved"] = gaps
                if key not in lines or lines[key]["order"] > line["order"]:
                    lines[key] = line
    ordered = sorted(lines.values(), key=lambda line: (line["pipeline"], line["order"], line["env"], line["branch"]))
    return {"files": files, "lines": ordered, "problems": problems}
