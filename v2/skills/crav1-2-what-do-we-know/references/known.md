# The shared read, lenses and widening

`known read` is the one read behind every answer of this skill. It writes nothing.

## What it reads

One pass, with a size cap, across these areas:

- the SoT notes under `crav1/sot/`: titles, passages, know blocks, facts, decisions and assumptions;
- the specs: each spec folder's `spec.md` and `plan.md`;
- the system notes under `crav1/sot/system/`, `security.md` included;
- the glossary, `crav1/sot/system/glossary.md`, when there is one;
- code: the kit's own repo, or a code repo beside it with `repo <name>`;
- the event log: questions and their holds, tasks, review findings, nominations and pull request threads;
- the saved environments page, `crav1/sot/environments.md`, each row with the date it was last read.

Every hit names its source: a file and line, or the handle of a log item. A question is matched by its significant words; a target (one word, such as a slug or a topic) is matched whole and with its hyphens as spaces.

## No word: the wide answer

With a question or a target and no word, run `known read <the question or target>`. The packet has hits from every area that holds any. Answer the question in plain words from those hits only, and name the area and the source of each part, as the packet's `Answer from:` line and the code spans show. Do not answer from memory, and do not add what no hit says. When no area holds anything, say so in one line.

## A lens widens

A word is a starting lens, not a wall:

| Lens | Reads first |
| --- | --- |
| `known-about <topic>` | the SoT notes |
| `where-we-stand <slug>` | the spec's own headings, and its questions, holds, tasks and nominations on the log |
| `explain-system [<question>]` | the system notes and the glossary (`references/explain-system.md`) |
| `explain-tech <technology>` | code and the specs (`references/explain-tech.md`) |
| `explain-code <target>` | the code walked in run order (`references/explain-code.md`) |

When the first area holds fewer than two hits, the engine widens across the other areas and combines the hits into one answer. Its text then starts with a line saying the lens found little there, and names the areas the answer came from. Keep that line in your answer. A lens with enough hits answers from its first area alone.

`show-sot about-<topic>` stays the quick SoT-only view, and so do the other show words.

## Options

- `focus-security`: kept security findings and `security.md` come first.
- `focus-pending`: open questions, holds and tasks not yet verified come first.
- `only-mine`: only the items the event log says were written for you (git `user.name`). Code, the system notes and the glossary have no writer on the log, so they are left out.

A focus option alone, with no question, answers with its focus items. `only-mine` alone is no question: the card shows.

## Read live now

Nothing is read live without `read-live-now`; an answer cites the saved environments page with its dates, and offers the word. With it, the engine runs read-environment first (`env read`, as `/crav1-2-add-to-sot read-environment` does), with the production rules: the guard runs on every name, and a production resource stops at its name. No data is read, only names. Only then does the answer cite the result from `crav1/sot/environments.md`, each row with its date.

The first run previews: it prints what the read found and the marks it would save, and writes nothing. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes` at the end. That saves the new marks and rebuilds the environments page, as read-environment does, and nothing else. A host that cannot be read is said in plain words; print it and answer from the saved page.

Print the answer. Do not add a `Next:` line.
