#!/usr/bin/env python3
"""Scope a re-review from the SHA recorded on the PR note (kit 1.214.0).

    re_review.py sha       --note <PR note> [--reviewer <id>]
    re_review.py range     --repo <checkout> --from <sha> --to <sha> --base <branch>
    re_review.py touched   --repo <checkout> --from <sha> --to <sha> --base <branch>
    re_review.py size      --repo <checkout> --from <sha> --to <sha> --base <branch>
    re_review.py points    --note <PR note> --repo <checkout> --from <sha> --to <sha> --base <branch>
    re_review.py plan      --note <PR note> --repo <checkout> --to <sha> --base <branch> [--full] [--reviewer <id>] [--yes]
    re_review.py record    --note <PR note> --sha <sha> --coverage <text> [--marks-file <json>] [--reviewer <id>] [--yes]
    re_review.py post-plan --pr <n> --sha <sha> [--thread <id>] [--thread-status <status>] [--link <url>]
                            [--finding path:line]

JSON on stdout. A fallback to a full review is `ok: true` with `mode: full` and a
`reason`. `ok: false` is a bad invocation or a checkout that is not a git repo.

The range leaves out a merge of the target branch, or of `develop`, into the
pull request branch. The touched list is a search for the changed names, not a
guess. Half or more of the pull request's files, or a reviewed SHA that is no
longer an ancestor of `--to`, is a full review.

1.228.0: a re-review only when the earlier review is by the same reviewer. The
`- Reviewed:` line can end with `| reviewer: <id>`; `--reviewer` is compared
with it, trimmed and case-ignored (`reviewer_check`: same, other, unknown).
Another or an unknown reviewer is a full review with `earlier_review_line`.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HALF_OR_MORE = 2  # scope * 2 >= pull-request file count
SKIP_NAMES = {
    "args", "cls", "data", "dict", "false", "file", "get", "id", "init", "int",
    "item", "items", "key", "list", "main", "name", "none", "null", "open",
    "path", "read", "run", "self", "set", "setup", "string", "test", "tests",
    "true", "type", "update", "value", "write",
}
SKIP_STEMS = SKIP_NAMES | {"__init__", "conftest", "index", "utils"}
CLOSED_THREAD = {
    "fixed", "wontfix", "closed", "bydesign", "resolved", "missing", "none",
}
DEF_RES = [
    re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:export\s+)?(?:abstract\s+)?class\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:export\s+)?interface\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:export\s+)?type\s+([A-Za-z_]\w*)\s*[=<{]"),
    re.compile(r"^\s*(?:export\s+)?enum\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:pub(?:\(crate\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:pub(?:\(crate\))?\s+)?struct\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*class\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:public|private|protected|internal)\s+(?:static\s+)?(?:final\s+)?(?:class|interface|enum)\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:public|private|protected)\s+(?:static\s+)?(?:final\s+)?(?:[\w.<>,\[\]?]+\s+)+([A-Za-z_]\w*)\s*\("),
    re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_]\w*)\s*="),
]
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
POINT_RE = re.compile(
    r"^- Point: (?P<anchor>[^|]*?) \| (?P<status>[^|]*?) \| (?P<owner>[^|]*?) \| (?P<tags>[^|]*?) \| (?P<text>.*)$"
)
REVIEWED_RE = re.compile(
    r"^- Reviewed: (?P<sha>[0-9a-f]{40}) \| (?P<date>\d{4}-\d{2}-\d{2}) \| (?P<coverage>.+?)"
    r"( \| reviewer: (?P<reviewer>.+))?$"
)
REVIEW_HEADING_RE = re.compile(r"^## (?:Comment as drafted|Comment as posted|Kit record)\b.*?(\d{4}-\d{2}-\d{2})", re.M)
OTHER_REVIEWER = "the earlier review was by another reviewer"
UNKNOWN_REVIEWER = "the earlier review does not say who reviewed"
MERGE_MSG = re.compile(r"Merge (?:remote-tracking )?branch '([^']+)'", re.I)
TEST_PATH = re.compile(r"(^|/)(tests?|spec)/|(^|/)test_|\.spec\.|_test\.|_spec\.|(^|/)[A-Z][^/]*Tests?/", re.I)
CONFIG_EXT = {".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".config", ".xml", ".properties", ".env"}
CONFIG_NAME = re.compile(r"(^|/)(config|settings|appsettings)", re.I)
LEAVE_STATUS = ("follow-up", "declined", "answered", "migrated")


def _utf8() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def emit(payload: dict) -> int:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if payload.get("ok") else 2


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def is_git(repo: Path) -> bool:
    return git(repo, "rev-parse", "--is-inside-work-tree").returncode == 0


def resolve(repo: Path, rev: str) -> str | None:
    done = git(repo, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    sha = (done.stdout or "").strip()
    return sha if done.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha) else None


def is_ancestor(repo: Path, ancestor: str, descendant: str) -> bool:
    return git(repo, "merge-base", "--is-ancestor", ancestor, descendant).returncode == 0


def subject(repo: Path, sha: str) -> str:
    done = git(repo, "log", "-1", "--format=%s", sha)
    return (done.stdout or "").strip()


def parents(repo: Path, sha: str) -> list[str]:
    done = git(repo, "rev-parse", f"{sha}^@")
    if done.returncode != 0:
        return []
    return [p for p in (done.stdout or "").split() if p]


def record_bounds(lines: list[str]) -> tuple[int, int] | None:
    start = next((i for i, line in enumerate(lines) if line.strip() == "## PR record"), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    return start, end


def reviewed_entry(text: str) -> dict | None:
    """The parsed `- Reviewed:` line on the PR record (sha, date, coverage, reviewer), or None."""
    lines = text.splitlines()
    bounds = record_bounds(lines)
    if not bounds:
        return None
    start, end = bounds
    found = None
    for line in lines[start + 1:end]:
        match = REVIEWED_RE.match(line.strip())
        if match:
            found = match.groupdict()
            found["reviewer"] = (found.get("reviewer") or "").strip() or None
    return found


def reviewed_sha(text: str) -> str | None:
    """The full SHA on the PR record, or None when that line is missing or short."""
    entry = reviewed_entry(text)
    return entry["sha"] if entry else None


def earlier_review(text: str) -> bool:
    if reviewed_sha(text):
        return True
    if re.search(r"^## (Comment as drafted|Comment as posted|Kit record)\b", text, re.M):
        return True
    return bool(re.search(r"\bfrom review-pr\b", text))


def same_id(left: str | None, right: str | None) -> bool:
    def norm(value: str) -> str:
        return " ".join(value.split()).lower()

    return bool(left and right) and norm(left) == norm(right)


def reviewer_check(text: str, reviewer: str | None) -> str:
    """1.228.0: `same`, `other` or `unknown` for the reviewer of the earlier review."""
    entry = reviewed_entry(text)
    recorded = (entry or {}).get("reviewer")
    mine = (reviewer or "").strip()
    if not recorded or not mine:
        return "unknown"
    return "same" if same_id(recorded, mine) else "other"


def earlier_review_date(text: str) -> str | None:
    """The date of the recorded review, else the newest dated review heading."""
    entry = reviewed_entry(text)
    if entry:
        return entry["date"]
    dates = REVIEW_HEADING_RE.findall(text)
    return max(dates) if dates else None


def earlier_review_line(date: str | None) -> str:
    if date:
        return f"Earlier review by another reviewer on {date}"
    return "Earlier review by another reviewer."


def other_reviewer_fields(text: str, check: str) -> dict:
    """The chat line for an earlier review by another or an unknown reviewer, else nothing."""
    if check == "same":
        return {}
    date = earlier_review_date(text)
    return {"earlier_review_date": date, "earlier_review_line": earlier_review_line(date)}


def check_reason(check: str) -> str:
    return OTHER_REVIEWER if check == "other" else UNKNOWN_REVIEWER


def cmd_sha(args) -> dict:
    path = Path(args.note)
    if not path.is_file():
        return {"ok": False, "error": "no-note", "line": f"No PR note at {path}."}
    text = path.read_text(encoding="utf-8")
    sha = reviewed_sha(text)
    earlier = earlier_review(text)
    check = reviewer_check(text, getattr(args, "reviewer", None))
    if earlier and check != "same":
        reason = check_reason(check)
        extra = other_reviewer_fields(text, check)
        return {"ok": True, "earlier_review": True, "reviewed_sha": sha, "reviewer_check": check,
                "mode": "full", "reason": reason, **extra, "line": extra["earlier_review_line"]}
    if sha:
        return {"ok": True, "earlier_review": True, "reviewed_sha": sha, "reviewer_check": check,
                "mode": "re-review", "reason": None,
                "line": f"The PR note records the last reviewed commit ({sha[:7]})."}
    reason = "the PR note has an earlier review and no reviewed sha" if earlier else None
    return {"ok": True, "earlier_review": earlier, "reviewed_sha": None, "reviewer_check": check,
            "mode": "full" if earlier else "first", "reason": reason,
            "line": "No reviewed sha on the PR note." if earlier else "No earlier review on the PR note."}


def target_refs(repo: Path, base: str) -> list[str]:
    """The pull request's target, and develop when that branch exists."""
    names = [base, f"origin/{base}", "develop", "origin/develop"]
    found = []
    for name in names:
        if resolve(repo, name) and name not in found:
            found.append(name)
    return found


