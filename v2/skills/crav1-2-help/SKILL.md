---
name: crav1-2-help
description: >-
  Alpha help for kit 2.0. Use when someone asks what this crav1-2 install
  can do. Names add-to-sot, show-sot, link-to-spec, and ready-check.
  Writes nothing.
---

# crav1-2 help (alpha)

This install is an alpha. It is not a release. It writes nothing from this skill.

- `/crav1-2-add-to-sot` captures one source as one note under `sot/`. `this-session` captures the current chat.
- `/crav1-2-show-sot` reads that folder and writes nothing.
- `/crav1-2-link-to-spec <slug>` reads notes that have not been read against that 1.x spec, shows cards, and writes `crav1-2:item` lines. `dry-run` writes nothing. `park` and `resume` use the session file.
- `/crav1-2-ready-check <slug>` says which tasks of that 1.x slice are ready, which wait and on what, and which open questions block. It writes nothing. `compare-1x` also runs the 1.x ready check and lists every difference.

The engine is `python -m crav1_2` with `~/.crav1-2/engine` on `PYTHONPATH`. A project records the engine version in `.crav1-2/engine.json` after `init`. This install does not commit.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints text. `verbose` on add-to-sot keeps the full JSON.

Kit 2.0 merges never use squash. `/crav1-finalize-commit`, the build walk, and `/crav1-merge-pr` use a merge commit.
