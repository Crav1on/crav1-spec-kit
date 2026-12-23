"""recheck-repos (2.0.0-alpha.42, C019, A10 D11): the walk's code-check part over the specs.

It finds code no spec covers and spec claims the code no longer bears out, as numbered findings. Kept ones are
finding.recorded kind recheck; a dismissal is the same record struck with its why, and bring-back keeps it again.
It writes no landscape.md and no repos.md. Both setups; synthetic names only.
"""

from __future__ import annotations

import json
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, recheck
from crav1_2.generated import REPOS_VIEW
from ship_support import SLUG, ShipCase, commit_all, git, write
from support import V2, make_2_0_spec, snapshot

SPEC_TEXT = ("# Feed intake\n\n## Problem\n\nThe partner feed arrives late.\n\n## Acceptance checks\n\n"
             "- A failed pull is tried again by `src/retry.py`, through `pull_again()`.\n"
             "- The old loader in `src/loader.py` reads the feed with `fetch_old()`.\n\n"
             "## Constraints\n\n- The retry window stays at 30 minutes.\n\n## Non-goals\n\n"
             "- `src/elsewhere.py` is not a claim: this section is not one the code-check part reads.\n")
CODE = {"src/retry.py": "def pull_again(feed):\n    return feed\n",
        "src/extra_tool.py": "def tool():\n    return 1\n",
        "tests/test_retry.py": "def test_it():\n    pass\n"}
CACHE = f"{names.PROJECT_DIR}/snapshot.json"


