# Go-ahead

Only when the user says go-ahead. Never offer it.

1. Run the architecture critic on the topic (`/crav1-2-review check-architecture <topic>`, recorded on a yes). Then run `design go-ahead <topic> review`, adding `--slice <slug>` when the design is for one spec and `--diagram-file <file>` per diagram drawn in chat (written outside the repo). Print it: the findings, the critic's among them, then the draft ADRs and diagrams, read-only.
2. No findings: go to 3. Otherwise ask one card:

   What should happen with these findings?
   - **Fix them first (Recommended)**: nothing is copied; back to the talk.
   - **Accept and copy**: keep the findings as they are and copy now.

3. On accept, or with no findings, run `design go-ahead <topic>` with the same flags and `--accept-findings "<the user's words>"` once per accepted finding.

It writes only `crav1/sot/system/` and the spec's `adr/`: the topic under `## Decided, not built yet` in `architecture.md` (never `## Confirmed`), its open questions linked (not copied) under `## Open questions`, one ADR per live decision, the diagrams, and `design.went_ahead`. Print its text. Do not push, open a pull request, merge, tag or release, and name no planning step.
