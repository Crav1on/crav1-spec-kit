# sync-boards

Azure Boards sync. Specs go to the board as plain features. Nothing is written to the board without your yes in this turn, and everything sent is plain: it says "feature" and never names a kit word, a task handle, a kit path, a verify line or an event id. The engine checks that with the shared posted-text check (`review plain`) before anything is sent. In a code repo beside the kit, add `repo <name>`.

## pick-where

`boards where` reads the organisation and project from the client repo record (the repo's Azure DevOps remote), and the areas and iterations from the board, read-only. Show them as one card: the area and the iteration, the project default first. With the pick, run `boards where area "<area>" iteration "<iteration>"` (and `child-type "<type>"` when a task should become something other than a User Story). It previews the settings change; on yes it records it in the shared settings under `boards`. Nothing is committed.

## suggest-only

`boards suggest [<slug>]` lists one feature per active spec, built from the spec's plain export text, and says what the board already holds: linked (a push updates it), a feature with the same title (a push makes a new one), or not there (a push creates it). A spec whose text is not plain yet is named with the lines to reword. It writes nothing and takes no yes. Print it as it is.
