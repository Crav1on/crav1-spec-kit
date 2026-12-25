# Update the installed kit

Kit not in this project yet? [Install first](install.md) (Cursor and Claude Code; the slash commands match, the files do not). The first jump, before this command exists in the project, downloads the release asset.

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

The link names a 1.x release on purpose (1.231.0). A `releases/latest` link gives the newest release of any line, and once kit 2.0 is out that is 2.0. The script from 1.231.0 on picks the newest 1.x release itself, so the link stays right when later 1.x fixes come out.

## Staying on 1.x after kit 2.0 (1.231.0)

The command keeps a 1.x project on the 1.x line. It offers and installs only `v1.Y.Z` tags, even when 2.0 is the newest release on GitHub, and a request such as `to v2.0.0` stops with one line.

Once kit 2.0 is on `main`, a 1.x release can keep its files in a `v1/` folder instead of at the root of the tag. The command reads a release from its root when the root holds the 1.x files, and from `v1/` otherwise. It never reads the 2.0 files at the root as 1.x. `fetch` prints `root`, the folder that holds the 1.x files, and `layout`, `root` or `v1`. A tag with 1.x files in neither place stops with one line, and nothing is written.

Use this in a consumer project when the installed kit should move to a published release. `/crav1-update-kit` takes an optional `to vX.Y.Z`. With no version, the target is the latest published 1.x release tag. A 2.0 tag is not offered.

This is cross-cutting. It is not a starter option. It does not switch branches, and it does not start Specify, Plan, or Build.

## First prompt

```text
/crav1-update-kit

Update the kit in this consumer project.
```

A version looks like `/crav1-update-kit to v1.129.0`. `main`, a branch name, a commit, and a pull request number are refused in one line.

## Steps

| Phase | You | Agent |
| --- | --- | --- |
| Detect | — | Reads the installed version from `plugin.json` or the `Kit version:` line. Resolves the target tag. Refuses anything that is not a published release |
| Heads-up | Read which branch you are on | Shows the branch, that only this branch gets the new kit, and that other branches stay on the old kit until you merge this branch into them. Says merge develop into the branch, and never rebase. Suggests merging first or switching branch when this branch should not move. Warns about uncommitted changes. Writes nothing until you answer |
| Confirm | The plan's `card`. When repo files will change: `yes, write and commit (Recommended)`, `write only`, or `stop`. When the only change is a newer kit 2.0 in the user folder: `install-kit2 (Recommended)` or `stop`. When `card` is null, there is nothing to commit and there is no card. When kit 2.0 is already current, that null card is not an install card | A clash is on that same card. The recommendation keeps your edit. The free-text answer can say `path: keep` or `path: take` |
| Replace | — | Replaces kit files. Auto-merges edits that do not overlap. CRLF and LF compare equal, so a line-ending-only difference is an update, not a clash. The written file keeps the local line endings. Leaves specs, walk-progress, build-progress, plans, notes, and the build map alone. Updates a copied template only when it still matches the old kit apart from line endings |
| Migrate | `apply (Recommended)` or `leave` | Dry-runs the version steps for this jump, lists them, and writes them only after `apply` |
| Commit | — | On yes, one commit: `Update CRAV1 kit vA to vB`. Does not push unless you already said to push in this run. An update that touches hundreds of files commits on Windows too (1.220.1). When the commit fails, the run says why, that nothing was committed, and that the files are written; the `Uncommitted:` line names `/crav1-finalize-commit` |

A plugin install does not get that commit. The command compares the installed plugin with the latest release, tells you how to refresh it, and still offers the migration steps.

## After

```text
Run next: nothing needed now.
```

The ending names what changed (1.208.0). Repo kit files: reload so the new skills load. Only a user-level kit 2.0 install: `Kit 2.0 installed in your user folder; reload to load its skills.` When the repo kit and kit 2.0 are both already current, the ending says so and has no reload line (1.210.0). When files were written and not committed, the run adds one `Uncommitted:` line. See [How a run ends](reference/run-ending.md).

## 1.210.0 changes

When `kit2` is on, the update installs kit 2.0 from the newest published `v2.0.0-*` pre-release. The script fetches that tag the same way it fetches a 1.x release: a short temp folder, long paths on, and autocrlf off, then a clean checkout check. You do not clone it yourself. When that lookup or fetch fails, the update uses the kit 2.0 tree bundled in the 1.x release and the line says a newer 2.0 may exist. The line names the version that will be installed and the version installed now.

When that engine is already installed and the repo has nothing to write, there is no card and no reload. The ending is:

```text
Run next:
The repo kit is current and kit 2.0 is current. Nothing to do.
```

The plan lists counts and the paths that will change. Unchanged paths are a count. `--list-unchanged` prints those paths. Do not pipe or redirect the plan or apply output (`| python -c`, `| head`, `>`). Read it directly.

## 1.208.0 changes

`kit_merge.py` is not this command. This command's plan `card` offers a commit only when `repo_writes` is greater than zero. Zero repo writes and a kit 2.0 install offer `install-kit2` or `stop`. Apply's `ending_args` are what `update_kit.py ending` receives, so the ending does not say the kit files changed when none did.

Reference page: [update-kit](reference/skills/crav1-update-kit.md)

