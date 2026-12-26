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

``env map [repo <name>] [yes]`` (the ``map-cicd`` word) reads the pipeline YAML with a line parser
(``crav1_2.pipeline_map``) and reads no host. With ``yes`` it appends one ``promotion.lined`` per new or changed
pipeline, environment and branch (with ``repo`` for a repo from the client repo record), so a rerun with nothing
changed appends nothing. Both words then rebuild the environments rollup (``render_environments``) from the fold.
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

# The environment words and their aliases (C126), one line per word: ``word: alias, alias``. A ``#`` line is a note
# and is skipped. Every alias is a whole-word token; ``pre prod`` is the pair of neighbouring tokens ``pre`` then
# ``prod``, which is pre-prod (``pre-production`` and ``prod-pre`` are production).
WORD_TABLE = """\
# word: the whole-word tokens that name it
dev: dev, development
test: test, testing
qa: qa
stage: stage, staging
uat: uat
pre-prod: preprod, pre prod
prod: prod, production, prd
live: live
"""


def parse_words(text: str) -> dict[str, str]:
    """An alias table as ``{token or 'pre prod' pair: word}``. Blank and ``#`` lines are skipped."""
    out: dict[str, str] = {}
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        word, aliases = (part.strip().lower() for part in line.split(":", 1))
        for alias in (alias.strip() for alias in aliases.split(",")):
            if alias:
                out[" ".join(alias.split())] = word
    return out


ALIASES = parse_words(WORD_TABLE)
PROD_WORDS = ("prod", "live")
PROD_TOKENS = tuple(token for token, word in ALIASES.items() if word in PROD_WORDS and " " not in token)
# The classes of one resource across its sources (C126; owner decision 2026-12-26). Only prod-only and shared trip
# the production guard, as a production name does; pre-prod does not, but it is read for shape only, after one yes.
CLASSES = ("prod-only", "shared", "pre-prod", "taken", "unmarked")
TRIPS = ("prod-only", "shared")
SHAPE_CLASSES = ("pre-prod", "shared", "prod-only")
_SPLIT = re.compile(r"[-_./\s]+")
T = TypeVar("T")


class ProductionStop(EngineError):
    """A data read was asked for an environment the guard marks production. Nothing was read."""


def tokens(name: str) -> list[str]:
    """The whole-word tokens of a name, in lower case: ``Sample-App_PROD.db`` gives sample, app, prod, db."""
    return [part for part in _SPLIT.split(str(name or "").strip().lower()) if part]


def _words_with_tokens(name: str) -> list[tuple[str, str]]:
    """(word, token) for every environment word in a name, in order. ``pre`` then ``prod`` is one pre-prod pair."""
    parts, out, at = tokens(name), [], 0
    while at < len(parts):
        pair = " ".join(parts[at:at + 2])
        if at + 1 < len(parts) and pair in ALIASES:
            out.append((ALIASES[pair], pair))
            at += 2
            continue
        if parts[at] in ALIASES:
            out.append((ALIASES[parts[at]], parts[at]))
        at += 1
    return out


def environment_words(name: str) -> list[str]:
    """The environment words a name says, through the alias table: ``sample-app-development`` gives dev."""
    return [word for word, _token in _words_with_tokens(name)]


def word_of(name: str) -> str | None:
    """The one environment word of a name: a production word wins, then pre-prod, then the first other word."""
    found = environment_words(name)
    return (next((word for word in found if word in PROD_WORDS), None)
            or ("pre-prod" if "pre-prod" in found else None) or (found[0] if found else None))


def class_of_word(word: str | None) -> str | None:
    """prod, pre-prod or non-prod for one environment word; None for no word."""
    if not word:
        return None
    return "prod" if word in PROD_WORDS else "pre-prod" if word == "pre-prod" else "non-prod"


def classify(sources: list[tuple[str, str | None]]) -> dict:
    """One resource's class across its sources, each ``(where the mark came from, environment word or None)``.

    Prod-only: only production marks, and no other source on this same resource says non-prod or pre-prod (a
    resource with a similar name is not a twin; only this resource's own sources count). Shared: one source says
    production and another non-prod or pre-prod. Pre-prod: a source says pre-prod and none says production. Taken:
    non-prod words only. Unmarked: no source names an environment."""
    marked = [(where, word) for where, word in sources if word]
    kinds = {class_of_word(word) for _where, word in marked}
    if not kinds:
        cls = "unmarked"
    elif "prod" in kinds:
        cls = "shared" if kinds - {"prod"} else "prod-only"
    elif "pre-prod" in kinds:
        cls = "pre-prod"
    else:
        cls = "taken"
    said = "; ".join(f"{where} says {word}" for where, word in marked)
    return {"class": cls, "production": cls in TRIPS, "sources": said,
            "words": sorted({word for _where, word in marked})}


