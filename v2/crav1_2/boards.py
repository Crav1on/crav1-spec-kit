"""Azure Boards sync (2.0.0-alpha.45, C119 to C123; A11 D8; settled decisions 33, 34 and 58).

The engine word ``boards``; the ship skill's word for it is in the words table.

- ``boards where [area "<path>"] [iteration "<path>"] [child-type "<type>"] [yes]`` (C119): the organisation and
  project come from the client repo record (the repo's Azure DevOps remote); the areas and iterations from a
  read-only ``az boards`` listing. With a choice and yes it records it in the shared settings under ``boards``.
- ``boards suggest [<slug>]`` (C120): one candidate feature per spec, from the spec's plain export text (the
  alpha.44 shared export), with what the board already holds. Reads only.

Every host call is an argument list with a timeout, read through ``host_read`` (reads) or ``host_write`` (writes).
Everything written to the board says "feature", names no kit word, task handle, kit path or kit bookkeeping, and
passes the shared posted-text check (``review plain``). Nothing is written to the board without the yes.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from crav1_2 import host_read as hr
from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.errors import EngineError

HOST = "azure"
WORDS = ("where", "suggest")
USAGE = ("boards where [area \"<path>\"] [iteration \"<path>\"] [child-type \"<type>\"] [yes] | boards suggest "
         "[<slug>]; each takes [repo <name>]")
SKILL, WORD = "ship", "sync-boards"
DEFAULT_CHILD = "User Story"
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_FEATURES = ("SELECT [System.Id], [System.Title], [System.State] FROM WorkItems WHERE [System.TeamProject] = "
             "'{project}' AND [System.WorkItemType] = 'Feature' ORDER BY [System.Id]")


# Where ------------------------------------------------------------------------------------------------------


def place(project: Path, name: str | None = None) -> dict:
    """{org, project, repo}: the Azure DevOps organisation and project from the client repo record (C119)."""
    from crav1_2 import repos as record  # noqa: PLC0415

    entries = record.read(project)
    if name is not None:
        entries = [entry for entry in entries if entry.get("repo") == name]
        if not entries:
            raise EngineError(f"Refused: the client repo record has no repo {name}.")
    found = {}
    for entry in entries:
        where = hr.host_of(entry.get("url"))
        if where.get("host") == HOST and where.get("org") and where.get("project"):
            found.setdefault((where["org"], where["project"]), entry["repo"])
    if not found:
        raise EngineError("Refused: no repo in the client repo record is on Azure DevOps, so there is no board. "
                          f"Import the repo first: `{wt.command('add-to-sot', 'import-repo')}`.")
    if len(found) > 1:
        shown = ", ".join(f"{repo} ({org}/{proj})" for (org, proj), repo in sorted(found.items()))
        raise EngineError(f"Refused: the record names more than one Azure DevOps project: {shown}. Say which with "
                          "`repo <name>`.")
    (org, proj), repo = next(iter(found.items()))
    return {"org": org, "project": proj, "repo": repo}


def org_url(where: dict) -> str:
    return f"https://dev.azure.com/{where['org']}"


def _scope(where: dict, *, project: bool = True) -> list[str]:
    out = ["--organization", org_url(where)]
    if project:
        out += ["--project", where["project"]]
    return out + ["--detect", "false", "--output", "json"]


def read(project: Path, cmd: list[str]):
    """One read-only az call, as host_read runs it. Raises host_read.Unreadable."""
    return hr._call(HOST, cmd, project)


def _paths(node: object, kind: str) -> list[str]:
    """Every path of an area or iteration tree, in the form a work item names it: project\\Team A."""
    out = []
    if not isinstance(node, dict):
        return out
    raw = str(node.get("path") or "").strip("\\")
    parts = [part for part in raw.split("\\") if part]
    if len(parts) >= 2 and parts[1].lower() == kind:
        parts = [parts[0], *parts[2:]]
    if parts:
        out.append("\\".join(parts))
    for child in node.get("children") or []:
        out += _paths(child, kind)
    return out


def listings(project: Path, where: dict) -> dict:
    """{areas, iterations, read, reason}: the board's areas and iterations, read-only."""
    try:
        areas = read(project, ["az", "boards", "area", "project", "list", "--depth", "5", *_scope(where)])
        iterations = read(project, ["az", "boards", "iteration", "project", "list", "--depth", "5",
                                    *_scope(where)])
    except hr.Unreadable as exc:
        return {"areas": [], "iterations": [], "read": "host-unreadable", "reason": exc.message}
    return {"areas": _paths(areas, "area"), "iterations": _paths(iterations, "iteration"), "read": "ok",
            "reason": ""}


