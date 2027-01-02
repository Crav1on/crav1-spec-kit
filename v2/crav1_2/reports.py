"""The report words in outside wording (2.0.0-alpha.42, C137, decision 10).

``report <feature|change|build> <target> <short|full> [save-copy [to <folder>]] [repo <name>]`` (the depth may come
before the target too). The skill words are the plan's six words, ``report-feature-short``, ``report-feature-full``,
``report-change-short``, ``report-change-full``, ``report-build-short`` and ``report-build-full`` (2.0.0-alpha.47).

- ``feature``: one feature (a 2.0 spec slug): what it does, who uses it, when it is done and where it stands. The
  full report keeps C4 levels 1 (context) and 2 (containers) with text, and level 3 (components) when the plan
  describes the built pieces (decision 10's C4 answer).
- ``change``: one change (a branch, a pull request the log knows, or a commit range): what changed, and for which
  feature.
- ``build``: one feature's build: its parts in dependency order and how far each one is.

Each report reads through the shared read (``known.known_read``, the where-we-stand lens for a feature, the wide
answer for a change) and through the same reader for the pages it quotes. The data-model and playbook reports stay
later.

Reports are for people outside the kit. The text says "feature", never "spec", and carries no kit word, task
handle, kit id, kit path or kit bookkeeping: every line is worded plain first (``plain_line``), a line that still is
not plain is left out and counted, and the whole text must pass the shared posted-text check (``review plain``) and
the positive check that it says feature where it names the capability (``review_post.feature_problems``). What
the kit has to say (the sources read, the lines left out, where a copy went) is in ``note``, never in the report.

The report is printed in chat. Nothing is written in git. ``save-copy`` writes one ``.md`` copy outside every
repository here: the Downloads folder, or the system temp folder, or ``to <folder>``.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from crav1_2 import known
from crav1_2 import names as kit_names
from crav1_2.errors import EngineError

TYPES = ("feature", "change", "build")
DEPTHS = ("short", "full")
# Kept for later (C137, C138): the data-model and playbook reports.
LATER = ("data-model", "playbook")
USAGE = ("report feature|change|build <target> short|full [save-copy [to <folder>]] [repo <name>] "
         "(feature and build: a spec slug; change: a branch, a pull request or a commit range)")
SHORT_ITEMS = 3
FULL_ITEMS = 12
STATE_WORDS = {"ready": "ready to build", "waiting": "waiting on another part", "held": "on hold",
               "claimed": "being built", "built": "built, not checked yet", "verified": "built and checked",
               "done": "done"}
FINISHED = ("verified", "done")
# Plain words for the kit's own words (2.0.0-alpha.42): the capability is a feature.
_SWAPS = ((re.compile(r"(?<![\w/-])specs(?![\w/-])", re.I), "features"),
          (re.compile(r"(?<![\w/-])spec(?![\w/-])", re.I), "feature"),
          (re.compile(r"(?<![\w/-])slices(?![\w/-])", re.I), "features"),
          (re.compile(r"(?<![\w/-])slice(?![\w/-])", re.I), "feature"),
          (re.compile(r"Source of Truth"), "the project notes"),
          (re.compile(r"(?<![\w-])SoT(?![\w-])"), "the project notes"),
          (re.compile(r"(?<![\w-])handovers(?![\w-])", re.I), "hand-offs"),
          (re.compile(r"(?<![\w-])handover(?![\w-])", re.I), "hand-off"))
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+(?:\[[ xX]\]\s+)?")
_TICKS = re.compile(r"`([^`]*)`")
_COMPONENT = re.compile(r"^- \*\*(?P<name>[^*]+)\*\*(?::\s*(?P<what>.*))?$")
_LINK = re.compile(r"^- (?P<a>.+?) → (?P<b>.+?)(?::\s*(?P<how>.*))?$")


# Plain words ---------------------------------------------------------------------------------------------------


def plain_line(text: str) -> str | None:
    """One line in outside wording, or None when it still names a kit word, handle, id or path."""
    from crav1_2.review_post import plain_problems  # noqa: PLC0415  the shared posted-text check

    line = " ".join(_TICKS.sub(r"\1", str(text or "")).split())
    for pattern, word in _SWAPS:
        line = pattern.sub(word, line)
    if not line or plain_problems(line):
        return None
    return line


class Writer:
    """The report's lines, each worded plain; a line that is not plain is left out and counted."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.dropped = 0

    def add(self, line: str = "", *, raw: bool = False) -> bool:
        if raw or not line.strip():
            self.lines.append(line)
            return True
        lead = re.match(r"^(\s*(?:#{1,3} |- |\d+\. |)\s*)", line).group(1)
        body = plain_line(line[len(lead):])
        if body is None:
            self.dropped += 1
            return False
        self.lines.append(lead + body)
        return True

    def items(self, rows: list[str], cap: int, *, numbered: bool = False) -> int:
        kept = 0
        for row in rows:
            if kept >= cap:
                break
            if self.add((f"{kept + 1}. " if numbered else "- ") + row):
                kept += 1
        return kept

    def text(self) -> str:
        out, blank = [], False
        for line in self.lines:
            if not line.strip():
                if out and not blank:
                    out.append("")
                blank = True
                continue
            out.append(line)
            blank = False
        return "\n".join(out).rstrip("\n") + "\n"


