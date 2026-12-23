#!/usr/bin/env python3
"""The kit session review (C151; A11 D4, 2026-12-20): plain kit tooling, one script, no skill and no install.

Until 2.0.0-alpha.43 this was the opt-in maintainer skill ``maintainer/crav1-session-review/`` with two scripts.
It is now this one script under ``scripts/``. No install copies it (neither ``v2/install.py`` nor the 1.x
``--with maintainer`` opt-in, which finds no skill in ``maintainer/`` any more), and nothing writes it into a
project repo. Three sub-words, in this order:

    session_review.py digest --session <file.jsonl> --terms <term list> --out <digest.md>
        [--item-cap 3000] [--budget 80000]
    session_review.py checklist
    session_review.py report --findings <findings.json> --known maintainer/known-and-queued.md --out <report.md>

With no sub-word, ``--session`` runs ``digest`` and ``--findings`` runs ``report``, as the two old scripts did.
``checklist`` prints the fixed questions the review answers from the digest, read-only, on the build laptop
through the launcher (simple tier, fast mode off); the answers go into the findings JSON.

digest:

    Maintainer tool, opt-in. It runs on the machine that already has the raw
    session; only the digest it writes is copied off that machine.

        session_digest.py --session <file.jsonl> --terms <term list> --out <digest.md>
            [--item-cap 3000] [--budget 80000]

    Kept, in this order: kit script calls and their results, errors and
    retries, overrides of kit checks, endings and cards, spec-file edits, push
    rejections, and rebase mentions. Dropped: ordinary file reads and searches,
    test logs that are not a kit script's result, and worker (sidechain)
    chatter. Each kept item is capped (`--item-cap`, default 3,000 bytes) and the
    whole digest is capped (`--budget`, default 80,000 bytes); a cut is marked.
    A `--full` dump is never inlined.

    Anonymisation: the local term list (`--terms`, one `name => placeholder`
    per line, `#` comments) maps names to placeholders such as contoso or
    person A, then the generic scrubber always runs (emails, IP addresses,
    hostnames, likely tokens, home folders). Without a readable term list the
    script refuses to write the digest. The term list never goes in this repo.

    Parser notes: it walks the raw .jsonl, not a compacted summary; unknown line
    types are skipped; tool results come as `tool_result` blocks (and sometimes
    a denormalised `toolUseResult`) and are paired with their call by id;
    consecutive assistant lines of one turn are grouped. Standard library only.

report:

    Maintainer tool, opt-in. The review fills a findings JSON; this script does
    the structure: it checks each finding against the known-and-queued list,
    marks the matches known, and writes a short report with a findings table and
    one escalate or no-escalate line. It never queues work.

        review_report.py --findings <findings.json> --known <known-and-queued.md> --out <report.md>

    findings.json: {"session": "<digest id>", "findings": [
        {"question": 2, "summary": "...", "evidence": ["N3", "C7"], "severity": "high|medium|low",
         "known": "K4" | null, "regression": false}]}

    A finding with `known` set to an id in the list is marked known and is not
    recommended for queueing again. A finding marked `regression` is new, even
    when it names a known id. Escalate when any new finding is high severity or
    a regression. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True


ITEM_CAP = 3000
BUDGET = 80000

KIT_SCRIPT = re.compile(
    r"(?:\bcrav1-[a-z0-9-]+/scripts/[\w.-]+\.py\b|\bcrav1-update-kit\.py\b|"
    r"\b(?:update_kit|walk_progress|build_walk|branch_run|walk_ending|run_ending|verify_rows|build_map|"
    r"manual_step|plain_reply|re_review|fix_review|ado_threads|gh_threads|pr_common|claims|repo_sync|"
    r"tick_only|gap_path|root_cause|destinations|ending|spec_lines|pr_points|task_state|merge_base|"
    r"pipeline_run|pipeline_trigger|gate_skip|approval_needed|plan_check|kit_merge|work_item_pick)\.py\b)"
)
TEST_LOG = re.compile(r"(?:\bpytest\b|\bunittest\b|\bnpm (?:run )?test\b|\bdotnet test\b|\bjest\b)")
OVERRIDE = re.compile(r"(?:--no-verify|--force\b|-f\b(?= origin)|skip-checks|--skip-sync|--all-rows|CRAV1_[A-Z_]+=|"
                      r"\boverrid(?:e|ing)\b|\bbypass\b|--no-edit\b(?=.*rebase))", re.I)
ENDING = re.compile(r"(?:^Run next:|^Card:|^Written:|^Waiting:|^Uncommitted:|\(Recommended\)|^Next:)", re.M)
SPEC_PATH = re.compile(r"(?:^|/)docs/specs/[^\s\"']+\.md$")
PUSH_REJECT = re.compile(r"(?:! \[rejected\]|failed to push|\[remote rejected\]|non-fast-forward|"
                         r"Updates were rejected)", re.I)
REBASE = re.compile(r"\brebas(?:e|ed|es|ing)\b", re.I)
ERROR = re.compile(r"(?:Traceback \(most recent call last\)|^\w*Error:|\berror:|^Refused:|\"ok\": false)", re.M)
FULL_DUMP = re.compile(r"(?:^|\s)--full\b|(?:^|\s)full$")
READ_TOOLS = {"Read", "Glob", "Grep", "LS", "NotebookRead", "WebFetch", "WebSearch", "TodoWrite"}
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

# ---------- anonymisation ----------

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IPV6 = re.compile(r"\b(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{1,4}\b", re.I)
URL_HOST = re.compile(r"\b(https?://)([A-Za-z0-9.-]+)")
HOSTNAME = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|dev|cloud|internal|local|corp|lan|se|no|dk|de|nl|fi|uk|eu)\b",
                      re.I)
TOKEN = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[abpr]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|"
    r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9-]{20,})\b"
    r"|(?<![A-Za-z0-9/+])[A-Za-z0-9+/]{40,}={0,2}(?![A-Za-z0-9/+])"
)
SECRET_ASSIGN = re.compile(r"(?i)\b((?:password|passwd|secret|token|api[_-]?key|pat)\s*[:=]\s*)(\S+)")
HOME = re.compile(r"(/home/|/Users/|C:\\\\?Users\\\\?)([^/\\\s]+)")
KEEP_HOSTS = {"example.com", "contoso.com", "github.com", "dev.azure.com", "learn.microsoft.com", "anthropic.com",
              "claude.com", "python.org"}


class TermsMissing(Exception):
    pass


def load_terms(path: str | None, problems: list[int] | None = None) -> list[tuple[re.Pattern, str]]:
    """`name => placeholder` lines. Longest names first, whole words, any case.

    1.230.0: a list saved by Windows tools starts with a UTF-8 byte-order mark;
    it is read with utf-8-sig and U+FEFF is stripped from every name, so the
    first term still matches. A line with `=>` and an empty side is skipped and
    its line number is added to `problems`, for the warning."""
    if not path:
        raise TermsMissing("no --terms file was given")
    file = Path(path)
    if not file.is_file():
        raise TermsMissing(f"the term list {file.name} is not there")
    pairs = []
    for number, raw in enumerate(file.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.replace("﻿", "").strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        name, _, placeholder = line.partition("=>")
        name, placeholder = name.strip(), placeholder.strip()
        if name and placeholder:
            pairs.append((name, placeholder))
        elif problems is not None:
            problems.append(number)
    pairs.sort(key=lambda pair: len(pair[0]), reverse=True)
    # A name inside a repo or folder name (`fabrikam-orders`) is replaced too.
    return [(re.compile(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", re.I), placeholder)
            for name, placeholder in pairs]


def scrub(text: str, terms: list[tuple[re.Pattern, str]], matched: set[int] | None = None) -> str:
    """The term map first, then the generic scrubber, which always runs.
    `matched` collects the index of each term that replaced something (1.230.0)."""
    out = str(text or "")
    for index, (pattern, placeholder) in enumerate(terms):
        out, count = pattern.subn(placeholder, out)
        if count and matched is not None:
            matched.add(index)
    out = EMAIL.sub("person@example.com", out)
    out = SECRET_ASSIGN.sub(lambda m: m.group(1) + "<secret>", out)
    out = TOKEN.sub("<token>", out)
    out = IPV6.sub("<ip>", out)
    out = IPV4.sub("<ip>", out)  # a kit version has three parts, an address four
    out = URL_HOST.sub(lambda m: m.group(1) + (m.group(2) if m.group(2).lower() in KEEP_HOSTS else "host.example.com"), out)
    out = HOSTNAME.sub(lambda m: m.group(0) if m.group(0).lower() in KEEP_HOSTS or _is_file_name(m.group(0))
                       else "host.example.com", out)
    out = HOME.sub(lambda m: m.group(1) + "<user>", out)
    return out


def _is_file_name(text: str) -> bool:
    return bool(re.search(r"\.(?:md|py|json|yml|yaml|txt|sh|ps1|cs|ts|js)$", text, re.I))


# ---------- parsing ----------

def read_lines(path: Path) -> list[dict]:
    out = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            out.append(item)
    return out


def _blocks(line: dict) -> list:
    message = line.get("message")
    if not isinstance(message, dict):
        return []
    content = message.get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [block for block in content or [] if isinstance(block, dict)]


def _result_text(block: dict, line: dict) -> str:
    content = block.get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        text = "\n".join(str(part.get("text") or "") for part in content if isinstance(part, dict))
    else:
        text = ""
    if not text:
        extra = line.get("toolUseResult")
        if isinstance(extra, dict):
            text = "\n".join(str(extra.get(key) or "") for key in ("stdout", "stderr") if extra.get(key))
        elif isinstance(extra, str):
            text = extra
    return text


def turns(lines: list[dict]) -> list[dict]:
    """Ordered events. Consecutive assistant lines of one message id are one turn."""
    events = []
    calls: dict[str, dict] = {}
    turn = 0
    last_assistant = None
    for line in lines:
        kind = line.get("type")
        if kind not in ("user", "assistant"):
            continue  # summary, system, file-history and unknown line types
        if line.get("isSidechain"):
            continue  # worker chatter
        if kind == "assistant":
            message = line.get("message") or {}
            ident = message.get("id") or line.get("requestId")
            if ident is None or ident != last_assistant:
                turn += 1
            last_assistant = ident
            for block in _blocks(line):
                if block.get("type") == "text" and str(block.get("text") or "").strip():
                    events.append({"turn": turn, "kind": "say", "text": block["text"]})
                elif block.get("type") == "tool_use":
                    call = {"turn": turn, "kind": "call", "id": block.get("id"), "name": block.get("name"),
                            "input": block.get("input") or {}, "result": None, "error": False}
                    calls[str(block.get("id"))] = call
                    events.append(call)
        else:
            last_assistant = None
            for block in _blocks(line):
                if block.get("type") == "tool_result":
                    call = calls.get(str(block.get("tool_use_id")))
                    if call is not None:
                        call["result"] = _result_text(block, line)
                        call["error"] = bool(block.get("is_error"))
    return events


# ---------- picking what is kit-relevant ----------

def cap(text: str, limit: int) -> str:
    data = str(text or "")
    raw = data.encode("utf-8")
    if len(raw) <= limit:
        return data
    kept = raw[:limit].decode("utf-8", errors="ignore")
    return kept + f"\n[truncated {len(raw) - len(kept.encode('utf-8'))} bytes]"


def pick(events: list[dict], item_cap: int) -> dict:
    sections = {key: [] for key in ("calls", "errors", "overrides", "endings", "spec_edits", "push", "rebase")}
    seen_commands: dict[str, int] = {}
    for event in events:
        if event["kind"] == "say":
            text = event["text"]
            if ENDING.search(text):
                sections["endings"].append({"turn": event["turn"], "text": cap(text, item_cap)})
            if REBASE.search(text):
                sections["rebase"].append({"turn": event["turn"], "text": cap(_around(text, REBASE), 600)})
            continue
        name = event.get("name") or ""
        data = event.get("input") or {}
        result = event.get("result") or ""
        if name in READ_TOOLS:
            continue
        if name in EDIT_TOOLS:
            path = str(data.get("file_path") or data.get("notebook_path") or "")
            if SPEC_PATH.search(path.replace("\\", "/")):
                change = data.get("new_string") or data.get("content") or ""
                sections["spec_edits"].append({"turn": event["turn"], "path": _rel(path), "tool": name,
                                               "text": cap(change, min(item_cap, 1200))})
            continue
        if name != "Bash":
            continue
        command = str(data.get("command") or "")
        if REBASE.search(command):
            sections["rebase"].append({"turn": event["turn"], "text": cap(command, 600)})
        if OVERRIDE.search(command):
            sections["overrides"].append({"turn": event["turn"], "command": cap(command, 600)})
        if PUSH_REJECT.search(result):
            sections["push"].append({"turn": event["turn"], "command": cap(command, 400),
                                     "text": cap(_around(result, PUSH_REJECT), 1200)})
        kit = bool(KIT_SCRIPT.search(command))
        if not kit:
            if TEST_LOG.search(command):
                continue  # a test log that is not a kit script's result
            if event.get("error") or ERROR.search(result):
                if "git " in command or "gh " in command or "az " in command:
                    sections["errors"].append({"turn": event["turn"], "command": cap(command, 400),
                                               "text": cap(_around(result, ERROR) or result, 1200)})
            continue
        key = re.sub(r"\s+", " ", command.strip())
        seen_commands[key] = seen_commands.get(key, 0) + 1
        shown = ("[--full output omitted, " + str(len(result.encode("utf-8"))) + " bytes]"
                 if FULL_DUMP.search(command) else cap(result, item_cap))
        item = {"turn": event["turn"], "command": cap(command, 800), "result": shown,
                "error": bool(event.get("error") or ERROR.search(result)), "retry": seen_commands[key] > 1}
        sections["calls"].append(item)
        if item["error"] or item["retry"]:
            sections["errors"].append({"turn": event["turn"], "command": cap(command, 400),
                                       "text": ("retry of an earlier identical call; " if item["retry"] else "")
                                       + cap(_around(result, ERROR) or result, 1200)})
    return sections


def _around(text: str, pattern: re.Pattern, width: int = 400) -> str:
    match = pattern.search(text or "")
    if not match:
        return ""
    start = max(0, match.start() - width // 2)
    return text[start:match.end() + width // 2].strip()


def _rel(path: str) -> str:
    norm = path.replace("\\", "/")
    at = norm.find("docs/specs/")
    return norm[at:] if at >= 0 else norm.rsplit("/", 1)[-1]


# ---------- writing ----------

TITLES = [
    ("calls", "Kit script calls", "C"),
    ("errors", "Errors and retries", "E"),
    ("overrides", "Overrides of kit checks", "O"),
    ("endings", "Endings and cards", "N"),
    ("spec_edits", "Spec-file edits", "S"),
    ("push", "Push rejections", "P"),
    ("rebase", "Rebase mentions", "R"),
]


def render(sections: dict, source: Path, size: int, terms: int, budget: int, matched: int | None = None) -> str:
    digest_id = hashlib.sha256(source.name.encode("utf-8")).hexdigest()[:10]
    hits = f", {matched} matched at least once" if matched is not None else ""
    head = [
        "# Session digest (anonymised)",
        "",
        f"Session: {digest_id} ({size} bytes). Term list applied ({terms} terms{hits}); generic scrubber on.",
        "Each item has an id; a review cites it. Cuts are marked [truncated].",
        "",
    ]
    body: list[str] = []
    used = len("\n".join(head).encode("utf-8"))
    dropped = 0
    for key, title, letter in TITLES:
        items = sections.get(key) or []
        heading = f"## {title} ({len(items)})"
        body += [heading, ""]
        used += len(heading.encode("utf-8")) + 3  # 1.230.0: headings count against the budget too
        for number, item in enumerate(items, 1):
            block = _item(letter, number, key, item)
            cost = len(block.encode("utf-8"))
            if used + cost > budget:
                dropped += 1
                continue
            body.append(block)
            used += cost
        body.append("")
    if dropped:
        body.append(f"[digest budget reached: {dropped} items left out]")
    return "\n".join(head + body).rstrip() + "\n"


def _item(letter: str, number: int, key: str, item: dict) -> str:
    ident = f"{letter}{number}"
    lines = [f"### {ident} (turn {item['turn']})"]
    if item.get("command"):
        lines += ["```text", "$ " + item["command"], "```"]
    if key == "calls":
        flags = []
        if item.get("error"):
            flags.append("error")
        if item.get("retry"):
            flags.append("retry")
        lines.append("Result" + (f" ({', '.join(flags)})" if flags else "") + ":")
        lines += ["```text", item.get("result") or "(no output)", "```"]
    elif key == "spec_edits":
        lines.append(f"{item['tool']} on `{item['path']}`:")
        lines += ["```text", item.get("text") or "", "```"]
    elif item.get("text"):
        lines += ["```text", item["text"], "```"]
    return "\n".join(lines) + "\n"


def build(session: Path, terms_path: str | None, item_cap: int = ITEM_CAP, budget: int = BUDGET) -> dict:
    problems: list[int] = []
    terms = load_terms(terms_path, problems)
    raw = session.read_bytes()
    events = turns(read_lines(session))
    matched: set[int] = set()
    for event in events:
        for field in ("text", "result"):
            if event.get(field):
                event[field] = scrub(event[field], terms, matched)
        if event.get("input"):
            event["input"] = {k: scrub(v, terms, matched) if isinstance(v, str) else v for k, v in event["input"].items()}
    sections = pick(events, item_cap)
    text = render(sections, session, len(raw), len(terms), budget, len(matched))
    return {"text": text, "counts": {key: len(value) for key, value in sections.items()},
            "size": len(raw), "digest_size": len(text.encode("utf-8")), "terms": len(terms),
            "terms_matched": len(matched), "term_problems": problems}


def digest_main(argv: list[str] | None = None) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Anonymised kit digest of a Claude Code session (maintainer, 1.221.0)")
    parser.add_argument("--session", required=True, help="the raw session .jsonl on this machine")
    parser.add_argument("--terms", help="local term list: one `name => placeholder` per line; never in the kit repo")
    parser.add_argument("--out", required=True, help="the digest file to write")
    parser.add_argument("--item-cap", type=int, default=ITEM_CAP)
    parser.add_argument("--budget", type=int, default=BUDGET)
    args = parser.parse_args(argv)
    try:
        out = build(Path(args.session), args.terms, args.item_cap, args.budget)
    except TermsMissing as exc:
        sys.stdout.write(json.dumps({"ok": False, "code": "terms",
                                     "line": f"Refused: {exc}. Nothing was written; a digest that leaves this machine "
                                             "needs the local term list."}) + "\n")
        return 2
    except OSError as exc:
        sys.stdout.write(json.dumps({"ok": False, "code": "file", "line": str(exc)}) + "\n")
        return 2
    Path(args.out).write_text(out["text"], encoding="utf-8")
    if out["term_problems"]:
        # 1.230.0: one stderr line; the digest is still written.
        lines = ", ".join(str(n) for n in out["term_problems"])
        sys.stderr.write(f"Warning: term list line{'s' if len(out['term_problems']) > 1 else ''} {lines} "
                         "has `=>` with an empty side and was skipped; names there are not scrubbed.\n")
    ratio = round(out["size"] / max(out["digest_size"], 1), 1)
    sys.stdout.write(json.dumps({"ok": True, "out": args.out, "counts": out["counts"], "session_bytes": out["size"],
                                 "digest_bytes": out["digest_size"], "ratio": ratio}, indent=2) + "\n")
    return 0


# The report ----------------------------------------------------------------------------------------------------


KNOWN_ROW = re.compile(r"^\|\s*(K\d+)\s*\|(.*)\|\s*$")
QUESTIONS = 10


def known_items(text: str) -> dict:
    """{id: {description, release, state}} from the known-and-queued table."""
    out = {}
    for line in (text or "").splitlines():
        match = KNOWN_ROW.match(line.strip())
        if not match:
            continue
        cells = [cell.strip() for cell in match.group(2).split("|")]
        cells += [""] * 3
        out[match.group(1)] = {"description": cells[0], "release": cells[1], "state": cells[2]}
    return out


def mark(findings: list[dict], known: dict) -> list[dict]:
    rows = []
    for item in findings:
        row = dict(item)
        ref = str(row.get("known") or "").strip() or None
        if row.get("regression"):
            row["status"] = "new (regression" + (f" of {ref})" if ref else ")")
            row["queue"] = True
        elif ref and ref in known:
            row["status"] = f"known ({ref}, {known[ref]['release'] or 'todo'}, {known[ref]['state'] or 'queued'})"
            row["queue"] = False
        elif ref:
            row["status"] = f"new (no {ref} in the known list)"
            row["queue"] = True
        else:
            row["status"] = "new"
            row["queue"] = True
        rows.append(row)
    return rows


def escalate_line(rows: list[dict]) -> str:
    hits = [row for row in rows if row["queue"] and (row.get("regression") or row.get("severity") == "high")]
    if hits:
        which = ", ".join(f"Q{row.get('question')}" for row in hits)
        return f"Escalate: yes. {len(hits)} new high or regression finding{'s' if len(hits) != 1 else ''} ({which})."
    new = sum(1 for row in rows if row["queue"])
    return f"Escalate: no. {new} new finding{'s' if new != 1 else ''} to consider, none high, no regression."


def report_render(data: dict, rows: list[dict]) -> str:
    lines = ["# Session review", "", f"Digest: {data.get('session') or 'unnamed'}", ""]
    answered = sorted({int(row.get("question") or 0) for row in rows})
    lines.append(f"Questions with a finding: {', '.join(f'Q{n}' for n in answered) or 'none'} of {QUESTIONS}.")
    lines += ["", "| Q | Finding | Evidence | Severity | Status |", "| --- | --- | --- | --- | --- |"]
    for row in rows:
        evidence = ", ".join(row.get("evidence") or []) or "none"
        summary = str(row.get("summary") or "").replace("|", "/").strip()
        lines.append(f"| Q{row.get('question')} | {summary} | {evidence} | {row.get('severity') or 'low'} | {row['status']} |")
    if not rows:
        lines.append("| - | No findings. | - | - | - |")
    lines += ["", escalate_line(rows), ""]
    lines.append("On escalation, read this report and the flagged digest items first; read the full session only "
                 "when the cause cannot be found from those.")
    return "\n".join(lines) + "\n"


def report_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Session review report (maintainer, 1.221.0)")
    parser.add_argument("--findings", required=True)
    parser.add_argument("--known", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.findings).read_text(encoding="utf-8"))
        known = known_items(Path(args.known).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        sys.stdout.write(json.dumps({"ok": False, "line": f"input is not usable: {exc}"}) + "\n")
        return 2
    rows = mark(data.get("findings") or [], known)
    text = report_render(data, rows)
    Path(args.out).write_text(text, encoding="utf-8")
    sys.stdout.write(json.dumps({"ok": True, "out": args.out, "known": sum(1 for r in rows if not r["queue"]),
                                 "new": sum(1 for r in rows if r["queue"]), "escalate": escalate_line(rows)},
                                indent=2) + "\n")
    return 0


# The review checklist ----------------------------------------------------------------------------------------------

CHECKLIST = """## The checklist

