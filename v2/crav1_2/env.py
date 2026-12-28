"""``env``: environments and release lines (2.0.0-alpha.30).

``env guard <name>...`` turns the 1.x production rules into one script. A name is split into whole-word tokens on
``-``, ``_``, ``.``, ``/`` and spaces, in lower case. ``prod``, ``production``, ``prd`` and ``live`` mark production;
a token only counts whole, so ``product-api`` is not production. Prod wins: a name that also says ``test`` (or any
other environment word) is production all the same. The pair ``pre`` then ``prod`` (``pre-prod``, ``pre_prod``,
``pre.prod``) is pre-prod, not production (C126); ``pre-production`` and ``prod-pre`` are production. The release
rank (``ship_release.name_rank``) takes the same verdict. Every environment word is read through one table
(``ENV_WORDS``, C126): dev (development), test (testing), stage (staging), uat, pre-prod (preprod), prod (production,
prd) and live; a guard line names the words a name says. The word writes nothing.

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
when nothing could be read at all, nothing is written. ``for <words>...`` carries the environment words of the
request that starts the read (C125): when they name production, prod or live (prod wins, beside test or dev too),
the read stops before any host is asked, lists no resource and writes nothing. A pre-prod, shared-with-prod or
prod-only resource is never read in full: the preview carries one yes or no card for all three together;
``env read shape`` reads them for shape and connections only (``shape_read``), and ``env read no-shape`` lists them
as not read, a prod-only resource in Skipped. Every listed resource has exactly one class (``classify``, C126):
prod-only (production with no non-prod twin), shared with prod, pre-prod, taken (non-prod) or unmarked; its mark
line shows it. On an Azure DevOps repo the read also prints the Azure Boards task type and done-state lines
(``boards_lines``, C126), and with ``yes`` appends them once per project as one ``boards.lined``.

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

# The environment words and their aliases (C126): the one table every environment word is read through, whole words
# only (``device`` is not dev, ``testing`` is test). dev, test, stage and uat are non-prod; pre-prod is pre-prod, and
# so is the pair ``pre`` then ``prod``; prod and live are production, and prod wins.
ENV_WORDS = {"dev": ("dev", "development"), "test": ("test", "testing"), "stage": ("stage", "staging"),
             "uat": ("uat",), "pre-prod": ("preprod",), "prod": ("prod", "production", "prd"), "live": ("live",)}
WORD_CLASS = {"dev": "non-prod", "test": "non-prod", "stage": "non-prod", "uat": "non-prod", "pre-prod": "pre-prod",
              "prod": "prod", "live": "prod"}
ALIASES = {alias: word for word, aliases in ENV_WORDS.items() for alias in aliases}
PROD_TOKENS = tuple(alias for alias, word in ALIASES.items() if WORD_CLASS[word] == "prod")
PREPROD_TOKENS = tuple(alias for alias, word in ALIASES.items() if WORD_CLASS[word] == "pre-prod")
NONPROD_TOKENS = tuple(alias for alias, word in ALIASES.items() if WORD_CLASS[word] == "non-prod")
_SPLIT = re.compile(r"[-_./\s]+")
T = TypeVar("T")


class ProductionStop(EngineError):
    """A data read was asked for an environment the guard marks production. Nothing was read."""


def tokens(name: str) -> list[str]:
    """The whole-word tokens of a name, in lower case: ``Sample-App_PROD.db`` gives sample, app, prod, db."""
    return [part for part in _SPLIT.split(str(name or "").strip().lower()) if part]


def pre_prod_pair(found: list[str], at: int) -> bool:
    """Whether the token at ``at`` is the ``prod`` of the pair ``pre`` then ``prod`` (C126): that pair is pre-prod,
    and its ``prod`` is not production. Order matters: ``prod-pre`` is production, and so is ``pre-production``."""
    return found[at] == "prod" and at > 0 and found[at - 1] == "pre"


def env_words(name: str) -> list[tuple[str, str]]:
    """The environment words of a name, in order, through the one table: (the token as written, its word).
    ``Sample-Testing.db`` gives (testing, test); the pair ``pre`` then ``prod`` is one word, (pre-prod, pre-prod)."""
    found, out = tokens(name), []
    for at, token in enumerate(found):
        if token == "pre" and at + 1 < len(found) and found[at + 1] == "prod":
            out.append(("pre-prod", "pre-prod"))
        elif token in ALIASES and not pre_prod_pair(found, at):
            out.append((token, ALIASES[token]))
    return out


def production_token(name: str) -> str | None:
    """The token that marks the name production, or None. Prod wins over every other environment word; the ``prod``
    of the pre-prod pair is not a production token."""
    return next((token for token, word in env_words(name) if WORD_CLASS[word] == "prod"), None)


def is_production(name: str) -> bool:
    return production_token(name) is not None


def says_pre_prod(name: str) -> bool:
    """Whether the name says pre-prod: the token ``preprod``, or the pair ``pre`` then ``prod``."""
    return any(WORD_CLASS[word] == "pre-prod" for _token, word in env_words(name))


def verdict(name: str) -> dict:
    """One name's guard verdict: its tokens, its environment words, whether it is production, and why."""
    hit = production_token(name)
    if hit:
        why = f"the whole word `{hit}` marks production"
    elif says_pre_prod(name):
        why = "it says pre-prod, which is not production (prod, production, prd, live)"
    else:
        why = "no whole word marks production (prod, production, prd, live)"
    words = []
    for _token, word in env_words(name):
        if word not in words:
            words.append(word)
    return {"name": name, "tokens": tokens(name), "words": words, "production": hit is not None, "why": why}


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
             + (f" Environment words: {', '.join(row['words'])}." if row["words"] else "") for row in rows]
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
                          "words": seen["words"]})
    return {"marks": marks, "unread": unread, "stopped": [mark["env"] for mark in marks if mark["production"]]}


