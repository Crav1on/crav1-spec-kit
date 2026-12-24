"""Synthetic 1.x slices: part of the shared slice parser's corpus (test_slice_parse).

Until 2.0.0-alpha.33 they were the ready-check parity fixtures; the ready check reads the event log only since
alpha.34, and its rules are proved on ``ready_event_fixtures``. `expect` is kept as the 1.x answer each slice had.
Generic names only: sample-org-*, person A, person B, person C. Each fixture is
{"slug": ..., "files": {relative path under the slice's spec folder: text},
"events": [event, ...] (optional), "expect": {...}}. `expect` pins a few
facts so a fixture cannot pass by both checks being empty.
"""

from __future__ import annotations

from support import SPECS

PLAN_OK = "# Plan\n\nReviewed: 2026-11-20, P# open: 0\n\n## Approach\n\n1. Build the slice (T1, T2, T3, T4)\n"
SPEC_PLAIN = "# Sample-org slice\n\n## Requirements\n\n- R1 The slice works.\n"
VERIFY_T1 = (
    "# Verify\n\n## Tasks\n\n| Task | Name | Status | Verify |\n| --- | --- | --- | --- |\n"
    "| T1 | first | Implemented, verified | unit ok |\n"
)

ALL_READY = {
    "slug": "sample-org-all-ready",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": (
            "# Tasks\n\n"
            "- [x] T1: Add the order table\n"
            "- [ ] T2: Add the order route (after: T1)\n"
            "- [ ] T3: Add the order export (after: T1)\n"
            "- [ ] T4: Send the order mail (after: T2)\n"
        ),
        "verify.md": VERIFY_T1,
    },
    "expect": {"result": "ready", "buckets": {"T1": "done", "T2": "ready", "T3": "ready", "T4": "waits-in-order"}},
}

PUSHED_WAITING = f"""# Build progress

Walk: build-walk
Slice: {SPECS}/sample-org-merge-wait/
Branch: feat/sample-org-feed-store
Owner: self
Tasks: Store the feed once (T1)
Cut from: develop
Merge list: none

- Step: build T1
  Done: 2026-11-28T10:00:00+01:00
  Result: done

- Step: commit
  Done: 2026-11-28T10:20:00+01:00
  Result: done

- Step: open-pr
  Done: 2026-11-28T10:30:00+01:00
  Result: done (PR 41)

- Step: wait-merge
  Done: 2026-11-28T10:40:00+01:00
  Result: waits for PR 41
"""

MERGE_WAIT = {
    "slug": "sample-org-merge-wait",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": (
            "# Tasks\n\n"
            "- [ ] T1: Store the feed once (branch: feat/sample-org-feed-store)\n"
            "- [ ] T2: Add the feed note (after: T1) (branch: feat/sample-org-feed-notes)\n"
            "- [ ] T3: Write the runbook (after: ) (branch: feat/sample-org-feed-docs)\n"
        ),
        "build-progress/feat--sample-org-feed-store.md": PUSHED_WAITING,
    },
    "expect": {"result": "ready-partial", "buckets": {"T1": "waiting", "T2": "waiting", "T3": "ready"}},
}

APPROVAL = {
    "slug": "sample-org-approval",
    "files": {
        "spec.md": (
            SPEC_PLAIN + "\n## Approval needed\n\n"
            "- Person B approves the Sample-org price list before it goes live.\n"
            "  - Person: person B\n"
            "  - Holds: T2\n"
            "- Person C approves the export format.\n"
            "  - Person: person C\n"
            "  - Holds: T4\n"
            '  - Approved: person C, 2026-11-20, mail, "Yes, go ahead with that format" (accepted by person A 2026-11-21)\n'
            "- Someone signs off the T5 wording.\n"
        ),
        "plan.md": PLAN_OK,
        "tasks.md": (
            "# Tasks\n\n"
            "- [x] T1: Add the price table\n"
            "- [ ] T2: Publish the price list (after: T1)\n"
            "- [ ] T3: Mail the price list (after: T2)\n"
            "- [ ] T4: Export the price list (after: T1)\n"
            "- [ ] T5: Word the price notice (after: T1)\n"
        ),
        "verify.md": VERIFY_T1,
    },
    "expect": {"result": "ready-partial",
               "buckets": {"T2": "waiting", "T3": "waiting", "T4": "ready", "T5": "waiting"},
               "who": {"T2": "person B", "T3": "person B"}},
}