def merged_target(repo: Path, sha: str, parent: str, refs: list[str]) -> bool:
    """True when `parent` is the target or develop being merged in."""
    message = subject(repo, sha)
    match = MERGE_MSG.search(message)
    if match:
        branch = match.group(1).removeprefix("origin/")
        bases = set()
        for ref in refs:
            bases.add(ref.removeprefix("origin/"))
        if branch in bases:
            return True
    for ref in refs:
        tip = resolve(repo, ref)
        if tip and (parent == tip or is_ancestor(repo, parent, tip) or is_ancestor(repo, tip, parent)):
            return True
    return False


def name_only(repo: Path, left: str, right: str) -> list[str]:
    done = git(repo, "diff", "--name-only", left, right)
    if done.returncode != 0:
        return []
    return [line.strip() for line in (done.stdout or "").splitlines() if line.strip()]


def commit_files(repo: Path, sha: str) -> list[str]:
    pars = parents(repo, sha)
    if len(pars) >= 2:
        done = git(repo, "diff-tree", "--no-commit-id", "--name-only", "--cc", "-r", sha)
    else:
        done = git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", sha)
    if done.returncode != 0:
        return []
    return [line.strip() for line in (done.stdout or "").splitlines() if line.strip()]


def own_range(repo: Path, old: str, new: str, base: str) -> dict:
    """Commits on the first parent since `old`, without a merge of the target or develop."""
    if not is_git(repo):
        return {"ok": False, "error": "not-git", "line": f"{repo} is not a git checkout."}
    old_sha, new_sha = resolve(repo, old), resolve(repo, new)
    if not old_sha:
        return {"ok": False, "error": "bad-from", "line": f"{old} is not a commit in this checkout."}
    if not new_sha:
        return {"ok": False, "error": "bad-to", "line": f"{new} is not a commit in this checkout."}
    if not is_ancestor(repo, old_sha, new_sha):
        return {"ok": True, "reachable": False, "from": old_sha, "to": new_sha,
                "reason": f"reviewed sha {old_sha} is not an ancestor of {new_sha}",
                "own_commits": [], "excluded_merges": [], "files": [], "excluded_files": [],
                "line": f"Reviewed sha {old_sha} is not an ancestor of {new_sha}."}
    refs = target_refs(repo, base)
    listed = git(repo, "rev-list", "--first-parent", "--reverse", f"{old_sha}..{new_sha}")
    if listed.returncode != 0:
        return {"ok": False, "error": "rev-list", "line": (listed.stderr or "").strip()}
    own: list[dict] = []
    excluded: list[dict] = []
    own_files: list[str] = []
    for sha in [s for s in (listed.stdout or "").split() if s]:
        pars = parents(repo, sha)
        incoming = len(pars) >= 2 and any(merged_target(repo, sha, parent, refs) for parent in pars[1:])
        if incoming:
            brought = name_only(repo, pars[0], sha)
            kept = commit_files(repo, sha)
            brought = [path for path in brought if path not in kept]
            excluded.append({"sha": sha, "subject": subject(repo, sha), "files": brought})
            for path in kept:
                if path not in own_files:
                    own_files.append(path)
            if kept:
                own.append({"sha": sha, "subject": subject(repo, sha), "files": kept, "conflict_resolutions": True})
            continue
        files = commit_files(repo, sha) if len(pars) < 2 else name_only(repo, pars[0], sha)
        own.append({"sha": sha, "subject": subject(repo, sha), "files": files})
        for path in files:
            if path not in own_files:
                own_files.append(path)
    changed = name_only(repo, old_sha, new_sha)
    excluded_files = [path for path in changed if path not in own_files]
    return {
        "ok": True, "reachable": True, "from": old_sha, "to": new_sha, "base": base,
        "own_commits": own, "excluded_merges": excluded, "files": own_files,
        "excluded_files": excluded_files,
        "line": f"{len(own)} own commits, {len(excluded)} target merges left out, {len(own_files)} files.",
    }


