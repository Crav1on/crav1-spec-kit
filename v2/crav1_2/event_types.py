"""Event types added in 2.0.0-alpha.11, in six groups, checked from one table.

Every item is named by its stable id (``crav1_2.ids``): ``task_<ULID>``,
``branch_<ULID>`` and so on. Labels are plain fields; a new label is an
``item.renamed`` event. Facts learned from outside (a merge, a deleted branch)
carry ``seen``: git, host, walk, or user.

Groups:
1. branches and pull requests: branch.created, pr.opened, pr.merged, pr.closed, branch.deleted, and (2.0.0-alpha.24)
   review.posted
2. tasks and verify: task.created, task.changed, task.ticked, task.unticked, task.removed, verify.recorded
3. identity: slice.created, item.renamed
4. questions and approvals: question.opened, question.answered, approval.requested, approval.recorded, and
   (2.0.0-alpha.35) question.held, question.unheld, and (C046) approval.cleared, approval.skipped
   (``answer.matched`` gains a by-id form in ``crav1_2.schema``)
5. claims and todos: claim.taken, claim.released, todo.added, todo.closed, todo.reopened (alpha.12)
6. designs and stages: design.opened, stage.defined, stage.changed, stage.settled, and (2.0.0-alpha.13)
   decision.made, note.captured, design.parked

The table says, per type, each data key, what shape it has, and whether it is
required. Shapes: ``id:<kind>`` (a 2.0 id of that kind), ``ref:<kind>`` (a 2.0
id or a legacy counting id, such as D-0001 for a decision), ``ids:<kind>`` (a
list of those, may be empty), ``refs`` (a list of any item ids), ``text``,
``name`` (a branch name), ``slug``, ``number``, ``commit``, ``utc`` (a time in
UTC with Z), ``date``, ``seen``, ``result``, ``task-or-null``, ``texts`` (a list
of one-line texts, alpha.13), ``note-kind`` (concern or idea, alpha.13), and
(alpha.14) ``source`` (a note id, ``#``, a passage id), ``types`` (one or more
comma-separated words) and ``policy-mode`` (auto-accept or review).

2.0.0-alpha.15 adds group 7, source changes: commit.created, repo.changed,
scan.done, change.imported, change.linked and source.included, with the
shapes ``commits``, ``names``, ``task-refs``, ``count`` (0 or more),
``note-id``, ``content`` (a patch id), ``target`` (spec:, feature:, task:,
or none), ``role`` (main or extra) and ``path``. scan.done and
change.imported are written only by ``source apply yes`` (and the first
scan.done by ``starter apply yes`` or ``source start yes``).

2.0.0-alpha.13 adds the design session's types without a ``v`` bump and loosens
``slice`` to optional on design.opened and question.opened. ``decision.made``
is written only by an engine word (``ENGINE_WORD_ONLY``): ``design decide``,
which still requires a design, and (2.0.0-alpha.14) ``starter apply``, which
writes an imported decision with no design and the optional ``original_date``
and ``source``. 2.0.0-alpha.14 adds ``policy.set``, the repo's personal-data
policy; the latest one wins.

2.0.0-alpha.16 adds ``design.went_ahead`` (shape ``paths``: relative paths),
written only by ``design go-ahead``. 2.0.0-alpha.20 adds ``copy.redacted``,
written only by ``starter apply yes`` when it rewrites a stored copy for the
redact list; an older reader skips it with its warning.

2.0.0-alpha.23 adds one optional field and no type (decision N with decision G: existing types change only by
adding): ``handover`` (shape ``handover``: the worker's five-field block, checked by ``crav1_2.handover``) on
``commit.created`` (a build task's final commit, ``commit ... handover-file``) and on ``verify.recorded``
(``build stop``). ``v`` stays 1; an older reader drops the field with its one warning and reads the rest.

2.0.0-alpha.24 adds the optional ``release`` (shape ``true``) on ``pr.opened``, written by ``ship release``, and
one type, ``review.posted`` (shapes ``verdict`` and ``review-kind``), written by ``review post`` and ``review
posted``. An older reader skips the type with its one warning.

2.0.0-alpha.26 adds the optional ``login`` (shape ``text``: the signed-in host login) on ``pr.opened``,
``pr.merged``, ``pr.closed``, ``claim.taken`` and ``claim.released``. It is left out when no host is signed in.
No type is added and ``v`` stays 1; an older reader drops the field with its one warning.

2.0.0-alpha.29 adds group 8, capture (placeholders, A1 D15, decision 41): ``asked.opened`` (a question a
captured source asks of the user: the shapes ``note-id`` and ``passage-id``) and ``asked.closed`` (shape
``asked-how``: answered or skipped). The id kind ``asked`` shows as ``AQ``. ``v`` stays 1; an older reader skips
the types with its one warning. ``note.marked`` (shape ``note-mark``: used_by, later_for or waiting_for, decision
7) turns a note mark into an event; the note page shows it.

2.0.0-alpha.30 adds group 9, environments (placeholders, A1 D13): ``env.marked`` (one environment a read saw: the
shapes ``env-host``, ``env-kind`` and ``bool``; written only by ``env read yes``) and ``promotion.lined`` (one
pipeline, environment and branch from the pipeline YAML: the shapes ``yaml-path`` and ``unresolved``; written only by
``env map yes``). ``v`` stays 1; an older reader skips the types with its one warning.

2.0.0-alpha.32 adds the spec lifecycle to group 3 (placeholders, A2 D9): ``slice.parked`` (optional ``why``),
``slice.resumed`` and ``slice.retired`` (shape ``retire-how``: retired, merged or converted; ``into`` a slice when
merged, ``note`` a note id when converted). ``crav1_2.spec_lifecycle`` folds them into a slice ``state``. ``v``
stays 1; an older reader skips the types with its one warning and sees every spec as active.

2.0.0-alpha.33 adds group 10, reviews (placeholders, A4 D3): ``review.ran`` (one review run: the shapes
``review-check`` and ``review-target``), ``finding.recorded`` (one finding of a run, shapes ``severity``,
``finding-state`` and ``finding-blocks``; the latest record of a finding wins, so a strike and a bring-back are a
new record of the same finding) and ``finding.closed`` (written by no user word: the shared close-check of
2.0.0-alpha.38 writes it). The id kinds ``review`` and ``finding`` show as ``RV`` and ``FN``. ``review.posted`` is
the pull request review and stays apart. ``v`` stays 1; an older reader skips the types with its one warning.

2.0.0-alpha.35 adds holds to group 4 (placeholders, A2 D12, decision 42): ``question.held`` (shape ``hold-scope``:
full or a spec step such as S2; the optional ``waits_for`` names an outside pull request or release in plain words)
and ``question.unheld`` (shape ``unheld-how``: answered, met or lifted; since 2.0.0-alpha.47 an optional ``scope``,
shape ``hold-scope``, lifts only the hold of that scope). An open question with no hold blocks
nothing. One optional field is added: ``step`` (shape ``step-id``) on ``task.created`` and ``task.changed``, the
spec step a task builds. ``v`` stays 1; an older reader skips the types and drops the field with its one warning.

2.0.0-alpha.36 adds three optional fields and no type (changed fields, decision 32) on ``task.created`` and
``task.changed``: ``covers`` (shape ``covers``: the spec item ids, AC1, A2, or step ids, S1, the task proves),
``checks`` (shape ``checks``: words from ``CHECKS``; ``manual`` makes a guided task and ``host-setup`` a host-setup
task, owner decision 2026-12-21 point 7, so there is no kind field) and ``files`` (shape ``globs``: path globs in
the code repo). ``v`` stays 1; an older reader drops the fields with its one warning.

2.0.0-alpha.37 adds group 11, nominations (placeholders, A6 D2): ``nomination.recorded`` (one item nominated for
the fix queue: shape ``nomination-kind``, bug, change, finding, thread or small-fix; the optional ``ref`` names a
finding handle, a pull request and thread, a commit or a note; ``fix`` (shape ``nomination-fix``) is now, full or
steps once a bug's cause is confirmed; ``cause`` and ``evidence`` are the confirmed cause in one line and how it was
reproduced or cited; ``test`` the regression test a full fix adds). The latest record of a nomination wins, as with a
finding. ``nomination.closed`` (shape ``nomination-how``: fixed, dismissed or merged-into, with ``into`` for
merged-into). ``nominate dismiss`` is the only user word that closes one; ``how: fixed`` is written only by the
shared close-check of 2.0.0-alpha.38. The id kind ``nomination`` shows as ``NM``. ``v`` stays 1; an older reader skips
the types with its one warning.

2.0.0-alpha.38 adds the value ``verify`` to the shape ``seen``, only on ``task.ticked`` and ``task.unticked``:
``verify record ... verified`` ticks the task (owner decision 2026-12-21 point 6), and the merge tick stays the
safety net. The shared close-check (``crav1_2.close_check``) is the first writer of ``finding.closed`` (how
``verified-and-merged``) and of ``nomination.closed`` how ``fixed``. ``v`` stays 1.

2.0.0-alpha.38 also adds group 12, suggestions (placeholders, A2 D10, A7 D9): ``suggestion.recorded`` (one test
suggestion, shape ``suggestion-state``: kept or dismissed; optional ``slice`` and ``where``). The latest record of a
suggestion wins, so ``bring-back`` records a dismissed one again kept. ``verify suggest`` writes it for suggest-tests,
add-scenarios and make-plan alike. The id kind ``suggestion`` shows as ``SG``. An older reader skips the type with
its one warning.

2.0.0-alpha.39 (pull request review, A9 D1 to D13) adds ``thread.recorded`` to group 1: one pull request thread as
the script read it (``status``, shape ``thread-status``: open, answered, resolved, waiting-on-author or
waiting-on-reviewer, set by script, never typed), the signed-in host ``login`` (required) and the optional ``reply``
the user posted on it. The latest record of a thread wins. Two changed fields, both additive: ``finding.recorded``
gains the optional ``kind`` (shape ``finding-kind``: review, the default, or pr, a finding of a pull request
review) and ``review.ran``'s ``target`` gains the value ``pr``. One flagged change: ``review.posted`` ``kind`` no
longer takes ``reply`` (a thread reply is not a review). ``v`` stays 1; an older reader skips the type and drops
the field with its one warning.

2.0.0-alpha.40 (design finish, A8 D17) adds ``design.pr`` to group 6: a design topic's pull request, opened only on
a branch by ``ship pr for-design <topic>`` (``design``, the host's pull request number ``pr``, the work ``branch``
name and the signed-in host ``login``, all required). Only that word writes it. ``v`` stays 1; an older reader skips
the type with its one warning.

2.0.0-alpha.42 (recheck-repos, C019, A10 D11) adds no type. One flagged change to a field: ``finding.recorded``
``kind`` gains the value ``recheck``, a finding of ``recheck`` (the repos against the specs), recorded with one
``review.ran`` (check carte-blanche, target system, agent recheck-repos). ``v`` stays 1; an engine before
2.0.0-alpha.42 does not know the value. Since 2.0.0-alpha.47 that ``review.ran`` says check ``recheck``, a new
value of ``check``; readers still take the earlier pair (carte-blanche with agent recheck-repos).

2.0.0-alpha.45 (Azure Boards sync, C121, C122, placeholder) adds group 13, work items: ``workitem.linked`` (one work
item on the board for a spec, ``kind`` feature, or for one of its tasks, ``kind`` child with ``task``; ``workitem``
is the board's numeric id, ``host`` the shape ``workitem-host``, azure, and ``login`` the signed-in host identity,
all required but ``task``). The latest link of a spec or a task wins. Only ``boards push`` writes it, after the
yes. The spec's ``work-item.md`` is its generated view. ``v`` stays 1; an older reader skips the type with its one
warning.

C126 adds ``boards.lined`` to group 9, environments: the Azure Boards task type and done-state lines of one Azure
DevOps ``project`` (``org/project``): ``task_type`` (the work item type a task becomes), ``done_state`` (that type's
done state, read from the project) and ``source`` (the read), with the optional ``login``. Only ``env read yes``
writes it, once per project; a later read never writes it again. ``v`` stays 1; an older reader skips the type with
its one warning.

C071 adds no type. ``CHECKS`` gains the verify kinds ``system``, ``browser``, ``contract``, ``load``, ``speed``,
``accessibility``, ``ui``, ``golden`` and ``property``; every earlier word stays. ``task.created`` gains two optional
fields, written only by ``plan write``: ``verify_note`` (shape ``text``: the task's named checks in one line, items
split by ``;``, each item ``<kind>: <named check>``, or ``prod-write`` on a task that writes to production) and
``owner`` (shape ``text``: the person who owns a production write). ``v`` stays 1; an older reader drops the fields
with its one warning, and an engine before C071 refuses the new kinds.
"""

