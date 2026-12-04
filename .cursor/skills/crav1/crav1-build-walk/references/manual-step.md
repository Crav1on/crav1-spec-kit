# Build walk: guided manual steps (1.221.0)

Read this only when the walk reaches a task marked `(manual …)`, `(… secret)`, `(host setup)` with a hands-on step, or `(Runs live)` after its live gate, or when `start` or `resume` reports `ask_done`. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. The script is `scripts/manual_step.py` in this skill.

A manual step pauses the walk. It never ends the run with a one-line "do this yourself".

## The step list comes first

The task carries its own step block in `tasks.md`: `- Step <kind>:` lines under the task, in the order setup, pre-check, action, wait, verify, resume, each with `Why:`, `Where:`, `Run:`, `Check:`, `Expect:`, `Mistake:` and `Docs:` lines as they apply. The format is the `manual-step` mark in `crav1-docs/concepts/data-layout.md`.

`manual_step.py checklist --root <spec folder> --task T#` answers `ready: false` with `missing` when the block is not there or not complete. Then write it yourself, before anything is shown: fill each step from the spec, plan and task text (where to connect, the exact commands or queries for pre-check, action and verify, what to wait for, how to verify, the exact resume command), run `manual_step.py draft --root <spec folder> --task T# --steps <steps.json>` to see what is still missing, and write it with `--yes` after this card:

Card: Write these guided steps for T7 to tasks.md?
- **Write these steps to tasks.md (Recommended)** (`yes`): writes the step block under the task in `tasks.md` (specs repo, only you until you push), then shows the first step.
- **Change something** (`change`): applies your change and shows the steps again; nothing is written yet.

A place the spec and plan do not name is said plainly as where to find it (for example `Not in the spec or plan yet: ask the owner of this environment`), never guessed. Never ask the user to edit `tasks.md`.

## Show the checklist

Print `head`, then the card from `checklist`:

- **Walk me through it, one step at a time (Recommended)** (`steps`): print the first `sections` entry as is. Each section has a short what-and-why line, then its own copy-ready code block. Never join steps into one script.
- **I'll do the whole thing, then say done** (`whole`): rerun with `--mode whole` and print `text`: every section, then one line asking the user to say done when the whole task is done. Wait for that one answer, then run every check, as below.
- **I can't do it now: park it and go on with the other tasks** (`park`): see Park.

`How do I do this?` is optional: on `how <n>`, print `manual_step.py how --root <spec folder> --task T# --step <n>` (where to find it, what and why, a common mistake, a docs link).

## After each step

When the step has a `Check:`, run that read-only command yourself, then `manual_step.py step-result --root <spec folder> --task T# --step <n> --outcome pass|fail [--seen "<what the check showed>"]`, and print its `line`. Move on only when `move_on` is true. On a fail, the line says what was seen and how to fix it, and the step is shown again. A step with no `Check:` is confirmed by eye: `--outcome by-eye` after the user says it is done. Never run a step's action for the user.

## A step-by-step script

When the steps can be scripted, offer it once:

Card: Write a step-by-step script for T7?
- **Write a step-by-step script for me (Recommended)** (`script`): writes one script file in the spec folder's `manual/` folder (specs repo, only you until you push) that asks before every step.
- **No, I'll copy each block** (`blocks`): nothing is written; the walk shows one block per step.

`manual_step.py script --root <spec folder> --task T# --shell powershell|bash --yes` writes one command per step, asks before each one (pre-check, action and verify included), pauses for each check, and runs nothing in bulk. Print its `line`, which names the file and the command that runs it.

## Park

When the step cannot be done now (it waits on a deploy or another person), run `manual_step.py park --root <spec folder> --branch <branch> --task T# --reason "<why>" --yes`. It records `- Parked:` under `## Manual` in `build-progress/<branch>.md`, and `continue_with` lists the tasks on the branch that can still start. Go on with those, as the run would. The ending lists the parked task under `Left:` as `Waiting on you`, and the run does not stop on it again.

## Done?

On a resume where `ask_done` names a task, ask `manual_step.py resume --root <spec folder> --branch <branch>` card first, before anything else: **Yes, it is done: run its checks and go on (Recommended)**, **Not yet: keep it waiting on me and go on with other tasks**, **Stop here, nothing changes**. Never print the same stop again only because the task is still unticked.

On yes, run each `Check:` of the task. All pass: `manual_step.py done --root <spec folder> --branch <branch> --task T# --checks pass --yes` records verify, ticks the task, records every walk step it never ran (build, verify, commit, open-pr, merge-base, merge-pr as nothing-to-do) and its tick in `build-progress/<branch>.md`, commits those files in one commit (nothing is pushed), and goes on (1.222.0). Record none of those steps by hand. A check that can only pass later (after a deploy): `--checks later --check "<what it waits for>"` records `Done waiting on check`, and the walk goes on. A fail: `--checks fail --seen "<what>"` writes nothing and says how to fix it.

The ending reads this state from the progress file, so the stop it names is where the run stands now, never an earlier task or old stop text.