def _mark_data(mark: dict) -> dict:
    return {key: mark[key] for key in ("env", "host", "kind", "production", "source")}


def _shown(mark: dict) -> dict:
    """One mark as the read returns it: its event data, its environment words, its class and its twins (C126)."""
    return {**_mark_data(mark), "words": list(mark.get("words") or []), "class": mark.get("class"),
            "twins": list(mark.get("twins") or [])}


def env_detail(mark: dict) -> dict:
    """What the live read takes for one environment once the guard let it through: its mark, and nothing past it.
    The one place a later data read of an environment goes; it runs only inside ``guarded_read``."""
    return _mark_data(mark)


# The five classes (C125, C126) ----------------------------------------------------------
# Every resource has one class: prod-only, shared with prod, pre-prod, taken or unmarked. Pre-prod, shared-with-prod
# and prod-only resources are read for shape and connections only, and only after one yes; never in full. Shared and
# prod-only trip the production guard; pre-prod does not, but is never read in full either. A name's own production
# verdict is the guard's, unchanged; the sources beside it are the earlier marks in the log from another source (a
# 1.x marks line the move brought over), so a name that says dev with a line that says prod is shared with prod.
CLASSES = ("prod-only", "shared", "pre-prod", "taken", "unmarked")
SHAPE_ONLY = ("pre-prod", "shared", "prod-only")
TRIPS = ("shared", "prod-only")
CLASS_LABEL = {"pre-prod": "pre-prod", "shared": "shared with prod", "prod-only": "prod only", "taken": "taken",
               "unmarked": "unmarked"}


class ShapeOnly(EngineError):
    """A full read was asked for a pre-prod resource: it is read for shape and connections only. Nothing was read."""


def name_says(name: str) -> str | None:
    """What one name says as a source, through the word table: the production word (the guard's verdict), else the
    pre-prod word, else the first non-prod word, else None. The stricter class wins."""
    found = env_words(name)
    for kind in ("prod", "pre-prod", "non-prod"):
        hit = next((token for token, word in found if WORD_CLASS[word] == kind), None)
        if hit:
            return hit
    return None


def _says_class(word: str | None) -> str | None:
    """The class one token says, through the word table (the pre-prod pair is written ``pre-prod``)."""
    if word == "pre-prod":
        return "pre-prod"
    return WORD_CLASS[ALIASES[word]] if word in ALIASES else None


