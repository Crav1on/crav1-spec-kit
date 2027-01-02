# make-plan

`/crav1-2-walk make-plan <slug>` plans one 2.0 spec: it checks the spec is ready, lists what the plan may miss, then writes the plan's reasoning and cuts the tasks after one recap card and one yes (since 2.0.0-alpha.36). In the walk, the part **Plan the approach and risks** (`plan-approach`) runs these same steps in its fresh worker. The next part, **Cut the tasks** (`cut-tasks`), checks the cut: it runs `plan missed <slug>` again and adds what is still missing through `edit-task`.

## 1. The plan check

Run `python -X utf8 -m crav1_2 plan check <slug> plain`. It writes nothing. It stops with `Refused:` when the spec is not an active 2.0 spec (parked, retired, or a 1.x folder), or when it is missing any of these, and it names each one:

- a **primary user**: a `Primary user:` line, or a filled line under Users and journeys;
- a **v0**: a Goals line or a step outcome that starts with `v0`;
- **non-goals**: at least one filled line under Non-goals;
- an answer to a question that **holds planning** (a finding with `blocks: plan`).

Beside `spec.md` it reads the spec's `diagrams.md`, `adr/` and `export/` when they are there, and names them on its `Read beside spec.md:` line. The spec is the source of truth: a diagram, an ADR or a text export (a binary file is only listed) clearly contradicts it when it uses, as an item id, an id in the spec's own format that the spec does not have, or gives a digit for a spec id where the spec's line gives another digit. The check then stops, writes nothing and points to tighten-spec or export-spec; print that line and end. Any other difference, such as `once` against `1 time` or `S3` as a service name in running text, is a warning with its file and line, and `plan write` adds it as its own line under `## Risks`; do not ask about it.

On a stop, print the line and end: the spec is tightened first, through the walk.

## 2. What have I missed

Before any task is cut, run `plan missed <slug> plain`. It lists the acceptance items and spec steps no task covers yet and the open questions. Add your own points: what the spec implies but does not say (a failure path, a migration, a permission, a person who must say yes). Show every point to the user, in plain words, before the cut. The points go into the recap card too.

## 3. The plan and the cut

Draft one JSON object and give it on stdin to `plan write <slug> plain`:

```json
{"plan": {"constraints": ["..."], "approach": ["..."], "risks": ["..."]},
 "linter": "ruff",
 "missed": ["your own points from step 2"],
 "tasks": [{"label": "Read the partner feed", "step": "S1", "covers": ["AC1"], "checks": ["lint", "unit"],
            "files": ["src/feed/*.py"]},
           {"label": "Check the feed by hand with the operator", "step": "S1", "covers": ["S1"],
            "checks": ["manual"], "steps": ["Open the import log", "Say whether the rows match"]},
           {"label": "Retry a failed import once", "step": "S2", "covers": ["AC2"], "checks": ["lint", "unit"],
            "after": ["S1"]}],
 "pieces": {"feat/feed-reader": "finish"}}
```

