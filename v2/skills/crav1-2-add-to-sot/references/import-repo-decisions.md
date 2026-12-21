# Decisions

A decision is a stated pick with its reason: "we chose a shared cache because several instances must see the same session". An idea, a proposal, or a discussion is not a decision. A pick with no recorded reason is a fact: keep it as a passage and write no decision.

Give each decision you would import in `decisions`, pointing at the passage that states it (`passage` counts from 1 in that note):

```json
{"note": "architecture-doc", "passage": 3, "question": "Where does session state live?",
 "options": ["a shared cache"], "chosen": "a shared cache",
 "why": "Several instances must see the same session", "original_date": "2025-03-04"}
```

List the options the source names. With only the pick, the engine adds `alternatives not recorded in the source`. `original_date` is the day the source says the decision was made; leave it out when the source does not say. Before the preview, run `starter check` with `decisions` (each with `question`, `options`, `chosen`) to find two decisions on one question and a pick that is not one of its options.

The preview lists every decision. Only the ones you confirm with the yes are written, one `decision.made` each, with the note passage as its `source`. A later decision on the same question replaces an older imported one.
