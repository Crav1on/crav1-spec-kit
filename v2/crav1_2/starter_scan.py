"""`starter scan <paths...>`: a read-only inventory for the starter (2.0.0-alpha.14, reworked 2.0.0-alpha.18).

The scan states facts and judges nothing (2.0.0-alpha.18). Inside a git work
tree it lists what git tracks; untracked files are listed apart and git-ignored
ones collapse to one row per folder. Outside git it walks the folder and skips
dependency and generated-output folders, since nothing says what is tracked.

Per file: size, SHA-256, text or binary, encoding, a format fact for a binary
or a message (Office, PDF, image, mail; used to convert, view or hand a file
on, never to decide what it means), duplicates, and how many candidates
(secrets, personal data, public addresses) its text holds, never the values.
After an earlier yes each file is new, changed or unchanged and carries the
earlier verdict (``was``), and a source that is no longer there is gone: from
the starter's record (``sot/starter.json``, 2.0.0-alpha.19) and the commit in
``sot/repos.json``, or, in an alpha.18 project, from its per-note manifests,
which are read and never rewritten. Each path is read from its own repo root.

The files are grouped by folder, two levels below the root (``src/Sample.App/``),
root files as ``./``, and a group over 200 files split one level deeper. The
groups are the inventory the model judges: what each folder is, and whether a
reader of ``sot/`` needs its words. Tracked files are cited unless judged.
Standard library only.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.names import COMMAND_PREFIX
from crav1_2.paths import PROJECT_DIR
from crav1_2.redact import IpLists, check_addresses, load_ip_lists, secret_spans

MAX_READ = 5_000_000
MAX_FINDS = 50
MAX_GROUPS = 120  # groups printed; the JSON keeps them all
MAX_FILES = 300  # file rows in the printed JSON form; the plan reads them all
GROUP_DEPTH = 2
GROUP_SPLIT = 200
TOP_EXT = 5
# The manifest note of a source from outside the repo starts with this; its path is never recorded.
OUTSIDE = "outside the repo"
OUTSIDE_GROUP = "(outside the repo)"
KIT_RECORDS = ("sot/", f"{PROJECT_DIR}/", ".git/")

# Format facts, not meaning (2.0.0-alpha.18): what a binary can be converted from or viewed as, and which text
# files are mail or chat to hand to add-to-sot.
MESSAGE = {".eml", ".vtt", ".srt", ".mbox"}
OFFICE = {".docx": "word", ".xlsx": "spreadsheet", ".pptx": "slides", ".pdf": "pdf", ".doc": "word-legacy",
          ".xls": "spreadsheet-legacy", ".ppt": "slides-legacy", ".odt": "word-legacy", ".msg": "mail-binary"}
IMAGE = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".ico"}
CONVERTIBLE = {"word", "spreadsheet", "slides", "pdf"}
DOCUMENT_FORMATS = CONVERTIBLE | {"word-legacy", "spreadsheet-legacy", "slides-legacy", "office-legacy", "mail-binary"}

# Only for the walk outside a git work tree, where nothing says what is tracked.
SKIP_DIRS = {
    "node_modules": "dependencies", "bower_components": "dependencies", ".venv": "dependencies",
    "venv": "dependencies", "site-packages": "dependencies", "Pods": "dependencies",
    "__pycache__": "generated output", "dist": "generated output", "build": "generated output",
    "out": "generated output", "target": "generated output", "bin": "generated output", "obj": "generated output",
    ".next": "generated output", "coverage": "generated output", ".pytest_cache": "generated output",
    ".tox": "generated output", ".gradle": "generated output",
}

# Personal-data candidates. Scripts find what has a shape; the skill places it and finds what has none.
_EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<![\w+])(?:\+\d{1,3}[ .-]?\(?\d{1,4}\)?(?:[ .-]?\d{2,4}){2,4}"
                    r"|\(?0\d{1,4}\)?[ -]\d{2,4}(?:[ -]\d{2,4}){1,3})(?![\w-])")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")
_CARD = re.compile(r"(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])")
# IP addresses are not found here (2.0.0-alpha.17): the shared rule in ``redact`` keeps them by default and
# follows the project's allow list and redact list. The scan counts the public ones to check.
_EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net")
_RESERVED_TLDS = ("example", "test", "invalid", "localhost")
# A git diff header line: hashes, not a card or a number.
_GIT_INDEX = re.compile(r"(?m)^index [0-9a-f]{7,40}\.\.[0-9a-f]{7,40}(?: \d{6})?$")
_ID_NUMBER = re.compile(r"(?<![\w-])(?:(?:19|20)?\d{6}[-+]\d{4}|\d{3}-\d{2}-\d{4}|[A-CEGHJ-PR-TW-Z]{2}\d{6}[A-D])(?![\w-])")
_BIRTH = re.compile(r"(?i)\b(?:born|birth\s?date|date of birth|dob|birthday)\b[^\n]{0,20}?"
                    r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})")
_DATE_LIKE = re.compile(r"^\d{4}[-./]\d{2}[-./]\d{2}$")
# Verdict words by the outcome an alpha.17 manifest recorded, for a row with no verdict column.
VERDICT_OF = {"stored": "store", "cited": "cite", "converted": "convert", "left-out": "leave-out"}


def _luhn(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        number = int(char)
        if index % 2:
            number = number * 2 - 9 if number > 4 else number * 2
        total += number
    return total % 10 == 0


def _iban_ok(text: str) -> bool:
    raw = text.replace(" ", "")
    if not 15 <= len(raw) <= 34:
        return False
    moved = raw[4:] + raw[:4]
    number = "".join(str(int(char, 36)) for char in moved)
    return int(number) % 97 == 1


def _example_email(value: str) -> bool:
    """An address on a reserved example domain or top-level name: a placeholder, not a person."""
    domain = value.rsplit("@", 1)[-1].lower()
    return (domain.rsplit(".", 1)[-1] in _RESERVED_TLDS
            or any(domain == base or domain.endswith("." + base) for base in _EXAMPLE_DOMAINS))


def people_spans(text: str) -> list[tuple[str, int, int]]:
    """Personal-data candidates as (kind, start, end). For the redaction a yes asked for; never printed."""
    spans: list[tuple[str, int, int]] = []
    for match in _EMAIL.finditer(text):
        if _example_email(match.group(0)):
            continue
        spans.append(("email", match.start(), match.end()))
    for match in _IBAN.finditer(text):
        if _iban_ok(match.group(0)):
            spans.append(("iban", match.start(), match.end()))
    for match in _CARD.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        if 13 <= len(digits) <= 19 and len(set(digits)) > 1 and _luhn(digits):
            spans.append(("card", match.start(), match.end()))
    for match in _ID_NUMBER.finditer(text):
        spans.append(("id-number", match.start(), match.end()))
    for match in _PHONE.finditer(text):
        value = match.group(0).strip()
        digits = re.sub(r"\D", "", value)
        if 8 <= len(digits) <= 15 and not _DATE_LIKE.match(value) and not _ID_NUMBER.fullmatch(value):
            spans.append(("phone", match.start(), match.end()))
    for match in _BIRTH.finditer(text):
        # The date only, not the words before it.
        date = re.search(r"(\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})$", match.group(0))
        spans.append(("birth-date", match.start() + date.start(), match.end()))
    quiet = [(match.start(), match.end()) for match in _GIT_INDEX.finditer(text)]
    if quiet:
        spans = [span for span in spans if not any(start <= span[1] and span[2] <= end for start, end in quiet)]
    return spans


def people_finds(text: str) -> list[dict]:
    """Personal-data candidates by kind and line. Never the value."""
    unique = {(kind, text.count("\n", 0, start) + 1) for kind, start, _end in people_spans(text)}
    return [{"kind": kind, "line": line} for kind, line in sorted(unique, key=lambda item: (item[1], item[0]))]


def candidate_counts(text: str, lists: IpLists) -> dict[str, int]:
    """How many secret, personal-data and public-address candidates a text holds, by kind and line. Never a value."""
    counts = {"secret": len(secret_spans(text)), "personal": len(people_finds(text)),
              "address": len({item["line"] for item in check_addresses(text, lists)})}
    return {key: value for key, value in counts.items() if value}


def file_format(path: Path, head: bytes) -> str | None:
    """A format fact: an Office or PDF kind, ``image``, ``archive`` or ``message``; None for any other file."""
    ext = path.suffix.lower()
    magic = _magic(head)
    if magic == "zip":
        return _office_zip(path) or (OFFICE.get(ext) if ext in OFFICE else "archive")
    if magic:
        return magic
    if ext in OFFICE:
        return OFFICE[ext]
    if ext in IMAGE:
        return "image"
    if ext in MESSAGE:
        return "message"
    return None


def _magic(head: bytes) -> str | None:
    if head.startswith(b"\x89PNG") or head.startswith(b"\xff\xd8\xff") or head[:4] in (b"GIF8",):
        return "image"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image"
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return "office-legacy"
    if head.startswith(b"PK\x03\x04"):
        return "zip"
    return None


def _office_zip(path: Path) -> str | None:
    import zipfile

    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except (OSError, zipfile.BadZipFile):
        return None
    if "word/document.xml" in names:
        return "word"
    if "xl/workbook.xml" in names:
        return "spreadsheet"
    if any(name.startswith("ppt/slides/") for name in names):
        return "slides"
    return None


def is_text(data: bytes) -> tuple[bool, str]:
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
        bom = "utf-8-bom"
    else:
        bom = "utf-8"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return False, "utf-16"
    if b"\x00" in data[:8192]:
        return False, "binary"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:
        # A cut in the middle of a character at the read limit is still text.
        if exc.start < len(data) - 4:
            return False, "unknown"
    return True, bom


def _git(repo: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False,
                              timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def head_commit(repo: Path) -> str | None:
    out = _git(repo, "rev-parse", "--short=12", "HEAD")
    return out.strip() if out else None


def committed_files(repo: Path) -> set[Path]:
    """Files git tracks in the commit read (HEAD) with no change since: their bytes are that commit's."""
    top = _git(repo, "rev-parse", "--show-toplevel")
    if not top:
        return set()
    root = Path(top.strip())
    tracked = _git(root, "ls-tree", "-r", "-z", "--name-only", "HEAD")
    if tracked is None:
        return set()
    changed = set((_git(root, "diff", "--name-only", "-z", "HEAD") or "").split("\0"))
    return {(root / rel).resolve() for rel in tracked.split("\0") if rel and rel not in changed}


