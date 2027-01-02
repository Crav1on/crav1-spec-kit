"""Engine command line. Words only; the project is the working directory, or `repo <path>`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from crav1_2 import event_types, flows, parts, run_rules, schema, snapshot, stamp, words
from crav1_2.add_to_sot import add_to_sot, parse_invocation
from crav1_2.design import design_word
from crav1_2.ending import _check as check_ending
from crav1_2.link_to_spec import link_to_spec
from crav1_2.measure import measured
from crav1_2.ready_check import evaluate_chosen
from crav1_2.errors import EngineError
from crav1_2.events import load_jsonl
from crav1_2.host_read import host_word
from crav1_2.intake import resolve_source_file
from crav1_2.lines import one_x_lines_unchanged, owned_mark_lines
from crav1_2.mail_parse import mail_view
from crav1_2.names import PROJECT_DIR, SOT_DIR, SPECS_DIR, VIEWS_DIR
from crav1_2.paths import OLD_SETTINGS, REPOS_JSON, SETTINGS
from crav1_2.lint import lint_repo
from crav1_2.repo import (
    append_events,
    append_typed,
    init_repo,
    rebuild_views,
    record_session,
    require_init,
    show_state,
)
from crav1_2.scenarios import scenarios_command, spec_template
from crav1_2.spec_new import spec_word
from crav1_2.schema import validate_event
from crav1_2.show_sot import show_sot
from crav1_2.swap_preview import swap_preview
from crav1_2.todos import attach as attach_todos
from crav1_2.todos import TODO_STDIN, todo_command
from crav1_2 import hand_edits
from crav1_2.hand_edits import hand_edits_word, undo_event
from crav1_2.import_1x import import_word
from crav1_2.view_run import refresh as view_refresh
from crav1_2.view_run import view_word, views_on

WORDS = (
    "init",
    "stamp",
    "append",
    "log",
    "show-state",
    "rebuild-views",
    "lint",
    "check-lines",
    "session-open",
    "session-park",
    "session-end",
    "add-to-sot",
    "mail-messages",
    "show-sot",
    "link-to-spec",
    "scenarios",
    "spec-template",
    "todo",
    "ready-check",
    "ci-status",
    "pr-threads",
    "flow",
    "parts",
    "part-start",
    "part-finish",
    "part-reopen",
    "view",
    "hand-edits",
    "undo",
    "import-1x",
    "design",
    "starter",
    "source",
    "ip-list",
    "settings",
    "repos",
    "swap-preview",
    "swap-over",
    "task-add",
    "ship",
    "commit",
    "claim",
    "build",
    "verify",
    "review",
    "words",
    "env",
    "spec",
    "critique",
    "question",
    "plan",
    "nominate",
    "known",
    "glossary",
    "recheck",
    "report",
    "guide",
    "update",
    "export",
    "boards",
)
# Words that take `repo <name>` from the client repo record as the ship words do (2.0.0-alpha.23: claim, build;
# 2.0.0-alpha.24: verify, review; 2.0.0-alpha.28: commit; 2.0.0-alpha.33: critique, for a change in a client repo).
SHIP_LIKE = ("ship", "commit", "claim", "build", "verify", "review", "env", "critique", "nominate", "known",
             "glossary", "recheck", "report")
STARTER_WORDS = ("scan", "convert", "check", "apply")
SOURCE_WORDS = ("scan", "apply", "start", "include", "signal", "commit-created")
READY_WORDS = ("user",)
FLOW_WORDS = ("show", "check", "plan", "next")  # next: the walk runner (2.0.0-alpha.34)
TEXT_COMMANDS = ("flow", "parts", "part-start", "part-finish", "part-reopen")
# Words that do not look at a project print no engine-stamp line.
NO_STAMP_LINE = ("check-lines", "spec-template", "swap-preview", "swap-over", "words")
# Words that never rebuild views at the end: they do not look at a project's log, or they just wrote the views.
# show-sot and show-state only read (A10 D4, 2.0.0-alpha.27): with views on they still write nothing. known read
# (2.0.0-alpha.41) only reads too; glossary (2.0.0-alpha.42) writes only what its word says (a research note
# rebuilds the views itself, through add-to-sot); recheck writes only its findings, never a repo note; report
# writes nothing in git; export (2.0.0-alpha.44) appends no event and writes only its .md exports and outside files.
NO_REFRESH = ("check-lines", "spec-template", "stamp", "init", "view", "ip-list", "settings", "repos", "swap-preview",
              "words", "show-sot", "show-state", "known", "glossary", "recheck", "report", "guide", "update",
              "export", "swap-over")
# swap-over (2.0.0-alpha.46) moves the project folder away: a view refresh or a hand-edit scan after it would make
# the old folder again, so it does neither.
# Words that do not read hand edits first: no project log, or they answer the hand-edit card themselves.
NO_SCAN = ("check-lines", "spec-template", "stamp", "init", "hand-edits", "undo", "ip-list", "settings", "repos",
           "swap-preview", "swap-over", "words", "show-sot", "show-state", "known", "glossary", "report", "guide",
           "update")
# This run: the project, the `repo` word as typed, the command, and whether the stamp line was used.
_RUN: dict = {}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    _RUN.clear()
    stamp.reset()
    schema.reset_skipped()
    try:
        code = _main(argv)
        _refresh_views()
        return code
    except EngineError as exc:
        print(exc.message, file=sys.stderr)
        # A word that refreshed the stamp and then stopped still says so.
        line, wrote = _stamp_line()
        if line and wrote:
            print(line, file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"Refused: not a JSON object ({exc.msg}).", file=sys.stderr)
        return 2
    finally:
        # Unknown event types and fields in the log: one warning per run.
        warning = schema.skipped_warning()
        if warning:
            print(warning, file=sys.stderr)


def _main(argv: list[str]) -> int:
    # `--get <field>` prints one field of the answer, JSON or plain text, so nothing is piped (C005).
    field, argv = run_rules.take_get(argv)
    _RUN.update(get=field, words=" ".join([run_rules.engine_call("python"),
                                           *(f'"{arg}"' if " " in arg else arg for arg in argv)]))
    plain, argv = _take_plain(argv)
    if not argv or argv[0] in {"help"}:
        _usage()
        return 0 if argv and argv[0] == "help" else 2
    # `append <type> --field value ... --by <writer>` is the one word that takes named fields.
    typed_append = len(argv) >= 2 and argv[0] == "append" and not argv[1].startswith("-") and argv[1] != "repo"
    # The design word takes the user's own words as --text, --where, and --reword values (2.0.0-alpha.13).
    # starter convert --out and starter check --labels name a file (2.0.0-alpha.14).
    named = typed_append or argv[0] in ("design", "starter")
    if not named and any(arg.startswith("-") for arg in argv):
        print("Refused: options are words, not flags. " + _word_list(), file=sys.stderr)
        return 2
    command = argv[0]
    if command not in WORDS:
        print("Refused: unknown command. " + _word_list(), file=sys.stderr)
        return 2
    if command == "check-lines":
        return _check_lines(argv[1:], plain=plain)
    if command in SHIP_LIKE:
        args, repo, repo_word = _ship_repo(argv[1:])
    else:
        args, repo = _take_repo(argv[1:])
        repo_word = argv[-1] if len(argv) >= 3 and argv[-2] == "repo" else None
    # known reads only (2.0.0-alpha.41); with yes it writes (a live read's marks), so it then scans hand edits and
    # refreshes the views as every writer does.
    run_as = "known yes" if command == "known" and "yes" in args else command
    _RUN.update(repo=repo, command=run_as, repo_word=repo_word)
    _scan_hand_edits(repo)
    if command == "stamp":
        _emit(stamp.stamp_word(repo, args, _RUN["repo_word"]), plain=plain)
        return 0
    if command == "swap-preview":
        # Read-only: no hand-edit scan, no stamp line, no view refresh (2.0.0-alpha.21).
        _emit(swap_preview(repo, args), plain=plain)
        return 0
    if command == "swap-over":
        # The rehearsal (2.0.0-alpha.46): apply and rollback refuse outside a scratch copy in this release.
        from crav1_2.swap_over import swap_over_word  # noqa: PLC0415  loaded only for this word

        _emit(swap_over_word(repo, args), plain=plain)
        return 0
    if command == "words":
        # The words table (2.0.0-alpha.27): read-only, no project needed.
        from crav1_2.words import words_word  # noqa: PLC0415  loaded only for this word

        _emit(words_word(args), plain=plain)
        return 0
    if command == "init":
        if args:
            raise EngineError("Refused: init takes no other words.")
        _emit(init_repo(repo), plain=plain)
        return 0
    if command == "append":
        if args:
            kind, data, by, event_id = _typed_fields(args)
            _emit(append_typed(repo, kind, _design_topic(repo, kind, data), by, event_id), plain=plain)
            return 0
        events = _stdin_events()
        for event in events:
            if event["type"] in event_types.ENGINE_WORD_ONLY:
                raise EngineError(f"Refused: {event['type']} is written by its own engine word: "
                                  f"{event_types.ENGINE_WORDS[event['type']]}.")
        _emit(append_events(repo, events), plain=plain)
        return 0
    if command == "log":
        if args:
            raise EngineError("Refused: log takes no other words.")
        require_init(repo)
        _write_text(snapshot.log_text(repo))
        return 0
    if command == "show-state":
        if args:
            raise EngineError("Refused: show-state takes no other words.")
        _emit(show_state(repo), plain=plain)
        return 0
    if command == "rebuild-views":
        if args:
            raise EngineError("Refused: rebuild-views takes no other words.")
        _emit(rebuild_views(repo), plain=plain)
        return 0
    if command == "view":
        if args:
            raise EngineError("Refused: view takes no other words.")
        _emit(view_word(repo, hold=_RUN.get("hold"), force=_RUN.get("force")), plain=plain)
        return 0
    if command == "hand-edits":
        _emit(hand_edits_word(repo, args), plain=plain)
        return 0
    if command == "import-1x":
        _emit(import_word(repo, args), plain=plain)
        return 0
    if command == "design":
        payload = _object_stdin("design decide") if args and args[0] == "decide" else None
        if args and args[0] == "ui-design" and "screens" in args:
            # The screens described in chat (2.0.0-alpha.40, a trial word), as JSON on stdin.
            payload = _optional_stdin("design ui-design")
        _write_text(design_word(repo, args, payload))
        return 0
    if command == "starter":
        result = _starter(repo, args)
        _emit(result, plain=plain)
        # starter check exits 1 when it found a problem, as check-lines does (2.0.0-alpha.20).
        return 1 if args and args[0] == "check" and result.get("ok") is False else 0
    if command == "source":
        _emit(_source(repo, args), plain=plain)
        return 0
    if command == "ip-list":
        from crav1_2.ip_list import ip_list_word  # noqa: PLC0415  loaded only for this word

        _emit(ip_list_word(repo, args), plain=plain)
        return 0
    if command == "settings":
        from crav1_2.settings import settings_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.26)

        _emit(settings_word(repo, args), plain=plain)
        return 0
    if command == "repos":
        from crav1_2.repos import repos_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.19)

        _emit(repos_word(repo, args), plain=plain)
        return 0
    if command == "ship":
        from crav1_2.ship_git import ship_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.22)

        _emit(ship_word(repo, args), plain=plain)
        return 0
    if command == "commit":
        from crav1_2.ship_git import commit_command  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.28)

        _emit(commit_command(repo, args), plain=plain)
        return 0
    if command == "claim":
        from crav1_2.claims import claim_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.23)

        _emit(claim_word(repo, args), plain=plain)
        return 0
    if command == "build":
        from crav1_2.build_plan import build_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.23)

        result = build_word(repo, args)
        _emit(result, plain=plain)
        # build handover check exits 1 when the block has a problem, as check-lines does.
        return 1 if result.get("ok") is False else 0
    if command == "verify":
        from crav1_2.verify import verify_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.24)

        _emit(verify_word(repo, args), plain=plain)
        return 0
    if command == "review":
        from crav1_2.review import review_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.24)

        _emit(review_word(repo, args), plain=plain)
        return 0
    if command == "critique":
        # The review skill's engine word (2.0.0-alpha.33); `review` stays the pull request review. Only record (the
        # agent's JSON answer) and keep-review (the review text) read stdin.
        from crav1_2.critique import critique_word  # noqa: PLC0415  loaded only for this word

        reads = bool(args) and args[0] in ("record", "keep-review")
        _emit(critique_word(repo, args, _optional_stdin(f"critique {args[0]}") if reads else None), plain=plain)
        return 0
    if command == "question":
        # The open-questions words (2.0.0-alpha.35); only settle ... answer reads one JSON object on stdin.
        from crav1_2.question_words import question_word  # noqa: PLC0415  loaded only for this word

        words = [word for word in args if word != "yes"]
        reads = bool(args) and args[0] == "settle" and bool(words) and words[-1] == "answer"
        if bool(args) and args[0] == "reply":
            # draft-reply takes its answers as an optional JSON object.
            _emit(question_word(repo, args, _optional_stdin("question reply")), plain=plain)
            return 0
        _emit(question_word(repo, args, _object_stdin("question settle answer") if reads else None), plain=plain)
        return 0
    if command == "env":
        from crav1_2.env import env_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.30)

        _emit(env_word(repo, args), plain=plain)
        return 0
    if command == "plan":
        from crav1_2.plan import plan_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.36)

        reads = bool(args) and args[0] == "write"
        _emit(plan_word(repo, args, _optional_stdin("plan") if reads else None), plain=plain)
        return 0
    if command == "nominate":
        from crav1_2.nominate import nominate_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.37)

        _emit(nominate_word(repo, args), plain=plain)
        return 0
    if command == "known":
        # One shared read of what is known (2.0.0-alpha.41): every area, each hit with its source.
        from crav1_2.known import known_word  # noqa: PLC0415  loaded only for this word

        # keep-note reads the explanation as {"text": ...} on stdin; read never waits on stdin.
        payload = _optional_stdin("known keep-note") if args and args[0] == "keep-note" else None
        _emit(known_word(repo, args, payload), plain=plain)
        return 0
    if command == "update":
        # The kit upkeep words (2.0.0-alpha.43): update kit, the vendors and the flags; each writes only after yes.
        from crav1_2.update import update_word  # noqa: PLC0415  loaded only for this word

        _emit(update_word(repo, args), plain=plain)
        return 0
    if command == "guide":
        # The help words (2.0.0-alpha.43): ask, skills, names, news and next; every one reads only.
        from crav1_2.help_ask import guide_word  # noqa: PLC0415  loaded only for this word

        _emit(guide_word(repo, args), plain=plain)
        return 0
    if command == "glossary":
        # The glossary words (2.0.0-alpha.42): look-up reads (as-file writes only the working copy); research reads
        # the meanings found as {"meanings": [...]} on stdin.
        from crav1_2.glossary import glossary_word  # noqa: PLC0415  loaded only for this word

        payload = _optional_stdin("glossary research") if args and args[0] == "research" else None
        _emit(glossary_word(repo, args, payload), plain=plain)
        return 0
    if command == "recheck":
        # The repos against the specs (2.0.0-alpha.42): numbered findings; keep and dismiss record them after yes.
        from crav1_2.recheck import recheck_word  # noqa: PLC0415  loaded only for this word

        _emit(recheck_word(repo, args), plain=plain)
        return 0
    if command == "report":
        # The report words (2.0.0-alpha.42): outside wording, printed in chat; nothing is written in git.
        from crav1_2.reports import report_word  # noqa: PLC0415  loaded only for this word

        _emit(report_word(repo, args), plain=plain)
        return 0
    if command == "export":
        # The shared export (2.0.0-alpha.44): .md in git only in a design topic's exports folder, .pdf and .docx in
        # the Downloads folder, a closing note with a link for each file. No event.
        from crav1_2.export import export_word  # noqa: PLC0415  loaded only for this word

        _emit(export_word(repo, args), plain=plain)
        return 0
    if command == "boards":
        # Azure Boards sync (2.0.0-alpha.45, C119 to C123): where work items go and the suggested features, read
        # only; the push after one yes; the board's changes back as one note.
        from crav1_2.boards import boards_word  # noqa: PLC0415  loaded only for this word

        _emit(boards_word(repo, args), plain=plain)
        return 0
    if command == "task-add":
        from crav1_2.task_add import task_add_word  # noqa: PLC0415  loaded only for this word (2.0.0-alpha.22)

        _emit(task_add_word(repo, args), plain=plain)
        return 0
    if command == "undo":
        if len(args) != 1:
            raise EngineError("Refused: undo takes one event id, as the hand-edit notice shows.")
        _emit(undo_event(repo, args[0]), plain=plain)
        return 0
    if command == "lint":
        if args:
            raise EngineError("Refused: lint takes no other words.")
        findings = lint_repo(repo)
        text = "".join(
            f"- {row.get('spec') + ' ' if row.get('spec') else ''}"
            f"{'line ' + str(row['line']) + ': ' if row.get('line') else ''}{row.get('message', '')} ({row.get('code', '')})\n"
            for row in findings
        ) or "No findings.\n"
        _emit({"ok": not findings, "findings": findings, "text": text}, plain=plain)
        return 1 if findings else 0
    if command == "add-to-sot":
        if args and args[0] == "pick-word":
            # The word pick (2.0.0-alpha.29): reads only.
            from crav1_2.add_to_sot import pick_word_command  # noqa: PLC0415

            _emit(pick_word_command(repo, args[1:], _optional_stdin("add-to-sot pick-word")), plain=plain)
            return 0
        if args and args[0] == "import-file":
            # An edited export comes back through capture (2.0.0-alpha.44): one from-document note, a flat
            # redacted text copy, never the binary; link-notes is offered, no spec is edited.
            from crav1_2.import_file import import_file  # noqa: PLC0415

            payload = import_file(repo, args[1:])
            _emit(_with_todos(repo, _compact_add(payload)), plain=plain)
            return 0
        if args and args[0] == "system-picture":
            # The system picture (2.0.0-alpha.29): one page under the system notes, and one note pointing at it.
            from crav1_2.system_notes import system_picture  # noqa: PLC0415

            payload = system_picture(repo, args, _object_stdin("add-to-sot system-picture"))
            _emit(_with_todos(repo, payload if "verbose" in args else _compact_add(payload)), plain=plain)
            return 0
        if "from-pr" in args:
            # One pull request, read-only on the host (2.0.0-alpha.29); the JSON object is optional.
            from crav1_2.pr_capture import from_pr  # noqa: PLC0415

            payload = from_pr(repo, args, _optional_stdin("add-to-sot from-pr"))
            _emit(_with_todos(repo, payload if "verbose" in args else _compact_add(payload)), plain=plain)
            return 0
        inv = parse_invocation(args)
        # With no word the input may be a file or a URL alone, so the JSON object is optional (2.0.0-alpha.29).
        picking = not inv.has_source() and not inv.card
        payload = add_to_sot(repo, args, _optional_stdin("add-to-sot") if picking else _object_stdin("add-to-sot"))
        if "verbose" not in args:
            payload = _compact_add(payload)
        _emit(_with_todos(repo, payload), plain=plain)
        return 0
    if command == "mail-messages":
        _emit(_mail_messages(args, repo), plain=plain)
        return 0
    if command == "show-sot":
        _emit(show_sot(repo, args), plain=plain)
        return 0
    if command == "link-to-spec":
        # model_use is counted again once reminders and the todo card are under the ending.
        _emit(measured(_with_todos(repo, link_to_spec(repo, args, _object_stdin("link-to-spec")))), plain=plain)
        return 0
    if command == "todo":
        # Only these words read stdin. The others never wait on it, so a
        # session-start `todo reminders` cannot hang on an open stdin.
        reads = bool(args) and args[0] in TODO_STDIN
        _emit(todo_command(repo, args, _optional_stdin("todo") if reads else {}), plain=plain)
        return 0
    if command == "spec-template":
        if args:
            raise EngineError("Refused: spec-template takes no other words.")
        _emit({"wrote": False, "text": spec_template()}, plain=plain)
        return 0
    if command == "spec":
        # new-spec reads its JSON object on stdin (2.0.0-alpha.31).
        _emit(spec_word(repo, args, _optional_stdin("spec")), plain=plain)
        return 0
    if command == "scenarios":
        _emit(_with_todos(repo, scenarios_command(repo, args, _optional_stdin("scenarios"))), plain=plain)
        return 0
    if command == "ready-check":
        return _ready_check(args, repo, plain)
    if command in ("ci-status", "pr-threads"):
        # Read-only. A host that cannot be read is a result, not a failure: exit 0.
        _emit(host_word(repo, command, args), plain=plain)
        return 0
    if command in TEXT_COMMANDS:
        return _flow_commands(command, args, repo)
    status ={"session-open": "open", "session-park": "parked", "session-end": "ended"}[command]
    if len(args) != 1:
        raise EngineError(f"Refused: {command} takes a session id.")
    _emit(record_session(repo, args[0], status), plain=plain)
    return 0


def _scan_hand_edits(repo: Path) -> None:
    """At the start of every engine command: pick up hand edits in generated views (events file Q7).

    Clear edits are recorded by hand with a one-line undo notice; unclear ones
    put one card under the reply and keep their files as they are.
    """
    if _RUN.get("command") in NO_SCAN or not views_on(repo):
        return
    try:
        found = hand_edits.scan(repo)
        notices = hand_edits.record_clear(repo, found)
    except (EngineError, OSError, ValueError) as exc:
        message = getattr(exc, "message", None) or str(exc)
        print(f"Hand edits not read: {message}", file=sys.stderr)
        return
    hold = hand_edits.files_with_unclear(found)
    _RUN["hold"] = hold
    _RUN["force"] = set(found["files"]) - hold
    card = hand_edits.card(found)
    if notices or card:
        _RUN["hand"] = {"notices": notices, "card": card}


def _hand_text() -> str:
    hand = _RUN.get("hand") or {}
    parts = list(hand.get("notices") or [])
    if hand.get("card"):
        parts.append(hand["card"]["text"].rstrip("\n"))
    return "\n".join(parts)


def _refresh_views() -> None:
    """Every engine command ends by rebuilding the generated views that no longer match the log.

    Only once views are on (``view`` has run). A view problem never fails the command it follows.
    """
    repo = _RUN.get("repo")
    if repo is None or _RUN.get("command") in NO_REFRESH:
        return
    try:
        view_refresh(repo, hold=_RUN.get("hold"), force=_RUN.get("force"))
    except (EngineError, OSError, ValueError) as exc:
        message = getattr(exc, "message", None) or str(exc)
        print(f"Views not rebuilt: {message}", file=sys.stderr)


def _ready_check(args: list[str], repo: Path, plain: bool) -> int:
    """`ready-check <slug> [user <name>]`. Read-only, from the event log only (2.0.0-alpha.34)."""
    words = list(args)
    user = None
    if "user" in words:
        at = words.index("user")
        if at + 1 >= len(words):
            raise EngineError("Refused: user takes a name, as in `user person A`.")
        user = words[at + 1]
        del words[at:at + 2]
    if len(words) > 1 and not all(word.startswith("@") for word in words):
        raise EngineError("Refused: ready-check takes one slug, then optional words: " + ", ".join(READY_WORDS) + ".")
    # No slug (C068): the @-mentioned spec, else the latest edited one; several that fit are asked about.
    _emit(evaluate_chosen(repo, words, user), plain=plain)
    return 0


def _mail_messages(args: list[str], repo: Path) -> dict:
    """`mail-messages <file>`. Read-only: the mail split for the source extractor."""
    if len(args) != 1:
        raise EngineError("Refused: mail-messages takes one mail file, as in `mail-messages inbox/thread.eml`.")
    path = resolve_source_file(repo, args[0])
    result = mail_view(path.read_bytes(), args[0])
    ending = (
        "Run next:\n"
        "Give `messages` to the source extractor, then capture the mail with its passages:\n"
        f"`{words.command('add-to-sot', 'from-mail', args[0])}`\n"
    )
    check_ending(ending)
    result["ending"] = ending
    return result


def _flow_commands(command: str, args: list[str], repo: Path) -> int:
    """flow show|check|plan, parts, part-finish, part-reopen. They print text; `plain` changes nothing."""
    if command == "parts":
        if len(args) != 1:
            raise EngineError("Refused: parts takes one slug, as in `parts <slug>`.")
        _write_text(parts.parts_view(repo, args[0])["text"])
        return 0
    if command == "part-start":
        if len(args) != 3:
            raise EngineError("Refused: part-start takes the flow, the slug, and the part, as in "
                              "`part-start tighten-and-plan <slug> tighten-constraints`.")
        _write_text(parts.part_start(repo, args[0], args[1], args[2])["text"])
        return 0
    if command == "part-finish":
        handover = None
        if len(args) == 5 and args[3] == "handover-file":
            handover = parts.read_handover(args[4])
            args = args[:3]
        if len(args) != 3:
            raise EngineError("Refused: part-finish takes the flow, the slug, and the part, then optional "
                              "`handover-file <path>`, as in `part-finish tighten-and-plan <slug> "
                              "tighten-constraints handover-file handover.md`.")
        _write_text(parts.part_finish(repo, args[0], args[1], args[2], handover)["text"])
        return 0
    if command == "part-reopen":
        if len(args) < 3:
            raise EngineError("Refused: part-reopen takes the flow, the slug, the part, and what the finding "
                              "touched or `because <reason>`.")
        _write_text(parts.part_reopen(repo, args[0], args[1], args[2:])["text"])
        return 0
    if not args or args[0] not in FLOW_WORDS:
        raise EngineError("Refused: flow takes show, check, plan, or next. Words: " + ", ".join(FLOW_WORDS) + ".")
    word, rest = args[0], args[1:]
    if word == "next":
        from crav1_2.walk_runner import next_word  # noqa: PLC0415

        _write_text(next_word(repo, rest)["text"])
        return 0
    if word == "show":
        if len(rest) != 1:
            raise EngineError("Refused: flow show takes one flow name. Flows: " + ", ".join(flows.flow_names()) + ".")
        flow = flows.load_clean(rest[0], repo)
        text = flows.show_text(flow) + "\n" + _flow_show_ending()
        _write_text(text)
        return 0
    if word == "check":
        if len(rest) != 1:
            raise EngineError("Refused: flow check takes one flow name or one flow file path.")
        flow, problems = flows.load(rest[0], repo)
        text = flows.check_report(rest[0], flow, problems) + "\n" + _flow_check_ending(rest[0], problems)
        _write_text(text)
        return 1 if problems else 0
    if len(rest) < 2:
        raise EngineError("Refused: flow plan takes the flow and the slug, then optional "
                          "`finding <part> <what>` or `changed <input> ...`.")
    finding, changed = _plan_words(rest[2:])
    _write_text(parts.plan(repo, rest[0], rest[1], finding, changed)["text"])
    return 0


def _plan_words(words: list[str]) -> tuple[list[str] | None, list[str] | None]:
    finding = None
    changed = None
    current = None
    for word in words:
        if word in ("finding", "changed"):
            if (word == "finding" and finding is not None) or (word == "changed" and changed is not None):
                raise EngineError(f"Refused: say {word} once.")
            current = word
            if word == "finding":
                finding = []
            else:
                changed = []
            continue
        if current is None:
            raise EngineError("Refused: after the slug, say `finding <part> <what>` or `changed <input> ...`.")
        (finding if current == "finding" else changed).append(word)
    return finding, changed


def _flow_show_ending() -> str:
    text = f"Run next:\nSee what would rerun on one slice:\n`{words.command('walk', 'look-ahead', '<slug>')}`\n"
    check_ending(text)
    return text


def _flow_check_ending(name: str, problems: list[str]) -> str:
    if problems:
        text = f"Run next:\nFix the flow file, then check it again:\n`{words.command('walk', 'look-ahead', 'check', name)}`\n"
    else:
        text = "Run next: nothing needed; the flow has no problems.\n"
    check_ending(text)
    return text


def _check_lines(args: list[str], plain: bool = False) -> int:
    if len(args) != 2:
        raise EngineError("Refused: check-lines takes the before file and the after file.")
    before = Path(args[0]).read_text(encoding="utf-8")
    after = Path(args[1]).read_text(encoding="utf-8")
    unchanged = one_x_lines_unchanged(before, after)
    marks = owned_mark_lines(after)
    ok = unchanged and not marks
    _emit({"ok": ok, "unchanged": unchanged, "marks": marks}, plain=plain)
    return 0 if ok else 1


def _starter(repo: Path, args: list[str]) -> dict:
    """The starter words (2.0.0-alpha.14). scan, convert and check write nothing into the repo."""
    word = args[0] if args else None
    if word not in STARTER_WORDS:
        raise EngineError("Refused: starter takes a word. Words: " + ", ".join(STARTER_WORDS) + ".")
    rest = args[1:]
    if word == "apply":
        from crav1_2.starter_apply import apply_word  # noqa: PLC0415

        payload = None if rest[:2] == ["yes", "from"] else _object_stdin("starter apply")
        return apply_word(repo, rest, payload)
    if word == "scan":
        from crav1_2.starter_scan import scan  # noqa: PLC0415  loaded only for this word

        return scan(repo, rest)
    if word == "convert":
        from crav1_2.starter_convert import convert  # noqa: PLC0415

        out = None
        if len(rest) == 3 and rest[1] == "--out":
            out = rest[2]
        elif len(rest) != 1 or rest[0].startswith("-"):
            raise EngineError("Refused: starter convert <file> [--out <temp file>].")
        return convert(repo, rest[0], out)
    from crav1_2.starter_check import check, labels_file  # noqa: PLC0415

    if rest and rest[0] == "--labels" and len(rest) == 3:
        return check(repo, {"labels": [{"diagram": rest[2], "labels": labels_file(rest[1])}]})
    if rest and rest[0] == "--svg" and len(rest) == 2:
        return check(repo, {"svg": [rest[1]]})
    if rest and rest[0] == "--docx" and len(rest) == 3:
        return check(repo, {"docx": [{"source": rest[1], "converted": rest[2]}]})
    if rest:
        raise EngineError("Refused: starter check reads JSON from stdin, or takes --labels FILE DIAGRAM, "
                          "--svg FILE or --docx DOCX MD.")
    return check(repo, _object_stdin("starter check"))


def _source(repo: Path, args: list[str]) -> dict:
    """The source-change words (2.0.0-alpha.15). They ask nothing; scan writes nothing."""
    word = args[0] if args else None
    if word not in SOURCE_WORDS:
        raise EngineError("Refused: source takes a word. Words: " + ", ".join(SOURCE_WORDS) + ".")
    rest = args[1:]
    from crav1_2 import source_apply  # noqa: PLC0415  loaded only for this word
    from crav1_2.source_scan import scan  # noqa: PLC0415

    if word == "scan":
        if rest:
            raise EngineError("Refused: source scan takes no other words.")
        return scan(repo)
    if word == "apply":
        return source_apply.apply_word(repo, rest, _optional_stdin("source apply"))
    if word == "start":
        return source_apply.start_word(repo, rest)
    if word == "include":
        return source_apply.include_word(repo, rest)
    if word == "signal":
        return source_apply.signal_word(repo, rest)
    return source_apply.commit_created_word(repo, rest)


def _object_stdin(command: str) -> dict:
    if sys.stdin.isatty():
        raise EngineError(f"Refused: {command} reads JSON from stdin.")
    text = sys.stdin.read()
    if not text.strip():
        raise EngineError(f"Refused: {command} reads JSON from stdin.")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise EngineError(f"Refused: not a JSON object ({exc.msg}).") from exc
    if not isinstance(raw, dict):
        raise EngineError(f"Refused: {command} reads one JSON object.")
    return raw


def _with_todos(repo: Path, payload: dict) -> dict:
    """Reminders and one batched todo pickup question under the ending. Read-only."""
    candidates = payload.pop("todo_candidates", None)
    try:
        return attach_todos(repo, payload, candidates)
    except (EngineError, OSError, ValueError, TypeError):
        # A todo problem never breaks the run it is attached to.
        return payload


def _optional_stdin(command: str) -> dict:
    """One JSON object on stdin, or nothing (an empty object)."""
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    text = sys.stdin.read()
    if not text.strip():
        return {}
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise EngineError(f"Refused: not a JSON object ({exc.msg}).") from exc
    if not isinstance(raw, dict):
        raise EngineError(f"Refused: {command} reads one JSON object.")
    return raw


def _stdin_events() -> list[dict]:
    if sys.stdin.isatty():
        raise EngineError("Refused: append reads JSON from stdin.")
    text = sys.stdin.read()
    stripped = text.strip()
    if not stripped:
        raise EngineError("Refused: append reads JSON from stdin.")
    try:
        raw = json.loads(stripped)
    except json.JSONDecodeError:
        raw = None
    if isinstance(raw, dict):
        return [validate_event(raw)]
    if isinstance(raw, list):
        raise EngineError("Refused: append one JSON object per line, not a JSON array.")
    return load_jsonl(text if text.endswith("\n") else text + "\n", strict=True)


def _typed_fields(args: list[str]) -> tuple[str, dict, str, str | None]:
    """`<type> --field value ... --by <writer> [--id <event id>]` into the type, data, writer, and id.

    Dashes in a field name read as underscores (`--after-tasks`). A list field
    takes commas or the flag again; `--replaced-by none` is null; a number
    field takes digits.
    """
    kind, rest = args[0], args[1:]
    if kind not in event_types.TYPES and kind not in schema.DATA_KEYS:
        raise EngineError(f"Refused: unknown event type {kind}. Types: {', '.join(sorted(schema.DATA_KEYS))}.")
    if kind in event_types.ENGINE_WORD_ONLY:
        raise EngineError(f"Refused: {kind} is written by its own engine word: {event_types.ENGINE_WORDS[kind]}.")
    if kind not in event_types.TYPES:
        raise EngineError(f"Refused: {kind} is written by its own engine word; append it as JSON on stdin.")
    data: dict = {}
    by = None
    event_id = None
    fields = event_types.KEYS[kind]
    index = 0
    while index < len(rest):
        flag = rest[index]
        if not flag.startswith("--") or index + 1 >= len(rest):
            raise EngineError(f"Refused: write fields as --name value pairs, as in `append {kind} --by walk`.")
        value = rest[index + 1]
        index += 2
        name = flag[2:].replace("-", "_")
        if name == "by":
            by = value
            continue
        if name == "id":
            event_id = value
            continue
        if name not in fields:
            raise EngineError(f"Refused: {kind} has no field --{flag[2:]}. Fields: {', '.join(fields)}.")
        shape = event_types.shape_of(kind, name) or ""
        if shape.startswith(event_types.LIST_SHAPES):
            items = [item.strip() for item in value.split(",") if item.strip()]
            data.setdefault(name, []).extend(items)
        elif shape in ("number", "count"):
            if not value.isdigit():
                raise EngineError(f"Refused: --{flag[2:]} takes a number.")
            data[name] = int(value)
        elif shape == "task-or-null" and value == "none":
            data[name] = None
        else:
            if name in data:
                raise EngineError(f"Refused: say --{flag[2:]} once.")
            data[name] = value
    if by is None:
        raise EngineError(f"Refused: append needs --by <writer>: {schema.WRITER_TEXT}.")
    return kind, data, by, event_id


def _design_topic(repo: Path, kind: str, data: dict) -> dict:
    """``--design sample-topic``: a topic slug stands for its design id (2.0.0-alpha.13)."""
    from crav1_2.design import resolve
    from crav1_2.ids import is_id

    value = data.get("design")
    if event_types.shape_of(kind, "design") != "id:design" or not isinstance(value, str) or is_id(value):
        return data
    require_init(repo)
    design = resolve(show_state(repo), value)
    if design is None:
        raise EngineError(f"Refused: there is no design topic {value}. Open it first: design open {value} --text ...")
    return {**data, "design": design}


def _take_repo(args: list[str]) -> tuple[list[str], Path]:
    if len(args) >= 2 and args[-2] == "repo":
        return args[:-2], Path(args[-1])
    if "repo" in args:
        raise EngineError("Refused: repo <path> comes last.")
    return args, Path.cwd()


def _ship_repo(args: list[str]) -> tuple[list[str], Path, str | None]:
    """``ship`` words: ``repo <name>`` names a client repo from the client repo record; ``repo <path>`` last is the project.

    Said twice, the last is the project path and the other the name. Said once at the end, it is a name when
    the project here lists that name, else the project path, as for every other word (2.0.0-alpha.22).
    """
    count = args.count("repo")
    if count >= 2 and len(args) >= 2 and args[-2] == "repo":
        return args[:-2], Path(args[-1]), args[-1]
    if count == 1 and len(args) >= 2 and args[-2] == "repo":
        from crav1_2.repos import read as read_repos  # noqa: PLC0415

        try:
            named = {item["repo"] for item in read_repos(Path.cwd())}
        except EngineError:
            named = set()
        if args[-1] not in named:
            return args[:-2], Path(args[-1]), args[-1]
    return args, Path.cwd(), None


def _stamp_line() -> tuple[str | None, bool]:
    """The one engine-stamp line for this run, and whether this run wrote the stamp.

    Writers refresh (the write funnel did it; say so). A run that wrote
    nothing warns once with the exact `stamp yes` command.
    """
    if _RUN.get("stamped") or _RUN.get("repo") is None or _RUN.get("command") in NO_STAMP_LINE:
        return None, False
    _RUN["stamped"] = True
    repo = _RUN["repo"]
    note = stamp.take(repo)
    if note:
        return stamp.note_line(note), note["kind"] == "refreshed"
    if _RUN.get("command") == "stamp":
        return None, False
    return stamp.reader_line(repo, _RUN.get("repo_word")), False


def _with_stamp(payload: dict) -> dict:
    hand = _hand_text()
    if hand:
        payload = dict(payload)
        payload["hand_edits"] = hand
        for key in ("ending", "text"):
            if isinstance(payload.get(key), str) and payload[key].strip():
                payload[key] = payload[key].rstrip("\n") + "\n\n" + hand + "\n"
                break
        else:
            payload["text"] = hand + "\n"
    line, wrote = _stamp_line()
    if not line:
        return payload
    out = dict(payload)
    out["engine_stamp"] = line
    if wrote and isinstance(out.get("wrote"), list) and stamp.STAMP not in out["wrote"]:
        out["wrote"] = [*out["wrote"], stamp.STAMP]
    ending = out.get("ending")
    if isinstance(ending, str) and ending.strip():
        out["ending"] = ending.rstrip("\n") + "\n\n" + line + "\n"
    if "model_use" in out:
        out = measured(out)
    return out


def _write_text(text: str) -> None:
    hand = _hand_text()
    if hand:
        text = text.rstrip("\n") + "\n\n" + hand + "\n"
    line, _wrote = _stamp_line()
    if line:
        text = text.rstrip("\n") + "\n\n" + line + "\n"
    sys.stdout.write(_shown_text(None, text))


def _shown_text(payload: dict | None, text: str) -> str:
    """Plain output as printed (C005): ``--get <field>`` prints that one field (``--get text`` all of the text), and
    without it long output is cut and says how to see the rest."""
    field = _RUN.get("get")
    if field == "text":
        return text
    if field:
        return run_rules.pick_output(field, payload, text)
    return run_rules.cap(text, _RUN.get("words"))


def _no_tool_line(payload: dict) -> dict:
    """The card in the JSON ``card_text`` opens with ``cards.NO_TOOL_LINE`` too, as in plain output (C003)."""
    card = payload.get("card_text")
    if not (isinstance(card, str) and card.strip()):
        return payload
    from crav1_2.cards import for_print  # noqa: PLC0415

    return {**payload, "card_text": for_print(card)}


def _emit(payload: dict, plain: bool = False) -> None:
    payload = _with_stamp(_no_tool_line(payload))
    if plain:
        sys.stdout.write(_shown_text(payload, _plain_text(payload)))
        return
    if _RUN.get("get"):
        # One field of the JSON answer; a field the answer lacks is looked up in its plain text.
        sys.stdout.write(run_rules.pick_output(_RUN["get"], payload, _plain_text(payload)))
        return
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def _take_plain(argv: list[str]) -> tuple[bool, list[str]]:
    """`plain` is a word. It is not a dashed flag, and it is not a repo path.

    `review plain` (2.0.0-alpha.28, the posted-text check) keeps its first `plain`: there it is the sub-word.
    """
    kept = []
    plain = False
    skip_next = False
    if argv[:2] == ["review", "plain"]:
        kept, argv = argv[:2], argv[2:]
    for arg in argv:
        if skip_next:
            kept.append(arg)
            skip_next = False
            continue
        if arg == "repo" or arg.startswith("--"):
            # The word after `repo`, or after an append field, is a value, never `plain`.
            kept.append(arg)
            skip_next = True
            continue
        if arg == "plain":
            plain = True
            continue
        kept.append(arg)
    return plain, kept


def _compact_add(payload: dict) -> dict:
    """Drop the note body and the event list. `verbose` keeps them."""
    out = {key: value for key, value in payload.items() if key not in {"note_markdown", "events"}}
    events = payload.get("events")
    if isinstance(events, list):
        out["event_count"] = len(events)
    return out


def _plain_text(payload: dict) -> str:
    parts = []
    ending = payload.get("ending")
    if isinstance(ending, str) and ending.strip():
        parts.append(ending.rstrip())
    mail = payload.get("mail_text")
    if isinstance(mail, str) and mail.strip():
        parts.append(mail.rstrip())
    card = payload.get("card_text")
    if isinstance(card, str) and card.strip():
        parts.append(card.rstrip())
    proposal = payload.get("proposal")
    if isinstance(proposal, str) and proposal.strip():
        parts.append(proposal.rstrip())
    text = payload.get("text")
    if isinstance(text, str) and text.strip():
        parts.append(text.rstrip())
    note = payload.get("note_markdown")
    if isinstance(note, str) and note.strip():
        parts.append(note.rstrip())
    stamp_line = payload.get("engine_stamp")
    if isinstance(stamp_line, str) and stamp_line and stamp_line not in (ending or ""):
        parts.append(stamp_line)
    if payload.get("wrote") is True and payload.get("note_id"):
        parts.append(f"Wrote note {payload['note_id']}.")
    elif payload.get("wrote") is False and not parts:
        parts.append("Wrote nothing.")
    if not parts:
        parts.append("Wrote nothing.")
    # Every card this script prints opens with the no-questions-tool line (C003); with the tool, ask it there.
    from crav1_2.cards import for_print  # noqa: PLC0415

    return for_print("\n\n".join(parts) + "\n")


def _word_list() -> str:
    return "Words: " + ", ".join(WORDS) + "."


def _usage() -> None:
    print(
        "crav1-2 engine (alpha). Words: " + ", ".join(WORDS) + ".\n"
        "The project is the working directory. Add `repo <path>` at the end to point elsewhere.\n"
        "append <type> --field value ... --by <writer> appends one event; the engine fills id, after, at, and for. "
        "Writers: engine, walk, chain, fuku, hand, design.\n"
        "append with no type reads one JSON object, or one object per line, from stdin.\n"
        "log prints the events log in true order, repeated lines skipped. It writes nothing.\n"
        f"view writes the generated views ({SPECS_DIR}/<slug>/tasks.md, verify.md, status.md and the lists in "
        f"{VIEWS_DIR}/) "
        "from the log; a view whose body is unchanged is not written.\n"
        "Every word first picks up hand edits in generated views: a tick or a new label is recorded by hand "
        "with an undo line; other edits show one card. hand-edits record or hand-edits undo answers it. "
        "undo <event id> appends the reverse event.\n"
        "import-1x [with-designs] shows what the move from 1.x would write (2.0.0-alpha.43: specs, notes, system "
        "notes, environments, settings, todos and the record files); the same words with yes write it, remove the "
        "1.x files and commit it in one commit, then record that commit in a record commit.\n"
        "add-to-sot and link-to-spec read one JSON object from stdin. show-sot writes nothing.\n"
        "mail-messages <file> is read-only: one object per message (who, when, own paragraphs) for the extractor.\n"
        "scenarios and todo read an optional JSON object from stdin. spec-template prints the 2.0 spec template.\n"
        "ready-check <slug> is read-only and reads the event log only. user <name> is its optional word. With no "
        "slug it checks the @-mentioned spec, else the latest edited one, and asks which slug when several fit.\n"
        "ci-status <pr> or ci-status branch <name>, and pr-threads <pr>, read the host through gh or az, "
        "read-only. from-file <json> reads a recorded result instead.\n"
        "flow show <name>, flow check <name|path>, flow plan <name> <slug> [finding <part> <what>] "
        "[changed <input> ...], flow next <name> <slug> [user <name>] (the walk runner's next part and its "
        "packet), and parts <slug> are read-only and print text.\n"
        "part-start <flow> <slug> <part>, part-finish <flow> <slug> <part> [handover-file <path>] and part-reopen "
        "<flow> <slug> <part> <what> [because <reason>] append one event.\n"
        f"stamp shows the one-line engine-stamp change in {PROJECT_DIR}/engine.json; stamp yes writes it. "
        "A word that writes refreshes a stale stamp itself and says so; a word that writes nothing warns once.\n"
        "design open <topic> [--text <end state>], design decide [--reword <decision>] (JSON on stdin), "
        "design current-status <topic> (read-only), design park <topic> --where <words>, design commit <topic>, "
        "design go-ahead <topic> [review], design ui-design <slug> no|unclear|screens [yes] (a trial word; the "
        "screens as JSON on stdin): the design session; it prints text. No word or no topic shows the topics.\n"
        "starter scan <paths...> lists files, kinds, skips, duplicates, secret kinds and personal-data "
        "candidates (never a value), read-only. starter convert <file> [--out <temp file>] turns Word, "
        "spreadsheet, slide and (with a PDF tool) PDF files into text outside the repo. starter check reads "
        "JSON from stdin (or --labels FILE DIAGRAM, --svg FILE, --docx DOCX MD) and checks quotes, converted "
        "text, diagram labels, SVG safety, code citations, decisions and dates, read-only. starter apply reads "
        "one JSON object with paths and prints the plan, writing nothing; starter apply yes writes the notes, "
        "stored copies and imported decisions and never commits; starter apply two-pass leaves the "
        "questions in a temp folder, and starter apply yes from <folder> finishes.\n"
        "source scan lists committed changes made outside the kit since the last scan, read-only. source apply "
        "reads an optional JSON object and prints the import plan, writing nothing; source apply yes writes one "
        "SoT entry per manual change, its links, the disagreement questions and the new position, never edits a "
        "spec and never commits. source start [yes], source include <path> [yes] and source signal [yes] record "
        "the starting position, an include-list path and repo.changed. source commit-created [<commit>] "
        "[tasks <ref>...] records a commit the kit made.\n"
        f"ip-list list prints the project's IP allow list and redact list ({SETTINGS}), read-only. "
        "ip-list add allow|redact <address> adds one address; ip-list add allow|redact range <address> adds the "
        "range the engine works out (the whole private block, else the surrounding /24 or /64); ip-list remove "
        "allow|redact <entry> removes one entry as listed. Never committed.\n"
        f"settings move previews the one-time move of {OLD_SETTINGS} to {SETTINGS}; settings move yes reads the "
        "old file once, writes the new one, checks it reads back the same lists, then removes the old file. "
        "Never committed.\n"
        f"repos list prints the client repo record ({REPOS_JSON}): repo, location, url, commit, read-only. "
        "repos check validates it; repos remove <repo> removes one entry no passage cites. The starter's yes "
        "writes each entry from what its scan read.\n"
        "swap-preview lists what the later swap-over would rename (project folder, skills and command words, "
        "install paths, plugin id, {{PROJECT_DIR}} tokens, the words table, the kit-side moves, and the paths the "
        "swap-over commit would change, worked out on a throwaway copy), read-only.\n"
        "swap-over dry-run shows the swap-over's steps and the paths its commit would change; swap-over apply yes "
        "swaps the project folder over in one commit (moving any 1.x files first) and swap-over rollback yes "
        "reverts it and pins the release before it. In this release apply and rollback run only on a scratch "
        "copy.\n"
        "task-add <slug> \"<label>\" [after <task|S#>...] [step <S#>] [covers <ids>] [checks <words>] "
        "[files <globs>] prints the task it would add; with yes at the end it "
        "appends task.created (and slice.created for a new slice) and rebuilds the slice's tasks.md. "
        "task-add <slug> <T#|task_id> [after ...] [step ...] [covers ...] [checks ...] [files ...] changes an "
        "existing task the same way: with yes it appends task.changed with only the options said.\n"
        "ship branch|catch-up <slug> ... and commit ... print exactly what they would do and write nothing; with "
        "yes at the end they do it. ship branch <slug> [spec] [from-branch <name>] makes feat/<slug> (or "
        "spec/<slug>) and appends branch.created. commit [<slug>] files <path>... message \"<text>\" [item <id>] "
        "[tasks <task>...] [and-push] stages only the named files, in the commit style from settings, and appends "
        "commit.created; it needs no spec, refuses main, master, develop and release/*, and refuses a task commit "
        "on spec/<slug>. commit [<slug>] and-push pushes the work branch, never forced. ship catch-up <slug> "
        f"merges the base branch in, never rebases. Each takes repo <name> from {REPOS_JSON}; base branches and a "
        "detached head are refused.\n"
        "ship pr <slug> title \"<text>\" body-file <path> [draft] opens the branch's pull request, or updates it "
        "when one is open, and appends branch.created and pr.opened. ship merge <slug> merges with a merge "
        "commit only, after every check is green, and appends pr.merged and branch.deleted. ship tidy <slug> "
        "switches to the base branch, fast-forwards it and deletes the merged local branch. ship release "
        "[<source>] [into <target>] [draft] opens or updates the release pull request (develop into main, from "
        "the promotion.lined events env map writes) with a body from the record, and appends pr.opened with "
        "release true. After a merge, ship merge lists the runs on the base branch of the pipelines mapped to it. "
        "ship promotion <branch> says where the branch's commits stand per environment, read-only.\n"
        "claim take <slug> branch <name> [tasks <T>...] [hours <N>], claim release <slug> branch <name> "
        "[why \"<text>\"] and claim prune <slug> print what they would append; with yes at the end they append "
        "claim.taken or claim.released. claim list <slug> shows the active claims, read-only.\n"
        "build handover check <path> checks a worker's five-field handover; build handover show <slug> <T>... "
        "(or branch <name>) prints only the handovers those tasks depend on; both read-only. build stop <slug> "
        "<T> reason <word> handover-file <path> appends verify.recorded with the handover; build split <slug> "
        "<T> into \"<label>\" \"<label>\"... replaces a task that overran. commit takes handover-file "
        "<path> with one task.\n"
        "build next <slug> [branch <name> | task <T> | range <T1>-<T3>] says which branch to build next and "
        "which of its tasks can be built now, with a Waiting line for each task that cannot (with "
        "CRAV1_CONTEXT_TOKENS set, one Context line, and a task too big for that context waits); build map <slug> "
        "prints the slice's build map with claims and each task's unit status. Both read the log only.\n"
        "build brief <slug> [branch <name>] [task <T> | range <T1>-<T3>] prints the lean brief the launcher "
        "would get, read-only. build launch with the same words (optional; the default is the walk in this "
        "session) prints the brief and the exact launcher command; with yes it runs the launcher (set by "
        "CRAV1_RUN_LAUNCHER, default crav1-run) with a fixed timeout, then appends branch.created and claim.taken.\n"
        "build status <slug> [branch <name>] says how a launched run is doing, read-only. build result <slug> "
        "[branch <name>] [no-run] records the pull request (pr.opened) and releases your claim with the result "
        "and the checks in its why. build tick <slug> [<T>...] ticks tasks whose pull request is recorded merged "
        "and clears finished claims. build live <slug> <T> mark appends approval.requested (role live) so the "
        "task waits for the live yes; build live <slug> <T> approve appends approval.recorded after the dry run "
        "was shown. No build word writes to a host.\n"
        "verify show <slug> [branch <name>] [full] gives each task's status (verified, failed, claimed done, "
        "unverified, stopped, not built, waiting), what changed since the last verify row and the acceptance with "
        "no task; verify next <slug> gives the result and one next step; both read-only. verify record <slug> <T> "
        "verified|failed|unverified how \"<text>\" appends verify.recorded (how names a command or a file, at most "
        "300 characters). verify tick-acceptance <slug> ticks a spec.md acceptance box only from a passing verify "
        "row (a file edit, no event). verify deps <slug> says whether each test dependency is running; verify fix "
        "<slug> [<T>] prints the fix queue and its rules; verify bug <slug> \"<bug>\" names the bug's lane; all "
        "three read-only. Writes take yes at the end.\n"
        "review pick|read|areas <pr> (123, pr82, PR 82, #82, a pull request URL, or <repo> <n>) reads an open pull "
        "request: its state, checks, threads, the diff from the refs on disk, the slice's spec, plan, tasks and "
        "verify rows, and the review areas by top folder; all read-only. review threads <pr> [as-reviewer|as-author] "
        "[since-last] and review fix-plan <pr> say where it stands and what waits on the author; review draft <pr> "
        "findings-file <path> prints the review block; review record <pr> lists the posted reviews; all read-only. "
        "review post <pr> body-file <path> [verdict <v>] [kind review|re-review] posts one review comment and "
        "review posted <pr> verdict <v> [kind ...] records one posted by hand; both append review.posted after yes.\n"
        "env guard <name>... says which names the production guard marks (whole-word prod, production, prd or "
        "live; prod wins), read-only. env read [repo <name>] lists the Azure subscription and resource groups and "
        "the Azure DevOps or GitHub environments, names only, guards every name, and with yes appends one "
        "env.marked per new or changed mark, and once per Azure DevOps project one boards.lined. env map "
        "[repo <name>] reads the pipeline YAML (GitHub workflows, azure-pipelines*.yml and the files they name) "
        "and with yes appends one promotion.lined per new or changed pipeline, environment and branch; both rebuild the environments page.\n"
        "spec new-spec <slug> reads one JSON object (sentence, at most 7 answers, sections) and prints the note "
        "and the spec it would write; with yes it captures the sentence and the answers as one note, appends "
        "slice.created and writes the spec from the template. It never makes a branch.\n"
        "critique target [<words>] says which target a review reads (none: the system notes; a 2.0 spec slug, a "
        "design topic, a branch, a pull request or a commit range), read-only. critique packet <check> [<words>] "
        "prints the short input for one fresh agent. critique record <check> [<words>] reads the agent's JSON "
        "answer, checks every field and with yes appends review.ran and one finding.recorded per finding. critique "
        "strike <FN-xxxx> why \"<why>\" and critique bring-back [<words>] [<FN-xxxx>...] strike a finding and keep "
        "it again, after yes; a security finding rebuilds the security page in the system notes. critique "
        "keep-review <topic> <check> reads {\"text\": ...} and with yes writes the review text under the topic's "
        "reviews folder, and nothing else. Checks: check-architecture, check-security, carte-blanche, check-plan.\n"
        "question list|settle <slug> | for-design <topic> | all-open reads the open questions on the event log; "
        "question settle <target> answer reads {\"question\", \"answer\", \"section\"?, \"contradicts\"?, "
        "\"source\"?} and with yes folds the answer into the spec and appends question.answered (and question."
        "unheld when held). question hold <Q> scope <full|S#> [waits-for <text>] appends question.held after yes; "
        "question approval <slug> [request <role> holds <T>...] [<AP> role <role> who <person>] appends "
        "approval.requested or approval.recorded after yes.\n"
        "plan check <slug> stops when the spec has no primary user, no v0 or no non-goals, or is not an active "
        "2.0 spec; plan missed <slug> lists what the plan may miss; both read-only. plan write <slug> reads "
        "{\"plan\", \"linter\"?, \"no_linter\"?, \"missed\"?, \"security\"?, \"tasks\"} and prints one recap card; with yes it writes plan.md "
        "(build reasoning only), appends one task.created per task with covers, checks and files, and writes a "
        "steps file for each guided task. plan review <slug> shows the first open plan finding and its card, "
        "read-only; plan patch <slug> <FN> split-task|add-verify|add-wait|fix-covers ... fixes it from the plan "
        "patch catalog after yes and links the finding to the task. plan lint <slug> reads the spec's plan as it "
        "is now, its tasks on the log and the Risks of plan.md, and ends with `Lint: N problems.`; read-only.\n"
        "nominate list [<slug>] lists the open nominations, oldest first, read-only; nominate add bug|change|"
        "finding|thread|small-fix \"<text>\" [spec <slug>] [ref \"<ref>\"] appends nomination.recorded after yes; "
        "nominate dismiss <NM> [into <NM>] appends nomination.closed (dismissed or merged-into) after yes. How "
        "fixed is written only by the shared close-check (2.0.0-alpha.38).\n"
        "known read [<question or target>] [repo <name>] reads the SoT notes, specs, system notes, glossary, "
        "code, the event log and the saved environments page in one pass, each hit with its source; read-only. "
        "lens known-about|where-we-stand|explain-system|explain-tech|explain-code reads its first area and widens "
        "when it holds little; focus-security, "
        "focus-pending and only-mine order and filter. read-live-now runs env read first (the production guard on "
        "every name) and then cites the environments page with its dates; with yes it saves the marks. known "
        "keep-note <technology> [in <slug>] reads {\"text\": ...} and with yes writes one AI note marked "
        "ai-summary, and with in one note.marked linking it to the spec.\n"
        "glossary look-up [<term>] [as-file] shows the glossary or one term with its sources, widened to the notes, "
        "specs, system notes and code when it has no row; as-file writes only the git-ignored glossary-list.md. "
        "glossary research [<terms>] reads {\"meanings\": [...]} and with yes captures each as a note first, then "
        "adds it to the glossary with that note as its source. A glossary gap never opens a question "
        "(2.0.0-alpha.42).\n"
        "recheck [changed-since <ref>] [repo <name>] runs the code-check part over the specs and numbers what it "
        "finds: code no spec covers, and spec claims the code no longer bears out. keep <n>...|all records them as "
        "finding.recorded kind recheck after yes; dismiss <n|FN> why \"...\" records one struck; bring-back keeps "
        "a dismissed one again. It writes no repo note (2.0.0-alpha.42).\n"
        "report feature|change|build short|full <target> [save-copy [to <folder>]] prints one report in outside "
        "wording, read through known read; it says feature, names no kit word and passes review plain feature. "
        "Nothing is written in git; save-copy writes one copy outside the repository (2.0.0-alpha.42). review "
        "plain feature [<name>] adds the check that a text says feature where it names the capability.\n"
        "export design <topic> | spec <slug> | plan <slug> as-md|as-docx|as-pdf [yes] writes one file per format "
        "for people outside the kit: .md in git only in a design topic's exports folder, .pdf, .docx and every spec "
        "or plan file in the Downloads folder, never staged; the closing note links each file. export spec <slug> "
        "as-ears|as-openspec|as-yaml|as-json|as-bmad writes only the requirement lines with stable ids; there is no "
        "BDD export. export proposal <topic> writes a short and a technical proposal (2.0.0-alpha.44).\n"
        "boards where [area \"<path>\"] [iteration \"<path>\"] [child-type \"<type>\"] [yes] reads the board's areas "
        "and iterations and records the choice in the shared settings; boards suggest [<slug>] lists one feature "
        "per spec, read only; boards push [<slug>] [with-tasks] [yes] previews each feature (and its child items), "
        "then after yes creates what has no workitem.linked and updates what has one; boards pull [<slug>] [yes] "
        "captures the board's changes as one from-document note and offers link-notes, never a spec edit "
        "(2.0.0-alpha.45).\n"
        "plain prints text. verbose on add-to-sot keeps the note and the events. Do not pipe the output.",
        file=sys.stderr,
    )