def earlier_sources(project: Path, listed: set[str]) -> dict[str, dict[str, bool]]:
    """Per mark key, the earlier marks in the log from a source that is not a listing (a 1.x marks line): source to
    whether it said production. The latest mark of each source wins."""
    from crav1_2.fold_types import env_key  # noqa: PLC0415
    from crav1_2.repo import read_all_events  # noqa: PLC0415

    out: dict[str, dict[str, bool]] = {}
    for event in read_all_events(project):
        data = event.get("data") or {}
        if event.get("type") != "env.marked" or data.get("source") in listed or not data.get("source"):
            continue
        out.setdefault(env_key(data), {})[data["source"]] = bool(data.get("production"))
    return out


def _sources(mark: dict, earlier: dict[str, dict[str, bool]]) -> list[tuple[str, str]]:
    """Every source on this one resource, as (what it says, its text): the name, then each earlier mark of the same
    host, kind and name from another source. A mark on another resource, however alike its name, is not one."""
    from crav1_2.fold_types import env_key  # noqa: PLC0415

    word = name_says(mark["env"])
    sources = [(_says_class(word), f"the name says {word} ({mark['source']})")] if word else []
    for source, production in (earlier.get(env_key(mark)) or {}).items():
        sources.append(("prod" if production else "non-prod", f"{source} says {'prod' if production else 'not prod'}"))
    return sources


def classify(marks: list[dict], earlier: dict[str, dict[str, bool]]) -> list[dict]:
    """Give every mark exactly one of the five classes, with its sources and its twins (C125, C126), the stricter
    class first:

    - prod-only: a source says production and the resource has no non-prod twin;
    - shared (with prod): a source says production and it has a non-prod twin, another source on this same resource
      (host, kind and name) that says non-prod or pre-prod; a similar name elsewhere is not a twin;
    - pre-prod: a source says pre-prod and none says production;
    - taken: a source says non-prod and none says production or pre-prod;
    - unmarked: no source says an environment word.

    A shared or prod-only mark is production. Taken and unmarked marks are read as before."""
    for mark in marks:
        sources = _sources(mark, earlier)
        says = {kind for kind, _text in sources}
        mark["twins"] = [text for kind, text in sources if kind in ("non-prod", "pre-prod")] if "prod" in says else []
        if "prod" in says:
            mark["class"] = "shared" if mark["twins"] else "prod-only"
        elif "pre-prod" in says:
            mark["class"] = "pre-prod"
        elif "non-prod" in says:
            mark["class"] = "taken"
        else:
            mark["class"] = "unmarked"
        mark["sources"] = [text for _kind, text in sources]
        if mark["class"] in TRIPS:
            mark["production"] = True
    return marks


def _full_read(mark: dict) -> dict:
    """A full read of one environment past the guard: a pre-prod, shared or prod-only mark never gets one."""
    if mark.get("class") in TRIPS:
        raise ProductionStop(f"Refused: {mark['env']} is {CLASS_LABEL[mark['class']]}; production data is never "
                             "read. It is read for shape and connections only, after one yes.")
    if mark.get("class") == "pre-prod":
        raise ShapeOnly(f"Refused: {mark['env']} is pre-prod. It is read for shape and connections only, after one "
                        "yes, never in full.")
    return env_detail(mark)


def environment_reads(marks: list[dict]) -> dict:
    """Every environment's read through the one door (2.0.0-alpha.47, 3.15): ``guarded_read`` once per environment,
    so a production name stops before its read runs. A shared or prod-only mark stops too, and a pre-prod mark is
    held for the shape read (C125). Returns what was read, what stopped and what was held."""
    read, stopped, held = [], [], []
    for mark in marks:
        try:
            read.append(guarded_read(mark["env"], lambda mark=mark: _full_read(mark)))
        except ProductionStop:
            stopped.append(mark["env"])
        except ShapeOnly:
            held.append(mark["env"])
    return {"read": read, "stopped": stopped, "held": held}


# The one yes card and the shape read (C125) ---------------------------------------------

ANSWERS = ("shape", "no-shape")
SHAPE_QUESTION = "Read pre-prod, shared-with-prod and prod-only resources for shape and connections only?"
SHAPE_OPTIONS = {"shape": "Yes. Read these for shape and connections only.", "no-shape": "No. List them as not read."}


