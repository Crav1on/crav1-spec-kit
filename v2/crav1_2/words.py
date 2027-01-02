"""The words table (2.0.0-alpha.27): the 13 final skills and every command word, in one place.

Every skill folder, every word a ``SKILL.md`` lists, every no-word card, the help skill and every
``Run next:`` command come from this table. A new word goes in here first. Skill names are bare
(``walk``); the command is built through ``crav1_2.names.command``, so no prefix is spelled here.

A row is one word of one final skill: its option words, a one-line description, the engine call it
runs, ``built`` (the alpha that built it, or None while it is planned) and ``final``. 2.0.0-alpha.28 gives
build, verify, ship, review-pr and design their final words; the engine sub-words they run stay, and the
``engine`` column records which one each skill word runs.

Two maps sit beside the table. ``ONE_X`` turns a 1.x command into its 2.0 skill and word; a 1.x step
with no built 2.0 word yet names the final skill alone, with the spec. ``BUILT_TO_FINAL``
turns a skill that an earlier alpha built into its final skill and word, from ``names.FOLDS``.

The split (2.0.0-alpha.49, rollup 3.2): the words a user types after a skill (``report-feature-short``,
``move-from-1x``) live in this table. The engine sub-words a skill word runs (``report <what> short|full
<target>``, ``import-1x``) live in the engine's usage text, ``cli._usage``, and in the table's ``engine``
column, never as rows of their own.
"""

from __future__ import annotations

from typing import NamedTuple

from crav1_2 import names
from crav1_2.errors import EngineError

# Read from 2.0.0-alpha.31 on: the one sentence that keeps the two words apart.
REMINDER = "A feature is the capability the product gains, and a spec is the document that describes it."


class Skill(NamedTuple):
    name: str
    description: str
    arrives: str | None = None  # the alpha that ships its folder, when it has none yet


class Word(NamedTuple):
    skill: str
    word: str
    args: str
    options: tuple[str, ...]
    description: str
    engine: str
    built: str | None
    final: bool


SKILLS = (
    Skill("add-to-sot", "Capture one source as one note in the Source of Truth, or import a repo and its changes."),
    Skill("spec", "Work on 2.0 specs: start one from a sentence or from captured notes, link notes into them, turn "
                  "old checks into scenarios, split them into steps, and park, resume, retire, merge or convert them."),
    Skill("walk", "Walk one spec toward a build: which tasks are ready, what would rerun, and its task list."),
    Skill("design", "A talk-first design session on one topic that saves only what you confirm."),
    Skill("build", "Build the tasks of a spec or a change, each in a fresh worker; fix its verify gaps and nominated "
                   "items, and a bug through its root cause."),
    Skill("verify", "Verify a built spec task by task and record each row."),
    Skill("ship", "Make the work branch, catch it up, open and merge the pull request, open the release pull "
                  "request, and sync the specs to Azure Boards."),
    Skill("commit", "Commit the files you name in the house style, with or without a spec; refused on main, master "
                    "and develop."),
    Skill("review", "Review kit work with one fresh agent: the architecture, the security or a plan, or an open look; "
                    "the findings you keep are recorded."),
    Skill("review-pr", "Review a pull request against the spec, the tasks and the verify report."),
    Skill("what-do-we-know", "Answer what we know from the notes, specs, system notes, glossary, code and the event "
                             "log; a word is a starting lens that widens. Writes only a kept AI note, the "
                             "glossary and recheck findings, after a yes, and the glossary's working copy when "
                             "asked."),
    Skill("help", "Find your way in the kit: ask about it, see the next step, list the skills and the name table, and "
                  "what is new. Writes nothing."),
    Skill("misc", "Upkeep: update the kit, its vendors and flags, move a repo from kit 1.x, and team and personal "
                  "todos with reminders."),
)
SKILL_NAMES = tuple(skill.name for skill in SKILLS)

_CAPTURE = ("dry-run", "verbose", "headless")
# The add-to-sot capture words and the note kind each one records (schema KINDS keep their single words).
KIND_WORDS = {"from-mail": "mail", "from-chat": "chat", "from-meeting": "meeting", "from-session": "session",
              "from-document": "document", "add-fact": "fact"}
WORD_OF_KIND = {kind: word for word, kind in KIND_WORDS.items()}
_LISTS = ("team-list", "personal-list")


# Where a bug was seen, as the fix-bug option words (2.0.0-alpha.28; ci is new).
SEEN_WORDS = ("seen-in-verify", "seen-in-ci", "seen-in-report", "seen-in-production")
# The review options (2.0.0-alpha.33): strike a finding, bring a struck one back, keep the review text.
_REVIEW_OPTIONS = ("strike", "bring-back", "keep-review")
# The export-spec formats (2.0.0-alpha.44, decision 10): the requirement lines in five formats, or the whole spec.
SPEC_EXPORTS = ("as-ears", "as-openspec", "as-yaml", "as-json", "as-bmad", "as-md", "as-docx", "as-pdf")
# The ui-design answers (2.0.0-alpha.40, A3 D6): no UI, not clear yet, or the screens described in chat.
UI_ANSWERS = ("no", "unclear", "screens")
# A design topic as the target of a word (2.0.0-alpha.35 questions; 2.0.0-alpha.40 ship open-pr, A8 D17).
FOR_DESIGN = "for-design"
# The targets of the open-questions words (2.0.0-alpha.35) besides a spec slug.
_QUESTION_TARGETS = (FOR_DESIGN, "all-open")
# The what-do-we-know options (2.0.0-alpha.41): what comes first, only the caller's own items, and the one consent
# to a live read (read-environment first, then the saved page is cited with its date; A10 D6).
KNOW_OPTIONS = ("focus-security", "focus-pending", "only-mine", "read-live-now")
# The report words (2.0.0-alpha.42): what each one reports on, in outside wording. Since 2.0.0-alpha.47 (3.1) the
# depth is part of the word (report-feature-short, report-feature-full), so the options are only where a copy goes.
REPORT_OPTIONS = ("save-copy", "to")
REPORTS = (("feature", "<slug>",
            "A plain report of one feature for people outside the kit: the verdict and a few lines.",
            "A plain report of one feature for people outside the kit: every section with C4 levels 1 and 2, and 3 "
            "when the plan describes the pieces."),
           ("change", "<change>",
            "A plain report of one change (a branch, a pull request or a commit range): the verdict and a few lines.",
            "A plain report of one change (a branch, a pull request or a commit range): what changed, where and for "
            "which feature."),
           ("build", "<slug>",
            "A plain report of one feature's build: the verdict and what is next.",
            "A plain report of one feature's build: its parts in dependency order, what is left and what is "
            "checked."))
