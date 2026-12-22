"""Granular parts: content fingerprints, the rerun planner, and the part walk record.

A flow (``crav1_2.flows``) lists parts that declare what they read and write.
This module reads one slice and the event log and answers two questions:

- ``plan``: which parts must rerun, in order, and which are skipped, each with
  a one-line reason. A part reruns when the finding names it, when it has not
  finished, when it was reopened, when something it reads changed since it
  last finished (by content fingerprint, never by file time), or when an
  earlier rerun part writes something it reads.
- ``parts``: the state of each part on one spec, derived from the
  ``part.*`` events only.

Read-only, except ``part_finish`` and ``part_reopen``, which append one event.
No git, no host, no network.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import slice_parse as sp
from crav1_2.ending import _check as check_ending
from crav1_2.errors import EngineError
from crav1_2.flows import (
    DEC_ID,
    FlowError,
    KINDS,
    NOTE_ID,
    SECTIONED,
    SPEC_ID,
    TASK_ID,
    find_part,
    flow_names,
    load,
    load_clean,
    make_ref,
    ordered_parts,
    overlaps,
    parse_ref,
    show_part,
    show_ref,
    slug as slugify,
)
from crav1_2.fold import fold_events, part_key
from crav1_2.ready_check import slice_root
from crav1_2.names import PROJECT_DIR, SPECS_DIR
from crav1_2.refs import names_for
from crav1_2.repo import EVENTS, append_events, read_events, require_init
from crav1_2.schema import now_iso, validate_event
from crav1_2.ulid import decode, ulid

ABSENT = "absent"
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_TICK = re.compile(r"^(\s*[-*] )\[[xX]\]", re.M)


# ---------------------------------------------------------------- fingerprints


def normalize(text: str) -> str:
    """CRLF and LF read the same. Trailing spaces and edge blank lines do not count."""
    body = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in body.split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def fingerprint(text: str | None) -> str:
    """16 hex characters of SHA-256 over the normalized content, or ``absent``."""
    if text is None:
        return ABSENT
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()[:16]


def _json_print(value: object) -> str:
    if value is None:
        return ABSENT
    blob = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _lines_outside_fences(text: str):
    """(index, line, in_fence) for every line. A fenced line never starts a section."""
    fence = ""
    for index, line in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n")):
        stripped = line.lstrip()
        marker = stripped[:3]
        if marker in ("```", "~~~"):
            if not fence:
                fence = marker
                yield index, line, True
                continue
            if marker == fence:
                fence = ""
                yield index, line, True
                continue
        yield index, line, bool(fence)


def sections(text: str | None, aliases: dict[str, str] | None = None) -> dict[str, str]:
    """``## Heading`` sections by slug. The body runs to the next level 1 or 2 heading.

    The first section with a slug wins. An alias (old heading slug to section
    slug) fills a section the file does not have under its own name.
    """
    out: dict[str, str] = {}
    for item in sp.sections(text):
        key = slugify(item.title)
        if key and key not in out:
            out[key] = "\n".join(item.lines)
    for old, new in (aliases or {}).items():
        if new not in out and old in out:
            out[new] = out[old]
    return out


def _item_patterns(ident: str) -> tuple[re.Pattern, re.Pattern, re.Pattern]:
    code = re.escape(ident)
    headed = re.compile(rf"^(#{{3,4}})\s+(?:Scenario:\s*)?{code}\s*[:.]")
    labelled = re.compile(rf"^(\s*)(?:[-*]\s*)?(?:\*\*)?{code}(?:\*\*)?\s*[:.]\s+\S")
    tailed = re.compile(rf"^(\s*)[-*]\s+.+\({code}\)\s*\.?\s*$")
    return headed, labelled, tailed


def item_block(text: str | None, ident: str, aliases: dict[str, str] | None = None) -> tuple[str | None, str | None]:
    """The text of one labelled spec item (``### AC1:``, ``- C2: ...``, ``- name (C2)``) and its section slug."""
    if not text:
        return None, None
    headed, labelled, tailed = _item_patterns(ident)
    rows = list(_lines_outside_fences(text))
    section = None
    for at, (_index, line, fenced) in enumerate(rows):
        if fenced:
            continue
        heading = _HEADING.match(line)
        if heading and len(heading.group(1)) == 2:
            section = slugify(heading.group(2))
            section = (aliases or {}).get(section, section)
        match = headed.match(line)
        if match:
            level = len(match.group(1))
            body = [line]
            for _i, rest, rest_fenced in rows[at + 1:]:
                other = None if rest_fenced else _HEADING.match(rest)
                if other and len(other.group(1)) <= level:
                    break
                body.append(rest)
            return "\n".join(body), section
        match = labelled.match(line) or tailed.match(line)
        if match:
            return _indented_block(rows, at, len(match.group(1))), section
    return None, None


def _indented_block(rows: list, at: int, indent: int) -> str:
    body = [rows[at][1]]
    for _i, rest, _fenced in rows[at + 1:]:
        if rest.strip() and len(rest) - len(rest.lstrip()) <= indent:
            break
        body.append(rest)
    return "\n".join(body)


def task_blocks(text: str | None) -> dict[str, str]:
    """Each task row (``- [ ] T3 ...``) with its indented lines, in file order."""
    if text is None:
        return {}
    rows = list(_lines_outside_fences(text))
    out: dict[str, str] = {}
    for task in sp.task_rows(text):
        if task.id not in out:
            line = rows[task.line - 1][1]
            out[task.id] = _indented_block(rows, task.line - 1, len(line) - len(line.lstrip()))
    return out


# ---------------------------------------------------------------- one slice


class SliceView:
    """The files of one slice and the folded event log, read once."""

    def __init__(self, repo: Path, slug: str, flow: dict, events: list[dict] | None = None) -> None:
        self.repo = repo
        self.slug = slug
        self.flow = flow
        self.root = slice_root(repo, slug)
        self.texts: dict[str, str | None] = {}
        self.read: list[str] = []
        for kind, entry in flow["files"].items():
            self.texts[kind] = self._read(entry["path"])
        self.events = read_events(repo) if events is None else events
        if self.events:
            self.read.append(EVENTS)
        self.state = fold_events(self.events)
        self._names = None
        self._sections: dict[str, dict[str, str]] = {}

    def _read(self, name: str) -> str | None:
        path = self.root / name
        if not path.is_file():
            return None
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            raise EngineError(f"Refused: {name} is not UTF-8 (byte {exc.start}), so the plan stops.") from exc
        self.read.append(f"{SPECS_DIR}/{self.slug}/{name}")
        return text

    def aliases(self, kind: str) -> dict[str, str]:
        entry = self.flow["files"].get(kind) or {}
        return entry.get("aliases") or {}

    def section_map(self, kind: str) -> dict[str, str]:
        if kind not in self._sections:
            text = self.texts.get(kind)
            self._sections[kind] = sections(text, self.aliases(kind)) if text is not None else {}
        return self._sections[kind]

    def fingerprint(self, item: dict) -> str:
        kind = item["kind"]
        target = item["target"]
        if kind in SECTIONED:
            if self.texts.get(kind) is None:
                return ABSENT
            return fingerprint(self.section_map(kind).get(target))
        if kind == "spec-id":
            block, _section = item_block(self.texts.get("spec"), target, self.aliases("spec"))
            return fingerprint(block)
        if kind == "tasks":
            text = self.texts.get("tasks")
            if text is None:
                return ABSENT
            # A tick is build progress, not a change to the plan (2.0.0-alpha.36): a built task never reruns a part.
            blocks = {key: _TICK.sub(r"\1[ ]", block) for key, block in task_blocks(text).items()}
            if target == "all":
                return fingerprint("\n".join(blocks.values()))
            return fingerprint(blocks.get(target))
        if kind == "sot":
            notes = self.state.get("notes") or {}
            if target == "all":
                return _json_print(notes)
            return _json_print(notes.get(target))
        if kind == "decisions":
            decisions = self.state.get("decisions") or {}
            if target == "all":
                return _json_print(decisions)
            return _json_print(decisions.get(target))
        if kind == "questions":
            # The spec's open questions and their holds, from the log (2.0.0-alpha.35): never the spec file.
            from crav1_2.questions import open_questions  # noqa: PLC0415

            return _json_print([{"id": row["id"], "text": row["question"], "who": row.get("who"),
                                 "holds": [{key: hold.get(key) for key in ("scope", "waits_for")}
                                           for hold in row["holds"]]}
                                for row in open_questions(state=self.state, slug=self.slug)])
        return ABSENT

    def section_of(self, ident: str) -> str | None:
        _block, section = item_block(self.texts.get("spec"), ident, self.aliases("spec"))
        return section

    def touches(self, left: dict, right: dict) -> bool:
        """Overlap, plus a spec item and the spec section that holds it in this slice."""
        if overlaps(left, right):
            return True
        for one, two in ((left, right), (right, left)):
            if one["kind"] == "spec-id" and two["kind"] == "spec" and self.section_of(one["target"]) == two["target"]:
                return True
        return False

    def named(self, item: dict) -> dict:
        """The input with its plain name filled from the slice and the log."""
        if item.get("name"):
            return item
        if self._names is None:
            self._names = names_for(self.repo, spec=self.slug, state=self.state)
        code = item["target"]
        name = self._names.name(code, spec=self.slug)
        if not name and item["kind"] == "sot":
            name = ((self.state.get("notes") or {}).get(code) or {}).get("title") or ""
        return {**item, "name": name or f"Unnamed {_unnamed(item['kind'])}"}


def _unnamed(kind: str) -> str:
    return {"spec-id": "spec item", "tasks": "task", "sot": "note", "decisions": "decision"}.get(kind, "input")


# ---------------------------------------------------------------- words to inputs


def resolve_one(flow: dict, text: str) -> dict | None:
    """One input from what a person typed: a code, a heading, an id, or a readable form."""
    raw = text.strip()
    if not raw:
        return None
    tail = re.search(r"\(([a-z-]+:[^()\s]+)\)\s*$", raw)
    if tail:
        raw = tail.group(1)
    else:
        tail = re.search(r"\(([A-Z]{1,3}\d+|D-\d{4,}|\d{4}-\d{2}-\d{2}-[a-z0-9-]+)\)\s*$", raw)
        if tail:
            raw = tail.group(1)
    if ":" in raw:
        kind, _sep, target = raw.partition(":")
        if kind in SECTIONED:
            raw = f"{kind}:{target}"
        item, problem = parse_ref(raw, flow)
        if problem or item is None:
            return None
        return item if _declared(flow, item) else None
    if raw in ("questions", "tasks", "sot", "decisions"):
        item, _problem = parse_ref(raw, flow)
        return item
    if slugify(raw) == "open-questions":
        # Said as the old heading: the open questions on the log (2.0.0-alpha.35).
        item, _problem = parse_ref("questions", flow)
        return item
    key = slugify(raw)
    hits = []
    for kind in SECTIONED:
        entry = flow["files"].get(kind)
        if not entry:
            continue
        target = entry["aliases"].get(key, key)
        if target in entry["sections"]:
            hits.append(make_ref(kind, target, entry["sections"][target]))
    if len(hits) > 1:
        shown = " or ".join(item["code"] for item in hits)
        raise FlowError(f"Refused: {raw} is a section in more than one file. Say {shown}.")
    if hits:
        return hits[0]
    for pattern, kind in ((TASK_ID, "tasks"), (DEC_ID, "decisions"), (NOTE_ID, "sot"), (SPEC_ID, "spec-id")):
        if pattern.fullmatch(raw):
            item, _problem = parse_ref(f"{kind}:{raw}", flow)
            if item and _declared(flow, item):
                return item
    return None


def _declared(flow: dict, item: dict) -> bool:
    owner = KINDS[item["kind"]]["file"]
    if owner is None:
        return True
    entry = flow["files"].get(owner)
    if entry is None:
        return False
    if item["kind"] in SECTIONED:
        return item["target"] in entry["sections"]
    return True


def resolve_inputs(flow: dict, words: list[str]) -> list[dict]:
    """Greedy: the longest run of words that names one input, then the next."""
    out: list[dict] = []
    at = 0
    while at < len(words):
        for stop in range(len(words), at, -1):
            item = resolve_one(flow, " ".join(words[at:stop]))
            if item is not None:
                if item["code"] not in {seen["code"] for seen in out}:
                    out.append(item)
                at = stop
                break
        else:
            raise FlowError(f"Refused: {words[at]} is not an input of {flow['id']}. " + input_hint(flow))
    return out


def input_hint(flow: dict) -> str:
    shown = []
    for kind in SECTIONED:
        entry = flow["files"].get(kind)
        if entry:
            shown += [f"{name} ({kind}:{key})" for key, name in entry["sections"].items()]
    return "Inputs: " + ", ".join(shown) + ", questions, tasks or a task id, sot, decisions, or a spec id such as AC1."


def _finding(flow: dict, part_word: str, what_words: list[str]) -> dict:
    part = find_part(flow, part_word)
    if not what_words:
        raise FlowError(
            f"Refused: a finding names the part and what it touched, as in `finding {part['id']} Constraints`."
        )
    items = resolve_inputs(flow, what_words)
    if len(items) != 1:
        raise FlowError("Refused: a finding touches one input. Name one, as in `finding cut-tasks tasks`.")
    what = items[0]
    if not any(overlaps(what, item) for item in part["reads"] + part["writes"]):
        seen: dict[str, dict] = {}
        for item in part["reads"] + part["writes"]:
            seen.setdefault(item["code"], item)
        own = ", ".join(show_ref(item) for item in seen.values())
        raise FlowError(
            f"Refused: {show_part(part)} does not read or write {show_ref(what)}. It reads or writes {own}."
        )
    return {"part": part, "what": what}


# ---------------------------------------------------------------- the planner


def records_for(state: dict, flow: dict, slug: str) -> dict[str, dict]:
    out = {}
    for part in flow["parts"]:
        rec = (state.get("parts") or {}).get(part_key(flow["id"], slug, part["id"]))
        if rec:
            out[part["id"]] = rec
    return out


def _narrow(part: dict, what: dict | None) -> list[dict]:
    """What a rerun part is expected to change: the touched output, or all its outputs."""
    if what is not None:
        hits = [item for item in part["writes"] if overlaps(item, what)]
        if hits:
            return hits
    return list(part["writes"])


def plan_parts(view: SliceView, finding: dict | None = None, changed: list[dict] | None = None,
               records: dict[str, dict] | None = None) -> dict:
    """The rerun plan. ``records`` (part id -> record) replaces the log's records, so the walk runner can plan
    from one user's part events only (2.0.0-alpha.34)."""
    flow = view.flow
    changed = list(changed or [])
    records = records_for(view.state, flow, view.slug) if records is None else records
    expected: list[tuple[dict, dict]] = []
    rerun: list[dict] = []
    skipped: list[dict] = []
    for part in ordered_parts(flow):
        rec = records.get(part["id"])
        reason = None
        outputs = list(part["writes"])
        if finding and finding["part"]["id"] == part["id"]:
            reason = f"the finding names it: it touched {show_ref(view.named(finding['what']))}"
            outputs = _narrow(part, finding["what"])
        elif rec is None or not rec.get("finished_at") and rec.get("state") != "reopened":
            reason = "it has not finished on this spec yet"
        elif rec["state"] == "reopened":
            reopened = rec.get("reopened") or {}
            reason = f"it was reopened: {reopened.get('reason', '')}".rstrip(": ")
            stored = (reopened.get("finding") or {}).get("what")
            if stored:
                item, _problem = parse_ref(stored, flow)
                outputs = _narrow(part, item)
        elif rec["state"] == "started":
            reason = "it started again and has not finished"
        else:
            reason = _changed_reason(view, part, rec, changed, expected)
        if reason:
            rerun.append({"part": part["id"], "name": part["name"], "reason": reason, "step": part["step"]})
            expected += [(item, part) for item in outputs]
        else:
            when = rec.get("finished_at") or ""
            skipped.append({
                "part": part["id"],
                "name": part["name"],
                "reason": f"nothing it reads changed since it finished ({_day(when)})",
            })
    unread = [item for item in changed if not any(view.touches(read, item) for part in flow["parts"] for read in part["reads"])]
    return {"rerun": rerun, "skipped": skipped, "unread": unread}


def _changed_reason(view: SliceView, part: dict, rec: dict, changed: list[dict], expected: list) -> str | None:
    for read in part["reads"]:
        if any(view.touches(read, item) for item in changed):
            return f"it reads {show_ref(view.named(read))}, which changed"
    recorded = rec.get("inputs") or {}
    for read in part["reads"]:
        before = recorded.get(read["code"])
        if before is None:
            return f"it reads {show_ref(view.named(read))}, which it did not read when it finished"
        if view.fingerprint(read) != before:
            return f"it reads {show_ref(view.named(read))}, which changed since it finished"
    for read in part["reads"]:
        for out, writer in expected:
            if view.touches(read, out):
                return f"it reads {show_ref(view.named(read))}, which {show_part(writer)} writes"
    return None


def _day(at: str) -> str:
    return at[:10] if at else "no date"


def plan(repo: Path, flow_name: str, slug: str, finding_words: list[str] | None = None,
         changed_words: list[str] | None = None) -> dict:
    """``flow plan <name> <slug> [finding <part> <what>] [changed <input> ...]``. Read-only."""
    flow = load_clean(flow_name, repo)
    view = SliceView(repo, slug, flow)
    finding = None
    if finding_words is not None:
        if not finding_words:
            raise FlowError("Refused: finding takes a part and what it touched, as in `finding tighten-constraints Constraints`.")
        finding = _finding(flow, finding_words[0], finding_words[1:])
    changed: list[dict] = []
    if changed_words is not None:
        if not changed_words:
            raise FlowError("Refused: changed takes one or more inputs, as in `changed Constraints`.")
        changed = resolve_inputs(flow, changed_words)
    result = plan_parts(view, finding, changed)
    out = {
        "flow": flow["id"],
        "spec": slug,
        "wrote": False,
        "changed": [item["code"] for item in changed],
        "finding": {"part": finding["part"]["id"], "what": finding["what"]["code"]} if finding else None,
        "rerun": result["rerun"],
        "skipped": result["skipped"],
        "read": list(view.read),
    }
    out["run_next"] = plan_ending(flow, slug, result["rerun"])
    out["text"] = plan_text(view, out, changed, finding, result["unread"])
    return out


def plan_text(view: SliceView, out: dict, changed: list[dict], finding: dict | None, unread: list[dict]) -> str:
    flow = view.flow
    lines = [f"Rerun plan for {out['spec']}, flow {show_part({'id': flow['id'], 'name': flow['name']})} (read-only, kit 2.0 engine)", ""]
    if changed:
        lines.append("Changed: " + ", ".join(show_ref(view.named(item)) for item in changed) + ".")
    if unread:
        lines.append("No part of this flow reads " + ", ".join(show_ref(view.named(item)) for item in unread) + ".")
    if finding:
        lines.append(f"Finding: {show_part(finding['part'])} touched {show_ref(view.named(finding['what']))}.")
    if not changed and not finding:
        lines.append("Compared what each part read when it last finished with the slice now.")
    lines.append("")
    if out["rerun"]:
        lines.append("Rerun, in order:")
        for number, row in enumerate(out["rerun"], 1):
            lines.append(f"{number}. {show_part({'id': row['part'], 'name': row['name']})}: {row['reason']}.")
    else:
        lines.append("Rerun: none. No part has to rerun.")
    if out["skipped"]:
        lines += ["", "Skipped as untouched:"]
        for row in out["skipped"]:
            lines.append(f"- {show_part({'id': row['part'], 'name': row['name']})}: {row['reason']}.")
    lines += ["", "Source: " + (", ".join(out["read"]) or "no slice files and no event log"), "Wrote nothing.", ""]
    lines.append(out["run_next"].rstrip("\n"))
    return "\n".join(lines) + "\n"


def plan_ending(flow: dict, slug: str, rerun: list[dict]) -> str:
    if not rerun:
        text = (
            "Run next:\nNothing in this flow has to rerun. See which tasks are ready:\n"
            f"`{wt.command('walk', 'ready-check', slug)}`\n"
        )
    else:
        first = rerun[0]
        shown = show_part({"id": first["part"], "name": first["name"]})
        # 2.0.0-alpha.34: the walk runs the parts itself, one fresh worker each, through `flow next`.
        text = (f"Run next:\nThe first part to rerun is {shown}. Walk the spec, one fresh worker per part:\n"
                f"`{wt.command('walk', None, slug)}`\n")
    check_ending(text)
    return text


# ---------------------------------------------------------------- part states


STATE_WORDS = {"started": "started, not finished", "finished": "finished", "reopened": "reopened"}


def parts_view(repo: Path, slug: str) -> dict:
    """``parts <slug>``: each part's state on one spec, from the event log only. Read-only."""
    slice_root(repo, slug)
    events = read_events(repo)
    state = fold_events(events)
    flows = []
    known: set[str] = set()
    problems: list[str] = []
    for name in flow_names():
        flow, flow_problems = load(name)
        if flow is None or flow_problems:
            problems.append(f"the shipped flow {name} has a problem: {(flow_problems or ['it is empty'])[0]}")
            continue
        rows = []
        for part in ordered_parts(flow):
            known.add(part_key(flow["id"], slug, part["id"]))
            rec = (state.get("parts") or {}).get(part_key(flow["id"], slug, part["id"]))
            row = {"part": part["id"], "name": part["name"], "state": rec["state"] if rec else "not-run", "record": rec}
            finding = ((rec or {}).get("reopened") or {}).get("finding")
            if finding:
                row["finding_text"] = _finding_text(flow, finding)
            rows.append(row)
        flows.append({"flow": flow["id"], "name": flow["name"], "parts": rows})
    for key, rec in sorted((state.get("parts") or {}).items()):
        if rec["spec"] == slug and key not in known:
            problems.append(
                f"the log has events for the part {rec['part']} in the flow {rec['flow']}, which this engine does not ship"
            )
    out = {"spec": slug, "wrote": False, "flows": flows, "problems": problems,
           "read": [EVENTS] if events else []}
    out["run_next"] = _parts_ending(slug)
    out["text"] = parts_text(out)
    return out


def _state_line(row: dict) -> str:
    rec = row.get("record")
    shown = show_part({"id": row["part"], "name": row["name"]})
    if not rec:
        return f"- {shown}: not run yet."
    if rec["state"] == "finished":
        return f"- {shown}: finished {rec['finished_at']}."
    if rec["state"] == "started":
        return f"- {shown}: started {rec['at']}, not finished."
    reopened = rec.get("reopened") or {}
    line = f"- {shown}: reopened {reopened.get('at', rec['at'])}: {reopened.get('reason', '')}".rstrip(" .") + "."
    if row.get("finding_text"):
        line += f" Finding: {row['finding_text']}."
    return line


def _finding_text(flow: dict, finding: dict) -> str:
    by_id = {part["id"]: part for part in flow["parts"]}
    part = by_id.get(finding["part"])
    part_shown = show_part(part) if part else f"Unnamed part ({finding['part']})"
    item, _problem = parse_ref(finding["what"], flow)
    what_shown = show_ref(item) if item else f"Unnamed input ({finding['what']})"
    return f"{part_shown} touched {what_shown}"


def parts_text(out: dict) -> str:
    lines = [f"Parts of {out['spec']} (read-only, kit 2.0 engine)"]
    for flow in out["flows"]:
        lines += ["", f"Flow {show_part({'id': flow['flow'], 'name': flow['name']})}"]
        lines += [_state_line(row) for row in flow["parts"]]
    for problem in out["problems"]:
        lines += ["", f"Problem: {problem}."]
    lines += ["", "Source: " + (", ".join(out["read"]) or "no event log yet"), "Wrote nothing.", ""]
    lines.append(out["run_next"].rstrip("\n"))
    return "\n".join(lines) + "\n"


def _parts_ending(slug: str) -> str:
    text = f"Run next:\nSee which parts have to rerun and why:\n`{wt.command('walk', 'look-ahead', slug)}`\n"
    check_ending(text)
    return text


# ---------------------------------------------------------------- the two event-writing words


def _next_run(repo: Path, events: list[dict]) -> str:
    nums = []
    for event in events:
        match = re.fullmatch(r"s-(\d+)", str(event.get("run") or ""))
        if match:
            nums.append(int(match.group(1)))
    folder = repo / PROJECT_DIR / "sessions"
    if folder.is_dir():
        for path in folder.glob("s-*.json"):
            match = re.fullmatch(r"s-(\d+)", path.stem)
            if match:
                nums.append(int(match.group(1)))
    return f"s-{max(nums, default=0) + 1:04d}"


def _event(repo: Path, events: list[dict], kind: str, data: dict) -> dict:
    """One engine event. The fold orders by (time, id), and ``at`` has whole seconds,
    so the id's time part is kept above every id that shares this ``at``: a finish
    and a reopen in the same second still fold in the order they were written."""
    at = now_iso()
    millis = max(int(time.time() * 1000), int(datetime.fromisoformat(at).timestamp() * 1000))
    for event in events:
        if event.get("at") == at:
            try:
                millis = max(millis, decode(event["id"])[0] + 1)
            except (KeyError, ValueError):
                continue
    return validate_event({
        "v": 1, "id": ulid(millis), "at": at, "by": "engine",
        "run": _next_run(repo, events), "type": kind, "data": data,
    })


def part_start(repo: Path, flow_name: str, slug: str, part_word: str) -> dict:
    """``part-start <flow> <slug> <part>`` (2.0.0-alpha.34): append one ``part.started``, the first writer of it.
    The walk runner writes it when one fresh worker takes the part."""
    require_init(repo)
    flow = load_clean(flow_name, repo)
    part = find_part(flow, part_word)
    view = SliceView(repo, slug, flow)
    event = _event(repo, view.events, "part.started", {"flow": flow["id"], "spec": slug, "part": part["id"]})
    append_events(repo, [event])
    shown = show_part(part)
    text = (f"Run next:\nWhen the worker is done, record the part with its handover:\n"
            f"`part-finish {flow['id']} {slug} {part['id']} handover-file <path>`\n\n"
            f"Also recorded: {shown} started on {slug}.\n")
    check_ending(text)
    lines = [f"Part started: {shown} on {slug} (kit 2.0 engine)", "", f"Wrote one event to {EVENTS}.", "",
             text.rstrip("\n")]
    return {"wrote": True, "event": event, "run_next": text, "text": "\n".join(lines) + "\n"}


def read_handover(raw: str) -> str:
    """The handover block from a file (``handover-file <path>``), secret-redacted and size-checked."""
    from crav1_2.redact import redact_text  # noqa: PLC0415
    from crav1_2.schema import PART_HANDOVER_MAX  # noqa: PLC0415

    path = Path(raw).expanduser()
    if not path.is_file():
        raise FlowError(f"Refused: there is no handover file at {raw}.")
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FlowError("Refused: the handover file is not UTF-8.") from exc
    text, _kinds = redact_text(text.replace("\r\n", "\n").strip("\n"))
    if not text.strip():
        raise FlowError("Refused: the handover file is empty.")
    if len(text) > PART_HANDOVER_MAX:
        raise FlowError(f"Refused: the handover is {len(text)} characters; at most {PART_HANDOVER_MAX}. "
                        "Keep what the next part needs.")
    return text


def part_finish(repo: Path, flow_name: str, slug: str, part_word: str, handover: str | None = None) -> dict:
    """Append one ``part.finished`` with the content fingerprints of what the part reads and writes now, and the
    part's handover for the next part when it has one (2.0.0-alpha.34)."""
    require_init(repo)
    flow = load_clean(flow_name, repo)
    part = find_part(flow, part_word)
    view = SliceView(repo, slug, flow)
    data = {
        "flow": flow["id"],
        "spec": slug,
        "part": part["id"],
        "inputs": {item["code"]: view.fingerprint(item) for item in part["reads"]},
        "outputs": {item["code"]: view.fingerprint(item) for item in part["writes"]},
    }
    if handover is not None:
        data["handover"] = handover
    event = _event(repo, view.events, "part.finished", data)
    append_events(repo, [event])
    shown = show_part(part)
    text = f"Run next:\nSee what still has to rerun:\n`{wt.command('walk', 'look-ahead', slug)}`\n\nAlso recorded: {shown} finished on {slug}.\n"
    check_ending(text)
    lines = [
        f"Part finished: {shown} on {slug} (kit 2.0 engine)",
        "",
        "Fingerprints of what it reads: " + ", ".join(show_ref(view.named(item)) for item in part["reads"]) + "." if part["reads"] else "It reads nothing.",
        "Fingerprints of what it writes: " + ", ".join(show_ref(view.named(item)) for item in part["writes"]) + ".",
        f"Wrote one event to {EVENTS}.",
        "",
        text.rstrip("\n"),
    ]
    return {"wrote": True, "event": event, "run_next": text, "text": "\n".join(lines) + "\n"}


def part_reopen(repo: Path, flow_name: str, slug: str, words: list[str]) -> dict:
    """``part-reopen <flow> <slug> <part> [<what> ...] [because <reason> ...]``. Appends one ``part.reopened``."""
    require_init(repo)
    flow = load_clean(flow_name, repo)
    words = list(words)
    reason_words: list[str] = []
    if "because" in words:
        at = words.index("because")
        reason_words = words[at + 1:]
        words = words[:at]
        if not reason_words:
            raise FlowError("Refused: because takes the reason, as in `because partner B changed the window`.")
    if words and words[0] == "finding":
        words = words[1:]
    if not words:
        raise FlowError("Refused: part-reopen names the part, as in `part-reopen tighten-and-plan <slug> tighten-constraints Constraints`.")
    part = find_part(flow, words[0])
    view = SliceView(repo, slug, flow)
    finding = _finding(flow, part["id"], words[1:]) if words[1:] else None
    if finding is None and not reason_words:
        raise FlowError(
            "Refused: say what the finding touched or why, as in "
            f"`part-reopen {flow['id']} {slug} {part['id']} Constraints` or `... because <reason>`."
        )
    if reason_words:
        reason = " ".join(reason_words).strip()
    else:
        reason = f"a finding touched {show_ref(view.named(finding['what']))}"
    data: dict = {"flow": flow["id"], "spec": slug, "part": part["id"], "reason": reason}
    if finding:
        data["finding"] = {"part": part["id"], "what": finding["what"]["code"]}
    event = _event(repo, view.events, "part.reopened", data)
    append_events(repo, [event])
    shown = show_part(part)
    text = (f"Run next:\nSee what the reopened part takes with it:\n`{wt.command('walk', 'look-ahead', slug)}`\n\n"
            f"Also recorded: {shown} reopened on {slug}.\n")
    check_ending(text)
    lines = [
        f"Part reopened: {shown} on {slug} (kit 2.0 engine)",
        "",
        f"Reason: {reason.rstrip('.')}.",
        f"Wrote one event to {EVENTS}.",
        "",
        text.rstrip("\n"),
    ]
    return {"wrote": True, "event": event, "run_next": text, "text": "\n".join(lines) + "\n"}
