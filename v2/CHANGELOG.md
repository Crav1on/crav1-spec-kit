# Changelog

## Unreleased

Safety, data-policy and core guardrails built before 2.0.0. 118 parity ledger rows move off `not yet`; the cutover gate goes from 773 to 655 rows. No swap-over runs.

- Environments: pre-prod is told apart from production. Pre-prod, shared-with-prod and prod-only resources are read for shape and connections only, after one yes, and naming production stops the read before anything is listed.
- Personal data: imports, drafts and posted reviews keep work contact details, remove private ones and always remove secrets, with no per-import card.
- Approvals: a constraint that needs a person's yes becomes an approval holding the right tasks; a recorded yes keeps who, when, where and the quote; a material change voids it; test, docs and chore changes are implied approvals; a skip needs a reason.
- Planning: the 1.x check kinds are back, a missing linter stops before the build, production writes must be their own owned task, and `plan lint` flags any that slip through. Plan check reads decision records and diagrams and refuses code.
- Branches: the build checks the branch before any worker starts, never stays on a base branch and never stashes; spec and doc commits may land on a base.
- Claims and branch runs: finished claims clear on their own, old claims warn but are never released, a plan rewrite leaves a claimed task alone, and a branch run guards each task, catches up by merging and stops after a fair try of three attempts.
- Cards and rules: one set of card rules checked by kit lint, one closing yes that lists every write, a short always-on rule installed beside the skills, a folder-shape lint, and the engine call rules (UTF-8, one interpreter, host temp folder, `get <field>`, capped output).

## 2.0.0-alpha.49 (2026-12-24)

Parity ledger reconciliation, the enforced ledger gate and the pre-2.0.0 docs pass. The last of three cleanup alphas before 2.0.0. Nothing is renamed and no swap-over runs: this build keeps `.crav1-2/`, the `/crav1-2-` commands and the `crav1-2` plugin, and the 2.0.0 swap-over waits for the owner's yes. The cutover gate can now be counted and enforced. It is not met: 1,712 function rows are still `not yet`.

What changes for you: nothing in a project. The read-out skill says what `read-live-now … yes` writes, and the rehearsal's rollback ending says to commit the pin.

**What happens**

- The parity ledger (1.1, 2.3, 2.4, 2.6, 2.7, 2.12, 3.5). `v2/docs/parity-ledger.md` is now the reconciled ledger: C001 to C151, 2,817 function rows. It is reconciled against this branch:
  - 308 proved `ported` marks of the old ledger are carried to the same rows (7 rows matched by hand where only the settled path changed), and the test names that had gone are fixed to the tests that prove the rows;
  - the rows alpha.47 and alpha.48 fixed are marked;
  - every open row of C017, C027, C029, C033 to C035, C038, C086 to C088, C090, C094, C096, C098, C100, C103, C104 and C124 to C130 is marked `ported`, or its note starts `partial:` or `not built:`;
  - 60 overstatements are demoted to `not yet` with a `partial:` note;
  - the 12 rows of the `kit2` flag and the `install-kit2` and `uninstall-kit2` cards are `dropped (decision 26, 2026-12-02)`;
  - the retired folder names and the stale notes are fixed, among them verify's tick note;
  - the capability statuses, the summary line and Appendix A are worked out again from the rows. A `not yet` row whose note starts `partial:` makes its capability `partial`.
- The rows now: ported 446, folded 54, superseded 236, later 130, kit tooling 15, dropped 224, not yet 1,712.
- The gate (1.1, 2.13). `python3 scripts/kit-lint.py . --gate` prints every `not yet` row, by capability, and exits 1 while any is left, or when the ledger is missing or has a problem. The normal lint run still prints the gate line as a report and fails on problems only. The gate counts 1,712 `not yet` rows in 134 capabilities; the most are in C075 (38), C030 (34), C129 (34), C111 (32) and C017 (30).
  - The release checklist holds the full per-row list, between `<!-- ledger gate: start -->` and `<!-- ledger gate: end -->`. `kit-lint.py . --write-gate-block` writes it, and kit lint fails when it is stale. Item 7 now reads that `--gate` exits 0.
  - `scripts/swap_over_kit.py` gains the check `gate`. It reports the gate on the swapped root as met or not met. 2.0.0 needs it met.
- Kit lint takes the Parts `later`, `kit tooling` and `dropped`, and alpha.20 to alpha.49. It refuses `carried`, retired on 2026-12-20, as a row status, a capability status and a Part.
- Docs (2.8, 3.2, 3.20):
  - `verify record` ticks the task on a passing row, and unticks it on a later failed or unverified row while its branch is not merged.
  - The words rule: the words a user types after a skill live in the words table; the engine sub-words they run live in the engine's usage text (`cli._usage`) and the table's engine column.
  - The spec lifecycle table has no blank line inside it. `branch_map.py` says the build words import its event part. The README history names alpha.35, alpha.45 and alpha.46. The edit-task example names every wait, since a new `after` replaces them.
  - The read-out skill names the glossary once, and says `read-live-now … yes` also writes `env.marked` and the environments page.
  - `docs/design.md` owns the sandbox and the exports, and `docs/flows/design.md` the session; each links the other.
