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

from crav1_2.names import PROJECT_DIR, SOT_DIR, SYSTEM_DIR, VIEWS_DIR

HEADER = f"<!-- generated from {PROJECT_DIR}/events.jsonl, edits are picked up. Rebuild: python -m crav1_2 view -->"
_UPTO = re.compile(r"^<!-- upto (?P<upto>[0-9A-HJKMNP-TV-Z]{26}|none) -->$")

# Per-spec views, in place in each spec folder (placement 1 and 2). work-item.md (2.0.0-alpha.45, C107) is the spec's
# work items on the board, from workitem.linked; it is written only for a spec with a linked feature.
SPEC_VIEWS = ("tasks.md", "verify.md", "status.md", "work-item.md")
# A per-spec view an older kit let people write by hand (2.0.0-alpha.45): a hand-written one is replaced by the view
# on the next view run once the spec has a link, so the commit mention reads the board's id from the log.
REPLACES_HAND_WRITTEN = ("work-item.md",)
# Repo-wide work-state dashboards in the views folder (placement 3; 2.0.0-alpha.25 moves them out of the SoT).
# Fast-churn ones are gitignored (placement 4).
# The client repos page (2.0.0-alpha.26) is generated too, from the project folder's repos.json, into the system notes.
REPOS_VIEW = f"{SYSTEM_DIR}/repos.md"
# The environments rollup (2.0.0-alpha.30): the env.marked and promotion.lined events, in the SoT folder.
ENV_VIEW = f"{SOT_DIR}/environments.md"
# The security page (2.0.0-alpha.33): the kept security findings, from review.ran and finding.recorded, in the
# system notes.
SECURITY_VIEW = f"{SYSTEM_DIR}/security.md"
# The feature list (2.0.0-alpha.31, FD2) is committed: one row per 2.0 spec.
SOT_VIEWS = (*(f"{VIEWS_DIR}/{name}" for name in ("build-map.md", "claims.md", "ready.md", "designs.md",
                                                   "features.md")),
             REPOS_VIEW, ENV_VIEW, SECURITY_VIEW)
FAST_CHURN = tuple(f"{VIEWS_DIR}/{name}" for name in ("claims.md", "ready.md", "build-map.md"))
SOT_IGNORE = f"{VIEWS_DIR}/.gitignore"
SOT_IGNORE_TEXT = (f"# Generated from {PROJECT_DIR}/events.jsonl on every engine command; never committed.\n"
                   "claims.md\nready.md\nbuild-map.md\n").encode("utf-8")


def replaces_hand_written(rel: str) -> bool:
    """A spec view whose hand-written file the view replaces (2.0.0-alpha.45: work-item.md)."""
    return rel.rsplit("/", 1)[-1] in REPLACES_HAND_WRITTEN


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
