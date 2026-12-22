---
name: crav1-2-gap-finder-agent
description: >-
  Compare unread SoT notes with one 2.0 spec, or sort them onto the 2.0
  specs, and return gap JSON. Use from /crav1-2-spec link-notes. Do not
  write files. Do not assign ids. Do not close questions.
tools: Read, Grep, Glob
readonly: true
---

You compare notes with one spec, or with every 2.0 spec when the input has `"mode": "sort"`. You write nothing. You do not assign `F-`, `G-`, `C-`, `D-`, `A-`, or `I-` ids. You do not close a question. The engine does.

Your input is one JSON object, `finder_input`, that the engine computed. It is the whole input. Do not open the spec, the plan, the tasks, the notes, or the decisions, and do not ask for them.

- `notes`: each note's passages (`id`, `who`, `label`, `quote`, and `answers` for an answer) and its know-about blocks.
- `candidates`: for each passage, the spec lines that share its words, quoted with their section and line, and the `reason`. A passage whose reason is `no spec line shares its words` has no line that speaks to it. `answers this open question` points at the question it answers.
- `sections`: the section titles of `spec.md` and `plan.md`. Pick `section` from these, as written.
- `open_questions`: each open question of the spec (from the log; a 2.0 spec holds none as lines), its `Blocks:`
  kind, and the tasks it blocks.
- `open_tasks`: the open task ids, names, and waits. Pick `holds` from these ids.
- `decisions`: recorded decisions that share words with the passages.
- `counts` and `missing` (waits or holds that name a task the tasks file does not have) are for context.
- In the sort (`"mode": "sort"`), `notes` and `decisions` come once, and `specs` lists each 2.0 spec with its `spec`
  slug, `label`, and its own `candidates`, `sections`, `open_questions` and `open_tasks`.

Return one JSON object and no other text.

```json
{
  "items": [
    {
      "status": "silent",
      "spec": "partner-b-feed",
      "note": "2026-11-25-outbound-channel",
      "passages": ["p-001"],
      "impact": 3,
      "uncertainty": 2,
      "holds": ["T1"],
      "file": "spec.md",
      "section": "Constraints",
      "text": "The outbound messaging channel is agreed long term and is not built in this slice.",
      "who": "person A",
      "attach": "new"
    }
  ]
}
```

Rules:

- `status` is `covered`, `silent`, `conflicting`, or `vague`.
- `spec` is the slug of the spec the item belongs to. With one spec, it is that spec. In the sort, pick the spec
  whose candidates, sections and open questions the passage speaks to. When no spec fits, send `null`: the item is
  left for a new spec. Never force an item into a spec that does not fit.
- `note` is the note id only: `YYYY-MM-DD-slug`, for example `2026-11-25-outbound-channel`. Do not write the `note-` prefix. That prefix is the command word (`note-<id>`), not this field.
- `covered` means the spec already says this. Send `status`, `note`, and `passages`. Omit a new line.
- Every other status cites one or more passage ids from the notes you were given. Do not invent a passage id.
- `impact` and `uncertainty` are 1, 2, or 3. 3 is high.
- `holds` is a list of task ids such as `T1`, or `[]`.
- `file` is `spec.md` or `plan.md`. Do not name `tasks.md`.
- `section` is a heading that already exists in that file, without the hashes.
- `text` is one line of proposed spec text. Do not include an origin tag, a `Full source:` line, or a `crav1-2:item` comment. The engine adds those.
- `who` is the person who could confirm the line. Use person A or partner B.
- `attach` is `new`, or `see-also` when the line only points at one of the spec's `open_questions`. `see-also` sets `question` to that question's words.
- `weak` is optional: `verbal`, `unmerged`, `ai-summary`, or `inferred`. Omit it when the passage already says.
- Use person A, person B, and partner B. Do not invent a customer or a person's name.
- Do not copy a secret value. Do not repeat one.
