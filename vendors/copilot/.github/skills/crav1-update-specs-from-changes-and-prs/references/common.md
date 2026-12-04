# Sweep rules (1.124.0)

Both flows use this file. The script `scripts/sweep_progress.py --vendor copilot` in this skill owns `docs/system/sweep-progress.md`. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. Pass `--yes` only after this run is going ahead: after the manual fetch answer, or at the start of auto flow. A call without `--yes` writes nothing.

## Commands (1.215.0)

Every subcommand and its arguments. This list is complete: do not run `--help`. Each call prints JSON. `<root>` is the specs repo; `<when>` and `<now>` are timestamps such as `2026-11-30T10:00:00+01:00`, left out for the current time.

- `scope --root <root> --specs-url <origin url> [--repo <name>]`: the repos in scope. Writes nothing.
- `start --root <root> --flow manual-flow|auto-flow --specs-url <origin url> [--repo <name>] [--budget <minutes>] [--include-specs-comments yes|no] [--when <when>] [--replace] --yes`
- `note-fetch --root <root> --repo <name> --result ok|local|failed|missing|signed-out [--open <n,n>|-] [--detail <reason>] [--when <when>] --yes`: `--detail` is required for `failed` and `missing`.
- `add-item --root <root> --kind branch|pr --repo <name> --ref <branch or n> [--draft] [--closed-since] [--head-branch <branch>] --yes`
- `drop --root <root> --id <id> --yes`
- `begin-item --root <root> --id <id> [--now <now>] --yes`
- `complete --root <root> --id <id> --outcome notes|synced-at|notes+synced-at|proposal|spec [--slug <slug[,slug]>] [--conflict] [--question] [--proposal <text>] [--now <now>] --yes`: pass `--slug` for every spec the item wrote, so the ending can run the walk check.
- `skip --root <root> --id <id> --reason <text> [--waiting] [--now <now>] --yes`
- `pause --root <root> --yes`
- `finish --root <root> --yes`
- `resume --root <root> [--now <now>]`: the next item, the counts, and the budget. Writes nothing.
- `budget --root <root> [--now <now>]`: whether to stop. Writes nothing.
- `ending --root <root> [--files <n>] [--slug <slug[,slug]>] [--leave-stamps] [--now <now>]`: the run's ending. Writes nothing.
- `synced-at --spec <spec.md> --repo <name> --branch <branch> --sha <sha> --date <YYYY-MM-DD> [--yes]`: plans the stamp; writes it only with `--yes`.
- `write-card --spec <spec.md> --line "<where>=<line>" [--line ...]`: the planned lines, then the write card. Writes nothing.
- `read-line --head <sha> --push <n> --comment-time <token|none> --date <YYYY-MM-DD>`: the `Read: sweep` line. Writes nothing.

A write without `--yes` prints `needs-yes` (`needs_yes: true`) and exits 0 (1.218.0). A budget stop exits 3.

## Scope

`scope --root <specs repo> --specs-url <origin url>` reads `docs/system/repos.md`. In scope: every row with a URL whose status is not `proposed`, except the specs repo. A named repo narrows to that one row. A proposed row, or a row with no URL, is listed and skipped.

The specs repo is the checkout that holds `docs/specs/`. Match its URL to a row with no trailing `.git`, case ignored, and `dev.azure.com/<org>` the same as `<org>.visualstudio.com`. Its branches are never items. Manual flow reads its pull request comments only after the start question says yes, or when that repo was named. Auto flow reads them only when that repo was named.

Another repo's code is the sibling `../<repo>`. Manual flow, when the folder is missing, asks for a path once in the start prompt (that is part of the fetch question, not a new one). Auto flow, and a headless run, records `missing` and does not ask. No path: that repo is out.

## Fetch

Read-only `git fetch`. Never push, delete, or rebase. Record `note-fetch` before any item:

- `ok` after a fetch
- `local` when manual flow was told not to fetch
- `failed` with the reason (a login that expired is a failure)
- `missing` when no checkout was found
- `signed-out` when `gh` or `az` for that URL is not signed in

`--open` takes that repo's open pull request numbers, comma separated, for example `--open 71,73`. A repo with no open pull requests passes `--open -` (an empty value, or no `--open`, means the same, 1.215.0); the progress file records `open -`.

`failed` and `missing` skip the repo. `signed-out` still allows branch items from refs already on disk, and skips pull request threads. Do not log in. One Waiting line per skipped repo or rate limit. The run continues.

## Inventory