DEPTHS = ("short", "full")
# The Azure Boards options (2.0.0-alpha.45): list only, the tasks too, where items go, and the board's changes back.
BOARDS_OPTIONS = ("suggest-only", "with-tasks", "pick-where", "pull-changes")
# The next-step options (2.0.0-alpha.43, C133, C134): only the caller's own items, and the open design topics too.
NEXT_OPTIONS = ("only-mine", "with-designs")
# Later (C137, C138): the data-model and playbook reports.
REPORTS_LATER = (("report-model", "<model>", "A plain report of one saved data model.",
                  "report data-model full <model>"),
                 ("report-playbook-short", "<topic>", "A short playbook for one topic.",
                  "report playbook short <topic>"),
                 ("report-playbook-full", "<topic>", "A full playbook for one topic.",
                  "report playbook full <topic>"))


def _row(skill: str, word: str, args: str, options: tuple[str, ...], description: str, engine: str,
         built: str | None, *, final: bool = True) -> Word:
    return Word(skill, word, args, options, description, engine, built, final)


A = "2.0.0-alpha."
WORDS = (
    # add-to-sot: one source, one note.
    _row("add-to-sot", "from-mail", "<file.eml>", _CAPTURE, "Capture a mail as one note.", "add-to-sot from-mail",
         A + "1"),
    _row("add-to-sot", "from-chat", "", _CAPTURE, "Capture a pasted chat as one note.", "add-to-sot from-chat",
         A + "1"),
    _row("add-to-sot", "from-meeting", "", _CAPTURE, "Capture meeting minutes as one note.",
         "add-to-sot from-meeting", A + "14"),
    _row("add-to-sot", "from-session", "", _CAPTURE, "Capture an exported session as one note.",
         "add-to-sot from-session", A + "14"),
    _row("add-to-sot", "from-document", "", _CAPTURE, "Capture a document as one note.", "add-to-sot from-document",
         A + "14"),
    _row("add-to-sot", "add-fact", "", _CAPTURE, "Capture one stated fact as one note.", "add-to-sot add-fact",
         A + "1"),
    _row("add-to-sot", "this-session", "", _CAPTURE + ("keep-all", "pick-some", "stop"),
         "Capture the lines of this chat you keep as one note.", "add-to-sot this-session", A + "1"),
    # The pull request word (2.0.0-alpha.29): read-only on the host, existing kinds (document and chat).
    _row("add-to-sot", "from-pr", "<pr>", _CAPTURE,
         "Capture a pull request's description and comment threads as one note. Reads the host only.",
         "add-to-sot from-pr <pr>", A + "29"),
    # An edited export comes back through capture (2.0.0-alpha.44, C050, A11 D7): a word of its own, so pick-word
    # and from-document keep their meaning. One document note, a flat redacted copy, never the binary.
    _row("add-to-sot", "import-file", "<file>", (),
         "Capture a filled or edited export (.md, .docx, or a known format) as one note: only its changed lines, with "
         "a flat redacted text copy; the file stays outside git. Offers link-notes and never edits a spec.",
         "add-to-sot import-file <file> [yes]", A + "44"),
    # The word pick (2.0.0-alpha.29, decision 30): with no word, the script picks it from the input.
    _row("add-to-sot", "pick-word", "[<source>]", (),
         "Say which capture word the input plainly shows, and why. Writes nothing.", "add-to-sot pick-word",
         A + "29"),
    # The system picture (2.0.0-alpha.29): the one system-notes writer, through add-to-sot.
    _row("add-to-sot", "system-picture", "", ("dry-run", "verbose"),
         "Write the system picture (components, links, an optional diagram) under the system notes, with one note.",
         "add-to-sot system-picture", A + "29"),
    _row("add-to-sot", "import-repo", "[<paths>]", (),
         "Start kit 2.0 in a repo that already has code and documents: one preview, one yes.",
         "starter scan|apply", A + "14"),
    _row("add-to-sot", "import-changes", "", (),
         "Import committed changes made outside the kit as entries that point at their commit.", "source apply",
         A + "15"),
    # Environments (2.0.0-alpha.30): names only, read-only on the hosts; the production guard runs on every name.
    _row("add-to-sot", "read-environment", "", (),
         "List the environments the hosts show, names only, and mark each one; production stops at its name.",
         "env read", A + "30"),
    _row("add-to-sot", "map-cicd", "", (),
         "Map which branch each pipeline takes to which environment, from the pipeline files; reads no host.",
         "env map", A + "30"),
    # spec: 2.0 specs. Built in 2.0.0-alpha.31: one sentence, at most 7 questions in one turn, one SoT note, then
    # the spec.
    _row("spec", "new-spec", "<slug>", (),
         "Start a 2.0 spec from one sentence: at most 7 questions in one turn, one SoT note, then the spec.",
         "spec new-spec <slug>", A + "31"),
    # From captured notes and named repos to one spec per feature, one fresh worker each (2.0.0-alpha.32).
    _row("spec", "from-notes", "[<notes>] [repos <name>...]", ("all-unread",),
         "Turn captured notes and named repos into one spec per feature with one card, each written by a fresh "
         "worker.", "spec from-notes", A + "32"),
    # 2.0.0-alpha.31: 2.0 specs only; with no slug the notes are sorted onto the 2.0 specs with one card.
    _row("spec", "link-notes", "[<slug>]", ("note-<id>", "dry-run", "resume", "park"),
         "Link the notes not yet read into a 2.0 spec, card by card; with no slug, sort them onto the 2.0 specs "
         "with one card.", "link-to-spec [<slug>]", A + "1"),
    _row("spec", "add-scenarios", "<slug>", ("dry-run", "convert-all", "pick-some", "skip"),
         "List a spec's scenarios and offer to turn old acceptance checks into scenarios.", "scenarios <slug>",
         A + "6"),
    # The spec lifecycle (2.0.0-alpha.32, C051, C052): one preview, one yes, events only; nothing is deleted.
    _row("spec", "park-spec", "<slug>", ("why",),
         "Park a spec: views list it last, and the ready check, build, verify and link-notes skip it.",
         "spec park <slug>", A + "32"),
    _row("spec", "resume-spec", "<slug>", (),
         "Bring a parked spec back, and offer the notes that waited for it to link-notes.", "spec resume <slug>",
         A + "32"),
    _row("spec", "retire-spec", "<slug>", ("why",),
         "Retire a spec without deleting it, and list the links in other specs and notes to fix.",
         "spec retire <slug>", A + "32"),
    _row("spec", "merge-specs", "<from> into <to>", ("why",),
         "Merge one spec into another: the first is retired as merged, and both histories stay.",
         "spec merge <from> into <to>", A + "32"),
    _row("spec", "convert-spec", "<slug>", (),
         "Turn a spec into one Source of Truth note, one passage per filled line, and retire it as converted.",
         "spec convert <slug>", A + "32"),
    _row("spec", "split-steps", "<slug>", (),
         "Split, merge or remove a spec's parts into steps with stable ids, S1, S2, each with a one-line outcome.",
         "spec split-steps <slug>", A + "32"),
    # The spec export (2.0.0-alpha.44, decision 10): written only on request, to the Downloads folder, never into
    # git (a spec folder has no exports folder). BDD stays dropped: the scenarios are in the spec (add-scenarios).
    _row("spec", "export-spec", "<slug>", SPEC_EXPORTS,
         "Export a spec's requirement lines with their stable ids as EARS, OpenSpec, YAML, JSON or BMAD, or the "
         "whole spec as .md, .docx or .pdf, to your Downloads folder, after one yes.",
         "export spec <slug> as-<format>... [yes]", A + "44"),
    # walk: one spec toward a build.
    _row("walk", "ready-check", "<slug>", ("user",),
         "Which tasks of a spec are ready, which wait and on what, from the event log only. Writes nothing.",
         "ready-check <slug>", A + "7"),
    _row("walk", "look-ahead", "<slug>", ("show", "check", "parts", "finding", "changed"),
         "Which parts of the tighten-and-plan flow must rerun, each with a reason. Writes nothing.",
         "flow plan|show|check, parts <slug>", A + "8"),
    # Walk III (2.0.0-alpha.36, C068 to C071): the plan check, what-have-I-missed, then plan.md (build reasoning
    # only) and the tasks cut as events, after one recap card and one yes.
    _row("walk", "make-plan", "<slug>", (),
         "Check the spec is ready to plan, list what the plan may miss, then write the plan's reasoning and cut "
         "the tasks, after one yes.", "plan check|missed|write <slug>", A + "36"),
    # The review-plan part (2.0.0-alpha.36, A5 D6, C075, C076, C079): one finding at a time.
    _row("walk", "review-plan", "<slug>", ("split-task", "add-verify", "add-wait", "fix-covers", "reopen-spec"),
         "Walk the plan review's findings one at a time: fix each from the plan patch catalog, send a spec "
         "finding back to the spec, or strike it with a why.", "plan review|patch <slug>", A + "36"),
    # step, covers, checks and files since 2.0.0-alpha.36; checks manual makes a guided task.
    # links (2.0.0-alpha.38): the finding or nomination the task fixes, for the shared close-check.
    _row("walk", "edit-task", "<slug>", ("after", "step", "covers", "checks", "files", "links"),
         "Add the tasks you say in chat to a spec's task list.",
         'task-add <slug> "<label>" [after <T>...]', A + "22"),
    # The open questions (2.0.0-alpha.35, A11 D6): one shared function on the event log. A target is a spec slug,
    # for-design <topic> or all-open. An open question with no hold blocks nothing (A2 D12, decision 42).
    _row("walk", "list-questions", "[<slug>]", _QUESTION_TARGETS,
         "List the open questions with their holds and marks, what is asked of you and the notes that may answer "
         "them. Writes nothing.", "question list", A + "35"),
    _row("walk", "settle-questions", "[<slug>]", _QUESTION_TARGETS,
         "Settle the open questions one card at a time; each answer goes into the right section of the spec.",
         "question settle", A + "35"),
    _row("walk", "hold-tasks", "<question> scope <full|S#>", ("waits-for",),
         "Hold the tasks an open question blocks: the whole spec or one step, after one yes.", "question hold",
         A + "35"),
    _row("walk", "record-approval", "<slug>", ("request",),
         "Record the yes of the named role on an approval, or request one; one role's yes never clears "
         "another's.", "question approval <slug>", A + "35"),
    # Drafts (2.0.0-alpha.35, decision 34): plain words for a person outside the kit, printed in chat, never sent.
    _row("walk", "draft-questions", "[<slug>]", _QUESTION_TARGETS + ("as-mail", "as-agenda", "as-chat", "to"),
         "Draft the open questions for one person as a mail, an agenda or a chat message, in plain words. "
         "Nothing is sent or written.", "question draft", A + "35"),
    _row("walk", "draft-reply", "", ("to", "sent"),
         "List every open question asked of you and draft one plain reply; once you sent it, close them.",
         "question reply", A + "35"),
    _row("walk", "research-request", "<question>", ("role",),
         "Draft a self-contained research request for one open question and track it as an open question.",
         "question research", A + "35"),
    # design (final words in 2.0.0-alpha.28; the engine sub-words stay decide and park).
    _row("design", "decide-question", "", (), "Record one decision after your yes.", "design decide <topic>",
         A + "11"),
    _row("design", "current-status", "", (), "Where the design session stands.", "design current-status <topic>",
         A + "13"),
    _row("design", "park-topic", "", (), "Save where the session was and stop.", "design park <topic>", A + "11"),
    _row("design", "end-session", "", (), "End the session; same as park-topic.", "design park <topic>", A + "11"),
    _row("design", "go-ahead", "", (), "Copy the design into the architecture spec after one review.",
         "design go-ahead <topic>", A + "13"),
    # A trial word (2.0.0-alpha.40, A3 D6, decision 59): does a slice need a UI; its screens are described in chat
    # and stored under the spec's ui/ only after a yes. Sign-off and data modelling stay later (C064 to C066).
    _row("design", "ui-design", "<slug>", UI_ANSWERS,
         "Trial: decide whether a spec needs a UI and describe its screens; they are stored only after your yes.",
         "design ui-design <slug> no|unclear|screens", A + "40"),
    # The design proposal export (2.0.0-alpha.44, A11 D7, decision 48): a short and a technical proposal in outside
    # wording, .md in the topic's exports folder, .pdf and .docx in the Downloads folder, after one yes.
    _row("design", "export-proposal", "<topic>", (),
         "Write the design as a short proposal for decision makers and a technical one: .md in the topic's exports "
         "folder, .pdf and .docx in your Downloads folder, after one yes.", "export proposal <topic> [yes]", A + "44"),
    # build (final words in 2.0.0-alpha.28). fix-item and fix-bug route over the verify fix and bug reads.
    _row("build", "build-task", "<slug> <T>", (), "Build one task in a fresh worker.", "build next|handover <slug>",
         A + "23"),
    _row("build", "build-branch", "<slug> [<branch>]", (), "Build every open task of a branch, one worker each.",
         "build next|map <slug>", A + "23"),
    _row("build", "launch-build", "<slug>", (), "Run the same walk on the build machine.", "build launch <slug>",
         A + "23"),
    _row("build", "launch-result", "<slug>", (), "Record what the build machine made.", "build result <slug>",
         A + "23"),
    # 2.0.0-alpha.37 (A7 D3): one fix word for verify gaps and nominated items; failed, unverified, then nominations.
    _row("build", "fix-item", "<slug> [<T>|<NM>]", (),
         "Take the fix queue one item at a time: failed and unverified tasks, then the nominated items.",
         "verify fix <slug>", A + "24"),
    # 2.0.0-alpha.37: the bug goes on to the shared root-cause page; no fix before a confirmed cause.
    _row("build", "fix-bug", "<slug> \"<bug>\"", SEEN_WORDS,
         "Name the lane of one bug, confirm its cause, then fix it now, in full or in steps.",
         "verify bug|build cause <slug>", A + "24"),
    # 2.0.0-alpha.37 (A6 D6 = A): a change under an existing spec, or under a new one-sentence spec written first.
    _row("build", "build-change", "<slug> \"<change>\"", (),
         "Build a change under an existing spec, or under a new one-sentence spec written first.",
         "build change <slug>", A + "37"),
    # verify (final words in 2.0.0-alpha.28).
    # 2.0.0-alpha.38: a build runs the same verify itself, with no card (verify after-build).
    _row("verify", "verify-tasks", "<slug>", (), "Verify each task in a fresh worker and record each row.",
         "verify next|record|after-build <slug>", A + "24"),
    # 2.0.0-alpha.38 (C049, A2 D10, A7 D9): one suggestion engine for suggest-tests, add-scenarios and make-plan.
    _row("verify", "suggest-tests", "<slug>", ("keep", "dismiss", "bring-back"),
         "Suggest the tests a spec still needs; keep or dismiss each one, and bring a dismissed one back.",
         "verify suggest <slug>", A + "38"),
    # 2.0.0-alpha.38 (C102): an exploratory pass; each real bug becomes a nomination for fix-bug.
    _row("verify", "explore-test", "<slug>", (),
         "Explore a built spec as a person would; each real bug found becomes a nomination for fix-bug.",
         "verify explore <slug>", A + "38"),
    # ship (final words in 2.0.0-alpha.28).
    _row("ship", "new-branch", "<slug>", ("from-branch",), "Make the work branch for a spec.", "ship branch <slug>",
         A + "22"),
    _row("ship", "catch-up", "<slug>", (), "Catch the branch up by merging its base in.", "ship catch-up <slug>",
         A + "22"),
    # for-design <topic> (2.0.0-alpha.40, A8 D17): a design topic with no spec opens its pull request, only on a
    # branch, and records design.pr.
    _row("ship", "open-pr", "<slug>", (FOR_DESIGN,), "Open or update the pull request; for-design <topic> opens "
         "a design topic's, only on a branch.", "ship pr <slug> | ship pr for-design <topic>", A + "22"),
    _row("ship", "release-pr", "[<source>] [into <target>]", (), "Open or update the release pull request.",
         "ship release", A + "22"),
    _row("ship", "merge-pr", "<slug>", ("keep-branch", "merge-anyway", "on-branch", "for-release"),
         "Merge with a merge commit once every check is green.", "ship merge <slug>", A + "22"),
    _row("ship", "tidy-up", "<slug>", (), "Tidy up after the merge.", "ship tidy <slug>", A + "22"),
    # The promotion report (2.0.0-alpha.30, C130): read-only, a branch not a slice.
    _row("ship", "show-promotion", "<branch>", (), "Where a branch's commits stand in each environment, from the "
         "marks, the promotion lines and the latest runs. Writes nothing.", "ship promotion <branch>", A + "30"),
    # Azure Boards sync (2.0.0-alpha.45, C119 to C123): where work items go, the suggested features, the push of
    # features (and with-tasks their child items) after one yes, and the board's changes back as one note.
    _row("ship", "sync-boards", "[<slug>]", BOARDS_OPTIONS, "Push the specs to Azure Boards as plain features, "
         "and with-tasks their child items, after one yes; a re-run updates, never duplicates. suggest-only lists "
         "them, pick-where sets the area and iteration, pull-changes brings the board's changes back as one note.",
         "boards push | boards suggest | boards where | boards pull", A + "45"),
    # commit (2.0.0-alpha.28): with no word it commits the files you name; and-push pushes after.
    _row("commit", "and-push", "[<slug>]", (), "Commit the files you name, then push the branch; it catches up "
         "first.", "commit [<slug>] ... and-push", A + "28"),
    # review-pr (final words in 2.0.0-alpha.28).
    _row("review-pr", "review-pr", "<pr>", (), "Review a pull request and post the review after one yes.",
         "review pick|read|areas|draft|post <pr>", A + "24"),
    _row("review-pr", "re-review", "<pr>", ("full-review",), "Review only what changed since your last review.",
         "review pick|read|draft|post <pr>", A + "24"),
    _row("review-pr", "pr-status", "<pr>", (), "Where the pull request stands: its checks and threads. Writes "
         "nothing.", "review threads <pr>", A + "24"),
    _row("review-pr", "answer-threads", "<pr>", (), "Work the threads waiting on you as the author.",
         "review fix-plan <pr>", A + "24"),
    # review (2.0.0-alpha.33, A4 D1, A5 D6): one fresh agent judges, scripts check and record. Findings are
    # events; struck ones come back with bring-back, and the review text stays in chat unless keep-review.
    _row("review", "check-architecture", "[<target>]", _REVIEW_OPTIONS,
         "An independent critic reviews the architecture of the system, a spec, a design topic or a change.",
         "critique target|packet|record check-architecture", A + "33"),
    _row("review", "check-security", "[<target>]", _REVIEW_OPTIONS,
         "Review the trust, data and attack surface of the system, a spec, a design topic or a change.",
         "critique target|packet|record check-security", A + "33"),
    _row("review", "carte-blanche", "[<target>]", _REVIEW_OPTIONS,
         "An open critic run with no checklist on the system, a spec, a design topic or a change.",
         "critique target|packet|record carte-blanche", A + "33"),
    _row("review", "check-plan", "<slug>", _REVIEW_OPTIONS,
         "An independent reviewer reads a spec's plan and tasks against the spec.",
         "critique packet|record check-plan <slug>", A + "33"),
    # what-do-we-know: reads only.
    _row("what-do-we-know", "show-sot", "", (), "The Source of Truth index, newest first.", "show-sot", A + "1"),
    _row("what-do-we-know", "show-facts", "", (), "Cited facts and their quotes.", "show-sot facts", A + "1"),
    _row("what-do-we-know", "show-decisions", "", (), "The decision log, superseded entries marked.",
         "show-sot decisions", A + "1"),
    _row("what-do-we-know", "show-assumptions", "", (), "Open and closed assumptions.", "show-sot assumptions",
         A + "1"),
    # Lenses (2.0.0-alpha.41, decision 54): a starting area, not a wall. With little there, the answer widens across
    # the other areas and names where each part came from. show-sot about-<topic> stays the quick SoT-only view.
    _row("what-do-we-know", "known-about", "<topic>", KNOW_OPTIONS,
         "What we know about a topic: the SoT notes first, widened across the other areas when they hold little.",
         "known read <topic> lens known-about", A + "5"),
    _row("what-do-we-know", "where-we-stand", "<slug>", KNOW_OPTIONS,
         "Where one spec stands: its headings, questions, holds and tasks first, widened when they hold little.",
         "known read <slug> lens where-we-stand", A + "41"),
    # The explain words (2.0.0-alpha.41, C139 to C141, decision 23): lenses too. explain-tech keep-note keeps the
    # answer as one AI note marked ai-summary after a yes; in <slug> links it to that spec by an event (A10 D10).
    _row("what-do-we-know", "explain-system", "[<question>]", KNOW_OPTIONS,
         "Answer about the system from its notes and glossary first, widened when they hold little, with the specs "
         "they do not mention yet.", "known read [<question>] lens explain-system", A + "41"),
    _row("what-do-we-know", "explain-tech", "<technology>", KNOW_OPTIONS + ("keep-note", "in"),
         "Explain a technology where this project uses it, code and specs first; keep-note keeps the answer as an "
         "AI note after a yes.", "known read <technology> lens explain-tech | known keep-note <technology>",
         A + "41"),
    _row("what-do-we-know", "explain-code", "<file|function|diff>", KNOW_OPTIONS,
         "Walk a file, a function or a diff in run order, in plain words.", "known read <target> lens explain-code",
         A + "41"),
    # The glossary words (2.0.0-alpha.42, C142, A10 D9): lenses on the same shared read. look-up widens to the notes,
    # specs, system notes and code when the glossary has no row; as-file writes only the git-ignored working copy.
    # research-terms captures a meaning found in chat or on the web as a note first, then adds the row with that
    # note as its source. A glossary gap never becomes a question.
    _row("what-do-we-know", "look-up", "[<term>]", ("as-file",),
         "Show the glossary, or one term with its sources, widened to the notes, specs, system notes and code when "
         "the glossary has no row.", "glossary look-up [<term>] [as-file]", A + "42"),
    _row("what-do-we-know", "research-terms", "[<terms>]", (),
         "Research the terms the glossary lacks: a meaning found in chat or on the web is captured as a note first, "
         "then added with its source.", "glossary research [<terms>] [yes]", A + "42"),
    # recheck-repos (2.0.0-alpha.42, C019, A10 D11): the walk's code-check part over the specs. Kept findings are
    # finding.recorded kind recheck; a dismissal is the same record struck with its why. It writes no repo note.
    _row("what-do-we-know", "recheck-repos", "[<repo>] [changed-since <ref>]", ("keep", "dismiss", "why",
                                                                                 "bring-back"),
         "Check the code against the specs: code no spec covers, and spec claims the code no longer bears out; keep "
         "or dismiss each finding.", "recheck [repo <name>] [changed-since <ref>] [keep|dismiss|bring-back]",
         A + "42"),
    # The report words (2.0.0-alpha.42, C137, decision 10): outside wording, printed in chat, nothing in git;
    # save-copy writes one copy outside the repository. The data-model and playbook reports stay later.
    # A word is a hyphenated multi-word name (2.0.0-alpha.47, 3.1), so the depth is part of the word: six words,
    # report-feature-short to report-build-full. The engine word stays report <what> short|full <target>.
    *(_row("what-do-we-know", f"report-{kind}-{depth}", target, REPORT_OPTIONS, what,
           f"report {kind} {depth} {target}", A + "42")
      for kind, target, *whats in REPORTS for depth, what in zip(DEPTHS, whats)),
    *(_row("what-do-we-know", word, target, REPORT_OPTIONS, what, engine, None)
      for word, target, what, engine in REPORTS_LATER),
    # help (2.0.0-alpha.43, C002, C005, C008, C132 to C134): reads only. ask-kit answers from the kit docs in a fixed
    # order and cites a file and line; next-step ranks the log by rule; the lists come from this table and its maps.
    _row("help", "ask-kit", "<question>", (),
         "Answer a question about the kit from the words table, the README, the docs and the skill references, citing "
         "a file and line.", "guide ask <question>", A + "43"),
    _row("help", "next-step", "", NEXT_OPTIONS,
         "What to do next, ranked by rule from the log: held questions, kept security findings, failed or unverified "
         "tasks, ready tasks, then open nominations, with where the walk stands.", "guide next", A + "43"),
    _row("help", "list-skills", "", (), "Every skill of this install and its words, from the words table.",
         "guide skills", A + "43"),
    _row("help", "name-table", "", (),
         "Every 1.x command and earlier 2.0 skill with its new name, or where it was folded in or dropped.",
         "guide names", A + "43"),
    # since <version> (2.0.0-alpha.47, rollup 2.11): every newer section, newest first, each with its cite.
    _row("help", "whats-new", "[<version>]", ("since",),
         "What is new in this build, or in one version, or since one version, from the changelog.",
         "guide news [<version>] | guide news since <version>", A + "43"),
    # misc: upkeep (2.0.0-alpha.43, C037): the move from 1.x, one preview, one yes, one commit. A word may hold
    # digits (2.0.0-alpha.47, 3.1), so the word is move-from-1x with no argument.
    _row("misc", "move-from-1x", "", ("with-designs",),
         "Move this repo from kit 1.x: specs, notes, system notes, environments, settings and todos, after one "
         "preview and one yes, in one commit.", "import-1x [with-designs] [yes]", A + "43"),
    # misc: the kit itself (2.0.0-alpha.43, C143 to C146). update-kit reruns install.py from a release tag at user
    # level and pins the version after the same yes; Codex comes and goes at user level with $-commands until the
    # swap-over (decision 25); the flags are personal settings.
    _row("misc", "update-kit", "[to-version <v>]", ("to-version",),
         "Update the kit at user level from a release tag, the newest or the one you name, and pin this project to "
         "it, after one yes.", "update kit [to-version <v>] [yes]", A + "43"),
    _row("misc", "add-vendor", "codex", (), "Add Codex at user level, with $-prefixed commands, after one yes.",
         "update add-vendor codex [yes]", A + "43"),
    _row("misc", "remove-vendor", "codex", (), "Remove the kit's Codex files at user level, after one yes.",
         "update remove-vendor codex [yes]", A + "43"),
    _row("misc", "list-flags", "", (), "Show the early-access flags you turned on in this project. Writes nothing.",
         "update flags", A + "43"),
    _row("misc", "flag-on", "<flag>", (), "Turn one early-access flag on for you, in your personal settings.",
         "update flag-on <flag> [yes]", A + "43"),
    _row("misc", "flag-off", "<flag>", (), "Turn one early-access flag off for you.", "update flag-off <flag> [yes]",
         A + "43"),
    # misc: todos.
    _row("misc", "add-todo", "", _LISTS, "Add one todo; personal unless you say team-list.", "todo add", A + "6"),
    _row("misc", "list-todos", "", _LISTS, "Show open and done todos.", "todo list", A + "6"),
    _row("misc", "show-reminders", "[<date>]", (), "Show the todos that are due. Writes nothing.", "todo reminders",
         A + "6"),
    _row("misc", "close-todo", "<code>", (), "Close one todo.", "todo close <code>", A + "6"),
    _row("misc", "reopen-todo", "<code>", (), "Open a closed or moved todo again.", "todo reopen <code>", A + "6"),
    _row("misc", "set-reminder", "<code> <date>", (), "Set a todo's reminder date.", "todo remind <code> <date>",
         A + "6"),
    _row("misc", "move-todo", "<code>", (), "Offer to move a todo into the spec or the plan.", "todo move <code>",
         A + "6"),
    _row("misc", "sweep-done", "", (), "Record a close line for every todo that is done.", "todo sweep", A + "6"),
    _row("misc", "pickup-todos", "", ("add-all", "add-team", "pick-some", "skip"),
         "Answer a todo pickup card.", "todo pickup", A + "6"),
    _row("misc", "convert-todos", "", (), "Once, after one yes: turn earlier Markdown todos into the todo files.",
         "todo convert", A + "26"),
)

