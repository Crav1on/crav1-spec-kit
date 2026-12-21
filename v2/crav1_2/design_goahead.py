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
    if rest == ["review"]:
        return review_text(state, design)
    slice_slug, accepted = _flags(rest)
    return go_ahead(repo, design, slice_slug, accepted)


def _flags(rest: list[str]) -> tuple[str | None, list[str]]:
    slice_slug = None
    accepted: list[str] = []
    index = 0
    while index < len(rest):
        flag = rest[index]
        if flag not in ("--slice", "--accept-findings") or index + 1 >= len(rest):
            raise EngineError("Refused: design go-ahead takes review, or --slice <slug> and --accept-findings "
                              "\"<a finding the user accepted, in their words>\" (once per finding).")
        value = rest[index + 1]
        if flag == "--slice":
            if slice_slug is not None or not SLUG.fullmatch(value):
                raise EngineError("Refused: --slice takes one spec slug, like feed-intake.")
            slice_slug = value
        elif value.strip():
            accepted.append(value.strip())
        index += 2
    return slice_slug, accepted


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


def review_text(state: dict, design: str) -> str:
    rec = dv.topics(state)[design]
    found = findings(state, design)
    name = dv.slug(rec["topic"])
    head = f"Go-ahead review of {name}, from the log: " + (f"{dv.plural(len(found), 'finding')}." if found
                                                          else "no findings.")
    lines = [head, *[f"{number}. {text}" for number, text in enumerate(found, 1)]]
    lines.append(f"End state: \"{rec.get('end_state') or 'not recorded'}\"")
    lines.append("Nothing is written.")
    return "\n".join(lines) + "\n"


def go_ahead(repo: Path, design: str, slice_slug: str | None, accepted: list[str]) -> str:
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
    spec_old = (repo / ARCH_SPEC).read_text(encoding="utf-8") if (repo / ARCH_SPEC).is_file() else ""
    spec_new, copied = _spec_text(spec_old, state, design, rec, plan["records"])
    # The spec first: its guard (Confirmed and 1.x marks unchanged) is the one most likely to refuse.
    writes = [(ARCH_SPEC, spec_new), *plan["writes"]]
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
                 + (f", {dv.plural(copied, 'open question')} under \"Open questions\"" if copied else ""))
    lines += [f"- {path}: {what}" for path, what in plan["said"]]
    lines.append("Recorded design.went_ahead.")
    # 2.0.0-alpha.28: one push path. The commit word commits and pushes (it catches up first); ship opens the PR.
    from crav1_2 import words as wt  # noqa: PLC0415  the words table

    ending = ("Run next:\nGo-ahead wrote these files on this branch; commit them with the log. Do not plan until "
              f"this pull request is merged.\n\nCommit and push this branch:\n`{wt.command('commit', 'and-push')}`\n\n"
              f"Open its pull request:\n`{wt.command('ship', 'open-pr')}`\n")
    check_ending(ending)
    return "\n".join(lines) + "\n\n" + ending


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


def _spec_text(text: str, state: dict, design: str, rec: dict, records: list[tuple[str, str]]) -> tuple[str, int]:
    """The architecture spec with the topic's block under Decided, not built yet, and its open questions."""
    topic = dv.slug(rec["topic"])
    head = f"### {topic} (design topic)"
    here = ARCH_SPEC.rsplit("/", 1)[0]
    block = [head, "", f"Designed in: [{DESIGNS}#{topic}]({_rel(DESIGNS, here)}#{topic})"]
    if records:
        block.append("Decision records: " + ", ".join(
            f"[ADR {number}]({_rel(path, here)})"
            for number, path in sorted(records)))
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
    """Copy the topic's still-open questions, naming who has the fact or decides. A question copied before is skipped."""
    rows = []
    for item in dv.open_items(state, design):
        if item["question"] is None:
            line = f"- {item['text']} (design {topic})"
            rows.append((line, line))
        else:
            who = item.get("who") or "who decides is not named"
            key = f"design {topic}, {handle(item['question'])})"
            rows.append((f"- {item['text']} ({who}; {key}", key))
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
