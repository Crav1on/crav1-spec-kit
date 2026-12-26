"""The help words (2.0.0-alpha.43, C002, C005, C008, C132): ask-kit, list-skills, name-table and whats-new.

Engine word ``guide ask <question> | skills | names | news [<version>] | next [only-mine] [with-designs]``. Every
word reads only; none writes, commits or asks a host.

``ask-kit`` answers from the kit docs in a fixed order, and every answer line cites a file and line:

1. the words table (``crav1_2/words.py``);
2. the kit README (``README.md`` beside the engine package);
3. the kit docs (``docs/``);
4. the skill files (each skill's ``SKILL.md`` and ``references/``).

The kit root is the folder that holds the engine package: ``v2/`` in the kit repo, the user-level ``engine/``
folder once installed (install copies the README, the changelog and the docs there). The skills sit beside it in
the kit repo and under ``.claude/skills`` in your home once installed. ``whats-new`` reads the changelog in the
same root. ``next-step`` is ``crav1_2.help_rank``.

Every word prints the reminder sentence (``words.REMINDER``, decision 35), and every kit script runs as the same
``python -X utf8 -m crav1_2`` call on every host (C005).
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import names
from crav1_2 import words as wt
from crav1_2.errors import EngineError

# The one engine call on every host (C005): Cursor, Claude Code and Codex run the same words the same way.
ENGINE_CALL = "python -X utf8 -m crav1_2"
SOURCES = ("words", "readme", "docs", "skills")
SOURCE_LABELS = {"words": "the words table", "readme": "the README", "docs": "the kit docs",
                 "skills": "the skill files"}
PER_SOURCE = 3
MOST = 8
_HEADING = re.compile(r"^## (\S+)(?: \((\d{4}-\d{2}-\d{2})\))?\s*$")
USAGE = ("guide ask <question> | skills | names | news [<version>] | news since <version> | next [only-mine] "
         "[with-designs]")


def kit_root() -> Path:
    """The folder that holds the engine package (v2/ in the kit repo, engine/ once installed)."""
    return Path(__file__).resolve().parent.parent


def skills_root(root: Path | None = None) -> Path:
    root = root or kit_root()
    beside = root / "skills"
    return beside if beside.is_dir() else Path.home() / names.CLAUDE_SKILLS


def _shown(path: Path, root: Path) -> str:
    """A path as a reader types it: relative to the kit root (2.0.0-alpha.48, so a swapped root cites ``README.md``
    as it cites ``v2/README.md`` today without the folder), else under your home."""
    for base, prefix in ((root, ""), (Path.home(), "~/")):
        try:
            return prefix + path.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            continue
    return path.name


def _read(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def _words_hits(root: Path, terms: list[str]) -> list[dict]:
    """The table rows whose word, skill or description hold the terms, cited at their line in words.py."""
    from crav1_2.known import score  # noqa: PLC0415  the shared read's matching

    path = root / names.ENGINE_PACKAGE / "words.py"
    lines = _read(path)
    out = []
    for row in wt.WORDS:
        text = f"{names.command(row.skill)} {row.word}: {row.description}"
        found = score(f"{row.skill} {row.word} {row.description}", terms)
        if not found:
            continue
        line = _line_of(lines, row)
        out.append({"source": "words", "path": path, "line": line, "text": text, "score": found})
    return out


def _line_of(lines: list[str], row) -> int:
    probes = [f'"{row.word}"', row.description[:28]]
    for probe in probes:
        for number, line in enumerate(lines, 1):
            if probe and probe in line:
                return number
    for number, line in enumerate(lines, 1):
        if line.startswith("WORDS = ("):
            return number
    return 1


def _file_hits(source: str, paths: list[Path], terms: list[str]) -> list[dict]:
    from crav1_2.known import score  # noqa: PLC0415

    out = []
    for path in paths:
        fence = False
        for number, line in enumerate(_read(path), 1):
            if line.lstrip().startswith("```"):
                fence = not fence
                continue
            text = re.sub(r"^(?:[-*]|\d+\.)\s+", "", line.strip())
            if fence or not text or text.startswith(("<!--", "---")):
                continue
            found = score(text, terms)
            if found:
                out.append({"source": source, "path": path, "line": number, "text": text, "score": found})
    return out


def doc_paths(root: Path) -> dict[str, list[Path]]:
    """The files of each source after the words table, in the fixed order."""
    docs = root / "docs"
    skills = skills_root(root)
    skill_files: list[Path] = []
    if skills.is_dir():
        for folder in sorted(path for path in skills.iterdir()
                             if path.is_dir() and path.name.startswith(names.SKILL_PREFIX)):
            skill_files += [folder / "SKILL.md"] if (folder / "SKILL.md").is_file() else []
            skill_files += sorted((folder / "references").rglob("*.md")) if (folder / "references").is_dir() else []
    return {"readme": [root / "README.md"] if (root / "README.md").is_file() else [],
            "docs": sorted(path for path in docs.rglob("*.md") if path.name not in names.DOCS_SKIPPED)
            if docs.is_dir() else [],
            "skills": skill_files}


def _clip(text: str, most: int = 200) -> str:
    return text if len(text) <= most else text[: most - 1].rstrip() + "…"


def ask(question: str, root: Path | None = None) -> dict:
    """``ask-kit <question>``: the best lines of each source, in the fixed order, each with its file and line."""
    from crav1_2.known import terms_of  # noqa: PLC0415

    root = root or kit_root()
    terms = terms_of(question)
    if not terms:
        raise EngineError("Refused: ask-kit takes a question, as in `ask-kit how do I park a spec`.")
    paths = doc_paths(root)
    found = {"words": _words_hits(root, terms)}
    for source in SOURCES[1:]:
        found[source] = _file_hits(source, paths[source], terms)
    picked: list[dict] = []
    for source in SOURCES:
        rows = sorted(found[source], key=lambda row: (-row["score"], str(row["path"]), row["line"]))[:PER_SOURCE]
        picked += rows
    picked = picked[:MOST]
    lines = [f"Answer to: {question}", ""]
    if not picked:
        lines.append("No kit file answers this. Try other words, or `list-skills` for every word.")
    for row in picked:
        row["cite"] = f"{_shown(row['path'], root)}:{row['line']}"
        lines.append(f"- {_clip(row['text'])} (`{row['cite']}`)")
    used = [SOURCE_LABELS[source] for source in SOURCES if any(row["source"] == source for row in picked)]
    if used:
        lines += ["", "Read in this order: " + ", ".join(SOURCE_LABELS[s] for s in SOURCES) + ". Answered from: "
                  + ", ".join(used) + "."]
    lines += ["", wt.REMINDER, "Wrote nothing."]
    return {"wrote": False, "question": question, "terms": terms, "order": list(SOURCES),
            "answers": [{"source": row["source"], "cite": row["cite"], "text": row["text"]} for row in picked],
            "text": "\n".join(lines) + "\n"}


def skills_text() -> dict:
    """``list-skills``: every skill and its words from the table, the starters, and the one engine call."""
    lines = ["Skills of this install, from the words table:", "", wt.list_text().rstrip("\n"), "",
             "To start, from the workflow order:"]
    for old, (name, text) in wt.STARTERS.items():
        lines.append(f"- `{wt.command(name, text)}` (was `{old}`)")
    from crav1_2 import run_rules  # noqa: PLC0415

    lines += ["", f"Every kit script runs the same way on every host: `{ENGINE_CALL} <words>`.",
              "Pick the interpreter once for the run: on Windows "
              + ", then ".join(f"`{name}`" for name in run_rules.interpreters("win32")) + "; elsewhere "
              + ", then ".join(f"`{name}`" for name in run_rules.interpreters("linux"))
              + f". `{run_rules.STORE_ALIAS}` means not found. Set `PYTHONUTF8=1`; never pipe the output, add "
              "`get <field>` for one value.", "", wt.REMINDER, "Wrote nothing."]
    return {"wrote": False, "starters": [wt.command(*pair) for pair in wt.STARTERS.values()],
            "text": "\n".join(lines) + "\n"}


def names_text() -> dict:
    """``name-table``: the earlier names and what they are now."""
    return {"wrote": False, "rows": wt.name_rows(),
            "text": wt.name_text() + "\n" + wt.REMINDER + "\nWrote nothing.\n"}


def changelog_sections(text: str) -> list[dict]:
    """Each ``## <version> (<date>)`` section of the changelog: version, date, first line number, its lines."""
    out: list[dict] = []
    for number, line in enumerate(text.splitlines(), 1):
        match = _HEADING.match(line)
        if match:
            out.append({"version": match.group(1), "date": match.group(2), "line": number, "lines": []})
        elif out:
            out[-1]["lines"].append(line)
    return out