Answer each question, every time, in this order. A question with nothing to report is `none`. Grow this list only by adding a numbered item at the end.

1. **Stale waits.** Did an ending keep a wait, stop or merge step that the run state or the host had already moved past?
2. **Wrong next step.** Did a Run next or Next name a step the routes or the run state did not support?
3. **Missing end writes.** Did a run end without writing what it should at the source (a `Synced at` line, a verify row, a tick, a PR note), or without saying it in a `Written:` line?
4. **Rebase advice.** Did any text or command advise or run a rebase?
5. **Hand-edit endings.** Did an ending tell the user to edit a spec file by hand instead of offering to write it?
6. **Wasted turns and token dumps.** Were turns spent re-running the same call, or was a large output (a `--full` dump, a path list) pasted into the chat?
7. **Script usage errors.** Did a kit script fail on a missing or wrong argument, or a usage error?
8. **Scripts that disagree.** Did two kit scripts give answers that contradict each other in the same run?
9. **Push and sync failures.** Was a push rejected, or a sync left the specs repo behind or diverged?
10. **Skipped cards or drafts.** Was a confirm card, an exact-text preview or a draft skipped before a write or a post?

## Findings

One finding per real problem: `question`, a one-line `summary`, the `evidence` ids, `severity` (`high` when the user was misled or work was lost, `medium` when time was lost, `low` otherwise), `known` (the matching `K#` from `known-and-queued.md`, or null) and `regression` (true when a known item marked fixed happened again). A finding that matches a known item is marked known by the script and is not recommended for queueing again. A regression is a new finding.

## Escalation

When the report says `Escalate: yes`, the next look reads the report and the flagged digest items first. The full session is a last resort, only when the cause cannot be found from those.

## Rules

- Never read anything but the digest, this checklist and `known-and-queued.md`.
- Quote the digest only by item id and short excerpt; it is already anonymised, and nothing new is added to it.
- Never write to `known-and-queued.md`; the maintainer updates it.
"""


def checklist_main(argv: list[str] | None = None) -> int:
    if argv:
        print("checklist takes no options.", file=sys.stderr)
        return 2
    sys.stdout.write(CHECKLIST)
    return 0


SUBWORDS = {"digest": digest_main, "report": report_main, "checklist": checklist_main}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in SUBWORDS:
        return SUBWORDS[argv[0]](argv[1:])
    if "--findings" in argv:
        return report_main(argv)
    if "--session" in argv:
        return digest_main(argv)
    print("Say digest, checklist or report: " + __doc__.split("Three sub-words, in this order:", 1)[1]
          .split("With no sub-word", 1)[0].rstrip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