from __future__ import annotations

import re
from datetime import datetime

from crav1_2 import ids

SEEN = ("git", "host", "walk", "user", "verify")
# seen verify (2.0.0-alpha.38): a task ticked (or unticked) by verify record; only on task.ticked and task.unticked.
SEEN_VERIFY_ONLY = ("task.ticked", "task.unticked")
RESULTS = ("verified", "failed", "unverified")
VERDICTS = ("approve", "approve-with-comments", "changes-needed")
# 2.0.0-alpha.39: a thread reply is not a review (it is thread.recorded), so review.posted takes these two only, and
# every reader that counts reviews (the fold, review record, the re-review base, the merge gate) counts only these.
REVIEW_KINDS = ("review", "re-review")
UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
BRANCH_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,200}$")

R, O = True, False  # required, optional
TYPES: dict[str, tuple[tuple[str, str, bool], ...]] = {
    # 1. Branches and pull requests.
    "branch.created": (("branch", "id:branch", R), ("name", "name", R), ("repo", "text", O),
                       ("base", "name", R), ("slice", "id:slice", R), ("tasks", "ids:task", R)),
    # release (2.0.0-alpha.24, decision K): true on a release pull request (ship release); additive only.
    "pr.opened": (("pr", "id:pr", R), ("repo", "text", O), ("number", "number", R),
                  ("branch", "id:branch", R), ("into", "name", R), ("release", "true", O),
                  ("login", "text", O)),
    "pr.merged": (("pr", "id:pr", R), ("commit", "commit", R), ("on", "utc", R), ("seen", "seen", R),
                  ("login", "text", O)),
    "pr.closed": (("pr", "id:pr", R), ("reason", "text", R), ("by", "text", O), ("seen", "seen", O),
                  ("login", "text", O)),
    # A review the user posted, or posted by hand and recorded (2.0.0-alpha.24, C114): the head it read, who, the
    # verdict and the kind. A re-review compares against the reviewer's latest one (C115). A new type; v stays 1.
    "review.posted": (("pr", "id:pr", R), ("repo", "text", O), ("number", "number", R), ("head", "commit", R),
                      ("reviewer", "text", R), ("verdict", "verdict", R), ("kind", "review-kind", R)),
    # One pull request thread as the script read it (2.0.0-alpha.39, A9 D2): the status is set by script, the login
    # is the signed-in host user, reply is what the user posted on it. The latest record of a thread wins.
    "thread.recorded": (("pr", "id:pr", R), ("thread", "text", R), ("status", "thread-status", R),
                        ("login", "text", R), ("reply", "text", O)),
    "branch.deleted": (("branch", "id:branch", R), ("seen", "seen", R)),
    # 2. Tasks and verify.
    # step (2.0.0-alpha.35): the spec step (S2) the task builds, so a hold scoped to that step holds it.
    # covers, checks and files (2.0.0-alpha.36, C069 to C071): what the task proves, how it is checked, where it
    # builds. The task kind is a checks value (manual, host-setup), never a field of its own.
    "task.created": (("task", "id:task", R), ("slice", "id:slice", R), ("label", "text", R),
                     ("after_tasks", "ids:task", O), ("step", "step-id", O), ("covers", "covers", O),
                     ("checks", "checks", O), ("files", "globs", O),
                     # C071: the named checks (items split by ;) and the owner of a production write.
                     ("verify_note", "text", O), ("owner", "text", O)),
    "task.changed": (("task", "id:task", R), ("after_tasks", "ids:task", O), ("links", "refs", O),
                     ("step", "step-id", O), ("covers", "covers", O), ("checks", "checks", O),
                     ("files", "globs", O)),
    "task.ticked": (("task", "id:task", R), ("seen", "seen", O)),
    "task.unticked": (("task", "id:task", R), ("seen", "seen", O)),
    "task.removed": (("task", "id:task", R), ("replaced_by", "task-or-null", O)),
    # handover (2.0.0-alpha.23, decision N): the worker's checked five-field block, on build stop.
    "verify.recorded": (("task", "id:task", R), ("result", "result", R), ("how", "text", R),
                        ("handover", "handover", O)),
    # 3. Identity.
    "slice.created": (("slice", "id:slice", R), ("slug", "slug", R), ("label", "text", R)),
    # The spec lifecycle (2.0.0-alpha.32, placeholders: A2 D9, C051, C052). Nothing is deleted: a retired spec keeps
    # its folder. merged names into (the slice it went into); converted names note (the note it became).
    "slice.parked": (("slice", "id:slice", R), ("why", "text", O)),
    "slice.resumed": (("slice", "id:slice", R),),
    "slice.retired": (("slice", "id:slice", R), ("how", "retire-how", R), ("into", "id:slice", O),
                      ("note", "note-id", O), ("why", "text", O)),
    "item.renamed": (("item", "ref:any", R), ("label", "text", R)),
    # 4. Questions and approvals.
    # slice is optional since 2.0.0-alpha.13: a design question may have no slice yet. design and who are alpha.13.
    "question.opened": (("question", "id:question", R), ("slice", "id:slice", O), ("text", "text", R),
                        ("design", "id:design", O), ("who", "text", O)),
    "question.answered": (("question", "id:question", R), ("answer", "text", R), ("refs", "refs", O)),
    # what (C046): what the role gives a yes to, from the spec constraint or the build's needs_yes stop; one role and
    # one what is one approval.
    "approval.requested": (("approval", "id:approval", R), ("role", "text", R), ("holds", "ids:task", R),
                           ("slice", "id:slice", O), ("what", "text", O)),
    # who and quote (2.0.0-alpha.35, C046): the person of the role who said yes, and their words. A record whose role
    # is not the requested role clears nothing. source, said_on, accepted_by and accepted_on (C046): where the quote
    # came from (a link, mail or meeting) and its date, and who accepted it and when; both dates are kept.
    "approval.recorded": (("approval", "id:approval", R), ("role", "text", R), ("who", "text", O),
                          ("quote", "text", O), ("source", "text", O), ("said_on", "date", O),
                          ("accepted_by", "text", O), ("accepted_on", "date", O)),
    # C046: a material change clears the recorded yes (1.x `Cleared:`); the approval holds its tasks again, and a
    # new yes recorded after it counts even when its words match the old one.
    "approval.cleared": (("approval", "id:approval", R), ("on", "date", R), ("why", "text", R)),
    # C046: an approval gate that did not wait (1.x gate_skip): implied by a test-only, docs-only or chore-only
    # change, or skipped with the user's typed reason. It releases the hold on its tasks; it is not the yes.
    "approval.skipped": (("approval", "id:approval", R), ("how", "gate-how", R), ("gate", "approval-gate", R),
                         ("reason", "text", R), ("tasks", "ids:task", R), ("who", "text", O), ("on", "date", R)),
    # Holds (2.0.0-alpha.35, placeholders: A2 D12, decision 42). An open question with no hold blocks nothing. A hold
    # names its scope: full (every task of the spec) or one spec step (S2: the tasks whose step is S2). waits_for is
    # an outside pull request or release, in plain words. unheld lifts every hold of the question, or with the
    # optional scope (2.0.0-alpha.47) only the hold of that scope.
    "question.held": (("question", "id:question", R), ("scope", "hold-scope", R), ("waits_for", "text", O)),
    "question.unheld": (("question", "id:question", R), ("how", "unheld-how", R), ("scope", "hold-scope", O)),
    # 5. Claims and todos.
    "claim.taken": (("claim", "id:claim", R), ("branch", "id:branch", R), ("tasks", "ids:task", R),
                    ("owner", "text", R), ("until", "utc", R), ("login", "text", O)),
    "claim.released": (("claim", "id:claim", R), ("why", "text", R), ("login", "text", O)),
    "todo.added": (("todo", "id:todo", R), ("slice", "id:slice", O), ("text", "text", R), ("remind", "date", O)),
    "todo.closed": (("todo", "id:todo", R), ("why", "text", R)),
    # The reverse of todo.closed, so a hand tick on a todo can be undone (2.0.0-alpha.12; added without a v bump).
    "todo.reopened": (("todo", "id:todo", R),),
    # 6. Designs and stages.
    # slice is optional since 2.0.0-alpha.13; end_state is the one-line end state in the user's words.
    "design.opened": (("design", "id:design", R), ("slice", "id:slice", O), ("topic", "text", R),
                      ("end_state", "text", O)),
    "stage.defined": (("stage", "id:stage", R), ("design", "id:design", R), ("label", "text", R),
                      ("reads", "ids:decision", R)),
    "stage.changed": (("stage", "id:stage", R), ("reads", "ids:decision", R)),
    "stage.settled": (("stage", "id:stage", R),),
    # The design session (2.0.0-alpha.13). The date of a decision is the event's at.
    # An imported decision (2.0.0-alpha.14) has no design and may carry the date it was first made
    # (original_date) and the note passage it came from (source).
    "decision.made": (("decision", "id:decision", R), ("design", "id:design", O), ("question", "text", R),
                      ("options", "texts", R), ("chosen", "text", R), ("why", "text", R), ("who", "text", O),
                      ("replaces", "id:decision", O), ("answers", "id:question", O), ("no_alternative", "text", O),
                      ("original_date", "date", O), ("source", "source", O)),
    "note.captured": (("design", "id:design", R), ("kind", "note-kind", R), ("text", "text", R)),
    "design.parked": (("design", "id:design", R), ("where", "text", R)),
    # Go-ahead (2.0.0-alpha.16): the paths it wrote, the spec slug of --slice, and the findings the user accepted.
    "design.went_ahead": (("design", "id:design", R), ("wrote", "paths", R), ("slice", "slug", O),
                          ("accepted_findings", "texts", O)),
    # A design topic's pull request (2.0.0-alpha.40, A8 D17): opened only on a branch, by ship pr for-design. pr is
    # the host's pull request number, branch the work branch, login the signed-in host login.
    "design.pr": (("design", "id:design", R), ("pr", "number", R), ("branch", "name", R), ("login", "text", R)),
    # The repo's personal-data policy (2.0.0-alpha.14). The latest event wins; the log keeps the history.
    "policy.set": (("types", "types", R), ("mode", "policy-mode", R), ("hosted", "text", R)),
    # 7. Source changes (2.0.0-alpha.15). A commit the kit made; the import skips it. content is its patch id.
    # handover (2.0.0-alpha.23, decision N): the worker's checked five-field block on a task's final commit.
    "commit.created": (("commit", "commit", R), ("branch", "name", R), ("tasks", "task-refs", R),
                       ("content", "content", O), ("handover", "handover", O)),
    # Commits the log does not name exist past the position. Imports nothing.
    "repo.changed": (("repo", "text", R), ("branches", "names", R), ("head", "commit", R), ("unnamed", "number", O)),
    # A confirmed import: the visible tips it covered (the repo position) and how many changes it imported.
    "scan.done": (("repo", "text", R), ("covered", "commits", R), ("imported", "count", R)),
    "change.imported": (("commit", "commit", R), ("note", "note-id", R), ("branch", "name", R),
                        ("content", "content", O)),
    # A confirmed link from a change (commit) or a hand-made branch (branch, no commit) to a spec, feature or task.
    "change.linked": (("commit", "commit", O), ("branch", "name", O), ("to", "target", R), ("note", "note-id", O),
                      ("role", "role", O)),
    "source.included": (("path", "path", R),),
    # 2.0.0-alpha.20: a stored copy rewritten because an address in it is on the redact list (or answered
    # redact); count is how many addresses were replaced. Written only by starter apply yes.
    "copy.redacted": (("copy", "path", R), ("note", "note-id", O), ("count", "number", R), ("why", "text", R)),
    # 8. Capture (2.0.0-alpha.29, placeholders: A1 D15, decision 41). A question a captured source asks of the
    # user, from the passage the extractor marked; closed when it is answered or skipped.
    "asked.opened": (("asked", "id:asked", R), ("text", "text", R), ("who", "text", R), ("note", "note-id", O),
                     ("passage", "passage-id", O)),
    "asked.closed": (("asked", "id:asked", R), ("how", "asked-how", R)),
    # A note mark (2.0.0-alpha.29, decision 7, placeholder): used_by, later_for or waiting_for, as an event, never
    # a note field. Written by the capture payload; the note page shows it.
    "note.marked": (("note", "note-id", R), ("mark", "note-mark", R), ("value", "text", R)),
    # 9. Environments (2.0.0-alpha.30, placeholders: A1 D13). One environment a read-only listing saw: its name, the
    # host, the kind, whether the guard marks it production, and the read that saw it (never any data).
    "env.marked": (("env", "text", R), ("host", "env-host", R), ("kind", "env-kind", R), ("production", "bool", R),
                   ("source", "text", R), ("login", "text", O)),
    # One pipeline, environment and branch from the pipeline YAML, with the stage order. repo names a repo from the
    # client repo record (as on pr.opened); unresolved names the fields that hold an unresolved value as written.
    "promotion.lined": (("pipeline", "yaml-path", R), ("repo", "text", O), ("env", "text", R), ("branch", "text", R),
                        ("order", "number", R), ("source", "text", O), ("unresolved", "unresolved", O)),
    # The Azure Boards task type and done-state lines of one Azure DevOps project (C126), appended once per project
    # by the environment read: the work item type a task becomes, and that type's done state read from the project.
    "boards.lined": (("project", "text", R), ("task_type", "text", R), ("done_state", "text", R),
                     ("source", "text", R), ("login", "text", O)),
    # 10. Reviews (2.0.0-alpha.33, placeholders: A4 D3). One run of one check on one target by one fresh agent; ref
    # names the slug, topic, branch or pull request. Not review.posted, which is a pull request review.
    "review.ran": (("review", "id:review", R), ("check", "review-check", R), ("target", "review-target", R),
                   ("ref", "text", O), ("agent", "text", R)),
    # One finding of a run. The latest record of a finding wins: strike writes it again struck with why, and
    # bring-back writes it again kept. blocks plan opens one question that names its handle.
    "finding.recorded": (("finding", "id:finding", R), ("review", "id:review", R), ("severity", "severity", R),
                         ("text", "text", R), ("where", "text", O), ("state", "finding-state", R), ("why", "text", O),
                         ("blocks", "finding-blocks", O), ("kind", "finding-kind", O)),
    # Closed only by the shared close-check (2.0.0-alpha.38, owner decision 2026-12-21 point 6); no user word.
    "finding.closed": (("finding", "id:finding", R), ("how", "text", R)),
    # 11. Nominations (2.0.0-alpha.37, placeholders: A6 D2, C103). One item for the fix queue; the latest record of a
    # nomination wins (build cause records the confirmed cause, then the fix picked, on the same nomination).
    "nomination.recorded": (("nomination", "id:nomination", R), ("kind", "nomination-kind", R), ("text", "text", R),
                            ("slice", "id:slice", O), ("ref", "text", O), ("fix", "nomination-fix", O),
                            ("cause", "text", O), ("evidence", "text", O), ("test", "text", O)),
    # Closed by nominate dismiss (dismissed, merged-into) or, how fixed, only by the shared close-check (alpha.38).
    "nomination.closed": (("nomination", "id:nomination", R), ("how", "nomination-how", R),
                          ("into", "id:nomination", O)),
    # 12. Suggestions (2.0.0-alpha.38, placeholders: A2 D10, A7 D9, C049). One test suggestion kept or dismissed;
    # the latest record of a suggestion wins, so bring-back records it again kept.
    "suggestion.recorded": (("suggestion", "id:suggestion", R), ("text", "text", R),
                            ("state", "suggestion-state", R), ("slice", "id:slice", O), ("where", "text", O)),
    # 13. Work items (2.0.0-alpha.45, C121, C122, placeholder). One work item on the board: the spec's feature, or
    # (kind child, with task) one task's child item. workitem is the board's numeric id, login the signed-in host
    # identity. The latest link of a spec or a task wins; boards push updates a linked item, never a second one.
    "workitem.linked": (("slice", "id:slice", R), ("task", "id:task", O), ("workitem", "number", R),
                        ("host", "workitem-host", R), ("kind", "workitem-kind", R), ("login", "text", R)),
}
KEYS = {kind: tuple(key for key, _shape, _req in fields) for kind, fields in TYPES.items()}
# The data key that holds the item a type creates, and its kind. The append command fills it when it is left out.
CREATES = {
    "branch.created": ("branch", "branch"),
    "pr.opened": ("pr", "pr"),
    "task.created": ("task", "task"),
    "slice.created": ("slice", "slice"),
    "question.opened": ("question", "question"),
    "approval.requested": ("approval", "approval"),
    "claim.taken": ("claim", "claim"),
    "todo.added": ("todo", "todo"),
    "design.opened": ("design", "design"),
    "stage.defined": ("stage", "stage"),
    "decision.made": ("decision", "decision"),
    "asked.opened": ("asked", "asked"),
    # 2.0.0-alpha.33. A finding is recorded again on a strike or a bring-back; lint does not call that a clash.
    "review.ran": ("review", "review"),
    "finding.recorded": ("finding", "finding"),
    # 2.0.0-alpha.37. A nomination is recorded again when its cause is confirmed or its fix picked; not a clash.
    "nomination.recorded": ("nomination", "nomination"),
    # 2.0.0-alpha.38. A suggestion is recorded again on a dismiss or a bring-back; not a clash.
    "suggestion.recorded": ("suggestion", "suggestion"),
}
LIST_SHAPES = ("ids:", "refs", "task-refs", "names", "commits")
# Types only an engine word writes, and that word; `append` refuses them (2.0.0-alpha.13, alpha.15).
ENGINE_WORDS = {"decision.made": "design decide", "scan.done": "source apply yes",
                "change.imported": "source apply yes", "design.went_ahead": "design go-ahead",
                "design.pr": "ship pr for-design (2.0.0-alpha.40)",
                "copy.redacted": "starter apply yes", "review.posted": "review post or review posted",
                "thread.recorded": "review thread (2.0.0-alpha.39)",
                "env.marked": "env read yes", "promotion.lined": "env map yes", "boards.lined": "env read yes (C126)",
                # 2.0.0-alpha.33: reviews. finding.closed has no user word; the alpha.38 close-check writes it.
                "review.ran": "critique record", "finding.recorded": "critique record, strike or bring-back",
                "finding.closed": "the shared close-check (2.0.0-alpha.38)",
                # 2.0.0-alpha.37: nominations. how fixed has no user word; the alpha.38 close-check writes it.
                "nomination.recorded": "nominate add, build cause, build change or import-changes",
                "nomination.closed": "nominate dismiss (how fixed: the shared close-check, 2.0.0-alpha.38)",
                # 2.0.0-alpha.38: test suggestions, kept, dismissed or brought back.
                "suggestion.recorded": "verify suggest keep, dismiss or bring-back",
                # 2.0.0-alpha.45: a work item the board created for a spec or a task.
                "workitem.linked": "boards push yes (2.0.0-alpha.45)"}
