"""`starter scan <paths...>`: a read-only inventory for the starter (2.0.0-alpha.14).

Per file: kind (extension, then magic bytes), size, SHA-256, text or binary,
encoding, duplicates (same bytes listed once, every place named), a skip with
its reason, the secret kinds found, and personal-data candidates by kind and
line. A value is never printed. With a manifest from an earlier run
(``sot/originals/*/MANIFEST.tsv``) each file is new, changed or unchanged,
and a source that is no longer there is gone. Inside a git work tree the
listing is git's (tracked files; ignored ones collapsed to one skip row per
folder; untracked ones listed apart, never an original, 2.0.0-alpha.17);
elsewhere a walk. A binary that git tracks in the commit read, unchanged, is
a source binary (an icon, image, font or other asset the product uses):
cited in place like code. A tracked PDF or Office file is a
document binary by default, marked unclear: the yes can flip it to source.
Any other binary is a document binary. Standard library only.
"""

from __future__ import annotations

import hashlib
import ipaddress
import os
import re
import subprocess
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.redact import secret_finds, secret_kinds

MAX_READ = 5_000_000
LARGE_TEXT = 1_000_000
MAX_FINDS = 50
# The manifest note of a source from outside the repo starts with this; its path is never recorded.
OUTSIDE = "outside the repo"

CODE = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".cs", ".go", ".rb", ".php", ".rs", ".c",
        ".h", ".cpp", ".hpp", ".kt", ".swift", ".scala", ".sh", ".ps1", ".bat", ".sql", ".tf", ".bicep", ".vue",
        ".css", ".scss", ".html", ".htm", ".gradle", ".r", ".m", ".pl", ".lua", ".dart"}
CONFIG = {".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties", ".xml", ".config",
          ".ovpn", ".plist", ".editorconfig"}
TEXT = {".md", ".markdown", ".txt", ".rst", ".adoc", ".csv", ".tsv", ".org", ".tex"}
DIAGRAM = {".mmd", ".mermaid", ".puml", ".plantuml", ".pu", ".svg", ".dot", ".gv", ".drawio"}
MESSAGE = {".eml", ".vtt", ".srt", ".mbox"}
OFFICE = {".docx": "word", ".xlsx": "spreadsheet", ".pptx": "slides", ".pdf": "pdf", ".doc": "word-legacy",
          ".xls": "spreadsheet-legacy", ".ppt": "slides-legacy", ".odt": "word-legacy", ".msg": "mail-binary"}
IMAGE = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".ico"}
CONVERTIBLE = {"word", "spreadsheet", "slides", "pdf"}
# A tracked binary of these kinds is listed as a document by default (the owner's call, 2026-12-11); the yes can
# flip it to source. Any other tracked binary is a source binary.
DOCUMENT_KINDS = CONVERTIBLE | {"word-legacy", "spreadsheet-legacy", "slides-legacy", "office-legacy", "mail-binary"}

SKIP_DIRS = {
    "node_modules": "dependencies", "bower_components": "dependencies", ".venv": "dependencies",
    "venv": "dependencies", "site-packages": "dependencies", "Pods": "dependencies",
    "__pycache__": "generated output", "dist": "generated output", "build": "generated output",
    "out": "generated output", "target": "generated output", "bin": "generated output", "obj": "generated output",
    ".next": "generated output", "coverage": "generated output", ".pytest_cache": "generated output",
    ".tox": "generated output", ".gradle": "generated output",
    "vendor": "minified or vendored", "third_party": "minified or vendored", "third-party": "minified or vendored",
    "external": "minified or vendored",
    "fixtures": "test fixture", "__fixtures__": "test fixture", "testdata": "test fixture",
    "test-data": "test fixture", "__snapshots__": "test fixture",
}
# Skipped folders that are still read for secrets and personal data: fixtures can hold both.
READ_SKIPPED = {"test fixture"}
LOCK_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Pipfile.lock", "poetry.lock", "Cargo.lock",
              "composer.lock", "Gemfile.lock", "go.sum", "packages.lock.json", "uv.lock", "bun.lockb"}
_MINIFIED = re.compile(r"\.min\.(?:js|css)$|\.map$|\.bundle\.js$")
_GENERATED = re.compile(r"\.generated\.|_pb2\.py$|\.pb\.go$|\.designer\.cs$")

# Personal-data candidates. Scripts find what has a shape; the skill places it and finds what has none.
_EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<![\w+])(?:\+\d{1,3}[ .-]?\(?\d{1,4}\)?(?:[ .-]?\d{2,4}){2,4}"
                    r"|\(?0\d{1,4}\)?[ -]\d{2,4}(?:[ -]\d{2,4}){1,3})(?![\w-])")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")
