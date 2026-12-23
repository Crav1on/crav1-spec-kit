"""``design go-ahead``: the one reviewed step that copies a design out of the log (2.0.0-alpha.16).

- ``design go-ahead <topic> review`` is read-only: the findings the log shows
  (open questions with who, stages that need another look, a new pick on a
  decision an earlier go-ahead accepted, clashes, notes not yet swept).
- ``design go-ahead <topic> [--slice <slug>] [--accept-findings "<words>"]...``
  writes, and only when the log shows no findings or the user accepted them:
  the topic's block under ``## Decided, not built yet`` in the architecture
  page (``paths.ARCH_SPEC``, under the system notes; never under ``## Confirmed``), its still-open
  questions under ``## Open questions``, one decision record (ADR) per live
  decision, and one ``design.went_ahead`` event.

2.0.0-alpha.40: open questions are linked, not copied (A3 D9): each line names the question's handle and who, and
links the design record. ``review`` also shows the kept findings of the architecture critic (``check-architecture``,
run at any time in a session; kept ones are findings to fix or accept) and, read-only, the draft ADRs and the
diagrams go-ahead would write (``--slice``, ``--diagram-file``). ``--diagram-file <path>`` stores a diagram drawn
in chat in ``<system>/diagrams/<topic>.md``. Go-ahead writes only the system notes and per-spec ``adr/``. Carte
blanche never runs here; it runs once, when the topic is opened.

A second go-ahead replaces the topic's block. A decision keeps its ADR across
wording fixes; a new pick gets a new ADR and the old ADR is marked superseded.
Nothing here pushes, opens a pull request, merges, tags or releases. The
session never offers go-ahead: it runs only when the user says it.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from string import Template

from crav1_2 import design_views as dv
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError, PathGuardError, SchemaError
from crav1_2.event_types import SLUG
from crav1_2.fold_types import same_text
from crav1_2.ids import handle
from crav1_2.names import SYSTEM_DIR
from crav1_2.paths import ARCH_SPEC, guarded_goahead_write, spec_dir, spec_rel, system_rel, view_rel
from crav1_2.system_notes import write_system_page
from crav1_2.schema import now_utc, validate_event
from crav1_2.view_model import day

# The design session record the ADRs and the architecture page link to (a generated view, 2.0.0-alpha.25 place).
DESIGNS = view_rel("designs.md")


def _rel(target: str, start: str) -> str:
    return os.path.relpath(target, start).replace(os.sep, "/")

DECIDED = "## Decided, not built yet"
OPEN_Q = "## Open questions"
TEMPLATE = Path(__file__).resolve().parent / "templates" / "adr.md"
_ADR_NAME = re.compile(r"^(\d{4})-[a-z0-9-]+\.md$")
_ADR_DECISION = re.compile(r"^- Decision: .*$", re.M)
_ADR_STATUS = re.compile(r"^- Status: accepted[ \t]*$", re.M)
_DECISION_ID = re.compile(r"decision_[0-9A-Z]{26}")


def word(repo: Path, args: list[str]) -> str:
    from crav1_2.design import _known, _state

    if not args:
        raise EngineError("Refused: design go-ahead takes one topic, as in `design go-ahead sample-topic review`.")
    topic, rest = args[0], args[1:]
    state = _state(repo)
    design = _known(state, topic)
    review = bool(rest) and rest[0] == "review"
    slice_slug, accepted, diagrams = _flags(repo, rest[1:] if review else rest)
    if review:
        if accepted:
            raise EngineError("Refused: design go-ahead review takes --slice and --diagram-file only; it accepts "
                              "nothing and writes nothing.")
        return review_text(state, design, repo=repo, slice_slug=slice_slug, diagrams=diagrams)
    return go_ahead(repo, design, slice_slug, accepted, diagrams)


DIAGRAM_MAX = 32 * 1024


def _flags(repo: Path, rest: list[str]) -> tuple[str | None, list[str], list[str]]:
    slice_slug = None
    accepted: list[str] = []
    diagrams: list[str] = []
    index = 0
    while index < len(rest):
        flag = rest[index]
        if flag not in ("--slice", "--accept-findings", "--diagram-file") or index + 1 >= len(rest):
            raise EngineError("Refused: design go-ahead takes review, or --slice <slug>, --diagram-file <path> (a "
                              "diagram drawn in chat, once per diagram) and --accept-findings \"<a finding the user "
                              "accepted, in their words>\" (once per finding).")
        value = rest[index + 1]
        if flag == "--slice":
            if slice_slug is not None or not SLUG.fullmatch(value):
                raise EngineError("Refused: --slice takes one spec slug, like feed-intake.")
            slice_slug = value
        elif flag == "--diagram-file":
            diagrams.append(_diagram(repo, value))
        elif value.strip():
            accepted.append(value.strip())
        index += 2
    return slice_slug, accepted, diagrams


def _diagram(repo: Path, raw: str) -> str:
    """One diagram drawn in chat, from a file the skill wrote outside the repo (2.0.0-alpha.40): UTF-8 text."""
    path = Path(raw)
    path = path if path.is_absolute() else Path.cwd() / path
    if not path.is_file():
        path = Path(repo) / raw
    if not path.is_file():
        raise EngineError(f"Refused: --diagram-file {raw} is not a file. Nothing is written.")
    data = path.read_bytes()
    if len(data) > DIAGRAM_MAX or b"\x00" in data:
        raise EngineError(f"Refused: --diagram-file {raw} must be UTF-8 text of at most {DIAGRAM_MAX} bytes.")
    try:
        text = data.decode("utf-8-sig").replace("\r\n", "\n").strip("\n")
    except UnicodeError as exc:
        raise EngineError(f"Refused: --diagram-file {raw} is not UTF-8 text.") from exc
    if not text.strip():
        raise EngineError(f"Refused: --diagram-file {raw} is empty.")
    return text


def diagram_rel(topic: str) -> str:
    """Where go-ahead stores a topic's diagrams drawn in chat (2.0.0-alpha.40): one page under the system notes."""
    return system_rel(f"diagrams/{topic}.md")


