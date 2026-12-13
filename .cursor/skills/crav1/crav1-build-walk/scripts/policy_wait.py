#!/usr/bin/env python3
"""Wait for a pull request's required build before the walk's merge card (1.224.0).

    policy_wait.py wait --pr <n-or-url> [--repo <code checkout>]
        [--limit <minutes>] [--interval <seconds>] [--call-seconds <seconds>]
        [--until <ISO time>] [--root <spec folder> --branch <branch>]
        [--state-json <file>] [--from-json <file>]

At the merge step a required Build policy run (Azure DevOps) or a required
check (GitHub) can still be queued or running. The walk used to stop there
with "run the same command again". This script waits for it instead, so the
model never polls the host itself: it reads the pull request's required
builds every `--interval` seconds (30 to 60, default 45) until each one has
passed or one has failed, for at most `--limit` minutes (default 20).

One call blocks for at most `--call-seconds` (default 540, under a
10-minute tool limit). When that is up before the limit, the answer is
`waiting` with `again`: the same command with `--until <deadline>`. Run it
as is; it waits on to the same deadline.

`state` is one of:
- `passed`: every required build passed. `next: merge-card`.
- `none`: no required build is queued, running or failed. `next: merge-card`
  (the merge step still checks everything else).
- `failed`: a required build failed; `url` is its run link. `next: stop`.
- `timeout`: still queued or running at the limit. `next: run-again`.
- `unknown`: the host could not be read. `next: run-again`.
- `waiting`: this call's time is up before the limit. `next: wait-again`.

With `--root` and `--branch` (or `--state-json`, the same state
`build_walk.py next --json` reads) the answer has `ending`: the walk's
merge-step ending with the result as its Waiting line, for `stop` and
`run-again`. Print it as is.

Read-only. Azure DevOps: `az repos pr policy list`, and `az rest --method get`
through skill crav1-merge-pr's `pipeline_run.py` only when a build's name is
missing. GitHub: `gh pr checks --required`. It never queues, re-runs,
cancels, approves or merges anything, and never prints a token. A pipeline is
named by its name first, numbers in parentheses (1.221.0). `--from-json`
reads a fixture of host answers instead of calling a host (tests); the clock
then moves on by the interval with no real wait. JSON on stdout. Exit 0 for
every answer, 2 for a usage error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

DEFAULT_LIMIT_MINUTES = 20
DEFAULT_INTERVAL = 45
MIN_INTERVAL, MAX_INTERVAL = 30, 60
DEFAULT_CALL_SECONDS = 540
READ_TIMEOUT = 60

NEXT = {"passed": "merge-card", "none": "merge-card", "failed": "stop",
        "timeout": "run-again", "unknown": "run-again", "waiting": "wait-again"}

UNREAD = {"cli-missing": "{tool} is not installed", "az-missing": "{tool} is not installed",
          "not-signed-in": "{tool} has no login", "no-login": "{tool} has no login",
          "timeout": "{tool} gave no answer", "extension-missing": "the azure-devops extension for az is missing"}


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


def _load(folder: str, filename: str):
    path = Path(__file__).resolve().parents[2] / folder / "scripts" / filename
    spec = importlib.util.spec_from_file_location(filename[:-3] + "_policy_wait", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pr_common():
    return _load("crav1-open-pr", "pr_common.py")


def pipeline_run():
    return _load("crav1-merge-pr", "pipeline_run.py")


def build_walk():
    return _load("crav1-build-walk", "build_walk.py")


def emit(payload: dict, status: int = 0) -> int:
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return status


# ---------- one read of the required builds ----------

def azure_builds(policies: list, org: str | None = None, project: str | None = None, namer=None) -> list[dict]:
    """The enabled, blocking Build policies of an `az repos pr policy list` answer, one row each."""
    rows = []
    for item in policies or []:
        config = item.get("configuration") or {}
        kind = ((config.get("type") or {}).get("displayName") or "").strip().casefold()
        if kind != "build" or config.get("isEnabled") is False or not config.get("isBlocking"):
            continue
        status = (item.get("status") or "").strip().casefold()
        if status == "notapplicable":
            continue
        context = item.get("context") or {}
        settings = config.get("settings") or {}
        run = context.get("buildId")
        pipeline = context.get("buildDefinitionId") or settings.get("buildDefinitionId")
        name = context.get("buildDefinitionName") or settings.get("displayName")
        if not name and run and namer is not None:
            name = namer(run)
        state = {"approved": "passed", "rejected": "failed", "broken": "failed"}.get(status, "pending")
        if state == "pending" and context.get("isExpired"):
            state = "expired"
        url = None
        if run and org and project:
            url = f"{org.rstrip('/')}/{project}/_build/results?buildId={run}"
        rows.append({"name": name, "pipeline": pipeline, "run": run, "state": state,
                     "host_state": status or "unknown", "url": url})
    return rows


RUN_IN_LINK = re.compile(r"/actions/runs/(\d+)")


def github_builds(checks: list) -> list[dict]:
    """The rows of `gh pr checks --required --json name,state,bucket,link,workflow`."""
    rows = []
    for item in checks or []:
        bucket = (item.get("bucket") or "").strip().casefold()
        if bucket == "skipping":
            continue
        state = {"pass": "passed", "fail": "failed", "cancel": "failed"}.get(bucket, "pending")
        link = item.get("link") or None
        found = RUN_IN_LINK.search(link or "")
        rows.append({"name": item.get("workflow") or item.get("name"), "pipeline": None,
                     "run": found.group(1) if found else None, "check": item.get("name"),
                     "state": state, "host_state": (item.get("state") or bucket or "unknown").lower(), "url": link})
    return rows


class Host:
    """Reads the required builds of one pull request, or answers from a fixture."""

    def __init__(self, ref: str, repo: str | None = None, fixture: str | None = None):
        self.ref_text = ref
        self.repo = repo
        self.reads = 0
        self.fixture = json.loads(Path(fixture).read_text(encoding="utf-8")) if fixture else None
        if self.fixture is not None:
            self.host = self.fixture.get("host") or "azure"
            self.number = self.fixture.get("number") or _number(ref)
            self.org = self.fixture.get("org")
            self.project = self.fixture.get("project")
            self.problem = None
            return
        pc = pr_common()
        self.pc = pc
        parsed = pc.parse_ref(ref, pc._remote_url(repo))
        self.problem = None if parsed.get("status") == "ok" else (parsed.get("line") or "the pull request was not found")
        self.host = parsed.get("host")
        self.number = parsed.get("number") or _number(ref)
        self.org = pc.azure_org(parsed, repo) if self.host == "azure" and not self.problem else None
        self.project = parsed.get("project")
        if self.host not in ("azure", "github") and not self.problem:
            self.problem = "the pull request's host is not Azure DevOps or GitHub"

    @property
    def tool(self) -> str:
        return {"github": "gh", "azure": "az"}.get(self.host or "", "the host CLI")

    def read(self) -> dict:
        """{"builds": [...]} or {"error": "<why>"}; {"builds": []} when none are required."""
        index = self.reads
        self.reads += 1
        if self.problem:
            return {"error": self.problem}
        if self.fixture is not None:
            polls = self.fixture.get("polls") or [[]]
            answer = polls[min(index, len(polls) - 1)]
            if isinstance(answer, dict) and answer.get("_error"):
                code = answer["_error"]
                return {"error": UNREAD.get(code, "the host could not be read").format(tool=self.tool)}
            if self.host == "github":
                return {"builds": github_builds(answer)}
            names = self.fixture.get("names") or {}
            return {"builds": azure_builds(answer, self.org, self.project,
                                           namer=lambda run: names.get(str(run)))}
        if self.host == "github":
            return self._read_github()
        return self._read_azure()

    def _read_azure(self) -> dict:
        args = ["repos", "pr", "policy", "list", "--id", str(self.number), "--detect", "false", "--output", "json"]
        if self.org:
            args += ["--organization", self.org]
        out, code, detail = self.pc._host_call("azure", args, self.repo, READ_TIMEOUT)
        if code:
            return {"error": UNREAD.get(code, "the host could not be read: " + (detail or code)).format(tool="az")}
        try:
            policies = json.loads(out)
        except json.JSONDecodeError:
            return {"error": "az gave an answer that is not JSON"}
        return {"builds": azure_builds(policies, self.org, self.project, namer=self._name_of)}

    def _name_of(self, run) -> str | None:
        """A build's pipeline name from the host, read-only, when the policy did not carry it."""
        if not (self.org and self.project):
            return None
        try:
            pr = pipeline_run()
            target = pr.azure_target(None, org=self.org, project=self.project)
            got = pr._rest(pr.Az(), target, f"build/builds/{run}")
            if pr._unread(got) or not isinstance(got, dict):
                return None
            return (got.get("definition") or {}).get("name")
        except Exception:  # noqa: BLE001 - a name not read is said as such
            return None

    def _read_github(self) -> dict:
        pc = self.pc
        exe = pc._host_cli("github")
        if not exe:
            return {"error": "gh is not installed"}
        args = [exe, "pr", "checks", str(self.number), "--required", "--json", "name,state,bucket,link,workflow"]
        try:
            proc = pc._bounded_run(args, READ_TIMEOUT, cwd=self.repo, capture_output=True,
                                   stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                                   check=False, env=pc._host_env("github"))
        except subprocess.TimeoutExpired:
            return {"error": "gh gave no answer"}
        except (OSError, subprocess.SubprocessError):
            return {"error": "gh could not be run"}
        text = (proc.stdout or "").strip()
        # gh pr checks exits 8 while checks are pending and 1 when one failed;
        # the JSON is on stdout either way.
        if text:
            try:
                return {"builds": github_builds(json.loads(text))}
            except json.JSONDecodeError:
                return {"error": "gh gave an answer that is not JSON"}
        if "no required checks" in (proc.stderr or "").lower() or "no checks reported" in (proc.stderr or "").lower():
            return {"builds": []}
        code = pc.classify_host_error(proc.stderr)
        return {"error": UNREAD.get(code, "the host could not be read").format(tool="gh")}