def _label(text: str, cap: int = 40) -> str:
    text = re.sub(r"[\"\[\]{}()<>|`]", "", " ".join(str(text).split()))
    return text if len(text) <= cap else text[: cap - 1].rstrip() + "…"


# Sources -------------------------------------------------------------------------------------------------------


def _bullets(body: str | None) -> list[str]:
    return [_BULLET.sub("", line).strip() for line in (body or "").splitlines()
            if _BULLET.match(line) and _BULLET.sub("", line).strip()]


def _prose(body: str | None) -> list[str]:
    """The first paragraph of a section that is not a list."""
    out = []
    for line in (body or "").splitlines():
        if not line.strip():
            if out:
                break
            continue
        if _BULLET.match(line) or line.lstrip().startswith(("<!--", "|", "```")):
            if out:
                break
            continue
        out.append(line.strip())
    return [" ".join(out)] if out else []


def _section(sections: dict[str, str], *keys: str) -> str | None:
    return next((sections[key] for key in keys if sections.get(key)), None)


def _feature(project: Path, state: dict, slug: str, reader: known.Reader) -> dict:
    """The feature's own pages, read with the shared reader."""
    from crav1_2 import view_model as vm  # noqa: PLC0415
    from crav1_2.parts import sections  # noqa: PLC0415
    from crav1_2.schema import SPEC_SLUG  # noqa: PLC0415

    if not SPEC_SLUG.fullmatch(slug or "") or slug not in vm.slices_by_slug(state):
        raise EngineError(f"Refused: {slug} is not a 2.0 spec; a feature or build report takes the slug of one. "
                          f"Words: {USAGE}.")
    pages = {}
    for rel, path in known.spec_files(project, slug):
        pages[rel.rsplit("/", 1)[1]] = (rel, reader.text(path) or "")
    if "spec.md" not in pages:
        raise EngineError(f"Refused: the spec {slug} has no spec.md to report on.")
    spec_rel, spec_text = pages["spec.md"]
    title = next((line[2:].strip() for line in spec_text.splitlines() if line.startswith("# ")), slug)
    plan = sections(pages.get("plan.md", ("", ""))[1])
    return {"slug": slug, "title": re.sub(r"(?i)\s*(spec|feature)$", "", title) or slug, "spec": sections(spec_text),
            "plan": plan, "text": spec_text, "sources": [rel for rel, _text in pages.values()],
            # Every slice id of the slug: a slug made twice keeps both, so no part of it is lost (as known.read_log).
            "slices": {sid for sid, found in known.slice_slugs(state).items() if found == slug}}