def news(version: str | None = None, root: Path | None = None) -> dict:
    """``whats-new [<version>]``: the summary of the newest changelog section, or of one version, with its line."""
    root = root or kit_root()
    path = root / "CHANGELOG.md"
    if not path.is_file():
        raise EngineError(f"Refused: there is no changelog beside the engine ({_shown(path, root)}). Install the kit "
                          "again to bring it.")
    sections = changelog_sections(path.read_text(encoding="utf-8", errors="replace"))
    if not sections:
        raise EngineError("Refused: the changelog has no version heading.")
    found = sections[0] if version is None else next((s for s in sections if s["version"] == version), None)
    if found is None:
        raise EngineError(f"Refused: the changelog has no {version}. Newest: {sections[0]['version']}.")
    body = _summary(found)
    cite = f"{_shown(path, root)}:{found['line']}"
    lines = [f"What is new in {found['version']}" + (f" ({found['date']})" if found["date"] else "") + f" (`{cite}`):",
             "", body, "", wt.REMINDER, "Wrote nothing."]
    return {"wrote": False, "version": found["version"], "cite": cite, "text": "\n".join(lines) + "\n"}


def _summary(section: dict) -> str:
    """A changelog section's summary: its lines before the first bold heading."""
    summary = []
    for line in section["lines"]:
        if line.startswith("**"):
            break
        summary.append(line)
    return "\n".join(summary).strip()