def production_token(name: str) -> str | None:
    """The token that marks the name production, or None. Prod wins over every other environment word; the ``prod``
    of a ``pre`` then ``prod`` pair is pre-prod, not production (owner decision 2026-12-26)."""
    return next((token for word, token in _words_with_tokens(name) if word in PROD_WORDS), None)


def is_production(name: str) -> bool:
    return production_token(name) is not None


def verdict(name: str) -> dict:
    """One name's guard verdict: its tokens, whether it is production, and why, in plain words."""
    hit = production_token(name)
    word = word_of(name)
    why = (f"the whole word `{hit}` marks production" if hit
           else "`pre` then `prod` is pre-prod, not production" if word == "pre-prod"
           else "no whole word marks production (prod, production, prd, live)")
    return {"name": name, "tokens": tokens(name), "production": hit is not None, "why": why, "word": word}


def guarded_read(name: str, read: Callable[[], T], cls: str | None = None) -> T:
    """The one door for a data read of one environment: a production name, or a resource whose class is prod-only
    or shared with prod, stops before ``read`` runs. A pre-prod resource is not production; it is read for shape
    only, through ``shape_read`` (owner decision 2026-12-26)."""
    if is_production(name) or cls in TRIPS:
        why = verdict(name)["why"] if is_production(name) else f"it is {cls.replace('shared', 'shared with prod')}"
        raise ProductionStop(f"Refused: {name} is production ({why}). Nothing past its name was "
                             "read, and nothing will be: production data is never read.")
    return read()


class ShapeStop(EngineError):
    """A shape read was asked before the one yes for pre-prod, shared and prod-only resources. Nothing was read."""


# Shape and connections (C125): names, types, setting keys, routes, timers, links and secret names. A setting value
# is shown only when it is a resource id or a hostname; a secret value, a row or a blob is never kept.
_RESOURCE_ID = re.compile(r"^/subscriptions/[^\s]+$", re.I)
_HOSTNAME = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$", re.I)


def shown_value(value: object) -> bool:
    """True only for a value a shape read may show: a resource id or a hostname."""
    return isinstance(value, str) and bool(_RESOURCE_ID.match(value) or _HOSTNAME.match(value))


def shape_of(resource: dict) -> dict:
    """The shape of one resource: what a shape read may keep, and nothing else."""
    out: dict = {key: resource[key] for key in ("env", "name", "type", "host", "kind") if resource.get(key)}
    settings = resource.get("settings") or {}
    if isinstance(settings, dict) and settings:
        out["setting_keys"] = sorted(settings)
        shown = {key: value for key, value in settings.items() if shown_value(value)}
        if shown:
            out["setting_values"] = shown
    for key in ("routes", "timers", "links"):
        items = resource.get(key) or []
        if isinstance(items, list) and items:
            out[key] = [item for item in items if isinstance(item, str)]
    secrets = resource.get("secrets") or {}
    if secrets:
        out["secret_names"] = sorted(secrets if isinstance(secrets, (dict, list)) else [])
    return out


def shape_read(mark: dict, answered: bool) -> dict:
    """The one door for a pre-prod, shared or prod-only resource: shape and connections only, after the one yes."""
    if not answered:
        raise ShapeStop(f"Refused: {mark['env']} is {mark.get('class')}; it is read for shape and connections only, "
                        "and only after the one yes for pre-prod, shared and prod-only resources. Nothing was read.")
    return {**shape_of(env_detail(mark)), "shape_only": True}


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
                          "production": seen["production"], "source": read["source"], "why": seen["why"],
                          "word": seen["word"], **_class_fields(classify([("name", seen["word"])]))})
    return {"marks": marks, "unread": unread, "stopped": [mark["env"] for mark in marks if mark["production"]]}


def _class_fields(found: dict) -> dict:
    return {"class": found["class"], "production": found["production"], "sources": found["sources"]}


def _other_sources(rec: dict | None, source: str) -> list[tuple[str, str | None]]:
    """The sources an earlier mark of this same resource kept, other than its own name (C126): a resource's twin is
    another source on this resource, never a resource with a similar name."""
    if not rec:
        return []
    if rec.get("sources"):
        out = []
        for part in str(rec["sources"]).split("; "):
            where, _, word = part.rpartition(" says ")
            if where and where != "name" and word in set(ALIASES.values()):
                out.append((where, word))
        return out
    if rec.get("source") and rec.get("source") != source and rec.get("production"):
        return [(rec["source"], "prod")]
    return []


