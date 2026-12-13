#!/usr/bin/env python3
"""Progress file for /crav1-update-specs-from-changes-and-prs (kit 1.124.0).

The script is the state machine for one sweep. It does not fetch, does not
read a host, and does not edit a spec, a note, or repos.md. The skill does
that work and records the result here. The only file it writes is
docs/system/sweep-progress.md, and only with --yes.

Commands (JSON on stdout):

  scope --root <specs-repo> --specs-url <url> [--repo <name>]
  start --root <specs-repo> --flow manual-flow|auto-flow --specs-url <url>
      [--repo <name>] [--budget <minutes>] [--include-specs-comments yes|no]
      [--when <timestamp>] [--replace] --yes
  note-fetch --root <specs-repo> --repo <name>
      --result ok|local|failed|missing|signed-out
      [--open <n,n>|-] [--detail <text>] [--when <timestamp>] --yes
      (--open - , an empty --open, or no --open records no open pull requests)
  add-item --root <specs-repo> --kind branch|pr --repo <name> --ref <ref>
      [--draft] [--closed-since] [--head-branch <branch>] --yes
  drop --root <specs-repo> --id <id> --yes
  begin-item --root <specs-repo> --id <id> [--now <timestamp>] --yes
  complete --root <specs-repo> --id <id>
      --outcome notes|synced-at|notes+synced-at|proposal|spec
      [--slug <slug[,slug]>] [--conflict] [--question] [--proposal <text>]
      [--now <timestamp>] --yes
  skip --root <specs-repo> --id <id> --reason <text> [--waiting]
      [--now <timestamp>] --yes
  pause --root <specs-repo> --yes
  finish --root <specs-repo> --yes
  resume --root <specs-repo> [--now <timestamp>]
  ending --root <specs-repo> [--files <n>] [--slug <slug[,slug]>] [--leave-stamps]
      [--now <timestamp>]
      (1.215.0: counts uncommitted docs/ files with git, runs the walk check
      on each slice the sweep wrote, and returns the whole ending as text)
  synced-at --spec <spec.md> --repo <name> --branch <branch> --sha <sha>
      --date <YYYY-MM-DD> [--yes]
  write-card --spec <spec.md> --line "<where>=<line>" [--line ...]
      (1.215.0: prints the planned spec lines, then the write card)
  budget --root <specs-repo> [--now <timestamp>]
  read-line --head <sha> --push <n> --comment-time <token> --date <YYYY-MM-DD>

A write without --yes prints needs-yes (`needs_yes: true`) and exits 0 (1.218.0; it
exited 2 before). A budget stop exits 3.
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()

sys.dont_write_bytecode = True  # before any sibling import; no __pycache__ in the project (1.121.1)

PROGRESS_NAME = "sweep-progress.md"
DEFAULT_BUDGET_MINUTES = 20
HARD_STOP_MINUTES = 45  # well under the 50 minute cap
FLOWS = ("manual-flow", "auto-flow")
FETCH_RESULTS = ("ok", "local", "failed", "missing", "signed-out")
FETCH_BLOCKS = {"failed": "fetch failed", "missing": "no checkout"}
OUTCOMES = ("notes", "synced-at", "notes+synced-at", "proposal", "spec")
ITEM_STATUSES = ("pending", "current", "done", "collected", "dropped", "skipped")
BASE_NAMES = {"main", "master", "develop"}
HEADER_KEYS = (
    "Flow",
    "Scope",
    "Specs repo",
    "Specs comments",
    "Budget minutes",
    "Hard stop minutes",
    "Started",
    "Status",
    "Current",
    "Inventory at",
)
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SLUG_RE = re.compile(r"^[a-z0-9-]+$")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WHEN_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")


def emit(payload: dict, code: int) -> None:
    json.dump(payload, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    raise SystemExit(code)


def fail(error: str, message: str, code: int = 1) -> None:
    emit({"ok": False, "error": error, "message": message}, code)


def need_yes(args: argparse.Namespace) -> None:
    if not args.yes:
        # 1.218.0: needing the user's yes exits 0, with needs_yes in the JSON.
        emit({"ok": False, "error": "needs-yes", "needs_yes": True,
              "message": "Pass --yes to write docs/system/sweep-progress.md."}, 0)


def parse_when(text: str) -> datetime:
    raw = text.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        fail("when", f"Timestamp {text!r} is not ISO 8601.")
    if parsed.tzinfo is None:
        fail("when", "Timestamp needs a timezone offset.")
    return parsed


def now_or(text: str | None) -> datetime:
    if text:
        return parse_when(text)
    return datetime.now(timezone.utc)


def stamp(moment: datetime) -> str:
    rendered = moment.isoformat(timespec="seconds")
    if not WHEN_RE.fullmatch(rendered):
        fail("when", f"Timestamp {rendered} is not a full offset timestamp.")
    return rendered


def plain(text: str, field: str, limit: int = 500) -> str:
    cleaned = " ".join(text.split())
    if not cleaned or "|" in cleaned:
        fail(field, f"{field} needs text without a '|' or a line break.")
    if len(cleaned) > limit:
        fail(field, f"{field} is longer than {limit} characters.")
    return cleaned


def canonical_url(url: str) -> str:
    text = url.strip().rstrip("/")
    if text.lower().endswith(".git"):
        text = text[:-4]
    ssh = re.match(r"(?i)git@github\.com:(.+)$", text)
    if ssh:
        text = "https://github.com/" + ssh.group(1)
    ssh_url = re.match(r"(?i)ssh://git@github\.com/(.+)$", text)
    if ssh_url:
        text = "https://github.com/" + ssh_url.group(1)
    azure = re.match(r"(?i)https://dev\.azure\.com/([^/]+)(.*)$", text)
    if azure:
        text = f"https://{azure.group(1)}.visualstudio.com{azure.group(2)}"
    return text.lower()


def host_of(url: str) -> str:
    folded = canonical_url(url)
    if "github.com" in folded:
        return "github"
    if "visualstudio.com" in folded or "dev.azure.com" in folded:
        return "azure"
    return "other"


def parse_repos(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not cells:
            continue
        if all(cell and set(cell) <= set("-: ") for cell in cells):
            continue
        if cells[0] in {"", "Repo"}:
            continue
        while len(cells) < 6:
            cells.append("")
        name, _purpose, status, url, merges, _work = cells[:6]
        if not NAME_RE.fullmatch(name):
            continue
        rows.append(
            {
                "name": name,
                "status": status,
                "url": url.strip(),
                "merges_into": merges.strip(),
            }
        )
    return rows


def load_repos(root) -> list[dict]:
    path = root / "docs" / "system" / "repos.md"
    if not path.is_file():
        fail("no-repos", "docs/system/repos.md is missing.")
    return parse_repos(path.read_text(encoding="utf-8"))


def find_specs(rows: list[dict], specs_url: str) -> dict | None:
    want = canonical_url(specs_url)
    if not want:
        fail("specs-url", "Name the specs repo URL.")
    matches = [row for row in rows if row["url"] and canonical_url(row["url"]) == want]
    if len(matches) > 1:
        fail("specs-url-matches-several", "More than one repos.md row matches the specs repo URL.")
    return matches[0] if matches else None


def row_reason(row: dict) -> str | None:
    if row["status"].strip().lower() == "proposed":
        return "proposed"
    if not row["url"].strip():
        return "no url"
    return None


def is_base_branch(ref: str, merges_into: str) -> bool:
    if ref in BASE_NAMES or ref.startswith("release/"):
        return True
    return bool(merges_into) and ref == merges_into


def progress_path(root):
    return root / "docs" / "system" / PROGRESS_NAME


def blank_state() -> dict:
    return {
        "header": {key: "-" for key in HEADER_KEYS},
        "repos": [],
        "items": [],
        "proposals": [],
        "waiting": [],
        "last_inventory_at": "-",
        "last_open": [],
    }


def render(state: dict) -> str:
    lines = ["# Sweep progress", ""]
    for key in HEADER_KEYS:
        lines.append(f"{key}: {state['header'][key]}")
    lines += ["", "## Repos", ""]
    for repo in sorted(state["repos"], key=lambda row: row["name"].lower()):
        lines.append(
            f"- {repo['name']} | {repo['result']} | {repo['when']} | open {repo['open']} | {repo['detail']}"
        )
    lines += ["", "## Items", ""]
    for item in sorted(state["items"], key=lambda row: row["id"].lower()):
        lines.append(
            " | ".join(
                [
                    f"- {item['id']}",
                    item["status"],
                    item["kind"],
                    item["repo"],
                    item["ref"],
                    item["command"],
                    item["outcome"],
                    item["flags"],
                    item["extra"],
                ]
            )
        )
    lines += ["", "## Proposals", ""]
    for proposal in sorted(state["proposals"], key=lambda row: row["key"].lower()):
        lines.append(f"- {proposal['key']} | {proposal['slug']} | {proposal['text']}")
    lines += ["", "## Waiting", ""]
    for wait in sorted(state["waiting"], key=lambda row: (row["repo"].lower(), row["reason"])):
        lines.append(f"- {wait['repo']} | {wait['reason']} | {wait['detail']}")
    lines += ["", "## Last sweep", "", f"Inventory at: {state['last_inventory_at']}"]
    for name, opened in sorted(state["last_open"], key=lambda row: row[0].lower()):
        lines.append(f"- {name} | open {opened}")
    lines.append("")
    return "\n".join(lines)


def split_bullet(line: str, count: int, what: str) -> list[str]:
    if not line.startswith("- "):
        fail("unreadable", f"A {what} line does not start with '- '.")
    parts = [part.strip() for part in line[2:].split(" | ")]
    if len(parts) != count:
        fail("unreadable", f"A {what} line does not have {count} fields.")
    return parts


def parse_progress(text: str) -> dict:
    if not text.startswith("# Sweep progress\n"):
        fail("unreadable", "docs/system/sweep-progress.md is not a sweep progress file.")
    state = blank_state()
    section = "header"
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if line.startswith("# "):
            continue
        if section == "header":
            if not line.strip():
                continue
            if ": " not in line:
                fail("unreadable", f"Header line {line!r} has no value.")
            key, value = line.split(": ", 1)
            if key == "Inventory at" and section != "header":
                continue
            if key not in HEADER_KEYS:
                fail("unreadable", f"Unknown header {key}.")
            state["header"][key] = value
            continue
        if not line.strip():
            continue
        if section == "Repos":
            name, result, when, opened, detail = split_bullet(line, 5, "repo")
            if result not in FETCH_RESULTS or not opened.startswith("open "):
                fail("unreadable", "A repo line has a bad result or open list.")
            state["repos"].append(
                {
                    "name": name,
                    "result": result,
                    "when": when,
                    "open": opened[len("open ") :],
                    "detail": detail,
                }
            )
        elif section == "Items":
            fields = split_bullet(line, 9, "item")
            item = dict(
                zip(
                    ("id", "status", "kind", "repo", "ref", "command", "outcome", "flags", "extra"),
                    fields,
                )
            )
            if item["status"] not in ITEM_STATUSES:
                fail("unreadable", "An item has a bad status.")
            state["items"].append(item)
        elif section == "Proposals":
            key, slug, proposal = split_bullet(line, 3, "proposal")
            state["proposals"].append({"key": key, "slug": slug, "text": proposal})
        elif section == "Waiting":
            repo, reason, detail = split_bullet(line, 3, "waiting")
            state["waiting"].append({"repo": repo, "reason": reason, "detail": detail})
        elif section == "Last sweep":
            if line.startswith("Inventory at: "):
                state["last_inventory_at"] = line[len("Inventory at: ") :]
            elif line.startswith("- "):
                name, opened = split_bullet(line, 2, "last sweep")
                if not opened.startswith("open "):
                    fail("unreadable", "A last-sweep line has no open list.")
                state["last_open"].append((name, opened[len("open ") :]))
        else:
            fail("unreadable", f"Unknown section {section}.")
    if state["header"]["Flow"] not in FLOWS:
        fail("unreadable", "The progress file has no flow.")
    return state


def load_state(root, write: bool):
    path = progress_path(root)
    if not path.is_file():
        fail("no-run", "There is no docs/system/sweep-progress.md yet.")
    before = path.read_text(encoding="utf-8")
    state = parse_progress(before)
    return path, before, state


def save(path, before: str | None, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = render(state)
    if before is not None and rendered == before:
        return
    path.write_text(rendered, encoding="utf-8")


def header_view(state: dict) -> dict:
    return {
        "flow": state["header"]["Flow"],
        "scope": state["header"]["Scope"],
        "specs_repo": state["header"]["Specs repo"],
        "specs_comments": state["header"]["Specs comments"],
        "budget_minutes": int(state["header"]["Budget minutes"]),
        "hard_stop_minutes": int(state["header"]["Hard stop minutes"]),
        "started": state["header"]["Started"],
        "status": state["header"]["Status"],
        "current": None if state["header"]["Current"] == "-" else state["header"]["Current"],
        "inventory_at": state["header"]["Inventory at"],
    }


def elapsed_minutes(state: dict, moment: datetime) -> float:
    started = parse_when(state["header"]["Started"])
    delta = (moment - started).total_seconds() / 60
    return max(0.0, delta)


def budget_hit(state: dict, moment: datetime) -> bool:
    return elapsed_minutes(state, moment) >= int(state["header"]["Budget minutes"])


def repo_by_name(rows: list[dict], name: str) -> dict | None:
    for row in rows:
        if row["name"] == name:
            return row
    return None


def specs_name(state: dict) -> str | None:
    name = state["header"]["Specs repo"]
    return None if name == "-" else name


def comments_on(state: dict) -> bool:
    return state["header"]["Specs comments"] == "yes"


def allowed_repo(state: dict, rows: list[dict], name: str) -> dict:
    row = repo_by_name(rows, name)
    if row is None:
        fail("unknown-repo", f"{name} is not a row in repos.md.")
    reason = row_reason(row)
    if reason:
        fail("out-of-scope", f"{name} is {reason}.")
    scope = state["header"]["Scope"]
    specs = specs_name(state)
    if scope != "all" and name != scope:
        fail("out-of-scope", f"This run is scoped to {scope}.")
    if specs and name == specs and not comments_on(state):
        fail("specs-repo-out", "The specs repo is out of this run.")
    if scope == "all" and specs and name == specs and not comments_on(state):
        fail("specs-repo-out", "The specs repo is out of this run.")
    return row


def fetch_row(state: dict, name: str) -> dict | None:
    for repo in state["repos"]:
        if repo["name"] == name:
            return repo
    return None


def flag_join(flags: set[str]) -> str:
    if not flags:
        return "-"
    return ";".join(sorted(flags))


def flag_set(text: str) -> set[str]:
    if text == "-":
        return set()
    return {part for part in text.split(";") if part}


def item_id(kind: str, repo: str, ref: str) -> str:
    return f"{repo}/{kind}/{ref}"


def command_for(kind: str, repo: str, ref: str) -> str:
    if kind == "branch":
        return f"/crav1-add-to-spec code-change {repo} {ref}"
    return f"/crav1-add-to-spec pr {repo} {ref} all"


def find_item(state: dict, ident: str) -> dict | None:
    for item in state["items"]:
        if item["id"] == ident:
            return item
    return None


def head_flag(ref: str) -> str:
    return f"head:{ref}"


def pr_covers(state: dict, repo: str, branch: str) -> str | None:
    token = head_flag(branch)
    for item in state["items"]:
        if item["repo"] == repo and item["kind"] == "pr" and token in flag_set(item["flags"]):
            return item["ref"]
    return None


def slugs_of(text: str) -> str:
    if text in {"", "-"}:
        return "-"
    parts = [part.strip() for part in text.split(",")]
    if not parts or any(not SLUG_RE.fullmatch(part) for part in parts):
        fail("slug", "A slug is lowercase letters, numbers, and hyphens.")
    return ",".join(parts)


def proposal_key(item: dict) -> str:
    if item["kind"] == "pr":
        return f"{item['repo']} pr {item['ref']}"
    return f"{item['repo']} branch {item['ref']}"


def add_waiting(state: dict, repo: str, reason: str, detail: str) -> None:
    for wait in state["waiting"]:
        if wait["repo"] == repo and wait["reason"] == reason and wait["detail"] == detail:
            return
    state["waiting"].append({"repo": repo, "reason": reason, "detail": detail})


def open_list(text: str | None) -> str:
    """The open pull request numbers. `-`, an empty value, or no --open records none (1.215.0)."""
    if text is None or text.strip() in {"", "-"}:
        return "-"
    numbers = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if not part.isdigit():
            fail("open", "Open pull request numbers are digits, comma separated, or - for none.")
        numbers.append(int(part))
    if not numbers:
        return "-"
    return ",".join(str(number) for number in sorted(set(numbers)))


def counts(state: dict) -> dict:
    tally = {status: 0 for status in ITEM_STATUSES}
    for item in state["items"]:
        tally[item["status"]] += 1
    tally["proposals"] = len(state["proposals"])
    tally["waiting"] = len(state["waiting"])
    return tally


def pending_items(state: dict) -> list[dict]:
    return sorted(
        [item for item in state["items"] if item["status"] == "pending"],
        key=lambda row: row["id"].lower(),
    )


def question_slugs(state: dict) -> list[str]:
    found = []
    for item in state["items"]:
        flags = flag_set(item["flags"])
        if "conflict" not in flags and "question" not in flags:
            continue
        extra = item["extra"]
        if extra == "-" or extra.startswith("reason:"):
            continue
        for slug in extra.split(","):
            if slug not in found:
                found.append(slug)
    return sorted(found)


def run_next(reason: str, label: str, cmd: str) -> str:
    """The Run next block (1.193.0): Run next first, the reason, the label on its own line, the command alone in its code span."""
    return f"Run next:\n{reason}\n\n{label}\n`{cmd}`"


WALK_SCRIPT = Path(__file__).resolve().parents[2] / "crav1-tighten-and-plan-ready-to-build" / "scripts" / "walk_progress.py"
# Where the sweep and add-to-spec write: specs, system, notes, sources, research.
KIT_WRITE_DIRS = ("docs",)


def uncommitted_kit_files(root) -> list[str] | None:
    """Uncommitted files under docs/, where the kit writes (1.215.0).

    Read-only `git status`. None when root is not a git checkout or git is missing.
    """
    if root is None:
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--", *KIT_WRITE_DIRS],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    paths = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path.strip('"'))
    return sorted(set(paths))


def touched_slugs(state: dict, extra: list[str], paths: list[str]) -> list[str]:
    """Slugs this sweep wrote: `complete --slug`, `ending --slug`, and uncommitted spec.md files."""
    found: set[str] = set()
    for item in state["items"]:
        value = item.get("extra") or "-"
        if item["status"] not in {"done", "collected"} or value == "-" or value.startswith("reason:"):
            continue
        found.update(part for part in value.split(",") if SLUG_RE.fullmatch(part))
    found.update(part for part in extra if SLUG_RE.fullmatch(part))
    for path in paths:
        parts = path.split("/")
        if len(parts) == 4 and parts[:2] == ["docs", "specs"] and parts[3] == "spec.md" and SLUG_RE.fullmatch(parts[2]):
            found.add(parts[2])
    return sorted(found)


def walk_checks(root, slugs: list[str]) -> list[dict]:
    """The walk check for each touched slice that has walk-progress.md (1.215.0).

    Runs the tighten-and-plan walk's own read-only `resume`. A slice with no
    walk, or a kit without that skill, is left out.
    """
    out = []
    if root is None or not WALK_SCRIPT.is_file():
        return out
    for slug in slugs:
        folder = root / "docs" / "specs" / slug
        if not (folder / "walk-progress.md").is_file():
            continue
        try:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(WALK_SCRIPT), "resume", "--root", str(folder), "--no-playbook"],
                capture_output=True, text=True, encoding="utf-8", timeout=120,
                env=dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"),
            )
            payload = json.loads(proc.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
        if not payload.get("ok") or not payload.get("reopen_line"):
            continue
        out.append({
            "slug": slug,
            "reopen_steps": list(payload.get("reopen_steps") or []),
            "restamp_only": bool(payload.get("restamp_only")),
            "reopen_line": payload["reopen_line"],
            "changed": list(payload.get("changed_sections") or []),
            "playbook": payload.get("playbook"),
        })
    return out


def _interpreter() -> str:
    return "python" if os.name == "nt" else "python3"


def restamp_command(root, slug: str) -> str:
    """The walk's own restamp call for one slice, as running-scripts.md picks the interpreter."""
    try:
        script = os.path.relpath(WALK_SCRIPT, root).replace(os.sep, "/")
    except ValueError:
        script = ""
    if not script or script.startswith(".."):
        script = "<skill crav1-tighten-and-plan-ready-to-build>/scripts/walk_progress.py"
    return f"{_interpreter()} -X utf8 {script} restamp-covered --root docs/specs/{slug} --yes"


