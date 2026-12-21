"""Automatic catch-up before every push (2.0.0-alpha.28).

The push merges first, never refuses a remote that moved and never forces: the remote's copy of the branch, then
the base recorded on its branch.created (the default branch when there is no record). The event log merges by its
union rule; a conflict only in generated views is rebuilt from the merged log and committed; any other conflict
stops with the files listed and the merge left for the user. Temporary repos with a local bare remote, in both
setups; nothing reaches a network.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated as gen
from crav1_2 import ship_git
from crav1_2.paths import view_rel
from ship_support import SLUG, ShipCase, git, write
from test_add_show import run

READY = view_rel("ready.md")


class Inside(ShipCase):
    beside = False

    def push(self, *extra: str) -> dict:
        return self.ok("commit", SLUG, *extra, "and-push", "yes")

    def change(self, where, files: dict[str, str], message: str, branch: str | None = None) -> None:
        if branch:
            git(where, "switch", "-q", branch)
        write(where, files)
        git(where, "add", "-f", *files)
        git(where, "commit", "-q", "-m", message)
        git(where, "push", "-q", "origin", "HEAD")

    def first_push(self) -> None:
        write(self.code, {"src/app.py": "print('first')\n"})
        self.push("files", "src/app.py", "message", "First")

    def test_push_with_remote_ahead_catches_up_and_pushes(self):
        self.first_push()
        other = self.clone()
        self.change(other, {"src/other.py": "z = 3\n"}, "Other", f"feat/{SLUG}")
        write(self.code, {"src/app.py": "print('mine')\n"})
        out = self.push("files", "src/app.py", "message", "Mine")
        pushed = out["pushed"]
        self.assertTrue(pushed["pushed"])
        self.assertEqual(pushed["merged"], [f"origin/feat/{SLUG}"])
        self.assertIn("Merged origin/feat/", pushed["text"])
        head = git(self.code, "rev-parse", "HEAD")
        self.assertEqual(git(self.remote, "rev-parse", f"feat/{SLUG}"), head)
        self.assertEqual(len(git(self.code, "log", "-1", "--format=%P").split()), 2)  # a merge commit, no rebase
        self.assertTrue((self.code / "src" / "other.py").is_file())

    def test_real_conflict_in_src_stops_with_file_listed(self):
        self.first_push()
        other = self.clone()
        self.change(other, {"src/app.py": "print('theirs')\n"}, "Theirs", f"feat/{SLUG}")
        before = git(self.remote, "rev-parse", f"feat/{SLUG}")
        write(self.code, {"src/app.py": "print('ours')\n"})
        out = self.push("files", "src/app.py", "message", "Ours")
        stopped = out["pushed"]
        self.assertTrue(stopped["stopped"])
        self.assertFalse(stopped["pushed"])
        self.assertEqual(stopped["conflicts"], ["src/app.py"])
        self.assertIn("- src/app.py", stopped["text"])
        self.assertIn("Nothing was pushed.", stopped["text"])
        self.assertIn("left as it is", stopped["text"])
        # The merge is left for the user: in progress, the file with its markers; the remote untouched.
        self.assertTrue((self.code / ".git" / "MERGE_HEAD").is_file())
        self.assertIn("<<<<<<<", (self.code / "src" / "app.py").read_text(encoding="utf-8"))
        self.assertEqual(git(self.remote, "rev-parse", f"feat/{SLUG}"), before)

    def test_catch_up_merges_recorded_base(self):
        self.first_push()
        # A branch stacked on feat/<slug>: its record names feat/<slug> as its base, not main.
        self.ok("ship", "branch", "part-two", "from-branch", f"feat/{SLUG}", "yes")
        self.assertEqual(ship_git.catch_up_sources(self.project, self.code, self.where[1] if self.where else None,
                                                   "feat/part-two", "origin"),
                         ["origin/feat/part-two", f"origin/feat/{SLUG}"])
        other = self.clone()
        self.change(other, {"src/base.py": "b = 1\n"}, "Base moved", f"feat/{SLUG}")
        self.change(other, {"README.md": "Main moved\n"}, "Main moved", "main")
        out = self.ok("ship", "catch-up", "part-two", "yes")
        self.assertEqual(out["merged"], [f"origin/feat/{SLUG}"])
        self.assertTrue((self.code / "src" / "base.py").is_file())
        self.assertEqual((self.code / "README.md").read_text(encoding="utf-8"), "Sample\n")  # main not merged
        # No record: the default branch.
        git(self.code, "switch", "-q", "-c", "work/no-record")
        self.assertEqual(ship_git.catch_up_sources(self.project, self.code, self.where[1] if self.where else None,
                                                   "work/no-record", "origin"),
                         ["origin/work/no-record", "origin/main"])

    def test_a_dirty_tree_is_still_refused(self):
        self.first_push()
        other = self.clone()
        self.change(other, {"src/other.py": "z = 3\n"}, "Other", f"feat/{SLUG}")
        write(self.code, {"README.md": "dirty\n"})
        said = self.refused("commit", SLUG, "and-push", "yes")
        self.assertIn("not committed: README.md", said)


class Beside(Inside):
    beside = True


class ViewConflict(ShipCase):
    """The kit inside the source repo: its views live in the same repo, so a merge can conflict in them."""

    beside = False

    def test_conflicted_ready_view_is_rebuilt(self):
        out = run(self.project, "view")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue((self.project / READY).is_file())
        git(self.code, "add", "-f", READY, f"{ship_git.PROJECT_DIR}/events.jsonl")
        git(self.code, "commit", "-q", "-m", "Views on")
        ship_git.commit_command(self.project, ["and-push", "yes"])
        mine = gen.wrap("Ready: mine\n", None)
        theirs = gen.wrap("Ready: theirs\n", None)
        other = self.clone()
        git(other, "switch", "-q", f"feat/{SLUG}")
        write(other, {READY: theirs})
        git(other, "add", "-f", READY)
        git(other, "commit", "-q", "-m", "Their view")
        git(other, "push", "-q", "origin", "HEAD")
        write(self.code, {READY: mine})
        git(self.code, "add", "-f", READY)
        git(self.code, "commit", "-q", "-m", "My view")
        done = ship_git.commit_command(self.project, ["and-push", "yes"])
        self.assertTrue(done["pushed"], done["text"])
        self.assertEqual(done["merged"], [f"origin/feat/{SLUG}"])
        self.assertEqual(done["rebuilt"], [READY])
        text = (self.project / READY).read_text(encoding="utf-8")
        self.assertTrue(gen.is_generated(text))
        self.assertFalse(gen.has_conflict(text))
        self.assertNotIn("Ready: mine", text)
        self.assertNotIn("Ready: theirs", text)
        self.assertFalse((self.code / ".git" / "MERGE_HEAD").exists())
        self.assertEqual(git(self.code, "status", "--porcelain", "--", READY), "")
        self.assertEqual(git(self.remote, "rev-parse", f"feat/{SLUG}"), git(self.code, "rev-parse", "HEAD"))

    def test_a_conflicted_event_log_merges_by_union(self):
        log = f"{ship_git.PROJECT_DIR}/events.jsonl"
        (self.code / ship_git.PROJECT_DIR / ".gitattributes").unlink()  # without the attribute, git conflicts
        git(self.code, "add", "-A")
        git(self.code, "commit", "-q", "-m", "No attributes")
        ship_git.commit_command(self.project, ["and-push", "yes"])
        other = self.clone()
        git(other, "switch", "-q", f"feat/{SLUG}")
        theirs_line = '{"theirs": 1}\n'
        mine_line = '{"mine": 1}\n'
        base = (self.code / log).read_text(encoding="utf-8")
        write(other, {log: base + theirs_line})
        git(other, "commit", "-q", "-am", "Their line")
        git(other, "push", "-q", "origin", "HEAD")
        write(self.code, {log: base + mine_line})
        git(self.code, "commit", "-q", "-am", "My line")
        root = self.code
        sources = ship_git.catch_up_sources(self.project, root, None, f"feat/{SLUG}", "origin")
        done = ship_git.catch_up(self.project, root, None, f"feat/{SLUG}", "origin", sources)
        self.assertFalse(done.get("stopped"), done["text"])
        merged = (self.code / log).read_text(encoding="utf-8")
        self.assertTrue(merged.startswith(base))
        self.assertIn(mine_line, merged)
        self.assertIn(theirs_line, merged)
        self.assertIn(log, done["rebuilt"])


if __name__ == "__main__":
    unittest.main()
