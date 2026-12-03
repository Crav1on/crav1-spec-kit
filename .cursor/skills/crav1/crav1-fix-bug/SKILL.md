---
name: crav1-fix-bug
description: >-
  Use when the user names one real bug. Says where it was seen, which spec or
  shipped behavior it breaks, and which lane fixes it. Cross-cutting. Does not
  hunt, edit code, open a pull request, or create a work item.
disable-model-invocation: true
icon: alert-triangle
color: orange
---

# Fix a bug

Name **one** real bug they already named. Say where it was seen, what it breaks, and which lane owns it. Then stop.

Command: `/crav1-fix-bug`.

This is cross-cutting. It is not a lane. It is not a stretch of verify. It is not `/crav1-fix-build-gaps` and not `/crav1-fix-build-gaps`. Those walk the inner loop on work that is still in Build. This skill is an intake for a bug that already exists.

Run it only when **this turn** names a real bug. If this turn does not name one, stop. Do not go hunting. Do not scan the repo, `verify.md`, issues, tickets, or production. Do not pick a bug for them. Do not ask them to choose from bugs you found.

It is not a skill that runs because a repo is new. Spark, ideas, intake, and match do not run it. Specify, plan, and verify do not run it. It is not started automatically. Other skills do not run this one.

This command is a starter option. When the user asks for startup options, name only `/crav1-spark-to-spec`, `/crav1-ideas-to-spec`, `/crav1-bundle-to-specs`, `/crav1-existing-to-specs`, `/crav1-read-environment`, and `/crav1-fix-bug`. That ask names the list. It does not run this command and does not move work into a lane. Every other skill is a later skill. This command still runs only when the user names a real bug.

## A real bug

A real bug is one of these:

- A verify failure on work that is **already shipping**
- A defect that comes in from **outside** (a report, or production)

These stay where they are. Say which row it is and stop. Do not name a lane for them.

| What they brought | Where it stays |
| --- | --- |
| A design gap found before Build | The spec |
| An unfinished task | That task |
| A one-off flaky check | A note, unless it keeps blocking ship |
| A missing or wrong host setting (a branch policy, required build, reviewers, an approval, a variable group) | Host setup. Point at `/crav1-host-setup`. Do not run it |
| A verify failure on work that is not shipping yet | The inner loop. Point at `/crav1-fix-build-gaps` (skill `crav1-fix-build-gaps`, `branches/verify-gaps/BRANCH.md`). Do not run it |

A one-off flaky check that **keeps blocking ship** is a real bug. They have to say it keeps blocking ship. Do not decide that by hunting.

Work is already shipping when they say it shipped, it is in production, or the failure is on the default branch after the change merged. A failure on the feature branch still in Build is the inner loop.

## Where it was seen

Say one of: **verify**, **a report**, or **production**.

Use the place they already named. If they named the bug and not the place, ask with options only. The options are verify, a report, and production. Stop until they pick. Do not guess. Do not hunt for the place.

## What to say

Read only what they pointed at, plus the spec or the shipped behavior they said it breaks, when that file is already in front of you. Do not search the repo for a matching bug. Do not write files.

**Cause only inferred (1.219.0).** Read `references/root-cause.md` only when nobody has shown the cause yet. Its read-only investigation comes first, and only a confirmed cause gets fix options, a recommendation and a lane's Run next.

```text
Bug: <the name they gave, or one line from what they named>
Seen: <verify | a report | production>
Breaks: <docs/specs/<slug>/ or the shipped behavior, one line>
Lane: <Specify | Plan | Build>
Why: <one line>
```

Name the lane. Do not start it. Do not run the command that lane would use.

| What is wrong | Lane |
| --- | --- |
| Spec miss. The spec does not say what shipping behavior must be true, or shipping behavior and the spec disagree | Specify |
| Plan miss. The plan never named the file or the check this bug needed | Plan |
| Verify miss, or the implementation is broken against a spec and a plan that already say the right thing | Build |

A spec miss goes to Specify. A plan miss goes to Plan. A verify miss or a broken implementation goes to Build.

If the bug is a defect from outside and no spec says what shipping must do, the lane is Specify. Do not invent the spec text. Do not create a slug.

If they did not point at a spec and none is already in front of you, `Breaks` is the shipped behavior in their words. Do not write `spec.md`.

## Picture offer

When the bug they named changes how the parts connect, ask once at the end. A connection change is which part talks to which: talks to, calls, sends, or reads from, including a line stated as does not. A bug that leaves those connections as they are does not get this question.

The question is exactly:

The system picture may now be out of date. Run `/crav1-refresh-system-notes`?

Options are yes and no. Do not run `/crav1-refresh-system-notes`. Do not start the lane. Do not edit the picture.

## Stop

Do not edit code. Do not edit `spec.md`, `plan.md`, `tasks.md`, or `verify.md`, except the task rows the gap path writes after the user's yes (below). Do not open a pull request. Do not create an Azure Boards work item. Do not write `work-item.md`. Do not call Azure DevOps. Do not pass `--work-items`. Do not commit. Do not push.

Do not run `/crav1-spark-to-spec`, `/crav1-ideas-to-spec`, `/crav1-bundle-to-specs`, `/crav1-tighten-spec`, `/crav1-plan-from-spec`, `/crav1-build-tasks`, `/crav1-fix-build-gaps`, `/crav1-verify-build-against-spec`, `/crav1-open-pr`, `/crav1-refresh-system-notes`, or `/crav1-finalize-commit`.

This skill does not run another kit skill. Do not open those skill files. A refused start because a skill is command-only is expected. Continue to the Run next. The rule is [open-skill-file.md](../crav1-docs/reference/open-skill-file.md) (1.134.0).

## Hard rules

- No bug named in this turn: stop. Do not hunt.
- Not a real bug: say where it stays and stop. Do not name a lane.
- Name the lane for a real bug. Do not start that lane.
- An unconfirmed cause gets no fix and no hand-off to a fix skill (`references/root-cause.md`).
- No code edits. No spec edits. No pull request. No Azure Boards work item.
- Not a stretch of verify. It is not a skill that runs because a repo is new. It is not started automatically.
- When the bug changes how the parts connect, ask the picture question once. Do not run `/crav1-refresh-system-notes`.

One Run next for the lane this run picked. Do not list the other lanes. Do not run it.

- Spec miss: the Run next reason "the bug is a spec miss" and the command alone in its code span `/crav1-tighten-spec`
- Plan miss or code miss, with a spec folder (1.218.0): first one read-only look at `tasks.md` for a row that covers the fix, with the check step of [gap-path.md](../crav1-docs/reference/gap-path.md). Covered by an open `T<n>`: Run next `/crav1-build-tasks <slug> T<n>`. Not covered: that page's **Add as work?** card, small fix recommended; on yes the kit writes the rows and the Run next builds them. Never send a missing row to `/crav1-plan-from-spec`.
- Plan miss with no spec folder: the Run next reason "the bug is a plan miss" and the command alone in its code span `/crav1-plan-from-spec`
- Code miss with no spec folder: the Run next reason "the bug is a code miss" and the command alone in its code span `/crav1-build-tasks`
- Host setting: the Run next reason "the bug is a host setting" and the command alone in its code span `/crav1-host-setup`
- Not a real bug: `Run next: nothing needed now.`

## Run ending (1.122.0)

End as [run-ending.md](../crav1-docs/reference/run-ending.md) says.
