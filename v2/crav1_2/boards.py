"""Azure Boards sync (2.0.0-alpha.45, C119 to C123; A11 D8; settled decisions 33, 34 and 58).

The engine word ``boards``; the ship skill's word for it is in the words table.

- ``boards where [area "<path>"] [iteration "<path>"] [child-type "<type>"] [yes]`` (C119): the organisation and
  project come from the client repo record (the repo's Azure DevOps remote); the areas and iterations from a
  read-only ``az boards`` listing. With a choice and yes it records it in the shared settings under ``boards``.
- ``boards suggest [<slug>]`` (C120): one candidate feature per spec, from the spec's plain export text (the
  alpha.44 shared export), with what the board already holds. Reads only.
- ``boards push [<slug>] [with-tasks] [yes]`` (C121, C122): previews each feature from the spec's plain export text
  and, with ``with-tasks``, each task's child item; after the yes it creates what has no ``workitem.linked`` (and
  records one) and updates what has one. A re-run updates and never duplicates.
- ``boards pull [<slug>] [yes]`` (C123): reads the board's title, description, state and comments of each linked
  item, read-only, and turns what the kit did not send into one captured ``from-document`` note through the
  add-to-sot capture (a flat redacted text copy beside it). It then offers the spec skill's ``link-notes``. It never
  edits a spec or a task; a child item's state is shown, never ticked.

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
WORDS = ("where", "suggest", "push", "pull")
USAGE = ("boards where [area \"<path>\"] [iteration \"<path>\"] [child-type \"<type>\"] [yes] | boards suggest "
         "[<slug>] | boards push [<slug>] [with-tasks] [yes] | boards pull [<slug>] [yes]; each takes [repo <name>]")
SKILL, WORD = "ship", "sync-boards"
DEFAULT_CHILD = "User Story"
# The done state of the work item type a task becomes, by the project's process (C126): Closed on Agile and CMMI,
# Done on Scrum and Basic. Recorded once per project, beside the type, when the type is picked.
DONE_STATES = {"User Story": "Closed", "Requirement": "Closed", "Product Backlog Item": "Done", "Issue": "Done",
               "Task": "Closed"}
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
    child = stored.get("child_type") or DEFAULT_CHILD
    return {"area": stored.get("area"), "iteration": stored.get("iteration"), "child_type": child,
            "done_state": stored.get("done_state") or DONE_STATES.get(child)}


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
    picks, rest = _take(args[:-1] if yes else args, ("area", "iteration", "child-type", "done-state"))
    if "done-state" in picks and "child-type" not in picks:
        raise EngineError("Refused: the done state goes with the type a task becomes; say child-type too.")
    if "child-type" in picks:
        # The task type and its done state are recorded together, once per project (C126).
        done = picks.get("done-state") or DONE_STATES.get(picks["child-type"])
        if not done:
            raise EngineError(f"Refused: the done state of {picks['child-type']} is not known here; say done-state "
                              "with the state the board uses for a finished item.")
        picks["done-state"] = done
    if rest:
        raise EngineError(f"Refused: boards where takes area, iteration and child-type. Got {rest[0]}. "
                          f"Words: {USAGE}.")
    where = place(project, name)
    lists = listings(project, where)
    now = chosen(project)
    default = "the project default"
    lines = [f"Board: {where['org']}/{where['project']} (from the client repo record, repo {where['repo']}).",
             f"Area now: {now['area'] or default}. Iteration now: {now['iteration'] or default}. A task becomes: "
             f"{now['child_type']}, done at {now['done_state'] or 'a state not recorded yet'}."]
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
    if boards == (stored.get("boards") or {}):
        out["text"] = "\n".join(lines) + f"\nAlready recorded in {SETTINGS} under boards: {said}. Wrote nothing.\n"
        out["ending"] = wt.run_next("See the features each spec would push, read-only:", SKILL, WORD, "suggest-only")
        return out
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


# Push -------------------------------------------------------------------------------------------------------


def child_text(feature_name: str, label: str) -> dict:
    """A task's child item as the board gets it: its label as the title, one plain line naming its feature. Never
    the task handle, its verify line or any kit bookkeeping."""
    from crav1_2.review_post import feature_problems, plain_problems  # noqa: PLC0415

    description = f"Part of the {feature_name} feature."
    sent = f"{label}\n{description}\n"
    return {"title": label, "text": description, "html": f"<p>{html.escape(description)}</p>",
            "problems": plain_problems(sent) + feature_problems(sent)}


def plan(project: Path, state: dict, slugs: list[str], with_tasks: bool) -> tuple[list[dict], list[str]]:
    """The items a push sends, features first with their children after, and what is not plain yet."""
    items, problems = [], []
    for slug in slugs:
        rec = vm.slices_by_slug(state)[slug]
        feature = feature_text(project, slug)
        linked = links(state, slug)
        problems += [f"{slug}, the feature: {line}" for line in feature["problems"]]
        item = {"slug": slug, "slice": rec["slice"], "kind": "feature", "task": None, **feature,
                "workitem": (linked["feature"] or {}).get("workitem"), "children": []}
        items.append(item)
        if not with_tasks:
            continue
        for task in vm.slice_tasks(state, rec["slice"]):
            if task.get("removed"):
                continue
            label = vm.label(state, task["task"])
            child = child_text(feature["name"], label)
            problems += [f"{slug}, the child item {label!r}: {line}" for line in child["problems"]]
            item["children"].append({"slug": slug, "slice": rec["slice"], "kind": "child", "task": task["task"],
                                     **child, "workitem": (linked["tasks"].get(task["task"]) or {}).get("workitem")})
    return items, problems


def _fields(now: dict) -> list[str]:
    out = []
    if now.get("area"):
        out += ["--area", now["area"]]
    if now.get("iteration"):
        out += ["--iteration", now["iteration"]]
    return out


def commands_for(item: dict, where: dict, now: dict, *, kind_type: str) -> list[str]:
    """The one az boards write for an item: create when it has no link, update when it has one.

    Since 2.0.0-alpha.47 an update sends only what the kit owns, the title and the description: the area and the
    iteration go with the create alone, so an item someone moved on the board is never moved back."""
    text = ["--title", item["title"], "--description", item["html"]]
    if item["workitem"]:
        return ["az", "boards", "work-item", "update", "--id", str(item["workitem"]), *text,
                *_scope(where, project=False)]
    return ["az", "boards", "work-item", "create", "--type", kind_type, *text, *_fields(now), *_scope(where)]


def _link_parent(project: Path, where: dict, child: int, feature: int) -> str | None:
    """Put one child item under its feature (parent only). None when it worked, else why it did not."""
    try:
        _write(project, ["az", "boards", "work-item", "relation", "add", "--id", str(child), "--relation-type",
                         "parent", "--target-id", str(feature), "--organization", org_url(where), "--detect",
                         "false", "--output", "json"])
    except hr.Unreadable as exc:
        return exc.message
    return None


def _parent_of(raw: object) -> object:
    """The parent id an az boards write printed for a work item, or None when it has none."""
    return ((raw.get("fields") or {}).get("System.Parent") if isinstance(raw, dict) else None) or None


def _write(project: Path, cmd: list[str]):
    from crav1_2 import host_write as hw  # noqa: PLC0415

    return hw._json(HOST, hw._run(project, HOST, cmd))


def push_word(project: Path, args: list[str], name: str | None) -> dict:
    """``boards push [<slug>] [with-tasks] [yes]`` (C121, C122): preview, then after one yes create or update."""
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415
    from crav1_2.review_post import check_plain  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    yes = bool(args) and args[-1] == "yes"
    words = args[:-1] if yes else list(args)
    with_tasks = "with-tasks" in words
    rest = [word for word in words if word != "with-tasks"]
    if len(rest) > 1 or (rest and not _SLUG.fullmatch(rest[0])):
        raise EngineError(f"Refused: boards push takes at most one slug, then with-tasks. Words: {USAGE}.")
    state = show_state(project)
    slugs = specs(project, state, rest[0] if rest else None)
    if not slugs:
        return {"wrote": False, "text": "No active 2.0 spec to push. Wrote nothing.\n",
                "ending": "Run next: nothing needed now.\n"}
    where = place(project, name)
    now = chosen(project)
    items, problems = plan(project, state, slugs, with_tasks)
    if problems:
        raise EngineError("Refused: what would go to the board is not plain yet. It must say feature and name no kit "
                          "word, task handle, kit id or kit path. Found:\n" + "\n".join(f"- {line}" for line in
                                                                                       problems[:20])
                          + "\nReword the spec, or rename the task, then run the same words again. Nothing was sent.")
    default = "the project default"
    lines = [f"Board: {where['org']}/{where['project']}. Area: {now['area'] or default}. Iteration: "
             f"{now['iteration'] or default}." + (f" A task becomes a {now['child_type']}." if with_tasks else "")]
    for item in items:
        lines.append(f"- {'Update feature ' + str(item['workitem']) if item['workitem'] else 'Create a feature'}: "
                     f"{item['title']}")
        lines += [f"    {line}" for line in item["text"].split("\n")[:40]]
        for child in item["children"]:
            lines.append(f"  - {'Update child item ' + str(child['workitem']) if child['workitem'] else 'Create a child item'}"
                         f" under it: {child['title']}")
    lines.append("Checked with the shared posted-text check: it says feature and names no kit word, task handle, "
                 "kit path, verify line or event id.")
    tail = [*rest, *(["with-tasks"] if with_tasks else [])]
    if not yes:
        return {"wrote": False, "board": where, "items": _shown(items),
                "text": "Would send to the board:\n" + "\n".join(lines) + "\nNothing was sent. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to send exactly this; the skill adds yes to the same words:", SKILL,
                                      WORD, *tail, "yes")}
    try:
        login = read(project, hr.AZ_USER)
    except hr.Unreadable as exc:
        raise EngineError(f"Refused: {exc.message}, so nothing can be sent. Nothing was sent.") from exc
    if not isinstance(login, str) or not login.strip() or "\n" in login:
        raise EngineError("Refused: az names no signed-in user, so nothing can be sent. Nothing was sent.")
    done, failed, appended = [], [], []
    for item in items:
        for one in (item, *item["children"]):
            if one["kind"] == "child" and not item["workitem"]:
                failed.append(f"{one['title']}: not sent, its feature is not on the board")
                continue
            check_plain(f"{one['title']}\n{one['text']}\n", "the work item text", feature=True)
            cmd = commands_for(one, where, now, kind_type="Feature" if one["kind"] == "feature" else now["child_type"])
            try:
                raw = _write(project, cmd)
            except hr.Unreadable as exc:
                failed.append(f"{one['title']}: {exc.message}")
                continue
            if one["workitem"]:
                said = (f"Updated {'feature' if one['kind'] == 'feature' else 'child item'} {one['workitem']}: "
                        f"{one['title']}.")
                if one["kind"] == "child" and not _parent_of(raw):
                    # 2.0.0-alpha.47: a parent link that failed on an earlier push is tried again on this one.
                    why = _link_parent(project, where, one["workitem"], item["workitem"])
                    said += (f" It was not under its feature, so it was put under feature {item['workitem']} now."
                             if why is None else f" It is still not under its feature ({why}); the next push tries "
                                                 "again.")
                done.append(said)
                continue
            made = raw.get("id") if isinstance(raw, dict) else None
            if type(made) is not int or made < 1:
                failed.append(f"{one['title']}: the board gave no work item id")
                continue
            one["workitem"] = made
            data = {"slice": one["slice"], **({"task": one["task"]} if one["task"] else {}), "workitem": made,
                    "host": HOST, "kind": one["kind"], "login": login.strip()}
            append_events(project, [event("workitem.linked", data)])
            appended.append("workitem.linked")
            said = f"Created {'feature' if one['kind'] == 'feature' else 'child item'} {made}: {one['title']}."
            if one["kind"] == "child":
                why = _link_parent(project, where, made, item["workitem"])
                if why is not None:
                    said += f" It is not under its feature yet ({why}); the next push tries again."
            done.append(said)
    text = "\n".join(done + [f"Not sent: {line}." for line in failed]) + "\n"
    if appended:
        text += f"Recorded {len(appended)} workitem.linked; the spec's work-item view shows the ids.\n"
    return {"wrote": bool(done), "board": where, "items": _shown(items), "appended": appended, "failed": failed,
            "text": text,
            "ending": wt.run_next("Bring the board's changes back as one note when there are some:", SKILL, WORD,
                                  *rest, "pull-changes")}


# Pull -------------------------------------------------------------------------------------------------------

WHO = "the people on the board"
MAX_PASSAGES = 200


def html_lines(text: object) -> list[str]:
    """A work item's HTML as plain lines: tags out, entities read, one line per paragraph or list item."""
    raw = re.sub(r"(?i)<\s*(?:br\s*/?|/p|/li|/div|/h\d|/tr)\s*>", "\n", str(text or ""))
    raw = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return [" ".join(line.split()) for line in raw.split("\n") if line.strip()]