def chosen(project: Path) -> dict:
    """The recorded area, iteration and child type (the shared settings ``boards``), and the defaults."""
    from crav1_2.settings import effective  # noqa: PLC0415

    stored = effective(project).get("boards") or {}
    return {"area": stored.get("area"), "iteration": stored.get("iteration"),
            "child_type": stored.get("child_type") or DEFAULT_CHILD}


def _take(words: list[str], keys: tuple[str, ...]) -> tuple[dict, list[str]]:
    out, rest = {}, []
    items = list(words)
    while items:
        word = items.pop(0)
        if word in keys:
            if not items or word in out:
                raise EngineError(f"Refused: say {word} once, with its value in quotes.")
            out[word] = items.pop(0)
        else:
            rest.append(word)
    return out, rest


def where_word(project: Path, args: list[str], name: str | None) -> dict:
    """``boards where``: read-only, or with a choice and yes, the shared settings key ``boards``."""
    from crav1_2 import settings  # noqa: PLC0415
    from crav1_2.paths import SETTINGS  # noqa: PLC0415

    yes = bool(args) and args[-1] == "yes"
    picks, rest = _take(args[:-1] if yes else args, ("area", "iteration", "child-type"))
    if rest:
        raise EngineError(f"Refused: boards where takes area, iteration and child-type. Got {rest[0]}. "
                          f"Words: {USAGE}.")
    where = place(project, name)
    lists = listings(project, where)
    now = chosen(project)
    default = "the project default"
    lines = [f"Board: {where['org']}/{where['project']} (from the client repo record, repo {where['repo']}).",
             f"Area now: {now['area'] or default}. Iteration now: {now['iteration'] or default}. A task becomes: "
             f"{now['child_type']}."]
    if lists["read"] != "ok":
        lines.append(f"The board could not be read: {lists['reason']}.")
    else:
        lines.append("Areas: " + "; ".join(lists["areas"]) + ".")
        lines.append("Iterations: " + "; ".join(lists["iterations"]) + ".")
    out = {"wrote": False, "board": where, "areas": lists["areas"], "iterations": lists["iterations"],
           "read": lists["read"], "chosen": now}
    if not picks:
        if yes:
            raise EngineError("Refused: say what to record (area, iteration or child-type) before yes.")
        out["text"] = "\n".join(lines) + "\nRead only. Wrote nothing.\n"
        out["ending"] = wt.run_next("Pick the area and the iteration; the skill shows them as one card:", SKILL,
                                    WORD, "pick-where")
        return out
    for key, listed in (("area", lists["areas"]), ("iteration", lists["iterations"])):
        if key in picks and lists["read"] != "ok":
            raise EngineError(f"Refused: the board could not be read ({lists['reason']}), so the {key} cannot be "
                              "checked. Nothing was recorded.")
        if key in picks and picks[key] not in listed:
            raise EngineError(f"Refused: {picks[key]} is not an {key} of {where['project']}. Pick one the board "
                              "lists. Nothing was recorded.")
    stored = settings.read(project)
    boards = {**(stored.get("boards") or {}), **{key.replace("-", "_"): value for key, value in picks.items()}}
    said = ", ".join(f"{key} {value}" for key, value in sorted(picks.items()))
    if not yes:
        out["text"] = "\n".join(lines) + f"\nWould record {said} in {SETTINGS} under boards. Nothing is committed. " \
                                         "Wrote nothing.\n"
        out["ending"] = wt.run_next("Say yes to record exactly this; the skill adds yes to the same words:", SKILL,
                                    WORD, "pick-where", "yes")
        return out
    settings.write(project, {**stored, "boards": boards})
    out.update(wrote=[SETTINGS], chosen={**now, **boards})
    out["text"] = "\n".join(lines) + f"\nRecorded {said} in {SETTINGS} under boards. Not committed.\n"
    out["ending"] = wt.run_next("See the features each spec would push, read-only:", SKILL, WORD, "suggest-only")
    return out


