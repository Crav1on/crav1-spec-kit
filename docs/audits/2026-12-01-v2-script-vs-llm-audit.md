# Kit 2.0 script versus model audit (2026-12-01)

Read-only look at the kit 2.0 engine on `release/kit-2.0.0-alpha.7-phase-3` (2.0.0-alpha.7, phase 3, which includes the phase 2 scenario hook). No engine behavior was changed for this audit. Example names are generic: the slice is `contoso-feed`, the people are person A and partner B.

**Answer.** No. Counting ticks, reading a plan, and naming a pull request (PR) from local files is a script for the ready check, and that script prints one JavaScript Object Notation (JSON) result. The large language model (LLM) is told to print that result and stop. The same split does not hold for the other commands. The source of truth (SoT) capture and the link command still hand the model the raw mail, the raw spec, and the raw `tasks.md`, and the model does parsing a script already knows how to do. Continuous integration (CI) status and a live PR thread are not read by any 2.0 script, and the model is not asked to read them either. The phase 2 Given/When/Then parser is a hook that reports "not checked".

Line references were refreshed on 2026-12-04 to the code after `main` was merged into this branch (2.0.0-alpha.8 and 1.x up to 1.222.0). The findings are unchanged; where the merged code now differs from what a finding describes, a short refresh note says so.

**Status after 2.0.0-alpha.9 (unreleased, 2026-12-04).** The sections below still describe the code as audited. The line references point at that code, not at alpha.9. Fixed in alpha.9:

- One shared parser for slice files (section 3: task checkbox line, open questions and `Blocks:`, `## Risks`, PR notes; section 4: `holds.py`, `file_pr`). Every engine reader now goes through `crav1_2/slice_parse.py` (a5c5f819).
- The gap finder gets a script result, not the four raw files (section 2 item 1; section 4: `holds: ["T99"]` is now refused). `link-to-spec` records `model_use` with the four counts from section 5 (0bb6b6e9).
- Mail capture uses one mail parser (section 2 item 2; section 3 "Mail dates"; section 4 `intake.py:135`). `crav1_2/mail_parse.py` splits the mail, reads dates, and finds signatures. The new read-only `mail-messages` word gives the extractor one object per message. The engine stamps and drops; the skill text no longer asks the model to. A quote whose message has no date, or that the parser cannot find, is reported instead of keeping the model's date (70f3a4f6).
- Given/When/Then (section 2 "Phase 2 scenarios"; section 4 `scenarios.py`). The stub this audit saw was already replaced in alpha.8, so alpha.9 finishes that parser. It adds a missing Then, an unknown reference, and malformed keywords, puts a line on every finding, and lists the findings in the read-only ready check (7b374365).
- CI and live PR threads (section 2 "CI and live PR threads"). The new read-only words `ci-status` and `pr-threads` read `gh` or `az` and print short JSON. A host that cannot be read is reported, never a failed check. They are not wired into the ready check (e8e4d63b).

Still open after alpha.9:

- Section 2 item 3: the model still reprints finished script text (ready check, show-sot, cards). That needs the host to show the text.
- Section 2 item 4: `this-session` still sends the chat to a second agent.
- Section 2 item 5: `from-sources` still has the model copy quotes the engine re-reads.
- Section 2 item 6: the capture skill still tells the model to read `git config user.name`, and the ready-check skill still lists spec folders.
- Section 3: "Which question an answer belongs to" (word overlap in `questions.py` against an exact match in the ready check) and the `Branches` range wider than 40 in `branch_map.py`.
- Section 4: `quotes.py` still reads every Codex session file that names the repo, and `questions.py` ties and short overlaps are still untested.

Rough shares below are for one contoso run: about 20 task lines, a spec of a few sections, one 15-message mail, and one meeting note. They are shares of that step, not a measured token log.

## 1. Every command and skill, step by step

