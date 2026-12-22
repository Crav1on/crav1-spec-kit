# bring-back

`bring-back` is an option of every review word: `/crav1-2-review <word> [<target>] bring-back [FN-xxxx ...]`, or `/crav1-2-review bring-back [<target>]`. It lists the findings struck on the target, and the ones the user picks are kept again. Engine: `critique bring-back [<target>] [FN-xxxx ...]`, with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). Do not pipe or redirect the engine output.

1. Run `critique bring-back <target>`. It writes nothing. Print `text`: each struck finding with its handle, severity, text and why it was struck. With none, stop.
2. The user picks by handle. Run `critique bring-back <target> FN-xxxx ...` and show its `text`; ask one yes. A finding that is not struck on this target is refused.
3. On yes, run the same words with `yes` at the end. Each pick is recorded again, kept; the latest record wins, and the log keeps the strike. A kept security finding is back on the security page.

Print `text` and the `ending` as they are. Do not add a `Next:` line.