def _and(parts: list[str]) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


# 1.226.0: a printed text card opens with this line, so it never looks like a card that failed.
TEXT_CARD_LINE = "Questions tool not available: reply yes, or type changes."


def restamp_card(slugs: list[str]) -> str:
    """The Restamp card (add-to-spec references/walk-restamp.md), asked before the ending."""
    noun = "walk" if len(slugs) == 1 else "walks"
    return "\n".join([
        TEXT_CARD_LINE,
        f"Card: Restamp the {noun} on {_and(slugs)}?",
        "- **Restamp (Recommended)** (`restamp`): refresh the walk's spec stamps. Done and Result stay, "
        "and no step reopens. Why: only Match, In the code, Trace or Synced at lines changed.",
        "- **Leave the stamps** (`leave`): change nothing. The walk still does not reopen.",
    ])


def ending_text(out: dict) -> str:
    """The whole ending in print order (1.215.0): Run next, walk lines, proposals, Waiting, Uncommitted."""
    parts = [out["next"]]
    extra = list(out.get("walk") or []) + list(out["proposals"]) + list(out["waiting"])
    if out.get("uncommitted"):
        extra.append(out["uncommitted"])
    if extra:
        parts.append("\n".join(extra))
    return "\n\n".join(parts)


def ending_lines(state: dict, files: int, walks: list[dict] | None = None, root=None,
                 leave_stamps: bool = False) -> dict:
    pending = [item for item in state["items"] if item["status"] in {"pending", "current"}]
    flow = state["header"]["Flow"]
    scope = state["header"]["Scope"]
    scope_text = "" if scope == "all" else f" {scope}"
    command = f"/crav1-update-specs-from-changes-and-prs"
    walks = sorted(walks or [], key=lambda row: row["slug"])
    reopened = [walk for walk in walks if walk["reopen_steps"]]
    restamp = [walk for walk in walks if walk["restamp_only"] and not walk["reopen_steps"]]
    walk_said = False
    if pending:
        noun = "item is" if len(pending) == 1 else "items are"
        nxt = run_next(f"{len(pending)} {noun} still pending.", "Go on with the sweep:", f"{command} {flow}{scope_text}")
    elif any("conflict" in flag_set(item["flags"]) or "question" in flag_set(item["flags"]) for item in state["items"]):
        slugs = question_slugs(state)
        target = " " + ", ".join(slugs) if slugs else ""
        nxt = run_next("This sweep left a conflict or an open question unsettled.", "Settle the open questions:", f"/crav1-resolve-open-questions{target}")
    elif state["proposals"]:
        noun = "spec change is" if len(state["proposals"]) == 1 else "spec changes are"
        word = "a proposal" if len(state["proposals"]) == 1 else "proposals"
        nxt = run_next(f"{len(state['proposals'])} {noun} still {word}.", "Review the proposals one by one:", f"{command} manual-flow{scope_text}")
    elif reopened:
        # 1.215.0: the sweep's spec edits reopened a walk. Name the steps and offer the resume.
        reasons = []
        for walk in reopened:
            changed = f" (changed: {', '.join(walk['changed'])})" if walk.get("changed") else ""
            reasons.append(f"{walk['slug']} reopens {_and(walk['reopen_steps'])}{changed}")
        entries = []
        for walk in reopened:
            target = walk["playbook"] or walk["slug"]
            entries.append(f"Resume the walk on {walk['slug']}:\n`/crav1-tighten-and-plan-ready-to-build {target}`")
        nxt = (f"Run next:\nThe sweep's spec edits reopened the walk: {'; '.join(reasons)}.\n\n"
               + "\n".join(entries))
        walk_said = True
    elif restamp and not leave_stamps:
        # 1.215.0: only Match, In the code, Trace or Synced at changed. No step reopens; the stamps are behind.
        slugs = [walk["slug"] for walk in restamp]
        entries = [f"Restamp the walk on {slug}:\n`{restamp_command(root, slug)}`" for slug in slugs]
        nxt = (f"Run next:\nOnly Match, In the code, Trace or Synced at lines changed on {_and(slugs)}. "
               "No walk step reopens; the walk's stamps are behind.\n\n" + "\n".join(entries))
        walk_said = True
    else:
        nxt = "Run next: nothing needed now."
    walk_lines = []
    if not walk_said:
        for walk in reopened:
            walk_lines.append(f"Walk on {walk['slug']}: {walk['reopen_line']}")
    waiting = [
        f"Waiting: {wait['repo']}, because {wait['reason']} ({wait['detail']})."
        for wait in sorted(state["waiting"], key=lambda row: (row["repo"].lower(), row["reason"]))
    ]
    uncommitted = None
    if files:
        noun = "file" if files == 1 else "files"
        uncommitted = f"Uncommitted: {files} {noun}; commit with `/crav1-finalize-commit` when ready."
    proposals = []
    for proposal in sorted(state["proposals"], key=lambda row: row["key"].lower()):
        where = "" if proposal["slug"] == "-" else f" on {proposal['slug']}"
        proposals.append(f"{proposal['key']}{where}: {proposal['text']}")
    out = {"next": nxt, "waiting": waiting, "uncommitted": uncommitted, "proposals": proposals}
    if walks:
        out["walk"] = walk_lines
        out["reopened"] = [{"slug": walk["slug"], "steps": walk["reopen_steps"], "line": walk["reopen_line"]}
                           for walk in reopened]
        if restamp and not leave_stamps:
            out["restamp"] = [{"slug": walk["slug"], "command": restamp_command(root, walk["slug"])} for walk in restamp]
            out["restamp_card"] = restamp_card([walk["slug"] for walk in restamp])
    return out