ENGINE_WORD_ONLY = tuple(ENGINE_WORDS)
NOTE_ID = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*$")
CONTENT = re.compile(r"^[0-9a-f]{40}$")
# A 2.0 task id, a 1.x task (T3) or a 1.x task of one spec (login/T3).
TASK_REF = re.compile(r"^(?:[a-z0-9]+(?:-[a-z0-9]+)*/)?T\d+$")
# What a change links to: a spec or feature slug, a task, or none (a hand-made branch with no spec yet).
TARGET = re.compile(r"^(?:(?:spec|feature):[a-z0-9]+(?:-[a-z0-9]+)*|task:(?:[a-z0-9]+(?:-[a-z0-9]+)*/)?T\d+|none)$")
ROLES = ("main", "extra")
# How an asked question closes (2.0.0-alpha.29).
ASKED_HOW = ("answered", "skipped")
# The marks a note can carry (2.0.0-alpha.29, note.marked).
NOTE_MARKS = ("used_by", "later_for", "waiting_for")
PASSAGE = re.compile(r"^p-\d{3,}$")
# Environments (2.0.0-alpha.30): where a mark was read, what it is, and which promotion fields stay unresolved.
ENV_HOSTS = ("azure", "azure-devops", "github")
ENV_KINDS = ("subscription", "resource-group", "environment")
UNRESOLVED_FIELDS = ("env", "branch")
# Holds (2.0.0-alpha.35): the scope of a hold, a spec step on a task, and how a hold is lifted.
STEP_ID = re.compile(r"^S[1-9]\d*$")
HOLD_SCOPE = re.compile(r"^(?:full|S[1-9]\d*)$")
FULL_SCOPE = "full"
UNHELD_HOWS = ("answered", "met", "lifted")
# Task fields (2.0.0-alpha.36): a covered spec item or step id, the fixed checks vocabulary, and the fields one
# task.changed may carry. manual is a guided task and host-setup a host-setup task (owner decision point 7).
COVER_ID = re.compile(r"^(?:AC|A|S)[1-9]\d*$")
CHECKS = ("unit", "integration", "e2e", "lint", "typecheck", "manual", "host-setup",
          # C071: the 1.x verify kinds, beside every earlier word. prod-write and regression are not kinds.
          "system", "browser", "contract", "load", "speed", "accessibility", "ui", "golden", "property")
