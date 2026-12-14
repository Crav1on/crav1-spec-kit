"""Generated views: the header, the upto line, and what each view file is (2.0.0-alpha.12).

A generated file is rebuilt by a script from the events log and is
deterministic: the same log gives the same bytes. Its first line is the
header below. The second line names the last event the file was built from
(``upto``), so the engine can tell a hand edit (the file differs from the view
of the log at ``upto``) from a log that moved on since.

"Authored" files (spec.md, plan.md) are prose the kit or the user writes, and
they are the record themselves. They never carry this header.
"""

from __future__ import annotations

import re

from crav1_2.names import PROJECT_DIR

HEADER = f"<!-- generated from {PROJECT_DIR}/events.jsonl, edits are picked up. Rebuild: python -m crav1_2 view -->"
_UPTO = re.compile(r"^<!-- upto (?P<upto>[0-9A-HJKMNP-TV-Z]{26}|none) -->$")

# Per-spec views, in place in docs/specs/<slug>/ (placement 1 and 2).
SPEC_VIEWS = ("tasks.md", "verify.md", "status.md")
# Repo-wide views under sot/ (placement 3). Fast-churn ones are gitignored (placement 4).
SOT_VIEWS = ("sot/build-map.md", "sot/claims.md", "sot/todos.md", "sot/ready.md", "sot/designs.md")
FAST_CHURN = ("sot/claims.md", "sot/ready.md", "sot/build-map.md")
SOT_IGNORE = "sot/.gitignore"
SOT_IGNORE_TEXT = (f"# Generated from {PROJECT_DIR}/events.jsonl on every engine command; never committed.\n"
                   "claims.md\nready.md\nbuild-map.md\n").encode("utf-8")


def wrap(body: str, upto: str | None) -> str:
    """The file text: header, upto line, then the body ending in one LF."""
    body = body.rstrip("\n") + "\n"
    return f"{HEADER}\n<!-- upto {upto or 'none'} -->\n{body}"


def is_generated(text: str | None) -> bool:
    return bool(text) and text.split("\n", 1)[0].rstrip("\r") == HEADER


def split(text: str) -> tuple[str | None, str]:
    """(upto, body) of a generated file. upto is None when the line is missing or says none."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0] != HEADER:
        return None, text
    if len(lines) > 1:
        match = _UPTO.fullmatch(lines[1])
        if match:
            upto = match.group("upto")
            return (None if upto == "none" else upto), "\n".join(lines[2:])
    return None, "\n".join(lines[1:])


def has_conflict(text: str) -> bool:
    """A git merge left conflict markers in the file."""
    return any(line.startswith(("<<<<<<< ", ">>>>>>> ")) or line == "=======" for line in text.splitlines())
