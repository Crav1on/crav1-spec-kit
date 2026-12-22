# build-change: build one change

`/crav1-2-build build-change <slug> "<change>"`. One change the user named, built under a spec. Take the change in the user's own words, one sentence.

## 1. Preview

`build change <slug> "<change>"` (no yes) prints what it would do and writes nothing:

- **A spec is there.** The change becomes one task of it: `Would add T4 <change> to the spec <slug>`.
- **No spec yet.** A new one-sentence spec is written first through `spec new-spec`, with the change as its one sentence and no questions, then the change becomes its first task.

A slug that is not a spec slug, or a sentence the spec cannot hold, is refused: print it and ask once for what it names.

## 2. One yes

One closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, the same words with `yes` at the end. The engine writes the spec (when there was none), then appends the task. Nothing else is written: no code, commit or push.

## 3. Build it

The `Run next:` names `build-task <slug> <T>`. Offer it; it builds the change in one fresh worker, with its own claim and yes. A change that turns out to be a bug goes to `fix-bug` instead, and a change someone nominated is taken by `fix-item`.