def _picture(project: Path, reader: known.Reader) -> dict:
    """The system picture's components and links, when the system notes have one."""
    from crav1_2.system_notes import PICTURE  # noqa: PLC0415

    path = project / PICTURE
    text = reader.text(path) if path.is_file() else None
    components, links, part = [], [], None
    for line in (text or "").splitlines():
        if line.startswith("## "):
            part = line[3:].strip().lower()
            continue
        if part == "components" and (found := _COMPONENT.match(line.strip())):
            components.append({"name": found.group("name").strip(), "what": (found.group("what") or "").strip()})
        elif part == "links" and (found := _LINK.match(line.strip())):
            links.append({"from": found.group("a").strip(), "to": found.group("b").strip(),
                          "how": (found.group("how") or "").strip()})
    return {"components": components, "links": links, "source": PICTURE if text else None}


def _ordered_tasks(state: dict, slices: set[str]) -> list[dict]:
    """The feature's tasks in dependency order: each after the ones it waits on, else in the order they were cut."""
    from crav1_2 import view_model as vm  # noqa: PLC0415

    tasks = [rec for slice_id in sorted(slices) for rec in vm.slice_tasks(state, slice_id) if not rec.get("removed")]
    tasks.sort(key=lambda rec: (rec.get("at", ""), rec["task"]))
    ids = {rec["task"] for rec in tasks}
    done, out = set(), []
    while len(out) < len(tasks):
        step = [rec for rec in tasks if rec["task"] not in done
                and all(dep in done or dep not in ids for dep in rec.get("after_tasks") or [])]
        if not step:  # a loop: the rest in cut order
            step = [rec for rec in tasks if rec["task"] not in done]
        for rec in step:
            done.add(rec["task"])
            out.append(rec)
    return out


def _plain_state(state: dict, rec: dict) -> str:
    """A task the shared task-state function does not list (its slice is not the slug's latest): from its own
    record, its verify result, and the tasks it waits on."""
    verify = rec.get("verify")
    result = verify.get("result") if isinstance(verify, dict) else verify
    if result == "verified":
        return "verified"
    if rec.get("done") or result:
        return "built"
    tasks = state.get("tasks") or {}
    waits = [tasks.get(dep) or {} for dep in rec.get("after_tasks") or []]
    if any(_plain_state(state, dep) not in FINISHED for dep in waits if dep and dep is not rec):
        return "waiting"
    return "ready"


def _build(state: dict, feature: dict) -> dict:
    from crav1_2 import view_model as vm  # noqa: PLC0415

    tasks = _ordered_tasks(state, feature["slices"])
    states = vm.task_states(state, feature["slug"])
    rows = []
    labels = {rec["task"]: rec.get("label") or "" for rec in tasks}
    for rec in tasks:
        word = (states.get(rec["task"]) or {}).get("state") or _plain_state(state, rec)
        after = [labels[dep] for dep in rec.get("after_tasks") or [] if dep in labels]
        rows.append({"label": rec.get("label") or "", "state": word, "after": after})
    finished = sum(1 for row in rows if row["state"] in FINISHED)
    built = sum(1 for row in rows if row["state"] in FINISHED + ("built",))
    return {"rows": rows, "finished": finished, "built": built, "total": len(rows)}


def _questions(state: dict, slices: set[str]) -> list[str]:
    return [rec["text"] for rec in sorted((state.get("questions") or {}).values(),
                                          key=lambda item: (item.get("at", ""), item["question"]))
            if rec.get("slice") in slices and rec.get("text") and (rec.get("status") or "open") == "open"]


