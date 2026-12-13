#!/usr/bin/env python3
"""Shared waiting judgement and run-ending checks (kit 1.200.0).

Ending and readiness scripts call this instead of each inventing a wait.
`guard` checks an ending against the Run next rules before it is printed.
Standard library only. Writes nothing.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys

sys.dont_write_bytecode = True

from pathlib import Path


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (AttributeError, OSError, ValueError):
                pass


_utf8_stdout()

QUESTION = re.compile(r'open question "(.*)"', re.S)
PR_NUM = re.compile(r"\bPR\s+#?(\d+)\b", re.I)
NAMED = frozenset({"", "not named yet", "nobody named yet", "none", "nobody"})


class EndingError(Exception):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


def commit_phrase(what: str, sha: str | None = None) -> str:
    """A commit in text (1.218.0): what it did, short hash in parentheses at the end.

    `what` is the subject line, a sentence, or a pull request link. A leading
    hash in `what` is moved to the end. Never a full hash here.
    """
    text = " ".join(str(what or "").split()).rstrip(".")
    lead = re.match(r"^([0-9a-f]{7,40})\b[\s:,-]*(.*)$", text)
    if lead and not sha:
        sha, text = lead.group(1), lead.group(2)
    short = (sha or "")[:7]
    if not text:
        return f"A commit ({short})." if short else ""
    text = text[:1].upper() + text[1:]
    return f"{text} ({short})." if short else f"{text}."


def uncommitted_line(count, push: bool = False) -> str:
    """The one Uncommitted line: the command sits in a code span (1.199.0, 1.200.0)."""
    n = int(count)
    noun = "file" if n == 1 else "files"
    if push:
        return f"Uncommitted: {n} {noun}; commit and push with `/crav1-finalize-commit commit-push`."
    return f"Uncommitted: {n} {noun}; commit with `/crav1-finalize-commit` when ready."


def question_text(reason: str) -> str:
    found = QUESTION.search(reason or "")
    if not found:
        return ""
    text = " ".join(found.group(1).split())
    return text if len(text) <= 120 else text[:117].rstrip() + "…"


def who_plain(who: str | None) -> str:
    text = " ".join(str(who or "").split())
    if text.lower() in NAMED:
        return ""
    return text


def question_held_phrase(hits: list[dict]) -> str:
    """Name each question and who it waits on, after the count (1.200.0)."""
    if not hits:
        return ""
    bits = []
    for hit in hits:
        task = hit.get("task") or "A task"
        question = question_text(str(hit.get("reason") or "")) or "the open question"
        who = who_plain(hit.get("who"))
        if who:
            bits.append(f'{task} waits on "{question}" from {who}')
        else:
            bits.append(f'{task} waits on "{question}" and nobody is named to answer it')
    return " ".join(bit + "." for bit in bits)


def held_with_pr(phrase: str, pr) -> str:
    """A held line that waits on a pull request names the number (1.200.0)."""
    text = " ".join(str(phrase or "").split())
    if not pr or f"PR {pr}" in text or f"PR #{pr}" in text:
        return text
    if "pull request" in text.lower():
        return re.sub(r"\bpull request\b", f"PR {pr}", text, count=1, flags=re.I)
    return f"{text} (PR {pr})" if text else f"waits on PR {pr}"


def judge_wait(row: dict) -> str:
    """waiting, blocked, order, or clear. One judgement for every ending script.

    A question hold, a merge wait, a release gate, an approval, or someone
    else's in-progress claim is waiting. A cycle or an (after:) that names
    no task is blocked. Waiting on an earlier real task is the order.
    """
    if not isinstance(row, dict):
        return "clear"
    reason = str(row.get("reason") or "")
    warning = str(row.get("warning") or "")
    text = f"{reason} {warning}".lower()
    bucket = str(row.get("bucket") or "")
    if bucket == "needs-verify" or "needs verify" in text or "verify failed" in text:
        return "blocked"
    if "cycle" in text or "names no task" in text or row.get("loop") or row.get("deadlock"):
        return "blocked"
    if row.get("merge_wait") or row.get("own_pr_open") or row.get("release_gate") or row.get("approval"):
        return "waiting"
    if "open question" in text or "approval needed" in text or "in progress by" in text:
        return "waiting"
    if "held, waits on" in text or re.search(r"waits for (?:its pull request|pr \d+)", text):
        return "waiting"
    if re.search(r"waits on\s+t\d+", text) or bucket == "waits-in-order":
        return "order"
    if bucket in ("ready", "done", ""):
        return "clear"
    if bucket == "blocked":
        return "blocked"
    if bucket == "waiting":
        return "waiting"
    return "clear"


def later_work(text: str) -> bool:
    """A conflict or question that names a future discussion or an unanswered person (1.200.0)."""
    low = str(text or "").lower()
    if re.search(r"\b20\d\d-\d\d-\d\d\b", low) and re.search(r"\b(discuss|meeting|session|later|on the)\b", low):
        return True
    if re.search(r"\b(unanswered|not yet answered|waiting for|waits on)\b", low):
        return True
    return False


_LABEL = re.compile(r"^[A-Z].{2,160}:\s*$")
_CMD = re.compile(r"^`[^`\n]+`$")
_NEXT = re.compile(r"^Next:\s")
# 1.222.0: the kit decides. An ending never offers a menu of workarounds, and
# only the merge steps write a pull request as merged.
WAYS_AROUND = re.compile(r"(?i)\bways?\s+around\b")
MERGED_WRITE = re.compile(
    r"(?i)(?:\b(?:record|mark|write|set)\w*\b[^\n`]{0,60}\b(?:pull request|PR)\b[^\n`]{0,30}\bas merged\b"
    r"|\bmatch-line\b[^\n`]*--merged)")


def workaround_hits(text: str) -> list[str]:
    """Problems for an ending that offers ways around a hold or writes a pull request as merged (1.222.0)."""
    out = []
    for i, line in enumerate(str(text or "").splitlines()):
        if WAYS_AROUND.search(line):
            out.append(f"line {i + 1} offers ways around; say which check is believed and give one command")
        if MERGED_WRITE.search(line):
            out.append(f"line {i + 1} writes a pull request as merged outside the merge steps")
    return out


def check_ending(text: str) -> list[str]:
    """Problems in an ending. Empty means it may be printed (1.200.0).

    Run next labels sit on their own line above one command in a code span.
    A line does not start with `Next:`. A Waiting line carries no command.
    An Uncommitted line that names the commit command puts it in a code span.
    """
    problems = []
    lines = str(text or "").splitlines()
    heads = [i for i, line in enumerate(lines) if line.strip().startswith("Run next:")]
    if len(heads) > 1:
        # 1.222.0: one ordered Run next, never a second block after a divider.
        problems.append(f"line {heads[1] + 1} starts a second Run next block; list every step once, in run order")
    problems.extend(workaround_hits(text))
    for i, line in enumerate(lines):
        stripped = line.strip()
        if _NEXT.match(stripped):
            problems.append(f"line {i + 1} starts with Next:")
        if stripped.startswith("Waiting:") and ("`/" in stripped or "`$" in stripped):
            problems.append(f"line {i + 1} is a Waiting line that carries a command")
        if stripped.startswith("Uncommitted:") and "finalize-commit" in stripped and "`/" not in stripped and "`$" not in stripped:
            problems.append(f"line {i + 1} names the commit command outside a code span")
        if _LABEL.match(stripped) and i + 1 < len(lines):
            nxt = lines[i + 1].strip()
            if nxt.startswith(("/", "$", "git ", "gh ")):
                problems.append(f"line {i + 2} is a command outside a code span")
            elif nxt.startswith("`") and not _CMD.match(nxt):
                problems.append(f"line {i + 2} puts more than the command in the code span")
    if "Run next:" in text:
        for i, line in enumerate(lines):
            if line.strip() != "Run next:":
                continue
            rest = [ln.strip() for ln in lines[i + 1:] if ln.strip()]
            if not rest:
                problems.append("Run next has no label and no command")
                break
            if rest[0] == "nothing needed now.":
                break
            # A reason may sit between Run next and the first label.
            labels = [ln for ln in rest if _LABEL.match(ln)]
            if not labels:
                problems.append("Run next has no label above a command")
    return problems


def written_line(entries) -> str:
    """`Written: <place>; <place>.` from `<kind>:<target>` entries (1.220.0).

    The wording is `crav1-finalize-commit` `scripts/destinations.py`, the one
    helper for where a write lands and who sees it.
    """
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "crav1-finalize-commit" / "scripts" / "destinations.py"
    spec = importlib.util.spec_from_file_location("destinations_ending", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.written([mod.parse_entry(item) for item in entries or []])


def push_reminder(entries) -> str:
    """`Not pushed: ...` when a commit this run made exists only on this machine (1.222.0), else ""."""
    items = [str(item) for item in entries or []]
    pushed = {item.split(":", 1)[1] for item in items if item.startswith("push:")}
    local = [item.split(":", 1)[1] for item in items if item.startswith("commit:") and item.split(":", 1)[1] not in pushed]
    if not local:
        return ""
    return f"Not pushed: the commit on {local[0]} exists only on this machine until you run `git push`."


# 1.222.0: git sees commits, pushes and files; only these come from flags.
GIT_KINDS = ("commit", "push", "file")
SPECS_START = re.compile(r"(?m)^\s*Specs start:\s*([0-9a-f]{7,40})\s*$")


def specs_start(text: str | None) -> str | None:
    """The specs repo commit a walk or run started from (`Specs start:`), the last one named."""
    found = SPECS_START.findall(text or "")
    return found[-1] if found else None


def git_written(root, since: str | None = None, extra=None) -> list[str]:
    """`<kind>:<target>` entries for the Written: line, from git (1.222.0).

    `push:<branch>` when commits made since `since` (the walk's start commit)
    are on the upstream; `commit:<branch>` when HEAD is ahead of its upstream
    (or has no upstream and has commits since `since`); `file:<path>` for each
    uncommitted file in the spec folder. `extra` keeps only what git cannot
    see, such as `comment:71` or `work-item:52`. Empty when nothing was written.
    """
    keep = [str(item) for item in extra or [] if str(item).split(":", 1)[0] not in GIT_KINDS]
    legacy = [str(item) for item in extra or [] if str(item).split(":", 1)[0] in GIT_KINDS]
    top = _git(Path(root), "rev-parse", "--show-toplevel")
    if not top or not _git(Path(top), "rev-parse", "--verify", "-q", "HEAD"):
        return [str(item) for item in extra or []]
    branch = _git(Path(top), "rev-parse", "--abbrev-ref", "HEAD") or "HEAD"
    upstream = _git(Path(top), "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    ahead = None
    if upstream:
        count = _git(Path(top), "rev-list", "--count", "@{u}..HEAD")
        ahead = int(count) if count and count.isdigit() else None
    made = 0
    known = bool(since) and _git(Path(top), "cat-file", "-e", f"{since}^{{commit}}") is not None
    if known:
        count = _git(Path(top), "rev-list", "--count", f"{since}..HEAD")
        made = int(count) if count and count.isdigit() else 0
    # Without a start commit (an older record), a passed commit entry still
    # says a commit was made; git says whether it is pushed.
    said_commit = any(item.split(":", 1)[0] in ("commit", "push") for item in legacy)
    entries: list[str] = []
    if ahead:
        entries.append(f"commit:{branch}")
    elif not upstream and (made or (not known and said_commit)):
        entries.append(f"commit:{branch}")
    if upstream and ((made and made > (ahead or 0)) or (not known and said_commit and not ahead)):
        entries.append(f"push:{branch}")
    if not known:
        return entries + [item for item in legacy if item.startswith("file:")] + keep
    try:
        folder = Path(root).resolve().relative_to(Path(top).resolve()).as_posix()
    except ValueError:
        folder = "."
    status = _git(Path(top), "status", "--porcelain", "-uall", "--", folder) or ""
    for row in status.splitlines():
        match = re.match(r"^\s*[MADRCUT?!]{1,2}\s+(.+)$", row)
        name = match.group(1).strip().strip('"') if match else ""
        if " -> " in name:
            name = name.split(" -> ", 1)[1]
        if name:
            entries.append(f"file:{name}")
    return entries + keep


def _status_files(top: Path) -> list[str]:
    out = []
    for row in (_git(top, "status", "--porcelain", "-uall") or "").splitlines():
        match = re.match(r"^\s*[MADRCUT?!]{1,2}\s+(.+)$", row)
        name = match.group(1).strip().strip('"') if match else ""
        if " -> " in name:
            name = name.split(" -> ", 1)[1]
        if name and name not in out:
            out.append(name)
    return out


def _base_ref(top: Path, base: str) -> str | None:
    """`origin/<base>`, else `<base>`, whichever exists."""
    for candidate in (f"origin/{base}", base):
        if _git(top, "rev-parse", "--verify", "-q", candidate):
            return candidate
    return None


def repo_facts(repo, *, since: str | None = None, base: str | None = None,
               commits=None, ref: str | None = None) -> dict | None:
    """What git says about one repo now, after the run's last write (1.224.0).

    The run's commits are `since..<ref>` (the walk's start commit), else
    `<base>..<ref>` (the work branch against its base), plus any `commits`
    still on `<ref>`; first parent only, so merged-in work is not counted.
    A file whose newest such commit is on the upstream is pushed, else it
    is local. `uncommitted` is every file `git status` lists. None when the
    path is not a git repo. Read-only.
    """
    top = _git(Path(repo), "rev-parse", "--show-toplevel")
    if not top:
        return None
    top = Path(top)
    name = top.name
    if not _git(top, "rev-parse", "--verify", "-q", "HEAD"):
        return {"repo": name, "path": str(top), "branch": None, "pushed": [], "local": [],
                "uncommitted": _status_files(top)}
    if ref and _git(top, "rev-parse", "--verify", "-q", f"refs/heads/{ref}") is None:
        ref = None
    ref = ref or _git(top, "rev-parse", "--abbrev-ref", "HEAD") or "HEAD"
    upstream = _git(top, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{ref}@{{u}}") or None
    made: list[str] = []

    def add(range_: str) -> None:
        for sha in (_git(top, "rev-list", "--first-parent", "--no-merges", "--reverse", range_) or "").split():
            if sha not in made:
                made.append(sha)

    if since and _git(top, "cat-file", "-e", f"{since}^{{commit}}") is not None:
        add(f"{since}..{ref}")
    elif base and _base_ref(top, base):
        add(f"{_base_ref(top, base)}..{ref}")
    elif upstream:
        # No start commit and no base: only what is not on the upstream yet.
        add(f"{upstream}..{ref}")
    for sha in commits or []:
        full = _git(top, "rev-parse", "--verify", "-q", f"{sha}^{{commit}}")
        if full and full not in made and _git(top, "merge-base", "--is-ancestor", full, ref) is not None:
            made.append(full)
    local = set((_git(top, "rev-list", f"{upstream}..{ref}") or "").split()) if upstream else set(made)
    newest: dict[str, bool] = {}
    for sha in made:
        for path in (_git(top, "show", "--name-only", "--format=", sha) or "").splitlines():
            if path.strip():
                newest.pop(path.strip(), None)
                newest[path.strip()] = sha in local
    return {"repo": name, "path": str(top), "branch": ref, "upstream": upstream,
            "pushed": [p for p, is_local in newest.items() if not is_local],
            "local": [p for p, is_local in newest.items() if is_local],
            "uncommitted": _status_files(top)}


def _destinations():
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "crav1-finalize-commit" / "scripts" / "destinations.py"
    spec = importlib.util.spec_from_file_location("destinations_ending", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def written_by_repo(facts: list[dict], extra=None) -> str:
    """`Written:` grouped per repo, each group led by the repo's name (1.224.0)."""
    mod = _destinations()
    return mod.written_by_repo([f for f in facts or [] if f],
                               [mod.parse_entry(item) for item in extra or []])


