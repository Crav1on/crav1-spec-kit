# Release notes for 2.0.0 (draft)

This is the plain text for the 2.0.0 section of the changelog. It stays a draft until the 2.0.0 release.

## Moving a project from 1.x

Version 2.0.0 moves a project's earlier records into the new format in one step, after one preview and one yes. The preview lists everything the move does not keep, with the file and the line. This is the whole list:

- The coding tools named for the project. The earlier version installed the kit for the tools named in the project. Version 2.0.0 installs for each person instead, so that list is dropped, and each person adds the tools they use.
- The squash-merge setting. The earlier version could be set to merge pull requests with a squash. Version 2.0.0 always merges with a merge commit, so the setting is dropped.
- A hold on part of a feature. The earlier version could hold back one piece of work when a question was open. Version 2.0.0 holds a whole feature, or one step of it, so such a hold becomes a hold on the whole feature.
- The order written beside an environment. An earlier promotion line could say that an environment comes after another one, as in "prod (after test)". Version 2.0.0 takes the order from the order of the lines, so the part in brackets is dropped.
- Binary files and files that are not UTF-8 text. They are left out of the new folders.
- A cross-reference with no answered question. The line stays in the moved text as it was, and it is not turned into a link.

## Staying on 1.x

A project does not have to move. Version 1.x keeps getting fixes, as 1.x releases. The newest one is on the releases page: the newest release whose name starts with v1. The 1.x update command moves a project only to a newer 1.x release, never to 2.0.0, even though 2.0.0 is now the newest release.

If the project is on 1.205.0 or later, run its update command as before. It goes to the newest 1.x release, also when the project never got 1.231.0. If the project is on an older 1.x release, or does not have the update command yet, download the 1.x update script, the file crav1-update-kit.py attached to the v1.231.0 release, and run it from the project folder. Do not take it from the latest release, which is now 2.0.0. An update command older than 1.205.0 takes the newest release of any version, which is now 2.0.0, so name the 1.x version to update to, or use the downloaded script.
