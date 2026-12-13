# crav1-merge-pr: after merge

Read only when the pointer in `SKILL.md` sends you here. Moved word for word from `SKILL.md` in 1.71.0; the rules are unchanged.

## After it merged

**Merged since sync (1.194.0).** After the merge is confirmed, for each spec that names the merged branch, run `scripts/merged_since_sync.py check --spec <spec.md> --code-repo <code checkout> --base <Merges into> --merged <source>=<merge commit>` in `crav1-add-to-spec` (the one shared check; `--merged` finds the merged branch through its merge commit once the merge deleted it, 1.217.0), as `crav1-docs/reference/running-scripts.md` says. It fetches origin once first (1.196.0; `--no-fetch` skips it), prefers `origin/<branch>` over a stale local branch, catches a tip that is already merged, and compares each branch in the spec's `Synced at:` lines with that branch's base, found per branch (1.195.0): `--base`, which callers pass as the repo's `Merges into` branch from `docs/system/repos.md` when it names one (leave `--base` out otherwise), then that `Merges into` column, then the base branch's own `Synced at` line, then `origin/develop`, then the default branch and writes nothing. When `offer` is `take-in`, ask its one yes card with its `question` and two `options`. On yes, Open `../crav1-add-to-spec/SKILL.md` for its `command` and follow the PR or branch step inline with that skill's own confirms, then run its `after_yes` (`merged_since_sync.py stamp ... --yes`) to move `Synced at` to the merge. On `not now`, write nothing. Either way the run ending follows. With no card (`not-merged`, `already-synced` or `skipped`), say nothing.

**Spec lines and new threads (1.219.0).** After the merged-since-sync card, read `crav1-docs/reference/write-at-source.md` and follow **Spec lines after a commit or a merge** for each spec that names the merged branch (`--branch <target> --sha <merge commit>`; In the code, Synced at, Match and Trace lines), then **New review threads as Points** for the PR note. Each is one card, asked only when its count is more than 0. A bot or headless run prints the lines and Points as not asked and writes none.

Report the merge commit hash, the title, and `source` → `target`. Repeat the strategy: merge commit. On Azure DevOps, also say the merge commit has two parents. Reach this section only after that check passes.

When you only printed commands, stop after those commands. Do not invent a hash.

