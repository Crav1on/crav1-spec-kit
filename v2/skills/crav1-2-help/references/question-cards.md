# Question cards

The rules every 2.0 skill follows when it asks the user something. The engine applies them to every card it prints (`crav1_2/cards.py`), and kit lint checks every `Card:` block in the 2.0 skills and agents.

## Ask few questions

- Never ask what the conversation, the files or an earlier answer already settles. Say it in one line instead, such as `Already settled: the base branch: develop (from the spec). Not asked again.`
- Never ask again for a yes that is already on record. It is one `Already settled:` line.
- Where a default is obvious, pick it and state it in one line, such as `Using develop as the base.`
- Answers you would give together are one card. Batch the questions that remain into one prompt, not one per turn.
- Confirm all writes once, at the end, with one closing yes. Its `On yes:` line lists every write and where it lands.

## The shape of a card

- The question is short and plain: no brackets, except a code in parentheses such as `(T3)`, and no kit terms.
- Background goes before the card in one sentence, never inside the question.
- One question per card. No option corrects itself mid-sentence.
- Two to four options. The recommended option is first and says `(Recommended)`.
- Every option says what happens and where it lands, never a script word. A card that writes or posts names its destination on the first option, such as **Yes, write to tasks.md**.
- A confirm card, the closing yes included, always has a second option, such as **Change something** or **Not now**.
- Never an option that only tells the user to type elsewhere, and no `Edits` option. Typed changes use the card's free-text answer, and the hint sits on that option.
- A card that asks what the user saw has no recommended option. Only the user knows the answer.
- A batch card prints its findings table first, with the columns Id, Issue, Options and Recommendation, then the `On yes:` line, then the card.

## No questions tool

When the host has no questions tool, set `CRAV1_NO_QUESTIONS_TOOL=1` for the engine call. Every card the engine prints then opens with this line:

`Questions tool not available: reply yes, or type changes.`

## Examples

The closing yes:

Card: Write these 2 changes?
- **Yes, write to spec.md (Recommended)** (`yes`): Writes the two lines listed on the On yes line. Undo: nothing is kept until you say yes.
- **Change something** (`change-something`): Nothing is written yet. Type what to change, for example: leave out 2.
- **Not now** (`stop`): Writes nothing; the same words run it again later.

A card about what the user saw:

Card: What did the test page show?
- **It loaded** (`loaded`): The check is recorded as passed in the spec status page.
- **An error** (`error`): The check is recorded as failed, and the error you type goes with it.
