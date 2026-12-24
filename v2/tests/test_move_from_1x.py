"""move-from-1x (2.0.0-alpha.43, C037; FD3 conflict 8): a synthetic 1.x repo moved to kit 2.0.

One preview, one yes, one import commit (and the kit's record commit naming it). Afterwards no 1.x file that 2.0
reads is left, the todo content is kept as JSONL, the 1.x inferred waits are explicit, the settings are merged and
the old files cleared, and every imported event carries the importing user. Synthetic names only.
"""

from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, todos
from crav1_2.paths import ONE_X_TODOS, PROJECT_DIR, SETTINGS, SETTINGS_LOCAL, SPECS_DIR, SYSTEM_DIR
from crav1_2.import_1x import record_files
from ship_support import commit_all, git, new_repo, write
from support import make_2_0_spec, remove, temp_dir
from test_cli import run

SLUG = "feed-intake"
SPEC = """# Feed intake

## Problem

The partner feed arrives late.

## Open questions

- Which feed format comes first?
  - Blocks: T2
- Who reads the alerts?

## Approval needed

- Release sign-off
  - Person: person B
  - Holds: T3
  - Approved: person B, 2026-11-20, in chat, "Go ahead with the feed" (accepted by person A 2026-11-20)

Synced at: sample-repo main@00344be, 2026-10-15
"""
TASKS = ("# Tasks\n\n- [x] T1: Write the runbook\n- [ ] T2: Read the feed\n"
         "- [ ] T3: Alert on a late feed (after: T1) (PR 12) (branch: feat/feed-alerts)\n")
VERIFY = "# Verify\n\n| Task | Check | Status |\n| --- | --- | --- |\n| T1 | runbook | implemented, verified |\n"
CLAIMS = "# Claims\n\nIn progress: feat/feed-alerts, T3, person A, since 2026-11-28T09:00:00+01:00\n"
TEAM_TODO = ('- [ ] Ask about the feed header <!-- crav1-todo {"id": "td-abc234", "op": "add", '
             '"at": "2026-11-25T10:00:00+01:00", "text": "Ask about the feed header", "spec": "feed-intake"} -->\n')
MY_TODO = ('- [ ] Read the feed notes <!-- crav1-todo {"id": "td-def567", "op": "add", '
           '"at": "2026-11-25T10:00:00+01:00", "text": "Read the feed notes", "remind": "2026-12-12"} -->\n')
ONE_X = {
    f"{names.LEGACY_1X_SPECS}/{SLUG}/spec.md": SPEC,
    f"{names.LEGACY_1X_SPECS}/{SLUG}/tasks.md": TASKS,
    f"{names.LEGACY_1X_SPECS}/{SLUG}/verify.md": VERIFY,
    f"{names.LEGACY_1X_SPECS}/{SLUG}/claims.md": CLAIMS,
    f"{names.LEGACY_1X_SPECS}/{SLUG}/plan.md": "# Plan\n\nRead the feed, then alert.\n",
    f"{names.LEGACY_1X_SPECS}/{SLUG}/adr/0001-feed-format.md": "# Feed format\n\nJSON lines.\n",
    f"{names.LEGACY_1X_SPECS}/{SLUG}/notes.md": "Side notes on the feed.\n",
    f"{names.LEGACY_1X_NOTES}/2026-10-02-kickoff.md": "# Kickoff\n\nThe feed comes nightly. token=abcdef0123456789\n",
    f"{names.LEGACY_1X_SOURCES}/partner-mail/mail.txt": "From person B: the feed moves to 02:00.\n",
    f"{names.LEGACY_1X_RESEARCH}/feeds.md": "# Feed formats\n\nJSON lines or CSV.\n",
    f"{names.LEGACY_1X_SYSTEM}/architecture.md": "# Architecture\n\n- gateway: pulls the feed.\n",
    f"{names.LEGACY_1X_SYSTEM}/repos.md": "# Repos\n\n- sample-repo\n",
    names.LEGACY_1X_MARKS: "# Marks\n\n- sample-dev | azure | subscription | dev\n- sample-thing | dev\n",
    names.LEGACY_1X_PROMOTION: ("# Promotion\n\n- sample-repo | develop | test | pipeline pipelines/cd.yml, stage Test\n"
                                "- sample-repo | main | prod (after test) | pipeline orders-cd, stage Prod\n"),
    f"{names.LEGACY_1X_DESIGNS}/checkout/design.md": "# Checkout flow\n\nOne page.\n",
    names.LEGACY_1X_KIT: json.dumps({"schema": 1, "vendors": ["cursor", "claude", "codex"]}) + "\n",
    names.LEGACY_1X_FLAGS: json.dumps({"kit2": True, "early-words": True}) + "\n",
    names.LEGACY_1X_CHAIN: json.dumps({"method": "squash"}) + "\n",
    ONE_X_TODOS[0]: "# Team todos\n\n" + TEAM_TODO,
    ONE_X_TODOS[1]: "# Personal todos\n\n" + MY_TODO,
    f"{names.LEGACY_1X_DIR}/.gitignore": "todos.local.md\nflags.local.json\n",
}
BINARY = f"{names.LEGACY_1X_SOURCES}/partner-mail/logo.png"
# 2.0.0-alpha.48: a promotion line in the x (after y) form that names its YAML file, and a spec with an answered
# question, a See also line under it and one under no question.
PROMOTION_AFTER = ("# Promotion\n\n- sample-repo | develop | test | pipeline pipelines/cd.yml, stage Test\n"
                   "- sample-repo | main | prod (after test) | pipeline pipelines/cd.yml, stage Prod\n")