def _number(ref) -> int | None:
    found = re.search(r"(\d+)\D*$", str(ref or ""))
    return int(found.group(1)) if found else None


# ---------- the words ----------

def label(row: dict) -> str:
    """`contoso-ci (pipeline 6, run 4512)`: the name first, numbers in parentheses (1.221.0)."""
    return pipeline_run().pipeline_label(row.get("name"), row.get("pipeline"), row.get("run"))


def _labels(rows: list[dict]) -> str:
    names = [label(row) for row in rows]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _minutes(seconds: float) -> str:
    whole = max(1, int(round(seconds / 60)))
    return f"{whole} minute" + ("" if whole == 1 else "s")


def verdict(builds: list[dict]) -> str:
    """passed, failed, pending, expired or none for one read."""
    if not builds:
        return "none"
    if any(row["state"] == "failed" for row in builds):
        return "failed"
    if any(row["state"] == "pending" for row in builds):
        return "pending"
    if any(row["state"] == "expired" for row in builds):
        return "expired"
    return "passed"


def result_line(state: str, builds: list[dict], pr, limit_seconds: float = 0, waited: float = 0,
                problem: str | None = None) -> str:
    named = f"pull request {pr}" if pr else "the pull request"
    if state == "unknown":
        return f"The required build for {named} could not be read: {problem or 'the host could not be read'}."
    if state == "none":
        return f"No required build is queued, running or failed for {named}."
    if state == "failed":
        row = next(row for row in builds if row["state"] == "failed")
        # The link goes last with no full stop after it, so it opens as is.
        link = f" Run: {row['url']}" if row.get("url") else ""
        return f"{label(row)} for {named} failed.{link}"
    if state == "passed":
        return f"{_labels(builds)} for {named} passed."
    held = [row for row in builds if row["state"] in ("pending", "expired")] or builds
    be = "is" if len(held) == 1 else "are"
    if state == "expired":
        return (f"{_labels(held)} for {named} {be} expired and not queued again; "
                "queue it again on the pull request's page.")
    if state == "timeout":
        return f"{_labels(held)} for {named} {be} still running after {_minutes(limit_seconds)}."
    return f"{_labels(held)} for {named} {be} still running after {_minutes(waited)}; the wait goes on."