def tracked_files(repo: Path) -> set[Path] | None:
    """Every file git tracks (the index), or None outside a git work tree."""
    top = _git(repo, "rev-parse", "--show-toplevel")
    if not top:
        return None
    root = Path(top.strip())
    listed = _git(root, "ls-files", "-c", "-z")
    return {(root / rel).resolve() for rel in (listed or "").split("\0") if rel}


def _skip_dir(parts: tuple[str, ...]) -> tuple[str | None, str | None]:
    """The first dependency or generated-output folder on a walked path and its reason."""
    for index, part in enumerate(parts[:-1]):
        reason = SKIP_DIRS.get(part)
        if reason:
            return "/".join(parts[: index + 1]) + "/", reason
    return None, None


def git_root(path: Path) -> Path | None:
    """The top of the git work tree that holds ``path``, or None."""
    top = _git(path if path.is_dir() else path.parent, "rev-parse", "--show-toplevel")
    return Path(top.strip()).resolve() if top else None


def _listing(root: Path, git: bool, target: Path, shown) -> tuple[list[Path], list[dict], list[Path], bool]:
    """Files to look at, the git-ignored rows (one per ignored folder or file), the untracked files, and whether
    git listed them. Read from the repo's own root (2.0.0-alpha.19).

    A file named directly is taken as asked. In a git work tree a folder walk lists what git tracks; a file git
    neither tracks nor ignores is untracked (2.0.0-alpha.17): listed apart, never an original. Outside git, a walk.
    """
    if target.is_file():
        return [target], [], [], git
    if git:
        listed = _git(root, "ls-files", "-c", "-z", "--", str(target.resolve()))
        others = _git(root, "ls-files", "-o", "--exclude-standard", "-z", "--", str(target.resolve()))
        ignored = _git(root, "ls-files", "-oi", "--exclude-standard", "--directory", "-z", "--", str(target.resolve()))
        if listed is not None and others is not None:
            files = [root / rel for rel in listed.split("\0") if rel and (root / rel).is_file()]
            untracked = [root / rel for rel in others.split("\0") if rel and (root / rel).is_file()]
            skips = [{"path": shown(root / rel), "skip": "git-ignored", "_abs": root / rel}
                     for rel in (ignored or "").split("\0") if rel]
            return files, skips, untracked, True
    files = []
    for folder, dirs, names in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        files.extend(Path(folder) / name for name in sorted(names))
    return files, [], [], False


