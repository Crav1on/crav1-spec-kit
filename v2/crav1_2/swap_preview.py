"""swap-preview: what the later swap-over would rename (2.0.0-alpha.21).

A dry run of the rename table in ``crav1_2.names``: the project folder, the
skill folders and command words, the agent files, the user-level install
paths, the plugin id, and every ``{{PROJECT_DIR}}`` token in skill and agent
text. It reads only; it writes no file, runs no git command, needs no git
identity, and never asks a host. The engine package keeps its name
(decision C).
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import names
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError
from crav1_2.generated import is_generated

ENGINE_ROOT = Path(__file__).resolve().parent.parent


def _new(old: str) -> str:
    """One name with the rename table applied: folder, then prefix, then plugin id."""
    if old == names.PROJECT_DIR or old.startswith(names.PROJECT_DIR + "/"):
        return names.NEW_PROJECT_DIR + old[len(names.PROJECT_DIR):]
    if old.startswith(names.SKILL_PREFIX):
        return names.NEW_SKILL_PREFIX + old[len(names.SKILL_PREFIX):]
    if old.startswith(names.COMMAND_PREFIX):
        return "/" + names.NEW_SKILL_PREFIX + old[len(names.COMMAND_PREFIX):]
    return old


def _kit_text_root() -> Path | None:
    """The kit's own skills and agents: v2/ in the kit repo. An installed engine has none beside it."""
    return ENGINE_ROOT if (ENGINE_ROOT / "skills").is_dir() else None


def _skills(root: Path | None) -> tuple[list[str], list[str]]:
    if root is None:
        return [], []
    skills = sorted(path.name for path in (root / "skills").iterdir()
                    if path.is_dir() and path.name.startswith(names.SKILL_PREFIX))
    agents_dir = root / "agents"
    agents = sorted(path.name for path in agents_dir.glob(f"{names.SKILL_PREFIX}*.md")) if agents_dir.is_dir() else []
    return skills, agents


def _tokens(root: Path | None) -> list[dict]:
    if root is None:
        return []
    found = []
    for folder in ("skills", "agents"):
        base = root / folder
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            try:
                count = path.read_text(encoding="utf-8").count(names.PROJECT_DIR_TOKEN)
            except (OSError, UnicodeError):
                continue
            if count:
                found.append({"file": path.relative_to(root).as_posix(), "tokens": count})
    return found


def _generated(repo: Path) -> list[str]:
    """Generated views whose first line names the project folder; the swap-over rebuilds them."""
    places = [path for folder in (names.SOT_DIR, names.VIEWS_DIR) for path in (repo / folder).glob("*.md")]
    specs = repo / names.SPECS_DIR
    if specs.is_dir():
        places += [path for path in specs.glob("*/*.md") if path.name in ("tasks.md", "verify.md", "status.md")]
    out = []
    for path in sorted(places):
        try:
            if path.is_file() and not path.is_symlink() and is_generated(path.read_text(encoding="utf-8")):
                out.append(path.relative_to(repo).as_posix())
        except (OSError, UnicodeError):
            continue
    return out


