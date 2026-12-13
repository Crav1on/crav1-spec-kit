# Merge the base into the branch (1.218.0)

Read this for `/crav1-build-walk merge-base <branch>`, and for step 5 in [steps.md](steps.md). Say "merge the base into the branch", never "rebase". Since 1.221.0 a branch that is behind merges the base in before its pull request opens, so the diff does not move after it opens; the same step runs again before the merge when the base moved since.

First step: the plan command in step 1 below; its `state: not-behind` records `nothing-to-do`.

1. `<interpreter> -X utf8 scripts/merge_base.py plan --root <spec folder> --branch <branch> --code-repo <code checkout> --base <base>`, as `crav1-docs/reference/running-scripts.md` says. `<base>` is the repo's `Merges into` branch from `docs/system/repos.md`, else `develop`. Say its `line`: the incoming commits, each by its subject with the short hash at the end. `state: not-behind` records `nothing-to-do` and moves on.
2. Show its one `card`. The yes covers the merge, the checks and the push.
3. On `yes`: `<interpreter> -X utf8 scripts/merge_base.py run --root <spec folder> --branch <branch> --code-repo <code checkout> --base <base> --yes`. Add `--skip-checks` only when the invocation has the word `skip-checks`. The checks are on by default.
4. Say its `line` and `checkout_line` as they are, for example `Merged develop into the branch (88c478c). Checks passed: npm test. Pushed feature/some-feature. The checkout is on feature/some-feature. You started on main.`
5. When it has a `switch_card`, ask it. On the recommended option, run its `command`.

Stops, each said in one plain line from the script, nothing pushed:

- `dirty`: the code checkout has uncommitted changes.
- `conflict`: the merge was undone; the line names the files.
- `checks-failed`: the merge commit stays local. Show the `checks.tail` lines that say what broke, then stop. Do not push and do not retry.
- `push-failed`: the line has git's reason. Never force-push.

The checks come from the plan's `Checks:` line (`Checks: <command>; in: <folder>; setup: <notes>`), which `/crav1-plan-from-spec` writes. Do a `setup:` note yourself first only when it is a local start such as a container; otherwise say it and stop. No `Checks:` line: the script says so and pushes after the merge.

The script records the `merge-base` step in `build-progress/<branch>.md`. Commit that file as [progress.md](progress.md) says.
