"""ci-status and pr-threads: read-only host reads, printed as short JSON.

``ci-status`` lists the checks on a pull request or a branch: name, state,
required or not, and link. ``pr-threads`` lists a pull request's review
threads: id, author, file and line, the first line of the body, whether
the thread is resolved, and (2.0.0-alpha.24) whether it was declined. Neither word writes a file.

The host is GitHub or Azure DevOps, read through the CLI the kit already
uses there: ``gh`` or ``az``. The host comes from a pull-request URL, or else
from the git remote (the only remote, or ``origin``), as the 1.x host lookup
reads it. Only read-only subcommands run, as argument lists, never through a
shell, each with a timeout (``CRAV1_HOST_TIMEOUT``, else 8 s for gh and 10 s
for az, as 1.x). ``CRAV1_NO_HOST_LOOKUP=1`` turns host reads off.

When the host cannot be read (no remote on a known host, the CLI missing, not
signed in, no answer in time, output that is not JSON) the result says so in
plain words with ``read: "host-unreadable"``. That is never a failed check:
the word still exits 0 and lists no check.

``from-file <json>`` reads a recorded result instead of the host, for tests
and offline runs. The file is one object: ``host`` (github or azure), the
target, and the raw CLI output under the call's name (see ``CALLS``), or an
``error`` and ``detail`` for a host that could not be read.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError

TOOL = {"github": "gh", "azure": "az"}
HOST_NAME = {"github": "GitHub", "azure": "Azure DevOps"}
HOST_TIMEOUT = {"github": 8, "azure": 10}
STATES = ("fail", "pending", "cancelled", "pass", "skipped")

# The raw output each call leaves under its name in a from-file recording.
CALLS = {
    ("ci-status", "github", "pr"): ("checks", "required"),
    ("ci-status", "github", "branch"): ("runs",),
    ("ci-status", "azure", "pr"): ("policies",),
    ("ci-status", "azure", "branch"): ("runs",),
    ("pr-threads", "github", "pr"): ("threads",),
    ("pr-threads", "azure", "pr"): ("threads",),
    # 2.0.0-alpha.39: everything already said on a pull request, so a review never repeats a point. GitHub: every
    # thread comment, the conversation comments and the review bodies; Azure DevOps: every thread comment.
    ("pr-feedback", "github", "pr"): ("threads", "conversation"),
    ("pr-feedback", "azure", "pr"): ("threads",),
}
# What one earlier point on a pull request is (2.0.0-alpha.39): a thread comment, a conversation comment, a review body.
FEEDBACK_KINDS = ("thread", "comment", "review")

# Every command this module may start begins with one of these. All are reads.
READ_ONLY = (
    ("gh", "pr", "checks"),
    ("gh", "run", "list"),
    ("gh", "api", "graphql"),
    # 2.0.0-alpha.39, pr-feedback: the conversation comments and the review bodies, as JSON.
    ("gh", "pr", "view"),
    ("az", "repos", "pr", "policy", "list"),
    ("az", "pipelines", "runs", "list"),
    ("az", "devops", "invoke"),
    # Environment listings (2.0.0-alpha.30, env read): list and show forms only, each asked for names alone.
    ("az", "account", "show"),
    ("az", "group", "list"),
    # The shape read (C125): after the one yes, a pre-prod, shared or prod-only resource group's resources and each
    # resource's shape fields, through a --query projection. A secret store's names only: see _NAMES_ONLY.
    ("az", "resource", "list"),
    ("az", "resource", "show"),
    ("az", "keyvault", "secret", "list"),
    ("az", "webapp", "config", "appsettings", "list"),
    # Azure Boards (2.0.0-alpha.45, C119 to C123): where work items go, the features on the board, and one work
    # item. Reads only; the writes are in host_write.
    ("az", "boards", "query"),
    ("az", "boards", "work-item", "show"),
    ("az", "boards", "area", "project", "list"),
    ("az", "boards", "iteration", "project", "list"),
    ("git", "remote"),
)
# A secret store is never read (2.0.0-alpha.30, C125): an az command word, --area or --resource that names one is
# refused even under an allowed prefix.
_SECRET_READ = re.compile(r"keyvault|appsettings|app-settings|connection-?strings?|secrets?|storage|variablegroups?"
                          r"|securefiles?|serviceendpoints?|credentials?|keys", re.I)


def _secret_read(named: list[str]) -> bool:
    if named[:1] != ["az"]:
        return False
    words = []
    for part in named[1:]:
        if part.startswith("--"):
            break
        words.append(part)
    for flag in ("--area", "--resource"):
        if flag in named and named.index(flag) + 1 < len(named):
            words.append(named[named.index(flag) + 1])
    return any(_SECRET_READ.search(word) for word in words)


# The two secret-store listings the shape read may run (C125): secret names and app setting names, each asked with
# --query [].name once, so the host answers with names alone and never a value. Any other form stays refused.
_NAMES_ONLY = (("az", "keyvault", "secret", "list"), ("az", "webapp", "config", "appsettings", "list"))


def _names_only(named: list[str]) -> bool:
    if not any(tuple(named[:len(prefix)]) == prefix for prefix in _NAMES_ONLY):
        return False
    queries = [at for at, part in enumerate(named) if part.startswith("--query") or part.startswith("-q")]
    return (len(queries) == 1 and named[queries[0]] == "--query" and queries[0] + 1 < len(named)
            and named[queries[0] + 1] == "[].name")


# The shape read's two resource reads (C125) and the one projection each may ask for: names, types, setting keys,
# routes, timers, links and secret names, and a value only when it is a resource id or a hostname. The engine's shape
# read (env.RESOURCE_LIST_QUERY, env.SHAPE_QUERY) uses these same strings, so the two cannot drift apart.
RESOURCE_LIST_QUERY = "[].{name:name, type:type, id:id}"
SHAPE_QUERY = ("{type: type, settingKeys: keys(properties || `{}`), "
               "hosts: [properties.defaultHostName, properties.fullyQualifiedDomainName, properties.fqdn, "
               "properties.hostName], hostNames: properties.hostNames, "
               "links: values(properties || `{}`)[?type(@) == 'string' && starts_with(@, '/subscriptions/')], "
               "routes: [properties.routes[].name, properties.routingRules[].name, "
               "properties.requestRoutingRules[].name][], "
               "triggerNames: keys(properties.definition.triggers || `{}`), "
               "triggerTypes: values(properties.definition.triggers || `{}`)[*].type}")
SHAPE_PROJECTIONS = {("az", "resource", "list"): RESOURCE_LIST_QUERY, ("az", "resource", "show"): SHAPE_QUERY}


def _shape_projection(named: list[str]) -> bool:
    """An ``az resource list`` or ``show`` passes only with one ``--query`` (spaced, never ``--query=`` or ``-q``)
    whose projection is exactly the shape read's own. Any other projection, a second query or none is refused."""
    allowed = SHAPE_PROJECTIONS.get(tuple(named[:3]))
    if allowed is None:
        return False
    queries = [at for at, part in enumerate(named) if part.startswith(("--q", "-q"))]
    return (len(queries) == 1 and named[queries[0]] == "--query" and queries[0] + 1 < len(named)
            and named[queries[0] + 1] == allowed)

