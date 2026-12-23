# pr-status

Where one pull request stands. It reads and writes nothing.

1. `review pick <pr>`: its state and head. A merged or closed one is named as it is and the read stops there.
2. `review threads <pr>`: the checks and the threads, each with who it waits on. It reads the signed-in host user: `Signed in as` names you, the mode follows whether you are the pull request's author, and each thread carries its status set by script (`States (set by script):`). Print it as it is.
3. Say in one line what holds it: a failing or pending check, a thread waiting on the author, a thread waiting on a reviewer, or nothing.

Name the next word, never run it: `answer-threads` when threads wait on the author, `re-review` when they wait on you as reviewer. A failing check that is a bug goes to `/crav1-2-build fix-bug <slug> "<what fails>" seen-in-ci`.