def _rel(base: Path, path: Path) -> str | None:
    """``path`` relative to ``base`` with / separators, or None when it is not under it."""
    try:
        rel = path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return None
    return rel + ("/" if path.is_dir() and rel != "." else "")


def _show(repo: Path, path: Path) -> str:
    """A project-relative path for a file inside the project; the file name only for one outside it."""
    return _rel(repo, path) or path.name


def _inside(repo: Path, path: Path) -> bool:
    return _rel(repo, path) is not None


def _roots(project: Path, targets: list[str]) -> tuple[list[dict], list[tuple[str, Path]]]:
    """Each scanned repo, in the order named: its root, whether git tracks it, and the targets in it; and the
    targets in no repo (2.0.0-alpha.19). A path in a git work tree belongs to that repo, wherever it is. A folder
    with no git is its own repo, a non-git one; inside a project with no git, that is the project. A file named
    directly outside any git work tree and outside the project is in no repo."""
    roots: list[dict] = []
    loose: list[tuple[str, Path]] = []
    project_git = git_root(project)
    for raw in targets:
        target = (project / raw) if not Path(raw).is_absolute() else Path(raw)
        if not target.exists():
            raise EngineError(f"Refused: {raw} does not exist.")
        top = git_root(target)
        if top is not None:
            root, git = top, True
        elif _inside(project, target) and project_git is None:
            root, git = project, False
        elif target.is_dir():
            root, git = target.resolve(), False
        else:
            loose.append((raw, target))
            continue
        found = next((item for item in roots if item["root"] == root), None)
        if found is None:
            found = {"root": root, "git": git, "targets": []}
            roots.append(found)
        found["targets"].append(target)
    return roots, loose


