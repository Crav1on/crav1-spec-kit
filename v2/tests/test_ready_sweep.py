"""Random synthetic slices: 2.0 and 1.x must agree on each one.

Seeded, so a failure names the seed that reproduces it. The default run is
small. Set CRAV1_2_SWEEP=<count> for a longer sweep; CRAV1_2_SWEEP_FROM
sets the first seed. Generic names only (contoso, person A to C).
"""

from __future__ import annotations

import os
import random
import unittest

from support import remove
from test_ready_check import ONE_X, USER, make_project

from crav1_2.ready_compare import compare

BRANCHES = ("feat/contoso-a", "feat/contoso-b", "feat/contoso-c")
PEOPLE = ("person A", "person B", "person C")
STATUSES = (
    "Implemented, verified", "Implemented, verified, tick pending", "Implemented, verified on branch",
    "Claimed done, unverified", "Verify failed", "Not implemented",
)
WORDS = ("order", "refund", "export", "mail", "report", "index", "page", "note")


def slice_for(seed: int) -> dict:
    rng = random.Random(seed)
    count = rng.randint(2, 7)
    ids = list(range(1, count + 1))
    lines = []
    for n in ids:
        bits = [f"- [{'x' if rng.random() < 0.3 else ' '}] T{n}: Add the {rng.choice(WORDS)} {rng.choice(WORDS)}"]
        roll = rng.random()
        if roll < 0.35:
            deps = rng.sample(ids, rng.randint(1, min(2, count)))
            bits.append(f"(after: {', '.join(f'T{d}' for d in deps)})")
        elif roll < 0.45:
            bits.append("(after: )")
        elif roll < 0.5:
            bits.append(f"(after: T{count + 3})")
        elif roll < 0.55:
            bits.append(f"(after: PR {rng.randint(60, 69)})")
        if rng.random() < 0.4:
            bits.append(f"(branch: {rng.choice(BRANCHES)})")
        if rng.random() < 0.1:
            bits.append(f"(PR {rng.randint(70, 79)}, merged)")
        elif rng.random() < 0.1:
            bits.append(f"(PR {rng.randint(70, 79)})")
        lines.append(" ".join(bits))
    files = {"tasks.md": "# Tasks\n\n" + "\n".join(lines) + "\n"}
    spec = ["# Contoso slice", "", "## Requirements", "", "- R1 It works.", ""]
    if rng.random() < 0.2:
        spec += ["## Match", "", f"- Branch: {rng.choice(BRANCHES)} (PR 80, merged)", ""]
    questions = []
    for q in range(rng.randint(0, 3)):
        roll = rng.random()
        text = f"- Which {rng.choice(WORDS)} does Contoso want for item {q}?"
        marks = []
        if roll < 0.4:
            marks.append(f"  - Blocks: {', '.join(f'T{t}' for t in sorted(rng.sample(ids, 1)))}")
        elif roll < 0.55:
            marks.append("  - Blocks: none")
        elif roll < 0.65:
            marks.append("  - Blocks: whole slice")
        elif roll < 0.72:
            marks.append("  - Blocks: later, maybe")
        elif roll < 0.85:
            text += f" It touches T{rng.choice(ids)}."
        if rng.random() < 0.4:
            marks.append(f"  - owner: {rng.choice(PEOPLE)}")
        if rng.random() < 0.2:
            marks.append(f"  - Answered: yes, {rng.choice(PEOPLE)}, 2026-11-20.")
        questions += [text, *marks]
    if questions:
        spec += ["## Open questions", "", *questions, ""]
    approvals = []
    for a in range(rng.randint(0, 2)):
        who = rng.choice(PEOPLE)
        approvals += [f"- {who.capitalize()} approves change {a}.", f"  - Person: {who}",
                      f"  - Holds: T{rng.choice(ids)}"]
        if rng.random() < 0.3:
            approvals.append(f'  - Approved: {who}, 2026-11-20, mail, "Yes, go" (accepted by person A 2026-11-21)')
    if approvals:
        spec += ["## Approval needed", "", *approvals, ""]
    files["spec.md"] = "\n".join(spec) + "\n"
    if rng.random() < 0.9:
        plan = ["# Plan", ""]
        roll = rng.random()
        if roll < 0.6:
            plan.append("Reviewed: 2026-11-20, P# open: 0")
        elif roll < 0.75:
            plan.append("Reviewed: 2026-11-20, P# open: 1")
        if rng.random() < 0.5:
            plan += ["", "## Approach", ""]
            for step in range(1, rng.randint(1, 3) + 1):
                named = sorted(rng.sample(ids, rng.randint(1, min(2, count))))
                plan.append(f"{step}. Build part {step} ({', '.join(f'T{t}' for t in named)})")
        if rng.random() < 0.15:
            plan += ["", "## Risks", "", "- The feed format: do not implement until resolved."]
        files["plan.md"] = "\n".join(plan) + "\n"
    if rng.random() < 0.7:
        rows = [f"| T{n} | task | {rng.choice(STATUSES)} | ok |" for n in ids if rng.random() < 0.6]
        files["verify.md"] = ("# Verify\n\n## Tasks\n\n| Task | Name | Status | Verify |\n| --- | --- | --- | --- |\n"
                              + "\n".join(rows) + "\n")
    if rng.random() < 0.3:
        claim = [f"In progress: {rng.choice(BRANCHES)}, T{rng.choice(ids)}, {rng.choice(PEOPLE)}, since 2026-11-28T09:00:00+01:00"
                 for _ in range(rng.randint(1, 2))]
        files["claims.md"] = "# Claims\n\n" + "\n".join(claim) + "\n"
    for branch in rng.sample(BRANCHES, rng.randint(0, 2)):
        tasks = sorted(rng.sample(ids, 1))
        pr = rng.randint(40, 49)
        steps = [f"- Step: build T{tasks[0]}\n  Done: 2026-11-28T10:00:00+01:00\n  Result: done"]
        if rng.random() < 0.6:
            steps.append("- Step: verify\n  Done: 2026-11-28T10:10:00+01:00\n  Result: done")
        if rng.random() < 0.7:
            steps.append(f"- Step: open-pr\n  Done: 2026-11-28T10:30:00+01:00\n  Result: done (PR {pr})")
            roll = rng.random()
            if roll < 0.3:
                steps.append(f"- Step: wait-merge\n  Done: 2026-11-28T10:40:00+01:00\n  Result: waits for PR {pr}")
            elif roll < 0.55:
                steps.append(f"- Step: merge-pr\n  Done: 2026-11-28T11:00:00+01:00\n  Result: merged (PR {pr}, merged on host 2026-11-28)")
        header = (f"# Build progress\n\nWalk: build-walk\nBranch: {branch}\nOwner: {rng.choice(('self', 'other'))}\n"
                  f"Tasks: work ({', '.join(f'T{t}' for t in tasks)})\n\n")
        files[f"build-progress/{branch.replace('/', '--')}.md"] = header + "\n\n".join(steps) + "\n"
    return {"slug": f"contoso-sweep-{seed}", "files": files}


@unittest.skip("2.0.0-alpha.34: the ready check reads the event log only; the 1.x compare is removed next")
class Sweep(unittest.TestCase):
    def test_random_slices_match_1x(self):
        start = int(os.environ.get("CRAV1_2_SWEEP_FROM", "1"))
        count = int(os.environ.get("CRAV1_2_SWEEP", "6"))
        for seed in range(start, start + count):
            fixture = slice_for(seed)
            project = make_project(fixture)
            try:
                out = compare(project, fixture["slug"], USER, script=ONE_X)
            finally:
                remove(project)
            with self.subTest(seed=seed):
                self.assertEqual(out["differences"], [], f"seed {seed}\n" + out["text"])


if __name__ == "__main__":
    unittest.main()
