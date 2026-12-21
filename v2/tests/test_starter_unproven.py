"""Paths 2.0.0-alpha.19 left unproven, tested in 2.0.0-alpha.20: the atomic yes failing partway through a rerun
that updates a note, stores a copy and rewrites one for the redact list; and secret? items and keep once on a
second repo, with the kit in its own repo beside it. Every repo is built in the test; a secret is assembled at
run time.
"""

from __future__ import annotations

import json
import shutil
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.errors import EngineError
from crav1_2.paths import EVENT_LOGS, SETTINGS, note_rel
from test_add_show import body_of, run
from test_starter_repos import CODE, QUOTE, git, make_repo

from support import snapshot, temp_dir

SECRET = "Zq7Kw2Lp" * 5
EDGE = "8.8.4.4"  # the public address the alpha.19 atomic tests use; a documentation address is never flagged
DOC = f"# Ops\nThe service restarts nightly.\nDB_PASSWORD={SECRET}\nThe edge host is {EDGE} today.\n"


def lines_of(root) -> int:
    return len([line for line in (root / EVENT_LOGS[0]).read_text(encoding="utf-8").splitlines() if line.strip()])


class RerunAllOrNothing(unittest.TestCase):
    def setUp(self):
        self.parent = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.parent, ignore_errors=True))
        self.root = self.parent / "sample"
        make_repo(self.root, {"docs/ops.md": DOC, "src/Sample.App/Program.cs": CODE})
        self.assertEqual(run(self.root, "init").returncode, 0)

    def payload(self, body: str = "Nightly.", verdicts: list | None = None) -> dict:
        return {"paths": ["."], "date": "2026-12-14",
                "verdicts": verdicts or [{"path": "docs/", "verdict": "store", "reason": "how the service is run"}],
                "notes": [{"slug": "ops", "title": "Ops", "kinds": ["document"],
                           "passages": [{"kind": "document", "who": "ops page", "quote": "The service restarts nightly."}],
                           "know": [{"heading": "Restarts", "body": body, "cites": [0]}]},
                          {"slug": "code-read", "title": "Code", "kinds": ["fact"],
                           "passages": [{"path": "src/Sample.App/Program.cs", "lines": "L1", "quote": QUOTE}]}],
                "answers": {"1": "secret", "A1": "keep once"}}

    def tree(self) -> dict:
        return {rel: data for rel, data in snapshot(self.root).items() if not rel.startswith(".git/")}

    def test_a_rerun_that_fails_partway_leaves_the_tree_and_the_log_as_they_were(self):
        from crav1_2 import starter_write  # noqa: PLC0415
        from crav1_2.starter_apply import apply_word  # noqa: PLC0415

        body_of(run(self.root, "starter", "apply", "yes", stdin=json.dumps(self.payload())))
        (self.root / SETTINGS).write_text(json.dumps({"ip_allow": [], "ip_redact": [EDGE]}), encoding="utf-8")
        rerun = self.payload("Every night at two.", [
            {"path": "docs/", "verdict": "store", "reason": "how the service is run"},
            {"path": "src/", "verdict": "store", "reason": "the entry point, kept as text"}])
        preview = body_of(run(self.root, "starter", "apply", stdin=json.dumps(rerun)))["text"]
        self.assertIn("(in the log; the yes adds to it)", preview)
        self.assertIn("Stored copies the yes rewrites", preview)
        real = starter_write.guarded_write
        for fail_at in (1, 2, 3, 4, 99):  # the rewritten copy, the new copy, the records, a view, the append
            before, lines = self.tree(), lines_of(self.root)
            calls = {"n": 0}

            def flaky(repo, rel, data, fail_at=fail_at):
                calls["n"] += 1
                if calls["n"] == fail_at:
                    raise OSError("disk full")
                return real(repo, rel, data)

            def no_append(*_args, **_kwargs):
                raise OSError("log locked")

            with mock.patch.object(starter_write, "guarded_write", flaky), \
                    mock.patch.object(starter_write, "append_events", no_append):
                with self.assertRaises(EngineError) as caught:
                    apply_word(self.root, ["yes"], rerun)
            self.assertIn("all of it is undone", caught.exception.message, fail_at)
            self.assertEqual(self.tree(), before, fail_at)
            self.assertEqual(lines_of(self.root), lines, fail_at)
        done = body_of(run(self.root, "starter", "apply", "yes", stdin=json.dumps(rerun)))
        self.assertTrue(done["wrote"])
        added = [json.loads(line)["type"] for line in
                 (self.root / EVENT_LOGS[0]).read_text(encoding="utf-8").splitlines()[lines:]]
        self.assertEqual(sorted(set(added)), ["copy.redacted", "note.extended"])
        copy = (self.root / note_rel("2026-12-14-ops", "ops.md")).read_text(encoding="utf-8")
        self.assertNotIn(EDGE, copy)
        self.assertNotIn(SECRET, copy)
        self.assertTrue((self.root / note_rel("2026-12-14-code-read", "Program.cs")).is_file())