def shape_card() -> dict:
    """The one yes or no card for pre-prod, shared and prod-only together. Only the user can say whether they are
    read at all, so it recommends neither."""
    from crav1_2.cards import card_problems  # noqa: PLC0415

    card = {"question": SHAPE_QUESTION,
            "options": [{"word": "shape", "impact": f"{SHAPE_OPTIONS['shape']} That is names, types, setting keys, "
                                                    "routes, timers, links and secret names; never data or a secret "
                                                    "value.",
                         "undo": "Nothing to undo: the shape read is read-only and writes nothing."},
                        {"word": "no-shape", "impact": f"{SHAPE_OPTIONS['no-shape']} A prod-only resource stays in "
                                                       "Skipped.",
                         "undo": "Read the environments again and answer shape."}],
            "missing_fact": "whether you allow these resources to be read for shape at all"}
    problems = card_problems(card)
    if problems:
        raise EngineError("Refused: the shape card is not a card: " + " ".join(problems))
    return card


def _who(mark: dict) -> str:
    return f"{mark['env']} ({HOST_LABEL[mark['host']]} {mark['kind'].replace('-', ' ')})"


def _class_text(mark: dict) -> str:
    """The class with every source: a shared line is labelled `shared with prod` and shows both sources; a prod-only
    line says it has no non-prod twin, and an unmarked one that no source names an environment (C126)."""
    parts = list(mark["sources"])
    if mark["class"] == "prod-only":
        parts.append("no non-prod twin")
    if not parts:
        parts.append("no source names an environment")
    return f"{CLASS_LABEL[mark['class']]} ({'; '.join(parts)})"


def card_lines(held: list[dict]) -> list[str]:
    lines = ["Pre-prod, shared-with-prod and prod-only resources are read for shape and connections only, and only "
             "after one yes:"]
    for kind in SHAPE_ONLY:
        these = [mark for mark in held if mark["class"] == kind]
        lines.append(f"- {CLASS_LABEL[kind]}: " + (", ".join(f"{_who(mark)}: {_class_text(mark)}" for mark in these)
                                                     if these else "none") + ".")
    card = shape_card()
    lines.append(card["question"])
    lines += [f"- {SHAPE_OPTIONS[option['word']]} (`{option['word']}`)" for option in card["options"]]
    return lines


# Shape means names, types, setting keys, routes, timers, links and secret names. Every read below asks the host for
# those fields alone (a --query projection), so no value comes back but a resource id or a hostname; what does come
# back is checked again before it is shown. The two projections live with the read-only allow list in host_read,
# which lets a resource read through with exactly these and no other.
RESOURCE_LIST_QUERY = host_read.RESOURCE_LIST_QUERY
SHAPE_QUERY = host_read.SHAPE_QUERY
NAMES_ONLY = "[].name"
_RESOURCE_ID = re.compile(r"^/subscriptions/[^/\s]+(?:/[^/\s]+)+$")
_HOSTNAME = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$", re.I)
_KEY = re.compile(r"^[\w.:$@-]{1,128}$")


def _strings(raw, keep: re.Pattern) -> list[str]:
    out = []
    for value in raw if isinstance(raw, list) else []:
        if isinstance(value, str) and keep.fullmatch(value) and value not in out:
            out.append(value)
    return out


