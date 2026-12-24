"""The review engine word (2.0.0-alpha.33): target, packet, the checked answer, record, strike and bring-back.

The agents' answers are replayed from ``review_fixtures/answers.json``; no agent, host or network is called.
Synthetic names only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

from support import SPECS, SYSTEM, V2, make_2_0_spec, remove, snapshot, temp_dir
from crav1_2 import names as kit_names  # noqa: E402

from crav1_2 import critique, generated, ids, names, view_run
from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.repo import append_events, init_repo, read_events
from crav1_2.ulid import ulid
from ship_support import commit_all, git, new_repo, write

ANSWERS = json.loads((Path(__file__).parent / "review_fixtures" / "answers.json").read_text(encoding="utf-8"))
SLUG = "feed-intake"
SPEC = ("# Spec: Feed intake\n\n## Problem\n\nPartner A sends a daily feed.\n\n## Goals\n\n"
        "- Take the feed into a queue.\n- Keep each file for 30 days.\n")
PICTURE = "# System picture\n\n## Components\n\n- **Gateway**: takes uploads\n- **Store**: keeps the files\n"


def run(root: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=root, env=env, input=stdin,
                          capture_output=True, text=True, timeout=120)


class CritiqueCase(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        new_repo(self.root)
        write(self.root, {"README.md": "Sample repo.\n"})
        commit_all(self.root, "Start")
        init_repo(self.root)
        self.slice = make_2_0_spec(self.root, SLUG, SPEC, label="Feed intake")
        write(self.root, {f"{SYSTEM}/picture.md": PICTURE})
        self.design = ids.new_id("design")
        append_events(self.root, [{"v": 1, "id": ulid(), "at": "2026-12-20T10:00:00Z", "by": "design",
                                   "type": "design.opened",
                                   "data": {"design": self.design, "topic": "Gateway choice",
                                            "end_state": "One gateway in front of the feed."}}])
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "Kit files")
        git(self.root, "checkout", "-q", "-b", "feat/feed-store")
        write(self.root, {"store.py": "KEEP_DAYS = 30\n"})
        commit_all(self.root, "Keep the files")
        git(self.root, "checkout", "-q", "main")

    def state(self) -> dict:
        return fold_events(read_events(self.root))

    def record(self, name: str, *words: str) -> dict:
        answer = json.loads(json.dumps(ANSWERS[name]))
        check = critique.WORD_OF_CHECK[answer["check"]]
        return critique.critique_word(self.root, ["record", check, *words, "yes"], answer)


class Critique(CritiqueCase):
    def test_replayed_answer_with_bad_field_refused(self):
        before = snapshot(self.root)
        for row in ANSWERS["bad"]:
            with self.subTest(why=row["why"]):
                for yes in ([], ["yes"]):
                    with self.assertRaises(EngineError) as caught:
                        critique.critique_word(self.root, ["record", "check-architecture", SLUG, *yes],
                                               json.loads(json.dumps(row["answer"])))
                    self.assertIn("bad field", caught.exception.message)
                    self.assertIn("nothing was written", caught.exception.message)
        self.assertEqual(snapshot(self.root), before)
        # The same refusal through the engine word, with the answer on stdin, exits 2 and writes nothing.
        done = run(self.root, "critique", "record", "check-architecture", SLUG, "yes",
                   stdin=json.dumps(ANSWERS["bad"][0]["answer"]))
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("findings[1].severity", done.stderr)
        self.assertEqual(self.state().get("findings"), {})

    def test_answer_checked_numbered_and_recorded(self):
        before = snapshot(self.root)
        preview = critique.critique_word(self.root, ["record", "check-architecture", SLUG],
                                         json.loads(json.dumps(ANSWERS["architecture_spec"])))
        self.assertFalse(preview["wrote"])
        self.assertIn("1. [major]", preview["text"])
        self.assertIn("2. [blocker]", preview["text"])
        self.assertIn(f"{names.command('review')} check-architecture {SLUG}`", preview["ending"])
        self.assertEqual(snapshot(self.root), before)
        done = run(self.root, "critique", "record", "check-architecture", SLUG, "yes",
                   stdin=json.dumps(ANSWERS["architecture_spec"]))
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout)
        self.assertTrue(result["wrote"])
        self.assertEqual(result["appended"], ["review.ran", "finding.recorded", "finding.recorded",
                                              "question.opened", "question.held"])
        first, second = result["handles"]
        self.assertRegex(first, r"^FN-")
        self.assertIn(f"1. {first} [major]", result["text"])
        self.assertIn(f"2. {second} [blocker]", result["text"])
        state = self.state()
        run_rec = next(iter(state["reviews"].values()))
        self.assertEqual((run_rec["check"], run_rec["target"], run_rec["ref"]), ("architecture", "spec", SLUG))
        self.assertEqual(run_rec["agent"], names.SKILL_PREFIX + "architecture-critic-agent")
        self.assertEqual(sorted(rec["state"] for rec in state["findings"].values()), ["kept", "kept"])
        # The finding that blocks planning opens one question that names its handle, on the spec's slice.
        question = next(iter(state["questions"].values()))
        self.assertIn(second, question["text"])
        self.assertEqual(question["slice"], self.slice)
        self.assertEqual(question["status"], "open")
        # Nothing under the design folder and no review file: the review text stays in chat.
        self.assertFalse((self.root / names.DESIGN_DIR).exists())

    def test_struck_finding_comes_back_with_bring_back(self):
        recorded = self.record("architecture_spec", SLUG)
        handle = recorded["handles"][0]
        with self.assertRaises(EngineError):
            critique.critique_word(self.root, ["strike", handle])
        before = snapshot(self.root)
        preview = critique.critique_word(self.root, ["strike", handle, "why", "The", "queue", "is", "decided."])
        self.assertFalse(preview["wrote"])
        self.assertEqual(snapshot(self.root), before)
        struck = critique.critique_word(self.root, ["strike", handle.lower(), "why", "The queue is decided.", "yes"])
        self.assertTrue(struck["wrote"])
        self.assertIn("bring-back", struck["ending"])
        rec = next(rec for rec in self.state()["findings"].values() if ids.handle(rec["finding"]) == handle)
        self.assertEqual((rec["state"], rec["why"]), ("struck", "The queue is decided."))
        listed = critique.critique_word(self.root, ["bring-back", SLUG])
        self.assertEqual(listed["struck"], [handle])
        self.assertFalse(listed["wrote"])
        self.assertIn(f"bring-back {handle}", listed["ending"])
        back = critique.critique_word(self.root, ["bring-back", SLUG, handle, "yes"])
        self.assertTrue(back["wrote"])
        rec = self.state()["findings"][rec["finding"]]
        self.assertEqual(rec["state"], "kept")
        self.assertNotIn("why", rec)
        self.assertEqual(critique.critique_word(self.root, ["bring-back", SLUG])["struck"], [])
        # A kept finding is not brought back, and one already struck is not struck twice.
        with self.assertRaises(EngineError):
            critique.critique_word(self.root, ["bring-back", SLUG, handle, "yes"])

    def test_target_picker_system_spec_design_change(self):
        pick = lambda *words: {key: value for key, value in critique.pick_target(self.root, list(words)).items()
                               if key != "state"}
        self.assertEqual(pick(), {"target": "system", "ref": None})
        self.assertEqual(pick(SLUG), {"target": "spec", "ref": SLUG})
        self.assertEqual(pick("gateway-choice")["target"], "design")
        self.assertEqual(pick("gateway-choice")["design"], self.design)
        self.assertEqual(pick("feat/feed-store"), {"target": "change", "ref": "feat/feed-store",
                                                   "branch": "feat/feed-store"})
        self.assertEqual(pick("main..feat/feed-store")["target"], "change")
        with self.assertRaises(EngineError):
            pick("no-such-thing")
        # A spec folder the kit did not make (1.x) and a parked spec are refused.
        write(self.root, {f"{SPECS}/old-feed/spec.md": "# Spec: Old feed\n"})
        with self.assertRaises(EngineError) as old:
            pick("old-feed")
        self.assertIn("2.0 specs only", old.exception.message)
        self.assertEqual(critique.critique_word(self.root, ["target", SLUG])["target"], "spec")
        from crav1_2.spec_lifecycle import lifecycle_word  # noqa: PLC0415

        lifecycle_word(self.root, "park", [SLUG, "yes"])
        with self.assertRaises(EngineError) as parked:
            pick(SLUG)
        self.assertIn("parked", parked.exception.message)
        lifecycle_word(self.root, "resume", [SLUG, "yes"])
        # One word that names more than one target shows one card; the kind word before it settles it.
        git(self.root, "branch", SLUG)
        card = critique.critique_word(self.root, ["target", SLUG])
        self.assertIn("Card:", card["card_text"])
        self.assertEqual([row["target"] for row in card["matches"]], ["spec", "change"])
        self.assertIn(f"`change {SLUG}`", card["card_text"])
        self.assertEqual(pick("spec", SLUG)["target"], "spec")
        self.assertEqual(pick("change", SLUG)["target"], "change")

    def test_check_plan_without_plan_says_so(self):
        before = snapshot(self.root)
        out = critique.critique_word(self.root, ["packet", "check-plan", SLUG])
        self.assertIsNone(out["packet"])
        self.assertIn("No plan exists yet", out["text"])
        self.assertTrue(out["ending"].startswith("Run next:"))
        self.assertEqual(snapshot(self.root), before)
        with self.assertRaises(EngineError):
            critique.critique_word(self.root, ["packet", "check-plan"])
        write(self.root, {f"{SPECS}/{SLUG}/plan.md": "# Plan: Feed intake\n\n- T1 Take the feed.\n"})
        packet = critique.critique_word(self.root, ["packet", "check-plan", SLUG])["packet"]
        self.assertEqual(packet["agent"], names.SKILL_PREFIX + "plan-review-agent")
        self.assertEqual(packet["read"]["plan_lines"][1]["text"], "- T1 Take the feed.")
        # The other packets: the system notes, a design topic, a change, and carte blanche with no checklist.
        system = critique.critique_word(self.root, ["packet", "check-security"])["packet"]
        self.assertEqual([page["path"] for page in system["read"]["pages"]], [f"{SYSTEM}/picture.md"])
        design = critique.critique_word(self.root, ["packet", "check-architecture", "gateway-choice"])["packet"]
        self.assertEqual(design["ref"], "gateway-choice")
        change = critique.critique_word(self.root, ["packet", "carte-blanche", "feat/feed-store"])["packet"]
        self.assertIn("KEEP_DAYS = 30", change["read"]["diff"])
        self.assertEqual(change["checklist"], [])
        self.assertEqual(snapshot(self.root), before | {f"{SPECS}/{SLUG}/plan.md": (
            self.root / SPECS / SLUG / "plan.md").read_bytes()})

    def test_architecture_ending_names_no_security_review(self):
        for words in ([SLUG], [], ["gateway-choice"], ["feat/feed-store"]):
            target = {key: value for key, value in critique.pick_target(self.root, words).items() if key != "state"}
            answer = {"check": "architecture", "target": target["target"],
                      **({"ref": target["ref"]} if target.get("ref") else {}),
                      "findings": [{"severity": "major", "text": "The store has no owner."}]}
            for word in ("check-architecture", "carte-blanche"):
                answer["check"] = critique.check_of(word)
                with self.subTest(words=words, word=word):
                    for yes in ([], ["yes"]):
                        out = critique.critique_word(self.root, ["record", word, *words, *yes], dict(answer))
                        self.assertTrue(out["ending"].startswith("Run next:"))
                        self.assertNotIn("security", (out["ending"] + out["text"]).lower())
                        self.assertNotIn("check-security", out["ending"])
                        # Every ending names a command from the words table.
                        self.assertIn(names.COMMAND_PREFIX, out["ending"])
                    packet = critique.critique_word(self.root, ["packet", word, *words])
                    self.assertNotIn("security", json.dumps(packet).lower())
        # The struck ending names bring-back on the same check.
        handle = next(iter(ids.handle(fid) for fid in self.state()["findings"]))
        struck = critique.critique_word(self.root, ["strike", handle, "why", "Owned by the gateway team.", "yes"])
        self.assertNotIn("security", struck["ending"])


class SecurityPageAndKeptText(CritiqueCase):
    def page(self) -> str:
        return (self.root / generated.SECURITY_VIEW).read_text(encoding="utf-8")

    def test_security_md_generated_from_kept_findings(self):
        self.assertEqual(generated.SECURITY_VIEW, f"{SYSTEM}/security.md")
        self.assertIn(generated.SECURITY_VIEW, generated.SOT_VIEWS)
        self.assertFalse((self.root / generated.SECURITY_VIEW).exists())
        recorded = self.record("security_system")
        self.assertEqual(recorded["paths"], [generated.SECURITY_VIEW])
        first, second = recorded["handles"]
        page = self.page()
        self.assertTrue(generated.is_generated(page))
        self.assertIn(f"| {first} | major | system | ", page)
        self.assertIn(f"| {second} | minor | system | ", page)
        self.assertLess(page.index(first), page.index("## Closed"))
        # A struck finding leaves the page; the security page is the kept findings only.
        critique.critique_word(self.root, ["strike", second, "why", "The audit log is moved already.", "yes"])
        self.assertNotIn(second, self.page())
        # The close-check of 2.0.0-alpha.38 is the only writer of finding.closed; the fold moves it to Closed.
        finding = next(fid for fid in self.state()["findings"] if ids.handle(fid) == first)
        append_events(self.root, [{"v": 1, "id": ulid(), "at": "2026-12-22T12:00:00Z", "by": "engine",
                                   "type": "finding.closed", "data": {"finding": finding, "how": "verified and merged"}}])
        done = run(self.root, "view")
        self.assertEqual(done.returncode, 0, done.stderr)
        page = self.page()
        self.assertGreater(page.index(first), page.index("## Closed"))
        self.assertIn("2026-12-22: verified and merged", page)
        # The page is one of the generated views, so a hand edit is read like any other.
        self.assertIn(generated.SECURITY_VIEW, view_run.bodies(view_run.view_state(self.root)))
        # No user word writes finding.closed: append refuses it, typed or on stdin, and no engine word builds it.
        typed = run(self.root, "append", "finding.closed", "--finding", finding, "--how", "by hand", "--by", "walk")
        self.assertEqual(typed.returncode, 2)
        self.assertIn("2.0.0-alpha.38", typed.stderr)
        raw = run(self.root, "append", stdin=json.dumps({"v": 1, "id": ulid(), "at": "2026-12-22T12:00:00Z",
                                                         "by": "engine", "type": "finding.closed",
                                                         "data": {"finding": finding, "how": "by hand"}}))
        self.assertEqual(raw.returncode, 2)
        writers = sorted(path.name for path in (V2 / "crav1_2").glob("*.py")
                         if '"finding.closed"' in path.read_text(encoding="utf-8"))
        # 2.0.0-alpha.38: the shared close-check is its one writer.
        self.assertEqual(writers, ["close_check.py", "event_types.py", "fold_types.py"])

    def test_nothing_written_under_design_unless_asked(self):
        design = self.root / names.DESIGN_DIR
        for name, words in (("architecture_spec", [SLUG]), ("security_system", [])):
            self.record(name, *words)
        answer = {"check": "architecture", "target": "design", "ref": "gateway-choice",
                  "findings": [{"severity": "minor", "text": "The end state names no owner."}],
                  "review": "The full review text, shown in chat."}
        critique.critique_word(self.root, ["record", "check-architecture", "gateway-choice", "yes"], answer)
        self.assertFalse(design.exists())
        before = snapshot(self.root)
        preview = critique.critique_word(self.root, ["keep-review", "gateway-choice", "check-architecture"],
                                         {"text": "The full review text."})
        self.assertFalse(preview["wrote"])
        self.assertIn("keep-review gateway-choice", preview["ending"])
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(design.exists())

    def test_keep_review_writes_one_file_in_reviews(self):
        before = snapshot(self.root)
        text = "See: one gateway.\nRisks: the sample config sets api_key=supersecretvalue\n"
        done = run(self.root, "critique", "keep-review", "gateway-choice", "check-security", "yes",
                   stdin=json.dumps({"text": text}))
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout)
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        rel = f"{names.DESIGN_DIR}/gateway-choice/reviews/{day}-security.md"
        self.assertEqual(result["path"], rel)
        after = snapshot(self.root)
        self.assertEqual(sorted(set(after) - set(before)), [rel])
        self.assertEqual({key for key in before if before[key] != after.get(key)}, set())
        kept = after[rel].decode("utf-8")
        self.assertIn("See: one gateway.", kept)
        self.assertNotIn("supersecretvalue", kept)
        self.assertIn("1 secret redacted", result["text"])
        # A second one the same day never overwrites the first; a bad topic or no text is refused.
        again = critique.critique_word(self.root, ["keep-review", "gateway-choice", "check-security", "yes"],
                                       {"text": "Second run."})
        self.assertTrue(again["path"].endswith(f"{day}-security-2.md"))
        for args, payload in ((["keep-review", "Gateway", "check-security", "yes"], {"text": "x"}),
                              (["keep-review", "gateway-choice", "check-security", "yes"], {})):
            with self.assertRaises(EngineError):
                critique.critique_word(self.root, args, payload)

    def test_scratch_content_root_honoured(self):
        scratch = temp_dir()
        self.addCleanup(lambda: remove(scratch))
        new_repo(scratch)
        env = {**os.environ, "PYTHONPATH": str(V2), names.CONTENT_ROOT_OVERRIDE: "kit-scratch-content",
               names.TEST_OVERRIDE: ".kit-scratch"}

        def engine(*args: str, stdin: str = "") -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=scratch, env=env,
                                  input=stdin, capture_output=True, text=True, timeout=120)

        self.assertEqual(engine("init").returncode, 0)
        (scratch / "kit-scratch-content" / "sot" / "system").mkdir(parents=True)
        (scratch / "kit-scratch-content" / "sot" / "system" / "picture.md").write_text(PICTURE, encoding="utf-8")
        packet = engine("critique", "packet", "check-security")
        self.assertEqual(packet.returncode, 0, packet.stderr)
        self.assertEqual([page["path"] for page in json.loads(packet.stdout)["packet"]["read"]["pages"]],
                         ["kit-scratch-content/sot/system/picture.md"])
        done = engine("critique", "record", "check-security", "yes", stdin=json.dumps(ANSWERS["security_system"]))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["paths"], ["kit-scratch-content/sot/system/security.md"])
        kept = engine("critique", "keep-review", "gateway-choice", "check-security", "yes",
                      stdin=json.dumps({"text": "Kept review."}))
        self.assertEqual(kept.returncode, 0, kept.stderr)
        self.assertTrue(json.loads(kept.stdout)["path"].startswith("kit-scratch-content/design/gateway-choice/"))
        self.assertTrue((scratch / ".kit-scratch" / "events.jsonl").is_file())
        self.assertFalse((scratch / "crav1").exists())
        self.assertFalse((scratch / ("." + kit_names.PLUGIN_ID)).exists())


if __name__ == "__main__":
    unittest.main()