# The feature text -------------------------------------------------------------------------------------------


def title_of(project: Path, slug: str) -> str:
    """The spec's title, from its first heading."""
    from crav1_2 import export  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    return export._spec_title((Path(project) / spec_rel(slug)).read_text(encoding="utf-8"), slug)


def feature_text(project: Path, slug: str) -> dict:
    """{title, text, html, dropped, problems}: the feature as the board gets it, from the spec's plain export text.

    The title says feature; the text is the alpha.44 export of the spec, redacted and worded plain. ``problems``
    lists what the shared posted-text check still finds (empty when it may be sent)."""
    from crav1_2 import export  # noqa: PLC0415
    from crav1_2.review_post import feature_problems, plain_problems  # noqa: PLC0415

    raw, title = export.spec_document(project, slug, "spec")
    clean, _secrets = export.redacted(raw)
    text, dropped = export.plain_markdown(clean)
    lines = text.strip("\n").split("\n")
    heading = lines[0].lstrip("#").strip() if lines and lines[0].startswith("#") else f"The {title} feature"
    body = "\n".join(lines[1:] if lines and lines[0].startswith("#") else lines).strip("\n")
    sent = f"{heading}\n{body}\n"
    problems = plain_problems(sent) + feature_problems(sent, title)
    return {"title": heading, "text": body, "html": to_html(body), "dropped": dropped, "problems": problems,
            "name": title}


def to_html(text: str) -> str:
    """Plain Markdown as the small HTML a work item description holds: headings, lists and paragraphs."""
    out, items = [], []

    def flush() -> None:
        if items:
            out.append("<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>")
            items.clear()

    for raw in text.split("\n"):
        line = raw.strip()
        bullet = re.match(r"^(?:[-*+]|\d+\.)\s+(.*)$", line)
        heading = re.match(r"^#{1,6}\s+(.*)$", line)
        if bullet:
            items.append(html.escape(bullet.group(1).replace("**", "")))
            continue
        flush()
        if heading:
            out.append(f"<h3>{html.escape(heading.group(1))}</h3>")
        elif line:
            out.append(f"<p>{html.escape(line.replace('**', ''))}</p>")
    flush()
    return "".join(out)


def specs(project: Path, state: dict, slug: str | None) -> list[str]:
    """The active 2.0 specs a word acts on: the one named, or every one."""
    from crav1_2 import spec_lifecycle  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason, specs_2_0  # noqa: PLC0415

    if slug is not None:
        if not _SLUG.fullmatch(slug):
            raise EngineError(f"Refused: {slug} is not a slug. Words: {USAGE}.")
        reason = not_2_0_reason(project, slug, state)
        if reason:
            raise EngineError(f"Refused: {reason}. Only a 2.0 spec goes to the board.")
        return [slug]
    return [name for name in specs_2_0(project, state) if spec_lifecycle.is_active(state, name)]


def links(state: dict, slug: str) -> dict:
    from crav1_2.spec_views import work_item_links  # noqa: PLC0415

    rec = vm.slices_by_slug(state).get(slug)
    return work_item_links(state, rec["slice"]) if rec else {"feature": None, "tasks": {}}


def show(project: Path, where: dict, workitem: int) -> dict:
    """One work item, read-only: {id, title, description, state, type, changed}."""
    raw = read(project, ["az", "boards", "work-item", "show", "--id", str(workitem), *_scope(where, project=False)])
    fields = (raw or {}).get("fields") or {} if isinstance(raw, dict) else {}
    return {"id": (raw or {}).get("id") if isinstance(raw, dict) else None,
            "title": fields.get("System.Title"), "description": fields.get("System.Description") or "",
            "state": fields.get("System.State"), "type": fields.get("System.WorkItemType"),
            "changed": fields.get("System.ChangedDate"), "rev": (raw or {}).get("rev") if isinstance(raw, dict)
            else None}


