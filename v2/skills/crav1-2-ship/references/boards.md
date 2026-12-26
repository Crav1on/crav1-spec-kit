# sync-boards

Azure Boards sync. Specs go to the board as plain features. Nothing is written to the board without your yes in this turn, and everything sent is plain: it says "feature" and never names a kit word, a task handle, a kit path, a verify line or an event id. The engine checks that with the shared posted-text check (`review plain`) before anything is sent. In a code repo beside the kit, add `repo <name>`.

## pick-where

`boards where` reads the organisation and project from the client repo record (the repo's Azure DevOps remote), and the areas and iterations from the board, read-only. Show them as one card: the area and the iteration, the project default first. With the pick, run `boards where area "<area>" iteration "<iteration>"` (and `child-type "<type>"` when a task should become something other than a User Story). The type and its done state are recorded together, once per project: Closed for a User Story, Done for a Product Backlog Item or an Issue; for any other type add `done-state "<state>"`. The same pick again writes nothing. It previews the settings change; on yes it records it in the shared settings under `boards`. Nothing is committed.

## Push (no option, or with-tasks)

`boards push [<slug>]` previews each feature from its spec's plain export text: create when the spec has no work item yet, update when it has one. With `with-tasks` (`boards push [<slug>] with-tasks`) each task becomes a child item under its feature, its label as the title. Nothing is sent and nothing is asked of the board in the preview. Show the preview, then the one closing question: **Yes, send it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes` added at the end.

- A re-run updates and never duplicates: the work item id is recorded as an event when the item is created, and the spec's `work-item.md` is its generated view. The commit mention reads that view. Never edit it by hand.
- An update sends only the title and the description. The area and the iteration go with the create alone, so an item someone moved on the board is never moved back. A child item whose parent link failed is put under its feature on the next push, and the push says so.
- With the data policy on, the pull names no commenter: a comment's author is "the people on the board".
- A spec or a task whose text is not plain yet is refused before anything is sent, with the lines to reword. Ask the user to reword the spec, or to rename the task on its line in the spec's `tasks.md` (the engine reads that edit as a rename), then preview again.
- A state on the board is never sent from here, and nothing on the board is deleted.

## pull-changes

`boards pull [<slug>]` reads the board read-only: each linked feature's title, description, state and comments, and each child item's title and state. What the kit did not send becomes one captured note (a document note, with a flat redacted text copy beside it), through the same capture as `/crav1-2-add-to-sot`. Preview first; on yes run the same words with `yes`. Then name the ending's `/crav1-2-spec link-notes <slug>`: the changes reach the spec only card by card there. It never edits a spec or a task. A child item that is done on the board is shown, never ticked: only verify ticks a task.

## suggest-only

`boards suggest [<slug>]` lists one feature per active spec, built from the spec's plain export text, and says what the board already holds: linked (a push updates it), a feature with the same title (a push makes a new one), or not there (a push creates it). A spec whose text is not plain yet is named with the lines to reword. It writes nothing and takes no yes. Print it as it is.
