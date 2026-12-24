"""A design topic's pull request (2.0.0-alpha.40, A8 D17): ``ship pr for-design <topic>``, only on a branch.

A topic works with or without a branch; its pull request is opened only on one, and records ``design.pr`` with the
signed-in login. The body is plain words about the feature. Host calls are answered from ``host_fixtures/``; git
runs for real against a local bare remote. Synthetic fixtures only: topic sample-topic.
"""

from __future__ import annotations

import json
import unittest

from support import remove, temp_dir
from crav1_2 import names as kit_names  # noqa: E402

from crav1_2 import ship_git, words
from crav1_2.errors import EngineError
from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from crav1_2.review_post import check_plain
from host_replay import replay_many
from ship_support import bare, commit_all, git, new_repo
from test_add_show import run

TOPIC = "sample-topic"
BRANCH = "design/sample-topic"
OPEN = [("github-pr-list", "none"), ("github-pr-create", "created"), ("github-viewer", "person-a")]
TITLE = "Gateway failover feature"


class DesignPr(unittest.TestCase):
    def setUp(self):
        self.tmp = temp_dir()
        self.addCleanup(lambda: remove(self.tmp))
        self.remote = bare(self.tmp / "remote.git")
        self.root = self.tmp / "work"
        new_repo(self.root)
        self.cli("init")
        self.cli("design", "open", TOPIC, "--text", "The gateway fails over across two regions.")
        commit_all(self.root, "base")
        git(self.root, "remote", "add", "origin", str(self.remote))
        git(self.root, "push", "-q", "-u", "origin", "main")

    def cli(self, *args: str, stdin: str | None = None) -> str:
        out = run(self.root, *args, stdin=stdin)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return out.stdout

    def events(self) -> list[dict]:
        return load_jsonl((self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"), strict=True)

    def of(self, kind: str) -> list[dict]:
        return [event for event in self.events() if event["type"] == kind]

    def ship(self, pairs, *words_: str) -> dict:
        with replay_many(pairs):
            return ship_git.ship_word(self.root, list(words_))

    def on_branch(self) -> None:
        git(self.root, "switch", "-q", "-c", BRANCH)
        git(self.root, "push", "-q", "-u", "origin", BRANCH)

    def test_pr_only_on_branch(self):
        before = (self.root / PROJECT_DIR / "events.jsonl").read_bytes()
        with self.assertRaises(EngineError) as caught:
            self.ship(OPEN, "pr", words.FOR_DESIGN, TOPIC, "title", TITLE, "yes")
        message = caught.exception.message
        self.assertTrue(message.startswith("Refused: a design pull request is opened only on a branch"), message)
        self.assertIn("Nothing was opened or recorded.", message)
        self.assertEqual((self.root / PROJECT_DIR / "events.jsonl").read_bytes(), before)
        # On a branch the same words go through.
        self.on_branch()
        out = self.ship(OPEN, "pr", words.FOR_DESIGN, TOPIC, "title", TITLE, "yes")
        self.assertEqual((out["action"], out["number"], out["branch"]), ("opened", 41, BRANCH))

    def test_for_design_opens_pr_and_records_design_pr(self):
        self.assertIn(words.FOR_DESIGN, words.word("ship", "open-pr").options)
        self.on_branch()
        design = self.of("design.opened")[0]["data"]["design"]
        before = (self.root / PROJECT_DIR / "events.jsonl").read_bytes()
        preview = self.ship(OPEN, "pr", words.FOR_DESIGN, TOPIC, "title", TITLE)
        self.assertFalse(preview["wrote"])
        self.assertEqual((self.root / PROJECT_DIR / "events.jsonl").read_bytes(), before)
        self.assertIn(f"{kit_names.COMMAND_PREFIX}ship open-pr for-design sample-topic", preview["ending"])
        # The body is plain: it says feature and passes the shared posted-text check.
        self.assertIn("feature", preview["body"])
        check_plain(preview["body"], "the pull request body")
        self.assertNotIn(TOPIC, preview["body"])
        out = self.ship(OPEN, "pr", words.FOR_DESIGN, TOPIC, "title", TITLE, "yes")
        self.assertEqual(out["appended"], ["design.pr"])
        recorded = self.of("design.pr")
        self.assertEqual(len(recorded), 1)
        self.assertEqual(recorded[0]["data"], {"design": design, "pr": 41, "branch": BRANCH, "login": "person-a"})
        self.assertTrue(recorded[0]["for"])
        self.assertFalse(self.of("pr.opened"))
        self.assertFalse(self.of("slice.created"))
        self.assertIn("pr-status 41", out["ending"])
        state = json.loads(self.cli("show-state"))
        self.assertEqual([row["pr"] for row in state["designs"][design]["prs"]], [41])
        # A re-run updates the same pull request and records nothing new.
        again = [("github-pr-list", "one-open"), ("github-pr-edit", "updated"), ("github-viewer", "person-a")]
        out = self.ship(again, "pr", words.FOR_DESIGN, TOPIC, "title", TITLE, "yes")
        self.assertEqual((out["action"], out["appended"]), ("updated", []))
        self.assertEqual(len(self.of("design.pr")), 1)
        # A kit word in the title is refused before anything is opened.
        with self.assertRaises(EngineError):
            self.ship(OPEN, "pr", words.FOR_DESIGN, TOPIC, "title", "Sample spec T3 handover", "yes")
        self.assertEqual(len(self.of("design.pr")), 1)

    def test_topic_without_branch_works_and_opens_no_pr(self):
        decision = {"design": TOPIC, "question": "Which gateway runs the feature?",
                    "options": ["Managed gateway", "Self-hosted gateway"], "chosen": "Managed gateway",
                    "why": "Nobody owns patching a self-hosted gateway."}
        self.assertIn("Recorded D-", self.cli("design", "decide", stdin=json.dumps(decision)))
        self.assertIn("Decided (1)", self.cli("design", "current-status", TOPIC))
        self.cli("design", "park", TOPIC, "--where", "The gateway is decided.")
        self.cli("design", "go-ahead", TOPIC)
        self.assertEqual(git(self.root, "symbolic-ref", "--short", "HEAD").strip(), "main")
        self.assertEqual(git(self.root, "branch", "--format=%(refname:short)").split(), ["main"])
        self.assertFalse(self.of("design.pr"))
        self.assertFalse(self.of("pr.opened"))
        with self.assertRaises(EngineError) as caught:
            self.ship(OPEN, "pr", words.FOR_DESIGN, TOPIC, "title", TITLE)
        self.assertIn("only on a branch", caught.exception.message)
        self.assertFalse(self.of("design.pr"))


if __name__ == "__main__":
    unittest.main()