def _verdict(feature: dict, build: dict) -> str:
    if not build["total"]:
        return f"Verdict: the {feature['title']} feature is planned; its build has not started."
    if build["finished"] == build["total"]:
        return f"Verdict: the {feature['title']} feature is built and checked ({build['total']} of {build['total']} " \
               "parts)."
    return (f"Verdict: the {feature['title']} feature is being built: {build['built']} of {build['total']} parts "
            f"built, {build['finished']} checked.")


def _stands(feature: dict, build: dict) -> str:
    """The verdict as a sentence of its own."""
    text = _verdict(feature, build)[len("Verdict: "):]
    return text[:1].upper() + text[1:]


# The reports ---------------------------------------------------------------------------------------------------


def feature_report(project: Path, state: dict, feature: dict, depth: str, reader: known.Reader) -> Writer:
    out = Writer()
    build = _build(state, feature)
    title = feature["title"]
    out.add(f"# {title}: feature report")
    out.add("")
    out.add(_verdict(feature, build))
    spec = feature["spec"]
    what = _prose(_section(spec, "problem", "goal", "goals", "summary", "what")) + \
        _bullets(_section(spec, "goal", "goals"))
    users = _bullets(_section(spec, "users-and-journeys", "users", "who")) or \
        _prose(_section(spec, "users-and-journeys", "users", "who"))
    checks = _bullets(_section(spec, "acceptance-checks", "acceptance-criteria", "scenarios"))
    rules = _bullets(_section(spec, "constraints", "rules"))
    questions = _questions(state, feature["slices"])
    if depth == "short":
        out.add("")
        if what:
            out.add(f"What the feature does: {what[0]}")
        if checks:
            out.add("It is done when:")
            out.items(checks, SHORT_ITEMS)
        if questions:
            out.add(f"Open questions: {len(questions)}.")
        return out
    out.add("")
    out.add("## What the feature does")
    out.items(what, FULL_ITEMS) if len(what) > 1 else out.add(what[0] if what else "Not described yet.")
    if users:
        out.add("")
        out.add("## Who uses it")
        out.items(users, FULL_ITEMS)
    if checks:
        out.add("")
        out.add("## When it is done")
        out.items(checks, FULL_ITEMS)
    if rules:
        out.add("")
        out.add("## Rules it keeps")
        out.items(rules, FULL_ITEMS)
    _c4(out, feature, _picture(project, reader), users)
    out.add("")
    out.add("## Where it stands")
    out.add(_stands(feature, build))
    if questions:
        out.add("")
        out.add("## Open questions")
        out.items(questions, FULL_ITEMS)
    return out


def _c4(out: Writer, feature: dict, picture: dict, users: list[str]) -> None:
    """C4 levels 1 and 2 with text, and level 3 when the plan describes the built pieces."""
    title = _label(feature["title"])
    blob = feature["text"].lower()
    touched = [row for row in picture["components"] if row["name"].lower() in blob]
    people = [_label(re.split(r"[:,.;]| - ", row, maxsplit=1)[0]) for row in users[:3]] or ["People who use it"]
    people = [name for name in (plain_line(person) for person in people) if name] or ["People who use it"]
    out.add("")
    out.add("## Context (C4 level 1)")
    lines = ["```mermaid", "flowchart LR"]
    lines += [f'  p{index}["{name}"] --> f["{title} feature"]' for index, name in enumerate(people, 1)]
    lines += [f'  f --> s{index}["{_label(row["name"])}"]' for index, row in enumerate(touched, 1)]
    lines.append("```")
    _diagram(out, lines)
    out.add(f"Look at who uses the {title} feature" + (" and which parts of the system it reaches." if touched else
                                                        "; the system notes name no other part it reaches."))
    out.add("")
    out.add("## Containers (C4 level 2)")
    if picture["components"]:
        index = {row["name"]: f"c{number}" for number, row in enumerate(picture["components"], 1)}
        lines = ["```mermaid", "flowchart LR"]
        lines += [f'  {index[row["name"]]}["{_label(row["name"])}"]' for row in picture["components"]]
        lines += [f'  {index[row["from"]]} -->|{_label(row["how"], 30) or "uses"}| {index[row["to"]]}'
                  for row in picture["links"] if row["from"] in index and row["to"] in index]
        lines.append("```")
        _diagram(out, lines)
        out.add("Look at the parts of the system and how they connect; the feature runs in the ones it names:")
        out.items([f"{row['name']}" + (f": {row['what']}" if row["what"] else "") for row in picture["components"]],
                  FULL_ITEMS)
    else:
        _diagram(out, ["```mermaid", "flowchart LR", f'  f["{title} feature"]', "```"])
        out.add("The system notes do not describe the parts of the system yet, so this level shows the feature "
                "alone.")
    pieces = _bullets(_section(feature["plan"], "built-pieces"))
    if pieces:
        out.add("")
        out.add("## Components (C4 level 3)")
        names = [_label(re.split(r"[:,.;]| - ", piece, maxsplit=1)[0]) for piece in pieces[:FULL_ITEMS]]
        names = [name for name in (plain_line(name) for name in names) if name]
        lines = ["```mermaid", "flowchart TB", f'  subgraph f["{title} feature"]']
        lines += [f'    k{number}["{name}"]' for number, name in enumerate(names, 1)]
        lines += ["  end", "```"]
        _diagram(out, lines)
        out.add("Look at the pieces the feature is built from:")
        out.items(pieces, FULL_ITEMS)