def read_manifests(repo: Path) -> list[dict]:
    """Every row of every earlier manifest, oldest folder first. An alpha.17 manifest has four columns; the
    verdict and reason columns (2.0.0-alpha.18) read as "" there."""
    rows = []
    base = repo / "sot" / "originals"
    if not base.is_dir():
        return rows
    for folder in sorted(path for path in base.iterdir() if path.is_dir() and not path.is_symlink()):
        manifest = folder / "MANIFEST.tsv"
        if not manifest.is_file():
            continue
        lines = manifest.read_text(encoding="utf-8").splitlines()
        for line in lines[1:]:
            cells = line.split("\t") + [""] * 6
            if len(line.split("\t")) >= 3:
                rows.append({"folder": folder.name, "source": cells[0], "sha256": cells[1], "outcome": cells[2],
                             "note": cells[3], "verdict": cells[4], "reason": cells[5]})
    return rows


def earlier_verdicts(manifests: list[dict]) -> tuple[dict[str, dict], list[tuple[str, dict]]]:
    """The last recorded verdict per file and per cited folder, as ``{"verdict", "reason"}`` (2.0.0-alpha.18). A
    row from an alpha.17 manifest gives the verdict its outcome stands for."""
    files: dict[str, dict] = {}
    folders: dict[str, dict] = {}
    for row in manifests:
        if row["note"].startswith(OUTSIDE):
            continue
        was = {"verdict": row["verdict"] or VERDICT_OF.get(row["outcome"], "cite"), "reason": row["reason"]}
        (folders if row["source"].endswith("/") else files)[row["source"]] = was
    return files, sorted(folders.items(), key=lambda pair: -len(pair[0]))


def was_of(path: str, earlier: tuple[dict[str, dict], list[tuple[str, dict]]]) -> dict | None:
    files, folders = earlier
    if path in files:
        return files[path]
    from crav1_2.starter_verdict import covers  # noqa: PLC0415

    return next((was for folder, was in folders if covers(folder, path)), None)


