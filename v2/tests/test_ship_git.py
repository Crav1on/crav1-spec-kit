"""The ship words, git side (2.0.0-alpha.22): branch, commit, push, catch-up, in both setups."""

from __future__ import annotations

import unittest

from support import remove, temp_dir

from crav1_2 import ship_git
from crav1_2.errors import EngineError
from ship_support import SLUG, ShipCase, git, new_repo, tree, write

TOOL_LINES = ("Co-authored-by: Cursor Agent <cursoragent@cursor.com>\n"
              "\U0001f916 Generated with [Claude Code](https://claude.com/claude-code)\n"
              "Co-Authored-By: Claude <noreply@anthropic.com>\n")


class Inside(ShipCase):
    beside = False

    def test_branch_is_recorded(self):
        self.assertEqual(git(self.code, "branch", "--show-current").strip(), f"feat/{SLUG}")
        made = self.of("branch.created")
        self.assertEqual(len(made), 1)
        self.assertEqual((made[0]["name"], made[0]["base"]), (f"feat/{SLUG}", "main"))
        self.assertEqual(made[0].get("repo"), "sample-code" if self.beside else None)
        self.assertEqual(len(self.of("slice.created")), 1)
        self.assertIn("already exists", self.refused("ship", "branch", SLUG, "yes"))
        # from-branch (2.0.0-alpha.28): a branch stacked on another work branch records that branch as its base.
        stacked = self.ok("ship", "branch", "stacked-part", "from-branch", f"feat/{SLUG}", "yes")
        self.assertEqual((stacked["branch"], stacked["base"]), ("feat/stacked-part", f"feat/{SLUG}"))
        self.assertEqual(self.of("branch.created")[-1]["base"], f"feat/{SLUG}")
        self.assertIn("not a branch name", self.refused("ship", "branch", "other", "from-branch", "a..b"))

    def test_commit_stages_only_the_named_files(self):
        write(self.code, {"src/app.py": "print('one')\n", "README.md": "Changed\n", "src/new.py": "x = 1\n",
                          "src/staged.py": "y = 2\n"})
        git(self.code, "add", "src/staged.py")
        out = self.ok("commit", SLUG, "files", "src/app.py", "src/new.py", "message", "Add the import",
                      "yes")
        self.assertTrue(out["wrote"])
        files = git(self.code, "show", "--name-only", "--format=", out["commit"]).split()
        self.assertEqual(sorted(files), ["src/app.py", "src/new.py"])
        status = git(self.code, "status", "--porcelain")
        self.assertIn(" M README.md", status)
        self.assertIn("A  src/staged.py", status)
        self.assertEqual(git(self.code, "log", "-1", "--format=%an <%ae>", out["commit"]).strip(),
                         "tester <tester@example.test>")
        recorded = self.of("commit.created")
        self.assertEqual(len(recorded), 1)
        self.assertEqual(recorded[0]["commit"], out["commit"][:12])
        self.assertEqual(recorded[0]["branch"], f"feat/{SLUG}")
        if not self.beside:
            self.assertTrue(out["record_commit"])
            self.assertEqual(git(self.code, "status", "--porcelain", "--", ".").count("events.jsonl"), 0)
        self.assertTrue(out["ending"].startswith("Run next:"))
        self.assertIn("commit and-push", out["ending"])
        self.assertIn("no change", self.refused("commit", SLUG, "files", "src/app.py", "message", "Again",
                                                 "yes"))

    def test_trailers_are_stripped_and_a_person_stays(self):
        write(self.code, {"src/app.py": "print('two')\n"})
        message = "Add the import\n\nWhy it is needed.\n\n" + TOOL_LINES + "Co-authored-by: person A <person.a@example.com>"
        out = self.ok("commit", SLUG, "files", "src/app.py", "message", message, "item", "AB#52", "yes")
        body = git(self.code, "log", "-1", "--format=%B", out["commit"])
        self.assertNotIn("cursoragent", body)
        self.assertNotIn("Generated with", body)
        self.assertNotIn("anthropic", body)
        self.assertIn("Co-authored-by: person A <person.a@example.com>", body)
        self.assertEqual(body.strip().splitlines()[-1], "AB#52")

    def test_refusals(self):
        write(self.code, {"src/app.py": "print('three')\n"})
        self.assertIn("outside", self.refused("commit", SLUG, "files", "../x.py", "message", "M", "yes"))
        self.assertIn("folder", self.refused("commit", SLUG, "files", "src", "message", "M", "yes"))
        self.assertIn("message", self.refused("commit", SLUG, "files", "src/app.py", "yes"))
        git(self.code, "switch", "-q", "main")
        self.assertIn("base branch", self.refused("commit", SLUG, "files", "src/app.py", "message", "M",
                                                  "yes"))
        self.assertIn("base branch", self.refused("commit", SLUG, "and-push", "yes"))
        git(self.code, "switch", "-q", "--detach", "HEAD")
        self.assertIn("detached", self.refused("commit", SLUG, "files", "src/app.py", "message", "M", "yes"))
        self.assertEqual(self.of("commit.created"), [])

    def test_the_base_is_picked_and_stated_not_asked(self):
        shown = self.ok("ship", "branch", "other-slice")
        self.assertTrue(shown["text"].startswith("Using main as the base: the default branch of origin. Would make"))
        self.assertNotIn("Card:", shown["text"])
        made = self.ok("ship", "branch", "other-slice", "yes")
        self.assertTrue(made["text"].startswith("Using main as the base: "))
        self.assertEqual(made["base"], "main")
        stacked = self.ok("ship", "branch", "stacked-part", "from-branch", f"feat/{SLUG}")
        self.assertNotIn("Using ", stacked["text"])  # a named branch is not a default

    def test_previews_write_nothing(self):
        write(self.code, {"src/app.py": "print('four')\n"})
        before_tree, before_log = tree(self.code), self.log_bytes()
        head = git(self.code, "rev-parse", "HEAD")
        for words in (("commit", SLUG, "files", "src/app.py", "message", "M"), ("commit", SLUG, "and-push"),
                      ("ship", "branch", "other-slice")):
            out = self.ok(*words)
            self.assertFalse(out["wrote"])
            self.assertIn("Wrote nothing", out["text"])
        self.assertEqual(tree(self.code), before_tree)
        self.assertEqual(self.log_bytes(), before_log)
        self.assertEqual(git(self.code, "rev-parse", "HEAD"), head)
        self.assertEqual(git(self.remote, "branch", "--list", f"feat/{SLUG}").strip(), "")
        self.ok("commit", SLUG, "files", "src/app.py", "message", "M", "yes")
        before_tree, before_log = tree(self.code), self.log_bytes()
        out = self.ok("ship", "catch-up", SLUG)
        self.assertFalse(out["wrote"])
        self.assertEqual((tree(self.code), self.log_bytes()), (before_tree, before_log))

    def test_push_sets_the_upstream_and_catches_up_a_remote_ahead(self):
        write(self.code, {"src/app.py": "print('five')\n"})
        self.ok("commit", SLUG, "files", "src/app.py", "message", "Five", "yes")
        preview = self.ok("commit", SLUG, "and-push")
        self.assertTrue(preview["first"])
        out = self.ok("commit", SLUG, "and-push", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(git(self.code, "rev-parse", "--abbrev-ref", "@{u}").strip(), f"origin/feat/{SLUG}")
        self.assertEqual(git(self.remote, "rev-parse", f"feat/{SLUG}"), git(self.code, "rev-parse", "HEAD"))
        self.assertIn("pr", out["ending"])
        other = self.clone()
        git(other, "switch", "-q", f"feat/{SLUG}")
        write(other, {"src/other.py": "z = 3\n"})
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "Other")
        git(other, "push", "-q", "origin", f"feat/{SLUG}")
        write(self.code, {"src/app.py": "print('six')\n"})
        self.ok("commit", SLUG, "files", "src/app.py", "message", "Six", "yes")
        # 2.0.0-alpha.28: the push catches up first (merges the remote's copy of the branch in), then pushes.
        preview = self.ok("commit", SLUG, "and-push")
        self.assertTrue(preview["behind"])
        self.assertIn("Would catch up first", preview["text"])
        pushed = self.ok("commit", SLUG, "and-push", "yes")
        self.assertIn(f"origin/feat/{SLUG}", pushed["merged"])
        self.assertTrue(pushed["pushed"])
        self.assertEqual(git(self.remote, "rev-parse", f"feat/{SLUG}"), git(self.code, "rev-parse", "HEAD"))

    def test_catch_up_merges_and_stops_on_a_conflict(self):
        write(self.code, {"src/app.py": "print('mine')\n"})
        self.ok("commit", SLUG, "files", "src/app.py", "message", "Mine", "yes")
        other = self.clone()
        write(other, {"README.md": "Base moved\n"})
        git(other, "commit", "-q", "-am", "Base moved")
        git(other, "push", "-q", "origin", "main")
        write(self.code, {"README.md": "dirty\n"})
        self.assertIn("not committed", self.refused("ship", "catch-up", SLUG, "yes"))
        git(self.code, "checkout", "--", "README.md")
        out = self.ok("ship", "catch-up", SLUG, "yes")
        self.assertEqual(out["merged"], ["origin/main"])
        parents = git(self.code, "log", "-1", "--format=%P").split()
        self.assertEqual(len(parents), 2)
        self.assertEqual((self.code / "README.md").read_text(encoding="utf-8"), "Base moved\n")
        write(other, {"src/app.py": "print('theirs')\n"})
        git(other, "commit", "-q", "-am", "Theirs")
        git(other, "push", "-q", "origin", "main")
        out = self.ok("ship", "catch-up", SLUG, "yes")
        self.assertTrue(out["stopped"])
        self.assertEqual(out["conflicts"], ["src/app.py"])
        self.assertIn("- src/app.py", out["text"])
        self.assertIn("<<<<<<<", (self.code / "src/app.py").read_text(encoding="utf-8"))


