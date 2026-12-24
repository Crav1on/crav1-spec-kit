"""The handover (2.0.0-alpha.23, decision N): the block check, the field, ship commit handover-file, and show.

The block is checked field by field and limit by limit. The optional field is proved readable by an older
engine twice: by the reader rule the tolerance tests use (an unknown field is dropped with one warning), and,
where the alpha.22 tag is in the checkout, by the alpha.22 engine itself reading a log that has the field.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tarfile
import unittest
from unittest import mock

from build_support import OPEN_ITEMS, SAMPLE, SLUG, BuildCase, raw, write
from support import REPO, remove, temp_dir
from crav1_2 import names as kit_names  # noqa: E402
from support import KIT_V2  # noqa: E402

from crav1_2 import event_types, handover, schema
from crav1_2.build_plan import build_word
from crav1_2.errors import SchemaError
from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from crav1_2.schema import validate_event
from crav1_2.ship_git import commit_command


def _block(**over) -> str:
    rows = {"done": "added the parser", "checked": "none", "decided": "none", "watch": "none", "left": "none"}
    rows.update(over)
    return "".join(f"{key}: {value}\n" for key, value in rows.items())


class Block(unittest.TestCase):
    def test_the_sample_passes(self):
        self.assertIsNone(handover.problem(SAMPLE))
        self.assertIsNone(handover.problem(OPEN_ITEMS))
        self.assertEqual(handover.check(SAMPLE), SAMPLE.rstrip("\n"))
        self.assertTrue(handover.left_none(SAMPLE))
        self.assertFalse(handover.left_none(OPEN_ITEMS))
        self.assertEqual(handover.first_left(OPEN_ITEMS),
                         "one test fails: `python3 -m unittest tests.test_app -k parse`")

    def test_each_limit(self):
        self.assertIn("200 characters", handover.problem(_block(done="x" * 200)))
        many = SAMPLE.replace("watch:", "watch: a\n" + "more\n" * 8 + "watch:", 1)
        long_lines = SAMPLE.replace("decided:", "\n".join(["checked more"] * 8) + "\ndecided:", 1)
        self.assertIn("at most 12", handover.problem(long_lines))
        self.assertIsNotNone(handover.problem(many))
        big = _block(done="é" * 190, checked="é" * 190, decided="é" * 190, watch="é" * 190)
        self.assertIn("1500 bytes", handover.problem(big))
        self.assertIn("tab", handover.problem(_block(done="a\tb")))
        self.assertIn("code fence", handover.problem(_block(done="```")))
        self.assertIn("empty line", handover.problem(SAMPLE.replace("\nchecked", "\n\nchecked")))

    def test_fields_missing_repeated_misordered_or_empty(self):
        self.assertIn("watch: is missing", handover.problem(SAMPLE.replace("watch:", "notice:")))
        self.assertIn("left: is missing", handover.problem("\n".join(SAMPLE.splitlines()[:4])))
        self.assertIn("repeated", handover.problem(SAMPLE.replace("decided:", "done:")))
        swapped = "\n".join([SAMPLE.splitlines()[1], SAMPLE.splitlines()[0], *SAMPLE.splitlines()[2:]])
        self.assertIn("out of order", handover.problem(swapped))
        self.assertIn("checked: is empty", handover.problem(_block(checked="")))
        self.assertIn("left: is empty", handover.problem(_block(left="")))
        self.assertIn("before done:", handover.problem("hello\n" + SAMPLE))
        self.assertIn("empty", handover.problem(""))

    def test_left_items_need_a_code_span(self):
        self.assertIn("form", handover.problem(OPEN_ITEMS.replace("`python3 -m unittest tests.test_app -k parse`",
                                                                  "run the tests")))
        self.assertIn("none, or the items", handover.problem(_block(left="one test fails")))
        five = OPEN_ITEMS.rstrip("\n") + "\n" + "\n".join(f"- item {n}: `true`" for n in range(4)) + "\n"
        self.assertIn("at most 4", handover.problem(five))

    def test_the_field_shape_on_both_types(self):
        commit = raw("commit.created", {"commit": "abc1234", "branch": "feat/x", "tasks": [], "handover": SAMPLE})
        self.assertEqual(validate_event(commit)["data"]["handover"], SAMPLE)
        stop = raw("verify.recorded", {"task": "task_01JABCDEFGHJKMNPQRSTVWXYZ0", "result": "unverified",
                                       "how": "stopped: overrun", "handover": SAMPLE})
        self.assertEqual(validate_event(stop)["data"]["handover"], SAMPLE)
        commit["data"]["handover"] = "done: x"
        with self.assertRaises(SchemaError) as caught:
            validate_event(commit)
        self.assertIn("handover", caught.exception.message)
        self.assertIn(("handover", "handover", False), event_types.TYPES["commit.created"])
        self.assertEqual(event_types.TYPES["verify.recorded"][:3],
                         (("task", "id:task", True), ("result", "result", True), ("how", "text", True)))

    def test_an_older_reader_drops_the_field_and_reads_the_rest(self):
        """The alpha.22 table has no handover field: the reader rule drops it with one warning."""
        line = raw("commit.created", {"commit": "abc1234", "branch": "feat/x", "tasks": [], "handover": SAMPLE})
        old_types = dict(event_types.TYPES)
        old_types["commit.created"] = old_types["commit.created"][:4]
        old_types["verify.recorded"] = old_types["verify.recorded"][:3]
        old_keys = dict(schema.DATA_KEYS)
        old_keys["commit.created"] = ("commit", "branch", "tasks", "content")
        old_keys["verify.recorded"] = ("task", "result", "how")
        schema.reset_skipped()
        self.addCleanup(schema.reset_skipped)
        with mock.patch.dict(event_types.TYPES, old_types), mock.patch.dict(schema.DATA_KEYS, old_keys):
            events = load_jsonl(json.dumps(line) + "\n")
            self.assertNotIn("handover", events[0]["data"])
            self.assertIn("commit.created.handover", schema.skipped_warning())
            with self.assertRaises(SchemaError):
                load_jsonl(json.dumps(line) + "\n", strict=True)


def _alpha22_engine() -> str | None:
    """The alpha.22 engine package unpacked from the tag, or None when the tag is not in this checkout."""
    found = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "-q", "v2.0.0-alpha.22^{commit}"],
                           capture_output=True, text=True, check=False)
    if found.returncode != 0:
        return None
    blob = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", found.stdout.strip(), "v2/crav1_2"],
                          capture_output=True, check=False)
    if blob.returncode != 0:
        return None
    where = temp_dir()
    with tarfile.open(fileobj=io.BytesIO(blob.stdout)) as tar:
        # Our own repo's tree; the data filter where this Python has it.
        tar.extractall(where, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))  # noqa: S202
    return str(where / KIT_V2)


class Words(BuildCase):
    beside = False

    def commit(self, *extra: str, text: str = SAMPLE, files: tuple[str, ...] = ("src/app.py",)) -> dict:
        write(self.code, {rel: f"print('{rel}')\n" for rel in files})
        return self.call(commit_command,SLUG, "files", *files, "message", "Build T1", "tasks", "T1",
                         *(("handover-file", self.handover_file(text)) if text else ()), *extra)

    def test_ship_commit_carries_the_handover_and_warns_on_a_name_not_committed(self):
        preview = self.commit()
        self.assertIn("Handover (stored on commit.created):", preview["text"])
        self.assertFalse(preview["wrote"])
        out = self.commit("yes")
        made = self.of("commit.created")[-1]
        self.assertEqual(made["handover"], SAMPLE.rstrip("\n"))
        self.assertEqual(made["tasks"], [self.task("T1")])
        self.assertEqual(out["warnings"], [])  # the sample names no file in a code span
        named = SAMPLE.replace("in claims.py", "in `src/main.py` and `src/other.py`")
        out = self.commit("yes", text=named, files=("src/main.py", "README.md"))
        self.assertEqual(out["warnings"], ["Warning: done: names src/other.py, which is not among the committed "
                                           "files."])
        self.assertIn("Warning: done: names src/other.py", out["text"])
        load_jsonl(self.log_bytes().decode("utf-8"), strict=True)

    def test_ship_commit_without_the_file_is_unchanged(self):
        out = self.commit(text="", )
        self.assertNotIn("handover", out)
        self.assertNotIn("Handover", out["text"])
        out = self.commit("yes", text="")
        self.assertEqual(sorted(out), ["appended", "branch", "commit", "ending", "files", "record_commit", "slug",
                                       "style", "text",
                                       "wrote"])
        self.assertNotIn("handover", self.of("commit.created")[-1])
        self.assertTrue(out["text"].startswith("Committed ") and "Appended commit.created" in out["text"])
        self.assertNotIn("Warning", out["text"])

    def test_ship_commit_refusals(self):
        inside = self.code / "handover.md"
        inside.write_text(SAMPLE, encoding="utf-8")
        write(self.code, {"src/app.py": "print('x')\n"})
        message = self.refused(commit_command,SLUG, "files", "src/app.py", "message", "m", "tasks", "T1",
                               "handover-file", str(inside), "yes")
        self.assertIn("never committed", message)
        message = self.refused(commit_command,SLUG, "files", "src/app.py", "message", "m", "tasks", "T1", "T2",
                               "handover-file", self.handover_file(), "yes")
        self.assertIn("one task", message)
        message = self.refused(commit_command,SLUG, "files", "src/app.py", "message", "m", "tasks", "T1",
                               "handover-file", self.handover_file("done: x\n"), "yes")
        self.assertIn("missing", message)

    def test_check_word(self):
        out = self.call(build_word, "handover", "check", self.handover_file())
        self.assertEqual(out["text"], "ok, 5 lines\n")
        bad = self.call(build_word, "handover", "check", self.handover_file("done: x\n", "bad.md"))
        self.assertFalse(bad["ok"])
        cli = self.ok_in(self.project, "build", "handover", "check", self.handover_file())
        self.assertTrue(cli["ok"])

    def test_show_follows_dependencies_and_the_branch_lines(self):
        self.commit("yes")
        self.call(build_word, "stop", SLUG, "T2", "reason", "overrun", "handover-file",
                  self.handover_file(OPEN_ITEMS, "t2.md"), "yes")
        before, files = self.log_bytes(), self.trees()
        shown = self.call(build_word, "handover", "show", SLUG, "T3")
        # T3 waits on T2 only; T1 is not a dependency.
        self.assertIn("## T2 (stopped: overrun)", shown["text"])
        self.assertNotIn("## T1", shown["text"])
        self.assertEqual(shown["shown"], 1)
        self.ok_in(self.project, "task-add", SLUG, "Use the report", "after", "T3", "yes")
        deep = self.call(build_word, "handover", "show", SLUG, "T4")
        self.assertIn("## T2", deep["text"])  # through T3, transitively
        lines = self.call(build_word, "handover", "show", SLUG, "branch", self.branch)["text"].splitlines()
        self.assertTrue(lines[0].startswith("T1 built (") and lines[0].endswith("): added `claim take|release` in "
                                                                                 "claims.py; new word in cli.py"[:80]))
        self.assertEqual(lines[1:], ["T2 stopped: overrun", "T3 not started"])
        self.assertEqual(self.log_bytes()[:len(before)], before)

    def test_show_caps_its_size(self):
        tasks = []
        for number in range(8):
            out = self.ok_in(self.project, "task-add", SLUG, f"Step {number}",
                             *(("after", tasks[-1]) if tasks else ()), "yes")
            tasks.append(out["handle"])
        wide = "\n".join([f"done: {'d' * 190}", f"checked: {'c' * 190}", f"decided: {'e' * 190}",
                          f"watch: {'w' * 190}", "left: none"]) + "\n"
        events = []
        for handle in tasks:
            events.append(raw("commit.created", {"commit": "abc1234", "branch": self.branch,
                                                 "tasks": [self.task(handle)], "handover": wide}))
        self.as_person("tester", events)
        self.ok_in(self.project, "task-add", SLUG, "Final step", "after", tasks[-1], "yes")
        before = self.log_bytes()
        out = self.call(build_word, "handover", "show", SLUG, "T12")
        self.assertLessEqual(len(out["text"].split("\n0 older")[0].encode("utf-8")), 6000 + 200)
        self.assertTrue(out["not_shown"])
        self.assertIn(f"{len(out['not_shown'])} older handovers not shown", out["text"])
        self.assertIn(f"`build handover show {SLUG} T12` for the rest", out["text"])
        self.assertEqual(self.log_bytes(), before)

    def test_read_only_words_take_no_yes(self):
        self.assertIn("no yes", self.refused(build_word, "handover", "show", SLUG, "T3", "yes"))

    def test_card_lists_covers_checks_files(self):
        # A6 D7 (2.0.0-alpha.37): build handover show prints the worker's one task card before the handovers.
        from crav1_2.paths import spec_rel  # noqa: PLC0415

        spec = self.project / spec_rel(SLUG)
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text("# Feed intake\n\n## Acceptance checks\n\n- [ ] AC1: A nightly file is imported\n"
                        "- [ ] AC2: The rows are counted\n", encoding="utf-8")
        self.ok_in(self.project, "task-add", SLUG, "Count the imported rows", "after", "T3", "covers", "AC2",
                   "checks", "unit,lint", "files", "src/rows.py,tests/test_rows.py", "yes")
        before = self.log_bytes()
        shown = self.call(build_word, "handover", "show", SLUG, "T4")
        self.assertEqual(self.log_bytes(), before)
        card = shown["text"].split("\n\n# Handovers for T4", 1)[0].splitlines()
        self.assertEqual(card[0], "# Task card: T4 Count the imported rows")
        self.assertEqual(card[1], f"task: {self.task('T4')}")
        self.assertEqual(card[2:7], ["covers: AC2", "checks: unit, lint", "files: src/rows.py, tests/test_rows.py",
                                     "waits: T3", "spec lines:"])
        self.assertEqual(card[7], "- AC2: The rows are counted")
        self.assertIn("# Handovers for T4", shown["text"])
        plain = self.call(build_word, "handover", "show", SLUG, "T1")["text"]
        for line in ("covers: none", "checks: none", "files: none", "waits: none", "spec lines: none named"):
            self.assertIn(line, plain)
        self.assertNotIn("Root cause", plain)
        # A guided task is not built by a build worker: the card and build next name build guided (alpha.38).
        self.ok_in(self.project, "task-add", SLUG, "Walk the import by hand", "checks", "manual", "yes")
        guided = self.call(build_word, "handover", "show", SLUG, "T5")["text"]
        self.assertIn("Not built here: a guided task (checks manual): the user follows its steps, no build worker "
                      f"and no pull request; not a failure: `build guided {SLUG} T5`.", guided)
        waits = {row["handle"]: row["why"] for row in self.call(build_word, "next", SLUG)["waiting"]}
        self.assertIn(f"`build guided {SLUG} T5`", waits["T5"])
        ending = self.call(build_word, "next", SLUG)["ending"]
        self.assertTrue(ending.startswith("Run next:\n"))
        self.assertIn("Waiting: T5 Walk the import by hand: a guided task", ending)
        # A task cut from a bug (build cause ... steps) carries the root-cause line on its card.
        card = self.call(build_word, "cause", SLUG, "The import drops the last row", "evidence", "tests fail",
                         "cause", "The loop stops one row early.", "yes")
        self.call(build_word, "cause", SLUG, card["handle"], "steps", "Fix the row loop", "yes")
        fixed = self.call(build_word, "handover", "show", SLUG, "T6")["text"]
        self.assertIn(f"Root cause ({card['handle']}): The loop stops one row early.", fixed)


class WordsBeside(Words):
    beside = True

    def test_the_alpha22_engine_reads_the_log(self):
        engine = _alpha22_engine()
        if engine is None:
            self.skipTest("the alpha.22 tag is not in this checkout")
        self.addCleanup(lambda: remove(os.path.dirname(engine)))
        self.commit("yes")
        self.call(build_word, "stop", SLUG, "T2", "reason", "blocked", "handover-file",
                  self.handover_file(OPEN_ITEMS, "t2.md"), "yes")
        # No cache from this engine: the alpha.22 engine reads and folds every line itself.
        (self.project / PROJECT_DIR / "snapshot.json").unlink(missing_ok=True)
        env = {**os.environ, "PYTHONPATH": engine}
        done = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "show-state"], cwd=self.project,
                              capture_output=True, text=True, env=env, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        state = json.loads(done.stdout)
        self.assertEqual(state["tasks"][self.task("T2")]["verify"]["how"], "stopped: blocked")
        self.assertIn("handover", done.stderr)  # the one warning names the field it skipped
        self.assertTrue((self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8").count('"handover"'))


if __name__ == "__main__":
    unittest.main()