Unread branches, as skill `crav1-add-to-spec`, `references/branches-sweep.md`: unmerged, commits past `Synced at`, not a base branch. Base branches are `main`, `master`, `develop`, `release/*`, and that row's `Merges into` branch. A stale branch stays in the list. The script rejects a base branch.

Open pull requests, including drafts, from `gh` or `az` for that row's URL. Plus pull requests that closed or merged since the last sweep's inventory time. The first sweep has no earlier time: do not add closed pull requests. The script stores the open numbers and refuses `closed-since` until a finished sweep has been archived.

A branch that is the head of a pull request in this inventory is not its own item. Pass `--head-branch` on the pull request. The pull request item covers its commits and its threads.

Not in the inventory: Slack, mail, issues, and a new `/crav1-review-pr`. Host conversation and review threads are the pull request item. Bot and system threads stay skipped, as skill `crav1-add-to-spec`, `references/pr-comments.md`.

Item commands the script stores:

- branch: `/crav1-add-to-spec code-change <repo> <branch>`
- pull request: `/crav1-add-to-spec pr <repo> <n> all`

Open `../crav1-add-to-spec/SKILL.md` from this skill's folder and follow that command's note and `Synced at` rules. The choice words above are the branch inside that file. The rule is [open-skill-file.md](../../crav1-docs/reference/open-skill-file.md) (1.134.0). Do not start `/crav1-add-to-spec`. The personal-data and secrets check stays inside add-to-spec. In this sweep, do not print add-to-spec's own ending, and do not run the `/crav1-pr-status` it names.

## Read line

When a pull request's threads were read, add or replace one line on its PR note, with the file edit tool, in sorted place by the name `sweep`. Leave every other `Read` line alone.

`- Read: sweep | 7b41a0c, push 6, newest comment 2026-10-26T15:03Z | 2026-10-27`

`read-line` prints the line. `<n>` is the Azure DevOps iteration id, or the GitHub commit count. No comment yet: `newest comment none`. This line is not a person. `since-last` on `/crav1-pr-status` does not use it.

## Clock

The budget starts at `start`. Default 20 minutes. The hard stop is 45, which the script will not exceed. Check `budget` between items. Time running out finishes the current item, then `pause`. A later `start` with the same flow and scope keeps done and collected items, resets the clock, and does not ask again for repos already fetched. A different scope while items are pending stops until the user says to replace that run. Replacing keeps the last open-PR list and drops the unfinished queue. Say that before `--replace`.

`Synced at` is still the branch stamp. This file does not write a second sha. Add-to-spec's rules say when the read earned the line. In manual flow it is written only after the write card's yes, with `synced-at --yes` (1.193.0); the notes-only option writes no stamp. Auto flow writes notes and `Synced at` with no card, as `references/auto-flow.md` says. When `resume` has no next item, call `finish`.

## Ending

`ending` is the run's ending. `--files <n>` is optional: the script counts the uncommitted files under `docs/` itself with a read-only `git status`, the progress file included, and uses the larger number (1.215.0). It also runs the walk check, the tighten-and-plan walk's read-only `resume`, on every slice this sweep wrote (`complete --slug`, `ending --slug`, or an uncommitted `spec.md`) that has `walk-progress.md` beside it.

When the ending has `restamp_card`, ask that card first, before the ending, as skill `crav1-add-to-spec` `references/walk-restamp.md` says. Restamp runs each `restamp` command; then call `ending` again. Leave the stamps calls `ending --leave-stamps`. A headless run takes Restamp.

Print the script's `text` once, as-is, as the ending, in the order [run-ending.md](../../crav1-docs/reference/run-ending.md) gives under **A script's ending comes first** (1.215.0): `Run next:` first, with the reason, the label on its own line and the command alone in its code span (1.193.0); then any `Walk on` line, the proposal lines, each `Waiting` line, and `Uncommitted` when files changed. At most a short summary of what the run did follows it, never a recap above it. A commit is not the Run next step; `Uncommitted` names `/crav1-finalize-commit`. A failed fetch is `Waiting`, not Run next. Never write a `Next:` line.

Pending items: Run next is this command, same flow and scope. A conflict or an open question that was written onto a spec: Run next is `/crav1-resolve-open-questions` for those slugs. Proposals and nothing pending: Run next is this command's `manual-flow`. A walk the sweep's edits reopened: Run next names the reopened steps and resumes the walk with `/crav1-tighten-and-plan-ready-to-build <slug>` (1.215.0); when something above comes first, a `Walk on <slug>:` line still names those steps. A walk whose stamps are only behind (Match, In the code, Trace or Synced at changed) and were not restamped: Run next is the restamp. Otherwise it is `Run next: nothing needed now.`

Do not commit. Do not start a watcher.