def _diagram_text(topic: str, diagrams: list[str], at: str) -> str:
    here = diagram_rel(topic).rsplit("/", 1)[0]
    lines = [f"# Diagrams: {topic}", "",
             f"Drawn in the design session and stored at go-ahead on {day(at)}. Designed in: "
             f"[{DESIGNS}#{topic}]({_rel(DESIGNS, here)}#{topic}).", ""]
    for number, text in enumerate(diagrams, 1):
        fenced = text if text.lstrip().startswith("```") else f"```\n{text}\n```"
        lines += [f"## Diagram {number}", "", fenced, ""]
    return "\n".join(lines).rstrip("\n") + "\n"


def _critic_findings(state: dict, design: str) -> list[dict]:
    """The kept, open findings of the architecture critic on this topic (2.0.0-alpha.40). It may run at any time in
    a session (``check-architecture``); go-ahead shows what it kept."""
    from crav1_2.critique import _findings_on  # noqa: PLC0415  the review engine reads this module's neighbours

    name = dv.slug(dv.topics(state)[design]["topic"])
    return [rec for rec in _findings_on(state, {"target": "design", "ref": name}, "architecture")
            if rec.get("state") == "kept" and not rec.get("closed")]


def findings(state: dict, design: str) -> list[str]:
    """What the log shows before a go-ahead. Derived, never written."""
    rec = dv.topics(state)[design]
    out = []
    for item in dv.open_items(state, design):
        if item["question"] is None:
            out.append(f"Clash: {item['text']}")
        else:
            out.append(f"Open question {handle(item['question'])}: {dv.open_text(item)}")
    for row in dv.stages(state, design):
        if row.get("state") == "needs-look":
            out.append(dv.stage_line(row) + ".")
    out += _reversals(state, design, rec)
    for found in _critic_findings(state, design):
        where = f" ({found['where']})" if found.get("where") else ""
        out.append(f"Architecture critic {handle(found['finding'])} [{found['severity']}]: {found['text']}{where}")
    notes = dv.unswept(rec)
    if notes:
        out.append(f"{dv.plural(notes, 'note')} of this topic not yet swept into the SoT.")
    return out


