"""Go-ahead (2.0.0-alpha.16): the review from the log, the one reviewed write, and design.went_ahead.

Synthetic fixtures only: topic sample-topic, parties as roles.
"""

from __future__ import annotations

import json
import re
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names
from crav1_2.ids import handle, new_id
from crav1_2.paths import PROJECT_DIR
from crav1_2.schema import validate_event
from crav1_2.ulid import ulid
from test_cli import snapshot
from test_design_record import GATEWAY, Session

from support import SPECS, SYSTEM, VIEWS

SPEC = f"{SYSTEM}/architecture.md"
ADR = f"{SYSTEM}/adr"
RETENTION = "Log retention"
REGION = "Which region pair does the failover use?"
DAY = r"\d{4}-\d\d-\d\d"
SKILL = support.V2 / "skills" / f"{names.SKILL_PREFIX}design"


class GoAhead(Session):
    def setUp(self):
        super().setUp()
        self.ok("view")
        self.decide()
        self.gateway = self.last_decision()
        self.decide(question=RETENTION, options=["90 days", "1 year"], chosen="90 days",
                    why="The security owner asks for 90 days.", who="security owner")
        self.retention = self.last_decision()

    def read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def review(self) -> str:
        return self.ok("design", "go-ahead", "sample-topic", "review")

    def adrs(self, folder: str = ADR) -> list[str]:
        base = self.root / folder
        return sorted(path.name for path in base.iterdir()) if base.is_dir() else []

    def replace(self, old: str, chosen: str, other: str, why: str, question: str = GATEWAY) -> str:
        self.decide(question=question, options=[chosen, other], chosen=chosen, why=why, replaces=handle(old))
        return self.last_decision()

    def branch_line(self, replaces: str, chosen: str, other: str) -> None:
        """A replacement of the same decision made on another branch, as the union merge leaves it."""
        before = [line for line in self.lines() if line["type"] == "decision.made"][-1]
        event = validate_event({
            "v": 1, "id": ulid(), "after": before["after"], "at": before["at"], "by": "design", "for": "person B",
            "type": "decision.made",
            "data": {"decision": new_id("decision"), "design": self.design, "question": GATEWAY,
                     "options": [chosen, other], "chosen": chosen, "why": "The other branch wants it.",
                     "replaces": replaces},
        })
        with (self.root / PROJECT_DIR /"events.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(event) + "\n")

    def test_34_review_lists_each_finding_from_the_log_and_a_clean_topic_none(self):
        before = snapshot(self.root)
        out = self.review()
        self.assertEqual(out.splitlines()[0], "Go-ahead review of sample-topic, from the log: no findings.")
        self.assertEqual(snapshot(self.root), before)
        question = self.ask(REGION)
        self.ok("design", "stage", "sample-topic", "--label", "Gateway in test", "--reads", handle(self.retention))
        stage = [line for line in self.lines() if line["type"] == "stage.defined"][-1]["data"]["stage"]
        self.ok("design", "stage-settle", handle(stage))
        self.replace(self.retention, "1 year", "90 days", "Audit asks for a year.", RETENTION)
        self.replace(self.gateway, "Self-hosted gateway", "Managed gateway", "Logs must stay in the region.")
        self.branch_line(self.gateway, "Gateway inside the existing cluster", "Managed gateway")
        self.ok("append", "note.captured", "--design", self.design, "--kind", "concern", "--text",
                "The failover test may be skipped.", "--by", "design")
        before = snapshot(self.root)
        lines = self.review().splitlines()
        self.assertEqual(lines[0], "Go-ahead review of sample-topic, from the log: 4 findings.")
        self.assertRegex(lines[1], rf"^1\. Open question {handle(question)}: {re.escape(REGION)} \(platform owner, since {DAY}\)$")
        self.assertRegex(lines[2], rf'^2\. Clash: Two decisions on "{GATEWAY}" clash')
        self.assertEqual(lines[3], f"3. Stage 1, Gateway in test ({handle(stage)}): needs another look: "
                                   f"{handle(self.retention)} changed its pick after you settled it.")
        self.assertEqual(lines[4], "4. 1 note of this topic not yet swept into the SoT.")
        self.assertEqual(lines[-1], "Nothing is written.")
        self.assertEqual(snapshot(self.root), before)

    def test_35_the_block_goes_under_decided_never_confirmed_and_a_second_run_replaces_it(self):
        (self.root / SYSTEM).mkdir(parents=True)
        original = ("# Architecture\n\n## Confirmed\n\n- The service runs in one region.\n\n"
                    "## Decided, not built yet\n\nApproved designs that are not built yet.\n\n"
                    "## Open questions\n\n- Who owns the runbook? (platform owner)\n")
        (self.root / SPEC).write_text(original, encoding="utf-8")
        out = self.ok("design", "go-ahead", "sample-topic")
        self.assertIn("Run next:", out)
        # 2.0.0-alpha.28: one push path, through the commit word; never a raw git push or gh call.
        self.assertIn(f"`{names.COMMAND_PREFIX}commit and-push`", out)
        self.assertNotIn("git push", out)
        self.assertNotIn("gh pr create", out)
        self.assertNotIn("plan-from-spec", out)
        spec = self.read(SPEC)
        confirmed = spec[spec.index("## Confirmed"):spec.index("## Decided")]
        self.assertEqual(confirmed, "## Confirmed\n\n- The service runs in one region.\n\n")
        decided = spec[spec.index("## Decided, not built yet"):spec.index("## Open questions")]
        self.assertIn("Approved designs that are not built yet.\n\n### sample-topic (design topic)\n", decided)
        # Links are relative to the architecture page's own folder, the system notes.
        self.assertIn(f"Designed in: [{VIEWS}/designs.md#sample-topic](../../views/designs.md#sample-topic)", decided)
        self.assertIn("[ADR 0001](adr/0001-where-the-api-gateway-runs.md)", decided)
        self.assertIn("fails over without losing requests.", decided)
        self.ok("design", "open", "sample-topic", "--text", "The gateway fails over across two regions.")
        self.ok("design", "go-ahead", "sample-topic")
        spec = self.read(SPEC)
        self.assertEqual(spec.count("### sample-topic (design topic)"), 1)
        self.assertIn("The gateway fails over across two regions.", spec)
        self.assertEqual(spec[spec.index("## Confirmed"):spec.index("## Decided")], confirmed)
        self.assertTrue(spec.endswith("- Who owns the runbook? (platform owner)\n"))

    def test_goahead_on_base_branch_names_new_branch(self):
        # 2.0.0-alpha.47 (2.1): on a base branch the work branch comes first, and never open-pr for-design.
        if not (self.root / ".git").is_dir():
            self.skipTest("git is not installed")
        here = subprocess.run(["git", "symbolic-ref", "--short", "HEAD"], cwd=self.root, capture_output=True,
                              text=True, check=True).stdout.strip()
        self.assertIn(here, ("main", "master"))
        out = self.ok("design", "go-ahead", "sample-topic")
        ship = names.command("ship")
        self.assertIn(f"`{ship} new-branch sample-topic`", out)
        self.assertLess(out.index(f"{ship} new-branch"), out.index("commit and-push"))
        self.assertNotIn("open-pr for-design", out)
        self.assertNotIn(f"{ship} open-pr", out)

    def test_goahead_on_a_work_branch_opens_for_design(self):
        if not (self.root / ".git").is_dir():
            self.skipTest("git is not installed")
        subprocess.run(["git", "checkout", "-q", "-b", "design/sample-topic"], cwd=self.root, check=True)
        out = self.ok("design", "go-ahead", "sample-topic")
        ship = names.command("ship")
        self.assertNotIn("new-branch", out)
        self.assertLess(out.index("commit and-push"), out.index(f"{ship} open-pr for-design sample-topic"))

    def test_35_a_block_under_confirmed_is_refused_and_nothing_is_written(self):
        (self.root / SYSTEM).mkdir(parents=True)
        (self.root / SPEC).write_text("# Architecture\n\n## Confirmed\n\n### sample-topic (design topic)\n\nOld.\n",
                                      encoding="utf-8")
        before = snapshot(self.root)
        self.assertIn("never writes under ## Confirmed", self.no("design", "go-ahead", "sample-topic"))
        self.assertEqual(snapshot(self.root), before)

    def test_36_one_adr_per_live_decision_numbering_supersede_and_reword(self):
        folder = self.root / ADR
        folder.mkdir(parents=True)
        (folder / "0007-older-record.md").write_text("# ADR 0007: Older record\n\n- Status: accepted\n",
                                                     encoding="utf-8")
        self.ok("design", "go-ahead", "sample-topic")
        self.assertEqual(self.adrs(), ["0007-older-record.md", "0008-where-the-api-gateway-runs.md",
                                       "0009-log-retention.md"])
        adr = self.read(f"{ADR}/0009-log-retention.md")
        self.assertIn("# ADR 0009: Log retention\n\n- Status: accepted\n", adr)
        self.assertIn("- Deciders: security owner", adr)
        self.assertIn(f"- Decision: {handle(self.retention)} (`{self.retention}`)", adr)
        self.assertIn(f"- Designed in: [{VIEWS}/designs.md#sample-topic](../../../views/designs.md#sample-topic)", adr)
        self.assertIn('Chosen option: "90 days", because the security owner asks for 90 days.', adr)
        # A wording fix keeps its ADR; a new pick gets a new one and supersedes the old.
        self.ok("design", "decide", "--reword", handle(self.retention),
                stdin=json.dumps({"design": "sample-topic", "why": "The security owner asks for 90 days at most."}))
        newer = self.replace(self.gateway, "Self-hosted gateway", "Managed gateway", "Logs must stay in the region.")
        out = self.ok("design", "go-ahead", "sample-topic", "--accept-findings", "Accept the gateway reversal.")
        self.assertEqual(self.adrs(), ["0007-older-record.md", "0008-where-the-api-gateway-runs.md",
                                       "0009-log-retention.md", "0010-where-the-api-gateway-runs.md"])
        old = self.read(f"{ADR}/0008-where-the-api-gateway-runs.md")
        self.assertIn("- Status: superseded by [ADR 0010](0010-where-the-api-gateway-runs.md)\n", old)
        new = self.read(f"{ADR}/0010-where-the-api-gateway-runs.md")
        self.assertIn(f"- Decision: {handle(newer)}", new)
        self.assertIn("Supersedes [ADR 0008](0008-where-the-api-gateway-runs.md).", new)
        self.assertIn("- Status: accepted", self.read(f"{ADR}/0009-log-retention.md"))
        self.assertIn("marked superseded by ADR 0010", out)
        spec = self.read(SPEC)
        self.assertIn("[ADR 0009](adr/0009-log-retention.md), "
                      "[ADR 0010](adr/0010-where-the-api-gateway-runs.md)", spec)
        self.assertNotIn("0008", spec)

    def test_36_with_slice_the_records_go_to_the_spec_folder(self):
        (self.root / SPECS / "feed-intake").mkdir(parents=True)
        self.assertIn(f"no spec folder {SPECS}/other-spec/",
                      self.no("design", "go-ahead", "sample-topic", "--slice", "other-spec"))
        self.ok("design", "go-ahead", "sample-topic", "--slice", "feed-intake")
        self.assertEqual(self.adrs(f"{SPECS}/feed-intake/adr"),
                         ["0001-where-the-api-gateway-runs.md", "0002-log-retention.md"])
        self.assertIn("- Designed in: [" + VIEWS + "/designs.md#sample-topic](../../../views/designs.md#sample-topic)",
                      self.read(f"{SPECS}/feed-intake/adr/0002-log-retention.md"))
        self.assertIn("[ADR 0001](../../specs/feed-intake/adr/0001-where-the-api-gateway-runs.md)", self.read(SPEC))
        self.assertEqual(self.adrs(), [])
        self.assertEqual(self.lines()[-1]["data"]["slice"], "feed-intake")

    def test_37_findings_and_no_accept_write_nothing(self):
        self.ask(REGION)
        before = snapshot(self.root)
        err = self.no("design", "go-ahead", "sample-topic")
        self.assertIn("Nothing is written.", err)
        self.assertIn(REGION, err)
        self.assertEqual(snapshot(self.root), before)

    def test_38_still_open_questions_are_linked_in_open_questions_with_who(self):
        # 2.0.0-alpha.40 (A3 D9): linked, not copied. The line names the handle and who, and links the design record.
        question = self.ask(REGION)
        other = self.ask("Can access logs include client IP addresses?", who="security owner")
        out = self.ok("design", "go-ahead", "sample-topic", "--accept-findings", "Both questions stay open; go ahead.")
        self.assertIn('2 open questions linked under "Open questions"', out)
        spec = self.read(SPEC)
        section = spec[spec.index("## Open questions"):]
        link = f"[{VIEWS}/designs.md#sample-topic](../../views/designs.md#sample-topic)"
        self.assertIn(f"- Open question {handle(question)} (design sample-topic; platform owner): {link}", section)
        self.assertIn(f"- Open question {handle(other)} (design sample-topic; security owner): {link}", section)
        self.assertNotIn(REGION, spec)
        self.assertNotIn("client IP addresses", spec)
        self.ok("design", "go-ahead", "sample-topic", "--accept-findings", "Same again.")
        self.assertEqual(self.read(SPEC).count(handle(question)), 1)

    def test_39_went_ahead_event_views_and_a_later_reversal(self):
        self.ok("design", "go-ahead", "sample-topic")
        event = self.lines()[-1]
        self.assertEqual((event["type"], event["by"]), ("design.went_ahead", "design"))
        self.assertEqual(event["data"]["wrote"], sorted([SPEC, f"{ADR}/0001-where-the-api-gateway-runs.md",
                                                         f"{ADR}/0002-log-retention.md"]))
        self.assertNotIn("accepted_findings", event["data"])
        status = self.ok("design", "current-status", "sample-topic")
        self.assertRegex(status, rf"\nWent ahead {DAY}\.\n")
        self.assertRegex(self.read(f"{VIEWS}/designs.md"),rf"\nState: open, went ahead {DAY}\.\n")
        self.assertIn("written by its own engine word: design go-ahead",
                      self.no("append", "design.went_ahead", "--design", self.design, "--by", "design"))
        newer = self.replace(self.gateway, "Self-hosted gateway", "Managed gateway", "Logs must stay in the region.")
        lines = self.review().splitlines()
        self.assertEqual(lines[0], "Go-ahead review of sample-topic, from the log: 1 finding.")
        self.assertRegex(lines[1], rf'^1\. {handle(newer)} reverses {handle(self.gateway)}, accepted at the go-ahead '
                                   rf'on {DAY}: "{GATEWAY}" was managed gateway, now self-hosted gateway\. '
                                   "A reversal needs its own yes.$")
        self.ok("design", "go-ahead", "sample-topic", "--accept-findings", "Yes to the reversal.")
        self.assertEqual(self.lines()[-1]["data"]["accepted_findings"], ["Yes to the reversal."])
        self.assertIn("no findings", self.review())

    def test_40_nothing_outside_the_named_paths_and_no_git_side_effects(self):
        self.ok("design", "commit", "sample-topic")
        git = lambda *args: subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True).stdout
        refs = git("for-each-ref")
        head = git("rev-parse", "HEAD")
        before = snapshot(self.root)
        self.ok("design", "go-ahead", "sample-topic")
        after = snapshot(self.root)
        changed = {rel for rel in set(before) | set(after) if before.get(rel) != after.get(rel)}
        wrote = set(self.lines()[-1]["data"]["wrote"])
        allowed = wrote | {f"{PROJECT_DIR}/events.jsonl", f"{PROJECT_DIR}/snapshot.json", f"{VIEWS}/designs.md"}
        self.assertTrue(changed <= allowed, changed - allowed)
        self.assertTrue(wrote <= changed)
        self.assertEqual((git("for-each-ref"), git("rev-parse", "HEAD")), (refs, head))
        self.assertEqual(git("remote"), "")


class SkillText(unittest.TestCase):
    def test_41_the_go_ahead_branch_is_small_and_loaded_only_for_its_word(self):
        reference = (SKILL / "references" / "go-ahead.md").read_bytes()
        self.assertLessEqual(len(reference), 1400)
        text = reference.decode("utf-8").lower()
        for word in ("fan-out", "compare", "builds-on"):
            self.assertNotIn(word, text)
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        # The branch 1 limit (3,000 bytes) plus one tree line.
        self.assertLessEqual(len(skill.encode("utf-8")), 3000 + 120)
        self.assertEqual(re.findall(r"references/go-ahead\.md", skill), ["references/go-ahead.md"])
        mentions = [line for line in skill.splitlines() if "go-ahead" in line]
        self.assertEqual(len(mentions), 2, mentions)
        self.assertTrue(mentions[0].startswith("| `go-ahead`"))
        self.assertIn("do not suggest stages or go-ahead", mentions[1])


if __name__ == "__main__":
    unittest.main()