Who is `script` when a Python file decides the step and prints JSON or text, `LLM` when the skill or agent text tells the model to read, judge, or write, and `mixed` when both do the same job. A command is a `python -m crav1_2` word or `v2/install.py`. A skill is the `/crav1-2-*` text. The engine command and the skill are both listed when both exist.

| Command or skill | Step | Who | File and line |
| --- | --- | --- | --- |
| `help` (engine) | Print the word list and stop | script | `v2/crav1_2/cli.py:390` |
| `init` | Create `.crav1-2/` and an empty event log | script | `v2/crav1_2/cli.py:80`, `v2/crav1_2/repo.py:33` |
| `append` | Read JSON events from stdin, validate, append | script | `v2/crav1_2/cli.py:85`, `v2/crav1_2/repo.py:55` |
| `show-state` | Fold the log and print the state | script | `v2/crav1_2/cli.py:90`, `v2/crav1_2/repo.py:71` |
| `rebuild-views` | Rewrite `sot/index.md`, `facts.md`, `decisions.md`, `assumptions.md` | script | `v2/crav1_2/cli.py:95`, `v2/crav1_2/repo.py:83` |
| `lint` | Check ids, pointers, one origin kind, and MUST on an assumption | script | `v2/crav1_2/cli.py:100`, `v2/crav1_2/lint.py:212` |
| `check-lines` | Diff two spec files for a changed 1.x line or an owned mark | script | `v2/crav1_2/cli.py:244` |
| `session-open`, `session-park`, `session-end` | Write one session file | script | `v2/crav1_2/cli.py:137`, `v2/crav1_2/repo.py:76` |
| `add-to-sot` (engine) | Parse the words; a missing word lists the valid words | script | `v2/crav1_2/add_to_sot.py:76` |
| `add-to-sot` (engine) | Check passage shape, redact secrets, drop a signature or boilerplate quote | script | `v2/crav1_2/add_to_sot.py:190`, `v2/crav1_2/intake.py:59` |
| `add-to-sot` (engine) | Copy a mail file and stamp each quote with the message date | script | `v2/crav1_2/add_to_sot.py:567`, `v2/crav1_2/intake.py:112` |
| `add-to-sot` (engine) | Resolve `added_by` from the payload or `git config user.name` | script | `v2/crav1_2/add_to_sot.py:504` |
| `add-to-sot` (engine) | Bind a `from-sources` quote to a path and a line span | script | `v2/crav1_2/add_to_sot.py:398` |
| `add-to-sot` (engine) | Check `this-session` quotes against a session file when one exists | script | `v2/crav1_2/quotes.py:16` |
| `add-to-sot` (engine) | Match an answer to an open question by word overlap; leave the question open | script | `v2/crav1_2/questions.py:39` |
| `add-to-sot` (engine) | Build the keep card, append events, rebuild views, print a short ending | script | `v2/crav1_2/add_to_sot.py:125`, `v2/crav1_2/cli.py:351` |
| `show-sot` (engine) | Render one view, or one topic, and list broken pointers in the reply | script | `v2/crav1_2/show_sot.py:19` |
| `link-to-spec` (engine) | Pick unread notes and write four finder files (notes, narrowed spec, decisions, full `tasks.md`) | script | `v2/crav1_2/link_to_spec.py:219`, `v2/crav1_2/link_to_spec.py:1265` |
| `link-to-spec` (engine) | Check finder JSON, rank cards, write only `crav1-2:item` lines | script | `v2/crav1_2/link_to_spec.py:265`, `v2/crav1_2/link_to_spec.py:337` |
| `link-to-spec` (engine) | Accept a `holds` list of `T` ids without checking that `tasks.md` contains them | script | `v2/crav1_2/link_to_spec.py:362` |
| `ready-check` | Read the slice files, apply the 1.x ready rules, count buckets, print JSON and a `text` report | script | `v2/crav1_2/ready_check.py:881`, `v2/crav1_2/slice_read.py:95` |
| `ready-check` | Read `git config user.name` when no `user` word was passed | script | `v2/crav1_2/ready_check.py:49` |
| `ready-check` `compare-1x` | Run the 1.x ready check on a temp copy with host lookups off, and list every difference | script | `v2/crav1_2/ready_compare.py:53`, `v2/crav1_2/ready_compare.py:131` |
| `ready-check` | Report phase 2 scenarios as not checked (since alpha.8: list scenarios without a test) | script | `v2/crav1_2/scenarios.py:737` |
| `v2/install.py` | Install, uninstall, or status at user level; print JSON | script | `v2/install.py:263`, `v2/install.py:371` |
| `/crav1-2-help` | Name the four skills from the skill text | LLM | `v2/skills/crav1-2-help/SKILL.md:13` |
| `/crav1-2-show-sot` | Take the word and run the engine | mixed | `v2/skills/crav1-2-show-sot/SKILL.md:23` calls `v2/crav1_2/show_sot.py:19` |
| `/crav1-2-show-sot` | Print the `text` field, including broken pointers | LLM | `v2/skills/crav1-2-show-sot/SKILL.md:29` |
| `/crav1-2-ready-check` | With no slug, list `docs/specs/` folders that contain `tasks.md` | LLM | `v2/skills/crav1-2-ready-check/SKILL.md:26` |
| `/crav1-2-ready-check` | Run `ready-check <slug> plain` | script | `v2/skills/crav1-2-ready-check/SKILL.md:30` |
| `/crav1-2-ready-check` | Print the engine text once and do not re-derive a rule | LLM | `v2/skills/crav1-2-ready-check/SKILL.md:36` |
| `/crav1-2-add-to-sot` | Route to one reference file | LLM | `v2/skills/crav1-2-add-to-sot/SKILL.md:22` |
| `/crav1-2-add-to-sot` `fact` | Wrap the user's sentence as one passage | LLM | `v2/skills/crav1-2-add-to-sot/references/capture.md:5` |
| `/crav1-2-add-to-sot` mail, chat, meeting, document | Hand the raw source to the extractor agent | LLM | `v2/skills/crav1-2-add-to-sot/references/capture.md:7` |
| `/crav1-2-add-to-sot` | Read `git config user.name` and pass `added_by` | mixed | `v2/skills/crav1-2-add-to-sot/references/capture.md:13` and `v2/crav1_2/add_to_sot.py:526` |
| `/crav1-2-add-to-sot` mail | Tell the model to set `when` and to drop signatures; the engine does both again | mixed | `v2/agents/crav1-2-source-extractor-agent.md:40` and `v2/crav1_2/intake.py:112` |
| `/crav1-2-add-to-sot` `from-sources` | Read `docs/sources/` and copy quotes into JSON; the engine checks the quote is in the file | mixed | `v2/skills/crav1-2-add-to-sot/references/from-sources.md:5`, `v2/crav1_2/add_to_sot.py:413` |
| `/crav1-2-add-to-sot` `this-session` | Read the chat and ask the extractor for labelled lines | LLM | `v2/skills/crav1-2-add-to-sot/references/this-session.md:5` |
| `/crav1-2-add-to-sot` `this-session` | Print the engine card; do not mark a quote verified yourself | LLM | `v2/skills/crav1-2-add-to-sot/references/this-session.md:37` |
| `/crav1-2-link-to-spec` | Run the engine with `{}` so it writes the finder files | script | `v2/skills/crav1-2-link-to-spec/references/read.md:3` |
| `/crav1-2-link-to-spec` | Tell the gap finder to read the four raw files | LLM | `v2/skills/crav1-2-link-to-spec/references/read.md:7` |
| `/crav1-2-link-to-spec` | Pass the finder JSON back; the engine builds the cards | mixed | `v2/skills/crav1-2-link-to-spec/references/read.md:18` |
| `/crav1-2-link-to-spec` | Print `card_text` or the ending; send the card word back | LLM | `v2/skills/crav1-2-link-to-spec/SKILL.md:42`, `v2/skills/crav1-2-link-to-spec/references/cards.md:31` |
| `crav1-2-source-extractor-agent` | Read one raw source and return passages and know-about answers | LLM | `v2/agents/crav1-2-source-extractor-agent.md:10` |
| `crav1-2-source-extractor-agent` | Set each mail `when` from the Date header, and omit signatures and secrets | LLM | `v2/agents/crav1-2-source-extractor-agent.md:40`, `:41`, `:47` |
| `crav1-2-gap-finder-agent` | Read notes, spec, decisions, and tasks from the given paths | LLM | `v2/agents/crav1-2-gap-finder-agent.md:13` |
| `crav1-2-gap-finder-agent` | Judge covered, silent, conflicting, or vague, and name `holds` task ids | LLM | `v2/agents/crav1-2-gap-finder-agent.md:39`, `:44` |

