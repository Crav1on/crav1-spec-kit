# Verify: check a built slice against its spec (2.0.0-alpha.24)

`/crav1-2-verify verify-tasks` (or `/crav1-2-verify <slug>`) checks a built slice task by task against its spec. The engine reads the log, says each task's status and records every verify row. A fresh worker checks each task. Fixing gaps and naming a bug's lane are `/crav1-2-build fix-item` and `fix-bug` from 2.0.0-alpha.28, over the same engine words. The skill runs the engine words, starts the workers, and keeps one line per task. It never runs `git`, `gh`, `az`, `podman` or `docker` itself and never edits a file the engine writes.

## Preview, then yes

A write word given without `yes` prints a short plain preview of exactly what it would do and writes nothing: no file, no event, no host write. The same words with `yes` at the end do it. Your one closing yes per write is the approval, so no `approval.*` event is written for it. A refusal starts with `Refused:` and says what to do next. Every result ends with the engine's `Run next:`. Read-only words never take `yes`. Results are short JSON; `plain` prints text. Every word takes `repo <name>` from `.crav1-2/repos.json`.

## The words

| Word | Reads or writes | What it does |
| --- | --- | --- |
| `verify show <slug> [branch <name>] [full]` | reads | Each task in dependency order with its status, the TL;DR counts, what changed since the last verify row, the acceptance with no task, and rows dropped for removed tasks. `full` prints the whole table. |
| `verify record <slug> <T> verified\|failed\|unverified how "<text>"` | appends `verify.recorded` | One verify row. A repeat of the latest row appends nothing. A passing row ticks the task (`task.ticked seen: verify`); a later failed or unverified row unticks it while its branch is not merged. It never edits `spec.md`. |
| `verify next <slug>` | reads | The Result line and one `Run next:`, then `Waiting:` lines. |
| `verify deps <slug>` | reads | Each test dependency and whether it is running. |
| `verify tick-acceptance <slug>` | edits `spec.md` | Ticks an acceptance box only from a passing verify row. A file edit: no event. |
| `verify fix <slug> [<T>]` | reads | The fix queue, one item, its evidence, the branch and the rules. The skill word is `/crav1-2-build fix-item` (2.0.0-alpha.28). |
| `verify bug <slug> "<bug>" [seen ...] [shipping ...] [breaks "..."]` | reads | One named bug's lane. The skill word is `/crav1-2-build fix-bug`; `seen ci` (or `seen-in-ci`) is new in 2.0.0-alpha.28. |

## Status words

- **verified** and **failed**: the latest verify row says so and is newer than the task's last build commit.
- **claimed done, unverified**: built (a commit with a handover whose `left` is none) or ticked, with no newer verify row that says verified or failed.
- **stopped: <reason>**: `build stop` recorded it. Its `verify.recorded` row (`how` starts with `stopped:`) is a stop, never a verify result.
- **not built**: not started.
- **waiting**: a task it waits on is not built.

A task downstream of a failed task keeps its own status and says `depends on T7 (failed)`. The generated `verify.md` shows the same words, the unit status and the TL;DR counts, and, after the counts, the same `Acceptance with no task:` line `verify show` prints. The statuses come from the log and the acceptance items from the slice's `spec.md`, so the same log and the same `spec.md` give the same bytes on every machine. A slice with no `spec.md` gets no such line. A `spec.md` edit rebuilds the line; it is never read as a hand edit.

## Evidence

The `how` of a row is evidence a stranger could rerun: it names a command (in a code span, or starting with one such as `python3` or `make`) or a file, and is at most 300 characters. `verified` is refused for a task that is not built. A task verified on its unmerged branch names the branch and the commit in `how`.

## Dependencies first

`verify deps` reads the repository's own files: the compose files (`compose.yaml`, `compose.yml`, `docker-compose.yml`, `docker-compose.yaml`) for service names and host ports, and `.env.example` for `<NAME>_PORT` lines, then the test configuration: every `[tool.*]` table of `pyproject.toml`, `pytest.ini`, `tox.ini`, the `[tool:pytest]` section of `setup.cfg`, and a plain `.ini`, `.cfg` or `.toml` file at the root that the README or the test docs name. There a local `host:port` (`localhost`, `127.0.0.1`, `::1` or a compose service, also inside a URL) or a `port = <number>` key next to a service or host name is a dependency, named by its service or tool, else by its host and port. Only the host and port of a URL are printed, never its user name or password. A remote address is not a local dependency, a name or port already found is listed once, and a file it cannot read is skipped. It asks **podman** first and **docker** second (each found on the `PATH`, never assumed) with `ps -a --format json` and a 10-second timeout, and reads both output shapes. States: `running`, `stopped`, `no-container`, `no-runtime`. With no runtime it checks the port with a local connect to 127.0.0.1 (1-second timeout). A task label that names an address gets its health command (`curl -fsS <address>`) for you to run or confirm. The engine starts, stops and refreshes nothing. When one is down, a `BLOCKER:` line comes first and the skill asks once per dependency: `start`, `skip` or `stop`. A test skipped for a missing dependency goes under `Skipped tests` with the date in the reply, never to verified.

