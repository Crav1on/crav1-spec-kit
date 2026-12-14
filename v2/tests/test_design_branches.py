"""Design events on branches (2.0.0-alpha.13, Q11): union merge, time order, clashes, rebuild, own commit."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated as gen
from crav1_2.design_views import current_status, render_designs
from crav1_2.fold import fold_events
from crav1_2.paths import GITATTRIBUTES, PROJECT_DIR
from test_cli import run
from test_design_record import DESIGN, GATEWAY, Log, made, iid

from support import temp_dir

HAS_GIT = shutil.which("git") is not None
END = "The gateway fails over without losing requests."


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


class Project(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))

    def ok(self, *args, stdin: str | None = None, root: Path | None = None) -> str:
        out = run(root or self.root, *args, stdin=stdin)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def git_init(self, root: Path | None = None) -> None:
        root = root or self.root
        for args in (("init", "-q", "-b", "main"), ("config", "user.name", "person A"),
                     ("config", "user.email", "person-a@example.invalid"), ("config", "commit.gpgsign", "false")):
            self.assertEqual(git(root, *args).returncode, 0)

    def decide(self, root: Path | None = None, **fields) -> str:
        data = {"design": "sample-topic", "question": GATEWAY, "options": ["Managed gateway", "Self-hosted gateway"],
                "chosen": "Managed gateway", "why": "Nobody owns patching a self-hosted gateway."}
        data.update(fields)
        return self.ok("design", "decide", stdin=json.dumps(data), root=root)

    def lines(self, root: Path | None = None) -> list[dict]:
        text = ((root or self.root) / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines()]

    def decisions(self, root: Path | None = None) -> list[str]:
        return [line["data"]["decision"] for line in self.lines(root) if line["type"] == "decision.made"]


class UnionLine(Project):
    def test_init_writes_the_union_line(self):
        self.ok("init")
        self.assertEqual((self.root / PROJECT_DIR /".gitattributes").read_bytes(), GITATTRIBUTES)

    def test_design_open_adds_a_missing_line_and_keeps_the_rest(self):
        self.ok("init")
        attr = self.root / PROJECT_DIR /".gitattributes"
        attr.unlink()
        out = self.ok("design", "open", "sample-topic", "--text", END)
        self.assertIn("Added `events.jsonl merge=union`", out)
        self.assertEqual(attr.read_bytes(), GITATTRIBUTES)
        attr.write_bytes(b"*.jsonl text eol=lf")
        out = self.ok("design", "open", "sample-topic")
        self.assertIn("Added `events.jsonl merge=union`", out)
        self.assertEqual(attr.read_bytes(), b"*.jsonl text eol=lf\n" + GITATTRIBUTES)
        out = self.ok("design", "open", "sample-topic")
        self.assertNotIn("Added", out)


class TimeOrder(unittest.TestCase):
    def test_events_that_did_not_see_each_other_fold_by_time_in_any_file_order(self):
        base = Log()
        base.add("design.opened", {"design": DESIGN, "topic": "sample-topic"})
        events = list(base.events)
        tip = base.last
        for n, (when, question, chosen) in enumerate((("2026-12-09T10:00:00Z", "Log retention", "90 days"),
                                                      ("2026-12-09T09:00:00Z", "Resilience level", "Two zones"))):
            event = Log(start=300 + n).add("decision.made", made(
                iid("decision", 20 + n), chosen, question=question, options=[chosen, "Single zone"]))
            event["after"] = tip
            event["at"] = when
            events.append(event)
        one = fold_events(events)
        two = fold_events(list(reversed(events)))
        self.assertEqual(render_designs(one), render_designs(two))
        self.assertEqual(one["decisions"], two["decisions"])
        self.assertEqual(one["designs"], two["designs"])
        # Earlier time first: resilience (09:00) folds before retention (10:00).
        self.assertLess(one["decisions"][iid("decision", 21)]["position"],
                        one["decisions"][iid("decision", 20)]["position"])

    def test_same_question_on_two_branches_with_other_picks_is_a_clash(self):
        base = Log()
        base.add("design.opened", {"design": DESIGN, "topic": "sample-topic"})
        events = list(base.events)
        for n, chosen in enumerate(("Managed gateway", "Self-hosted gateway")):
            event = Log(start=400 + n).add("decision.made", made(iid("decision", 30 + n), chosen))
            event["after"] = base.last
            events.append(event)
        state = fold_events(events)
        self.assertEqual(len(state["designs"][DESIGN]["clashes"]), 1)
        status = current_status(state, DESIGN)
        self.assertIn(f'Two decisions on "{GATEWAY}" clash (managed gateway on one branch, self-hosted gateway on '
                      "another). Which one stands?", status)
        self.assertNotIn("Decided", status)


@unittest.skipUnless(HAS_GIT, "git is needed for branches")
class Branches(Project):
    def setUp(self):
        super().setUp()
        self.git_init()
        self.ok("init")
        self.ok("view")
        self.ok("design", "open", "sample-topic", "--text", END)
        self.decide()
        self.first = self.decisions()[-1]
        self.commit_all("main")

    def commit_all(self, message: str, root: Path | None = None) -> None:
        root = root or self.root
        self.assertEqual(git(root, "add", "-A").returncode, 0)
        done = git(root, "commit", "-q", "-m", message)
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)

    def branch(self, name: str, **fields) -> None:
        self.assertEqual(git(self.root, "checkout", "-q", "-b", name, "main").returncode, 0)
        self.decide(**fields)
        self.ok("design", "commit", "sample-topic")
        self.assertEqual(git(self.root, "status", "--porcelain", "--", f"{PROJECT_DIR}/events.jsonl").stdout, "")

    def merged_both_ways(self) -> tuple[Path, Path]:
        """Merge b into a here, and a into b in a clone. The log never conflicts; views are rebuilt."""
        other = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(other, ignore_errors=True))
        self.assertEqual(git(other, "clone", "-q", str(self.root), ".").returncode, 0)
        for args in (("config", "user.name", "person A"), ("config", "user.email", "person-a@example.invalid")):
            git(other, *args)
        git(other, "checkout", "-q", "b")
        git(self.root, "checkout", "-q", "a")
        for root, theirs in ((self.root, "b"), (other, "origin/a")):
            git(root, "merge", "--no-edit", "-q", theirs)
            unmerged = git(root, "diff", "--name-only", "--diff-filter=U").stdout.split()
            self.assertNotIn(f"{PROJECT_DIR}/events.jsonl", unmerged)
            log = (root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8")
            self.assertFalse(gen.has_conflict(log))
            out = json.loads(self.ok("view", root=root))
            if "sot/designs.md" in unmerged:
                self.assertIn("sot/designs.md", out["rebuilt_after_merge"])
        return self.root, other

    def test_two_branches_merge_to_the_same_state_and_bytes(self):
        self.branch("a", question="Resilience level", options=["Active-passive", "Active-active"],
                    chosen="Active-passive", why="The failover budget is small.")
        self.branch("b", question="Log retention", options=["30 days", "90 days"], chosen="90 days",
                    why="Audit asks for a quarter.")
        one, two = self.merged_both_ways()
        self.assertEqual((one / "sot" / "designs.md").read_bytes(), (two / "sot" / "designs.md").read_bytes())
        state_one = json.loads(self.ok("show-state", root=one))
        state_two = json.loads(self.ok("show-state", root=two))
        for key in ("designs", "decisions", "questions"):
            self.assertEqual(state_one[key], state_two[key])
        text = (one / "sot" / "designs.md").read_text(encoding="utf-8")
        self.assertIn("**Resilience level**", text)
        self.assertIn("**Log retention**", text)

    def test_two_replacements_of_one_decision_clash_until_a_new_decision_settles_it(self):
        self.branch("a", chosen="Self-hosted gateway", why="Logs must stay in the region.", replaces=self.first)
        self.branch("b", options=["Managed gateway", "Gateway inside the existing cluster"],
                    chosen="Gateway inside the existing cluster", why="The cluster team runs it already.",
                    replaces=self.first)
        one, _two = self.merged_both_ways()
        state = json.loads(self.ok("show-state", root=one))
        self.assertIsNone(state["decisions"][self.first]["superseded_by"])
        clash = state["designs"][self.design(state)]["clashes"][0]
        line = f'Two decisions on "{GATEWAY}" clash ('
        status = self.ok("design", "current-status", "sample-topic", root=one)
        self.assertIn(line, status)
        self.assertIn("Which one stands?", status)
        self.assertIn("Open questions (1)", status)
        self.assertNotIn("Decided", status)
        self.assertIn(line, self.ok("design", "open", "sample-topic", root=one))
        designs = (one / "sot" / "designs.md").read_text(encoding="utf-8")
        self.assertIn("### Open\n- " + line, designs)
        self.assertNotIn(f"**{GATEWAY}**", designs)
        # Naming either clashing decision settles it; the engine supersedes the other in the same call.
        out = self.decide(root=one, chosen="Self-hosted gateway", why="Region rule wins.",
                          replaces=clash["decisions"][1])
        self.assertIn("is settled", out)
        superseded = [line for line in self.lines(one) if line["type"] == "decision.superseded"][-2:]
        self.assertEqual({line["data"]["decision"] for line in superseded}, set(clash["decisions"]))
        status = self.ok("design", "current-status", "sample-topic", root=one)
        self.assertNotIn("clash", status)
        self.assertIn(f"- {GATEWAY}: self-hosted gateway", status)
        self.assertNotIn("clash", (one / "sot" / "designs.md").read_text(encoding="utf-8"))

    def test_two_replacements_with_the_same_pick_clash_too(self):
        # Brief part 1.4: two live replacements of one decision clash whatever their picks.
        self.branch("a", chosen="Self-hosted gateway", why="Logs must stay in the region.", replaces=self.first)
        self.branch("b", chosen="Self-hosted gateway", why="The managed plan has no fixed price.",
                    replaces=self.first)
        line = (f'Two decisions on "{GATEWAY}" clash (both picked self-hosted gateway, on different branches). '
                "Which one stands?")
        for n, root in enumerate(self.merged_both_ways()):
            state = json.loads(self.ok("show-state", root=root))
            self.assertIsNone(state["decisions"][self.first]["superseded_by"])
            clash = state["designs"][self.design(state)]["clashes"][0]
            self.assertEqual(len(clash["decisions"]), 2)
            status = self.ok("design", "current-status", "sample-topic", root=root)
            self.assertIn(f"- {line}", status)
            self.assertIn("Open questions (1)", status)
            self.assertNotIn("Decided", status)
            self.assertNotIn("reworded", status)
            recap = self.ok("design", "open", "sample-topic", root=root)
            self.assertIn(line, recap)
            self.assertIn("Decided since the start: 0", recap)
            designs = (root / "sot" / "designs.md").read_text(encoding="utf-8")
            self.assertIn("### Open\n- " + line, designs)
            self.assertNotIn(f"**{GATEWAY}**", designs)
            self.assertNotIn("reworded", designs)
            # Either clashing decision settles it: the first one here, the second in the other merge order.
            out = self.decide(root=root, chosen="Self-hosted gateway", why="Region rule and fixed price.",
                              replaces=clash["decisions"][n])
            self.assertIn("is settled", out)
            superseded = [event for event in self.lines(root) if event["type"] == "decision.superseded"][-2:]
            self.assertEqual({event["data"]["decision"] for event in superseded}, set(clash["decisions"]))
            status = self.ok("design", "current-status", "sample-topic", root=root)
            self.assertNotIn("clash", status)
            self.assertIn(f"- {GATEWAY}: self-hosted gateway", status)
            self.assertNotIn("clash", (root / "sot" / "designs.md").read_text(encoding="utf-8"))

    def design(self, state: dict) -> str:
        return next(iter(state["designs"]))

    def test_a_designs_md_with_conflict_markers_is_rebuilt_from_the_log(self):
        path = self.root / "sot" / "designs.md"
        clean = path.read_text(encoding="utf-8")
        lines = clean.splitlines()
        path.write_text("\n".join([lines[0], lines[1], "<<<<<<< HEAD", *lines[2:], "=======", "# Designs",
                                   ">>>>>>> feat/other"]) + "\n", encoding="utf-8")
        result = json.loads(self.ok("view"))
        self.assertIn("sot/designs.md", result["rebuilt_after_merge"])
        self.assertEqual(path.read_text(encoding="utf-8"), clean)


@unittest.skipUnless(HAS_GIT, "git is needed to commit")
class OwnCommit(Project):
    def test_design_commit_holds_only_the_log_and_the_design_views(self):
        self.git_init()
        self.ok("init")
        (self.root / "app.py").write_text("print('one')\n", encoding="utf-8")
        self.assertEqual(git(self.root, "add", "app.py").returncode, 0)
        (self.root / "notes.txt").write_text("scratch\n", encoding="utf-8")
        self.ok("design", "open", "sample-topic", "--text", END)
        self.decide()
        self.ok("append", "note.captured", "--design", self.lines()[0]["data"]["design"], "--kind", "idea",
                "--text", "Keep it small.", "--by", "design")
        out = self.ok("design", "commit", "sample-topic")
        self.assertIn("design: sample-topic, 1 decision, 1 note", out)
        files = git(self.root, "show", "--name-only", "--format=", "HEAD~1").stdout.split()
        self.assertEqual(sorted(files), [f"{PROJECT_DIR}/events.jsonl", "sot/decisions.md", "sot/designs.md"])
        self.assertEqual(git(self.root, "log", "-1", "--format=%s", "HEAD~1").stdout.strip(),
                         "design: sample-topic, 1 decision, 1 note")
        # 2.0.0-alpha.15: the kit names its commit (commit.created) in a record commit that holds only the log.
        design = git(self.root, "rev-parse", "HEAD~1").stdout.strip()
        self.assertEqual(git(self.root, "show", "--name-only", "--format=", "HEAD").stdout.split(),
                         [f"{PROJECT_DIR}/events.jsonl"])
        self.assertEqual(git(self.root, "log", "-1", "--format=%s").stdout.strip(),
                         f"crav1-2: record kit commit {design[:12]}")
        record = self.lines()[-1]
        self.assertEqual((record["type"], record["data"]["commit"]), ("commit.created", design[:12]))
        status = git(self.root, "status", "--porcelain").stdout
        self.assertIn("A  app.py", status)
        self.assertIn("?? notes.txt", status)
        self.assertIn("Nothing to commit", self.ok("design", "commit", "sample-topic"))
        self.decide(question="Log retention", options=["30 days", "90 days"], chosen="90 days", why="A quarter.")
        self.ok("design", "commit", "sample-topic")
        self.assertEqual(git(self.root, "log", "-1", "--format=%s", "HEAD~1").stdout.strip(),
                         "design: sample-topic, 1 decision, 0 notes")

    def test_outside_a_git_work_tree_it_says_so(self):
        self.ok("init")
        self.ok("design", "open", "sample-topic", "--text", END)
        before = self.lines()
        out = self.ok("design", "commit", "sample-topic")
        self.assertIn("Not a git work tree", out)
        self.assertEqual(self.lines(), before)
        self.assertFalse((self.root / "sot" / "designs.md").exists())


if __name__ == "__main__":
    unittest.main()
