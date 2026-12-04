# crav1-add-to-spec: asked of you (1.220.0)

Read only when the detect step below found at least one question in the source. With no hits, say nothing and do not open this page.

## Find them

After the source is read, run `<interpreter> -X utf8 scripts/asked_of_you.py detect --source <source file> --user "<git config user.name>"`, as `crav1-docs/reference/running-scripts.md` says. It is read-only. A question counts when it names you, or speaks to the reader as `you` (or `du`, `Sie`, `je`, `u`, `vous`, ... in the source's language), and does not `@`-name someone else. Quoted earlier mail (`>`) is skipped.

## The ending

Pass the result to the ending: `scripts/ending.py ... --asked-of-you <detect JSON file> --vendor copilot`. The ending adds an `Asked of you:` block after `Run next:`, one line per question with the source line, for example:

```
Asked of you:
1. "Can you confirm the cut-off time for contoso orders?" (line 12)
```

## The card, one per question

Ask each hit's `card` as it is: one question, two options, the recommended one first.

Card: Draft a reply to the cut-off time question from line 12?
- **Draft a reply from the specs (Recommended)**: answer from the specs and notes with their sources, in the source's language; shown here only, never sent. Why: the specs may already hold the answer.
- **Skip it**: draft nothing; the question stays in the Asked of you list.

## On a yes

1. Look up the answer in `docs/specs/`, `docs/system/` and `docs/notes/`. Quote each fact with its source as a code span, for example `` `docs/specs/orders-api/spec.md` (Cut-off time) ``.
2. Draft the reply in the source's language (`language_name`), in a fenced block, under `Draft reply (not sent):`. It is shown here only; nothing is written and nothing is sent. The kit never sends it.
3. When the specs and notes cannot answer it, or answer only part, say what is missing in one line (`The specs do not say whether the cut-off is local time.`), then offer an ask draft instead: a short message, in the same language, that asks the person who knows. Same card shape: **Draft the ask (Recommended)**, shown here only, never sent; **Skip it**.

Never answer from memory or guess. A question already answered in this run's spec change cites that change.