## Acceptance ticks

The acceptance items are the checkbox lines (`- [ ]`) under the spec's acceptance heading, `A<n>` by their place or their own `AC<n>`, and the scenario headings `### AC<n>:`. A box is ticked only when a passing verify row names the item (in its `how` or in the task's label). A failed row or no row keeps it open, with the reason. A scenario has no box: it is reported proven or open and never rewritten. The tick goes through the path guard and changes only `[ ]` to `[x]` on those lines.

## The fix queue

`verify fix` orders the queue the inner-loop way: failed, then claimed done unverified, then stopped; from 2.0.0-alpha.37 the open nominations follow, oldest first (A7 D3), and a nominated bug with no confirmed cause goes to the root-cause page (`build cause`) first. Not built tasks go to build, and acceptance with no task goes to the plan. It refuses a base branch. The rules: the smallest change that removes the confirmed cause (2.0.0-alpha.37; it was "the smallest fix only"), one fresh worker per item, never edit `spec.md`, never weaken the failing check, no unrelated refactor; rerun the row's evidence once before and quote the failure; rerun the same evidence and the repository tests after, in the same turn; commit with `ship commit`; `verify record` the new result, which ticks the task when it passes (the merge tick, `build tick`, stays as the safety net). One item per turn unless one cause covers several rows. There is no `fix-log.md`: the handover and the verify row carry the before and the after.

## The bug lane

`verify bug` classifies one bug you name (it does not go hunting) and prints `Bug`, `Seen`, `Breaks`, `Lane`, `Why`. With no `seen` it asks one question: verify, a report, production, or ci (a failing check on the pull request; 2.0.0-alpha.28, classified as the others are until its own lane in alpha.37). Lanes: a spec miss or an outside defect with no spec goes to **Specify** (the spec skill arrives in a later release); a plan miss goes to **Plan** (the plan step arrives later); a verify miss or a broken implementation goes to **Build** (`/crav1-2-build branch <slug>`). A verify failure on work not shipping yet stays in the fix queue. A host setting stays with host setup. Not real bugs: a design gap before build, an unfinished task, a one-off flaky check. It starts nothing and writes nothing.

## Fresh workers

Verify and fix run one fresh worker per task (decision N). The worker gets the slug, the task, the branch and the handovers `build handover show` prints for it; it reads the spec, plan, tasks and previous `verify.md` only as far as the task needs, runs the task's evidence, writes nothing to the log, and returns a status and the five-field handover, whose `checked` names the evidence and the result. The skill checks each handover with `build handover check` and records the batch with `verify record ... yes` after one yes. The handover is not stored on the verify row; `how` carries the evidence.

## Events

Only `verify record` appends: one `verify.recorded` (`task`, `result`, `how`). No new event type and no new field: an alpha.23 engine reads every log these words write.

## Since 2.0.0-alpha.38

- `verify record ... verified` also ticks the task (`task.ticked seen: verify`); a failed or unverified row on a done, unmerged task unticks it. The shared close-check runs after every row.
- `verify after-build <slug> [branch <name>] [task <T>]` (read-only): the tasks a build just built with no row yet, each with its proof line from `covers`, then the build's push and pull request.
- `verify suggest <slug> [all] | keep|dismiss "<text>" [where "<where>"] | dismiss|bring-back <SG>`: test suggestions as `suggestion.recorded`; the latest record wins. add-scenarios and make-plan show the kept ones.
- `verify explore <slug> [bug "<text>" [where "<where>"]]`: the packet for an exploratory pass, and each real bug as `nomination.recorded` kind bug for fix-bug.

## Two setups

The kit inside the source repo, or the kit in its own repo beside the code repo. With the code beside the kit, every word takes `repo <name>` from `.crav1-2/repos.json`: `verify deps` reads that repo's files and `verify fix` checks that repo's branch. Specs and the log stay where the kit lives.