TASK_CHANGES = ("after_tasks", "links", "step", "covers", "checks", "files")
MAX_TASK_LIST = 50
# How a spec is retired (2.0.0-alpha.32, slice.retired): the same words as spec_lifecycle.HOWS.
RETIRE_HOWS = ("retired", "merged", "converted")
# Reviews (2.0.0-alpha.33): the check a run made, what it read, how bad a finding is, and its state.
# recheck (2.0.0-alpha.47, 3.21): a recheck-repos run has its own check value; earlier logs say carte-blanche with
# agent recheck-repos, and readers take both (recheck.is_recheck_run).
REVIEW_CHECKS = ("architecture", "security", "carte-blanche", "plan", "recheck")
# pr (2.0.0-alpha.39): a pull request review's own run, written by review findings.
REVIEW_TARGETS = ("system", "spec", "design", "change", "pr")
SEVERITIES = ("blocker", "major", "minor")
FINDING_STATES = ("kept", "struck")
FINDING_BLOCKS = ("plan",)
# What a finding came from (2.0.0-alpha.39): a kit review (the default when left out) or a pull request review.
# recheck (2.0.0-alpha.42): a finding of recheck-repos, the code against the specs.
FINDING_KINDS = ("review", "pr", "recheck")
# A pull request thread's status, set by script (2.0.0-alpha.39, thread.recorded).
THREAD_STATUSES = ("open", "answered", "resolved", "waiting-on-author", "waiting-on-reviewer")
# Nominations (2.0.0-alpha.37, A6 D1, D2, D3): what was nominated, how its confirmed cause is fixed, how it closed.
NOMINATION_KINDS = ("bug", "change", "finding", "thread", "small-fix")
NOMINATION_FIXES = ("now", "full", "steps")
NOMINATION_HOWS = ("fixed", "dismissed", "merged-into")
# Only the shared close-check (2.0.0-alpha.38) closes a nomination as fixed; no user word does.
CLOSE_CHECK_ONLY = ("fixed",)
# Suggestions (2.0.0-alpha.38): a test suggestion is kept or dismissed; bring-back records it kept again.
SUGGESTION_STATES = ("kept", "dismissed")
# Work items (2.0.0-alpha.45): the board's host, and a spec's feature or a task's child item.
WORKITEM_HOSTS = ("azure",)
WORKITEM_KINDS = ("feature", "child")
# Approval gates (C046): where a gate stops for an approval, and how one that did not wait was passed.
APPROVAL_GATES = ("merge", "verify", "ready", "walk")
GATE_HOWS = ("implied", "skipped")
_WORD_SHAPES = {"review-check": REVIEW_CHECKS, "review-target": REVIEW_TARGETS, "severity": SEVERITIES,
                "finding-state": FINDING_STATES, "finding-blocks": FINDING_BLOCKS,
                "nomination-kind": NOMINATION_KINDS, "nomination-fix": NOMINATION_FIXES,
                "nomination-how": NOMINATION_HOWS, "suggestion-state": SUGGESTION_STATES,
                "finding-kind": FINDING_KINDS, "thread-status": THREAD_STATUSES,
                "workitem-host": WORKITEM_HOSTS, "workitem-kind": WORKITEM_KINDS,
                "gate-how": GATE_HOWS, "approval-gate": APPROVAL_GATES}