# ---------- the wait ----------

def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _epoch(text: str | None) -> float | None:
    if not text:
        return None
    try:
        when = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.timestamp()


def clamp_interval(seconds) -> float:
    try:
        value = float(seconds)
    except (TypeError, ValueError):
        value = DEFAULT_INTERVAL
    return min(MAX_INTERVAL, max(MIN_INTERVAL, value))


def wait(host: Host, limit_minutes: float = DEFAULT_LIMIT_MINUTES, interval: float = DEFAULT_INTERVAL,
         call_seconds: float = DEFAULT_CALL_SECONDS, until: float | None = None, clock=time.time,
         sleep=time.sleep) -> dict:
    """Read until every required build passed or one failed, the limit, or this call's time is up."""
    interval = clamp_interval(interval)
    start = clock()
    limit_seconds = max(60.0, float(limit_minutes) * 60)
    deadline = until if until is not None else start + limit_seconds
    call_end = min(deadline, start + max(interval, float(call_seconds)))
    builds: list[dict] = []
    while True:
        got = host.read()
        if got.get("error"):
            state, problem = "unknown", got["error"]
            break
        builds, problem = got["builds"], None
        state = verdict(builds)
        if state in ("passed", "failed", "none", "expired"):
            break
        now = clock()
        if now + interval > deadline:
            state = "timeout"
            break
        if now + interval > call_end:
            state = "waiting"
            break
        sleep(interval)
    waited = clock() - start
    shown = "unknown" if state == "expired" else state
    out = {
        "ok": True, "state": shown, "host": host.host, "pr": host.number,
        "line": result_line(state, builds, host.number, limit_seconds, waited, problem),
        "builds": [dict(row, label=label(row)) for row in builds],
        "reads": host.reads, "waited_seconds": int(waited), "until": _iso(deadline),
        "next": NEXT[shown],
    }
    if state == "expired":
        out["expired"] = True
    if state == "failed":
        out["url"] = next((row.get("url") for row in builds if row["state"] == "failed"), None)
    return out