def def_name(line: str) -> str | None:
    text = line[1:] if line[:1] in "+- " else line
    for pattern in DEF_RES:
        match = pattern.match(text)
        if match:
            return match.group(1)
    return None


def keep_symbol(name: str) -> bool:
    return bool(name) and len(name) >= 4 and name.lower() not in SKIP_NAMES and not name.startswith("_")


def added_lines(diff: str) -> set[int]:
    found: set[int] = set()
    new_ln = None
    for line in diff.splitlines():
        match = HUNK_RE.match(line)
        if match:
            new_ln = int(match.group(3))
            continue
        if new_ln is None or line.startswith("\\"):
            continue
        if line.startswith("+"):
            found.add(new_ln)
            new_ln += 1
        elif line.startswith("-"):
            continue
        elif line.startswith(" "):
            new_ln += 1
    return found


def enclosing(source: str, changed: set[int]) -> set[str]:
    defs: list[tuple[int, str]] = []
    for number, line in enumerate(source.splitlines(), 1):
        name = def_name(line)
        if name and keep_symbol(name):
            defs.append((number, name))
    found: set[str] = set()
    for line_no in changed:
        above = [name for number, name in defs if number <= line_no]
        if above:
            found.add(above[-1])
    return found


def file_stem(path: str) -> str | None:
    stem = Path(path).stem
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{2,}", stem) and stem.lower() not in SKIP_STEMS and not stem.lower().startswith("test"):
        return stem
    return None


def show_file(repo: Path, sha: str, path: str) -> str | None:
    done = git(repo, "show", f"{sha}:{path}")
    if done.returncode != 0:
        return None
    return done.stdout


def commit_patch(repo: Path, sha: str) -> str:
    pars = parents(repo, sha)
    if len(pars) >= 2:
        done = git(repo, "show", "--format=", "--cc", sha)
    else:
        done = git(repo, "show", "--format=", "--unified=5", sha)
    return done.stdout if done.returncode == 0 else ""


def split_patches(patch: str) -> dict[str, str]:
    parts = re.split(r"(?m)^diff --git ", patch)
    out: dict[str, str] = {}
    for part in parts:
        if not part.strip():
            continue
        match = re.match(r"a/(.+) b/(.+)$", part.splitlines()[0])
        if not match:
            continue
        out[match.group(2).strip()] = "diff --git " + part
    return out