def _reversals(state: dict, design: str, rec: dict) -> list[str]:
    """A live decision whose pick differs from one an earlier go-ahead accepted on the same question."""
    accepted: dict[str, str] = {}
    for went in rec.get("went_ahead") or []:
        for did in went["decisions"]:
            accepted.setdefault(did, day(went["at"]))
    decisions = state.get("decisions") or {}
    out = []
    for row in dv.decided(state, design):
        if row["decision"] in accepted:
            continue
        for old in _older(decisions, row):
            if old["decision"] in accepted and not same_text(old["chosen"], row["chosen"]):
                out.append(f"{handle(row['decision'])} reverses {handle(old['decision'])}, accepted at the go-ahead "
                           f"on {accepted[old['decision']]}: \"{row['question']}\" was {dv.low(old['chosen'])}, now "
                           f"{dv.low(row['chosen'])}. A reversal needs its own yes.")
                break
    return out


def _older(decisions: dict, row: dict) -> list[dict]:
    """The decisions a decision replaced, newest first."""
    out, seen = [], set()
    rec = row
    while rec.get("replaces") and rec["replaces"] not in seen:
        seen.add(rec["replaces"])
        rec = decisions.get(rec["replaces"]) or {}
        if not rec.get("made"):
            break
        out.append(rec)
    return out


def review_text(state: dict, design: str, *, repo: Path | None = None, slice_slug: str | None = None,
                diagrams: list[str] | None = None) -> str:
    """The go-ahead preview: the findings (the architecture critic's kept ones among them), then, read-only, the
    draft ADRs and the diagrams go-ahead would write. Nothing is written."""
    rec = dv.topics(state)[design]
    found = findings(state, design)
    name = dv.slug(rec["topic"])
    head = f"Go-ahead review of {name}, from the log: " + (f"{dv.plural(len(found), 'finding')}." if found
                                                          else "no findings.")
    lines = [head, *[f"{number}. {text}" for number, text in enumerate(found, 1)]]
    lines.append(f"End state: \"{rec.get('end_state') or 'not recorded'}\"")
    critic = [run for run in (state.get("reviews") or {}).values()
              if run.get("check") == "architecture" and run.get("target") == "design" and run.get("ref") == name]
    lines.append(f"Architecture critic: {dv.plural(len(critic), 'run')} on this topic"
                 + (f", {dv.plural(len(_critic_findings(state, design)), 'kept finding')} (listed above)."
                    if critic else ", none yet."))
    if repo is not None:
        if slice_slug and not (repo / spec_dir(slice_slug)).is_dir():
            raise EngineError(f"Refused: there is no spec folder {spec_dir(slice_slug)}/. Nothing is written.")
        folder = spec_rel(slice_slug, "adr") if slice_slug else system_rel("adr")
        plan = _adr_plan(repo, state, design, rec, folder)
        marked = [(path, what) for path, what in plan["said"] if what.startswith("marked superseded")]
        drafts = [(path, text) for path, text in plan["writes"] if path not in dict(marked)]
        lines.append("")
        lines.append(f"Draft ADRs, a read-only preview ({len(drafts)}); go-ahead writes them to {folder}/:"
                     if drafts else f"Draft ADRs: none new; go-ahead writes nothing new to {folder}/.")
        for path, text in drafts:
            lines += ["", f"--- {path}", text.rstrip("\n")]
        lines += [f"- {path}: would be {what}" for path, what in marked]
        if diagrams:
            lines += ["", f"Diagrams drawn in chat ({len(diagrams)}): go-ahead stores them in {diagram_rel(name)}."]
    lines.append("Nothing is written.")
    return "\n".join(lines) + "\n"


