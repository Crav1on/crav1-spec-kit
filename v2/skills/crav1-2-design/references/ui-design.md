# ui-design (trial)

Only when the user types `ui-design`. It decides whether one spec needs a UI, and describes its screens in chat.

1. Ask once, as a card: does `<slug>` need a UI?
   - **Screens**: we describe them now; they are stored only after a yes.
   - **No UI**: nothing is written.
   - **Unclear**: nothing is written; the talk goes on.
2. No UI: run `design ui-design <slug> no`. Unclear: `design ui-design <slug> unclear`. Print the text and go on.
3. Screens: describe each screen in chat in the user's words (its name, what it is for, its parts). When the user is done, pass them as JSON on stdin, `{"screens": [{"name": "...", "what": "...", "parts": ["..."]}]}`, to `design ui-design <slug> screens`. Print the preview. On the user's yes, run the same words with `yes`: one page per screen under `crav1/specs/<slug>/ui/`, nothing else.

Sign-off and data modelling are not part of this word.
