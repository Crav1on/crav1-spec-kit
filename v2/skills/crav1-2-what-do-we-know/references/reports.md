# Reports in outside wording

Use this path for the six report words (C137). A report is for people outside the kit: it says "feature", never "spec", and has no kit words, task handles, kit paths or kit bookkeeping.

| Word | Reports on | Run |
| --- | --- | --- |
| `report-feature-short <slug>` | one feature, the verdict and a few lines | `report feature short <slug>` |
| `report-feature-full <slug>` | one feature, every section | `report feature full <slug>` |
| `report-change-short <change>` | a branch, a pull request (`pr12`) or a commit range, the verdict and a few lines | `report change short <change>` |
| `report-change-full <change>` | the same change, what changed, where and for which feature | `report change full <change>` |
| `report-build-short <slug>` | one feature's build, the verdict and what is next | `report build short <slug>` |
| `report-build-full <slug>` | one feature's build, its parts in dependency order | `report build full <slug>` |

Add `repo <name>` when the code is in a repo beside the kit. The data-model and playbook reports come later; say so when one is asked for.

## Run

Run the engine words. Each report reads through the shared read (`known read`), so it cites what the notes, the feature, the system notes and the log hold. A short report is the verdict and a few lines. A full report has every section. The full feature report draws C4 level 1 (who uses the feature and what it reaches) and level 2 (the parts of the system and their links), each with a sentence under it, and level 3 only when the plan describes the built pieces.

The engine words every line plain and leaves out a line that still names a kit word; the whole text passes `review plain feature`. Do not reword the report into kit words, and do not add handles, paths or ids to it.

## In chat

Print the `report` field as it is. Then, outside the report, print the `note` field: what was read and how many lines were left out. Never put the note inside the report.

Nothing is written in git. Only when the user asks for a copy, run the same words with `save-copy` (or `save-copy to <folder>`): one `.md` copy goes to the Downloads folder, or the system temp folder, never into the repository. Give its link from the note.

Do not add a `Next:` line.