_CARD = re.compile(r"(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])")
# An address with its prefix length, if any, is one token: a redaction never leaves "/24" behind (2.0.0-alpha.17).
_IPV4 = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:/\d{1,2})?(?![\d.])")
_HEX = r"[0-9a-fA-F]{1,4}"
_IPV6 = re.compile(rf"(?<![\w:.])(?:{_HEX}(?::{_HEX}){{7}}|(?:{_HEX}(?::{_HEX}){{0,6}})?::(?:{_HEX}(?::{_HEX}){{0,6}})?)"
                   r"(?:/\d{1,3})?(?![\w:.])")
# Not personal data (2.0.0-alpha.17): documentation blocks (RFC 5737, RFC 3849), shared address space (RFC 6598)
# and unique-local IPv6. Private ranges (RFC 1918) stay flagged.
_NOT_PERSONAL_NETS = tuple(ipaddress.ip_network(net) for net in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "100.64.0.0/10", "2001:db8::/32", "fc00::/7"))
_EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net")
_RESERVED_TLDS = ("example", "test", "invalid", "localhost")
# A git diff header line: hashes, not a card or a number.
_GIT_INDEX = re.compile(r"(?m)^index [0-9a-f]{7,40}\.\.[0-9a-f]{7,40}(?: \d{6})?$")
_ID_NUMBER = re.compile(r"(?<![\w-])(?:(?:19|20)?\d{6}[-+]\d{4}|\d{3}-\d{2}-\d{4}|[A-CEGHJ-PR-TW-Z]{2}\d{6}[A-D])(?![\w-])")
_BIRTH = re.compile(r"(?i)\b(?:born|birth\s?date|date of birth|dob|birthday)\b[^\n]{0,20}?"
                    r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})")
_DATE_LIKE = re.compile(r"^\d{4}[-./]\d{2}[-./]\d{2}$")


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


def _plain_address(value: str) -> bool:
    """An address or range that points at no one: loopback, link-local, unspecified, multicast, reserved, a
    documentation block, shared address space, unique-local IPv6, or a network base (no host bits set)."""
    address, _slash, prefix = value.partition("/")
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return True  # not an address after all
    if (ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast or ip.is_reserved
            or any(ip.version == net.version and ip in net for net in _NOT_PERSONAL_NETS)):
        return True
    if prefix:
        try:
            network = ipaddress.ip_network(value, strict=True)
        except ValueError:
            return False
        return network.prefixlen < ip.max_prefixlen  # a range's base, not one host
    return False


def _ipv6_shaped(value: str) -> bool:
    """Two groups or more and four hex digits or more: `fd7a:115c:a1e0::1` is an address, `A::B` is code."""
    groups = [part for part in value.partition("/")[0].split(":") if part]
    return len(groups) >= 2 and sum(len(part) for part in groups) >= 4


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
    for pattern in (_IPV4, _IPV6):
        for match in pattern.finditer(text):
            value = match.group(0)
            if pattern is _IPV6 and not _ipv6_shaped(value):
                continue
            if not _plain_address(value):
                spans.append(("ip-address", match.start(), match.end()))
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


def kind_of(name: str, head: bytes) -> str:
    """The kind by extension, corrected by the first bytes when they say otherwise."""
    lower = name.lower()
    ext = os.path.splitext(lower)[1]
    magic = _magic(head)
    if magic and magic != OFFICE.get(ext) and not (magic == "zip" and ext in OFFICE):
        return magic if magic != "zip" else "archive"
    if ext in OFFICE:
        return OFFICE[ext]
    if lower in (".env",) or lower.startswith(".env.") or ext in CONFIG:
        return "config"
    if ext in CODE or lower in ("dockerfile", "makefile", "jenkinsfile"):
        return "code"
    if ext in DIAGRAM:
        return "diagram"
    if ext in MESSAGE:
        return "message"
    if ext in TEXT:
        return "text"
    if ext in IMAGE:
        return "image"
    return "other"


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


def _skip_dir(parts: tuple[str, ...]) -> tuple[str | None, str | None]:
    """The first skipped folder on a path and its reason."""
    for index, part in enumerate(parts[:-1]):
        reason = SKIP_DIRS.get(part)
        if reason:
            return "/".join(parts[: index + 1]) + "/", reason
    return None, None


def _file_skip(name: str) -> str | None:
    if name in LOCK_FILES or name.endswith(".lock"):
        return "lock file"
    if _MINIFIED.search(name):
        return "minified or vendored"
    if _GENERATED.search(name):
        return "generated output"
    return None


