"""swap-preview (2.0.0-alpha.21): what the swap-over would rename, read-only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from support import V2, remove, snapshot, temp_dir
from crav1_2 import names as kit_names  # noqa: E402

from crav1_2 import names
from crav1_2.repo import append_events, init_repo
from support import note_event


def run(repo, *args, env=None):
    # No git identity: HOME points at the empty repo folder's parent and the git config is ignored.
    base = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    base.update({"PYTHONPATH": str(V2), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                 "HOME": str(repo.parent)})
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=repo, text=True,
                          capture_output=True, env={**base, **(env or {})}, timeout=120)


class SwapPreviewTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        self.repo = self.root / "project"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        init_repo(self.repo)
        append_events(self.repo, [note_event(1)])

    def test_lists_the_renames_and_writes_nothing(self):
        before = snapshot(self.repo)
        tree_before = sorted(path.relative_to(self.repo).as_posix() for path in self.repo.rglob("*"))
        done = run(self.repo, "swap-preview")
        self.assertEqual(done.returncode, 0, done.stderr)
        body = json.loads(done.stdout)
        self.assertEqual(snapshot(self.repo), before)
        self.assertEqual(sorted(path.relative_to(self.repo).as_posix() for path in self.repo.rglob("*")), tree_before)
        self.assertFalse(body["wrote"])
        self.assertEqual(body["project"]["folder"], names.PROJECT_DIR)
        self.assertEqual(body["project"]["to"], ".crav1")
        self.assertTrue(body["project"]["present"])
        self.assertIn(f"{names.PROJECT_DIR}/events.jsonl", body["project"]["files"])
        self.assertIn({"from": names.SKILL_PREFIX + "help", "to": "crav1-help"}, body["skills"])
        self.assertIn({"from": names.COMMAND_PREFIX + "walk", "to": "/crav1-walk"}, body["commands"])
        self.assertIn({"from": names.SKILL_PREFIX + "gap-finder-agent.md", "to": "crav1-gap-finder-agent.md"},
                      body["agents"])
        self.assertEqual(body["plugin"], {"from": kit_names.PLUGIN_ID, "to": "crav1"})
        self.assertEqual(body["package"], {"from": "crav1_2", "to": "crav1_2"})
        self.assertIn({"from": f"~/{names.USER_DIR}/engine/", "to": "~/.crav1/engine/"}, body["install"])
        self.assertIn({"from": f"~/{kit_names.CURSOR_PLUGIN}/", "to": "~/.cursor/plugins/local/crav1/"},
                      body["install"])
        self.assertIn({"from": f"~/.claude/skills/{names.SKILL_PREFIX}*/", "to": "~/.claude/skills/crav1-*/"},
                      body["install"])
        tokens = {row["file"]: row["tokens"] for row in body["tokens"]}
        self.assertIn(f"skills/{names.SKILL_PREFIX}help/SKILL.md", tokens)
        self.assertEqual({what for what, _old, _new in names.RENAMES}, {row["what"] for row in body["renames"]})
        # 2.0.0-alpha.27: the folds are listed, and only folders that exist are renamed.
        self.assertIn({"from": names.COMMAND_PREFIX + "flow-plan", "to": "/crav1-walk look-ahead"}, body["folds"])
        self.assertIn({"from": names.SKILL_PREFIX + "walk", "to": "crav1-walk"}, body["skills"])
        self.assertTrue(all((V2 / "skills" / row["from"]).is_dir() for row in body["skills"]))
        self.assertNotIn(names.SKILL_PREFIX + "flow-plan", {row["from"] for row in body["skills"]})
        self.assertTrue(body["ending"].startswith("Run next:"))

    def test_plain_text(self):
        before = snapshot(self.repo)
        done = run(self.repo, "swap-preview", "plain")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(snapshot(self.repo), before)
        text = done.stdout
        self.assertIn("Nothing was written.", text)
        self.assertIn(f"Project folder: {names.PROJECT_DIR}/ -> .crav1/", text)
        self.assertIn(f"{names.COMMAND_PREFIX}help -> /crav1-help", text)
        self.assertIn(f"Plugin id: {kit_names.PLUGIN_ID} -> {kit_names.NEW_PLUGIN_ID}", text)
        self.assertIn("Engine package: crav1_2 (unchanged)", text)
        self.assertIn(names.PROJECT_DIR_TOKEN + " tokens to fill:", text)
        # One line per skill, agent and token file; commit ships from 2.0.0-alpha.28, review and its three agents from
        # 2.0.0-alpha.33 (the words table is a count only). The kit-side moves left the shipped engine in
        # 2.0.0-alpha.48 (scripts/swap_over_kit.py preview lists them), so the project preview fits the 80-line cap.
        # Run from the kit checkout it also lists the kit text's token files, one line each; an installed engine
        # prints none of them. The project lines are what the cap counts.
        body = json.loads(run(self.repo, "swap-preview").stdout)
        self.assertEqual(PREVIEW_CAP, 80, "the owner approved the 80-line cap on 2026-12-23")
        self.assertLessEqual(len(text.splitlines()) - len(body["tokens"]), PREVIEW_CAP)
        self.assertNotIn("Kit-side moves", text)
        self.assertIn("Words-table renames", text)

    def test_no_project_folder_and_a_stray_word(self):
        empty = self.root / "empty"
        empty.mkdir()
        done = run(empty, "swap-preview", "plain")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("(not in this project yet)", done.stdout)
        self.assertEqual(list(empty.iterdir()), [])
        refused = run(empty, "swap-preview", "now")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("swap-preview takes no words", refused.stderr)


PREVIEW_CAP = 80  # 2.0.0-alpha.48: the project preview's line cap; approved 2026-12-23, not a load-size baseline


class SwapPreviewRealRename(unittest.TestCase):
    """2.0.0-alpha.46: the preview lists every rename the swap-over makes, and its paths are the real commit's."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))

    def preview(self, repo):
        done = run(repo, "swap-preview", env={"GIT_CONFIG_GLOBAL": os.devnull})
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_lists_every_rename(self):
        from test_swap_over import make_2_0  # noqa: PLC0415

        repo = self.root / "two"
        make_2_0(repo)
        body = self.preview(repo)
        rows = {(row["from"], row["to"]) for row in body["words"]}
        self.assertIn((names.COMMAND_PREFIX + "walk ready-check", "/crav1-walk ready-check"), rows)
        # The 1.x commands, the clash names among them, and the skills an earlier alpha built.
        self.assertIn(("/crav1-help", "/crav1-help"), rows)
        self.assertIn(("/crav1-review-pr", "/crav1-review-pr review-pr"), rows)
        self.assertIn((names.COMMAND_PREFIX + "flow-plan", "/crav1-walk look-ahead"), rows)
        self.assertIn({"from": f"~/.codex/skills/{names.SKILL_PREFIX}*/", "to": "~/.codex/skills/crav1-*/"},
                      body["install"])
        self.assertEqual(body["codex_prefix"], {"from": "$" + names.SKILL_PREFIX, "to": "$crav1-"})
        self.assertEqual(body["plugin"], {"from": kit_names.PLUGIN_ID, "to": "crav1"})
        self.assertIn(f"{names.SPECS_DIR}/feed-intake/status.md", body["generated"])
        self.assertNotIn("kit", body)  # 2.0.0-alpha.48: the kit-side moves are the kit helper's own
        self.assertTrue(body["ending"].startswith("Run next:"))

    def test_swap_preview_matches_real_rename_byte_for_byte(self):
        from test_swap_over import make_1x, make_2_0, mark_scratch  # noqa: PLC0415

        for kind, make in (("two", make_2_0), ("one-x", make_1x)):
            with self.subTest(kind=kind):
                repo = self.root / kind
                make(repo)
                before = snapshot(repo)
                body = self.preview(repo)
                self.assertEqual(snapshot(repo), before)
                self.assertTrue(body["name_status"], body["name_status_why"])
                # The same paths in the plain text, one line each.
                text = run(repo, "swap-preview", "plain", env={"GIT_CONFIG_GLOBAL": os.devnull}).stdout
                for row in body["name_status"].splitlines():
                    self.assertIn(f"\n  {row}\n", text)
                self.assertEqual(snapshot(repo), before)
                mark_scratch(repo)
                applied = run(repo, "swap-over", "apply", "yes")
                self.assertEqual(applied.returncode, 0, applied.stderr)
                commit = json.loads(applied.stdout)["commit"]
                real = subprocess.run(["git", "diff", "--name-status", "-M", f"{commit}^", commit], cwd=repo,
                                      capture_output=True, text=True, check=True).stdout
                self.assertEqual(body["name_status"], real)

    def test_no_commit_yet_says_why(self):
        done = run(self.repo_without_commit(), "swap-preview")
        self.assertEqual(done.returncode, 0, done.stderr)
        body = json.loads(done.stdout)
        self.assertIsNone(body["name_status"])
        self.assertIn("No commit yet: the swap-over needs a commit to revert to.", body["name_status_why"])

    def repo_without_commit(self):
        repo = self.root / "fresh"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        init_repo(repo)
        return repo


if __name__ == "__main__":
    unittest.main()
