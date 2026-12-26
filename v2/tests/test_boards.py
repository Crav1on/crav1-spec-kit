"""Azure Boards sync (2.0.0-alpha.45, C119 to C123; A11 D8; settled decisions 33, 34 and 58).

Part 1: a work item id is an event, ``workitem.linked``, and the spec's ``work-item.md`` is its generated view. The
commit mention reads that view, unchanged at its call site. Every remote is a local bare repo or a sample address
that is never reached; every host call is replayed from ``host_fixtures/``. Synthetic data only.
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import boards, host_read, names, settings
from crav1_2 import generated as gen
from crav1_2 import hand_edits, ship_git
from crav1_2 import repos as repos_record
from crav1_2.errors import EngineError, SchemaError
from crav1_2.paths import PROJECT_DIR, REPOS_JSON, SETTINGS, spec_rel
from crav1_2.repo import append_events, by_user, show_state
from host_replay import replay_many
from ship_support import SLUG, ShipCase, commit_all, git, new_repo
from test_add_show import run

AZURE_REMOTE = "https://dev.azure.com/sample-org/sample-project/_git/sample-repo"
LOGIN = "person-a@example.com"
SPEC = "gateway-failover"
SPEC_TEXT = """# Gateway failover

## Problem

- The gateway stops when its region goes down.

## Goals

- The gateway fails over to the standby region.

## Acceptance checks

