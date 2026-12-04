#!/usr/bin/env python3
"""Read-only Azure Pipelines run checks (1.218.0). One helper, several callers.

    pipeline_run.py started --root <specs repo> --commit <merge commit>
        [--pipeline <display name>] [--branch <target>] [--repo <repos.md name>]
        [--org <url> --project <name>] [--from-json <file>]
    pipeline_run.py watch --root <specs repo> --run <id> [--stop-on "<stage display name>"]
        [--polls N --interval S] [--repo <name>] [--org <url> --project <name>] [--from-json <file>]
    pipeline_run.py approvals --root <specs repo> --run <id> [--stage "<stage display name>"]
        [--environment <id>] [--repo <name>] [--org <url> --project <name>] [--from-json <file>]
    pipeline_run.py history --runs <run list JSON> [--commit <sha>] [--around <ISO time>]
        [--window <minutes>] [--pipeline <name>] [--branch <name>]

`history` (1.219.0, verify, fix-bug, and any skill reading pipeline or
workflow runs): a run list is never read from its first row. It filters by
the commit and/or by queue time around the event, sorts by queue time
explicitly, oldest first, and lists every match. It reads a list the caller
already fetched read-only, from Azure Pipelines or GitHub Actions.

`started` (after a merge, /crav1-merge-pr and verify): did a pipeline start a
run for the merge commit? Runs are matched by their source commit and sorted
by queue time here, never taken from the top row of a list whose order the
host does not promise. No matching run is `not-started` ("not started yet"),
and an unreadable host is `unknown`. Neither is a failed check: only a matched
run whose own result is `failed` is `failed`.

`watch`: the run's state and its stages. `--stop-on` names a stage by its
display name (the name the web page shows, matched without case); the watch
stops when that stage finishes, when a stage waits for an approval, or when
the run ends.

`approvals`: the preflight before any approval card. It reads the run's
pending approvals and the approvers each one lists, and the signed-in user.
A run's approver list is fixed when the stage is created, so a person added to
the environment later is not on it. When the user is not on the list it says
so plainly and offers no card. Approving stays the user's own yes, in the
host's page: this script never approves, rejects, queues, cancels or retries.

Read-only is enforced here: the only commands it runs are `az account show`
and `az rest --method get`. It uses the user's existing `az` login and never
prints, passes or asks for a token. Organization and project come from
docs/system/repos.md (`--repo`, or its one Azure DevOps row), or from
`--org/--project`; there is no `--detect`. `--from-json` reads a fixture file
instead of calling `az` (tests). JSON on stdout. Exit 0 for every answer,
2 only for a usage error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


AZURE_DEVOPS_RESOURCE = "499b84ac-1321-427f-aa17-267ca6975798"
API = "api-version=7.1"
# The only az shapes this script may run (read-only, 1.218.0).
ALLOWED = (("account", "show"), ("rest", "--method", "get"))
SECRET_WORDS = ("--pat", "--token", "authorization", "bearer", "azure_devops_ext_pat")


class ReadOnlyError(RuntimeError):
    """A command that is not on the read-only list."""


def emit(payload: dict, status: int = 0) -> int:
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return status


def short(sha: str | None) -> str:
    return (sha or "")[:7]


def _pr_common():
    path = Path(__file__).resolve().parents[2] / "crav1-open-pr" / "scripts" / "pr_common.py"
    spec = importlib.util.spec_from_file_location("crav1_pr_common_for_pipeline_run", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------- where: organization and project ----------

def azure_target(root: Path | None, repo: str | None = None, org: str | None = None,
                 project: str | None = None) -> dict:
    """{org, project} from --org/--project, else docs/system/repos.md. No --detect."""
    if org and project:
        org_url = org if org.startswith("http") else f"https://dev.azure.com/{org}"
        return {"ok": True, "org": org_url.rstrip("/"), "project": project, "from": "arguments"}
    rows = []
    if root is not None:
        pc = _pr_common()
        for row in pc._repos_table(Path(root)):
            info = pc.host_of(row["url"])
            if info.get("host") == "azure":
                rows.append({"name": row["name"], "org": info["org"], "project": info["project"]})
    if repo:
        rows = [row for row in rows if row["name"].casefold() == repo.casefold()]
    if len(rows) == 1:
        row = rows[0]
        return {"ok": True, "org": f"https://dev.azure.com/{row['org']}", "project": row["project"],
                "from": f"docs/system/repos.md ({row['name']})"}
    if not rows:
        line = ("No Azure DevOps repo row in docs/system/repos.md"
                + (f" named {repo}" if repo else "") + ". Pass --org and --project.")
        return {"ok": False, "error": "no-target", "line": line}
    names = ", ".join(row["name"] for row in rows)
    return {"ok": False, "error": "several-targets", "choices": [row["name"] for row in rows],
            "line": f"Several Azure DevOps repos in docs/system/repos.md ({names}). Pass --repo <name>."}


# ---------- the read-only az call ----------

def check_read_only(args: list[str]) -> None:
    """Raise ReadOnlyError unless args is `account show` or `rest --method get`."""
    lowered = [str(a).lower() for a in args]
    if not any(lowered[:len(shape)] == list(shape) for shape in ALLOWED):
        raise ReadOnlyError("pipeline_run.py runs only `az account show` and `az rest --method get`: "
                            + " ".join(args[:3]))
    if "--method" in lowered[3:] or "-m" in lowered:
        raise ReadOnlyError("one --method get only")
    if any(word in item for item in lowered for word in SECRET_WORDS):
        raise ReadOnlyError("a token never goes into a command")
    if lowered[:1] == ["rest"] and any(item in ("--body", "-b") for item in lowered):
        raise ReadOnlyError("a read has no body")


class Az:
    """Runs the allowed az reads, or answers them from a fixture file."""

    def __init__(self, fixture: str | None = None):
        self.fixture = json.loads(Path(fixture).read_text(encoding="utf-8")) if fixture else None
        self.calls: list[list[str]] = []
        self.polls = 0

    def run(self, args: list[str]):
        check_read_only(args)
        self.calls.append(list(args))
        if self.fixture is not None:
            return self._from_fixture(args)
        exe = shutil.which("az") or shutil.which("az.cmd")
        if not exe:
            return {"_error": "az-missing"}
        try:
            done = subprocess.run([exe, *args, "--output", "json"], capture_output=True, text=True,
                                  encoding="utf-8", timeout=60)
        except (OSError, subprocess.SubprocessError):
            return {"_error": "az-failed"}
        if done.returncode != 0:
            err = (done.stderr or "").lower()
            if "az login" in err or "not logged in" in err or "please run" in err:
                return {"_error": "no-login"}
            return {"_error": "az-failed", "_detail": (done.stderr or "").strip().splitlines()[-1:]}
        try:
            return json.loads(done.stdout or "null")
        except json.JSONDecodeError:
            return {"_error": "az-failed"}

    def _from_fixture(self, args: list[str]):
        fx = self.fixture
        if fx.get("_error"):
            return {"_error": fx["_error"]}
        if args[:2] == ["account", "show"]:
            return fx.get("account", {})
        url = args[args.index("--url") + 1] if "--url" in args else ""
        if "/timeline" in url:
            seq = fx.get("timelines")
            if seq:
                item = seq[min(self.polls, len(seq) - 1)]
                return item
            return fx.get("timeline", {"records": []})
        if "/_apis/build/definitions/" in url:
            return fx.get("definition", {})
        if "/_apis/build/builds/" in url:
            seq = fx.get("run_polls")
            if seq:
                return seq[min(self.polls, len(seq) - 1)]
            return fx.get("run", {})
        if "/_apis/build/builds" in url:
            return {"value": fx.get("runs", [])}
        if "/pipelines/approvals" in url:
            return {"value": fx.get("approvals", [])}
        if "/pipelines/checks/configurations" in url:
            return {"value": fx.get("checks", [])}
        return {}


def _rest(az: Az, target: dict, path: str):
    url = f"{target['org']}/{quote(target['project'])}/_apis/{path}"
    url += ("&" if "?" in url else "?") + API
    return az.run(["rest", "--method", "get", "--url", url, "--resource", AZURE_DEVOPS_RESOURCE])


def _unread(result) -> str | None:
    if isinstance(result, dict) and result.get("_error"):
        return {"az-missing": "az is not installed", "no-login": "az has no login"}.get(
            result["_error"], "the host could not be read")
    return None


# ---------- naming: the pipeline's name first, numbers in parentheses (1.221.0) ----------

def pipeline_label(name=None, pipeline_id=None, run=None) -> str:
    """`contoso-api-cd (pipeline 7, run 359)`, never a bare number (1.221.0).

    The name leads; the pipeline id and the run id follow in parentheses.
    When the host gave no name, the label says so instead of leading with a
    number: `pipeline name not read (pipeline 7, run 359)`.
    """
    numbers = []
    if pipeline_id not in (None, ""):
        numbers.append(f"pipeline {pipeline_id}")
    if run not in (None, ""):
        numbers.append(f"run {run}")
    inside = f" ({', '.join(numbers)})" if numbers else ""
    name = str(name or "").strip()
    if name:
        return name + inside
    return ("pipeline name not read" + inside) if numbers else "the pipeline"


def run_label(run: dict | None, run_id=None, name: str | None = None) -> str:
    """The label for one run from its own JSON: definition name and id, then the run id."""
    run = run or {}
    definition = run.get("definition") or run.get("pipeline") or {}
    if not isinstance(definition, dict):
        definition = {}
    return pipeline_label(definition.get("name") or name, definition.get("id"), run.get("id") or run_id)


def named_run(az: "Az", target: dict, run_id, run: dict | None = None) -> str:
    """Read the run (and its pipeline's name) from the host when only the id is known."""
    if run is None or not (run.get("definition") or {}).get("name"):
        got = _rest(az, target, f"build/builds/{run_id}")
        if not _unread(got) and isinstance(got, dict) and got:
            run = got
    definition = (run or {}).get("definition") or {}
    if definition.get("id") not in (None, "") and not definition.get("name"):
        found = _rest(az, target, f"build/definitions/{definition['id']}")
        if not _unread(found) and isinstance(found, dict) and found.get("name"):
            run = {**(run or {}), "definition": {**definition, "name": found["name"]}}
    return run_label(run, run_id)


# ---------- started: a run for the merge commit ----------

def _when(text: str | None) -> float:
    if not text:
        return 0.0
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _same_commit(a: str | None, b: str | None) -> bool:
    a, b = (a or "").lower(), (b or "").lower()
    return bool(a and b) and (a.startswith(b) or b.startswith(a)) and min(len(a), len(b)) >= 7


def match_runs(runs: list[dict], commit: str, pipeline: str | None = None) -> list[dict]:
    """Runs whose source commit is the merge commit, newest queue time first."""
    found = []
    for run in runs or []:
        name = ((run.get("definition") or {}).get("name") or run.get("pipeline") or "")
        if pipeline and name.casefold() != pipeline.casefold():
            continue
        if _same_commit(run.get("sourceVersion"), commit):
            found.append(run)
    return sorted(found, key=lambda run: _when(run.get("queueTime")), reverse=True)


def run_state(run: dict) -> str:
    status = (run.get("status") or "").lower()
    result = (run.get("result") or "").lower()
    if status == "completed":
        return {"succeeded": "succeeded", "partiallysucceeded": "partly succeeded",
                "failed": "failed", "canceled": "canceled"}.get(result, result or "completed")
    if status in ("notstarted", "postponed"):
        return "queued"
    return "running"


def started(az: Az, target: dict, commit: str, pipeline: str | None, branch: str | None) -> dict:
    query = "build/builds?queryOrder=queueTimeDescending&$top=50"
    if branch:
        query += "&branchName=" + quote(f"refs/heads/{branch}", safe="")
    result = _rest(az, target, query)
    where = f"the merge ({short(commit)})"
    who = f"Pipeline {pipeline}" if pipeline else "A pipeline"
    problem = _unread(result)
    if problem:
        return {"ok": True, "state": "unknown", "failed": False,
                "line": f"Pipeline run for {where}: unknown, {problem}. The merge stands."}
    runs = (result or {}).get("value") or []
    found = match_runs(runs, commit, pipeline)
    if not found:
        return {"ok": True, "state": "not-started", "failed": False, "runs_read": len(runs),
                "line": (f"{who} has not started a run for {where} yet, or it is not one this "
                         "pipeline triggers on. Not a failed check; look again in a few minutes.")}
    run = found[0]
    state = run_state(run)
    name = (run.get("definition") or {}).get("name") or pipeline or "pipeline"
    link = ((run.get("_links") or {}).get("web") or {}).get("href")
    # 1.221.0: the name first, numbers in parentheses.
    line = f"{run_label(run, name=pipeline)} for {where}: {state}."
    return {"ok": True, "state": state, "failed": state == "failed", "run": run.get("id"),
            "pipeline": name, "queued": run.get("queueTime"), "url": link, "line": line,
            "other_runs": len(found) - 1}


# ---------- history: never the first row (1.219.0) ----------

def _first(run: dict, *keys: str):
    for key in keys:
        value = run
        for part in key.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        if value not in (None, ""):
            return value
    return None


def normalize_run(run: dict) -> dict:
    """One run from Azure Pipelines (builds or runs list) or GitHub Actions, in one shape."""
    status = str(_first(run, "status", "state") or "").lower()
    result = str(_first(run, "result", "conclusion") or "").lower()
    if status == "completed":
        state = {"succeeded": "succeeded", "success": "succeeded", "partiallysucceeded": "partly succeeded",
                 "failed": "failed", "failure": "failed", "canceled": "canceled", "cancelled": "canceled",
                 "skipped": "skipped", "timed_out": "failed"}.get(result, result or "completed")
    elif status in ("notstarted", "postponed", "queued", "waiting", "pending", "requested"):
        state = "queued"
    elif status:
        state = "running"
    else:
        state = result or "unknown"
    branch = str(_first(run, "sourceBranch", "headBranch", "head_branch", "resources.repositories.self.refName") or "")
    return {
        "id": _first(run, "id", "databaseId", "runId", "run_id"),
        "number": _first(run, "buildNumber", "number", "run_number", "name"),
        "pipeline": _first(run, "definition.name", "pipeline.name", "workflowName", "workflow_name", "name"),
        "pipeline_id": _first(run, "definition.id", "pipeline.id", "workflowDatabaseId", "workflow_id"),
        "commit": _first(run, "sourceVersion", "headSha", "head_sha", "resources.repositories.self.version"),
        "branch": branch.removeprefix("refs/heads/"),
        "queued": _first(run, "queueTime", "createdDate", "createdAt", "created_at", "run_started_at", "startTime"),
        "event": _first(run, "reason", "event"),
        "state": state,
    }


def history(runs: list[dict], commit: str | None = None, around: str | None = None, window: float = 60.0,
            pipeline: str | None = None, branch: str | None = None) -> dict:
    """Every run that matches the event, sorted by queue time, oldest first.

    A run list is never read from its first row: the host's order is not
    the event's order, and the top row is often another commit's run. Runs
    are filtered by the commit and/or by queue time within `window` minutes
    of `around`, sorted explicitly, and all matches are listed.
    """
    if not commit and not around:
        return {"ok": False, "error": "filter",
                "line": "Name the commit (--commit) or the time of the event (--around). A run list is never read from its first row."}
    centre = _when(around) if around else None
    if around and not centre:
        return {"ok": False, "error": "around", "line": "--around is an ISO time, for example 2026-12-03T10:15:00Z."}
    rows = [normalize_run(run) for run in runs or [] if isinstance(run, dict)]
    found = []
    for row in rows:
        if commit and not _same_commit(str(row["commit"] or ""), commit):
            continue
        if centre is not None:
            at = _when(row["queued"])
            if not at or abs(at - centre) > window * 60:
                continue
        if pipeline and str(row["pipeline"] or "").casefold() != pipeline.casefold():
            continue
        if branch and row["branch"] != branch.removeprefix("refs/heads/"):
            continue
        found.append(row)
    found.sort(key=lambda row: (_when(row["queued"]), str(row["id"])))
    what = []
    if commit:
        what.append(f"commit {short(commit)}")
    if around:
        what.append(f"queued within {int(window)} minutes of {around}")
    if pipeline:
        what.append(f"pipeline {pipeline}")
    if branch:
        what.append(f"branch {branch}")
    first = rows[0] if rows else None
    first_matches = bool(first) and any(first is row for row in found)
    # 1.221.0: the pipeline's name first, its numbers in parentheses.
    listed = [f"{pipeline_label(row['pipeline'], row.get('pipeline_id'), row['id'] or row['number'])}, "
              f"commit {short(str(row['commit'] or '')) or 'unknown'}, queued {row['queued'] or 'unknown'}: {row['state']}"
              for row in found]
    line = (f"{len(found)} of {len(rows)} runs match {' and '.join(what)}, sorted by queue time, oldest first."
            if found else f"No run of {len(rows)} matches {' and '.join(what)}. Not a failed run: none was found.")
    return {"ok": True, "matches": found, "count": len(found), "read": len(rows), "listed": listed, "line": line,
            "first_row_matches": first_matches,
            "note": None if first_matches or not rows else "The list's first row is not one of these runs; it was not used."}


# ---------- watch: stages by display name ----------

def stages_of(timeline: dict) -> list[dict]:
    out = []
    records = (timeline or {}).get("records") or []
    waiting = {rec.get("parentId") for rec in records
               if (rec.get("type") or "").lower() == "checkpoint.approval"
               and (rec.get("state") or "").lower() in ("pending", "inprogress")}
    checkpoints = {rec.get("id"): rec.get("parentId") for rec in records
                   if (rec.get("type") or "").lower() == "checkpoint"}
    waiting_stages = {checkpoints.get(parent, parent) for parent in waiting}
    for rec in sorted(records, key=lambda r: r.get("order") or 0):
        if (rec.get("type") or "").lower() != "stage":
            continue
        state = (rec.get("state") or "").lower()
        result = (rec.get("result") or "").lower()
        word = result if state == "completed" else ("waiting for approval" if rec.get("id") in waiting_stages
                                                   else (state or "pending"))
        out.append({"name": rec.get("name") or rec.get("identifier") or "",
                    "identifier": rec.get("identifier") or "", "state": word})
    return out


def _same_stage(stage: dict, wanted: str) -> bool:
    want = " ".join((wanted or "").split()).casefold()
    return " ".join(stage.get("name", "").split()).casefold() == want


def watch_once(az: Az, target: dict, run_id: str, stop_on: str | None) -> dict:
    run = _rest(az, target, f"build/builds/{run_id}")
    problem = _unread(run)
    if problem:
        return {"ok": True, "state": "unknown", "stop": "unread",
                "line": f"{pipeline_label(None, None, run_id)}: unknown, {problem}."}
    timeline = _rest(az, target, f"build/builds/{run_id}/timeline")
    stages = stages_of(timeline if not _unread(timeline) else {})
    state = run_state(run or {})
    stop = None
    named = None
    if stop_on:
        named = next((stage for stage in stages if _same_stage(stage, stop_on)), None)
    if named and named["state"] not in ("pending", "inprogress", "running", "waiting for approval", "notstarted"):
        stop = f"stage {named['name']} {named['state']}"
    elif any(stage["state"] == "waiting for approval" for stage in stages):
        stage = next(stage for stage in stages if stage["state"] == "waiting for approval")
        stop = f"stage {stage['name']} waits for an approval"
    elif state not in ("running", "queued"):
        stop = f"run {state}"
    names = [stage["name"] for stage in stages]
    unmatched = bool(stop_on) and named is None and bool(stages)
    line = f"{named_run(az, target, run_id, run)}: {state}"
    if stages:
        line += "; " + ", ".join(f"{s['name']} {s['state']}" for s in stages)
    line += "."
    out = {"ok": True, "run": run_id, "state": state, "stages": stages, "stop": stop, "line": line}
    if unmatched:
        out["stop_on_unmatched"] = (f"No stage is named {stop_on}. Stage names on this run: "
                                    + ", ".join(names) + ".")
    return out


def watch(az: Az, target: dict, run_id: str, stop_on: str | None, polls: int, interval: float) -> dict:
    out = {}
    for index in range(max(1, polls)):
        az.polls = index
        out = watch_once(az, target, run_id, stop_on)
        out["polls"] = index + 1
        if out.get("stop") or out.get("stop_on_unmatched"):
            break
        if index + 1 < polls and az.fixture is None:
            time.sleep(max(5.0, interval))
    return out


# ---------- approvals: who may approve ----------

def _person_keys(identity: dict) -> set[str]:
    keys = set()
    for field in ("uniqueName", "mailAddress", "principalName", "id", "displayName"):
        value = (identity or {}).get(field)
        if value:
            keys.add(str(value).casefold())
    return keys


def _is_group(identity: dict) -> bool:
    return bool((identity or {}).get("isContainer")) or str((identity or {}).get("descriptor") or "").startswith("vssgp")


def approvals(az: Az, target: dict, run_id: str, stage: str | None, environment: str | None) -> dict:
    account = az.run(["account", "show"])
    problem = _unread(account)
    if problem:
        return {"ok": True, "state": "unknown", "card": None,
                "line": f"Approvals for {pipeline_label(None, None, run_id)}: unknown, {problem}."}
    me = ((account or {}).get("user") or {}).get("name") or ""
    result = _rest(az, target, "pipelines/approvals?state=pending&$expand=steps")
    problem = _unread(result)
    if problem:
        return {"ok": True, "state": "unknown", "card": None,
                "line": f"Approvals for {pipeline_label(None, None, run_id)}: unknown, {problem}."}
    # 1.221.0: the pipeline's name first; an approval names its pipeline,
    # else the run is read from the host.
    named = next((item.get("pipeline") for item in (result or {}).get("value") or []
                  if str(((item.get("pipeline") or {}).get("owner") or {}).get("id")) == str(run_id)
                  and (item.get("pipeline") or {}).get("name")), None)
    label = (pipeline_label(named.get("name"), named.get("id"), run_id) if named
             else named_run(az, target, run_id))
    mine = []
    for item in (result or {}).get("value") or []:
        owner = ((item.get("pipeline") or {}).get("owner") or {})
        if str(owner.get("id")) != str(run_id):
            continue
        name = item.get("stageName") or item.get("stage") or (item.get("_stage") or "")
        if stage and name and " ".join(name.split()).casefold() != " ".join(stage.split()).casefold():
            continue
        mine.append(item)
    if not mine:
        return {"ok": True, "state": "none", "card": None,
                "line": f"{label} has no approval waiting" + (f" on {stage}" if stage else "") + "."}
    rows = []
    for item in mine:
        steps = item.get("steps") or []
        approvers = [step.get("assignedApprover") or {} for step in steps]
        names = [a.get("displayName") or a.get("uniqueName") or "?" for a in approvers]
        on_list = any(me.casefold() in _person_keys(a) for a in approvers if not _is_group(a))
        groups = [a.get("displayName") or "a group" for a in approvers if _is_group(a)]
        verdict = "yes" if on_list else ("maybe, through a group" if groups else "no")
        rows.append({"id": item.get("id"), "stage": item.get("stageName") or stage or "",
                     "approvers": names, "you": verdict, "groups": groups,
                     "url": ((item.get("_links") or {}).get("web") or {}).get("href")})
    later = []
    if environment:
        checks = _rest(az, target, "pipelines/checks/configurations?resourceType=environment"
                       f"&resourceId={quote(str(environment))}&$expand=settings")
        if not _unread(checks):
            for config in (checks or {}).get("value") or []:
                for person in ((config.get("settings") or {}).get("approvers") or []):
                    if me.casefold() in _person_keys(person):
                        later.append(config.get("id"))
    lines = []
    card = None
    for row in rows:
        stage_name = row["stage"] or "this stage"
        who = ", ".join(row["approvers"]) or "nobody"
        if row["you"] == "yes":
            lines.append(f"{stage_name} waits for an approval; you are on its approver list ({who}).")
        elif row["you"] == "no":
            text = (f"You are not on the approver list for {stage_name} ({who}). A run's approver "
                    "list is fixed when the stage is created")
            text += (", so being added to the environment now does not change this run. "
                     if later else ". ")
            text += "Ask one of them to approve, or re-run the stage after the list changes."
            lines.append(text)
        else:
            lines.append(f"{stage_name} lists the group {', '.join(row['groups'])}; the kit cannot read "
                         "group members. Open the approval page to see whether you can approve.")
    if any(row["you"] in ("yes", "maybe, through a group") for row in rows):
        first = next(row for row in rows if row["you"] in ("yes", "maybe, through a group"))
        card = {"question": f"Approve {first['stage'] or 'the stage'} for {label}?",
                "options": ["Open the approval page and approve it yourself (Recommended)",
                            "Not now, leave it waiting"],
                "url": first["url"],
                "note": "The kit never approves. Your approval in the host's page is the yes."}
    state = "on-list" if card else "not-on-list"
    return {"ok": True, "state": state, "you": me, "approvals": rows, "card": card, "line": " ".join(lines)}


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--root", default=".", help="the specs repo (reads docs/system/repos.md)")
        p.add_argument("--repo", help="a docs/system/repos.md row name")
        p.add_argument("--org", help="organization URL or name; with --project")
        p.add_argument("--project")
        p.add_argument("--from-json", help="fixture file instead of az (tests)")

    s = sub.add_parser("started", help="did a pipeline start a run for the merge commit")
    s.add_argument("--commit", required=True)
    s.add_argument("--pipeline", help="pipeline display name")
    s.add_argument("--branch", help="the merge target branch")
    common(s)
    w = sub.add_parser("watch", help="run state and stages; stop on a stage display name")
    w.add_argument("--run", required=True)
    w.add_argument("--stop-on", help="stage display name")
    w.add_argument("--polls", type=int, default=1)
    w.add_argument("--interval", type=float, default=30.0)
    common(w)
    a = sub.add_parser("approvals", help="approval preflight: is the user on the approver list")
    a.add_argument("--run", required=True)
    a.add_argument("--stage", help="stage display name")
    a.add_argument("--environment", help="environment id, to say whether you were added later")
    common(a)
    h = sub.add_parser("history", help="every run that matches a commit or a time, sorted; never the first row (1.219.0)")
    h.add_argument("--runs", required=True,
                   help="the run list as JSON, read-only (az pipelines runs list, the builds API, or gh run list --json)")
    h.add_argument("--commit", help="the commit the event was about")
    h.add_argument("--around", help="the event's time, ISO, for example 2026-12-03T10:15:00Z")
    h.add_argument("--window", type=float, default=60.0, help="minutes either side of --around; default 60")
    h.add_argument("--pipeline", help="pipeline or workflow display name")
    h.add_argument("--branch", help="the run's branch")
    args = parser.parse_args(argv)

    if args.cmd == "history":
        try:
            data = json.loads(Path(args.runs).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            return emit({"ok": False, "error": "runs", "line": f"Could not read the run list: {exc}"}, 2)
        if isinstance(data, dict):
            data = data.get("value") or data.get("workflow_runs") or data.get("runs") or []
        out = history(data, args.commit, args.around, args.window, args.pipeline, args.branch)
        return emit(out, 0 if out.get("ok") else 2)

    target = azure_target(Path(args.root), args.repo, args.org, args.project)
    if not target.get("ok"):
        return emit({"ok": False, "state": "unknown", **target})
    az = Az(args.from_json)
    try:
        if args.cmd == "started":
            out = started(az, target, args.commit, args.pipeline, args.branch)
        elif args.cmd == "watch":
            out = watch(az, target, args.run, args.stop_on, args.polls, args.interval)
        else:
            out = approvals(az, target, args.run, args.stage, args.environment)
    except ReadOnlyError as exc:
        return emit({"ok": False, "error": "read-only", "line": str(exc)}, 2)
    out["target"] = {"org": target["org"], "project": target["project"], "from": target["from"]}
    return emit(out)


if __name__ == "__main__":
    sys.exit(main())
