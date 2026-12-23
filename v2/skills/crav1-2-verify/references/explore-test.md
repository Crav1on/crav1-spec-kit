# explore-test: an exploratory pass of a built spec

`/crav1-2-verify explore-test <slug>`. One fresh worker uses the built spec as a person would. Each real bug it finds becomes a nomination for `/crav1-2-build fix-bug`. Nothing else is written.

## 1. The packet

`verify explore <slug>` (read-only) prints the built tasks with their proof lines, the acceptance items and the rules of the pass. It refuses a spec with nothing built: print that and stop.

## 2. One fresh worker

Start one fresh worker through the host's sub-agent facility. Give it only the slug, `repo <name>` when the code is beside the kit, and the packet as printed. The worker follows the packet's rules: odd inputs, an empty state, a second run, the edges of each acceptance item. It writes nothing and never touches a production system. It returns each real bug in one line with how to reproduce it; a wish or a style point is not a bug.

## 3. Nominate each bug

Show the bugs as one numbered list and ask one question: **Nominate all (Recommended)**, **Pick some**, **Stop**. The choice words are `nominate-all`, `pick-some` and `stop`. On the answer, for each one: `verify explore <slug> bug "<what goes wrong>" where "<how to reproduce it>" yes`. It appends `nomination.recorded` (kind bug) and nothing else.

## 4. End

Print the engine's `Run next:` as it is: a nominated bug goes to the root-cause page of `/crav1-2-build fix-bug` first. Do not run it.