def _one_shape(root: Path, row: dict) -> dict:
    """One resource's shape: its type, setting keys, hostnames, links, routes, timers and secret names."""
    shape = {"name": row["name"], "type": row["type"], "id": row["id"], "setting_keys": [], "hostnames": [],
             "links": [], "routes": [], "timers": [], "secret_names": [], "unread": []}
    try:
        raw = host_read._call("azure", ["az", "resource", "show", "--ids", row["id"], "--query", SHAPE_QUERY,  # noqa: SLF001
                                        "--output", "json"], root)
    except host_read.Unreadable as exc:
        shape["unread"].append(f"its settings ({exc.message})")
        raw = {}
    raw = raw if isinstance(raw, dict) else {}
    shape["setting_keys"] = _strings(raw.get("settingKeys"), _KEY)
    shape["hostnames"] = _strings([*(raw.get("hosts") or []), *(raw.get("hostNames") or [])], _HOSTNAME)
    shape["links"] = [link for link in _strings(raw.get("links"), _RESOURCE_ID) if link != row["id"]]
    shape["routes"] = _strings(raw.get("routes"), _KEY)
    names, kinds = raw.get("triggerNames") or [], raw.get("triggerTypes") or []
    if isinstance(names, list) and isinstance(kinds, list) and len(names) == len(kinds):
        shape["timers"] = _strings([name for name, kind in zip(names, kinds)
                                    if isinstance(kind, str) and kind.lower() == "recurrence"], _KEY)
    kind = row["type"].lower()
    extra = None
    if kind == "microsoft.web/sites":
        extra = ("setting_keys", "its app setting names",
                 ["az", "webapp", "config", "appsettings", "list", "--ids", row["id"], "--query", NAMES_ONLY,
                  "--output", "json"])
    elif kind == "microsoft.keyvault/vaults":
        extra = ("secret_names", "its secret names",
                 ["az", "keyvault", "secret", "list", "--vault-name", row["name"], "--query", NAMES_ONLY,
                  "--output", "json"])
    if extra:
        field, what, cmd = extra
        try:
            names = _strings(host_read._call("azure", cmd, root), _KEY)  # noqa: SLF001
            shape[field] += [name for name in names if name not in shape[field]]
        except host_read.Unreadable as exc:
            shape["unread"].append(f"{what} ({exc.message})")
    return shape


def shape_read(root: Path, mark: dict, answer: str | None) -> dict:
    """The one door for a shape read (C125): only after the one yes (``shape``), only for a pre-prod, shared or
    prod-only mark, and never data. An Azure resource group gives its resources' shape; an environment or a
    subscription gives its name and kind, the only shape its host shows here."""
    if answer != "shape":
        raise EngineError(f"Refused: {mark['env']} is read for shape only after the one yes (shape).")
    if mark.get("class") not in SHAPE_ONLY:
        raise EngineError(f"Refused: {mark['env']} is not pre-prod, shared or prod-only; it has no shape read.")
    out = {"env": mark["env"], "host": mark["host"], "kind": mark["kind"], "class": mark["class"],
           "sources": list(mark["sources"]), "resources": [], "unread": []}
    if (mark["host"], mark["kind"]) != ("azure", "resource-group"):
        return out
    try:
        rows = host_read._call("azure", ["az", "resource", "list", "--resource-group", mark["env"], "--query",  # noqa: SLF001
                                         RESOURCE_LIST_QUERY, "--output", "json"], root)
    except host_read.Unreadable as exc:
        out["unread"].append(f"its resources ({exc.message})")
        return out
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not all(isinstance(row.get(key), str) for key in ("name", "type", "id")):
            continue
        if not _RESOURCE_ID.fullmatch(row["id"]) or "\n" in row["name"]:
            continue
        out["resources"].append(_one_shape(root, row))
    return out


def _listed(values: list[str]) -> str:
    return ", ".join(values) if values else "none"


def shape_lines(shape: dict) -> list[str]:
    """What the shape read saw for one mark. A prod-only line says `Seen in <host> prod.`, `prod only` and
    `Shape and connections only.`"""
    mark = {key: shape[key] for key in ("env", "host", "kind", "class", "sources")}
    head = f"- {_who(mark)}: {_class_text(mark)}."
    if shape["class"] == "prod-only":
        head += f" Seen in {HOST_LABEL[shape['host']]} prod."
    head += " Shape and connections only."
    lines = [head]
    if (shape["host"], shape["kind"]) != ("azure", "resource-group"):
        lines.append(f"  - Its shape on {HOST_LABEL[shape['host']]} is its name and kind; nothing more is read there.")
    elif not shape["resources"] and not shape["unread"]:
        lines.append("  - It holds no resource.")
    for row in shape["resources"]:
        lines.append(f"  - {row['name']} ({row['type']}), id {row['id']}: setting keys {_listed(row['setting_keys'])}; "
                     f"hostnames {_listed(row['hostnames'])}; links {_listed(row['links'])}; routes "
                     f"{_listed(row['routes'])}; timers {_listed(row['timers'])}; secret names "
                     f"{_listed(row['secret_names'])}.")
        lines += [f"    Not read: {what}." for what in row["unread"]]
    lines += [f"  - Not read: {what}." for what in shape["unread"]]
    return lines


