"""Critic, carte blanche and the linked go-ahead (2.0.0-alpha.40, A3 D9 to D12, A4 D7, D8, decision 46).

Carte blanche runs once, at a topic's first run, on the topic and its linked spec, through ``critique packet`` and
``critique record``; never at go-ahead. The architecture critic runs at any time and its kept findings show in the
go-ahead preview. Go-ahead links open questions, previews draft ADRs read-only, stores diagrams drawn in chat, and
writes only the system notes and per-spec ``adr/``. A small fix becomes a ``small-fix`` nomination; a requirement
goes through capture and its note is linked into the design. Synthetic fixtures only.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.errors import PathGuardError
from crav1_2.ids import handle
from crav1_2.paths import PROJECT_DIR, guarded_goahead_write
from support import DESIGN, SPECS, SYSTEM, VIEWS, make_2_0_spec, remove, temp_dir
from test_cli import snapshot
from test_design_record import Session

SLUG = "feed-intake"
REGION = "Which region pair does the failover use?"
SPEC_TEXT = "# Feed intake\n\n## Requirements\n\n- The feed is read once a night.\n"


def answer(check: str, ref: str, *texts: str) -> str:
    return json.dumps({"check": check, "target": "design", "ref": ref,
                       "findings": [{"severity": "major", "text": text} for text in texts]})


def packet_of(out: str) -> dict:
    found = re.search(r"^Packet: (\{.*\})$", out, re.M)
    return json.loads(found.group(1)) if found else {}


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class Critic(Session):
    def of(self, kind: str) -> list[dict]:
        return [line["data"] for line in self.lines() if line["type"] == kind]

    def critic(self, *texts: str) -> None:
        self.ok("critique", "packet", "check-architecture", "design", "sample-topic")
        self.ok("critique", "record", "check-architecture", "design", "sample-topic", "yes",
                stdin=answer("architecture", "sample-topic", *texts))

    def test_carte_blanche_once_at_topic_creation_not_at_go_ahead(self):
        make_2_0_spec(self.root, SLUG, SPEC_TEXT)
        out = self.ok("design", "open", "gateway-choice", "--text", "One gateway for the feed.", "--spec", SLUG)
        self.assertIn("Carte blanche, once at this topic's first run (never at go-ahead)", out)
        packet = packet_of(out)
        self.assertEqual((packet["check"], packet["target"], packet["ref"]), ("carte-blanche", "design",
                                                                               "gateway-choice"))
        self.assertEqual(packet["checklist"], [])
        self.assertEqual(packet["read"]["spec"], f"{SPECS}/{SLUG}/spec.md")
        self.assertIn("The feed is read once a night.", json.dumps(packet["read"]["spec_lines"]))
        self.assertIn("critique record carte-blanche design gateway-choice yes", out)
        self.assertFalse(self.of("review.ran"))  # the packet writes nothing
        self.ok("critique", "record", "carte-blanche", "design", "gateway-choice", "yes",
                stdin=answer("carte-blanche", "gateway-choice", "The feed has no owner named yet."))
        runs = self.of("review.ran")
        self.assertEqual([(run["check"], run["target"], run["ref"]) for run in runs],
                         [("carte-blanche", "design", "gateway-choice")])
        # Never again: not on a reopen, not on a new end state, not at go-ahead.
        for words in (("design", "open", "gateway-choice"),
                      ("design", "open", "gateway-choice", "--text", "One gateway for every feed."),
                      ("design", "open", "sample-topic")):
            self.assertNotIn("Carte blanche", self.ok(*words))
        self.decide(design="gateway-choice")
        for words in (("design", "go-ahead", "gateway-choice", "review"),
                      ("design", "go-ahead", "gateway-choice", "--accept-findings", "The owner comes later.")):
            out = self.ok(*words)
            self.assertNotIn("Carte blanche", out)
            self.assertNotIn("Packet:", out)
        self.assertEqual(len(self.of("review.ran")), 1)
        # --spec links only at the open, and only a spec the log has.
        self.assertIn("no spec other-spec", self.no("design", "open", "third-topic", "--text", "x", "--spec",
                                                    "other-spec"))

    def test_critic_any_time(self):
        self.critic("The gateway has a single owner.")                     # before any decision
        self.decide()
        self.critic("Failover is not tested.")                             # mid-session
        self.ok("design", "park", "sample-topic", "--where", "Gateway decided.")
        self.critic("The retention store has no backup.")                  # while parked
        review = self.ok("design", "go-ahead", "sample-topic", "review")
        self.assertIn("Architecture critic: 3 runs on this topic, 3 kept findings (listed above).", review)
        kept = [row for row in self.state()["findings"].values()]
        for rec in kept:
            self.assertIn(f"Architecture critic {handle(rec['finding'])} [major]: {rec['text']}", review)
        refused = self.no("design", "go-ahead", "sample-topic")
        self.assertIn("Failover is not tested.", refused)
        self.ok("design", "go-ahead", "sample-topic", "--accept-findings", "The critic's three points wait.")
        self.critic("The new ADR has one option only.")                    # after go-ahead
        self.assertEqual([run["check"] for run in self.of("review.ran")], ["architecture"] * 4)

    def test_go_ahead_links_open_questions(self):
        question = self.ask(REGION)
        self.decide()
        out = self.ok("design", "go-ahead", "sample-topic", "--accept-findings", "The region stays open.")
        self.assertIn('1 open question linked under "Open questions"', out)
        spec = (self.root / SYSTEM / "architecture.md").read_text(encoding="utf-8")
        section = spec[spec.index("## Open questions"):]
        self.assertIn(f"- Open question {handle(question)} (design sample-topic; platform owner): "
                      f"[{VIEWS}/designs.md#sample-topic](../../views/designs.md#sample-topic)", section)
        self.assertNotIn(REGION, spec)
        # The linked record holds the question's text.
        self.ok("view")
        self.assertIn(REGION, (self.root / VIEWS / "designs.md").read_text(encoding="utf-8"))

    def test_go_ahead_writes_only_system_and_spec_adr(self):
        make_2_0_spec(self.root, SLUG, SPEC_TEXT)
        self.decide()
        outside = temp_dir()
        self.addCleanup(lambda: remove(outside))
        drawn = outside / "diagram.md"
        drawn.write_text("```mermaid\nflowchart LR\n  feed --> gateway\n```\n", encoding="utf-8")
        before = snapshot(self.root)
        preview = self.ok("design", "go-ahead", "sample-topic", "review", "--slice", SLUG, "--diagram-file",
                          str(drawn))
        self.assertEqual(snapshot(self.root), before)
        self.assertIn(f"Draft ADRs, a read-only preview (1); go-ahead writes them to {SPECS}/{SLUG}/adr/:", preview)
        self.assertRegex(preview, rf"--- {SPECS}/{SLUG}/adr/0001-[a-z0-9-]+\.md\n# ")
        self.assertIn(f"Diagrams drawn in chat (1): go-ahead stores them in {SYSTEM}/diagrams/sample-topic.md.",
                      preview)
        self.assertTrue(preview.endswith("Nothing is written.\n"))
        out = self.ok("design", "go-ahead", "sample-topic", "--slice", SLUG, "--diagram-file", str(drawn))
        self.assertIn(f"`{support._names.command('ship')} open-pr {SLUG}`", out)
        after = snapshot(self.root)
        changed = {rel for rel in set(before) | set(after) if before.get(rel) != after.get(rel)}
        log_and_views = {rel for rel in changed if rel.startswith((PROJECT_DIR + "/", VIEWS + "/"))}
        written = changed - log_and_views
        self.assertTrue(written)
        for rel in written:
            self.assertTrue(rel.startswith(SYSTEM + "/") or rel.startswith(f"{SPECS}/{SLUG}/adr/"), rel)
        self.assertIn(f"{SYSTEM}/architecture.md", written)
        self.assertIn(f"{SYSTEM}/diagrams/sample-topic.md", written)
        self.assertEqual(set(self.of("design.went_ahead")[-1]["wrote"]), written)
        self.assertIn("flowchart LR", after[f"{SYSTEM}/diagrams/sample-topic.md"].decode("utf-8"))
        self.assertIn("Diagrams: [", after[f"{SYSTEM}/architecture.md"].decode("utf-8"))
        self.assertFalse(any(rel.startswith(DESIGN + "/") for rel in changed))
        for rel in (f"{SPECS}/{SLUG}/spec.md", f"{SPECS}/{SLUG}/notes.md", f"{DESIGN}/sample-topic/exports/a.md",
                    f"{SYSTEM}/glossary.md", f"{SYSTEM}/diagrams/nested/x.md"):
            with self.subTest(rel=rel), self.assertRaises(PathGuardError):
                guarded_goahead_write(self.root, rel, b"# Sample\n")

    def test_small_fix_becomes_nomination(self):
        out = json.loads(self.ok("nominate", "add", "small-fix", "Rename the retry flag in the gateway config.",
                                 "ref", "design sample-topic", "yes"))
        self.assertEqual(out["appended"], ["nomination.recorded"])
        recorded = self.of("nomination.recorded")
        self.assertEqual([(row["kind"], row["ref"]) for row in recorded], [("small-fix", "design sample-topic")])
        status = self.ok("design", "current-status", "sample-topic")
        self.assertIn("Small fixes nominated (1)", status)
        self.assertIn(f"- {handle(recorded[0]['nomination'])}: Rename the retry flag in the gateway config.", status)
        self.assertIn(handle(recorded[0]["nomination"]), json.loads(self.ok("nominate", "list"))["text"])

    def test_requirement_goes_through_capture_and_is_linked(self):
        self.ok("append", "note.captured", "--design", "sample-topic", "--kind", "idea", "--text", "Keep it small.",
                "--by", "design")
        payload = {"title": "Gateway failover requirement", "date": "2026-12-01", "slug": "gateway-failover",
                   "design": "sample-topic",
                   "extractor": {"passages": [{"kind": "fact", "who": "person A",
                                               "quote": "The gateway must fail over within one minute."}]}}
        # Capture names the person running it, never a placeholder: the synthetic identity the capture tests use.
        subprocess.run(["git", "config", "user.name", "Alex Example"], cwd=self.root, check=True)
        self.ok("add-to-sot", "add-fact", stdin=json.dumps(payload))
        added = self.of("note.added")
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0]["design"], self.design)
        status = self.ok("design", "current-status", "sample-topic")
        self.assertIn("Linked notes (1)", status)
        self.assertIn(f"- {added[0]['note']}: Gateway failover requirement", status)
        # A capture that is not this-session links the note and sweeps nothing.
        self.assertIn("Notes not yet swept: 1", status)
        self.assertTrue((self.root / support.SOT / added[0]["note"] / "note.md").is_file())


if __name__ == "__main__":
    unittest.main()