- **plan.md holds build reasoning only**: constraints, approach and risks. The engine adds the built pieces it plans around, read from the spec's work branches on the log without changing them, and keeps the Files likely touched that the code-check part wrote. No task, check box or acceptance line goes in.
- **Kept-open questions are Risks.** When the spec is ready but an open question does not hold planning, the engine writes each such question as its own entry under `## Risks` in plan.md; `plan check` lists them. Do not ask whether to park it, keep it or answer it, and do not answer it yourself; answering stays with settle-questions.
- **One choice per built piece.** The recap lists each built piece with `finish`, `add-a-test` and `leave`. Ask the user for each piece and put the answer in `pieces`, keyed by the piece name the recap shows. `finish` cuts one build task, `add-a-test` one test task (`{"choice": "add-a-test", "checks": "integration"}` for an integration test; `unit` is the default), and `leave` cuts nothing. The Built pieces line in plan.md records the choice. The yes is refused while a piece has no choice, and the refusal names it.
- **Tasks are events.** Each task is small, testable on its own and tied to the spec: `covers` names the acceptance ids or step ids it proves. When the spec has steps, each task names its `step`; the engine groups the cut by step.
- **Only real waits.** `after` names an existing task (`T1`), an earlier task of this cut (`#1`, its place in the list) or an earlier step (`S1`, all its tasks). Never add a wait for order alone; the engine infers none.
- **Checks per task.** A build task names the linter (`lint`, with the repo's linter in `linter`) and at least one verify kind (section 4). A **guided** task, steps a person follows, has `manual` in its checks and its steps in `steps`; the engine writes them to `crav1/specs/<slug>/manual/<task>.md`. A **host-setup** task has `host-setup`. The kind is only ever a checks value; there is no kind field. The guided and host-setup runs come in a later version.
- **Approvals from the constraints.** A `## Constraints` line where a named person or role gives a yes before something (`The security lead gives a yes before the retry goes live.`, `Person B approves the export.`) becomes one approval that holds the tasks that do that work: one `approval.requested` with the role, what the yes is for, and its tasks. The card suggests the tasks from their labels; to name them yourself, put them in `approvals`: `{"security lead": ["#3"]}`. An approval with the same role and what is never written a second time. When no task matches, the engine asks once which tasks; ask the user and put the answer in `approvals`. The plan never records the yes and never writes `Approved:`: that is `record-approval`.

Without `yes` the engine prints the one recap card: the missed points first, then the plan.md sections, then the tasks by step, each with its kind, covers, checks, files and waits. Show it as it is and ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop** (`yes`, `change`, `stop` where the host has no cards). On yes, run the same words with `yes` and the same JSON. On change, redraft and show the card again.

With `yes` the engine writes plan.md, appends one `task.created` per task, writes each guided steps file and rebuilds `tasks.md`. When the part reruns, a task the spec already has (the same label) is kept as it is and not cut again; the card says so. To add or change one task later, use `edit-task`.

## 4. The checks each task needs

The plan names the checks; it writes no test code and invents no behaviour. `checks` holds the verify kinds. `verify_note` holds the named checks in one line, items split by `;`, each `<kind>: <named check>`, as in `unit: one row parses; unit: a blank row is skipped`. A kind is one check or many, not one test per kind. The engine refuses a cut that breaks a rule below and names it.

- **No linter.** Search the repo for a linter or checker that covers the code these tasks touch; never install one. When there is none, set `linter` to `none`: the cut stops before Build and the engine names no build command. Ask the user: `add-one` (they add a linter to the repo themselves, then make-plan runs again with its name in `linter`) or `go-on-without` (put it in `no_linter`; no task names `lint`, and plan.md says there is none).
- **Always available**: `unit` (one piece, in process), `system` (the whole path), `browser` (someone uses the screen), and `integration` only when an edge exists: the boundary where two parts meet, named in `edge`.
- **Only when needed**: `contract` (two parts share a published API or message shape; name it in a `contract:` item), `load` or `speed` (only with a limit the spec states, quoted word for word in its item; never an invented goal), `accessibility` (with the `browser` check), `ui` (a `ui:` item naming the screen's check in its own words), `golden` or `property` (an algorithm with many inputs, named in `algorithm`).
- **An algorithm** the spec states is named in `algorithm` and gets at least three named checks, corner cases of the behaviour the spec states among them (`unit: corner case <the case>`); never a new rule to have a corner case. A spec line that names an algorithm while no task does is a point on the card.
- **Touching behaviour that already works** is named in `touches` and gets a regression check: an item that names `regression` and fails if that behaviour broke. Regression is a named check, not a kind. **Two parts that meet** are named in `edge` and get an `integration` check.
- **Kept security checks**: the open kept security findings (`crav1/sot/system/security.md`) and each line of a spec's own `## Security` section (`SEC1`, `SEC2`, by place). The card lists them as the trace. Map each in `security`: `{"FN-1JA6": "#2"}` (a task of this cut) or `{"SEC1": "covered by T1"}` (a task that already proves it); do not copy the check into the acceptance lines. A mapped finding is linked to its task, so the close-check closes it once that task is verified and merged. The yes is refused while a check has no task. When a kept check clashes with a non-goal, write `clash: <the non-goal>`: the cut stops and names tighten-spec; never encode the clash as a task.
- **Kept test suggestions**: a kept suggestion from suggest-tests whose `where` names a spec item is already an acceptance line. A task that covers that item maps it and keeps the kind the suggestion names (a unit suggestion gets `unit`); never another kind. A dismissed suggestion, or a line under a spec's `## Dismissed test suggestions`, is not planned: a task or named check that plans one is refused.
- **Production verify.** Verify runs on DEV or TEST. A check on production may only read: health, version, config, or that a resource exists. A write to production (posting a message, running a job, loading data) is its own task: `prod-write` as one item of its `verify_note`, its `owner`, the user's yes on the card, and a Risks line that names it (`Task #2 posts one message to production; ...`; plan.md gets its T#). A manual task whose own words drop or change production data needs `owner` and a Risks line too.
- **The prod lint** reads each `;` item and flags only one whose target is production and that writes, `integration:` items included. A `main.prod.bicepparam` file name, a `PROD-like` setting, a `unit` or `contract` item and a local compile item that is purely a compile or build step are never flagged. The card shows it, and the yes is refused while it has a problem. After the cut, and whenever plan.md or a task changes, run `plan lint <slug> plain`: it reads the spec as it is now and ends with `Lint: N problems.` The repo's `lint` word reports the same problems.
- **Stay out**: Smoke after deploy, chaos and fuzzing for its own sake stay out; there is no such kind, and a label or item that plans one is refused. A property check for an algorithm stays.

## Planning only

- **No application code.** make-plan writes no feature file, no refactor and no scaffold, not even a quick one. When the user asks to build, say no and tell them to start a new chat with the plan: plan.md and the tasks in `tasks.md`.
- **The files, not the host plan UI.** Do not use the host plan UI (Cursor Plan Mode or Claude Code plan mode) as a substitute for the files. The plan is plan.md and the tasks this run cuts; write them even when the host shows its own plan.
- **Nothing invented.** Do not invent endpoints, entities, screens or a performance goal the spec does not require.
- **No other skill's review.** Do not run review-security, review-pr or suggest-tests. Map the kept security checks and kept test suggestions that are already written (section 4).

## Every step

`PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory, also when the code lives in a repo beside the kit. Do not pipe the output. A line that starts with `Refused:` stops the step: print it. Print the `Run next:` ending as it is and add no `Next:` line.
