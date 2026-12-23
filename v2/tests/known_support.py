"""A seeded project for the known tests (2.0.0-alpha.41): one fact about a retry window in every area.

Synthetic names only. Both setups come from ``ShipCase``: the kit inside the source repo, and beside it.
"""

from __future__ import annotations

import json

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import known, names
from crav1_2.ids import new_id
from crav1_2.paths import spec_rel, system_rel
from crav1_2.repo import append_events
from ship_support import SLUG, ShipCase, commit_all, write
from support import make_2_0_spec, note_event, open_question
from test_add_show import run

SPEC_TEXT = ("# Feed intake\n\n## Goal\n\nTake the partner feed in once a night.\n\n## Rules\n\n"
             "- A failed pull is tried again inside the retry window of 30 minutes.\n")
PASSAGE = "The retry window stays at 30 minutes, person B said."
PICTURE = "# System picture\n\n- gateway: pulls the partner feed and keeps the retry window.\n"
GLOSSARY_TEXT = "# Glossary\n\n- Retry window: how long a failed pull is tried again.\n"
CODE_FILE = "src/retry.py"
CODE_TEXT = "RETRY_WINDOW_MINUTES = 30  # the retry window\n\n\ndef pull_again(feed):\n    return feed\n"


def ev(kind: str, data: dict) -> dict:
    from crav1_2.ship_git import event  # noqa: PLC0415

    return event(kind, data)


class KnownCase(ShipCase):
    """A project with the retry window in the SoT, a spec, the system notes, the glossary, code and the log."""

    def setUp(self):
        super().setUp()
        self.slice_id = make_2_0_spec(self.project, SLUG, SPEC_TEXT)
        passage = {"id": "p-001", "kind": "chat", "who": "person B", "when": "09:12", "quote": PASSAGE}
        append_events(self.project, [note_event(1, note="2026-11-25-retry-window", title="Retry window agreed",
                                                passage_list=[passage])])
        write(self.project, {system_rel("picture.md"): PICTURE, system_rel("glossary.md"): GLOSSARY_TEXT})
        write(self.code, {CODE_FILE: CODE_TEXT})
        commit_all(self.code, "retry")
        self.question = open_question(self.project, self.slice_id, "Who owns the retry window?", 1)
        self.task = new_id("task")
        append_events(self.project, [ev("task.created", {"task": self.task, "slice": self.slice_id,
                                                         "label": "Keep the retry window in the gateway"})])

    def read(self, *words: str) -> dict:
        return known.known_word(self.project, ["read", *words, *self.where])

    def cli(self, *args: str, stdin: str | None = None) -> dict:
        out = run(self.project, *args, *self.where, stdin=stdin)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return json.loads(out.stdout)


__all__ = ["KnownCase", "SLUG", "CODE_FILE", "PASSAGE", "names", "spec_rel", "ev", "commit_all", "write"]