def resource_classes(state: dict, marks: list[dict]) -> list[dict]:
    """Each mark with its class across its sources: its own name, and what earlier marks of the same resource said
    (a 1.x marks line moved in, for example). Production follows the class: prod-only and shared trip the guard."""
    from crav1_2.fold_types import env_key  # noqa: PLC0415

    known = state.get("envs") or {}
    for mark in marks:
        sources = [("name", word_of(mark["env"])), *_other_sources(known.get(env_key(mark)), mark["source"])]
        mark.update(_class_fields(classify(sources)))
    return marks


def _mark_data(mark: dict) -> dict:
    data = {key: mark[key] for key in ("env", "host", "kind", "production", "source")}
    for key in ("class", "sources"):
        if mark.get(key):
            data[key] = mark[key]
    return data


def env_detail(mark: dict) -> dict:
    """What the live read takes for one environment once the guard let it through: its mark, and nothing past it.
    The one place a later data read of an environment goes; it runs only inside ``guarded_read``."""
    return _mark_data(mark)


def environment_reads(marks: list[dict], shape: bool | None = None) -> dict:
    """Every environment's read through the one door (2.0.0-alpha.47, 3.15): ``guarded_read`` once per environment,
    so a production name stops before its read runs. Returns what was read and what stopped.

    A pre-prod, shared or prod-only resource is read for shape and connections only, through ``shape_read``, and only
    when ``shape`` is True (the one yes); False is the no, and None means the question is not answered yet."""
    read, stopped, shaped, declined, pending = [], [], [], [], []
    for mark in marks:
        cls = mark.get("class")
        if cls != "pre-prod":
            try:
                trips = [cls] if cls in TRIPS else []
                read.append(guarded_read(mark["env"], lambda mark=mark: env_detail(mark), *trips))
                continue
            except ProductionStop:
                stopped.append(mark["env"])
        if cls not in SHAPE_CLASSES:
            continue
        if shape:
            shaped.append(shape_read(mark, True))
        else:
            (declined if shape is False else pending).append(mark["env"])
    return {"read": read, "stopped": stopped, "shaped": shaped, "declined": declined, "pending": pending}


def new_marks(state: dict, marks: list[dict]) -> list[dict]:
    """The marks whose environment has no mark yet, or a different one."""
    from crav1_2.fold_types import env_key  # noqa: PLC0415

    known = state.get("envs") or {}
    out = []
    for mark in marks:
        before = known.get(env_key(mark)) or {}
        if any(before.get(key) != mark.get(key) for key in ("production", "source", "class")):
            out.append(mark)
    return out


def _mark_line(mark: dict, shaped: bool = False) -> str:
    """One resource's line. A shared line says ``shared with prod`` and shows both sources; a prod-only line read
    for shape says ``Seen in <host> prod.``, ``prod only`` and ``Shape and connections only.`` (C125)."""
    host, cls = HOST_LABEL[mark["host"]], mark.get("class")
    where = f"- {mark['env']} ({host} {mark['kind'].replace('-', ' ')}): "
    said = f" ({mark['sources']})" if mark.get("sources") else ""
    if cls == "prod-only":
        return where + (f"Seen in {host} prod. prod only{said}. Shape and connections only." if shaped
                        else f"production, prod only{said}: only its name was read.")
    if cls == "shared":
        words = [word for word in (environment_words(mark["env"]) or ["prod"]) if word not in PROD_WORDS]
        seen = f" Seen in {host} {words[0]}. Shape and connections only." if shaped and words else ""
        return where + f"shared with prod{said}: production, only its name was read.{seen}"
    if cls == "pre-prod":
        return where + (f"Seen in {host} pre-prod{said}. Shape and connections only." if shaped
                        else f"pre-prod, not production{said}: only its name was read.")
    if cls == "taken":
        return where + f"not production. Seen in {host} {word_of(mark['env'])}."
    if mark["production"]:
        return where + "production: only its name was read."
    return where + "not production, no environment word (unmarked)."


SHAPE_ANSWERS = ("read-shape", "skip-shape")


