# Ready check: 1.x rules and where 2.0 implements them

Kit 2.0.0-alpha.7. The 2.0 ready check (`python -m crav1_2 ready-check <slug>`) reimplements the 1.x ready check (`walk_progress.py readiness`, skill `crav1-tighten-and-plan-ready-to-build`, and the scripts it loads from `crav1-tasks-ready-to-build`, `crav1-record-approval`, and `crav1-build-walk`). 2.0 does not import a 1.x script. The tests run the 1.x script as its own process to compare.

Parity means the same decided fields for the same slice: every task's bucket (Ready, Waiting, Waits in order, Blocked, Needs verify, Done), its reason text, and who it waits for; the counts row; the result (`ready`, `ready-partial`, `not-ready`); and which open questions hold which tasks. A refusal must be a refusal on both sides, with the 1.x message inside the 2.0 one.

Since 2.0.0-alpha.9 the 2.0 side reads task rows, sections, open questions, and pull-request numbers through the shared parser (`crav1_2/slice_parse.py`, rules in [slice-parse.md](slice-parse.md)). On the fixtures and the seeded sweep the result is the same as before. On a few lines the 2.0 reading is now the correct one where the 1.x readers still differ: a task row inside a code fence, the 2.0 owned comment on a `Blocks:` line, an indented `Blocks:` line without a dash, `T1,T2` without a space, a `## Risks (from review)` heading, `### Risks` inside another section, and a level one heading inside a section. Those are listed for a later 1.x release; the parity tests do not use them.

## Rules, in the order 1.x applies them

| 1.x rule | 1.x home | 2.0 home |
| --- | --- | --- |
| Task lines, `(after: …)`, and the inferred wait on the task before | `task_order.parse` | `slice_read.parse_tasks` |
| A task id written on two lines: the last line decides that id's order and merge mark | `task_order.analyse`, `walk_progress._task_rests` | `ready_check.order_reasons`, `build_rows` |
| Task name for display | `task_order.task_name` | `slice_read.task_name` |
| Recorded merge: `(PR n, merged)` or `(PR n) merged` on the task line, a merged Match `Branch:` line, a build-progress `merge-pr` result | `walk_progress._task_merged`, `_merged_branches`, `merged_walk_tasks` | `slice_read.task_merged`, `merged_branch_names`, `merged_walk_tasks` |
| Ticked or merged task: Done, or Needs verify from `verify.md` | `walk_progress.build_rows`, `_verify_for`, `_listed_not_implemented` | `ready_check._row_for`, `slice_read.verify_for`, `listed_not_implemented` |
| No `plan.md`: every open task Blocked | `walk_progress.build_rows` | `ready_check._row_for` |
| Kept-open questions: `Blocks:` tasks, `none`, `whole slice`, inferred `T#` in the text, missing, unparsed; `Q:` text; who from `owner:`, `Ask:`, "Waiting for", `Pending:`/`Asked:` | `question_blocks.kept_open`, `walk_progress._question_row`, `_oq_row` | `slice_read.open_questions`, `ready_check._question_row`, `_oq_row` |
| Plan `## Risks` line "do not implement until resolved" | `question_blocks.risks` | `slice_read.risk_blocks` |
| `## Approval needed` items, `Holds:`, `Approved:`, `Cleared:` | `approval_needed.items`, `holds` | `slice_read.approval_holds` |
| Dependency order: cycle, `after:` that names no task, waits on an open task | `task_order.analyse` | `ready_check.order_reasons`, `waves` |
| A dependency pushed and verified on the same branch counts as done (1.212.0) | `task_state.settled_on_branch`, `walk_progress._same_branch_deps` | `Slice.settled_on_branch`, `ready_check._same_branch_deps` |
| Plan review warning from `Reviewed: …, P# open: n` | `walk_progress.reviewed_warning` | `slice_read.reviewed_warning` |
| Claims: someone else's claim holds the task; your own does not | `claims.apply_to_rows`, `walk_progress.apply_built_claims`, `apply_built_tasks` | `ready_check.apply_claims`, `_apply_built_tasks` |
| Pushed and waiting for a merge (`comment`, `wait-merge`, built steps, open `open-pr`) | `walk_progress.progress_merge_waits`, `apply_progress_waits`, `progress_open_prs` | `slice_read.merge_waits`, `open_prs`, `ready_check.apply_progress_waits` |
| Pull request number on a merge wait from local files | `walk_progress.fill_merge_prs`, `branch_pr_numbers` | `ready_check.fill_merge_prs`, `_branch_pr_numbers` |
| Verified on a branch that is not merged (`Implemented, verified, tick pending`) | `walk_progress.apply_verified_on_branch` | `ready_check.apply_verified_on_branch` |
| Branch grouping and branches that wait for each other (Loop) | `build_map.build`, `_branch_loops`, `loop_line`, `loop_holds`, `walk_progress.apply_loop_holds` | `branch_map.assign_branches`, `loop_holds`, `ready_check.apply_loop_holds` |
| Merge deadlock | `walk_progress.apply_merge_deadlocks` | `ready_check.apply_merge_deadlocks` |
| A done dependency's open pull request, and `(after: PR n)` | `build_map.dependency_open_prs`, `after_pr_holds`, `walk_progress.apply_open_pr_holds` | `ready_check.apply_open_pr_holds` |
| Offer a task only when the walk can start it | `task_state.walk_starts`, `walk_progress.apply_walk_starts` | `ready_check.walk_starts`, `apply_walk_starts` |
| Release gates: `(after-release: …)`, manual prod task named on a release Risk | `walk_progress.release_gates`, `apply_release_gates` | `ready_check.apply_release_gates` |
| Which rows are waiting, blockers, or assumptions | `walk_progress.classify`, `_question_stays` | `ready_check.classify` |
| A task that waits on a held task is held too | `walk_progress.propagate_held` | `ready_check.propagate_held` |
| Result | `walk_progress.slice_result` | `ready_check.slice_result` |
| Counts row | `walk_progress.counts_for` | `ready_check.counts_for` |
| `walk-progress.md` line checks; resolve-open-questions recorded; kept question keys and close wordings | `walk_progress.parse_progress`, `resolve_ever_recorded`, `kept_question_keys`, `_question_alias` | `slice_read.parse_walk_progress`, `kept_keys`, `ready_check._alias_kept` |
| Maintainer session review: an anonymised digest of a kit session and a fixed checklist (1.221.0, opt-in, 1.x first) | `maintainer/crav1-session-review` `session_digest.py`, `review_report.py` | not in 2.0 yet |

