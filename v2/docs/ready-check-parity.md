# Ready check on the event log

Kit 2.0.0-alpha.34. The 2.0 ready check (`python -m crav1_2 ready-check <slug>`) reads the folded event log only. Until 2.0.0-alpha.33 it reimplemented the 1.x ready check over the 1.x spec files and could run the 1.x script beside it to compare; that reader and the comparison are gone (2.0 is unreleased, so no old layout is read at run time). The one-time import of 1.x files into events is `import-1x`.

## One task-state function

`view_model.task_states(fold, slug, user)` answers, per task, `ready`, `waiting`, `held`, `claimed`, `built`, `verified` or `done`, with the reason. The ready check, the ready view (`crav1/views/ready.md`) and `build next` all call it (A5 F2, decision 14), so the walk, the view and the build give one Run next. `build next` adds only what is build-specific: a branch another user started, a task too big for the last worker, and the live yes.

## Rules that stay

| Rule | Events it reads | Test |
| --- | --- | --- |
| Merge wait: a task built or verified on a branch with an open pull request waits for that merge | `pr.opened`, `pr.merged`, `verify.recorded`, `branch.created` | `test_ready_events.py::SameRunNext::test_same_run_next_as_old_parity_fixture_merge_wait` |
| A merged branch makes its tasks done | `pr.merged` | `...::test_same_run_next_as_old_parity_fixture_merged_outside` |
| Merge order: a stacked branch's task blocked by a deadlock; branches whose bases loop | `branch.created` `base` | `...::test_same_run_next_as_old_parity_fixture_merge_deadlock`, `...branch_loop` |
| Approvals hold the tasks they name; a held task holds the tasks after it | `approval.requested` | `...::test_same_run_next_as_old_parity_fixture_approval` |
| A recorded yes clears the hold (1.x `Cleared:`) | `approval.recorded` | `...::test_same_run_next_as_old_parity_fixture_cleared` |
| Release gate: the first release and a prod yes | `approval.requested` role `release`, `pr.opened` `release` | `...::test_same_run_next_as_old_parity_fixture_release_gate` |
| Another user's claim holds; your own does not | `claim.taken`, `claim.released`, `repo.by_user` | `...::test_same_run_next_as_old_parity_fixture_claims`, `test_claim_by_other_user_shows_claimed` |
| A task with no `after` waits on nothing (A5 P17) | `task.created`, `task.changed` | `...::test_task_without_after_waits_on_nothing` |
| A kept finding that blocks the plan blocks every open task | `review.ran`, `finding.recorded` | `...::test_kept_finding_that_blocks_the_plan_holds_open_tasks` |

## Not checked

- **No host lookup.** A merge nobody recorded still waits; the ship and verify words record it.
- **No spec file.** Open questions in the spec text, `Reviewed:` warnings, verify rows and walk-progress stamps are 1.x file facts. The question read on the log comes with the tighten-and-plan flow in 2.0.0-alpha.35; the version-pin warning comes in alpha.43.
- **Nothing is written.** The build map is written only when asked (`build map`).