def shape_card(marks: list[dict]) -> str:
    """The one yes or no card for pre-prod, shared and prod-only resources together (C125). Every class is listed,
    and a class with none says so."""
    names = {cls: [mark["env"] for mark in marks if mark.get("class") == cls] for cls in SHAPE_CLASSES}
    label = {"pre-prod": "Pre-prod", "shared": "Shared with prod", "prod-only": "Prod-only"}
    listed = " ".join(f"{label[cls]}: {', '.join(names[cls]) or 'none'}." for cls in SHAPE_CLASSES)
    return (f"{listed}\nCard: Read these for shape and connections only?\n"
            "1. **Yes, read them for shape and connections only**: names, types, setting keys, routes, timers, "
            "links and secret names; a value only when it is a resource id or a hostname; never data or a secret "
            "value. Add `read-shape` to the same words.\n"
            "2. **No, leave them unread**: they are listed as not read, and a prod-only one stays in Skipped. Add "
            "`skip-shape` to the same words.\n")


def named_stop(named: list[str]) -> str | None:
    """The production word a request names, or None (C125): naming production, prod or live stops the whole read,
    even beside a non-prod word."""
    return next((word for word in named if production_token(word)), None)


def _sign_in(unread: list[dict]) -> str | None:
    codes = {row["code"] for row in unread}
    if "not-signed-in" in codes:
        tools = sorted({"gh auth login" if row["what"].startswith("GitHub") else "az login" for row in unread
                        if row["code"] == "not-signed-in"})
        return " and ".join(f"`{tool}`" for tool in tools)
    return None


def read_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    """``env read [repo <name>] [<environment word>...] [read-shape | skip-shape] [yes]``: list, guard, and (with
    yes) mark. Named environment words keep only the resources that say them; naming production stops the read."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.repo import append_events, require_init, show_state  # noqa: PLC0415

    answers = [word for word in rest if word in SHAPE_ANSWERS]
    if len(set(answers)) > 1:
        raise EngineError("Refused: answer the shape question once: read-shape or skip-shape.")
    shape = None if not answers else answers[0] == "read-shape"
    named = [word for word in rest if word not in SHAPE_ANSWERS]
    command = wt.command("add-to-sot", "read-environment")
    hit = named_stop(named)
    if hit:
        ending = f"Run next:\nRead again, naming only a non-production environment, or none:\n`{command}`\n"
        check_ending(ending)
        return {"wrote": False, "marks": [], "stopped": [], "unread": [], "new": [], "appended": [],
                "named_stop": hit,
                "text": f"Stopped: you named production (`{hit}`). Production data is never read, so the read "
                        "stopped before it started and lists no resource. Wrote nothing.\n", "ending": ending}
    unknown = [word for word in named if not environment_words(word)]
    if unknown:
        raise EngineError(f"Refused: {unknown[0]} is not an environment word ({', '.join(sorted(set(ALIASES.values())))}"
                          f"). Words: {USAGE}.")
    require_init(project)
    root, repo_name = sg.code_root(project, name)
    place = host_read.host_of(host_read._remote_url(root))  # noqa: SLF001
    found = listing(root, place)
    marks, unread = found["marks"], found["unread"]
    if named:
        wanted = {word for item in named for word in environment_words(item)}
        marks = [mark for mark in marks if set(environment_words(mark["env"])) & wanted]
    state = show_state(project)
    resource_classes(state, marks)
    reads = environment_reads(marks, shape)  # the guard on every environment's read, production stops
    stopped = reads["stopped"]
    shaped = {row["env"] for row in reads["shaped"]}
    fresh = new_marks(state, marks)
    lines = [f"Read {len(marks)} environment name{'s' if len(marks) != 1 else ''}"
             f"{' in repo ' + repo_name if repo_name else ''}; nothing but names was read."]
    lines += [_mark_line(mark, mark["env"] in shaped) for mark in marks]
    if stopped:
        lines.append(f"Stopped before any data read: {', '.join(stopped)} "
                     f"{'is' if len(stopped) == 1 else 'are'} production, so only the name was read.")
    by_name = {mark["env"]: mark for mark in marks}
    if reads["declined"]:
        lines.append("Not read, as you said no to the shape read: " + ", ".join(reads["declined"]) + ".")
        lines += [f"Skipped: {env_name} ({by_name[env_name].get('sources') or 'name says prod'}), prod only."
                  for env_name in reads["declined"] if by_name[env_name].get("class") == "prod-only"]
    if reads["pending"]:
        lines.append("Not read yet: " + ", ".join(reads["pending"]) + " wait for the shape answer.")
    lines += [f"Not read: {row['what']} ({row['source']}): {row['reason']}." for row in unread]
    result = {"marks": [_mark_data(mark) for mark in marks], "stopped": stopped, "unread": unread,
              "new": [_mark_data(mark) for mark in fresh], "shaped": reads["shaped"],
              "declined": reads["declined"], "pending": reads["pending"],
              "skipped": [env_name for env_name in reads["declined"] if by_name[env_name].get("class") == "prod-only"]}
    if reads["pending"]:
        lines.append(shape_card(marks).rstrip("\n"))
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
    # Every host event names the signed-in login: GitHub marks the GitHub login, and since 2.0.0-alpha.47 Azure and
    # Azure DevOps marks the Azure login (az account show), each read once.
    logins: dict[str, str | None] = {}
    for mark in fresh:
        data = _mark_data(mark)
        family = "github" if mark["host"] == "github" else "azure"
        if family not in logins:
            logins[family] = host_read.signed_in_on(root, family)
        if logins[family]:
            data["login"] = logins[family]
        events.append(sg.event("env.marked", data))
    if events:
        append_events(project, events, host_root=root)
    wrote = write_page(project)
    ending = wt.run_next("Map which branch each pipeline takes to these environments:", "add-to-sot", "map-cicd")
    return {"wrote": bool(events or wrote), **result, "appended": [event["type"] for event in events],
            "pages": wrote,
            "text": "\n".join(lines) + (f"\nAppended {len(events)} env.marked." if events
                                        else "\nEvery mark was already in the log: appended nothing.")
                    + (" Rebuilt the environments page.\n" if wrote else "\n"),
            "ending": ending}


# The environments rollup ---------------------------------------------------------


def _cell(value: object) -> str:
    return str(value).replace("|", "/").replace("\n", " ")


def production_of(state: dict, name: str) -> str:
    """yes or no from the marks of that name (any host); with no mark, the guard's verdict on the name alone."""
    marks = [rec for rec in (state.get("envs") or {}).values() if rec.get("env") == name]
    if marks:
        return "yes" if any(rec.get("production") for rec in marks) else "no"
    return "yes (by name)" if is_production(name) else "not marked"