def go_ahead(repo: Path, design: str, slice_slug: str | None, accepted: list[str],
             diagrams: list[str] | None = None) -> str:
    from crav1_2.design import _append, _event, _state

    state = _state(repo)
    rec = dv.topics(state)[design]
    name = dv.slug(rec["topic"])
    found = findings(state, design)
    if found and not accepted:
        listed = "\n".join(f"{number}. {text}" for number, text in enumerate(found, 1))
        raise EngineError(f"Refused: the log shows {dv.plural(len(found), 'finding')} for {name} and none is "
                          f"accepted. Nothing is written.\n{listed}\nFix them first, or say which you accept: "
                          "--accept-findings \"<the user's words>\".")
    if slice_slug and not (repo / spec_dir(slice_slug)).is_dir():
        raise EngineError(f"Refused: there is no spec folder {spec_dir(slice_slug)}/. Nothing is written.")
    folder = spec_rel(slice_slug, "adr") if slice_slug else system_rel("adr")
    at = now_utc()
    # Check the event before any file is written, so a refusal writes nothing.
    data = {"design": design, "wrote": [ARCH_SPEC]}
    if slice_slug:
        data["slice"] = slice_slug
    if accepted:
        data["accepted_findings"] = accepted
    _valid(_event("design.went_ahead", data, at))
    plan = _adr_plan(repo, state, design, rec, folder)
    pictures = diagram_rel(name)
    spec_old = (repo / ARCH_SPEC).read_text(encoding="utf-8") if (repo / ARCH_SPEC).is_file() else ""
    spec_new, copied = _spec_text(spec_old, state, design, rec, plan["records"],
                                  pictures if diagrams or (repo / pictures).is_file() else None)
    # The spec first: its guard (Confirmed and 1.x marks unchanged) is the one most likely to refuse.
    writes = [(ARCH_SPEC, spec_new), *plan["writes"]]
    if diagrams:
        # Diagrams drawn in chat are stored at go-ahead (2.0.0-alpha.40), under the system notes only.
        writes.append((pictures, _diagram_text(name, diagrams, at)))
        plan["said"].append((pictures, dv.plural(len(diagrams), "diagram") + " drawn in chat"))
    data["wrote"] = sorted({path for path, _text in writes})
    event = _event("design.went_ahead", data, at)
    _valid(event)
    done: list[str] = []
    try:
        for path, text in writes:
            if path.startswith(SYSTEM_DIR + "/"):
                # The system notes have one writer (2.0.0-alpha.29); go-ahead keeps its own guard through it.
                write_system_page(repo, path, text, kind="goahead")
            else:
                guarded_goahead_write(repo, path, text.encode("utf-8"))
            done.append(path)
    except PathGuardError as exc:
        written = ", ".join(done) if done else "nothing"
        raise EngineError(f"{exc} Go-ahead stopped there and recorded no event. Written before it: {written}.") from exc
    _append(repo, [event])
    lines = [f"Went ahead: {name}. Wrote:"]
    lines.append(f"- {ARCH_SPEC}: the topic under \"Decided, not built yet\""
                 + (f", {dv.plural(copied, 'open question')} linked under \"Open questions\"" if copied else ""))
    lines += [f"- {path}: {what}" for path, what in plan["said"]]
    lines.append("Recorded design.went_ahead.")
    # 2.0.0-alpha.28: one push path. The commit word commits and pushes (it catches up first); ship opens the PR.
    from crav1_2 import words as wt  # noqa: PLC0415  the words table

    # A topic with no spec opens its pull request with for-design (2.0.0-alpha.40, A8 D17), only on a branch.
    pr_words = (slice_slug,) if slice_slug else (wt.FOR_DESIGN, name)
    commit = f"Commit and push this branch:\n`{wt.command('commit', 'and-push')}`\n"
    if _on_base(repo):
        # 2.0.0-alpha.47 (2.1): on a base branch the work branch comes first, and never open-pr for-design.
        ending = ("Run next:\nGo-ahead wrote these files on a base branch; make the work branch first, then commit "
                  "them with the log. Do not plan until its pull request is merged.\n\n"
                  f"Make the work branch:\n`{wt.command('ship', 'new-branch', slice_slug or name)}`\n\n{commit}")
        if slice_slug:
            ending += f"\nOpen its pull request:\n`{wt.command('ship', 'open-pr', slice_slug)}`\n"
    else:
        ending = ("Run next:\nGo-ahead wrote these files on this branch; commit them with the log. Do not plan until "
                  f"this pull request is merged.\n\n{commit}\n"
                  f"Open its pull request:\n`{wt.command('ship', 'open-pr', *pr_words)}`\n")
    check_ending(ending)
    return "\n".join(lines) + "\n\n" + ending