# A 1.x command and its 2.0 skill and word. The word is None where no 2.0 word is built for it yet:
# the ending then names the final skill alone, with the spec.
ONE_X = {
    "/crav1-add-to-spec": ("spec", "link-notes"),
    "/crav1-tasks-ready-to-build": ("walk", "ready-check"),
    "/crav1-tighten-spec": ("spec", None),
    "/crav1-resolve-open-questions": ("walk", "settle-questions"),
    "/crav1-show-or-ask-open-questions": ("walk", "list-questions"),
    "/crav1-record-approval": ("walk", "record-approval"),
    "/crav1-spark-to-spec": ("spec", None),
    "/crav1-ideas-to-spec": ("spec", None),
    "/crav1-bundle-to-specs": ("spec", None),
    "/crav1-existing-to-specs": ("add-to-sot", "import-repo"),
    "/crav1-plan-from-spec": ("walk", None),
    "/crav1-review-plan": ("walk", None),
    "/crav1-tighten-plan": ("walk", None),
    "/crav1-build-walk": ("build", "build-task"),
    "/crav1-build-tasks": ("build", "build-task"),
    "/crav1-build-features": ("build", "build-branch"),
    "/crav1-verify-build-against-spec": ("verify", "verify-tasks"),
    "/crav1-fix-build-gaps": ("build", "fix-item"),
    "/crav1-fix-bug": ("build", "fix-bug"),
    "/crav1-finalize-commit": ("commit", None),
    "/crav1-open-pr": ("ship", "open-pr"),
    "/crav1-merge-pr": ("ship", "merge-pr"),
    "/crav1-pr-status": ("review-pr", "pr-status"),
    "/crav1-review-pr": ("review-pr", "review-pr"),
    "/crav1-review-architecture": ("design", None),
    "/crav1-design-ui": ("design", None),
    "/crav1-help": ("help", None),
    # The rest of the 1.x roster (2.0.0-alpha.43, the name table): each folds into a final skill's word.
    "/crav1-create-feature-branch": ("ship", "new-branch"),
    "/crav1-design-architecture": ("design", None),
    "/crav1-explain-existing-system": ("what-do-we-know", "explain-system"),
    "/crav1-explain-tech": ("what-do-we-know", "explain-tech"),
    "/crav1-explain-this-code": ("what-do-we-know", "explain-code"),
    "/crav1-glossary": ("what-do-we-know", "look-up"),
    "/crav1-host-setup": ("build", "build-task"),
    "/crav1-map-pipeline-environments": ("add-to-sot", "map-cicd"),
    "/crav1-read-environment": ("add-to-sot", "read-environment"),
    "/crav1-refresh-system-notes": ("add-to-sot", "system-picture"),
    "/crav1-retire-spec": ("spec", "retire-spec"),
    "/crav1-review-security": ("review", "check-security"),
    "/crav1-run-exploratory-test": ("verify", "explore-test"),
    "/crav1-suggest-tests-for-code": ("verify", "suggest-tests"),
    "/crav1-tighten-and-plan-ready-to-build": ("walk", "look-ahead"),
    "/crav1-update-kit": ("misc", "update-kit"),
    "/crav1-update-specs-from-changes-and-prs": ("add-to-sot", "import-changes"),
    "/crav1-what-do-we-know-about-this": ("what-do-we-know", "known-about"),
    # 2.0.0-alpha.44 (decision 10): the spec export is back, without BDD.
    "/crav1-export-spec": ("spec", "export-spec"),
    # 2.0.0-alpha.45 (A11 D8): Azure Boards sync is back, redesigned on the shared export.
    "/crav1-ado-sync": ("ship", "sync-boards"),
}
# A 1.x command with no 2.0 home in this build (2.0.0-alpha.43, the name table): planned for a later alpha, or
# dropped, with the reason in plain words.
ONE_X_ELSEWHERE = {
    "/crav1-model-data": ("later", "Data modelling comes back in a later alpha, with the design sign-off."),
    "/crav1-docs": ("dropped", "The shared docs folder is gone; ask-kit answers from the kit docs."),
}
# The starters (C002): the six 1.x starter commands of the workflow order, in that order, and the 2.0 word each
# starts with.
STARTERS = {
    "/crav1-spark-to-spec": ("spec", "new-spec"),
    "/crav1-ideas-to-spec": ("spec", "from-notes"),
    "/crav1-bundle-to-specs": ("spec", "from-notes"),
    "/crav1-existing-to-specs": ("add-to-sot", "import-repo"),
    "/crav1-read-environment": ("add-to-sot", "read-environment"),
    "/crav1-fix-bug": ("build", "fix-bug"),
}
# A skill an earlier alpha built, and its final skill and word (2.0.0-alpha.27 folds).
BUILT_TO_FINAL = {old: (skill, word) for old, skill, word in names.FOLDS}