MAX_COVERED = 5000
NOTE_KINDS = ("concern", "idea")
POLICY_MODES = ("auto-accept", "review")
# A note id, #, and a passage id: 2026-12-11-architecture-doc#p-003.
SOURCE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*#p-\d{3,}$")
# What an imported decision with one recorded option says (2.0.0-alpha.14).
NOT_RECORDED = "alternatives not recorded in the source"
MAX_TEXTS = 12
# The one-line definition every decision refusal repeats, so the skill does not carry it twice.
DECISION_RULE = ("A decision needs the question, at least two real options (or one option and why there was "
                 "no alternative), the pick, which must be one of the options, and the why.")


def shape_of(kind: str, key: str) -> str | None:
    for name, shape, _req in TYPES.get(kind, ()):
        if name == key:
            return shape
    return None


def validate(kind: str, data: dict, fail) -> dict:
    """Clean data for one of the types above, keys in table order. ``fail`` raises."""
    if kind == "decision.made":
        _decision_fields(data, fail)
    out = {}
    for key, shape, required in TYPES[kind]:
        if key not in data:
            if required:
                fail(f"missing data field {key}.")
            continue
        out[key] = _check(key, shape, data[key], fail)
    if kind == "task.changed" and not any(key in out for key in TASK_CHANGES):
        fail("task.changed needs after_tasks, links, step, covers, checks or files. A new label is item.renamed.")
    if kind == "change.linked" and "commit" not in out and "branch" not in out:
        fail("change.linked needs a commit, a branch, or both.")
    if kind == "change.linked" and out["to"] == "none" and "commit" in out:
        fail("to none is for a hand-made branch with no spec yet, not for a commit.")
    if kind == "decision.made":
        _decision_shape(out, fail)
    if kind == "slice.retired":
        from crav1_2.spec_lifecycle import check  # noqa: PLC0415  the lifecycle's one rule (2.0.0-alpha.32)

        check(out, fail)
    if kind == "finding.recorded" and out["state"] == "struck" and "why" not in out:
        fail("a struck finding needs why: the reason it was struck.")
    if kind == "nomination.closed" and (out["how"] == "merged-into") != ("into" in out):
        fail("a nomination closed as merged-into names into (the nomination it went into), and only then.")
    if kind == "nomination.closed" and out.get("into") == out["nomination"]:
        fail("a nomination is not merged into itself.")
    if kind == "nomination.recorded" and "fix" in out and "cause" not in out:
        fail("a fix is picked only for a confirmed cause: record the cause first (build cause).")
    if kind == "nomination.recorded" and out.get("fix") == "full" and "test" not in out:
        fail("a full fix names its regression test (test).")
    if kind == "workitem.linked" and (out["kind"] == "child") != ("task" in out):
        fail("a child work item names its task, and a feature work item names none.")
    if out.get("seen") == "verify" and kind not in SEEN_VERIFY_ONLY:
        fail("seen verify is only for task.ticked and task.unticked (verify record ticks a verified task).")
    return out