def not_read_lines(held: list[dict], answer: str | None) -> list[str]:
    """After a no (or with no answer), the pre-prod, shared and prod-only resources are listed as not read, and a
    prod-only resource stays in Skipped."""
    why = "you said no to the shape read" if answer == "no-shape" else "the shape card was not answered"
    lines = [f"Not read ({why}): " + ", ".join(f"{_who(mark)}: {_class_text(mark)}" for mark in held) + "."]
    skipped = [mark for mark in held if mark["class"] == "prod-only"]
    if skipped:
        lines.append("Skipped (prod only, not read for shape): " +
                     ", ".join(f"{_who(mark)}: {'; '.join(mark['sources'])}" for mark in skipped) + ".")
    return lines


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


def _held_data(mark: dict) -> dict:
    return {**_mark_data(mark), "class": mark["class"], "sources": list(mark["sources"])}


SHAPE_READ = ("names, types, setting keys, routes, timers, links and secret names; no live data, no value and no "
              "secret value was read")


def _mark_line(mark: dict, shaped: bool = False) -> str:
    """One environment's mark. A production mark whose shape is read after the yes (``shaped``) says its shape was
    read; any other production mark says only its name was read."""
    state = "not production"
    if mark["production"]:
        state = "production: only its shape was read" if shaped else "production: only its name was read"
    if mark.get("class") in SHAPE_ONLY:
        state = (f"{state}; {_class_text(mark)}, read for shape and connections only after one yes"
                 if mark["class"] in TRIPS else
                 f"{_class_text(mark)}: never read in full, for shape and connections only after one yes")
    elif mark.get("class") in CLASSES:
        state = f"{state}; {_class_text(mark)}"
    return f"- {mark['env']} ({HOST_LABEL[mark['host']]} {mark['kind'].replace('-', ' ')}): {state}."


def _sign_in(unread: list[dict]) -> str | None:
    codes = {row["code"] for row in unread}
    if "not-signed-in" in codes:
        tools = sorted({"gh auth login" if row["what"].startswith("GitHub") else "az login" for row in unread
                        if row["code"] == "not-signed-in"})
        return " and ".join(f"`{tool}`" for tool in tools)
    return None


# The Azure Boards lines (C126) -----------------------------------------------------------
# On an Azure DevOps repo the environment read appends, once per project, the Azure Boards task type line (the work
# item type a task becomes: the recorded child-type, default User Story) and that type's done-state line, read from the
# project with one read-only GET. A project whose lines are in the log is not read or appended again.
BOARDS_SOURCE = "Azure DevOps work item type states"
DONE_QUERY = "value[?category=='Completed'].name"


def boards_project(place: dict) -> str | None:
    """The Azure DevOps project (``org/project``) of the repo, or None when the repo is not on Azure DevOps."""
    if place.get("host") != "azure" or not place.get("project"):
        return None
    return f"{place['org']}/{place['project']}" if place.get("org") else place["project"]


def boards_lines(project: Path, root: Path, place: dict) -> dict | None:
    """The Azure Boards task type and done-state lines of the repo's Azure DevOps project (C126), or None off Azure
    DevOps. Once per project: when a ``boards.lined`` for it is in the log, its lines come from there, nothing is
    read and ``new`` is false. Otherwise the done state is read; ``unread`` says why when it could not be."""
    from crav1_2.boards import chosen  # noqa: PLC0415
    from crav1_2.repo import read_all_events  # noqa: PLC0415

    where = boards_project(place)
    if not where:
        return None
    for event in read_all_events(project):
        data = event.get("data") or {}
        if event.get("type") == "boards.lined" and data.get("project") == where:
            return {"project": where, "task_type": data["task_type"], "done_state": data["done_state"], "new": False,
                    "unread": None}
    task_type = chosen(project)["child_type"]
    org = ["--org", f"https://dev.azure.com/{place['org']}"] if place.get("org") else []
    cmd = ["az", "devops", "invoke", "--area", "wit", "--resource", "workItemTypeStates", "--route-parameters",
           f"project={place['project']}", f"type={task_type}", "--http-method", "GET", "--api-version", "7.1",
           "--query", DONE_QUERY, "--output", "json", *org]
    out = {"project": where, "task_type": task_type, "done_state": None, "new": True, "unread": None}
    try:
        states = _names_of({"host": "azure-devops"}, host_read._call("azure", cmd, root))  # noqa: SLF001
    except host_read.Unreadable as exc:
        out["unread"] = exc.message
        return out
    if states:
        out["done_state"] = states[0]
    else:
        out["unread"] = f"the project shows no done state for {task_type}"
    return out