def comments(project: Path, where: dict, workitem: int) -> list[dict]:
    """A work item's comments, read-only (GET only): [{text, who}]."""
    raw = read(project, ["az", "devops", "invoke", "--area", "wit", "--resource", "comments", "--route-parameters",
                         f"project={where['project']}", f"workItemId={workitem}", "--http-method", "GET",
                         "--api-version", "7.1-preview", "--organization", org_url(where), "--detect", "false",
                         "--output", "json"])
    from crav1_2.settings import data_policy_on  # noqa: PLC0415

    rows = (raw or {}).get("comments") or [] if isinstance(raw, dict) else []
    neutral = data_policy_on(project)  # 2.0.0-alpha.47: with the data policy on, no commenter is named
    out = []
    for row in rows:
        text = " ".join(html_lines((row or {}).get("text")))
        who = "" if neutral else (((row or {}).get("createdBy") or {}).get("displayName") or "").strip()
        if text:
            out.append({"text": text, "who": who or WHO})
    return out


def _same(line: str) -> str:
    return " ".join(re.sub(r"^\s*(?:#{1,6}\s+|[-*+]\s+|\d+\.\s+)", "", line).replace("**", "").split()).lower()


def board_changes(project: Path, state: dict, slug: str, where: dict) -> dict:
    """What the board holds that the kit did not send: {passages, shown, lines}. Reads only."""
    found = links(state, slug)
    feature, passages, shown, lines = found["feature"], [], [], [f"## {slug}"]
    if not feature:
        return {"passages": [], "shown": [f"{slug}: not on the board yet; nothing to pull."], "lines": []}
    sent = feature_text(project, slug)
    item = show(project, where, feature["workitem"])
    lines += [f"Feature {feature['workitem']}: {item['title']}", f"State: {item['state']}"]
    if item["title"] and _same(item["title"]) != _same(sent["title"]):
        quote = f"The feature's title on the board is now: {item['title']}"
        passages.append({"quote": quote, "who": WHO})
    known = {_same(line) for line in sent["text"].split("\n")}
    for line in html_lines(item["description"]):
        lines.append(line)
        if _same(line) not in known:
            passages.append({"quote": line, "who": WHO})
    if item["state"]:
        shown.append(f"{slug}: feature {feature['workitem']} is {item['state']} on the board.")
    for comment in comments(project, where, feature["workitem"]):
        lines.append(f"Comment by {comment['who']}: {comment['text']}")
        passages.append({"quote": comment["text"], "who": comment["who"]})
    for task, link in sorted(found["tasks"].items(), key=lambda pair: pair[1]["workitem"]):
        child = show(project, where, link["workitem"])
        label = vm.label(state, task)
        lines += [f"Child item {link['workitem']}: {child['title']}", f"State: {child['state']}"]
        if child["title"] and _same(child["title"]) != _same(label):
            passages.append({"quote": f"The child item {label} is titled on the board: {child['title']}", "who": WHO})
        done = (state.get("tasks") or {}).get(task, {}).get("done")
        if child["state"] and child["state"] not in ("New", "Proposed", "To Do"):
            note = " The task stays as it is here: only verify ticks a task." if not done else ""
            shown.append(f"{slug}: child item {link['workitem']} ({label}) is {child['state']} on the board.{note}")
            passages.append({"quote": f"The child item {label} is {child['state']} on the board.", "who": WHO})
    return {"passages": passages, "shown": shown, "lines": lines}