def _on_base(repo: Path) -> bool:
    """Whether the project is on a base branch (main, master, develop, the default branch or release/*)."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415  ship_git reads the design views

    here = sg.current(repo)
    return bool(here) and sg.is_base(here, sg.default_branch(repo, sg.remote(repo)))


def _valid(event: dict) -> None:
    try:
        validate_event(event)
    except SchemaError as exc:
        raise EngineError(exc.message) from exc


def _existing(repo: Path, rec: dict, folder: str) -> dict[str, dict]:
    """Decision id to its ADR, read from this folder and from the files earlier go-aheads wrote."""
    folders = {folder} | {path.rsplit("/", 1)[0] for went in rec.get("went_ahead") or []
                          for path in went["wrote"] if "/adr/" in path}
    out: dict[str, dict] = {}
    for name in sorted(folders):
        base = repo / name
        if not base.is_dir():
            continue
        for path in sorted(base.iterdir()):
            match = _ADR_NAME.fullmatch(path.name)
            if not match or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            line = _ADR_DECISION.search(text)
            for did in _DECISION_ID.findall(line.group(0) if line else ""):
                out[did] = {"path": f"{name}/{path.name}", "number": match.group(1), "text": text}
    return out


def _next_number(repo: Path, folder: str) -> int:
    base = repo / folder
    numbers = [int(match.group(1)) for path in (base.iterdir() if base.is_dir() else [])
               if (match := _ADR_NAME.fullmatch(path.name))]
    return max(numbers, default=0) + 1


def _adr_plan(repo: Path, state: dict, design: str, rec: dict, folder: str) -> dict:
    """Which ADRs to write and which to mark superseded. One per live decision; a wording fix keeps its ADR."""
    decisions = state.get("decisions") or {}
    existing = _existing(repo, rec, folder)
    number = _next_number(repo, folder)
    writes: list[tuple[str, str]] = []
    said: list[tuple[str, str]] = []
    records: list[tuple[str, str]] = []
    superseded: dict[str, tuple[str, str]] = {}
    for row in dv.decided(state, design):
        older = _older(decisions, row)
        same = [row] + _same_pick(row, older)
        kept = next((existing[item["decision"]] for item in same if item["decision"] in existing), None)
        if kept:
            records.append((kept["number"], kept["path"]))
            new_path, new_number = kept["path"], kept["number"]
        else:
            new_number = f"{number:04d}"
            new_path = f"{folder}/{new_number}-{(dv.slug(row['question'])[:60].strip('-') or 'decision')}.md"
            number += 1
            writes.append((new_path, _adr_text(row, rec, new_number, new_path, older, existing)))
            said.append((new_path, f"ADR {new_number}, accepted ({handle(row['decision'])})"))
            records.append((new_number, new_path))
        for old in older[len(same) - 1:]:
            adr = existing.get(old["decision"])
            if adr and adr["path"] != new_path and _ADR_STATUS.search(adr["text"]):
                superseded[adr["path"]] = (new_number, new_path)
    for path, (new_number, new_path) in sorted(superseded.items()):
        text = (repo / path).read_text(encoding="utf-8")
        link = os.path.relpath(new_path, path.rsplit("/", 1)[0]).replace(os.sep, "/")
        writes.append((path, _ADR_STATUS.sub(f"- Status: superseded by [ADR {new_number}]({link})", text, count=1)))
        said.append((path, f"marked superseded by ADR {new_number}"))
    return {"writes": writes, "said": said, "records": records}


def _same_pick(row: dict, older: list[dict]) -> list[dict]:
    """The wording fixes in front of a decision: older decisions with the same pick, up to the first new pick."""
    out = []
    for old in older:
        if not same_text(old["chosen"], row["chosen"]):
            break
        out.append(old)
    return out


def _adr_text(row: dict, rec: dict, number: str, path: str, older: list[dict], existing: dict) -> str:
    folder = path.rsplit("/", 1)[0]
    topic = dv.slug(rec["topic"])
    options = []
    for option in row["options"]:
        options.append(f"- {option}" + (f" (no alternative: {row['no_alternative']})"
                                        if len(row["options"]) == 1 and row.get("no_alternative") else ""))
    replaced = next((existing[old["decision"]] for old in older if old["decision"] in existing), None)
    more = [f"Recorded in the design session on {day(row['at'])}."]
    if replaced:
        link = os.path.relpath(replaced["path"], folder).replace(os.sep, "/")
        more.append(f"Supersedes [ADR {replaced['number']}]({link}).")
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        number=number, title=row["question"], date=day(row["at"]), deciders=row.get("who") or "not recorded",
        handle=handle(row["decision"]), decision=row["decision"], topic=topic,
        designs=DESIGNS, designed_in=os.path.relpath(DESIGNS, folder).replace(os.sep, "/") + f"#{topic}",
        question=row["question"], options="\n".join(options), chosen=row["chosen"], why=dv._sentence(row["why"]),
        more=" ".join(more),
    )


def _spec_text(text: str, state: dict, design: str, rec: dict, records: list[tuple[str, str]],
               pictures: str | None = None) -> tuple[str, int]:
    """The architecture spec with the topic's block under Decided, not built yet, and its open questions linked."""
    topic = dv.slug(rec["topic"])
    head = f"### {topic} (design topic)"
    here = ARCH_SPEC.rsplit("/", 1)[0]
    block = [head, "", f"Designed in: [{DESIGNS}#{topic}]({_rel(DESIGNS, here)}#{topic})"]
    if records:
        block.append("Decision records: " + ", ".join(
            f"[ADR {number}]({_rel(path, here)})"
            for number, path in sorted(records)))
    if pictures:
        block.append(f"Diagrams: [{pictures}]({_rel(pictures, here)})")
    block += ["", rec.get("end_state") or "End state not recorded."]
    staged = dv.stages(state, design)
    if staged:
        block += ["", "Stages:", *[f"- {dv.stage_line(row)}" for row in staged]]
    body = "\n".join(block) + "\n"
    text = text if text.strip() else "# Architecture\n"
    lines = text.splitlines(keepends=True)
    start = next((index for index, line in enumerate(lines) if line.rstrip() == head), None)
    if start is not None:
        end = next((index for index in range(start + 1, len(lines)) if lines[index].startswith(("## ", "### "))),
                   len(lines))
        text = "".join(lines[:start]) + body + "\n" + "".join(lines[end:]).lstrip("\n")
    elif re.search(rf"^{re.escape(DECIDED)}[ \t]*$", text, re.M):
        # A new topic goes at the end of the section, after any intro line and earlier topics.
        match = re.search(rf"^{re.escape(DECIDED)}[ \t]*\n?(.*?)(?=^## |\Z)", text, flags=re.S | re.M)
        content = match.group(1).rstrip("\n")
        tail = text[match.end(1):]
        text = (text[:match.start(1)] + (content + "\n\n" if content.strip() else "\n") + body
                + ("\n" + tail if tail else ""))
    else:
        section = (f"{DECIDED}\n\nApproved designs that are not built yet. A part moves up to Confirmed once the "
                   f"code or the environment shows it.\n\n{body}\n")
        if re.search(rf"^{re.escape(OPEN_Q)}[ \t]*$", text, re.M):
            text = re.sub(rf"^{re.escape(OPEN_Q)}[ \t]*$", lambda match: section + OPEN_Q, text, count=1, flags=re.M)
        else:
            text = text.rstrip("\n") + "\n\n" + section
    return _open_questions(text.rstrip("\n") + "\n", state, design, topic)


