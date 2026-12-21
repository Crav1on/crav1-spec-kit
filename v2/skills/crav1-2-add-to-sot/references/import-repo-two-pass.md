# Two-pass

This applies only when nobody can answer during the run and nobody is named to answer for the owner, for example a scheduled or headless run. When the run says to answer the yes yourself, use `import-repo-owner.md` instead.

Pass 1: run `starter apply two-pass` with the same JSON as the preview. It writes the plan and the question list to a new folder in the system temp folder, never in the repo, and prints the folder. Each question names a kind and a place, never the value. Stop there and print the engine's text.

Pass 2, when someone has answered in that folder's `answers.json`: run `starter apply yes from <folder>`. A file whose `secret?` item is still unanswered is cited instead, which is safe. The yes refuses while a personal-data item in written text has no answer.

When the folder is gone, the engine says so. Ask the questions again: run pass 1 again.