def symbols_touched(repo: Path, span: dict) -> list[str]:
    names: list[str] = []

    def add(name: str | None) -> None:
        if name and keep_symbol(name) and name not in names:
            names.append(name)

    for commit in span.get("own_commits") or []:
        patches = split_patches(commit_patch(repo, commit["sha"]))
        for path in commit.get("files") or []:
            add(file_stem(path))
            diff = patches.get(path, "")
            for line in diff.splitlines():
                if line[:1] in "+-":
                    add(def_name(line))
            source = show_file(repo, commit["sha"], path)
            if source is not None:
                for name in sorted(enclosing(source, added_lines(diff))):
                    add(name)
            if len(names) >= 30:
                return names
    return names


def classify_path(path: str) -> str:
    if TEST_PATH.search(path):
        return "test"
    suffix = Path(path).suffix.lower()
    if suffix in CONFIG_EXT or CONFIG_NAME.search(path):
        return "config"
    return "caller"


def search_symbol(repo: Path, sha: str, symbol: str) -> list[str]:
    done = git(repo, "grep", "-I", "-n", "-w", "-F", "-e", symbol, sha, "--")
    if done.returncode not in (0, 1):
        return []
    paths = []
    prefix = sha + ":"
    for line in (done.stdout or "").splitlines():
        if line.startswith(prefix):
            line = line[len(prefix):]
        path = line.split(":", 1)[0]
        if path and path not in paths:
            paths.append(path)
    return paths


def touched_old(repo: Path, span: dict) -> list[dict]:
    """Old files that use a name the new commits changed. The new files themselves are not listed."""
    own = set(span.get("files") or [])
    found: dict[str, dict] = {}
    for symbol in symbols_touched(repo, span):
        for path in search_symbol(repo, span["to"], symbol):
            if path in own:
                continue
            row = found.setdefault(path, {"path": path, "why": classify_path(path), "symbols": []})
            if symbol not in row["symbols"]:
                row["symbols"].append(symbol)
    rows = list(found.values())
    rows.sort(key=lambda row: (row["why"], row["path"]))
    return rows


def pr_files(repo: Path, base: str, head: str) -> list[str] | None:
    tip = None
    for name in (base, f"origin/{base}"):
        if resolve(repo, name):
            tip = name
            break
    if not tip or not resolve(repo, head):
        return None
    done = git(repo, "diff", "--name-only", f"{tip}...{head}")
    if done.returncode != 0:
        return None
    return [line.strip() for line in (done.stdout or "").splitlines() if line.strip()]


def too_big(scope: int, pr_count: int) -> bool:
    """True when the re-review would read about half the pull request or more."""
    if pr_count <= 0:
        return False
    return scope * HALF_OR_MORE >= pr_count


def coverage_re(old: str, new: str, old_files: int) -> str:
    return f"re-reviewed from {old} to {new}, plus {old_files} touched old files"


def full_coverage(reason: str | None) -> str:
    if not reason:
        return "full review"
    if reason.startswith("full review"):
        return reason
    return f"full review because {reason}"


def parse_point(line: str) -> dict | None:
    match = POINT_RE.match(line.rstrip("\n"))
    if not match:
        return None
    fields = match.groupdict()
    tags = fields["tags"].strip()
    fields["tags"] = [] if tags == "-" else [part.strip() for part in tags.split(";") if part.strip()]
    return fields


def point_line(fields: dict) -> str:
    tags = "; ".join(fields["tags"]) if fields["tags"] else "-"
    return f"- Point: {fields['anchor']} | {fields['status']} | {fields['owner']} | {tags} | {fields['text']}"


def split_anchor(anchor: str) -> tuple[str | None, tuple[int, int] | None]:
    text = anchor.strip()
    if not text or text == "general" or text.startswith("branch "):
        return None, None
    match = re.match(r"^(?P<path>/?.+?):(?P<a>\d+)(?:-(?P<b>\d+))?$", text)
    if match:
        return match.group("path").lstrip("/"), (int(match.group("a")), int(match.group("b") or match.group("a")))
    return text.lstrip("/"), None


def file_diffs(repo: Path, span: dict) -> dict[str, list[tuple[str, str]]]:
    """path -> [(commit sha, patch)] for own commits, oldest first."""
    out: dict[str, list[tuple[str, str]]] = {}
    for commit in span.get("own_commits") or []:
        patches = split_patches(commit_patch(repo, commit["sha"]))
        for path in commit.get("files") or []:
            out.setdefault(path, []).append((commit["sha"], patches.get(path, "")))
    return out


def removed_old_lines(diff: str) -> set[int]:
    """Old-file line numbers a commit deleted or replaced. Context lines do not count."""
    found: set[int] = set()
    old_ln = None
    for line in diff.splitlines():
        match = HUNK_RE.match(line)
        if match:
            old_ln = int(match.group(1))
            continue
        if old_ln is None or line.startswith("\\"):
            continue
        if line.startswith("-"):
            found.add(old_ln)
            old_ln += 1
        elif line.startswith("+"):
            continue
        elif line.startswith(" "):
            old_ln += 1
    return found