def public_item(item: dict) -> dict:
    return {
        "id": item["id"],
        "status": item["status"],
        "kind": item["kind"],
        "repo": item["repo"],
        "ref": item["ref"],
        "command": item["command"],
        "outcome": item["outcome"],
        "flags": item["flags"],
        "extra": item["extra"],
    }


def resume_payload(state: dict, moment: datetime) -> dict:
    nxt = None
    current = state["header"]["Current"]
    if current != "-":
        item = find_item(state, current)
        nxt = public_item(item) if item else None
    else:
        pending = pending_items(state)
        nxt = public_item(pending[0]) if pending else None
    left = int(state["header"]["Budget minutes"]) - elapsed_minutes(state, moment)
    return {
        "ok": True,
        "stop": budget_hit(state, moment),
        "minutes_left": round(left, 2),
        "next_item": nxt,
        "counts": counts(state),
        "closed_since_allowed": state["last_inventory_at"] != "-",
        "last_inventory_at": None if state["last_inventory_at"] == "-" else state["last_inventory_at"],
        "last_open": [{"repo": name, "open": opened} for name, opened in state["last_open"]],
        **header_view(state),
        **ending_lines(state, 0),
    }


def budget_args(text: str | None) -> tuple[int, bool, int | None]:
    if text is None:
        return DEFAULT_BUDGET_MINUTES, False, None
    if not text.isdigit() or int(text) < 1:
        fail("budget", "The budget is a whole number of minutes, at least 1.")
    requested = int(text)
    if requested > HARD_STOP_MINUTES:
        return HARD_STOP_MINUTES, True, requested
    return requested, False, requested