QUESTION = {
    "slug": "sample-org-question",
    "files": {
        "spec.md": (
            SPEC_PLAIN + "\n## Open questions\n\n"
            "- Which currency does Sample-org refund in?\n"
            "  - Blocks: T2\n"
            "  - owner: person B\n"
            "- Q: Should the receipt show the tax line?\n"
            "  - Blocks: none (later phase)\n"
            "- Does the export in T4 need a header row? Waiting for person C to confirm.\n"
            "- How long do we keep refunds?\n"
            "  - Answered: 90 days, person B, 2026-11-20.\n"
            "  - Blocks: T3\n"
        ),
        "plan.md": PLAN_OK,
        "tasks.md": (
            "# Tasks\n\n"
            "- [x] T1: Add the refund table\n"
            "- [ ] T2: Refund in the right currency (after: T1)\n"
            "- [ ] T3: Keep refunds (after: T1)\n"
            "- [ ] T4: Export refunds (after: T1)\n"
            "- [ ] T5: Mail the refund (after: T2)\n"
        ),
        "verify.md": VERIFY_T1,
    },
    "events": [{
        "type": "answer.matched",
        "data": {"note": "2026-11-26-refund-call", "passage": "p-002", "spec": "sample-org-question",
                 "question": "Which currency does Sample-org refund in?"},
    }],
    "expect": {"result": "not-ready",
               "buckets": {"T2": "blocked", "T3": "ready", "T4": "blocked", "T5": "waits-in-order"},
               "questions": {"Which currency does Sample-org refund in?": ["T2"],
                             "Does the export in T4 need a header row? Waiting for person C to confirm.": ["T4"]}},
}

WHOLE_SLICE = {
    "slug": "sample-org-whole-slice",
    "files": {
        "spec.md": SPEC_PLAIN + "\n## Open questions\n\n- Is this slice still wanted this quarter?\n",
        "plan.md": PLAN_OK,
        "tasks.md": "# Tasks\n\n- [x] T1: Add the table\n- [ ] T2: Add the route (after: T1)\n- [ ] T3: Add the page (after: T2)\n",
        "verify.md": VERIFY_T1,
    },
    "expect": {"result": "not-ready", "buckets": {"T2": "blocked", "T3": "blocked"}},
}

PUSHED_VERIFIED = f"""# Build progress

Walk: build-walk
Slice: {SPECS}/sample-org-same-branch/
Branch: feat/sample-org-store
Owner: self
Tasks: Store a retried order once (T5)
Cut from: develop
Merge list: none

- Step: build
  Done: 2026-11-28T10:00:00+01:00
  Result: done

- Step: verify
  Done: 2026-11-28T10:10:00+01:00
  Result: done

- Step: commit
  Done: 2026-11-28T10:20:00+01:00
  Result: done

- Step: open-pr
  Done: 2026-11-28T10:30:00+01:00
  Result: done (PR 41)
"""

SAME_BRANCH = {
    "slug": "sample-org-same-branch",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": (
            "# Tasks\n\n"
            "- [ ] T5 Store a retried order once (spec: R1) (branch: feat/sample-org-store)\n"
            "- [ ] T6 Add the retry note (spec: R1) (after: T5) (branch: feat/sample-org-store)\n"
            "- [ ] T7 Add the build pipeline (spec: R1) (after: T5) (branch: feat/sample-org-cicd)\n"
        ),
        "build-progress/feat--sample-org-store.md": PUSHED_VERIFIED,
    },
    "expect": {"result": "ready-partial", "buckets": {"T5": "waiting", "T6": "ready", "T7": "waiting"}},
}

