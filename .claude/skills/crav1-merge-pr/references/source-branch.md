# crav1-merge-pr: source branch

Read only when the pointer in `SKILL.md` sends you here (**Source branch**, 1.217.0), before the merge command, every run.

## The branch check

After the merge, the pull request's source branch is deleted. Before the merge command, run:

```text
scripts/pr_common.py branch-check --source <source> --pr <n>
```

as `crav1-docs/reference/running-scripts.md` says. Add `--protect <Merges into>` when `docs/system/repos.md` names one for this repo, and `--keep` when this turn says `keep-branch`. It reads the open pull requests whose base is the source branch: `gh pr list --base <source> --state open` on GitHub (`references/github.md`, "GitHub (Source branch)"), `az repos pr list --target-branch refs/heads/<source> --status active` on Azure DevOps (`references/azure-devops.md`, "Azure DevOps (Merge)"). It writes and deletes nothing itself.

It prints:

- `action`: `delete` or `keep`.
- `flag`: what goes on the merge command. GitHub `--delete-branch` (or nothing when kept). Azure DevOps `--delete-source-branch true`, or `--delete-source-branch false` when kept.
- `show`: the `Branch:` line in **Show, then merge**.
- `ending`, and for a delete `ending_if_still_there`: the line the run ends with (`references/after-merge.md`, "Branches").

## When the branch is kept

The branch stays, and the `show` and `ending` lines say why in plain words, when:

- **Another open pull request uses it as its base** (a stacked base). For example `feature/some-feature` is the base of another open pull request in the contoso repo. Never delete that branch. The ending says which pull request still uses it, and to delete it after that pull request merges or moves to another base.
- **It is a base branch**: main, master, develop, `release/*`, or the repo's `Merges into` branch.
- **This turn says `keep-branch`.**
- **The open pull requests could not be read** (the CLI is missing, not signed in, or the host is neither GitHub nor Azure DevOps). Not knowing is a keep, never a delete.

Otherwise the branch is deleted with the merge, by the host, in the same call. No other branch is deleted, and the merge is never retried without the flag.

When the branch is behind its base, the advice stays: merge the base into the branch (for example merge develop into the branch), push, then ask to merge again. Never a rebase.