- A request during a failover is answered within one minute.
"""
WHERE = [("azure-boards-area-list", "two-teams"), ("azure-boards-iteration-list", "two-sprints")]


def kept(root) -> dict:
    """Every file outside .git and the state cache, for the read-only checks."""
    return {rel: data for rel, data in support.snapshot(root).items()
            if not rel.startswith(".git/") and rel != f"{PROJECT_DIR}/snapshot.json"}


class BoardsCase(unittest.TestCase):
    """A kit project with one 2.0 spec and a client repo record on Azure DevOps. ``beside``: the kit in its own repo.
    Host calls run in-process, answered from the fixtures."""

    beside = False

    def setUp(self):
        self.tmp = support.temp_dir()
        self.addCleanup(lambda: support.remove(self.tmp))
        self.project = self.tmp / ("kit" if self.beside else "work")
        new_repo(self.project)
        done = run(self.project, "init")
        self.assertEqual(done.returncode, 0, done.stderr)
        entry = {"repo": "sample-repo", "location": "../code" if self.beside else ".", "url": AZURE_REMOTE}
        if self.beside:
            new_repo(self.tmp / "code")
        (self.project / REPOS_JSON).write_bytes(repos_record.to_bytes([entry]))
        self.slice = support.make_2_0_spec(self.project, SPEC, SPEC_TEXT)
        commit_all(self.project, "sample spec")

    def boards(self, pairs, *words: str):
        with replay_many(list(pairs)) as fake:
            out = boards.boards_word(self.project, list(words))
        return out, fake

    def events(self, kind: str | None = None) -> list[dict]:
        text = (self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
        return [row for row in rows if kind is None or row["type"] == kind]


class WhereAndSuggest(BoardsCase):
    def test_where_reads_only(self):
        before = kept(self.project)
        out, fake = self.boards(WHERE, "where")
        self.assertFalse(out["wrote"])
        self.assertEqual(out["board"], {"org": "sample-org", "project": "sample-project", "repo": "sample-repo"})
        self.assertEqual(out["areas"], ["sample-project", "sample-project\\Team A", "sample-project\\Team B"])
        self.assertEqual(out["iterations"], ["sample-project", "sample-project\\Sprint 1", "sample-project\\Sprint 2"])
        self.assertEqual([call[:5] for call in fake.hosts],
                         [["az", "boards", "area", "project", "list"], ["az", "boards", "iteration", "project", "list"]])
        self.assertTrue(all(any(tuple(call[:len(prefix)]) == prefix for prefix in host_read.READ_ONLY)
                            for call in fake.hosts))
        self.assertEqual(kept(self.project), before)
        self.assertIn("Read only. Wrote nothing.", out["text"])
        self.assertIn("sync-boards pick-where", out["ending"])
        # A write is never a read.
        with self.assertRaises(EngineError):
            host_read.run_read_only(["az", "boards", "work-item", "create", "--title", "x"], cwd=self.project,
                                    timeout=1)
        # A pick is checked against the board, previewed, then recorded on yes in the shared settings.
        with self.assertRaises(EngineError) as caught:
            self.boards(WHERE, "where", "area", "sample-project\\Team C", "yes")
        self.assertIn("is not an area", str(caught.exception))
        preview, _fake = self.boards(WHERE, "where", "area", "sample-project\\Team A", "iteration",
                                     "sample-project\\Sprint 2")
        self.assertFalse(preview["wrote"])
        self.assertEqual(kept(self.project), before)
        done, _fake = self.boards(WHERE, "where", "area", "sample-project\\Team A", "iteration",
                                  "sample-project\\Sprint 2", "yes")
        self.assertEqual(done["wrote"], [SETTINGS])
        self.assertEqual(settings.read(self.project)["boards"],
                         {"area": "sample-project\\Team A", "iteration": "sample-project\\Sprint 2"})
        self.assertEqual(self.events("workitem.linked"), [])
        # An unknown key under boards is refused, as every settings key is.
        self.assertIn("boards", settings.problem(json.dumps({"boards": {"team": "Team A"}})))

    def test_task_type_and_done_state_recorded_once_per_project(self):
        # C126: the work item type a task becomes and that type's done state are recorded together, once.
        before = kept(self.project)
        preview, _fake = self.boards(WHERE, "where", "child-type", "Product Backlog Item")
        self.assertFalse(preview["wrote"])
        self.assertIn("done-state Done", preview["text"])
        self.assertEqual(kept(self.project), before)
        done, _fake = self.boards(WHERE, "where", "child-type", "Product Backlog Item", "yes")
        self.assertEqual(done["wrote"], [SETTINGS])
        self.assertEqual(settings.read(self.project)["boards"],
                         {"child_type": "Product Backlog Item", "done_state": "Done"})
        self.assertEqual(boards.chosen(self.project)["done_state"], "Done")
        # The same pick again writes nothing: the lines are there once per project.
        once = kept(self.project)
        again, _fake = self.boards(WHERE, "where", "child-type", "Product Backlog Item", "yes")
        self.assertFalse(again["wrote"])
        self.assertIn("Already recorded", again["text"])
        self.assertEqual(kept(self.project), once)
        # A type whose done state is not known needs it said; a done state alone is refused.
        with self.assertRaises(EngineError):
            self.boards(WHERE, "where", "child-type", "Bug", "yes")
        with self.assertRaises(EngineError):
            self.boards(WHERE, "where", "done-state", "Closed", "yes")
        custom, _fake = self.boards(WHERE, "where", "child-type", "Bug", "done-state", "Resolved", "yes")
        self.assertEqual(custom["wrote"], [SETTINGS])
        self.assertEqual(settings.read(self.project)["boards"], {"child_type": "Bug", "done_state": "Resolved"})
        # The default type has its done state without a write.
        self.assertEqual(boards.DONE_STATES[boards.DEFAULT_CHILD], "Closed")

    def test_suggest_lists_features_read_only(self):
        before = kept(self.project)
        out, fake = self.boards([("azure-boards-query", "same-title")], "suggest")
        self.assertFalse(out["wrote"])
        [row] = out["features"]
        self.assertEqual((row["slug"], row["title"], row["linked"], row["same_title"], row["problems"]),
                         (SPEC, "The Gateway failover feature", None, [77], []))
        self.assertIn("makes a new one", out["text"])
        self.assertEqual([call[:3] for call in fake.hosts], [["az", "boards", "query"]])
        self.assertEqual(kept(self.project), before)
        # The candidate is the spec's plain export text: it says feature and names nothing of the kit.
        text = boards.feature_text(self.project, SPEC)
        self.assertIn("The gateway fails over to the standby region.", text["text"])
        self.assertIn("<li>The gateway fails over to the standby region.</li>", text["html"])
        # A linked spec shows the item the board holds now; a push would update it.
        append_events(self.project, [linked(self.slice, 52)])
        out, fake = self.boards([("azure-boards-query", "linked"), ("azure-boards-work-item-show", "feature")],
                                "suggest", SPEC)
        self.assertEqual(out["features"][0]["linked"], 52)
        self.assertEqual(out["features"][0]["board"], {"title": "The Gateway failover feature", "state": "Active"})
        self.assertIn("on the board as 52 (Active): a push updates it", out["text"])
        self.assertEqual([call[:4] for call in fake.hosts],
                         [["az", "boards", "query", "--wiql"], ["az", "boards", "work-item", "show"]])
        self.assertIn(f"sync-boards {SPEC}", out["ending"])


class WhereBeside(WhereAndSuggest):
    beside = True


SIGNED_IN = ("azure-account-user", "person-a")
FIRST_PUSH = [SIGNED_IN, ("azure-boards-work-item-create", "feature"), ("azure-boards-work-item-create", "child"),
              ("azure-boards-relation-add", "parent")]
SECOND_PUSH = [SIGNED_IN, ("azure-boards-work-item-update", "feature"),
               ("azure-boards-work-item-update", "child-under-feature")]
TASK = "Write the failover runbook"


def sent_texts(calls: list[list[str]]) -> list[str]:
    """Every title and description an az boards write sent."""
    out = []
    for call in calls:
        if call[:2] == ["az", "boards"] and call[3:4] in (["create"], ["update"]):
            out += [call[call.index(flag) + 1] for flag in ("--title", "--description") if flag in call]
    return out


class WithTask(BoardsCase):
    def setUp(self):
        super().setUp()
        done = run(self.project, "task-add", SPEC, TASK, "yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.task = next(iter(show_state(self.project)["tasks"]))


class Push(WithTask):
    def writes(self, fake) -> list[list[str]]:
        return [call for call in fake.hosts if call[:2] == ["az", "boards"]]

    def test_first_push_creates_features_once(self):
        out, fake = self.boards(FIRST_PUSH, "push", SPEC, "with-tasks", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual([call[:4] for call in self.writes(fake)],
                         [["az", "boards", "work-item", "create"], ["az", "boards", "work-item", "create"],
                          ["az", "boards", "work-item", "relation"]])
        feature, child, relation = self.writes(fake)
        self.assertEqual(feature[feature.index("--type") + 1], "Feature")
        self.assertEqual(child[child.index("--type") + 1], "User Story")
        self.assertEqual(relation[relation.index("--target-id") + 1], "52")
        links = [event["data"] for event in self.events("workitem.linked")]
        self.assertEqual(links, [
            {"slice": self.slice, "workitem": 52, "host": "azure", "kind": "feature", "login": LOGIN},
            {"slice": self.slice, "task": self.task, "workitem": 53, "host": "azure", "kind": "child", "login": LOGIN}])
        self.assertTrue(all(event["for"] == "tester" for event in self.events("workitem.linked")))
        self.assertIn("Created feature 52: The Gateway failover feature.", out["text"])
        # The view and the commit mention read the link.
        self.assertEqual(run(self.project, "view").returncode, 0)
        self.assertEqual(ship_git.work_item(self.project, SPEC), "52")
        self.assertIn("sync-boards gateway-failover pull-changes", out["ending"])

    def test_second_push_updates_never_duplicates(self):
        self.boards(FIRST_PUSH, "push", SPEC, "with-tasks", "yes")
        before = self.events("workitem.linked")
        preview, fake = self.boards([SIGNED_IN], "push", SPEC, "with-tasks")
        self.assertIn("Update feature 52: The Gateway failover feature", preview["text"])
        self.assertIn("Update child item 53 under it: Write the failover runbook", preview["text"])
        self.assertEqual(fake.hosts, [])
        out, fake = self.boards(SECOND_PUSH, "push", SPEC, "with-tasks", "yes")
        self.assertEqual([call[:4] for call in self.writes(fake)],
                         [["az", "boards", "work-item", "update"], ["az", "boards", "work-item", "update"]])
        self.assertEqual([call[call.index("--id") + 1] for call in self.writes(fake)], ["52", "53"])
        self.assertNotIn("create", [call[3] for call in self.writes(fake)])
        self.assertEqual(self.events("workitem.linked"), before)
        self.assertIn("Updated feature 52", out["text"])
        # A push without with-tasks touches only the feature.
        out, fake = self.boards([SIGNED_IN, ("azure-boards-work-item-update", "feature")], "push", SPEC, "yes")
        self.assertEqual(len(self.writes(fake)), 1)

    # 2.0.0-alpha.47 (rollup 3.12): an update sends only what the kit owns; a moved item is never moved back.
    def test_update_leaves_unchanged_area_and_iteration(self):
        self.boards(WHERE, "where", "area", "sample-project\\Team A", "iteration", "sample-project\\Sprint 2", "yes")
        out, fake = self.boards(FIRST_PUSH, "push", SPEC, "with-tasks", "yes")
        creates = [call for call in self.writes(fake) if call[3] == "create"]
        self.assertEqual(len(creates), 2)
        for call in creates:
            self.assertEqual(call[call.index("--area") + 1], "sample-project\\Team A")
            self.assertEqual(call[call.index("--iteration") + 1], "sample-project\\Sprint 2")
        out, fake = self.boards(SECOND_PUSH, "push", SPEC, "with-tasks", "yes")
        updates = [call for call in self.writes(fake) if call[3] == "update"]
        self.assertEqual(len(updates), 2)
        for call in updates:
            self.assertNotIn("--area", call)
            self.assertNotIn("--iteration", call)
            self.assertIn("--title", call)
        self.assertIn("Updated feature 52", out["text"])

    def test_failed_parent_link_retried_on_next_push(self):
        first = [SIGNED_IN, ("azure-boards-work-item-create", "feature"), ("azure-boards-work-item-create", "child")]
        out, fake = self.boards(first, "push", SPEC, "with-tasks", "yes")  # no answer for the relation: it fails
        self.assertIn("Created child item 53", out["text"])
        self.assertIn("It is not under its feature yet", out["text"])
        self.assertIn("the next push tries again", out["text"])
        # The next push reads no parent on the child's update, so it tries the parent link again, parent only.
        again = [SIGNED_IN, ("azure-boards-work-item-update", "feature"), ("azure-boards-work-item-update", "child"),
                 ("azure-boards-relation-add", "parent")]
        out, fake = self.boards(again, "push", SPEC, "with-tasks", "yes")
        relations = [call for call in self.writes(fake) if call[3] == "relation"]
        self.assertEqual(len(relations), 1)
        relation = relations[0]
        self.assertEqual((relation[relation.index("--id") + 1], relation[relation.index("--relation-type") + 1],
                          relation[relation.index("--target-id") + 1]), ("53", "parent", "52"))
        self.assertIn("so it was put under feature 52 now", out["text"])
        # Once it is under its feature, a push sends no relation.
        out, fake = self.boards(SECOND_PUSH, "push", SPEC, "with-tasks", "yes")
        self.assertEqual([call for call in self.writes(fake) if call[3] == "relation"], [])
        self.assertEqual(len(self.events("workitem.linked")), 2)

    def test_pushed_text_has_no_kit_words(self):
        from crav1_2 import review_post  # noqa: PLC0415

        spec = self.project / spec_rel(SPEC)
        spec.write_text(spec.read_text(encoding="utf-8").replace(
            "## Acceptance checks", "- Each task handover names the slice and T1 in crav1/specs.\n\n"
            "## Acceptance checks"), encoding="utf-8")
        out, fake = self.boards(FIRST_PUSH, "push", SPEC, "with-tasks", "yes")
        texts = sent_texts(fake.hosts)
        self.assertEqual(len(texts), 4)
        for text in texts:
            with self.subTest(text=text[:40]):
                self.assertEqual(review_post.plain_problems(text), [])
                for needle in ("T1", "task_", "slice_", "crav1/", "verify", "workitem.linked", "handover"):
                    self.assertNotIn(needle, text)
        self.assertTrue(any("feature" in text for text in texts[:2]))
        self.assertNotIn(self.events("workitem.linked")[0]["id"], " ".join(texts))
        # A task whose label names the kit is refused before anything is sent.
        done = run(self.project, "task-add", SPEC, "Update the spec parser", "yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        with self.assertRaises(EngineError) as caught:
            self.boards(SECOND_PUSH, "push", SPEC, "with-tasks", "yes")
        self.assertIn("not plain yet", str(caught.exception))
        self.assertIn("Nothing was sent.", str(caught.exception))

    def test_push_refused_without_yes(self):
        before = kept(self.project)
        out, fake = self.boards(FIRST_PUSH, "push", SPEC, "with-tasks")
        self.assertFalse(out["wrote"])
        self.assertEqual(fake.hosts, [])  # a preview asks nothing of the board
        self.assertEqual(kept(self.project), before)
        self.assertIn("Nothing was sent. Wrote nothing.", out["text"])
        self.assertIn("Create a feature: The Gateway failover feature", out["text"])
        self.assertIn(f"sync-boards {SPEC} with-tasks yes", out["ending"])
        # Not signed in: refused at the yes, nothing sent.
        with self.assertRaises(EngineError) as caught:
            self.boards([("azure-account-user", "not-signed-in")], "push", SPEC, "yes")
        self.assertIn("Nothing was sent.", str(caught.exception))
        self.assertEqual(self.events("workitem.linked"), [])
        # Only the create, the update and a parent relation are written to the board.
        from crav1_2 import host_write  # noqa: PLC0415

        for cmd in (["az", "boards", "work-item", "delete", "--id", "52"],
                    ["az", "boards", "area", "project", "create", "--name", "Team C"],
                    ["az", "boards", "work-item", "relation", "add", "--id", "53", "--relation-type", "related",
                     "--target-id", "52"],
                    ["az", "boards", "query", "--wiql", "SELECT [System.Id] FROM WorkItems"]):
            with self.subTest(cmd=cmd[2:4]), self.assertRaises(EngineError):
                host_write.check_command(cmd)
        host_write.check_command(["az", "boards", "work-item", "update", "--id", "52", "--title", "x"])


class PushBeside(Push):
    beside = True


PULL = [("azure-boards-work-item-show", "feature-changed"), ("azure-boards-comments", "one"),
        ("azure-boards-work-item-show", "child-closed")]


class Pull(WithTask):
    def setUp(self):
        super().setUp()
        append_events(self.project, [linked(self.slice, 52), linked(self.slice, 53, task=self.task)])
        commit_all(self.project, "linked")

    def notes(self) -> list[dict]:
        return self.events("note.added")

    def test_pull_commenters_neutral_with_policy_on(self):
        # 2.0.0-alpha.47 (rollup 3.12): commenter names go through the data policy; with it on (the default) the
        # comment is kept and its author is the people on the board.
        self.assertTrue(settings.data_policy_on(self.project))
        out, _fake = self.boards(PULL, "pull", SPEC, "yes")
        page = (self.project / support.SOT / out["note_id"] / "note.md").read_text(encoding="utf-8")
        copy = (self.project / support.SOT / out["note_id"] / f"azure-boards-{SPEC}.md").read_text(encoding="utf-8")
        self.assertIn("Can the failover also cover the second standby region?", page)
        for text in (page, copy, out["text"]):
            self.assertNotIn("person B", text)
        self.assertIn(f"Comment by {boards.WHO}:", copy)
        # With the policy off, the board's display name is kept as the board shows it.
        settings_off = run(self.project, "settings", "data-policy", "off", "yes")
        self.assertEqual(settings_off.returncode, 0, settings_off.stderr)
        with replay_many([("azure-boards-comments", "one")]):
            found = boards.comments(self.project, boards.place(self.project, None), 52)
        self.assertEqual([row["who"] for row in found], ["person B"])

    def test_pull_comes_in_as_one_note(self):
        before = len(self.events())
        preview, _fake = self.boards(PULL, "pull", SPEC)
        self.assertFalse(preview["wrote"])
        self.assertEqual(len(self.events()), before)
        self.assertIn("as one from-document note", preview["text"])
        self.assertIn(f"sync-boards {SPEC} pull-changes yes", preview["ending"])
        out, _fake = self.boards(PULL, "pull", SPEC, "yes")
        self.assertTrue(out["wrote"])
        [note] = self.notes()
        self.assertEqual(note["data"]["kinds"], ["document"])
        self.assertEqual(note["data"]["note"], out["note_id"])
        folder = self.project / support.SOT / out["note_id"]
        copies = sorted(path.name for path in folder.iterdir())
        self.assertIn("note.md", copies)
        self.assertEqual([name for name in copies if name != "note.md"], [f"azure-boards-{SPEC}.md"])
        self.assertFalse((folder / "originals").exists())
        page = (folder / "note.md").read_text(encoding="utf-8")
        for line in ("Failover must finish within one minute.",
                     "Can the failover also cover the second standby region?",
                     "The feature's title on the board is now: The Gateway failover feature, two regions",
                     f"The child item {TASK} is Closed on the board."):
            self.assertIn(line, page)
        # What the kit sent is not captured again.
        self.assertNotIn("> The gateway fails over to the standby region.", page)

    def test_pull_offers_link_notes_never_edits_spec(self):
        spec = (self.project / spec_rel(SPEC)).read_bytes()
        out, fake = self.boards(PULL, "pull", SPEC, "yes")
        self.assertIn(f"`{names.COMMAND_PREFIX}spec link-notes {SPEC}`", out["ending"])
        self.assertIn("No spec or task was edited", out["text"])
        self.assertEqual((self.project / spec_rel(SPEC)).read_bytes(), spec)
        # Reads only on the board: two shows and the comments, GET.
        self.assertEqual([call[:4] for call in fake.hosts],
                         [["az", "boards", "work-item", "show"], ["az", "devops", "invoke", "--area"],
                          ["az", "boards", "work-item", "show"]])
        invoke = fake.hosts[1]
        self.assertEqual(invoke[invoke.index("--http-method") + 1], "GET")
        # The pull appends the note's capture events only: no rename, no task change, no new link.
        for kind in ("item.renamed", "task.changed", "task.ticked"):
            self.assertEqual(self.events(kind), [], kind)
        self.assertEqual(len(self.events("workitem.linked")), 2)

    def test_pull_never_ticks(self):
        out, _fake = self.boards(PULL, "pull", SPEC, "yes")
        self.assertIn(f"child item 53 ({TASK}) is Closed on the board. The task stays as it is here: only verify "
                      "ticks a task.", out["text"])
        self.assertEqual(self.events("task.ticked"), [])
        self.assertFalse(show_state(self.project)["tasks"][self.task]["done"])
        # Nothing new on the board (the feature as sent, no comment, the child item still New): nothing captured.
        before = len(self.events())
        quiet, _fake = self.boards([("azure-boards-work-item-show", "feature"), ("azure-boards-comments", "none"),
                                    ("azure-boards-work-item-show", "child-new")], "pull", SPEC, "yes")
        self.assertFalse(quiet["wrote"])
        self.assertIn("The board holds nothing the kit did not send.", quiet["text"])
        self.assertEqual(len(self.events()), before)


class PullBeside(Pull):
    beside = True


def linked(slice_id: str, workitem: int, *, task: str | None = None, login: str | None = LOGIN) -> dict:
    data = {"slice": slice_id, "workitem": workitem, "host": "azure", "kind": "child" if task else "feature"}
    if task:
        data["task"] = task
    if login:
        data["login"] = login
    return ship_git.event("workitem.linked", data)


class WorkItemView(ShipCase):
    """The kit inside the source repo; the spec's slice comes from ``ship branch``."""

    def slice_id(self) -> str:
        return next(rec["slice"] for rec in show_state(self.project)["slices"].values() if rec["slug"] == SLUG)

    def link(self, workitem: int, task: str | None = None) -> None:
        append_events(self.project, [linked(self.slice_id(), workitem, task=task)])

    def view_file(self) -> str:
        return (self.project / spec_rel(SLUG, "work-item.md")).read_text(encoding="utf-8")

    def test_workitem_linked_generates_work_item_md(self):
        path = self.project / spec_rel(SLUG, "work-item.md")
        self.ok("view")
        self.assertFalse(path.exists())  # no link, no view
        # A hand-written file from before is replaced by the view once the spec has a link.
        path.write_text("Work item: 7\n", encoding="utf-8")
        self.link(52)
        shown = self.ok("view")
        self.assertIn(f"Replaced the hand-written `{spec_rel(SLUG, 'work-item.md')}`", shown["text"])
        text = self.view_file()
        self.assertTrue(gen.is_generated(text))
        _upto, body = gen.split(text)
        self.assertEqual(body.split("\n", 1)[0], "Work item: 52")
        self.assertIn("work-item.md", gen.SPEC_VIEWS)
        self.assertNotIn(LOGIN, text)  # the login stays in the log
        # A hand edit of the view is read like any other view's: a card, never a silent change.
        path.write_text(text.replace("Work item: 52", "Work item: 99"), encoding="utf-8")
        found = hand_edits.scan(self.project)
        self.assertIn(spec_rel(SLUG, "work-item.md"), found["files"])
        self.assertTrue(any("99" in row.get("line", "") for row in found["unclear"]))

    def test_commit_mention_reads_generated_view(self):
        self.link(52)
        self.ok("view")
        self.assertEqual(ship_git.work_item(self.project, SLUG), "52")
        # The remote names Azure DevOps; a preview never reaches it.
        git(self.code, "remote", "set-url", "origin", AZURE_REMOTE)
        (self.code / "src" / "app.py").write_text("print('linked')\n", encoding="utf-8")
        preview = self.ok("commit", "files", "src/app.py", "message", "Use the board")
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["message"].splitlines()[-1], "#52")

    def test_latest_link_wins(self):
        self.ok_in(self.project, "task-add", SLUG, "Write the runbook", "yes")
        task = next(iter(show_state(self.project)["tasks"]))
        self.link(52)
        self.link(53, task)
        self.link(60)
        self.link(61, task)
        self.ok("view")
        _upto, body = gen.split(self.view_file())
        self.assertTrue(body.startswith("Work item: 60\n"))
        self.assertIn("| T1 Write the runbook | 61 |", body)
        self.assertNotIn("| 53 |", body)
        self.assertEqual(ship_git.work_item(self.project, SLUG), "60")
        links = show_state(self.project)["workitems"][self.slice_id()]
        self.assertEqual((links["feature"]["workitem"], links["feature"]["links"]), (60, 2))
        self.assertEqual((links["tasks"][task]["workitem"], links["tasks"][task]["links"]), (61, 2))

    def test_event_has_for_and_login(self):
        self.link(52)
        rows = [event for event in self.events() if event["type"] == "workitem.linked"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["for"], "tester")
        self.assertEqual(rows[0]["data"]["login"], LOGIN)
        self.assertEqual(by_user(rows, "tester"), rows)
        self.assertEqual(by_user(rows, "person B"), [])
        # No login and no host to ask: refused, nothing written.
        before = self.log_bytes()
        with self.assertRaises(SchemaError):
            append_events(self.project, [linked(self.slice_id(), 53, login=None)])
        self.assertEqual(self.log_bytes(), before)


if __name__ == "__main__":
    unittest.main()