def anchor_mark(repo: Path, span: dict, path: str, lines: tuple[int, int] | None, diffs: dict) -> dict:
    """pr-status rule: done only when an own commit touched the anchor. No commit, no done."""
    commits = diffs.get(path) or []
    if not commits:
        return {"mark": "open", "sha": None, "note": "untouched"}
    if lines is None:
        sha = commits[-1][0]
        return {"mark": f"done {sha[:7]}", "sha": sha, "note": "file changed"}
    start, end = lines
    for sha, _patch in commits:
        if show_file(repo, sha, path) is None and show_file(repo, f"{sha}^", path) is not None:
            return {"mark": f"done {sha[:7]}", "sha": sha, "note": "removed"}
    current = (start, end)
    hit = None
    for sha, patch in commits:
        if not patch:
            continue
        gone = removed_old_lines(patch)
        # Map this commit's old lines back is unnecessary: each patch is against its parent,
        # and a first-parent commit's parent matches `current` only after we shift. The first
        # commit's parent is the reviewed tree, so `current` starts there.
        if any(current[0] <= line <= current[1] for line in gone):
            hit = sha
        # Shift the anchor by hunks that sit entirely above it, so a later commit still lines up.
        for line in patch.splitlines():
            match = HUNK_RE.match(line)
            if not match:
                continue
            old_at = int(match.group(1))
            old_n = int(match.group(2) if match.group(2) is not None else 1)
            new_n = int(match.group(4) if match.group(4) is not None else 1)
            old_end = old_at + old_n - 1 if old_n else old_at
            if old_n and old_end < current[0]:
                current = (current[0] + (new_n - old_n), current[1] + (new_n - old_n))
    if hit:
        return {"mark": f"done {hit[:7]}", "sha": hit, "note": "lines changed"}
    return {"mark": "open", "sha": commits[-1][0], "note": f"changed in {commits[-1][0][:7]}, check it"}


def mark_points(note: str, repo: Path, span: dict) -> list[dict]:
    if not span.get("reachable"):
        return []
    lines = note.splitlines()
    bounds = record_bounds(lines)
    if not bounds:
        return []
    diffs = file_diffs(repo, span)
    out = []
    for line in lines[bounds[0] + 1:bounds[1]]:
        fields = parse_point(line)
        if not fields:
            continue
        status = fields["status"].strip()
        path, anchor_lines = split_anchor(fields["anchor"])
        if status.startswith("done") or status in LEAVE_STATUS or status.startswith("waiting on") and path is None:
            out.append({"anchor": fields["anchor"], "status": status, "mark": status, "note": "unchanged",
                        "line": line, "new_line": line})
            continue
        if path is None:
            out.append({"anchor": fields["anchor"], "status": status, "mark": status, "note": "unchanged",
                        "line": line, "new_line": line})
            continue
        marked = anchor_mark(repo, span, path, anchor_lines, diffs)
        new_status = marked["mark"] if marked["mark"].startswith("done ") else status
        updated = dict(fields)
        updated["status"] = new_status
        new_line = point_line(updated) if new_status != status else line
        out.append({"anchor": fields["anchor"], "status": status, "mark": new_status if new_status.startswith("done ") else "open",
                    "note": marked["note"], "sha": marked.get("sha"), "line": line, "new_line": new_line})
    return out


def lands(path: Path) -> dict:
    shown = path.as_posix()
    return {
        "path": shown,
        "who_sees": "you and the next /crav1-review-pr",
        "line": f"Wrote {shown} (PR note on disk; you and the next /crav1-review-pr see it; reviewers on the pull request do not).",
    }


def reviewed_line(sha: str, when: str, coverage: str, reviewer: str | None) -> str:
    line = f"- Reviewed: {sha} | {when} | {coverage}"
    return f"{line} | reviewer: {reviewer}" if reviewer else line


def kept_reviewer(text: str, reviewer: str | None) -> str | None:
    """1.228.0: the given reviewer, else the one already on the line, else none."""
    given = " ".join((reviewer or "").replace("|", "/").split())
    if given:
        return given
    return (reviewed_entry(text) or {}).get("reviewer")


def upsert_reviewed(text: str, sha: str, coverage: str, when: str, reviewer: str | None = None) -> str:
    line = reviewed_line(sha, when, coverage, kept_reviewer(text, reviewer))
    lines = text.splitlines()
    bounds = record_bounds(lines)
    if bounds is None:
        block = ["## PR record", line]
        trailer = text if text.endswith("\n") or text == "" else text + "\n"
        if text.strip():
            return trailer.rstrip("\n") + "\n\n" + "\n".join(block) + "\n"
        return "\n".join(block) + "\n"
    start, end = bounds
    for index in range(start + 1, end):
        if lines[index].startswith("- Reviewed:"):
            lines[index] = line
            return "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    insert_at = end
    for index in range(start + 1, end):
        if lines[index].startswith("- State:"):
            insert_at = index
            break
    lines.insert(insert_at, line)
    body = "\n".join(lines)
    return body + ("\n" if text.endswith("\n") or body else "\n")


