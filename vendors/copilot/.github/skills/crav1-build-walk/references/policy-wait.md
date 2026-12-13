# Build walk: wait for the required build before the merge (1.224.0)

Read this at the merge step, before the merge card, from [steps.md](steps.md). Pick the interpreter as `crav1-docs/reference/running-scripts.md` says.

First step: `<interpreter> -X utf8 scripts/policy_wait.py wait --pr <n> --repo <code checkout> --root <spec folder> --branch <branch>`, as one call that blocks.

The script waits for the pull request's required build: the Build policy run on Azure DevOps, the required checks on GitHub. It reads the host itself about every 45 seconds (`--interval`, 30 to 60) for at most 20 minutes (`--limit <minutes>`), then prints one result. Never read the pull request's checks or the pipeline run yourself while it waits, and never poll the host in between calls. Nothing is queued, re-run or merged by it.

One call blocks for at most 9 minutes (`--call-seconds`, default 540), under a 10-minute tool limit. On Claude Code give that Bash call `timeout: 600000`; a host with a shorter limit passes a smaller `--call-seconds`. When the answer is `waiting`, run its `again` command as is, the same way: it waits on to the same deadline. Say nothing between those calls.

Then follow `walk.next`, and say `line` as it is. It names the pipeline by its name first, with its numbers in parentheses, for example `contoso-ci (pipeline 6, run 4512) for pull request 87 passed.`

- `merge-card` (`passed`, or `none` when no required build is queued, running or failed): show the merge card from [yes-cards.md](yes-cards.md). The merge step still checks everything else.
- `stop` (`failed`): no merge card. Print `walk.lead`, then `walk.ending` as is. Its Waiting line has the failed run and its link.
- `run-again` (`timeout`, or `unknown` when the host could not be read): print `walk.lead`, then `walk.ending` as is: the same command again, with the result as its Waiting line.
