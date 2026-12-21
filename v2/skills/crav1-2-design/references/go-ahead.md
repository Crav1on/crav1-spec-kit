# Go-ahead

Only when the user says go-ahead. Never offer it.

1. Run `design go-ahead <topic> review` and print it. Then review in the spirit of `/crav1-review-architecture` against the end state it prints: gaps (environments, hosting, data flows, integrations, deployment), conflicts with what is already documented, missing decisions. Add your findings after the engine's. Write nothing.
2. No findings at all: go to 3. Otherwise ask one card:

   What should happen with these findings?
   - **Fix them first (Recommended)**: nothing is copied; back to the talk.
   - **Accept and copy**: keep the findings as they are and copy now.

3. On accept, or with no findings, run `design go-ahead <topic>`, adding `--slice <slug>` when the design is for one spec and `--accept-findings "<the user's words>"` once per accepted finding. While the log shows findings and none is accepted, it writes nothing.

It writes the topic under `## Decided, not built yet` in `crav1/sot/system/architecture.md` (never under `## Confirmed`), its open questions under `## Open questions`, one ADR per live decision, and `design.went_ahead`. Print its text as it is. Do not push, open a pull request, merge, tag or release, and name no planning step.
