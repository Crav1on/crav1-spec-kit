"""The engine stamp (2.0.0-alpha.10): writers refresh, readers warn once, never downgrade.

A project stamped 2.0.0-alpha.3 meets this engine. A word that writes brings
the stamp up in the same run and says so in one line; a word that writes
nothing prints one warning with the exact `stamp yes` command; `stamp` is dry
until `yes`. An older engine never writes the stamp. The write keeps the
file's other fields and its line endings, and refuses a stamp it cannot read.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import stamp
from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import init_repo, read_events
from crav1_2.schema import utc_at
from crav1_2.version import ENGINE, version_key
from flow_fixtures import FINDING, make_project
from support import SOT, V2, fact_event, note_event, remove, snapshot, temp_dir

OLD = "2.0.0-alpha.3"
NEWER = "9.0.0-alpha.1"
STAMP = f"{PROJECT_DIR}/engine.json"
COMMAND = "`python -m crav1_2 stamp yes`"


def run(repo, *args, stdin: str | None = None):
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "crav1_2", *args],
        cwd=repo,
        input=stdin,
        text=True,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(V2)},
    )


def stamp_text(version: str, eol: str = "\n") -> bytes:
    return ("{" + eol + f'  "engine": "{version}",' + eol + '  "schema": 1' + eol + "}" + eol).encode("utf-8")


def set_stamp(repo: Path, version: str, eol: str = "\n") -> None:
    (repo / PROJECT_DIR /"engine.json").write_bytes(stamp_text(version, eol))


def stamp_of(repo: Path) -> str:
    return json.loads((repo / PROJECT_DIR /"engine.json").read_text(encoding="utf-8"))["engine"]


def stamp_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if "Engine stamp:" in line]


def events_text(*events: dict) -> str:
    return "".join(json.dumps(event, ensure_ascii=False) + "\n" for event in events)


ADD_FACT = json.dumps(
    {
        "title": "Outbound channel",
        "slug": "outbound-channel",
        "date": "2026-11-25",
        "added_by": "Alex Example",
        "extractor": {"passages": [{"kind": "fact", "who": "person A", "quote": "Agreed long term, not in this slice."}]},
    }
)


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "person A",
        "GIT_AUTHOR_EMAIL": "person-a@contoso.example",
        "GIT_COMMITTER_NAME": "person A",
        "GIT_COMMITTER_EMAIL": "person-a@contoso.example",
    }
    out = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True, env=env)
    if check and out.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {out.stderr}")
    return out


def stamp_warnings(stderr: str) -> list[str]:
    """git's line-ending warnings about the stamp. The project folder's `.gitattributes` is fixed LF bytes and is not this change."""
    return [line for line in stderr.splitlines() if "will be replaced" in line and "engine.json" in line]


class Order(unittest.TestCase):
    def test_alpha_numbers_compare_as_numbers(self):
        self.assertGreater(version_key("2.0.0-alpha.10"), version_key("2.0.0-alpha.9"))
        self.assertGreater(version_key("2.0.0-alpha.10"), version_key("2.0.0-alpha.3"))
        self.assertGreater(version_key("2.0.0-beta.1"), version_key("2.0.0-alpha.10"))
        self.assertGreater(version_key("2.0.0"), version_key("2.0.0-alpha.10"))
        self.assertGreater(version_key("2.0.1-alpha.1"), version_key("2.0.0"))
        self.assertGreater(version_key("2.0.0-alpha.1.1"), version_key("2.0.0-alpha.1"))
        self.assertEqual(version_key("2.0.0-alpha.10"), version_key("2.0.0-alpha.10"))
        for bad in ("", "alpha", "2.0", "2.0.0-", "2.0.0-alpha..1", None, 2):
            self.assertIsNone(version_key(bad), bad)

    def test_compare_states(self):
        self.assertEqual(stamp.compare(OLD), "stale")
        self.assertEqual(stamp.compare(NEWER), "older")
        self.assertEqual(stamp.compare(ENGINE), "same")
        self.assertEqual(ENGINE, "2.0.0-alpha.47")
        self.assertEqual(stamp.compare("2.0.0-alpha.9"), "stale")


class Writers(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(remove, self.root)
        init_repo(self.root)
        set_stamp(self.root, OLD)

    def test_append_refreshes_and_says_so(self):
        out = run(self.root, "append", stdin=events_text(note_event()))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(stamp_of(self.root), ENGINE)
        body = json.loads(out.stdout)
        self.assertEqual(body["engine_stamp"], f"Engine stamp: {OLD} to {ENGINE} (one line in `{STAMP}`).")
        self.assertEqual(len(stamp_lines(out.stdout + out.stderr)), 1)

    def test_rebuild_views_lists_the_stamp_as_written(self):
        out = run(self.root, "rebuild-views")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(STAMP, json.loads(out.stdout)["wrote"])
        self.assertEqual(stamp_of(self.root), ENGINE)
        again = json.loads(run(self.root, "rebuild-views").stdout)
        self.assertNotIn(STAMP, again["wrote"])
        self.assertNotIn("engine_stamp", again)

    def test_add_to_sot_keep_puts_one_line_in_its_ending(self):
        out = run(self.root, "add-to-sot", "add-fact", stdin=ADD_FACT)
        self.assertEqual(out.returncode, 0, out.stderr)
        body = json.loads(out.stdout)
        self.assertTrue(body["wrote"])
        self.assertTrue(body["ending"].startswith("Run next:"))
        self.assertEqual(stamp_lines(body["ending"]), [f"Engine stamp: {OLD} to {ENGINE} (one line in `{STAMP}`)."])
        self.assertEqual(stamp_of(self.root), ENGINE)
        plain = run(self.root, "add-to-sot", "add-fact", "plain", stdin=ADD_FACT.replace("outbound-channel", "outbound-two"))
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertEqual(stamp_lines(plain.stdout), [])

    def test_session_word_refreshes(self):
        out = run(self.root, "session-open", "s-0001")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(stamp_of(self.root), ENGINE)
        self.assertEqual(len(stamp_lines(out.stdout)), 1)

    def test_only_the_version_value_changes(self):
        path = self.root / PROJECT_DIR /"engine.json"
        path.write_bytes(b'{\n  "note": "kept",\n  "engine": "2.0.0-alpha.3",\n  "schema": 1,\n  "extra": [1, 2]\n}\n')
        before = snapshot(self.root)
        out = run(self.root, "rebuild-views")
        self.assertEqual(out.returncode, 0, out.stderr)
        after = snapshot(self.root)
        self.assertEqual(
            after[STAMP],
            ('{\n  "note": "kept",\n  "engine": "' + ENGINE + '",\n  "schema": 1,\n  "extra": [1, 2]\n}\n').encode("utf-8"),
        )
        # The gitignored snapshot cache is not part of what a word writes into the repo.
        changed = sorted(rel for rel in after if before.get(rel) != after[rel] and rel != f"{PROJECT_DIR}/snapshot.json")
        self.assertEqual(changed, sorted(json.loads(out.stdout)["wrote"]))
        # The allowed-path rule: the stamp is the one path this adds; views are the word's own.
        self.assertEqual([rel for rel in changed if not rel.startswith(f"{SOT}/")], [STAMP])

    def test_flow_part_event_refreshes(self):
        project = make_project(FINDING)
        self.addCleanup(remove, project)
        set_stamp(project, OLD)
        out = run(project, "part-finish", "tighten-and-plan", "partner-b-feed", "tighten-scope")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(stamp_of(project), ENGINE)
        self.assertEqual(stamp_lines(out.stdout), [f"Engine stamp: {OLD} to {ENGINE} (one line in `{STAMP}`)."])
        self.assertTrue(out.stdout.startswith("Run next:") or "Run next:" in out.stdout)

    def test_a_refused_write_leaves_the_stamp(self):
        before = snapshot(self.root)
        out = run(self.root, "append", stdin='{"v": 9}\n')
        self.assertEqual(out.returncode, 2)
        self.assertEqual(snapshot(self.root), before)

    def test_init_again_refreshes_and_keeps_fields(self):
        path = self.root / PROJECT_DIR /"engine.json"
        path.write_bytes(b'{"engine": "2.0.0-alpha.3", "schema": 1, "note": "kept"}\n')
        out = run(self.root, "init")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(path.read_bytes(), ('{"engine": "' + ENGINE + '", "schema": 1, "note": "kept"}\n').encode())
        self.assertEqual(len(stamp_lines(out.stdout)), 1)


class Readers(unittest.TestCase):
    def setUp(self):
        self.root = make_project(FINDING)
        self.addCleanup(remove, self.root)
        run(self.root, "append", stdin=events_text(note_event(), fact_event()))
        set_stamp(self.root, OLD)

    def test_read_only_words_warn_once_and_write_nothing(self):
        # What the user reads: plain text. The flow words always print text.
        cases = [
            ("show-sot", "plain"),
            ("show-state", "plain"),
            ("ready-check", "partner-b-feed", "plain"),
            ("flow", "plan", "tighten-and-plan", "partner-b-feed"),
            ("flow", "show", "tighten-and-plan"),
            ("parts", "partner-b-feed"),
            ("lint", "plain"),
            ("add-to-sot", "add-fact", "dry-run", "plain"),
        ]
        for words in cases:
            with self.subTest(words=words):
                before = snapshot(self.root)
                out = run(self.root, *words, stdin=ADD_FACT if "add-to-sot" in words else None)
                self.assertIn(out.returncode, (0, 1), out.stderr)
                self.assertEqual(snapshot(self.root), before)
                lines = stamp_lines(out.stdout + out.stderr)
                self.assertEqual(len(lines), 1, out.stdout)
                self.assertIn(COMMAND, lines[0])
                self.assertIn(OLD, lines[0])
                self.assertIn(ENGINE, lines[0])

    def test_json_carries_the_line_in_a_field(self):
        for words in (("show-sot",), ("show-state",), ("ready-check", "partner-b-feed"), ("lint",)):
            with self.subTest(words=words):
                before = snapshot(self.root)
                out = run(self.root, *words)
                body = json.loads(out.stdout)
                self.assertIn(COMMAND, body["engine_stamp"])
                if isinstance(body.get("ending"), str):
                    self.assertEqual(len(stamp_lines(body["ending"])), 1)
                self.assertEqual(snapshot(self.root), before)

    def test_the_warning_names_the_repo_word(self):
        elsewhere = temp_dir()
        self.addCleanup(remove, elsewhere)
        out = run(elsewhere, "show-sot", "plain", "repo", str(self.root))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"`python -m crav1_2 stamp yes repo {self.root}`", out.stdout)

    def test_the_line_comes_after_run_next(self):
        for words in (("ready-check", "partner-b-feed", "plain"), ("flow", "plan", "tighten-and-plan", "partner-b-feed")):
            with self.subTest(words=words):
                out = run(self.root, *words)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(len(stamp_lines(out.stdout)), 1)
                self.assertLess(out.stdout.index("Run next:"), out.stdout.index("Engine stamp:"))
                self.assertTrue(out.stdout.rstrip("\n").splitlines()[-1].startswith("Engine stamp:"))
                self.assertNotIn("\nNext:", out.stdout)
        body = json.loads(run(self.root, "show-sot").stdout)
        if isinstance(body.get("ending"), str):
            self.assertTrue(body["ending"].startswith("Run next:"))


class StampWord(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(remove, self.root)
        init_repo(self.root)
        set_stamp(self.root, OLD)

    def test_dry_by_default_and_writes_only_with_yes(self):
        before = snapshot(self.root)
        dry = run(self.root, "stamp")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertEqual(snapshot(self.root), before)
        body = json.loads(dry.stdout)
        self.assertIs(body["wrote"], False)
        self.assertEqual(body["diff"], [f'-   "engine": "{OLD}",', f'+   "engine": "{ENGINE}",'])
        self.assertIn(COMMAND, body["ending"])
        self.assertNotIn("engine_stamp", body)
        yes = run(self.root, "stamp", "yes")
        self.assertEqual(yes.returncode, 0, yes.stderr)
        body = json.loads(yes.stdout)
        self.assertEqual(body["wrote"], [STAMP])
        self.assertEqual(stamp_lines(body["ending"]), [f"Engine stamp: {OLD} to {ENGINE} (one line in `{STAMP}`)."])
        self.assertEqual(stamp_of(self.root), ENGINE)
        after = snapshot(self.root)
        self.assertEqual(sorted(rel for rel in after if before.get(rel) != after[rel]), [STAMP])
        same = json.loads(run(self.root, "stamp").stdout)
        self.assertIn("nothing needed", same["ending"])
        self.assertNotIn("engine_stamp", same)

    def test_options_are_words(self):
        out = run(self.root, "stamp", "--yes")
        self.assertEqual(out.returncode, 2)
        self.assertEqual(stamp_of(self.root), OLD)
        out = run(self.root, "stamp", "now")
        self.assertEqual(out.returncode, 2)
        self.assertEqual(stamp_of(self.root), OLD)

    def test_needs_init(self):
        bare = temp_dir()
        self.addCleanup(remove, bare)
        out = run(bare, "stamp")
        self.assertEqual(out.returncode, 2)
        self.assertIn("run init first", out.stderr)
        self.assertFalse((bare / PROJECT_DIR).exists())


class OlderEngine(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(remove, self.root)
        init_repo(self.root)
        set_stamp(self.root, NEWER)

    def test_never_writes_and_warns(self):
        original = (self.root / PROJECT_DIR /"engine.json").read_bytes()
        out = run(self.root, "append", stdin=events_text(note_event()))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(len(read_events(self.root)), 1)
        self.assertEqual((self.root / PROJECT_DIR /"engine.json").read_bytes(), original)
        lines = stamp_lines(json.loads(out.stdout)["engine_stamp"])
        self.assertEqual(len(lines), 1)
        self.assertIn(NEWER, lines[0])
        self.assertIn("not changed", lines[0])
        for words in (("show-sot", "plain"), ("rebuild-views",), ("stamp",), ("stamp", "yes"), ("init",)):
            with self.subTest(words=words):
                out = run(self.root, *words)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual((self.root / PROJECT_DIR /"engine.json").read_bytes(), original)
                self.assertLessEqual(len(stamp_lines(out.stdout)), 1)
        self.assertIn("older", json.loads(run(self.root, "stamp", "yes").stdout)["ending"])

    def test_in_process_writer_records_once(self):
        stamp.reset()
        from crav1_2.repo import rebuild_views

        rebuild_views(self.root)
        rebuild_views(self.root)
        self.assertEqual(stamp.take(self.root)["kind"], "older")
        self.assertIsNone(stamp.take(self.root))


class Equal(unittest.TestCase):
    def test_equal_versions_are_silent(self):
        root = make_project(FINDING)
        self.addCleanup(remove, root)
        original = (root / PROJECT_DIR /"engine.json").read_bytes()
        for words, stdin in (
            (("append",), events_text(note_event())),
            (("rebuild-views",), None),
            (("show-sot", "plain"), None),
            (("ready-check", "partner-b-feed"), None),
            (("flow", "plan", "tighten-and-plan", "partner-b-feed"), None),
            (("part-finish", "tighten-and-plan", "partner-b-feed", "tighten-scope"), None),
        ):
            with self.subTest(words=words):
                out = run(root, *words, stdin=stdin)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(stamp_lines(out.stdout + out.stderr), [])
                self.assertEqual((root / PROJECT_DIR /"engine.json").read_bytes(), original)


class Malformed(unittest.TestCase):
    BAD = (b'{"engine": "2.0.0-alpha.3",', b"[1, 2]\n", b'{"engine": "dev"}\n', b'{"schema": 1}\n', b"\xff\xfe{}\n")

    def test_refused_and_left_untouched(self):
        for bad in self.BAD:
            with self.subTest(bad=bad):
                root = temp_dir()
                self.addCleanup(remove, root)
                init_repo(root)
                (root / PROJECT_DIR /"engine.json").write_bytes(bad)
                before = snapshot(root)
                for words, stdin in ((("append",), events_text(note_event())), (("rebuild-views",), None),
                                     (("stamp", "yes"), None), (("init",), None),
                                     (("add-to-sot", "add-fact"), ADD_FACT)):
                    out = run(root, *words, stdin=stdin)
                    self.assertEqual(out.returncode, 2, (words, out.stdout))
                    self.assertIn("cannot be read", out.stderr)
                    self.assertIn(f"git checkout -- {PROJECT_DIR}/engine.json", out.stderr)
                    self.assertNotIn("Traceback", out.stderr)
                    self.assertEqual(snapshot(root), before, words)
                reader = run(root, "show-sot", "plain")
                self.assertEqual(reader.returncode, 0, reader.stderr)
                self.assertEqual(len(stamp_lines(reader.stdout)), 1)
                self.assertIn("cannot be read", reader.stdout)
                self.assertEqual(snapshot(root), before)


class LineEndings(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(remove, self.root)

    def raw(self) -> bytes:
        return (self.root / PROJECT_DIR /"engine.json").read_bytes()

    def assert_only(self, data: bytes, eol: bytes) -> None:
        crlf = data.count(b"\r\n")
        lf = data.count(b"\n") - crlf
        if eol == b"\r\n":
            self.assertEqual(lf, 0, data)
            self.assertGreater(crlf, 0, data)
        else:
            self.assertEqual(crlf, 0, data)
            self.assertNotIn(b"\r", data)
            self.assertGreater(lf, 0, data)

    def test_crlf_stays_crlf_and_lf_stays_lf(self):
        init_repo(self.root)
        for eol in ("\r\n", "\n"):
            with self.subTest(eol=eol):
                set_stamp(self.root, OLD, eol)
                out = run(self.root, "rebuild-views")
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(self.raw(), stamp_text(ENGINE, eol))
                self.assert_only(self.raw(), eol.encode())

    def test_new_file_follows_gitattributes(self):
        for line, eol in (("* text=auto eol=crlf\n", b"\r\n"), ("*.json text eol=lf\n", b"\n"),
                          (f"{PROJECT_DIR}/engine.json eol=crlf\n", b"\r\n"),
                          ("* eol=crlf\n*.json -text\n", None)):
            with self.subTest(line=line):
                root = temp_dir()
                self.addCleanup(remove, root)
                (root / ".gitattributes").write_text(line, encoding="utf-8")
                init_repo(root)
                data = (root / PROJECT_DIR /"engine.json").read_bytes()
                self.assert_only(data, eol or os.linesep.encode())
                self.assertEqual(json.loads(data)["engine"], ENGINE)

    def test_new_file_without_gitattributes_follows_the_event_log(self):
        (self.root / PROJECT_DIR).mkdir()
        (self.root / PROJECT_DIR /"events.jsonl").write_bytes(b'{"a": 1}\r\n{"b": 2}\r\n')
        self.assertEqual(stamp.repo_eol(self.root), "\r\n")
        (self.root / PROJECT_DIR /"events.jsonl").write_bytes(b'{"a": 1}\n')
        self.assertEqual(stamp.repo_eol(self.root), "\n")
        (self.root / PROJECT_DIR /"events.jsonl").write_bytes(b"")
        self.assertEqual(stamp.repo_eol(self.root), os.linesep)

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_git_sees_no_line_ending_or_whitespace_warning(self):
        # CRLF in the working tree under core.autocrlf (the Windows case) and under eol=crlf;
        # LF with no conversion. A refresh and a new file each stage and diff clean.
        for setup, eol in ((("core.autocrlf", "true"), "\r\n"), (None, "\n"), ("attr", "\r\n")):
            with self.subTest(setup=setup):
                root = temp_dir()
                self.addCleanup(remove, root)
                git(root, "init", "-q")
                if isinstance(setup, tuple):
                    git(root, "config", *setup)
                if setup == "attr":
                    (root / ".gitattributes").write_text("*.json text eol=crlf\n", encoding="utf-8")
                init_repo(root)
                path = root / PROJECT_DIR /"engine.json"
                self.assert_only(path.read_bytes(), b"\r\n" if setup == "attr" else os.linesep.encode())
                path.write_bytes(stamp_text(OLD, eol))
                added = git(root, "add", "-A")
                self.assertEqual(stamp_warnings(added.stderr), [])
                git(root, "commit", "-q", "-m", "contoso stamp at alpha.3")
                out = run(root, "rebuild-views")
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assert_only(path.read_bytes(), eol.encode())
                self.assertEqual(git(root, "diff", "--check", check=False).stdout, "")
                diff = git(root, "diff", "--", STAMP).stdout
                self.assertEqual([line for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")],
                                 [f'-  "engine": "{OLD}",', f'+  "engine": "{ENGINE}",'])
                added = git(root, "add", "-A")
                self.assertEqual(stamp_warnings(added.stderr), [])
                self.assertEqual(git(root, "diff", "--cached", "--check", check=False).stdout, "")


class MergeAndFold(unittest.TestCase):
    def test_fold_is_the_same_with_and_without_the_stamp_change(self):
        events = [note_event(1), fact_event(2)]
        stale = temp_dir()
        fresh = temp_dir()
        self.addCleanup(remove, stale)
        self.addCleanup(remove, fresh)
        init_repo(stale)
        init_repo(fresh)
        set_stamp(stale, OLD)
        for root in (stale, fresh):
            out = run(root, "append", stdin=events_text(*events))
            self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(stamp_of(stale), ENGINE)
        self.assertEqual((stale / PROJECT_DIR /"events.jsonl").read_bytes(), (fresh / PROJECT_DIR /"events.jsonl").read_bytes())
        self.assertEqual(fold_events(read_events(stale)), fold_events(read_events(fresh)))
        self.assertEqual(json.loads(run(stale, "show-state").stdout), json.loads(run(fresh, "show-state").stdout))

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_two_branches_merge_the_log_and_the_stamp(self):
        root = temp_dir()
        self.addCleanup(remove, root)
        git(root, "init", "-q", "-b", "main")
        init_repo(root)
        set_stamp(root, OLD)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "contoso base at alpha.3")
        git(root, "checkout", "-q", "-b", "feature/some-feature")
        self.assertEqual(run(root, "append", stdin=events_text(note_event(1))).returncode, 0)
        git(root, "commit", "-q", "-am", "note on the feature branch")
        git(root, "checkout", "-q", "main")
        self.assertEqual(stamp_of(root), OLD)
        # main appends with no stamp change: an equal engine stamp is written by hand here.
        set_stamp(root, ENGINE)
        self.assertEqual(run(root, "append", stdin=events_text(fact_event(2))).returncode, 0)
        git(root, "commit", "-q", "-am", "fact on main")
        merged = git(root, "merge", "--no-edit", "feature/some-feature", check=False)
        self.assertEqual(merged.returncode, 0, merged.stdout + merged.stderr)
        self.assertEqual(stamp_of(root), ENGINE)
        # Appended lines carry their time in UTC with Z (2.0.0-alpha.11).
        expected = fold_events([dict(event, at=utc_at(event["at"])) for event in (note_event(1), fact_event(2))])
        self.assertEqual(fold_events(read_events(root)), expected)
        plain = temp_dir()
        self.addCleanup(remove, plain)
        init_repo(plain)
        run(plain, "append", stdin=events_text(fact_event(2)))
        run(plain, "append", stdin=events_text(note_event(1)))
        self.assertEqual(fold_events(read_events(plain)), expected)


class InProcess(unittest.TestCase):
    def test_a_malformed_stamp_stops_the_first_write(self):
        root = temp_dir()
        self.addCleanup(remove, root)
        init_repo(root)
        (root / PROJECT_DIR /"engine.json").write_bytes(b"not json\n")
        from crav1_2.repo import append_events

        with self.assertRaises(EngineError):
            append_events(root, [note_event()])
        self.assertEqual(read_events(root), [])


if __name__ == "__main__":
    unittest.main()
