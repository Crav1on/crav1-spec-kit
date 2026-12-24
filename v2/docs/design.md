# Design: the sandbox, the proposal export and what comes back (2.0.0-alpha.44)

`/crav1-2-design` is a talk about one topic that saves only what you confirm. The log is the memory. This page owns the sandbox and the exports; the session itself (its words, decisions, stages and go-ahead) is in [flows/design.md](flows/design.md). Each topic owns one sandbox folder, `crav1/design/<topic>/`, with or without a branch (2.0.0-alpha.40). It holds two parts, and both keep only `.md` files in git:

| Folder | Holds | Written by |
| --- | --- | --- |
| `reviews/` | A kept architecture or security review, `<YYYY-MM-DD>-<check>.md` | `/crav1-2-review ... keep-review`, after a yes |
| `exports/` | The proposals, `<YYYY-MM-DD>-short.md` and `<YYYY-MM-DD>-technical.md` | `/crav1-2-design export-proposal <topic>`, after a yes |

The path guard refuses any other name in the topic folder, and any suffix but `.md` under `reviews/` and `exports/`.

## .md in git, .pdf/.docx in Downloads

Decision 48 and Folder Decision 3 set the rule for every export:

- **Markdown in git.** The `.md` proposals go to the topic's `exports/`. This is the only export kept in git. The kit does not stage or commit them; `design commit <topic>` takes only the log and the design views. Name the two files to `/crav1-2-commit` when you want them committed.
- **Binaries to Downloads.** The `.pdf` and `.docx` of each proposal are rendered to your Downloads folder, `~/Downloads`. They never go into the repo and are never staged. When that folder is missing, it is made first and the note says so. A Downloads folder inside a repository is refused.
- **The git check.** Before the ending, the engine reads `git status --porcelain`. A `.pdf`, a `.docx` or any other non-`.md` export path there refuses the run.

## The two proposals

`export-proposal` reads the log only: the topic's end state, the decisions that stand (the pick, the options weighed, the why), the stages and the open questions. Both proposals say what, why, and what it mitigates or enables.

- **The short proposal** is for decision makers outside the team: what, why, what it enables and mitigates, how many questions are open, and what is asked of them.
- **The technical proposal** is for the people who build it: each decision with its options and why, what it enables, the stages, and every open question with who it is asked of.

Both are outside text. They say "feature", name no kit word, task handle, kit id or kit path, and pass the shared posted-text check (`review plain feature`). A line that would not pass is left out and counted in the note. To change a line, reword its decision in the session; do not edit the export.

## How the links look

The closing note lists every written file. Each line has a clickable link (a `file://` URI) and then the plain path:

```text
- [2026-12-23-short.md](file:///home/person-a/work/sample-repo/crav1/design/sample-topic/exports/2026-12-23-short.md) · `crav1/design/sample-topic/exports/2026-12-23-short.md` (in git, not staged)
- [sample-topic-2026-12-23-short.pdf](file:///home/person-a/Downloads/sample-topic-2026-12-23-short.pdf) · `/home/person-a/Downloads/sample-topic-2026-12-23-short.pdf` (Downloads, outside git)
The .pdf and .docx files are in the Downloads folder, outside git on purpose: only .md exports are kept in the repository.
```

## What comes back

An edited proposal, whether its `.md`, its `.docx`, or its `.pdf` when a PDF tool is installed, comes back only through capture: `/crav1-2-add-to-sot import-file <file>`. The engine knows the export by its name and compares it with the export as written. Only the changed or added lines become passages of one `from-document` note, with a flat redacted text copy beside `note.md`. The note is linked into the topic. The file itself stays where it is. Nothing edits the design or a spec; the note waits for `/crav1-2-spec link-notes`.

The same export machinery serves `/crav1-2-spec export-spec <slug>` (EARS, OpenSpec, YAML, JSON or BMAD, or the whole spec). A spec folder has no `exports/`, so every spec export goes to Downloads.