def again_command(args: argparse.Namespace, until: str) -> str:
    """The same command, waiting on to the same deadline."""
    parts = ["<interpreter> -X utf8 scripts/policy_wait.py wait", f"--pr {args.pr}"]
    for flag, value in (("--repo", args.repo), ("--root", args.root), ("--branch", args.branch),
                        ("--state-json", args.state_json)):
        if value:
            parts.append(f'{flag} "{value}"' if " " in str(value) else f"{flag} {value}")
    if args.limit != DEFAULT_LIMIT_MINUTES:
        parts.append(f"--limit {args.limit:g}")
    if args.interval != DEFAULT_INTERVAL:
        parts.append(f"--interval {int(args.interval)}")
    if args.call_seconds != DEFAULT_CALL_SECONDS:
        parts.append(f"--call-seconds {int(args.call_seconds)}")
    parts.append(f"--until {until}")
    return " ".join(parts)


# ---------- what the walk does next ----------

def walk_step(result: dict, state: dict | None = None) -> dict:
    """The walk's next move for one wait result (1.224.0).

    passed or none: the merge card. failed: stop, the failure and its link
    as the Waiting line, no merge. timeout or unknown: today's ending, the
    same command again, with the result as the Waiting line. `state` is the
    walk state `build_walk.py next --json` reads; with it, `ending` is the
    walk's own merge-step ending.
    """
    move = result.get("next") or NEXT.get(result.get("state") or "", "run-again")
    step = {"next": move, "merge": move == "merge-card"}
    line = result.get("line") or ""
    if move == "merge-card":
        step["say"] = line
        return step
    if move == "wait-again":
        return step
    if move == "stop":
        step["waiting"] = f"Waiting: a passing build; nothing was merged. {line}"
        step["lead"] = "Stopped before the merge: the required build failed."
    else:
        step["waiting"] = f"Waiting: {line} Run the same command again to check it."
    if state is not None:
        bw = build_walk()
        walk = bw.prepare_state(dict(state, waiting=step["waiting"]))
        if not walk.get("phase"):
            walk["phase"] = bw.current_phase(walk)
        answer = bw.next_for(walk)
        ending = answer.get("ending") or ""
        if move == "stop":
            # The merge comes back only after a fixed build passes.
            ending = re.sub(r"^Merge (PR \S+|the pull request) for ", r"Once a fixed build passes, merge \1 for ",
                            ending, count=1, flags=re.M)
        step["ending"] = ending
        step["command"] = answer.get("command")
        if move == "run-again":
            step["lead"] = answer.get("lead")
    return step