def apply_marks(text: str, marks: list[dict]) -> str:
    for mark in marks:
        old, new = mark.get("line"), mark.get("new_line")
        if old and new and old != new and old in text:
            text = text.replace(old, new, 1)
    return text


def cmd_record(args) -> dict:
    path = Path(args.note)
    if not path.is_file():
        return {"ok": False, "error": "no-note", "line": f"No PR note at {path}."}
    sha = resolve(Path(args.repo), args.sha) if getattr(args, "repo", None) else None
    if getattr(args, "repo", None):
        if not sha:
            return {"ok": False, "error": "bad-sha", "line": f"{args.sha} is not a commit in this checkout."}
    else:
        sha = args.sha
        if not re.fullmatch(r"[0-9a-f]{40}", sha or ""):
            return {"ok": False, "error": "bad-sha", "line": "The reviewed line stores a full 40-character sha."}
    marks = []
    if getattr(args, "marks_file", None):
        marks = json.loads(Path(args.marks_file).read_text(encoding="utf-8"))
    when = args.date or datetime.date.today().isoformat()
    text = path.read_text(encoding="utf-8")
    reviewer = kept_reviewer(text, getattr(args, "reviewer", None))
    updated = apply_marks(text, marks)
    updated = upsert_reviewed(updated, sha, args.coverage, when, reviewer)
    where = lands(path)
    if args.yes:
        path.write_text(updated, encoding="utf-8")
    return {"ok": True, "written": bool(args.yes), "reviewed": reviewed_line(sha, when, args.coverage, reviewer),
            "coverage": args.coverage, "lands": where, "line": where["line"] if args.yes else
            f"Preview only. Add --yes to write the PR note at {path.as_posix()}."}


def size_result(repo: Path, span: dict, base: str) -> dict:
    if not span.get("ok"):
        return span
    if not span.get("reachable"):
        reason = span.get("reason")
        return {"ok": True, "mode": "full", "reason": reason, "coverage": full_coverage(reason),
                "scope": 0, "pr_files": [], "line": span.get("line")}
    old_rows = touched_old(repo, span)
    scope_paths = list(dict.fromkeys([*(span.get("files") or []), *[row["path"] for row in old_rows]]))
    files = pr_files(repo, base, span["to"])
    if files is None:
        reason = f"base {base} is not in this checkout, so the pull request size cannot be measured"
        return {"ok": True, "mode": "full", "reason": reason, "coverage": full_coverage(reason),
                "touched_old": old_rows, "files": span.get("files") or [], "line": reason}
    if too_big(len(scope_paths), len(files)):
        reason = f"the touched area is {len(scope_paths)} of {len(files)} pull request files"
        return {"ok": True, "mode": "full", "reason": reason, "coverage": full_coverage(reason),
                "scope": len(scope_paths), "pr_file_count": len(files), "touched_old": old_rows,
                "files": span.get("files") or [], "line": reason + "."}
    coverage = coverage_re(span["from"], span["to"], len(old_rows))
    return {"ok": True, "mode": "re-review", "reason": None, "coverage": coverage,
            "scope": len(scope_paths), "pr_file_count": len(files), "touched_old": old_rows,
            "files": span.get("files") or [], "excluded_files": span.get("excluded_files") or [],
            "line": coverage}


def cmd_plan(args) -> dict:
    path = Path(args.note)
    if not path.is_file():
        return {"ok": False, "error": "no-note", "line": f"No PR note at {path}."}
    repo = Path(args.repo)
    head = resolve(repo, args.to)
    if not head:
        return {"ok": False, "error": "bad-to", "line": f"{args.to} is not a commit in this checkout."}
    text = path.read_text(encoding="utf-8")
    looked = reviewed_sha(text)
    earlier = earlier_review(text)
    when = args.date or datetime.date.today().isoformat()
    # 1.228.0: a re-review only when the earlier review is by the same reviewer.
    check = reviewer_check(text, getattr(args, "reviewer", None))
    other = other_reviewer_fields(text, check) if earlier else {}
    if args.full:
        reason = "the word full was given"
        return _finish_plan(args, path, head, "full", reason, full_coverage(reason), [], [], when, earlier,
                            check=check, other=other)
    if not earlier:
        return _finish_plan(args, path, head, "first", None, "full review", [], [], when, False, check=check)
    if check != "same":
        reason = check_reason(check)
        return _finish_plan(args, path, head, "full", reason, full_coverage(reason), [], [], when, True,
                            check=check, other=other)
    if not looked:
        reason = "the PR note has an earlier review and no reviewed sha"
        return _finish_plan(args, path, head, "full", reason, full_coverage(reason), [], [], when, True, check=check)
    if not resolve(repo, looked):
        reason = f"reviewed sha {looked} is not in this repo"
        return _finish_plan(args, path, head, "full", reason, full_coverage(reason), [], [], when, True, check=check)
    span = own_range(repo, looked, head, args.base)
    if not span.get("ok"):
        return span
    if not span.get("reachable"):
        reason = span["reason"]
        return _finish_plan(args, path, head, "full", reason, full_coverage(reason), [], [], when, True, check=check)
    sized = size_result(repo, span, args.base)
    points = mark_points(text, repo, span) if sized.get("mode") == "re-review" else []
    return _finish_plan(
        args, path, head, sized["mode"], sized.get("reason"), sized["coverage"],
        sized.get("touched_old") or [], points, when, True, span, sized.get("pr_file_count"), check=check,
    )


