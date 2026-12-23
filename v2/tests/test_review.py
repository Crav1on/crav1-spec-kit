"""Reading a pull request (2.0.0-alpha.24): review pick, read and areas, in both setups and on both hosts.

Host calls are answered from the hand-written fixtures through ``host_replay.replay_many``; the diff is the
temporary repo's own, read with git from the refs on disk. No test starts gh or az. ``ReviewCase`` is shared by
the threads and the post tests.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import review, ship_git
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.paths import spec_rel
from crav1_2.repo import append_events, show_state
from host_replay import replay_many, with_head
from ship_support import CODE, SLUG, ShipCase, git, tree, write

BRANCH = "work/sample-change"
SPEC = """# Feed intake

## Acceptance

- [ ] AC1: the module names its timeout (src/sample/module.py)
"""
GH = {"open": ("github-pr-view", "open-mergeable"), "draft": ("github-pr-view", "draft"),
      "merged": ("github-pr-view", "merged"), "closed": ("github-pr-view", "closed"),
      "signed-out": ("github-pr-view-signed-out", "not-signed-in"), "checks": ("github-pr-checks-cases", "all-green"),
      "threads": ("github-review-threads", "one-unresolved")}
AZ = {"open": ("azure-pr-show", "active"), "draft": ("azure-pr-show", "draft"),
      "merged": ("azure-pr-show", "completed"), "closed": ("azure-pr-show", "abandoned"),
      "signed-out": ("azure-pr-show-signed-out", "not-signed-in"), "checks": ("azure-pr-policies-cases", "approved"),
      "threads": ("azure-pr-threads-cases", "active-and-fixed")}


def commit_files(root, message: str, *files: str) -> str:
    git(root, "add", "--", *files)
    git(root, "commit", "-q", "-m", message, "--", *files)
    return git(root, "rev-parse", "HEAD").strip()


class ReviewCase(ShipCase):
    """A pushed work branch named as the fixtures name it, its branch record with T1, and the slice's spec."""

    beside = False
    HOST = GH

    def setUp(self):
        super().setUp()
        state = show_state(self.project)
        self.slice_id = vm.slices_by_slug(state)[SLUG]["slice"]
        self.task_id = new_id("task")
        data = {"branch": new_id("branch"), "name": BRANCH, "base": "main", "slice": self.slice_id,
                "tasks": [self.task_id], **({"repo": CODE} if self.beside else {})}
        append_events(self.project, [
            ship_git.event("task.created", {"task": self.task_id, "slice": self.slice_id,
                                            "label": "Name the timeout AC1"}),
            ship_git.event("branch.created", data)])
        self.branch_id = data["branch"]
        write(self.project, {spec_rel(SLUG): SPEC})
        git(self.code, "switch", "-q", "-c", BRANCH, "main")
        write(self.code, {"src/sample/module.py": "TIMEOUT = 30\n", "tests/test_module.py": "assert True\n",
                          "notes.txt": "plain\n"})
        self.first = commit_files(self.code, "Name the timeout", "src/sample/module.py", "tests/test_module.py",
                                  "notes.txt")
        git(self.code, "push", "-q", "-u", "origin", BRANCH)

    # When set (2.0.0-alpha.39), the pull request read reports this head, so the host's head is the one on disk.
    host_head: str | None = None

    def pairs(self, *keys: str) -> list[tuple]:
        return [(*self.HOST[key], with_head(self.host_head)) if self.host_head and key in ("open", "draft")
                else self.HOST[key] for key in keys]

    def review(self, keys, *words):
        with replay_many(self.pairs(*keys)) as fake:
            out = review.review_word(self.project, [*words, *self.where])
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
            self.assertIsNotNone(kwargs.get("timeout"))
        return out, fake.hosts

    def refused_review(self, keys, *words) -> str:
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.review(keys, *words)
        self.assertTrue(caught.exception.message.startswith("Refused:"), caught.exception.message)
        self.assertEqual(self.log_bytes(), before)
        return caught.exception.message


