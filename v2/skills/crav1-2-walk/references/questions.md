# Open questions: list, settle, hold and approve

Four words share one open-questions function on the event log (since 2.0.0-alpha.35). The engine never opens `spec.md` to find an open question: a question is `question.opened` minus `question.answered`, and a hold is a `question.held` event with a scope. **An open question with no hold blocks nothing.**

A target is one of:

- a spec slug: that spec's questions;
- `for-design <topic>`: the questions of one design topic;
- `all-open`: every open question.

With no target, ask for none: use the spec slug the conversation already names. When there is none, run `list-questions all-open`.

## list-questions

`/crav1-2-walk list-questions <slug> | for-design <topic> | all-open` runs `question list <target>` and writes nothing.

Print the engine text as it is. It shows:

- each open question with its handle (`Q-1A2B`), who it is for, and its holds (`holds every task of the spec`, `holds the tasks of step S2`, `waits for ...`), or `holds nothing`;
- the passages already matched to it, and the passages of captured notes whose words may answer it, not linked yet (`link-notes` records the answer);
- the questions asked of you that are still open;
- the approvals still waiting, and a count per person.

## settle-questions

`/crav1-2-walk settle-questions <target>` walks the open questions **one card at a time**.

1. Run `question settle <target>`. Show the card it prints, as it is. The options are `answer`, `keep-open` and `hold-tasks`. Never batch two questions into one card.
2. On `keep-open`, write nothing. Run `question settle <target> after <Q>` for the next card.
3. On `answer`, take the user's answer in one line. Pick the section it belongs to: Goals, Non-goals, Users and journeys, Acceptance checks or Constraints. When the answer contradicts a line the spec already says, quote that line as `contradicts`. Name where the answer came from as `source` when the user says it (a person, a mail).
4. Preview: run `question settle <target> answer`, with one JSON object on stdin:

   `{"question": "Q-1A2B", "answer": "...", "section": "Constraints", "contradicts": "...", "source": "..."}`

   Only `question` and `answer` are required. Show the preview, then ask one closing yes. On yes, run the same words with `yes` at the end and the same JSON.
5. The engine folds the answer into that section as one kit line. Every other line of the spec stays as it is. A contradicted line is never overwritten: one `**Conflict:**` line goes under it and names both sources, so both stay until one is settled. Then it appends `question.answered`, and `question.unheld` (`how: answered`) when the question was held. A design question with no spec changes only the log.
6. Take the next card until none is left.

A yes for an approval is not an answer. Never pass it as `answer`, and never write an `Approved:` line into the spec: the engine refuses both and names `record-approval`. Run `/crav1-2-walk record-approval <slug>` for it.

## hold-tasks

`/crav1-2-walk hold-tasks <Q> scope full|S<n> [waits-for <text>]` holds the tasks a question blocks:

- `scope full` holds every task of the spec;
- `scope S2` holds only the tasks whose step is S2.

`waits-for` names an outside pull request or release in plain words: its number, its branch or its target branch. `merge-pr ... for-release` lifts only a hold whose `waits-for` names that merge (`question.unheld`, `how: met`, with its `scope`); the bare word release meets nothing.

Run `question hold <Q> scope <scope> [waits-for <text>]` and show which tasks it holds now. Ask one closing yes, then run the same words with `yes`. It appends `question.held`.

## record-approval

`/crav1-2-walk record-approval <slug>` runs `question approval <slug>` and lists the approvals, each with the role whose yes it waits for and the tasks it holds.

- **Request one:** `question approval <slug> request "<role>" holds T2 T3`. It appends `approval.requested`.
- **Record a yes:** `question approval <slug> AP-1A2B role "<role>" who "<person>" source mail said-on 2026-12-20 quote "<their words>"`. It appends `approval.recorded`, with who said yes, the source (a link, `mail` or `meeting`) and the date on it, their words, and you as the one who accepted it with today's date (`accepted-on <date>` names another day). Both dates are kept. The preview shows the line `Approved: <person>, <source date>, <source>, "<quote>" (accepted by <recorder> <date>)`.
- **Clear a yes:** `question approval <slug> AP-1A2B clear material-change "<why>"` after a material change. It appends `approval.cleared` (`Cleared: <date>, material change: <why>`): the yes above it no longer counts and the tasks are held again. A new yes recorded after it counts, even in the same words.

The role must be the one the approval waits for. One role's yes never clears another role's approval, and your own yes on a card is not the role's yes: name the person. Each preview writes nothing; ask one closing yes, then run the same words with `yes`.

- **Checked before the write.** A date that is not `YYYY-MM-DD`, or a quote that holds a double quote, is refused and nothing is written. The quote passes the personal-data and secrets check first: a secret is always removed and is never a choice; personal data follows the data policy. Show what the check removed.
- **The constraint.** The preview shows the `## Constraints` line that names the person or the role next to the quote. With none, it says so, and you still ask. The quote does not satisfy the constraint until the yes is recorded.
- **A yes is not an answer.** A yes for an approval is never passed to settle-questions as an answer, and no `Approved:` line is written into the spec: record it here.
- **The live yes.** A task that runs live still needs the user's own yes in that build run (`build live <slug> <T> approve`, after its dry run). An approval on record never replaces it, and the task stays unticked until then; record-approval refuses the live approval.
- **Approval gates.** Verify, the merge, the ready check and the build walk each stop for an approval that still waits on the step's tasks. `question approval <slug> gate merge|verify|ready|walk [tasks T1 T2]` reads what the step's commits changed. A test-only, docs-only or chore-only change is an implied approval, said as `Approval implied: <kind> change (T<n>)`; verify and the merge record it themselves, and with `yes` the gate word records it too. Any other change gets one card: **Wait for the approval (Recommended)** (nothing changes; record the yes here when it comes) or **Skip it, with a reason** (the user types the reason; run the same words with `skip reason "<reason>"` and `yes`). The reason is recorded in the spec Trace and on the merge line, and a recorded skip releases the hold on its tasks. It is not the yes: a later yes is still recorded here. Never a silent skip: a skip without a typed reason is refused.
- **Ending.** Print the line, who it is for, the tasks it unblocks and the `Uncommitted:` line as the engine prints them. When a task can start, Run next is the build of that task, because that approval is on record and the task can start.