def _finish_plan(args, path, head, mode, reason, coverage, touched, points, when, earlier, span=None, pr_count=None,
                 check="unknown", other=None) -> dict:
    text = path.read_text(encoding="utf-8")
    updated = apply_marks(text, points)
    updated = upsert_reviewed(updated, head, coverage, when, getattr(args, "reviewer", None))
    where = lands(path)
    if args.yes:
        path.write_text(updated, encoding="utf-8")
    out = {
        "ok": True, "mode": mode, "reason": reason, "coverage": coverage, "earlier_review": earlier,
        "reviewed_sha": head, "from": (span or {}).get("from"), "to": head,
        "files": (span or {}).get("files") or [],
        "excluded_files": (span or {}).get("excluded_files") or [],
        "excluded_merges": (span or {}).get("excluded_merges") or [],
        "touched_old": touched, "touched_old_count": len(touched),
        "points": points, "pr_file_count": pr_count, "written": bool(args.yes),
        "lands": where,
        "whole_pr_pass": mode == "re-review",
        "reviewer_check": check,
        **(other or {}),
        "line": where["line"] if args.yes else coverage,
    }
    return out


def quiet_outcome(pr: str, new_findings: int, questions: int, nits: int, still_open: int,
                  author_reply: str | None = None, host: str = "ado") -> dict | None:
    """1.221.0: a re-review that finds nothing new posts no comment; it only sets the vote.

    None when there is a new finding or a question: then a comment is posted
    as before. Nits alone approve with suggestions. A still-open earlier
    finding keeps the vote as it is, since the old review already says it.
    """
    if new_findings or questions:
        return None
    if still_open:
        vote = None
        line = (f"Nothing new on pull request {pr}: no comment is posted, and the vote stays as it is "
                f"because {still_open} earlier finding{'s are' if still_open != 1 else ' is'} still open.")
    else:
        vote = "approve-with-suggestions" if nits else "approve"
        shown = "Approve with suggestions" if nits else "Approve"
        if host == "github":
            shown = "Approve"
        line = f"Nothing new on pull request {pr}: no comment is posted. Sets the vote {shown} (the team sees the vote)."
    out = {"comment": None, "vote": vote, "line": line}
    if vote:
        if host == "github":
            out["command"] = f"scripts/gh_threads.py approve --repo <owner>/<repo> --pr {pr} --vote {vote} --yes"
        else:
            out["command"] = f"scripts/ado_threads.py vote --pr {pr} --vote {vote} --yes"
        out["card"] = {
            "question": f"Nothing new on pull request {pr}. Set your vote without a comment?",
            "options": [
                {"word": "vote", "label": ("Approve with suggestions, no comment (Recommended)" if nits and host != "github"
                                           else "Approve, no comment (Recommended)"),
                 "result": f"sets your vote on pull request {pr} (the team sees it); nothing is posted"},
                {"word": "leave-it", "label": "Leave the vote as it is",
                 "result": "nothing changes on the pull request"},
            ],
        }
    if author_reply:
        thread, _, comment = str(author_reply).partition(":")
        out["like"] = {
            "optional": True,
            "command": (f"scripts/gh_threads.py like --repo <owner>/<repo> --comment {comment or thread} --yes" if host == "github"
                        else f"scripts/ado_threads.py like --pr {pr} --thread {thread} --comment {comment or 1} --yes"),
            "line": "Optionally like the author's reply; skip it when the host does not allow it.",
        }
    return out


def post_plan(pr: str, sha: str, thread: str | None, status: str | None, link: str | None, findings: list[str],
              new_findings: int | None = None, questions: int = 0, nits: int = 0, still_open: int = 0,
              author_reply: str | None = None, host: str = "ado") -> dict:
    """Where a re-review comment goes. Nothing is posted.

    1.221.0: given the counts (`--new-findings`), no new finding and no
    question is `quiet`: no comment, only the vote (see quiet_outcome).
    """
    quiet = None
    if new_findings is not None:
        quiet = quiet_outcome(str(pr), int(new_findings), int(questions or 0), int(nits or 0), int(still_open or 0),
                              author_reply, host)
    if quiet is not None:
        return {"ok": True, "quiet": True, "opens_with": None, "never_edit_old_comment": True,
                "reply": None, "inline": [], **quiet}
    result = _post_plan(pr, sha, thread, status, link, findings)
    result["quiet"] = False
    return result


