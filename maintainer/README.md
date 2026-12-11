# Maintainer tools (opt-in)

Tools for the people who maintain this kit, not for projects that use it. A plain kit install or update never installs this folder, and nothing here is ever written into a project repo.

## Install, once per machine

```text
python crav1-update-kit.py apply --with maintainer --new <release folder> --yes
```

`--with maintainer` is saved in the user-level kit settings (`~/.crav1/settings.json`, `"with": ["maintainer"]`), so later updates refresh these tools too. They install as user-level Claude skills under `~/.claude/skills/`. `update_kit.py maintainer --without --yes` stops the refresh and removes them.

## crav1-session-review

Reviews a Claude Code session of a kit run, in three steps:

1. On the machine that has the raw session, `crav1-session-review/scripts/session_digest.py --session <file.jsonl> --terms <local term list> --out <digest.md>` writes a small anonymised digest of the kit-relevant parts: script calls and results, errors and retries, overrides of kit checks, endings and cards, spec-file edits, push rejections and rebase mentions. It drops file reads, test logs that are not a kit script's result, and worker chatter, caps each item and the whole digest, and never inlines a `--full` dump. The term list maps real names to placeholders such as contoso or person A; the generic scrubber (emails, IP addresses, hostnames, likely tokens, home folders) always runs after it. Without the term list nothing is written. The term list lives only on that machine, never in this repo, a brief or a commit. Since 1.230.0 a term list saved with a UTF-8 byte-order mark (PowerShell `Set-Content -Encoding UTF8`, Notepad) is read correctly, so its first name is scrubbed too; a line with `=>` and an empty side is skipped with one warning on stderr (the digest is still written); and the digest header says how many terms matched at least once, next to `Term list applied (N terms`.
2. Copy only the digest off that machine. On the build laptop, the launcher runs `/crav1-session-review` on the simple (Sonnet) tier with fast mode off, read-only over the digest, the skill and `known-and-queued.md`. The skill answers its fixed checklist.
3. `crav1-session-review/scripts/review_report.py` writes the short report: a findings table, each finding marked new or known against `known-and-queued.md`, and one escalate or no-escalate line. It never queues work.

On escalation, read the report and the flagged digest items first; the full session is a last resort.

Tests use only the synthetic fixture `scripts/tests/fixtures/session-1221.jsonl` (made-up ids, contoso paths) and a dummy contoso term map. Never check in a real session. When a real session shows a new shape, add that case to the fixture.