def _last_seen(state: dict, name: str, line: dict | None = None) -> str:
    times = [rec.get("at") or "" for rec in (state.get("envs") or {}).values() if rec.get("env") == name]
    if line:
        times.append(line.get("at") or "")
    return max(times)[:10] if any(times) else ""


def lines_of(state: dict, repo_name: str | None = None, *, every: bool = False) -> list[dict]:
    """The folded promotion lines of one repo (None: the kit's own), or of every repo, in a stable order."""
    rows = [rec for rec in (state.get("promotion") or {}).values() if every or rec.get("repo") == repo_name]
    return sorted(rows, key=lambda rec: (rec.get("repo") or "", rec["pipeline"], rec["order"], rec["env"],
                                         rec["branch"]))


def render_environments(state: dict) -> str:
    """``environments.md``: one row per promotion line and per marked environment with none; unresolved values below."""
    lines = ["# Environments", "",
             "Which branch each pipeline takes to which environment, and which environments are production. "
             "Generated from the environment marks (read-environment) and the promotion lines (map-cicd); "
             "only names were read.", "",
             "| Environment | Branch | Pipeline | Order | Production | Last seen |", "| --- | --- | --- | --- | --- | --- |"]
    every = lines_of(state, every=True)
    resolved = [rec for rec in every if not rec.get("unresolved")]
    for rec in resolved:
        pipeline = f"{rec['repo']}: {rec['pipeline']}" if rec.get("repo") else rec["pipeline"]
        cells = [rec["env"], rec["branch"], pipeline, rec["order"], production_of(state, rec["env"]),
                 _last_seen(state, rec["env"], rec)]
        lines.append("| " + " | ".join(_cell(cell) for cell in cells) + " |")
    lined = {rec["env"] for rec in resolved}
    marked = sorted({rec["env"] for rec in (state.get("envs") or {}).values()} - lined)
    for name in marked:
        cells = [name, "-", "-", "-", production_of(state, name), _last_seen(state, name) or "-"]
        lines.append("| " + " | ".join(_cell(cell) for cell in cells) + " |")
    if not resolved and not marked:
        lines.append("| (none) | - | - | - | - | - |")
    open_rows = [rec for rec in every if rec.get("unresolved")]
    if open_rows:
        lines += ["", "## Unresolved", "",
                  "A value the YAML does not give as plain text is listed as written, never guessed."]
        for rec in open_rows:
            pipeline = f"{rec['repo']}: {rec['pipeline']}" if rec.get("repo") else rec["pipeline"]
            where = f" (in {rec['source']})" if rec.get("source") else ""
            for field in rec["unresolved"]:
                lines.append(f"- `{_cell(pipeline)}`{where}, order {rec['order']}: {field} `{_cell(rec[field])}` "
                             f"is unresolved (environment `{_cell(rec['env'])}`, branch `{_cell(rec['branch'])}`).")
    return "\n".join(lines) + "\n"


