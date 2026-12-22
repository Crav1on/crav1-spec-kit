"""``env``: environments and release lines (2.0.0-alpha.30).

``env guard <name>...`` turns the 1.x production rules into one script. A name is split into whole-word tokens on
``-``, ``_``, ``.``, ``/`` and spaces, in lower case. ``prod``, ``production``, ``prd`` and ``live`` mark production;
a token only counts whole, so ``product-api`` is not production. Prod wins: a name that also says ``test`` (or any
other environment word) is production all the same. The word writes nothing.

Every data read of one environment goes through ``guarded_read``: a production name stops it before the read
starts. Only the names that listing commands return are ever read (C125); a production mark ends the reading of that
environment at its name.

``env read [repo <name>] [yes]`` (the ``read-environment`` word) lists environments read-only, through
``host_read.run_read_only`` (argument lists, no shell, the host timeouts), each read asking the host for names alone:
the Azure subscription (``az account show``) and its resource groups (``az group list``), and the environments of
the repo's own host, Azure DevOps (``az devops invoke`` GET) or GitHub (``gh api graphql``). The guard runs on every
name as it arrives, before the next read. Without ``yes`` it prints the marks it would append and writes nothing;
with ``yes`` it appends one ``env.marked`` per environment whose mark is new or changed (with the GitHub ``login``
when one is signed in), so a rerun with nothing new writes nothing. A host that cannot be read is said in plain words;
when nothing could be read at all, nothing is written.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable, TypeVar

from crav1_2 import host_read
from crav1_2 import words as wt
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError

PROD_TOKENS = ("prod", "production", "prd", "live")
_SPLIT = re.compile(r"[-_./\s]+")
T = TypeVar("T")


class ProductionStop(EngineError):
    """A data read was asked for an environment the guard marks production. Nothing was read."""


def tokens(name: str) -> list[str]:
    """The whole-word tokens of a name, in lower case: ``Sample-App_PROD.db`` gives sample, app, prod, db."""
    return [part for part in _SPLIT.split(str(name or "").strip().lower()) if part]


def production_token(name: str) -> str | None:
    """The token that marks the name production, or None. Prod wins over every other environment word."""
    return next((token for token in tokens(name) if token in PROD_TOKENS), None)


def is_production(name: str) -> bool:
    return production_token(name) is not None


def verdict(name: str) -> dict:
    """One name's guard verdict: its tokens, whether it is production, and why, in plain words."""
    hit = production_token(name)
    why = (f"the whole word `{hit}` marks production" if hit
           else "no whole word marks production (prod, production, prd, live)")
    return {"name": name, "tokens": tokens(name), "production": hit is not None, "why": why}


def guarded_read(name: str, read: Callable[[], T]) -> T:
    """The one door for a data read of one environment: a production name stops before ``read`` runs."""
    if is_production(name):
        raise ProductionStop(f"Refused: {name} is production ({verdict(name)['why']}). Nothing past its name was "
                             "read, and nothing will be: production data is never read.")
    return read()


def guard_word(args: list[str]) -> dict:
    """``env guard <name>...``: each name's verdict. Writes nothing."""
    if not args:
        raise EngineError("Refused: env guard takes one or more environment names, as in `env guard sample-app-prod`.")
    rows = [verdict(name) for name in args]
    lines = [f"- {row['name']}: {'production' if row['production'] else 'not production'} ({row['why']})."
             for row in rows]
    stopped = [row["name"] for row in rows if row["production"]]
    if stopped:
        lines.append(f"A data read stops before it starts for: {', '.join(stopped)}. Only their names are read.")
    ending = "Run next: nothing needed now.\n"
    check_ending(ending)
    return {"wrote": False, "names": rows, "production": stopped, "text": "\n".join(lines) + "\n", "ending": ending}


# Reads -----------------------------------------------------------------------

_GH_ENVIRONMENTS = ("query($owner: String!, $name: String!) { repository(owner: $owner, name: $name) {"
                    " environments(first: 100) { nodes { name } } } }")
WHAT = {"azure": "Azure", "azure-devops": "Azure DevOps environments", "github": "GitHub environments"}
HOST_LABEL = {"azure": "Azure", "azure-devops": "Azure DevOps", "github": "GitHub"}