def _diagram(out: Writer, lines: list[str]) -> None:
    """A Mermaid block, only when every line of it is plain."""
    from crav1_2.review_post import plain_problems  # noqa: PLC0415

    if plain_problems("\n".join(lines)):
        out.dropped += 1
        return
    for line in lines:
        out.add(line, raw=True)


def build_report(state: dict, feature: dict, depth: str) -> Writer:
    out = Writer()
    build = _build(state, feature)
    out.add(f"# {feature['title']} feature: build report")
    out.add("")
    out.add(_verdict(feature, build))
    rows = [f"{row['label']}: {STATE_WORDS.get(row['state'], row['state'])}" + (
        f" (after {', '.join(row['after'])})" if row["after"] and depth == "full" else "") for row in build["rows"]]
    left = [row for row, rec in zip(rows, build["rows"]) if rec["state"] not in FINISHED]
    if depth == "short":
        if left:
            out.add("")
            out.add("Next up:")
            out.items(left, SHORT_ITEMS)
        return out
    out.add("")
    out.add("## Dependency order")
    if not out.items(rows, len(rows) or 1, numbered=True):
        out.add("No part is planned yet.")
    out.add("")
    out.add("## What is left")
    if not out.items(left, FULL_ITEMS):
        out.add("Nothing: every part is built and checked.")
    checked = [rec for rec in build["rows"] if rec["state"] in ("built",) + FINISHED]
    out.add("")
    out.add("## Checks")
    out.add(f"{build['finished']} of {len(checked)} built parts are checked." if checked else
            "No part is built yet, so nothing is checked.")
    return out


def _change_source(project: Path, state: dict, word: str, repo_name: str | None) -> dict:
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.critique import _change_match  # noqa: PLC0415  the same change words a review takes

    match = _change_match(project, state, word, repo_name)
    if match is None:
        raise EngineError(f"Refused: {word} names no branch, pull request or commit range here. Words: {USAGE}.")
    root, _name = sg.code_root(project, repo_name)
    if match.get("range"):
        span, branch_name = match["range"], None
    else:
        branch_name = match["branch"]
        base = sg.default_branch(root, sg.remote(root))
        span = f"{base}..{branch_name}"
    subjects = [line for line in sg.out(root, "log", "--no-merges", "--format=%s", span).splitlines() if line.strip()]
    diff_span = span.replace("..", "...", 1) if "..." not in span else span
    # The kit's own folders are kit bookkeeping, not the change: they are left out (the kit inside the source repo).
    kit = tuple(f"{folder}/" for folder in (kit_names.CONTENT_ROOT, kit_names.PROJECT_DIR, kit_names.NEW_PROJECT_DIR))
    files = [line for line in sg.out(root, "diff", "--name-only", diff_span).splitlines()
             if line.strip() and not line.startswith(kit)]
    branch = next((rec for rec in (state.get("branches") or {}).values()
                   if branch_name and rec.get("name") == branch_name and (rec.get("repo") or None) == repo_name), None)
    slug = None
    if branch:
        slug = ((state.get("slices") or {}).get(branch.get("slice")) or {}).get("slug")
    return {"match": match, "subjects": subjects, "files": files, "slug": slug, "branch": branch_name}