def write_page(project: Path) -> list[str]:
    """Rebuild the environments rollup after a mark or a line was appended, whether views are on or not."""
    from crav1_2.generated import ENV_VIEW  # noqa: PLC0415
    from crav1_2.view_run import log_tip, view_state, write_views  # noqa: PLC0415

    return write_views(project, view_state(project), upto=log_tip(project), only={ENV_VIEW})["wrote"]


# env map ----------------------------------------------------------------------------


def _line_data(line: dict, repo_name: str | None) -> dict:
    data = {"pipeline": line["pipeline"], **({"repo": repo_name} if repo_name else {}), "env": line["env"],
            "branch": line["branch"], "order": line["order"]}
    for key in ("source", "unresolved"):
        if line.get(key):
            data[key] = line[key]
    return data


def new_lines(state: dict, lines: list[dict]) -> list[dict]:
    """The lines the fold does not hold as they are (a new line, or a new order, source or unresolved list)."""
    from crav1_2.fold_types import line_key  # noqa: PLC0415

    known = state.get("promotion") or {}
    out = []
    for data in lines:
        before = known.get(line_key(data)) or {}
        if any(before.get(key) != data.get(key) for key in ("order", "source", "unresolved")) or not before:
            out.append(data)
    return out


def _line_text(line: dict) -> str:
    where = f", from {line['source']}" if line.get("source") else ""
    gaps = f"; unresolved {' and '.join(line['unresolved'])}, kept as written" if line.get("unresolved") else ""
    return f"- {line['pipeline']}: {line['env']} from {line['branch']}, order {line['order']}{where}{gaps}."


def map_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    """``env map [repo <name>] [yes]``: the pipeline YAML to promotion lines, and the environments rollup."""
    from crav1_2 import pipeline_map  # noqa: PLC0415
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.generated import ENV_VIEW  # noqa: PLC0415
    from crav1_2.repo import append_events, require_init, show_state  # noqa: PLC0415

    if rest:
        raise EngineError(f"Refused: env map takes optional repo <name> and yes. Words: {USAGE}.")
    require_init(project)
    root, repo_name = sg.code_root(project, name)
    found = pipeline_map.scan(root)
    lines = [_line_data(line, repo_name) for line in found["lines"]]
    fresh = new_lines(show_state(project), lines)
    where = f" in repo {repo_name}" if repo_name else ""
    text = [f"Read {len(found['files'])} pipeline file{'s' if len(found['files']) != 1 else ''}{where}: "
            f"{len(lines)} promotion line{'s' if len(lines) != 1 else ''}."]
    text += [_line_text(line) for line in lines]
    text += [f"Not read: {problem}." for problem in found["problems"]]
    result = {"files": found["files"], "lines": lines, "new": fresh, "problems": found["problems"],
              "unresolved": [line for line in lines if line.get("unresolved")]}
    command = wt.command("add-to-sot", "map-cicd")
    if not lines:
        ending = "Run next: nothing needed now.\n"
        check_ending(ending)
        return {"wrote": False, **result, "appended": [],
                "text": "\n".join(text) + "\nNo pipeline here deploys to an environment. Wrote nothing.\n",
                "ending": ending}
    if not yes:
        what = (f"Would append {len(fresh)} promotion.lined and rebuild {ENV_VIEW}." if fresh
                else "Every line is already in the log: would append nothing.")
        ending = f"Run next:\nSay yes to do exactly this; the skill adds yes to the same words:\n`{command}`\n"
        check_ending(ending)
        return {"wrote": False, **result, "appended": [], "text": "\n".join(text) + f"\n{what} Wrote nothing.\n",
                "ending": ending}
    events = [sg.event("promotion.lined", data) for data in fresh]
    if events:
        append_events(project, events, host_root=root)
    wrote = write_page(project)
    ending = wt.run_next("Preview the release pull request from these lines:", "ship", "release-pr")
    return {"wrote": bool(events or wrote), **result, "appended": [event["type"] for event in events],
            "pages": wrote,
            "text": "\n".join(text) + (f"\nAppended {len(events)} promotion.lined." if events
                                       else "\nEvery line was already in the log: appended nothing.")
                    + (f" Rebuilt {ENV_VIEW}.\n" if wrote else "\n"),
            "ending": ending}


