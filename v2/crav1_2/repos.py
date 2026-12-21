"""The client repo record, ``repos.json`` in the project folder (2.0.0-alpha.19; there since 2.0.0-alpha.26).

One entry per source repo the starter scanned: ``repo`` (a short unique name), ``location`` (the checkout's path
relative to the project root, ``.`` when the kit lives inside it, ``../sample`` when the kit has its own repo),
``url`` (the ``origin`` remote, never with credentials; left out when there is none) and ``commit`` (the full
commit read; left out for a folder with no git). Nothing else: verdicts and hashes are the starter's own record
(``starter_record``).

The kit treats every client repo as an outside repo, whether the kit lives inside it or beside it. The file is
committed, written only by the engine (the starter's yes, ``repos remove``), read only through the engine word
``repos``, sorted keys, one entry per line, UTF-8, LF, one trailing newline. A file that fails ``validate`` is a
refusal that names the entry and the problem, never a silent rewrite.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.paths import REPOS_JSON

ENTRY_KEYS = ("commit", "location", "repo", "url")
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
# user:token@ or user@ in front of a host, in an https or ssh URL.
_CREDENTIALS = re.compile(r"^([a-z][a-z0-9+.-]*://)[^/@]+@", re.IGNORECASE)


def lines_json(top: dict) -> bytes:
    """Sorted keys; each list entry on one line; UTF-8, LF, one trailing newline."""
    parts = []
    for key in sorted(top):
        value = top[key]
        if isinstance(value, list):
            if not value:
                parts.append(f'  "{key}": []')
                continue
            rows = ",\n".join("    " + json.dumps(item, sort_keys=True, ensure_ascii=False) for item in value)
            parts.append(f'  "{key}": [\n{rows}\n  ]')
        else:
            parts.append(f'  "{key}": {json.dumps(value, ensure_ascii=False)}')
    return ("{\n" + ",\n".join(parts) + "\n}\n").encode("utf-8")


def has_credentials(url: str) -> bool:
    return bool(_CREDENTIALS.match(url)) and not url.lower().startswith("ssh://git@")


def clean_url(url: str | None) -> str | None:
    """The remote without credentials: ``https://user:token@host/x`` becomes ``https://host/x``. An ssh
    ``git@host:org/repo`` form has no secret and stays."""
    if not url:
        return None
    url = url.strip()
    if url.lower().startswith("ssh://git@"):
        return url
    return _CREDENTIALS.sub(r"\1", url)


def slug(text: str) -> str:
    """A lowercase slug: other characters become -, a trailing .git goes."""
    text = re.sub(r"\.git$", "", text.strip().rstrip("/"), flags=re.IGNORECASE)
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or "repo"


def validate(data: object) -> str | None:
    """The one check for the record. None when it holds, else the problem naming the entry."""
    if not isinstance(data, dict) or set(data) != {"v", "repos"}:
        return "must be an object with v and repos only."
    if data["v"] != 1:
        return f"has version {data['v']!r}; this engine reads version 1."
    entries = data["repos"]
    if not isinstance(entries, list):
        return "repos must be a list."
    seen = set()
    for number, entry in enumerate(entries, 1):
        name = entry.get("repo") if isinstance(entry, dict) else None
        where = f"entry {number}" + (f" ({name})" if isinstance(name, str) else "")
        if not isinstance(entry, dict):
            return f"{where} is not an object."
        extra = sorted(set(entry) - set(ENTRY_KEYS))
        if extra:
            return f"{where} has an unknown key {extra[0]}."
        if not isinstance(name, str) or not NAME.fullmatch(name):
            return f"{where} needs a repo name that is a lowercase slug."
        if name in seen:
            return f"{where} repeats the repo name {name}."
        seen.add(name)
        if not isinstance(entry.get("location"), str) or not entry["location"].strip():
            return f"{where} needs a location."
        if "commit" in entry and (not isinstance(entry["commit"], str) or not COMMIT.fullmatch(entry["commit"])):
            return f"{where} has a commit that is not 40 hex characters."
        if "url" in entry and (not isinstance(entry["url"], str) or not entry["url"].strip()):
            return f"{where} has an empty url."
        if "url" in entry and has_credentials(entry["url"]):
            return f"{where} has a url with credentials in it."
    if [item["repo"] for item in entries] != sorted(item["repo"] for item in entries):
        return "repos must be sorted by repo name."
    return None


def parse(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError("is not valid JSON.") from exc
    problem = validate(data)
    if problem:
        raise ValueError(problem)
    return [dict(item) for item in data["repos"]]


def read(project: Path) -> list[dict]:
    """The entries as stored; a missing file is an empty record. A file that fails the check is refused."""
    path = Path(project) / REPOS_JSON
    if not path.is_file():
        return []
    try:
        return parse(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise EngineError(f"Refused: {REPOS_JSON} {exc if isinstance(exc, ValueError) else 'is not UTF-8 text.'} "
                          "Run `repos check`; restore it from git. The engine never rewrites it silently.") from exc


def for_views(project: Path) -> list[dict] | None:
    """The record for rendering, read once by the caller; None when missing or invalid, never an error."""
    try:
        return read(project)
    except EngineError:
        return None


def problem(text: str) -> str | None:
    """For the guarded write: None when ``text`` is a valid record in the stored form."""
    try:
        entries = parse(text)
    except ValueError as exc:
        return str(exc)
    if to_bytes(entries).decode("utf-8") != text:
        return "is not in the stored form (sorted keys, one entry per line)."
    return None


def to_bytes(entries: list[dict]) -> bytes:
    ordered = sorted(({key: entry[key] for key in ENTRY_KEYS if entry.get(key)} for entry in entries),
                     key=lambda item: item["repo"])
    return lines_json({"v": 1, "repos": ordered})


def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False,
                              timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def location_of(project: Path, root: Path) -> tuple[str, bool]:
    """The checkout's path relative to the project root, with / separators, and whether it is shareable (an
    absolute path is not: it holds only on this machine)."""
    try:
        rel = os.path.relpath(Path(root).resolve(), Path(project).resolve())
    except ValueError:  # another drive
        return Path(root).resolve().as_posix(), False
    return Path(rel).as_posix(), True


def read_root(project: Path, root: Path, git: bool) -> dict:
    """What the scan reads for one repo: location, url and commit, before the name is settled."""
    location, shareable = location_of(project, root)
    entry = {"location": location}
    url = clean_url(_git(root, "remote", "get-url", "origin")) if git else None
    if url:
        entry["url"] = url
    commit = _git(root, "rev-parse", "HEAD") if git else None
    if commit and COMMIT.fullmatch(commit):
        entry["commit"] = commit
    base = (url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1] if url else "") or Path(root).resolve().name
    return {"entry": entry, "base": slug(base), "shareable": shareable}


def plan_entries(current: list[dict], read: list[dict]) -> list[dict]:
    """Each scanned repo's entry and its state against the record: ``new``, ``updated`` or ``unchanged``. An
    entry is matched by location; a new one takes its slug, or the slug with -2, -3 on a clash."""
    taken = {item["repo"] for item in current}
    out = []
    for found in read:
        entry = dict(found["entry"])
        same = next((item for item in current if item["location"] == entry["location"]), None)
        note = ""
        if same is not None:
            entry["repo"] = same["repo"]
            state = "unchanged" if {k: same.get(k) for k in ENTRY_KEYS} == {k: entry.get(k) for k in ENTRY_KEYS} \
                else "updated"
        else:
            name, number = found["base"], 2
            while name in taken:
                name = f"{found['base']}-{number}"
                number += 1
            if name != found["base"]:
                note = f"the name {found['base']} is taken, so this one is {name}"
            entry["repo"] = name
            taken.add(name)
            state = "new"
        out.append({"entry": {key: entry[key] for key in ENTRY_KEYS if key in entry}, "state": state,
                    "note": note, "shareable": found["shareable"]})
    return out


def merged(current: list[dict], planned: list[dict]) -> list[dict]:
    """The record the yes writes: the current entries with the planned ones in place."""
    by_name = {item["repo"]: dict(item) for item in current}
    for item in planned:
        by_name[item["entry"]["repo"]] = dict(item["entry"])
    return sorted(by_name.values(), key=lambda item: item["repo"])


def entry_line(entry: dict) -> str:
    return "  ".join([entry["repo"], entry["location"], entry.get("url") or "-", entry.get("commit") or "-"])


def planned_lines(planned: list[dict]) -> list[str]:
    """What the scan and the preview print for the entries the yes writes."""
    lines = []
    for item in planned:
        entry = item["entry"]
        at = f"commit {entry['commit'][:12]}" if entry.get("commit") else "no git commit, not pinned"
        extra = [item["note"]] if item["note"] else []
        if not item["shareable"]:
            extra.append("an absolute location, not shareable: it holds only on this machine")
        lines.append(f"- {entry['repo']}: {entry['location']}, {at} ({item['state']})"
                     + ("; " + "; ".join(extra) if extra else ""))
    return lines


def cited_by(state: dict, name: str) -> list[str]:
    """Note passages that point into the entry, as ``note#passage``."""
    out = []
    for note_id, note in sorted((state.get("notes") or {}).items()):
        for passage in note.get("passage_list") or []:
            if passage.get("repo") == name:
                out.append(f"{note_id}#{passage['id']}")
    return out