def _open_questions(text: str, state: dict, design: str, topic: str) -> tuple[str, int]:
    """Link the topic's still-open questions (2.0.0-alpha.40, A3 D9): linked, not copied. Each line names the
    question's handle and who has the fact or decides, and links the design record that holds its text; the log
    stays the one place the question lives. A question linked before is skipped."""
    here = ARCH_SPEC.rsplit("/", 1)[0]
    link = f"[{DESIGNS}#{topic}]({_rel(DESIGNS, here)}#{topic})"
    rows = []
    for item in dv.open_items(state, design):
        if item["question"] is None:
            key = f"A clash in design {topic}"
            rows.append((f"- {key}, open until a decision settles it: {link}", key))
        else:
            who = item.get("who") or "who decides is not named"
            key = f"{handle(item['question'])} (design {topic};"
            rows.append((f"- Open question {key} {who}): {link}", key))
    rows = list({key: (row, key) for row, key in rows}.values())  # one line per clash link
    if not rows:
        return text, 0
    if not re.search(rf"^{re.escape(OPEN_Q)}[ \t]*$", text, re.M):
        text = text.rstrip("\n") + f"\n\n{OPEN_Q}\n\n"
    match = re.search(rf"^{re.escape(OPEN_Q)}[ \t]*\n(.*?)(?=^## |\Z)", text, flags=re.S | re.M)
    section = match.group(1)
    new = [row for row, key in rows if key not in section]
    if not new:
        return text, 0
    kept = section.rstrip("\n")
    joined = (kept + "\n" if kept.strip() else "\n") + "\n".join(new) + "\n"
    tail = text[match.end(1):]
    return text[:match.start(1)] + joined + ("\n" + tail if tail else ""), len(new)