def scope_payload(rows: list[dict], specs_url: str, only: str | None) -> dict:
    specs = find_specs(rows, specs_url)
    specs_name_value = specs["name"] if specs else None
    out = []
    chosen = []
    for row in rows:
        reason = row_reason(row)
        if reason:
            out.append({"name": row["name"], "reason": reason})
            continue
        if specs_name_value and row["name"] == specs_name_value:
            continue
        chosen.append(row)
    if only:
        match = repo_by_name(rows, only)
        if match is None:
            fail("unknown-repo", f"{only} is not a row in repos.md.")
        reason = row_reason(match)
        if reason:
            fail("out-of-scope", f"{only} is {reason}.")
        chosen = [match]
    repos = []
    for row in chosen:
        comments_only = bool(specs_name_value and row["name"] == specs_name_value)
        repos.append(
            {
                "name": row["name"],
                "url": row["url"],
                "host": host_of(row["url"]),
                "merges_into": row["merges_into"] or None,
                "branches": not comments_only,
                "comments": True,
            }
        )
    specs_view = None
    if specs:
        included = any(repo["name"] == specs["name"] for repo in repos)
        specs_view = {
            "name": specs["name"],
            "url": specs["url"],
            "host": host_of(specs["url"]),
            "included": included,
            "branches": False,
            "comments": included,
        }
    return {"ok": True, "repos": repos, "out": out, "specs_repo": specs_view}