class Beside(Inside):
    beside = True

    def test_the_kit_repo_is_untouched_by_the_code_commit(self):
        kit_head = git(self.project, "rev-parse", "HEAD")
        write(self.code, {"src/app.py": "print('beside')\n"})
        out = self.ok("commit", SLUG, "files", "src/app.py", "message", "Beside", "yes")
        self.assertIsNone(out["record_commit"])
        self.assertEqual(git(self.project, "rev-parse", "HEAD"), kit_head)
        self.assertEqual(self.of("commit.created")[0]["commit"], out["commit"][:12])
        # A name that is not in the SoT repos.json, said with the project path last.
        stderr = self.refused_in("commit", SLUG, "and-push", "repo", "unknown-repo", "repo", str(self.project))
        self.assertIn("no repo unknown-repo", stderr)

    def refused_in(self, *args: str) -> str:
        from test_add_show import run  # noqa: PLC0415

        out = run(self.tmp, *args)
        self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
        return out.stderr


class Pieces(unittest.TestCase):
    def test_clean_message(self):
        text, dropped = ship_git.clean_message("Subject\n\nBody\n\n" + TOOL_LINES + "Signed-off-by: person A <a@example.com>")
        self.assertEqual(text, "Subject\n\nBody\n\nSigned-off-by: person A <a@example.com>")
        self.assertEqual(len(dropped), 3)

    def test_mention_follows_the_remote(self):
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        new_repo(root)
        git(root, "remote", "add", "origin", "https://github.com/sample-org/sample-repo.git")
        self.assertEqual(ship_git.mention(root, "52"), "AB#52")
        git(root, "remote", "set-url", "origin", "https://dev.azure.com/sample-org/sample-project/_git/sample-repo")
        self.assertEqual(ship_git.mention(root, "52"), "#52")
        self.assertEqual(ship_git.mention(root, "AB#7"), "AB#7")
        with self.assertRaises(EngineError):
            ship_git.mention(root, "abc")

    def test_git_refuses_force_and_rewrites(self):
        for args in (("push", "--force"), ("push", "-f"), ("commit", "--amend"), ("commit", "--no-verify"),
                     ("rebase", "main"), ("branch", "-D", "x"), ("reset", "--hard")):
            with self.subTest(args=args):
                with self.assertRaises(EngineError):
                    ship_git.git(temp_dir(), *args)


if __name__ == "__main__":
    unittest.main()