# Pipeline runs and the promotion report -----------------------------------------------


def run_names(root: Path, pipeline: str) -> set[str]:
    """The names a host gives a run of this pipeline: a GitHub workflow's ``name:``, the file's stem, and for the
    default Azure file, the repo name (the name Azure DevOps gives a pipeline made from it)."""
    from crav1_2 import pipeline_map  # noqa: PLC0415

    stem = pipeline.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    names = {stem}
    if pipeline.startswith(pipeline_map.GITHUB_DIR + "/"):
        names.add(pipeline)  # GitHub names a workflow with no name: by its path
        try:
            doc = pipeline_map.parse((Path(root) / pipeline).read_bytes().decode("utf-8-sig"))
        except (OSError, UnicodeError, pipeline_map.YamlError):
            doc = None
        if isinstance(doc, dict) and isinstance(doc.get("name"), str):
            names.add(doc["name"])
    elif stem.startswith("azure-pipelines"):
        repo = host_read.host_of(host_read._remote_url(root)).get("repo")  # noqa: SLF001
        if repo:
            names.add(repo)
    return names


def runs_on(root: Path, branch: str, pipelines: list[str]) -> dict:
    """The latest run on ``branch`` of each pipeline, read once through ``ci-status branch`` (read-only)."""
    read = host_read.host_word(root, "ci-status", ["branch", branch])
    rows = []
    for pipeline in pipelines:
        if read["read"] != "ok":
            rows.append({"pipeline": pipeline, "state": "not read", "link": None, "run": None})
            continue
        names = run_names(root, pipeline)
        hit = next((row for row in read["checks"] if row["name"] in names), None)
        rows.append({"pipeline": pipeline, "state": hit["state"] if hit else "no run",
                     "link": hit["link"] if hit else None, "run": hit["name"] if hit else None})
    return {"read": read["read"], "reason": read.get("reason") or "", "rows": rows}


def run_state(row: dict) -> str:
    link = f" {row['link']}" if row.get("link") else ""
    return {"no run": "no run seen yet", "not read": "not read"}.get(row["state"], row["state"]) + link


def run_line(row: dict) -> str:
    return f"- {row['pipeline']}: {run_state(row)}"


def mapped_pipelines(state: dict, repo_name: str | None, branch: str) -> list[str]:
    """The pipelines whose promotion lines take this branch to an environment."""
    return sorted({line["pipeline"] for line in lines_of(state, repo_name)
                   if line["branch"] == branch and not line.get("unresolved")})


def after_merge(project: Path, root: Path, repo_name: str | None, base: str, slug: str) -> dict | None:
    """The pipeline-run check after a merge (C117, C118): the runs on the base branch for the pipelines mapped to it.

    Read-only; None when no pipeline is mapped to the base. A failed run names the fix-bug word, seen in ci.
    """
    from crav1_2.repo import show_state  # noqa: PLC0415

    pipelines = mapped_pipelines(show_state(project), repo_name, base)
    if not pipelines:
        return None
    found = runs_on(root, base, pipelines)
    lines = [f"Pipeline runs on {base}:", *(run_line(row) for row in found["rows"])]
    if found["read"] != "ok":
        lines.append(f"The runs could not be read: {found['reason']}. Nothing is assumed about them.")
    failed = [row["pipeline"] for row in found["rows"] if row["state"] in ("fail", "cancelled")]
    return {"lines": lines, "failed": failed, "rows": found["rows"],
            "fix": wt.command("build", "fix-bug", slug, '"<what fails>"', "seen-in-ci") if failed else None}


def merge_ending(check: dict | None, plain: str) -> str:
    """The merge ending with one line per mapped pipeline; a failed run makes fix-bug the next step."""
    if not check:
        return plain
    if check["failed"]:
        why = f"A run failed on {', '.join(check['failed'])}; when it is a bug, name its lane:"
        text = "Run next:\n" + "\n".join(check["lines"]) + f"\n{why}\n`{check['fix']}`\n"
    else:
        text = "Run next:\n" + "\n".join(check["lines"]) + "\n" + plain[len("Run next:\n"):]
    check_ending(text)
    return text