def repos_word(project: Path, args: list[str]) -> dict:
    """``repos list`` (read only), ``repos check``, ``repos remove <repo>``. There is no add: the starter's yes
    writes each entry from what its scan read."""
    if args == ["list"]:
        entries = read(project)
        text = "\n".join(entry_line(entry) for entry in entries) if entries else "No repos recorded yet."
        return {"wrote": False, "repos": entries, "text": text + "\n"}
    if args == ["check"]:
        path = Path(project) / REPOS_JSON
        if not path.is_file():
            return {"wrote": False, "ok": True, "text": f"{REPOS_JSON} is not there yet: nothing to check.\n"}
        try:
            found = problem(path.read_bytes().decode("utf-8"))
        except UnicodeError:
            found = "is not UTF-8 text."
        if found:
            return {"wrote": False, "ok": False, "text": f"{REPOS_JSON} {found}\n"}
        return {"wrote": False, "ok": True, "text": f"{REPOS_JSON} is ok.\n"}
    if len(args) == 2 and args[0] == "remove":
        from crav1_2.paths import guarded_write  # noqa: PLC0415
        from crav1_2.repo import show_state  # noqa: PLC0415

        entries = read(project)
        name = args[1]
        if name not in {item["repo"] for item in entries}:
            raise EngineError(f"Refused: there is no repo {name} in {REPOS_JSON}.")
        citing = cited_by(show_state(project), name)
        if citing:
            raise EngineError(f"Refused: {len(citing)} note passage{'s' if len(citing) != 1 else ''} cite {name} "
                              f"({', '.join(citing[:5])}). A cited repo stays in the record.")
        guarded_write(project, REPOS_JSON, to_bytes([item for item in entries if item["repo"] != name]))
        from crav1_2.view_run import write_repos_view  # noqa: PLC0415  the generated page follows the record

        return {"wrote": True, "paths": [REPOS_JSON, *write_repos_view(project)],
                "text": f"Removed {name} from {REPOS_JSON}.\n"}
    raise EngineError("Refused: repos takes list, check, or remove <repo>.")
