# Build walk: write a guided step block (1.221.0, 1.222.0)

Read this only when `manual_step.py checklist --root <spec folder> --task T#` answers `ready: false`. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. The script is `scripts/manual_step.py` in this skill.

First step: `manual_step.py draft --root <spec folder> --task T# --steps <steps.json>` until `missing` is empty.

The task carries its own step block in `tasks.md`: `- Step <kind>:` lines under the task, in the order gate, setup, pre-check, action, wait, verify, resume, each with `Why:`, `Where:`, `Run:`, `Check:`, `Expected:`, `Otherwise:`, `Mistake:` and `Docs:` lines as they apply. The format is the `manual-step` mark in `crav1-docs/concepts/data-layout.md`.

Write it yourself, before anything is shown: fill each step from the spec, plan and task text (where to connect, the exact commands or queries for pre-check, action and verify, what to wait for, how to verify, the exact resume command), run `manual_step.py draft --root <spec folder> --task T# --steps <steps.json>` to see what is still missing, and write it with `--yes` after this card:

Card: Write these guided steps for T7 to tasks.md?
- **Write these steps to tasks.md (Recommended)** (`yes`): writes the step block under the task in `tasks.md` (specs repo, only you until you push), then shows the first step.
- **Change something** (`change`): applies your change and shows the steps again; nothing is written yet.

## Every check says its exact result (1.222.0)

`draft` refuses a step with no `expected` (code `expected`). Never leave a step at "confirm by eye".

- `expected` is what a pass looks like, exactly. For a query: which rows appear and which values pass, including values where either result is fine (`one row per table: orders 0 or 1 is fine, order_lines 0`). For an action: what success looks like (`Commands completed successfully, no errors`), or `no output expected, success is no error`.
- `otherwise` (needed on pre-check, verify and any step with a `Check:`) says what a different result means and what to do instead, one case each: `table missing: the write hasn't happened yet, wait and rerun; column already there: the step was already done, skip to verify`.

The how-to (`how <n>`) is built from these fields. Name the tool in `Where:` (for example `Git Bash`, `SQL Server Management Studio`, `Azure portal`), or give `open` when the tool is not a common one; give `dir` when a command runs in a folder other than the checkout root.

## Gates, owners and read-back (1.226.0)

- **Gate checks first.** A check that must pass before anything starts (a yes is recorded, the base is merged) is a `gate` step, before any setup or action. `draft` refuses a gate after a setup or an action (code `order`).
- **One owner per command.** Every `Run:` and `Check:` ends with who runs it: `(by you)`, `(by the kit)` or `(by the host tool)`. In `steps.json` give `owner` for the step's run commands and `check_owner` for its check. `draft` refuses a command with no owner (code `owner`).
- **Read-back output.** A check whose output is read back prints one item per line (for example `--query "[].name" -o tsv`). The kit strips carriage returns when it shows or writes it (`| tr -d '\r'` in Bash).
- **Silent actions get a verify.** After an action whose `expected` is `no output expected, success is no error`, `draft` adds a read-only verify step and asks for its check.

A place the spec and plan do not name is said plainly as where to find it (for example `Not in the spec or plan yet: ask the owner of this environment`), never guessed. Never ask the user to edit `tasks.md`.
