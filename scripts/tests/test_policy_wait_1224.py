"""1.224.0: the build walk waits for a required Build policy run at the merge
step instead of stopping with "run again" (policy_wait.py)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".cursor/skills/crav1/crav1-build-walk/scripts/policy_wait.py"
REFS = ROOT / ".cursor/skills/crav1/crav1-build-walk/references"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pw = load(SCRIPT, "policy_wait_test_1224")

ORG = "https://dev.azure.com/contoso"
PROJECT = "contoso-orders"
SLUG = "contoso-orders"
BRANCH = "feature/some-feature"


def policy(status: str, run=4512, name="contoso-ci", blocking=True, expired=False, kind="Build"):
    context = {"buildId": run, "buildDefinitionId": 6}
    if name:
        context["buildDefinitionName"] = name
    if expired:
        context["isExpired"] = True
    return {"status": status, "context": context,
            "configuration": {"isEnabled": True, "isBlocking": blocking, "type": {"displayName": kind},
                              "settings": {"buildDefinitionId": 6}}}


REVIEWERS = {"status": "approved", "configuration": {"isEnabled": True, "isBlocking": True,
                                                    "type": {"displayName": "Minimum number of reviewers"}}}


class FakeHost:
    """A faked host: one answer per read, the last one repeats."""

    def __init__(self, answers, host="azure"):
        self.answers = answers
        self.host = host
        self.number = 87
        self.reads = 0

    def read(self):
        answer = self.answers[min(self.reads, len(self.answers) - 1)]
        self.reads += 1
        return answer


class FakeClock:
    def __init__(self):
        self.now = 1_800_000_000.0
        self.slept = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def azure(*statuses, **kw):
    return {"builds": pw.azure_builds([REVIEWERS] + [policy(s, **kw) for s in statuses], ORG, PROJECT)}


def run_wait(answers, host="azure", **kw):
    clock = FakeClock()
    fake = FakeHost(answers, host)
    out = pw.wait(fake, clock=clock, sleep=clock.sleep, **kw)
    return out, fake, clock


def walk_state(phase="merge-pr"):
    return {"mode": "walk", "owner": "self", "branch": BRANCH, "base": "develop", "slug": SLUG,
            "tasks": [{"id": "T18", "title": "Add the build pipeline"}], "pr": 87, "phase": phase}


class AzureReads(unittest.TestCase):
    def test_only_enabled_blocking_build_policies_count(self):
        rows = pw.azure_builds([REVIEWERS, policy("running"), policy("approved", run=11, blocking=False),
                                policy("notApplicable", run=12)], ORG, PROJECT)
        self.assertEqual([row["run"] for row in rows], [4512])
        self.assertEqual(rows[0]["state"], "pending")
        self.assertEqual(rows[0]["url"], f"{ORG}/{PROJECT}/_build/results?buildId=4512")

    def test_name_first_numbers_in_parentheses(self):
        row = pw.azure_builds([policy("queued")], ORG, PROJECT)[0]
        self.assertEqual(pw.label(row), "contoso-ci (pipeline 6, run 4512)")
        nameless = pw.azure_builds([policy("queued", name=None)], ORG, PROJECT)[0]
        self.assertEqual(pw.label(nameless), "pipeline name not read (pipeline 6, run 4512)")
        named = pw.azure_builds([policy("queued", name=None)], ORG, PROJECT, namer=lambda run: "contoso-ci")[0]
        self.assertEqual(pw.label(named), "contoso-ci (pipeline 6, run 4512)")


class WaitWithFakedHost(unittest.TestCase):
    def test_passed_after_running(self):
        out, fake, clock = run_wait([azure("queued"), azure("running"), azure("approved")])
        self.assertEqual(out["state"], "passed")
        self.assertEqual(out["next"], "merge-card")
        self.assertEqual(fake.reads, 3)
        self.assertEqual(out["line"], "contoso-ci (pipeline 6, run 4512) for pull request 87 passed.")
        self.assertTrue(all(30 <= s <= 60 for s in clock.slept))

    def test_failed_names_the_run_link(self):
        out, _, _ = run_wait([azure("running"), azure("rejected")])
        self.assertEqual(out["state"], "failed")
        self.assertEqual(out["next"], "stop")
        link = f"{ORG}/{PROJECT}/_build/results?buildId=4512"
        self.assertEqual(out["url"], link)
        self.assertEqual(out["line"], f"contoso-ci (pipeline 6, run 4512) for pull request 87 failed. Run: {link}")

    def test_timeout_after_the_default_twenty_minutes(self):
        out, fake, clock = run_wait([azure("running")], call_seconds=3600)
        self.assertEqual(out["state"], "timeout")
        self.assertEqual(out["next"], "run-again")
        self.assertIn("still running after 20 minutes", out["line"])
        self.assertLessEqual(clock.now - 1_800_000_000.0, 20 * 60)
        self.assertGreater(fake.reads, 20)

    def test_limit_is_configurable(self):
        out, _, _ = run_wait([azure("running")], limit_minutes=5, call_seconds=3600)
        self.assertEqual(out["state"], "timeout")
        self.assertIn("after 5 minutes", out["line"])

    def test_unreadable_host(self):
        out, fake, _ = run_wait([{"error": "az has no login"}])
        self.assertEqual(out["state"], "unknown")
        self.assertEqual(out["next"], "run-again")
        self.assertEqual(fake.reads, 1)
        self.assertEqual(out["line"], "The required build for pull request 87 could not be read: az has no login.")

    def test_no_required_build_goes_to_the_merge_card(self):
        out, _, _ = run_wait([{"builds": []}])
        self.assertEqual(out["state"], "none")
        self.assertEqual(out["next"], "merge-card")

    def test_one_call_stops_at_its_own_time_and_the_next_waits_on(self):
        out, _, clock = run_wait([azure("running")])
        self.assertEqual(out["state"], "waiting")
        self.assertEqual(out["next"], "wait-again")
        self.assertLessEqual(clock.now - 1_800_000_000.0, pw.DEFAULT_CALL_SECONDS)
        deadline = pw._epoch(out["until"])
        self.assertEqual(deadline, 1_800_000_000.0 + 20 * 60)
        clock2 = FakeClock()
        clock2.now = clock.now
        later = pw.wait(FakeHost([azure("running")]), until=deadline, clock=clock2, sleep=clock2.sleep)
        self.assertEqual(later["state"], "waiting")
        clock3 = FakeClock()
        clock3.now = clock2.now
        last = pw.wait(FakeHost([azure("running")]), until=deadline, clock=clock3, sleep=clock3.sleep)
        self.assertEqual(last["state"], "timeout")
        self.assertLessEqual(clock3.now, deadline)

    def test_interval_stays_between_thirty_and_sixty_seconds(self):
        self.assertEqual(pw.clamp_interval(5), 30)
        self.assertEqual(pw.clamp_interval(600), 60)
        self.assertEqual(pw.clamp_interval(45), 45)

    def test_expired_build_is_not_waited_on(self):
        out, fake, _ = run_wait([azure("queued", expired=True)])
        self.assertEqual(out["next"], "run-again")
        self.assertEqual(fake.reads, 1)
        self.assertIn("expired", out["line"])

    def test_github_required_checks(self):
        pending = [{"name": "build", "workflow": "contoso-ci", "bucket": "pending", "state": "IN_PROGRESS",
                    "link": "https://github.com/contoso/orders/actions/runs/123/job/9"}]
        failed = [dict(pending[0], bucket="fail", state="FAILURE")]
        passed = [dict(pending[0], bucket="pass", state="SUCCESS")]
        out, _, _ = run_wait([{"builds": pw.github_builds(pending)}, {"builds": pw.github_builds(passed)}], host="github")
        self.assertEqual(out["state"], "passed")
        self.assertEqual(out["line"], "contoso-ci (run 123) for pull request 87 passed.")
        out, _, _ = run_wait([{"builds": pw.github_builds(failed)}], host="github")
        self.assertEqual(out["state"], "failed")
        self.assertIn("actions/runs/123", out["url"])


class WalkMoves(unittest.TestCase):
    def test_passed_leads_to_the_merge_offer(self):
        out, _, _ = run_wait([azure("running"), azure("approved")])
        step = pw.walk_step(out, walk_state())
        self.assertEqual(step["next"], "merge-card")
        self.assertTrue(step["merge"])
        self.assertNotIn("ending", step)

    def test_failed_stops_with_the_failure_and_link(self):
        out, _, _ = run_wait([azure("rejected")])
        step = pw.walk_step(out, walk_state())
        self.assertEqual(step["next"], "stop")
        self.assertFalse(step["merge"])
        self.assertIn("failed. Run: https://dev.azure.com/contoso/contoso-orders/_build/results?buildId=4512", step["ending"])
        self.assertIn("Once a fixed build passes, merge PR 87 for T18:", step["ending"])
        self.assertIn("nothing was merged", step["ending"])
        self.assertEqual(step["lead"], "Stopped before the merge: the required build failed.")
        self.assertNotIn("Run the same command again", step["ending"])

    def test_timeout_and_unreadable_fall_back_to_the_same_command_again(self):
        for answers in ([azure("running")], [{"error": "az has no login"}]):
            with self.subTest(answers=answers):
                out, _, _ = run_wait(answers, call_seconds=3600)
                step = pw.walk_step(out, walk_state())
                self.assertEqual(step["next"], "run-again")
                self.assertFalse(step["merge"])
                self.assertIn("Run the same command again", step["ending"])
                self.assertIn(f"`/crav1-build-walk {SLUG} T18`", step["ending"])
                self.assertEqual(step["command"], f"/crav1-build-walk {SLUG} T18")
                self.assertIn("Run next:", step["ending"])


class CommandLine(unittest.TestCase):
    def run_cli(self, fixture: dict, *extra: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            fx = Path(tmp) / "host.json"
            fx.write_text(json.dumps(fixture), encoding="utf-8")
            state = Path(tmp) / "state.json"
            state.write_text(json.dumps(walk_state()), encoding="utf-8")
            done = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "wait", "--pr", "87",
                                   "--from-json", str(fx), "--state-json", str(state), *extra],
                                  capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            return json.loads(done.stdout)

    def fixture(self, *polls):
        return {"host": "azure", "number": 87, "org": ORG, "project": PROJECT, "polls": list(polls)}

    def test_passed_failed_timeout_unreadable(self):
        out = self.run_cli(self.fixture([policy("running")], [policy("approved")]))
        self.assertEqual((out["state"], out["walk"]["next"]), ("passed", "merge-card"))
        out = self.run_cli(self.fixture([policy("rejected")]))
        self.assertEqual((out["state"], out["walk"]["next"]), ("failed", "stop"))
        out = self.run_cli(self.fixture([policy("running")]), "--limit", "2")
        self.assertEqual((out["state"], out["walk"]["next"]), ("timeout", "run-again"))
        out = self.run_cli(self.fixture({"_error": "no-login"}))
        self.assertEqual((out["state"], out["walk"]["next"]), ("unknown", "run-again"))
        self.assertIn("az has no login", out["line"])

    def test_waiting_gives_the_same_command_with_its_deadline(self):
        out = self.run_cli(self.fixture([policy("running")]))
        self.assertEqual(out["state"], "waiting")
        self.assertIn("scripts/policy_wait.py wait --pr 87", out["again"])
        self.assertIn(f"--until {out['until']}", out["again"])
        self.assertNotIn("--from-json", out["again"])

    def test_read_only_commands(self):
        text = SCRIPT.read_text(encoding="utf-8")
        for word in ("queue\"", "--bypass", "\"update\"", "\"complete\"", "rerun", "\"approve\""):
            self.assertNotIn(word, text)


class Reference(unittest.TestCase):
    def test_merge_step_points_at_the_wait_and_its_reference_holds_it(self):
        steps = (REFS / "steps.md").read_text(encoding="utf-8")
        self.assertIn("policy-wait.md", steps)
        ref = (REFS / "policy-wait.md").read_text(encoding="utf-8")
        self.assertTrue(ref.splitlines()[2].startswith("First step:") or "First step:" in ref[:600])
        self.assertIn("policy_wait.py wait", ref)
        self.assertIn("timeout: 600000", ref)
        self.assertNotIn("policy_wait", (REFS.parent / "SKILL.md").read_text(encoding="utf-8"))
        self.assertNotIn("rebase", ref.replace("never a rebase", ""))


if __name__ == "__main__":
    unittest.main()