def reads(place: dict) -> list[dict]:
    """The listing reads for this repo's host, in order. Each asks for names alone."""
    out = [{"host": "azure", "kind": "subscription", "tool": "azure", "source": "az account show",
            "cmd": ["az", "account", "show", "--query", "name", "--output", "json"]},
           {"host": "azure", "kind": "resource-group", "tool": "azure", "source": "az group list",
            "cmd": ["az", "group", "list", "--query", "[].name", "--output", "json"]}]
    if place.get("host") == "azure" and place.get("project"):
        org = ["--org", f"https://dev.azure.com/{place['org']}"] if place.get("org") else []
        out.append({"host": "azure-devops", "kind": "environment", "tool": "azure",
                    "source": "Azure DevOps environments list",
                    "cmd": ["az", "devops", "invoke", "--area", "distributedtask", "--resource", "environments",
                            "--route-parameters", f"project={place['project']}", "--http-method", "GET",
                            "--api-version", "7.1", "--query", "value[].name", "--output", "json", *org]})
    if place.get("host") == "github" and place.get("owner"):
        out.append({"host": "github", "kind": "environment", "tool": "github", "source": "GitHub environments list",
                    "cmd": ["gh", "api", "graphql", "-f", f"query={_GH_ENVIRONMENTS}", "-F",
                            f"owner={place['owner']}", "-F", f"name={place.get('repo', '')}"]})
    return out


def _names_of(read: dict, raw) -> list[str]:
    """The names a listing returned; anything else in the answer is never looked at."""
    if read["host"] == "github":
        raw = (((((raw or {}).get("data") or {}).get("repository") or {}).get("environments") or {})
               .get("nodes") or []) if isinstance(raw, dict) else []
        raw = [node.get("name") for node in raw if isinstance(node, dict)]
    elif isinstance(raw, str):
        raw = [raw]
    names = []
    for name in raw if isinstance(raw, list) else []:
        if isinstance(name, str) and name.strip() and "\n" not in name and name.strip() not in names:
            names.append(name.strip())
    return names


def listing(root: Path, place: dict) -> dict:
    """Run every listing read; the guard runs on each name before the next read. Returns marks, stops and gaps."""
    marks, unread, failed_tools = [], [], {}
    if os.environ.get("CRAV1_NO_HOST_LOOKUP"):
        reason = "host reads are off here (CRAV1_NO_HOST_LOOKUP is set)"
        return {"marks": [], "stopped": [], "unread": [{"what": WHAT[read["host"]], "source": read["source"],
                                                         "code": "lookup-off", "reason": reason}
                                                        for read in reads(place)]}
    for read in reads(place):
        if read["tool"] in failed_tools:
            # The same CLI already said why it could not read (not installed, not signed in): say it once.
            continue
        try:
            raw = host_read._call(read["tool"], read["cmd"], root)  # noqa: SLF001  the one host-call path
        except host_read.Unreadable as exc:
            if exc.code in ("cli-missing", "not-signed-in", "cli-not-runnable", "extension-missing", "lookup-off"):
                failed_tools[read["tool"]] = exc.code
            unread.append({"what": WHAT[read["host"]], "source": read["source"], "code": exc.code,
                           "reason": exc.message})
            continue
        for name in _names_of(read, raw):
            seen = verdict(name)
            marks.append({"env": name, "host": read["host"], "kind": read["kind"],
                          "production": seen["production"], "source": read["source"], "why": seen["why"]})
    return {"marks": marks, "unread": unread, "stopped": [mark["env"] for mark in marks if mark["production"]]}


def _mark_data(mark: dict) -> dict:
    return {key: mark[key] for key in ("env", "host", "kind", "production", "source")}


def new_marks(state: dict, marks: list[dict]) -> list[dict]:
    """The marks whose environment has no mark yet, or a different one."""
    from crav1_2.fold_types import env_key  # noqa: PLC0415

    known = state.get("envs") or {}
    out = []
    for mark in marks:
        before = known.get(env_key(mark)) or {}
        if any(before.get(key) != mark[key] for key in ("production", "source")):
            out.append(mark)
    return out


