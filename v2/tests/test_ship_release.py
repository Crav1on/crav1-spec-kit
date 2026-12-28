"""``ship release`` (2.0.0-alpha.24, decision K): the release pull request, in both setups and on both hosts.

Host calls are answered from the hand-written fixtures through ``host_replay.replay_many``; git runs for real on
temporary repos with a local bare remote. From 2.0.0-alpha.30 the pair comes from ``promotion.lined`` events in the
log (``develop`` into ``main``), the lines ``env map`` writes; the 1.x promotion file is never read.
"""

from __future__ import annotations

import json
import re
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from support import V2

from crav1_2 import env, event_types, names, review_post, schema, ship_git
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.events import load_jsonl
from crav1_2.ids import new_id
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events, show_state
from crav1_2.ship_release import NO_LINES, QUESTION, name_rank, promotion_pair
from host_replay import replay_many
from ship_support import CODE, SLUG, ShipCase, git, write

PIPELINE = ".github/workflows/deploy.yml"
# Tests that start with no promotion lines in the log.
NO_LINES_FIRST = ("test_the_question_when_there_is_no_single_pair", "test_release_pr_previews_pair_from_view")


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
        self.name = CODE if self.beside else None
        if self._testMethodName not in NO_LINES_FIRST:
            self.promotion()

    def promotion(self, rows: list[tuple] | None = None) -> None:
        """promotion.lined events for this repo, as env map writes them: (env, branch, order[, repo or unresolved])."""
        rows = rows if rows is not None else [("sample-dev", "develop", 1), ("sample-test", "develop", 2),
                                              ("sample-prod", "release/*", 3), ("sample-prod", "tag v*", 3),
                                              ("sample-prod", "main", 3), ("sample-prod", "trunk", 3, "other-repo"),
                                              ("${{ inputs.env }}", "hotfix", 4, ["env"])]
        events = []
        for env_name, branch, order, *extra in rows:
            data = {"pipeline": PIPELINE, "env": env_name, "branch": branch, "order": order}
            repo = next((item for item in extra if isinstance(item, str)), self.name)
            if repo:
                data["repo"] = repo
            unresolved = next((item for item in extra if isinstance(item, list)), None)
            if unresolved:
                data["unresolved"] = unresolved
            events.append(ship_git.event("promotion.lined", data))
        append_events(self.project, events)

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
        self.assertIn(f"- #7 {self.feature()}\n", out["body"])  # 2.0.0-alpha.47: the feature, never the branch
        self.assertNotIn(f"feat/{SLUG}", out["body"])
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
        before = self.log_bytes()
        # No lines at all: it says to map the pipelines first, and writes nothing.
        for words in (["release"], ["release", "develop"], ["release", "into", "main", "yes"]):
            out, hosts = self.ship(self.OPEN, *words)
            self.assertTrue(out["map_first"])
            self.assertIn(NO_LINES, out["text"])
            self.assertIn(f"`{names.command('add-to-sot')} map-cicd`", out["ending"])
            self.assertFalse(out["wrote"])
            self.assertEqual(hosts, [])
        self.assertEqual(self.log_bytes(), before)
        # Lines with two branches into the last environment: one plain question.
        self.promotion([("sample-test", "develop", 1), ("sample-prod", "main", 2), ("sample-prod", "hotfix", 2)])
        before = self.log_bytes()
        out = self.ship(self.OPEN, "release")[0]
        self.assertEqual(out.get("question"), QUESTION)
        self.assertNotIn("map_first", out)
        self.assertEqual(self.log_bytes(), before)

    def test_show_promotion_says_where_the_branch_stands(self):
        """ship promotion (show-promotion, C130): per environment, from the marks, the lines and the runs. Reads only."""
        append_events(self.project, [ship_git.event("env.marked", {
            "env": "sample-prod", "host": "github", "kind": "environment", "production": True,
            "source": "GitHub environments list"})])
        before = self.log_bytes()
        runs = "github-run-list" if self.OPEN is GH_OPEN else "azure-pipeline-runs"
        out, hosts = self.ship([(runs, "green")], "promotion", f"feat/{SLUG}")
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        where = {(row["env"], row["branch"]): row for row in out["environments"]}
        self.assertEqual(where[("sample-test", "develop")]["where"], "develop has its commits")
        self.assertEqual(where[("sample-prod", "main")]["where"], "main does not have them yet")
        self.assertEqual(where[("sample-prod", "release/*")]["where"], "deploys from release/*")
        self.assertEqual(where[("sample-prod", "main")]["production"], "yes")
        self.assertEqual(where[("sample-dev", "develop")]["production"], "not marked")
        self.assertNotIn(("sample-prod", "trunk"), where)  # another repo's line
        self.assertIn("unresolved in .github/workflows/deploy.yml", out["text"])
        self.assertIn("ship release-pr", out["ending"])
        # Only run lists were read: one per branch the lines name, never a write.
        self.assertTrue(hosts)
        self.assertTrue(all(call[1:3] in (["run", "list"], ["pipelines", "runs"]) for call in hosts), hosts)
        if runs.startswith("github"):
            self.assertEqual(where[("sample-test", "develop")]["run"]["state"], "no run")
        with self.assertRaises(EngineError):
            self.ship([], "promotion", "nope-branch")
        with self.assertRaises(EngineError):
            self.ship([], "promotion", f"feat/{SLUG}", "yes")

    def test_release_pr_previews_pair_from_view(self):
        """The lines env map writes from the pipeline YAML give the pair; the preview writes nothing."""
        write(self.code, {PIPELINE: "on:\n  push:\n    branches: [develop, main]\njobs:\n"
                                    "  test:\n    if: github.ref == 'refs/heads/develop'\n"
                                    "    environment: staging\n"
                                    "  prod:\n    needs: test\n    if: github.ref == 'refs/heads/main'\n"
                                    "    environment:\n      name: production\n"})
        env.env_word(self.project, ["map", *self.where, "yes"])
        state = show_state(self.project)
        self.assertEqual(promotion_pair(state, self.name), (("develop", "main"), True))
        page = (self.project / names.SOT_DIR / "environments.md").read_text(encoding="utf-8")
        self.assertIn("| production | main |", page)
        before = self.log_bytes()
        out, hosts = self.ship(self.OPEN, "release")
        self.assertFalse(out["wrote"])
        self.assertEqual((out["source"], out["target"]), ("develop", "main"))
        self.assertEqual(hosts, [])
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
        self.assertIn(f"- #7 {self.feature()}\n", text)
        self.assertIn("Release develop into main", cmd)

    def feature(self) -> str:
        state = show_state(self.project)
        return vm.label(state, vm.slices_by_slug(state)[SLUG]["slice"])

    def test_release_pr_with_merged_spec_branch(self):
        # 2.0.0-alpha.47 (rollup 3.8): a merged spec/<slug> branch is named by its number and feature, so the body
        # passes the shared plain check (spec is a kit word) and the release pull request opens.
        state = show_state(self.project)
        slice_id = vm.slices_by_slug(state)[SLUG]["slice"]
        branch_id = new_id("branch")
        append_events(self.project, [ship_git.event("branch.created", {
            "branch": branch_id, "name": f"spec/{SLUG}", "base": "develop", "slice": slice_id, "tasks": [],
            **({"repo": CODE} if self.beside else {})})])
        git(self.code, "switch", "-q", "-c", f"spec/{SLUG}", "develop")
        write(self.code, {"docs/feed.md": "The feed.\n"})
        commit_files(self.code, "Describe the feed", "docs/feed.md")
        git(self.code, "switch", "-q", "develop")
        git(self.code, "merge", "-q", "--no-ff", "-m", f"Merge pull request 8 from spec/{SLUG}", f"spec/{SLUG}")
        merge = git(self.code, "rev-parse", "HEAD").strip()
        git(self.code, "push", "-q", "origin", "develop")
        pr = new_id("pr")
        append_events(self.project, [
            ship_git.event("pr.opened", {"pr": pr, "number": 8, "branch": branch_id, "into": "develop",
                                         **({"repo": CODE} if self.beside else {})}),
            ship_git.event("pr.merged", {"pr": pr, "commit": merge, "on": "2026-12-16T10:00:00Z", "seen": "host"})])
        out, hosts = self.ship(self.OPEN, "release")
        self.assertEqual(out["prs"], [7, 8])
        self.assertIn(f"- #8 {self.feature()}\n", out["body"])
        self.assertNotIn("spec/", out["body"])
        review_post.check_plain(out["body"], "the release pull request body")
        done, hosts = self.ship(self.OPEN, "release", "yes")
        self.assertTrue(done["wrote"])
        self.assertEqual(len([call for call in hosts if "create" in call]), 1)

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