def walk_state(args: argparse.Namespace) -> dict | None:
    if args.state_json:
        return json.loads(Path(args.state_json).read_text(encoding="utf-8"))
    if args.root and args.branch:
        bw = build_walk()
        return bw.state_from_files(Path(args.root), args.branch, None, None, None)
    return None


def cmd_wait(args: argparse.Namespace) -> int:
    until = _epoch(args.until) if args.until else None
    if args.until and until is None:
        return emit({"ok": False, "error": "until", "line": "--until is an ISO time, for example 2026-12-04T10:20:00Z."}, 2)
    host = Host(args.pr, args.repo, args.from_json)
    if host.fixture is not None:
        # Tests: no real wait; the clock moves on by each sleep.
        moment = {"now": _epoch(host.fixture.get("now")) or 1_800_000_000.0}

        def clock():
            return moment["now"]

        def sleep(seconds):
            moment["now"] += seconds
        result = wait(host, args.limit, args.interval, args.call_seconds, until, clock, sleep)
    else:
        result = wait(host, args.limit, args.interval, args.call_seconds, until)
    if result["next"] == "wait-again":
        result["again"] = again_command(args, result["until"])
    try:
        state = walk_state(args)
    except (OSError, ValueError) as exc:
        state = None
        result["state_error"] = str(exc)
    result["walk"] = walk_step(result, state)
    return emit(result)


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    w = sub.add_parser("wait", help="wait for the pull request's required build, then say passed, failed or still running")
    w.add_argument("--pr", required=True, help="The pull request number or URL.")
    w.add_argument("--repo", help="The code checkout whose remote the pull request is on.")
    w.add_argument("--limit", type=float, default=DEFAULT_LIMIT_MINUTES, help="Minutes to wait in all (default 20).")
    w.add_argument("--interval", type=float, default=DEFAULT_INTERVAL, help="Seconds between reads, 30 to 60 (default 45).")
    w.add_argument("--call-seconds", type=float, default=DEFAULT_CALL_SECONDS,
                   help="Seconds this one call may block (default 540, under a 10-minute tool limit).")
    w.add_argument("--until", help="The deadline from an earlier call's `until`; waits on to it.")
    w.add_argument("--root", help="The spec folder, for the walk's ending.")
    w.add_argument("--branch", help="The work branch, for the walk's ending.")
    w.add_argument("--state-json", help="A walk state file, as build_walk.py next --json reads.")
    w.add_argument("--from-json", help="Host answers from a fixture file (tests).")
    w.set_defaults(func=cmd_wait)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0) if exc.code in (0, None) else 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
