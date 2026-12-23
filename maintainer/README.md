# Maintainer notes

Notes for the people who maintain this kit, not for projects that use it. Nothing here is a skill, nothing here is installed, and nothing here is ever written into a project repo.

Since 2.0.0-alpha.43 (C151; A11 D4, 2026-12-20) the session review is plain kit tooling: one script, `scripts/session_review.py`, with no skill and no install. `v2/install.py` never copies it, and the 1.x `--with maintainer` opt-in finds no skill in this folder, so it installs nothing. This folder keeps only this page and `known-and-queued.md`, the list the review reads.

## Session review

Reviews a Claude Code session of a kit run, in three steps:

1. On the machine that has the raw session, `python scripts/session_review.py digest --session <file.jsonl> --terms <local term list> --out <digest.md>` writes a small anonymised digest of the kit-relevant parts: script calls and results, errors and retries, overrides of kit checks, endings and cards, spec-file edits, push rejections and rebase mentions. It drops file reads, test logs that are not a kit script's result, and worker chatter, caps each item and the whole digest, and never inlines a `--full` dump. The term list maps real names to placeholders such as contoso or person A; the generic scrubber (emails, IP addresses, hostnames, likely tokens, home folders) always runs after it. Without the term list nothing is written. The term list lives only on that machine, never in this repo, a brief or a commit. A term list saved with a UTF-8 byte-order mark is read correctly, so its first name is scrubbed too; a line with `=>` and an empty side is skipped with one warning on stderr (the digest is still written); and the digest header says how many terms matched at least once, next to `Term list applied (N terms`.
2. Copy only the digest off that machine. On the build laptop, the launcher runs the review on the simple (Sonnet) tier with fast mode off, read-only over the digest, the checklist that `python scripts/session_review.py checklist` prints, and `maintainer/known-and-queued.md`. The review answers every question of the fixed checklist and fills a findings JSON.
3. `python scripts/session_review.py report --findings <findings.json> --known maintainer/known-and-queued.md --out <report.md>` writes the short report: a findings table, each finding marked new or known against `known-and-queued.md`, and one escalate or no-escalate line. It never queues work.

With no sub-word, `--session` runs the digest and `--findings` the report, as the two scripts before it did.

On escalation, read the report and the flagged digest items first; the full session is a last resort.

Tests use only the synthetic fixture `scripts/tests/fixtures/session-1221.jsonl` (made-up ids, contoso paths) and a dummy contoso term map. Never check in a real session. When a real session shows a new shape, add that case to the fixture.

## PR dry run

`scripts/kit_dry_run.py` is the other maintainer tool, also plain kit tooling (C148, owner decision 2026-12-21, point 12). See CONTRIBUTING.md.