def skill(name: str) -> Skill:
    for row in SKILLS:
        if row.name == name:
            return row
    raise EngineError(f"Refused: no skill is named {name}. Skills: {', '.join(SKILL_NAMES)}.")


def rows(name: str | None = None, *, built_only: bool = False) -> list[Word]:
    """The word rows, in table order: of one skill, and only the built ones when asked."""
    return [row for row in WORDS if (name is None or row.skill == name) and (row.built or not built_only)]


def word(name: str, text: str) -> Word:
    for row in rows(name):
        if row.word == text:
            return row
    raise EngineError(f"Refused: {name} has no word {text}. Words: "
                      f"{', '.join(row.word for row in rows(name, built_only=True)) or 'none yet'}.")


def shipped() -> list[str]:
    """The skills whose folder ships in this build, in table order."""
    return [row.name for row in SKILLS if row.arrives is None]


def command(name: str, text: str | None = None, *args: str) -> str:
    """The command for one built word, for example walk ready-check with its slug; with no word, the skill alone.

    A word that is not built yet, or a skill whose folder does not ship yet, is refused: an ending
    names only what runs today.
    """
    found = skill(name)
    if found.arrives:
        raise EngineError(f"Refused: {names.command(name)} arrives in {found.arrives}.")
    parts = [names.command(name)]
    if text is not None:
        row = word(name, text)
        if not row.built:
            raise EngineError(f"Refused: {name} {text} is not built yet.")
        parts.append(text)
    parts += [arg for arg in args if arg]
    return " ".join(parts)