def swap_preview(repo: Path, args: list[str]) -> dict:
    """``swap-preview``: the renames, read-only."""
    if args:
        raise EngineError("Refused: swap-preview takes no words, only `repo <path>` last.")
    folder = repo / names.PROJECT_DIR
    project = {
        "folder": names.PROJECT_DIR,
        "to": names.NEW_PROJECT_DIR,
        "present": folder.is_dir(),
        "target_present": (repo / names.NEW_PROJECT_DIR).exists(),
        "files": sorted(path.relative_to(repo).as_posix() for path in folder.rglob("*") if path.is_file())
        if folder.is_dir() else [],
    }
    root = _kit_text_root()
    skills, agents = _skills(root)
    install = [
        {"from": f"~/{old}", "to": f"~/{_install_new(old)}"}
        for old in (names.CURSOR_PLUGIN + "/", f"{names.CLAUDE_SKILLS}/{names.SKILL_PREFIX}*/",
                    f"{names.CLAUDE_AGENTS}/{names.SKILL_PREFIX}*.md", names.ENGINE_HOME + "/", names.INSTALL_RECORD)
    ]
    out = {
        "wrote": False,
        "word": "swap-preview",
        "renames": [{"what": what, "from": old, "to": new} for what, old, new in names.RENAMES],
        # Retired skills folded into a final skill and word (2.0.0-alpha.27): no folder to rename, only the word.
        "folds": [{"from": old, "to": new} for what, old, new in names.RENAMES if what == "fold"],
        "project": project,
        "skills": [{"from": name, "to": _new(name)} for name in skills],
        "commands": [{"from": "/" + name, "to": _new("/" + name)} for name in skills],
        "agents": [{"from": name, "to": _new(name)} for name in agents],
        "install": install,
        "plugin": {"from": names.PLUGIN_ID, "to": names.NEW_PLUGIN_ID},
        "package": {"from": names.ENGINE_PACKAGE, "to": names.ENGINE_PACKAGE},
        "tokens": _tokens(root),
        "generated": _generated(repo),
    }
    out["text"] = _text(out, root is not None)
    out["ending"] = "Run next: nothing. This release renames nothing; the swap-over is a later release.\n"
    check_ending(out["ending"])
    return out


def _install_new(old: str) -> str:
    if old.startswith(names.USER_DIR + "/"):
        return names.NEW_PROJECT_DIR + old[len(names.USER_DIR):]
    if old.startswith(names.CURSOR_PLUGIN):
        return old.replace(f"/{names.PLUGIN_ID}", f"/{names.NEW_PLUGIN_ID}", 1)
    return old.replace(f"/{names.SKILL_PREFIX}", f"/{names.NEW_SKILL_PREFIX}", 1)


def _text(out: dict, kit: bool) -> str:
    project = out["project"]
    lines = ["Swap-over preview. Nothing was written.", ""]
    if project["present"]:
        moved = len(project["files"])
        lines.append(f"Project folder: {project['folder']}/ -> {project['to']}/ ({moved} file{'s' if moved != 1 else ''})")
        if project["target_present"]:
            lines.append(f"  {project['to']}/ already exists here; the swap-over moves the files into it.")
    else:
        lines.append(f"Project folder: {project['folder']}/ -> {project['to']}/ (not in this project yet)")
    if out["generated"]:
        lines.append(f"Generated views to rebuild (their first line names the folder): {len(out['generated'])}")
    if kit:
        lines.append(f"Skill folders and command words: {len(out['skills'])}")
        lines += [f"  /{row['from']} -> /{row['to']}" for row in out["skills"]]
        if out["agents"]:
            lines.append(f"Agent files: {len(out['agents'])}")
            lines += [f"  {row['from']} -> {row['to']}" for row in out["agents"]]
    else:
        lines.append(f"Skill folders and command words: {names.COMMAND_PREFIX}<x> -> /{names.NEW_SKILL_PREFIX}<x>")
    if out["folds"]:
        lines.append(f"Folded into a final skill (no folder left to rename): {len(out['folds'])}")
        lines += [f"  {row['from']} -> {row['to']}" for row in out["folds"]]
    lines.append("Install paths:")
    lines += [f"  {row['from']} -> {row['to']}" for row in out["install"]]
    lines.append(f"Plugin id: {out['plugin']['from']} -> {out['plugin']['to']}")
    lines.append(f"Engine package: {out['package']['from']} (unchanged)")
    count = sum(row["tokens"] for row in out["tokens"])
    if kit:
        lines.append(f"{names.PROJECT_DIR_TOKEN} tokens to fill: {count} in {len(out['tokens'])} file"
                     f"{'s' if len(out['tokens']) != 1 else ''}")
        lines += [f"  {row['file']} ({row['tokens']})" for row in out["tokens"]]
    else:
        lines.append(f"{names.PROJECT_DIR_TOKEN} tokens: filled at install; the swap-over fills them in the kit text.")
    return "\n".join(lines) + "\n"
