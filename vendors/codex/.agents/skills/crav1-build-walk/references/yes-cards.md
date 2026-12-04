# Build walk: the yes before a write

Read this before the first card that writes, pushes, opens, or merges, from [steps.md](steps.md). A whole-branch run has its own start card in [branch-run.md](branch-run.md) instead.

First step: show the action in one sentence, then one card that names the action and its target.

Card: Commit these 3 files on feat/orders-cicd?
- **Commit them (Recommended)** (`yes`): commit the files shown locally on feat/orders-cicd (not pushed, only you see it), then the walk opens the commit step. Why: the step is done and checked.
- **Stop here** (`stop`): write nothing and pause the walk at this step.

Show each option by its plain label only (1.198.0). The word in backticks (`yes`, `stop`, `fast-forward`, `dependency-skip`) is the answer's id, never a `yes:` or `stop:` prefix on the label. A script card's `result` is plain text under the card, such as `On yes: fast-forwards your local develop. Nothing is pushed.`

`yes` does that action and then the walk opens the step skill. `stop` does not. There is no Edits option. A missing word is asked again. Do not guess.

The card that merges names the pull request number:

Card: Merge PR 71 into develop?
- **Merge PR 71 (Recommended)** (`yes`): merge PR 71 now with a merge commit and delete its branch, then the walk opens the merge step. Why: its checks are green and the record says ready.
- **Not yet** (`stop`): leave PR 71 open, commit and push the walk's specs files, and pause the walk.

`Not yet` covers the specs-repo settle in [sync.md](sync.md) (1.198.0): no second card for that push.

The card names a deploy or pipeline side effect only when `pipeline_trigger.py check --repo <code checkout> --branch <base> --path <changed file>` in `crav1-merge-pr` finds a pipeline file whose trigger covers the base (and the changed paths, when the file lists paths), and then only as `develop has a trigger in azure-pipelines.yml`, never that a deploy starts (1.199.0). No trigger found: say nothing about a deploy.

That `yes` is the explicit ask `$crav1-merge-pr` requires. The walk opens `../crav1-merge-pr/SKILL.md` only after it.

The branch part of the card follows that skill's branch check (1.217.0). When it says `keep`, the option says so instead, for example `merge PR 71 now with a merge commit and keep feature/some-feature, because PR 72 (feature/next-step) is still open and uses it as its base`. The walk's ending repeats the merge step's `Branch:` line: which branch was deleted, or why it was kept.

Never rebase. A branch that is behind is fixed by merging the base into it, after `yes`.
