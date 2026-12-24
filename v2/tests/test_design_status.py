"""current-status, the designs view and the decisions page for design decisions (2.0.0-alpha.13)."""

from __future__ import annotations

import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2 import generated as gen
from crav1_2.views import render_decisions
from test_design_record import GATEWAY, Session

from support import SOT, VIEWS, ulid_n

DESIGNS = f"{VIEWS}/designs.md"

RETENTION = "How long must gateway access logs be kept before deletion?"
CONCERN = "I worry the failover test will be skipped when the release is late."
WHERE = "Gateway is decided; I still need the retention number before we touch resilience."


class Picture(Session):
    """The samples of the brief: two decisions, one replaced, two open questions, one note, a park."""

    def setUp(self):
        super().setUp()
        self.ok("view")
        self.decide(options=["Managed gateway", "Self-hosted gateway", "Gateway inside the existing cluster"])
        self.first = self.last_decision()
        self.decide(question="Resilience level", options=["Active-passive across two zones", "Active-active",
                                                           "Single zone"],
                    chosen="Active-passive across two zones",
                    why="The failover budget does not justify active-active.")
        self.ask(RETENTION)
        self.ask("Can access logs include client IP addresses?", who="security owner")
        self.ok("append", "note.captured", "--design", self.design, "--kind", "concern", "--text", CONCERN,
                "--by", "design")
        self.ok("design", "park", "sample-topic", "--where", WHERE)
        self.decide(options=["Self-hosted gateway", "Managed gateway"], chosen="Self-hosted gateway",
                    why="The managed gateway cannot keep access logs inside the required region.",
                    replaces=self.first)

    def status(self) -> str:
        return self.ok("design", "current-status", "sample-topic")

    def test_current_status_has_the_sample_shape(self):
        before = self.lines()
        out = self.status()
        self.assertEqual(self.lines(), before)
        lines = out.splitlines()
        self.assertEqual(lines[0], "**Design session open: sample-topic**")
        self.assertEqual(lines[1], "")
        self.assertEqual(lines[2], "Decided (2)")
        self.assertRegex(lines[3], rf"^- {GATEWAY}: self-hosted gateway \(changed \d{{4}}-\d\d-\d\d, "
                                   r"was: managed gateway\)$")
        self.assertRegex(lines[4], r"^- Resilience level: active-passive across two zones \(\d{4}-\d\d-\d\d\)$")
        self.assertEqual(lines[6], "Open questions (2)")
        self.assertRegex(lines[7], rf"^- {re.escape(RETENTION)} \(platform owner, since \d{{4}}-\d\d-\d\d\)$")
        self.assertIn("(security owner, since", lines[8])
        self.assertRegex(lines[10], rf'^Parked: "{re.escape(WHERE)}" \(\d{{4}}-\d\d-\d\d\)$')
        self.assertEqual(lines[11], "Notes not yet swept: 1")
        self.assertEqual(len(lines), 12)
        self.assertNotIn("Run next", out)
        self.assertNotIn("next", out.lower().replace("not yet", ""))

    def test_the_status_line_says_parked_after_park(self):
        self.ok("design", "park", "sample-topic", "--where", WHERE)
        self.assertTrue(self.status().startswith("**Design session parked: sample-topic**\n"))

    def sweep(self, design: str, n: int) -> None:
        note = {
            "v": 1, "id": ulid_n(9000 + n), "at": "2026-12-31T10:00:00Z", "by": "engine", "type": "note.added",
            "data": {"note": f"2026-12-31-session-{n}", "kinds": ["session"], "date": "2026-12-31", "files": [],
                     "from_sources": None, "passages": 0, "vendor": "claude", "captured_from": "live-context",
                     "design": design},
        }
        self.ok("append", stdin=json.dumps(note))

    def test_a_sweep_note_for_this_design_clears_the_count_and_another_design_does_not(self):
        self.ok("design", "open", "other-topic", "--text", "Another end state.")
        other = [line for line in self.lines() if line["type"] == "design.opened"][-1]["data"]["design"]
        self.sweep(other, 1)
        self.assertIn("Notes not yet swept: 1", self.status())
        self.sweep(self.design, 2)
        self.assertIn("Notes not yet swept: 0", self.status())
        self.ok("append", "note.captured", "--design", self.design, "--kind", "idea", "--text", "Keep it small.",
                "--by", "design")
        self.assertIn("Notes not yet swept: 1", self.status())

    def test_reworded_shows_as_reworded(self):
        current = self.last_decision()
        self.ok("design", "decide", "--reword", current,
                stdin=json.dumps({"design": "sample-topic", "why": "Access logs must stay in the region."}))
        out = self.status()
        self.assertRegex(out, rf"- {GATEWAY}: self-hosted gateway \(reworded \d{{4}}-\d\d-\d\d\)")
        self.assertIn(", reworded): self-hosted gateway", self.read(DESIGNS))

    def read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def test_designs_md_is_the_generated_record(self):
        text = self.read(DESIGNS)
        lines = text.splitlines()
        self.assertEqual(lines[0], gen.HEADER)
        self.assertEqual(lines[1], f"<!-- upto {self.lines()[-1]['id']} -->")
        self.assertEqual(lines[2:5], ["# Designs", "", "## sample-topic"])
        self.assertIn(f'Where we were (parked 20', text)
        self.assertRegex(text, rf"- \*\*{GATEWAY}\*\* \(D-\w{{4}}, \d{{4}}-\d\d-\d\d, changed, was managed gateway\): "
                               r"self-hosted gateway, over managed gateway\. Why: the managed gateway cannot keep "
                               r"access logs inside the required region\.")
        self.assertRegex(text, r"- \*\*Resilience level\*\* \(D-\w{4}, \d{4}-\d\d-\d\d\): active-passive across two "
                               r"zones, over active-active and single zone\. Why: the failover budget")
        # The replaced decision shows only as the was of its replacement.
        self.assertEqual(text.count(f"**{GATEWAY}**"), 1)
        self.assertRegex(text, rf"- Q-\w{{4}} {re.escape(RETENTION)} \(platform owner, asked \d{{4}}-\d\d-\d\d\)")
        self.assertRegex(text, rf'- \d{{4}}-\d\d-\d\d concern: "{re.escape(CONCERN)}"')
        # Written once: a second view changes nothing.
        before = (self.root / DESIGNS).read_bytes()
        result = json.loads(self.ok("view"))
        self.assertNotIn(DESIGNS, result["wrote"])
        self.assertEqual((self.root / DESIGNS).read_bytes(), before)
        # The SoT index links the views folder from its own folder.
        self.assertIn("[Designs](../views/designs.md)", self.read(f"{SOT}/index.md"))
        self.assertNotIn("designs.md", self.read(f"{VIEWS}/.gitignore"))

    def test_empty_sections_are_left_out(self):
        self.ok("design", "open", "empty-topic", "--text", "Nothing decided yet.")
        text = self.read(DESIGNS)
        section =text.split("## empty-topic", 1)[1].split("## sample-topic", 1)[0]
        self.assertEqual(section, "\n\nState: open.\n\n")
        self.assertLess(text.index("## empty-topic"), text.index("## sample-topic"))