class RankRule(unittest.TestCase):
    """The same rank rule as before, on folded lines: by name when every name says a step, else by order."""

    @staticmethod
    def state(*rows) -> dict:
        lines = {}
        for env_name, branch, order in rows:
            lines[f"{env_name}/{branch}"] = {"pipeline": PIPELINE, "env": env_name, "branch": branch, "order": order}
        return {"promotion": lines}

    def test_names_rank_before_order(self):
        self.assertEqual([name_rank(name) for name in ("sample-dev", "qa", "sample-pre-prod", "live", "product-api")],
                         [0, 2, 3, 4, None])
        # Two pipelines, each at order 1: the names still say dev before prod.
        self.assertEqual(promotion_pair(self.state(("sample-dev", "develop", 1), ("sample-prod", "main", 1)), None),
                         (("develop", "main"), True))
        # A pre-prod ranks below prod, though both say prod.
        self.assertEqual(promotion_pair(self.state(("sample-pre-prod", "release", 1), ("sample-prod", "main", 2)),
                                        None), (("release", "main"), True))

    def test_pre_prod_rank_agrees_with_the_guard(self):
        # C126: `pre-prod` is pre-prod in both the guard and the rank; `pre-production` and `prod-pre` are production
        # in both. On every name, the rank says production exactly when the guard does.
        for name, rank in (("pre-prod", 3), ("sample-pre-prod", 3), ("pre_prod", 3), ("pre.prod", 3),
                           ("sample-preprod", 3), ("pre-production", 4), ("sample_pre_production", 4),
                           ("prod-pre", 4), ("sample-prod-pre", 4), ("sample-test", 1), ("product-api", None)):
            with self.subTest(name=name):
                self.assertEqual(name_rank(name), rank)
                self.assertEqual(name_rank(name) == 4, env.is_production(name))
        # The release pair follows: pre-production is production, so it is the target, above pre-prod.
        self.assertEqual(promotion_pair(self.state(("sample-pre-production", "main", 1),
                                                   ("sample-pre-prod", "release", 2)), None),
                         (("release", "main"), True))
        self.assertEqual(promotion_pair(self.state(("sample-prod-pre", "main", 1), ("sample-pre-prod", "release", 2)),
                                        None), (("release", "main"), True))

    def test_rank_reads_the_shared_word_table(self):
        # C126: the release rank reads its words through the one table (`ENV_WORDS` in env.py). Every alias of a word
        # ranks as its word does, production words rank last, and the rank has no word of its own besides qa.
        from crav1_2.ship_release import RANK, STEPS  # noqa: PLC0415

        self.assertEqual(set(RANK) - set(env.ALIASES), {"qa"})
        for word, aliases in env.ENV_WORDS.items():
            for alias in aliases:
                with self.subTest(word=word, alias=alias):
                    if env.WORD_CLASS[word] == "prod":
                        self.assertEqual(name_rank(f"sample-{alias}"), 4)
                    else:
                        self.assertEqual(name_rank(f"sample-{alias}"), STEPS[word])
                        self.assertEqual(RANK[alias], STEPS[word])
        self.assertEqual({alias: RANK[alias] for alias in ("dev", "development", "test", "testing", "stage",
                                                           "staging", "uat", "qa", "preprod")},
                         {"dev": 0, "development": 0, "test": 1, "testing": 1, "stage": 2, "staging": 2, "uat": 2,
                          "qa": 2, "preprod": 3})
        self.assertEqual(name_rank("sample-pre-prod"), STEPS["pre-prod"])

    def test_order_when_a_name_says_no_step(self):
        self.assertEqual(promotion_pair(self.state(("blue", "develop", 1), ("green", "main", 2)), None),
                         (("develop", "main"), True))
        self.assertEqual(promotion_pair(self.state(("blue", "develop", 1)), None), (None, True))
        self.assertEqual(promotion_pair({}, None), (None, False))


class NoPromotionFile(unittest.TestCase):
    def test_no_promotion_md_read_outside_import(self):
        """Only names.py spells the 1.x promotion file or its folder, kept for the import; only the move from 1.x
        (2.0.0-alpha.43) reads it."""
        hits = []
        for path in sorted((V2 / "crav1_2").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            if re.search(r"LEGACY_1X_PROMOTION|docs/environments|PROMOTION\b", text):
                hits.append(path.name)
        self.assertEqual(hits, ["move_1x.py", "names.py"])
        self.assertNotIn("docs/environments", (V2 / "crav1_2" / "move_1x.py").read_text(encoding="utf-8"))


class FieldShape(unittest.TestCase):
    def test_release_is_true_or_absent(self):
        self.assertIn(("release", "true", False), event_types.TYPES["pr.opened"])
        problems = []
        event_types.validate("pr.opened", {"pr": new_id("pr"), "number": 3, "branch": new_id("branch"),
                                           "into": "main", "release": False}, problems.append)
        self.assertTrue(problems)


if __name__ == "__main__":
    unittest.main()