**Walk record (1.221.0).** When the merged source branch has a walk (a spec's `build-progress/<branch>.md`), read `references/walk-merge.md` and record the merge in the walk. Skip it when `/crav1-build-walk` opened this skill.

**Pipeline run (1.218.0).** When the merge card's trigger check found a trigger on the target, run `scripts/pipeline_run.py started --root <specs repo> --commit <merge commit> --branch <target>` as `references/pipeline-run.md` says and say its `line`. Not started yet or unknown is never a failed check.

**Spec branches (1.64.0).** After a confirmed merge, when the source branch is a work branch of one or more specs (named in a spec's `Synced at` lines, Match `Branch:` list or task `(branch: …)` parts, in this repo or in the sibling spec repo `/crav1-open-pr` finds), say once per spec: `<n> of <m> branches of <slug> now merged into <target>`, counted with the merged tests in skill `crav1-add-to-spec`, `references/branches.md`. When that was the last one: `<slug> is now merged across all its branches; run /crav1-verify-build-against-spec`. A branch several specs list is reported under each, and counted once per spec. **Sub-branches and reverts (1.68.0):** when the source branch carries `(into <spec branch>)` and the target is that spec branch, say `<n> of <m> sub-branches merged into <spec branch>` instead, with `left behind: <branch> (not in <spec branch>)` for any that never merged once the spec branch has reached the base; sub-branches never count toward the `<n> of <m> branches` line, and after the spec branch merges into the base you give the normal done line. A merged branch of the spec whose change was later reverted on the base shows `<branch>: merged, reverted on <base> (<revert sha>)`; report only, it doesn't change the done line. Both follow that file under **Spec branch and sub-branches** and **Reverted**. **Promotion (1.69.0).** When the spec repo has `docs/environments/promotion.md`, add the `Promotion:` line after the after-merge line, as skill `crav1-add-to-spec`, `references/branches.md` says under **Promotion**: per repo, the furthest environment reached and each later one not yet reached, as `on the branch that deploys to <env> (<branch>)` or `not yet on the branch that deploys to <env> (<branch>)`, release patterns as `on release/<x> (deploys to <env>)`, tag lines as `in tag <tag> (deploys to <env>)` or `not yet tagged`, the chain at the end, `Unclear:` for an unknown word with no `(after …)`, and `<branch>: not back on <base>` for a release fix. Branch reach, never `deployed to`. When a pipeline-sourced line is behind it, end with **Also check the latest pipeline-runs?** (**Check pipeline-runs** / **No, keep the git answer**); the choice word `pipeline-runs` runs the check without asking; headless without it gives the git answer plus `Pipeline runs not checked. Add the word: pipeline-runs.` Azure DevOps only, read-only; `az has no login` keeps the git answer. Report only: done stays merged into the base. Read-only: no file edits, no fetch, no status change.

**PR note (1.65.0).** After a confirmed merge, write or reuse the pull request's **PR note** in the specs repo, as `crav1-add-to-spec` `references/notes.md` **PR note** says (skill `crav1-add-to-spec`, `references/notes.md`): one note per pull request, `kind: pull request`, `source: PR <n> <repo URL path>`, filed by its created date (`createdAt`, or `creationDate` from the re-read), the description from the read above, a new `## Description as of <date>` section only when the description changed, the record's `State: merged` and `Ready: merged` lines (1.97.0; `references/pr-record-gate.md` **After the merge**; no `State on <date>` line any more), the personal-data and secrets check, and the four image options. A pull request that `/crav1-open-pr` made gets one too. The specs repo is this checkout when it has `docs/specs/`, else the workspace folder with `docs/specs/`, else a sibling `../*/docs/system/repos.md` with a row for this repo; write the note there, never commit it, and name its full path: `PR note: <full path> (written | reused | updated)`. When no specs repo is found, print the note with the path it would have. Run the notes index generator after the note changes. Name `/crav1-finalize-commit` for that note; do not run it.

## Local main

Run this only after a confirmed merge commit. On Azure DevOps that includes a completed pull request whose merge commit has two parents, counted with `git rev-list` or, when git cannot see the commit, the commits API. If that check stopped the skill, do not fast-forward.

When the working tree is clean, fast-forward local `main`:

```text
git checkout main && git pull --ff-only
```

Clean means `git status --porcelain` is empty, ignoring `agent-tools/`. If anything else is dirty, skip the checkout and say so. The merge on the host still stands.

When the pull request target is not `main`, use that target branch name in the same two commands. If the local branch does not exist, say so. Do not create it. If the pull is not a fast-forward, show the error. Do not `reset`, rebase, or force.

## Branches

1.217.0. The source branch is deleted with the merge, as the branch check in `SKILL.md` (**Source branch**) planned: `--delete-branch` on GitHub, `--delete-source-branch true` on Azure DevOps. It is kept when another open pull request uses it as its base, when it is a base branch, with `keep-branch`, or when the open pull requests could not be read. No other branch is deleted.

After a confirmed merge, check what is really on the remote: `git ls-remote --heads <remote> <source>`.

- Planned `delete` and the branch is gone: say the check's `ending`, for example `Branch: deleted feature/some-feature after the merge.`
- Planned `delete` and the branch is still there: say its `ending_if_still_there`. Do not retry the merge.
- Planned `keep`: say its `ending`, for example `Branch: kept feature/some-feature, because PR 12 (feature/next-step) is still open and uses it as its base. Delete it after that pull request merges or moves to another base.`

The local branch. `gh pr merge --delete-branch` removes it on GitHub. On Azure DevOps, after **Local main**, run `git branch -d <source>` when the branch was deleted on the host, the local branch exists, and it is not checked out. When git refuses because the local branch has commits that are not merged, keep it and say so in one line. Never `git branch -D`. A kept branch stays locally too.

The ending always has the one `Branch:` line: which branch was deleted, or why it was kept. When the branch was behind its base before the merge, the advice was to merge the base into the branch (for example merge develop into the branch), never a rebase.

## Tracker

Tracker-neutral. Do not change work-item links.

Do not read or write `work-item.md`. Do not pass `--work-items` or `--transition-work-items`. Do not call `az repos pr work-item`. Do not set `transitionWorkItems`. Do not edit the pull request title or description.

**Claims prune (1.196.0).** After a confirmed merge, for each spec that names the merged branch, run `scripts/claims.py prune --root <spec-folder> --code-repo <code checkout> --base <Merges into> --merged <source>=<merge commit>` in `crav1-build-walk` (`--merged` as above, 1.217.0), as `crav1-docs/reference/running-scripts.md` says. It fetches origin first and clears only finished claims (every task ticked, or the branch merged into `origin/<base>`), with one line such as `Cleared 1 finished claim: T5 (PR 71).` Say that line as it is; say nothing when it clears none. It never touches an unfinished claim, yours or anyone's. This skill does not commit or push `claims.md`; the change rides on the next specs commit.