# A version for whats-new since (2.0.0-alpha.47): x.y, x.y.z, or x.y.z with a pre-release such as alpha.44.
_VERSION = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+)(?:-([0-9A-Za-z]+(?:\.[0-9A-Za-z]+)*))?)?$")


def release_key(version: str) -> tuple | None:
    """The release order of a version: x.y is x.y.0, and a pre-release comes before its release, its parts compared
    as numbers when they are numbers (alpha.9 before alpha.10). None when it is not a version."""
    match = _VERSION.fullmatch(version or "")
    if not match:
        return None
    major, minor, patch, pre = match.groups()
    parts = tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in (pre or "").split(".") if part)
    return (int(major), int(minor), int(patch or 0), 0 if pre else 1, parts)


def news_since(version: str, root: Path | None = None) -> dict:
    """``whats-new since <version>``: every changelog section newer than the version, newest first, each with its
    summary and its file and line. Writes nothing."""
    since = release_key(version)
    if since is None:
        raise EngineError(f"Refused: since takes a version such as 2.0, 2.0.1 or 2.0.0-alpha.44; {version} is not "
                          "one.")
    root = root or kit_root()
    path = root / "CHANGELOG.md"
    if not path.is_file():
        raise EngineError(f"Refused: there is no changelog beside the engine ({_shown(path, root)}). Install the kit "
                          "again to bring it.")
    sections = changelog_sections(path.read_text(encoding="utf-8", errors="replace"))
    if not sections:
        raise EngineError("Refused: the changelog has no version heading.")
    newer = [section for section in sections if (release_key(section["version"]) or ()) > since]
    newer.sort(key=lambda section: release_key(section["version"]), reverse=True)
    found = []
    if not newer:
        lines = [f"Nothing in the changelog is newer than {version}. Newest: {sections[0]['version']}."]
    else:
        lines = [f"What is new since {version}, newest first ({len(newer)} "
                 f"{'version' if len(newer) == 1 else 'versions'}):"]
    for section in newer:
        cite = f"{_shown(path, root)}:{section['line']}"
        found.append({"version": section["version"], "cite": cite})
        lines += ["", f"{section['version']}" + (f" ({section['date']})" if section["date"] else "")
                  + f" (`{cite}`):", "", _summary(section)]
    lines += ["", wt.REMINDER, "Wrote nothing."]
    return {"wrote": False, "since": version, "versions": found, "text": "\n".join(lines) + "\n"}


def guide_word(project: Path, args: list[str]) -> dict:
    """``guide ...``: the help skill's words. Reads only."""
    if not args:
        return {"wrote": False, "card": True, "text": wt.card_text("help")}
    word, rest = args[0], args[1:]
    if word == "ask":
        return ask(" ".join(rest))
    if word == "skills" and not rest:
        return skills_text()
    if word == "names" and not rest:
        return names_text()
    if word == "news" and rest[:1] == ["since"]:
        if len(rest) != 2:
            raise EngineError("Refused: news since takes one version, as in news since 2.0.0-alpha.44.")
        return news_since(rest[1])
    if word == "news" and len(rest) <= 1:
        return news(rest[0] if rest else None)
    if word == "next":
        from crav1_2.help_rank import next_step  # noqa: PLC0415

        return next_step(project, rest)
    raise EngineError(f"Refused: guide takes {USAGE}.")