def uncommitted_by_repo(facts: list[dict]) -> str:
    """`Uncommitted:` grouped per repo (1.224.0), or "" when every repo is clean."""
    return _destinations().uncommitted_by_repo([f for f in facts or [] if f])


def push_reminder_by_repo(facts: list[dict]) -> str:
    """One `Not pushed:` line when a repo has commits only on this machine (1.224.0), else ""."""
    facts = [f for f in facts or [] if f]
    local = [f for f in facts if f.get("local")]
    if not local:
        return ""
    if len(local) == 1:
        where = f" in {local[0]['repo']}" if len(facts) > 1 else ""
        return f"Not pushed: the commit on {local[0]['branch']}{where} exists only on this machine until you run `git push`."
    names = " and ".join(f["repo"] for f in local)
    return f"Not pushed: the commits in {names} exist only on this machine until you run `git push` in each."


def compose(reason: str, entries: list[tuple[str, str]] | None = None, *,
            waiting: list[str] | None = None, uncommitted: int | None = None, push: bool = False,
            written: list[str] | None = None) -> str:
    """Run next first, then Waiting, then Uncommitted, then Written. Raises EndingError when the text breaks the rules (1.200.0).

    `written` (1.220.0) is a list of `<kind>:<target>` entries; an empty list
    prints `Written: nothing; shown here only.`, None prints no line.
    """
    entries = entries or []
    lines: list[str] = []
    if not entries and reason.strip() in ("", "nothing needed now."):
        lines.append("Run next: nothing needed now.")
    else:
        lines += ["Run next:", reason.strip(), ""]
        for label, command in entries:
            shown = label if str(label).rstrip().endswith(":") else f"{label}:"
            lines += [shown, f"`{command}`", ""]
    if waiting:
        if lines and lines[-1] != "":
            lines.append("")
        for item in waiting:
            text = str(item).strip()
            lines.append(text if text.startswith("Waiting:") else f"Waiting: {text}")
    if uncommitted:
        lines += ["", uncommitted_line(int(uncommitted), push=push)]
    if written is not None:
        lines += ["", written_line(written)]
    while lines and lines[-1] == "":
        lines.pop()
    return guard("\n".join(lines) + "\n")


