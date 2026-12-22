"""``spec split-steps <slug> [yes]`` (2.0.0-alpha.32, A2 D8): the spec's ``## Steps`` section.

A step is one line, ``- S1: <the outcome in one line>``, with a stable id. A plan groups its tasks by these ids
(``make-plan``, 2.0.0-alpha.36); ``steps`` is the one parser. The skill proposes the steps and the engine reads one
JSON object on stdin::

    {"steps": [{"id": "S1", "outcome": "..."},           # keep S1, with this outcome
               {"outcome": "...", "from": ["S2"]},       # split S2: each new step names it
               {"outcome": "...", "from": ["S3", "S4"]}, # merge S3 and S4 into one new step
               {"outcome": "..."}]}                      # a new step

A step the list leaves out is removed. A kept id keeps its number; a new step takes the next number after the
highest one the section has held (kept in an owned comment), so an id never moves to another step. The shape
follows ``build split`` (``build_units.split_word``): one preview, one card, one yes.

The write goes through the guarded spec write, which lets only the kit's owned lines change: each step line, the
highest-id comment, and a heading the engine adds to a spec that has no Steps section yet, carry the item comment.
Every other line of the spec stays byte for byte.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.spec_edit import item_comment

USAGE = "spec split-steps <slug> [yes]"
HEADING = "## Steps"
MAX_STEPS = 20
_CAP = 200
STEP_LINE = re.compile(r"^- (S[1-9]\d*): (.+?)(?: \(from (S[1-9]\d*(?:, S[1-9]\d*)*)\))?(?:\s*<!--.*-->)?\s*$")
_HIGH = re.compile(r"<!-- crav1-2:item steps highest S(\d+) -->")
_OWNED = "crav1-2:item"


def _is_heading(line: str) -> bool:
    return re.sub(r"\s*<!--.*?-->\s*$", "", line).strip() == HEADING


def _section(lines: list[str]) -> tuple[int, int] | None:
    """The body of the Steps section: the line after its heading up to the next heading or the status block."""
    from crav1_2.spec_views import STATUS_LINK  # noqa: PLC0415

    for start, line in enumerate(lines):
        if _is_heading(line):
            end = start + 1
            while end < len(lines) and not lines[end].startswith("#") and lines[end] != STATUS_LINK:
                end += 1
            if end < len(lines) and lines[end] == STATUS_LINK and lines[end - 1].startswith("<!--") \
                    and _OWNED not in lines[end - 1]:
                end -= 1  # the status block's own comment
            return start + 1, end
    return None


def steps(spec_text: str | None) -> list[dict]:
    """The spec's steps in order: ``{"id", "outcome", "from"}``. The one reader a plan groups tasks by."""
    lines = (spec_text or "").replace("\r\n", "\n").split("\n")
    span = _section(lines)
    if span is None:
        return []
    out = []
    for line in lines[span[0]:span[1]]:
        match = STEP_LINE.match(line.strip())
        if match:
            out.append({"id": match.group(1), "outcome": match.group(2),
                        "from": match.group(3).split(", ") if match.group(3) else []})
    return out


def highest(spec_text: str | None) -> int:
    """The highest step number the section has held: its owned comment, or the ids it lists now."""
    found = [int(value) for value in _HIGH.findall(spec_text or "")]
    found += [int(step["id"][1:]) for step in steps(spec_text)]
    return max(found, default=0)


def _outcome(value: object, number: int) -> str:
    from crav1_2.lines import line_has_mark  # noqa: PLC0415

    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or "\x00" in value:
        raise EngineError(f"Refused: step {number} needs its outcome in one line.")
    text = " ".join(value.split())
    if len(text) > _CAP:
        raise EngineError(f"Refused: the outcome of step {number} is longer than {_CAP} characters.")
    if line_has_mark(text) or text.startswith("#") or "(from S" in text or "<!--" in text:
        raise EngineError(f"Refused: the outcome of step {number} would write a mark, a comment or a heading.")
    return text


def plan_steps(spec_text: str, payload: dict | None) -> tuple[list[dict], dict]:
    """The new steps with their ids, and what changed: kept, split, merged, new and removed ids."""
    if not isinstance(payload, dict) or set(payload) != {"steps"} or not isinstance(payload["steps"], list):
        raise EngineError('Refused: split-steps reads one JSON object: {"steps": [{"id"?, "outcome", "from"?}]}.')
    rows = payload["steps"]
    if not rows:
        raise EngineError("Refused: a spec with steps has at least one step.")
    if len(rows) > MAX_STEPS:
        raise EngineError(f"Refused: at most {MAX_STEPS} steps; merge the small ones.")
    old = {step["id"]: step for step in steps(spec_text)}
    number = highest(spec_text)
    out: list[dict] = []
    kept: list[str] = []
    used_from: dict[str, int] = {}
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or set(row) - {"id", "outcome", "from"}:
            raise EngineError(f"Refused: step {index} is an object with outcome, and id or from.")
        outcome = _outcome(row.get("outcome"), index)
        if "id" in row:
            if "from" in row:
                raise EngineError(f"Refused: step {index} keeps an id or comes from others, not both.")
            if row["id"] not in old:
                raise EngineError(f"Refused: the spec has no step {row['id']}; leave id out for a new step.")
            if row["id"] in kept:
                raise EngineError(f"Refused: step {row['id']} is kept twice.")
            kept.append(row["id"])
            out.append({"id": row["id"], "outcome": outcome, "from": old[row["id"]]["from"]})
            continue
        sources = row.get("from", [])
        if not isinstance(sources, list) or any(item not in old for item in sources) or \
                len(set(sources)) != len(sources):
            raise EngineError(f"Refused: from on step {index} lists step ids the spec has, each once.")
        for item in sources:
            used_from[item] = used_from.get(item, 0) + 1
        number += 1
        out.append({"id": f"S{number}", "outcome": outcome, "from": list(sources)})
    clash = sorted(set(kept) & set(used_from))
    if clash:
        raise EngineError(f"Refused: {clash[0]} is kept and split or merged at once; it is one or the other.")
    if len({step["outcome"].casefold() for step in out}) != len(out):
        raise EngineError("Refused: two steps have the same outcome; merge them.")
    change = {"kept": kept,
              "split": sorted(item for item, count in used_from.items() if count > 1),
              "merged": sorted({item for step in out if len(step["from"]) > 1 for item in step["from"]}),
              "removed": sorted(set(old) - set(kept) - set(used_from)),
              "new": [step["id"] for step in out if step["id"] not in old],
              "highest": number}
    return out, change


