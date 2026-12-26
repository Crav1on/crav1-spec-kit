"""Implementation code stays off base branches (C089): the build-start branch check and the commit exemption.

``build start-branch`` runs before any build worker: it stops on a spec branch, blocks a recommended base branch or
another repo's branch, offers the build card (no stay on a base, no spec branch), keeps a dirty tree from a
checkout without ever stashing, and records a picked branch with its into branch. ``commit`` lets spec and doc
files, and the specs repo, through on a base branch while code stays refused.
"""

from __future__ import annotations

import unittest

from support import CONTENT, SPECS

from crav1_2 import ship_git
from crav1_2.repo import append_events
from ship_support import CODE, SLUG, ShipCase, commit_all, git, write

OTHER = "other-part"


class StartBranch(ShipCase):
    beside = False

    def start(self, *words: str) -> dict:
        return self.ok("build", "start-branch", *words)

    def labels(self, out: dict) -> list[str]:
        return [option["label"] for option in out["card"]]

    def test_spec_branch_stops_with_no_worker(self):
        git(self.code, "switch", "-q", "-c", f"spec/{SLUG}")
        out = self.start(SLUG)
        self.assertEqual((out["status"], out["workers"], out["wrote"]), ("stopped", 0, False))
        self.assertIn(f"spec/{SLUG} is a spec branch", out["text"])
        self.assertIn("no build worker starts", out["text"])
        self.assertIn("new-branch", out["ending"])

    def test_build_card_on_a_base_has_no_stay_and_no_spec_branch(self):
        git(self.code, "switch", "-q", "main")
        for name in ("chore/aaa", "hotfix/bbb", f"spec/{SLUG}", "development", "dev", "integration", "release/1"):
            git(self.code, "branch", name, "main")
        out = self.start(OTHER)
        self.assertEqual(out["status"], "ask")
        self.assertEqual(self.labels(out), [f"Create feat/{OTHER} from main", "Use an existing branch", "Stop"])
        self.assertIn(f"**Create feat/{OTHER} from main (Recommended)**", out["text"])
        self.assertNotIn("Stay on", out["text"])
        self.assertNotIn("spec/", " ".join(out["existing"]))
        self.assertEqual(out["existing"], ["chore/aaa", f"feat/{SLUG}", "hotfix/bbb"])
        # An existing work branch is offered as a checkout, and the spec's own branches are listed first.
        self.start(SLUG, "pick", "topic/own", "yes")
        git(self.code, "switch", "-q", "main")
        out = self.start(SLUG)
        self.assertEqual(self.labels(out)[0], "Check out topic/own")
        self.assertEqual(out["existing"], [f"feat/{SLUG}", "chore/aaa", "hotfix/bbb"])
        # A typed base name is refused; a missing name is made from the into branch and recorded with it.
        for name in ("main", "develop", "dev", "integration", "release/1"):
            self.assertIn("is a base branch", self.refused("build", "start-branch", SLUG, "pick", name, "yes"))
        made = self.start(SLUG, "pick", "topic/new", "yes")
        self.assertEqual(git(self.code, "branch", "--show-current").strip(), "topic/new")
        self.assertEqual(made["appended"], ["branch.created"])
        recorded = self.of("branch.created")[-1]
        self.assertEqual((recorded["name"], recorded["base"]), ("topic/new", "main"))

    def test_stay_only_on_a_non_base_branch_or_detached_head(self):
        git(self.code, "switch", "-q", "-c", "chore/aaa", "main")
        out = self.start(OTHER)
        self.assertEqual(self.labels(out), [f"Create feat/{OTHER} from main", "Use an existing branch",
                                            "Stay on chore/aaa", "Stop"])
        preview = self.start(OTHER, "stay")
        self.assertFalse(preview["wrote"])
        self.assertIn("Wrote nothing", preview["text"])
        stayed = self.start(OTHER, "stay", "yes")
        self.assertEqual(stayed["status"], "ready")
        self.assertEqual((self.of("branch.created")[-1]["name"], self.of("branch.created")[-1]["base"]),
                         ("chore/aaa", "main"))
        git(self.code, "switch", "-q", "--detach", "HEAD")
        self.assertIn("Stay on the detached head", self.labels(self.start("third-part")))
        git(self.code, "switch", "-q", "main")
        self.assertIn("no stay", self.refused("build", "start-branch", OTHER, "stay", "yes"))

    def test_headless_on_a_base_stops_and_new_branch_takes_option_one(self):
        git(self.code, "switch", "-q", "main")
        out = self.start(OTHER, "headless")
        self.assertTrue(out["text"].startswith("Stopped: on base branch main"))
        self.assertFalse(out["wrote"])
        made = self.start(OTHER, "headless", "new-branch", "yes")
        self.assertEqual(git(self.code, "branch", "--show-current").strip(), f"feat/{OTHER}")
        self.assertEqual(made["appended"], ["slice.created", "branch.created"])
        self.assertEqual(self.of("branch.created")[-1]["base"], "main")
        # Back on main, the existing branch is a checkout.
        git(self.code, "switch", "-q", "main")
        self.assertEqual(self.labels(self.start(OTHER))[0], f"Check out feat/{OTHER}")

    def test_fix_and_release_make_a_fix_branch_into_its_base(self):
        git(self.code, "switch", "-q", "main")
        self.assertEqual(self.labels(self.start(SLUG, "fix"))[0], f"Create fix/{SLUG} from main")
        git(self.code, "switch", "-q", "-c", "release/2.1", "main")
        out = self.start(OTHER)
        self.assertEqual(out["into"], "release/2.1")
        self.assertEqual(self.labels(out)[0], f"Create fix/{OTHER} from release/2.1")
        self.start(OTHER, "new-branch", "yes")
        recorded = self.of("branch.created")[-1]
        self.assertEqual((recorded["name"], recorded["base"]), (f"fix/{OTHER}", "release/2.1"))

    def test_dirty_tree_means_no_checkout_and_never_a_stash(self):
        git(self.code, "switch", "-q", "main")
        write(self.code, {"agent-tools/notes.txt": "one\n"})
        commit_all(self.code, "tools")
        write(self.code, {"agent-tools/notes.txt": "two\n"})
        self.assertEqual(self.start(SLUG)["dirty"], [])  # agent-tools/ does not count
        write(self.code, {"src/app.py": "print('dirty')\n"})
        self.assertIn("no checkout", self.refused("build", "start-branch", SLUG, "new-branch", "yes"))
        self.assertEqual(git(self.code, "stash", "list").strip(), "")
        # On the into branch, a new branch carries the changes with git switch -c.
        card = self.start(OTHER)
        self.assertIn("carries your uncommitted changes with git switch -c", card["text"])
        self.start(OTHER, "new-branch", "yes")
        self.assertEqual(git(self.code, "branch", "--show-current").strip(), f"feat/{OTHER}")
        self.assertIn("src/app.py", git(self.code, "status", "--porcelain"))
        # Off the into branch, a new branch needs a clean tree.
        git(self.code, "switch", "-q", "-c", "chore/aaa")
        self.assertIn("head is not main", self.refused("build", "start-branch", "third-part", "new-branch", "yes"))
        self.assertEqual(git(self.code, "stash", "list").strip(), "")

    def test_recommended_base_or_other_repo_branch_is_blocked(self):
        state_slice = [event for event in self.events() if event["type"] == "slice.created"][0]["data"]["slice"]
        append_events(self.project, [ship_git.event("branch.created", {
            "branch": ship_git.new_id("branch"), "name": "develop",
            "base": "main", "slice": state_slice, "tasks": []})])
        out = self.start(SLUG)
        self.assertEqual(out["status"], "blocked")
        self.assertEqual(out["reason"], "blocked: branch develop is a base branch")
        append_events(self.project, [ship_git.event("branch.created", {
            "branch": ship_git.new_id("branch"), "name": f"feat/{SLUG}-api", "base": "main", "slice": state_slice,
            "tasks": [], "repo": CODE})])
        self.assertEqual(self.start(SLUG)["reason"], f"blocked: branch feat/{SLUG}-api belongs to {CODE}")