def _git(root: Path, *args: str) -> str | None:
    try:
        proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                              encoding="utf-8", timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def design_branch_card(root) -> dict | None:
    """A stay card when a design branch is checked out or owns this change (1.200.0).

    The recommended option stays on that branch. The card never offers a switch
    to the default branch.
    """
    root = Path(root)
    cur = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if not cur or cur == "HEAD":
        return None
    listed = _git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/design") or ""
    design_branches = [line for line in listed.splitlines() if line.startswith("design/")]
    # Other skills never read docs/architecture/designs; this only sees which branch owns uncommitted files.
    designs = "docs/architecture/" + "designs"
    status = _git(root, "status", "--porcelain", "-uall", "--", designs) or ""
    owned: list[str] = []
    for line in status.splitlines():
        path = line[3:].strip().strip('"')
        parts = path.split("/")
        if len(parts) >= 4 and parts[0] == "docs" and parts[2] == "designs" and parts[3] not in owned:
            owned.append(parts[3])
    branch = cur if cur.startswith("design/") else ""
    if not branch and owned:
        candidate = f"design/{owned[0]}"
        if candidate in design_branches or not design_branches:
            branch = candidate
    if not branch:
        return None
    on_it = cur == branch
    question = f"Stay on {branch}?" if on_it else f"This change belongs on {branch}. Stay with that branch?"
    stay_action = "keep writing on this design branch" if on_it else f"git switch {branch} and write there"
    return {
        "branch": branch,
        "on_branch": on_it,
        "stay": True,
        "switch_to_default": False,
        "card": {
            "question": question,
            "recommended": "stay",
            "words": ["stay", "stop"],
            "options": [
                {"word": "stay", "label": "Stay (Recommended)", "action": stay_action},
                {"word": "stop", "label": "Stop", "action": "write nothing"},
            ],
        },
    }


def commit_yes(yes: bool, words: str, skill_text: str) -> bool:
    """`stop and commit` is a yes only when the skill text says so (1.200.0)."""
    if yes and str(words or "").strip().lower() != "stop and commit":
        return True
    phrase = str(words or "").strip().lower() == "stop and commit"
    explicit = "Stop and commit is a yes" in str(skill_text or "")
    if phrase and explicit:
        return True
    if phrase:
        return False
    return bool(yes)


def guard(text: str) -> str:
    """Return the ending, or raise EndingError. Call this before printing."""
    problems = check_ending(text)
    if problems:
        raise EndingError(problems)
    return text


def load():
    """Import this module from a sibling skill (walk_progress, walk_ending)."""
    return None