- Readers and the swap docs (3.6, 3.7, 3.10, 3.11):
  - `docs/flows/events.md` lists which readers go per user through `repo.by_user` (claims, the close-check, the re-review base, the walk resume, the merge gates), and which read shared project state (approvals, the plan review's handled findings, Azure Boards link lookups).
  - `swap-preview` copies the whole repo, `.git` included, to a temporary folder and runs git there; it needs a commit and a clean work tree. Its docstring and release checklist item 1 say so.
  - The 80-line cap of the project preview was approved by the owner on 2026-12-23. It is a cap on the preview's length, not a load-size baseline.
  - The rollback ending says: commit `version_pin` in `settings.json` so the pin holds for everyone.
  - `token-baseline.md` states the reference rule as `measure.common_reference` applies it.
- Release notes (3.3, 3.15): the new `v2/docs/release-notes-2.0.0.md` is the plain draft for the 2.0.0 section. It lists every lossy point of the 1.x move as the move preview names them: the dropped `kit.json` vendors, the `chain.json` squash override, `Blocks:` holds that become whole-spec holds, the dropped `x (after y)` promotion form, binary and non-UTF-8 files, and a `See also:` line with no answered question. It is in `names.DOCS_SKIPPED` until 2.0.0.
- Critique (3.16): `critique` takes only pull requests the log knows as a change target. A number with no recorded pull request is no target: name its branch or its commit range.
- The 1.x maintainer opt-in (3.17): the 1.x `--with maintainer` opt-in installs nothing since 2.0.0-alpha.43, because the maintainer skill and its two scripts became `scripts/session_review.py`, which has no skill and no install. This note is here and not in the 1.x changelog: appending it to the 1.230.1 section makes the three bundled 1.x skill changelogs (the newest 15 releases) stale, and rebuilding them would change 1.x skill and plugin files.
- Swapped-copy tests: four tests that took the `crav1-` prefix, the `.crav1` folder or the `/crav1-` keys of the 1.x map as a 1.x mark now tell 1.x from 2.0 by contents, so they pass on the swapped copy with the final names.

**What stays**

- No rename, no swap-over and no 1.x file change. The final 2.0 names are unchanged.
- No event type or field changes.
- The 80-line preview cap. The token baseline only goes down (25,061 to 25,057 tokens).

**Compatibility**

- On Azure DevOps (3.6), `signed_in` reads the Azure account, so `review.posted.reviewer` is the account name, not the git name. Older records under the git name stop counting as yours, so the next re-review is a full review. An older changes-needed under the git name is not cleared by a newer approve under the account name.
- `ledger_gate` returns `items` (capability, title, line, function) beside its counts. Kit lint gains `--gate` and `--write-gate-block`, and the 2.0 checks gain the stale-block check. The rehearsal's `CHECKS` gain `gate`.
- `names.DOCS_SKIPPED` adds `release-notes-2.0.0.md`. `swap_over.rollback_ending` is new; with a pin written the ending names the pin commit.

**Tests**

- New in `scripts/tests/test_parity_ledger_lint.py`: `test_reconciled_part_values_accepted`, `test_carried_status_refused`, `test_gate_mode_fails_on_not_yet_rows`, `test_gate_lists_every_row`, `test_release_checklist_gate_block_matches_ledger`; `test_parts_through_alpha_46_accepted` is now `test_parts_through_alpha_49_accepted`, and the unknown Part is `alpha.50`. New in `scripts/tests/test_swap_over_kit.py`: `test_swap_over_kit_reports_gate`.
- New: `v2/tests/test_ledger.py` (`test_capability_status_follows_rows`, `test_appendix_a_counts_match_rows`, `test_no_carried_rows`, `test_kit2_rows_dropped`, `test_every_ported_row_names_a_real_test`); `test_release_notes.py` (`test_release_notes_list_every_move_lossy_point`, `test_release_notes_are_plain`); `test_swap_over.py` `test_rollback_ending_says_commit_the_pin`; `test_spec_lifecycle.py` `test_lifecycle_words_table_renders`; `test_words_table.py` `test_split_rule_and_the_edit_task_example`; `test_verify_skill.py` `test_verify_doc_says_a_passing_row_ticks`.
- Changed: `test_add_show.py` `OneX.test_v1_names_do_not_match_crav1_2`, `test_ending_words.py` `test_no_ending_names_a_1x_or_retired_word`, `test_install.py` `SkillText.test_no_literal_project_folder_in_skill_or_agent_text` and `test_words_table.py` `test_the_roster_is_thirteen_skills` pass on the swapped copy; `test_swap_preview.py` asserts the cap is 80; the version asserts are `2.0.0-alpha.49`.
- Ledger: the rows change as above.

## 2.0.0-alpha.48 (2026-12-24)

Cutover safety, the 1.x-to-2.0 move, swapped-root paths and synthetic test names. The second of three cleanup alphas before 2.0.0. Nothing real is renamed: this build keeps `.crav1-2/`, the `/crav1-2-` commands, the `crav1-2` plugin and the 1.x folders where they are, and every rename runs on scratch copies only. `swap-over apply` and `rollback` still refuse outside a scratch copy.

What changes for you: `move-from-1x` checks every target before it writes anything, its preview lists what the move does not keep, and answered 1.x questions arrive as answers. `swap-preview` no longer lists the kit-side moves.

**What happens**

- Kit layout (1.2): one names constant, `KIT_ENGINE_DIRS`, says where a kit tree keeps its engine: the root from 2.0.0, `v2/` before it. `update-kit` accepts a release tag with `install.py` at the root or in `v2/`, root first. `ask-kit` and `whats-new` cite paths from the kit root (`README.md:<n>`). The 2.0 tests read the 2.0 names and the layout from `names` or a `tests/` helper.
- The 2.0 tooling home and the full rehearsal (1.2, 3.9): `V1_DIR`, `KIT_MOVES` and `KIT2_CARDS` leave the shipped `names.py` for `scripts/swap_over_kit.py`, which gains `preview`. The 2.0 tooling stays at the swapped root `scripts/`. The rehearsal runs the full scratch suite, the 2.0 lint on the swapped root and the 1.x lint on `v1/`, renames the project folder too, and rebuilds the token baseline in the copy. The apply order is unchanged: `move-from-1x`, stamp, lint, `git mv`, one commit.
- 1.x and 2.0 folders (1.3): a `.crav1/` is 1.x by what it holds, never by its name. The swap-over parks a confirmed 1.x `.crav1/` as `.crav1x/`, extracts from it and removes it in the same one commit. A failed extraction commits nothing, keeps `.crav1x/` and names it; `rollback yes` puts `.crav1/` back byte for byte. A `crav1` Cursor plugin is 1.x when its version is `1.*`, or when it has no readable version and no install record names it.
- The move fails safely (2.10, 3.18): `move-from-1x` runs its plan as a dry pass first and checks every target (no existing file, a writable parent, no slug in both spec folders); any problem refuses with the full list and writes nothing. `todo convert` stages the full new JSONL files beside the targets, reads them back, and only then moves them into place.
- The move preview (3.3, 3.15, 3.18): a new section, "What the move does not keep", names each dropped `kit.json` vendor, the `chain.json` squash override, each `Blocks:` hold that becomes a whole-spec hold, each promotion line in the `x (after y)` form and each binary or non-UTF-8 file left out, with the file and line.
- Old answers (3.16): an answered 1.x question becomes `question.opened`, then `question.answered` with its `Answered:` text; the item ids of a `See also:` line under it become the answer's `refs`. A `See also:` line with no answered question stays in the moved spec text and is listed in the preview.
- Sample names (1.4): the tests use only the listed samples (`v2/tests/samples.py`, `CONTRIBUTING.md`): `sample-org`, `sample-repo`, `example.com`, `person A`, `person B`, `203.0.113.7`, the git user `tester` and the redaction-test domain `sample-org.se`.

**What stays**

- The 1.x move as built, the binary refusal in `guarded_write`, every event's `for` (and `login` on host events), and the 80-line cap of the project preview.
- `LEGACY_1X_NOTES` stays: the move reads it.
- No 1.x file changes and no runtime legacy path map. The `.crav1x` step is a cutover step, not a path reader. The 2.0.0 swap-over stays held.

**Compatibility**

- No event type changes.
- `swap-preview` drops its kit-side moves (the `kit` key and the "Kit-side moves" lines).
- `names.py` loses `V1_DIR`, `KIT_MOVES` and `KIT2_CARDS`, and gains `KIT_ENGINE_DIRS`, `KIT_INSTALLER`, `kit_engine_dir`, `LEGACY_1X_PARKED`, `LEGACY_1X_USER_PARKED` and the parked settings files; `paths.py` gains `PARKED_TODOS`, `guarded_todo_stage` and `guarded_todo_replace`.
- The todo conversion uses a staged replace instead of an append. The move's preview result gains `not_kept`; the install result gains `parked_1x`.
- The record commit after an import of source changes names the plugin id through `names`.

**Tests**

- New: `test_update_kit.py` `test_update_accepts_root_or_v2_install`; `test_help_words.py` `test_ask_kit_cites_from_kit_root`; `test_parity_ledger_lint.py` `test_tests_spell_no_2_0_names`.
- New: `test_swap_over_kit.py` `test_kit_constants_not_in_shipped_names`, `test_2_0_tooling_stays_at_root_after_move`, `test_default_runs_full_scratch_and_root_lint`, `test_helper_preview_lists_kit_moves`, `test_folder_and_user_path_rename_rehearsed`.
- New: `test_swap_over.py` `test_one_x_detected_by_contents_not_name`, `test_2_0_crav1_not_treated_as_1x`, `test_one_x_parked_as_crav1x_then_extracted`, `test_crav1x_removed_in_cutover_commit`, `test_failed_extraction_keeps_crav1x_and_commits_nothing`, `test_plugin_named_crav1_with_2_0_record_is_not_1x`.
- New: `test_move_from_1x.py` `test_move_refuses_before_any_write_when_a_target_exists`, `test_preview_lists_every_lossy_point`, `test_after_form_promotion_line_flagged`, `test_binary_left_out_named_in_preview`, `test_answered_question_becomes_events`, `test_see_also_becomes_refs`; `test_todos_jsonl.py` `test_todo_conversion_failed_readback_leaves_no_partial_write`, `test_todo_conversion_moves_staged_files_into_place`.
- New: `test_samples.py` `test_tests_use_only_listed_samples`.
- Changed: the swap-preview line cap counts the project lines; `test_names.py` pins the names for the layout it runs in; the version asserts are `2.0.0-alpha.48`.
- Ledger: no row changes status.

## 2.0.0-alpha.47 (2026-12-23)

Command-word rule, engine correctness and safety fixes. The first of three cleanup alphas before 2.0.0. Command words are readable names again, every ending names a 2.0 word with its slug, and a set of engine fixes closes gaps in holds, host logins, outside text, Azure Boards, exports and live reads. Nothing is renamed on disk and no swap-over runs.

What changes for you: type `where-we-stand <slug>`, `move-from-1x` and the six report words such as `report-feature-short <slug>`. The shortened words are gone. A review is posted only when the host CLI is signed in.

**What happens**

- Command words (3.1): a word is a hyphenated multi-word name, two or more lowercase words with digits allowed. The briefed names are back: `where-we-stand <slug>` (lens `where-we-stand`), `move-from-1x` with no argument, and `report-feature-short`, `report-feature-full`, `report-change-short`, `report-change-full`, `report-build-short`, `report-build-full`. The planned playbook report takes the same shape. The engine words stay `report <what> short|full <target>` and `import-1x`.
- Endings (2.1, 3.19):
  - `flow show` names only the 2.0 word of a part.
  - The design go-ahead on a base branch names `ship new-branch` first and never `open-pr for-design`.
  - The plan review warning and the no-spec change line carry their slug.
  - The ship, release-pr and bug-lane endings go through `words.run_next`. The plan and spec lanes name the built word, or nothing needed now, never a later release.
- Build, plan and verify (2.2, 2.5, 2.9): `plan write` offers each built piece `finish`, `add-a-test` or `leave` in the recap and the new payload key `pieces`. `finish` cuts one build task, `add-a-test` one unit or integration test task, and `leave` cuts nothing. The Built pieces line records the choice, and the yes is refused while a piece has no choice.
- `whats-new since <version>` (2.11): every newer changelog section, newest first, with its summary and cite.
- Holds (3.4): a bare "release" wait is no longer met. A wait is met by the merged pull request's number, its branch or its target branch. `merge-pr for-release` lifts only the holds it met.
- Host login and outside text (3.6, 3.8):
  - `review post` and `review posted` refuse with the sign-in line when no host login is read, and post and record nothing.
  - `env.marked` carries the Azure login on Azure marks.
  - The release pull request body names each merged pull request by number and feature, never by branch.
  - A thread reply that is not plain is refused.
- Azure Boards (3.12):
  - An update sends only the title and the description, so an item moved on the board is never moved back.
  - With the data policy on, the pull names no commenter.
  - A failed parent link is tried again on the next push.
- Import, export, close-check and live reads (3.13 to 3.15):
  - The import-file ending counts the new lines.
  - The export cleanup removes only the exact files the run wrote.
  - The close-check line and the design `current-status` name the kept findings and full-fix nominations that no task links, with the `walk edit-task … links <handle>` words.
  - Every `read-live-now` environment read goes through `env.guarded_read`.
- Install (3.17): the install record keeps no credential from the origin URL.
- Event model (3.21, 3.22): a recheck run records `review.ran` check `recheck`.

**What stays**

- The step-only hold scope (`full|S#`), the posted-text allowlist, the export drop-and-count, the opt-in feature check, the parent-only `relation add`, the linked-only `work-item.md`, the comment GET, `retired_kept` and the pre-`alpha.43` update refusal.
- The ready-check scenario change and the "Changes needed" verdict rule.
- The Codex user-level skills path `names.CODEX_SKILLS` (`.codex/skills`) is unchanged and kept in one constant. It could not be checked against the current Codex docs from this build. The 1.x vendor tree uses the project folder `.agents/skills/`.
- No 1.x file changes, and no runtime legacy path map. Old changelog sections keep the old word names as history.

**Compatibility**

- Renamed words, with no alias: `where-stand` is `where-we-stand` (and the lens `where-stand` is `where-we-stand`); `move-from 1x` is `move-from-1x`; `report-feature|change|build <target> short|full` are the six `report-<what>-short|full <target>` words. `REPORT_OPTIONS` loses `short` and `full`.
- `question.unheld` gains the optional field `scope` (shape `hold-scope`): with it only the hold of that scope is lifted. `merge-pr for-release` writes it. Lint flags a scope the question does not hold.
- `review.ran` `check` gains the value `recheck`. Earlier logs with check `carte-blanche` and agent `recheck-repos` still read as recheck runs.
- `plan write` reads the optional payload key `pieces` (`{"<piece>": "finish" | "add-a-test" | "leave"}`, or `{"choice": "add-a-test", "checks": "integration"}`), and returns `pieces`.
- `review.posted` is refused without a signed-in host login. Its `reviewer` is never git `user.name` or a made-up name.
- `env.marked` carries `login` on Azure and Azure DevOps marks too.
- `whats-new` takes the new option `since` (`guide news since <version>`).
- Result keys: `import-file` returns `new_lines`, and a word that runs the close-check returns `unlinked`.

**Tests**

- New: `test_words_table.py` `test_words_are_hyphenated_multi_word_names` (renamed) and `test_restored_readable_words`; `test_ending_words.py` (`test_endings_name_their_slug`, `test_no_ending_names_a_1x_or_retired_word`); `test_flows.py` `test_flow_show_names_no_1x_command`; `test_design_goahead.py` `test_goahead_on_base_branch_names_new_branch` and `test_goahead_on_a_work_branch_opens_for_design`.
- New: `test_auto_verify.py` `RangeFailure.test_failed_task_in_a_range_build`; `test_plan_write.py` `test_built_piece_finish_cuts_a_task`, `test_built_piece_add_a_test_cuts_a_test_task`, `test_built_piece_leave_cuts_nothing`, `test_built_piece_without_choice_refused`; the no-yes pull request assert in `test_single_task_verifies_and_ticks_push_still_asks`.
- New: `test_help_words.py` `test_whats_new_since_lists_newer_sections`, `test_whats_new_since_newest_says_nothing_newer`, `test_whats_new_since_bad_version_refused`.
- New: `test_holds_events.py` `test_release_merge_lifts_only_the_matching_hold`, `test_unrelated_hold_stays_after_release_merge`, `test_unheld_with_scope_lifts_one_scope`; `test_waits_met_rule` now expects a bare release to be unmet.
- New: `test_review_post.py` `test_review_posted_refused_without_login`; `test_env_read.py` `test_azure_env_marked_carries_login` and `test_azure_login_not_read_keeps_the_mark_without_one`; `test_ship_release.py` `test_release_pr_with_merged_spec_branch`; `test_thread_events.py` `test_thread_reply_not_plain_refused`. Gate A checks the login on every host event.
- New: `test_boards.py` `test_update_leaves_unchanged_area_and_iteration`, `test_pull_commenters_neutral_with_policy_on`, `test_failed_parent_link_retried_on_next_push`, with the synthetic fixture case `azure-boards-work-item-update` `child-under-feature`.
- New: `test_import_file.py` `test_import_ending_counts_the_new_lines`; `test_export.py` `test_export_cleanup_deletes_only_the_file_it_wrote`; `test_close_check.py` `test_unlinked_finding_and_nomination_listed`; `test_known_live.py` `test_read_live_now_goes_through_guarded_read`.
- New: `test_install.py` `test_install_record_strips_origin_credentials`; `test_recheck.py` `test_recheck_run_has_its_own_check`; `test_ai_notes.py` `test_ai_note_marked_without_note_added_passes_lint_and_folds`.
- Changed: the review tests read the signed-in login from the viewer fixture (the Azure one is `azure-account-user`); the version asserts are `2.0.0-alpha.47`.
- Ledger: two `crav1-plan-from-spec` built-piece rows are now ported (choice A and choice B).

## 2.0.0-alpha.46 (2026-12-23)

Swap-over rehearsal. The whole 2.0.0 swap-over and its rollback run on scratch copies only. Nothing real is renamed in this alpha: this branch keeps `.crav1-2/`, the `/crav1-2-` commands, the `crav1-2` plugin, the kit repo layout and the 1.x folders. The real swap is 2.0.0. The rehearsal proves three things. `swap-preview` equals the real rename, byte for byte. The dry run and the rollback are clean. The cutover gate can be counted.

What changes for you: nothing in a real project. On a scratch copy, `swap-over dry-run` shows the swap, `swap-over apply yes` makes it in one commit, and `swap-over rollback yes` undoes it.

**What happens**

- New engine word `swap-over` (new `crav1_2/swap_over.py`): `dry-run`, `apply [yes]` and `rollback [yes]`.
  - `apply yes` makes one commit. If 1.x files remain, it moves them first with `move-from 1x`, with no commit and no record commit of the move's own (`move_word(commit=False)`). It refreshes the engine stamp and runs `lint`; the findings are reported and never block. Then it removes the 1.x `.gitignore` the move leaves in `.crav1/`, moves `.crav1-2/` to `.crav1/` with `git mv`, and fixes every line that names the folder. Those lines are the first line of each generated view (the ignored fast-churn ones too), the views `.gitignore`, and the files in the folder. The event logs are moved, never rewritten.
  - `rollback yes` reverts that commit with `git revert`, so history is kept. It puts back the ignored files the apply moved or removed, from a backup in the git folder. It pins the release the project was on before the swap (`version_pin`, written to the settings file and not committed, as `update` writes it).
  - In this alpha `apply` and `rollback` refuse outside a scratch copy. A scratch copy is one whose git folder holds the rehearsal's marker `names.SWAP_OVER_SCRATCH`, or a test run with `CRAV1_2_SWAP_OVER_FOR_TESTS=1`. 2.0.0 lifts this.
  - The plan runs the rename first. Here the move, the stamp and the lint run before the `git mv`. The engine still reads its folder as `.crav1-2/`, and the 1.x `.crav1/` folder must be emptied before the project folder can take its name. 2.0.0, whose engine reads `.crav1/`, runs them after.
- `swap-preview` lists every rename the swap makes:
  - the words-table renames: every built word, every 1.x command (the clash names `/crav1-help` and `/crav1-review-pr` among them) and every skill an earlier alpha built (`words.BUILT_TO_FINAL`);
  - the Codex user-level path and its `$` command prefix, beside the five install paths and the plugin id;
  - `work-item.md` and the other generated views;
  - the kit-side moves (`names.KIT_MOVES`).
- In a project with a commit and a clean tree, `swap-preview` also lists the paths the swap-over commit would change (`name_status`), as `git diff --name-status -M` prints them. It works them out by running the swap on a throwaway copy, so they are the real commit's, byte for byte.
- New maintainer tool `scripts/swap_over_kit.py`: no skill, no install, never shipped, never run on the checkout. On a temporary copy of the kit repo it:
  - moves the 1.x trees into `v1/`, in the order of `names.KIT_MOVES`: the 1.x skills, agents and agent assets in `.claude/` and `.cursor/`, `plugins/crav1/`, `vendors/`, `scripts/`, `docs/`, the 1.x changelog and readme;
  - moves `v2/` to the root and renames `crav1-2-*` to `crav1-*`, with the prefix and the plugin id in the engine names, the plugin file and the skill text. With 1.x out of the way, its `crav1-help` and `crav1-review-pr` folders no longer clash with the final 2.0 names;
  - drops the `kit2` flag and the `install-kit2` and `uninstall-kit2` cards from every moved 1.x update-kit copy, and the moved 1.x kit lint's case for that card (decision 26);
  - commits once, runs `install.py install dry-run` with a temporary home, the moved 1.x kit lint and the scratch suite, and rolls back with `git revert`.
- Token baseline: `python -m crav1_2.measure baseline write` records each skill's `SKILL.md` plus the reference its common word loads (the reference most rows of its word table name), in `v2/docs/token-baseline.md`. Today that is 24,853 tokens over 13 skills, at characters / 4.
- The cutover gate: `scripts/kit-lint.py` prints a `ledger gate` line with the parity ledger's `not yet` function rows, by capability (`ledger_gate`). On this branch it is a report, not a failure. At this alpha it counts 1,696 `not yet` rows in 120 capabilities, against the 2.0.0 gate of zero. The in-repo ledger is still the pre-reconciliation file, so the gate needs the reconciled ledger before 2.0.0.
- New `v2/docs/release-checklist.md`, in order: the dry run, one yes, one commit, the rollback, the pin, 1.x fix-only in `v1/`, and the ledger gate.
- `v2/tests/scratch_run.py` takes test module names, so the scratch run can be split across processes.

**What stays**

- No real project, no 1.x file and nothing on this branch is renamed. The real swap is 2.0.0.
- `move-from 1x` keeps its own preview, one commit and record commit when it runs by itself.
- No runtime legacy path map is added. The swap-over reads the 1.x folder only through the import-only names that `move-from 1x` already uses.

**Compatibility**

- No event type or field changes. The swap-over appends no event of its own. When 1.x files remain, the events it appends are those of `move-from 1x`, each with its `for`.
- New engine word `swap-over`, rehearsal only. It is in `NO_REFRESH`, `NO_SCAN` and `NO_STAMP_LINE`: a view refresh or a hand-edit scan after it would make the old folder again.
- `swap-preview` gains the result keys `words`, `codex_prefix`, `kit`, `name_status` and `name_status_why`, and one more `install` row (Codex). Its ending now says the swap-over is rehearsed on scratch copies.
- New names: `NEW_CODEX_COMMAND_PREFIX`, `SWAP_OVER_SCRATCH`, `SWAP_OVER_BACKUP`, the test-only `SWAP_OVER_OVERRIDE` (`CRAV1_2_SWAP_OVER_FOR_TESTS`), `V1_DIR`, `KIT_MOVES` and `KIT2_CARDS`. `DOCS_SKIPPED` adds `release-checklist.md` and `token-baseline.md`, which are not installed and not read by ask-kit.
- New kit tooling `scripts/swap_over_kit.py`. `scripts/kit-lint.py` adds `ledger_gate` and `ledger_gate_line`, and `LEDGER_PARTS` now runs through `alpha.46`.

**Tests**

- New: `test_swap_over.py` (`test_dry_run_writes_nothing`, `test_apply_one_commit_on_2_0_repo`, `test_apply_runs_move_from_1x_when_1x_files_remain`, `test_rollback_restores_tree_byte_for_byte`, `test_apply_refused_outside_scratch`), on scratch copies of a 2.0 repo and of a repo with 1.x files.
- New: `test_swap_preview.py` `SwapPreviewRealRename` (`test_lists_every_rename`, `test_swap_preview_matches_real_rename_byte_for_byte` on both scratch repos, `test_no_commit_yet_says_why`).
- New: `test_token_baseline.py`.
- New: `scripts/tests/test_swap_over_kit.py` (`test_rehearsal_on_temp_copy_only`, `test_no_name_clash_after_move`, `test_kit2_flag_and_cards_gone_in_copy`, `test_rollback_clean`, `test_stray_word_refused`).
- New in `scripts/tests/test_parity_ledger_lint.py`: `test_not_yet_count_reported` and `test_parts_through_alpha_46_accepted`. The unknown-Part case now uses `alpha.47`.
- Changed: `test_swap_preview.py` (the plain-text length allows one line per kit-side move); `test_install.py` (the two new docs are not installed); the version asserts are `2.0.0-alpha.46`.
- Ledger: no row changes status in this alpha. No `not yet` row is proven by a `v2/tests` test here, and the `kit2` rows wait for decision 26 at 2.0.0.

## 2.0.0-alpha.45 (2026-12-23)

Azure Boards sync, redesigned (C119 to C123, and the commit mention of C107; settled decisions 33, 34 and 58; A11 D8; owner decision 2026-12-21 point 1 puts it before 2.0.0). Specs go to Azure Boards as plain features and child items, built on the shared export of 2.0.0-alpha.44. A re-run updates and never duplicates. The board's changes come back only through capture and `link-notes`.

What changes for you: `/crav1-2-ship sync-boards [<slug>]` previews the features (and with `with-tasks` each task's child item) and, after your yes, creates or updates them. `suggest-only` lists them read-only, `pick-where` sets the area and the iteration, and `pull-changes` brings the board's changes back as one note. The 1.x `/crav1-ado-sync` maps to this word; it was "later".

**What happens**

- Work item ids are events. The new type `workitem.linked` records one item on the board for a spec (`kind feature`) or one of its tasks (`kind child` with `task`). The latest link of a spec or a task wins. `crav1/specs/<slug>/work-item.md` is now a generated spec view (`generated.SPEC_VIEWS`, `spec_views.RENDER`, `swap_preview`), written once the spec has a linked feature. Its first body line is `Work item: <id>`, so the commit mention (`ship_git.work_item`, `_WORK_ITEM`) reads it unchanged at its call site. A hand edit of the view is read like any other view's.
- `boards where` (C119; new `crav1_2/boards.py`, engine word `boards`) reads the organisation and project from the client repo record (the repo's Azure DevOps remote; two projects there ask for `repo <name>`). It reads the areas and iterations read-only with `az boards area project list` and `az boards iteration project list`. A pick is checked against those lists, previewed, and on yes recorded in the shared `settings.json` under the new key `boards`.
- `boards suggest [<slug>]` (C120) lists one feature per active 2.0 spec from the spec's plain export text (`export.spec_document`, redacted and worded plain). It says what the board already holds: linked (read with `az boards work-item show`), a feature with the same title (read with `az boards query`), or none. Reads only.
- `boards push [<slug>] [with-tasks] [yes]` (C121, C122) previews each feature and child item and asks nothing of the board. After the yes it reads the signed-in user (`az account show`). An item with no `workitem.linked` is created with `az boards work-item create`, and the link is recorded right away. An item with one is updated with `az boards work-item update` (title, description, and the recorded area and iteration; never a state). A new child item is put under its feature with `az boards work-item relation add --relation-type parent`. A failed link is reported, and the item stays recorded.
- Outside wording: a feature's title is the export heading ("The <title> feature"), and its description is the plain export text as small HTML. A child item's title is the task label, and its description is one line naming its feature. Every title and description passes `review_post.check_plain` with the feature check. No task handle, kit path, verify line or event id is sent. A text that is not plain is refused before anything is sent, with the lines to reword.
- `boards pull [<slug>] [yes]` (C123) reads each linked feature's title, description, state and comments (`az devops invoke ... comments`, GET only, api `7.1-preview`) and each child item's title and state. What the kit did not send becomes one `from-document` note through the add-to-sot capture, with a flat redacted text copy beside `note.md`. The ending names `/crav1-2-spec link-notes`. It never edits a spec or a task. A child item done on the board is shown, never ticked.
- Skills: `crav1-2-ship` gains `references/boards.md` and the `sync-boards` row. The help words list follows the table.
- Docs: the README section "Azure Boards sync"; the generated views list and the commit mention name `work-item.md`.

**What stays**

- Nothing is written to Azure DevOps without the yes in that turn, and only through `host_write`. A preview makes no host call.
- The commit word's `item <id>` still overrides the view, and its mention form is unchanged: `#<id>` on Azure DevOps, `AB#<id>` on GitHub.
- No spec, plan or task is edited by a push or a pull. A task is ticked only by verify, and the merge stays the safety net.

**Compatibility**

- New event type `workitem.linked` (group 13): `slice`, optional `task`, `workitem` (a whole number), `host` (`azure`), `kind` (`feature` or `child`; a child names its task, a feature none) and `login`. All but `task` are required, and it needs `for`. Only `boards push yes` writes it (`append` refuses it). It is in `repo.LOGIN_TYPES`. `v` stays 1; an older reader skips the type with its one warning.
- `work-item.md` becomes generated. A hand-written `work-item.md` in a spec with a linked feature is replaced on the next view run, and the view run says so. A hand-written one in a spec with no link is left as it is, and the commit mention still reads it. The view guard now takes a hyphenated view name.
- New shared settings key `boards`: an object of `area`, `iteration` and `child_type`, each one line. Any other key under it is refused, as unknown keys are.
- New read-only allowlist entries (`host_read.READ_ONLY`): `az boards query`, `az boards work-item show`, `az boards area project list` and `az boards iteration project list`. The comments read uses the existing `az devops invoke` entry with GET.
- New write allowlist entries (`host_write.WRITE`): `az boards work-item create`, `az boards work-item update` and `az boards work-item relation add` (with `--relation-type parent` only). `check_command` refuses any other `az boards` write.
- New engine word `boards` and skill word `ship sync-boards` (options `suggest-only`, `with-tasks`, `pick-where`, `pull-changes`). These are kit words to the posted-text check. The fold gains the state key `workitems`.

**Tests**

- New: `test_boards.py` (`test_workitem_linked_generates_work_item_md`, `test_commit_mention_reads_generated_view`, `test_latest_link_wins`, `test_event_has_for_and_login`; `test_where_reads_only`, `test_suggest_lists_features_read_only`; `test_first_push_creates_features_once`, `test_second_push_updates_never_duplicates`, `test_pushed_text_has_no_kit_words`, `test_push_refused_without_yes`; `test_pull_comes_in_as_one_note`, `test_pull_offers_link_notes_never_edits_spec`, `test_pull_never_ticks`). Where, suggest, push and pull run with the kit inside the source repo and beside it.
- New host fixtures: `azure-boards-area-list.json`, `azure-boards-iteration-list.json`, `azure-boards-query.json`, `azure-boards-work-item-show.json`, `azure-boards-work-item-create.json`, `azure-boards-work-item-update.json`, `azure-boards-relation-add.json` and `azure-boards-comments.json`.
- Changed: `test_event_types.py` (the `workitem.linked` sample and its refusals), `test_words_table.py`, `test_ship_skill.py` and `test_commit_skill.py` (the ship word and reference); the version asserts are `2.0.0-alpha.45`.

## 2.0.0-alpha.44 (2026-12-23)

Export and import (C050, and the design proposal export of C056; decisions 10, 34, 48, 58; A11 D7; Folder Decision 3). One shared export turns a spec, a plan or a design into files for people outside the kit: `.md` in git only in a design topic's `exports/`, `.pdf` and `.docx` in your Downloads folder. An edited export comes back only through capture.

What changes for you: `/crav1-2-design export-proposal <topic>` writes a short proposal for decision makers and a technical one. `/crav1-2-spec export-spec <slug> as-ears|as-openspec|as-yaml|as-json|as-bmad` exports the requirement lines with stable ids. `/crav1-2-add-to-sot import-file <file>` brings an edited export back as one note. Every run ends with a note that links each written file, as a `file://` URI and the plain path.

**What happens**

- The shared export (new `crav1_2/export.py`, engine word `export design|spec|plan <name> as-md|as-docx|as-pdf [yes]`). There are two targets. In git: only `.md`, only through `paths.guarded_write`, only in `crav1/design/<topic>/exports/`. Outside git: the Downloads folder, `names.downloads_dir()`, which is `~/Downloads`. It is made only when missing, and the note says so. A Downloads folder inside the project or a recorded code repo is refused. Before the ending the engine reads `git status --porcelain --untracked-files=all`; a `.pdf` or `.docx` under the content root, or any non-`.md` file in an exports folder, refuses the run. Nothing is staged or committed.
- Renderers, standard library only: a `.docx` is a minimal WordprocessingML package written with `zipfile` (document, styles, core properties, fixed timestamps), which the capture's own Word reader reads back to the same Markdown. A `.pdf` is a minimal text-layout PDF 1.4 (Helvetica, A4, wrapped lines, as many pages as it needs). The text is secret-redacted before it is rendered.
- Outside wording: each line is worded plain as reports are (`reports.plain_line`: a spec is a feature). A line that still names a kit word, task handle, kit id or kit path is left out and counted in the note. The whole text must pass `review_post.check_plain` with the feature check.
- `export-proposal <topic>` (design, A11 D7, log 12-18 18:21; engine `export proposal <topic> [yes]`) writes a short proposal for decision makers outside the team and a technical one. They come from the log only: the end state, the decisions that stand (pick, options weighed, why), the stages and the open questions. Each says what, why, and what it mitigates or enables. Both `.md` files go to `exports/<YYYY-MM-DD>-short.md` and `-technical.md`, and a second run the same day takes the next free name. The four renders go to Downloads. A stage line carries its number and label, never its handle.
- `export-spec <slug>` (spec, decision 10; engine `export spec <slug> as-<format>... [yes]`) exports only the requirement lines of the acceptance section, read with `scenarios.parse_spec`. A rule keeps the id it carries (`REQ-<nnn>` or `AC<n>`). A rule without one is `REQ-001` and on, in spec order, never reusing a carried number. A scenario keeps its `AC` id, its Given, When and Then steps, and its examples. The formats are EARS (`SHALL`, WHILE, WHEN, THEN), OpenSpec (ADDED requirements with four-hash scenarios), YAML, JSON and BMAD (Model, API and Data say the requirement lines hold none). `as-md`, `as-docx` and `as-pdf` export the whole spec. Every spec file goes to Downloads, because a spec folder has no exports folder. `as-bdd` is refused: BDD stays dropped. A requirement whose words still name the kit is left out, and the note names its id.
- `import-file <file>` (add-to-sot; new `crav1_2/import_file.py`, engine `add-to-sot import-file <file> [yes]`) reads a filled or edited export back through the capture path: an `.md`, a `.docx` (through the capture's Word reader), a `.pdf` when a PDF tool is installed, a `.yaml`, `.json` or `.txt`. It becomes one `from-document` note with a flat redacted text copy; the binary is never copied. The export is recognised by its name, `<name>-<YYYY-MM-DD>-<kind>.<suffix>` in Downloads or `<YYYY-MM-DD>-<kind>.md` in an exports folder. Only the lines the export (as written now, or the proposal kept in git that day) did not have become passages. An unknown file is captured whole. The ending offers `/crav1-2-spec link-notes`, on the source spec when it knows one; it never edits a spec, a plan or a design. A proposal's note is linked into its topic.
- Report `save-copy` (2.0.0-alpha.42) reads the same Downloads folder, the test override included.
- Skills: `crav1-2-design` gains `references/export-proposal.md` (its `SKILL.md` stays under 3,000 bytes); `crav1-2-spec` gains `references/export-spec.md`; `crav1-2-add-to-sot` gains the `import-file` line; the help words list follows the table. The 1.x name table maps `/crav1-export-spec` to `/crav1-2-spec export-spec`; it was "later".
- Docs: the README section "Export and import", and the new `docs/design.md` (".md in git, .pdf/.docx in Downloads" and how the links look).

**What stays**

- The design sandbox rule of 2.0.0-alpha.40 is unchanged: `reviews/` and `exports/` take only `.md`. `design commit <topic>` still commits only the log and the design views, never an export.
- No export or import writes a spec, a plan, or a design decision. Reports still write nothing in git.
- `from-document` and `pick-word` keep their meaning: an edited export has its own word.

**Compatibility**

- New engine words: `export` (in `NO_REFRESH`) and the add-to-sot sub-word `import-file`. New skill words: `design export-proposal`, `spec export-spec` (options `as-ears`, `as-openspec`, `as-yaml`, `as-json`, `as-bmad`, `as-md`, `as-docx`, `as-pdf`), `add-to-sot import-file`. These are also kit words to the posted-text check.
- New test-only override `CRAV1_2_DOWNLOADS_FOR_TESTS` in `names.py` (`DOWNLOADS_OVERRIDE`, `downloads_dir()`, read on every call), set by `tests/scratch_run.py`. No skill sets it.
- No event type and no event field changes. An export appends no event. An import appends what a `from-document` capture does (`note.added`, and its `design` field of 2.0.0-alpha.40 for a proposal); `v` stays 1.

**Tests**

- New: `test_export.py` (`test_md_in_git_binaries_in_downloads`, `test_git_status_shows_only_md_after_export`, `test_note_names_downloads_paths_as_links`, `test_docx_and_pdf_are_valid_minimal_files`, `test_export_refuses_binary_inside_repo`, `test_each_format_round_trips_ids`, `test_bdd_refused`, `test_spec_export_outside_git`).
- New: `test_proposal_export.py` (`test_short_and_technical_md_in_exports`, `test_no_binary_staged`, `test_note_names_downloads_paths`, `test_short_proposal_passes_posted_text_check_and_says_feature`, `test_nothing_else_written_in_topic_folder`).
- New: `test_import_file.py` (`test_edited_export_comes_back_as_note`, `test_import_offers_link_notes_never_edits_spec`, `test_binary_never_copied_into_repo`).
- Changed: `test_design_status.py` (the exact reference list), `test_words_table.py` (the spec words and references); the version asserts are `2.0.0-alpha.44`.

## 2.0.0-alpha.43 (2026-12-23)

Help and misc (C002, C005, C008, C037, C132 to C134, C143 to C147; kit tooling C148, C151; decisions 8, 20, 24 to 26, 40, 57; A11 D1 to D5; FD3 conflict 8). `/crav1-2-help` guides you through the kit, `/crav1-2-misc` is the one home for upkeep next to the todo words, and the session review and the PR dry run become plain kit tooling under `scripts/`.

What changes for you: `ask-kit <question>` answers from the kit docs and cites a file and line; `next-step` ranks what to do next by rule from the log; `list-skills`, `name-table` and `whats-new` come from the words table, its maps and the changelog. `/crav1-2-misc move-from 1x` moves a 1.x repo to kit 2.0 after one preview and one yes. `update-kit [to-version <v>]` updates the kit at user level from a release tag and pins the project to it; `add-vendor codex` and `remove-vendor codex` add and remove Codex at user level; `list-flags`, `flag-on` and `flag-off` keep your early-access flags.

**What happens**

- Words table first: the help rows `ask-kit`, `next-step` (options `only-mine`, `with-designs`), `list-skills`, `name-table` and `whats-new`; the misc rows `update-kit` (option `to-version`), `add-vendor`, `remove-vendor`, `list-flags`, `flag-on`, `flag-off` and `move-from` (`move-from 1x`, option `with-designs`). A word is two words joined by a hyphen with no digit, so the plan's `move-from-1x` is `move-from 1x`, as `report-feature short` was in 2.0.0-alpha.42. The help and misc descriptions, cards and the help list follow the table. `ONE_X` gains the rest of the 1.x roster, `ONE_X_ELSEWHERE` names the 1.x commands that come later or are dropped, and `STARTERS` the six starters of the workflow order (C002).
- `ask-kit` (C008, C132; new `crav1_2/help_ask.py`, engine word `guide ask`): the best lines of the words table, the kit `README.md`, the kit `docs/` (not the parity ledger) and the skill files, in that order, at most three per source, each with its file and line. Install copies the README, the changelog and the docs (not the ledger) beside the engine, so the help words read them at user level.
- `next-step [only-mine] [with-designs]` (C133, C134; new `crav1_2/help_rank.py`, `guide next`): held questions, kept security findings that are not closed (counted as work), failed or unverified tasks, ready tasks (`view_model.task_states`), then open nominations; `with-designs` adds the open design topics. Parked and retired specs are skipped, an item shows once at its highest rank, and `only-mine` keeps the items the events written for you name (`repo.by_user`, through `known.mine`). It gives the walk's route position (`walk_runner.flow_next`, the tighten-and-plan flow) for the first item's spec, and its Run next is the first item's command. With nothing open it names the starters.
- `list-skills` (`guide skills`), `name-table` (`guide names`: new name, folded in, later or dropped) and `whats-new [<version>]` (`guide news`: the summary of one changelog section with its line). Every help answer ends with the reminder sentence (decision 35), and `list-skills` names the one engine call every host runs, `python -X utf8 -m crav1_2 <words>` (C005).
- `move-from 1x` (C037, decision 8; new `crav1_2/move_1x.py`): the engine word `import-1x [with-designs] [yes]` is now the whole move. It reads the 1.x paths that `names.py` spells again as import-only constants (`LEGACY_1X_SPECS`, `LEGACY_1X_SYSTEM`, `LEGACY_1X_RESEARCH`, `LEGACY_1X_ENVIRONMENTS`, `LEGACY_1X_MARKS`, `LEGACY_1X_DESIGNS`, `LEGACY_1X_KIT`, `LEGACY_1X_FLAGS`, `LEGACY_1X_CHAIN`; `MOVE_FROM`, `MOVE_FILES`) and writes every `crav1/` path directly; there is no runtime path map. It brings in the 1.x record files and authored `tasks.md` from both spec folders (a task with no `(after:)` waited on the task before it, and that wait is written as an explicit `after_tasks`); the 1.x specs, plans and `adr/`, `manual/`, `ui/` files into `crav1/specs/<slug>/` (a moved `spec.md` gains the 2.0 status line); from the spec text the kept-open questions, their `Blocks:` lines as `question.held` (scope full), the `## Approval needed` items (`approval.requested`, `approval.recorded` for an `Approved:` line), the `verify.md` rows, the `Synced at` lines (`scan.done`) and the pull request notes on task rows (`branch.created`, `pr.opened`); notes, sources and research as notes with flat secret-redacted text copies (a binary stays where it is); the system notes into `crav1/sot/system/` (pages 2.0 builds are left to it); the environment marks and promotion lines as `env.marked` and `promotion.lined` where a line names the host and kind or the pipeline YAML file, with both files kept as a note; design topics with `with-designs` (`design.opened` and `.md` exports); `.crav1/kit.json`, `flags.local.json` and `chain.json` merged into the settings files and cleared (FD3 conflict 8; the 1.x `kit2` flag is left out); and the Markdown todos, converted to JSONL with `todo convert`. The 1.x files are removed once carried over (new `paths.guarded_move_write` and `guarded_move_retire`). A spec held in both the 1.x and the 2.0 specs folders is refused before anything is written.
- One import commit, then the kit's record commit that holds only the log line naming it (`commit.created`): a commit cannot name its own hash, so the record cannot be inside the commit it names. Every imported event carries the importing user as `for`.
- `update-kit [to-version <v>]` (C143, C144, decision 24; new `crav1_2/update.py`, `update kit`): it lists the `v2.0.0-*` tags of the kit source the install record names, clones the newest or the named tag into a temporary folder outside every project, reruns its `install.py` at user level with the vendors kept, and after the same yes writes `version_pin` into `settings.json` (not committed). It never fetches into, commits or pushes the project. A pin that differs from the running engine is a warning in `update-kit` and in `/crav1-2-walk ready-check` (`update.pin_warning`).
- Vendors (C145, decision 25): `install.py` gains `add-vendor codex` and `remove-vendor codex` in place of the Codex skip. Codex gets the skills at user level in `~/.codex/skills/` with `$crav1-2-` commands until the swap-over (`names.CODEX_SKILLS`, `CODEX_COMMAND_PREFIX`). `update add-vendor|remove-vendor codex` runs it from the local kit, or from the installed version's tag.
- Flags (C146, decision 26): `update flags|flag-on <flag>|flag-off <flag>` keep the personal settings key `flags`, a sorted list of hyphenated words in `settings.local.json`. The 1.x `kit2` flag and cards are not touched (C147, at 2.0.0).
- Kit tooling (C148, C151): `scripts/session_review.py` (`digest`, `checklist`, `report`) replaces the maintainer skill and its two scripts; `maintainer/` keeps its README and `known-and-queued.md`. `scripts/kit_dry_run.py --v2` installs the pull request head's `v2/install.py` at user level into a scratch home and runs its `ready-check` on a detached worktree. Neither has a skill or an install.
- Skills: `crav1-2-help` lists its words and gains `references/ask-kit.md` and `next-step.md`; `crav1-2-misc` lists its upkeep words and gains `references/update-kit.md` and `move-from-1x.md`.

**What stays**

- The todo words, `todo convert` and the words list are unchanged; `words list` and `words card` still print the table.
- The 1.x update, its `kit2` flag and cards, and the 1.x dry-run path are unchanged.
- No help word writes anything; no upkeep word commits except the move, once, after its yes.

**Compatibility**

- `import-1x` becomes the move from 1.x; the engine word stays `import-1x` and takes `with-designs`. It now also converts the Markdown todos (it left them alone since 2.0.0-alpha.26) and reads the 1.x specs folder. No new event type and no new field: the move writes existing types (`note.added`, `slice.created`, `task.created` with `after_tasks`, `question.opened`, `question.held`, `approval.requested`, `approval.recorded`, `verify.recorded`, `scan.done`, `branch.created`, `pr.opened`, `claim.taken`, `env.marked`, `promotion.lined`, `design.opened`, `commit.created`); `v` stays 1.
- A new settings key `flags`: personal, allowed only in `settings.local.json` (`settings.PERSONAL`, `LOCAL_ONLY`); an engine before 2.0.0-alpha.43 refuses the local file that holds it as an unknown key.
- The install record gains `vendors` (`claude`, `cursor`, and `codex` when added) and `source` (the kit checkout's origin, for update-kit) and loses the `codex` skip note; a record without `vendors` reads as Claude Code and Cursor. The install payload gains the README, the changelog and the docs beside the engine, and the Codex skills when Codex is a vendor.
- New engine words `guide` and `update`, in `NO_REFRESH` and `NO_SCAN`. The ready check's `warnings` may now hold the pin warning.
- The 1.x paths are named again in `names.py`, import only; `move_1x.py` is their one reader.
- Every event the new words write carries `for` through the one append path.

**Tests**

- New: `test_help_words.py` (`test_ask_kit_cites_file_and_line`, `test_list_skills_and_name_table_from_words`, `test_whats_new_reads_changelog`, `test_reminder_in_help`).
- New: `test_next_step.py` (`test_held_question_ranks_above_ready_task`, `test_security_finding_counts_as_work`, `test_only_mine`, `test_empty_log_names_the_starters`).
- New: `test_move_from_1x.py` on a synthetic 1.x repo (`test_one_preview_one_yes_one_commit`, `test_no_1x_file_left_that_2_0_reads`, `test_todo_content_kept_as_jsonl`, `test_inferred_waits_become_explicit_after`, `test_settings_merged_and_old_files_cleared`, `test_imported_events_carry_importing_user`). Changed: `test_import_1x.py` (the todos are converted).
- New: `test_update_kit.py` in a scratch home with the tag fetch replayed from a local bare repo (`test_to_version_installs_at_user_level_and_sets_pin`, `test_mismatch_warns_in_update_kit_and_ready_check`, `test_add_vendor_codex_lists_dollar_commands`, `test_flag_on_off_round_trip`). Changed: `test_install.py` (vendors, the docs beside the engine).
- New: `scripts/tests/test_session_review.py` (`test_session_review_is_a_plain_script_not_installed`) and `scripts/tests/test_kit_dry_run_v2.py` (`test_v2_mode_installs_at_scratch_user_level`, `test_writes_only_temp`). Changed: `test_kit_1221.py` and `test_kit_1230.py` point at the script.
- Changed: `test_content_root.py` and `test_ship_release.py` allow the move as the one reader of the 1.x paths; the version asserts are `2.0.0-alpha.43`.

## 2.0.0-alpha.42 (2026-12-23)

Find out what is known II (C019, C137, C142; decision 54; A10 D7 to D9, D11). `/crav1-2-what-do-we-know` gains the glossary, a recheck of the code against the specs, and reports written for people outside the kit. Every new word is a starting lens on the alpha.41 shared read that widens when its area holds little, and the card still shows only when there is no question and no target.

What changes for you: `look-up [<term>]` shows the glossary or one term with its sources, and `as-file` writes the git-ignored working copy. `research-terms [<terms>]` keeps a meaning found in chat or on the web as a note first, then adds it to the glossary. `recheck-repos [<repo>] [changed-since <ref>]` numbers the code no spec covers and the spec claims the code no longer bears out; you keep or dismiss each. `report-feature`, `report-change` and `report-build`, each `short` or `full`, print a plain report in chat.

**What happens**

- The glossary (C142). New `crav1_2/glossary.py` and engine word `glossary look-up|research`. The glossary is one system notes page, `crav1/sot/system/glossary.md`, written only through `system_notes.write_system_page` (kind `page`), one row per term in sorted place by term, each a bullet with the term in bold, the meaning and `Source:` with the source's path. A meaning no source states is marked "to be researched", and a row whose meaning a source states is never rewritten.
- `look-up [<term>] [as-file]`: with no term the whole glossary with a count line; with a term its row, its source and where else the shared read finds it. With no row it widens to the notes, specs, system notes and code (decision 54) and says so. `as-file` writes only the working copy `glossary-list.md` in the project folder (`paths.GLOSSARY_LIST`, git-ignored since 2.0.0-alpha.26); without it nothing is written.
- `research-terms [<terms>]` (terms split by commas): what the notes, specs, system notes and code say about each term, or about every row to be researched. The meanings found come on stdin (`{"meanings": [{"term", "meaning", "from": "chat"|"web", "source", "quote"}]}`); with yes each is captured as a note first, through add-to-sot (`from-chat` or `from-document`), and only then added to the glossary with that note as its source. A term with no meaning found gets a row marked to be researched.
- A glossary gap never becomes a question (A10 D9): neither word appends `question.opened`, and the ending names `research-terms`.
- `recheck-repos` (C019, A10 D11). New `crav1_2/recheck.py` and engine word `recheck [changed-since <ref>] [keep <n>...|keep all] [dismiss <n|FN> why "..."] [bring-back [<FN>...]] [yes] [repo <name>]`. It runs the walk's code-check part over every active 2.0 spec: the sections the tighten-and-plan flow's `code-check` part reads and writes (acceptance checks, constraints, files likely touched). It finds code no spec covers (a tracked code file no spec or plan names by its path, folder, file name or a stem that is not generic; tests, dot folders and the kit's own folders are skipped) and spec claims the code no longer bears out (a quoted path, or `name()`, the code no longer has). `changed-since <ref>` limits both to the files changed since that commit. The findings are numbered and nothing is written.
- `keep` records the picks after a yes: one `review.ran` (check carte-blanche, target system, agent recheck-repos) and one `finding.recorded` each with `kind: recheck`, kept. A dismissal is the same record struck with its why: a shown finding is recorded struck, a kept one recorded again struck. `bring-back` lists the dismissed ones and keeps the picks again, as in 2.0.0-alpha.33. A finding already recorded is not shown as new again. It writes no `landscape.md` and no `repos.md` (`repos.md` stays generated from `repos.json`), no spec, no plan and no question, and the word never rebuilds views.
- Reports in outside wording (C137, decision 10). New `crav1_2/reports.py` and engine word `report feature|change|build <target> short|full [save-copy [to <folder>]] [repo <name>]`. Each reads through the shared read (`known read`: the where-stand lens for a feature or a build, the wide answer for a change). The feature report gives what it does, who uses it, when it is done, its rules and where it stands; full keeps C4 level 1 (context) and level 2 (containers, from the system picture) as Mermaid with a sentence under each, and level 3 (components) only when the plan describes the built pieces. The change report reads a branch, a pull request the log knows or a commit range and names its feature. The build report lists the parts in dependency order, what is left and what is checked.
- Every report line is worded plain first (spec is feature, slice is feature, SoT is the project notes); a line that still names a kit word, task handle, kit id or kit path is left out and counted. The whole text passes `review_post.check_plain`, now with the positive check `feature_problems`: the text says feature, and the first line and every heading that names the capability say it too. `review plain feature [<name>]` runs the same check on stdin. What the kit has to say (the areas read, the lines left out, where a copy went) is in the `note` field, never in the report.
- A report is printed in chat; nothing is written in git. `save-copy` writes one `<target>-report-<type>-<depth>-<date>.md` outside every repository here: the Downloads folder, the system temp folder, or `to <folder>` (a folder inside a repository is refused).
- Words table first: `look-up` (option `as-file`), `research-terms`, `recheck-repos` (options `keep`, `dismiss`, `why`, `bring-back`) and `report-feature`, `report-change`, `report-build` (options `short`, `full`, `save-copy`, `to`) are new rows; `report-model` and `report-playbook` are planned rows (later). `look-up` joins the plain compounds the posted-text check allows. The what-do-we-know description now says it writes only a kept AI note, the glossary and recheck findings, after a yes, and the glossary's working copy when asked. The help list follows the table.
- Skill: `SKILL.md` lists the new words and its description adds the glossary; new `references/glossary.md`, `recheck-repos.md` and `reports.md`.

**What stays**

- `known read` and its lenses, `read-live-now` and the explain words are unchanged; the new words read through `known.gather` and `known.known_read`.
- `repos.md` stays generated from `repos.json`; nothing writes a landscape page.
- No report, recheck or glossary word commits, posts or sends anything.

**Compatibility**

- One flagged change to a field: `finding.recorded` `kind` gains the value `recheck` (`event_types.FINDING_KINDS`). An engine before 2.0.0-alpha.42 does not know the value. No new event type; `v` stays 1. `review.ran` takes its existing values (check carte-blanche, target system) with agent `recheck-repos`.
- The first writer of `crav1/sot/system/glossary.md`: `glossary research ... yes`, through `system_notes.write_system_page`. The first writer of the project folder's `glossary-list.md`: `glossary look-up ... as-file`; `paths.GLOSSARY_LIST` joins the exact paths the guard allows. New `note.added` writers through add-to-sot: one note per meaning researched.
- New engine words `glossary`, `recheck` and `report`, in the CLI's words and in `SHIP_LIKE` (they take `repo <name>`). `glossary`, `recheck` and `report` are in `NO_REFRESH`; `glossary` and `report` also in `NO_SCAN`.
- `review plain` takes the words `feature [<name>]`; with none it is as before. `review_post.check_plain` takes `feature=`; every existing caller is unchanged.
- Every event the new words write carries `for` through the one append path.

**Tests**

- New: `test_glossary_words.py` (`test_glossary_written_only_through_system_notes`, `test_glossary_gap_produces_no_question`, `test_as_file_writes_only_glossary_list`, `test_research_meaning_captured_as_note_first`, `test_look_up_widens_when_no_row`), both setups.
- New: `test_recheck.py` (`test_recheck_records_kind_recheck`, `test_dismissal_is_struck_finding`, `test_changed_since_limits_scope`, `test_writes_no_landscape_or_repos_md`), both setups.
- New: `test_reports.py` (`test_report_says_feature_and_has_no_kit_words`, `test_report_passes_posted_text_check`, `test_short_and_full_shapes`, `test_report_writes_nothing_in_git`), both setups.
- Changed: the version asserts are `2.0.0-alpha.42`.

## 2.0.0-alpha.41 (2026-12-23)

Find out what is known I (C135, C136, C139, C140, C141; decisions 21 to 23 as changed, 54; A10 D1 to D6, D10, D12). One `/crav1-2-what-do-we-know` gives wide answers and live reads: a command word is a starting lens, not a narrow wall.

What changes for you: ask `/crav1-2-what-do-we-know` a question, or name a slug, a topic or a file, with no word, and it answers across the notes, specs, system notes, glossary, code, the event log and the saved reads, naming where each part came from. The card shows only when there is no question and no target. `known-about` widens when the notes hold little. New words `where-stand`, `explain-system`, `explain-tech` and `explain-code`, and the options `focus-security`, `focus-pending`, `only-mine` and `read-live-now`. `explain-tech ... keep-note` keeps the answer as an AI note after a yes.

**What happens**

- One shared read (C135). New `crav1_2/known.py` and engine word `known read [<question or target>] [lens <word>] [options] [repo <name>]`. In one pass, with a size cap (256 KB a file, 4 MB in all, 12 hits an area), it reads the SoT notes (titles, passages, know blocks), facts, decisions and assumptions; each spec's `spec.md` and `plan.md`; the system notes (`security.md` included) and the glossary apart; code by `git grep` in the kit's own repo, outside `crav1/` and the project folder, or in a code repo beside it through `repo <name>`; the folded event log (questions and holds, tasks, findings, nominations, threads); and `crav1/sot/environments.md`. It returns the hits per area, each with its source: a file and line, or the item's handle. A question is matched by its significant words, a one-word target whole and with its hyphens as spaces. `read` writes nothing, and `known` joins `NO_REFRESH` and `NO_SCAN` (as `show-sot` and `show-state` already did).
- Lenses widen (decision 54). `known-about <topic>` reads the SoT notes first; `where-stand <slug>` one spec's headings and its questions, holds, tasks and nominations; `explain-system` the system notes and glossary; `explain-tech` code and the specs; `explain-code` the code. With fewer than two hits there, the answer widens across the other areas, starts with a line saying the lens found little, and names the areas it came from. A wide or widened answer offers `read-live-now`. `show-sot about-<topic>` stays the quick SoT-only view.
- No word (decision 54). With a question or a target, the skill runs `known read` and answers widely; with neither, `known read` and the skill show the words card, and only then.
- Options. `focus-security` puts kept, open security findings and `security.md` first; `focus-pending` open questions, held questions and tasks not yet verified; `only-mine` keeps the items whose events `repo.by_user` returns for your git `user.name` (code, system notes and the glossary have no writer on the log, so they are left out). A focus option alone answers with its focus items; `only-mine` alone shows the card.
- `read-live-now` (C136, A10 D6). It runs `env read` first, the same read as `/crav1-2-add-to-sot read-environment`, with the production guard on every name: a production resource stops at its name and no data is read. Only then does the answer cite `crav1/sot/environments.md`, each row with its date. Without `yes` it previews and writes nothing; with `yes` it writes what `env read yes` writes (the new `env.marked` and the page), and the run then scans hand edits and refreshes views as any writer does. Without the word nothing is read live.
- `explain-system [<question>]` (C139): the system notes and glossary first; with no question, their outline, and the specs they do not mention yet.
- `explain-tech <technology>` (C140): where this project uses it, code and specs first. With `keep-note`, after a yes, `known keep-note <technology> [in <slug>] [yes]` writes one note under `crav1/sot/ai-notes/<date>-<technology>.md`, marked `ai-summary`, the text from chat on stdin with secrets removed, listing where the project uses it. With `in <slug>` one `note.marked` (used_by `spec <slug>`) links it to that 2.0 spec (A10 D10). The same note again writes nothing; a slug that is not a 2.0 spec is refused. A later `known read` cites a kept AI note marked `ai-summary`.
- `explain-code <file | function | diff>` (C141): a file as its entry point and then its top-level steps in order, a function as its definition and then its callers, a diff (`diff` or `diff <ref>`) as each changed file and hunk. It writes nothing.
- Words table first: `where-stand`, `explain-system`, `explain-tech` and `explain-code` are new rows, `known-about` now runs `known read <topic> lens known-about`, and every lens row carries `focus-security`, `focus-pending`, `only-mine` and `read-live-now` (`explain-tech` also `keep-note` and `in`). The skill's description changes from "Writes nothing" to "Writes only a kept AI note, after a yes." The help list follows the table.
- Skill: `SKILL.md` is a thin router (the card only with no word, no question and no target); new `references/known.md` (the shared read, lenses, widening, options, read-live-now), `explain-system.md`, `explain-tech.md` and `explain-code.md`.

**What stays**

- `show-sot`, `show-facts`, `show-decisions` and `show-assumptions` are the quick SoT viewers, never write, and stay in `NO_REFRESH` and `NO_SCAN`. `show-sot about-<topic>` is unchanged.
- `env read` and `env guard` are unchanged; read-live-now goes through them. Production data is never read.
- No answer is committed, posted or sent; the skill never commits.

**Compatibility**

- New engine word `known` (`read`, `keep-note`), in the CLI's words and in `SHIP_LIKE`, so it takes `repo <name>` from the client repo record. `known read` is in `NO_REFRESH` and `NO_SCAN`; a `known` run with `yes` scans and refreshes.
- No new event type and no changed field. New writers: `note.marked` (mark `used_by`, value `spec <slug>`) from `known keep-note ... in <slug> yes`, the existing link a spec written from notes uses, now for an AI note id (`<date>-<technology>`) that has no `note.added`; `env.marked` from `known read ... read-live-now yes`, through `env read`. Both go through the one append path and carry `for`.
- The first writer under `crav1/sot/ai-notes/` (`paths.classify` already allowed it as `ai-note`): `known keep-note ... yes`, through `paths.guarded_write`.
- Words-table changes: `known-about` runs `known read`, not `show-sot about-<topic>`; four new words; the what-do-we-know description changes.
- `v` stays 1.

**Tests**

- New: `test_known_read.py` (`test_reads_specs_sot_system_code_and_log`, `test_every_hit_names_its_source`, `test_known_read_writes_nothing`, `test_beside_reads_code_repo`), both setups.
- New: `test_known_lenses.py` (`test_no_word_question_cites_at_least_two_areas`, `test_empty_lens_widens_and_names_sources`, `test_card_only_without_question_or_target`, `test_only_mine_filters_by_user`, `test_focus_security_orders_findings_first`), both setups.
- New: `test_known_live.py` (`test_read_live_now_runs_read_environment_first`, `test_stops_at_production_resource`, `test_cites_environments_md_with_date`), replayed from the Azure and GitHub fixtures, both setups.
- New: `test_ai_notes.py` (`test_keep_note_writes_only_in_ai_notes_marked_ai_summary`, `test_in_spec_links_by_event`, `test_no_keep_note_writes_nothing`, `test_explain_code_writes_nothing`), both setups. New helper `known_support.py`.
- Changed: the version asserts are `2.0.0-alpha.41`.

## 2.0.0-alpha.40 (2026-12-23)

Design finish (C056 to C060, C063; decisions 46, 47, 48 (guard part), 59 (UI trial); A3 D1 to D12; A4 D7, D8; A8 D17). The design session as settled: a sandbox per topic, carte blanche once at a topic's first run, the architecture critic any time, a linked go-ahead, a design topic's pull request only on a branch, and the trial word `ui-design`.

What changes for you: `/crav1-2-design` with no word or no topic lists the topics instead of refusing. A new topic prints a carte-blanche packet once. Go-ahead links open questions instead of copying them, shows the draft ADRs read-only first, and stores diagrams drawn in chat. A topic with no spec opens its pull request with `/crav1-2-ship open-pr for-design <topic>`, only on a branch. A file in a topic's folder that is not `.md` is refused.

**What happens**

- The sandbox (A3 D1 to D4). Each topic owns `crav1/design/<topic>/`, with or without a branch. Design state stays events, so the same topic gives the same files on `main` and on a branch. Nothing is written there except kept reviews (`reviews/`) and exports (`exports/`). No word shows the topic list and the words table's card; a sub-word with no topic (`open`, `current-status`, `park`, `end`, `commit`, `stage`, `go-ahead`) shows the topic list. An unknown sub-word is still refused. The open of a known topic shows its recap, as before.
- Exports keep only `.md` in git (decision 48, guard part). `paths.classify` refuses any name under a topic's `reviews/` or `exports/` that does not end in `.md`, in one line: binary exports go to the Downloads folder, never into git. The export word itself arrives in 2.0.0-alpha.44.
- A design topic's pull request (A8 D17). New option word `for-design` on `ship open-pr` (in the words table first): `ship pr for-design <topic> title "<text>" [body-file <path>] [draft] [yes]`. It is refused on a base branch or a detached head (the design goes on in the log), and before the branch is pushed. The body is plain words about the feature and passes `review plain`. With yes it opens or updates the pull request (found by branch) and appends one `design.pr` with the signed-in login; a re-run that finds the same pull request appends nothing. Another person's pull request is never rewritten, and with no signed-in host login it refuses before anything is opened. The go-ahead ending names `open-pr <slug>` with `--slice`, else `open-pr for-design <topic>`.
- Carte blanche at a topic's first run (A4 D8, decision 46). The new-topic branch of `design open` prints the `critique packet carte-blanche design <topic>` packet for one fresh agent, on the topic and the spec it links with the new `design open --spec <slug>` (recorded as `slice` on `design.opened`). Its answer is recorded with `critique record carte-blanche design <topic> yes`. It runs once: not on a reopen, not on a new end state, not while a carte-blanche run is recorded on the topic, and never at go-ahead. A design packet now also carries the linked spec's lines.
- The architecture critic any time. `check-architecture` on a design topic runs at any point in a session. `design go-ahead <topic> review` lists its kept, open findings (`Architecture critic FN-xxxx [severity]: ...`) and counts its runs; they are findings to fix or accept like the others.
- Go-ahead. Open questions are linked, not copied (A3 D9): each line under `## Open questions` names the question's handle and who, and links `crav1/views/designs.md#<topic>`; a question linked before is skipped. `review` takes `--slice` and `--diagram-file` and shows, read-only, the draft ADRs it would write and the diagrams it would store. New `--diagram-file <path>` (once per diagram drawn in chat) stores them in `crav1/sot/system/diagrams/<topic>.md`, linked from the topic's block. Go-ahead writes only `crav1/sot/system/` and per-spec `adr/`; `architecture.md` stays in `crav1/sot/system/`.
- Small fixes and requirements (A3 D12). A small fix found in a talk is `nominate add small-fix "<words>" ref "design <topic>" yes`. A requirement goes through capture: every capture word now takes `"design": "<topic>"`, and the note is linked into the design; only a `this-session` note sweeps the topic's captured notes. `current-status` lists the linked notes and the open small fixes.
- `ui-design` (A3 D6, decision 59), a trial word of `/crav1-2-design`, in the words table first: `design ui-design <slug> no|unclear|screens [yes]`. `no` and `unclear` write nothing. `screens` reads the screens described in chat as JSON on stdin, previews, and on yes writes one page per screen under `crav1/specs/<slug>/ui/`, and nothing else. Sign-off and data modelling stay later (C064 to C066).
- Skill: `SKILL.md` covers the sandbox, carte blanche at the first run, the critic any time, small fixes, requirements, `for-design` and `ui-design` (2,986 bytes, at or under 3,000). `references/go-ahead.md` covers the critic, the read-only preview, diagrams and linking (1,226 bytes); new `references/ui-design.md`. The ship skill's `references/pr.md` covers `for-design`. The help list follows the words table.

**What stays**

- Design state is the log; there is no session file and no stored state. Go-ahead still writes only after the user's word, with findings fixed or accepted, and never commits, pushes, opens a pull request, merges, tags or releases.
- `keep-review` is still the only writer of `reviews/`. Decisions, stages, parking and `design commit` are unchanged.

**Compatibility**

- New event type `design.pr` (group 6): `design` (id), `pr` (the pull request number), `branch` (the work branch name) and `login` (the signed-in host login), all required. Engine-word-only (`ship pr for-design`), so `append` refuses it. The fold keeps one row per pull request number on the topic (`prs`).
- The guard refuses non-`.md` names under `crav1/design/<topic>/reviews/` and `exports/` (they were allowed before). `guarded_goahead_write` also takes `crav1/sot/system/diagrams/<topic>.md`.
- New writers: `review.ran` and `finding.recorded` for carte blanche at a topic's first run (through `critique record`, as before); `nomination.recorded` kind `small-fix` with ref `design <topic>` from the design talk (through `nominate add`, as before).
- Changed field use: `design.opened` `slice` is now written by `design open --spec`. `note.added` `design` is now accepted from any capture word, not only `this-session` (a non-session note links, it does not sweep).
- The go-ahead's `## Open questions` lines change shape (a link with the handle and who, not the question's text); an older copied line is left as it is.
- `v` stays 1; an older reader skips `design.pr` with its one warning. Every new event goes through the one append path and carries `for`; `design.pr` also carries the signed-in login.

**Tests**

- New: `test_design_sandbox.py` (`test_same_topic_same_files_on_main_and_branch`, `test_topic_folder_holds_only_reviews_and_exports`, `test_exports_refuse_pdf_and_docx`, `test_no_word_shows_topic_list_or_card`).
- New: `test_design_pr.py` (`test_pr_only_on_branch`, `test_for_design_opens_pr_and_records_design_pr`, `test_topic_without_branch_works_and_opens_no_pr`), replayed from the GitHub fixtures.
- New: `test_design_critic.py` (`test_carte_blanche_once_at_topic_creation_not_at_go_ahead`, `test_critic_any_time`, `test_go_ahead_links_open_questions`, `test_go_ahead_writes_only_system_and_spec_adr`, `test_small_fix_becomes_nomination`, `test_requirement_goes_through_capture_and_is_linked`).
- New: `test_design_ui.py` (`test_ui_design_no_ui_writes_nothing`, `test_ui_design_screens_stored_on_yes`, `test_skill_md_size_still_under_limit`).
- Changed: test 38 of `test_design_goahead.py` is now `test_38_still_open_questions_are_linked_in_open_questions_with_who`; the design skill's exact reference list (`test_design_status.py`) adds `ui-design.md`; the event-type samples add `design.pr`; the version asserts are `2.0.0-alpha.40`.

## 2.0.0-alpha.39 (2026-12-23)

PR review (C111 to C116; decisions 4, 33, 34, 53; A9 D1 to D13; A4 D9; A6 D9). The pull request review records what it finds as events, never repeats a point, respects per-user gates, and fixes two built bugs.

What changes for you: when a pull request already has comments or reviews, the review reads them first, skips every point already raised and tells you which and where. A thread reply is no longer recorded as a review. A review is refused when the pull request's head moved since you read it, and names `re-review`.

**What happens**

- Bug 1: replies are not reviews. `review.posted` takes kind `review` or `re-review` only. Every reader that counts reviews (the fold, `review record`, the re-review base, the threads' request point and the merge gate) counts only those two, so a reply never lifts a changes-needed and never moves a re-review base.
- Bug 2: the recorded head is the head read. `review post` and `review posted` record the head on disk the draft was made from, never the host's. When the host's head moved since the read (it is not the head on disk, or the new optional `head <sha>` the draft prints is not the head on disk now), they refuse in one line that names `re-review`; nothing is posted or recorded.
- Dedup (owner rule, log 12-19 21:38). A new read-only host read, `pr-feedback`, gathers every comment of every thread (the threads read now asks for 100 comments, not 1), and on GitHub also the conversation comments and the review bodies (`gh pr view --json comments,reviews`, added to the read-only allow list). `review draft` drops each point already raised (the same file within two lines of a thread, or the same claim in plain words), prints `Skipped point N (...): already raised by <who> in <where>`, and shows weaker likenesses as `Point N may repeat ...` for the model to judge. The verdict still counts the skipped points. When every point was already raised there is no block and nothing is posted; `review post` refuses a block that repeats a point.
- Threads as events. New engine word `review thread <pr> <thread> [reply "<text>"] [yes]` writes `thread.recorded`: the status set by script (`open`, `answered`, `resolved`, `waiting-on-author`, `waiting-on-reviewer`), the signed-in login (refused with none) and the reply, which passes `review plain` first. The latest record of a thread wins.
- Pull request findings. New engine word `review findings <pr> findings-file <path> [yes]` writes one `review.ran` (target `pr`) and one `finding.recorded` with `kind: pr` per finding, each with its `FN` handle; one already recorded on the pull request is not recorded again. The kit review's `strike` and `bring-back` work on them and keep the kind.
- Thread fixes for fix-item (A6 D9). New engine word `review nominate <pr> [yes]` puts each fix row of the fix plan in the fix queue as `nomination.recorded` kind `thread`, once.
- The signed-in user. `host_read.signed_in` now reads Azure DevOps too (`az account show --query user.name`). `review threads` (pr-status) says `Signed in as <login>.`, guesses the mode from whether that user is the pull request's author (then from the checked-out branch), lists only your own threads as waiting on you as a reviewer, and counts the script's statuses on a `States (set by script):` line.
- Per-reviewer gates (decision 33). The re-review base and the threads' request point are your own latest review or re-review, through `repo.by_user` and your host login, never the newest of anyone; with none of yours the re-review is full. The merge gate keeps each reviewer's latest review per user and per login, so a review by person B never clears person A's changes-needed.
- The security line (A4 D9). `review draft` and the `review post` preview show `Security (shown here only, never posted): ...` with the open security findings of the system, the pull request and its slice. It is never in the block, and the posted-text check refuses it.
- Plain text. `review plain` also refuses the kit's other handles (`FN-`, `NM-`, `RV-`, `SG-` and the rest) and the ids of findings, reviews, nominations, suggestions and asked questions.
- Skill: `references/review-pr.md` (dedup, the security line in chat only, `review findings`, `head <sha>`), `re-review.md` (your own base), `answer-threads.md` (`thread.recorded`, no reply kind, `review nominate`) and `pr-status.md` (the signed-in user and the statuses set by script). `SKILL.md` is unchanged (2,999 bytes).

**What stays**

- `full-review` stays an option word on `re-review` (`review pick <pr> full`).
- Nothing is posted without one yes, thread replies are still posted by you, and a failed post appends nothing.
- `review pick`, `read`, `areas`, `threads`, `fix-plan`, `draft` and `record` stay read-only.

**Compatibility**

- New event type `thread.recorded` (group 1): `pr`, `thread`, `status` (shape `thread-status`) and `login` are required; `reply` is optional. It is engine-word-only (`review thread`), so `append` refuses it. The fold keeps it in a new `threads` map by pull request and thread.
- Flagged: `review.posted` `kind` no longer accepts `reply` (shape `review-kind` is `review` or `re-review`). A log line with kind `reply` is refused by the schema.
- Flagged changed field: `finding.recorded` gains the optional `kind` (shape `finding-kind`: `review`, the default when left out, or `pr`; alpha.42 adds `recheck`).
- Flagged changed field: `review.ran` `target` gains the value `pr`.
- `pr_state` gains `author_login` (the GitHub login, or the Azure DevOps unique name), and the `pr-threads` rows gain `login`.
- New engine words `review findings`, `review thread` and `review nominate`; `review post` and `review posted` take `head <sha>`. New host read `pr-feedback`.
- `v` stays 1; an older reader skips `thread.recorded` and drops `kind` with its one warning. Every new event goes through the one append path and carries `for`; `thread.recorded` also carries the signed-in login.

**Tests**

- New: `test_thread_events.py` (`test_latest_thread_record_wins`, `test_thread_carries_login_and_for`, `test_pr_finding_kind_pr`, `test_answer_threads_nominates_fix`, `test_pr_status_uses_signed_in_user`).
- New: `test_review_dedup.py` (`test_existing_comment_on_point_2_skips_point_2_and_says_so`, `test_review_body_counts_as_raised`, `test_nothing_new_posts_nothing`, `test_dedup_reads_are_read_only`, and the matching rules).
- New: `test_review_gates.py` (`test_review_by_b_does_not_clear_a_changes_needed`, `test_rereview_base_is_my_latest_review`, `test_security_line_shown_not_posted`, `test_full_review_option`), with the second reviewer's fixture.
- New in `test_review_post.py`: `test_reply_is_not_counted_as_review`, `test_reply_leaves_rereview_incremental`, `test_recorded_head_equals_head_read`, `test_moved_head_refused`; the hand-post test records a re-review, and a reply is refused.
- New fixtures: `github-pr-existing-comments.json`, `github-pr-second-reviewer.json`, `azure-pr-existing-comments.json` and `azure-account-user.json`; new cases in `github-review-threads.json` and `azure-pr-show.json`. `host_replay` can set the pull request's head for one test (`with_head`).
- Changed: the event-type, host-read, host-fixture, gate A flow and review-skill tests follow the new type, fields and words. Every class with a setup runs in both setups and on both hosts.

## 2.0.0-alpha.38 (2026-12-23)

Build II and verify (C042, C049, C091, C093, C097, C099 to C102, C131, C150; decisions 51, 52, 56, 60; A6 D5, D8; A7 D1, D2, D5 to D10; A11 D10). Builds verify themselves, a task ticks when it is verified, one shared close-check closes what a fix finished, guided and host-setup tasks work, and verify gains two words.

What changes for you: a build no longer stops for a verify card. Range and spec builds verify the tasks they built, then push and open a normal pull request under the one start yes; a single-task build verifies and ticks its task, and the push and the pull request still ask. Two new verify words: `/crav1-2-verify suggest-tests <slug>` and `/crav1-2-verify explore-test <slug>`.

**What happens**

- Ticking at verify (owner decision 2026-12-21, point 6). `verify record ... verified` ticks the task (`task.ticked seen: verify`). A failed or unverified row on a done task whose branch is not merged unticks it (`task.unticked seen: verify`). `build tick` stays the merge safety net that `merge-pr` calls; its refusal for an unmerged task now names `verify record`. `verify next` says "not merged yet" for verified tasks whose pull request is open.
- The shared close-check (new `crav1_2/close_check.py`). It runs after `merge-pr` (engine merge and host-merged) and after `verify record` and `build guided ... done`.
  - A kept security finding closes with `finding.closed how: verified-and-merged`; a full-fix bug nomination closes with `nomination.closed how: fixed`.
  - An item closes once every task that links it (its `links`, or for a finding a nomination whose `ref` is the finding) is both verified and merged. An item no task links stays open. A guided task needs no merge.
  - Both facts are the current user's, read through `repo.by_user`: that user's latest verify row, and the host-recorded merge (`pr.merged seen: host`) in that user's log. Another user's row never closes anything. It is idempotent.
  - `crav1/sot/system/security.md` moves a closed finding to its Closed table.
- `task-add` takes `links <FN-|NM-handles>` (and `edit-task` the option word `links`), so a fix task names the finding or nomination it fixes. A new task with links gets a `task.changed` (links) right after its `task.created`.
- The automatic verify (new `crav1_2/verify_auto.py`, engine word `verify after-build <slug> [branch <name>] [task <T>]`, read-only). It lists the tasks a build just built with no verify row yet, each with its proof line from `covers` (A7 D6), and, once every row is in, names the push and the pull request: under the one start yes for a range or spec build, each with its own yes for a single task. A failed task prints a `Told:` line that suggests `fix-item` and does not stop; the pull request is never a draft (decision 52). `verify record` prints the proof line too. Acceptance boxes still tick only from passing rows (C042).
- Guided tasks (`checks: manual`, C150, A6 D5, A7 D7; new `crav1_2/build_guided.py`). `build guided <slug> <T>` shows each step of `crav1/specs/<slug>/manual/<T>.md` with its read-only check and names a step with no check or a check that writes. `build guided <slug> <T> done how "<evidence>"` records one verified row and ticks it (`seen: user`), with no pull request. The build stops at a guided task without counting it as a failure: it waits in `build next` and is not in the fix queue. The make-plan stub gains a `Check:` line per step.
- Host-setup tasks (`checks: host-setup`, C131, C097, A11 D10). A worker builds it: an idempotent apply and a read-only check under `infra/github/<slug>/` or `infra/ado/<slug>/` in the code repo. `build host-setup <slug> <T> [apply|check]` is read-only: apply is refused until the live yes is recorded (`build live`), check is the only script verify runs, and a script that sets or holds a secret is refused. The engine runs neither.
- `suggest-tests` (C049, A2 D10, A7 D9; new `crav1_2/tests_suggest.py`, engine word `verify suggest`). Each suggestion is kept or dismissed as `suggestion.recorded`; the latest record wins and `bring-back` brings a dismissed one back. `scenarios <slug>` (add-scenarios) and `plan missed` (make-plan) list the kept ones from the same engine.
- `explore-test` (C102; new `crav1_2/explore.py`, engine word `verify explore`). The packet for an exploratory pass of a built spec, and each real bug recorded as `nomination.recorded` kind bug for fix-bug's root-cause page. Nothing else is written.
- Skills: `crav1-2-build` gains `references/guided.md` and `references/host-setup.md`; `build-branch.md`, `build-task.md`, `fix-item.md` and `launch-result.md` describe the automatic verify and the tick at verify. `crav1-2-verify` gains `suggest-tests` and `explore-test` with their references. The build-task agent drafts host-setup scripts.

**What stays**

- `merge-pr` still ticks what is unticked after the merge (the safety net) and releases the finished claims.
- The engine never runs a script or a live step itself; the live yes is still `build live ... approve`.
- `verify-tasks` run by hand keeps its one closing question for the batch.
- No user word writes `finding.closed` or `nomination.closed how: fixed`; `nominate dismiss` is unchanged.

**Compatibility**

- New event type `suggestion.recorded` (group 12, placeholders): `suggestion`, `text` and `state` (`kept`, `dismissed`) are required; `slice` and `where` are optional. It is engine-word-only, so `append` refuses it. New id kind `suggestion` (handle `SG`). Lint treats a suggestion recorded again as its latest state.
- `task.ticked` and `task.unticked` gain the value `seen: verify` (the shape `seen` is now git, host, walk, user or verify; `verify` is refused on any other type).
- The first writers of `finding.closed` (how `verified-and-merged`) and `nomination.closed how: fixed`: the shared close-check.
- `task.changed` `links` may name a finding; `task-add ... links` writes it.
- New engine words `verify after-build`, `verify suggest`, `verify explore`, `build guided` and `build host-setup`. New verify skill words `suggest-tests` and `explore-test`; `edit-task` gains the option `links`.
- Changed behaviour: `verify record` ticks; `verify next` and the verify view show a verified task as done; a host-setup task is no longer "not built here".
- `v` stays 1; an older reader skips `suggestion.recorded` with its one warning. Every new event goes through the one append path and carries `for`.

**Tests**

- New: `test_close_check.py` (`test_security_finding_stays_open_after_merge_until_verified`, `test_closes_when_verified_then_merged`, `test_closes_when_merged_then_verified`, `test_full_fix_nomination_closes_once`, `test_idempotent`, `test_other_users_verify_does_not_close`, `test_an_unlinked_finding_stays_open`).
- New: `test_auto_verify.py` (`test_two_task_range_ends_with_normal_pr_and_two_verify_rows_no_card`, `test_single_task_verifies_and_ticks_push_still_asks`, `test_failure_suggests_fix_item_and_opens_no_draft`, `test_proof_line_from_covers`).
- New: `test_guided_task.py` (`test_guided_task_ticks_with_no_pr`, `test_each_step_shows_read_only_check`, `test_the_make_plan_stub_is_read_and_its_placeholders_are_no_check`, `test_only_a_guided_task`) and `test_host_setup_task.py` (`test_apply_refused_without_live_yes`, `test_verify_runs_check_only`, `test_secrets_never_scripted`, `test_only_a_host_setup_task`).
- New: `test_suggestions.py` (`test_kept_and_dismissed_recorded`, `test_bring_back_dismissed`, `test_shared_with_add_scenarios_and_make_plan`, `test_explore_bug_becomes_nomination`).
- Changed: the verify, verify-fix, handover, critique, append, time, event-type, build-skill and verify-skill tests follow the tick at verify, the new `seen` value, the close-check writer and the new words. Every class with a setup runs in both setups.

## 2.0.0-alpha.37 (2026-12-22)

Build I: fixes and nominations (C086 to C088, C090, C094, C096, C098, C103, C104; decisions 50, 51; A6 D1 to D11; A7 D3, D4). Building starts in four ways (tasks, `fix-bug`, `build-change` and nominated items), and every fix goes through one shared root-cause page.

What changes for you: a new build word, `/crav1-2-build build-change <slug> "<change>"`. `fix-bug` goes on to the root cause for a bug in the build lane. `fix-item` also takes nominated items, after the failed and unverified tasks. The build worker gets one task card.

**What happens**

- Nominations (new `crav1_2/nominate.py`). A nomination is one item for the fix queue: a bug, a change, a finding, a thread or a small fix. It is a `nomination.recorded` event, and the latest record of a nomination wins. New engine word `nominate`:
  - `nominate list [<slug>]` is read-only and lists the open nominations, oldest first.
  - `nominate add <kind> "<text>" [spec <slug>] [ref "<ref>"]` records one, after yes.
  - `nominate dismiss <NM> [into <NM>]` closes one as `dismissed` or `merged-into`, after yes. It is the only user path to `nomination.closed`.
  - How `fixed` is left to the shared close-check of 2.0.0-alpha.38 (owner decision 2026-12-21, point 6). `append` and every user word refuse it.
- `import-changes` nominates the change when you answer that the spec takes precedence (A6 D10). The ending carries the nominations line.
- The shared root-cause page (new `crav1_2/build_cause.py`, engine word `build cause`, reference `root-cause.md`, A6 D1, D3).
  - A bug is confirmed first: reproduce it or cite the evidence, name the cause in one line, record it. A bug with no confirmed cause cannot reach the fix options; the engine refuses them.
  - Then one card offers three fixes. **full** (recommended) removes the cause and names its regression test. **now** is a stopgap: the nomination is recorded with `fix: now` and stays open, tracking the leftover cause. **in steps** cuts one task per label through `task-add`, each after the one before and linked to the nomination.
- `fix-bug`: the Build lane, and the new **CI check** lane for `seen-in-ci`, end with `build cause`. `fix-bug.md` no longer says "Start nothing". A bug from a meeting or a captured note comes here too (C104).
- `fix-item` (A7 D3) is one fix word for verify gaps and nominations.
  - The queue is failed tasks, then tasks claimed done but unverified, then stopped tasks, then the open nominations, oldest first.
  - A nominated bug with no confirmed cause goes to the root-cause page first.
  - The rule text is now "the smallest change that removes the confirmed cause", with one fresh worker per item. It replaces "Smallest fix only" in `verify_fix.RULES`, `fix-item.md` and the worker.
- `build-change` (A6 D6 = A, new `crav1_2/build_change.py`, engine word `build change`). It is in the words table first. Under an existing spec the change becomes one task of it. With no spec, a one-sentence spec is written first through `spec new-spec`.
- The task card (A6 D7). `build handover show <slug> <T>` prints one card per task before its handovers: the handle, `covers`, `checks`, `files`, waits and the spec lines it covers. A task cut from a bug adds the root-cause line. The build-task agent gains a Task card section.
- A guided or host-setup task (`checks` `manual` or `host-setup`) is not built by a build worker. `build next` lists it under Waiting, naming 2.0.0-alpha.38.
- C094: a task on another person's branch waits with a line that offers two ways: switch to their branch and work with them, or build other tasks on your own branch. Their claim is never acted on.
- Endings: `build next`, `verify fix`, `build cause` and the import add one line, `N items nominated: /crav1-2-build fix-item <slug>`. The build endings keep `Run next:` and `Waiting:` (C098).

**What stays**

- No user word closes a nomination as fixed. Full-fix bugs and kept security findings close only through the alpha.38 close-check, once both verified and merged are true.
- `verify bug` still writes nothing, and its other lanes are unchanged.
- The 1.x root-cause page and `root_cause.py` are read for behaviour only and are not changed.
- A task's verify row, its tick after the merge and the handover rules are as before.

**Compatibility**

- New event types (group 11, placeholders, A6 D2):
  - `nomination.recorded`: `nomination`, `kind` (`bug`, `change`, `finding`, `thread`, `small-fix`) and `text` are required; `slice`, `ref`, `fix` (`now`, `full`, `steps`), `cause`, `evidence` and `test` are optional. A `fix` needs a `cause`, and `fix: full` needs a `test`.
  - `nomination.closed`: `nomination` and `how` (`fixed`, `dismissed`, `merged-into`) are required; `into` names the target of `merged-into`, and only of it.
  - Both are engine-word-only, so `append` refuses them.
  - `v` stays 1, and an older reader skips the types with its one warning.
- New id kind `nomination` (handle `NM`).
- Lint treats a nomination recorded again as its latest state, not as an id clash.
- New engine words `nominate`, `build cause` and `build change`. New build skill word `build-change`.
- The `fix-bug` row of the words table now runs `verify bug|build cause`.
- `task.changed` `links` may name a nomination; `build cause ... steps` writes it.
- Changed behaviour:
  - The `fix-item` queue appends the open nominations.
  - The Build lane of `verify bug` ends with `build cause` instead of `build-branch`.
  - `build handover show <slug> <T>` prints the task card first.
  - `build next` waits on guided and host-setup tasks.
- Every new event goes through the one append path and carries `for`.

**Tests**

- New: `test_nominate.py`, with these tests:
  - `test_kinds_bug_change_finding_thread_small_fix`
  - `test_dismiss_closes_with_dismissed`
  - `test_fixed_close_refused_from_user_words`
  - `test_import_changes_nominates_when_spec_wins`
  - `test_ending_has_nominations_line`
- New: `test_root_cause.py`, with these tests:
  - `test_unconfirmed_bug_cannot_reach_fix_options`
  - `test_now_records_leftover_cause_nomination`
  - `test_full_requires_regression_test`
  - `test_steps_cut_tasks`
  - `test_seen_in_ci_has_its_lane`
- New: `test_build_change.py`, with these tests:
  - `test_build_change_without_spec_writes_one_sentence_spec_first`
  - `test_build_change_under_existing_spec`
  - `test_nominated_finding_built_by_fix_item`, replayed from the GitHub and Azure DevOps review fixtures.
- Changed:
  - `test_verify_fix.py` has the new rule text and `test_queue_order_failed_unverified_then_nominations_oldest_first`.
  - `test_build_agent.py` has `test_task_card_section_present` and `test_root_cause_line_on_resume`.
  - `test_handover.py` has `test_card_lists_covers_checks_files`.
  - `test_event_types.py` has samples and refusals for the new types.
  - `test_build_skill.py` covers the new references.
- Ledger: the rows these tests prove under C094, C103 and C104 are `ported`; those capabilities stay `partial`.

## 2.0.0-alpha.36 (2026-12-22)

Walk III: the plan, Gate A (C068 to C071, C075, C076, C079; decision 44; A5 D1, D2, D4 to D11; A6 D5). The walk writes the plan and cuts the tasks, so one sentence reaches a merged pull request on 2.0 alone. A task's kind is a value of its `checks` (owner decision 2026-12-21, point 7): `manual` is a guided task and `host-setup` a host-setup task. There is no kind field. The guided and host-setup runs come in 2.0.0-alpha.38; this alpha only plans them.

What changes for you: two new walk words. `/crav1-2-walk make-plan <slug>` checks the spec is ready, lists what the plan may miss, then writes `plan.md` and cuts the tasks after one recap card and one yes. `/crav1-2-walk review-plan <slug>` walks the plan review's findings one at a time. In the walk, `plan-approach` runs make-plan, `cut-tasks` checks the cut, and the new last part `review-plan` walks the findings; the walk ends with the ready check. `edit-task` takes `step`, `covers`, `checks` and `files`, and `after S1` waits on a whole earlier step.

**What happens**

- Task fields (new `crav1_2/task_fields.py`). `task.created` and `task.changed` take the optional `covers` (spec item ids or step ids: `AC1`, `A2`, `S1`), `checks` (words from `event_types.CHECKS`: `unit`, `integration`, `e2e`, `lint`, `typecheck`, `manual`, `host-setup`) and `files` (path globs in the code repo). The fold keeps all three. The kind is derived from `checks` (`task_fields.kind`) and never stored. The trace (`task_fields.trace`) reads `covers` only. Verify reads `covers` first and falls back to the refs a label names, for the acceptance with no task and for the acceptance ticks.
- `task-add` takes `step <S#>`, `covers <ids>`, `checks <words>` and `files <globs>`, checked by the event table's own shapes. `after S2` resolves to the tasks of that step (its `step`, or its `covers`), must name an earlier step than the task's own, and must name a step the spec has.
- New engine word `plan` (`crav1_2/plan.py`), with the walk word `make-plan` added to the words table first:
  - `plan check <slug>` (C068) stops and names what is missing: a primary user (a `Primary user:` line or a filled line under Users and journeys), a v0 (a Goals line or a step outcome that starts with `v0`), non-goals, or an answer to a question that holds planning. A spec that is not a 2.0 spec, or is parked or retired, is refused.
  - `plan missed <slug>` is the what-have-I-missed check (A5 D7): acceptance items and spec steps no task covers, and the open questions. It writes nothing. `plan write` runs it before the cut, adds the worker's own points, and puts them first on the card.
  - `plan write <slug> [yes]` (C069 to C071) reads `{"plan": {"constraints", "approach", "risks"}, "linter"?, "missed"?, "tasks": [...]}` on stdin and prints one recap card. With `yes` it writes `crav1/specs/<slug>/plan.md` with build reasoning only (A5 D8): build constraints, approach, the files likely touched that the code-check part wrote, the built pieces (the spec's work branches on the log, never checked out or changed) and risks. It cuts the tasks as `task.created` events with `step`, `covers`, `checks` and `files`, grouped by spec step, with only the waits `after` names (decision 44). Each task covers an id the spec has. Each build task names `lint` and a verify kind. A guided task (`manual`) gets a steps file stub at `crav1/specs/<slug>/manual/<task>.md`. A rerun keeps a task already cut (same label) and never cuts it again.
- New `paths.guarded_plan_write`: the one writer of a 2.0 spec's `plan.md`.
- The review-plan part (A5 D6, C075, C076, C079): a new YAML part `review-plan` after `cut-tasks` runs `/crav1-2-review check-plan <slug>` through `critique packet` and `critique record`. Then `plan review <slug>` (new `crav1_2/plan_review.py`) shows the first open finding as one card, and `plan patch <slug> <FN> split-task|add-verify|add-wait|fix-covers ... [yes]` fixes it from the fixed catalog and links the finding to the task. A struck finding is handled too. A finding whose `where` starts with `spec.md` is never patched: its card names the `part-reopen` of the spec part that writes that section, and the walk continues from there. A `blocks: plan` finding holds planning through its `question.held`, so `plan check` stops.
- The check-plan packet carries each task's `step`, `covers`, `checks` and `files`. Its checklist and the plan reviewer agent trace tasks through `covers`, and a plan finding names the task, `tasks` or `plan.md`. The no-plan ending names `make-plan`.
- The flow: `plan.md` sections are Build constraints, Approach, Files likely touched, Built pieces and Risks. `plan-approach` also writes `tasks`. `cut-tasks` no longer reads `tasks`, so a review patch never reruns the cut. The task rows' fingerprint ignores a tick: a built task never reruns a part.
- Skill: new walk references `make-plan.md` and `review-plan.md`. `SKILL.md`, the help skill and `edit-task.md` gain the new words and fields. `v2/README.md` explains the plan and the Gate A recipe.

**What stays**

- `tasks.md` is still a view of the log, and a hand edit to it still goes through the hand-edit rules.
- A label ref (`AC1` in a task label) still counts for a task with no `covers`.
- No wait is ever inferred, and the ready check still reads the folded log only.
- The live Gate A run on a trial repo is a step after this release merges; it is not part of this alpha.

**Compatibility**

- Changed fields (decision 32): `task.created` and `task.changed` gain the optional `covers`, `checks` and `files`. `task.changed` now takes `after_tasks`, `links`, `step`, `covers`, `checks` or `files`. `v` stays 1; an alpha.35 reader drops the new fields with its one warning.
- New engine word `plan` (`check`, `missed`, `write`, `review`, `patch`). New walk words `make-plan` and `review-plan`.
- New writers of existing types: `plan write` (`task.created`), `plan patch` (`task.created`, `task.changed`, `task.removed`). No event type is added.
- The flow file gains the part `review-plan` and two plan sections. A `part.finished` recorded before this alpha fingerprinted ticked task rows with their tick, so a part that reads the tasks of a spec with ticked tasks reruns once.

**Tests**

- New: `test_task_fields.py` (`test_covers_checks_files_round_trip`, `test_kind_is_a_checks_value_not_a_field`, `test_trace_derived_from_covers`, `test_wait_on_earlier_spec_step`, `test_verify_reads_covers_first`), `test_plan_write.py` (`test_plan_check_stops_without_primary_user`, `test_plan_md_holds_reasoning_only`, `test_tasks_cut_as_events_grouped_by_step`, `test_guided_task_gets_manual_check_and_steps_file`, `test_no_inferred_wait`, `test_retired_spec_refused`, `test_what_have_i_missed_runs_before_cut` and six more), `test_review_plan_part.py` (`test_review_plan_part_walks_findings_one_at_a_time`, `test_plan_patch_catalog_split_task`, `test_plan_patch_catalog_fix_covers`, `test_spec_tagged_finding_reopens_spec_part`, `test_blocking_finding_holds_plan`, `test_walk_ends_with_ready_check`) and `test_gate_a_flow.py` (`test_one_sentence_to_merged_pr_on_2_0_alone_inside`, `test_same_beside`, `test_every_event_has_for`, `test_untouched_parts_not_rerun`, in both setups), with the shared `plan_fixtures.py`.
- Changed: the flow and parts tests expect the `review-plan` part at the end of each rerun list and ten parts in the shipped flow.
- Ledger: the rows these tests prove under C068 to C071, C075, C076 and C079 are `ported`; those capabilities are `partial`.

## 2.0.0-alpha.35 (2026-12-22)

Walk II: the open questions get their words in `/crav1-2-walk` (A11 D6; C023, C043 to C046, C053 to C055, C073, C149). Questions and holds live on the event log only, and holds are events with a scope. **An open question with no hold blocks nothing** (A2 D12, decision 42). The drafts follow decision 34.

What changes for you: seven new walk words, each from the words table: `list-questions`, `settle-questions`, `hold-tasks`, `record-approval`, `draft-questions`, `draft-reply` and `research-request`. The question words take a spec slug, `for-design <topic>` or `all-open`. A question you have not held no longer holds any task. `merge-pr ... for-release` lifts a hold that waits for that release.

**What happens**

- New event types `question.held` (`question`, `scope`: `full` or a spec step such as `S2`, optional `waits_for`) and `question.unheld` (`question`, `how`: `answered`, `met` or `lifted`). The fold keeps the live holds on the question and the lifted ones with how and when. An answered question holds nothing.
- `holds.py` reads hold events (`live_holds`, `covers`, `held_matches` from the log). The 1.x `Blocks:` parser, `questions_holding_tasks`, stays for the 1.x import only.
- `questions.open_questions` reads the log (`question.opened` minus `question.answered`), per spec slug, per design topic or all of them. It no longer opens `spec.md`. add-to-sot matches answers to the log questions and writes `answer.matched` by question id. The finder input takes its questions from the log only.
- `view_model.task_states` holds a task (kind `question`) only when a live hold's scope covers it: `full`, or the task's `step`. The ready check shows such a task as waiting for the question's person. When a question holds every open task, its Run next names `settle-questions`.
- `critique record`: a planning-blocking finding writes `question.held` scope `full` on the question it opens (A4 D10).
- `ship merge ... for-release yes` writes `question.unheld how: met` for each hold of the spec whose `waits_for` names a release, the pull request or its branch (A8 D12).
- `flows/tighten-and-plan.yaml` reads and writes `questions` on the log: the spec file lists no Open questions section, the input code is `questions:all`, and a part may write a log kind that has `log` in `flows.KINDS`.
- New engine word `question` (`crav1_2/question_words.py`), one shared open-questions function:
  - `question list <target>` (`list-questions`) lists the open questions with their holds and matches, the open asked marks, the notes whose words may answer one, the waiting approvals and a count per person. It writes nothing.
  - `question settle <target>` (`settle-questions`) shows one card per question: `answer`, `keep-open`, `hold-tasks`. With `answer` and one JSON object on stdin it previews, and with yes it folds the answer into the right section through the guarded spec write (new `crav1_2/answer_fold.py`). When the answer contradicts a quoted line, it adds a `**Conflict:**` line under it that names both sources instead of overwriting. Then it writes `question.answered`, and `question.unheld how: answered` when the question was held.
  - `question hold <Q> scope <full|S#> [waits-for <text>]` (`hold-tasks`) previews the tasks the hold covers, then appends `question.held` after yes.
  - `question approval <slug>` (`record-approval`) lists the approvals, requests one (`approval.requested`), or records the named person's yes for its role (`approval.recorded` with `who` and `quote`). The role must be the requested one, and the fold keeps that rule too. The caller's own records are told apart through `repo.by_user`.
- New `crav1_2/drafts.py` (`question draft`, `reply`, `research`):
  - `draft-questions <target> as-mail|as-agenda|as-chat [to <person>]` gathers every fitting open question for one person into one draft. With several people and no `to`, a card asks which person.
  - `draft-reply` lists every open `asked.opened` question and drafts one reply. After the user says it was sent, `sent ... yes` writes `asked.closed how: answered`.
  - `research-request <Q>` drafts a self-contained request. With yes it is tracked as one `question.opened` whose text is the request and whose `who` is the role.

  Every draft says "feature" and names a spec by its feature name. It carries no kit word, handle, id, tag or kit path, and it passes `review_post.check_plain` before it is printed. Nothing is sent and no file is written.
- Skill: new references `questions.md` and `drafts.md`. `SKILL.md` routes the seven words to one reference each. The help skill lists them, and the 1.x map points `/crav1-resolve-open-questions`, `/crav1-show-or-ask-open-questions` and `/crav1-record-approval` to them.

**What stays**

- No spec file is read to find an open question. `slice_read.py` and `slice_parse.py` still parse `Blocks:` for the 1.x import.
- The ready check reads the event log only. Release gates, approvals, claims and merge order are unchanged.
- link-notes still closes a question with `question.answered`. An answered question's holds are dead in the fold, so it writes no `question.unheld`.
- A draft is never sent, and no `Asked:` or `Pending:` mark is written after it.

**Compatibility**

- Two new event types, `question.held` and `question.unheld`. `v` stays 1; an alpha.34 reader skips them with its one warning and sees no question hold.
- New optional fields: `step` (a spec step, `S2`) on `task.created` and `task.changed` (`task.changed` now takes `after_tasks`, `links` or `step`); `who` and `quote` on `approval.recorded`. An older reader drops them with its one warning.
- `approval.recorded` with a role that differs from the requested role no longer clears the approval, and a second record no longer replaces the first.
- New writers of existing types: `question settle` (`question.answered`), `question approval` (`approval.requested`, `approval.recorded`), `question reply ... sent` (`asked.closed`), `question research` (`question.opened`). `critique record` also writes `question.held`, and `ship merge ... for-release` writes `question.unheld`.
- `answer.matched` from add-to-sot now uses the by-id form (`question` is a question id, `spec` when the question has one). The older text form still loads.
- The flow input `spec:open-questions` is now `questions:all`, which `part.*` events accept.
- No placeholder type was added for research requests: they reuse `question.opened`.

**Tests**

- New: `test_holds_events.py` (`test_question_without_hold_blocks_nothing`, `test_hold_scoped_to_part_b_holds_only_b`, `test_unheld_releases_tasks`, `test_blocking_finding_writes_full_hold`, `test_for_release_lifts_met_holds` in both setups, `test_open_questions_read_from_log_not_spec` and four more), `test_question_words.py` (`test_list_questions_spec_design_all_open`, `test_settle_folds_answer_into_section`, `test_conflicting_quote_writes_conflict_line`, `test_hold_tasks_preview_then_yes`, `test_record_approval_by_role_and_user`, `test_list_questions_writes_nothing`, and the section guess), and `test_drafts.py` (`test_draft_questions_passes_posted_text_check`, `test_draft_has_no_task_handles_or_kit_paths`, `test_draft_reply_lists_every_open_asked`, `test_research_request_tracked_on_log`, `test_drafts_write_no_file`).
- `ready_event_fixtures.py` gains question, hold and step helpers, and the fixtures `question_no_hold` and `question_step`.
- Changed: the add-to-sot, link-notes and parts tests put their questions and holds on the log instead of in `spec.md`. The flow tests expect `questions:all`, and the for-release merge preview says what it lifts.
- Ledger: the rows these tests prove under C023, C043 to C046, C053 to C055, C073 and C149 are `ported`; those capabilities are `partial`.

## 2.0.0-alpha.34 (2026-12-22)

Walk I: `/crav1-2-walk <slug>` runs a 2.0 spec part by part (decisions M and N; C039 to C041, C072, C077, C078, C080 to C083, C085, C095). Each part runs in one fresh worker, and its handover is stored on `part.finished`. The ready check reads only the folded event log: `compare-1x`, `ready_compare.py` and the 1.x ready reader are gone, and no wait is ever inferred.

What changes for you: type `/crav1-2-walk <slug>` with no word and the walk runs the tighten-and-plan parts in order. Before the first part it runs the architecture check, offers the security check once, and on a new spec runs carte-blanche. `/crav1-2-walk ready-check <slug>` now answers from the event log only and takes `user <name>`. `ready-check ... compare-1x` is refused. `build map <slug> yes` writes `crav1/views/build-map.md`; nothing else does.

**What happens**

- `view_model.task_states(fold, slug, user)` is the one task-state function. Per task it gives `ready`, `waiting`, `held`, `claimed`, `built`, `verified` or `done`, with the reason. It reads `task.*`, `claim.*`, `approval.*`, `verify.recorded`, `pr.*`, `branch.created` (its `base` gives the merge order) and kept `finding.recorded` with `blocks: plan`. A task with no `after_tasks` waits on nothing (A5 P17). `view_model.task_state`, `build_plan.plan_next` (`_waits`) and `sot_views.render_ready` all call it (A5 F2, decision 14), so the walk, `crav1/views/ready.md` and `build next` give one Run next.
- `ready-check <slug> [user <name>]` folds the log and reads no spec, plan, tasks, verify, claims or walk-progress file. These rules stay:
  - merge waits;
  - merge order: a merge deadlock, a branch loop, a stacked branch;
  - release gates: an approval with the role `release`;
  - approvals and their recorded yes (1.x `Cleared:`);
  - claims, filtered through `repo.by_user`.

  A kept finding that blocks the plan blocks every open task. A spec folder with no tasks in the log is a problem, not a refusal. Scenarios without a test are no longer listed here; the spec words list them.
- `ready_compare.py` is deleted, and `compare-1x` is gone from the words table, `cli.READY_WORDS`, the help text and the walk reference. `names.LEGACY_1X_SPECS` and the `LEGACY_1X` tuple go. `ready_check.py` no longer imports `branch_map`, `slice_parse` or `slice_read`.
- `flow next <flow> <slug> [user <name>]` (new value in `cli.FLOW_WORDS`, `crav1_2/walk_runner.py`) prints the next part and the short packet for one fresh worker, and writes nothing. The next part is the first one this user has not finished, or one reopened by a changed input, `part-reopen`, or a kept architecture finding whose `where` names it. The packet holds what the part reads and writes, the previous handover, and the `part-start`, `part-finish` and (for a finding) `part-reopen` calls. Resume reads only the caller's part events. `parts.plan_ending` now names the walk instead of a 1.x step.
- `part-start <flow> <slug> <part>` (new engine word) is the first writer of `part.started`. `part-finish ... handover-file <path>` stores one block on `part.finished`: secret-redacted and at most 2,000 characters.
- `flows/tighten-and-plan.yaml` gains the spec parts `tighten` (the sharp issues, one at a time), `code-check` (the spec against committed code, `repo <name>` beside the kit) and `patch-catalog` (a fixed list of spec patches, each proposed as an open question). `plan-approach` comes after `code-check`. The flow has nine parts.
- `branch_map.event_map` and `write_map` build the map from `task_states` and the branches' `base`. `build map <slug> yes` is the only writer of `crav1/views/build-map.md` (C085, decision 16). The view rebuild and the SoT index no longer write or link it. `branch_map`'s 1.x judgement stays for the import only and loads the 1.x parsers lazily. `crav1/views/claims.md` flags a double claim.
- Skill: new references `walk.md` and `spec-parts.md`. `ready-check.md` now describes events only. `SKILL.md`: with a slug and no word, the walk runs; with neither, the words card shows.

**What stays**

- `slice_read.py`, `slice_parse.py`, `holds.py` and the 1.x part of `branch_map.py` stay, only as import parsers.
- `look-ahead` stays the flow-plan read and writes nothing. Claims stay events.
- The flow still reads questions from the spec file; the log read is alpha.35. The version-pin warning waits for alpha.43.

**Compatibility**

- `part.finished` gains the optional `handover` field. This is a changed field (decision 32); `v` stays 1, and an alpha.33 reader drops the field with its one warning.
- `part.started` gets its first writer, `part-start`; its fields are unchanged.
- The `ready-check` option `compare-1x` is removed. `build map` now takes `yes`.
- No other event type or field changes.

**Tests**

- Dry count: 21 strict compare tests (`Parity` 17, the `ReadOnly` compare test, `Differences` and the seeded sweep), and about 43 tests on 1.x ready fixtures in all. That is under 40 parity tests, so the C083 fixtures stay in this alpha.
- New:
  - `ready_event_fixtures.py` and `test_ready_events.py`: one `test_same_run_next_as_old_parity_fixture_*` test per kept rule, plus `test_task_without_after_waits_on_nothing`, `test_claim_by_other_user_shows_claimed` and `test_one_state_function_feeds_walk_view_and_build_next`;
  - `test_walk_runner.py` (6 tests);
  - `test_build_map.py` (`test_build_map_on_request_only`, `test_look_ahead_writes_nothing`, `test_double_claim_after_union_merge_flagged`);
  - `test_ready_check.py::NoCompare::test_no_compare_1x_anywhere`.
- Removed: the 1.x `Parity`, `Differences` and compare tests, and the sweep (`test_ready_sweep.py` is now the parser corpus `slice_corpus.py`).
- Moved to event fixtures or to the parser: the 1.x-layout tests in `test_slice_parse`, `test_parts`, `test_gwt` and `test_spec_lifecycle`.
- Ledger: every row that named a removed test now names its event proof, or is `not yet` with "re-prove on the event-log check".

## 2.0.0-alpha.33 (2026-12-22)

Review: `/crav1-2-review` (A4 D1 to D4, A5 D6). One review skill judges through fresh agents and checks through scripts. Its words are `check-architecture`, `check-security`, `carte-blanche` and `check-plan`, with the options `strike`, `bring-back` and `keep-review`. Findings are events. The walk (2.0.0-alpha.34) and design (2.0.0-alpha.40) build on it.

What changes for you: run `/crav1-2-review check-architecture`, `check-security` or `carte-blanche` with no target for the system notes, or with a spec slug, a design topic, a branch, a pull request or a commit range; `check-plan <slug>` reviews a spec's plan. One fresh agent reads a short packet the engine built and returns its findings; the engine checks every field, shows them numbered and records them after one yes. Strike a finding with `strike FN-xxxx why "..."`; `bring-back` brings a struck one back. Kept security findings are listed on `crav1/sot/system/security.md`. The review text stays in chat unless you ask with `keep-review <topic>`.

**What happens**

- `crav1_2/critique.py`, engine word `critique` (new in `cli.WORDS`, and ship-like, so a change in a code repo beside the kit takes `repo <name>`): `critique target [<words>]` picks the target (A4 D2): no word is the system notes; a 2.0 spec slug is `spec`, refused when `spec_new.is_2_0_spec` is false or `spec_lifecycle.is_active` is false; a design topic is `design`; a branch, a pull request the log knows or a commit range is `change`. One word that names more than one target shows one card; `spec`, `design` or `change` before the word settles it.
- `critique packet <check> [<target>]` prints the short input for one fresh agent and writes nothing: the check, target and ref, the agent, its checklist (none for `carte-blanche`), what the target holds (the system notes pages without the security page, the spec's lines, for `check-plan` the plan's lines and the tasks from the log, a design topic's status, a change's commits, stat and diff capped at 48 KB), the findings this check already recorded on the target, and the answer shape. `check-plan` with no `plan.md` says "no plan exists yet", builds nothing and names the walk.
- `critique record <check> [<target>] [yes]` reads the agent's JSON on stdin and checks every field by script (`check`, `target` and `ref` must match; each finding's `severity` is `blocker`, `major` or `minor`, `text` one line, optional `where` one line and `blocks` `plan`; an optional `review` text; no other field). A missing or bad field refuses the whole answer and writes nothing. Without `yes` it shows the numbered findings; with `yes` it appends `review.ran` and one `finding.recorded` per finding, all `kept`, each with an `FN` handle. A finding with `blocks: plan` opens one `question.opened` that names its handle, on the spec's slice or the design topic; the hold itself comes in 2.0.0-alpha.35 (A4 D10).
- `critique strike <FN-xxxx> why "<why>" [yes]` records the finding again as `struck` with its why; `critique bring-back [<target>] [<FN-xxxx>...] [yes]` lists the struck findings on the target and records the picked ones `kept` again. The latest record wins.
- `crav1/sot/system/security.md` (`generated.SECURITY_VIEW`, registered in `SOT_VIEWS`) is generated from the fold: the kept security findings, an Open table first (oldest first) and a Closed table, each with its handle, severity, target and day. It is written through `system_notes.write_system_page` (kind `generated`) after every record, strike and bring-back of a security finding, whether views are on or not, and rebuilt on every view run; a hand edit is read like any other view. There is no page until a security review ran.
- `critique keep-review <topic> <check> [yes]` reads `{"text": ...}` and, after yes, writes the review text, secret-redacted, to `crav1/design/<topic>/reviews/<YYYY-MM-DD>-<check>.md` and nothing else; a second one the same day gets `-2`. No other word writes under the design folder.
- Endings (decision 11): after a record the ending names where the kept findings go (the spec skill with the slug for a spec, the walk for a plan, the design session for the system notes or a topic, the pull request review for a pull request) and never names the security review from an architecture or carte blanche run. Every ending names words from the words table.
- `v2/skills/crav1-2-review/`: a thin `SKILL.md` over the four words and the options, one reference per word, and `references/run.md` for the shared steps. New read-only agents with the gap finder's frontmatter: `crav1-2-architecture-critic-agent` (also carte blanche), `crav1-2-security-review-agent` and `crav1-2-plan-review-agent`; each reads only its packet and returns the checked answer shape.
- Words table: `check-architecture`, `check-security`, `carte-blanche` and `check-plan` are built (2.0.0-alpha.33) with the options `strike`, `bring-back` and `keep-review`; the review skill ships, so every one of the 13 skills has a folder. The help list follows the table.

**What stays**

- `review` is the pull request review, and `review.posted` folds as before. The event log, `v` 1, the project folder and the content root. No review file is written unless asked.
- 1.x: its skills and scripts are unchanged.

**Compatibility**

- Three new event types, placeholders for A4 D3, all engine-word only (`append` refuses them): `review.ran` (`review`, `check` of `architecture`, `security`, `carte-blanche` or `plan`, `target` of `system`, `spec`, `design` or `change`, `agent`, optional `ref`), `finding.recorded` (`finding`, `review`, `severity` of `blocker`, `major` or `minor`, `text`, `state` of `kept` or `struck`, optional `where`, `why` (required when struck) and `blocks` of `plan`) and `finding.closed` (`finding`, `how`; written by no user word, only by the shared close-check of 2.0.0-alpha.38). No changed field and no `v` bump: an alpha.32 reader skips the three types with its one warning.
- Two new id kinds: `review` (handle `RV`) and `finding` (handle `FN`). `CREATES` gains `review.ran` and `finding.recorded`; lint does not count a finding recorded again (a strike or a bring-back) as an id clash.
- The fold gains `reviews` and `findings` maps. `question.opened` gains a new writer (a finding that blocks planning), no new field.
- The generated views gain `crav1/sot/system/security.md`. Install lists 13 skill folders and 6 agents.

**Tests**

- New: `test_review_findings.py` (`test_finding_ids_number_as_FN`, `test_struck_then_kept_latest_wins`, `test_review_posted_fold_unchanged`, `test_bad_severity_refused`), `test_critique.py` (`test_replayed_answer_with_bad_field_refused`, `test_answer_checked_numbered_and_recorded`, `test_struck_finding_comes_back_with_bring_back`, `test_target_picker_system_spec_design_change`, `test_check_plan_without_plan_says_so`, `test_architecture_ending_names_no_security_review`, `test_security_md_generated_from_kept_findings`, `test_nothing_written_under_design_unless_asked`, `test_keep_review_writes_one_file_in_reviews`, `test_scratch_content_root_honoured`), with the agents' answers replayed from `review_fixtures/answers.json`, and `test_review_skill_words.py` (`test_skill_words_in_table`, `test_references_exist`, `test_agents_are_read_only`).
- Updated: `test_event_types.py` (the three samples), `test_words_table.py` (13 skill folders, the review card, no skill left to arrive), `test_install.py` (13 skills, 6 agents), `test_swap_preview.py` (its line guard for the new skill, agents and token files), and the version asserts in `test_install.py`, `test_cli.py` and `test_stamp.py`.

## 2.0.0-alpha.32 (2026-12-22)

Specs II: `/crav1-2-spec from-notes` and the spec lifecycle (A2 D9: full functionality now). Ideas, bundles and existing repos are captured first (A2 D3) and then become one spec per feature, each written by one fresh worker (decision N). A spec can be parked, resumed, retired, merged into another or converted into a note, and nothing is ever deleted. A spec can be split into steps with stable ids that a plan groups its tasks by.

What changes for you: capture the ideas, notes or repos first, then run `/crav1-2-spec from-notes` (name notes, or none for every unread note, and `repos <name>` for the repos to read). One card covers the whole bundle; after one yes each v0 feature gets its own worker, and its spec is written when the worker returns. `/crav1-2-spec park-spec <slug>` puts a spec aside: the views, the ready check, build, verify and link-notes skip it until `resume-spec`. `retire-spec`, `merge-specs <from> into <to>` and `convert-spec` retire a spec and keep its folder where it is; retire lists the links to fix by hand. `split-steps <slug>` writes the spec's steps.

**What happens**

- `crav1_2/spec_lifecycle.py` folds `slice.parked`, `slice.resumed` and `slice.retired` into a slice `state` of `active`, `parked` or `retired`. `is_active(state, slug)` is the one helper every reader asks. A slice with no lifecycle event is active and its record gains no key. A retired spec stays retired; a resume brings back a parked spec only.
- `spec park|resume|retire <slug> [why "..."] [yes]` (words `park-spec`, `resume-spec`, `retire-spec`): one preview, one yes, one event and no file. Retire lists the Markdown links in other specs and SoT notes that point into the spec folder ("links to fix") and edits none. Resume lists the notes marked `waiting_for` the spec (`note.marked`, alpha.29) and its ending offers them to `link-notes` with their `note-<id>` words; none is folded in without a card.
- Readers: `ready.md` skips a parked or retired spec; `features.md` leads its State cell with the state and sorts parked specs after the active ones, retired ones last; `status.md` says `State: parked since <date>` or `State: retired on <date>, merged into <slug>` under the reminder, and `Merged from: <slug>` on a merge target; `ready_check.evaluate` answers `parked` or `retired`, names `resume-spec` for a parked spec and reads no spec file; `build`, `verify` and `link-notes` refuse a parked spec and name `resume-spec`, and link-notes leaves parked and retired specs out of the sort.
- `spec merge <from> into <to> [why "..."] [yes]` (word `merge-specs`) appends `slice.retired` with `how` merged and `into` the target slice. The merged spec's events and files are untouched; the links that still point at it are listed.
- `spec convert <slug> [yes]` (word `convert-spec`) turns a 2.0 spec into one SoT note through the add-to-sot capture path (`from-document`), one passage per filled line of its sections (`<Section>: <line>`, passage links dropped), then appends `slice.retired` with `how` converted and the note id (C051).
- `spec split-steps <slug> [yes]` (word `split-steps`, `crav1_2/spec_steps.py`, A2 D8) reads `{"steps": [{"id"?, "outcome", "from"?}]}` and shows one card. On yes it writes the `## Steps` section through the guarded spec write: `- S1: <outcome>` lines, a kept id keeps its number, a split or merged step names its sources (`(from S2)`), and a new step takes the next number after the highest the section has held (kept in an owned comment), so an id never moves. Only owned (`crav1-2:item`) lines change, so every other line stays byte for byte; a spec with no Steps section gets one before Constraints with an owned heading. `spec_steps.steps` is the parser a plan groups its tasks by (alpha.36). The shape follows `build split`.
- `spec from-notes [<notes>|all-unread] [repos <name>...]` (word `from-notes`, `crav1_2/spec_from_notes.py`): with no stdin, one packet of the named notes' passages (or every note no spec has read or was written from) and a short map of each named repo from the client repo record (top-level names, README lines). A checkout the words do not name is never read (C016). With `{"proposal": ...}` the engine checks the skill's proposal (every input labelled intent or context, feature slugs, `v0` or `later`, the passages each comes from, its repos, `code` of `done`, `partial` or `not-in-code`, the bulk assumptions, a `question` only on a mushy slug) and shows one card for the whole bundle (decision 2; C011, C013, C018). With `yes` it writes one worker packet per v0 slug that has no spec and no open question, in one session run, and the system notes landscape page once through `system_notes.write_system_page` (C014). `spec from-notes land <run>` checks each worker's five-field handover with `handover.check` and writes each spec through `spec_new` (`render_spec` now takes passage refs of several notes) with every line linked to its source passages, plus `slice.created` and a `note.marked` `used_by` per source note (C015). A bad handover writes nothing for its slug and the others land; a slug that already has a spec is skipped. The ending reports what is left.
- Words table: `from-notes`, `park-spec`, `resume-spec`, `retire-spec`, `merge-specs`, `convert-spec` and `split-steps` are built (2.0.0-alpha.32). The spec skill lists them; `references/from-notes.md` and `references/lifecycle.md` are new. The spec skill's one-line description names them.

**What stays**

- The event log, `v` 1, the project folder and the content root. Nothing is deleted or moved: there is no `retired/` folder and no pointer line. `new-spec`, `link-notes` and `add-scenarios` work as before on active specs.
- 1.x: its skills and scripts are unchanged.

**Compatibility**

- Three new event types, placeholders for A2 D9: `slice.parked` (`slice`, optional `why`), `slice.resumed` (`slice`) and `slice.retired` (`slice`, `how` of `retired`, `merged` or `converted`, optional `into`: a slice, required when merged; `note`: a note id, required when converted; `why`). No changed field and no `v` bump: an alpha.31 reader skips the three types with its one warning and sees every spec as active. `append` takes them.
- Existing types gain new writers, no new field: `from-notes land` appends `slice.created` and `note.marked` (`used_by`, `spec <slug>`); `convert-spec` appends the capture events of one `note.added`.
- The spec template gains `## Steps` (a comment, no placeholder line) before `## Constraints`; a spec written before it gets the section from `split-steps`.
- `ready_check.evaluate` returns `result` `parked` or `retired` for such a spec, with empty task lists.
- The session files gain the `from-notes` flow (`payload.flow`); the system notes gain `landscape.md`.

**Tests**

- New: `test_spec_lifecycle.py` (`test_park_resume_retire_fold_to_state`, `test_merged_requires_into`, `test_converted_requires_note`, `test_old_log_without_lifecycle_events_is_all_active`, `test_lifecycle_before_created_keeps_its_state`, `test_parked_spec_skipped_by_views_and_ready_check`, `test_resume_brings_it_back`, `test_resume_lists_waiting_notes`, `test_retire_lists_links_to_fix_and_deletes_nothing`, `test_merge_specs_records_into_and_keeps_both_histories`, `test_convert_spec_writes_one_note`, `test_split_steps_writes_steps_a_plan_can_group_by`, `test_split_steps_keeps_other_lines`) and `test_from_notes.py` (`test_bundle_becomes_several_specs_with_one_card`, `test_bad_handover_skips_only_that_spec`, `test_unnamed_checkout_never_read`, `test_rerun_skips_existing_specs`), with the workers replayed from `from_notes_fixtures/bundle.json`.
- Updated: `test_event_types.py` (the three samples), `test_words_table.py` (the seven words and the two references), and the version asserts in `test_install.py`, `test_cli.py` and `test_stamp.py`.

## 2.0.0-alpha.31 (2026-12-22)

Specs I: `/crav1-2-spec new-spec`, `link-notes` and `add-scenarios`. A spec can start from one sentence and take information from the Source of Truth, and the kit writes only 2.0 specs. `new-spec` captures its starting sentence and the answers as one SoT note, so spec lines link to it (owner decision 2026-12-21, point 8; A2 D6).

What changes for you: start a spec with `/crav1-2-spec new-spec <slug>`: the skill restates your sentence, proposes the smallest spec and asks at most 7 questions in one turn, and after one yes the note and the spec are written. `link-notes` takes the slug as before, or none: then the unread notes are sorted onto your 2.0 specs with one card. Open questions show on each spec's generated `status.md`, never in `spec.md`. A 1.x spec folder is refused by `link-notes` and `add-scenarios`. The status page and `new-spec` carry the reminder "A feature is the capability the product gains, and a spec is the document that describes it."

**What happens**

- `spec new-spec <slug> [yes]` (`crav1_2/spec_new.py`, new top-level engine word `spec`) reads `sentence`, `answers` (at most 7 `{question, answer}`), `sections` (each line with `from`: 0 the sentence, n the nth answer) and optional `title` and `who`. It refuses an 8th question, a bad slug and a slug that already has a spec. Without `yes` it prints the note and the spec it would write. With `yes` it captures the sentence and the answers as one note through the add-to-sot capture path (`from-session`, kind `session`; `p-001` is the sentence, each answer the next passage with its question as `answers`), appends `slice.created` when the slug has none, writes `crav1/specs/<slug>/spec.md` from the template with each filled line linked to its passage (`../../sot/<note>/note.md#p-NNN`), prints the reminder once, and offers `/crav1-2-ship new-branch <slug>` without running it.
- `paths.guarded_spec_create(repo, slug, text)` is the one writer that creates a spec: a missing `spec.md` in a missing or empty spec folder (one holding only generated views counts as empty), with the template's status line and no 1.x mark. `guarded_write` still refuses to create a `spec.md`.
- A 2.0 spec is told from a 1.x folder once, by `spec_new.is_2_0_spec(repo, slug)`: a `slice.created` names the slug and the spec keeps `spec_views.STATUS_LINK`.
- The reminder (`words.REMINDER`) is the first line under the title of every generated `status.md`, the branch-state report (C036), and prints once when `new-spec` starts a spec. It is never written into the spec, the plan or outside text; `review plain` refuses it.
- `crav1/views/features.md` (FD2) is a generated, committed dashboard: one row per 2.0 spec with the feature in one line, the slug, links to the spec and its status page, and its state from the fold. It is in `generated.SOT_VIEWS` and `sot_bodies`, linked from the SoT index when views are on; `view_state` reads the 2.0 specs and the hand-edit base reuses them.
- `link-notes` (engine `link-to-spec`) writes only into a 2.0 spec; a 1.x folder is refused with a plain reason. The 1.x-only splicers (`insert_under_question`, `insert_waits`, `answered_block`, `see_also_line`, `waits_line`) and the 1.x file path in `_effects` are gone. `open-question` and `ask-owner` append `question.opened` (shown on the status page); the tasks the question holds stay in the decision, and no Waits line is written into `tasks.md`. A see-also appends a by-id `answer.matched`. The answers card reads the spec's open questions that a passage matched, and `close-all` or `pick-some` append `question.answered` with the cited fact; no `Answered:` line and no decision.
- With no slug (decision 2), `finder_input.build_sort` hands the finder every 2.0 spec; the gap-finder agent returns `spec` per item (its contract changes: `spec`, and `null` when no spec fits). One card (`accept-all`, `pick-some`, `skip`) covers the whole sort. An item no spec fits is listed in `for_new_spec`, written nowhere, and the ending offers `new-spec`. A note is marked read against every 2.0 spec it was compared with, except a spec with a matched answer still waiting, so a rerun reads only unread notes. `park` and `resume` keep working.
- `add-scenarios <slug>` (engine `scenarios`) refuses a 1.x spec through `is_2_0_spec`; its option words come from the words table.
- Words table: `new-spec` is built (engine `spec new-spec <slug>`), which switches on the verify fix offer alpha.27 gated on the table (a Specify bug names `/crav1-2-spec new-spec`); `link-notes` takes `[<slug>]`. The spec skill's decision tree names the three words; `references/new-spec.md` is new and `link-notes.md` folds in the old `read.md` and `cards.md`.

**What stays**

- The event log, `v` 1, the project folder and the content root. The item lines link-notes writes (`crav1-2:item`, one origin tag, `Full source:`), the gap cards, the assumption card and the session files.
- 1.x: its skills and scripts are unchanged.

**Compatibility**

- No new event type and no changed field. `link-to-spec` now also appends `question.opened`, `question.answered` and by-id `answer.matched`, and no longer `item.linked` for an open question, an `Answered:` line, a See also line or a Waits line. A `decision.recorded` from `open-question` or `ask-owner` affects only the tasks the question holds, and none is written when it holds none. `new-spec` appends `note.added` and `slice.created`.
- A spec is created only by `new-spec`. `link-notes` and `add-scenarios` refuse a spec folder with no `slice.created` or no status line; text-form `answer.matched` rows of a 1.x spec are no longer read.
- The `link-to-spec` reply gains `for_new_spec`; the finder input in the sort has `"mode": "sort"` and `specs`.
- The SoT index links eight views when views are on (`features.md` added).

**Tests**

- New: `test_spec_new.py` (`test_one_sentence_writes_spec_with_at_most_7_questions`, `test_eight_questions_refused`, `test_sentence_and_answers_are_one_sot_note`, `test_spec_lines_link_to_note_passages`, `test_existing_slug_refused`, `test_offers_new_branch_without_running_it`), `test_features_view.py` (`test_features_lists_each_2_0_spec`, `test_reminder_on_status_page_once`, `test_reminder_printed_at_spec_start`, `test_reminder_absent_from_spec_and_outside_text`), `test_link.py` (`test_link_notes_refuses_1x_spec_folder`, `Sort::test_three_notes_sorted_onto_two_specs_with_one_card`, `test_question_becomes_event_not_spec_line`, `Sort::test_item_without_spec_is_left_for_new_spec`), `test_alpha6.py::Scenarios::test_add_scenarios_refuses_1x_spec`, `test_words_table.py::WordsTableTest::test_spec_skill_words_in_table`.
- Updated: the `test_link.py` fixtures are a 2.0 spec with open questions as events (`support.make_2_0_spec`, `support.open_question`); `test_alpha5.py`, `test_alpha6.py` and `test_gwt.py` use 2.0 spec fixtures; `test_verify_fix.py` (the Specify offer), `test_words_table.py` (new-spec built), `test_sot_views.py` and `test_starter_apply.py` (eight index links); the version asserts in `test_install.py`, `test_cli.py` and `test_stamp.py`.

## 2.0.0-alpha.30 (2026-12-22)

Environment capture and release lines (A11 D9). `/crav1-2-add-to-sot read-environment` lists the environments the hosts show, names only, with the production guard on every name; `/crav1-2-add-to-sot map-cicd` reads the pipeline files and records which branch each pipeline takes to which environment. The release pull request now takes its pair from those lines, and a merge reads the runs of the pipelines on the branch it merged into (owner decision 2026-12-21, point 9). The live reads (alpha.41) build on the marks and the guard.

What changes for you: run `map-cicd` once in a repo before `release-pr`; without promotion lines, `release-pr` says so and names it (or name both branches). After `merge-pr`, the ending lists the latest run of each mapped pipeline on the base branch, and a failed run names `/crav1-2-build fix-bug <spec> "<what fails>" seen-in-ci`. New: `/crav1-2-ship show-promotion <branch>`, read-only. The 1.x promotion file is no longer read.

**What happens**

- The production guard (`crav1_2/env.py`, engine word `env guard <name>...`, read-only): a name is split into whole-word tokens on `-`, `_`, `.`, `/` and spaces; `prod`, `production`, `prd` and `live` mark production, and prod wins (`test-prod` is production, `product-api` is not). `guarded_read(name, read)` is the one door for a data read of one environment: a production name stops it before the read starts.
- `env read [repo <name>] [yes]` (read-environment): reads through `host_read.run_read_only` only (argument lists, no shell, the host timeouts), each read asking for names alone: the signed-in Azure subscription (`az account show --query name`) and its resource groups (`az group list --query [].name`), and the repo host's environments (Azure DevOps through `az devops invoke` GET on `distributedtask/environments`, GitHub through `gh api graphql`). The guard runs on every name as it arrives; a production environment is marked and nothing past its name is read. With `yes`, one `env.marked` per environment whose mark is new or changed, with the GitHub `login` when one is signed in. A CLI that is missing or signed out is said per host; with nothing read, nothing is written. `CRAV1_NO_HOST_LOOKUP` starts nothing.
- The read-only list gains `az account show` and `az group list` (list and show forms only). A secret store named as an `az` command word, `--area` or `--resource` (key vault, app settings, storage, secrets, variable groups, secure files, service connections, credentials, keys) is refused even under an allowed prefix.
- `env map [repo <name>] [yes]` (map-cicd, `crav1_2/pipeline_map.py`): a line parser, standard library only, reads `.github/workflows/*.yml|yaml`, the root `azure-pipelines*.yml|yaml`, and the files those name (a local reusable workflow, an Azure stage or job template, an `extends` template). For each job that deploys to an environment: the environment (plain or `name:`), the branches (the push or CI trigger, narrowed by a job or stage condition on a branch; tag triggers as `tag <pattern>`), and the stage order (dense rank of the `needs` / `dependsOn` depth; an Azure stage with no `dependsOn` waits for the one before it). A value through `${{ }}`, `$( )` or `$[ ]` is filled in only from a plain value the files pass (`with:`, template parameters, their declared default); anything else is kept as written and listed as unresolved, never guessed. With `yes`, one `promotion.lined` per new or changed pipeline, environment and branch; a rerun with nothing changed appends nothing. No host is read.
- `crav1/sot/environments.md` is a generated view (`generated.ENV_VIEW`), rendered from the fold once a mark or a line exists: environment, branch, pipeline, order, production (from the marks; `yes (by name)` or `not marked` without one) and last seen, then one line per unresolved value. `env read` and `env map` rebuild it whether views are on or not.
- `release-pr` (`ship release`) takes its pair from the folded `promotion.lined` events of the repo (`repo` from the client repo record; none for the kit's own repo), with the same rank rule: the branch of the environment just below the last is released into the last one's branch. Environments rank by name through the guard's tokens (dev, test, stage/uat/qa, pre-prod, prod) when every name says a step, else by the stage order. Patterns, tag lines and unresolved values are never a pair. No lines: it says to map the pipelines first and names `map-cicd`; no single pair: the one plain question, as before.
- `ship promotion <branch>` (show-promotion, C130), read-only: per environment, whether its branch has the branch's head commit, production from the marks, and the latest run of its pipeline (`ci-status branch`). Unresolved lines are listed; with no lines it names `map-cicd`.
- The pipeline-run check after a merge (C117, C118, point 9): after `ship merge ... yes`, and after recording a merge made on the host, the runs on the base branch for the pipelines mapped to it are read through `ci-status branch`. A run matches a pipeline by the workflow `name:` or path, the file stem, or (for the default `azure-pipelines.yml`) the repo name. The ending gets one line per pipeline; a failed or cancelled run makes the ending name `/crav1-2-build fix-bug <spec> "<what fails>" seen-in-ci`. Nothing is posted.
- Words table first: `read-environment` and `map-cicd` (add-to-sot) and `show-promotion` (ship), built in 2.0.0-alpha.30. New references: `crav1-2-add-to-sot/references/read-environment.md` and `map-cicd.md`, and `crav1-2-ship/references/release.md`, which takes the release text out of `pr.md` and holds `show-promotion`.

**What stays**

- The event log, `v` 1, the project folder and the content root. Every other ship word, the merge rules (merge commit only, every check green) and the release body.
- `names.LEGACY_1X_PROMOTION` stays, named only in `names.py`, for `move-from-1x` (alpha.43). `paths.PROMOTION` is gone.
- 1.x: its skills and scripts are unchanged.

**Compatibility**

- Two new event types, placeholders, written only by their engine words (`append` refuses them): `env.marked` (`env` R, `host` R: `azure`, `azure-devops` or `github`, `kind` R: `subscription`, `resource-group` or `environment`, `production` R: true or false, `source` R, `login` O), written by `env read yes`; and `promotion.lined` (`pipeline` R: a repo-relative YAML path, `repo` O, `env` R, `branch` R: a branch, a pattern or a value as written, `order` R: 1 or more, `source` O, `unresolved` O: `env`, `branch` or both), written by `env map yes`. New fold state keys `envs` and `promotion`. `v` stays 1; an alpha.29 reader skips the two types with its one warning and reads the rest.
- `release-pr` no longer reads the 1.x promotion file: a project with only that file gets "map the pipelines first" until `map-cicd` has run (or names both branches).
- `ship merge` endings may now start with the pipeline-run lines; with no pipeline mapped to the base, the ending is unchanged.
- `READ_ONLY` gains two `az` prefixes; secret-store reads are refused where they were not checked before.

**Tests**

- New: `test_env_guard.py` (`test_prod_token_stops_before_data_read`, `test_whole_word_only`, `test_prod_wins_over_test`, the command line), `test_env_read.py` (`test_replayed_read_writes_marks`, `test_resource_group_named_prod_stops_before_data_read`, `test_secret_reads_refused_by_allow_list`, `test_signed_out_says_so_and_writes_nothing`, host reads off; both setups), `test_env_map.py` (`test_pipeline_with_two_environments_writes_two_lines`, `test_environments_md_shows_them`, `test_unresolved_template_listed_not_guessed`, `test_rerun_writes_nothing_new`, refusals, the parser; both setups), `test_ship_release.py` (`test_release_pr_previews_pair_from_view`, `test_show_promotion_says_where_the_branch_stands`, `RankRule`, `test_no_promotion_md_read_outside_import`), `test_ship_pr.py` (`test_merge_reports_pipeline_runs`, `test_failed_run_names_fix_bug`; both hosts and both setups).
- New host fixtures: `azure-group-list.json`, `azure-account-show.json`, `azure-account-show-signed-out.json`, `azure-devops-environments.json`, `github-environments.json`, `github-run-list.json`, `azure-pipeline-runs.json`.
- Updated: `test_ship_release.py` builds its lines from `promotion.lined` events in all four classes; `test_content_root.py` (no `paths.PROMOTION`); `test_event_types.py` samples for the two types; `test_words_table.py` and `test_ship_skill.py` (the new word and reference); the version asserts in `test_install.py`, `test_cli.py` and `test_stamp.py`.

## 2.0.0-alpha.29 (2026-12-21)

Capture: `/crav1-2-add-to-sot` as settled in Area 1. Every later skill reads into the Source of Truth one way. Captured originals stay flat, secret-redacted text copies beside `note.md` in `crav1/sot/<YYYY-MM-DD-slug>/`; there is no `originals/` folder and no binary in git.

What changes for you: you may leave the word out. The script picks it from the input and says so; when the input does not plainly show one, the words card appears once. New words: `from-pr <pr>` (a pull request, read-only on the host), `pick-word [<source>]` (the pick alone, writes nothing) and `system-picture` (the system picture page). Phone numbers and mail addresses are now removed from captures by default; `settings data-policy off` keeps them.

**What happens**

- The word pick (decision 30): `intake.pick_word(source, payload)` returns the word the input plainly shows and why: an `.eml` file or mail headers `from-mail`, timestamped speaker lines `from-chat`, meeting notes or a transcript `from-meeting`, this session `from-session`, a document file type `from-document`, one sentence `add-fact`, a GitHub or Azure DevOps pull request URL or number `from-pr`, a repo folder `import-repo`. Every signal must agree. `add-to-sot` with no word runs the pick: a capture word goes on and the preview and the ending say `Captured as from-mail (picked from the input).`; `from-pr` and `import-repo` name their own command; otherwise `card_text` is the words card, once, and nothing is written. The JSON object on stdin is optional when no word is given. `add-to-sot pick-word` exposes the pick read-only.
- `from-pr <pr>` (`crav1_2/pr_capture.py`) reads one pull request through `host_read`'s allow-listed reads only: `gh api graphql` on GitHub, `az devops invoke` with `--http-method GET` on Azure DevOps (the pull request, then its threads). The description becomes `document` passages (one per paragraph) and each comment of the conversation and the review threads a `chat` passage (system comments left out); a flat text copy `pr-<number>.md` goes beside `note.md`. The pull request record and thread status stay events (A1 D9: no `pr` or `code-change` kind). An unreadable host writes nothing; `from-file <json>` reads a recorded result.
- import-changes keeps `fact` notes. When a disagreement is answered `spec`, the `source apply yes` ending names `/crav1-2-build fix-item <slug>` for the code; the nomination events come in 2.0.0-alpha.37.
- Asked questions (placeholders, A1 D15, decision 41): the extractor marks a question addressed to the user with `"asked": true`; the engine writes `asked.opened` (note and passage) and the SoT index lists open ones under "Asked of you". `asked.closed` closes one as answered or skipped.
- Contradictions: a passage the extractor marks `"contradicts": "<note id>#p-NNN"` opens exactly one `question.opened` that names both passages and quotes both, with a recommendation, following `source_apply`'s one question per disagreement. A target that is not in the SoT is refused.
- The data policy (decision 6), on by default: phone and mail detection moves from `starter_scan` into `redact.personal_spans` (the starter reads it from there and keeps its own answers). add-to-sot replaces each phone number and mail address with `[redacted: personal data]` in the title, the quotes, the know blocks and the copies, and keeps names; an example-domain address stays. Every capture ending carries one line while the policy is on: that it is on, what it removed, and `settings data-policy off`. The new shared settings key `data_policy` (`on`/`off`, default `on`) is set with `settings data-policy on|off [yes]` (preview, then the yes).
- Note marks become events (decision 7): the capture payload's `marks` (`used_by`, `later_for`, `waiting_for`, each with a value) are `note.marked` events, shown on the note page as `Used by:`, `Later for:`, `Waiting for:` lines. A mark is never a note field.
- One system-notes writer (A1 D11, A2 D5): `crav1_2/system_notes.py`'s `write_system_page(repo, name, body)` refuses any path outside `names.SYSTEM_DIR` (the 1.x system folder and a root SoT folder included) and keeps a hand-written `## Confirmed` section. `add-to-sot system-picture` takes a JSON picture (components, links, an optional Mermaid block), writes `crav1/sot/system/picture.md` and appends one note pointing at it; `dry-run` writes nothing. The generated `repos.md` (view refresh and the starter) and design go-ahead's system pages go through the same writer; go-ahead keeps its rules.
- Words table: `from-pr`, `pick-word` and `system-picture` rows (built in 2.0.0-alpha.29); the help list and the add-to-sot skill list them.

**What stays**

- The note kinds (`schema.KINDS`): mail, chat, meeting, session, document, fact. No `code-change` or `pr` kind.
- The event log, `v` 1, the project folder and the content root. Secret redaction, the IP address rule and the starter's own personal-data answers.
- 1.x: its skills and scripts are unchanged.

**Compatibility**

- Three new event types, placeholders: `asked.opened` (`asked` id R, `text` R, `who` R, `note` O, `passage` O), `asked.closed` (`asked` R, `how` R: `answered` or `skipped`) and `note.marked` (`note` R, `mark` R: `used_by`, `later_for` or `waiting_for`, `value` R). New id kind `asked` (handle `AQ`); `asked.opened` creates it. `v` stays 1; an alpha.28 reader skips the three types with its one warning and reads the rest.
- `question.opened` has a new writer: add-to-sot, for a contradiction. Its shape is unchanged.
- New passage fields in the capture payload, never stored on the passage: `asked` and `contradicts`. New payload field: `marks`. `note.added` is unchanged.
- One new settings key, `data_policy` (shared, `on`/`off`, default `on`); a local settings file may not set it. With the default, captures that held phone numbers or mail addresses now store `[redacted: personal data]` in their place.
- `add-to-sot` with no word no longer refuses: it picks the word or prints the words card (exit 0).

**Tests**

- New: `test_add_show.py::WordPick` (`test_mail_with_no_word_is_from_mail`, `test_url_is_from_pr`, `test_unclear_input_shows_one_card`), `test_add_show.py::Contradiction` (`test_contradicting_quote_opens_one_question`, `test_note_marks_are_events`), `test_from_pr.py` (`test_from_pr_uses_existing_kinds`, `test_no_code_change_or_pr_kind`, the Azure DevOps GET reads, an unreadable host, a recording), `test_asked_events.py` (`test_question_to_user_becomes_asked_opened`, `test_asked_shows_in_index`, `test_asked_closed_answered_or_skipped`, the wiring), `test_data_policy.py` (`test_mobile_number_in_chat_redacted_by_default`, `test_policy_off_keeps_numbers`, `test_ending_says_how_to_turn_off`, the shared shapes), `test_system_notes.py` (`test_writes_only_under_sot_system`, `test_refuses_docs_system_and_root_sot`, `test_confirmed_section_kept`, `test_scratch_content_root_honoured`, the callers), `test_import_source_changes.py::PreviewAndYes::test_spec_answer_names_the_build_fix_word`.
- New host fixtures: `github-pr-capture.json` and `azure-pr-capture.json`.
- Updated: `test_add_show.py::Capture::test_missing_word_stops_and_lists_the_words` (the card once, exit 0), `test_event_types.py` samples for the three types, and the version asserts in `test_install.py`, `test_cli.py` and `test_stamp.py`.

## 2.0.0-alpha.28 (2026-12-21)

Words II and the shipping rules. The five skills that alpha.27 left with their old words take their final names, `/crav1-2-commit` arrives, and every commit, push, pull request, merge and posted text follows the shipping rules before any new skill pushes anything.

What changes for you: type the new words. Build: `build-task`, `build-branch`, `launch-build`, `launch-result`, and `fix-item` and `fix-bug` (moved from verify; `fix-bug` takes `seen-in-ci`, `seen-in-verify`, `seen-in-report`, `seen-in-production`). Verify: `verify-tasks` (or a bare slug). Ship: `new-branch` (`from-branch <name>`), `catch-up`, `open-pr`, `merge-pr` (`keep-branch`, `merge-anyway`, `on-branch`, `for-release`, `pr <n>`), `tidy-up`, `release-pr`. Review-pr: `review-pr`, `re-review` (`full-review`), `pr-status`, `answer-threads`. Design: `decide-question`, `park-topic`, `end-session` (with `current-status` and `go-ahead`). Commits and pushes are `/crav1-2-commit` and `/crav1-2-commit and-push`; ship no longer offers them. Run `python v2/install.py` again for the new folder.

**What happens**

- Words (`words.py`): every row is final; the alpha.27 `final` exemption is gone. Each skill word records the engine call it runs; the engine sub-words stay (`ship branch`, `ship pr`, `ship merge`, `verify fix`, `verify bug`, `design decide`, `design park`...). `ONE_X` maps the 1.x commands to the final words (`/crav1-finalize-commit` to `/crav1-2-commit`, `/crav1-fix-bug` to build `fix-bug`, `/crav1-pr-status` to review-pr `pr-status`). Every engine ending names the new words (`ship_git.command_for`, `review.ending`).
- `/crav1-2-commit` (new skill, `crav1-2-commit/references/commit.md` moved from ship) and the new engine word `commit [<slug>] files <path>... message "<text>" [item <id>] [tasks <task>...] [handover-file <path>] [and-push]`, routed to `ship_git.commit_word` and `push_word`. The slug is optional: said, or given by a `feat/`, `spec/` or `fix/` branch of a recorded spec, it brings the spec context (the `Work item: <id>` line of the spec's `work-item.md`, and the task names); with none it is a plain commit on any work branch. The preview names the `commit_style` from the settings. `main`, `master`, `develop`, the default branch and `release/*` stay refused with the branch named (point 11); a commit naming tasks on `spec/<slug>` is refused (A8 D11). The build task agent commits with the new word.
- Automatic catch-up before every push: `push_word` runs the catch-up first instead of refusing a remote that moved. The catch-up merges the remote's copy of the branch, then the base recorded on its `branch.created` (the default branch when there is no record). The event log merges by its union rule (settled by git from the three sides when the attribute is missing); a conflict only in generated views is rebuilt from the merged log (`view_run.write_views`, rebuilt after merge) and the merge committed; any other conflict stops with the files listed and the merge left for the user, and nothing is pushed. A dirty tree is still refused; only the kit's own logs may hold uncommitted lines. The design go-ahead ending names this one push path instead of a raw `git push`.
- Merge rules (`ship merge`): `pr <n>` picks the pull request; with one open it is named, with two or more they are listed and the user is asked, before any host call. The source branch is kept with `keep-branch` or while another open pull request goes into it (`host_write.prs_into`, then `delete_branch=False`); a list that cannot be read keeps it. A pull request merged or closed on the host is recorded as `pr.merged` or `pr.closed` with the login, not refused. A changes-needed in a reviewer's latest `review.posted` (read per user through `repo.by_user`) blocks until `merge-anyway`, with its own yes. `on-branch` and `for-release` are accepted. The merge ticks the merged branch's tasks, with finished but unticked tasks as the safety net (point 6). A failing check names `/crav1-2-build fix-bug <slug> "<what fails>" seen-in-ci`.
- The pull request body (`ship pr`): the engine builds it in plain words, "About this feature" (the skill's few lines from `body-file`, now optional, or the title) and "What changes" (the plain labels of the branch's built tasks). No task handles, no `Verified:` line. A task that failed or stopped stays out of the body; the pull request still opens as a normal one, never a draft, and `Told:` lines give the user suggestions. Another person's open pull request is never rewritten. `ship_release.body()` drops the task handles and the kit wording.
- One posted-text check, `review plain` (text on stdin; `review_post.plain_problems` and `check_plain`), used by `ship pr` (title and body), `ship release`, `review post` and the drafted replies. It refuses the hyphenated words and skill names of the words table, `spec`, `SoT`, `handover` and `slice`, task handles such as `T3`, ids such as `task_...`, and the kit paths built from `names`. Plain English compounds (catch-up, go-ahead, tidy-up, current-status) and single-word skill names that are ordinary words stay allowed.

**What stays**

- The event log, `v` 1, the project folder and the content root. The engine sub-words and their arguments, apart from those named above.
- The owner decisions: point 6, the `merge-pr` tick stays as the safety net (ticking at verify and the shared close-check come in alpha.38); point 11, direct commits on `main`, `master` and `develop` stay refused.
- 1.x: its skills and scripts are unchanged.

**Compatibility**

- `pr.closed` now has a writer: `ship merge` on a pull request closed on the host (`reason`, `seen: host`, `login`). Its shape is unchanged.
- `verify bug` takes the new `seen` value `ci` (and the option words `seen-in-<where>`); its question offers four places.
- `pr.merged` is also written for a pull request merged on the host, with the host's merge commit; `task.ticked` and `claim.released` are appended by the merge. No new event type and no new field.
- `ship commit` and `ship push` are gone; the engine word is `commit` (`and-push`). `ship pr` no longer requires `body-file`, and a body with kit words is refused.

**Tests**

- New: `test_commit_skill.py` (`test_commit_without_spec_on_feature_branch`, `test_commit_refused_on_main_master_develop`, `test_task_commit_refused_on_spec_branch`, `test_commit_style_from_settings`, `test_ship_offers_no_commit_or_push`, and-push), `test_auto_catch_up.py` (`test_push_with_remote_ahead_catches_up_and_pushes`, `test_conflicted_ready_view_is_rebuilt`, `test_real_conflict_in_src_stops_with_file_listed`, `test_catch_up_merges_recorded_base`, a union-merged log, a dirty tree), `test_merge_rules.py` (`test_merge_with_two_open_prs_asks`, `test_keep_branch_when_shared_base`, `test_host_merged_pr_is_recorded`, `test_changes_needed_by_one_reviewer_blocks`, host-closed, the tick, the fix-bug ending), `test_posted_text.py` (`test_body_with_T3_or_specs_path_is_refused`, `test_plain_body_passes`, `test_review_post_runs_the_check`, `test_failed_task_still_opens_normal_pr_and_tells_user`).
- New host fixtures: `github-pr-host-merged.json` (merged and closed on the host) and `github-pr-list-base.json` (a branch that is the base of another open pull request).
- `test_words_table.py` drops the exemption and counts 12 folders; the build, verify, ship, review and design skill tests, `test_ship_git.py`, `test_ship_pr.py`, `test_ship_release.py` and the ending asserts read the final words.

## 2.0.0-alpha.27 (2026-12-21)

Words I: the words table, the roster skeleton and 2.0 endings. Every word already built moves into its final skill under its final hyphenated name. The words come from one table, `crav1_2/words.py`, and the final roster exists as 11 skill folders before any new behaviour lands; `/crav1-2-commit` arrives in 2.0.0-alpha.28 and `/crav1-2-review` in 2.0.0-alpha.33. No renamed 1.x skill ships in 2.0.0.

What changes for you: type the new words. `/crav1-2-starter` is `/crav1-2-add-to-sot import-repo`, `/crav1-2-import-source-changes` is `/crav1-2-add-to-sot import-changes`, `/crav1-2-link-to-spec` is `/crav1-2-spec link-notes`, `/crav1-2-scenarios` is `/crav1-2-spec add-scenarios`, `/crav1-2-ready-check` is `/crav1-2-walk ready-check`, `/crav1-2-flow-plan` is `/crav1-2-walk look-ahead`, `/crav1-2-ship tasks` is `/crav1-2-walk edit-task`, `/crav1-2-show-sot` is `/crav1-2-what-do-we-know` (`show-sot`, `show-facts`, `show-decisions`, `show-assumptions`, `known-about <topic>`), and `/crav1-2-todo` is `/crav1-2-misc` (`add-todo`, `list-todos`, `show-reminders`, `close-todo`, `reopen-todo`, `set-reminder`, `move-todo`, `sweep-done`, `pickup-todos`, `convert-todos`, with `team-list` and `personal-list`). The add-to-sot capture words are `from-mail`, `from-chat`, `from-meeting`, `from-session`, `from-document` and `add-fact`; the single words of earlier alphas are refused, and `from-sources` is gone. Run `python v2/install.py` again: it removes the retired skill folders.

**What happens**

- The words table (`words.py`): the 13 final skills (add-to-sot, spec, walk, design, build, verify, ship, commit, review, review-pr, what-do-we-know, help, misc) and one row per word with its option words, a one-line description, the engine call, `built` (the alpha that built it, or None) and `final` (False only for build, verify, ship, review-pr and design, which alpha.28 renames). Skill names are bare; commands are built through `names.command`. It carries the 1.x-to-2.0 map (`ONE_X`, for example `/crav1-tasks-ready-to-build` to walk `ready-check`), the built-to-final map (from `names.FOLDS`, for example starter to add-to-sot `import-repo`), and `REMINDER`, the sentence alpha.31 starts to use.
- `cards.no_word_card(skill)` renders a skill's built words from the table. The new read-only engine word `words` gives `words list`, `words card <skill>` and `words run-next <skill> <word> [words]`; it needs no project, prints no stamp line, scans no hand edits and rebuilds no view. Every skill run with no word prints its card; the help skill shows the `words list` text.
- Folds: the starter and the source import become reference trees under `crav1-2-add-to-sot/references/` (`import-repo-*.md`, `import-changes-*.md`); new folders `crav1-2-spec`, `crav1-2-walk`, `crav1-2-what-do-we-know` and `crav1-2-misc` hold the moved text. The eight retired folders are gone. The engines are unchanged by the folds.
- Install: `install.py` removes the files that the previous install record lists in a kit-prefixed skill folder the kit no longer ships, then the folders left empty; a file changed since the install stays and is reported under `retired_kept`, and a dry run lists them under `retired`. Nothing else is removed.
- `verify bug` gates its spec ending on the table (`spec new-spec`, built in alpha.31), not on a folder.
- add-to-sot: `add_to_sot` takes the capture words and records the note kind each names, so notes and events are unchanged. `from-sources` retires (A1 D10): its word, reference and engine branch are gone. `ending._ONE_X` is keyed by the new words.
- Endings: every `Run next:` that named a 1.x command or a folded skill now comes from the table (`words.run_next`, `words.run_next_1x`, `words.command`). A 1.x step with no built 2.0 word names the final skill with the spec, for example `/crav1-2-spec <slug>` for tighten-spec and `/crav1-2-walk <slug>` for plan-from-spec. The add-to-sot follow-up names `/crav1-2-spec link-notes <slug>`; the ready check names `/crav1-2-spec link-notes`, `/crav1-2-build branch` or `/crav1-2-walk look-ahead`; the flow plan prints each flow step through the 1.x map. The flow YAML itself changes in alpha.34.
- Reads never write (A10 D4): `show-sot` and `show-state` are in `NO_REFRESH` and `NO_SCAN`, so with views on they write nothing.
- `names.RENAMES` gains one fold row per retired skill (old skill to final skill and word), and `swap-preview` lists them as folds beside the folders that exist.

**What stays**

- The event log and its line format, `v` 1, the project folder, the content root `crav1/`, and every event type and field.
- The note kinds (`mail`, `chat`, `meeting`, `session`, `document`, `fact`) in notes and passages; only the words that pick them changed.
- `names.LEGACY_1X_SOURCES` stays for the 1.x import.
- 1.x: its skills and scripts are unchanged.

**Compatibility**

- No event change: no new or changed event type or field; `v` stays 1. `note.captured` keeps `from_sources`, which add-to-sot now always writes as null.
- The skill folders and words are renamed as listed above; the old words are refused and nothing maps them.
- An install removes the retired folders (`crav1-2-starter`, `crav1-2-import-source-changes`, `crav1-2-link-to-spec`, `crav1-2-scenarios`, `crav1-2-ready-check`, `crav1-2-flow-plan`, `crav1-2-show-sot`, `crav1-2-todo`) that its previous install record names.

**Tests**

- `v2/tests/test_words_table.py`: every SKILL.md word is in the table and every built word is in its SKILL.md, words are two words joined by a hyphen (rows with `final` False skip this until alpha.28), words are unique per skill, the no-word card comes from the table, the help list is the table's, the shipped folders are the roster, endings name only built words, no engine string names a 1.x command, `show-sot` writes nothing with views on, and the reminder text is exact.
- `test_install.py` lists exactly 11 folders and gains `test_install_removes_retired_skill_folders`; `test_starter_skill.py`, `test_import_source_skill.py` and `test_starter_small.py` read the folded paths.
- The 1.x-string asserts in `test_ready_check.py`, `test_host_read.py`, `test_alpha5.py`, `test_alpha6.py`, `test_parts.py`, `test_flows.py`, `test_import_source_changes.py`, `test_link.py` and `test_add_show.py` name the 2.0 commands; the add-to-sot callers use the new words, and the from-sources test is replaced by one that the old words are refused.

## 2.0.0-alpha.26 (2026-12-21)

Folder shape II, machine state: the machine side of a project now sits in the project folder (Folder Decision 3). One settings file replaces the IP-list file, the client repo record and the starter's record move out of the Source of Truth, todos become script-owned JSONL, and every event names its user.

What changes for you: set `git config user.name` before you work, because an append without it is refused. A project from alpha.25 does three things once: run `python -m crav1_2 settings move yes` (it moves `.crav1-2/crav1-kit-settings.json` to `.crav1-2/settings.json`); move `crav1/sot/repos.json` to `.crav1-2/repos.json` and `crav1/sot/starter.json` to `.crav1-2/starter.json` by hand (there is no fallback read); and, if it has Markdown todos in `.crav1/todos.md` or `.crav1/todos.local.md`, run `/crav1-2-todo convert-todos` (engine word `todo convert`). `crav1/views/todos.md` is gone; `todo list` shows the todos.

**What happens**

- The envelope (`repo.py`, `schema.py`): `repo.append_events` refuses, before anything is written, when git has no `user.name` ("Refused: git has no user.name here. Set it with `git config user.name "Your Name"` and run again."). `schema.require_for` checks the filled line: a non-empty one-line `for`. Readers still load older lines with `for` null or left out. `ready_check.git_user` folds into `repo.git_user`, which `claims.me` uses.
- The host login: `pr.opened`, `pr.merged`, `pr.closed`, `claim.taken` and `claim.released` gain an optional `login`, the signed-in GitHub login (`host_read.signed_in`, the read-only `gh api graphql` viewer call), asked once per write in the code repo of the ship, build and claim words (`append_events(..., host_root=...)`). It is left out when no host is signed in, on Azure DevOps and when host reads are off. `review.posted.reviewer` stays as it is.
- `repo.by_user(events, user)` keeps one person's lines; a line with no `for` is nobody's. The gates that read another person's event go through it: the re-review base in `review pick` (the newest review must be the caller's own line as well as name them), the own-claim check in `claim take`, `claim release`, `build launch` and `build result` (`claims.taken_by`; an old claim.taken with no `for` still counts by its owner), and "started by" in `build next`.
- One settings file (`settings.py`): `.crav1-2/settings.json` (committed, sorted JSON) and the git-ignored `.crav1-2/settings.local.json`. Keys: `ip_allow`, `ip_redact`, `version_pin` (a kit version or null), `commit_style` (default `house`; alpha.28 reads it) and `chain` (`method` must be `merge`). An unknown key is refused by name; the local file takes only `commit_style`. The IP-list readers move from `redact.py` into `settings.py` (`parse`, `problem`, `read`, `load_ip_lists`); `ip-list`, the starter, add-to-sot and the import of source changes call it, and an `ip-list` write keeps the file's other keys.
- `settings move` previews the move; `settings move yes` reads `crav1-kit-settings.json` once, writes `settings.json`, checks it reads back the same lists, then removes the old file (`paths.guarded_settings_retire`). With only the old file present every reader stops with one line naming `settings move`; nothing reads it silently.
- The project folder's `.gitignore` adds `settings.local.json`, `todos.local.jsonl` and `glossary-list.md`; the alpha.25 text upgrades on the next write.
- Records: `paths.REPOS_JSON` is `.crav1-2/repos.json` and `STARTER_JSON` is `.crav1-2/starter.json`; the duplicate constants in `repos.py` and `starter_record.py` are gone and every caller names the new place. A new generated page, `crav1/sot/system/repos.md`, renders the repo record (one row per repo); it is rebuilt on every view run, after `repos remove` and after the starter's yes, a hand edit is read like any other generated view, and a project with no record has no page.
- Todos (`todos.py`): `.crav1-2/todos.jsonl` (team, committed) and `.crav1-2/todos.local.jsonl` (personal), one JSON object per change with the fields the Markdown mark carried, the newest line wins. `paths.guarded_todo_append` takes only those two files and only JSON object lines with an `id`; the `.crav1/` todo rules are gone, and nothing is written under `.crav1/`. The project folder's `.gitattributes` gains `todos.jsonl merge=union`, appended to an existing file.
- `todo convert` counts the items in the Markdown todo files; `todo convert yes` writes the JSONL to a temporary file and folds both forms, and only when they are identical appends the lines, reads them back, and removes the Markdown (`paths.guarded_todo_retire`). A mismatch changes nothing and says what differed; a second run finds nothing to do; it never commits. The skill word is `convert-todos`.
- The generated todos view goes: `render_todos`, `todo_parts` and `_todo_line`, its index link, `todos.md` in the generated views and the guard, and the hand-edit todo routes (only task lines are edited by hand). `import-1x` leaves `.crav1/todos.md` and `.crav1/todos.local.md` alone and writes no `todo.*` event.

**What stays**

- The event log and its line format, `v` 1, the project folder name, the content root `crav1/`, the skill names and command words, and 1.x (its skills and scripts are unchanged).
- The `todo.*` event types stay defined and folded, so older lines load; nothing new writes them.
- The 1.x endings `todo move` names stay; alpha.27 replaces them.

**Compatibility**

- No new event type; `v` stays 1.
- New optional field `login` (text) on `pr.opened`, `pr.merged`, `pr.closed`, `claim.taken` and `claim.released`. An older reader drops it with its one warning.
- `for` is required, non-empty and one line on every new event line; older lines with `for` null or left out still load.
- The settings file is renamed (`crav1-kit-settings.json` to `settings.json`), with the move word `settings move yes`; the old name is no longer a write path.
- The records moved: `crav1/sot/repos.json` and `crav1/sot/starter.json` are now `.crav1-2/repos.json` and `.crav1-2/starter.json`. There is no fallback read: an alpha.25 project moves the two files once by hand.
- There is no `crav1/views/todos.md`, and the SoT index no longer links it. Todos are `.crav1-2/todos.jsonl` and `.crav1-2/todos.local.jsonl`.

**Tests**

- Tests get a git identity at import (`support.py` points `GIT_CONFIG_GLOBAL` at a scratch file with person A); a repo's own `user.name` still wins.
- `v2/tests/test_envelope_user.py`: an append with no `user.name` writes nothing and names the fix, every event of a scratch flow has a `for`, an old line without `for` still loads, pr and claim events carry the replayed login, and `by_user` filters other users.
- `v2/tests/test_settings.py`: an unknown key is refused by name, `commit_style` defaults to house, the chain method must be merge, the local file takes only personal keys, and the move reads once and removes the old file only after an identical read-back.
- `v2/tests/test_todos_jsonl.py`: add, close and move round-trip through JSONL, a union merge of two real branches keeps both sides, the conversion removes the Markdown only after an identical read-back, a mismatch changes nothing, and the views hold no `todos.md`.
- `test_sot_views.py` gains `test_repos_view_is_generated_from_repos_json`; `test_ip_list.py`, `test_paths.py`, `test_content_root.py`, `test_import_1x.py`, `test_alpha6.py`, `test_hand_edits.py` and the starter tests follow the new paths.

## 2.0.0-alpha.25 (2026-12-21)

Folder shape I, the content root: every human-readable path the 2.0 engine reads or writes now sits in one visible folder at the project root, `crav1/`, instead of `docs/` and a root `sot/` (Folder Decisions 1 to 3). The machine side (the event log, sessions, settings) stays in the project folder.

What changes for you: the Source of Truth is `crav1/sot/`, the generated dashboards are `crav1/views/`, each spec has its folder in `crav1/specs/<slug>/`, and the design sandbox is `crav1/design/<topic>/`. A note's stored copies sit flat in the note's own folder beside the note; there is no `originals/` folder and no `MANIFEST.tsv` any more. Kit 2.0 has not been released, so nothing maps the old alpha paths: a project that ran an earlier alpha moves its folders once by hand (or starts again), and 2.0.0 carries no legacy path mapping.

**What happens**

- One place for the names (`v2/crav1_2/names.py`): `CONTENT_ROOT` (`crav1`, with the test-only override `CRAV1_2_CONTENT_ROOT_FOR_TESTS` beside the project folder's), and from it `SOT_DIR` (`crav1/sot`), `SYSTEM_DIR` (`crav1/sot/system`), `AI_NOTES_DIR` (`crav1/sot/ai-notes`), `VIEWS_DIR` (`crav1/views`), `SPECS_DIR` (`crav1/specs`) and `DESIGN_DIR` (`crav1/design`). The read-only 1.x paths are spelled once as `LEGACY_1X` constants: the 1.x spec layout the compare-1x scratch copy uses (until alpha.34), the promotion lines (until alpha.30), and the 1.x source and note folders. `crav1_2/paths.py` reads them all and adds `sot_rel`, `note_rel`, `view_rel`, `system_rel`, `spec_rel` and `spec_dir`.
- The path guard (`paths.classify`) allows exactly: a note folder `crav1/sot/<YYYY-MM-DD-slug>/` with `note.md` and flat secret-redacted text copies; `crav1/sot/system/` (authored files plus the generated `repos.md` and `security.md`); `crav1/sot/ai-notes/`; the rollups `index.md`, `facts.md`, `decisions.md`, `assumptions.md` and `environments.md`; the dashboards `build-map.md`, `claims.md`, `todos.md`, `ready.md`, `designs.md` and `features.md` in `crav1/views/`; `crav1/specs/<slug>/` (the spec, plan and tasks edits as before, the generated `tasks.md`, `verify.md`, `status.md` and `work-item.md`, and `manual/`, `adr/`, `ui/`); and `crav1/design/<topic>/reviews/` and `exports/`. It refuses the 1.x and pre-alpha.25 content folders (`docs/system/`, `docs/specs/`, `docs/architecture/`, `docs/notes/`, `docs/sources/`, a root `sot/`) and any path with an `originals` folder on it. Design go-ahead writes `crav1/sot/system/architecture.md` and decision records in `crav1/sot/system/adr/` or `crav1/specs/<slug>/adr/`.
- Stored copies: add-to-sot and the starter write each secret-redacted text copy flat into its note's folder, and the note event's `located` copy and the starter's record name that path (`schema.LOCATED_COPY`). `ORIGINALS`, `MANIFEST.tsv` and the `sot/originals/` branch of the guard are gone, and so is the alpha.18 manifest reader: a starter rerun reads the starter's record only.
- Every engine module names its paths through `names` or `paths`: the views, the SoT pages and their citations (links from a SoT page now climb one level more), show-sot, the design session and go-ahead, add-to-sot, the starter, source import (`KIT_PREFIXES` leaves the content root and the old content folders out), link-to-spec, questions, holds, refs, review, verify, the ending, task add, the 1.x import (it reads the 1.x record files from `crav1/specs/<slug>/`), the ready check and compare-1x, and swap-preview. The client repo record and the starter's record stay in `crav1/sot/` until alpha.26 moves them into the project folder.
- The installer protects `crav1/` instead of a root `sot/`. The 2.0 skill and agent text names the new paths.
- Kit lint (`scripts/kit-lint.py`) gains a content-root check: engine code, `v2/install.py`, the 2.0 skills and agents, and the 2.0 tests never spell `docs/specs`, `docs/system`, `docs/architecture`, a root `sot/` or `sot/originals` outside `names.py`.
- The scratch run (`v2/tests/scratch_run.py`) also moves the content root (`kit-scratch-content`) and fails when anything makes a `crav1/` content folder.

**What stays**

- The project folder name `.crav1-2`, the skill names, the `/crav1-2-<x>` command words, the event log and its format, and 1.x (its skills and scripts are unchanged and keep `docs/`). The unified `settings.json`, the move of `repos.json` and `starter.json` into the project folder, JSONL todos and the required `for` land in alpha.26. The full reconciled parity ledger and its test land in a separate doc change.

**Compatibility**

- No new event type and no new event field; `v` stays 1. A `located` copy and a starter record copy now name `crav1/sot/<note id>/<file>`; an earlier alpha's `sot/originals/...` copy no longer validates, by the owner decision of 2026-12-21 (no runtime legacy path map before 2.0.0).

**Tests**

- `v2/tests/test_content_root.py`: every content helper resolves under the content root and follows the override; the guard allows the new layout and refuses the old folders, a root `sot/` and any `originals` folder; the starter and a capture write redacted copies flat in the note folder.
- `scripts/tests/test_old_name_lint.py` covers the content-root lint. Every existing 2.0 test fixture names content paths through `support` (`SOT`, `VIEWS`, `SPECS`, `SYSTEM`, `DESIGN`), so the scratch run moves them all.

## 2.0.0-alpha.24 (2026-12-16)

Verify, review and release: the back half of the path (tasks, build, verify, review, merge) now runs on 2.0 alone. A new `/crav1-2-verify` skill checks a built slice task by task against its spec, a new `/crav1-2-review-pr` skill reviews a pull request and posts only after your yes, and `ship release` opens the release pull request.

What changes for you: `/crav1-2-verify <slug>` checks each built task in a fresh worker, records each result as a verify row, ticks acceptance boxes only from passing rows, fixes gaps one at a time and names the lane of a bug you name. `/crav1-2-review-pr <pr>` picks and reads a pull request, reviews it against the spec, the tasks and the verify report, drafts the review block, and asks one question before anything is posted: post, I'll post it myself, or do not post. `rereview` reads only what changed since your last review, and `fix` works the threads waiting on you. `/crav1-2-ship release` opens or updates the release pull request (for example `develop` into `main`) with a body built from the record.

**What happens**

- Verify rows (run 1, `v2/crav1_2/verify.py`): `verify show|record|next <slug>` give each task's status (verified, failed, claimed done unverified, stopped, not built, waiting), what changed since the last verify row and the acceptance no task names; `verify record` appends `verify.recorded`; the generated `verify.md` shows each task's last result, how and day.
- Test dependencies (run 1, `verify_deps.py`): `verify deps <slug>` says whether each test dependency is running (podman first, then docker), reading the test configuration and `[tool.*]` sections; a dependency that is down gets start, skip or stop.
- Acceptance ticks, the fix queue and the bug lane (run 1, `verify.py`, `verify_fix.py`): `verify tick-acceptance` ticks a spec box only from a passing verify row; `verify fix` prints the fix queue one gap at a time with the smallest-fix rules; `verify bug` names the lane of one bug and starts nothing.
- The `/crav1-2-verify` skill (run 1): a decision tree on `verify`, `fix` and `bug`, one fresh worker per task with a checked five-field handover.
- `ship release` (run 2, `ship_release.py`, decision K): the pair comes from the repo's promotion lines (the 1.x file, read only): the branch of the environment just below the last one is released into the branch of the last one. With no single pair it asks one plain question and writes nothing. The preview shows the commits, the recorded pull requests merged into the source and their tasks, the title and the body; with yes it opens the release pull request or updates the open one, never a duplicate, and appends `pr.opened` with `release: true` (and `branch.created` for the source when it has no record).
- Reading a pull request (run 2, `review.py`): `review pick` takes `123`, `pr82`, `PR 82`, `#82`, a URL or `<repo> <n>`, never picks the newest, and refuses a branch name, another repo, a pull request that is not open and a host that is not signed in. `review read` reads the state, the checks, the threads, the diff from the refs on disk (capped at 400 lines; the engine never fetches), the slice files and the verify rows, says "no plan exists yet" when the slice has no plan, and names a secret by path and kind only. `review areas` splits the change by top folder (at most 8) with the spec, task and verify lines per area and the fixed check list.
- Threads (run 2, `review_threads.py`): `review threads` gives each thread one status (open, waiting on, needs, agreed, done with its commit, declined), the threads waiting on you first, flags, a `Ready:` line with its reasons and first-person reply drafts; done is never guessed. `since-last` shows only what changed since the last recorded review. `review fix-plan` gives one fix, skip, pushback or decision row per thread waiting on the author and asks before anything is applied.
- The review record, the draft and posting (run 2, `review_post.py`): `review draft` turns a findings file into the paste-ready block (Blockers, Bugs, Tests to add, Questions, with links on the head commit) and its verdict; `review post` shows the exact text and vote, and with yes posts one comment (`gh pr review` with the vote, never reject; a plain comment on your own pull request; one Azure DevOps thread), compares the read-back text and appends `review.posted`; a failed post records nothing and is not retried. `review posted` records a review you posted yourself; `review record` lists them. `review pick` prints the re-review plan for the same reviewer (the commits and files since that head), else a full review with the reason.
- The `/crav1-2-review-pr` skill (run 2): a decision tree on `review`, `rereview` and `fix`, one reference each; nothing is posted without a yes, and the review never edits code, specs, tasks or `verify.md`. The ship skill gains `release`. `/crav1-2-help` lists both.

**What stays**

- The project folder name `.crav1-2`, the skill names, the `/crav1-2-<x>` command words, the build-to-release chain and 1.x (the 1.x verify, fix, bug and review skills and their scripts are unchanged). Replying inside a thread, setting a thread's status, the vote as a separate call, inline threads and the pull request note file are not built: you post the drafted replies and `review posted ... kind reply` records them. The one new host write is the review comment, behind the write allow list. Every new word takes `repo <name>` from `sot/repos.json`; the specs and the log live where the kit lives in both setups.

**Compatibility**

- One new event type, `review.posted` (`pr`, `number`, `head`, `reviewer`, `verdict`, `kind`, optional `repo`), and one optional field, `release` on `pr.opened`. `v` stays 1. An alpha.23 engine skips the new type and the new field with its one warning and reads the rest. The `pr-threads` rows gain `declined`.

**Tests**

- New in run 1: `v2/tests/test_verify.py`, `test_verify_deps.py`, `test_verify_fix.py`, `test_verify_skill.py`. New in run 2: `test_ship_release.py`, `test_review.py`, `test_review_threads.py`, `test_review_post.py`, `test_review_skill.py`, with hand-written fixtures for a review, a comment, the signed-in login, an author, an Azure DevOps thread and a signed-out read. Both setups, temporary repos with a local bare remote, every host call replayed. Updated: the version checks in `test_install.py`, `test_cli.py` and `test_stamp.py`, the event samples and the fixture list. The suite and the scratch-name run (`python v2/tests/scratch_run.py`) are green.

## 2.0.0-alpha.23 (2026-12-16)

The build walk: the engine now plans which tasks can be built and in which order, records who builds them, and keeps a short handover per task, and a new `/crav1-2-build` skill builds each task in a fresh `crav1-2-build-task-agent` worker on your own computer, with an optional run on the build machine.

What changes for you: `/crav1-2-build task <slug> <T>` builds one task and `/crav1-2-build branch <slug>` builds every open task of a branch, one after another. The walk never builds a task in its own chat: each task gets a fresh worker that sees only the task, the branch and the handovers of the tasks it depends on, and the walk keeps one status line per task. You give one yes for the claim, one start yes for the walk, and the push, the pull request and the merge keep their own yes. `launch` and `result` (optional) run the same walk on the build machine and record what it made.

**What happens**

- Claims (`v2/crav1_2/claims.py`): `claim take|release|prune|list <slug>` record who builds which tasks of a branch as `claim.taken` and `claim.released`. A claim lasts 24 hours by default (at most 168); taking your own again renews it; another person's active claim on a task is refused with their name and until. The person is git `user.name`; with none set the word refuses and names the fix. Two claims merged from two branches both load (the log merges by union).
- The handover and the units (`handover.py`, `build_units.py`): a worker's fixed five-field block (`done`, `checked`, `decided`, `watch`, `left`; at most 12 lines, 200 characters a line, 1500 bytes) is checked by `build handover check` and stored as the optional `handover` field on the task's final `commit.created` (`ship commit ... handover-file <path>`, one task, the file outside every repo) or on the `verify.recorded` of `build stop <slug> <T> reason <word>`. `build handover show` prints only the handovers a task depends on, capped at 6000 bytes, or one line per task of a branch. Each task is done, built, stopped (with its reason) or not started. `build split` replaces a task that overran with smaller ones; nothing is compacted mid-task.
- The build plan (`build_plan.py`): `build next <slug> [branch <name> | task <T> | range <T1>-<T3>]` lists the ready tasks by branch in order, the built ones waiting for the merge, and a `Waiting:` line for each task that cannot be built (waits on a task, waits for another branch to merge, held, claimed, started by another person, overrun), with the `Run next:` walk command per ready branch. A task waiting only on built tasks of its own branch is ready. `build map <slug>` adds claims, unit statuses and the last run line to the build map.
- The lean brief and the optional launch (`build_run.py`): `build brief` prints what the launcher would get (slug, branch, task ids and labels, never spec text); `build launch` previews the brief and the exact launcher command and, with yes, runs the launcher found through `CRAV1_RUN_LAUNCHER` (default `crav1-run`) with `--timeout-min 120`, as an argument list with a timeout, then records `branch.created` and `claim.taken`. A refused launch records nothing.
- Results (`build_results.py`): `build status` reads a launched run; `build result [no-run]` records the pull request (`pr.opened`) and releases your claim with the result and the checks in its why; `build tick` ticks tasks whose pull request is recorded merged and clears finished claims. Tick and the claim "done" check read every record of a branch name.
- The live yes (`build_live.py`): `build live <slug> <T> mark` appends `approval.requested` (role `live`) so the task is held: `build next` lists it as needing the live yes and `build launch` refuses it. After the skill has shown the script's dry run and you said the live yes, `build live <slug> <T> approve` appends `approval.recorded` (role `live`), the recorded stamp. Approve is refused when the task is not marked or its yes is already recorded.
- The worker agent and the skill: `v2/agents/crav1-2-build-task-agent.md` builds one task (base guard, small reads, quiet failures-only output, one commit through `ship commit` with the handover, `build stop` for an overrun or another stop, one status block). `v2/skills/crav1-2-build/` is a decision tree on `task`, `branch`, `launch` and `result` that loads one reference each. `/crav1-2-help` lists the skill and the words.
- The context floor (`context_floor.py`): `CRAV1_CONTEXT_TOKENS`, the tokens one worker can use, set by the runner from its setup profile or by you for your own setup (not a committed file). With it set, `build next` prints one `Context:` line, warns below the floor of 32000, and moves a task whose starting input (its label, the brief template and its handovers, bytes divided by 4) is over a quarter of the usable context to Waiting as too big for this setup. A value that is not a whole number of at least 1000 is treated as unset with one note.

**What stays**

- The project folder name `.crav1-2`, the skill names, the `/crav1-2-<x>` command words, the build-to-release chain and 1.x (the 1.x build walk, build tasks and their worker are unchanged). No host write is added: nothing in this release comments on, edits, opens or merges a pull request. Every `build` and `claim` word takes `repo <name>` from `sot/repos.json`; the specs and the log live where the kit lives in both setups.

**Compatibility**

- No new event type. One additive field: the optional `handover` on `commit.created` and `verify.recorded`. The new words write the existing `claim.taken`, `claim.released`, `approval.requested`, `approval.recorded`, `branch.created`, `pr.opened`, `task.ticked`, `task.created`, `task.changed`, `task.removed`, `verify.recorded` and `commit.created`. An alpha.22 engine reads every log this one writes and skips the `handover` field with one warning. CI fetches the alpha.22 tag so the old-reader tests run.

**Tests**

- New: `v2/tests/test_claims.py`, `test_handover.py`, `test_build_units.py`, `test_build_plan.py`, `test_build_run.py`, `test_build_results.py` with the helper `build_support.py` and hand-written launcher fixtures; `test_build_live.py`, `test_build_skill.py`, `test_build_agent.py` and `test_context_floor.py`. Both setups, temporary repos with a local bare remote, every host and launcher call replayed. Updated: the version checks in `test_install.py`, `test_cli.py` and `test_stamp.py`. The suite runs 898 tests, green, and the scratch-name run (`python v2/tests/scratch_run.py`) passes the same suite with the folder named `.kit-scratch`.

## 2.0.0-alpha.22 (2026-12-15)

The ship words: the engine now takes a change from edited files to a merged pull request (commit the named files, push, catch up by merging, open or update the pull request, merge it with a merge commit when every check is green, and tidy up), with a new `/crav1-2-ship` skill, and `task-add` lets tasks exist before the plan step does.

What changes for you: `/crav1-2-ship commit`, `pr`, `merge` and `tasks` (with `push`, `catch-up` and `tidy`) do each step through the engine. You see a short preview of exactly what will happen and give one yes per write (commit, push, pull request, merge); the model drafts only the commit message and the pull request text. Base branches are refused, nothing is forced, rebased or squashed, and a host that cannot be reached writes nothing.

**What happens**

- Host write side: `v2/crav1_2/host_write.py` opens or updates a pull request on GitHub (`gh`) or Azure DevOps (`az`), finding the open one for the branch first so a re-run updates and never duplicates; reads its state (open, merged, closed, draft, mergeable, head commit); and merges it with a merge commit only, the checked head commit pinned, the source branch deleted through the host's own merge option. It builds on `host_read.py` (the same host lookup, timeouts and not-signed-in wording), runs only a short list of commands as argument lists with timeouts, and never runs `--force`, `--squash`, `--rebase`, `--admin`, `--auto` or a policy bypass; Azure DevOps completes with `--squash false`. A refused merge comes back with the host's reason and is never retried. New hand-written fixtures cover a pull request list, an edit, an update, a moved head and a completion that deletes the branch.
- `task-add <slug> "<label>" [after <task>...]`: prints the task it would add and writes nothing; with `yes` it appends `task.created` (and `slice.created` first for a new slice) and rebuilds the slice's `tasks.md` from the log. `after` names tasks of the same slice by handle or id; an unknown task, a cycle, a repeated label and a bad slug are refused.
- `ship branch`, `ship commit`, `ship push`, `ship catch-up`: a work branch (`feat/<slug>`, or `spec/<slug>` while specifying) with `branch.created`; a commit of only the named files with the repo's own identity, tool attribution lines stripped, the work item mention in the repo's form (`AB#<id>` on GitHub, `#<id>` on Azure DevOps) and `commit.created` through the same record function as `source commit-created`; a plain push that sets the upstream on the first push and is refused when the remote is ahead; and a catch-up that merges the base branch in, never rebases, and stops on a conflict with the files listed. Base branches (the default branch, `main`, `master`, `develop`, `release/*`) and a detached head are refused.
- `ship pr`, `ship merge`, `ship tidy`: opens or updates the branch's pull request from a title and a body file and appends `branch.created` (when missing) and `pr.opened` once, with `repo` when the code is in a repo beside the kit; merges only after every check reads `pass` or `skipped` through the `ci-status` read (a pending, failing or cancelled check, a host that cannot be read, and a moved head refuse) and appends `pr.merged` and `branch.deleted`; then switches to the base branch, fast-forwards it and deletes the merged local branch only when git confirms it is merged.
- The `/crav1-2-ship` skill: a decision tree on the first word (`commit`, `pr`, `merge`, `tasks`) that loads exactly one reference. The model drafts the commit message and the pull request title and body from the spec, the tasks and the verify report where they exist, asks "what have I missed" once before a pull request opens, offers a feature or spec branch, turns tasks said in chat into `task-add` calls, and asks one closing yes per write. It never runs `git`, `gh` or `az` itself. `/crav1-2-help` lists it and the two words.

**What stays**

- The project folder name `.crav1-2`, the skill names, the `/crav1-2-<x>` command words, the build-to-release chain and 1.x. Every ship word takes `repo <name>` from `sot/repos.json`; the specs and the log live where the kit lives in both setups. The ready check still reads merges from the log only (no live host lookup).

**Compatibility**

- No new event type and no new field: the new words write the existing `slice.created`, `task.created`, `branch.created`, `commit.created`, `pr.opened`, `pr.merged` and `branch.deleted`. An alpha.21 engine reads every log this one writes. `record_commit` takes an optional git root for a commit made in a repo beside the kit.

**Tests**

- New: `v2/tests/test_host_write.py`, `test_task_add.py`, `test_ship_git.py`, `test_ship_pr.py` (both setups and both hosts, temporary repos with a local bare remote, every host call replayed from a fixture), `test_ship_skill.py`, the helper `ship_support.py`, and `replay_many` in `host_replay.py`. Updated: the version checks in `test_install.py`, `test_cli.py` and `test_stamp.py`. The suite runs 741 tests (72 of them new), green, and the scratch-name run (`python v2/tests/scratch_run.py`) passes the same suite with the folder named `.kit-scratch`.

## 2.0.0-alpha.21 (2026-12-14)

Every kit 2.0 name now lives in one module, guarded by a scratch-name test run and a lint; a read-only `swap-preview` shows what the later swap-over would rename; the event rule is written down; and hand-written host output for the GitHub and Azure DevOps write side is in the tests.

What changes for you: nothing you see. The project folder is still `.crav1-2`, and the skill names and `/crav1-2-<x>` command words are unchanged. Installed skill text reads as before. `python -m crav1_2 swap-preview` (or `swap-preview plain`) lists the renames a later release will make and writes nothing.

**What happens**

- Names in one module: `v2/crav1_2/names.py` holds the project folder name, the skill prefix and command prefix, the plugin id, the engine package name (`crav1_2`, kept by decision C), the user-level install paths, and the rename table for the swap-over (`.crav1-2/` to `.crav1/`, `/crav1-2-<x>` to `/crav1-<x>`, plugin id to `crav1`). `paths.PROJECT_DIR` reads it, and every engine module and `v2/install.py` that spelled a name now reads it from there. One test-only environment variable, `CRAV1_2_PROJECT_DIR_FOR_TESTS`, changes the folder name for a test run; no skill sets it.
- Scratch-name run and old-name lint: `python v2/tests/scratch_run.py` runs the whole engine suite with the folder named `.kit-scratch`, refuses to make a folder with today's name, and checks the run's temporary folders for one; CI runs it as its own step. `scripts/kit-lint.py` fails when engine code or `install.py` spells the old folder name or skill prefix outside `names.py`.
- Skill and agent text: the skills no longer spell the project folder where the engine prints the path; where they must name it they use one token, `{{PROJECT_DIR}}`, that `install.py` fills with the real name when it installs the skills.
- `swap-preview`: a new read-only engine word lists the project folder move, the skill folders and command words, the agent files, the install paths, the plugin id, and every `{{PROJECT_DIR}}` token it would fill. It writes nothing, needs no git identity and exits 0. JSON by default, text with `plain`, as the other words.
- Event rule (decision G): `v2/docs/flows/events.md` says existing event types change only by adding new types and new optional fields; a field is never renamed, removed or given a new meaning; older readers skip unknown types; the schema is declared `v1 stable` at Gate A.
- Host fixtures: hand-written sample output in `v2/tests/host_fixtures/` for `gh` (pull request create, view in each state, checks, review threads, merge with a merge commit, refused merges) and `az` (pull request create, show in each state, policy evaluations, threads, completion with a merge commit, refused completion). A replay helper stubs the host call; the read fixtures replay through the existing `ci-status` and `pr-threads` parsers.

**What stays**

- The project folder name `.crav1-2`, the skill folder names, the `/crav1-2-<x>` command words, the plugin id and the engine package. No file is renamed and no project is touched. Host reads still run only through `host_read.py`, as argument lists with timeouts.

**Compatibility**

- No new event version and no new event type. An alpha.20 engine reads every log this one writes. Generated view headers and `sot/.gitignore` keep their text. The installed `install.py` finds `names.py` under the installed engine.

**Tests**

- New: `v2/tests/test_names.py`, `test_swap_preview.py`, `test_host_fixtures.py` with the helper `host_replay.py`, the runner `scratch_run.py`, and `scripts/tests/test_old_name_lint.py`. Updated: tests that spelled the project folder now read it from `names.py`, the install test checks the token is filled, `test_host_read.py` leaves the replay fixtures to their own test, and the version checks in `test_install.py`, `test_cli.py` and `test_stamp.py`. The scratch run skips the one 1.x regression test in `test_onex_regression.py`, because the 1.x `update_kit.py` protects today's folder name by its literal.

## 2.0.0-alpha.20 (2026-12-14)

The starter's fixes from two trials of alpha.19: reruns add to the notes they wrote, cited-instead passages keep their place, and prose about Bearer authentication stays.

What changes for you: run the starter again with changed know blocks, a changed verdict or a late answer, and the yes adds to the note it wrote before instead of planning a second one; nothing you give is dropped without a line saying so. A passage of a file cited instead still links and counts as a fact. "Bearer authentication" in prose is no longer removed. An address you add to the redact list later reaches the copies already stored. Links inside quotes work under `sot/`.

**What happens**

- Cited instead keeps its place: a document passage whose file ends up cited instead (a `secret?` item with no answer, or a store the check refused) keeps its repo, path, line and commit like any cited passage, so it links and gets its `fact.cited`.
- Reruns apply or report: a note skipped as unchanged has its `know` blocks checked as a new note's are, so a malformed one is refused; a new or changed block is added to the note in the log with `note.extended` (a changed block replaces the earlier one of the same heading, field `know_replaced`). A file judged worth storing with no stored copy yet is planned again, so its `secret?` item is asked again and a late answer is written. An answer with no item in the plan is listed under `Not applied`.
- Verdict changes: a plan note resolves to the note in the log of the same slug that holds its passages; a copy stored now (cite changed to store, or a late answer) is written into that note's folder, its passages point at the copy (field `located` on `note.extended`), and a passage with no fact yet gets one. A note whose cited or stored file changed is still a new note.
- Bearer rule: in the shared `redact.py`, `Bearer` is a sure find only before a token-shaped value (16 characters or more, letters and digits); an ordinary word or a placeholder in capitals is prose; anything between is a `secret?` item in the starter. The same rule holds in add-to-sot.
- Redact list on stored copies: when an address joins the redact list, or is answered `redact` on a rerun, the yes rewrites each copy stored earlier that holds it and records one `copy.redacted`; the preview lists the copies and lines first, and the passages already in the log, which stay. A cited quote the yes would change is refused before the yes in plain words: note and passage, file and lines, and the address or item.
- Links in quotes: a relative Markdown link inside a quote renders as a link to the same target in the cited repo (a permalink at the commit read, or through the repo's location), else as its text; an image becomes its alt text. The log keeps the quote as written.
- Small items: `judge.md` lists the note kinds (`fact` for a code-only note); `starter check` names a pick that is not one of its options, says a span past the end of the file with the line count, and exits 1 when it names a problem, and the preview's refusal names the decision; the verdict table lists a cited-instead file once; `Cited in place` follows one rule on every run; a stored copy no passage quotes or cites is reported; `sot/decisions.md` and `show-sot decisions` list decisions in one order; the skill's tree names `starter apply plain` and the preview ends with `Load next:`; a `stored as` line shows the full stored path; a long changed line is cut around its marker.
- Tests for the unproven paths: the atomic yes failing at each step of a rerun that updates a note, stores a copy and rewrites one; `secret?` items and `keep once` on a second repo with the kit beside it.

**What stays**

- One preview, one yes, never a commit. Verdict words, the store check, the IP lists and their four answers, personal-data answers and the result check are unchanged. A changed stored file still goes into a new note. An alpha.19 `sot/repos.json` and `sot/starter.json` are read as they are and rewritten only by a yes that changes them. The project folder name stays behind `paths.PROJECT_DIR`.

**Compatibility**

- No new event version. New optional `note.extended` fields `know_replaced` and `located`, and a new event type `copy.redacted` written only by `starter apply yes`. An alpha.19 engine reads every log this one writes: it drops the two fields and skips the type with its one warning, so it shows a replaced know block beside its replacement and an older link for a re-pointed passage. `starter check` now exits 1 when `ok` is false. The Bearer change applies to add-to-sot too.

**Tests**

- New: `v2/tests/test_starter_alpha20.py`, `test_starter_bearer.py`, `test_starter_redact_later.py`, `test_starter_quote_links.py`, `test_starter_small.py`, `test_starter_unproven.py`. Updated: `test_starter_apply.py`, `test_starter_paths.py`, `test_starter_preview.py`, `test_starter_tools.py`, `test_event_types.py`, and the version checks in `test_install.py`, `test_cli.py` and `test_stamp.py`.

## 2.0.0-alpha.19 (2026-12-12)

The starter records the client repo, stores explanatory prose, links its citations, and writes all or nothing.

What changes for you: the kit reads your code repo as an outside repo, whether the kit lives inside it or in its own repo beside it (`starter scan ../sample`); `sot/repos.json` records where it is and the commit imported, and `repos list` shows it. Notes hold knowledge and own no files. Research notes, design documents and READMEs that explain are stored; what is run, built or configured is cited. The yes either writes everything or nothing, the preview refuses what the yes would, and a rerun never drops a decision or an answer.

**What happens**

- Repo record and the two setups: `sot/repos.json` holds one entry per scanned repo, `repo` (a slug from the remote's last segment, else the folder; `-2` on a clash), `location` relative to the project root (`.` or `../sample`), `url` without credentials and the full `commit` read (none for a folder with no git). Engine word `repos list|check|remove <repo>`; there is no add. Each scanned path is read from its own repo root; the tracked files of a git repo beside the kit are cited with its commit, and nothing is written into it. Several repos can be scanned in one run, each verdict naming its `repo`.
- Notes own no files and the starter's record: note `sources`, folder ownership, area notes, `read_commit` and per-note `MANIFEST.tsv` are gone from the write path. A cited passage gives `repo`, `path`, `lines` and `quote`; the engine copies the commit into the note. A stored copy is written with the note that quotes it, and a document passage points at the copy and its line. `sot/starter.json` keeps the verdicts as given, each stored copy with its source and hash, and per-file hashes for a folder with no git. `./` holds the root's own files only. The summary says `Cited in place: <n> files in <repo> at <commit>`.
- Prose is stored: the skill's judge rule stores prose that explains the system and cites what is run, built, configured or compared against; when unsure about prose, store it.
- Clickable citations: in `sot/facts.md`, `sot/decisions.md` and the note pages a citation is a permalink (GitHub, GitLab, Azure DevOps, Bitbucket; SSH remotes converted), a link relative to the page, a link to a stored copy, or plain text.
- Atomic yes: everything is built and checked in memory, then placed with the event append last; a failure undoes every file and truncates the log, and the refusal says what was written and the log's line count before and after.
- Preview parity and redacted text: the preview stages the same write as the yes and refuses with the same words. A bad quote or know block names its problem (`the quote of passage 3 in note <slug> is empty`, `has a line break`, `has no body`). The preview lists each line the yes changes as it writes it, the value never shown.
- Rerun keeps decisions and answers: a decision whose note is unchanged is written against the note in the log, or the preview says `Already recorded`; addresses in earlier stored copies and passages are asked again, so `keep once` returns; a question already open is not opened twice.
- Version numbers: a four-part number that is a version value (`Version="1.2.3.4"`, `<Version>`, `"version": ...`, after `version` or `v`) is not an address; a real one on the same line still is.
- Counts: the dropped-finds line counts distinct cited files; the starter prints `1 note`, `1 file`, `1 passage`.
- Owner branch: a new `owner.md` covers a run told to answer the yes itself; `two-pass.md` applies only when nobody can answer.

**What stays**

- One preview, one yes, never a commit. Verdict words, the store check, the IP lists and their four answers, `secret?` items and personal-data answers are unchanged. `redact_text`, `secret_kinds`, `secret_finds`, `redact_bytes` and the IP functions behave as before, except the version-number rule. The `.crav1-2` folder name stays behind `paths.PROJECT_DIR`.

**Compatibility**

- No event or schema break and no new event version. `sot/repos.json` and `sot/starter.json` are new script-owned files. The new optional passage fields `repo` and `commit` (and a stored document's copy and lines) are carried in one optional note field, `located`, because an alpha.18 reader refuses unknown passage keys but drops an unknown note field with its warning and reads the rest. An alpha.18 `sot/` (per-note `MANIFEST.tsv`, notes with `sources`, `read_commit`) is read on a rerun and never migrated; per-note manifests are no longer written. A plan with note `sources` is refused with a message. The version-number rule also applies in add-to-sot.

**Tests**

- New: `v2/tests/test_starter_repos.py`, `v2/tests/test_starter_record.py`, `v2/tests/test_starter_atomic.py`, `v2/tests/test_starter_paths.py`, `v2/tests/test_citations.py`. Updated: `v2/tests/test_starter_apply.py`, `test_starter_verdicts.py`, `test_starter_preview.py`, `test_starter_candidates.py`, `test_starter_skill.py`, `test_ip_list.py`, `test_import_source_changes.py`.

## 2.0.0-alpha.18 (2026-12-12)

A leaner, citation-first starter: the model judges, the scripts do the exact work.

What changes for you: the starter no longer guesses what a file is from its name or folder. Every tracked file is cited in place by path, commit and SHA-256 unless you judge it worth storing, so doing nothing is safe. You give one verdict per folder, and per file only where one differs. Secrets and personal data are looked for only in what is written or quoted, and a suspected secret is yours to confirm.

**What happens**

- Citation-first and verdicts: the plan reads `verdicts`, a list of `{path, verdict, reason}` with `cite`, `store`, `convert` or `leave-out`; the most specific entry wins and a tracked file with none is cited. One check, shared by the preview and the yes, takes a store only for committed text of at most 200000 bytes with a name the copy takes; any other store is cited instead and the preview says why. A file with no commit to cite (outside the repo, or untracked and named in `paths`) keeps the alpha.17 defaults.
- Inventory: `starter scan` groups what git tracks two folder levels below the root (root files as `./`, a group over 200 files split one level deeper) and prints one line per group with files, bytes, top extensions, text or binary, new or changed, the earlier verdict and candidate counts, at most 120 lines. The kind tables, the name rules for lock, minified and generated files, and the test-fixture skips are gone; dependency folders are skipped only when walking outside git.
- Candidates only in written text: exact secret shapes are removed without a question (`Removed, always`); a heuristic hit in stored, converted or quoted text is a `secret?` item answered `secret`, `not-secret` or `leave-out`, removed at its exact place, and a stored file with an unanswered one is cited instead. Personal data keeps its answers and is found only in written text. Candidates in cited files are counted in one line, `Not checked, nothing is copied`.
- Verdict table: the preview opens with one line per verdict, the files it holds and its reason, the files cited instead and why, `everything else: cite`, and `Stored: <n> files, <bytes>`. It returns `load` for the second stage: `candidates.md` or `addresses.md` when they have items.
- Rerun reuse and no duplicates: `MANIFEST.tsv` records each row's verdict and reason; a rerun keeps the earlier verdicts, shows `(was: ...)` when one changes, and skips a note whose sources are all unchanged and whose passages are already in the log. With nothing new, the yes writes nothing.
- `starter check` reads `L58` as `L58-L58`, and a code passage on one line is written as a span.
- The yes reports `events` as the number of lines it appended to the log, counted from the log.

**What stays**

- One preview, one yes, never a commit. The IP allow list and redact list, `ip-list` and the four address answers are unchanged, applied to stored, converted and quoted text. `/crav1-2-add-to-sot` and its redaction are unchanged: `redact_text`, `secret_kinds`, `secret_finds`, `redact_bytes` and the IP functions behave as in alpha.17; the starter uses the new `redact_sure`, `secret_candidates` and `redact_spans` beside them. The `.crav1-2` folder name stays behind `paths.PROJECT_DIR`.

**Compatibility**

- No event or schema change and no new event version; an alpha.17 engine reads every log this one writes, and this one reads alpha.17 logs and manifests. `MANIFEST.tsv` gets two appended columns, `verdict` and `reason`; a four-column manifest still reads. `outcomes` holds only a convert's result: the `{"rule": "source"}` flip and the source-binary split are removed, and a tracked binary is cited by default. The scan's per-file `kind`, `secrets`, `people`, `source_binary` and `unclear` are replaced by `format`, `origin`, `committed`, `candidates` and the `inventory`. The skill's `code.md` and `people-data.md` are replaced by `judge.md`, `candidates.md` and `addresses.md`.

**Tests**

- `v2/tests/test_starter_inventory.py`, `v2/tests/test_starter_verdicts.py`, `v2/tests/test_starter_candidates.py`, `v2/tests/test_starter_preview.py`, `v2/tests/test_starter_apply.py`, `v2/tests/test_starter_tools.py`, `v2/tests/test_starter_skill.py`, `v2/tests/test_ip_list.py`.

## 2.0.0-alpha.17 (2026-12-11)

Starter fixes from a trial run on a real repo, and a shared IP allow list and redact list.

What changes for you: the starter preview now shows what the yes will really do. Source files stay in place, false personal-data finds stop, the yes no longer refuses something the preview accepted, and stored files keep their bytes. IP addresses are kept by default; you decide once per address or range, and the starter and add-to-sot both follow your answer.

**What happens**

- Folder rule: under a folder a code note owns (`"sources": ["src/"]`), every text file that is not a document (a `.proto`, project or solution file, UI view, unit file, test fixture) is cited in place in the folder's one manifest row. Documents there keep their default.
- The preview runs the yes's checks. A file whose name the copy refuses (`.editorconfig`, a space in the name) is cited in place, and forcing `stored` on it is refused by the preview. A converted file gets a flat name. A cited row always has a note. A missing or placeholder git `user.name` shows under `Before the yes:` and in the plan's `blockers`.
- Personal data: example domains and git `index` lines are no longer flagged. A new answer, `not-personal`, keeps the text and is counted apart.
- IP addresses (replaces the address part of the personal-data fix): never redacted by default. `crav1-kit-settings.json` in the 2.0 project folder, committed, holds `ip_allow` and `ip_redact` (sorted, one entry per line). `ip-list list`, `ip-list add allow|redact <address>`, `ip-list add allow|redact range <address>` and `ip-list remove allow|redact <entry>` keep it; a range is the whole private block, else the surrounding /24 or /64. In order: loopback, link-local, multicast, reserved, documentation (RFC 5737, RFC 3849) and allowed addresses are never shown; a redact-list address is redacted whole, prefix included; private, shared and unique-local ones are kept quietly; public ones are listed under `Check these addresses` (`A1` upward) with `keep once`, `allow address`, `allow range <range>` and `redact`. The starter changes the lists only on the yes, last. add-to-sot uses the same rule in `redact.py`: its address card is answered with `ip_answers`, `headless` keeps the addresses, and the lists change only when the note is written. An address before a full stop is now found.
- Secrets: `token:`, `password =` and similar count only before something that looks like a value, so prose, Markdown, calls and shell substitutions stay. The preview lists each removed secret as `- <kind> at <place> L<line>`, never the value.
- A stored original keeps its bytes, including a byte-order mark and CRLF line endings. The result check compares it with its source, or with the plan when something was redacted, and says which.
- After the yes, `show-sot facts` lists each passage the engine found word for word. `sot/index.md` links only views that exist.
- Untracked files are listed apart and never stored. A file named in `paths` is taken as asked.
- Final names, including `02-README.md` on a clash, are fixed before the preview and shown with their sources. The write, the manifest and the summary use the same names.
- `paths.PROJECT_DIR` names the 2.0 project folder once. The name is temporary; other modules still spell `.crav1-2` until the rename.

**What stays**

- One preview, one yes, no commit. Binary rules, the policy and the events are unchanged. The `decisions.md` wording, the output length and the summary counts are not changed in this alpha.

**Compatibility**

- No event or schema change: `fact.cited` is the existing type, and `v` stays 1. An alpha.16 engine reads every log this one writes and ignores the settings file. New words: `not-personal`, `ip-list`, `headless`, and the `ip_answers` field. `redact.py` is also used by add-to-sot and the import of source changes, so its rules apply there too; a commit subject keeps an address unless it is on the redact list. The scan's `untracked`, `secret_finds` and `addresses`, the plan's `blockers`, `addresses` and `addresses_redacted`, and the manifest's redaction note are additions.

**Tests**

- `v2/tests/test_starter_apply.py`, `v2/tests/test_starter_tools.py`, `v2/tests/test_redact.py`, `v2/tests/test_sot_views.py`, `v2/tests/test_ip_list.py`.

## 2.0.0-alpha.16 (2026-12-11)

Stages on request, and go-ahead.

What changes for you: you can ask the session to divide a design into stages you name, and say go-ahead to copy a finished design into the spec and the decision records after one review.

**What happens**

- Stages exist only when you ask. Each lists the decisions it reads. A stage shows "needs another look" only when a decision it reads has a different pick after you settled it; renaming a decision no longer reopens a stage, and neither does a wording fix. A real change of the topic's end state (case and spaces ignored) reopens its settled stages too.
- `design stage <topic> --label "<name>" --reads <decision ids>` defines a stage; it refuses a stage with no reads and a replaced decision (it names the live one). `design stage-change <stage> --reads <ids>` changes what it reads, and the stage is open until `design stage-settle <stage>` settles it again. `current-status` and `sot/designs.md` show a Stages section only when the topic has stages.
- Go-ahead reviews the topic from the log (open questions, stages to look at, reversals, clashes, notes not yet swept), asks one card about the findings, then writes the topic into `docs/architecture/spec.md` under "Decided, not built yet", one decision record per live decision, and the still-open questions. It writes nothing under "Confirmed". A second go-ahead replaces the topic's block. A wording fix keeps its decision record; a new pick gets a new one and the old one is marked superseded. A new event `design.went_ahead` marks the topic as gone ahead; `current-status` and `sot/designs.md` say `went ahead <date>`.
- The decision record template is `crav1_2/templates/adr.md`. Records go to `docs/system/adr/`, or `docs/specs/<slug>/adr/` with `--slice <slug>`, numbered after the ones already there.
- Go-ahead does not commit, push, open a pull request, merge, tag or release. Its ending names pushing the branch, then opening its pull request, and no planning step.

**What stays**

- The session still never suggests staging or go-ahead. 1.x topics are not imported. Competing designs, goal files and linked topics are not part of 2.0 yet.

**Compatibility**

- `design.went_ahead` (`design`, `wrote`, optional `slice` and `accepted_findings`) is new; `append` refuses it. An alpha.15 or older engine skips it with its one warning and reads the rest. No existing type changed, so `v` stays 1.

**Tests**

- `v2/tests/test_design_stages.py`, `v2/tests/test_design_goahead.py`; `v2/tests/test_event_types.py` keeps the old rename case, now settled.

## 2.0.0-alpha.15 (2026-12-11)

Importing source changes: `/crav1-2-import-source-changes`, a manually started way to bring in work committed by hand, outside the kit, so it can be discussed, viewed and worked on together.

What changes for you: you run one command. It shows the commits since the last scan that the kit did not make, where each one belongs and what it changed, and after your one yes records each one in the SoT and links it to its specs. It never edits a spec and never commits.

**What happens**

- What is imported: committed changes in the source, meaning the commits the event log does not name as kit work, with the files they changed. That covers code, build, test and CI/CD files, config and dependency files, documents in the source tree and product binaries, and committed generated files. Ignored, untracked and uncommitted files and the kit's own folders (`.crav1-2/`, `.crav1/`, `sot/`, `docs/specs/`, `docs/system/`, `docs/notes/`, `docs/sources/`, kit skill files) are left out. `source include <path>` adds a committed path the scan left out, as one `source.included` event that later scans use.
- How it is stored: each manual change becomes one SoT note (`sot/<date>-manual-<commit>/`) through the add-to-sot write path, with the commit, author, date, branch and files changed, and `read_commit` set to the commit. No source file is copied. A binary is listed among the changed files like any other file, with no warning and no copy.
- A commit is kit work only when a new `commit.created` event names it. Every other commit is manual, including kit work with no spec.
- One position per repo: the visible branch tips in `scan.done`. Every visible branch is read, local and fetched remote, each commit once by hash, your unpushed commits and anyone's pushed ones. When history was rewritten, a commit with the same content (`git patch-id`) as recorded work is not imported again.
- Where a change belongs: a feature, fix or bug branch names its spec; another branch uses a link recorded for it, else a guess from the files and the SoT that the skill confirms (the answer is recorded for the branch). A change is linked to every spec it touches, to the planned tasks that name its files, or to the spec with a note that a plan is missing. A change with no spec is recorded with the branch and the SoT that probably governs it, and the skill suggests a spec.
- Disagreements with a spec open a `question.opened` that names the SoT entry and recommends that the implementation takes precedence; the choice and the warning are always shown.
- `source apply` previews and writes nothing; `source apply yes` writes. `source signal` records `repo.changed` (commits the log does not name exist) and imports nothing. The scripts ask nothing, so a timer or flow can call them later.
- New events, with these field names: `commit.created` (`commit`, `branch`, `tasks`, optional `content`), `repo.changed` (`repo`, `branches`, `head`, optional `unnamed`), `scan.done` (`repo`, `covered`, `imported`), `change.imported` (`commit`, `note`, `branch`, optional `content`), `change.linked` (`to`, and `commit`, `branch` or both, optional `note`, `role`), `source.included` (`path`). `append` refuses `scan.done` and `change.imported`.

**What changed elsewhere**

- The starter's first yes in a git repo also writes the starting position: one `scan.done` with the visible branch tips and `imported` 0. Its preview and summary say so. Nothing else in the starter changed.
- `design commit` and `import-1x yes` now name their commit: after it, a record commit (`crav1-2: record kit commit <hash>`) holds only the `commit.created` line, because a commit cannot hold its own hash. `source commit-created` records any other kit commit.
- A repo that started before this alpha runs `source start yes` once to record the position.

**What stays**

- Specs are never edited by the import. Pull requests for manual development, text added outside the source tree, hooks, a shared check command, editor extensions, timers, and the separate skill for pull request comments and bugs that need a fix come later.

**Compatibility**

- An alpha.14 or older engine skips the six new event types with its one warning and reads the rest. No existing type changed, so `v` stays 1.

**Tests**

- `v2/tests/test_import_source_changes.py`, `v2/tests/test_import_source_skill.py`, `v2/tests/test_event_types.py`; `v2/tests/test_design_branches.py` and `v2/tests/test_import_1x.py` expect the record commit.

## 2.0.0-alpha.14 (2026-12-11)

The starter: `/crav1-2-starter`, the way a repo that already has code and documents starts on kit 2.0.

What changes for you: you run one command. It scans what is there, shows one preview, and after your one yes writes originals, notes, events, and one decision per imported decision you confirmed. It never commits.

**What happens**

- `starter scan` lists every file with its kind, hash, duplicates, skips and their reason, secret kinds and personal-data candidates by kind and place. It never prints a value. `starter convert` turns Word, spreadsheet, slide and (with a PDF tool) PDF files into text outside the repo. `starter check` checks quotes, converted text, diagram labels, SVG safety, code citations, decisions on one question and dates that read two ways.
- `starter apply` prints the plan and writes nothing; `starter apply yes` writes it and refuses while a flagged item has no answer. Two-pass mode leaves the questions in the system temp folder for a run with nobody to answer. A rerun writes only what is new or changed, into a new dated folder.
- Originals live in `sot/originals/<note id>/` with a `MANIFEST.tsv`. That folder takes UTF-8 text only: no binary is stored. Code is cited with the commit read (`read_commit` on the note), never copied.
- A binary committed in the source is part of the work, as the owner decided on 2026-12-10. That covers an icon, image, font or other asset the product uses, and git tells it apart: it is tracked, unchanged, in the commit the scan reads. It is treated like code: read where it is, never copied into `sot/`, and cited in the manifest of the note that owns its folder by path, the commit read and its SHA-256. It is not converted, not left out, and no question is asked about it. A tracked PDF or Office file (Word, spreadsheet, slides, legacy Office, PDF, mail binary) is a document by default, as the owner decided on 2026-12-11: the preview lists it as a document, and the one yes can flip it to source (`{"rule": "source"}`), when it is cited in place like any source binary. A document binary keeps convert-or-leave-out. That is a tracked PDF or Office file not flipped to source, or any binary from outside the repo, untracked, or changed since the commit. Git-ignored files stay skipped. A cited file that is later removed is reported gone on a rerun.
- An imported decision is a `decision.made` with no design, its `original_date` and its `source` passage. `sot/decisions.md` shows `decided <date> (imported <day>)` and links the passage. A pick with no recorded reason stays a fact.
- The personal-data check flags what has a shape (email, phone, IBAN, card, IP address, ID-number shapes, birth dates) before anything is written; the skill places each and adds what has no shape. The repo's policy is one `policy.set` event; the latest wins.
- The secret patterns now also cover connection strings, SAS tokens, VPN config secrets, common cloud and code-host tokens, signed JWTs and `.env` assignments. `add-to-sot` shares them.
- `add-to-sot` puts a new note's originals in `sot/originals/<note id>/`, text only. A Word, spreadsheet, slide or PDF original is converted; any other binary is refused and left out with a description.

**What stays**

- Existing notes and their originals under `sot/<note id>/` are not moved, rewritten or checked again. `design decide` still needs a design. 1.x is unchanged. Tickets and pull requests come in as pasted or exported text; a direct host read comes later.

**Compatibility**

- An alpha.13 or older engine refuses a whole log that holds an imported decision (`decision.made` without `design`). It skips `policy.set` and the new fields `read_commit`, `original_date` and `source` with its one warning, so it reads such a log without them. Update every engine that reads the repo; the engine stamp brings a project's engine up to date.

**Tests**

- `v2/tests/test_paths.py`, `v2/tests/test_imported_decisions.py`, `v2/tests/test_redact.py`, `v2/tests/test_starter_tools.py`, `v2/tests/test_starter_apply.py`, `v2/tests/test_starter_skill.py`.

## 2.0.0-alpha.13 (2026-12-10)

A design session that is a talk with strict decisions: `/crav1-2-design`.

What changes for you: you talk about a design topic and the session records only what you confirm. A decision needs the question, at least two options, your pick and the reason. The session does not recommend a next step; ask `current-status` when you want to see where you are.

**What happens**

- A decision is a new event `decision.made`. You confirm it (`yes`, `edit`, `not yet`) or type `decide`. A change is a new decision that replaces the old one; the old one is kept and shown as replaced.
- Your own concerns and ideas are saved as notes in your words. A check becomes an open question with who and since when. The session never saves anything you did not say or confirm.
- `current-status` prints decisions (with what changed), open questions and notes not yet swept. It has no Run next and never appears by itself.
- `sot/designs.md` is the readable record, rebuilt from the log. `design park` saves where you were in your words and queues `add-to-sot this-session`.
- Design events stay on the branch until it merges. Two branches that replaced the same decision show up as one open question. Design changes go in their own commit (`design commit`).
- Two branches that replaced the same decision clash also when they made the same pick, since their reason or wording may differ; neither is shown as decided or reworded until a new decision settles it.

**What stays**

- 1.x `/crav1-design-architecture` is unchanged. Link-to-spec decisions (`decision.recorded`) are unchanged. Stages and go-ahead come in the next alpha. 1.x topics are not imported.

**Compatibility**

- `slice` is now optional on `design.opened` and `question.opened`. An alpha.11 or alpha.12 engine refuses a whole log that holds a slice-less design or question line, because it checks the required fields of types it knows.
- The design session writes its lines as `by: design`, a new writer. An alpha.11 or alpha.12 engine also checks the writer when it reads, so it refuses a whole log that holds any line the design session wrote. Lines by a writer it knows with the new types (`decision.made`, `note.captured`, `design.parked`) or the new fields are skipped with its one warning.
- An alpha.10 engine reads no log written since alpha.11: it refuses every event type and field it does not know.

**Tests**

- `v2/tests/test_design_record.py`, `v2/tests/test_design_status.py`, `v2/tests/test_design_branches.py`.

## 2.0.0-alpha.12 (2026-12-09)

Generated views, hand edits, and the one-time import.

What changes for you: the files you read about build state are now built from `.crav1-2/events.jsonl`. `python -m crav1_2 view` writes them; after that every engine command keeps them up to date. You can still tick a box or change a label by hand: the engine records it and tells you how to undo it. A repo moving from 1.x turns its record files into events once, with `python -m crav1_2 import-1x`.

**What happens**

- Header: every generated file starts with `<!-- generated from .crav1-2/events.jsonl, edits are picked up. Rebuild: python -m crav1_2 view -->`, then a line naming the last event it was built from. A view whose body is unchanged is not written, so `view` twice changes nothing. A view never overwrites an authored file such as a 1.x `tasks.md`.
- Per-spec views in `docs/specs/<slug>/`: `tasks.md` (checkbox lines with ids, then waits and branch per task), `verify.md`, and the new `status.md` (branches and pull requests with how sure a merge is, open and answered questions, approvals, claims). `spec.md` is authored only and links to `status.md`; the spec template drops its Open questions and Approval needed sections for that link. The spec fingerprint covers intent only, so a merge, a tick or a claim never moves it.
- Repo-wide views under `sot/`: `build-map.md` (branches in waves), `claims.md` (claims that hold now), `todos.md` (team todos), `ready.md` (each task's state and why), linked from `sot/index.md`, which now opens with a Views line.
- Breadcrumbs: cross-spec lists show `slice › feature › item`, for example `Feed intake › feed-intake › T3 Write the runbook`; `(no branch)` when a task has none. Built from ids and current labels, never stored; a rename updates every one; middle levels shorten first.
- Commit or not: `init` writes `sot/.gitignore` (`claims.md`, `ready.md`, `build-map.md`) and adds the personal log to `.crav1-2/.gitignore` next to the snapshot cache. The other views are committed. A view a merge left with conflict markers is rebuilt from the merged log and the reply says so.
- Hand edits: every engine command first compares the generated files with the log they were built from. A tick, an untick, or a new label on a line whose id still matches is appended `by: hand` with one notice line and `python -m crav1_2 undo <event id>`. Deleted, new, moved or merged lines and text that maps to nothing go on one card; the file waits until `hand-edits record` or `hand-edits undo`. Undo is a reverse event, never a rewrite. New event type `todo.reopened`, the reverse of `todo.closed`, added without a `v` bump.
- Import: `import-1x` previews; `import-1x yes` reads `build-progress/<branch>.md`, `walk-progress.md`, `claims.md`, `.crav1/todos.md` and `.crav1/todos.local.md` (and a 1.x `tasks.md`, so events can name tasks by id), appends matching events through the engine, removes the files, writes the views, and commits those paths in one commit. Personal todos go to `.crav1-2/events.local.jsonl`, which folds with the main log and is never committed. Items already in the log are reused, so a second run is a no-op.
- Fix: `import-1x` now records a merged pull request when git shows the merge commit's time in UTC with `Z` (it failed on Python 3.10).

**What stays**

- `sot/facts.md`, `decisions.md`, `assumptions.md` and the note pages keep their own banner and are still written by `rebuild-views` (and now also by `view`).
- The 1.x-file readers (`ready-check`, `todo`, `link-to-spec`) still read the 1.x files; moving them onto the log is left for a later alpha. Their single-spec output is already clear about its spec, so it shows no breadcrumbs.
- Walk step stamps in `walk-progress.md` have no 2.0 event and are not imported; 2.0 reruns parts by content fingerprint. A merged pull request whose merge commit git cannot show is reported, not recorded.

**Tests**

- `v2/tests/test_spec_views.py`: the three spec views with the header, `view` twice changes nothing, merge seen twice, answers, approvals, claims, renames, an authored `tasks.md` kept, and a spec fingerprint unchanged by a tick, a merge and a claim.
- `v2/tests/test_crumbs.py`: task, todo and branch breadcrumbs, `(no branch)`, renames, shortening, no `|`.
- `v2/tests/test_sot_views.py`: the four `sot/` views with the header, index links, waves, live claims only, todos and ready with breadcrumbs.
- `v2/tests/test_view_commit.py`: what git ignores, rebuild after any command, and a conflicting view rebuilt from the log.
- `v2/tests/test_hand_edits.py`: a hand tick recorded once with an undo line and undone by a reverse event; a label change; a log change that is not an edit; a deleted line raising one card, then record and undo; a new line; moved lines; a todo tick; plain output.
- `v2/tests/test_import_1x.py`: a fixture repo with all four kinds of 1.x record file: preview writes nothing; `yes` writes matching events, keeps personal todos in the personal log, removes the files in one commit; a second run is a no-op.

## 2.0.0-alpha.11 (2026-12-09)

Events log layer.

What changes for you: `.crav1-2/events.jsonl` becomes the one record that later views are built from. Only the engine writes it, through one command, `python -m crav1_2 append <type> --field value ... --by <writer>`. Every item gets a stable id, the log is ordered by what each writer saw instead of by clock, and a log from a newer engine still loads. Nothing you see in `sot/` or in a spec changes yet; the views that read the new events come in 2.0.0-alpha.12.

**What happens**

- Append: `append <type> --field value ... --by <writer>` writes one line. The engine fills the event `id`, `after`, `at` and `for` and checks the line; `--by` is engine, walk, chain, fuku, or hand. An unknown type, an unknown field, a misshaped id or a wrong writer is refused with a plain message. An event id already in the log with the same content is a no-op (before, a repeated id was refused); the same id with other content is refused. The engine's own words write through the same path, and `append` with no type still reads JSON lines on stdin.
- Ids: items get a ULID with a kind prefix (`task_`, `branch_`, `pr_`, `slice_`, `question_`, `claim_`, `todo_`, `design_`, `stage_`, `approval_`, `decision_`), never a counting id. A creating type gets a new id when the item field is left out. Views can show a short handle such as `D-1JA6`. Counting ids from earlier alphas map once, on read, to new ids every machine computes the same; the state lists them under `legacy_ids`. The lint reports `id-clash` when one event id has two different lines or two events create the same item.
- Order: every new line names in `after` the last event its writer saw. The fold follows that chain and falls back to UTC time and id only between events that did not see each other. `merge=union` stays in `.crav1-2/.gitattributes`; a log merged from two branches folds the same in either line order.
- Tolerance: a reader skips an unknown event type or field with one warning per run and reads the rest; before, the whole log was refused. `v` stays 1 and goes up only when a type changes meaning or a key is removed.
- Time: appended lines say `at` in UTC with `Z`; views show local time. Facts from outside carry `seen` (git, host, walk, user), and a fact recorded twice keeps every `seen` value.
- Never rewritten: `.crav1-2/snapshot.json` caches the folded state up to one event id. `init` writes `.crav1-2/.gitignore` so the cache is never committed; writers refresh it, and deleting it changes no output. The new `log` word prints the log in true order with repeated lines skipped, and writes nothing.
- Event types: 25 new types in six groups, with their fold: branches and pull requests (`branch.created`, `pr.opened`, `pr.merged`, `pr.closed`, `branch.deleted`); tasks and verify (`task.created`, `task.changed`, `task.ticked`, `task.unticked`, `task.removed`, `verify.recorded`); identity (`slice.created`, `item.renamed`); questions and approvals (`question.opened`, `question.answered`, `approval.requested`, `approval.recorded`, and `answer.matched` by question id); claims and todos (`claim.taken` with `until`, `claim.released`, `todo.added`, `todo.closed`); designs and stages (`design.opened`, `stage.defined`, `stage.changed`, `stage.settled`). A claim past its `until` counts as gone with no clean-up event. A stage needs another look when a decision it reads moved after its last settle, and the state names that decision; no event writes it. The 19 existing types keep working.

**What stays**

- Lines written by 2.0.0-alpha.10 and earlier (no `after`, no `for`, `at` with an offset, `run`, counting ids) load unchanged and are never rewritten.
- The engine's existing words still mint their own counting ids for notes, facts, gaps, cards, decisions, assumptions and items; moving them to the new ids is left for a later alpha.
- Not in this alpha: hand-edit detection, generated views (tasks, verify, status, the new `sot/` lists), breadcrumbs, and the one-time import of 1.x record files.

**Tests**

- `v2/tests/test_append.py`: `append task.ticked --task <id> --by walk` writes one full line; the next line names it in `after`; created items get ids; lists and numbers; seven refusals in plain words with nothing written; a repeated id changes nothing; stdin and typed appends share one path.
- `v2/tests/test_ids.py`: prefixed ids for every kind, handles, the stable legacy mapping, and the id-clash lint.
- `v2/tests/test_order.py`: the chain beats a wrong clock, the time-and-id fallback, two branches in either line order, a hand-made loop, and a real git union merge of two branches.
- `v2/tests/test_tolerance.py`: an unknown future type and unknown fields load, warn once and fold the rest; a higher `v` and strict writes are refused.
- `v2/tests/test_time.py`: UTC with `Z`, offsets ordered as UTC, old lines not rewritten, and the `seen` values.
- `v2/tests/test_event_types.py`: a valid sample and refusals for every new type, and the fold of each group, including a merge seen twice, claim expiry and renewal, and a stage that needs another look.
- `v2/tests/test_snapshot.py`: the cache is gitignored, rebuilt after deletion, used only while new lines chain on, and changes no output; `log` prints true order without repeats; an alpha.10-style log loads unchanged.

## 2.0.0-alpha.10 (2026-12-05)

Engine stamp refresh.

What changes for you: `.crav1-2/engine.json` now says which engine last used the repo. Before, a project could keep an old stamp (2.0.0-alpha.3 while 2.0.0-alpha.7 ran), and a word that did rewrite it could write an older version over a newer one and change its line endings, so git warned about LF and CRLF. Now a word that writes brings a stale stamp up in the same run and says so in one line of its ending; a word that writes nothing warns once with the exact command. An older engine never touches the stamp.

**What happens**

- When the running engine is newer than the stamp, every word that writes into the repo changes the stamp's version value as part of that same run: event appends, add-to-sot keep, link-to-spec, the scenarios conversion, todo, the session words, `rebuild-views`, `part-finish`, and `part-reopen`. The ending adds one line, `Engine stamp: 2.0.0-alpha.3 to 2.0.0-alpha.10 (one line in .crav1-2/engine.json).`, and a word that returns a `wrote` list lists the stamp, so the change is visible before commit. JSON replies also carry the line as `engine_stamp`.
- A run that writes nothing (the ready check, show-sot, show-state, lint, the flow words, a dry run) prints one warning line with the command, `python -m crav1_2 stamp yes`, once per run, after the `Run next:` block. It writes nothing.
- New word `stamp`: shows the one-line change (`-` old line, `+` new line) and writes nothing. `stamp yes` writes it and says so. Equal versions: nothing needed. An older engine: the stamp stays and the reply says to install the newer engine.
- When the running engine is older than the stamp, nothing writes the stamp, and the ending says an older engine ran. Equal versions print nothing.
- Versions compare in semantic-versioning order, numbers as numbers: 2.0.0-alpha.10 is newer than 2.0.0-alpha.9, a release is newer than its alphas. `version_key` in `crav1_2/version.py` is that ordering.

**Safe write**

- Only the version value changes. Other fields, their order, and the file's layout stay byte for byte. The write goes through a temporary file and a rename.
- Line endings: an existing stamp keeps its own (a CRLF file stays CRLF, an LF file stays LF). A new stamp from `init` follows the repo-root `.gitattributes` `eol` for that path, else the event log's endings, else the platform's. `git add` gives no LF/CRLF warning for the stamp and `git diff --check` stays clean, under `core.autocrlf`, under `eol=crlf`, and with no conversion.
- A stamp the engine cannot read (not UTF-8, not JSON, no version) is refused with a plain message that names `git checkout -- .crav1-2/engine.json`. It is never overwritten, and a word that would write stops before it writes anything. A word that writes nothing warns instead.
- The allowed-path rule is unchanged: `.crav1-2/engine.json` was already an allowed write, and it is the only write this adds.

**Design choices**

- The minimal version: the check sits in the four write funnels of `crav1_2/paths.py` (`guarded_write`, `guarded_append`, `guarded_convert`, `guarded_todo_append`), so "writers refresh, readers warn" follows from whether a run actually wrote, not from a per-word list. A todo in a repo with no stamp writes no stamp.
- `append`, the session words, and `rebuild-views` used to rewrite the whole stamp on every run. That rewrite is gone: it could downgrade a newer stamp, dropped other fields, and always wrote LF.
- The confirm option is the word `yes`, not `--yes`: the engine refuses dashed options.
- A re-run of `init` on an existing stamp follows the same rule (refresh, never downgrade) instead of rewriting the file.
- Left out on purpose: `.crav1-2/.gitattributes` keeps its fixed LF bytes, so under `core.autocrlf=true` git still warns about that one file on the first add. The event log is still appended with LF.

**Tests**

- `v2/tests/test_stamp.py`: a project stamped 2.0.0-alpha.3 with the engine at 2.0.0-alpha.10. Append, rebuild-views, add-to-sot keep, a session word, `part-finish`, and `init` again refresh and say so once; eight read-only runs warn once with the exact command and write nothing; `stamp` is dry until `yes`; `--yes` is refused; an older engine never writes and warns; equal versions are silent; the version order; CRLF and LF kept, a new file following `.gitattributes`, and git's own warnings and `git diff --check` checked in real repos; five malformed stamps refused and left untouched by five writers; the same events log folds the same with and without the stamp change, and two branches (one refreshes, one does not) merge the log and the stamp cleanly.

## 2.0.0-alpha.9 (2026-12-05)

Scripts before the LLM, parts 1 and 2.

What changes for you: work a script can count or check is now done by the engine, and the model gets the engine's short result instead of the raw files. The link command's gap finder no longer reads `tasks.md`, the spec, or the notes; it reads one script result. Mail capture hands the extractor one short object per message instead of the raw mail, and the engine dates each passage and drops signatures itself. The scenario lint names each problem with its line, and the ready check shows those problems. Two new words read CI checks and review threads from GitHub or Azure DevOps.

What stays read-only: the ready check, `mail-messages`, `ci-status`, `pr-threads`, `lint`, and the scenario listing write nothing. A host that cannot be read is reported in plain words and is never a failed check. add-to-sot and link-to-spec still write only after their usual card or yes.

**One shared parser**

- `crav1_2/slice_parse.py` reads task rows (checkbox, id, text, `(after: ...)`, `(PR n)` notes and the merge mark, `(verify: ...)`, `(branch: ...)`, `(map: ...)`), `## ` sections, the plan `Reviewed:` line, open questions with their `Blocks:` line, and pull-request numbers. Its output is plain data that prints as short JSON. The rules are the shared contract in `docs/slice-parse.md`.
- Every engine reader now uses it: the ready check's readers, the release gate, the hold reader, add-to-sot's question list, task names, the flow part fingerprints, the section a link-to-spec write goes into, the `Waits on` insert, todos, and the branch map. Before, nine task-row patterns, six section cuts, three open-question readers, and six pull-request-number patterns did this work.
- A pull-request number counts only from the record's own field: a task row's `(PR n)` note, or a walk record's `PR:` line and step results. A number in a title, a `Tasks:` line, or free text never counts.
- Corrected readings, each with a test that names the old reading: two spaces after the box is a task; `Blocks: the whole slice` holds every open task; `(after: T1)` on an open row does not reopen a ticked T1; an answered question takes no answer and holds nothing; the engine's own `Blocks: T2 <!-- crav1-2:item ... -->` line holds T2, not the whole slice; an indented `Blocks:` line without a dash is read; `## Risks (from review)` is the risk section; a star bullet or a row in a code fence is not a task.
- The parser reports a wait or a hold that names a task `tasks.md` does not have, and an open question with no `Blocks:` line.
- Parity tests compare each replaced reader with a frozen copy of the old one on every existing fixture and 200 seeded sweep slices.

**The gap finder gets a script result**

- `link-to-spec` no longer writes the notes, a narrowed spec, the decisions view, and the whole `tasks.md` to temp files for the gap finder to read. The engine reads them with the shared parser and returns `finder_input`: counts, the note passages, the spec and plan section titles, the open questions with what they block, the open task ids and names, related decisions, and for each passage the spec lines that share its words, quoted, with the reason (or `no spec line shares its words`). No file body travels beyond those quoted lines. `finder_files` is gone.
- The agent gets `finder_input` and no file. Its output contract is unchanged (a test freezes it), and so is the engine's check of its JSON. One check is added: `holds` must name a task that `tasks.md` has.
- Each link-to-spec reply carries `model_use` next to `wrote`: `script_result` (the reply JSON), `raw_files` (files the reply hands the model to read; now 0), `echo` (text the skill prints as it is), and `judgment` (the finder JSON and card words that came back). A coarse estimate: characters / 4, rounded up (`crav1_2/measure.py`). The CLI counts again after reminders and the todo card are attached.

**Mail capture uses the engine's one mail parser**

- `crav1_2/mail_parse.py` is the one place that splits a mail file into messages, reads each message's date, and finds signature, sign-off, boilerplate, and quoted-history lines. CRLF and LF mails give the same result. add-to-sot's stamping and the new word use it; `intake.py` no longer parses mail itself.
- New read-only word `mail-messages <file>`: one short object per message (`n`, `who`, `when`, `paragraphs`), with headers, signatures, boilerplate, quoted history, and secret values already left out. The add-to-sot skill gives the extractor this list instead of the raw mail, and no longer asks the model to set a mail `when` or to drop signatures.
- A mail passage's `when` is always the date of the message that holds the quote; a value the extractor sent no longer survives. A quote found only in a signature or boilerplate block is dropped (a know-about cite on it goes with it).
- Nothing is guessed. A quote in a message with no readable date gets no time. A quote the parser cannot find keeps the time it was given, marked not checked. Both are listed in the reply's `mail` report and in `mail_text`, which the skill prints after the ending. Before, a quote the parser missed kept the model's date silently.
- A sign-off followed by a lowercase sentence (`Thanks, this works.`) is no longer dropped as a signature. A message that opens with `Thanks!` keeps the rest of its words. An Outlook `Sent:` date line is read.

**Given/When/Then checks with their line**

- The audit's "not checked" scenario stub was already gone: since 2.0.0-alpha.8 `crav1_2/scenarios.py` parses scenarios and the ready check lists those without a test. This build finishes that parser instead of adding a second one.
- New findings: a scenario with no Then (`scenario-then-missing`), a step that names an id the spec does not have (`scenario-ref-unknown`; scenario, constraint, question, and screen ids), and a malformed keyword (`given`, `Then:`, a keyword with no text). The existing checks stay: missing and duplicate ids, Given, When, and Then in that order, a keyword in another language, a MUST inside a scenario, and the example table.
- Every finding carries its own line (before, a keyword problem pointed at the heading), and findings are sorted by line. Each step keeps its line in the parsed data. `scenario_report` returns the scenarios and findings as plain data plus a short `text`. `lint` adds a `text` field. CRLF and LF specs give the same report.
- The ready check lists the slice spec's scenario findings under `scenarios.problems` and in its text, next to the scenarios without a test. It still writes nothing, and the findings do not change its result.

**CI status and review threads are script reads**

- New read-only word `ci-status <pr>` (or `ci-status branch <name>`): each check's name, state, whether it is required, and its link. GitHub through `gh pr checks` and `gh run list`; Azure DevOps through `az repos pr policy list` and `az pipelines runs list`.
- New read-only word `pr-threads <pr>`: each review thread's id, author, file and line, the first line of its body, and whether it is resolved. GitHub through a GraphQL query in `gh api graphql`; Azure DevOps through `az devops invoke` with `GET`.
- The host comes from the pull-request URL or the git remote. Only those read subcommands run, as argument lists with no shell, under a timeout. When the host cannot be read, the reply says why in plain words (`read: host-unreadable`) and exits 0: that is never a failed check.
- `from-file <json>` reads a recorded result instead of the host, so tests and offline runs need no network. Options stay words: it is `from-file`, not `--from-file`.
- Both words write nothing and end with one `Run next:` block. They are not wired into the ready check, which still reads local files only.

## 2.0.0-alpha.8 (2026-12-03)

Phase 4, part 1: granular parts and the tighten-and-plan flow.

**Granular steps**

- A step is split into small parts. Each part has an id, a plain name, what it reads, and what it writes. Reads and writes are declared data in the flow file.
- An input is a spec section by heading (`spec:Constraints`), a spec line or scenario by id (`spec-id:AC1`), a plan section, all task rows or one row, the open questions, the SoT notes, or the decisions.
- The first parts are the ones that caused loops, not finer: tighten the goals and scope, tighten the acceptance checks, tighten the constraints, settle the open questions, plan the approach and risks, and cut the tasks.
- A finding names the part and what it touched. The user does not pick the part by hand. A rerun of one part uses the same planner as a full run.

**Reopen only what a change touches**

- The rerun plan comes from the declared reads and writes. A part reruns when the finding names it, when it has not finished, when it was reopened, when something it reads changed since it last finished, or when an earlier rerun part writes something it reads. Every other part is skipped, with its reason.
- Inputs are fingerprinted by content, never by file time. Touching a file, changing a section no part reads, and switching CRLF and LF rerun nothing.
- One changed section reruns only its readers and what follows from their writes. Changing the constraints reruns three parts, not six.

**Walk record by part**

- New event kinds `part.started`, `part.finished` (with the fingerprints of what the part read and wrote), and `part.reopened` (with the reason and the finding). They are added to events schema 1. Old logs load as before, and the generated `sot/` pages do not change.
- A part's state comes from its events only. Two logs merged in any order fold to the same states.
- Every printed line names a part or an input plain name first, code in parentheses: `Tighten the constraints (tighten-constraints)`, `Constraints (spec:constraints)`.

**Flows as executable YAML (D7)**

- The flow file format, a loader, and a checker. The checker lists bad YAML with its line, an empty flow, an unknown input kind, a write no file owns, an unknown part in `after`, two writers with no order, and a cycle.
- `crav1_2/flows/tighten-and-plan.yaml` is the first flow. The installer copies it with the engine.
- The flow file is parsed by `crav1_2/flow_yaml.py`, a small YAML subset reader in the standard library. The engine had no YAML reader and adds no dependency. Anchors, tags, block text, and flow mappings are refused.
- Engine words: `flow show <name>`, `flow check <name|path>`, `flow plan <name> <slug>` with `finding <part> <what>` or `changed <input> ...`, and `parts <slug>`. They print text and end with one `Run next:` block.
- New skill `/crav1-2-flow-plan`, read-only, installed for Cursor and Claude Code. Codex stays skipped. The skill body picks a branch from the first word and loads only that branch's reference.
- `docs/flows.md` is an index with one page each for the format, the planner, and the events.

**Read-only**

- Everything above is read-only, except `part-finish` and `part-reopen`. Each appends one event and refuses an unknown flow, slice, or part. They exist for the later parts. No skill runs them yet, and nothing writes `part.started` yet.
- The engine does not write `spec.md`, `plan.md`, or `tasks.md`.

**Left for parts 2 to 4**

- The smoother question walks and less ceremony (part 2).
- The what-have-I-missed gates (part 3).
- Partial ready, in a later part. Nothing in this part stubs it.

## 2.0.0-alpha.7 (2026-12-01)

Phase 3: the engine owns slice state with a read-only ready check. This version follows the released 2.0.0-alpha.6 and keeps the alpha.7 number on purpose.

- `python -m crav1_2 ready-check <slug>` reads a 1.x slice (`spec.md`, `plan.md`, `tasks.md`, `verify.md`, `claims.md`, `build-progress/`, `walk-progress.md`) and `.crav1-2/events.jsonl`. It says which tasks are ready, which wait and on what, and which open questions block. It writes nothing.
- The rules are the 1.x ready check's, reimplemented in the engine and applied in the 1.x order: done and needs verify, no plan, question, risk, and approval holds, dependency order and cycles, claims, merge waits, same-branch pushed and verified work, branch loops, merge deadlocks, open pull request holds, walk starts, release gates, held dependents, the counts, and the result. No 1.x script is imported.
- The word `compare-1x` also runs the installed 1.x ready check on a temporary copy of the slice, with host lookups off. It prints both results and every difference in plain words, the task's plain name first and its id in parentheses.
- A blocking question that the SoT already answered (`answer.matched`) shows that note and passage, and the ending names `/crav1-2-link-to-spec`. The question stays open and still blocks.
- A broken `walk-progress.md` is refused, as in 1.x. A broken event log is listed as a problem, and the result still comes from the 1.x files.
- New skill `/crav1-2-ready-check`, read-only, installed for Cursor and Claude Code. Codex stays skipped.
- Scenarios without a test use the phase-2 parser. `scenarios_without_tests` reads the slice `spec.md` through `ready_check_rows` and lists each scenario whose test is empty. This build does not look for a covering test, so every parsed scenario is listed.
- `docs/ready-check-parity.md` maps each 1.x rule to its 2.0 home and lists the differences left on purpose: no host lookup, no git, no step-stamp drift, nothing written.
- A file that is not UTF-8 stops the check, as in 1.x. A build-progress file that is not UTF-8 is skipped and listed as a problem; 1.x stops on it.
- Seventeen synthetic contoso slices and a seeded random sweep check that 2.0 and 1.x give the same result.
- `docs/parity-ledger.md` lists every 1.x function and where each lives in 2.0, grouped into capabilities. The owner reviews the Capabilities table and the Needs your call list; builds and tests work from the function rows, each under one capability. The owner's 26 decisions of 2026-12-02 are applied: 33 rows dropped with a reason, 24 new rows added as `not yet`, homes planned for the rest, and two 1.x reference page fixes queued. A row is `ported` only when a named 2.0 test proves it. Each 1.x release adds its new functions the same day, under an existing capability or a new one flagged in Needs your call. A function is dropped only by an owner decision. Docs only; no engine change.

## 2.0.0-alpha.6 (2026-12-01)

Phase 2, first build.

**Readable references**

- Every card and text the engine prints names a coded item by its plain name first and its code after it, in parentheses: `Add login page (T3) waits on Approval from person A (C2)`. That covers tasks, constraints, scenarios, facts, decisions, assumptions, items, cards, gaps, passages, notes, and todos.
- A tight line (a card's Why, an Also recorded line, a list) uses a short name and the code. It never shows a code on its own. An item with no known name shows its kind, for example `Unnamed task (T9)`.
- One helper, `crav1_2/refs.py`, does the formatting. It reads task names from `tasks.md`, labelled lines such as `- C2: ...` and `### AC1: ...` from `spec.md`, and the rest from the event log.
- Codes stay searchable and typeable. A finder hold may be `T1` or `Keep the feed (T1)`. A todo may be named `td-ab12cd` or by its readable form.
- The note page shows a passage as its quote, then its code: `"The window opens on Monday." (p-001) · chat · person A`. Facts, decisions, and assumptions pages lead with the name. A Waits on line names the open question: `Waits on: Can partner B's static address be… (D-0001)`.
- Lint and show-sot broken-pointer messages name the item too. A finding's `id` field keeps the bare code.

**Acceptance checks as scenarios**

- The 2.0 spec template (`crav1_2/templates/spec.md`, printed by `spec-template`) writes behaviour checks as Given/When/Then scenarios with stable ids: `### AC1: name`. MUST rules and non-functional limits stay plain bullets.
- A data variation is one scenario. A step names a `<column>`, and an `Examples:` table follows (Scenario Outline style).
- The keywords Given, When, Then, And, But, and Examples stay English, also in a Swedish spec. The kit assumes no test framework: a scenario is plain spec text.
- The engine parses scenarios and their ids. `lint` now also checks every spec's scenarios: a duplicate id, a missing id, steps that are not Given, When, Then in order, a keyword in another language, a MUST inside a scenario, and an example table that does not match its steps.
- `/crav1-2-scenarios <slug>` lists the scenarios and the plain statements and offers one card that turns old 1.x acceptance checks into scenarios: `convert-all`, `pick-some`, or `skip`. The card shows each old check and the scenario it becomes. The engine writes on yes. It never tells the user to edit the file. An id the old check had stays, so task marks such as `(spec: AC1)` still point at it. A MUST rule or a limit is never converted. The write is refused when the spec changed since the card.
- The ready check that flags a scenario without a test is phase 3. `ready_check_rows` is its hook. Every row has `test` set to none in this build.

**Team and personal todos**

- `/crav1-2-todo` keeps team todos in `.crav1/todos.md` (committed) and personal todos in `.crav1/todos.local.md` (listed in `.crav1/.gitignore`). Personal is the default, also for every auto-captured todo.
- Both files are append-only. Each line is one change, and the newest line for a todo wins. A line is one append, so parallel sessions do not overwrite each other. `.crav1/.gitattributes` gets `todos.md merge=union`. When `.crav1/.gitignore` is `*`, the kit adds `!todos.md` so the team file is still committed.
- The team file never holds a customer's or a person's name. An e-mail address, an @handle, and a name the project already knows (SoT speakers, git authors, the git user) are refused there. Placeholders such as person A are fine.
- The kit cannot fire on its own. Reminders show at session start (`todo reminders`, which writes nothing) and under the endings of add-to-sot, link-to-spec, and scenarios.
- Auto-pickup: a passage labelled `todo` or `open`, and an open question a link-to-spec run wrote, are proposed in one card at the ending (`add-all`, `add-team`, `pick-some`, `skip`). Nothing is added until the answer.
- A todo is done when its task is ticked, its pull request is merged (a merge commit `Merge pull request #N`), or its approval item has an `Approved:` line. A task such as `(T3)` or `PR #12` in the text is picked up. Lists show it as done without writing. `sweep`, and every todo write, records the close line.
- A todo is not a task. A todo that names a spec and reads like work gets a `move` offer. The move card (`to-spec`, `to-plan`, `keep-todo`) closes it as moved and names the 1.x command. It does not edit the spec.
- `todo reminders` and `todo list` never read stdin, so a session-start check cannot hang.
- A todo line with a field of the wrong type is skipped, so one bad line in the team file does not break a run. A close stamped before its add (clock skew) still counts. A todo path or a converted spec that goes through a symlink is refused.
- The conversion keeps CRLF and every other line byte for byte. It removes a check's indented continuation lines with it, skips fenced text, and never reuses an id that a 2.0 line already holds. A todo auto-closes on approval only for a full 1.x `Approved:` line from the item's person.

## 2.0.0-alpha.5 (2026-11-28)

Session fixes on the alpha.4 engine.

- `references/capture.md` has a passage field table: kind, who, when, quote, label, answers, path, lines, and the know and note fields.
- A mail passage takes the date of the message that contains the quote. The import date and the thread's first date are not copied onto every passage. A quote in two messages, with two dates, is refused. The reply names the candidate dates.
- add-to-sot JSON is compact. It omits `note_markdown` and `events`. The word `verbose` keeps them. The word `plain` prints text instead of JSON. The skills say not to pipe or redirect the engine output.
- `added_by` is the runner. A placeholder such as person A is refused. When the passed name is a placeholder and `git config user.name` is a real name, that git name is recorded.
- show-sot warns in the reply when a note file is missing, a passage anchor is gone, a know cite is not a passage, or a fact points at a missing note or passage. It still writes nothing.
- A relative source path resolves under the project. An absolute path is used as given. A file that exists only in the working directory is not used. The reply asks for a project path or an absolute path.
- The extractor drops a signature, a sign-off, confidentiality or unsubscribe boilerplate, and an empty quoted line. A note that would have no passage left is refused.
- When every finder item is covered, and the note still speaks to an open question that holds a task, the ending names `/crav1-2-link-to-spec`. It does not say nothing needed, and it does not record the read.
- An `about-` header keeps an acronym the notes already use, and it keeps the case in the word. `about-api` is `# About API` when the notes say API.
- Kit 2.0 merges never use squash. `/crav1-finalize-commit`, the build walk, and `/crav1-merge-pr` use a merge commit. The skills and the walkthroughs say so.

## 2.0.0-alpha.4 (2026-11-27)

`/crav1-2-add-to-sot` mail capture.

- A passage time may be `HH:MM` or a date and time (`2026-11-24 15:57`), with an optional zone. `HH:MM` stays valid. The note shows the full value. A mail passage carries the day.
- The Added line uses the date the note is written and the person running the command (`git config user.name`, or the name the skill passes). The source date stays on Date. `added_by` is never a speaker label.
- A mail file passed as `source`, or as a `.eml` word, is copied as an original. Secret values are removed. The note points at that file.
- Quotes in a project's `sot/` keep real names. Only secret values are removed. The engine does not redact personal names. No project opt-in for anonymising exists, so none was added.
- Until 2.0 and 1.x split, a capture that does not already hold a matched answer suggests `/crav1-add-to-spec` for the same source. The suggestion is not run. A matched answer still suggests `/crav1-2-link-to-spec`.
- A finder item's `note` may be the id (`2026-11-25-outbound-channel`) or the command word (`note-<id>`). The engine keeps the id. The gap-finder agent is told to write the id only.
- When every finder item is covered and there is no card, the ending is `Run next: nothing needed; the spec already covers this note.` Dry-run returns that ending and still writes nothing.
- The engine writes the finder inputs to a temp folder and returns `finder_files` (notes, spec, decisions, tasks). The reply does not carry the spec body. The spec file keeps sections that share the note's words, plus open questions; no match keeps the whole spec. The files are outside the session JSON because the path guard allows only that JSON under `.crav1-2/sessions/`.

## 2.0.0-alpha.3 (unreleased)

`/crav1-2-link-to-spec` and `crav1-2-gap-finder-agent`. Phase 1 is complete. Not released. No tag.

- link-to-spec reads SoT notes that have not been read against one 1.x spec. Words: none, `note-<id>`, `dry-run`, `resume`, and `park`.
- The gap-finder agent returns JSON. The engine checks it. Each affected item is covered, silent, conflicting, or vague, with cited passages, impact and uncertainty (1-3), what it holds, and proposed text.
- The engine builds the cards and ranks them. A card has 2 to 4 hyphen-only options, each with an impact and an undo, plus skip. A recommendation needs a cited fact. Otherwise the card names the missing fact and who could give it.
- Low-impact gaps that do not say MUST share one card: `accept-all`, `change-some`, or `skip`. MUST is never written on an `asm:` item.
- Questions recorded by `answer.matched` share one card: "These N open questions have answers in the SoT", with `close-all`, `pick-some`, or `skip`. Each closed question gets one decision and an `Answered:` line.
- Write-back adds only `crav1-2:item` lines. No 1.x line changes. `dry-run` writes nothing. `park` and `resume` use the session file, including from a fresh chat.
- A read is recorded as `note.read`, so a later run does not ask the same note again. Installs the skill and the agent for Cursor and Claude Code. Codex stays skipped.

## 2.0.0-alpha.2 (unreleased)

`/crav1-2-add-to-sot` and `/crav1-2-show-sot`. Not released. No tag.

- add-to-sot writes one note, copies originals after secret redaction, appends `note.added`, and rebuilds the views. Kind words combine. `from-sources` writes a thin note and copies nothing. `dry-run` writes nothing. A missing word stops and lists the valid words.
- `this-session` proposes findings, answers, decisions, and open items. One card (`keep-all`, `pick-some`, `stop`) comes before the write. Claude Code and Codex quotes are checked against the session file. Cursor says the quotes were not checked. An answer is recorded with `answer.matched` and the question stays open. A second run adds only new passages (`note.extended`). A parked run resumes from its session file.
- show-sot reads the index, facts, decisions, assumptions, or one topic. It writes nothing.
- The source-extractor agent returns passages and know-about answers. The engine assigns passage ids.
- Installs the skills and the agent for Cursor (local plugin `crav1-2`) and Claude Code. Codex stays skipped.

`/crav1-2-link-to-spec` is not in this version.

## 2.0.0-alpha.1 (unreleased)

The first 2.0 skeleton. Not released. No tag.

- Event log schema v1, append-only, with ULID ids and an ISO time with an offset.
- Fold drops a duplicate id and gives a different body that shares an id a run suffix. Two streams merged in any order fold to the same state.
- Generated `sot/index.md`, `sot/facts.md`, `sot/decisions.md`, and `sot/assumptions.md`. Note pages render passage anchors from the log.
- Session files (`open`, `parked`, `ended`) and `.crav1-2/engine.json`.
- Path guard for the paths 2.0 is allowed to write. 1.x marks and 1.x lines stay put.
- User-level install, uninstall, and status. Codex is skipped because 1.x has no user-level Codex path.
- Alpha `/crav1-2-help` stub, so the install can be checked.

`/crav1-2-add-to-sot`, `/crav1-2-show-sot`, `/crav1-2-link-to-spec`, and this-session are not in this version.
