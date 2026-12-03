# Pipeline run after a merge (1.218.0)

Read only when `SKILL.md` or verify sends you here: after a confirmed merge when the merge card's trigger check (`scripts/pipeline_trigger.py check --repo <checkout> --branch <target>`) found a trigger on the target branch, or when the invocation has `pipeline-runs`. One shared, read-only helper: `scripts/pipeline_run.py` in `crav1-merge-pr` (verify ships a thin wrapper with the same name). Azure DevOps only. Run it as `crav1-docs/reference/running-scripts.md` says.

## Did the merge start a run?

```text
pipeline_run.py started --root <specs repo> --commit <merge commit> --pipeline "<display name>" --branch <target>
```

- Organization and project come from `docs/system/repos.md` (`--repo <name>` when it has more than one Azure DevOps row). Never `--detect`, never `az devops configure`.
- The script matches runs by their source commit and sorts them by queue time itself. Never read the top row of a list as "the latest run".
- A run list read any other way (`az pipelines runs list`, `gh run list --json`) goes through `pipeline_run.py history --runs <file> --commit <sha> --around <ISO time>` (1.219.0): it filters by the commit and/or the queue time around the event, sorts by queue time explicitly, oldest first, and lists every match. Say its `line` and each `listed` run; its `note` says when the list's first row was another run.
- Say its `line` as it is. `state` is `running`, `queued`, `succeeded`, `partly succeeded`, `failed`, `canceled`, `not-started` or `unknown`.
- `not-started` means not started yet, and `unknown` means the host could not be read (`az is not installed`, `az has no login`). Neither is a failed check, and neither changes the merge. Only `failed: true` (a matched run whose own result is failed) is a failed run.

## Watch a run

```text
pipeline_run.py watch --root <specs repo> --run <id> --stop-on "<stage display name>"
```

`--stop-on` takes the stage name the web page shows. The watch stops when that stage finishes, when any stage waits for an approval, or when the run ends. When no stage has that name, say its `stop_on_unmatched` line, which lists the real names. `--polls N` reads again every `--interval` seconds (at least 5); the default is one read.

## Before any approval card

```text
pipeline_run.py approvals --root <specs repo> --run <id> --stage "<stage display name>"
```

Run this preflight before you show an approval card. It reads the approvers the waiting stage lists and the signed-in user. A run's approver list is fixed when the stage is created, so someone added to the environment afterwards is not on it (`--environment <id>` says when that is the case).

- `state: not-on-list`: say its `line` plainly. No card.
- `state: on-list`: show its `card`. The kit never approves. Approving stays the user's own yes, in the host's page the card links to.
- `state: none` or `unknown`: say the line. No card.

## Rules

- Read-only, enforced in the script: it runs only `az account show` and `az rest --method get`. Never queue, re-run, cancel, approve or reject a run, and never read logs.
- It uses the existing `az` login. Never print, pass or ask for a token. Not signed in: say `az has no login` and keep the git answer.
- Describe a commit by what it did and keep the short hash in parentheses at the end, as the script's lines do: `orders-ci (pipeline 6, run 4512) for the merge (88c478c): running.`
- Name a pipeline by its name first, with its numbers in parentheses, in every line, card and Waiting line (1.221.0): `contoso-api-cd (pipeline 7, run 359)`, never `run 359` or `pipeline 7` alone. When only an id is known, the script reads the name from the host (the run, then its pipeline definition); a name it could not read says `pipeline name not read (pipeline 7, run 359)`.