def _mark_line(mark: dict) -> str:
    state = "production: only its name was read" if mark["production"] else "not production"
    return f"- {mark['env']} ({HOST_LABEL[mark['host']]} {mark['kind'].replace('-', ' ')}): {state}."


def _sign_in(unread: list[dict]) -> str | None:
    codes = {row["code"] for row in unread}
    if "not-signed-in" in codes:
        tools = sorted({"gh auth login" if row["what"].startswith("GitHub") else "az login" for row in unread
                        if row["code"] == "not-signed-in"})
        return " and ".join(f"`{tool}`" for tool in tools)
    return None


def read_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    """``env read [repo <name>] [yes]``: list, guard, and (with yes) mark."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.repo import append_events, require_init, show_state  # noqa: PLC0415

    if rest:
        raise EngineError(f"Refused: env read takes optional repo <name> and yes. Words: {USAGE}.")
    require_init(project)
    root, repo_name = sg.code_root(project, name)
    place = host_read.host_of(host_read._remote_url(root))  # noqa: SLF001
    found = listing(root, place)
    marks, unread, stopped = found["marks"], found["unread"], found["stopped"]
    fresh = new_marks(show_state(project), marks)
    lines = [f"Read {len(marks)} environment name{'s' if len(marks) != 1 else ''}"
             f"{' in repo ' + repo_name if repo_name else ''}; nothing but names was read."]
    lines += [_mark_line(mark) for mark in marks]
    if stopped:
        lines.append(f"Stopped before any data read: {', '.join(stopped)} "
                     f"{'is' if len(stopped) == 1 else 'are'} production, so only the name was read.")
    lines += [f"Not read: {row['what']} ({row['source']}): {row['reason']}." for row in unread]
    result = {"marks": [_mark_data(mark) for mark in marks], "stopped": stopped, "unread": unread,
              "new": [_mark_data(mark) for mark in fresh]}
    command = wt.command("add-to-sot", "read-environment")
    if not marks:
        fix = _sign_in(unread)
        ending = (f"Run next:\nSign the host CLI in, then read again:\n{fix}\n" if fix else
                  f"Run next:\nRead again when a host can be read:\n`{command}`\n")
        check_ending(ending)
        return {"wrote": False, **result, "appended": [],
                "text": "\n".join(lines[1:] or ["Nothing could be read."]) + "\nNothing could be read, so nothing "
                        "was marked. Wrote nothing.\n", "ending": ending}
    if not yes:
        what = (f"Would append {len(fresh)} env.marked ({', '.join(mark['env'] for mark in fresh)})." if fresh
                else "Every mark is already in the log: would append nothing.")
        ending = f"Run next:\nSay yes to do exactly this; the skill adds yes to the same words:\n`{command}`\n"
        check_ending(ending)
        return {"wrote": False, **result, "appended": [], "text": "\n".join(lines) + f"\n{what} Wrote nothing.\n",
                "ending": ending}
    events = []
    login = host_read.signed_in(root) if any(mark["host"] == "github" for mark in fresh) else None
    for mark in fresh:
        data = _mark_data(mark)
        if login and mark["host"] == "github":
            data["login"] = login
        events.append(sg.event("env.marked", data))
    if events:
        append_events(project, events, host_root=root)
    ending = "Run next: nothing needed now.\n"
    check_ending(ending)
    return {"wrote": bool(events), **result, "appended": [event["type"] for event in events],
            "text": "\n".join(lines) + (f"\nAppended {len(events)} env.marked.\n" if events
                                        else "\nEvery mark was already in the log: appended nothing.\n"),
            "ending": ending}


def env_word(project, args: list[str]) -> dict:
    """``env guard|read|map`` (2.0.0-alpha.30)."""
    from crav1_2.ship_git import take_repo  # noqa: PLC0415

    if not args or args[0] not in WORDS:
        raise EngineError(f"Refused: env takes a word: {', '.join(WORDS)}. Words: {USAGE}.")
    word, rest = args[0], args[1:]
    if word == "guard":
        return guard_word(rest)
    rest, name = take_repo(rest)
    yes = bool(rest) and rest[-1] == "yes"
    if yes:
        rest = rest[:-1]
    return read_word(Path(project), rest, name, yes)


WORDS = ("guard", "read")
USAGE = "env guard <name>... | env read [repo <name>] [yes]"
