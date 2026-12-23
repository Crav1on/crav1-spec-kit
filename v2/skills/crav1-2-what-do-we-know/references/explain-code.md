# Explain code

Use this path for `explain-code <file | function | diff>` (C141). It walks the code in run order, in plain words. It writes nothing.

## Run

Run `known read <target> lens explain-code`, with the options as typed (`references/known.md`). The target is one of:

- a file path in the code repo: the entry point first, then each top-level step in file order, what runs on load and each definition;
- a function name: where it is defined, then each place that calls it;
- `diff`, or `diff <ref>`: each changed file and hunk of the work tree against HEAD, or against the ref.

Add `repo <name>` for a code repo beside the kit. When the target finds fewer than two steps, the answer widens across the notes, specs and the log on the target's words, and says so.

## Answer

Walk the steps in the order the packet gives them: what runs first, what it calls, and what each step is for. Read the lines the steps name before you explain them. Give reasons only from the code and the docs; say when a reason is not written down. Plain words, no jargon the user did not use. A small flowchart only when the user asks. Teach the language only when the user asks.

Print the answer. Do not add a `Next:` line.