def boards_text(boards: dict | None) -> list[str]:
    """The two Azure Boards lines, as 1.x wrote them, or why the done state was not read."""
    if not boards:
        return []
    where = boards["project"]
    if boards["done_state"] is None:
        return [f"Not read: the done state of {boards['task_type']} in {where} ({boards['unread']}); the Azure Boards "
                "lines are appended once it can be read."]
    lines = [f"Azure Boards task type ({where}): {boards['task_type']}",
             f"Azure Boards task done state ({where}): {boards['done_state']}"]
    if not boards["new"]:
        lines.append(f"The Azure Boards lines of {where} are already in the log; they are appended once per project.")
    return lines


def _boards_due(boards: dict | None) -> bool:
    return bool(boards and boards["new"] and boards["done_state"])


def read_words(rest: list[str]) -> tuple[str | None, list[str]]:
    """The answer to the shape card (``shape`` or ``no-shape``, first), and the request's own words after ``for``;
    any other word is refused."""
    rest = list(rest)
    answer = rest.pop(0) if rest and rest[0] in ANSWERS else None
    if not rest:
        return answer, []
    if rest[0] != "for" or len(rest) < 2:
        raise EngineError(f"Refused: env read takes optional shape or no-shape, for <the request's environment "
                          f"words>, repo <name> and yes. Words: {USAGE}.")
    return answer, rest[1:]


def request_stop(asked: list[str]) -> str | None:
    """The word that names production in the request that starts the read, or None (C125). Prod wins: a request
    that also names test or dev stops all the same. Every word of the request counts: the request is the user's own
    words, not a list with comments, so a request line that starts with `#` still stops the read when it names
    production."""
    return production_token(" ".join(asked))


