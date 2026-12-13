---
name: crav1-session-review
description: >-
  Maintainer only. Use when a maintainer asks to review an anonymised
  session digest of a CRAV1 kit run against the fixed checklist and the
  known-and-queued list, and write a short findings report.
disable-model-invocation: true
---

# Session review (maintainer, 1.221.0)

A maintainer tool, not a kit command. A project walk never runs it, and a plain kit install never installs it. It is installed once per machine as a user-level Claude skill with `crav1-update-kit.py --with maintainer`.

The review runs on the build laptop through the existing launcher, on the simple (Sonnet) tier with fast mode off. It reads only three things: the digest it is given, this skill, and `known-and-queued.md` next to it. It writes only the report. It does not queue work, open issues, or change the kit.

## The three pieces, in order

1. **Digest.** On the machine that has the raw session, `scripts/session_digest.py --session <file.jsonl> --terms <local term list> --out <digest.md>` writes a small anonymised digest of the kit-relevant parts. Only the digest leaves that machine. Without the term list it refuses to write anything.
2. **Review.** This skill: answer every question below from the digest, cite the digest item ids (`C3`, `N2`, …), and compare each finding with `known-and-queued.md`.
3. **Report.** Fill a findings JSON and run `scripts/review_report.py --findings <findings.json> --known known-and-queued.md --out <report.md>`. Print its `escalate` line.

## The checklist

Answer each question, every time, in this order. A question with nothing to report is `none`. Grow this list only by adding a numbered item at the end.

1. **Stale waits.** Did an ending keep a wait, stop or merge step that the run state or the host had already moved past?
2. **Wrong next step.** Did a Run next or Next name a step the routes or the run state did not support?
3. **Missing end writes.** Did a run end without writing what it should at the source (a `Synced at` line, a verify row, a tick, a PR note), or without saying it in a `Written:` line?
4. **Rebase advice.** Did any text or command advise or run a rebase?
5. **Hand-edit endings.** Did an ending tell the user to edit a spec file by hand instead of offering to write it?
6. **Wasted turns and token dumps.** Were turns spent re-running the same call, or was a large output (a `--full` dump, a path list) pasted into the chat?
7. **Script usage errors.** Did a kit script fail on a missing or wrong argument, or a usage error?
8. **Scripts that disagree.** Did two kit scripts give answers that contradict each other in the same run?
9. **Push and sync failures.** Was a push rejected, or a sync left the specs repo behind or diverged?
10. **Skipped cards or drafts.** Was a confirm card, an exact-text preview or a draft skipped before a write or a post?

## Findings

One finding per real problem: `question`, a one-line `summary`, the `evidence` ids, `severity` (`high` when the user was misled or work was lost, `medium` when time was lost, `low` otherwise), `known` (the matching `K#` from `known-and-queued.md`, or null) and `regression` (true when a known item marked fixed happened again). A finding that matches a known item is marked known by the script and is not recommended for queueing again. A regression is a new finding.

## Escalation

When the report says `Escalate: yes`, the next look reads the report and the flagged digest items first. The full session is a last resort, only when the cause cannot be found from those.

## Rules

- Never read anything but the digest, this skill and `known-and-queued.md`.
- Quote the digest only by item id and short excerpt; it is already anonymised, and nothing new is added to it.
- Never write to `known-and-queued.md`; the maintainer updates it.
