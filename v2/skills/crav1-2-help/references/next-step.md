# next-step [only-mine] [with-designs]

Read only when the word is `next-step`.

Run `python -X utf8 -m crav1_2 guide next plain`, adding `only-mine` and `with-designs` when the user said them. The engine folds the event log and ranks the open work by one fixed rule, never by judgement:

1. held questions: an open question with a live hold;
2. kept security findings that are not closed, counted as work (a task that links one closes it through the shared close-check);
3. failed or unverified tasks;
4. ready tasks, from the walk's own task states;
5. open nominations;
6. with `with-designs`: the open design topics.

Parked and retired specs are skipped. An item shows once, at its highest rank. `only-mine` keeps only the items the events written for you name, so another person's work never ranks as yours. Each line names its item by its plain name first and its code after it, with the command that works on it.

It also gives the route position from the walk: the next part of the tighten-and-plan flow for the spec of the first item. With nothing open it lists the starters from the workflow order.

Print the text, then the `ending`: its Run next names the first item's command. Do not run that command. The answer ends with the reminder sentence. It writes nothing.