def _owned_lines(new: list[dict], high: int) -> list[str]:
    lines = [f"<!-- {_OWNED} steps highest S{high} -->"]
    for step in new:
        tail = f" (from {', '.join(step['from'])})" if step["from"] else ""
        lines.append(f"- {step['id']}: {step['outcome']}{tail} {item_comment('step ' + step['id'])}")
    return lines


def with_steps(spec_text: str, new: list[dict], high: int) -> str:
    """The spec with its owned step lines replaced. A spec with no Steps section gets one before Constraints
    (else before the status block), its heading owned too. No line the kit does not own changes."""
    from crav1_2.spec_views import STATUS_LINK  # noqa: PLC0415

    crlf = "\r\n" in spec_text
    norm = spec_text.replace("\r\n", "\n")
    ended = norm.endswith("\n")
    lines = norm.split("\n")
    if ended:
        lines = lines[:-1]
    block = _owned_lines(new, high)
    span = _section(lines)
    if span is not None:
        start, end = span
        body = lines[start:end]
        first = next((index for index, line in enumerate(body) if _OWNED in line), None)
        kept = [line for line in body if _OWNED not in line]
        if first is None:
            # After the last authored line of the section, before its trailing blank lines.
            first = len(kept)
            while first and not kept[first - 1].strip():
                first -= 1
            if first == 0:
                first = min(1, len(kept))
        lines = lines[:start] + kept[:first] + block + kept[first:] + lines[end:]
    else:
        at = next((index for index, line in enumerate(lines) if line.strip() == "## Constraints"), None)
        if at is None:
            at = lines.index(STATUS_LINK) if STATUS_LINK in lines else len(lines)
            if at and lines[at - 1].startswith("<!--"):
                at -= 1
        lines = lines[:at] + [f"{HEADING} {item_comment('steps')}", *block] + lines[at:]
    text = "\n".join(lines) + ("\n" if ended else "")
    return text.replace("\n", "\r\n") if crlf else text


def _card(slug: str, new: list[dict], change: dict) -> str:
    rows = "".join(f"- {step['id']}: {step['outcome']}"
                   + (f" (from {', '.join(step['from'])})" if step["from"] else "") + "\n" for step in new)
    said = [f"{name} {', '.join(change[name])}" for name in ("kept", "split", "merged", "removed", "new")
            if change[name]]
    return (f"Card: Write these {len(new)} steps into the Steps section of {slug}? Every other line of the spec "
            f"stays as it is.\n{rows}" + (f"Changes: {'; '.join(said)}.\n" if said else ""))


def split_steps_word(project: Path, args: list[str], payload: dict | None) -> dict:
    """``spec split-steps <slug> [yes]``. Without yes it shows the card and writes nothing."""
    from crav1_2 import words as wt  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.paths import guarded_write, spec_rel  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415
    from crav1_2.spec_lifecycle import inactive_problem  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    words = list(args)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words.pop()
    if len(words) != 1:
        raise EngineError(f"Refused: split-steps takes one slug, then yes. Words: `{USAGE}`.")
    slug = words[0]
    require_init(project)
    state = fold_events(read_events(project))
    reason = not_2_0_reason(project, slug, state)
    if reason:
        raise EngineError(f"Refused: {reason}. split-steps writes only into a 2.0 spec.")
    problem = inactive_problem(state, slug, "split-steps")
    if problem:
        raise EngineError(problem)
    old = (project / spec_rel(slug)).read_text(encoding="utf-8")
    new, change = plan_steps(old, payload)
    text = with_steps(old, new, change["highest"])
    card = _card(slug, new, change)
    if not yes:
        return {"wrote": False, "slug": slug, "steps": new, "change": change, "spec_text": text, "card_text": card,
                "text": f"Would write {len(new)} steps into {spec_rel(slug)}. Wrote nothing.\n",
                "ending": wt.run_next("Say yes to write exactly these steps; the skill adds yes to the same words:",
                                     "spec", "split-steps", slug)}
    guarded_write(project, spec_rel(slug), text.encode("utf-8"))
    return {"wrote": True, "slug": slug, "steps": new, "change": change, "spec": spec_rel(slug),
            "text": f"Wrote {len(new)} steps into {spec_rel(slug)}; every other line is unchanged.\n",
            "ending": wt.run_next("The steps are written. See which tasks are ready:", "walk", "ready-check", slug)}