SPEC_ANSWERED = """# Feed intake

## Problem

The partner feed arrives late.

See also: the partner mail from person B

## Open questions

- Which feed format comes first?
  - Blocks: T2
- Which window does the feed use?
  - Answered: Nightly at 02:00, from person B.
  - See also: F-0035
"""


@unittest.skipUnless(shutil.which("git"), "the move commits through git")
class MoveFrom1x(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        new_repo(self.root)
        git(self.root, "config", "user.name", "person A")
        self.assertEqual(run(self.root, "init").returncode, 0)
        write(self.root, ONE_X)
        (self.root / BINARY).write_bytes(b"\x89PNG\x00\x01binary")
        self.head = commit_all(self.root, "1.x state")

    def move(self, *words: str) -> dict:
        out = run(self.root, "import-1x", *words)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def events(self, name: str = "events.jsonl") -> list[dict]:
        path = self.root / PROJECT_DIR / name
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] \
            if path.exists() else []

    def of(self, kind: str) -> list[dict]:
        return [event["data"] for event in self.events() if event["type"] == kind]

    def test_one_preview_one_yes_one_commit(self):
        before = {path.relative_to(self.root).as_posix(): path.read_bytes() for path in self.root.rglob("*")
                  if path.is_file() and ".git" not in path.parts}
        preview = self.move("with-designs")
        after = {path.relative_to(self.root).as_posix(): path.read_bytes() for path in self.root.rglob("*")
                 if path.is_file() and ".git" not in path.parts}
        self.assertEqual(before, after)
        self.assertEqual(preview["wrote"], [])
        self.assertIn("Move this repo from kit 1.x now?", preview["text"])
        self.assertIn("`python -m crav1_2 import-1x with-designs yes`", preview["text"])
        self.assertIn("(Recommended)", preview["text"])
        self.assertIn(f"`{BINARY}`: not UTF-8 text", preview["text"])
        logged = len(self.events())
        done = self.move("with-designs", "yes")
        self.assertTrue(done["commit"])
        # One import commit holds every write and removal; the kit's record commit after it holds only the log
        # line naming it (a commit cannot name its own hash).
        self.assertEqual(git(self.root, "rev-list", "--count", f"{self.head}..HEAD").strip(), "2")
        self.assertEqual(git(self.root, "show", "--name-only", "--format=", "HEAD").split(),
                         [f"{PROJECT_DIR}/events.jsonl"])
        self.assertEqual(self.events()[-1]["type"], "commit.created")
        changed = git(self.root, "show", "--no-renames", "--name-status", "--format=", "HEAD~1")
        self.assertIn(f"A\t{SPECS_DIR}/{SLUG}/spec.md", changed)
        self.assertIn(f"D\t{names.LEGACY_1X_SPECS}/{SLUG}/spec.md", changed)
        self.assertEqual(git(self.root, "status", "--porcelain", "--", names.LEGACY_1X_SPECS, SPECS_DIR).strip(), "")
        self.assertGreater(len(self.events()), logged)
        # A second run finds nothing to do and commits nothing.
        again = self.move("with-designs", "yes")
        self.assertIn("Nothing to import", again["text"])
        self.assertEqual(git(self.root, "rev-list", "--count", f"{self.head}..HEAD").strip(), "2")
        # What came across: the spec, the plan, a spec part, the notes with flat redacted copies, the system notes,
        # the environment lines, the design topic.
        spec = (self.root / SPECS_DIR / SLUG / "spec.md").read_text(encoding="utf-8")
        self.assertIn("The partner feed arrives late.", spec)
        self.assertTrue((self.root / SPECS_DIR / SLUG / "plan.md").is_file())
        self.assertTrue((self.root / SPECS_DIR / SLUG / "adr" / "0001-feed-format.md").is_file())
        notes = {rec["note"]: rec for rec in self.of("note.added")}
        self.assertIn("2026-10-02-kickoff", notes)
        kickoff = self.root / names.SOT_DIR / "2026-10-02-kickoff"
        self.assertEqual(sorted(path.name for path in kickoff.iterdir()), ["2026-10-02-kickoff.md", "note.md"])
        self.assertNotIn("abcdef0123456789", (kickoff / "2026-10-02-kickoff.md").read_text(encoding="utf-8"))
        mail = next(note for note in notes if note.endswith("-partner-mail"))
        self.assertEqual(notes[mail]["files"], ["note.md", "mail.txt"])
        self.assertTrue((self.root / BINARY).is_file())  # a binary stays where it was, never copied
        self.assertTrue((self.root / SYSTEM_DIR / "architecture.md").is_file())
        self.assertFalse((self.root / SYSTEM_DIR / "repos.md").exists())
        self.assertEqual([(rec["env"], rec["host"], rec["kind"]) for rec in self.of("env.marked")],
                         [("sample-dev", "azure", "subscription")])
        self.assertEqual([(rec["pipeline"], rec["env"]) for rec in self.of("promotion.lined")],
                         [("pipelines/cd.yml", "test")])
        self.assertIn("map-cicd", done["text"])
        self.assertEqual([rec["topic"] for rec in self.of("design.opened")], ["checkout"])
        self.assertTrue((self.root / names.DESIGN_DIR / "checkout" / "exports" / "design.md").is_file())
        # The spec's text as events: held and open questions, the approval and its yes, a verify row, the Synced at
        # line and the pull request note.
        questions = {rec["text"]: rec for rec in self.of("question.opened")}
        self.assertEqual(set(questions), {"Which feed format comes first?", "Who reads the alerts?"})
        held = self.of("question.held")
        self.assertEqual([(rec["question"], rec["scope"]) for rec in held],
                         [(questions["Which feed format comes first?"]["question"], "full")])
        approval = self.of("approval.requested")[0]
        self.assertEqual(approval["role"], "person B")
        self.assertEqual(self.of("approval.recorded")[0]["who"], "person B")
        self.assertEqual([rec["result"] for rec in self.of("verify.recorded")], ["verified"])
        self.assertEqual(self.of("scan.done"), [{"repo": "sample-repo", "covered": ["00344be"], "imported": 0}])
        self.assertEqual([rec["number"] for rec in self.of("pr.opened")], [12])
        self.assertEqual(len(self.of("claim.taken")), 1)

    def test_move_refuses_before_any_write_when_a_target_exists(self):
        """2.0.0-alpha.48 (2.10, 3.18): every target is checked before the first write; a clash writes nothing."""
        export = f"{names.DESIGN_DIR}/checkout/exports/design.md"
        write(self.root, {export: "# Already here\n", f"{SPECS_DIR}/{SLUG}/notes.md": "2.0 side\n"})
        # A slug in both spec folders, too: the refusal lists every problem at once.
        make_2_0_spec(self.root, SLUG, "# Feed intake\n")
        commit_all(self.root, "a clashing export and spec")
        log = self.root / PROJECT_DIR / "events.jsonl"
        before_log = log.read_bytes()
        before = {path.relative_to(self.root).as_posix(): path.read_bytes() for path in self.root.rglob("*")
                  if path.is_file() and ".git" not in path.parts}
        head = git(self.root, "rev-parse", "HEAD")
        for words in (("with-designs",), ("with-designs", "yes")):
            refused = run(self.root, "import-1x", *words)
            self.assertEqual(refused.returncode, 2, refused.stdout)
            self.assertIn("nothing was written", refused.stderr)
            self.assertIn(f"both the 1.x specs folder and the 2.0 specs hold {SLUG}", refused.stderr)
            self.assertIn(f"`{export}` already exists", refused.stderr)
        self.assertEqual(log.read_bytes(), before_log)
        after = {path.relative_to(self.root).as_posix(): path.read_bytes() for path in self.root.rglob("*")
                 if path.is_file() and ".git" not in path.parts}
        self.assertEqual(after, before)
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), head)

    def not_kept(self, *words: str) -> list[str]:
        preview = self.move(*words)
        text = preview["text"]
        self.assertIn("What the move does not keep:", text)
        section = text.split("What the move does not keep:\n", 1)[1].split("\n\n", 1)[0].splitlines()
        self.assertEqual(section, preview["not_kept"])
        return section

    def test_preview_lists_every_lossy_point(self):
        """2.0.0-alpha.48 (3.3, 3.15, 3.18): one line per lossy point, with the file and line it comes from."""
        write(self.root, {names.LEGACY_1X_PROMOTION: PROMOTION_AFTER})
        commit_all(self.root, "a yaml promotion line in the after form")
        rows = self.not_kept("with-designs")
        joined = "\n".join(rows)
        self.assertIn(f"`{names.LEGACY_1X_KIT}:1`: the vendors cursor, claude, codex are dropped", joined)
        self.assertIn(f"`{names.LEGACY_1X_CHAIN}:1`: it said squash; kit 2.0 merges", joined)
        self.assertIn(f"`{names.LEGACY_1X_SPECS}/{SLUG}/spec.md:9`: Blocks T2 becomes a whole-spec hold", joined)
        self.assertIn(f"`{names.LEGACY_1X_PROMOTION}:4`: `prod (after test)`", joined)
        self.assertIn(f"`{BINARY}`: a binary or non-UTF-8 file", joined)
        self.assertEqual(len(rows), 5, rows)
        # The 1.x move itself is as built: the same preview still lists what stays and what it carries.
        self.assertIn("Left as they are:", self.move("with-designs")["text"])

    def test_after_form_promotion_line_flagged(self):
        write(self.root, {names.LEGACY_1X_PROMOTION: PROMOTION_AFTER})
        commit_all(self.root, "a yaml promotion line in the after form")
        rows = [row for row in self.not_kept() if names.LEGACY_1X_PROMOTION in row]
        self.assertEqual(len(rows), 1, rows)
        self.assertIn("2.0 ranks promotion lines by their order in the file", rows[0])
        self.assertIn("`(after test)` part is dropped", rows[0])
        # The line still becomes a promotion line, without the after part.
        self.move("yes")
        lined = self.of("promotion.lined")
        self.assertIn("prod", [row["env"] for row in lined])

    def test_binary_left_out_named_in_preview(self):
        rows = self.not_kept()
        self.assertIn(f"- `{BINARY}`: a binary or non-UTF-8 file; it is left out of the 2.0 folders.", rows)
        self.move("yes")
        self.assertFalse(any(path.name == Path(BINARY).name for path in (self.root / names.CONTENT_ROOT).rglob("*")))

    def answered_spec(self) -> None:
        write(self.root, {f"{names.LEGACY_1X_SPECS}/{SLUG}/spec.md": SPEC_ANSWERED})
        commit_all(self.root, "an answered 1.x question")

    def test_answered_question_becomes_events(self):
        """2.0.0-alpha.48 (3.16): an answered 1.x question arrives as question.opened, then question.answered."""
        self.answered_spec()
        preview = self.move()
        self.assertIn('- question.answered: "Which window does the feed use?" answered', preview["text"])
        self.move("yes")
        events = self.events()
        opened = [event for event in events if event["type"] == "question.opened"
                  and event["data"]["text"] == "Which window does the feed use?"]
        self.assertEqual(len(opened), 1)
        qid = opened[0]["data"]["question"]
        answered = [event for event in events if event["type"] == "question.answered"]
        self.assertEqual([event["data"]["question"] for event in answered], [qid])
        self.assertEqual(answered[0]["data"]["answer"], "Nightly at 02:00, from person B.")
        self.assertLess(events.index(opened[0]), events.index(answered[0]))
        # No hold for an answered question, and every event carries the importing user.
        self.assertNotIn(qid, [row["question"] for row in self.of("question.held")])
        self.assertTrue(all(event.get("for") for event in events))
        again = self.move()
        self.assertNotIn("question.answered", again["text"])

    def test_see_also_becomes_refs(self):
        self.answered_spec()
        rows = self.not_kept()
        # The see-also under no answered question stays in the spec text and is listed; the attached one is not.
        self.assertIn(f"- `{names.LEGACY_1X_SPECS}/{SLUG}/spec.md:7`: a See also line with no answered question",
                      "\n".join(rows))
        self.assertFalse(any(":15`" in row for row in rows), rows)
        self.move("yes")
        answered = self.of("question.answered")
        self.assertEqual(answered[0]["refs"], ["F-0035"])
        moved = (self.root / SPECS_DIR / SLUG / "spec.md").read_text(encoding="utf-8")
        self.assertIn("See also: the partner mail from person B", moved)

    def test_no_1x_file_left_that_2_0_reads(self):
        self.move("with-designs", "yes")
        for root in names.MOVE_FROM:
            left = [path.relative_to(self.root).as_posix() for path in (self.root / root).rglob("*")
                    if path.is_file()] if (self.root / root).is_dir() else []
            self.assertEqual(left, [BINARY] if root == names.LEGACY_1X_SOURCES else [], root)
        for rel in (*names.MOVE_FILES, *ONE_X_TODOS):
            self.assertFalse((self.root / rel).exists(), rel)
        self.assertEqual(record_files(self.root), [])
        self.assertEqual(record_files(self.root, names.LEGACY_1X_SPECS), [])
        tasks = (self.root / SPECS_DIR / SLUG / "tasks.md").read_text(encoding="utf-8")
        self.assertTrue(tasks.startswith(f"<!-- generated from {PROJECT_DIR}/events.jsonl"))
        # The moved spec is a 2.0 spec: the 2.0 words read it.
        ready = run(self.root, "ready-check", SLUG)
        self.assertEqual(ready.returncode, 0, ready.stderr)

    def test_todo_content_kept_as_jsonl(self):
        before = {row["id"]: row for row in todos.read_markdown_records(self.root)}
        self.move("yes")
        self.assertIn("td-abc234", (self.root / PROJECT_DIR / "todos.jsonl").read_text(encoding="utf-8"))
        self.assertIn("td-def567", (self.root / PROJECT_DIR / "todos.local.jsonl").read_text(encoding="utf-8"))
        after = {row["id"]: row for row in todos.read_records(self.root)}
        self.assertEqual(set(before), set(after))
        for code, row in before.items():
            self.assertEqual(after[code]["text"], row["text"])
            self.assertEqual(after[code]["scope"], row["scope"])
        listed = json.loads(run(self.root, "todo", "list").stdout)["text"]
        self.assertIn("Ask about the feed header", listed)
        self.assertIn("Read the feed notes", listed)

    def test_inferred_waits_become_explicit_after(self):
        self.move("yes")
        tasks = {rec["label"]: rec for rec in self.of("task.created")}
        runbook, read, alert = (tasks[label]["task"] for label in ("Write the runbook", "Read the feed",
                                                                   "Alert on a late feed"))
        self.assertNotIn("after_tasks", tasks["Write the runbook"])
        # 1.x: T2 had no (after:), so it waited on T1, the task before it. 2.0 never infers that, so it is written.
        self.assertEqual(tasks["Read the feed"]["after_tasks"], [runbook])
        self.assertEqual(tasks["Alert on a late feed"]["after_tasks"], [runbook])
        self.assertNotIn(read, tasks["Alert on a late feed"]["after_tasks"])
        self.assertEqual(alert, self.of("claim.taken")[0]["tasks"][0])

    def test_settings_merged_and_old_files_cleared(self):
        preview = self.move()
        self.assertIn("kit2 is left out", preview["text"])
        self.assertIn("never squashes", preview["text"])
        self.move("yes")
        shared = json.loads((self.root / SETTINGS).read_text(encoding="utf-8"))
        self.assertEqual(shared["chain"], {"method": "merge"})
        self.assertNotIn("flags", shared)
        personal = json.loads((self.root / SETTINGS_LOCAL).read_text(encoding="utf-8"))
        self.assertEqual(personal, {"flags": ["early-words"]})
        for rel in names.MOVE_FILES:
            self.assertFalse((self.root / rel).exists(), rel)
        # The personal file stays out of git; the shared one is in the import commit.
        tracked = git(self.root, "ls-files").split()
        self.assertIn(SETTINGS, tracked)
        self.assertNotIn(SETTINGS_LOCAL, tracked)
        self.assertNotIn(names.LEGACY_1X_KIT, tracked)

    def test_imported_events_carry_importing_user(self):
        git(self.root, "config", "user.name", "person B")
        logged = len(self.events())
        self.move("with-designs", "yes")
        fresh = self.events()[logged:] + self.events("events.local.jsonl")
        self.assertGreater(len(fresh), 10)
        self.assertEqual({event["for"] for event in fresh}, {"person B"})
        self.assertEqual({rec["added_by"] for rec in self.of("note.added")}, {"person B"})


if __name__ == "__main__":
    unittest.main()