def archive(state: dict) -> None:
    state["last_inventory_at"] = state["header"]["Inventory at"]
    state["last_open"] = [(repo["name"], repo["open"]) for repo in state["repos"] if repo["result"] in {"ok", "local"}]
    state["repos"] = []
    state["items"] = []
    state["proposals"] = []
    state["waiting"] = []
    state["header"]["Current"] = "-"


def cmd_scope(args: argparse.Namespace) -> None:
    root = args.root
    rows = load_repos(root)
    emit(scope_payload(rows, args.specs_url, args.repo), 0)


def cmd_start(args: argparse.Namespace) -> None:
    need_yes(args)
    if args.flow not in FLOWS:
        fail("flow", "The flow is manual-flow or auto-flow.")
    root = args.root
    rows = load_repos(root)
    specs = find_specs(rows, args.specs_url)
    only = args.repo
    if only:
        match = repo_by_name(rows, only)
        if match is None:
            fail("unknown-repo", f"{only} is not a row in repos.md.")
        reason = row_reason(match)
        if reason:
            fail("out-of-scope", f"{only} is {reason}.")
    comments = args.include_specs_comments or "no"
    if comments not in {"yes", "no"}:
        fail("specs-comments", "Specs comments are yes or no.")
    naming_specs = bool(only and specs and only == specs["name"])
    if args.flow == "auto-flow" and comments == "yes" and not naming_specs:
        fail("auto-specs-out", "auto-flow leaves the specs repo out unless that repo is named.")
    if naming_specs:
        comments = "yes"
    preview = scope_payload(rows, args.specs_url, only)
    if not preview["repos"] and not (comments == "yes" and specs and not naming_specs):
        fail("nothing-in-scope", "No repos.md row with a URL is in scope.")
    if comments == "yes" and specs is None:
        fail("specs-repo-out", "repos.md has no row for the specs repo URL.")
    moment = stamp(now_or(args.when))
    minutes, clamped, requested = budget_args(args.budget)
    path = progress_path(root)
    fresh = blank_state()
    if path.is_file():
        before = path.read_text(encoding="utf-8")
        state = parse_progress(before)
        same = (
            state["header"]["Flow"] == args.flow
            and state["header"]["Scope"] == (only or "all")
            and state["header"]["Specs comments"] == comments
            and state["header"]["Specs repo"] == (specs["name"] if specs else "-")
        )
        if state["header"]["Status"] in {"running", "paused"} and not args.replace:
            if not same:
                fail(
                    "scope-differs",
                    "A sweep is already in progress for "
                    f"{state['header']['Flow']} {state['header']['Scope']}.",
                )
            for item in state["items"]:
                if item["status"] == "current":
                    item["status"] = "pending"
            state["header"]["Current"] = "-"
            state["header"]["Status"] = "running"
            state["header"]["Started"] = moment
            if args.budget is not None:
                state["header"]["Budget minutes"] = str(minutes)
            state["header"]["Hard stop minutes"] = str(HARD_STOP_MINUTES)
            save(path, before, state)
            emit({"ok": True, "resumed": True, "clamped": clamped, "requested_budget": requested, **resume_payload(state, parse_when(moment))}, 0)
        archive(state)
        fresh = state
        before_text = before
    else:
        before_text = None
    fresh["header"] = {
        "Flow": args.flow,
        "Scope": only or "all",
        "Specs repo": specs["name"] if specs else "-",
        "Specs comments": comments,
        "Budget minutes": str(minutes),
        "Hard stop minutes": str(HARD_STOP_MINUTES),
        "Started": moment,
        "Status": "running",
        "Current": "-",
        "Inventory at": moment,
    }
    save(path, before_text, fresh)
    emit(
        {
            "ok": True,
            "resumed": False,
            "clamped": clamped,
            "requested_budget": requested,
            "budget_minutes": minutes,
            "hard_stop_minutes": HARD_STOP_MINUTES,
        },
        0,
    )


def cmd_note_fetch(args: argparse.Namespace) -> None:
    need_yes(args)
    if args.result not in FETCH_RESULTS:
        fail("result", "Fetch result is ok, local, failed, missing, or signed-out.")
    root = args.root
    path, before, state = load_state(root, True)
    rows = load_repos(root)
    allowed_repo(state, rows, args.repo)
    detail = "-"
    if args.detail:
        detail = plain(args.detail, "detail", 200)
    elif args.result in FETCH_BLOCKS:
        fail("detail", "A failed fetch names the reason.")
    elif args.result == "signed-out":
        detail = "host signed out"
    when = stamp(now_or(args.when))
    opened = open_list(args.open)
    row = {
        "name": args.repo,
        "result": args.result,
        "when": when,
        "open": opened,
        "detail": detail,
    }
    state["repos"] = [repo for repo in state["repos"] if repo["name"] != args.repo]
    state["repos"].append(row)
    if args.result in FETCH_BLOCKS:
        add_waiting(state, args.repo, FETCH_BLOCKS[args.result], detail)
    if args.result == "signed-out":
        add_waiting(state, args.repo, "signed out", detail)
    save(path, before, state)
    emit({"ok": True, "repo": args.repo, "result": args.result}, 0)


