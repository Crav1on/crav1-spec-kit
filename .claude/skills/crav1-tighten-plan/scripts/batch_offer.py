#!/usr/bin/env python3
"""Print a findings table and the batch card that belongs with it (1.145.0).

The card line is built only by reading the table this command just printed.
No rows, and there is no card.

Usage:
  <interpreter> -X utf8 <skill crav1-tighten-plan>/scripts/batch_offer.py --title "Tighten-plan batch" --items <file>

<file> is JSON: a list of objects with id, issue, options, and recommendation.
A sort row may add `where` (Constraint, Note or Plan); then the table has a
Where column (1.226.0). The printed card opens with TEXT_CARD_LINE (1.226.0).
On Windows the interpreter is python. Elsewhere it is python3. Then py -3.
Set PYTHONUTF8=1 and pass -X utf8.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

sys.dont_write_bytecode = True


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        return


_utf8_stdout()

COLUMNS = ("id", "issue", "options", "recommendation")

# Plain labels (1.196.0): no option letters and no internal resolution ids on a card.
LABELS = {
    "tick-from-verify": "tick it from the passing verify row",
    "park-risk": "note it as a risk",
    "add-regression": "add a regression test",
    "add-verify": "add a verify check",
    "add-cases": "add the missing cases",
    "add-integration": "add an integration check",
    "add-missing-path": "add the missing path",
    "cover-security": "cover the security case",
    "drop-scope": "drop it from scope",
    "fix-trace": "add the Trace row",
    "fix-loop": "break the dependency loop",
    "retarget-files": "point the task at the right files",
    "name-linter": "name the linter",
    "send-to-spec": "fix it in the spec",
    "split-task": "split the task",
    "make-testable": "make it a yes/no check",
    "cut-from-v0": "cut it from v0",
    "to-constraint": "make it a constraint",
    "to-adr": "record it as a decision",
    "to-open-question": "leave it as an open question",
    "mark-dropped": "mark the branch dropped",
    "sync-here": "update the diagram or decision to match",
    "keep": "keep as written",
    "suggest": "get a suggestion",
    "ask": "ask the owner",
}
_LETTER = re.compile(r"^[A-H]\s+(?=\S)")
_SEP = re.compile(r"([;,]\s*)")


def _plain_part(part: str) -> str:
    """One option: drop a leading A/B letter; map an id only when it is the whole option
    or the part before its first ':' (1.197.0). Words inside option text never change."""
    lead = part[: len(part) - len(part.lstrip())]
    body = _LETTER.sub("", part.strip())
    head, colon, rest = body.partition(":")
    if body in LABELS:
        body = LABELS[body]
    elif colon and head.strip() in LABELS:
        body = LABELS[head.strip()] + colon + rest
    return lead + body


def plain(text: str) -> str:
    """One option or a list of options in plain words: drop A/B letters, map whole internal ids."""
    text = " ".join(str(text).split())
    pieces = _SEP.split(text)
    return "".join(p if i % 2 else _plain_part(p) for i, p in enumerate(pieces))


HEADER = "| Id | Issue | Options | Recommendation |"
RULE = "| --- | --- | --- | --- |"
# 1.226.0: a sort (the dump branch of /crav1-add-to-spec) says where each kept
# fact lands. When any row has `where`, the table gets a Where column.
WHERE_VALUES = ("Constraint", "Note", "Plan")
WHERE_HEADER = "| Id | Issue | Where | Options | Recommendation |"
WHERE_RULE = "| --- | --- | --- | --- | --- |"
# 1.226.0: a printed text card opens with this line, so it never looks like a
# card that failed. With the questions tool the card is asked in the tool.
TEXT_CARD_LINE = "Questions tool not available: reply yes, or type changes."


class BatchOfferError(Exception):
    """The card cannot be built. Nothing is printed for the card."""


def _cell(value: object, field: str) -> str:
    text = " ".join(str(value).split())
    if not text:
        raise BatchOfferError(f"missing {field}")
    return text.replace("|", "/")


def render_table(items: list) -> str:
    """Markdown findings table. Raises when there is no complete row."""
    if not isinstance(items, list) or not items:
        raise BatchOfferError("card text needs the findings table rows")
    seen: set[str] = set()
    with_where = any(isinstance(item, dict) and item.get("where") for item in items)
    lines = [WHERE_HEADER, WHERE_RULE] if with_where else [HEADER, RULE]
    for item in items:
        if not isinstance(item, dict):
            raise BatchOfferError("each row is an object with id, issue, options, and recommendation")
        cells = []
        for key in COLUMNS:
            if key not in item:
                raise BatchOfferError(f"missing {key}")
            value = plain(item[key]) if key in ("options", "recommendation") else item[key]
            cells.append(_cell(value, key))
        if with_where:
            cells.insert(2, _where(item.get("where")))
        if cells[0] in seen:
            raise BatchOfferError(f"duplicate id {cells[0]}")
        seen.add(cells[0])
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _where(value: object) -> str:
    text = " ".join(str(value or "").split())
    for name in WHERE_VALUES:
        if text.lower() == name.lower():
            return name
    raise BatchOfferError(f"where is one of {', '.join(WHERE_VALUES)}: {text or 'missing'}")


def _rows_from_table(table: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for raw in (table or "").splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = [part.strip() for part in line.strip("|").split("|")]
        if cells in (["Id", "Issue", "Options", "Recommendation"], ["Id", "Issue", "Where", "Options", "Recommendation"]):
            continue
        if cells and cells[0] and set(cells[0]) <= set("-: "):
            continue
        if len(cells) == 5:
            cells = cells[:2] + cells[3:]
        if len(cells) != 4 or not all(cells):
            raise BatchOfferError("a findings table row needs id, issue, options, and recommendation")
        rows.append(dict(zip(COLUMNS, cells)))
    return rows


def shown_item(code: str, issue: str) -> str:
    """Plain name first, the code in parentheses (1.207.0). The table's Id column stays the code."""
    name = " ".join(str(issue or "").split())
    code = str(code or "").strip()
    if code and name.lower().startswith(code.lower() + " "):
        name = name[len(code):].strip()
    if name and name[0].islower():
        name = name[0].upper() + name[1:]
    if code and f"({code})" in name:
        return name
    return f"{name} ({code})" if code else (name or "This item")


