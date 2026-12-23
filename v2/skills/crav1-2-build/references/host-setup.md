# host-setup: a host-setup task (checks host-setup)

Read this only when the task card says `checks: host-setup`. A host-setup task changes a host setting: a branch rule, a pipeline, an environment. A build worker builds it like any task, but what it commits is two scripts, and nothing runs live before the recorded live yes.

## 1. The worker drafts two scripts

In the code repo, under `infra/github/<slug>/` or `infra/ado/<slug>/`:

- `<t>-apply.sh` (or `.py`, `.ps1`): makes the change, and is idempotent: it reads the state first and changes nothing when the setting is already right;
- `<t>-check.sh` (or `.py`, `.ps1`): only reads, and exits non-zero when the setting is not right.

Secrets stay manual. A script never sets a secret and never holds one; the engine refuses a script that does. A secret becomes a step of a guided task (`references/guided.md`).

The worker commits both scripts as any task's files, with its handover. It does not run `apply`.

## 2. The live yes

1. `build host-setup <slug> <T>` (read-only) shows the two scripts, the live yes and any problem.
2. Mark it: `build live <slug> <T> mark` (preview, one yes).
3. Run the check and the dry run of `apply`, and show what it would change. Ask the live yes: **Yes, apply it (Recommended)**, **Change**, **Stop**.
4. Only after that yes: `build live <slug> <T> approve yes`. The event is the recorded stamp.
5. `build host-setup <slug> <T> apply` names the command. It is refused without the recorded live yes. The worker runs it; the engine runs nothing.

## 3. Verify

Verify runs the check only: `build host-setup <slug> <T> check` names it. Never run `apply` to verify. Record the row with `verify record <slug> <T> verified|failed how "<the check and what it showed>"`. A verified row ticks the task.