The ready check is the command that already matches the rule: the script reads `tasks.md`, `plan.md`, `verify.md`, `claims.md`, `walk-progress.md`, and `build-progress/`, counts the buckets, and the skill prints `text` (`v2/skills/crav1-2-ready-check/SKILL.md:36`). `show-state`, `lint`, `check-lines`, `rebuild-views`, and `install` are script-only and never call a model.

## 2. Where a script would save the most model use

Ranked by the share of that step a script could take. The judging stays with the model.

1. **Gap finder reads raw files (about 30–50% of that call, often the largest call in a link).** `v2/crav1_2/link_to_spec.py:1265` writes four files and `v2/skills/crav1-2-link-to-spec/references/read.md:7` tells the model to read them. The spec is narrowed by word overlap (`v2/crav1_2/link_to_spec.py:1300`), which helps, and the tasks file is still the whole `tasks.md`. The model then recovers headings, open task ids, and which task a gap holds (`v2/agents/crav1-2-gap-finder-agent.md:44`). A script packet would be the passage list already in the event log (`id`, `who`, `quote`), the heading list, the open questions (`text`, `blocks`), and the open tasks from `parse_tasks` (`id`, `name`, ticked, deps). The model would return only the judgment JSON. On the contoso slice that drops the tasks file and the heading scan, about 2–8 thousand tokens of input, and it removes a second parser of `tasks.md`.