def card_text(title: str, table: str) -> str:
    """Card question built from table rows. Empty or header-only tables raise.

    There is no other way to build the card. Callers pass the table markdown.
    """
    name = " ".join(str(title).split())
    if not name:
        raise BatchOfferError("title is required")
    rows = _rows_from_table(table)
    if not rows:
        raise BatchOfferError("card text needs the findings table rows")
    parts = [f"{shown_item(row['id'], row['issue'])}: {row['recommendation']}" for row in rows]
    n = len(rows)
    # 1.223.0: the question names the finding, never only an option: the
    # name and code for one finding, the codes for several.
    if n == 1:
        what = f"the recommendation for {shown_item(rows[0]['id'], rows[0]['issue'])}"
    else:
        what = f"{_all(n)} recommendations ({_codes([row['id'] for row in rows])})"
    return f"{name}: apply {what}?\nOn yes: " + "; ".join(parts) + "."


def _all(n: int) -> str:
    """`both` for two, `all 3` for more."""
    return "both" if n == 2 else f"all {n}"


def _codes(codes: list[str]) -> str:
    """`P1, P3 and P5`."""
    if len(codes) <= 1:
        return "".join(codes)
    return ", ".join(codes[:-1]) + " and " + codes[-1]


def option_lines(n: int) -> str:
    """The card's two options, labels capitalised, recommended first (1.223.0).

    The reply words stay `yes` and `not now`; only the labels start with a capital.
    """
    what = "it" if n == 1 else _all(n)
    return (
        "Options:\n"
        f"- Yes, apply {what} (Recommended): applies every recommendation on the On yes line.\n"
        "- Not now: nothing is written; the findings stay open.\n"
    )


def bullets(items: list) -> str:
    """One background bullet per item, right above the card: what, why, what yes does (1.196.0)."""
    lines = []
    for item in items:
        why = " ".join(str(item.get("why", "")).split())
        yes = plain(item.get("recommendation", ""))
        line = f"- {shown_item(item['id'], item['issue'])}."
        if why:
            line += f" Why: {why.rstrip('.')}."
        line += f" Yes: {yes}."
        lines.append(line)
    return "\n".join(lines)


def offer(title: str, items: list) -> str:
    """Table, the bullets, then the short card and its result-on-yes line. No card without rows."""
    table = render_table(items)
    card = card_text(title, table)
    return (table + "\n\n" + bullets(items) + "\n\n" + TEXT_CARD_LINE + "\nCard: " + card + "\n"
            + option_lines(len(items)))


def _load_items(path: str) -> list:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise BatchOfferError(f"cannot read items file: {exc.strerror or exc}") from exc
    except json.JSONDecodeError as exc:
        raise BatchOfferError(f"items file is not JSON: {exc.msg}") from exc
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return data["items"]
    if isinstance(data, list):
        return data
    raise BatchOfferError("items file must be a JSON list of rows")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print a findings table and its batch card.")
    parser.add_argument("--title", required=True, help="Card title, for example Tighten-plan batch")
    parser.add_argument("--items", required=True, help="JSON file of findings rows")
    args = parser.parse_args(argv)
    try:
        text = offer(args.title, _load_items(args.items))
    except BatchOfferError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