def _listing(repo: Path, target: Path) -> tuple[list[Path], list[dict], list[Path]]:
    """Files to look at, the git-ignored rows (one per ignored folder or file), and the untracked files.

    A file named directly is taken as asked. In a git work tree a folder walk lists what git tracks; a file git
    neither tracks nor ignores is untracked (2.0.0-alpha.17): listed apart, never an original. Outside git, a walk.
    """
    inside_git = _git(target if target.is_dir() else target.parent, "rev-parse", "--show-toplevel")
    if target.is_file():
        return [target], [], []
    if inside_git:
        top = Path(inside_git.strip())
        listed = _git(top, "ls-files", "-c", "-z", "--", str(target.resolve()))
        others = _git(top, "ls-files", "-o", "--exclude-standard", "-z", "--", str(target.resolve()))
        ignored = _git(top, "ls-files", "-oi", "--exclude-standard", "--directory", "-z", "--", str(target.resolve()))
        if listed is not None and others is not None:
            files = [top / rel for rel in listed.split("\0") if rel and (top / rel).is_file()]
            untracked = [top / rel for rel in others.split("\0") if rel and (top / rel).is_file()]
            skips = [{"path": _show(repo, top / rel), "skip": "git-ignored"} for rel in (ignored or "").split("\0") if rel]
            return files, skips, untracked
    files = []
    for folder, dirs, names in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        files.extend(Path(folder) / name for name in sorted(names))
    return files, [], []


def _show(repo: Path, path: Path) -> str:
    """A repo-relative path for a file inside the project; the file name only for one outside it."""
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix() + ("/" if path.is_dir() else "")
    except ValueError:
        return path.name