class BaseSet(unittest.TestCase):
    def test_base_set_and_work_prefixes(self):
        for name in ("main", "master", "develop", "development", "dev", "integration", "release/1.2", "trunk"):
            with self.subTest(name=name):
                self.assertTrue(ship_git.is_base(name, "trunk"))
        for name in ("feat/a", "fix/a", "hotfix/a", "chore/a", "spec/a", "topic/a"):
            with self.subTest(name=name):
                self.assertFalse(ship_git.is_base(name, "main"))
        # The spec's into branch (its Merges into) is a base; a stacked work branch never is.
        self.assertTrue(ship_git.is_base("staging", "main", "staging"))
        self.assertFalse(ship_git.is_base("feat/a", "main", "feat/a"))

    def test_doc_only_paths(self):
        self.assertTrue(ship_git.doc_only([f"{SPECS}/x/spec.md", "docs/guide.html", "README.md"]))
        self.assertTrue(ship_git.doc_only([f"{CONTENT}/sot/index.json"]))
        self.assertFalse(ship_git.doc_only(["README.md", "src/app.py"]))
        self.assertFalse(ship_git.doc_only([]))


class SkillText(unittest.TestCase):
    def test_build_skill_runs_the_branch_check_before_a_worker(self):
        from crav1_2 import names  # noqa: PLC0415
        from support import V2  # noqa: PLC0415

        body = (V2 / "skills" / f"{names.SKILL_PREFIX}build" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Before the first worker, run `build start-branch <slug>`", body)
        self.assertIn("spec and doc writes and the specs repo are exempt", body)
        self.assertIn("never stash", body)
        agent = (V2 / "agents" / f"{names.SKILL_PREFIX}build-task-agent.md").read_text(encoding="utf-8")
        self.assertIn("the spec's into branch", agent)
        self.assertIn("`development`, `dev`, `integration`", agent)


class DocExemption(ShipCase):
    beside = False

    def test_spec_and_doc_commits_pass_on_a_base_and_code_stays_refused(self):
        git(self.code, "switch", "-q", "main")
        write(self.code, {"README.md": "Docs change\n", "docs/guide.md": "Guide\n", "src/app.py": "print('x')\n"})
        out = self.ok("commit", SLUG, "files", "README.md", "docs/guide.md", "message", "Update the guide", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["branch"], "main")
        self.assertIn("base branch", self.refused("commit", SLUG, "files", "src/app.py", "message", "M", "yes"))
        write(self.code, {"README.md": "Again\n"})
        self.assertIn("base branch", self.refused("commit", SLUG, "files", "README.md", "message", "M", "tasks",
                                                  "T1", "yes"))


class SpecsRepo(ShipCase):
    beside = True

    def test_the_specs_repo_is_exempt(self):
        git(self.project, "switch", "-q", "main")
        write(self.project, {"plan/notes.py": "x = 1\n"})
        out = self.ok_in(self.project, "commit", SLUG, "files", "plan/notes.py", "message", "Plan notes", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["branch"], "main")
        # The code repo stays guarded.
        git(self.code, "switch", "-q", "main")
        write(self.code, {"src/app.py": "print('x')\n"})
        self.assertIn("base branch", self.refused("commit", SLUG, "files", "src/app.py", "message", "M", "yes"))


if __name__ == "__main__":
    unittest.main()
