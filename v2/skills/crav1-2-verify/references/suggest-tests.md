# suggest-tests: the tests a spec still needs

`/crav1-2-verify suggest-tests <slug>`. One fresh worker suggests; the user keeps or dismisses each suggestion. The same suggestions show in `/crav1-2-spec add-scenarios` and in `/crav1-2-walk make-plan`.

## 1. What is kept already

`verify suggest <slug> all` (read-only) lists the kept and the dismissed suggestions with their `SG-` handles. A dismissed one is never offered again unless it is brought back.

## 2. One fresh worker

Start one fresh worker through the host's sub-agent facility. Give it only: the slug, the spec path, `verify show <slug>` as printed, and the suggestions from step 1. It reads the spec, the scenarios and the tests named by the task cards as far as it needs, and returns at most 8 suggestions, one line each: the test, and where it belongs (a scenario id, a spec item, or a test file). It writes nothing. It never repeats a kept or a dismissed suggestion.

## 3. Keep or dismiss

Show the suggestions as one numbered list and ask one question: **Keep all (Recommended)**, **Pick some**, **Dismiss all**, **Stop**. The choice words are `keep-all`, `pick-some`, `dismiss-all` and `stop`. With `pick-some`, the user names the numbers to keep; the rest are dismissed.

On the answer, run for each one, with `yes`:

- kept: `verify suggest <slug> keep "<the test>" where "<where>" yes`;
- dismissed: `verify suggest <slug> dismiss "<the test>" where "<where>" yes`.

**Bring back.** `verify suggest <slug> bring-back <SG-xxxx>` previews; on one yes, the same words with `yes`. The latest record wins.

## 4. End

Print the engine's last `Run next:` as it is. A kept suggestion is a test to write: it goes to a task through `/crav1-2-walk edit-task <slug>`, never into the code from here.