MERGED_PROGRESS = f"""# Build progress

Walk: build-walk
Slice: {SPECS}/sample-org-merged-outside/
Branch: feat/sample-org-feed
Owner: self
Tasks: Store the feed (T1)

- Step: build T1
  Done: 2026-11-26T10:00:00+01:00
  Result: done

- Step: open-pr
  Done: 2026-11-26T10:30:00+01:00
  Result: done (PR 52)

- Step: merge-pr
  Done: 2026-11-27T09:00:00+01:00
  Result: merged (PR 52, merge commit 1a2b3c4d, merged on host 2026-11-27)
"""

MERGED_OUTSIDE = {
    "slug": "sample-org-merged-outside",
    "files": {
        "spec.md": SPEC_PLAIN + "\n## Match\n\n- Branch: feat/sample-org-feed-docs (PR 53, merged)\n",
        "plan.md": "# Plan\n\nReviewed: 2026-11-20, P# open: 0\n\n## Approach\n\n1. Build the feed\n",
        "tasks.md": (
            "# Tasks\n\n"
            "- [ ] T1: Store the feed (branch: feat/sample-org-feed)\n"
            "- [ ] T2: Show the feed (after: T1)\n"
            "- [ ] T3: Document the feed (branch: feat/sample-org-feed-docs)\n"
            "- [ ] T4: Announce the feed (after: T3) (PR 54, merged)\n"
            "- [ ] T5: Retire the old feed (after: T4)\n"
        ),
        "build-progress/feat--sample-org-feed.md": MERGED_PROGRESS,
    },
    "expect": {"result": "ready", "buckets": {"T1": "done", "T2": "ready", "T3": "done", "T4": "done", "T5": "ready"}},
}

BROKEN_WALK = {
    "slug": "sample-org-broken-walk",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": "# Tasks\n\n- [ ] T1: Add the table\n",
        "walk-progress.md": "# Walk progress\n\nWalk: tighten-and-plan-ready-to-build\n\n- Step: tighten-spec\n  Bogus: yes\n",
    },
    "expect": {"refused": "unknown line: Bogus: yes"},
}

BROKEN_TASKS = {
    "slug": "sample-org-broken-tasks",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": "# Tasks\n\nT1 Add the table, no checkbox\n* [ ] T2 a star bullet is not a task line\n",
    },
    "expect": {"result": "not-ready", "buckets": {}, "problems": 1},
}

BROKEN_SIDE_FILES = {
    "slug": "sample-org-broken-files",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": "# Plan\n\n## Approach\n\n1. Build it\n",
        "tasks.md": (
            "# Tasks\n\n"
            "- [x] T1: Add the table\n"
            "- [x] T2: Add the route\n"
            "- [x] T3: Add the page\n"
            "- [ ] T4: Add the mail (after: T1)\n"
            "- [ ] T5: Add the report (after: T1)\n"
            "- [ ] T6: Add the export (after: T1)\n"
        ),
        "verify.md": (
            "# Verify\n\n## Tasks\n\n| Task | Name | Status |\n| --- | --- | --- |\n"
            "| T1 | table | Implemented, verified |\n"
            "| T2 | route | Claimed done, unverified |\n"
            "| T3 |\n"
        ),
        "claims.md": (
            "# Claims\n\n"
            "In progress: feat/sample-org-mail, T4, person B, since 2026-11-28T09:00:00+01:00\n"
            "In progress: feat/sample-org-report, T5, person C, since yesterday\n"
            "this line is not a claim\n"
        ),
    },
    "events_raw": "{not json\n",
    "expect": {"result": "not-ready",
               "buckets": {"T1": "done", "T2": "needs-verify", "T3": "needs-verify", "T4": "waiting",
                           "T5": "waiting", "T6": "ready"},
               "problems": 1},
}

ORDER_PROBLEMS = {
    "slug": "sample-org-order-problems",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": "# Plan\n\nReviewed: 2026-11-20, P# open: 2\n",
        "tasks.md": (
            "# Tasks\n\n"
            "- [ ] T1: Add the table\n"
            "- [ ] T2: Add the route (after: T3)\n"
            "- [ ] T3: Add the page (after: T2)\n"
            "- [ ] T4: Add the mail (after: T9)\n"
            "- [ ] T5: Add the report (after: T1, PR 60)\n"
        ),
    },
    "expect": {"result": "not-ready",
               "buckets": {"T1": "ready", "T2": "blocked", "T3": "blocked", "T4": "blocked", "T5": "waiting"}},
}

