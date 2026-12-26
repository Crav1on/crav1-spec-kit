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

## hold-tasks

`/crav1-2-walk hold-tasks <Q> scope full|S<n> [waits-for <text>]` holds the tasks a question blocks:

- `scope full` holds every task of the spec;
- `scope S2` holds only the tasks whose step is S2.

`waits-for` names an outside pull request or release in plain words: its number, its branch or its target branch. `merge-pr ... for-release` lifts only a hold whose `waits-for` names that merge (`question.unheld`, `how: met`, with its `scope`); the bare word release meets nothing.

Run `question hold <Q> scope <scope> [waits-for <text>]` and show which tasks it holds now. Ask one closing yes, then run the same words with `yes`. It appends `question.held`.

## record-approval

`/crav1-2-walk record-approval <slug>` runs `question approval <slug>` and lists the approvals, each with the role whose yes it waits for and the tasks it holds.

- **Request one:** `question approval <slug> request "<role>" holds T2 T3`. It appends `approval.requested`.
- **Record a yes:** `question approval <slug> AP-1A2B role "<role>" who "<person>" quote "<their words>"`. It appends `approval.recorded`, with who said yes and what they said.

- **Gates from the constraints:** `question approval <slug> gates` lists each `## Constraints` line where a named person gives a yes, with the tasks it would hold; on yes it requests each one once. A gate with no matching task is asked once, on its card.
- **The yes:** add `source <where>`, `said-on <YYYY-MM-DD>` and the quote. The preview shows `Approved: <who>, <said on>, <source>, "<quote>" (accepted by <you> <date>)` and the constraint that names the person, or says there is none. A secret in the quote is always removed; personal data goes while the data policy is on.
- **A material change:** `question approval <slug> AP-1A2B clear <why>` voids the yes; a new yes, even in the same words, counts after it.
- **Skip:** `question approval <slug> AP-1A2B skip` shows the card **Wait for the approval** or **Skip it, with a reason**; a skip needs `why <reason>` and releases the hold. A test-only, docs-only or chore-only task is an implied approval (`Approval implied: docs-only change (T3)`).
- A yes for an approval is never an answer to a question. The live yes is the user's own, in the build run.

The role must be the one the approval waits for. One role's yes never clears another role's approval, and your own yes on a card is not the role's yes: name the person. Each preview writes nothing; ask one closing yes, then run the same words with `yes`.
