"""``ship release`` (2.0.0-alpha.24, decision K): the release pull request, in both setups and on both hosts.

Host calls are answered from the hand-written fixtures through ``host_replay.replay_many``; git runs for real on
temporary repos with a local bare remote. The pair comes from a sample promotion file (``develop`` into ``main``).
"""

from __future__ import annotations

import json
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import event_types, schema, ship_git
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.events import load_jsonl
from crav1_2.ids import new_id
from crav1_2.paths import PROJECT_DIR, PROMOTION
from crav1_2.repo import append_events, show_state
from crav1_2.ship_release import QUESTION
from host_replay import replay_many
from ship_support import CODE, SLUG, ShipCase, git, write


def commit_files(root, message: str, *files: str) -> None:
    git(root, "add", "--", *files)
    git(root, "commit", "-q", "-m", message, "--", *files)

GH_OPEN = [("github-pr-list", "none"), ("github-pr-create", "created")]
GH_UPDATE = [("github-pr-list", "one-open"), ("github-pr-edit", "updated")]
AZ_OPEN = [("azure-pr-list", "none"), ("azure-pr-create", "created")]
AZ_UPDATE = [("azure-pr-list", "one-active"), ("azure-pr-update", "updated")]


class GitHubInside(ShipCase):
    beside = False
    OPEN, UPDATE = GH_OPEN, GH_UPDATE

    def setUp(self):
        super().setUp()
        # T1 on the work branch; the work branch merged into develop with a recorded pull request (#7).
        state = show_state(self.project)
        slice_id = vm.slices_by_slug(state)[SLUG]["slice"]
        self.task_id = new_id("task")
        append_events(self.project, [ship_git.event("task.created", {"task": self.task_id, "slice": slice_id,
                                                                      "label": "Read the feed"})])
        branch = next(iter(show_state(self.project)["branches"].values()))
        events = [ship_git.event("branch.created", {**{k: branch[k] for k in ("name", "base", "slice")},
                                                    "branch": branch["branch"], "tasks": [self.task_id],
                                                    **({"repo": CODE} if self.beside else {})})]
        append_events(self.project, events)
        git(self.code, "switch", "-q", "-c", "develop", "main")
        git(self.code, "switch", "-q", "feat/" + SLUG)
        write(self.code, {"src/app.py": "print('feed')\n"})
        commit_files(self.code, "Read the feed", "src/app.py")
        git(self.code, "switch", "-q", "develop")
        git(self.code, "merge", "-q", "--no-ff", "-m", "Merge pull request 7", "feat/" + SLUG)
        merge = git(self.code, "rev-parse", "HEAD").strip()
        git(self.code, "switch", "-q", "-c", "feat/other", "main")
        write(self.code, {"docs/other.md": "other\n"})
        commit_files(self.code, "Other change", "docs/other.md")
        git(self.code, "switch", "-q", "develop")
        git(self.code, "merge", "-q", "--no-ff", "-m", "Merge a branch by hand", "feat/other")
        git(self.code, "push", "-q", "origin", "develop", "main")
        pr = new_id("pr")
        record = sorted(show_state(self.project)["branches"].values(), key=lambda rec: rec["at"])[-1]
        data = {"pr": pr, "number": 7, "branch": record["branch"], "into": "develop",
                **({"repo": CODE} if self.beside else {})}
        append_events(self.project, [ship_git.event("pr.opened", data),
                                     ship_git.event("pr.merged", {"pr": pr, "commit": merge,
                                                                  "on": "2026-12-15T10:00:00Z", "seen": "host"})])
        self.name = CODE if self.beside else self.code.name
        self.promotion()

    def promotion(self, lines: list[str] | None = None) -> None:
        path = self.project / PROMOTION
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = lines if lines is not None else [f"{self.name} | develop | dev | marked by the user",
                                                f"{self.name} | develop | test | marked by the user",
                                                f"{self.name} | release/* | prod | marked by the user",
                                                f"{self.name} | tag v* | prod | marked by the user",
                                                f"{self.name} | main | prod | marked by the user",
                                                "other-repo | trunk | prod | marked by the user"]
        path.write_text("# Promotion lines\n\n" + "\n".join(rows) + "\n", encoding="utf-8")

    def ship(self, pairs, *words):
        with replay_many(pairs) as fake:
            out = ship_git.ship_word(self.project, [*words, *self.where])
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
        return out, fake.hosts

    def refused_release(self, *words) -> str:
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.ship(self.OPEN, "release", *words)
        self.assertTrue(caught.exception.message.startswith("Refused:"), caught.exception.message)
        self.assertEqual(self.log_bytes(), before)
        return caught.exception.message

    def test_the_pair_comes_from_the_promotion_lines_and_the_preview_writes_nothing(self):
        before, files = self.log_bytes(), sorted(p.name for p in self.code.rglob("*") if ".git" not in p.parts)
        out, hosts = self.ship(self.OPEN, "release")
        self.assertFalse(out["wrote"])
        self.assertEqual((out["source"], out["target"]), ("develop", "main"))
        self.assertEqual(hosts, [])
        self.assertEqual(out["title"], "Release develop into main")
        self.assertEqual(out["prs"], [7])
        # 2.0.0-alpha.28: the release body is plain: no task handles, no kit words.
        self.assertIn(f"- #7 feat/{SLUG}\n", out["body"])
        self.assertIn("What changes:\n- Read the feed\n", out["body"])
        self.assertIn("Merges with nothing recorded:\n", out["body"])
        self.assertIn(" Merge a branch by hand\n", out["body"])
        self.assertNotRegex(out["body"], r"\bT\d")
        self.assertNotIn("kit", out["body"])
        self.assertIn("Wrote nothing.", out["text"])
        self.assertTrue(out["ending"].startswith("Run next:"))
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.code.rglob("*") if ".git" not in p.parts), files)

    def test_the_question_when_there_is_no_single_pair(self):
        (self.project / PROMOTION).unlink()
        before = self.log_bytes()
        for words in (["release"], ["release", "develop"], ["release", "into", "main", "yes"]):
            out, hosts = self.ship(self.OPEN, *words)
            self.assertEqual(out["question"], QUESTION)
            self.assertFalse(out["wrote"])
            self.assertEqual(hosts, [])
        self.promotion([f"{self.name} | develop | test | x", f"{self.name} | main | prod | x",
                        f"{self.name} | hotfix | prod | x"])
        self.assertEqual(self.ship(self.OPEN, "release")[0].get("question"), QUESTION)
        self.assertEqual(self.log_bytes(), before)

    def test_explicit_branches_are_used_and_a_difference_is_said(self):
        git(self.code, "switch", "-q", "-c", "staging", "develop")
        git(self.code, "push", "-q", "origin", "staging")
        out, _ = self.ship(self.OPEN, "release", "staging", "into", "main")
        self.assertEqual((out["source"], out["target"]), ("staging", "main"))
        self.assertIn("the promotion lines give develop into main; you named staging into main", out["text"])

    def test_open_then_update_on_a_rerun_with_the_release_field(self):
        out, hosts = self.ship(self.OPEN, "release", "yes")
        self.assertEqual((out["action"], out["number"]), ("opened", 41))
        self.assertEqual(sum("create" in named for named in hosts), 1)
        opened = [data for data in self.of("pr.opened") if data.get("release")]
        self.assertEqual(len(opened), 1)
        self.assertEqual((opened[0]["number"], opened[0]["into"], opened[0]["release"]), (41, "main", True))
        self.assertEqual(opened[0].get("repo"), CODE if self.beside else None)
        made = [data for data in self.of("branch.created") if data["name"] == "develop"]
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0]["tasks"], [self.task_id])
        self.assertEqual(opened[0]["branch"], made[0]["branch"])
        before = self.log_bytes()
        out, _ = self.ship(self.UPDATE, "release", "develop", "into", "main", "yes")
        self.assertEqual(out["action"], "updated")
        self.assertEqual(out["appended"], [])
        self.assertEqual(self.log_bytes(), before)
        load_jsonl(self.log_bytes().decode("utf-8"), strict=True)

    def test_the_body_goes_to_the_host(self):
        with replay_many(self.OPEN) as fake:
            ship_git.ship_word(self.project, ["release", *self.where, "yes"])
        sent = [(cmd, kwargs) for cmd, kwargs in fake.calls if "create" in cmd]
        self.assertEqual(len(sent), 1)
        cmd, kwargs = sent[0]
        text = kwargs.get("input") or cmd[cmd.index("--description") + 1]
        self.assertIn("- #7 feat/", text)
        self.assertIn("Release develop into main", cmd)

    def test_refusals(self):
        self.assertIn("no branch nope", self.refused_release("nope", "into", "main", "yes"))
        self.assertIn("both the source and the target", self.refused_release("develop", "into", "develop", "yes"))
        self.assertIn("nothing to release", self.refused_release("main", "into", "develop", "yes"))
        git(self.code, "switch", "-q", "-c", "hotfix", "main")
        write(self.code, {"src/fix.py": "fix\n"})
        commit_files(self.code, "Fix", "src/fix.py")
        git(self.code, "push", "-q", "origin", "hotfix")
        self.assertIn("at least one recorded merge", self.refused_release("hotfix", "into", "main", "yes"))
        self.assertIn("not a branch name", self.refused_release("..bad", "into", "main"))
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.ship([(self.OPEN[0][0], "not-signed-in")], "release", "yes")
        self.assertIn("not signed in", caught.exception.message)
        self.assertEqual(self.log_bytes(), before)

    def test_an_alpha23_engine_reads_the_log(self):
        """The alpha.23 table has no release field: the reader rule drops it with one warning."""
        self.ship(self.OPEN, "release", "yes")
        old_types = dict(event_types.TYPES)
        old_types["pr.opened"] = old_types["pr.opened"][:5]
        old_keys = dict(schema.DATA_KEYS)
        old_keys["pr.opened"] = ("pr", "repo", "number", "branch", "into")
        schema.reset_skipped()
        self.addCleanup(schema.reset_skipped)
        text = (self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        self.assertIn('"release":true', text.replace(" ", ""))
        with mock.patch.dict(event_types.TYPES, old_types), mock.patch.dict(schema.DATA_KEYS, old_keys):
            events = load_jsonl(text)
            self.assertFalse(any("release" in event["data"] for event in events if event["type"] == "pr.opened"))
            self.assertIn("pr.opened.release", schema.skipped_warning())
        self.assertTrue(json.loads(json.dumps(events)))


class GitHubBeside(GitHubInside):
    beside = True


class AzureInside(GitHubInside):
    OPEN, UPDATE = AZ_OPEN, AZ_UPDATE


class AzureBeside(AzureInside):
    beside = True


class FieldShape(unittest.TestCase):
    def test_release_is_true_or_absent(self):
        self.assertIn(("release", "true", False), event_types.TYPES["pr.opened"])
        problems = []
        event_types.validate("pr.opened", {"pr": new_id("pr"), "number": 3, "branch": new_id("branch"),
                                           "into": "main", "release": False}, problems.append)
        self.assertTrue(problems)


if __name__ == "__main__":
    unittest.main()