NO_PLAN = {
    "slug": "sample-org-no-plan",
    "files": {
        "spec.md": SPEC_PLAIN,
        "tasks.md": "# Tasks\n\n- [x] T1: Add the table\n- [ ] T2: Add the route\n",
    },
    "expect": {"result": "not-ready", "buckets": {"T1": "needs-verify", "T2": "blocked"}},
}

OWN_CLAIM = {
    "slug": "sample-org-own-claim",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": "# Tasks\n\n- [ ] T1: Add the table\n- [ ] T2: Add the route (after: )\n",
        "claims.md": "# Claims\n\nIn progress: feat/sample-org-table, T1, person A, since 2026-11-28T09:00:00+01:00\n",
    },
    "expect": {"result": "ready", "buckets": {"T1": "ready", "T2": "ready"}},
}

BRANCH_LOOP = {
    "slug": "sample-org-branch-loop",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": (
            "# Plan\n\nReviewed: 2026-11-20, P# open: 0\n\n## Approach\n\n"
            "1. Store the Sample-org orders (T1, T3)\n"
            "2. Show the orders (T2)\n"
        ),
        "tasks.md": (
            "# Tasks\n\n"
            "- [ ] T1: Add the order table\n"
            "- [ ] T2: Add the order page (after: T1)\n"
            "- [ ] T3: Add the order index (after: T2)\n"
            "- [ ] T4: Write the order runbook (after: )\n"
        ),
    },
    "expect": {"result": "ready-partial", "buckets": {"T1": "blocked", "T2": "blocked", "T3": "blocked", "T4": "ready"}},
}

WALK_QUESTION_IDS = {
    "slug": "sample-org-walk-ids",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": "# Tasks\n\n- [ ] T1: Add the order table\n",
        "walk-progress.md": (
            "# Walk progress\n\nWalk: tighten-and-plan-ready-to-build\n\n- Step: tighten-spec\n"
            "  Done: 2026-11-20T10:00:00+01:00\n  Result: done\n  Spec version: 0123456789ab\n"
            "  Question ids: sample-org-q1@0123456789ab=a sample-org-q2@0123456789ab\n"
        ),
    },
    "expect": {"result": "ready", "buckets": {"T1": "ready"}},
}

DUPLICATE_IDS = {
    "slug": "sample-org-duplicate-ids",
    "files": {
        "spec.md": SPEC_PLAIN + "\n## Open questions\n\n- Q: Which currency?\n  - Blocks: T2\n- Q: Which currency?\n  - Blocks: T4\n",
        "plan.md": PLAN_OK,
        "tasks.md": (
            "# Tasks\n\n"
            "- [ ] T1: Add a (after: T2)\n"
            "- [ ] T2: Add b (after: )\n"
            "- [x] T1: Add c (after: )\n"
            "- [ ] T4: Add d (after: )\n"
        ),
        "verify.md": VERIFY_T1,
    },
    "expect": {"result": "not-ready", "buckets": {"T2": "blocked", "T4": "blocked"},
               "questions": {"Which currency?": ["T2", "T4"]}},
}

BAD_BYTES_TASKS = {
    "slug": "sample-org-bad-bytes",
    "files": {
        "spec.md": SPEC_PLAIN,
        "plan.md": PLAN_OK,
        "tasks.md": "# Tasks\n\n- [ ] T1: Add the order table\n",
    },
    "bytes": {"tasks.md": b"# Tasks\n\n- [ ] T1: Add the \xff\xfe table\n"},
    "expect": {"refused": "not UTF-8", "refused_1x": "UnicodeDecodeError"},
}

ALL = [ALL_READY, MERGE_WAIT, APPROVAL, QUESTION, WHOLE_SLICE, SAME_BRANCH, MERGED_OUTSIDE,
       BROKEN_WALK, BROKEN_TASKS, BROKEN_SIDE_FILES, ORDER_PROBLEMS, NO_PLAN, OWN_CLAIM, BRANCH_LOOP,
       WALK_QUESTION_IDS, DUPLICATE_IDS, BAD_BYTES_TASKS]