def _inside(repo: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(repo.resolve())
        return True
    except ValueError:
        return False


def read_manifests(repo: Path) -> list[dict]:
    """Every row of every earlier manifest, oldest folder first."""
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
            cells = line.split("\t")
            if len(cells) >= 3:
                rows.append({"folder": folder.name, "source": cells[0], "sha256": cells[1], "outcome": cells[2],
                             "note": cells[3] if len(cells) > 3 else ""})
    return rows


def scan(repo: Path, targets: list[str], *, keep_abs: bool = False) -> dict:
    """The inventory. ``keep_abs`` (starter apply only, never printed) keeps where an outside file is."""
    if not targets:
        raise EngineError("Refused: starter scan needs at least one path.")
    repo = repo.resolve()
    rows: list[dict] = []
    skipped: dict[str, dict] = {}
    seen: set[Path] = set()
    untracked: list[tuple[str, Path]] = []
    committed = committed_files(repo)
    for raw in targets:
        target = (repo / raw) if not Path(raw).is_absolute() else Path(raw)
        if not target.exists():
            raise EngineError(f"Refused: {raw} does not exist.")
        files, ignored, others = _listing(repo, target)
        for row in ignored:
            skipped.setdefault(row["path"], row)
        for path in others:
            shown = _show(repo, path)
            folder = _skip_dir(tuple(shown.split("/")))[1]
            if shown.startswith(("sot/", ".crav1-2/", ".git/")) or (folder and folder not in READ_SKIPPED):
                files.append(path)  # a kit record or a skipped folder: one skip row, as before
            elif not path.is_symlink():
                untracked.append((shown, path.resolve()))
        for path in files:
            real = path.resolve()
            if real in seen or path.is_symlink():
                continue
            seen.add(real)
            rows.append(_one(repo, path, skipped, committed))
    manifests = read_manifests(repo)
    _duplicates(rows)
    gone = _states(repo, rows, manifests)
    found = _summary(repo, rows, sorted(skipped.values(), key=lambda row: row["path"]), gone, bool(manifests),
                     keep_abs)
    # A file also named directly in paths was taken as asked; it is not untracked.
    left = sorted({shown for shown, real in untracked if real not in seen})
    found["untracked"] = left[:MAX_FINDS]
    if len(left) > MAX_FINDS:
        found["untracked_more"] = len(left) - MAX_FINDS
    return found


def _one(repo: Path, path: Path, skipped: dict[str, dict], committed: set[Path]) -> dict:
    shown = _show(repo, path)
    inside = _inside(repo, path)
    rel_parts = tuple(shown.split("/")) if inside else (path.name,)
    folder, reason = _skip_dir(rel_parts)
    if shown.startswith(("sot/", ".crav1-2/", ".git/")):
        folder, reason = shown.split("/", 1)[0] + "/", "kit record"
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
    kind = kind_of(path.name, data[:16])
    if kind == "archive":
        kind = _office_zip(path) or "archive"
    text, encoding = is_text(data)
    if kind in ("image", "pdf", "office-legacy", "archive", "word", "spreadsheet", "slides") or not text:
        text = False
    row = {"path": shown, "inside": inside, "kind": kind, "size": size, "sha256": digest.hexdigest(),
           "text": text, "encoding": encoding, "skip": None, "_abs": str(path.resolve())}
    if folder and reason:
        row["skip"] = reason
        if reason not in READ_SKIPPED:
            skipped.setdefault(folder, {"path": folder, "skip": reason})
            return {**row, "_folded": True}
    row["skip"] = row["skip"] or _file_skip(path.name)
    if text and kind in ("code", "config") and row["skip"] is None and _minified(data):
        row["skip"] = "minified or vendored"
    if row["skip"] == "lock file":
        return row
    row["convertible"] = kind in CONVERTIBLE
    row["large"] = bool(text and size > LARGE_TEXT)
    if not text:
        # Tracked in the commit read and unchanged: part of the source, read in place. Else a document binary.
        # A tracked PDF or Office file is a document by default, flippable to source: unclear.
        tracked = inside and path.resolve() in committed
        row["source_binary"] = tracked and kind not in DOCUMENT_KINDS
        if tracked and kind in DOCUMENT_KINDS:
            row["unclear"] = True
    if text:
        body = data.decode("utf-8", errors="ignore")
        row["secrets"] = secret_kinds(body)
        places = secret_finds(body) if row["secrets"] else []
        row["secret_finds"] = places[:MAX_FINDS]  # kind and line, never the value (2.0.0-alpha.17)
        if len(places) > MAX_FINDS:
            row["secret_finds_more"] = len(places) - MAX_FINDS
        finds = people_finds(body)
        row["people"] = finds[:MAX_FINDS]
        if len(finds) > MAX_FINDS:
            row["people_more"] = len(finds) - MAX_FINDS
    return row


def _minified(data: bytes) -> bool:
    lines = data[:200_000].split(b"\n")
    return any(len(line) > 2000 for line in lines[:50])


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
    present = {row["path"] for row in rows}
    for row in rows:
        if row.get("_folded"):
            continue
        if row["sha256"] in shas:
            row["state"] = "unchanged"
            continue
        home = next((item for item in cited if row["path"].startswith(item["source"])), None)
        if home is not None:
            row["state"] = _code_state(repo, row["path"], home)
        elif row["path"] in by_source:
            row["state"] = "changed"
        else:
            row["state"] = "new"
    # A file from outside the repo has only its name in the manifest, so it is never reported gone.
    # A cited code folder is read again at each commit; a cited file, such as a source binary, can be gone.
    return [source for source, item in sorted(by_source.items())
            if not (item["outcome"] == "cited" and source.endswith("/")) and not item["note"].startswith(OUTSIDE)
            and source not in present and not (repo / source).exists()]


def _code_state(repo: Path, path: str, home: dict) -> str:
    commit = home["note"].removeprefix("commit ").strip()
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        return "changed"
    if _git(repo, "cat-file", "-e", f"{commit}:{path}") is None:
        return "new"
    changed = _git(repo, "diff", "--name-only", commit, "--", path)
    if changed is None:
        return "changed"
    return "changed" if changed.strip() else "unchanged"


def _summary(repo: Path, rows: list[dict], skips: list[dict], gone: list[str], rerun: bool,
             keep_abs: bool = False) -> dict:
    files = [{key: value for key, value in row.items() if not key.startswith("_") or (keep_abs and key == "_abs")}
             for row in rows if not row.get("_folded")]
    looked = [row for row in files if row["skip"] is None and not row.get("duplicate_of")]
    kinds: dict[str, int] = {}
    for row in looked:
        kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
    load = []
    if any(row["kind"] in ("code", "config") or row.get("source_binary") or (row["kind"] == "other" and row["text"])
           for row in looked):
        load.append("code.md")
    if any(row["kind"] in ("text", "diagram") for row in looked):
        load.append("documents.md")
    if any(not row["text"] and not row.get("source_binary") for row in looked):  # a tracked PDF or Office too
        load.append("binaries.md")
    if any(row.get("people") for row in files):
        load.append("people-data.md")
    if rerun:
        load.append("rerun.md")
    handed = [row["path"] for row in looked if row["kind"] == "message"]
    return {
        "commit": head_commit(repo),
        "files": files,
        "skipped": skips + [{"path": row["path"], "skip": row["skip"]} for row in files if row["skip"]],
        "gone": gone,
        "kinds": dict(sorted(kinds.items())),
        "secrets": sorted({kind for row in files for kind in row.get("secrets") or []}),
        "people": sum(len(row.get("people") or []) + row.get("people_more", 0) for row in files),
        "to_add_to_sot": handed,
        "load": load,
        "rerun": rerun,
    }