def scan(repo: Path, targets: list[str], *, keep_abs: bool = False, full: bool = False) -> dict:
    """The inventory. ``keep_abs`` (starter apply only, never printed) keeps every row and where an outside file
    is; ``full`` keeps every row in the result. The printed form lists the groups and the rows worth a look."""
    if not targets:
        raise EngineError("Refused: starter scan needs at least one path.")
    from crav1_2.repos import plan_entries, read, read_root  # noqa: PLC0415

    repo = repo.resolve()
    rows: list[dict] = []
    skipped: dict[str, dict] = {}
    seen: set[Path] = set()
    untracked: list[tuple[str, Path]] = []
    lists = load_ip_lists(repo)
    current = read(repo)  # a record that fails its check stops the scan, the preview and the yes alike
    roots, loose = _roots(repo, targets)
    planned = plan_entries(current, [read_root(repo, item["root"], item["git"]) for item in roots])
    many = len(roots) > 1
    for item, plan in zip(roots, planned):
        root, entry = item["root"], plan["entry"]
        prefix = f"{entry['repo']}:" if many else ""
        plan["_root"] = str(root)

        def shown(path: Path, root: Path = root, prefix: str = prefix) -> str:
            return prefix + (_rel(root, path) or path.name)

        committed = committed_files(root) if item["git"] else set()
        tracked = tracked_files(root) if item["git"] else None
        for target in item["targets"]:
            files, ignored, others, listed = _listing(root, item["git"], target, shown)
            for row in ignored:
                found_in = _kit_record(repo, root, row.pop("_abs"))
                if found_in:  # the kit's own ignored files (its cache) are part of its record, not the scan
                    skipped.setdefault(found_in, {"path": found_in, "skip": "kit record"})
                else:
                    skipped.setdefault(row["path"], row)
            for path in others:
                if _kit_record(repo, root, path):
                    files.append(path)  # a kit record: one skip row, as before
                elif not path.is_symlink():
                    untracked.append((shown(path), path.resolve()))
            for path in files:
                real = path.resolve()
                if real in seen or path.is_symlink():
                    continue
                seen.add(real)
                if tracked is None:
                    origin = "walked"
                elif real in tracked:
                    origin = "tracked"
                else:
                    origin = "named" if target.is_file() or listed else "walked"
                base = {"path": shown(path), "rel": _rel(root, path), "repo": entry["repo"], "inside": True,
                        "origin": origin, "committed": real in committed, "commit": entry.get("commit")}
                rows.append(_one(repo, root, path, base, skipped, lists))
    for _raw, path in loose:
        real = path.resolve()
        if real in seen or path.is_symlink():
            continue
        seen.add(real)
        base = {"path": path.name, "rel": None, "repo": None, "inside": False, "origin": "outside",
                "committed": False, "commit": None}
        rows.append(_one(repo, None, path, base, skipped, lists))
    from crav1_2.starter_record import read as read_record  # noqa: PLC0415

    record = read_record(repo)
    # An alpha.18 project has per-note manifests and no record: they are read as they are, never rewritten.
    manifests = read_manifests(repo) if record is None else []
    _duplicates(rows)
    if record is not None:
        gone = record_states(rows, record, current, planned, many)
    else:
        gone = _states(repo, rows, manifests)
    found = _summary(repo, rows, sorted(skipped.values(), key=lambda row: row["path"]), gone,
                     record is not None or bool(manifests), keep_abs or full, keep_abs)
    found["commit"] = next((plan["entry"]["commit"][:12] for plan in planned if plan["entry"].get("commit")), None)
    found["repos"] = [{key: value for key, value in plan.items() if keep_abs or not key.startswith("_")}
                      for plan in planned]
    # A file also named directly in paths was taken as asked; it is not untracked.
    left = sorted({shown for shown, real in untracked if real not in seen})
    found["untracked"] = left[:MAX_FINDS]
    if len(left) > MAX_FINDS:
        found["untracked_more"] = len(left) - MAX_FINDS
    found["text"] = inventory_text(found)
    return found


def _kit_record(project: Path, root: Path | None, path: Path) -> str | None:
    """The kit's own folder a path is in (the project folder, ``sot/``, ``.git/``), as the project or repo shows
    it, or None. The kit's records are never part of a scan, wherever the kit lives (2.0.0-alpha.19)."""
    inside = _rel(project, path)
    if inside is not None and inside.startswith(KIT_RECORDS):
        return inside.split("/", 1)[0] + "/"
    rel = _rel(root, path) if root is not None else None
    if rel is not None and rel.startswith(".git/"):
        return ".git/"
    return None


def _one(project: Path, root: Path | None, path: Path, base: dict, skipped: dict[str, dict],
         lists: IpLists) -> dict:
    """One file row: ``base`` (path, rel, repo, inside, origin, committed, commit) and what the file holds.
    ``origin``: ``tracked`` (git tracks it), ``walked`` (a repo with no git), ``named`` (named in paths, not
    tracked) or ``outside`` (in no repo)."""
    shown = base["path"]
    origin, inside = base["origin"], base["inside"]
    record = _kit_record(project, root, path)
    if record:
        skipped.setdefault(record, {"path": record, "skip": "kit record"})
        return {"path": shown, "_folded": True}
    if origin == "walked":
        folder, reason = _skip_dir(tuple(base["rel"].split("/")))
        if folder and reason:
            prefix = shown[: len(shown) - len(base["rel"])]
            skipped.setdefault(prefix + folder, {"path": prefix + folder, "skip": reason})
            return {"path": shown, "_folded": True}
    size = path.stat().st_size
    with path.open("rb") as handle:
        data = handle.read(MAX_READ)
    digest = hashlib.sha256()
    digest.update(data)
    if size > MAX_READ:
        with path.open("rb") as handle:
            handle.seek(MAX_READ)
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    fmt = file_format(path, data[:16])
    text, encoding = is_text(data)
    if fmt and fmt != "message":
        text = False
    row = {**base, "committed": inside and base["committed"],
           "size": size, "sha256": digest.hexdigest(), "text": text, "encoding": encoding, "skip": None,
           "_abs": str(path.resolve()), "_root": str(root) if root is not None else None}
    if fmt:
        row["format"] = fmt
    if not text:
        row["convertible"] = fmt in CONVERTIBLE
    else:
        counts = candidate_counts(data.decode("utf-8", errors="ignore"), lists)
        if counts:
            row["candidates"] = counts  # how many, never where or what
    return row