2. **Mail capture parses the message twice (about 40–70% of a mail extractor call).** The agent reads the raw mail, including headers, signatures, and quoted history (`v2/agents/crav1-2-source-extractor-agent.md:40`). `v2/crav1_2/intake.py:183` already splits a mail into messages and `v2/crav1_2/intake.py:262` already formats the Date header, and `v2/crav1_2/intake.py:112` overwrites `when` when it finds the quote. `v2/crav1_2/intake.py:47` already drops a signature, and `v2/crav1_2/redact.py:22` already drops a secret. Running that split first, and giving the model one JSON object per message (`who`, `when`, plain body), would leave the model the choice of which lines to keep. A 15-message contoso thread is often 2–8 thousand tokens of headers and quoted history.

3. **The model reprints a finished script report (nearly 100% of show-sot, ready-check, and card display).** `v2/skills/crav1-2-ready-check/SKILL.md:36` says print the engine text and do not re-derive. `v2/skills/crav1-2-show-sot/SKILL.md:29` says print `text`. `v2/skills/crav1-2-link-to-spec/SKILL.md:46` says print every card. A 20-task ready check is about 1–2 thousand tokens in and the same tokens out. `show-sot` reprints the whole view, and that view grows with the SoT. The host can show the script text. The model step for these commands can be empty, or one lead sentence.