Since 1.176.0 `/crav1-update-kit` also fixes a saved commit-style rule that is out of date. When `.cursor/rules/draft-commit-style.mdc` (or the gitlog rule, or the `.claude/rules/` copy) is the old release's copy, or still points at `crav1-draft-commit-message/`, it is rewritten from the current asset in the same yes, so agents stop looking for a skill that is gone. A rule you changed by hand is left and named.

## 1.198.0 changes

`update_kit.py available` prints one `Kit update available: <installed> -> <latest>` line, read-only, with a 5 second timeout and a 12 hour cache, and nothing when offline. `/crav1-build-walk` and `/crav1-tighten-and-plan-ready-to-build` show it at the start with `/crav1-update-kit` in Run next.

## 1.201.0 changes

`vendors.json` in the update-kit skill lists each host: the folders the kit owns, the frontmatter a skill needs, the command prefix, and extra files. Cursor and Claude Code rows reproduce the 1.200 allow-list, so a plan and an apply on an existing install match 1.200. Codex and Copilot are listed and are not installed.

`update_kit.py detect` adds `vendors`, the hosts whose marker file is present. `update_kit.py vendors --root .` lists each vendor's folder and skill count and writes nothing.

A script that prints Run next takes `--vendor`. The default stays `/`. `--vendor codex` prints `$crav1-`.

## 1.202.0 changes

`/crav1-update-kit` still installs only Cursor and Claude Code. The kit repo now also commits generated Codex and Copilot copies under `vendors/codex/` and `vendors/copilot/`. Update does not copy those trees into a product repo.

## 1.204.0 changes

Codex installs. `/crav1-update-kit add codex` copies `vendors/codex/` into `.agents/skills/` from the installed release, so the other vendors stay as they are. `/crav1-update-kit remove codex` deletes kit-owned files that still match that release. A local edit is a clash: `keep` or `take`. The vendor list is `.crav1/kit.json`. When the file is missing, the next update infers the vendors from the marker files and writes the file in the same yes. `detect` reports `vendors_from` as `kit.json` or `inferred`. The project's `AGENTS.md` is not written. Copilot is still not installed. Restart Codex after an add so the new skills load. Commands in that copy are `$crav1-`.

## Early-access flags

`/crav1-update-kit` also takes `flags-list`, `flags-on <flag>`, and `flags-off <flag>`. One command may name several flags. `flags-on kit2` turns on kit 2.0 for this repo. The kit writes `.crav1/flags.local.json` and lists `flags.local.json` in `.crav1/.gitignore`. The project's `.gitignore` is not changed.

A name the registry does not know is refused in one line that names the known flags. Known names in that command are still applied. The next update installs kit 2.0 at user level from the newest published `v2.0.0-*` pre-release when `kit2` is on. When `kit2` is off and kit 2.0 is installed, the update offers `uninstall-kit2` or `keep-kit2`. With no flag file, the update does not mention kit 2.0.

## 1.206.0 changes

Early-access flags, per repo, kept out of git. The words are `flags-list`, `flags-on <flag>`, and `flags-off <flag>`. `kit2` installs kit 2.0 at user level from the release the update is applying. The result is one line, and the file counts stay the same. With no flag file, plan and apply match 1.205.0.

## 1.205.0 changes

The kit commit stages the files the release ships. A `crav1-` name pattern is not the list. A skill or agent named `crav1-2-`, a `.crav1-2/` folder, and `sot/` are left alone: the update does not write, stage, or delete them. With no version, the target is the newest published 1.x tag. A `v2` tag, including `v2.0.0-alpha.1`, is not offered.

## 1.219.0 changes

The update also writes the kit's always-on rule for the terminal app. The editor loads `.cursor/rules/crav1.mdc`; the terminal app loads the project's `AGENTS.md`. So the same text, without the `.mdc` front matter, goes into one marked block of `AGENTS.md`, from `<!-- crav1 always-on rule: start. ... -->` to `<!-- crav1 always-on rule: end -->`. When the project has a `.grok/` folder, it goes to `.grok/rules/crav1.md` instead. The kit owns only that block; your own text in `AGENTS.md` is never changed, and the commit stages `AGENTS.md` only when nothing outside the block changed. The `.mdc` stays for the editor.

## 1.221.0 changes

The update card says what each answer does and where it lands: **Update the kit on develop and commit it, not pushed (Recommended)**, **Update the kit files and leave them uncommitted**, or **Stop, nothing changes**. When kit 2.0 is the only change: **Install kit 2.0 in your user folder; this repo does not change (Recommended)** or **Stop, nothing changes**. You can still answer with the same words as before.

The plan and apply answers stay short: counts, clashes, the card and the kit 2.0 line. When more than 40 paths changed, the full lists are saved to a file named in `paths_file`, so the assistant never hides the answer as too large. After the update the kit 2.0 line reads `Now 2.0.0-alpha.10; was 2.0.0-alpha.4`, and the ending says kit 2.0 was updated, not installed, when it was already there. The ending's last line says what was written, for example `Written: a local commit on develop (not pushed, only you); `~/.crav1-2` (your user folder, only you).` The heads-up no longer shows a line meant for the assistant; it names only the branch you are on and still says never rebase. `update_kit.py fetch --help` shows how to fetch one release, such as `update_kit.py fetch --tag v1.221.0`.