def cmd_add_item(args: argparse.Namespace) -> None:
    need_yes(args)
    if args.kind not in {"branch", "pr"}:
        fail("kind", "An item is a branch or a pr.")
    if "|" in args.ref or not args.ref.strip() or " " in args.ref:
        fail("ref", "The ref has no spaces.")
    root = args.root
    path, before, state = load_state(root, True)
    rows = load_repos(root)
    row = allowed_repo(state, rows, args.repo)
    fetched = fetch_row(state, args.repo)
    if fetched is None:
        fail("not-fetched", f"{args.repo} has no fetch line yet.")
    if fetched["result"] in FETCH_BLOCKS:
        fail("fetch-failed", f"{args.repo} was skipped because the fetch did not succeed.")
    specs = specs_name(state)
    if args.kind == "branch" and specs and args.repo == specs:
        fail("specs-branches", "The specs repo's branches are never swept.")
    if args.kind == "pr" and fetched["result"] == "signed-out":
        fail("signed-out", f"{args.repo} is signed out, so its pull request threads are not read.")
    if args.kind == "pr" and not args.ref.isdigit():
        fail("ref", "A pull request ref is its number.")
    if args.kind == "branch" and is_base_branch(args.ref, row["merges_into"]):
        fail("base-branch", f"{args.ref} is a base branch.")
    if args.closed_since and state["last_inventory_at"] == "-":
        fail("no-earlier-sweep", "The first sweep has no closed-since list.")
    if args.kind == "branch":
        covered = pr_covers(state, args.repo, args.ref)
        if covered:
            fail("covered-by-pr", f"{args.ref} is the head of pull request {covered}.")
    ident = item_id(args.kind, args.repo, args.ref)
    existing = find_item(state, ident)
    if existing:
        emit({"ok": True, "id": ident, "status": existing["status"], "duplicate": True}, 0)
    flags = set()
    if args.draft:
        if args.kind != "pr":
            fail("draft", "A draft mark belongs on a pull request.")
        flags.add("draft")
    if args.closed_since:
        if args.kind != "pr":
            fail("closed-since", "Closed-since belongs on a pull request.")
        flags.add("closed-since")
    if args.head_branch:
        if args.kind != "pr":
            fail("head-branch", "A head branch belongs on a pull request.")
        if "|" in args.head_branch or " " in args.head_branch or ";" in args.head_branch:
            fail("head-branch", "The head branch has no spaces.")
        flags.add(head_flag(args.head_branch))
        for item in state["items"]:
            if (
                item["kind"] == "branch"
                and item["repo"] == args.repo
                and item["ref"] == args.head_branch
                and item["status"] in {"pending", "current"}
            ):
                item["status"] = "dropped"
                item["extra"] = f"reason: covered by pr {args.ref}"
                if state["header"]["Current"] == item["id"]:
                    state["header"]["Current"] = "-"
    state["items"].append(
        {
            "id": ident,
            "status": "pending",
            "kind": args.kind,
            "repo": args.repo,
            "ref": args.ref,
            "command": command_for(args.kind, args.repo, args.ref),
            "outcome": "-",
            "flags": flag_join(flags),
            "extra": "-",
        }
    )
    save(path, before, state)
    emit({"ok": True, "id": ident, "status": "pending", "duplicate": False, "command": command_for(args.kind, args.repo, args.ref)}, 0)


def require_item(state: dict, ident: str) -> dict:
    item = find_item(state, ident)
    if item is None:
        fail("unknown-item", f"{ident} is not in this sweep.")
    return item


def cmd_drop(args: argparse.Namespace) -> None:
    need_yes(args)
    path, before, state = load_state(args.root, True)
    item = require_item(state, args.id)
    if item["status"] not in {"pending", "current"}:
        fail("not-pending", f"{args.id} is already {item['status']}.")
    item["status"] = "dropped"
    if state["header"]["Current"] == item["id"]:
        state["header"]["Current"] = "-"
    save(path, before, state)
    emit({"ok": True, "id": args.id, "status": "dropped"}, 0)


def cmd_begin(args: argparse.Namespace) -> None:
    need_yes(args)
    path, before, state = load_state(args.root, True)
    item = require_item(state, args.id)
    moment = now_or(args.now)
    current = state["header"]["Current"]
    if current not in {"-", item["id"]}:
        fail("item-open", f"{current} is still the current item.")
    if item["status"] not in {"pending", "current"}:
        fail("not-pending", f"{args.id} is already {item['status']}.")
    if budget_hit(state, moment) and item["status"] != "current":
        fail("budget", "The budget is used. Finish the current item and stop.", 3)
    item["status"] = "current"
    state["header"]["Current"] = item["id"]
    save(path, before, state)
    emit({"ok": True, "id": item["id"], "stop": budget_hit(state, moment)}, 0)


def cmd_complete(args: argparse.Namespace) -> None:
    need_yes(args)
    if args.outcome not in OUTCOMES:
        fail("outcome", "Outcome is notes, synced-at, notes+synced-at, proposal, or spec.")
    path, before, state = load_state(args.root, True)
    item = require_item(state, args.id)
    if item["status"] != "current":
        fail("not-current", "begin-item before complete.")
    if args.outcome == "spec" and state["header"]["Flow"] == "auto-flow":
        fail("auto-no-spec", "auto-flow does not write a spec change.")
    if args.outcome == "proposal" and not args.proposal:
        fail("proposal", "A proposal needs its text.")
    flags = flag_set(item["flags"])
    if args.conflict:
        flags.add("conflict")
    if args.question:
        flags.add("question")
    item["flags"] = flag_join(flags)
    slug = slugs_of(args.slug or "-")
    if args.outcome == "proposal":
        text = plain(args.proposal, "proposal")
        item["status"] = "collected"
        item["outcome"] = "proposal"
        item["extra"] = slug
        key = proposal_key(item)
        state["proposals"] = [row for row in state["proposals"] if row["key"] != key]
        state["proposals"].append({"key": key, "slug": slug, "text": text})
    else:
        item["status"] = "done"
        item["outcome"] = args.outcome
        item["extra"] = slug
        state["proposals"] = [row for row in state["proposals"] if row["key"] != proposal_key(item)]
    state["header"]["Current"] = "-"
    moment = now_or(args.now)
    save(path, before, state)
    emit({"ok": True, "id": item["id"], "status": item["status"], "stop": budget_hit(state, moment)}, 0)


def cmd_skip(args: argparse.Namespace) -> None:
    need_yes(args)
    path, before, state = load_state(args.root, True)
    item = require_item(state, args.id)
    if item["status"] not in {"pending", "current"}:
        fail("not-pending", f"{args.id} is already {item['status']}.")
    reason = plain(args.reason, "reason", 200)
    item["status"] = "skipped"
    item["extra"] = f"reason: {reason}"
    if state["header"]["Current"] == item["id"]:
        state["header"]["Current"] = "-"
    if args.waiting:
        add_waiting(state, item["repo"], "rate limit", reason)
    moment = now_or(args.now)
    save(path, before, state)
    emit({"ok": True, "id": item["id"], "status": "skipped", "stop": budget_hit(state, moment)}, 0)