def _duplicates(rows: list[dict]) -> None:
    first: dict[str, dict] = {}
    for row in rows:
        if row.get("_folded"):
            continue
        owner = first.setdefault(row["sha256"], row)
        if owner is not row:
            row["duplicate_of"] = owner["path"]
            owner.setdefault("also_at", []).append(row["path"])


def _states(repo: Path, rows: list[dict], manifests: list[dict]) -> list[str]:
    if not manifests:
        return []
    shas = {row["sha256"] for row in manifests}
    by_source = {row["source"]: row for row in manifests}
    cited = [row for row in manifests if row["outcome"] == "cited" and row["source"].endswith("/")]
    earlier = earlier_verdicts(manifests)
    present = {row["path"] for row in rows}
    for row in rows:
        if row.get("_folded"):
            continue
        was = was_of(row["path"], earlier) if row["inside"] else None
        if was:
            row["was"] = was
        if row["sha256"] in shas:
            row["state"] = "unchanged"
            continue
        from crav1_2.starter_verdict import covers  # noqa: PLC0415

        home = next((item for item in reversed(cited) if covers(item["source"], row["path"])), None)
        if home is not None and row["inside"]:
            row["state"] = _code_state(repo, row["path"], home)
        elif row["path"] in by_source:
            row["state"] = "changed"
        else:
            row["state"] = "new"
    # A file from outside the repo has only its name in the manifest, so it is never reported gone.
    # A cited folder is read again at each commit; a cited file can be gone.
    return [source for source, item in sorted(by_source.items())
            if not (item["outcome"] == "cited" and source.endswith("/")) and not item["note"].startswith(OUTSIDE)
            and source not in present and not (repo / source).exists()]


def since(root: Path, commit: str) -> dict[str, str] | None:
    """What changed in a git repo since ``commit``, working tree included: path to A (added), M (changed) or D
    (deleted). None when the commit is not there any more (history rewritten): then every file is changed."""
    if _git(root, "cat-file", "-e", f"{commit}^{{commit}}") is None:
        return None
    out = _git(root, "diff", "--name-status", "--no-renames", "-z", commit)
    if out is None:
        return None
    parts = [part for part in out.split("\0") if part]
    return {path: code[:1] for code, path in zip(parts[::2], parts[1::2])}


def record_states(rows: list[dict], record: dict, current: list[dict], planned: list[dict], many: bool) -> list[str]:
    """Each file new, changed or unchanged since the last yes, from the starter's record (2.0.0-alpha.19), and
    the earlier verdict (``was``) from its recorded entries: the most specific wins, ``./`` holds root files only.
    A git repo compares the commit recorded in sot/repos.json with the working tree; a repo with no git compares
    content hashes; a stored file also compares its own hash. Returns what is gone."""
    from crav1_2.starter_record import verdicts_of  # noqa: PLC0415
    from crav1_2.starter_verdict import entry_for  # noqa: PLC0415

    earlier = {item["repo"]: item for item in current}
    stored = {(item.get("repo"), item["path"]): item["sha256"] for item in record["stored"]}
    hashes = {(item["repo"], item["path"]): item["sha256"] for item in record["files"]}
    gone: list[str] = []
    for plan in planned:
        name = plan["entry"]["repo"]
        prefix = f"{name}:" if many else ""
        mine = [row for row in rows if not row.get("_folded") and row.get("repo") == name]
        verdicts = verdicts_of(record, name)
        for row in mine:
            entry = entry_for(row["rel"], verdicts)
            if entry is not None:
                row["was"] = {"verdict": entry["verdict"], "reason": entry["reason"]}
        before = earlier.get(name)
        if before is None:
            continue  # the first run for this repo
        if before.get("commit") and plan["entry"].get("commit"):
            status = since(Path(plan["_root"]), before["commit"])
            for row in mine:
                if row["origin"] != "tracked":
                    row["state"] = "new"
                elif status is None:
                    row["state"] = "changed"
                else:
                    code = status.get(row["rel"])
                    row["state"] = "new" if code == "A" else "changed" if code else "unchanged"
            gone += [prefix + rel for rel, code in sorted((status or {}).items()) if code == "D"]
        else:
            for row in mine:
                old = hashes.get((name, row["rel"]))
                row["state"] = "new" if old is None else "unchanged" if old == row["sha256"] else "changed"
            present = {row["rel"] for row in mine}
            gone += [prefix + rel for repo, rel in sorted(hashes) if repo == name and rel not in present]
        for row in mine:
            old = stored.get((name, row["rel"]))
            if old is not None and old != row["sha256"]:
                row["state"] = "changed"
            elif old is not None and row.get("state") == "new":
                row["state"] = "unchanged"
    for row in rows:
        if row.get("_folded") or row.get("repo") is not None:
            continue
        old = stored.get((None, row["path"]))
        row["state"] = "new" if old is None else "unchanged" if old == row["sha256"] else "changed"
    return gone