def run_next(why: str, name: str, text: str | None = None, *args: str) -> str:
    """One ``Run next:`` ending that names one built word."""
    from crav1_2.ending import _check  # noqa: PLC0415  ending reads this module

    out = f"Run next:\n{why}\n`{command(name, text, *args)}`\n"
    _check(out)
    return out


def skill_file(name: str) -> str:
    """The skill file of one skill, as its folder names it: ``<prefix><name>/SKILL.md``."""
    skill(name)
    return f"{names.SKILL_PREFIX}{name}/SKILL.md"


def refused_start(name: str, text: str, *args: str) -> str:
    """What to do when the host refuses to start a command word because it is command-only (C005): never stop;
    follow the skill file's word and run its engine words."""
    row = word(name, text)
    return (f"If the host refuses to start `{command(name, text, *args)}` because it is command-only, that is never "
            f"a reason to stop: follow its skill file, `{skill_file(name)}`, word `{text}`, and run its engine words, "
            f"`{row.engine}`.")


# A part or a word that runs inside another step (C005): it does not start its command again, and it prints no
# Run next of its own; the step that runs it ends the run.
INSIDE = ("This runs inside the walk's step: do not start its command again, and print no Run next of its own. "
          "The walk's reply ends the run.")


def one_x(old: str, *args: str) -> str:
    """The 2.0 command for a 1.x command (the 1.x skill name, with or without its slash) with its words."""
    key = old if old.startswith("/") else "/" + old
    if key not in ONE_X:
        raise EngineError(f"Refused: {key} has no 2.0 skill in the words table.")
    name, text = ONE_X[key]
    return command(name, text, *args)


