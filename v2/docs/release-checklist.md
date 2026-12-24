# Release checklist for 2.0.0

The swap-over is the 2.0.0 release: kit 2.0 takes the final names, and kit 1.x moves into `v1/` for fixes only. 2.0.0-alpha.46 rehearsed every step below on scratch copies only. Nothing on the 2.0 branch was renamed by that rehearsal. Fill this list in for the real release, in order, and stop at the first item that is not met.

| # | Step | How | Met when |
| ---: | --- | --- | --- |
| 1 | The dry run | Run `swap-preview` and `swap-over dry-run` in a copy of a 2.0 project and of a project that still has 1.x files. On the kit, run `python3 scripts/swap_over_kit.py`: from 2.0.0-alpha.48 it runs the full scratch suite on the swapped copy and the 2.0 lint on the swapped root. | Nothing is written. The paths the swap-over commit would change are listed. The kit rehearsal passes its install check, the 1.x lint on `v1/`, the root lint with 0 problems, and the full scratch suite with 0 failing modules. |
| 2 | One yes | The person releasing reads the dry run and answers one yes. | That yes is the only one asked. |
| 3 | One commit | Run `swap-over apply yes` in the project. On the kit, the swap is one commit on the release branch. | One commit holds the whole swap, any move from 1.x included. Its `git diff --name-status -M` equals the dry run's list, byte for byte. |
| 4 | The rollback | Run `swap-over rollback yes`, and revert the kit commit. | The tree is back byte for byte, and the history keeps both commits. The only change left is the pin. |
| 5 | The pin | The rollback writes `version_pin` with the release the project was on. | The project stays on that release until the pin is cleared. |
| 6 | 1.x fix-only in `v1/` | 1.x lives under `v1/`. It takes fixes only, with no new functions. Its `crav1-help` and `crav1-review-pr` folders no longer share a name with a 2.0 skill. | No 1.x folder outside `v1/` has a 2.0 skill's name. The `kit2` flag and the `install-kit2` and `uninstall-kit2` cards are gone (decision 26). |
| 7 | The ledger gate | `python3 scripts/kit-lint.py .` prints the `ledger gate` line. | The line reports 0 `not yet` rows, and every kept function is ported, folded, superseded, dropped by an owner decision, or carried. |

## Where it stands at 2.0.0-alpha.46

- Items 1 to 6 were rehearsed on scratch copies: `v2/tests/test_swap_over.py`, `v2/tests/test_swap_preview.py` and `scripts/tests/test_swap_over_kit.py`.
- The swap-over refuses to apply or roll back outside a scratch copy in this alpha. 2.0.0 lifts that.
- Item 7 is not met. The gate counts 1,696 `not yet` rows in 120 capabilities. The in-repo ledger is still the pre-reconciliation file, so the gate needs the reconciled ledger before 2.0.0.
- The token baseline for the release is `token-baseline.md`.
