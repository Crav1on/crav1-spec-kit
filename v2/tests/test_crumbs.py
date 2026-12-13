"""Breadcrumbs: slice › feature › item, built from ids and current labels."""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.crumbs import Crumbs, join
from crav1_2.fold import fold_events
from crav1_2.ids import new_id
from crav1_2.schema import validate_event

from support import ulid_n


def event(n: int, kind: str, **data) -> dict:
    return validate_event({"v": 1, "id": ulid_n(n), "at": f"2026-12-09T00:{n:02d}:00Z", "by": "engine",
                           "type": kind, "data": data})


class Breadcrumbs(unittest.TestCase):
    def setUp(self):
        self.slice = new_id("slice")
        self.t1, self.t2, self.t3 = new_id("task"), new_id("task"), new_id("task")
        self.branch = new_id("branch")
        self.todo = new_id("todo")
        self.events = [
            event(1, "slice.created", slice=self.slice, slug="feed-intake", label="Feed intake"),
            event(2, "task.created", task=self.t1, slice=self.slice, label="Read the feed"),
            event(3, "task.created", task=self.t2, slice=self.slice, label="Store the feed"),
            event(4, "task.created", task=self.t3, slice=self.slice, label="Write the runbook"),
            event(5, "branch.created", branch=self.branch, name="feat/feed-intake", base="main",
                  slice=self.slice, tasks=[self.t3]),
            event(6, "todo.added", todo=self.todo, slice=self.slice, text="Ask person A about the feed"),
        ]

    def crumbs(self, *more) -> Crumbs:
        return Crumbs(fold_events(self.events + list(more)))

    def test_task_with_branch(self):
        self.assertEqual(self.crumbs().task(self.t3), "Feed intake › feed-intake › T3 Write the runbook")

    def test_task_without_branch(self):
        self.assertEqual(self.crumbs().task(self.t1), "Feed intake › (no branch) › T1 Read the feed")

    def test_rename_updates_the_breadcrumb(self):
        renamed = event(7, "item.renamed", item=self.slice, label="Feed intake v2")
        self.assertEqual(self.crumbs(renamed).task(self.t3), "Feed intake v2 › feed-intake › T3 Write the runbook")

    def test_todo_and_branch(self):
        crumbs = self.crumbs()
        self.assertEqual(crumbs.todo(self.todo), "Feed intake › Ask person A about the feed")
        self.assertEqual(crumbs.branch(self.branch), "Feed intake › feed-intake › T3")

    def test_middle_levels_shorten_first(self):
        text = join(["Feed intake", "a-very-long-feature-name-for-the-feed", "T3 Write the runbook"], width=50)
        self.assertLessEqual(len(text), 50)
        first, middle, last = text.split(" › ")
        self.assertEqual(first, "Feed intake")
        self.assertEqual(last, "T3 Write the runbook")
        self.assertTrue(middle.endswith("…"))

    def test_separator_is_not_a_pipe(self):
        self.assertNotIn("|", self.crumbs().task(self.t3))


if __name__ == "__main__":
    unittest.main()