def change_report(project: Path, state: dict, change: dict, feature: dict | None, depth: str) -> Writer:
    out = Writer()
    shown = plain_line(change["branch"] or change["match"].get("ref") or "") or "this change"
    named = f"the {feature['title']} feature" if feature else None
    out.add(f"# Change report: {shown}" if shown != "this change" else "# Change report")
    out.add("")
    count, files = len(change["subjects"]), len(change["files"])
    out.add(f"Verdict: {count} commit{'s' if count != 1 else ''} and {files} file{'s' if files != 1 else ''} "
            "changed" + (f", for {named}." if named else ", for no feature the notes know of yet."))
    if depth == "short":
        if change["subjects"]:
            out.add("")
            out.add("What changed:")
            out.items(change["subjects"], SHORT_ITEMS)
        return out
    out.add("")
    out.add("## What changed")
    if not out.items(change["subjects"], FULL_ITEMS):
        out.add("No commit yet.")
    folders: dict[str, int] = {}
    for path in change["files"]:
        top = path.split("/", 1)[0] if "/" in path else "(top folder)"
        folders[top] = folders.get(top, 0) + 1
    if folders:
        out.add("")
        out.add("## Where in the code")
        out.items([f"{name}: {number} file{'s' if number != 1 else ''}" for name, number in sorted(folders.items())],
                  FULL_ITEMS)
    if feature:
        what = _prose(_section(feature["spec"], "problem", "goal", "goals", "summary", "what"))
        out.add("")
        out.add("## For which feature")
        out.add(f"The {feature['title']} feature" + (f": {what[0]}" if what else "."))
        out.add(_stands(feature, _build(state, feature)))
    return out


# The word ------------------------------------------------------------------------------------------------------


def _outside_folder(project: Path, raw: str | None, roots: list[Path]) -> Path:
    from crav1_2.run_rules import temp_dir  # noqa: PLC0415  the host temp directory, never /tmp (C005)

    if raw:
        folder = Path(raw).expanduser()
        folder = folder if folder.is_absolute() else Path.cwd() / folder
    else:
        # The shared Downloads folder (2.0.0-alpha.44, crav1_2.export), the test override included.
        from crav1_2.export import downloads_folder  # noqa: PLC0415

        downloads = downloads_folder()
        folder = downloads if downloads.is_dir() else temp_dir()
    if not folder.is_dir():
        raise EngineError(f"Refused: {raw} is not a folder.")
    for top in {Path(project).resolve(), *(root.resolve() for root in roots)}:
        try:
            folder.resolve().relative_to(top)
        except ValueError:
            continue
        raise EngineError("Refused: a saved copy goes outside the repository, never into git: the Downloads folder, "
                          "or `to <folder>` outside it.")
    return folder