def _code_state(repo: Path, path: str, home: dict) -> str:
    commit = home["note"].removeprefix("commit ").split(";")[0].strip()
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        return "changed"
    if _git(repo, "cat-file", "-e", f"{commit}:{path}") is None:
        return "new"
    changed = _git(repo, "diff", "--name-only", commit, "--", path)
    if changed is None:
        return "changed"
    return "changed" if changed.strip() else "unchanged"


def group_of(row: dict, depth: int = GROUP_DEPTH) -> str:
    """The inventory group of a file: its folder cut at ``depth`` below the root; root files are ``./``."""
    if not row["inside"]:
        return OUTSIDE_GROUP
    rel = row.get("rel") or row["path"]
    prefix = row["path"][: len(row["path"]) - len(rel)]  # repo: when several repos are scanned
    parts = rel.split("/")[:-1]
    return prefix + ("/".join(parts[:depth]) + "/" if parts else "./")


def inventory(rows: list[dict], rerun: bool) -> list[dict]:
    """The groups, by script only: counts, bytes, extensions, text and binary, states, earlier verdicts and
    candidate counts. No kind and no judgement."""
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(group_of(row), []).append(row)
    for key in [key for key, members in groups.items() if len(members) > GROUP_SPLIT and key.count("/") >= GROUP_DEPTH]:
        for row in groups.pop(key):
            groups.setdefault(group_of(row, GROUP_DEPTH + 1), []).append(row)
    return [_group(key, groups[key], rerun) for key in sorted(groups, key=_group_order)]


def _group_order(key: str) -> tuple:
    return (key == OUTSIDE_GROUP, key != "./", key)


def _group(key: str, members: list[dict], rerun: bool) -> dict:
    tally: dict[str, int] = {}
    for row in members:
        ext = Path(row["path"]).suffix.lower() or "(none)"
        tally[ext] = tally.get(ext, 0) + 1
    ordered = sorted(tally.items(), key=lambda pair: (-pair[1], pair[0]))
    ext = dict(ordered[:TOP_EXT])
    if len(ordered) > TOP_EXT:
        ext["other"] = sum(count for _ext, count in ordered[TOP_EXT:])
    group = {"path": key, "files": len(members), "bytes": sum(row["size"] for row in members), "ext": ext,
             "text": sum(1 for row in members if row["text"]), "binary": sum(1 for row in members if not row["text"])}
    if rerun:
        for state in ("new", "changed", "unchanged"):
            group[state] = sum(1 for row in members if row.get("state") == state)
        was: dict[str, int] = {}
        for row in members:
            if row.get("was"):
                was[row["was"]["verdict"]] = was.get(row["was"]["verdict"], 0) + 1
        if was:
            group["was"] = dict(sorted(was.items()))
    candidates: dict[str, int] = {}
    for row in members:
        for kind, count in (row.get("candidates") or {}).items():
            candidates[kind] = candidates.get(kind, 0) + count
    if candidates:
        group["candidates"] = {kind: candidates.get(kind, 0) for kind in ("secret", "personal", "address")}
    return group


def _notable(row: dict) -> bool:
    """A file row worth listing beside its group: not plain committed text, or new or changed on a rerun."""
    return (not row["text"] or row["origin"] != "tracked" or not row["committed"] or bool(row.get("duplicate_of"))
            or bool(row.get("candidates")) or row.get("state") in ("new", "changed") or row.get("format") == "message")


