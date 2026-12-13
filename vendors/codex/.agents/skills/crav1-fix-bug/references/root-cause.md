# crav1-fix-bug: root cause first (1.219.0)

Read only when the cause of the bug they named is inferred: nobody has shown it yet with a log, a failing run, a host read or a file. A cause they already showed with evidence skips this file.

This is not hunting. It reads only what bears on the one bug they named. It is read-only: no edit, no re-run, no retry, no approve, no queue, no write to a host. Production data is never read; on a pre-prod, shared-with-prod or prod-only resource, read shape and connections only, after one yes.

## 1. Investigate, read-only

Pick the reads that can confirm or rule out the inferred cause, smallest first:

- **Host or CLI reads.** A setting, a variable group's names (never its values), a branch policy, a pipeline definition, through the existing `gh` or `az` login.
- **File checks.** The file, the config line, the version pin the cause names, in the checkout.
- **Run history.** Save the run list you read (`az pipelines runs list -o json`, the builds API, or `gh run list --json databaseId,headSha,createdAt,status,conclusion,workflowName,headBranch`) to a file, then `<interpreter> -X utf8 <skill crav1-merge-pr>/scripts/pipeline_run.py history --runs <file> --commit <sha> --around <ISO time of the event>`. Never take the first row of a run list: filter by the commit and/or the queue time around the event, sort by queue time, and list every match. Its `note` says when the list's first row was another run.
- **Trigger against the changed paths.** `<interpreter> -X utf8 <skill crav1-merge-pr>/scripts/pipeline_trigger.py check --repo <checkout> --branch <branch> --path <changed file>` says whether the pipeline's trigger covers the branch and those paths.

## 2. Verdict

```text
<interpreter> -X utf8 scripts/root_cause.py verdict --cause "<the inferred cause>" --evidence "<confirms|rules-out|neutral>|<host|file|run-history|trigger|log|test|other>|<what was read and what it showed>" --missing "<evidence that would settle it>"
```

One `--evidence` per read. Print its `text` as is: what each read confirms or rules out, then the verdict.

- `confirmed`: go on to **What to say** in `SKILL.md`. Only now give the fix options, with one recommended, and the lane's Run next.
- `ruled-out`: say so. Propose no fix for that cause. End with its `waiting` line.
- `unconfirmed`: say plainly that the cause is not confirmed and name the missing evidence. Propose no fix. End with its `waiting` line.

The ending never hands off to a fix skill on an unconfirmed or ruled-out cause: no Run next to `$crav1-build-tasks`, `$crav1-fix-build-gaps`, `$crav1-plan-from-spec`, `$crav1-tighten-spec` or `$crav1-host-setup`, and no **Add as work?** card.