# The SoT decisions page for test_views' legacy log, as the alpha.12 views.py renders it.
LEGACY_DECISIONS = (
    "# Decisions\n\nGenerated from the event log. Do not edit. Entries are never edited, only superseded.\n\n"
    '<a id="D-0005"></a>\n**T12 waits for the answer (D-0005)** · 2026-11-25T12:04:40+01:00 · chosen '
    "ask-security-owner · over keep-current-rule\nAccepting: T12 waits for the answer\n"
    "Facts: café — partner B says yes (F-0031)\nAffects: Unnamed task (T12)\n"
    "Check: T12 has a recorded security answer before it starts\nCard: Which way does partner B go? (C-0003)\n"
    "Superseded by T12 waits for the answer (D-0005)\n"
)


class DecisionsPage(Session):
    def test_a_design_decision_is_a_short_block_and_legacy_ones_are_unchanged(self):
        from test_views import _events  # noqa: PLC0415  the legacy link-to-spec fixture

        from crav1_2.fold import fold_events  # noqa: PLC0415

        legacy = render_decisions(fold_events(_events()))
        self.decide()
        state = self.state()
        text = render_decisions(state)
        did = self.last_decision()
        block = text.split(f'<a id="{did}"></a>\n', 1)[1]
        self.assertRegex(block, rf"^\*\*D-\w{{4}}\*\* · \d{{4}}-\d\d-\d\d · {GATEWAY}\n"
                                r"Chosen: Managed gateway · over Self-hosted gateway\n"
                                r"Why: Nobody owns patching a self-hosted gateway\.\n$")
        self.assertNotIn("(none)", text)
        # A legacy-only log still renders byte for byte as alpha.12 rendered it.
        self.assertEqual(legacy, LEGACY_DECISIONS)


SKILL = support.V2 / "skills" / f"{kit_names.SKILL_PREFIX}design"


class SkillText(unittest.TestCase):
    def test_the_skill_is_thin_and_does_not_steer(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.encode("utf-8")), 3000)
        self.assertIn(f"name: {kit_names.SKILL_PREFIX}design", text)
        self.assertIn("do not recommend a next step", text)
        self.assertIn("Never steer", text)
        self.assertNotIn("Run next", text)
        # go-ahead.md (2.0.0-alpha.16), ui-design.md (2.0.0-alpha.40, a trial word) and export-proposal.md
        # (2.0.0-alpha.44) are loaded only for their word.
        self.assertEqual(sorted(re.findall(r"references/[\w.-]+", text)),
                         ["references/decide.md"] * 2 + ["references/export-proposal.md", "references/go-ahead.md",
                                                         "references/ui-design.md"])
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()),
                         ["decide.md", "export-proposal.md", "go-ahead.md", "ui-design.md"])
        self.assertLessEqual(len((SKILL / "references" / "decide.md").read_bytes()), 1600)

    def test_install_lists_and_installs_the_skill(self):
        import install  # noqa: PLC0415  v2/install.py

        names = {rel for rel, _data in install.payloads(support.V2)}
        self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}design/SKILL.md", names)
        self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}design/references/decide.md", names)
        self.assertIn(f"{kit_names.CURSOR_PLUGIN}/skills{kit_names.COMMAND_PREFIX}design/SKILL.md", names)


class TopicSlug(Session):
    def test_append_takes_the_topic_slug_for_design(self):
        self.ok("append", "note.captured", "--design", "sample-topic", "--kind", "idea", "--text", "Keep it.",
                "--by", "design")
        self.assertEqual(self.lines()[-1]["data"]["design"], self.design)
        self.assertIn("no design topic", self.no("append", "note.captured", "--design", "other-topic", "--kind",
                                                 "idea", "--text", "x", "--by", "design"))


if __name__ == "__main__":
    unittest.main()