## Differences left on purpose

- **No host lookup.** 1.x asks GitHub or Azure DevOps whether a waiting pull request merged and records the merge. 2.0 reads local files only, so a merge that nobody recorded still waits in 2.0. The ready check is read-only and works offline; the walk or `/crav1-merge-pr` records the merge. `compare-1x` runs 1.x with `CRAV1_NO_HOST_LOOKUP=1`, so both see the same facts.
- **No git.** When 1.x names a branch for the map, it asks git whether the branch is merged, deleted, or only on a remote, and may pick another name. 2.0 keeps the name the files give, which is what 1.x does when it cannot reach a repo. This changes only branch grouping and the Loop line. `compare-1x` runs 1.x on a copy outside the repo.
- **Reopened walk steps are not checked.** 1.x compares the step stamps in `walk-progress.md` with the current spec, plan, and tasks, and a reopened step can hold the result at `not-ready`. Those stamps belong to the tighten-and-plan walk, which stays 1.x in this phase. 2.0 checks the file's lines, so a file 1.x refuses is refused, and it reads whether resolve-open-questions was recorded. It does not judge drift. So 2.0 never treats the resolve-open-questions record as current: a question stays Waiting through its Blocks line, an inferred task, or a kept key, and a whole-slice question added after the record stays Blocked. 1.x sees that same edit as drift and agrees. The reply lists this under "Not checked here" whenever `walk-progress.md` records a step, and `compare-1x` names any reopened step 1.x found.
- **Nothing is written.** A 1.x ready-check run can rewrite `PR author:` lines, record a host merge, and write `build-map.md`. 2.0 writes nothing. `compare-1x` runs 1.x on a temporary copy, so the project does not change either.
- **The reply is 2.0's own.** 2.0 prints the buckets, the reasons, the blocking questions, and one `Run next:` block. It does not print the 1.x branch blocks, the merge list, the catch-up block, or the build map. Parity is on the decided fields above, not on the reply text.
- **2.0 adds what the SoT knows.** A blocking question that an `answer.matched` event already answered shows that note and passage, and the ending names `/crav1-2-link-to-spec`. The question stays open and still blocks, as in 1.x. A broken event log is listed as a problem, and the result still comes from the 1.x files, which 1.x never reads.
- **A build-progress file that is not UTF-8.** 1.x stops with a decode error on it. 2.0 skips that one file, lists it under Problem, and decides the rest. A `spec.md`, `plan.md`, `tasks.md`, `verify.md`, `claims.md`, or `walk-progress.md` that is not UTF-8 stops both checks.
- **Words, not flags.** The comparison word is `compare-1x`, not `--compare-1x`, as every 2.0 command takes words.
- **Scenarios without a test.** 2.0 reads the slice `spec.md` with the phase-2 parser (`ready_check_rows`) and lists each scenario whose `test` is empty. This build does not look for a covering test, so every parsed scenario is listed. Since 2.0.0-alpha.9 the scenario lint findings for that spec are listed next to it (`scenarios.problems`, each with its line); they do not change the result or the buckets. 1.x has no such list. It is not one of the compared fields.

## How parity is tested

`v2/tests/test_ready_check.py` runs seventeen synthetic slices (`v2/tests/ready_fixtures.py`) through both checks: all ready, waiting on a merge, waiting on an approval, blocked by an open question, a question that holds the whole slice, a same-branch task pushed and verified, tasks merged outside the walk, branches in a loop, order problems, no plan, your own claim, a repeated task id, a broken `walk-progress.md`, a `walk-progress.md` with answered question ids, a `tasks.md` with no task lines, a `tasks.md` that is not UTF-8, and broken `verify.md`, `claims.md`, and event-log lines. The answered-question-ids slice differs only by the reopened step 1.x finds, and the test checks that it is named. `v2/tests/test_ready_sweep.py` compares seeded random slices; `CRAV1_2_SWEEP=<count>` runs a longer sweep.
