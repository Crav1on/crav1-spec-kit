"""Repo-wide generated views under sot/: build map, claims, todos, ready, linked from the index."""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated as gen
from test_add_show import run
from test_spec_views import FixtureRepo


class SotViews(FixtureRepo):
    def test_view_writes_the_four_sot_views_with_the_header(self):
        result = self.view()
        for rel in ("sot/build-map.md", "sot/claims.md", "sot/todos.md", "sot/ready.md"):
            self.assertIn(rel, result["wrote"])
            self.assertEqual(self.read(rel).splitlines()[0], gen.HEADER)
        index = self.read("sot/index.md")
        for rel in ("facts.md", "decisions.md", "assumptions.md", "build-map.md", "claims.md", "todos.md", "ready.md",
                    "designs.md"):
            self.assertIn(f"]({rel})", index)
        self.assert_links_resolve()

    def assert_links_resolve(self) -> list[str]:
        links = re.findall(r"\]\(([\w.-]+\.md)\)", self.read("sot/index.md").split("## Notes")[0])
        for rel in links:
            self.assertTrue((self.root / "sot" / rel).is_file(), rel)
        return links

    def test_before_view_the_index_links_only_views_that_exist(self):
        self.assertEqual(run(self.root, "rebuild-views").returncode, 0)
        self.assertEqual(self.assert_links_resolve(), ["facts.md", "decisions.md", "assumptions.md"])
        self.view()
        self.assertEqual(len(self.assert_links_resolve()), 8)
        self.assertEqual(run(self.root, "rebuild-views").returncode, 0)  # views on: the eight stay
        self.assertEqual(len(self.assert_links_resolve()), 8)

    def test_render_index_is_a_pure_function_of_its_flag(self):
        from crav1_2.fold import empty_state  # noqa: PLC0415
        from crav1_2.views import render_index  # noqa: PLC0415

        self.assertNotIn("](ready.md)", render_index(empty_state()))
        self.assertIn("](ready.md)", render_index(empty_state(), views=True))

    def test_ready_uses_breadcrumbs(self):
        self.view()
        ready = self.read("sot/ready.md")
        self.assertIn("| Feed intake › feed-intake › T1 Write the runbook | ready |", ready)
        self.assertIn("| Feed intake › feed-intake › T2 Read the feed | waiting | waits on T1 |", ready)
        self.assertIn("| Feed intake › (no branch) › T3 Alert on a late feed | waiting | waits on T2 |", ready)

    def test_build_map_waves(self):
        later = self.add("branch.created", "--name", "feat/feed-alerts", "--base", "main", "--slice", self.slice,
                         "--tasks", self.t3, "--by", "walk")
        self.assertTrue(later)
        self.view()
        build = self.read("sot/build-map.md")
        self.assertIn("- Wave 1: feat/feed-intake (T1, T2)", build)
        self.assertIn("- Wave 2: feat/feed-alerts (T3) · Waits for: feat/feed-intake", build)

    def test_claims_and_todos_use_breadcrumbs(self):
        self.add("claim.taken", "--branch", self.branch, "--tasks", self.t1, "--owner", "person A",
                 "--until", "2999-12-10T12:00:00Z", "--by", "walk")
        self.add("claim.taken", "--branch", self.branch, "--tasks", self.t2, "--owner", "person B",
                 "--until", "2001-01-01T12:00:00Z", "--by", "walk")
        todo = self.add("todo.added", "--slice", self.slice, "--text", "Ask person A about the feed",
                        "--remind", "2026-12-12", "--by", "engine")
        self.view()
        claims = self.read("sot/claims.md")
        self.assertIn("- Feed intake › feed-intake › T1 Write the runbook · person A · until 2999-12-10T12:00:00Z", claims)
        self.assertNotIn("person B", claims)
        todos = self.read("sot/todos.md")
        self.assertIn(f"- [ ] Feed intake › Ask person A about the feed · remind 2026-12-12 <!-- {todo} -->", todos)
        self.assertIn("feed-intake › T1 Write the runbook | claimed | person A until", self.read("sot/ready.md"))


if __name__ == "__main__":
    unittest.main()