def cmd_pause(args: argparse.Namespace) -> None:
    need_yes(args)
    path, before, state = load_state(args.root, True)
    if state["header"]["Current"] != "-":
        fail("item-open", "Finish the current item before pausing.")
    state["header"]["Status"] = "paused"
    save(path, before, state)
    emit({"ok": True, "status": "paused", **ending_lines(state, 0)}, 0)


def cmd_finish(args: argparse.Namespace) -> None:
    need_yes(args)
    path, before, state = load_state(args.root, True)
    if state["header"]["Current"] != "-" or pending_items(state):
        fail("pending", "Items are still pending.")
    state["header"]["Status"] = "finished"
    save(path, before, state)
    emit({"ok": True, "status": "finished"}, 0)


def cmd_resume(args: argparse.Namespace) -> None:
    _path, _before, state = load_state(args.root, False)
    emit(resume_payload(state, now_or(args.now)), 0)


def cmd_ending(args: argparse.Namespace) -> None:
    if args.files < 0:
        fail("files", "The file count is zero or more.")
    _path, _before, state = load_state(args.root, False)
    # 1.215.0: count the kit-written files git still shows as uncommitted, and run
    # the walk check for every slice this sweep wrote, so a reopened walk is named.
    paths = uncommitted_kit_files(args.root)
    files = args.files or 0
    if paths is not None:
        files = max(files, len(paths))
    extra = [part.strip() for part in (args.slug or "").split(",") if part.strip()]
    walks = walk_checks(args.root, touched_slugs(state, extra, paths or []))
    out = ending_lines(state, files, walks, root=args.root, leave_stamps=args.leave_stamps)
    payload = {"ok": True, **out, "text": ending_text(out)}
    if paths is not None:
        payload["uncommitted_files"] = paths
    emit(payload, 0)


def cmd_budget(args: argparse.Namespace) -> None:
    _path, _before, state = load_state(args.root, False)
    moment = now_or(args.now)
    emit(
        {
            "ok": True,
            "stop": budget_hit(state, moment),
            "elapsed_minutes": round(elapsed_minutes(state, moment), 2),
            "budget_minutes": int(state["header"]["Budget minutes"]),
            "hard_stop_minutes": HARD_STOP_MINUTES,
        },
        0,
    )


def cmd_read_line(args: argparse.Namespace) -> None:
    if not SHA_RE.fullmatch(args.head):
        fail("head", "The head is a hex sha of at least 7 characters.")
    if not args.push.isdigit():
        fail("push", "The push count is a whole number.")
    if args.comment_time != "none" and (not args.comment_time or any(ch.isspace() for ch in args.comment_time)):
        fail("comment-time", "The comment time is one token, or none.")
    if not DATE_RE.fullmatch(args.date):
        fail("date", "The date is YYYY-MM-DD.")
    line = f"- Read: sweep | {args.head}, push {args.push}, newest comment {args.comment_time} | {args.date}"
    emit({"ok": True, "line": line}, 0)


def synced_entry_update(text: str, repo: str, branch: str, sha: str, date: str) -> str:
    """Replace or add `Synced at: <repo> <branch>@<sha>, <date>` in a slice spec.md (after the title, before the first heading)."""
    entry = f"Synced at: {repo} {branch}@{sha[:7]}, {date}"
    lines = text.splitlines(keepends=True)
    prefix = f"Synced at: {repo} {branch}@"
    for i, line in enumerate(lines):
        if line.startswith(prefix):
            tail = " (dropped)" if line.rstrip("\n").endswith("(dropped)") else ""
            lines[i] = entry + tail + "\n"
            return "".join(lines)
    last = None
    for i, line in enumerate(lines):
        if line.startswith("## "):
            break
        if line.startswith("Synced at: ") or (last is None and line.startswith("# ")):
            last = i
    at = 0 if last is None else last + 1
    lines.insert(at, entry + "\n")
    return "".join(lines)


def cmd_synced_at(args: argparse.Namespace) -> None:
    """The spec's Synced at stamp (1.193.0). Without --yes it only plans: the stamp is a spec write and waits for the write card's yes."""
    if not SHA_RE.fullmatch(args.sha):
        fail("sha", "The sha is hex, at least 7 characters.")
    if not DATE_RE.fullmatch(args.date):
        fail("date", "The date is YYYY-MM-DD.")
    if not NAME_RE.fullmatch(args.repo):
        fail("repo", "The repo is one name.")
    spec = args.spec
    if not spec.is_file():
        fail("spec", "The spec file does not exist.")
    before = spec.read_text(encoding="utf-8")
    after = synced_entry_update(before, args.repo, args.branch, args.sha, args.date)
    line = f"Synced at: {args.repo} {args.branch}@{args.sha[:7]}, {args.date}"
    if not args.yes:
        emit({"ok": True, "written": False, "line": line,
              "message": "Planned only. The Synced at stamp is a spec write: run this again with --yes after the write card's yes. On notes only, do not stamp."}, 0)
    if after != before:
        spec.write_text(after, encoding="utf-8")
    emit({"ok": True, "written": after != before, "line": line}, 0)


SYNCED_LINE_RE = re.compile(r"^Synced at: \S+ \S+@[0-9a-f]{7}, \d{4}-\d{2}-\d{2}( \(dropped\))?$")
PREAMBLE_WHERE = {"synced at", "before the first heading", "preamble"}


def shown_path(path: Path) -> str:
    """A spec path as a repo path, never an absolute one."""
    text = str(path).replace("\\", "/")
    if not path.is_absolute():
        return text
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        pass
    at = text.rfind("/docs/specs/")
    return text[at + 1:] if at >= 0 else path.name


def planned_lines(raw: list[str]) -> list[tuple[str, str]]:
    """`<where>=<line>` pairs, in the order given, grouped by where they go."""
    groups: dict[str, list[str]] = {}
    order: list[str] = []
    for entry in raw:
        where, sep, line = entry.partition("=")
        where = where.strip().lstrip("#").strip()
        line = line.rstrip()
        if not sep or not where or not line.strip():
            fail("line", "Each --line is <where>=<line>, for example \"Match=- Branch: orders-api feat/orders-retry\".")
        if "\n" in line or "\r" in line:
            fail("line", "One spec line per --line. Pass a second --line for the next one.")
        key = "Synced at" if where.lower() in PREAMBLE_WHERE else where
        if key == "Synced at" and not SYNCED_LINE_RE.fullmatch(line):
            fail("synced-at", "A Synced at line is `Synced at: <repo> <branch>@<short sha>, <date>`; take it from synced-at.")
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(line)
    return [(key, line) for key in order for line in groups[key]]