def _parse(words: list[str]) -> dict:
    words = list(words)
    if not words or words[0] not in TYPES + LATER:
        raise EngineError(f"Refused: report takes a type and a depth. Words: {USAGE}.")
    if words[0] in LATER:
        raise EngineError(f"Refused: the {words[0]} report comes later; it is not built yet.")
    # The depth is one word anywhere after the type: report feature full <slug>, or report feature <slug> full.
    depths = [word for word in words[1:] if word in DEPTHS]
    if len(depths) != 1:
        raise EngineError(f"Refused: say short or full, once. Words: {USAGE}.")
    out = {"type": words[0], "depth": depths[0], "save": False, "to": None}
    rest = [word for word in words[1:] if word not in DEPTHS]
    if "save-copy" in rest:
        at = rest.index("save-copy")
        tail = rest[at + 1:]
        out["save"] = True
        if tail[:1] == ["to"]:
            if len(tail) < 2:
                raise EngineError("Refused: to takes a folder outside the repository.")
            out["to"] = tail[1]
            tail = tail[2:]
        rest = rest[:at] + tail
    if len(rest) != 1:
        raise EngineError(f"Refused: name one target. Words: {USAGE}.")
    out["target"] = rest[0]
    return out


def report(project: Path, words: list[str], repo_name: str | None = None) -> dict:
    """``report <type> <depth> <target> [save-copy [to <folder>]]``: one report in outside wording, in chat."""
    from crav1_2 import review_post  # noqa: PLC0415
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415

    require_init(project)
    asked = _parse(words)
    kind, depth, target = asked["type"], asked["depth"], asked["target"]
    state = fold_events(read_events(project))
    reader = known.Reader()
    change = None
    if kind == "change":
        change = _change_source(project, state, target, repo_name)
        feature = _feature(project, state, change["slug"], reader) if change["slug"] else None
        # The shared read behind the report: the wide answer on the feature, or on the change words.
        read = known.known_read(project, [change["slug"] or target], repo_name)
    else:
        feature = _feature(project, state, target, reader)
        read = known.known_read(project, [target, "lens", "where-we-stand"], repo_name)
    if kind == "feature":
        out = feature_report(project, state, feature, depth, reader)
    elif kind == "build":
        out = build_report(state, feature, depth)
    else:
        out = change_report(project, state, change, feature, depth)
    text = out.text()
    review_post.check_plain(text, "the report", feature=feature["title"] if feature else True)
    sources = sorted({*(feature["sources"] if feature else []),
                      *(row["source"] for rows in read["hits"].values() for row in rows)})
    note = [f"Report {kind} {depth}: read through the shared read ({', '.join(read['areas']) or 'nothing more'})."]
    if out.dropped:
        note.append(f"{out.dropped} line{'s' if out.dropped != 1 else ''} left out: "
                    f"{'they' if out.dropped != 1 else 'it'} named kit words, handles or paths.")
    paths = []
    if asked["save"]:
        roots = []
        try:
            roots.append(sg.code_root(project, repo_name)[0])
        except EngineError:
            pass
        folder = _outside_folder(project, asked["to"], roots)
        name = f"{re.sub(r'[^a-z0-9]+', '-', target.lower()).strip('-') or 'change'}-report-{kind}-{depth}-" \
               f"{date.today().isoformat()}.md"
        path = folder / name
        path.write_text(text, encoding="utf-8")
        paths.append(str(path))
        note.append(f"Saved a copy outside the repository: {path.as_uri()}")
    # Where the spec meets the report (C001): the reminder goes in the note, never in the report, which says feature.
    from crav1_2.words import REMINDER  # noqa: PLC0415

    note.append(REMINDER)
    note.append("Nothing was written in git." if not paths else "Nothing else was written, and nothing in git.")
    return {"wrote": bool(paths), "type": kind, "depth": depth, "target": target, "report": text, "text": text,
            "note": "\n".join(note) + "\n", "sources": sources, "dropped": out.dropped, "saved": paths,
            "ending": "Run next: nothing needed now.\n"}


def report_word(project, args: list[str]) -> dict:
    """``report ...`` (2.0.0-alpha.42)."""
    from crav1_2.ship_git import take_repo  # noqa: PLC0415

    rest, name = take_repo(list(args))
    return report(Path(project), rest, name)