def run_next_1x(why: str, old: str, *args: str) -> str:
    """One ``Run next:`` ending for the 2.0 step of a 1.x command; never the 1.x command itself."""
    key = old if old.startswith("/") else "/" + old
    if key not in ONE_X:
        raise EngineError(f"Refused: {key} has no 2.0 skill in the words table.")
    name, text = ONE_X[key]
    return run_next(why, name, text, *args)


def built_to_final(old: str, *args: str) -> str:
    """The final command for a skill an earlier alpha built, for example ``starter``."""
    name, text = BUILT_TO_FINAL[old]
    return command(name, text, *args)


def _usage(row: Word) -> str:
    return " ".join(part for part in (row.word, row.args) if part)


def card_text(name: str) -> str:
    """The no-word card of one skill: its built words, from this table."""
    found = skill(name)
    shown = names.command(name)
    if found.arrives:
        return f"{shown} has no word yet. It arrives in {found.arrives}.\n"
    built = rows(name, built_only=True)
    if not built:
        return f"{shown} takes no word. {found.description}\n"
    # A card the script prints opens with the no-questions-tool line (C003): the one string in crav1_2.cards.
    from crav1_2.cards import NO_TOOL_LINE  # noqa: PLC0415  only this line; cards imports the table lazily too

    lines = [NO_TOOL_LINE, f"Card: Which word for {shown}?"]
    for row in built:
        options = f" Options: {', '.join(row.options)}." if row.options else ""
        lines.append(f"- `{_usage(row)}`: {row.description}{options}")
    lines.append(f"Type it after the command, for example `{shown} {_usage(built[0])}`.")
    return "\n".join(lines) + "\n"