class RecheckInside(ShipCase):
    beside = False

    def setUp(self):
        super().setUp()
        make_2_0_spec(self.project, SLUG, SPEC_TEXT)
        write(self.code, CODE)
        commit_all(self.code, "code")
        if self.beside:
            commit_all(self.project, "spec")

    def run_words(self, *words: str) -> dict:
        return recheck.recheck_word(self.project, [*words, *self.where])

    def events(self) -> list[dict]:
        path = self.project / names.PROJECT_DIR / "events.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def findings(self) -> list[dict]:
        return [event["data"] for event in self.events() if event["type"] == "finding.recorded"]

    def test_recheck_records_kind_recheck(self):
        shown = self.run_words()
        self.assertFalse(shown["wrote"])
        texts = [row["text"] for row in shown["findings"]]
        self.assertEqual(len(texts), 4, shown["text"])
        self.assertIn("src/loader.py", texts[0])
        self.assertIn("fetch_old()", texts[1])
        self.assertIn("src/app.py", texts[2])
        self.assertIn("src/extra_tool.py", texts[3])
        self.assertFalse(any("retry" in text or "elsewhere" in text or "tests/" in text for text in texts), texts)
        self.assertIn("1. [major] The feed-intake spec names `src/loader.py`", shown["text"])
        self.assertIn("recheck-repos", shown["ending"])
        self.assertIn("keep 1", shown["ending"])
        preview = self.run_words("keep", "1", "3")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.findings(), [])
        out = self.run_words("keep", "all", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(len(out["handles"]), 4)
        rows = self.findings()
        self.assertEqual([row["kind"] for row in rows], ["recheck"] * 4)
        self.assertEqual({row["state"] for row in rows}, {"kept"})
        runs = [event["data"] for event in self.events() if event["type"] == "review.ran"]
        self.assertEqual(runs[-1]["agent"], "recheck-repos")
        self.assertTrue(all(event.get("for") for event in self.events()))
        # Kept findings are not shown as new again.
        again = self.run_words()
        self.assertEqual(again["findings"], [])
        self.assertEqual(len(again["kept"]), 4)

    def test_recheck_run_has_its_own_check(self):
        # 2.0.0-alpha.47 (rollup 3.21): a recheck run says check recheck; the earlier pair still reads as one.
        from crav1_2 import design, event_types  # noqa: PLC0415
        from crav1_2.repo import show_state  # noqa: PLC0415

        self.assertIn("recheck", event_types.REVIEW_CHECKS)
        self.run_words("keep", "1", "yes")
        [run] = [event["data"] for event in self.events() if event["type"] == "review.ran"]
        self.assertEqual((run["check"], run["target"], run["agent"]), ("recheck", "system", "recheck-repos"))
        self.assertTrue(recheck.is_recheck_run(run))
        self.assertTrue(recheck.is_recheck_run({"check": "carte-blanche", "agent": "recheck-repos"}))
        self.assertFalse(recheck.is_recheck_run({"check": "carte-blanche", "agent": "architecture-critic-agent"}))
        # A design topic's carte blanche never counts a recheck run, in either form.
        state = show_state(self.project)
        state["designs"] = {"design_x": {"design": "design_x", "topic": "Sample topic"}}
        state["reviews"] = {"a": {**run, "target": "design", "ref": "sample-topic"},
                            "b": {"check": "carte-blanche", "agent": "recheck-repos", "target": "design",
                                  "ref": "sample-topic"}}
        with mock.patch.object(design.dv, "topics", lambda _state: state["designs"]):
            self.assertFalse(design.carte_blanche_ran(state, "design_x"))
            state["reviews"]["c"] = {"check": "carte-blanche", "agent": "architecture-critic-agent",
                                     "target": "design", "ref": "sample-topic"}
            self.assertTrue(design.carte_blanche_ran(state, "design_x"))

    def test_dismissal_is_struck_finding(self):
        shown = self.run_words()
        first = shown["findings"][0]["text"]
        preview = self.run_words("dismiss", "1", "why", "Moved to a later feature")
        self.assertFalse(preview["wrote"])
        out = self.run_words("dismiss", "1", "why", "Moved to a later feature", "yes")
        self.assertTrue(out["wrote"])
        [row] = self.findings()
        self.assertEqual((row["state"], row["why"], row["kind"], row["text"]),
                         ("struck", "Moved to a later feature", "recheck", first))
        again = self.run_words()
        self.assertEqual(again["struck"], 1)
        self.assertNotIn(first, [item["text"] for item in again["findings"]])
        # bring-back lists it, then keeps it again: the same finding, recorded kept.
        listed = self.run_words("bring-back")
        [handle] = listed["struck"]
        kept = self.run_words("bring-back", handle, "yes")
        self.assertTrue(kept["wrote"])
        rows = self.findings()
        self.assertEqual(rows[-1]["finding"], row["finding"])
        self.assertEqual(rows[-1]["state"], "kept")
        # A kept finding dismissed by its handle is the same record again, struck, with its why.
        struck = self.run_words("dismiss", handle, "why", "Generated code", "yes")
        self.assertTrue(struck["wrote"])
        last = self.findings()[-1]
        self.assertEqual((last["finding"], last["state"], last["why"]), (row["finding"], "struck", "Generated code"))

    def test_changed_since_limits_scope(self):
        base = git(self.code, "rev-parse", "HEAD").strip()
        write(self.code, {"src/new_thing.py": "def new_thing():\n    return 2\n"})
        git(self.code, "rm", "-q", "src/retry.py")
        commit_all(self.code, "change")
        out = self.run_words("changed-since", base)
        texts = [row["text"] for row in out["findings"]]
        self.assertEqual(sorted(out["scope"]), ["src/new_thing.py", "src/retry.py"])
        self.assertTrue(any("`src/retry.py`, which the code" in text for text in texts), texts)
        self.assertTrue(any("pull_again()" in text for text in texts), texts)
        self.assertTrue(any("src/new_thing.py" in text for text in texts), texts)
        for outside in ("src/loader.py", "src/app.py", "src/extra_tool.py"):
            self.assertFalse(any(outside in text for text in texts), (outside, texts))
        self.assertIn(f"changed since {base}", out["text"])
        self.assertIn(f"changed-since {base}", out["ending"])
        # The whole repo, without changed-since, still has the rest.
        whole = [row["text"] for row in self.run_words()["findings"]]
        self.assertTrue(any("src/loader.py" in text for text in whole))
        with self.assertRaises(Exception):
            self.run_words("changed-since", "no-such-ref")

    def test_writes_no_landscape_or_repos_md(self):
        before = snapshot(self.project)
        out = self.cli_ok("recheck")
        self.assertFalse(out["wrote"])
        self.assertEqual({path for path in self.changed(before)}, set())
        kept = self.cli_ok("recheck", "keep", "all", "yes")
        self.assertTrue(kept["wrote"])
        self.assertEqual(self.changed(before), {f"{names.PROJECT_DIR}/events.jsonl"})
        # Only the findings and their run: no open question, no spec or plan write.
        self.assertEqual({event["type"] for event in self.events()[-5:]}, {"review.ran", "finding.recorded"})
        self.assertFalse([event for event in self.events() if event["type"] == "question.opened"])
        after = snapshot(self.project)
        self.assertFalse([path for path in after if path.endswith("landscape.md")])
        self.assertEqual(after.get(REPOS_VIEW), before.get(REPOS_VIEW))
        self.assertNotIn("landscape", (V2 / "crav1_2" / "recheck.py").read_text(encoding="utf-8").replace(
            "no ``landscape.md``", ""))
        source = (V2 / "crav1_2" / "recheck.py").read_text(encoding="utf-8")
        for writer in ("write_system_page", "guarded_write", "guarded_view_write", "write_views", "rebuild_views"):
            self.assertNotIn(writer, source)

    def cli_ok(self, *args: str) -> dict:
        return self.ok(*args)

    def changed(self, before: dict) -> set[str]:
        after = snapshot(self.project)
        return {path for path in set(before) | set(after) if before.get(path) != after.get(path)} - {CACHE}


class RecheckBeside(RecheckInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
