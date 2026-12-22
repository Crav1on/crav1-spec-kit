# The walk

`/crav1-2-walk <slug>` (a spec slug and no word) runs one 2.0 spec through the tighten-and-plan flow, part by part (since 2.0.0-alpha.34). Each part runs in **one fresh worker**, and the walk runs parts **only** through `flow next` (decisions M and N). The walk records each part it runs; it does not commit and runs no other skill except the review gates below.

## The loop

1. Run `python -X utf8 -m crav1_2 flow next tighten-and-plan <slug> plain`. It writes nothing. It prints:
   - **Gates first**, at the first card of your walk only: the architecture check, which runs, and the security check, which is offered once. On a **new** spec (no part finished yet) carte-blanche runs too. Run each gate that runs as `/crav1-2-review <word> <slug>` with one fresh agent, and ask once about the offered one (**Yes, check the security (Recommended)**, **Skip**). Then run `flow next` again.
   - **Next part**: the first part, in flow order, that you have not finished, or that is reopened by a changed input, a `part-reopen`, or a kept architecture finding that names it. With its reason.
   - **The packet**: what the part reads and writes, the previous part's handover, and the three engine calls (`part-reopen` only when a finding reopens it).
2. When the packet has a `Record the reopen first` line, run it as printed.
3. Run `part-start tighten-and-plan <slug> <part>`.
4. Give the packet, and nothing else from this conversation, to **one fresh worker** (a new subagent, or a new session where the host has none). The worker does the part as `references/spec-parts.md` or the part's own step says, edits only what the packet says the part writes, and returns its handover: one short block of what it did, what it checked, what it decided, what to watch and what is left (at most 2,000 characters).
5. Write the handover to a file outside the project and run `part-finish tighten-and-plan <slug> <part> handover-file <path>`. The engine redacts secrets in it and stores it on `part.finished`; the next part's packet carries it.
6. Go back to step 1.

The walk ends when `flow next` names no next part: print its text, which ends with the ready check's command. Show each part's card and each write before you run it; one yes covers one part (`yes`, `change`, `stop` where the host has no cards). `stop` ends the walk; `flow next` resumes it later.

## Reruns

An edit to one spec section reruns only the parts that read it, and the parts after them that read what those write. Untouched parts are listed as not rerun and are never run again.

## Resume and other users

Resume reads only your own part events (the events written for your git `user.name`). Another user's `part.finished` never skips a part for you, and their handover is not in your packet. Pass `user <name>` to `flow next` only when the invocation names one.

## Every step

`PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Do not pipe or redirect the engine output. A line that starts with `Refused:` stops the walk: print it. Each engine text ends with `Run next:`; print it as it is, add no `Next:` line, and run only what this loop says.
