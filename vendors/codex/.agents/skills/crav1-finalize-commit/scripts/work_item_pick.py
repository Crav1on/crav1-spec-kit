#!/usr/bin/env python3
"""Pick the work-item mention for a commit (1.193.0): one line, or one question card when unclear.

Reads docs/specs/<slug>/work-item.md as branches/message-only/references/work-item-mention.md says and
counts Feature lines only. With several Feature lines and no label that matches a named slice, it
returns status `ask` with at most 4 options (the last is `No mention`) plus a typed Other. It never
reads git log or an earlier commit. commit-now asks this too; a headless run ends as `copy`.

1.218.0: the mention follows the chain Task -> Feature -> Spec. `--task T3` names the task the
commit implements. Its Feature is the one Feature line whose label is the heading the task sits
under in tasks.md (`--tasks`, default next to work-item.md), or the spec's only Feature line.
The Feature is mentioned on every commit; the task's own work item (`Work item: <id> — task: T3`)
is added after it when the task has one. It asks only when the chain is ambiguous (several
Feature lines, none matched), and a `--progress <build-progress file>` keeps the run's answer:
`--remember <id or none> --progress <file> --yes` writes `Work item answer: <id>` once, and the
next pick in that run reads it instead of asking again. 1.220.0: with `--task` (or `--slice`) in
the same call it saves the answer and returns the pick that uses it; an `ask` result carries
`remember_command`, the one command to run with the user's answer. `--host azure|github` adds the `text`.

  work_item_pick.py --file docs/specs/<slug>/work-item.md [--slice <name>]... [--task T3]...
      [--tasks docs/specs/<slug>/tasks.md] [--progress <file>] [--host azure|github] [--repo <git dir>]
  work_item_pick.py --file docs/specs/<slug>/work-item.md --remember <id|none> --progress <file> --yes

1.221.0: `--repo <git dir>` takes the prefix from that repo's remotes, so a
specs-repo commit uses the specs repo's own style. A full token in
work-item.md is used as written; a bare id with no one host gets no mention,
never a guessed `#N`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()

LINE_RE = re.compile(r"^\s*(?:work item:\s*)?(?P<id>AB#\d+|#\d+|\d+)(?:\s+(?:—|-)\s+(?P<label>.*?))?\s*$", re.I)
HOME_RE = re.compile(r"\s*\(ADO: [^)]*\)\s*$")
TASK_RE = re.compile(r"^task:\s*T\d+", re.I)
TASK_ID_RE = re.compile(r"^task:\s*(T\d+)\b", re.I)
TASK_ROW_RE = re.compile(r"^\s*- \[[ xX]\] (T\d+)\b")
ANSWER_RE = re.compile(r"^Work item answer:\s*(\S+)\s*$", re.M)
MAX_OPTIONS = 4


def _lines(text: str):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    for raw in text.splitlines():
        line = HOME_RE.sub("", raw).strip()
        if not line:
            continue
        if not line.lower().startswith("work item:") and not line.startswith(("AB#", "#")):
            continue
        m = LINE_RE.match(line)
        if m:
            yield m.group("id"), (m.group("label") or "").strip()


def feature_lines(text: str) -> list[dict]:
    return [{"id": wid, "label": label} for wid, label in _lines(text) if not TASK_RE.match(label)]


def task_lines(text: str) -> dict[str, str]:
    """{T3: id} from `Work item: <id> — task: T3 ...` lines (the push-tasks branch writes them)."""
    out: dict[str, str] = {}
    for wid, label in _lines(text):
        m = TASK_ID_RE.match(label)
        if m:
            out[f"T{int(m.group(1)[1:])}"] = wid
    return out


def task_headings(tasks_md: str) -> dict[str, str]:
    """{T3: the heading it sits under} in tasks.md. The top `#` title is not a heading here."""
    out: dict[str, str] = {}
    heading = ""
    for line in (tasks_md or "").splitlines():
        if re.match(r"^#{2,6}\s+", line):
            heading = re.sub(r"^#{2,6}\s+", "", line).strip()
            continue
        m = TASK_ROW_RE.match(line)
        if m:
            out[f"T{int(m.group(1)[1:])}"] = heading
    return out


def remembered(progress_text: str | None) -> str | None:
    m = ANSWER_RE.search(progress_text or "")
    return m.group(1) if m else None


def _token(wid: str, host: str | None) -> str | None:
    if wid.startswith(("AB#", "#")):
        return wid
    if host == "azure":
        return f"#{wid}"
    if host == "github":
        return f"AB#{wid}"
    return None


AZURE_REMOTE = re.compile(r"(?:^|[@/.])(?:dev\.azure\.com|[\w-]+\.visualstudio\.com)(?:[:/]|$)", re.I)
GITHUB_REMOTE = re.compile(r"(?:^|[@/])github\.com(?:[:/]|$)", re.I)


def repo_host(repo) -> str | None:
    """`azure` or `github` from the repo's fetch remotes, as the Remote prefix table says (1.221.0).

    Mixed hosts, another host, or no remote: None, so a bare id gets no
    mention rather than a guessed `#N`.
    """
    if repo is None:
        return None
    import subprocess

    try:
        proc = subprocess.run(["git", "-C", str(repo), "remote", "-v"], capture_output=True, text=True,
                              check=False, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    hosts = set()
    for line in (proc.stdout or "").splitlines():
        parts = line.split()
        if len(parts) < 3 or parts[2] != "(fetch)":
            continue
        url = parts[1]
        hosts.add("azure" if AZURE_REMOTE.search(url) else "github" if GITHUB_REMOTE.search(url) else "other")
    return hosts.pop() if len(hosts) == 1 and hosts != {"other"} else None


def mention_for(spec_dir, repo=None, tasks: list[str] | None = None, answer: str | None = None) -> dict:
    """The work-item mention for a commit in the specs repo (1.221.0).

    The style comes from work-item.md: a full token (`AB#52`, `#52`) is used
    as written. A bare id takes its prefix from the committing repo's
    remotes (`#52` on Azure Repos, `AB#52` on GitHub). Anything else is no
    mention: never a guessed bare `#N`, never one copied from git log.
    """
    spec_dir = Path(spec_dir)
    path = spec_dir / "work-item.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not text:
        return {"text": None, "why": "no work-item.md"}
    tasks_path = spec_dir / "tasks.md"
    tasks_md = tasks_path.read_text(encoding="utf-8") if tasks_path.is_file() else ""
    found = pick(text, [], tasks or [], tasks_md, answer)
    if found.get("status") == "none":
        # An older free-form file (`AB#2 Orders CI/CD`): one distinct full
        # token outside comments is the file's own style, so it is used.
        tokens = set(re.findall(r"(?<![\w#])AB#\d+\b", re.sub(r"<!--.*?-->", "", text, flags=re.S)))
        if len(tokens) == 1:
            return {"text": tokens.pop(), "host": None, "from": "the one full token in work-item.md"}
    if found.get("status") != "one":
        return {"text": None, "why": "ask" if found.get("status") == "ask" else "no usable line"}
    host = repo_host(repo if repo is not None else spec_dir)
    ids = [found["mention"]["id"]] + [item["id"] for item in found.get("task_mentions") or []]
    tokens = [tok for tok in (_token(wid, host) for wid in ids) if tok]
    if not tokens:
        return {"text": None, "why": "bare id and the repo's remotes do not name one host"}
    return {"text": " ".join(dict.fromkeys(tokens)), "host": host, "from": found.get("from")}


def _ask(lines: list[dict]) -> dict:
    shown = lines[: MAX_OPTIONS - 1]
    options = [f"{l['id']} - {l['label'] or 'no label'}" for l in shown] + ["No mention"]
    return {
        "status": "ask",
        "question": "Which work item should this commit mention?",
        "options": options,
        "other": "Type another recorded id or label" if len(lines) > len(shown) else "Type an id or label",
        "lines": len(lines),
        "never": "Do not copy a mention from git log or an earlier commit.",
        "headless": "copy",
        "remember": "After the answer, run --remember <id or none> --progress <file> --yes so this run asks once.",
    }


def pick(text: str, slices: list[str], tasks: list[str] | None = None, tasks_md: str = "",
         answer: str | None = None, host: str | None = None) -> dict:
    lines = feature_lines(text)
    tasks = [f"T{int(t.strip().lstrip('Tt'))}" for t in tasks or [] if t.strip().lstrip("Tt").isdigit()]
    own = task_lines(text)
    if not lines:
        out = {"status": "none", "lines": 0}
        if own and tasks:
            out["line"] = "work-item.md has task lines but no Feature line, so no mention was added."
        return out
    feature = None
    how = ""
    if len(lines) == 1:
        feature, how = lines[0], "the spec's only Feature"
    if feature is None:
        wanted = {s.strip().lower() for s in slices if s.strip()}
        hits = [l for l in lines if l["label"] and l["label"].lower() in wanted]
        if len(hits) == 1:
            feature, how = hits[0], "the slice label"
    if feature is None and tasks:
        # Task -> Feature: the heading each task sits under, matched to one Feature label.
        heads = task_headings(tasks_md)
        found = set()
        for task in tasks:
            heading = (heads.get(task) or "").casefold()
            match = [l for l in lines if l["label"] and l["label"].casefold() == heading]
            found.add(match[0]["id"] if len(match) == 1 else None)
        if len(found) == 1 and None not in found:
            fid = found.pop()
            feature, how = next(l for l in lines if l["id"] == fid), "the task's heading in tasks.md"
    if feature is None and answer:
        if answer.lower() == "none":
            return {"status": "none", "lines": len(lines), "from": "this run's earlier answer"}
        hit = [l for l in lines if l["id"] == answer or l["label"].casefold() == answer.casefold()]
        if len(hit) == 1:
            feature, how = hit[0], "this run's earlier answer"
    if feature is None:
        return _ask(lines)
    out = {"status": "one", "mention": feature, "from": how}
    extra = [{"task": t, "id": own[t]} for t in tasks if t in own]
    if extra:
        out["task_mentions"] = extra
    if host:
        tokens = [_token(feature["id"], host)] + [_token(item["id"], host) for item in extra]
        tokens = [tok for tok in tokens if tok]
        if tokens:
            out["text"] = " ".join(dict.fromkeys(tokens))
    return out


def remember(progress: Path, value: str) -> dict:
    """Write `Work item answer: <value>` in the progress file's header, once per run."""
    text = progress.read_text(encoding="utf-8") if progress.is_file() else ""
    # A card option (`52 - October billing`) or `No mention` keeps only the id, or none.
    first = (value or "").strip().split(" ", 1)[0]
    value = "none" if value.strip().lower() in ("none", "no mention") or not first else first
    line = f"Work item answer: {value}"
    if ANSWER_RE.search(text):
        new = ANSWER_RE.sub(line, text, count=1)
    else:
        # In the header: before the first step and before a `## Run` section.
        cuts = [at for at in (text.find("\n- Step:"), text.find("\n## Run")) if at >= 0]
        at = min(cuts) if cuts else len(text)
        head, rest = text[:at], text[at:]
        head = head.rstrip("\n") + ("\n" if head.strip() else "")
        new = head + line + "\n" + rest
    progress.parent.mkdir(parents=True, exist_ok=True)
    progress.write_text(new, encoding="utf-8")
    return {"status": "remembered", "value": value, "file": str(progress), "line": line}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", required=True)
    ap.add_argument("--slice", action="append", default=[], help="a milestone or slice this turn shows; repeatable")
    ap.add_argument("--task", action="append", default=[], help="a task this commit implements; repeatable")
    ap.add_argument("--tasks", help="tasks.md (default: next to work-item.md)")
    ap.add_argument("--progress", help="the run's build-progress file: reads and keeps the run's answer")
    ap.add_argument("--host", choices=("azure", "github"), help="adds the mention text with this host's prefix")
    ap.add_argument("--repo", help="the repo being committed (1.221.0): its remotes pick the prefix when --host is not given")
    ap.add_argument("--remember", help="the user's answer for this run: an id, a label, or none")
    ap.add_argument("--yes", action="store_true", help="with --remember: write it")
    a = ap.parse_args(argv)
    path = Path(a.file)
    if a.remember:
        if not a.progress:
            out = {"status": "error", "line": "--remember needs --progress <build-progress file>."}
        elif not a.yes:
            out = {"status": "needs-yes", "line": f"Would write `Work item answer: {a.remember}`. Add --yes."}
        else:
            out = remember(Path(a.progress), a.remember)
        if not (a.yes and a.progress and (a.task or a.slice)):
            json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
            sys.stdout.write("\n")
            return 0
        # 1.220.0 (F6): the answer is saved and the pick runs in the same
        # call, so the mention uses it now and the next task is not asked.
        saved = out
    else:
        saved = None
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    tasks_path = Path(a.tasks) if a.tasks else path.parent / "tasks.md"
    tasks_md = tasks_path.read_text(encoding="utf-8") if tasks_path.is_file() else ""
    progress = Path(a.progress) if a.progress else None
    answer = remembered(progress.read_text(encoding="utf-8")) if progress and progress.is_file() else None
    host = a.host or (repo_host(a.repo) if a.repo else None)
    out = pick(text, a.slice, a.task, tasks_md, answer, host) if text else {"status": "none", "lines": 0, "missing": True}
    if a.repo and not a.host and out.get("status") == "one" and "text" not in out:
        # 1.221.0: a full token in work-item.md stays as written; a bare id on
        # a repo whose remotes name no one host gets no mention, never `#N`.
        tokens = [tok for tok in [_token(out["mention"]["id"], None)]
                  + [_token(item["id"], None) for item in out.get("task_mentions") or []] if tok]
        if tokens:
            out["text"] = " ".join(dict.fromkeys(tokens))
        else:
            out["no_text"] = "The id has no prefix and the repo's remotes do not name one host, so no mention."
    if saved:
        out["remembered"] = saved
    if out.get("status") == "ask":
        # 1.220.0 (F6): one command saves the answer and picks again.
        tasks = " ".join(f"--task {t}" for t in a.task)
        where = a.progress or "<build-progress file>"
        out["remember_command"] = (f"work_item_pick.py --file {a.file} {tasks} --progress {where} "
                                   "--remember <id or none> --yes").replace("  ", " ")
        if not a.progress:
            out["remember"] = ("Pass --progress <build-progress file> with the answer so this run asks once; "
                               "without it the next commit asks again.")
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