def pull_word(project: Path, args: list[str], name: str | None) -> dict:
    """``boards pull [<slug>] [yes]`` (C123): the board's changes as one captured note, never a spec edit."""
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415
    from crav1_2.repo import show_state  # noqa: PLC0415

    yes = bool(args) and args[-1] == "yes"
    rest = args[:-1] if yes else list(args)
    if len(rest) > 1:
        raise EngineError(f"Refused: boards pull takes at most one slug. Words: {USAGE}.")
    state = show_state(project)
    slugs = [slug for slug in specs(project, state, rest[0] if rest else None) if links(state, slug)["feature"]]
    if not slugs:
        return {"wrote": False, "text": "No spec is on the board yet, so there is nothing to pull. Wrote nothing.\n",
                "ending": wt.run_next("Push the specs first, after a preview:", SKILL, WORD, *rest)}
    where = place(project, name)
    passages, shown, original = [], [], [f"Azure Boards, {where['org']}/{where['project']}", ""]
    try:
        for slug in slugs:
            found = board_changes(project, state, slug, where)
            passages += found["passages"]
            shown += found["shown"]
            original += [*found["lines"], ""]
    except hr.Unreadable as exc:
        raise EngineError(f"Refused: the board could not be read ({exc.message}). Nothing was captured.") from exc
    seen, unique = set(), []
    for passage in passages:
        if _same(passage["quote"]) not in seen:
            seen.add(_same(passage["quote"]))
            unique.append(passage)
    shown_text = "".join(f"{line}\n" for line in shown)
    slug = slugs[0] if len(slugs) == 1 else None
    if not unique:
        return {"wrote": False, "paths": [], "shown": shown,
                "text": shown_text + "The board holds nothing the kit did not send. Wrote nothing.\n",
                "ending": "Run next: nothing needed now.\n"}
    if len(unique) > MAX_PASSAGES:
        raise EngineError(f"Refused: the board has {len(unique)} changed lines; a note keeps at most {MAX_PASSAGES}.")
    original += [passage["quote"] for passage in unique]
    payload = {"title": f"Board changes: {slug or 'the linked specs'}",
               "originals": [{"name": f"azure-boards-{slug or 'specs'}.md", "text": "\n".join(original) + "\n"}],
               "extractor": {"passages": [{"kind": "document", **passage} for passage in unique]}}
    out = add_to_sot(project, ["from-document"] + ([] if yes else ["dry-run"]), payload)
    said = f"{len(unique)} line{'s' if len(unique) != 1 else ''} from the board"
    if not yes:
        out["text"] = (shown_text + f"Would capture {said} as one from-document note, with a flat redacted text copy "
                       "beside it. No spec or task is edited, and no task is ticked. Wrote nothing.\n")
        out["ending"] = wt.run_next("Say yes to capture it; the skill adds yes to the same words:", SKILL, WORD,
                                    *rest, "pull-changes", "yes")
        out["shown"] = shown
        return out
    if out.get("wrote") is not True:
        return out  # a card the capture asks first (the address check), as add-to-sot shows it
    out["text"] = (shown_text + f"Captured {said} as note {out['note_id']}. No spec or task was edited, and no task "
                   "was ticked: the changes wait in the note.\n")
    out["ending"] = wt.run_next(f"Link the changes into {'the ' + slug + ' spec' if slug else 'a spec'}, card by card:",
                                "spec", "link-notes", *([slug] if slug else []))
    out["shown"] = shown
    return out


def _shown(items: list[dict]) -> list[dict]:
    out = []
    for item in items:
        for one in (item, *item["children"]):
            out.append({"slug": one["slug"], "kind": one["kind"], "title": one["title"], "workitem": one["workitem"]})
    return out


def boards_word(project: Path, args: list[str]) -> dict:
    """``boards where|suggest|push ...`` (2.0.0-alpha.45)."""
    from crav1_2.repo import require_init  # noqa: PLC0415
    from crav1_2.ship_git import take_repo  # noqa: PLC0415

    project = Path(project)
    require_init(project)
    words, name = take_repo(list(args))
    if not words or words[0] not in WORDS:
        raise EngineError(f"Refused: boards takes {', '.join(WORDS)} first. Words: {USAGE}.")
    handler = {"where": where_word, "suggest": suggest_word, "push": push_word, "pull": pull_word}[words[0]]
    return handler(project, words[1:], name)