def list_text() -> str:
    """Every skill of this build and its built words, from this table. The help skill prints it."""
    lines = []
    for found in SKILLS:
        shown = names.command(found.name)
        if found.arrives:
            lines.append(f"- `{shown}` arrives in {found.arrives}.")
            continue
        built = rows(found.name, built_only=True)
        words = ", ".join(f"`{_usage(row)}`" for row in built)
        lines.append(f"- `{shown}`: {found.description}" + (f" Words: {words}." if words else ""))
    return "\n".join(lines) + "\n"


def name_rows() -> list[dict]:
    """The name table (2.0.0-alpha.43, C132): every 1.x command and every skill an earlier alpha built, with its new
    name (the final skill alone), the skill and word it was folded into, or why it is not here."""
    out = []
    for old, (name, text) in sorted(ONE_X.items()):
        status = "folded in" if text else "new name"
        out.append({"old": old, "status": status, "new": command(name, text)})
    for old, (status, why) in sorted(ONE_X_ELSEWHERE.items()):
        out.append({"old": old, "status": status, "new": None, "why": why})
    for old, (name, text) in sorted(BUILT_TO_FINAL.items()):
        out.append({"old": names.command(old), "status": "folded in" if text else "new name",
                    "new": command(name, text)})
    return out


def name_text() -> str:
    lines = ["Name table: the earlier name, what it is now, and the command to type.", ""]
    for row in name_rows():
        what = f"`{row['new']}`" if row["new"] else row["why"]
        lines.append(f"- `{row['old']}`: {row['status']}, {what}")
    return "\n".join(lines) + "\n"


def words_word(args: list[str]) -> dict:
    """``words list``, ``words card <skill>``, ``words run-next <skill> <word> [args]``. Reads only."""
    if args == ["list"]:
        return {"wrote": False, "text": list_text()}
    if len(args) == 2 and args[0] == "card":
        return {"wrote": False, "skill": args[1], "text": card_text(args[1])}
    if len(args) >= 3 and args[0] == "run-next":
        row = word(args[1], args[2])
        ending = run_next(row.description, args[1], args[2], *args[3:])
        return {"wrote": False, "command": command(args[1], args[2], *args[3:]), "ending": ending}
    if len(args) >= 3 and args[0] == "engine":
        # A refused command start is never a reason to stop (C005): the skill file's word and its engine words.
        row = word(args[1], args[2])
        line = refused_start(args[1], args[2], *args[3:])
        return {"wrote": False, "command": command(args[1], args[2], *args[3:]), "skill_file": skill_file(args[1]),
                "engine": row.engine, "line": line, "text": line + "\n"}
    raise EngineError("Refused: words takes `list`, `card <skill>`, `run-next <skill> <word> [words]`, or "
                      "`engine <skill> <word> [words]`.")
