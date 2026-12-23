"""Host-setup tasks (2.0.0-alpha.38; C131, C097, A11 D10), in both setups.

A host-setup task is a ``checks: host-setup`` task. Its worker drafts an idempotent apply and a read-only check in
the code repo under ``infra/ado/<slug>/`` or ``infra/github/<slug>/``. apply is named only after the recorded live
yes, verify runs the check only, and a script that sets or holds a secret is refused. The engine runs nothing.
"""

from __future__ import annotations

import unittest

from build_support import SLUG, BuildCase, write

from crav1_2.build_plan import build_word
from crav1_2.names import INFRA_DIRS

APPLY = """#!/usr/bin/env bash
# Idempotent: it reads the protection first and changes nothing when it is already on.
set -eu
if gh api repos/sample-org/sample-repo/branches/main/protection >/dev/null 2>&1; then exit 0; fi
gh api -X PUT repos/sample-org/sample-repo/branches/main/protection --input protection.json
"""
CHECK = """#!/usr/bin/env bash
set -eu
gh api repos/sample-org/sample-repo/branches/main/protection --jq .required_status_checks.strict
"""


class HostSetup(BuildCase):
    beside = False

    def setUp(self):
        super().setUp()
        self.ok_in(self.project, "task-add", SLUG, "Protect the main branch", "checks", "host-setup", "yes")
        self.folder = f"{INFRA_DIRS['github']}/{SLUG}"
        write(self.code, {f"{self.folder}/t4-apply.sh": APPLY, f"{self.folder}/t4-check.sh": CHECK})

    def host(self, *words: str) -> dict:
        return self.call(build_word, "host-setup", SLUG, "T4", *words)

    def test_apply_refused_without_live_yes(self):
        scripts = [self.code / f"{self.folder}/t4-{role}.sh" for role in ("apply", "check")]
        before = [path.read_bytes() for path in scripts]
        said = self.refused(build_word, "host-setup", SLUG, "T4", "apply")
        self.assertIn("apply runs only after the recorded live yes", said)
        self.assertIn(f"`build live {SLUG} T4 mark`", said)
        self.call(build_word, "live", SLUG, "T4", "mark", "yes")
        said = self.refused(build_word, "host-setup", SLUG, "T4", "apply")
        self.assertIn("is not recorded", said)
        self.call(build_word, "live", SLUG, "T4", "approve", "yes")
        out = self.host("apply")
        self.assertEqual(out["run"], f"bash {self.folder}/t4-apply.sh")
        self.assertIn("The engine runs nothing itself", out["text"])
        self.assertEqual([path.read_bytes() for path in scripts], before)  # nothing was run or rewritten
        self.assertEqual(sorted(path.name for path in (self.code / self.folder).iterdir()),
                         ["t4-apply.sh", "t4-check.sh"])
        self.assertIn("takes no yes", self.refused(build_word, "host-setup", SLUG, "T4", "apply", "yes"))

    def test_verify_runs_check_only(self):
        out = self.host("check")
        self.assertEqual(out["run"], f"bash {self.folder}/t4-check.sh")
        self.assertIsNone(out["apply"])
        self.assertNotIn("apply.sh", out["text"] + out["ending"])
        self.assertIn("verify record", out["ending"])
        shown = self.host()
        self.assertEqual(shown["scripts"]["host"], "github")
        self.assertEqual((shown["scripts"]["apply"], shown["scripts"]["check"]),
                         (f"{self.folder}/t4-apply.sh", f"{self.folder}/t4-check.sh"))
        # A host-setup task is a worker's: build next does not hold it as not built here.
        waits = {row["handle"]: row["why"] for row in self.call(build_word, "next", SLUG)["waiting"]}
        self.assertNotIn("guided", waits.get("T4", ""))

    def test_secrets_never_scripted(self):
        write(self.code, {f"{self.folder}/t4-apply.sh": APPLY + "gh secret set DEPLOY_TOKEN --body \"$TOKEN\"\n"})
        shown = self.host()
        self.assertEqual(len(shown["problems"]), 1)
        self.assertIn("secrets stay manual", shown["problems"][0])
        self.call(build_word, "live", SLUG, "T4", "mark", "yes")
        self.call(build_word, "live", SLUG, "T4", "approve", "yes")
        self.assertIn("sets or holds a secret", self.refused(build_word, "host-setup", SLUG, "T4", "apply"))
        write(self.code, {f"{self.folder}/t4-apply.sh": APPLY,
                          f"{self.folder}/t4-check.sh": CHECK + "API_KEY=sample-key-0123456789\n"})
        self.assertIn("sets or holds a secret", self.refused(build_word, "host-setup", SLUG, "T4", "check"))

    def test_only_a_host_setup_task(self):
        self.assertIn("is not a host-setup task", self.refused(build_word, "host-setup", SLUG, "T1"))


class HostSetupBeside(HostSetup):
    beside = True


if __name__ == "__main__":
    unittest.main()