def _decision_fields(data: dict, fail) -> None:
    # design is optional since 2.0.0-alpha.14; the design decide word still requires it.
    for key in ("question", "options", "chosen", "why"):
        if key not in data or data[key] in (None, "", []):
            fail(f"the decision has no {key}. {DECISION_RULE}")


def _decision_shape(out: dict, fail) -> None:
    options = out["options"]
    if len(options) < 2 and "no_alternative" not in out:
        fail(f"the decision has one option and no no_alternative. {DECISION_RULE}")
    if out["chosen"].strip().casefold() not in {option.strip().casefold() for option in options}:
        fail(f"the pick is not one of the options. {DECISION_RULE}")


def _check(key: str, shape: str, value: object, fail) -> object:
    if shape.startswith("id:"):
        if not ids.is_id(value, shape[3:]):
            fail(f"{key} must be a {shape[3:]} id like {shape[3:]}_<ULID>.")
        return value
    if shape == "ref:any":
        if not ids.is_ref(value):
            fail(f"{key} must be an item id.")
        return value
    if shape.startswith("ids:"):
        kind = shape[4:]
        if not isinstance(value, list):
            fail(f"{key} must be a list.")
        for item in value:
            if not (ids.is_ref(item, kind) if kind == "decision" else ids.is_id(item, kind)):
                fail(f"{key} must list {kind} ids.")
        if len(set(value)) != len(value):
            fail(f"{key} repeats an id.")
        return list(value)
    if shape == "refs":
        if not isinstance(value, list) or any(not ids.is_ref(item) for item in value):
            fail(f"{key} must list item ids.")
        return list(value)
    if shape == "text":
        if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or "\x00" in value:
            fail(f"{key} must be a single-line string.")
        if len(value) > 8000:
            fail(f"{key} is too long.")
        return value
    if shape == "name":
        if not isinstance(value, str) or not BRANCH_NAME.fullmatch(value) or ".." in value:
            fail(f"{key} must be a branch name.")
        return value
    if shape == "verdict":
        if value not in VERDICTS:
            fail(f"{key} must be one of: {', '.join(VERDICTS)}.")
        return value
    if shape == "review-kind":
        if value not in REVIEW_KINDS:
            fail(f"{key} must be one of: {', '.join(REVIEW_KINDS)}.")
        return value
    if shape == "true":
        if value is not True:
            fail(f"{key} must be true when it is given.")
        return value
    if shape == "slug":
        if not isinstance(value, str) or not SLUG.fullmatch(value):
            fail(f"{key} must be a slug like feed-intake.")
        return value
    if shape == "number":
        if type(value) is not int or value < 1:
            fail(f"{key} must be a whole number above 0.")
        return value
    if shape == "commit":
        if not isinstance(value, str) or not COMMIT.fullmatch(value):
            fail(f"{key} must be a commit hash.")
        return value
    if shape == "utc":
        if not isinstance(value, str) or not UTC.fullmatch(value):
            fail(f"{key} must be a time in UTC with Z, like 2026-12-09T00:50:00Z.")
        try:
            datetime.fromisoformat(value[:-1])
        except ValueError:
            fail(f"{key} must be a time in UTC with Z, like 2026-12-09T00:50:00Z.")
        return value
    if shape == "date":
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            fail(f"{key} must be YYYY-MM-DD.")
        try:
            datetime.fromisoformat(value)
        except ValueError:
            fail(f"{key} must be YYYY-MM-DD.")
        return value
    if shape == "seen":
        if value not in SEEN:
            fail("seen must be git, host, walk, user, or verify.")
        return value
    if shape == "result":
        if value not in RESULTS:
            fail("result must be verified, failed, or unverified.")
        return value
    if shape == "texts":
        if not isinstance(value, list) or not value:
            fail(f"{key} must be a list of one-line texts with at least one entry.")
        if len(value) > MAX_TEXTS:
            fail(f"{key} has more than {MAX_TEXTS} entries.")
        for item in value:
            _check(key, "text", item, fail)
        if len({item.strip().casefold() for item in value}) != len(value):
            fail(f"{key} repeats an entry.")
        return list(value)
    if shape == "note-kind":
        if value == "check":
            fail("a check is not a note. It is an open question with who and since when: "
                 "append question.opened --design <id> --who <who> --text <the check> --by design.")
        if value not in NOTE_KINDS:
            fail("kind must be concern or idea.")
        return value
    if shape == "source":
        if not isinstance(value, str) or not SOURCE.fullmatch(value):
            fail(f"{key} must be a note id, #, and a passage id, like 2026-12-11-architecture-doc#p-003.")
        return value
    if shape == "policy-mode":
        if value not in POLICY_MODES:
            fail(f"{key} must be auto-accept or review.")
        return value
    if shape == "types":
        _check(key, "text", value, fail)
        parts = [part.strip() for part in value.split(",")]
        if not parts or any(not part for part in parts):
            fail(f"{key} must be one or more types, comma separated.")
        return value
    if shape == "task-or-null":
        if value is not None and not ids.is_id(value, "task"):
            fail(f"{key} must be a task id or null.")
        return value
    return _source_shape(key, shape, value, fail)