def _contains(root: Path, head: str, branch: str, remote_name: str | None) -> str:
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    ref = next((ref for ref in ((f"refs/remotes/{remote_name}/{branch}",) if remote_name else ())
                + (f"refs/heads/{branch}",) if sg.out(root, "rev-parse", "--verify", "-q", ref)), None)
    if ref is None:
        return f"there is no branch {branch} here"
    inside = sg.git(root, "merge-base", "--is-ancestor", head, ref).returncode == 0
    return f"{branch} has its commits" if inside else f"{branch} does not have them yet"


def promotion_word(project: Path, rest: list[str], name: str | None) -> dict:
    """``ship promotion <branch> [repo <name>]`` (show-promotion, C130): where the branch's commits stand per
    environment, from the marks, the promotion lines and the latest runs. Read-only; writes nothing."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.event_types import BRANCH_NAME  # noqa: PLC0415
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415
    from crav1_2.ship_release import name_rank, promotion_pair  # noqa: PLC0415

    if len(rest) != 1 or not BRANCH_NAME.fullmatch(rest[0]) or ".." in rest[0]:
        raise EngineError("Refused: ship promotion takes one branch name, then optional repo <name>.")
    branch = rest[0]
    require_init(project)
    state = show_state(project)
    root, repo_name = sg.code_root(project, name)
    remote_name = sg.remote(root)
    head = next((sg.out(root, "rev-parse", "--verify", "-q", ref) for ref in
                 ((f"refs/remotes/{remote_name}/{branch}",) if remote_name else ()) + (f"refs/heads/{branch}",)
                 if sg.out(root, "rev-parse", "--verify", "-q", ref)), "")
    if not head:
        raise EngineError(f"Refused: there is no branch {branch} here. Fetch it, or name another.")
    lines = lines_of(state, repo_name)
    if not lines:
        return {"wrote": False, "branch": branch, "environments": [],
                "text": f"There are no promotion lines for this repo yet, so where {branch} stands is not known. "
                        "Wrote nothing.\n",
                "ending": wt.run_next("Map which branch each pipeline takes to which environment:", "add-to-sot",
                                      "map-cicd")}
    resolved = [line for line in lines if not line.get("unresolved")]
    resolved.sort(key=lambda line: (name_rank(line["env"]) if name_rank(line["env"]) is not None else 99,
                                    line["order"], line["env"], line["branch"]))
    runs: dict[str, dict] = {}
    rows, text = [], [f"Where {branch} ({head[:12]}) stands{' in repo ' + repo_name if repo_name else ''}:"]
    for line in resolved:
        target = line["branch"]
        usable_branch = "*" not in target and not target.startswith("tag ") and bool(BRANCH_NAME.fullmatch(target))
        where = _contains(root, head, target, remote_name) if usable_branch else f"deploys from {target}"
        if usable_branch and target not in runs:
            runs[target] = runs_on(root, target, sorted({row["pipeline"] for row in resolved
                                                         if row["branch"] == target}))
        run = next((row for row in (runs.get(target) or {}).get("rows", []) if row["pipeline"] == line["pipeline"]),
                   None)
        production = production_of(state, line["env"])
        rows.append({"env": line["env"], "branch": target, "pipeline": line["pipeline"], "order": line["order"],
                     "production": production, "where": where, "run": run})
        latest = f"; latest run: {run_state(run)}" if run else ""
        text.append(f"- {line['env']} (production: {production}; {line['pipeline']}, order {line['order']}): "
                    f"{where}{latest}")
    for line in lines:
        if line.get("unresolved"):
            text.append(f"- unresolved in {line['pipeline']}: environment `{line['env']}` from `{line['branch']}`; "
                        "not guessed.")
    pair, _has = promotion_pair(state, repo_name)
    ending = "Run next: nothing needed now.\n"
    if pair and any(row["branch"] == pair[0] and row["where"].endswith("has its commits") for row in rows) and \
            any(row["branch"] == pair[1] and row["where"].endswith("does not have them yet") for row in rows):
        ending = wt.run_next(f"{pair[0]} has commits {pair[1]} lacks; preview the release pull request:", "ship",
                             "release-pr")
    check_ending(ending)
    return {"wrote": False, "branch": branch, "head": head, "environments": rows,
            "text": "\n".join(text) + "\nRead-only: wrote nothing.\n", "ending": ending}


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
    handler = read_word if word == "read" else map_word
    return handler(Path(project), rest, name, yes)


WORDS = ("guard", "read", "map")
USAGE = ("env guard <name>... | env read [repo <name>] [<environment word>...] [read-shape | skip-shape] [yes] | "
         "env map [repo <name>] [yes]")
