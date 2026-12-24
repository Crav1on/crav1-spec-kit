# Heads-up before any write

When this command is not installed yet, the first jump downloads the release asset. A kit script's interpreter is `running-scripts.md`. On bash:

```bash
curl -fsSL -o crav1-update-kit.py https://github.com/Crav1on/crav1-spec-kit/releases/download/v1.231.0/crav1-update-kit.py
PYTHONUTF8=1 python3 -X utf8 crav1-update-kit.py detect
```

On Windows PowerShell 5.1, `curl` is an alias for `Invoke-WebRequest`, so the curl flags fail. On Windows, `python3` is often missing. Use `python` or `py`.

```powershell
Invoke-WebRequest -Uri https://github.com/Crav1on/crav1-spec-kit/releases/download/v1.231.0/crav1-update-kit.py -OutFile crav1-update-kit.py
$env:PYTHONUTF8 = "1"
python -X utf8 crav1-update-kit.py detect
```

The link names a 1.x release on purpose (1.231.0). A `releases/latest` link gives the newest release of any line, and once kit 2.0 is out that is 2.0. The 1.231.0 script, and every later 1.x one, still picks the newest 1.x release as the target, so this link stays right when later 1.x fixes come out.

A release keeps 1.x at the root of its tag, or in `v1/` once kit 2.0 is on `main`. `fetch` prints `root` (the 1.x folder) and `layout` (`root` or `v1`). `plan`, `apply`, `commit`, `add` and `remove` read the root first, then `v1/`, and take the version, vendor trees, templates and docs from that folder, never the 2.0 files at the root. A plan from `v1/` says `release_layout: v1`. A tag or tree with neither stops: `Refused: <tag or tree> holds no 1.x kit release, at its root or in v1/.` Nothing is written.

Run `detect` and `resolve-target` first. They do not write. For a drop-in, also run `plan` (it does not write) so the card can name the files. Never pipe or redirect that output (`| python -c`, `| head`, `>`). Read it directly. Then stop and show this card. Pass `--yes` only after the user answers `yes` or `write only` in this run. `apply` follows that yes. Never pipe or redirect its output either. Read it directly.

A checkout that is the kit source (`mode` is `kit-repo`) stops with the script's one line. Do not overlay the kit onto itself.

When the installed version is already the target, run `plan` when `kit2` is on so the card can name that install. When `card` is null, say the repo has nothing to commit and stop. There is no card. When the installed kit 2.0 engine already matches, that null card is not an install card. Print `ending` with the plan's `ending_args`. The ending says the repo kit is current and kit 2.0 is current, with nothing to do and no reload line.

## What the card says

Question: Update the kit on `<branch>`?

The body, in this order:

1. You are on `<branch>`. Only this branch gets the new kit. Other branches stay on the old kit until `<branch>` is merged into them. Never rebase. Show the script's `heads_up.text` as it is (1.221.0): it names only the real branch, never a placeholder such as develop, and never an instruction meant for the agent.
2. If this branch should not get the new kit, switch branch, then run the command again. This command does not switch branches.
3. Uncommitted changes: list `uncommitted_kit` and `uncommitted_project`, or say there are none. Kit files with local edits go through the three-way merge. Specs, walk-progress, build-progress, plans, notes, the build map, and other project files stay as they are and are not part of the kit commit.
4. Installed version, the file it was read from, and the target tag.
5. The plan counts: files to update, merge, add, or delete, and the unchanged count. Templates left alone. Each clash, with both sides. Unchanged paths are not listed unless the plan was run with `--list-unchanged`.

Options come from the plan's `card`, in that order, each shown by its `label` (1.221.0). At most these:

- When `repo_writes` is greater than zero: **Update the kit on `<branch>` and commit it, not pushed (Recommended)** (`yes, write and commit`). Writes the kit files and commits `Update CRAV1 kit vA to vB` on this branch. Does not push. Then **Update the kit files and leave them uncommitted** (`write only`) and **Stop, nothing changes** (`stop`).
- When `repo_writes` is zero and kit 2.0 is the only change: **Install kit 2.0 in your user folder; this repo does not change (Recommended)** (`install-kit2`) and **Stop, nothing changes** (`stop`). Installs kit 2.0 in the user folder. Does not commit. Do not offer `yes, write and commit` or `write only`.
- When `card` is null: no options. The repo has nothing to commit. When kit 2.0 is already current, say that and do not offer `install-kit2`.

The card's free-text answer. Hint: `Type a path and keep or take, e.g. crav1.mdc: keep`. An item the answer does not mention keeps the recommendation, which is to keep the local edit for that clash. The same answer may name a different published tag, for example `to v1.129.0`. There is no separate option whose only job is to point somewhere else to type.

`stop` writes nothing. Do not pass `--yes`.

## Who may say yes

The user says yes in this run. An agent, a guild bot, or a yes from an earlier chat does not count. If this run has no user yes, show the card and stop.

## Push

The script cannot push. After the local commit, push only when the user's own message in this run already asked for the push. That message is the yes. Do not ask a second time. When they did not ask, do not push and do not add a push question.