def _summary(repo: Path, rows: list[dict], skips: list[dict], gone: list[str], rerun: bool,
             full: bool, keep_abs: bool) -> dict:
    files = [{key: value for key, value in row.items()
              if not key.startswith("_") or (keep_abs and key in ("_abs", "_root"))}
             for row in rows if not row.get("_folded")]
    looked = [row for row in files if not row.get("duplicate_of")]
    load = ["judge.md"] if files else []
    if any(not row["text"] and (row.get("format") in DOCUMENT_FORMATS or row["origin"] != "tracked"
                                or not row["committed"]) for row in looked):
        load.append("binaries.md")
    if rerun:
        load.append("rerun.md")
    handed = [row["path"] for row in looked if row.get("format") == "message"]
    totals: dict[str, int] = {}
    for row in files:
        for kind, count in (row.get("candidates") or {}).items():
            totals[kind] = totals.get(kind, 0) + count
    listed = files if full else [row for row in files if _notable(row)]
    found = {
        "commit": head_commit(repo),
        "inventory": inventory(files, rerun),
        "files": listed[:MAX_FILES] if not full else listed,
        "skipped": skips,
        "gone": gone,
        "candidates": {kind: totals.get(kind, 0) for kind in ("secret", "personal", "address")},
        "to_add_to_sot": handed,
        "load": load,
        "rerun": rerun,
    }
    if not full and len(listed) > MAX_FILES:
        found["files_more"] = len(listed) - MAX_FILES
    if rerun:
        found["states"] = {state: sum(1 for row in files if row.get("state") == state)
                           for state in ("new", "changed", "unchanged")}
    return found


def _size(count: int) -> str:
    if count < 1000:
        return f"{count} B"
    if count < 1_000_000:
        return f"{count / 1000:.1f} KB"
    return f"{count / 1_000_000:.1f} MB"


def group_line(group: dict) -> str:
    """One short line per group: path, files, bytes, top extensions, text or binary, states, was, candidates."""
    ext = ", ".join(f"{name} {count}" for name, count in group["ext"].items())
    if not group["binary"]:
        mix = "all text"
    elif not group["text"]:
        mix = "all binary"
    else:
        mix = f"{group['text']} text, {group['binary']} binary"
    parts = [f"{group['path']}  {group['files']} file{'s' if group['files'] != 1 else ''}  {_size(group['bytes'])}",
             ext, mix]
    states = ", ".join(f"{state} {group[state]}" for state in ("new", "changed") if group.get(state))
    if states:
        parts.append(states)
    if group.get("was"):
        parts.append("was: " + ", ".join(verdict if len(group["was"]) == 1 else f"{verdict} {count}"
                                         for verdict, count in group["was"].items()))
    if group.get("candidates"):
        parts.append("candidates: " + ", ".join(f"{kind} {count}" for kind, count in group["candidates"].items()
                                                if count))
    return "  ".join(parts)


def inventory_text(found: dict) -> str:
    groups = found["inventory"]
    total = sum(group["files"] for group in groups)
    at = f" at commit {found['commit']}" if found["commit"] else ""
    lines = [f"Inventory{at}: {total} file{'s' if total != 1 else ''} in {len(groups)} group"
             f"{'s' if len(groups) != 1 else ''}. Tracked files are cited unless judged."]
    if found.get("repos"):
        from crav1_2.repos import planned_lines  # noqa: PLC0415

        lines += ["Repos the yes records in sot/repos.json (see `repos list`):"] + planned_lines(found["repos"])
    lines += [group_line(group) for group in groups[:MAX_GROUPS]]
    if len(groups) > MAX_GROUPS:
        lines.append(f"... and {len(groups) - MAX_GROUPS} more groups (cited unless judged)")
    if found.get("states"):
        states = found["states"]
        lines.append(f"Since the last run: {states['new']} new, {states['changed']} changed, "
                     f"{states['unchanged']} unchanged, {len(found['gone'])} gone.")
    untracked = len(found.get("untracked") or []) + found.get("untracked_more", 0)
    if untracked:
        lines.append(f"Untracked, never written: {untracked} file{'s' if untracked != 1 else ''} (see untracked).")
    if found["skipped"]:
        lines.append("Skipped: " + ", ".join(f"{row['path']} ({row['skip']})" for row in found["skipped"][:MAX_FINDS]))
    if found["to_add_to_sot"]:
        lines.append(f"For {COMMAND_PREFIX}add-to-sot (mail, chat, minutes): " + ", ".join(found["to_add_to_sot"]))
    lines.append("Load: " + (", ".join(found["load"]) or "nothing"))
    return "\n".join(lines) + "\n"