def word_lines(text: str) -> list[str]:
    """The lines of a list of environment words or marks lines that carries comments (C126): a blank line and a line
    that starts with `#` are ignored. Never applied to the request words of ``env read for``."""
    return [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def _request_stopped(hit: str, command: str) -> dict:
    ending = (f"Run next:\nRead again without naming production; one pass reads every environment the hosts show, "
              f"and production stops at its name:\n`{command}`\n")
    check_ending(ending)
    return {"wrote": False, "marks": [], "stopped": [], "unread": [], "new": [], "appended": [], "request_stop": hit,
            "text": f"Stopped: the request names production (`{hit}`). Production is never read, so the read stopped "
                    "before any listing: no resource is listed and nothing was read. Wrote nothing.\n",
            "ending": ending}


def read_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    """``env read [for <words>...] [repo <name>] [yes]``: list, guard, and (with yes) mark."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.repo import append_events, require_init, show_state  # noqa: PLC0415

    answer, asked = read_words(rest)
    require_init(project)
    command = wt.command("add-to-sot", "read-environment")
    hit = request_stop(asked)
    if hit:
        # The request names production: stop before any host is asked, so no resource is listed (C125).
        return _request_stopped(hit, command)
    root, repo_name = sg.code_root(project, name)
    place = host_read.host_of(host_read._remote_url(root))  # noqa: SLF001
    found = listing(root, place)
    marks, unread = found["marks"], found["unread"]
    classify(marks, earlier_sources(project, {read["source"] for read in reads(place)}))
    stopped = environment_reads(marks)["stopped"]  # the guard on every environment's read, production stops
    fresh = new_marks(show_state(project), marks)
    lines = [f"Read {len(marks)} environment name{'s' if len(marks) != 1 else ''}"
             f"{' in repo ' + repo_name if repo_name else ''}; nothing but names was read."]
    # Pre-prod, shared and prod-only: one yes or no card for all three, then a shape read, or a not-read list (C125).
    held = [mark for mark in marks if mark["class"] in SHAPE_ONLY]
    # After the yes every held resource is read for shape, so a production one among them is never said to have had
    # only its name read; a production resource that is not shape-read keeps that wording.
    shaped = {mark["env"] for mark in held} if answer == "shape" else set()
    lines += [_mark_line(mark, mark["env"] in shaped) for mark in marks]
    names_only = [who for who in stopped if who not in shaped]
    shape_only = [who for who in stopped if who in shaped]
    if names_only:
        lines.append(f"Stopped before any data read: {', '.join(names_only)} "
                     f"{'is' if len(names_only) == 1 else 'are'} production, so only the name was read.")
    if shape_only:
        lines.append(f"Never read in full: {', '.join(shape_only)} {'is' if len(shape_only) == 1 else 'are'} "
                     f"production, so after your yes only the shape was read ({SHAPE_READ}).")
    lines += [f"Not read: {row['what']} ({row['source']}): {row['reason']}." for row in unread]
    # The Azure Boards task type and done-state lines, once per Azure DevOps project (C126).
    boards = boards_lines(project, root, place) if marks else None
    lines += boards_text(boards)
    card, shapes, not_read, skipped = None, [], [], []
    if held and answer == "shape":
        shapes = [shape_read(root, mark, answer) for mark in held]
        lines.append("Read for shape and connections only, after your yes (never data, never a secret value):")
        for shape in shapes:
            lines += shape_lines(shape)
        if any(mark["class"] == "prod-only" for mark in held):
            lines.append("Skipped: nothing; every prod-only resource was read for shape.")
    elif held and (answer == "no-shape" or yes):
        not_read = [_held_data(mark) for mark in held]
        skipped = [row for row in not_read if row["class"] == "prod-only"]
        lines += not_read_lines(held, answer)
    elif held:
        card = shape_card()
        lines += card_lines(held)
    result = {"marks": [_shown(mark) for mark in marks], "stopped": stopped, "unread": unread,
              "new": [_mark_data(mark) for mark in fresh], "shape_only": [_held_data(mark) for mark in held],
              "card": card, "shapes": shapes, "not_read": not_read, "skipped": skipped, "boards": boards}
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
        if _boards_due(boards):
            what = (f"{what[:-1] if fresh else 'Every mark is already in the log: would append no env.marked'}, and "
                    f"1 boards.lined (the Azure Boards lines of {boards['project']}).")
        ending = (f"Run next:\nAnswer the shape card first, then say yes; the skill adds shape or no-shape, then "
                  f"yes, to the same words:\n`{command}`\n" if card else
                  f"Run next:\nSay yes to do exactly this; the skill adds yes to the same words:\n`{command}`\n")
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
    marked = len(events)
    if _boards_due(boards):
        # Once per project: the task type and its done state, with the Azure login (C126).
        if "azure" not in logins:
            logins["azure"] = host_read.signed_in_on(root, "azure")
        data = {"project": boards["project"], "task_type": boards["task_type"], "done_state": boards["done_state"],
                "source": BOARDS_SOURCE, **({"login": logins["azure"]} if logins["azure"] else {})}
        events.append(sg.event("boards.lined", data))
    if events:
        append_events(project, events, host_root=root)
    wrote = write_page(project)
    ending = wt.run_next("Map which branch each pipeline takes to these environments:", "add-to-sot", "map-cicd")
    said = (f"\nAppended {marked} env.marked." if marked else
            "\nEvery mark was already in the log: appended no env.marked." if len(events) > marked else
            "\nEvery mark was already in the log: appended nothing.")
    if len(events) > marked:
        said += f" Appended 1 boards.lined (the Azure Boards lines of {boards['project']})."
    return {"wrote": bool(events or wrote), **result, "appended": [event["type"] for event in events],
            "pages": wrote, "text": "\n".join(lines) + said + (" Rebuilt the environments page.\n" if wrote else "\n"),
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
USAGE = "env guard <name>... | env read [for <words>...] [repo <name>] [yes] | env map [repo <name>] [yes]"