def _post_plan(pr: str, sha: str, thread: str | None, status: str | None, link: str | None, findings: list[str]) -> dict:
    """Where a re-review comment goes. Nothing is posted."""
    state = (status or "").strip()
    closed = not thread or state.lower() in CLOSED_THREAD
    opens = f"Re-review at {sha}"
    if closed:
        why = "the old review thread is closed, resolved, or missing"
        old = link or (f"thread {thread} on PR {pr}" if thread else None)
        reply = {
            "where": "top-level comment", "pr": str(pr), "opens_with": opens,
            "links_old": old, "reason": why,
            "who_sees": f"reviewers on PR {pr}",
            "lands": f"Post a new comment on PR {pr} (reviewers on the pull request see it), linking the old review. The old comment is not edited.",
        }
    else:
        reply = {
            "where": "reply", "pr": str(pr), "thread": str(thread), "opens_with": opens,
            "who_sees": f"reviewers on PR {pr}, thread {thread}",
            "lands": f"Post a reply on PR {pr} thread {thread} (reviewers on the pull request see it). The old review comment is not edited.",
        }
    inline = []
    for finding in findings:
        if ":" not in finding:
            continue
        path, line = finding.rsplit(":", 1)
        inline.append({
            "where": "inline thread", "pr": str(pr), "path": path, "line": line,
            "who_sees": f"reviewers on PR {pr}, thread on {path}:{line}",
            "lands": f"Post a thread on PR {pr} at {path}:{line} (reviewers on the pull request see it).",
        })
    return {"ok": True, "opens_with": opens, "never_edit_old_comment": True, "reply": reply,
            "inline": inline, "line": reply["lands"]}


def _add_repo(parser: argparse.ArgumentParser, required: bool = True) -> None:
    parser.add_argument("--repo", required=required)
    parser.add_argument("--from", dest="from_sha")
    parser.add_argument("--to")
    parser.add_argument("--base")


def main(argv: list[str] | None = None) -> int:
    _utf8()
    parser = argparse.ArgumentParser(description="Scope a re-review from the recorded SHA")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sha = sub.add_parser("sha")
    sha.add_argument("--note", required=True)
    sha.add_argument("--reviewer", help="the current reviewer's host id, compared with the recorded one (1.228.0)")
    rng = sub.add_parser("range")
    _add_repo(rng)
    touched = sub.add_parser("touched")
    _add_repo(touched)
    size = sub.add_parser("size")
    _add_repo(size)
    points = sub.add_parser("points")
    points.add_argument("--note", required=True)
    _add_repo(points)
    plan = sub.add_parser("plan")
    plan.add_argument("--note", required=True)
    plan.add_argument("--repo", required=True)
    plan.add_argument("--to", required=True)
    plan.add_argument("--base", required=True)
    plan.add_argument("--full", action="store_true")
    plan.add_argument("--reviewer", help="the current reviewer's host id; written on the Reviewed line (1.228.0)")
    plan.add_argument("--yes", action="store_true")
    plan.add_argument("--date")
    record = sub.add_parser("record")
    record.add_argument("--note", required=True)
    record.add_argument("--sha", required=True)
    record.add_argument("--coverage", required=True)
    record.add_argument("--repo")
    record.add_argument("--marks-file")
    record.add_argument("--reviewer", help="the current reviewer's host id; kept from the line when left out (1.228.0)")
    record.add_argument("--yes", action="store_true")
    record.add_argument("--date")
    post = sub.add_parser("post-plan")
    post.add_argument("--pr", required=True)
    post.add_argument("--sha", required=True)
    post.add_argument("--thread")
    post.add_argument("--thread-status")
    post.add_argument("--link")
    post.add_argument("--finding", action="append", default=[])
    post.add_argument("--new-findings", type=int, help="new findings this re-review found; 0 with no question is a quiet re-review (1.221.0)")
    post.add_argument("--questions", type=int, default=0, help="questions for the author (1.221.0)")
    post.add_argument("--nits", type=int, default=0, help="only nits left: approve with suggestions (1.221.0)")
    post.add_argument("--still-open", type=int, default=0, help="earlier findings still open (1.221.0)")
    post.add_argument("--author-reply", help="<thread>:<comment> of the author's reply, to like it (1.221.0)")
    post.add_argument("--host", choices=("ado", "github"), default="ado")
    args = parser.parse_args(argv)

    if args.cmd == "sha":
        return emit(cmd_sha(args))
    if args.cmd == "record":
        return emit(cmd_record(args))
    if args.cmd == "post-plan":
        return emit(post_plan(args.pr, args.sha, args.thread, args.thread_status, args.link, args.finding,
                              args.new_findings, args.questions, args.nits, args.still_open, args.author_reply, args.host))
    if args.cmd == "plan":
        return emit(cmd_plan(args))

    repo = Path(args.repo)
    span = own_range(repo, args.from_sha, args.to, args.base)
    if args.cmd == "range":
        return emit(span)
    if not span.get("ok") or not span.get("reachable"):
        return emit(span if span.get("ok") else span)
    if args.cmd == "touched":
        rows = touched_old(repo, span)
        return emit({"ok": True, "from": span["from"], "to": span["to"], "symbols": symbols_touched(repo, span),
                     "touched_old": rows, "count": len(rows),
                     "line": f"{len(rows)} touched old files."})
    if args.cmd == "size":
        return emit(size_result(repo, span, args.base))
    if args.cmd == "points":
        note = Path(args.note).read_text(encoding="utf-8")
        rows = mark_points(note, repo, span)
        return emit({"ok": True, "points": rows, "line": f"{sum(1 for row in rows if str(row['mark']).startswith('done '))} points done."})
    return emit({"ok": False, "error": "cmd", "line": "Unknown command."})


if __name__ == "__main__":
    sys.exit(main())
