"""Synthetic slices for the flow and rerun-plan tests.

Generic names only: sample-org, person A, person B. Each slice is
{"slug": ..., "files": {name under the slice's spec folder: text}}.
"""

from __future__ import annotations

from pathlib import Path

from support import SPECS, temp_dir

SPEC = """# Sample-org order feed

## Problem
Person B needs the order feed every day.

## Goals
- Send the order feed to person B once a day.

## Non-goals
- No live feed in this slice.

## Users and journeys
- Person A watches the feed run.

## Acceptance checks
### AC1: Person B gets the daily feed
Given the day's orders
When the feed runs at the end of the day
Then person B gets one file with every order

- The feed MUST use the existing secure channel.

## Constraints
- C1: The feed runs over the existing secure channel.
- C2: The file is under 20 MB.

## Open questions
- Who gets the alert when the certificate is about to expire?
  - Blocks: T2

## Approval needed
- Person A approves the file layout.
"""

PLAN = """# Plan

Reviewed: 2026-11-20, P# open: 0

## Approach
1. Build the export (T1).
2. Send it over the channel (T2).

## Files likely touched
- src/feed/export.py

## Risks
- The channel certificate expires.
"""

TASKS = """# Tasks

- [ ] T1: Build the order export (spec: AC1)
- [ ] T2: Send the export to person B (after: T1)
"""

# 1.x writes "Acceptance criteria"; the flow maps it to Acceptance checks.
SPEC_1X = SPEC.replace("## Acceptance checks", "## Acceptance criteria")

FRESH = {"slug": "sample-org-fresh", "files": {"spec.md": SPEC, "plan.md": PLAN, "tasks.md": TASKS}}
CHANGED = {"slug": "sample-org-changed", "files": {"spec.md": SPEC_1X, "plan.md": PLAN, "tasks.md": TASKS}}
FINDING = {"slug": "person-b-feed", "files": {"spec.md": SPEC, "plan.md": PLAN, "tasks.md": TASKS}}
ALL = [FRESH, CHANGED, FINDING]

# 2.0.0-alpha.34 adds the spec parts tighten, code-check and patch-catalog (C039 to C041).
ORDER = ["tighten", "tighten-scope", "tighten-checks", "tighten-constraints", "code-check", "patch-catalog",
         "settle-questions", "plan-approach", "cut-tasks", "review-plan"]  # review-plan: 2.0.0-alpha.36


def make_project(*slices: dict, init: bool = True) -> Path:
    from crav1_2.repo import init_repo

    project = temp_dir()
    for item in slices:
        root = project / SPECS / item["slug"]
        root.mkdir(parents=True, exist_ok=True)
        for name, text in item["files"].items():
            (root / name).write_bytes(text.encode("utf-8"))
    if init:
        init_repo(project)
    return project


def finish_all(project: Path, slug: str) -> None:
    from crav1_2.parts import part_finish

    for part in ORDER:
        part_finish(project, "tighten-and-plan", slug, part)


def edit(project: Path, slug: str, name: str, old: str, new: str) -> None:
    path = project / SPECS / slug / name
    text = path.read_bytes().decode("utf-8")
    if old not in text:
        raise AssertionError(f"{old!r} is not in {name}")
    path.write_bytes(text.replace(old, new, 1).encode("utf-8"))