def write_card_text(spec: str, lines: list[tuple[str, str]]) -> tuple[str, str]:
    """The planned spec lines, then the write card that names them as the lines above (1.215.0)."""
    out = [f"Planned lines for `{spec}`:"]
    current = None
    for where, line in lines:
        if where != current:
            label = "Before the first heading:" if where == "Synced at" else f"Under `## {where}`:"
            if current is not None:
                out.append("```")
            out += ["", label, "```text"]
            current = where
        out.append(line)
    out.append("```")
    count = len(lines)
    noun = "line" if count == 1 else "lines"
    stamp = any(where == "Synced at" for where, _line in lines)
    stamp_text = ", the Synced at stamp included" if stamp else ""
    card = "\n".join([
        TEXT_CARD_LINE,
        f"Card: Write the {noun} above to `{spec}`?",
        f"- **Write the {noun} above (Recommended)** (`yes`): write the {count} {noun} above into `{spec}`{stamp_text}. "
        "Why: they are what this item's read found.",
        "- **No, notes only** (`notes-only`): keep the note and the PR note. No spec line and no Synced at stamp is written.",
        "Free-text hint: `Type your changes, e.g. drop the Trace line`. A line that answer does not mention is written as printed.",
    ])
    return "\n".join(out), card


def cmd_write_card(args: argparse.Namespace) -> None:
    """Print the planned spec lines, then the write card (1.215.0). Writes nothing.

    The card is never built without the lines: no --line is refused.
    """
    spec = args.spec
    if not spec.is_file():
        fail("spec", "The spec file does not exist.")
    if not args.line:
        fail("no-lines", "The write card needs the planned spec lines. Pass each with --line; "
                         "never ask the card without them printed first.")
    lines = planned_lines(args.line)
    shown = shown_path(spec)
    block, card = write_card_text(shown, lines)
    emit({
        "ok": True,
        "written": False,
        "spec": shown,
        "lines": [{"where": where, "line": line} for where, line in lines],
        "card": card,
        "text": block + "\n\n" + card,
    }, 0)


def build() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Sweep progress file")
    sub = parser.add_subparsers(dest="command", required=True)

    def shared(command: argparse.ArgumentParser, yes: bool = False) -> None:
        command.add_argument("--root", type=lambda value: __import__("pathlib").Path(value))
        if yes:
            command.add_argument("--yes", action="store_true")

    scope = sub.add_parser("scope")
    shared(scope)
    scope.add_argument("--specs-url", required=True)
    scope.add_argument("--repo")
    scope.set_defaults(func=cmd_scope)

    start = sub.add_parser("start")
    shared(start, True)
    start.add_argument("--flow", required=True)
    start.add_argument("--specs-url", required=True)
    start.add_argument("--repo")
    start.add_argument("--budget")
    start.add_argument("--include-specs-comments", choices=("yes", "no"))
    start.add_argument("--when")
    start.add_argument("--replace", action="store_true")
    start.set_defaults(func=cmd_start)

    fetch = sub.add_parser("note-fetch")
    shared(fetch, True)
    fetch.add_argument("--repo", required=True)
    fetch.add_argument("--result", required=True)
    fetch.add_argument("--open")
    fetch.add_argument("--detail")
    fetch.add_argument("--when")
    fetch.set_defaults(func=cmd_note_fetch)

    add = sub.add_parser("add-item")
    shared(add, True)
    add.add_argument("--kind", required=True)
    add.add_argument("--repo", required=True)
    add.add_argument("--ref", required=True)
    add.add_argument("--draft", action="store_true")
    add.add_argument("--closed-since", action="store_true")
    add.add_argument("--head-branch")
    add.set_defaults(func=cmd_add_item)

    drop = sub.add_parser("drop")
    shared(drop, True)
    drop.add_argument("--id", required=True)
    drop.set_defaults(func=cmd_drop)

    begin = sub.add_parser("begin-item")
    shared(begin, True)
    begin.add_argument("--id", required=True)
    begin.add_argument("--now")
    begin.set_defaults(func=cmd_begin)

    complete = sub.add_parser("complete")
    shared(complete, True)
    complete.add_argument("--id", required=True)
    complete.add_argument("--outcome", required=True)
    complete.add_argument("--slug")
    complete.add_argument("--conflict", action="store_true")
    complete.add_argument("--question", action="store_true")
    complete.add_argument("--proposal")
    complete.add_argument("--now")
    complete.set_defaults(func=cmd_complete)

    skip = sub.add_parser("skip")
    shared(skip, True)
    skip.add_argument("--id", required=True)
    skip.add_argument("--reason", required=True)
    skip.add_argument("--waiting", action="store_true")
    skip.add_argument("--now")
    skip.set_defaults(func=cmd_skip)

    pause = sub.add_parser("pause")
    shared(pause, True)
    pause.set_defaults(func=cmd_pause)

    finish = sub.add_parser("finish")
    shared(finish, True)
    finish.set_defaults(func=cmd_finish)

    resume = sub.add_parser("resume")
    shared(resume)
    resume.add_argument("--now")
    resume.set_defaults(func=cmd_resume)

    ending = sub.add_parser("ending")
    shared(ending)
    ending.add_argument("--files", type=int, default=0)
    ending.add_argument("--slug")
    ending.add_argument("--leave-stamps", action="store_true")
    ending.add_argument("--now")
    ending.set_defaults(func=cmd_ending)

    budget = sub.add_parser("budget")
    shared(budget)
    budget.add_argument("--now")
    budget.set_defaults(func=cmd_budget)

    synced = sub.add_parser("synced-at", help="plan, or with --yes write, a slice spec's Synced at stamp")
    synced.add_argument("--spec", required=True, type=lambda value: __import__("pathlib").Path(value))
    synced.add_argument("--repo", required=True)
    synced.add_argument("--branch", required=True)
    synced.add_argument("--sha", required=True)
    synced.add_argument("--date", required=True)
    synced.add_argument("--yes", action="store_true")
    synced.set_defaults(func=cmd_synced_at)

    card = sub.add_parser("write-card", help="print the planned spec lines, then the write card; writes nothing")
    card.add_argument("--spec", required=True, type=lambda value: __import__("pathlib").Path(value))
    card.add_argument("--line", action="append", default=[])
    card.set_defaults(func=cmd_write_card)

    read = sub.add_parser("read-line")
    read.add_argument("--head", required=True)
    read.add_argument("--push", required=True)
    read.add_argument("--comment-time", required=True)
    read.add_argument("--date", required=True)
    read.set_defaults(func=cmd_read_line)
    return parser


def _bind_vendor(argv):
    """1.201.0: --vendor codex prints $crav1- commands. The default stays /."""
    source = sys.argv[1:] if argv is None else argv
    if "--vendor" not in source and not any(str(item).startswith("--vendor=") for item in source):
        return argv
    path = Path(__file__).resolve().parents[2] / "crav1-update-kit" / "scripts" / "vendor_prefix.py"
    if not path.is_file():
        print("Refused: --vendor needs the vendor table.", file=sys.stderr)
        raise SystemExit(2)
    import importlib.util
    spec = importlib.util.spec_from_file_location("crav1_vendor_prefix", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.install_from_argv(argv)


def main(argv: list[str] | None = None) -> None:
    argv = _bind_vendor(argv)
    args = build().parse_args(argv)
    if getattr(args, "root", None) is not None and not args.root.is_dir():
        fail("root", "The specs repo root is not a directory.")
    args.func(args)


if __name__ == "__main__":
    main()
