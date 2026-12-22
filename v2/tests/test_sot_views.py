"""Repo-wide generated views in the views folder: build map, claims, ready, linked from the SoT index.\n\nThere is no todos view since 2.0.0-alpha.26; the repos page in the system notes renders repos.json.\n"""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated as gen
from test_add_show import run
from test_spec_views import FixtureRepo

from support import SOT, VIEWS

INDEX = f"{SOT}/index.md"
# The SoT index links its own rollups as siblings and the views folder from its own folder.
VIEW_LINK = "../views/"


class SotViews(FixtureRepo):
    def test_view_writes_the_three_sot_views_with_the_header(self):
        result = self.view()
        self.assertFalse((self.root / VIEWS / "todos.md").exists())
        for name in ("claims.md", "ready.md"):
            rel = f"{VIEWS}/{name}"
            self.assertIn(rel, result["wrote"])
            self.assertEqual(self.read(rel).splitlines()[0], gen.HEADER)
            self.assertFalse((self.root / SOT / name).exists(), name)
        # 2.0.0-alpha.34: the build map is written only on request (decision 16), and the index does not link it.
        self.assertNotIn(f"{VIEWS}/build-map.md", result["wrote"])
        self.assertFalse((self.root / VIEWS / "build-map.md").exists())
        index = self.read(INDEX)
        self.assertNotIn("build-map.md", index)
        for rel in ("facts.md", "decisions.md", "assumptions.md"):
            self.assertIn(f"]({rel})", index)
        for rel in ("claims.md", "ready.md", "designs.md", "features.md"):
            self.assertIn(f"]({VIEW_LINK}{rel})", index)
        self.assertNotIn("todos.md", index)
        self.assert_links_resolve()

    def assert_links_resolve(self) -> list[str]:
        links = re.findall(r"\]\(([\w./-]+\.md)\)", self.read(INDEX).split("## Notes")[0])
        for rel in links:
            self.assertTrue((self.root / SOT / rel).resolve().is_file(), rel)
        return links

    def test_before_view_the_index_links_only_views_that_exist(self):
        self.assertEqual(run(self.root, "rebuild-views").returncode, 0)
        self.assertEqual(self.assert_links_resolve(), ["facts.md", "decisions.md", "assumptions.md"])
        self.view()
        # The feature list joins the views in 2.0.0-alpha.31; the build map leaves the index in alpha.34 (it is
        # written only on request): seven links.
        self.assertEqual(len(self.assert_links_resolve()), 7)
        self.assertEqual(run(self.root, "rebuild-views").returncode, 0)  # views on: the seven stay
        self.assertEqual(len(self.assert_links_resolve()), 7)

    def test_render_index_is_a_pure_function_of_its_flag(self):
        from crav1_2.fold import empty_state  # noqa: PLC0415
        from crav1_2.views import render_index  # noqa: PLC0415

        self.assertNotIn("ready.md)", render_index(empty_state()))
        self.assertIn(f"]({VIEW_LINK}ready.md)", render_index(empty_state(), views=True))

    def test_ready_uses_breadcrumbs(self):
        self.view()
        ready = self.read(f"{VIEWS}/ready.md")
        self.assertIn("| Feed intake › feed-intake › T1 Write the runbook | ready |", ready)
        self.assertIn("| Feed intake › feed-intake › T2 Read the feed | waiting | waits on T1 |", ready)
        self.assertIn("| Feed intake › (no branch) › T3 Alert on a late feed | waiting | waits on T2 |", ready)

    def test_build_map_waves(self):
        later = self.add("branch.created", "--name", "feat/feed-alerts", "--base", "main", "--slice", self.slice,
                         "--tasks", self.t3, "--by", "walk")
        self.assertTrue(later)
        self.view()
        self.assertFalse((self.root / VIEWS / "build-map.md").exists(), "the map is written only on request")
        from crav1_2.branch_map import write_map  # noqa: PLC0415

        wrote = write_map(self.root, "feed-intake")
        self.assertEqual(wrote["wrote"], [f"{VIEWS}/build-map.md"])
        build = self.read(f"{VIEWS}/build-map.md")
        self.assertEqual(build.splitlines()[0], gen.HEADER)
        self.assertIn("- Wave 1: feat/feed-intake (T1 ready, T2 waiting)", build)
        self.assertIn("- Wave 2: feat/feed-alerts (T3 waiting) · Waits for: feat/feed-intake", build)

    def test_claims_and_todos_use_breadcrumbs(self):
        # The name is cited by the parity ledger. Since 2.0.0-alpha.26 the todo half checks that no todos view is
        # written: todos are JSONL in the project folder.
        self.add("claim.taken", "--branch", self.branch, "--tasks", self.t1, "--owner", "person A",
                 "--until", "2999-12-10T12:00:00Z", "--by", "walk")
        self.add("claim.taken", "--branch", self.branch, "--tasks", self.t2, "--owner", "person B",
                 "--until", "2001-01-01T12:00:00Z", "--by", "walk")
        todo = self.add("todo.added", "--slice", self.slice, "--text", "Ask person A about the feed",
                        "--remind", "2026-12-12", "--by", "engine")
        self.view()
        claims = self.read(f"{VIEWS}/claims.md")
        self.assertIn("- Feed intake › feed-intake › T1 Write the runbook · person A · until 2999-12-10T12:00:00Z", claims)
        self.assertNotIn("person B", claims)
        self.assertTrue(todo)
        self.assertFalse((self.root / VIEWS / "todos.md").exists())
        self.assertIn("feed-intake › T1 Write the runbook | claimed | claimed by person A until", self.read(f"{VIEWS}/ready.md"))

    def test_repos_view_is_generated_from_repos_json(self):
        from crav1_2 import repos as repos_record  # noqa: PLC0415
        from crav1_2.paths import REPOS_JSON  # noqa: PLC0415

        # No record, no page.
        self.assertNotIn(gen.REPOS_VIEW, self.view()["wrote"])
        self.assertFalse((self.root / gen.REPOS_VIEW).exists())
        entries = [{"repo": "sample-repo", "location": ".", "url": "https://example.com/sample-org/sample-repo.git",
                    "commit": "a" * 40},
                   {"repo": "sample-docs", "location": "../docs"}]
        (self.root / REPOS_JSON).write_bytes(repos_record.to_bytes(entries))
        self.assertIn(gen.REPOS_VIEW, self.view()["wrote"])
        page = self.read(gen.REPOS_VIEW)
        self.assertEqual(page.splitlines()[0], gen.HEADER)
        self.assertTrue(gen.REPOS_VIEW.startswith(f"{SOT}/system/"))
        self.assertIn("| sample-docs | ../docs |  |  |", page)
        self.assertIn("| sample-repo | . | https://example.com/sample-org/sample-repo.git | aaaaaaaaaaaa |", page)
        self.assertLess(page.index("sample-docs"), page.index("sample-repo"))
        # A second view run writes nothing; repos remove rebuilds the page from the record.
        self.assertNotIn(gen.REPOS_VIEW, self.view()["wrote"])
        out = run(self.root, "repos", "remove", "sample-docs")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("sample-docs", self.read(gen.REPOS_VIEW))
        # A hand edit is read like any other generated view: it shows up, and the rebuild restores the record.
        edited = self.read(gen.REPOS_VIEW).replace("| sample-repo |", "| renamed-by-hand |")
        (self.root / gen.REPOS_VIEW).write_text(edited, encoding="utf-8")
        from crav1_2.hand_edits import scan  # noqa: PLC0415

        self.assertIn(gen.REPOS_VIEW, scan(self.root)["files"])
        (self.root / gen.REPOS_VIEW).write_text("# Repos\n\nWritten by hand.\n", encoding="utf-8")
        self.assertIn(gen.REPOS_VIEW, self.view()["kept_authored"])


if __name__ == "__main__":
    unittest.main()