def board_features(project: Path, where: dict) -> list[dict]:
    """The features on the board, read-only, through ``az boards query``: [{id, title, state}]."""
    raw = read(project, ["az", "boards", "query", "--wiql", _FEATURES.format(project=where["project"]),
                         *_scope(where)])
    rows = raw if isinstance(raw, list) else []
    out = []
    for row in rows:
        fields = (row or {}).get("fields") or {}
        out.append({"id": row.get("id"), "title": fields.get("System.Title"), "state": fields.get("System.State")})
    return out


def suggest_word(project: Path, args: list[str], name: str | None) -> dict:
    """``boards suggest [<slug>]``: one candidate feature per spec, from its plain export text. Reads only."""
    from crav1_2.repo import show_state  # noqa: PLC0415

    if len(args) > 1:
        raise EngineError(f"Refused: boards suggest takes at most one slug. Words: {USAGE}.")
    state = show_state(project)
    names_ = specs(project, state, args[0] if args else None)
    where = place(project, name)
    try:
        on_board = board_features(project, where)
        read_ok, reason = "ok", ""
    except hr.Unreadable as exc:
        on_board, read_ok, reason = [], "host-unreadable", exc.message
    rows, lines = [], [f"Board: {where['org']}/{where['project']}."]
    if read_ok != "ok":
        lines.append(f"The board could not be read ({reason}); what it already holds is not shown.")
    for slug in names_:
        feature = feature_text(project, slug)
        link = links(state, slug)["feature"]
        same = [row for row in on_board if (row.get("title") or "").strip().lower() == feature["title"].lower()]
        row = {"slug": slug, "title": feature["title"], "linked": link["workitem"] if link else None,
               "same_title": [item["id"] for item in same], "problems": feature["problems"],
               "dropped": feature["dropped"]}
        if link:
            try:
                now = show(project, where, link["workitem"])
                row["board"] = {"title": now["title"], "state": now["state"]}
                said = f"on the board as {link['workitem']} ({now['state']}): a push updates it"
            except hr.Unreadable as exc:
                said = f"on the board as {link['workitem']} (not read: {exc.message}): a push updates it"
        elif same:
            said = (f"not linked; the board has a feature with the same title ({', '.join(str(item['id']) for item in same)}"
                    "): a push makes a new one")
        else:
            said = "not on the board: a push creates it"
        lines.append(f"- {slug}: {feature['title']}. {said}.")
        if feature["problems"]:
            lines.append("  Not plain yet, so it would not be sent: " + "; ".join(feature["problems"][:5]) + ".")
        if feature["dropped"]:
            lines.append(f"  {feature['dropped']} line{'s' if feature['dropped'] != 1 else ''} naming the kit "
                         "left out.")
        rows.append(row)
    if not names_:
        lines.append("No active 2.0 spec to suggest.")
    out = {"wrote": False, "board": where, "read": read_ok, "features": rows,
           "text": "\n".join(lines) + "\nRead only. Wrote nothing.\n"}
    out["ending"] = (wt.run_next("Preview the push; nothing is sent before your yes:", SKILL, WORD,
                                 *(args[:1] if args else []))
                     if rows else "Run next: nothing needed now.\n")
    return out


def boards_word(project: Path, args: list[str]) -> dict:
    """``boards where|suggest ...`` (2.0.0-alpha.45)."""
    from crav1_2.repo import require_init  # noqa: PLC0415
    from crav1_2.ship_git import take_repo  # noqa: PLC0415

    project = Path(project)
    require_init(project)
    words, name = take_repo(list(args))
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: boards takes {', '.join(WORDS)} first. Words: {USAGE}.")
    handler = {"where": where_word, "suggest": suggest_word}[words[0]]
    return handler(project, words[1:], name)