def _source_shape(key: str, shape: str, value: object, fail) -> object:
    """The shapes of the source-change types (2.0.0-alpha.15)."""
    if shape == "paths":
        # The files a go-ahead wrote (2.0.0-alpha.16): relative paths, one or more, no repeats.
        if not isinstance(value, list) or not value or len(value) > MAX_COVERED:
            fail(f"{key} must be a list of relative paths with at least one entry.")
        for item in value:
            _source_shape(key, "path", item, fail)
        if len(set(value)) != len(value):
            fail(f"{key} repeats an entry.")
        return list(value)
    if shape in ("commits", "names", "task-refs"):
        if not isinstance(value, list) or (shape != "task-refs" and not value):
            fail(f"{key} must be a list" + (" with at least one entry." if shape != "task-refs" else "."))
        if len(value) > MAX_COVERED:
            fail(f"{key} has more than {MAX_COVERED} entries.")
        for item in value:
            if shape == "task-refs":
                if not (ids.is_id(item, "task") or (isinstance(item, str) and TASK_REF.fullmatch(item))):
                    fail(f"{key} must list task ids, like task_<ULID>, T3 or login/T3.")
            else:
                _check(key, "commit" if shape == "commits" else "name", item, fail)
        if len(set(value)) != len(value):
            fail(f"{key} repeats an entry.")
        return list(value)
    if shape == "count":
        if type(value) is not int or value < 0:
            fail(f"{key} must be a whole number, 0 or more.")
        return value
    if shape == "note-id":
        if not isinstance(value, str) or not NOTE_ID.fullmatch(value):
            fail(f"{key} must be a note id like 2026-12-11-manual-7c0e2b8.")
        return value
    if shape == "content":
        if not isinstance(value, str) or not CONTENT.fullmatch(value):
            fail(f"{key} must be a 40-character patch id.")
        return value
    if shape == "target":
        task = isinstance(value, str) and value.startswith("task:") and ids.is_id(value[5:], "task")
        if not task and not (isinstance(value, str) and TARGET.fullmatch(value)):
            fail(f"{key} must be spec:<slug>, feature:<slug>, task:<slug>/T<n>, task:<task id>, or none.")
        return value
    if shape == "handover":
        # The five-field block (2.0.0-alpha.23): the one check, in crav1_2.handover.
        from crav1_2.handover import problem  # noqa: PLC0415

        found = problem(value)
        if found:
            fail(f"{key}: {found}")
        return value
    if shape == "role":
        if value not in ROLES:
            fail(f"{key} must be main or extra.")
        return value
    if shape == "passage-id":
        if not isinstance(value, str) or not PASSAGE.fullmatch(value):
            fail(f"{key} must be a passage id like p-003.")
        return value
    if shape == "asked-how":
        if value not in ASKED_HOW:
            fail(f"{key} must be answered or skipped.")
        return value
    if shape == "note-mark":
        if value not in NOTE_MARKS:
            fail(f"{key} must be one of: {', '.join(NOTE_MARKS)}.")
        return value
    if shape in ("env-host", "env-kind"):
        allowed = ENV_HOSTS if shape == "env-host" else ENV_KINDS
        if value not in allowed:
            fail(f"{key} must be one of: {', '.join(allowed)}.")
        return value
    if shape == "hold-scope":
        if not isinstance(value, str) or not HOLD_SCOPE.fullmatch(value):
            fail(f"{key} must be full or a spec step like S2.")
        return value
    if shape == "step-id":
        if not isinstance(value, str) or not STEP_ID.fullmatch(value):
            fail(f"{key} must be a spec step like S2.")
        return value
    if shape == "unheld-how":
        if value not in UNHELD_HOWS:
            fail(f"{key} must be one of: {', '.join(UNHELD_HOWS)}.")
        return value
    if shape == "retire-how":
        if value not in RETIRE_HOWS:
            fail(f"{key} must be one of: {', '.join(RETIRE_HOWS)}.")
        return value
    if shape in _WORD_SHAPES:
        if value not in _WORD_SHAPES[shape]:
            fail(f"{key} must be one of: {', '.join(_WORD_SHAPES[shape])}.")
        return value
    if shape in ("covers", "checks", "globs"):
        # The task fields (2.0.0-alpha.36): one or more entries, no repeats.
        if not isinstance(value, list) or not value or len(value) > MAX_TASK_LIST:
            fail(f"{key} must be a list with 1 to {MAX_TASK_LIST} entries.")
        for item in value:
            if shape == "covers" and not (isinstance(item, str) and COVER_ID.fullmatch(item)):
                fail(f"{key} must list spec item ids or step ids, like AC1, A2 or S1.")
            if shape == "checks" and item not in CHECKS:
                fail(f"{key} must list words from: {', '.join(CHECKS)}.")
            if shape == "globs":
                _source_shape(key, "path", item, fail)
        if len(set(value)) != len(value):
            fail(f"{key} repeats an entry.")
        return list(value)
    if shape == "bool":
        if value is not True and value is not False:
            fail(f"{key} must be true or false.")
        return value
    if shape == "yaml-path":
        _source_shape(key, "path", value, fail)
        if not value.lower().endswith((".yml", ".yaml")):
            fail(f"{key} must be a repo-relative YAML path.")
        return value
    if shape == "unresolved":
        if not isinstance(value, list) or not value or any(item not in UNRESOLVED_FIELDS for item in value) \
                or len(set(value)) != len(value):
            fail(f"{key} must list one or more of: {', '.join(UNRESOLVED_FIELDS)}.")
        return list(value)
    if shape == "path":
        if not isinstance(value, str) or not value or "\\" in value or value.startswith("/") or "\n" in value:
            fail(f"{key} must be a relative path.")
        parts = value.rstrip("/").split("/")
        if any(part in ("", ".", "..") for part in parts) or len(value) > 1000:
            fail(f"{key} must be a relative path.")
        return value
    raise AssertionError(shape)