class SecondRepoBeside(unittest.TestCase):
    """The kit in its own repo, a first repo scanned, then a second one: its secret? item and its address are
    asked, asked again on a rerun, and answered then."""

    def setUp(self):
        self.parent = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.parent, ignore_errors=True))
        self.sample = self.parent / "sample"
        make_repo(self.sample, {"src/Sample.App/Program.cs": CODE})
        self.other = self.parent / "other"
        make_repo(self.other, {"docs/ops.md": DOC})
        self.kit = self.parent / "kit"
        make_repo(self.kit, {"README.md": "kit\n"})
        self.assertEqual(run(self.kit, "init").returncode, 0)

    def apply(self, payload: dict, *words: str):
        return run(self.kit, "starter", "apply", *words, stdin=json.dumps(payload))

    def payload(self, answers: dict | None = None) -> dict:
        data = {"paths": ["../sample", "../other"], "date": "2026-12-14",
                "verdicts": [{"repo": "other", "path": "docs/", "verdict": "store", "reason": "how it is run"}],
                "notes": [{"slug": "code-read", "title": "Code", "kinds": ["fact"],
                           "passages": [{"repo": "sample", "path": "src/Sample.App/Program.cs", "lines": "L1",
                                         "quote": QUOTE}]},
                          {"slug": "ops", "title": "Ops", "kinds": ["document"],
                           "passages": [{"kind": "document", "who": "ops page",
                                         "quote": "The service restarts nightly."}]}]}
        if answers:
            data["answers"] = answers
        return data

    def test_secret_items_and_keep_once_on_a_second_repo(self):
        first = {"paths": ["../sample"], "date": "2026-12-14", "notes": [self.payload()["notes"][0]]}
        first["notes"][0]["passages"][0].pop("repo")
        body_of(self.apply(first, "yes"))
        before = (snapshot(self.sample), snapshot(self.other))
        preview = body_of(self.apply(self.payload()))
        self.assertIn("1. secret? at other:docs/ops.md L3", preview["text"])
        self.assertIn("no answer: the file is cited instead", preview["text"])
        self.assertEqual(preview["plan"]["addresses"], [])  # nothing of the file is written, so nothing is asked
        body_of(self.apply(self.payload(), "yes"))
        folder = (self.kit / note_rel("2026-12-14-ops")).parent
        self.assertEqual(sorted(path.name for path in folder.iterdir()) if folder.is_dir() else [], ["note.md"])
        # A rerun asks the secret? item of the file cited instead again; answered, its address is asked too.
        again = body_of(self.apply(self.payload()))
        self.assertIn("1. secret? at other:docs/ops.md L3", again["text"])
        answered = body_of(self.apply(self.payload({"1": "secret"})))
        [address] = answered["plan"]["addresses"]
        self.assertEqual((address["id"], address["address"], address["places"]), ("A1", EDGE, ["other:docs/ops.md L4"]))
        done = body_of(self.apply(self.payload({"1": "secret", "A1": "keep once"}), "yes"))
        self.assertIn("Added to the note in the log: 2026-12-14-ops", done["text"])
        copy = (self.kit / note_rel("2026-12-14-ops", "ops.md")).read_text(encoding="utf-8")
        self.assertIn("DB_PASSWORD=[redacted: secret]", copy)
        self.assertIn(EDGE, copy)  # kept once, at the answer
        self.assertNotIn(EDGE, (self.kit / SETTINGS).read_text(encoding="utf-8")
                         if (self.kit / SETTINGS).is_file() else "")
        # Keep once comes back on the next run, at the stored copy.
        later = body_of(self.apply(self.payload({"1": "secret"})))
        self.assertEqual([(item["id"], item["places"]) for item in later["plan"]["addresses"]],
                         [("A1", [f"{note_rel('2026-12-14-ops', 'ops.md')} L4"])])
        # Nothing is written into either source repo.
        self.assertEqual((snapshot(self.sample), snapshot(self.other)), before)
        self.assertEqual(git(self.other, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
