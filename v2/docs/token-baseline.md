# Token baseline

The model's load per skill run, first recorded at 2.0.0-alpha.46 for the 2.0.0 release: the skill's `SKILL.md` plus the one reference its common word loads. The reference rule (`measure.common_reference`): the `references/<file>.md` that `SKILL.md` names most often in a code span, anywhere in the file, and the first one named on a tie; a skill that names none has none. Tokens are estimated as characters / 4, rounded up, the same estimate as `model_use`, on the skill text before install fills its tokens. Rebuild it from `v2/` with `python -m crav1_2.measure baseline write`; a test checks it matches the skill text, so a change to a skill shows here as a diff.

| Skill | SKILL.md | Common reference | Reference | Total |
| --- | ---: | --- | ---: | ---: |
| add-to-sot | 1664 | `references/capture.md` | 1892 | 3556 |
| build | 1064 | `references/build-task.md` | 1252 | 2316 |
| commit | 513 | `references/commit.md` | 816 | 1329 |
| design | 750 | `references/decide.md` | 304 | 1054 |
| help | 2714 | `references/ask-kit.md` | 491 | 3205 |
| misc | 1884 | `references/update-kit.md` | 439 | 2323 |
| review | 631 | `references/run.md` | 746 | 1377 |
| review-pr | 750 | `references/review-pr.md` | 993 | 1743 |
| ship | 796 | `references/branch.md` | 446 | 1242 |
| spec | 719 | `references/lifecycle.md` | 919 | 1638 |
| verify | 978 | `references/verify-tasks.md` | 1031 | 2009 |
| walk | 819 | `references/questions.md` | 1796 | 2615 |
| what-do-we-know | 1140 | `references/known.md` | 954 | 2094 |

All 13 skills: 26501 tokens.