4. **`this-session` sends the chat to a second agent (about 100% of the subagent's transcript input).** The parent already holds the conversation. `v2/skills/crav1-2-add-to-sot/references/this-session.md:5` asks `crav1-2-source-extractor-agent` to read it again. Quote verification is already `v2/crav1_2/quotes.py:16`. A script that splits the transcript into turns (`who`, text) would let the model label those turns. The duplicate read is the whole chat, often 2–20 thousand tokens, on top of the parent context.

5. **`from-sources` transcribes quotes the engine then re-reads (most of the file-read tokens).** `v2/skills/crav1-2-add-to-sot/references/from-sources.md:5` has the model copy path, line span, and quote. `v2/crav1_2/add_to_sot.py:413` reads the file again and checks the quote is there, and it finds the line when the span was omitted (`v2/crav1_2/add_to_sot.py:423`). A script index of `{path, line, text}` would let the model return the chosen line ids. A contoso source folder is often 1–5 thousand tokens.

6. **`git config user.name` and the no-slug folder list (under a few hundred tokens).** `v2/skills/crav1-2-add-to-sot/references/capture.md:13` tells the model to read the git name. `v2/crav1_2/add_to_sot.py:526` reads it when the name is missing or is a placeholder. `v2/skills/crav1-2-ready-check/SKILL.md:26` tells the model to list spec folders. Both are directory and git checks the command-line interface (CLI) can print as three lines of JSON.

Two countable jobs are absent, so they are not model spend today. A script should still own them, and the model should see only the result.

- **CI and live PR threads.** 1.x reads host state in `host_pr_lookup` (`.cursor/skills/crav1/crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py:4471`). 2.0 lists that lookup under "not checked" (`v2/crav1_2/ready_check.py:36`) and `compare-1x` sets `CRAV1_NO_HOST_LOOKUP=1` (`v2/crav1_2/ready_compare.py:67`). No 2.0 skill tells the model to open a PR thread or a CI log. A short JSON result (`state`, `checks`, open threads) is the shape that would fit the rule. The ready check stays read-only either way.
- **Phase 2 scenarios.** At the audit's commit, `scenarios.py` looked for `crav1_2.gwt` and, finding none, returned an empty list and a reason, and the ready check printed that reason. (Refresh note: since 2.0.0-alpha.8 the hook is `scenarios_without_tests` at `v2/crav1_2/scenarios.py:737`, which parses the spec and lists scenarios without a test; the ready check prints them from `v2/crav1_2/ready_check.py:1033`.) The model is told not to re-derive the list.

## 3. Places two readers can disagree

These are candidates for one shared parser. The same contoso line can be a task for one reader and invisible to another.

**Task checkbox line.** `v2/crav1_2/slice_read.py:48` and the 1.x `task_order.py` (`TASK` at `.cursor/skills/crav1/crav1-tasks-ready-to-build/scripts/task_order.py:50`) both require exactly one space in `] T`. The plan linter allows extra space (`LINT_TASK` at `.cursor/skills/crav1/crav1-plan-from-spec/scripts/plan_check.py:658`). The release-gate scan allows extra space and only an open box (`GATE_TASK` at `walk_progress.py:5338`, copied at `v2/crav1_2/ready_check.py:691`). The review-packet scan allows extra space (`_PACKET_TASK` at `walk_progress.py:8757`). The tick writer requires one space (`tick_only.py:28`). (Refresh note: 1.219.0 changed the 1.x `TASK` and the tick writer to accept one or more spaces or tabs after `]`; the 2.0 reader at `v2/crav1_2/slice_read.py:48` still requires one space.) A contoso line `- [ ]  T2: Add the refund route` (two spaces) is a task for the plan linter and a release-gate candidate, and `parse_tasks` skips it.

**Open questions, three 2.0 readers.** `v2/crav1_2/slice_read.py:417` understands `Blocks:`, `none`, `the whole slice`, an inferred `T` id, and an `Answered:` line. `v2/crav1_2/questions.py:60` keeps every top-level bullet, including one that already has `Answered:`. `v2/crav1_2/holds.py:16` treats `Blocks: the whole slice` as no tasks, because that line has no `T` id. `v2/crav1_2/holds.py:116` treats any `T` id on a line that is not ticked as an open task, so `T1` inside `(after: T1)` on an open `T2` line counts as open even when `T1` is ticked. The ready check can block the whole `contoso-feed` slice while link-to-spec's covered ending says nothing is needed, because the ending uses `held_matches` (`v2/crav1_2/link_to_spec.py:323`).

**Which question an answer belongs to.** `v2/crav1_2/questions.py:39` scores word overlap (words of four letters or more, half of them shared). `v2/crav1_2/ready_check.py:873` attaches a stored answer only when the normalized question text is an exact match. A fuzzy match stored by add-to-sot shows on the ready check only when the stored bullet is character-for-character the spec bullet. Two contoso questions that share their long words can tie, and `match_answer` returns every tie.

**`plan.md`.** `v2/crav1_2/slice_read.py:353` reads `Reviewed:` and `P# open`. `v2/crav1_2/slice_read.py:528` reads `## Risks` through `section()` (`v2/crav1_2/slice_read.py:31`), which matches the heading with surrounding whitespace ignored. `v2/crav1_2/ready_check.py:697` splits on the literal `## Risks` and then on a newline plus `## `, the same cut as `walk_progress.py:5350`. A heading with a trailing note is a risk section for `section()` and is outside that split. `v2/crav1_2/branch_map.py:69` reads numbered `## Approach` steps and pulls `T` ids out of the prose. The gap finder is told the section must already be a heading (`v2/agents/crav1-2-gap-finder-agent.md:46`) and is given the raw markdown, so it can name a heading none of those functions treat as `## Risks`. The 1.x plan check counts distinct `P#` findings itself (`.cursor/skills/crav1/crav1-plan-from-spec/scripts/plan_check.py:743`) and the walk writes that count onto `Reviewed:`. The ready check trusts the number already on the line.

**PR notes.** Five patterns in `v2/crav1_2/slice_read.py`: the merge mark at line 56, `PR 41` and a `/pull/41` link (a uniform resource locator) at line 57, a parenthesised `(PR 41` at line 58, `PR` or `pull request` inside build-progress at line 727, and a `PR:` header at line 728. `file_pr` (line 800) prefers the header, then the last `open-pr` step, then the last merge-wait step, then the last number in the file. `pull request 41` on a task line is invisible to the task patterns and visible in a build-progress file. `(PR 41, merged into develop)` is not the kit merge mark. The gap finder is not given these patterns. It sees the raw task line and may still put `T2` in `holds`.

**Mail dates.** The extractor sets `when` from the header it reads. `stamp_mail_passages` replaces that value when the quote is found in exactly one message. When the Multipurpose Internet Mail Extensions (MIME) parse misses the quote, the model's date is kept (`v2/crav1_2/intake.py:135`). A signature the model already dropped never reaches `drop_low_value`, and a signature the model kept is dropped later. The two readers agree only when both see the same body.

**Branch paragraph.** `v2/crav1_2/branch_map.py:111` maps a leading `Branches` paragraph onto task ids, and it ignores a range wider than 40 (`v2/crav1_2/branch_map.py:135`). `parse_tasks` does not read that paragraph. A contoso paragraph `feat/contoso-feed (T1–T50)` assigns no branch.

The 1.x ready check and the 2.0 ready check are a deliberate pair: 2.0 reimplements and does not import (`v2/docs/ready-check-parity.md`). Parity tests keep them aligned on the fixtures they share. They still drift wherever the regexes above differ, and a bug copied into both passes the parity test.

## 4. Scripts whose tests miss a silent wrong answer

`v2/tests/` covers the happy path of add, show, link, fold, lint, paths, schema, views, install, and ready-check parity. The gaps below are readers that can return the wrong list and still pass.

| Script | What the tests check | What a wrong answer can still pass |
| --- | --- | --- |
| `v2/crav1_2/holds.py` | `test_covered_ending_links_a_held_question` uses a clean `- [ ] T1` line and `Blocks: T1` / `Blocks: none` (`v2/tests/test_alpha5.py:309`) | `Blocks: the whole slice` returns no hold. `T1` inside `(after: T1)` on an open line counts as open. No test calls `_open_tasks`. |
| `v2/crav1_2/questions.py` | A this-session answer that shares many words with one question (`v2/tests/test_add_show.py:333`) | A short overlap, a tie between two questions, and an `Answered:` bullet are untested. A looser threshold still matches the fixture. |
| `v2/crav1_2/link_to_spec.py:362` | Finder items in the fixtures use real ids such as `T1` | `holds: ["T99"]` is accepted. The shape check is `T` plus digits. Nothing compares the id to `parse_tasks`. |
| `v2/crav1_2/scenarios.py` | `checked` is false and the reason contains `phase-2` (`v2/tests/test_ready_check.py:252`; since alpha.8 this test checks the parsed `id` and `title`) | There is no `crav1_2.gwt`. A future parser that returned the wrong scenario ids has no assertion on `id` or `title`. |
| `v2/crav1_2/slice_read.py` `file_pr` | Parity fixtures name one PR (`v2/tests/ready_fixtures.py`) | The fallback to the last number in the file (line 818) is not isolated. First-versus-last stays green when the file has one number. |
| `v2/crav1_2/branch_map.py:135` | One loop fixture matches 1.x (`v2/tests/test_ready_check.py:174`) | A `Branches` range wider than 40 is ignored. No fixture contains that paragraph. |
| `v2/crav1_2/ready_check.py` parity | Seventeen slices and a seeded sweep match 1.x (`v2/tests/test_ready_check.py`, `v2/tests/test_ready_sweep.py`) | A wrong reading shared with 1.x passes. Host lookups are off and the 1.x run is outside the repo, so a git or CI difference is out of the comparison on purpose. |
| `v2/crav1_2/quotes.py` | Claude, Cursor, and Codex happy paths (`v2/tests/test_add_show.py:333`) | Codex concatenates every session file that names the repo (`v2/crav1_2/quotes.py:70`). A quote from another session in the same repo verifies. No test uses two sessions. |
| `v2/crav1_2/intake.py:135` | Two messages with two dates are refused (`v2/tests/test_alpha5.py:120`) | A quote the MIME parser misses keeps the model's `when`. The tests pass a quote the parser finds. |

`redact.py` has one direct assertion (`v2/tests/test_add_show.py:677`) plus the capture tests that check a secret is not stored. That is enough for the patterns those tests use. `ulid.py`, `fold.py`, `schema.py`, `paths.py`, `lines.py`, `views.py`, and `notes.py` have direct tests that check the value, not only that the command exited 0.

## 5. Design rule and a per-command measure

**Rule for 2.0.** Anything countable or checkable is a script. The model receives only that script's short JSON result, and it judges and writes. It never receives the raw file the script already read.

Short means the fields the judgment needs: ids, counts, a few quoted lines, and the reason. A rendered `tasks.md`, a raw mail, or a full spec is the file, not the result. The host shows the script's `text`. The model does not reprint it.

**Measure, per command, per run.** Split the model's tokens into four counts:

- `script_result`: tokens of the JSON the engine printed (the only engine input the model should need, plus the skill text).
- `raw_files`: tokens of files the skill or an agent read that a script already parsed or could parse (`tasks.md`, `plan.md`, the spec body, the mail, the source folder, a second copy of the chat).
- `echo`: tokens of model output that repeat `text`, `ending`, or `card_text`.
- `judgment`: tokens of model output that are not that echo (the finder JSON, the passage labels, a card word).

The command's model-use is `(raw_files + echo) / (script_result + raw_files + echo + judgment)`. A ready check and a show-sot run meet the rule when that ratio is 0, because the host printed the script text. A link run meets it when `raw_files` is 0 and `echo` is 0, and `judgment` is the finder JSON plus the card word. Record the four counts on the engine result, next to `wrote`, so a later run can compare commands without reading the transcript.

On this branch the ready check is the closest: `raw_files` for the model is 0 once the slug is known, and `echo` is the whole reply. The link command and mail capture are the far end: `raw_files` is the bulk of the call, and the script checks the model's JSON afterwards.
