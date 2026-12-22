# Running a review

The four checks share these steps. `<word>` is the review word (`check-architecture`, `check-security`, `carte-blanche` or `check-plan`) and `<target>` the words after it, as typed. Run every engine call with `python -X utf8 -m crav1_2` and `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). The project is the working directory; a change in a code repo beside the kit adds `repo <name>` from the client repo record. Do not pipe or redirect the engine output.

1. **Target.** `critique target <target>`. With a `card_text`, print it and stop; the user answers with the kind word before the same word (`spec feed-intake`, `change feed-intake`), and the review word runs again with that. A refusal (a spec that is not a 2.0 spec, or is parked or retired) is printed as it is, and the run stops.
2. **Packet.** `critique packet <word> <target>`. It writes nothing. With `packet` null (a plan check with no plan), print `text` and the `ending` and stop.
3. **Agent.** Start one fresh agent, the one the packet names in `agent`, in the foreground, with the packet as its whole input. Add no file, no chat and no finding of your own. It returns one JSON object.
4. **Check.** `critique record <word> <target>` with the agent's JSON on stdin. The engine checks every field. A refusal means a missing or bad field: nothing was written. Start one fresh agent again with the same packet, once; a second refusal is printed and the run stops.
5. **Show.** Print the agent's `review` text in chat, as it is, then the engine's `text`: the numbered findings. Ask one yes. On yes, run the same command with `yes` at the end and the same JSON. Every finding is recorded kept, with its handle (`FN-1JA6`); a finding that blocks planning opens one question that names its handle.
6. **Strike.** When the user strikes a finding (`strike FN-1JA6 why "Covered by the gateway limit"`), their line is the yes: run `critique strike FN-1JA6 why "Covered by the gateway limit" yes`. A struck finding stays in the log and comes back with `bring-back`.

Print `text` and the `ending` as they are. Do not run what the ending names. Do not add a `Next:` line.

The review text stays in chat. Write no file: only `keep-review` writes one, when the user asks.

## The answer the agent returns

```json
{"check": "architecture", "target": "spec", "ref": "feed-intake",
 "findings": [{"severity": "major", "text": "The queue is picked with no reason given.", "where": "spec.md Goals"},
              {"severity": "blocker", "text": "No decision says where the feed is stored.", "blocks": "plan"}],
 "review": "The full review text, for the chat."}
```

- `check`, `target` and `ref` repeat the packet's; `ref` is left out for the system notes.
- `severity` is `blocker`, `major` or `minor`; `text` is one line; `where` (optional) is one line; `blocks` (optional) is `plan`.
- No other field. An empty `findings` list is a review with nothing to keep; it is still recorded as run.