_GITHUB_PR = re.compile(r"^https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pull/(?P<n>\d+)/?(?:[?#].*)?$", re.I)
_AZURE_PR = re.compile(
    r"^https?://(?:dev\.azure\.com/(?P<org>[^/]+)|(?P<org2>[^./]+)\.visualstudio\.com)"
    r"/(?P<project>[^/]+)/_git/(?P<repo>[^/]+)/pullrequest/(?P<n>\d+)/?(?:[?#].*)?$",
    re.I,
)
_GITHUB_REMOTE = re.compile(r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?$", re.I)
_AZURE_REMOTE = re.compile(
    r"(?:dev\.azure\.com[:/](?:v3/)?(?P<org>[^/]+)|(?P<org2>[^./@]+)\.visualstudio\.com(?::v3)?)"
    r"/(?P<project>[^/]+)/(?:_git/)?(?P<repo>[^/]+?)(?:\.git)?/?$",
    re.I,
)
_NUMBER = re.compile(r"^#?(\d+)$")
_BRANCH = re.compile(r"^[A-Za-z0-9._/-]+$")
_NOT_SIGNED_IN = re.compile(r"\baz\s+(?:devops\s+)?login\b|AADSTS|TF400813|\b401\b|unauthori[sz]ed|not logged in"
                            r"|please run .*login|gh auth login|authentication (?:required|failed)|token .*expired", re.I)
_EXTENSION_MISSING = re.compile(r"azure-devops|misspelled or not recognized|extension\b.*\bnot installed", re.I)
_NOT_FOUND = re.compile(r"TF401180|does not exist|could not resolve to a pullrequest|no pull requests? found"
                        r"|\bnot found\b|\b404\b", re.I)

_GH_THREADS = (
    "query($owner: String!, $name: String!, $number: Int!) {"
    " repository(owner: $owner, name: $name) { pullRequest(number: $number) {"
    " reviewThreads(first: 100) { nodes { id isResolved path line originalLine"
    # 2.0.0-alpha.39: every comment of a thread, not only the first, so a review never repeats a reply.
    " comments(first: 100) { nodes { author { login } body url } } } } } } }"
)
_AZ_RESOLVED = {"fixed", "wontfix", "closed", "bydesign"}
_AZ_DECLINED = {"wontfix", "bydesign"}
_AZ_STATUS = {0: "unknown", 1: "active", 2: "fixed", 3: "wontFix", 4: "closed", 5: "byDesign", 6: "pending"}


_GH_VIEWER = "query { viewer { login } }"


# The signed-in Azure user (2.0.0-alpha.39): the account's user name only, never a secret or a subscription detail.
AZ_USER = ["az", "account", "show", "--query", "user.name", "--output", "json"]


def signed_in(repo: Path) -> str | None:
    """The signed-in host login, read-only; else None.

    GitHub (2.0.0-alpha.24): the viewer login through the graphql call. Azure DevOps (2.0.0-alpha.39): the signed-in
    user name through ``az account show --query user.name`` (the identity Azure DevOps names as uniqueName).
    """
    try:
        host, _place = _host(repo, {}, None)
    except (Unreadable, EngineError):
        return None
    return signed_in_on(repo, host)


def signed_in_on(repo: Path, host: str) -> str | None:
    """The signed-in login on one host family, ``github`` or ``azure`` (2.0.0-alpha.47: an environment mark read
    from Azure names the Azure login even when the repo's own host is GitHub). Read-only; else None."""
    try:
        if host == "azure":
            raw = _call(host, AZ_USER, repo)
            login = raw if isinstance(raw, str) else None
        else:
            raw = _call(host, ["gh", "api", "graphql", "-f", f"query={_GH_VIEWER}"], repo)
            login = (((raw or {}).get("data") or {}).get("viewer") or {}).get("login") if isinstance(raw, dict) \
                else None
    except (Unreadable, EngineError):
        return None
    return login.strip() if isinstance(login, str) and login.strip() and "\n" not in login else None


class Unreadable(Exception):
    """The host could not be read. ``code`` is a short word; the message is plain."""

    def __init__(self, code: str, message: str, host: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.host = host


# Entry points -------------------------------------------------------------


def host_word(repo: Path, word: str, args: list[str]) -> dict:
    """``ci-status`` or ``pr-threads`` with its words. Writes nothing."""
    target, from_file = _parse(word, args)
    recorded = _load_recording(repo, from_file) if from_file else None
    host, place = None, {}
    try:
        host, place = _host(repo, target, recorded)
        calls = CALLS.get((word, host, "pr" if "pr" in target else "branch"))
        if calls is None:
            raise EngineError(f"Refused: {word} reads a pull request, not a branch. Pass its number or URL.")
        raw = _gather(repo, word, host, place, target, recorded)
        if word == "ci-status":
            rows = _checks(host, place, target, raw)
        elif word == "pr-feedback":
            rows = feedback(host, raw)
        else:
            rows = _threads(host, raw)
        result = {"read": "ok", "reason": ""}
    except Unreadable as exc:
        rows = []
        host = host or exc.host
        result = {"read": "host-unreadable", "reason": exc.message, "error": exc.code}
    out = {
        "wrote": False,
        "word": word,
        "host": host,
        "target": target,
        "source": "from-file" if from_file else ("host" if host else "none"),
        **result,
    }
    if word == "ci-status":
        out["checks"] = rows
        out["counts"] = {state: sum(1 for row in rows if row["state"] == state) for state in STATES}
    elif word == "pr-feedback":
        out["feedback"] = rows
        out["counts"] = {kind: sum(1 for row in rows if row["kind"] == kind) for kind in FEEDBACK_KINDS}
    else:
        out["threads"] = rows
        out["counts"] = {
            "open": sum(1 for row in rows if not row["resolved"]),
            "resolved": sum(1 for row in rows if row["resolved"]),
        }
    out["text"] = _text(out)
    out["ending"] = _ending(out, from_file)
    return out


# Words --------------------------------------------------------------------


def _parse(word: str, args: list[str]) -> tuple[dict, str | None]:
    words = list(args)
    from_file = None
    if "from-file" in words:
        at = words.index("from-file")
        if at + 1 >= len(words):
            raise EngineError(f"Refused: from-file takes a JSON file, as in `{word} 41 from-file recorded.json`.")
        from_file = words[at + 1]
        del words[at:at + 2]
    usage = (f"`{word} <pr-number or pr-url>`" if word in ("pr-threads", "pr-feedback")
             else f"`{word} <pr-number or pr-url>` or `{word} branch <name>`")
    if len(words) == 2 and words[0] == "branch" and word == "ci-status":
        if not _BRANCH.fullmatch(words[1]) or words[1].startswith("-") or ".." in words[1]:
            raise EngineError(f"Refused: {words[1]} is not a branch name.")
        return {"branch": words[1]}, from_file
    if len(words) != 1:
        raise EngineError(f"Refused: {word} takes one pull request. Words: {usage}, then optional from-file <json>.")
    ref = words[0]
    number = _NUMBER.fullmatch(ref)
    if number:
        return {"pr": int(number.group(1))}, from_file
    if _GITHUB_PR.match(ref) or _AZURE_PR.match(ref):
        match = _GITHUB_PR.match(ref) or _AZURE_PR.match(ref)
        return {"pr": int(match.group("n")), "url": ref}, from_file
    raise EngineError(f"Refused: {ref} is not a pull request number or URL. Words: {usage}.")


def _load_recording(repo: Path, raw: str) -> dict:
    path = Path(raw)
    if not path.is_absolute():
        path = repo / path
    if not path.is_file():
        raise EngineError(f"Refused: {raw} is not a file.")
    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except (UnicodeError, ValueError) as exc:
        raise EngineError(f"Refused: {raw} is not a JSON object.") from exc
    if not isinstance(data, dict):
        raise EngineError(f"Refused: {raw} is not a JSON object.")
    return data


# Host ---------------------------------------------------------------------


def host_of(url: str | None) -> dict:
    """github or azure, with owner and repo or org, project, and repo. Empty when neither."""
    text = (url or "").strip()
    match = _GITHUB_PR.match(text) or _GITHUB_REMOTE.search(text)
    if match:
        return {"host": "github", "owner": match.group("owner"), "repo": match.group("repo")}
    match = _AZURE_PR.match(text) or _AZURE_REMOTE.search(text)
    if match:
        return {"host": "azure", "org": match.group("org") or match.group("org2"),
                "project": match.group("project"), "repo": match.group("repo")}
    return {}


def _host(repo: Path, target: dict, recorded: dict | None) -> tuple[str, dict]:
    if recorded is not None:
        host = recorded.get("host")
        if host not in TOOL:
            raise EngineError("Refused: a recorded result needs host github or azure.")
        if recorded.get("error"):
            raise Unreadable(str(recorded["error"]),
                             _plain_error(host, str(recorded["error"]), str(recorded.get("detail") or "")), host)
        place = host_of(target.get("url")) or host_of(recorded.get("remote")) or {"host": host}
        return host, place
    if os.environ.get("CRAV1_NO_HOST_LOOKUP"):
        raise Unreadable("lookup-off", "host reads are off here (CRAV1_NO_HOST_LOOKUP is set)")
    place = host_of(target.get("url")) if target.get("url") else {}
    if not place:
        place = host_of(_remote_url(repo))
    if not place:
        raise Unreadable("no-host", "the git remote is not on GitHub or Azure DevOps, so there is no host to read")
    return place["host"], place


def _remote_url(repo: Path) -> str:
    names = _git(repo, ["remote"])
    remotes = names.split() if names else []
    if not remotes:
        return ""
    name = remotes[0] if len(remotes) == 1 else ("origin" if "origin" in remotes else "")
    if not name:
        return ""
    return _git(repo, ["remote", "get-url", name]).strip()


def _git(repo: Path, args: list[str]) -> str:
    try:
        proc = run_read_only(["git", *args], cwd=repo, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return proc.stdout if proc.returncode == 0 else ""


# Calls --------------------------------------------------------------------


def commands(word: str, host: str, place: dict, target: dict) -> dict[str, list[str]]:
    """The argument list for each call, by name. Never a shell string."""
    number = str(target.get("pr") or "")
    org = ["--organization", f"https://dev.azure.com/{place['org']}"] if place.get("org") else []
    if word == "ci-status" and host == "github" and number:
        ref = target.get("url") or number
        fields = "name,state,bucket,link,workflow"
        return {
            "checks": ["gh", "pr", "checks", ref, "--json", fields],
            "required": ["gh", "pr", "checks", ref, "--required", "--json", fields],
        }
    if word == "ci-status" and host == "github":
        return {"runs": ["gh", "run", "list", "--branch", target["branch"], "--limit", "30",
                         "--json", "name,workflowName,status,conclusion,url"]}
    if word == "ci-status" and host == "azure" and number:
        return {"policies": ["az", "repos", "pr", "policy", "list", "--id", number, "--detect", "false",
                             "--output", "json", *org]}
    if word == "ci-status" and host == "azure":
        project = ["--project", place["project"]] if place.get("project") else []
        return {"runs": ["az", "pipelines", "runs", "list", "--branch", f"refs/heads/{target['branch']}",
                         "--top", "30", "--detect", "false", "--output", "json", *org, *project]}
    if host == "github":
        out = {"threads": ["gh", "api", "graphql", "-f", f"query={_GH_THREADS}",
                           "-F", f"owner={place.get('owner', '')}", "-F", f"name={place.get('repo', '')}",
                           "-F", f"number={number}"]}
        if word == "pr-feedback":
            out["conversation"] = ["gh", "pr", "view", target.get("url") or number, "--json", "comments,reviews"]
        return out
    route = [f"pullRequestId={number}"]
    if place.get("project"):
        route.append(f"project={place['project']}")
    if place.get("repo"):
        route.append(f"repositoryId={place['repo']}")
    org_flag = ["--org", f"https://dev.azure.com/{place['org']}"] if place.get("org") else []
    return {"threads": ["az", "devops", "invoke", "--area", "git", "--resource", "pullRequestThreads",
                        "--route-parameters", *route, "--http-method", "GET", "--api-version", "7.1",
                        "--output", "json", *org_flag]}


def _gather(repo: Path, word: str, host: str, place: dict, target: dict, recorded: dict | None) -> dict:
    names = CALLS[(word, host, "pr" if "pr" in target else "branch")]
    if recorded is not None:
        missing = [name for name in names if name not in recorded]
        if missing:
            raise EngineError(f"Refused: the recorded result has no {missing[0]}. A {host} {word} needs "
                              + ", ".join(names) + ".")
        return {name: recorded[name] for name in names}
    raw = {}
    for name, cmd in commands(word, host, place, target).items():
        raw[name] = _call(host, cmd, repo)
    return raw


def _call(host: str, cmd: list[str], repo: Path):
    exe = _cli(host)
    tool = TOOL[host]
    if not exe:
        raise Unreadable("cli-missing", f"{tool} is not installed, so {HOST_NAME[host]} cannot be read")
    limit = host_timeout(host)
    try:
        proc = run_read_only([exe, *cmd[1:]], cwd=repo, timeout=limit, env=_env(host), tool=cmd[0])
    except subprocess.TimeoutExpired as exc:
        raise Unreadable("timeout", f"{tool} gave no answer within {limit} s") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unreadable("cli-not-runnable", f"{tool} could not be started ({_first_line(str(exc)) or type(exc).__name__})") from exc
    text = proc.stdout or ""
    # gh pr checks exits 1 for a failing check and 8 for a pending one, with the JSON on stdout.
    if text.strip():
        try:
            return json.loads(text)
        except ValueError:
            if proc.returncode == 0:
                raise Unreadable("bad-output", f"{tool} did not print JSON") from None
    if proc.returncode != 0:
        code = _classify(proc.stderr or "")
        raise Unreadable(code, _plain_error(host, code, _first_line(proc.stderr) or f"exit code {proc.returncode}"))
    raise Unreadable("bad-output", f"{tool} printed nothing")


def run_read_only(cmd: list[str], *, cwd: Path, timeout: int, env: dict | None = None, tool: str | None = None):
    """Start one read-only command as an argument list. Refuses anything not in READ_ONLY."""
    if not isinstance(cmd, list) or not all(isinstance(part, str) for part in cmd):
        raise EngineError("Refused: a host read is an argument list.")
    named = [tool or Path(cmd[0]).name.removesuffix(".exe").removesuffix(".cmd").removesuffix(".bat"), *cmd[1:]]
    if not any(tuple(named[:len(prefix)]) == prefix for prefix in READ_ONLY):
        raise EngineError("Refused: only read-only host commands run here.")
    if tuple(named[:2]) == ("az", "resource") and not _shape_projection(named):
        # The shape read asks a resource for its shape fields alone, through the one projection SHAPE_PROJECTIONS
        # names; a bare show or list, or any other --query, is refused before anything starts (C125).
        raise EngineError("Refused: a resource read here asks for its shape fields alone, with the shape read's own "
                          "--query projection.")
    if _secret_read(named) and not _names_only(named):
        raise EngineError("Refused: a secret store (a key vault, app settings, storage keys, a variable group) is "
                          "never read here.")
    if named[:3] == ["gh", "api", "graphql"] and any("mutation" in part for part in named):
        raise EngineError("Refused: only read-only host commands run here.")
    if named[:3] == ["az", "devops", "invoke"] and "--http-method" in named and \
            named[named.index("--http-method") + 1] != "GET":
        raise EngineError("Refused: only read-only host commands run here.")
    return subprocess.run(
        cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, timeout=timeout, check=False, env=env, shell=False,
    )


def host_timeout(host: str) -> int:
    raw = os.environ.get("CRAV1_HOST_TIMEOUT", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return HOST_TIMEOUT.get(host, 8)


def _cli(host: str) -> str | None:
    tool = TOOL[host]
    names = [tool, f"{tool}.cmd", f"{tool}.bat"] if host == "azure" else [tool, f"{tool}.exe"]
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def _env(host: str) -> dict:
    env = dict(os.environ)
    if host == "azure":
        env.update(AZURE_EXTENSION_USE_DYNAMIC_INSTALL="no", AZURE_CORE_ONLY_SHOW_ERRORS="true", AZURE_CORE_NO_COLOR="true")
    else:
        env.update(GH_PROMPT_DISABLED="1", NO_COLOR="1")
    return env


def _classify(stderr: str) -> str:
    if _EXTENSION_MISSING.search(stderr):
        return "extension-missing"
    if _NOT_SIGNED_IN.search(stderr):
        return "not-signed-in"
    if _NOT_FOUND.search(stderr):
        return "not-found"
    return "host-error"


def _plain_error(host: str, code: str, detail: str) -> str:
    tool = TOOL.get(host, "the host CLI")
    words = {
        "cli-missing": f"{tool} is not installed",
        "not-signed-in": f"{tool} is not signed in",
        "extension-missing": "the azure-devops extension for az is not installed",
        "not-found": f"{HOST_NAME.get(host, 'the host')} has no such pull request or branch",
        "timeout": f"{tool} gave no answer in time",
        "bad-output": f"{tool} did not print JSON",
    }
    base = words.get(code, f"{tool} could not read {HOST_NAME.get(host, 'the host')}")
    return f"{base} ({detail.rstrip('.')})" if detail and code not in {"cli-missing"} else base


def _first_line(text: str | None) -> str:
    for line in str(text or "").splitlines():
        if line.strip():
            return line.strip()[:200]
    return ""


# Shapes -------------------------------------------------------------------


def _checks(host: str, place: dict, target: dict, raw: dict) -> list[dict]:
    if host == "github" and "pr" in target:
        required = {row.get("name") for row in _rows(raw.get("required"))}
        return [
            {"name": _name(row.get("name"), row.get("workflow")), "state": _gh_bucket(row),
             "required": row.get("name") in required, "link": row.get("link") or None}
            for row in _rows(raw.get("checks"))
        ]
    if host == "github":
        latest: dict[str, dict] = {}
        for row in _rows(raw.get("runs")):
            name = _name(row.get("workflowName"), None) or _name(row.get("name"), None)
            latest.setdefault(name, row)
        return [{"name": name, "state": _gh_run(row), "required": None, "link": row.get("url") or None}
                for name, row in latest.items()]
    if "pr" in target:
        rows = []
        for row in _rows(raw.get("policies")):
            config = row.get("configuration") or {}
            kind = ((config.get("type") or {}).get("displayName")) or "Policy"
            label = (config.get("settings") or {}).get("displayName")
            build = (row.get("context") or {}).get("buildId")
            link = None
            if build and place.get("org") and place.get("project"):
                link = f"https://dev.azure.com/{place['org']}/{place['project']}/_build/results?buildId={build}"
            rows.append({"name": f"{kind}: {label}" if label else kind, "state": _az_policy(row.get("status")),
                         "required": bool(config.get("isBlocking")), "link": link})
        return rows
    latest = {}
    for row in _rows(raw.get("runs")):
        name = ((row.get("pipeline") or {}).get("name") or (row.get("definition") or {}).get("name") or row.get("name") or "Pipeline")
        latest.setdefault(name, row)
    return [{"name": name, "state": _az_run(row), "required": None,
             "link": ((row.get("_links") or {}).get("web") or {}).get("href") or row.get("url") or None}
            for name, row in latest.items()]


def _threads(host: str, raw: dict) -> list[dict]:
    data = raw.get("threads")
    rows = []
    if host == "github":
        nodes = (((((data or {}).get("data") or {}).get("repository") or {}).get("pullRequest") or {})
                 .get("reviewThreads") or {}).get("nodes") or []
        for node in nodes:
            if not isinstance(node, dict):
                continue
            first = ((node.get("comments") or {}).get("nodes") or [{}])[0] or {}
            rows.append({
                "id": node.get("id"),
                "author": ((first.get("author") or {}).get("login")) or None,
                "login": ((first.get("author") or {}).get("login")) or None,
                "file": node.get("path") or None,
                "line": node.get("line") or node.get("originalLine") or None,
                "first_line": _first_line(first.get("body")),
                "resolved": bool(node.get("isResolved")),
                "declined": False,
            })
    else:
        threads = data.get("value") if isinstance(data, dict) else data
        for thread in threads or []:
            if not isinstance(thread, dict):
                continue
            comments = [c for c in thread.get("comments") or []
                        if isinstance(c, dict) and not c.get("isDeleted") and c.get("commentType") != "system"]
            if not comments:
                continue
            status = thread.get("status")
            status = _AZ_STATUS.get(status, status) if isinstance(status, int) else str(status or "")
            context = thread.get("threadContext") or {}
            start = context.get("rightFileStart") or context.get("leftFileStart") or {}
            rows.append({
                "id": thread.get("id"),
                "author": (comments[0].get("author") or {}).get("displayName") or None,
                # 2.0.0-alpha.39: the author's sign-in name, compared with the signed-in user.
                "login": (comments[0].get("author") or {}).get("uniqueName") or None,
                "file": context.get("filePath") or None,
                "line": start.get("line") or None,
                "first_line": _first_line(comments[0].get("content")),
                "resolved": status.casefold() in _AZ_RESOLVED,
                # 2.0.0-alpha.24: closed as won't fix or by design (review threads says declined).
                "declined": status.casefold() in _AZ_DECLINED,
            })
    rows.sort(key=lambda row: row["resolved"])
    return rows


def feedback(host: str, raw: dict) -> list[dict]:
    """Everything already said on a pull request (2.0.0-alpha.39), one row per comment or review body.

    A row: ``kind`` (thread, comment or review), ``author``, ``file`` and ``line`` (a thread's anchor, else None),
    ``text`` (the whole body) and ``where`` (its link, else the thread id). Empty bodies are left out."""
    rows = []

    def add(kind: str, author, file, line, text, where) -> None:
        if isinstance(text, str) and text.strip():
            rows.append({"kind": kind, "author": author or None, "file": file or None, "line": line or None,
                         "text": text.strip(), "where": where or None})

    data = raw.get("threads")
    if host == "github":
        nodes = (((((data or {}).get("data") or {}).get("repository") or {}).get("pullRequest") or {})
                 .get("reviewThreads") or {}).get("nodes") or []
        for node in nodes:
            if not isinstance(node, dict):
                continue
            for comment in (node.get("comments") or {}).get("nodes") or []:
                if isinstance(comment, dict):
                    add("thread", (comment.get("author") or {}).get("login"), node.get("path"),
                        node.get("line") or node.get("originalLine"), comment.get("body"),
                        comment.get("url") or f"thread {node.get('id')}")
        talk = raw.get("conversation") if isinstance(raw.get("conversation"), dict) else {}
        for comment in talk.get("comments") or []:
            if isinstance(comment, dict):
                add("comment", (comment.get("author") or {}).get("login"), None, None, comment.get("body"),
                    comment.get("url"))
        for review in talk.get("reviews") or []:
            if isinstance(review, dict):
                add("review", (review.get("author") or {}).get("login"), None, None, review.get("body"),
                    review.get("url") or "a review")
        return rows
    threads = data.get("value") if isinstance(data, dict) else data
    for thread in threads or []:
        if not isinstance(thread, dict) or thread.get("isDeleted"):
            continue
        context = thread.get("threadContext") or {}
        start = context.get("rightFileStart") or context.get("leftFileStart") or {}
        for comment in thread.get("comments") or []:
            if not isinstance(comment, dict) or comment.get("isDeleted") or comment.get("commentType") == "system":
                continue
            add("thread" if context.get("filePath") else "comment", (comment.get("author") or {}).get("displayName"),
                context.get("filePath"), start.get("line"), comment.get("content"), f"thread {thread.get('id')}")
    return rows


def _rows(value) -> list[dict]:
    if isinstance(value, dict):
        value = value.get("value") or []
    return [row for row in value or [] if isinstance(row, dict)]


def _name(name, workflow) -> str:
    name = _first_line(name) or "Check"
    workflow = _first_line(workflow)
    return f"{workflow} / {name}" if workflow and workflow != name else name


def _gh_bucket(row: dict) -> str:
    bucket = str(row.get("bucket") or "").lower()
    mapped = {"pass": "pass", "fail": "fail", "pending": "pending", "skipping": "skipped", "cancel": "cancelled"}
    if bucket in mapped:
        return mapped[bucket]
    state = str(row.get("state") or "").upper()
    if state in {"SUCCESS", "NEUTRAL"}:
        return "pass"
    if state in {"FAILURE", "ERROR", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}:
        return "fail"
    if state in {"SKIPPED"}:
        return "skipped"
    if state in {"CANCELLED"}:
        return "cancelled"
    return "pending"


def _gh_run(row: dict) -> str:
    if str(row.get("status") or "").lower() != "completed":
        return "pending"
    conclusion = str(row.get("conclusion") or "").lower()
    if conclusion == "success":
        return "pass"
    if conclusion in {"skipped", "neutral"}:
        return "skipped"
    if conclusion == "cancelled":
        return "cancelled"
    return "fail"


def _az_policy(status) -> str:
    status = str(status or "").lower()
    return {"approved": "pass", "rejected": "fail", "broken": "fail", "notapplicable": "skipped"}.get(status, "pending")


def _az_run(row: dict) -> str:
    if str(row.get("status") or "").lower() != "completed":
        return "pending"
    result = str(row.get("result") or "").lower()
    return {"succeeded": "pass", "canceled": "cancelled", "skipped": "skipped"}.get(result, "fail")


# Text ---------------------------------------------------------------------


def _target_text(target: dict) -> str:
    return f"pull request {target['pr']}" if "pr" in target else f"branch {target['branch']}"


def _text(out: dict) -> str:
    where = _target_text(out["target"])
    if out["read"] != "ok":
        return f"Not read: {out['reason']}. This is not a failed check; nothing about {where} is known here.\n"
    if out["word"] == "ci-status":
        rows = out["checks"]
        if not rows:
            return f"{where.capitalize()}: no checks on {HOST_NAME[out['host']]}.\n"
        counts = out["counts"]
        lines = [f"{where.capitalize()}: " + ", ".join(f"{counts[state]} {state}" for state in STATES if counts[state]) + "."]
        for row in sorted(rows, key=lambda row: STATES.index(row["state"])):
            need = " (required)" if row["required"] else ""
            link = f" {row['link']}" if row["link"] else ""
            lines.append(f"- {row['state']}: {row['name']}{need}{link}")
        return "\n".join(lines) + "\n"
    if out["word"] == "pr-feedback":
        counts = out["counts"]
        return (f"{where.capitalize()}: {len(out['feedback'])} earlier points ({counts['thread']} in threads, "
                f"{counts['comment']} comments, {counts['review']} review bodies).\n")
    rows = out["threads"]
    if not rows:
        return f"{where.capitalize()}: no review threads.\n"
    lines = [f"{where.capitalize()}: {out['counts']['open']} open and {out['counts']['resolved']} resolved review threads."]
    for row in rows:
        place = f"{row['file']}:{row['line']}" if row["file"] and row["line"] else (row["file"] or "the pull request")
        state = "resolved" if row["resolved"] else "open"
        lines.append(f"- {state}, {row['author'] or 'someone'} on {place}: {row['first_line']}")
    return "\n".join(lines) + "\n"


def _ending(out: dict, from_file: str | None) -> str:
    target = out["target"]
    again = f"{out['word']} {target['pr']}" if "pr" in target else f"{out['word']} branch {target['branch']}"
    if out["read"] != "ok":
        fix = {
            "not-signed-in": "gh auth login" if out.get("host") == "github" else "az login",
            "cli-missing": None,
            "extension-missing": "az extension add --name azure-devops",
        }.get(out.get("error") or "")
        if fix:
            text = f"Run next:\nSign the host CLI in, then read again:\n`{fix}`\n"
        else:
            text = f"Run next:\nRead a recorded result instead, when you have one:\n`{again} from-file <json>`\n"
    elif out["word"] == "ci-status" and (out["counts"]["fail"] or out["counts"]["cancelled"]) and "pr" in target:
        text = wt.run_next_1x("See what blocks the pull request:", "crav1-pr-status", str(target["pr"]))
    elif out["word"] == "pr-threads" and out["counts"]["open"]:
        text = wt.run_next_1x("Work through the open review threads:", "crav1-review-pr", str(target["pr"]))
    else:
        text = "Run next: nothing needed now.\n"
    check_ending(text)
    return text
