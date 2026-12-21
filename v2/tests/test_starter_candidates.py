"""Candidates only in what the starter writes or quotes (2.0.0-alpha.18): secret? items, Removed, always, and the
one line for cited files. A fake key is assembled at run time; no secret-shaped string is committed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import EVENT_LOGS, NOTE_SLUG, STARTER_JSON, note_rel
from crav1_2.redact import redact_spans, redact_sure, redact_text, secret_candidates, secret_finds, secret_kinds
from test_add_show import body_of, run

from support import SOT, snapshot, temp_dir

KEY = "AKIA" + "A" * 16
VALUE = "Q7" * 10  # twenty characters that look like a value
CODE_LINES = ("token => token.Trim();\n"
              "Token = File.ReadAllText(f);\n"
              "token=$(head -c 32 /dev/urandom)\n"
              "**PR token:** may the pipeline use it.\n")


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Repo(unittest.TestCase):
    FILES = {
        "src/Sample.App/Auth.cs": CODE_LINES.encode(),
        "docs/ops.md": ("# Ops\n" + CODE_LINES + f"api_key={VALUE}\nThe build key is {KEY} for now.\n"
                        "index 1111111..2222222 100644\nAsk ops@example.com.\nThe edge host is 8.8.4.4 today.\n"
                        ).encode(),
    }

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "tester")
        git(self.root, "config", "user.email", "tester@example.test")
        for rel, data in self.FILES.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_bytes(data)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "fixture")
        self.assertEqual(run(self.root, "init").returncode, 0)

    def payload(self, store: bool = True, **over) -> dict:
        data = {"paths": ["."], "date": "2026-12-12", "notes": [
            {"slug": "ops", "title": "Ops", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "ops page", "quote": "**PR token:** may the pipeline use it."}]}]}
        if store:
            data["verdicts"] = [{"path": "docs/ops.md", "verdict": "store", "reason": "the ops page"}]
        data.update(over)
        return data

    def apply(self, *words: str, payload: dict):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def items(self, plan: dict) -> dict:
        return {flag["where"]: flag for flag in plan["flags"]}

    def stored(self) -> bytes:
        return (self.root / note_rel("2026-12-12-ops", "ops.md")).read_bytes()

    def copies(self) -> list[str]:
        """Every stored copy: a file in a note folder other than the note itself."""
        out = []
        for rel in snapshot(self.root):
            folder, _sep, name = rel.removeprefix(SOT + "/").partition("/")
            if rel.startswith(SOT + "/") and NOTE_SLUG.fullmatch(folder) and name != "note.md":
                out.append(rel)
        return out


class InCitedFiles(Repo):
    def test_candidates_in_cited_files_raise_nothing_and_are_counted_in_one_line(self):
        preview = body_of(self.apply(payload=self.payload(store=False)))
        self.assertEqual(preview["plan"]["flags"], [])
        found = len(secret_candidates(CODE_LINES))
        self.assertEqual(found, 1)  # only `token =>` reads as a value; the other three lines are code and prose
        secrets = 2 * found + 2  # the code file, and the ops page with its api_key and its key
        self.assertIn(f"Not checked, nothing is copied: {secrets} secret and 0 personal candidates in 2 cited files.",
                      preview["text"])
        self.assertNotIn("Removed, always", preview["text"])
        self.assertTrue(body_of(self.apply("yes", payload=self.payload(store=False)))["wrote"])
        self.assertTrue((self.root / note_rel("2026-12-12-ops")).is_file())
        self.assertEqual(self.copies(), [])


class InStoredFiles(Repo):
    def test_heuristic_hits_are_items_and_not_secret_keeps_them_byte_for_byte(self):
        preview = body_of(self.apply(payload=self.payload()))
        items = self.items(preview["plan"])
        self.assertEqual(sorted(items), ["docs/ops.md L2", "docs/ops.md L6"])  # the prose quote raises nothing
        self.assertEqual({flag["kind"] for flag in items.values()}, {"secret?"})
        self.assertIn("- docs/ops.md: store, cited instead: 2 secret? items with no answer", preview["text"])
        token, api = items["docs/ops.md L2"]["id"], items["docs/ops.md L6"]["id"]
        answers = {token: "not-secret", api: "secret"}
        done = body_of(self.apply("yes", payload=self.payload(answers=answers)))
        source = self.FILES["docs/ops.md"].decode("utf-8").splitlines(keepends=True)
        stored = self.stored().decode("utf-8").splitlines(keepends=True)
        self.assertEqual(len(stored), len(source))
        for number, (was, now) in enumerate(zip(source, stored), 1):
            if number == 6:
                self.assertEqual(now, "api_key=[redacted: secret]\n")  # removed at its exact place
            elif number == 7:
                self.assertEqual(now, "The build key is [redacted: access-key] for now.\n")
            else:
                self.assertEqual(now, was, number)  # every other line byte for byte, `token =>` included
        self.assertIn("Marked not secret: 1", done["text"])

    def test_an_exact_key_is_removed_always_and_its_value_is_nowhere(self):
        raw = self.apply(payload=self.payload())
        preview = body_of(raw)
        self.assertIn("Removed, always: access-key at docs/ops.md L7", preview["text"])
        ids = {flag["where"]: flag["id"] for flag in preview["plan"]["flags"]}
        answers = {ids["docs/ops.md L2"]: "not-secret", ids["docs/ops.md L6"]: "secret"}
        done = self.apply("yes", payload=self.payload(answers=answers))
        self.assertTrue(body_of(done)["wrote"])
        blob = raw.stdout + raw.stderr + done.stdout + done.stderr + json.dumps(preview["plan"])
        blob += "".join(data.decode("utf-8", "replace") for rel, data in snapshot(self.root).items()
                        if rel.startswith((SOT + "/", EVENT_LOGS[0].split("/")[0] + "/")))
        for value in (KEY, VALUE):
            self.assertNotIn(value, blob)

    def test_an_unanswered_candidate_cites_the_file_instead_and_the_yes_succeeds(self):
        done = body_of(self.apply("yes", payload=self.payload()))
        self.assertTrue(done["wrote"])
        self.assertFalse((self.root / note_rel("2026-12-12-ops", "ops.md")).exists())
        self.assertEqual(self.copies(), [])
        record = (self.root / STARTER_JSON).read_text(encoding="utf-8")
        self.assertNotIn('"stored": [\n', record)  # no copy recorded: the file stays cited
        self.assertIn('"path": "docs/ops.md", "reason": "the ops page"', record)
        self.assertIn("Cited instead, a secret? item had no answer: docs/ops.md", done["text"])

    def test_a_quote_with_a_candidate_raises_the_same_item(self):
        quote = f"api_key={VALUE}"
        payload = self.payload(store=False, notes=[
            {"slug": "ops", "title": "Ops", "kinds": ["document"],
             "passages": [{"kind": "document", "who": "ops page", "quote": quote}]}])
        items = body_of(self.apply(payload=payload))["plan"]["flags"]
        self.assertEqual([(flag["kind"], flag["where"]) for flag in items], [("secret?", "note ops passage 1")])
        refused = self.apply("yes", payload=payload)
        self.assertEqual(refused.returncode, 2)  # a passage cannot be cited instead: it waits for the answer
        self.assertIn("have no answer yet", refused.stderr)
        body_of(self.apply("yes", payload={**payload, "answers": {"1": "secret"}}))
        note = (self.root / note_rel("2026-12-12-ops")).read_text(encoding="utf-8")
        self.assertIn("api_key=[redacted: secret]", note)
        self.assertNotIn(VALUE, note)

    def test_a_git_index_line_and_an_example_address_raise_nothing(self):
        items = self.items(body_of(self.apply(payload=self.payload()))["plan"])
        self.assertFalse([where for where in items if where.endswith(("L8", "L9"))])

    def test_an_address_on_the_redact_list_is_removed_whole_in_stored_text(self):
        self.assertEqual(run(self.root, "ip-list", "add", "redact", "range", "8.8.4.4").returncode, 0)
        ids = {flag["where"]: flag["id"] for flag in body_of(self.apply(payload=self.payload()))["plan"]["flags"]}
        body_of(self.apply("yes", payload=self.payload(answers={ids["docs/ops.md L2"]: "not-secret",
                                                                 ids["docs/ops.md L6"]: "secret"})))
        self.assertIn(b"The edge host is [redacted: personal data] today.\n", self.stored())


class SharedRedaction(unittest.TestCase):
    """The functions add-to-sot uses are unchanged; the starter's new ones sit beside them."""

    def test_the_old_functions_still_redact_heuristic_finds(self):
        text = f"api_key={VALUE}\nThe build key is {KEY}.\n"
        self.assertEqual(redact_text(text)[0], "api_key=[redacted: secret]\nThe build key is [redacted: access-key].\n")
        self.assertEqual(secret_kinds(text), ["access-key", "secret"])
        self.assertEqual(secret_finds(text), [{"kind": "secret", "line": 1}, {"kind": "access-key", "line": 2}])

    def test_sure_removes_exact_shapes_only_and_spans_remove_exactly(self):
        text = f"api_key={VALUE}\nThe build key is {KEY}.\n"
        clean, finds = redact_sure(text)
        self.assertEqual(clean, f"api_key={VALUE}\nThe build key is [redacted: access-key].\n")
        self.assertEqual(finds, [{"kind": "access-key", "line": 2}])
        [candidate] = secret_candidates(text)
        self.assertEqual((candidate["kind"], candidate["line"]), ("secret", 1))
        self.assertNotIn("value", candidate)
        self.assertEqual(redact_spans(text, [candidate]), f"api_key=[redacted: secret]\nThe build key is {KEY}.\n")

    def test_add_to_sot_still_redacts_as_before(self):
        root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        git(root, "init", "-q")
        git(root, "config", "user.name", "tester")
        self.assertEqual(run(root, "init").returncode, 0)
        payload = {"title": "Ops", "date": "2026-12-12", "slug": "ops",
                   "extractor": {"passages": [{"kind": "document", "who": "ops page", "quote": f"api_key={VALUE}"}]},
                   "originals": [{"name": "ops.md", "text": f"api_key={VALUE}\nkey {KEY}\n"}]}
        written = body_of(run(root, "add-to-sot", "from-document", stdin=json.dumps(payload)))
        stored = (root / note_rel(written["note_id"], "ops.md")).read_text(encoding="utf-8")
        self.assertEqual(stored, "api_key=[redacted: secret]\nkey [redacted: access-key]\n")
        note = (root / note_rel(written["note_id"])).read_text(encoding="utf-8")
        self.assertIn("api_key=[redacted: secret]", note)


if __name__ == "__main__":
    unittest.main()
