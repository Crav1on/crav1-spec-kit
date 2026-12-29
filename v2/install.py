#!/usr/bin/env python3
"""Install kit 2.0 next to 1.x, at user level. Words: install, uninstall, status, add-vendor codex,
remove-vendor codex, dry-run.

--home is an internal test hook. It is not a user-facing option.
The installer never writes a project's content root (crav1/, 2.0.0-alpha.25) or the project folder's events.jsonl.
Claude Code and Cursor are always installed, each with the always-on rule (C001) that holds the short standing
rules. Codex (2.0.0-alpha.43, C145) is installed at user level, its skills
only, with $-prefixed commands until the swap-over (decision 25), once add-vendor codex adds it; the install record
lists the vendors, and install keeps the list of the previous record.
Every folder name, prefix, and install path comes from crav1_2/names.py (2.0.0-alpha.21).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

# The names module sits next to this file in the kit (v2/crav1_2/) and under engine/ once installed.
_HERE = Path(__file__).resolve().parent
for _root in (_HERE, _HERE / "engine"):
    if (_root / "crav1_2" / "names.py").is_file():
        if str(_root) not in sys.path:
            sys.path.insert(0, str(_root))
        break
from crav1_2 import names  # noqa: E402

ENGINE = "2.0.0-alpha.49"
MIN_1X = (1, 205, 0)
VENDOR_WORDS = ("add-vendor", "remove-vendor")
PROTECTED_EXACT = {
    f"{names.PROJECT_DIR}/events.jsonl",
    f"{names.PROJECT_DIR}/.gitattributes",
    f"{names.PROJECT_DIR}/engine.json",
}


def _utf8() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (AttributeError, OSError, ValueError):
            pass


def source_root() -> Path:
    here = Path(__file__).resolve().parent
    if (here / "crav1_2" / "version.py").is_file() and (here / "skills" / f"{names.SKILL_PREFIX}help" / "SKILL.md").is_file():
        return here
    raise SystemExit("Refused: run install from the kit v2/ directory.")


def payloads(root: Path, vendors: tuple[str, ...] | list[str] = names.DEFAULT_VENDORS) -> list[tuple[str, bytes]]:
    files: list[tuple[str, bytes]] = []
    engine_files = (
        list((root / "crav1_2").rglob("*.py"))
        + list((root / "crav1_2" / "templates").glob("*.md"))
        + list((root / "crav1_2" / "flows").glob("*.yaml"))
    )
    for path in sorted(engine_files):
        if "__pycache__" in path.parts:
            continue
        rel = Path(names.ENGINE_HOME) / path.relative_to(root)
        files.append((rel.as_posix(), path.read_bytes()))
    # The kit docs the help words read (2.0.0-alpha.43): ask-kit and whats-new find them beside the engine package.
    # The parity ledger is maintainer bookkeeping, not a user doc: it is not installed and ask-kit skips it.
    docs = [root / "README.md", root / "CHANGELOG.md",
            *sorted(path for path in (root / "docs").rglob("*.md") if path.name not in names.DOCS_SKIPPED)]
    for path in docs:
        if path.is_file():
            files.append(((Path(names.ENGINE_HOME) / path.relative_to(root)).as_posix(), path.read_bytes()))
    files.append((f"{names.USER_DIR}/install.py", (root / "install.py").read_bytes()))
    plugin = (root / "cursor-plugin" / "plugin.json").read_bytes()
    files.append((f"{names.CURSOR_PLUGIN}/.cursor-plugin/plugin.json", plugin))
    files.extend(always_on(root))
    skills_root = root / "skills"
    for skill in sorted(path for path in skills_root.iterdir() if path.is_dir() and path.name.startswith(names.SKILL_PREFIX)):
        for path in sorted(item for item in skill.rglob("*") if item.is_file()):
            rel = path.relative_to(skill).as_posix()
            data = filled(path)
            files.append((f"{names.CURSOR_PLUGIN}/skills/{skill.name}/{rel}", data))
            files.append((f"{names.CLAUDE_SKILLS}/{skill.name}/{rel}", data))
            if "codex" in vendors:
                files.append((f"{names.CODEX_SKILLS}/{skill.name}/{rel}", codex_text(path, data)))
    agents = root / "agents"
    if agents.is_dir():
        for path in sorted(agents.glob(f"{names.SKILL_PREFIX}*.md")):
            data = filled(path)
            files.append((f"{names.CURSOR_PLUGIN}/agents/{path.name}", data))
            files.append((f"{names.CLAUDE_AGENTS}/{path.name}", data))
    return files


def codex_text(path: Path, data: bytes) -> bytes:
    """A skill file as Codex reads it: every command is $-prefixed until the swap-over (decision 25)."""
    if path.suffix != ".md":
        return data
    return data.replace(names.COMMAND_PREFIX.encode("utf-8"), names.CODEX_COMMAND_PREFIX.encode("utf-8"))


def record_vendors(record: dict | None) -> list[str]:
    """The vendors an install record lists; a record from before 2.0.0-alpha.43 lists Claude Code and Cursor."""
    listed = (record or {}).get("vendors")
    if not isinstance(listed, list) or any(item not in names.VENDORS for item in listed):
        return list(names.DEFAULT_VENDORS)
    return sorted(set(listed) | set(names.DEFAULT_VENDORS))


def filled(path: Path) -> bytes:
    """Skill, agent or rule text with the project-folder token (2.0.0-alpha.21) and the content-root token (C001)
    filled in; other files as they are."""
    data = path.read_bytes()
    tokens = (names.PROJECT_DIR_TOKEN.encode("utf-8"), names.CONTENT_ROOT_TOKEN.encode("utf-8"))
    if path.suffix not in (".md", ".mdc") or not any(token in data for token in tokens):
        return data
    return names.fill(data.decode("utf-8")).encode("utf-8")


def always_on(root: Path) -> list[tuple[str, bytes]]:
    """The always-on rule (C001), filled in: the Cursor plugin's rule as it is, and Claude Code's user rule without
    the Cursor front matter, so both hosts load the same short rules in every session."""
    data = filled(root / names.ALWAYS_ON_SOURCE)
    text = data.decode("utf-8")
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        raise SystemExit(f"Refused: {names.ALWAYS_ON_SOURCE} has no front matter.")
    body = text[4:].split("\n---\n", 1)[1].lstrip("\n")
    problem = rule_problem(root, body)
    if problem:
        raise SystemExit(f"Refused: the always-on rule {names.ALWAYS_ON_SOURCE} {problem}.")
    return [(names.CURSOR_RULE, data), (names.CLAUDE_RULE, body.encode("utf-8"))]


# The always-on rule stays the short form (C001): its full text is the standing rules page beside the engine.
RULE_MAX_LINES = 24
_SPEC_TEXT = re.compile(r"^(?:#{2,3} AC\d+\b|(?:Given|When|Then|And|But) \S)")


def rule_problem(root: Path, text: str) -> str | None:
    """Why the always-on rule may not be installed, or None. Instructions, skills and specs are kept apart (C001):
    the rule stays short, and it never holds a spec: no section heading or status line of the spec template, and no
    scenario."""
    lines = text.splitlines()
    template = (root / names.ENGINE_PACKAGE / "templates" / "spec.md").read_text(encoding="utf-8").splitlines()
    spec_lines = {line.strip() for line in template if line.startswith(("## ", "Status: "))}
    for line in lines:
        if line.strip() in spec_lines or _SPEC_TEXT.match(line):
            return f"holds spec text ({line.strip()}); never put a spec in always-on instructions, name its folder"
    if len(lines) > RULE_MAX_LINES:
        return f"has {len(lines)} lines; the short form keeps to {RULE_MAX_LINES} and the full text is the docs page"
    return None


def _parse_version(value: str | None) -> tuple[int, int, int] | None:
    if not value:
        return None
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", value.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def _recorded_folders(home: Path) -> set[str]:
    """The folders a 2.0 install record names a file in (2.0.0-alpha.48), as paths under your home."""
    try:
        record = _load_record(home)
    except SystemExit:
        return set()
    out = set()
    for rel in (record or {}).get("files") or {}:
        parts = rel.replace("\\", "/").split("/")
        out |= {"/".join(parts[:n]) for n in range(1, len(parts))}
    return out


def one_x_plugin(home: Path, path: Path, recorded: set[str] | None = None) -> bool:
    """A Cursor plugin.json is a 1.x kit's by what it says (2.0.0-alpha.48, 1.3), never by its folder name: its
    version is 1.*; a 2.* version is kit 2.0's; with no readable version, it is 1.x unless a 2.0 install record names
    its plugin folder. The final 2.0 plugin folder is named crav1."""
    folder = path.parent.parent
    if path.parent.name != ".cursor-plugin" or folder.name not in (names.NEW_PLUGIN_ID, names.LEGACY_1X_USER_PARKED):
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        data = None
    version = data.get("version") if isinstance(data, dict) else None
    if isinstance(version, str) and version.strip().lstrip("v").startswith("1."):
        return True
    if isinstance(version, str) and re.match(r"v?[2-9]\d*\.", version.strip()):
        return False
    recorded = _recorded_folders(home) if recorded is None else recorded
    return _safe_rel(home, folder) not in recorded


def park_one_x_plugin(home: Path, dry_run: bool) -> list[dict]:
    """The cutover step at user level (2.0.0-alpha.48, 1.3): a confirmed 1.x crav1 plugin folder where the 2.0 plugin
    goes is renamed to crav1x, so the 2.0 plugin can take the name. Nothing else is renamed; with dry_run nothing."""
    target = home / names.CURSOR_PLUGIN
    manifest = target / ".cursor-plugin" / "plugin.json"
    if target.name != names.NEW_PLUGIN_ID or not manifest.is_file() or not one_x_plugin(home, manifest):
        return []
    parked = target.with_name(names.LEGACY_1X_USER_PARKED)
    if parked.exists():
        raise SystemExit(f"Refused: ~/{_safe_rel(home, parked)} already exists; move it away first.")
    if not dry_run:
        os.rename(target, parked)
    return [{"from": _safe_rel(home, target), "to": _safe_rel(home, parked)}]


def one_x_installs(home: Path) -> list[dict]:
    """1.x plugin.json and the Claude user kit record. A plugin is 1.x by its contents or the install record
    (2.0.0-alpha.48), never by its folder name; crav1-2 is not 1.x."""
    found = []
    plugins = home / ".cursor" / "plugins"
    recorded = _recorded_folders(home)
    if plugins.is_dir():
        for path in sorted(plugins.rglob("plugin.json")):
            if not one_x_plugin(home, path, recorded):
                continue
            item = {"path": _safe_rel(home, path), "version": None, "parsed": None}
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                item["error"] = "unreadable"
                found.append(item)
                continue
            version = data.get("version") if isinstance(data, dict) else None
            item["version"] = version if isinstance(version, str) else None
            item["parsed"] = _parse_version(item["version"])
            if item["parsed"] is None:
                item["error"] = "unreadable"
            found.append(item)
    workflow = home / ".claude" / "skills" / "crav1-docs" / "reference" / "workflow.md"
    changelog = home / ".claude" / "skills" / "crav1-docs" / "CHANGELOG.md"
    record = workflow if workflow.is_file() else changelog if changelog.is_file() else None
    if record is not None:
        item = {"path": _safe_rel(home, record), "version": None, "parsed": None}
        try:
            text = record.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            item["error"] = "unreadable"
            found.append(item)
        else:
            if record.name == "workflow.md":
                match = re.search(r"^Kit version:\s*v?(\d+\.\d+\.\d+)\s*$", text, re.M)
            else:
                match = re.search(r"^##\s+v?(\d+\.\d+\.\d+)\b", text, re.M)
            if match:
                item["version"] = match.group(1)
                item["parsed"] = _parse_version(match.group(1))
            if item["parsed"] is None:
                item["error"] = "unreadable"
            found.append(item)
    return found


def _safe_rel(home: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(home.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def one_x_block(installs: list[dict]) -> dict:
    if not installs:
        return {
            "found": False,
            "ok": True,
            "note": "No installed 1.x kit was found. Install is allowed.",
            "installs": [],
        }
    problems = []
    for item in installs:
        parsed = item.get("parsed")
        if parsed is None or parsed < MIN_1X:
            label = item.get("version") or "unreadable"
            problems.append(f"{label} at {item['path']}")
    return {
        "found": True,
        "ok": not problems,
        "minimum": "1.205.0",
        "installs": [
            {"path": item["path"], "version": item.get("version"), "ok": item.get("parsed") is not None and item["parsed"] >= MIN_1X}
            for item in installs
        ],
        "note": None if not problems else "installed 1.x is older than 1.205.0: " + ", ".join(problems),
    }


def _refuse_old(block: dict) -> None:
    if block["found"] and not block["ok"]:
        raise SystemExit(
            "Refused: installed 1.x is older than 1.205.0 (" + block["note"].split(": ", 1)[-1] + "). Update 1.x before installing 2.0."
        )


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record_path(home: Path) -> Path:
    return home / names.INSTALL_RECORD


def _now() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def _protected(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    # The content root (2.0.0-alpha.25): the SoT, the views, the specs and the design sandbox.
    if rel == names.CONTENT_ROOT or rel.startswith(names.CONTENT_ROOT + "/"):
        return True
    if rel in PROTECTED_EXACT or rel.startswith(f"{names.PROJECT_DIR}/sessions/"):
        return True
    return False


def _under(home: Path, path: Path) -> bool:
    try:
        resolved = path.resolve()
        root = home.resolve()
    except OSError:
        return False
    return resolved == root or root in resolved.parents


def _load_record(home: Path) -> dict | None:
    path = _record_path(home)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Refused: ~/{names.INSTALL_RECORD} is not readable.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
        raise SystemExit(f"Refused: ~/{names.INSTALL_RECORD} is not a file list.")
    return data


def kit_source(root: Path) -> str | None:
    """Where this kit came from (2.0.0-alpha.43): the origin of the git checkout that holds v2/, or that checkout's
    folder when it has no origin. update-kit fetches a release tag from it. None outside a git checkout."""
    import subprocess  # noqa: PLC0415

    def git(*args: str) -> str | None:
        try:
            done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=30,
                                  check=False, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout.strip() if done.returncode == 0 and done.stdout.strip() else None

    top = git("rev-parse", "--show-toplevel")
    if top is None:
        return None
    origin = git("remote", "get-url", "origin")
    return without_credentials(origin) if origin else top


def without_credentials(url: str) -> str:
    """The origin URL with its credentials taken out (2.0.0-alpha.47): the install record never keeps one. An http or
    https URL loses its whole ``user[:token]@`` part; another scheme (ssh) keeps its login name, which the fetch needs
    and which is no secret, and loses any password. ``git@host:path`` and a local path stay as they are."""
    import re  # noqa: PLC0415

    url = re.sub(r"^(https?://)[^/@]*@", r"\1", url, flags=re.I)
    return re.sub(r"^([A-Za-z][A-Za-z0-9+.-]*://[^/:@]*):[^/@]*@", r"\1@", url)


def _write_record(home: Path, files: dict[str, str], vendors: list[str] | None = None,
                  source: str | None = None) -> None:
    body = {
        "version": ENGINE,
        "engine": ENGINE,
        "installed_at": _now(),
        "vendors": sorted(vendors or names.DEFAULT_VENDORS),
        "files": files,
    }
    if source:
        body["source"] = source
    path = _record_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(body, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def _prune(home: Path, rels: list[str]) -> None:
    """Remove empty directories that held installed files. Never remove home, .cursor, .claude or .codex."""
    stop = {home.resolve()}
    for name in (".cursor", ".claude", ".codex"):
        candidate = home / name
        if candidate.exists():
            stop.add(candidate.resolve())
    for rel in rels:
        folder = (home / rel).parent
        while True:
            try:
                resolved = folder.resolve()
            except OSError:
                break
            if resolved in stop or folder == home:
                break
            rel_folder = folder.relative_to(home).as_posix()
            if _protected(rel_folder) or not folder.is_dir() or folder.is_symlink() or any(folder.iterdir()):
                break
            parent = folder.parent
            try:
                folder.rmdir()
            except OSError:
                break
            folder = parent
    engine = home / names.ENGINE_HOME
    crav = home / names.USER_DIR
    package = engine / names.ENGINE_PACKAGE
    for folder in (package / "templates", package / "flows", package, engine, crav):
        if folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir()):
            try:
                folder.rmdir()
            except OSError:
                pass


def _skill_folder(rel: str) -> str | None:
    """The kit-prefixed skill folder an installed file sits in, for example ``.claude/skills/<prefix>walk``."""
    for base in (f"{names.CLAUDE_SKILLS}/", f"{names.CURSOR_PLUGIN}/skills/", f"{names.CODEX_SKILLS}/"):
        rest = rel[len(base):] if rel.startswith(base) else ""
        name, _sep, inner = rest.partition("/")
        if inner and name.startswith(names.SKILL_PREFIX):
            return base + name
    return None


def _retired(home: Path, listed: list[str]) -> list[str]:
    """Files the previous install record names in a kit-prefixed skill folder this kit no longer ships (2.0.0-alpha.27).

    Only those files: a folder the kit still ships, an agent, the engine, and anything the record does not name stay.
    """
    try:
        record = _load_record(home)
    except SystemExit:
        return []
    if record is None:
        return []
    shipped = {_skill_folder(rel) for rel in listed}
    return sorted(rel for rel in record["files"] if _skill_folder(rel) not in shipped | {None})


def _remove_retired(home: Path, retired: list[str]) -> list[dict]:
    """Remove the retired files that are as the install wrote them, then their empty folders. A changed file stays."""
    record = _load_record(home) or {"files": {}}
    removed, kept = [], []
    for rel in retired:
        path = home / rel
        if not path.is_file() or path.is_symlink() or not _under(home, path):
            continue
        if _changed(path, record["files"][rel]):
            kept.append({"path": rel, "reason": "hash differs"})
            continue
        path.unlink()
        removed.append(rel)
    _prune(home, removed)
    return kept


def install(home: Path, dry_run: bool, vendors: list[str] | None = None, action: str = "install") -> dict:
    block = one_x_block(one_x_installs(home))
    _refuse_old(block)
    # The cutover step at user level (2.0.0-alpha.48): only when the 2.0 plugin folder takes a 1.x plugin's name.
    parked = park_one_x_plugin(home, dry_run)
    try:
        previous = _load_record(home)
    except SystemExit:
        previous = None
    vendors = sorted(set(vendors if vendors is not None else record_vendors(previous)) | set(names.DEFAULT_VENDORS))
    files = payloads(source_root(), vendors)
    listed = [rel for rel, _data in files]
    if any(_protected(rel) for rel in listed):
        raise SystemExit("Refused: the install list includes project SoT state.")
    result = {
        "action": action,
        "dry_run": dry_run,
        "version": ENGINE,
        "vendors": vendors,
        "parked_1x": parked,
        "codex": codex_line(vendors),
        "one_x": block,
        "files": listed,
    }
    retired = _retired(home, listed)
    result["retired"] = retired
    if dry_run:
        return result
    home.mkdir(parents=True, exist_ok=True)
    result["retired_kept"] = _remove_retired(home, retired)
    written = {}
    for rel, data in files:
        path = home / rel
        if not _under(home, path.parent if path.parent.exists() else home):
            raise SystemExit(f"Refused: {rel} is outside the home directory.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if not _under(home, path):
            path.unlink(missing_ok=True)
            raise SystemExit(f"Refused: {rel} is outside the home directory.")
        written[rel] = _digest(data)
    source = kit_source(source_root()) or (previous or {}).get("source")
    _write_record(home, written, vendors, source if isinstance(source, str) else None)
    result["installed"] = True
    return result


def codex_line(vendors: list[str]) -> str:
    if "codex" in vendors:
        return f"installed at user level: ~/{names.CODEX_SKILLS}/, commands start with {names.CODEX_COMMAND_PREFIX}"
    return "not installed; add-vendor codex adds it at user level"


def vendor(home: Path, word: str, name: str, dry_run: bool) -> dict:
    """``add-vendor codex`` or ``remove-vendor codex``: install again with the vendor list changed. Removing a
    vendor removes its files as the install wrote them (a changed file stays)."""
    if name != "codex":
        raise SystemExit("Refused: the vendor that can be added or removed is codex; Claude Code and Cursor are "
                         "always installed.")
    record = _load_record(home)
    if record is None and word == "remove-vendor":
        raise SystemExit("Refused: kit 2.0 is not installed.")
    current = record_vendors(record)
    wanted = sorted(set(current) | {name}) if word == "add-vendor" else sorted(set(current) - {name})
    return install(home, dry_run, wanted, action=word)


def _changed(path: Path, digest: str) -> bool:
    if not path.is_file():
        return False
    return hashlib.sha256(path.read_bytes()).hexdigest() != digest


def status(home: Path) -> dict:
    record = _load_record(home)
    block = one_x_block(one_x_installs(home))
    if record is None:
        return {
            "action": "status",
            "installed": False,
            "version": None,
            "vendors": [],
            "codex": codex_line([]),
            "one_x": block,
            "changed": [],
        }
    changed = []
    for rel, digest in sorted(record["files"].items()):
        path = home / rel
        if path.is_file() and _changed(path, digest):
            changed.append(rel)
    return {
        "action": "status",
        "installed": True,
        "version": record.get("version"),
        "vendors": record_vendors(record),
        "codex": codex_line(record_vendors(record)),
        "one_x": block,
        "changed": changed,
        "files": len(record["files"]),
    }


def uninstall(home: Path, dry_run: bool) -> dict:
    record = _load_record(home)
    if record is None:
        raise SystemExit("Refused: kit 2.0 is not installed.")
    deleted = []
    kept = []
    for rel, digest in sorted(record["files"].items()):
        if _protected(rel):
            kept.append({"path": rel, "reason": "protected"})
            continue
        path = home / rel
        if not path.is_file():
            continue
        if not _under(home, path):
            kept.append({"path": rel, "reason": "outside home"})
            continue
        if _changed(path, digest):
            kept.append({"path": rel, "reason": "hash differs"})
            continue
        if not dry_run:
            path.unlink()
        deleted.append(rel)
    if not dry_run:
        if kept:
            remaining = {item["path"]: record["files"][item["path"]] for item in kept if item["path"] in record["files"]}
            _write_record(home, remaining, record_vendors(record), record.get("source"))
        else:
            record_path = _record_path(home)
            if record_path.is_file():
                record_path.unlink()
        _prune(home, deleted)
    return {
        "action": "uninstall",
        "dry_run": dry_run,
        "deleted": deleted,
        "kept": kept,
    }


def _emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


USAGE = "Refused: words are install, uninstall, status, add-vendor codex, remove-vendor codex, and dry-run."


def main(argv: list[str] | None = None) -> int:
    _utf8()
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--home", default=None)
    parser.add_argument("words", nargs="*")
    try:
        args, unknown = parser.parse_known_args(argv)
    except SystemExit:
        print(USAGE, file=sys.stderr)
        return 2
    words = list(args.words)
    if unknown or not words or words[0] not in {"install", "uninstall", "status", *VENDOR_WORDS}:
        print(USAGE, file=sys.stderr)
        return 2
    dry = words[-1] == "dry-run" and words[0] != "status"
    if dry:
        words = words[:-1]
    if words[0] in VENDOR_WORDS:
        if len(words) != 2:
            print(USAGE, file=sys.stderr)
            return 2
    elif len(words) != 1:
        print("Refused: say install, uninstall, status, or install dry-run, or uninstall dry-run.", file=sys.stderr)
        return 2
    home = Path(args.home).expanduser() if args.home else Path.home()
    try:
        if words[0] == "install":
            _emit(install(home, dry))
        elif words[0] == "status":
            _emit(status(home))
        elif words[0] in VENDOR_WORDS:
            _emit(vendor(home, words[0], words[1], dry))
        else:
            _emit(uninstall(home, dry))
    except SystemExit as exc:
        message = exc.args[0] if exc.args else "Refused."
        if isinstance(message, int):
            return message
        print(message, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
