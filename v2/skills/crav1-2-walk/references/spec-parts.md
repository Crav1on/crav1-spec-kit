# Spec parts

Three parts of the tighten-and-plan flow work on the spec itself (C039 to C041, since 2.0.0-alpha.34). Each is a YAML part in the engine's `flows/tighten-and-plan.yaml`, so `flow next` orders them, fingerprints what they read and write, and reruns them only when an input changed. One fresh worker runs each, from its packet (`references/walk.md`).

## tighten: the sharp issues, one at a time

Reads the problem, the users and journeys, and the SoT notes; writes the users and journeys.

- List the sharp issues in the spec: a journey with no user, a vague word (fast, simple, secure) with no number, two lines that disagree, a step that names no outcome.
- Take them **one at a time**: one card per issue, with the fix written out, the recommended option first. Never batch issues into one card.
- On yes, make that one edit. On skip, leave the line as it is and say so in the handover.

## code-check: the spec against committed code

Reads the acceptance checks and the constraints; writes the plan's files likely touched.

- Read only **committed** code: `git show HEAD:<path>` and `git ls-files`, never the working tree, never uncommitted or ignored files.
- When the code lives in a repo beside the kit, every read takes `repo <name>` (a name `repos list` prints).
- For each check and constraint, say where the code already does it, where it does the opposite, or that nothing does it yet. A disagreement becomes an open question that recommends the code takes precedence, as the source import does; the spec is never edited to match the code without a yes.
- Write the files the change will touch under the plan's files likely touched.

## patch-catalog: the fixed spec patches

Reads the problem and the goals; writes the open questions. The catalog is this fixed list, and nothing else:

| Patch | When it applies | What it proposes |
| --- | --- | --- |
| `name-the-user` | a goal names no user | the user from the journeys |
| `measure-the-word` | a goal says fast, easy, secure or similar | a number or a check |
| `one-goal-a-line` | one goal line holds two goals | two lines |
| `move-the-how` | a goal says how to build it | the how moved to the plan, the goal kept |
| `state-the-non-goal` | the problem hints at work the goals leave out | one non-goal line |

Each match becomes **one open question** in the spec that quotes the line and the patch text, with the patch as the recommended answer. The user settles it in the settle-questions part; the catalog never edits a goal or the problem itself.