class GitHubInside(ReviewCase):
    def test_every_reference_form(self):
        url = ("https://github.com/sample-org/sample-repo/pull/41" if self.HOST is GH
               else "https://dev.azure.com/sample-org/sample-project/_git/sample-repo/pullrequest/41")
        forms = [["41"], ["pr41"], ["PR", "41"], ["#41"], [url]]
        if self.beside:
            forms.append([CODE, "41"])
        for words in forms:
            with self.subTest(words=words):
                with replay_many([self.HOST["open"]]):
                    number, name, rest = review.pr_ref(self.project, words, CODE if self.beside else None)
                self.assertEqual((number, rest), (41, []))
                self.assertEqual(name, CODE if self.beside else None)

    def test_refusals(self):
        self.assertIn("which pull request", self.refused_review(["open"], "pick"))
        self.assertIn("branch name", self.refused_review(["open"], "pick", BRANCH))
        for key in ("merged", "closed"):
            with self.subTest(state=key):
                message = self.refused_review([key], "pick", "41")
                self.assertIn("never reopened", message)
        message = self.refused_review(["signed-out"], "pick", "41")
        self.assertIn("not signed in", message)
        self.assertIn("the other host is never tried", message)
        other = ("https://github.com/sample-org/other-repo/pull/41" if self.HOST is GH
                 else "https://dev.azure.com/sample-org/sample-project/_git/other-repo/pullrequest/41")
        self.assertIn("other-repo", self.refused_review(["open"], "pick", other))
        with self.assertRaises(EngineError) as caught:
            with replay_many([self.HOST["open"]]):
                review.review_word(self.project, ["pick", "unknown-repo", "41"])
        self.assertIn("not this repo", caught.exception.message)
        self.assertIn("no yes", self.refused_review(["open"], "read", "41", "yes"))

    def test_pick_a_draft_counts_as_open(self):
        out, hosts = self.review(["draft"], "pick", "41")
        self.assertTrue(out["draft"])
        self.assertIn("a draft", out["text"])
        # Reads only: the pull request, and on GitHub the signed-in login for the re-review plan.
        self.assertLessEqual(len(hosts), 2)
        self.assertFalse([named for named in hosts if named[:3] in (["gh", "pr", "review"], ["gh", "pr", "comment"])])

    def test_read_both_hosts_and_the_repo_diff(self):
        before, files = self.log_bytes(), (tree(self.project), tree(self.code))
        out, hosts = self.review(["open", "checks", "checks", "threads"], "read", "41")
        self.assertEqual(out["checks_read"], "ok")
        self.assertTrue(out["checks"])
        self.assertEqual(out["threads_read"], "ok")
        self.assertTrue(out["threads"])
        self.assertEqual(sorted(row["path"] for row in out["files"]),
                         ["notes.txt", "src/sample/module.py", "tests/test_module.py"])
        self.assertEqual(len(out["commits"]), 1)
        self.assertEqual(out["slice"], SLUG)
        self.assertFalse(out["plan"])
        self.assertIn(review.NO_PLAN.capitalize(), out["text"])
        self.assertTrue(any(note.startswith("The host's head a1b2c3d4e5f6 is not here") for note in out["notes"]))
        self.assertEqual(out["secrets"], [])
        self.assertIn("T1 Name the timeout AC1", out["text"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual((tree(self.project), tree(self.code)), files)
        self.assertTrue(out["ending"].startswith("Run next:"))

    def test_a_plan_is_named_when_there_is_one(self):
        write(self.project, {spec_rel(SLUG, "plan.md"): "# Plan\n"})
        out, _ = self.review(["open", "checks", "checks", "threads"], "read", "41")
        self.assertTrue(out["plan"])
        self.assertNotIn(review.NO_PLAN.capitalize(), out["text"])

    def test_a_secret_names_the_path_and_the_kind_never_the_value(self):
        value = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
        write(self.code, {"config/settings.py": f'TOKEN = "{value}"\n'})
        commit_files(self.code, "Settings", "config/settings.py")
        git(self.code, "push", "-q", "origin", BRANCH)
        out, _ = self.review(["open", "checks", "checks", "threads"], "read", "41")
        self.assertTrue(out["secrets"])
        self.assertEqual(out["secrets"][0]["path"], "config/settings.py")
        finding = [line for line in out["text"].splitlines() if line.startswith("Finding (blocker)")]
        self.assertEqual(len(finding), 1)
        self.assertIn("config/settings.py", finding[0])
        self.assertNotIn(value, finding[0])

    def test_the_patch_is_capped(self):
        write(self.code, {"src/big.py": "".join(f"line_{n} = {n}\n" for n in range(500))})
        commit_files(self.code, "Big", "src/big.py")
        git(self.code, "push", "-q", "origin", BRANCH)
        out, _ = self.review(["open", "checks", "checks", "threads"], "read", "41")
        self.assertEqual(out["patch_lines"], review.PATCH_CAP)
        self.assertGreater(out["more"], 0)
        self.assertIn("-- src/big.py`", out["text"])

    def test_areas_by_folder_and_the_check_list(self):
        out, _ = self.review(["open"], "areas", "41")
        names = [area["name"] for area in out["areas"]]
        self.assertEqual(sorted(names), sorted([review.ROOT_AREA, "src", "tests"]))
        src = next(area for area in out["areas"] if area["name"] == "src")
        self.assertTrue(any("module.py" in line for line in src["lines"]))
        self.assertEqual(out["checks"], list(review.CHECKS))
        self.assertEqual(out["merge_order"], "the kit has none")
        self.assertIn("fresh reviewer worker", out["text"])

    def test_the_area_cap(self):
        files = [{"path": f"folder{n}/a.py", "added": 1, "removed": 0} for n in range(11)]
        found = review.areas(files + [{"path": "top.py", "added": 1, "removed": 0}])
        self.assertEqual(len(found), review.MAX_AREAS)
        self.assertEqual(found[-1]["name"], "other")
        self.assertEqual(sum(len(area["files"]) for area in found), 12)


class GitHubBeside(GitHubInside):
    beside = True


class AzureInside(GitHubInside):
    HOST = AZ


class AzureBeside(AzureInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
