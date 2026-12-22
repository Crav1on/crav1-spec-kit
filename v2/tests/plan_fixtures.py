"""Shared fixtures for the plan tests (2.0.0-alpha.36): a git repo with one 2.0 spec from one sentence, its steps,
and a plan payload. Synthetic names only."""

from __future__ import annotations

import subprocess
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from support import SPECS, TEST_EMAIL

from crav1_2.repo import init_repo
from crav1_2.spec_new import new_spec
from crav1_2.spec_steps import split_steps_word

SLUG = "feed-intake"
SENTENCE = "Person A gets the partner feed imported every night."


USER = "tester"  # the capture refuses a placeholder such as person A as the git user


def git_repo(root: Path, user: str = USER) -> None:
    for args in (["init", "-q", "-b", "main"], ["config", "user.name", user], ["config", "user.email", TEST_EMAIL]):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def spec_payload(*, primary: bool = True, v0: bool = True, non_goals: bool = True) -> dict:
    sections = {
        "Goals": [{"text": "v0: the nightly import reads one partner feed."},
                  {"text": "The import retries a failed run once."}],
        "Non-goals": [{"text": "No live streaming of the feed."}],
        "Users and journeys": [{"text": "Person A, the operator, starts the import and reads its result."}],
        "Acceptance checks": [{"text": "AC1: The nightly import reads the partner feed."},
                              {"text": "AC2: A failed import retries once."}],
        "Constraints": [{"text": "The feed stays on the secure channel."}],
    }
    if not primary:
        sections.pop("Users and journeys")
    if not v0:
        sections["Goals"] = sections["Goals"][1:]
    if not non_goals:
        sections.pop("Non-goals")
    return {"sentence": SENTENCE, "title": "Feed intake", "answers": [], "sections": sections}


def make_spec(root: Path, slug: str = SLUG, *, steps: bool = True, init: bool = True, **over) -> None:
    """A 2.0 spec from one sentence, then (by default) two steps S1 and S2."""
    if init:
        init_repo(root)
    new_spec(root, [slug, "yes"], spec_payload(**over))
    if steps:
        split_steps_word(root, [slug, "yes"], {"steps": [{"outcome": "The import reads the feed"},
                                                         {"outcome": "The import retries"}]})


def plan_payload(**over) -> dict:
    body = {
        "plan": {"constraints": ["Standard library only."],
                 "approach": ["Read the feed with one reader module, then wrap it in one retry."],
                 "risks": ["The partner may change the feed columns."]},
        "linter": "ruff",
        "missed": ["The partner's test feed is not named yet."],
        "tasks": [
            {"label": "Read the partner feed", "step": "S1", "covers": ["AC1"], "checks": ["lint", "unit"],
             "files": ["src/feed/*.py"]},
            {"label": "Check the feed by hand with the operator", "step": "S1", "covers": ["S1"],
             "checks": ["manual"], "steps": ["Open the import log", "Say whether the feed rows match"]},
            {"label": "Retry a failed import once", "step": "S2", "covers": ["AC2"], "checks": ["lint", "unit"],
             "files": ["src/feed/retry.py"], "after": ["S1"]},
            {"label": "Set up the nightly schedule secret", "step": "S2", "covers": ["S2"],
             "checks": ["host-setup"]},
        ],
    }
    body.update(over)
    return body


def spec_text(root: Path, slug: str = SLUG) -> str:
    return (root / SPECS / slug / "spec.md").read_text(encoding="utf-8")
