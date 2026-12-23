"""Kit 1.230.0: fixes from a maintainer review of one 1.x design session.

Synthetic fixtures only (topic sample-topic, neutral decisions and roles).
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
DESIGN_SKILL = SK / "crav1-design-architecture"
DESIGN = DESIGN_SKILL / "scripts/design_run.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


dr = load(DESIGN, "design_run_1230")

TOPIC = "sample-topic"
FIRST, SECOND, THIRD = "Resilience level", "Where the API gateway runs", "Who runs the network rules"
GOAL = {"ask": "move the API gateway", "end_goal": "The API gateway runs where it is easy to operate.",
        "drivers": ["One team runs the gateway."], "constraints": ["Test comes before production."],
        "criteria": ["Easy to operate"], "design": "gateway-first", "decisions": [FIRST, SECOND, THIRD]}
SETTLE = {"chosen": "Zone redundant", "options": [{"name": "Zone redundant"}, {"name": "Single zone"}],
          "why": "one zone may fail", "deciders": "person A", "end_state": "The gateway runs in two zones."}


def run(root, *args, inp=None):
    argv = ["--root", str(root)] + list(args)
    if inp is not None:
        f = Path(root) / ".input.json"
        f.write_text(json.dumps(inp), encoding="utf-8")
        argv += ["--input", str(f)]
    out = io.StringIO()
    with redirect_stdout(out):
        code = dr.main(argv)
    (Path(root) / ".input.json").unlink(missing_ok=True)
    return code, out.getvalue()


def run_next_command(text: str) -> str:
    lines = text.splitlines()
    start = lines.index("Run next:")
    return next(line.strip("`") for line in lines[start + 1:] if line.startswith("`"))


class DesignCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "docs/architecture").mkdir(parents=True)
        (self.root / "docs/architecture/spec.md").write_text("# Architecture\n\n## Confirmed\n\n- gateway runs.\n",
                                                             encoding="utf-8")
        self.ok("create", "--topic", TOPIC, inp=GOAL)

    def tearDown(self):
        self._tmp.cleanup()

    def ok(self, *args, inp=None):
        code, out = run(self.root, *args, inp=inp)
        self.assertEqual(code, 0, out)
        return json.loads(out) if out.strip().startswith("{") else out

    def status(self) -> str:
        return dr.load_session(self.root, TOPIC)["status"]

    def follow(self, command: str):
        """Run a printed command the way the skill routes it: the word after the topic picks the move."""
        words = command.split()
        self.assertEqual(words[:2], ["/crav1-design-architecture", TOPIC], command)
        word = words[2] if len(words) > 2 else ""
        move = dr.cmd_route(type("A", (), {"word": word, "idea": "", "headless": False})()) if word else "screen"
        return self.ok(move, "--topic", TOPIC)


# ---------- 1. Opening a parked session ----------

class ParkedRunNextOpens(DesignCase):
    def test_run_next_on_the_parked_screen_unparks(self):
        screen = self.ok("park", "--topic", TOPIC)["screen"]
        self.assertEqual(self.status(), "parked")
        command = run_next_command(screen)
        self.assertEqual(command, f"/crav1-design-architecture {TOPIC} reopen")
        out = self.follow(command)
        self.assertEqual(self.status(), "open")
        self.assertTrue(out.startswith(f"**Design session open: {TOPIC}**"), out)
        self.assertEqual(dr.Topic(self.root, TOPIC).design("gateway-first")["status"], "open")

    def test_parked_screen_never_recommends_a_move_that_leaves_it_parked(self):
        self.ok("park", "--topic", TOPIC)
        for screen in (self.ok("screen", "--topic", TOPIC), self.ok("resume", "--topic", TOPIC),
                       self.ok("ending", "--topic", TOPIC, inp={"phase": "design", "parked": True})):
            self.assertEqual(self.status(), "parked")
            command = run_next_command(screen)
            self.follow(command)
            self.assertNotEqual(self.status(), "parked", command)
            self.ok("park", "--topic", TOPIC)

    def test_the_plain_command_still_leaves_it_parked(self):
        self.ok("park", "--topic", TOPIC)
        self.follow(f"/crav1-design-architecture {TOPIC}")
        self.assertEqual(self.status(), "parked")


# ---------- 2. Each step loads only the reference it needs ----------

def _help(move: str) -> str:
    out = io.StringIO()
    with redirect_stdout(out):
        try:
            dr.main([move, "--help"])
        except SystemExit:
            pass
    return out.getvalue()


class LoadPath(unittest.TestCase):
    skill = (DESIGN_SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_usage_lines_match_the_script(self):
        block = re.search(r"```text\n(.*?)```", self.skill.split("## Load only the chosen path")[1], re.S).group(1)
        moves = {}
        for line in block.splitlines():
            found = re.match(r"<py> scripts/design_run\.py (\S+) (.*)$", line)
            self.assertTrue(found, line)
            moves[found.group(1)] = found.group(2)
        self.assertEqual(sorted(moves), ["add-decision", "note", "settle"])
        for move, args in moves.items():
            usage = _help(move)
            for flag in re.findall(r"--[a-z-]+", args):
                self.assertIn(flag, usage, f"{move} {flag}")
            for kind in re.findall(r"--kind ([a-z|]+)", args):
                for word in kind.split("|"):
                    self.assertIn(word, usage)
        self.assertIn("`settle.json`: `chosen`", self.skill)

    def test_each_path_names_its_own_reference_only(self):
        section = self.skill.split("## Load only the chosen path")[1].split("\n## ")[0]
        bullets = [ln for ln in section.splitlines() if ln.startswith("- **")]
        self.assertEqual(len(bullets), 5)
        screen, decision, steps, go_ahead, other = bullets
        self.assertIn("No reference.", screen)
        self.assertNotIn("references/", screen)
        self.assertEqual(re.findall(r"references/\S+\.md", decision), ["references/session.md", "references/options.md"])
        self.assertEqual(re.findall(r"references/\S+\.md", steps), ["references/flow.md"])
        self.assertEqual(re.findall(r"references/\S+\.md", go_ahead), ["references/go-ahead.md"])
        self.assertEqual(re.findall(r"references/\S+\.md", other), ["references/inputs.md"])
        self.assertNotIn("Read `references/flow.md` for the steps", self.skill)
        self.assertNotIn("only when you call the script", self.skill)

    def test_read_first_list_is_the_skill_page_alone(self):
        lint = load(ROOT / "scripts/kit-lint.py", "kit_lint_1230")
        self.assertEqual(lint.read_first_files(str(DESIGN_SKILL)), ["SKILL.md"])

    def test_skill_page_stays_under_the_limit(self):
        self.assertLess(len(self.skill.split()), 1950)


# ---------- 3. settle takes a bare letter ----------

VARIANTS = [{"name": "A: Inline retry"}, {"name": "A with overwrite: Inline retry, last write wins"},
            {"name": "B: Retry queue"}]


class BareLetter(unittest.TestCase):
    def test_exact_label_wins_over_a_longer_variant(self):
        self.assertEqual(dr.match_option("A", VARIANTS), "A: Inline retry")
        self.assertEqual(dr.match_option("a", VARIANTS), "A: Inline retry")
        self.assertEqual(dr.match_option("A with overwrite", VARIANTS), VARIANTS[1]["name"])
        self.assertEqual(dr.match_option("B", VARIANTS), "B: Retry queue")
        # Plain names work the same way: an exact name beats a prefix.
        self.assertEqual(dr.match_option("A", [{"name": "A"}, {"name": "A with overwrite"}]), "A")
        self.assertEqual(dr.option_label("Option B (Recommended)"), "Option B")
        self.assertEqual(dr.option_label("C — Event bus"), "C")

    def test_prefix_still_works_when_nothing_matches_exactly(self):
        self.assertEqual(dr.match_option("Your idea", [{"name": "One store"}, {"name": "Your idea keeps the queue"}]),
                         "Your idea keeps the queue")
        self.assertEqual(dr.match_option("B: Retry", VARIANTS), "B: Retry queue")

    def test_true_ambiguity_lists_the_full_labels(self):
        with self.assertRaises(dr.Refused) as caught:
            dr.match_option("A w", [{"name": "A with overwrite"}, {"name": "A with merge"}])
        text = str(caught.exception)
        self.assertIn('chosen option "A w" matches more than one option. Use one full label:', text)
        self.assertIn('"A with overwrite"; "A with merge"', text)
        with self.assertRaises(dr.Refused) as caught:
            dr.match_option("A", [{"name": "A: Inline retry"}, {"name": "A: Inline retry, logged"}])
        self.assertIn('"A: Inline retry"; "A: Inline retry, logged"', str(caught.exception))

    def test_a_miss_still_lists_the_accepted_names(self):
        with self.assertRaises(dr.Refused) as caught:
            dr.match_option("C", VARIANTS)
        self.assertIn("does not match one option. Accepted: A: Inline retry, A with overwrite", str(caught.exception))


class BareLetterSettle(DesignCase):
    def test_settle_with_a_bare_letter_writes_the_full_option(self):
        data = {"chosen": "A", "options": VARIANTS, "why": "it is simplest", "deciders": "person A",
                "end_state": "Retries stay inline."}
        out = self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=data)
        adr = (self.root / out["adr"]).read_text(encoding="utf-8")
        self.assertIn('Chosen option: "A: Inline retry"', adr)

    def test_ambiguous_settle_writes_nothing(self):
        before = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        data = {"chosen": "A w", "options": [{"name": "A with overwrite"}, {"name": "A with merge"}], "why": "x"}
        code, _out = run(self.root, "settle", "--topic", TOPIC, "--decision", FIRST, inp=data)
        self.assertEqual(code, 2)
        after = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        self.assertEqual(before, after)


# ---------- 4. Re-settling reuses the decision's draft ADR ----------

class ReSettleAdr(DesignCase):
    def adrs(self) -> list[str]:
        folder = self.root / f"docs/architecture/designs/{TOPIC}/designs/gateway-first/adr"
        return sorted(p.name for p in folder.glob("*.md"))

    def test_resettle_under_a_new_title_leaves_one_adr(self):
        first = self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Run the gateway in two zones"))
        self.assertEqual(self.adrs(), ["run-the-gateway-in-two-zones.md"])
        again = dict(SETTLE, chosen="Single zone", adr_title="Run the gateway in one zone", why="cost comes first")
        out = self.ok("settle", "--topic", TOPIC, "--decision", FIRST, "--revisit-yes", inp=again)
        self.assertEqual(self.adrs(), ["run-the-gateway-in-one-zone.md"])
        self.assertEqual(out["adr_replaced"], first["adr"].replace(os.sep, "/"))
        text = (self.root / out["adr"]).read_text(encoding="utf-8")
        self.assertIn('Chosen option: "Single zone"', text)
        self.assertIn("- Status: draft", text)
        dec = dr.find_decision(dr.Topic(self.root, TOPIC).design("gateway-first"), FIRST)
        self.assertEqual(dec["Draft ADR"], "designs/gateway-first/adr/run-the-gateway-in-one-zone.md")

    def test_resettle_under_the_same_title_rewrites_the_file(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=SETTLE)
        out = self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, chosen="Single zone"))
        self.assertEqual(self.adrs(), ["resilience-level.md"])
        self.assertNotIn("adr_replaced", out)
        self.assertIn('Chosen option: "Single zone"', (self.root / out["adr"]).read_text(encoding="utf-8"))

    def test_go_ahead_copies_one_accepted_adr_per_decision(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, chosen="Single zone", adr_title="One zone"))
        out = self.ok("go-ahead", "--topic", TOPIC, "--accept-findings")
        self.assertEqual([Path(p).name for p in out["adrs"]], ["0001-one-zone.md"])

    def test_two_decisions_never_share_an_adr_file(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Gateway choice"))
        code, _out = run(self.root, "settle", "--topic", TOPIC, "--decision", SECOND, inp=dict(SETTLE, adr_title="Gateway choice"))
        self.assertEqual(code, 2)
        self.assertEqual(self.adrs(), ["gateway-choice.md"])

    # Older drafts left by a re-settle before 1.230.0 (no Draft ADR line points at them).

    ADR_DIR = f"docs/architecture/designs/{TOPIC}/designs/gateway-first/adr"

    def plant(self, file: str, heading: str, context: str, status: str | None = "draft") -> Path:
        path = self.root / self.ADR_DIR / file
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"# ADR NNNN: {heading}", ""] + ([f"- Status: {status}"] if status else []) + [
            "- Date: 2026-01-01", "", "## Context and problem statement", "", context, "", "## Decision drivers", "", "- none", ""]
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def resettle(self, title: str = FIRST, adr_title: str = "One zone", *extra: str) -> dict:
        return self.ok("settle", "--topic", TOPIC, "--decision", title, *extra,
                       inp=dict(SETTLE, chosen="Single zone", adr_title=adr_title))

    def draft_adr(self, title: str = FIRST) -> str:
        return dr.find_decision(dr.Topic(self.root, TOPIC).design("gateway-first"), title)["Draft ADR"]

    def test_older_default_draft_is_removed_on_resettle(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.plant("resilience-level.md", FIRST, FIRST)
        self.assertEqual(self.adrs(), ["resilience-level.md", "two-zones.md"])
        out = self.resettle()
        self.assertEqual(self.adrs(), ["one-zone.md"])
        self.assertEqual(self.draft_adr(), "designs/gateway-first/adr/one-zone.md")
        self.assertEqual(out["adr_duplicates_removed"], [f"{self.ADR_DIR}/resilience-level.md"])
        self.assertEqual(out["adr_replaced"], f"{self.ADR_DIR}/two-zones.md")

    def test_older_draft_tied_by_its_context_is_removed(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.plant("zones-note.md", "Zones note", FIRST)
        out = self.resettle(FIRST, "Two zones")
        self.assertEqual(self.adrs(), ["two-zones.md"])
        self.assertEqual(out["adr_duplicates_removed"], [f"{self.ADR_DIR}/zones-note.md"])
        self.assertNotIn("adr_replaced", out)

    def test_older_draft_named_after_a_former_title_is_removed(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.ok("change-goal", "--topic", TOPIC, "--reason", "names", "--yes", inp={"renames": {FIRST: "Zone count"}})
        self.plant("resilience-level.md", "Zones note", "How many zones?")
        out = self.resettle("Zone count", "One zone", "--revisit-yes")
        self.assertEqual(self.adrs(), ["one-zone.md"])
        self.assertEqual(out["adr_duplicates_removed"], [f"{self.ADR_DIR}/resilience-level.md"])

    def test_several_older_drafts_are_all_removed_sorted(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        for file, heading, context in (("resilience-level.md", FIRST, FIRST), ("b-older.md", FIRST, "Other words"),
                                       ("a-older.md", "Other heading", FIRST)):
            self.plant(file, heading, context)
        out = self.resettle()
        self.assertEqual(self.adrs(), ["one-zone.md"])
        self.assertEqual(out["adr_duplicates_removed"],
                         [f"{self.ADR_DIR}/{f}" for f in ("a-older.md", "b-older.md", "resilience-level.md")])

    def test_another_decisions_drafts_stay(self):
        self.ok("settle", "--topic", TOPIC, "--decision", SECOND, inp=SETTLE)
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.plant("who-runs-the-network-rules.md", THIRD, THIRD)
        self.plant("shared-note.md", FIRST, THIRD)  # tied to two decisions: left alone
        out = self.resettle()
        self.assertEqual(self.adrs(), ["one-zone.md", "shared-note.md", "where-the-api-gateway-runs.md",
                                       "who-runs-the-network-rules.md"])
        self.assertEqual(self.draft_adr(SECOND), "designs/gateway-first/adr/where-the-api-gateway-runs.md")
        self.assertNotIn("adr_duplicates_removed", out)

    def test_a_file_that_is_not_a_draft_stays(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.plant("resilience-level.md", FIRST, FIRST, status="accepted")
        self.plant("resilience-note.md", FIRST, FIRST, status=None)
        out = self.resettle()
        self.assertEqual(self.adrs(), ["one-zone.md", "resilience-level.md", "resilience-note.md"])
        self.assertNotIn("adr_duplicates_removed", out)

    def test_a_doubtful_draft_stays(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.plant("gateway-zones-v1.md", "Gateway zones v1", "How many zones does the gateway need?")
        out = self.resettle()
        self.assertEqual(self.adrs(), ["gateway-zones-v1.md", "one-zone.md"])
        self.assertNotIn("adr_duplicates_removed", out)

    def test_a_first_settle_removes_nothing(self):
        self.plant("old-draft.md", FIRST, FIRST)
        out = self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.assertEqual(self.adrs(), ["old-draft.md", "two-zones.md"])
        self.assertNotIn("adr_duplicates_removed", out)

    def test_go_ahead_after_the_clean_up_copies_one_adr(self):
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.plant("resilience-level.md", FIRST, FIRST)
        self.resettle()
        out = self.ok("go-ahead", "--topic", TOPIC, "--accept-findings")
        self.assertEqual([Path(p).name for p in out["adrs"]], ["0001-one-zone.md"])

    def test_adrs_outside_the_sandbox_are_never_touched(self):
        outside = []
        for folder, status in (("docs/system/adr", "accepted"), ("docs/specs/sample-slice/adr", "draft")):
            path = self.root / folder / "resilience-level.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# ADR 0001: {FIRST}\n\n- Status: {status}\n\n## Context and problem statement\n\n{FIRST}\n",
                            encoding="utf-8")
            outside.append((path, path.read_text(encoding="utf-8")))
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=dict(SETTLE, adr_title="Two zones"))
        self.plant("resilience-level.md", FIRST, FIRST)
        out = self.resettle()
        self.assertEqual(out["adr_duplicates_removed"], [f"{self.ADR_DIR}/resilience-level.md"])
        for path, text in outside:
            self.assertEqual(path.read_text(encoding="utf-8"), text)


# ---------- 5. The waiting list is a count ----------

QUESTIONS = [f"Which network carries gateway traffic number {n}? (Platform owner)" for n in range(1, 12)]


class WaitingCount(DesignCase):
    def add_questions(self, texts):
        for text in texts:
            self.ok("question", "--topic", TOPIC, "--decision", SECOND, "--text", text)

    def test_screen_prints_the_count_and_the_next_one(self):
        self.add_questions(QUESTIONS)
        for text in (self.ok("screen", "--topic", TOPIC), self.ok("resume", "--topic", TOPIC)):
            self.assertIn("Waiting: 11 open questions, see `questions`.", text)
            self.assertIn("Next waiting: Platform owner, asked ", text)
            self.assertIn(": Which network carries gateway traffic number 1?", text)
            self.assertNotIn("number 2?", text)
            self.assertNotIn("\n- Which network", text)

    def test_ending_prints_the_count_only(self):
        self.add_questions(QUESTIONS)
        text = self.ok("ending", "--topic", TOPIC, inp={"phase": "design", "checkpoint": "Asked the platform owner."})
        self.assertIn("Waiting: 11 open questions, see `questions`.", text)
        self.assertNotIn("Next waiting", text)
        self.assertNotIn("number 1?", text)
        parked = self.ok("park", "--topic", TOPIC)["screen"]
        self.assertIn("Waiting: 11 open questions, see `questions`.", parked)

    def test_questions_lists_them_all(self):
        self.add_questions(QUESTIONS)
        text = self.ok("questions", "--topic", TOPIC)
        for question in QUESTIONS:
            self.assertIn(question, text)

    def test_one_question_is_still_shown_in_full(self):
        self.add_questions(QUESTIONS[:1])
        text = self.ok("screen", "--topic", TOPIC)
        self.assertIn("Waiting: Platform owner, asked ", text)
        self.assertIn("- Which network carries gateway traffic number 1?", text)
        self.assertNotIn("open questions, see", text)


# ---------- 6. A commit that leaves the branch ahead says so ----------

GIT_ENV = {"GIT_AUTHOR_NAME": "person A", "GIT_AUTHOR_EMAIL": "a@example.com",
           "GIT_COMMITTER_NAME": "person A", "GIT_COMMITTER_EMAIL": "a@example.com"}


class AheadAfterCommit(unittest.TestCase):
    def setUp(self):
        import subprocess
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.remote, self.root = base / "remote.git", base / "work"
        self._env = {k: os.environ.get(k) for k in GIT_ENV}
        os.environ.update(GIT_ENV)

        def git(*args, cwd=None):
            subprocess.run(["git", *args], cwd=cwd or self.root, check=True, capture_output=True, text=True)
        self.git = git
        git("init", "--bare", "-b", "main", str(self.remote), cwd=base)
        git("init", "-b", "main", str(self.root), cwd=base)
        git("config", "commit.gpgsign", "false")
        (self.root / "docs/architecture").mkdir(parents=True)
        (self.root / "docs/architecture/spec.md").write_text("# Architecture\n\n## Confirmed\n\n- gateway runs.\n",
                                                             encoding="utf-8")
        git("add", "-A")
        git("commit", "-m", "seed")
        git("remote", "add", "origin", str(self.remote))
        git("push", "-u", "origin", "main")
        self.ok("create", "--topic", TOPIC, inp=GOAL)
        self.assertTrue(self.ok("commit", "--topic", TOPIC, "--yes")["committed"])
        git("push", "-u", "origin", f"design/{TOPIC}")

    def tearDown(self):
        for key, value in self._env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmp.cleanup()

    def ok(self, *args, inp=None):
        code, out = run(self.root, "--no-fetch", *args, inp=inp)
        self.assertEqual(code, 0, out)
        return json.loads(out) if out.strip().startswith("{") else out

    def test_in_step_with_upstream_prints_no_line(self):
        self.assertNotIn("Ahead:", self.ok("screen", "--topic", TOPIC))

    def test_park_commit_names_the_push(self):
        self.ok("park", "--topic", TOPIC)
        done = self.ok("commit", "--topic", TOPIC, "--message", "park", "--yes")
        line = (f"Ahead: design/{TOPIC} is 1 commit ahead of origin/design/{TOPIC}, not pushed; push when you want "
                "with `git push` or `/crav1-finalize-commit commit-push`.")
        self.assertEqual(done["ahead"], line)
        ending = self.ok("ending", "--topic", TOPIC, inp={"phase": "design", "parked": True})
        self.assertEqual(ending.count(line), 1, ending)
        self.assertIn(line, self.ok("screen", "--topic", TOPIC))
        # Not pushed by the skill: the remote branch is still one behind.
        import subprocess
        behind = subprocess.run(["git", "rev-list", "--count", f"origin/design/{TOPIC}..HEAD"], cwd=self.root,
                                capture_output=True, text=True).stdout.strip()
        self.assertEqual(behind, "1")

    def test_open_session_ending_after_a_commit(self):
        self.ok("next", "--topic", TOPIC)
        self.ok("settle", "--topic", TOPIC, "--decision", FIRST, inp=SETTLE)
        self.ok("commit", "--topic", TOPIC, "--yes")
        text = self.ok("ending", "--topic", TOPIC, inp={"phase": "design", "checkpoint": f"Settled {FIRST}."})
        self.assertIn(f"Ahead: design/{TOPIC} is 1 commit ahead of origin/design/{TOPIC}, not pushed", text)
        self.ok("next", "--topic", TOPIC)
        self.ok("settle", "--topic", TOPIC, "--decision", SECOND, inp=SETTLE)
        self.ok("commit", "--topic", TOPIC, "--yes")
        self.assertIn(f"is 2 commits ahead of origin/design/{TOPIC}", self.ok("screen", "--topic", TOPIC))


# ---------- 7. Session digest and a term list with a byte-order mark ----------

DIGEST = ROOT / "scripts/session_review.py"  # 2.0.0-alpha.43 (C151): one plain script, no skill
SESSION = ROOT / "scripts/tests/fixtures/session-1221.jsonl"
TERMS = "Fabrikam => contoso\nAvery Sample => person A\navery => person-a\n"
HEADER = re.compile(r"Term list applied \((\d+) terms, (\d+) matched at least once\); generic scrubber on\.")


class DigestTermList(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def digest(self, terms_bytes: bytes):
        import subprocess
        terms = self.dir / "terms.txt"
        terms.write_bytes(terms_bytes)
        out = self.dir / "digest.md"
        proc = subprocess.run([sys.executable, "-X", "utf8", str(DIGEST), "--session", str(SESSION), "--terms", str(terms),
                               "--out", str(out)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return out.read_text(encoding="utf-8"), proc.stderr

    def test_bom_prefixed_term_list_scrubs_the_first_name(self):
        plain, plain_err = self.digest(TERMS.encode("utf-8"))
        bom, bom_err = self.digest(b"\xef\xbb\xbf" + TERMS.encode("utf-8"))
        self.assertNotIn("Fabrikam", bom)
        self.assertNotIn("fabrikam", bom)
        self.assertIn("contoso", bom)
        self.assertEqual(bom, plain)
        self.assertEqual((plain_err, bom_err), ("", ""))
        found = HEADER.search(bom)
        self.assertTrue(found, bom[:400])
        self.assertEqual(found.group(1), "3")
        self.assertGreaterEqual(int(found.group(2)), 1)
        self.assertLessEqual(int(found.group(2)), 3)

    def test_feff_inside_a_name_is_stripped(self):
        mod = load(DIGEST, "digest_1230")
        terms_file = self.dir / "inner.txt"
        terms_file.write_text("# list\n﻿Fabrikam => contoso\n", encoding="utf-8")
        terms = mod.load_terms(str(terms_file))
        self.assertEqual(mod.scrub("Fabrikam orders", terms), "contoso orders")

    def test_empty_side_warns_once_and_still_writes(self):
        text, err = self.digest((TERMS + "Northwind =>\n=> person B\n").encode("utf-8"))
        self.assertEqual(err.count("\n"), 1, err)
        self.assertIn("Warning: term list lines 4, 5 has `=>` with an empty side", err)
        self.assertIn("# Session digest (anonymised)", text)
        self.assertEqual(HEADER.search(text).group(1), "3")

    def test_matched_count_counts_only_terms_that_hit(self):
        text, _err = self.digest((TERMS + "Nothing-like-this-name => person Z\n").encode("utf-8"))
        found = HEADER.search(text)
        self.assertEqual(found.group(1), "4")
        plain, _ = self.digest(TERMS.encode("utf-8"))
        self.assertEqual(found.group(2), HEADER.search(plain).group(2))

    def test_plain_install_still_skips_the_maintainer_folder(self):
        update_kit = (SK / "crav1-update-kit/scripts/update_kit.py").read_text(encoding="utf-8")
        self.assertIn("maintainer", update_kit)
        self.assertFalse((ROOT / "plugins/crav1/skills/crav1-session-review").exists())
        self.assertFalse((ROOT / ".claude/skills/crav1-session-review").exists())
        self.assertFalse((SK / "crav1-session-review").exists())


if __name__ == "__main__":
    unittest.main()
