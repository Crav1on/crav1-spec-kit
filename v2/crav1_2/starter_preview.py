"""The starter's preview, summary and two-pass questions as text (2.0.0-alpha.18, moved out of starter_apply).

Text only: the plan is built in ``starter_apply``. Every line names a kind and a place, never a value.
"""

from __future__ import annotations

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.ip_list import item_lines
from crav1_2.names import SOT_DIR
from crav1_2.starter_items import ANSWER_WORDS, SECRET_ITEM, SECRET_WORDS

MAX_LISTED = 50  # lines per preview list, then "... and N more"
MAX_SUMMARY = 100  # stored originals named in the yes summary
MAX_CHANGED = 20  # changed lines in the preview (2.0.0-alpha.19)
NOT_LEGAL = ("Not legal advice. Removing something after a push means rewriting history, so the check runs "
             "before anything is written.")


def _size(count: int) -> str:
    if count < 1000:
        return f"{count} B"
    return f"{count / 1000:.1f} KB" if count < 1_000_000 else f"{count / 1_000_000:.1f} MB"


def _was(items: list[dict], verdict: str) -> str:
    """`` (was: store)`` when files under a line had another verdict in the last run; mixed ones are counted."""
    earlier: dict[str, int] = {}
    for item in items:
        if item.get("was") and item["was"]["verdict"] != verdict:
            earlier[item["was"]["verdict"]] = earlier.get(item["was"]["verdict"], 0) + 1
    if not earlier:
        return ""
    if len(earlier) == 1 and sum(earlier.values()) == len(items):
        return f" (was: {next(iter(earlier))})"
    return " (was: " + ", ".join(f"{word} {count}" for word, count in sorted(earlier.items())) + ")"


def counted(number: int, word: str) -> str:
    """``1 passage``, ``2 passages``: every count the starter prints (2.0.0-alpha.19)."""
    return f"{number} {word}{'s' if number != 1 else ''}"


def _files(number: int) -> str:
    return counted(number, "file")


def cited_lines(plan: dict) -> list[str]:
    """Per repo: the files read in place and the commit they are read at, or that nothing pins them."""
    lines = []
    for item in plan.get("cited_in_place") or []:
        if not item["files"]:
            continue
        at = f"at {item['commit'][:12]}" if item.get("commit") else "not pinned: no git commit"
        lines.append(f"Cited in place: {_files(item['files'])} in {item['repo']} {at}")
    return lines


def verdict_lines(plan: dict) -> list[str]:
    """One line per verdict the plan decided, not per file: each entry with the files it holds, the earlier
    verdicts kept, the files a verdict could not take, the files taken as asked, then everything else."""
    decided = plan["decided"]
    lines = []
    for entry in plan["verdicts"]:
        # A file the verdict could not take is listed once, on its own line below (2.0.0-alpha.20).
        held = [item for item in decided if item["by"] == entry["path"] and not item.get("fallback")]
        reason = f", {entry['reason']}" if entry["reason"] else ""
        lines.append(f"- {entry['path']}: {entry['verdict']}, {_files(len(held))}{reason}{_was(held, entry['verdict'])}")
    kept: dict[tuple[str, str], int] = {}
    for item in decided:
        if item["by"] == "was":
            kept[(item["verdict"], item["reason"])] = kept.get((item["verdict"], item["reason"]), 0) + 1
    for (verdict, reason), count in sorted(kept.items()):
        lines.append(f"- kept from the last run: {verdict}, {_files(count)}" + (f", {reason}" if reason else ""))
    asked = [item for item in decided if item["by"] == "as-asked"]
    for item in asked[:MAX_LISTED]:
        why = "outside the repo" if not item["inside"] else "not tracked, named in paths"
        lines.append(f"- {item['path']}: {item['verdict']} ({why}, no commit to cite)")
    if len(asked) > MAX_LISTED:
        lines.append(f"... and {len(asked) - MAX_LISTED} more taken as asked")
    fell = [item for item in decided if item.get("fallback")]
    for item in fell[:MAX_LISTED]:
        instead = "cited" if item.get("outcome") == "cited" else item.get("outcome", "cited")
        lines.append(f"- {item['path']}: {item['verdict']}, {instead} instead: {item['fallback']}"
                     f"{_was([item], item['verdict'])}")
    if len(fell) > MAX_LISTED:
        lines.append(f"... and {len(fell) - MAX_LISTED} more cited instead")
    rest = [item for item in decided if item["by"] == "default"]
    lines.append(f"- everything else: cite, {_files(len(rest))}{_was(rest, 'cite')}")
    return lines


def preview_text(plan: dict) -> str:
    lines = ["Starter plan. Nothing is written until you answer and say yes.", ""]
    if plan.get("repos"):
        from crav1_2.paths import REPOS_JSON as REPOS  # noqa: PLC0415
        from crav1_2.repos import planned_lines  # noqa: PLC0415

        lines += [f"Repos ({REPOS}):"] + planned_lines(plan["repos"]) + [""]
    if plan.get("decided"):
        lines += ["Verdicts:"] + verdict_lines(plan)
        lines += [f"Stored: {_files(plan['stored']['files'])}, {_size(plan['stored']['bytes'])}", ""]
    if plan["skipped_notes"]:
        lines.append(f"Unchanged, skipped: {counted(len(plan['skipped_notes']), 'note')} "
                     f"({', '.join(plan['skipped_notes'])})")
    if not plan["notes"] and (not plan["originals"] or plan["rerun"] and all(row["outcome"] == "cited"
                                                                             for row in plan["originals"])):
        lines.append("Nothing new since the last run." if plan["rerun"] else "Nothing to write.")
    homeless = [row for row in plan["originals"] if row["outcome"] in ("stored", "converted") and not row.get("home")]
    if homeless:
        lines.append("No note yet: a stored copy is written with the note that quotes it. Add a note. Planned:")
        lines += [f"- {row_text(row)}" for row in homeless]
    unquoted = [row for row in plan["originals"] if row.get("unquoted") and row.get("home") and row.get("copies")]
    if unquoted:
        lines.append("Stored with the first note, though no passage quotes or cites it (add a passage that quotes it, "
                     "or cite the file instead):")
        lines += [f"- {row['source'] if row['inside'] else row['name']} with note {row['home']}" for row in unquoted]
    lines += cited_lines(plan)
    for note in plan["notes"]:
        if note.get("existing"):
            lines.append(f"Note {note['existing']} (in the log; the yes adds to it): {note['title']}, "
                         + ", ".join(update_parts(note)))
        else:
            lines.append(f"Note {note.get('id') or plan['date'] + '-' + note['slug']}: {note['title']}, "
                         f"{counted(len(note['passages']), 'passage')}")
        for row in note["rows"]:
            lines.append(f"- {row_text(row)}")
    left = [row for row in plan["originals"] if row["outcome"] == "left-out"]
    if left:
        lines += ["", "Left out (name and description only):"]
        lines += [f"- {row['name']}: {row['description']}" for row in left]
    if plan["decisions"]:
        lines += ["", f"Decisions to write ({len(plan['decisions'])}):"]
        for item in plan["decisions"]:
            when = f"decided {item['original_date']}, " if item.get("original_date") else ""
            replaces = " (replaces the older one)" if item.get("replaces_plan") else ""
            lines.append(f"- {item['question']}: {item['chosen']} ({when}note {item['note']} passage "
                         f"{item['passage']}){replaces}")
    already = plan.get("already") or {}
    if already.get("decisions"):
        lines += ["", f"Already recorded: {counted(already['decisions'], 'decision')}"]
    if already.get("questions"):
        lines += ["", f"Already open, not asked again: {counted(already['questions'], 'question')}"]
    changes = plan.get("changes") or []
    if changes:
        lines += ["", "Lines the yes changes, as it writes them:"] + [f"- {line}" for line in changes[:MAX_CHANGED]]
        if len(changes) > MAX_CHANGED:
            lines.append(f"... and {len(changes) - MAX_CHANGED} more")
    unread = plan["unread"]
    if unread["files"]:
        lines += ["", f"Not checked, nothing is copied: {unread['secret']} secret and {unread['personal']} personal "
                      f"candidates in {_files(unread['files']).replace('file', 'cited file')}."]
    if plan["removed"]:
        lines.append("")
        lines += [f"Removed, always: {place}" for place in plan["removed"][:MAX_LISTED]]
        if len(plan["removed"]) > MAX_LISTED:
            lines.append(f"... and {len(plan['removed']) - MAX_LISTED} more removed, always")
    if plan["flags"]:
        lines += ["", f"Flagged (answer each by number: {ANSWER_WORDS}; a {SECRET_ITEM} item: {SECRET_WORDS}):"]
        lines += [item_line(flag, plan["downgraded"]) for flag in plan["flags"]]
    if plan["addresses"]:
        lines += ["", "Check these addresses (kept unless you answer; answer by number in the same reply as the "
                      "yes; the yes adds to the project's lists, the preview never does):"]
        lines += item_lines(plan["addresses"], MAX_LISTED)
    if plan["listed_redact"]["places"]:
        shown = plan["listed_redact"]["places"]
        lines += ["", "Addresses on the redact list, removed: " + ", ".join(shown[:MAX_LISTED])
                  + (f" and {len(shown) - MAX_LISTED} more" if len(shown) > MAX_LISTED else "")]
    if plan.get("rewrites"):
        places = [place for item in plan["rewrites"] for place in item["places"]]
        lines += ["", "Stored copies the yes rewrites (an address on the redact list, or answered redact, is "
                      "removed; recorded as copy.redacted): " + ", ".join(places[:MAX_LISTED])
                  + (f" and {len(places) - MAX_LISTED} more" if len(places) > MAX_LISTED else "")]
    if plan.get("logged_redact"):
        lines += ["", "Already in the log and not changed, though they hold an address on the redact list: "
                  + ", ".join(plan["logged_redact"][:MAX_LISTED])]
    if plan.get("not_applied"):
        lines += ["", "Not applied:"] + [f"- {line}" for line in plan["not_applied"]]
    if plan["questions"]:
        lines += ["", "Questions to open:"]
        lines += [f"- {item['text']}" + (f" ({item['where']})" if item["where"] else "") for item in plan["questions"]]
    if plan["untracked"]:
        lines += ["", "Untracked files, not stored (add them to git and run again, or name the file in paths):"]
        lines += [f"- {path}" for path in plan["untracked"]]
        if plan["untracked_more"]:
            lines.append(f"... and {plan['untracked_more']} more")
    if plan["skipped"]:
        lines += ["", "Skipped:"] + [f"- {row['path']}: {row['skip']}" for row in plan["skipped"]]
    if plan["duplicates"]:
        lines += ["", "Same bytes, stored once:"] + [f"- {path} = {same}" for path, same in plan["duplicates"]]
    if plan["handed"]:
        lines += ["", f"For {wt.command('add-to-sot')} (mail, chat, minutes): " + ", ".join(plan["handed"])]
    if plan["unchanged"]:
        lines += ["", f"Unchanged since the last run: {_files(len(plan['unchanged']))}"]
    if plan["gone"]:
        lines += ["", "Gone since the last run: " + ", ".join(plan["gone"])]
    if plan["position"] and (plan["notes"] or plan["originals"]):
        count = len(plan["position"]["data"]["covered"])
        lines += ["", f"Starting position for {wt.built_to_final('import-source-changes')}: {count} branch tip"
                      f"{'s' if count != 1 else ''} (scan.done). Later imports start after it."]
    if plan["flags"]:
        policy = plan["policy"] or plan["policy_now"]
        if policy:
            lines += ["", f"Personal-data policy: {policy['types']}; {policy['mode']}; hosted: {policy['hosted']}."]
        else:
            lines += ["", "No personal-data policy in the log yet: ask the one-time questions (types, auto-accept "
                          "or review, where the repo is hosted)."]
        lines += ["", NOT_LEGAL]
    if plan.get("load"):
        # The load list in the text too, so `plain` output is enough to go on (2.0.0-alpha.20).
        lines += ["", "Load next: " + ", ".join(f"references/{name}" for name in plan["load"])]
    if plan["blockers"]:
        lines += ["", "Before the yes:"]
        lines += [f"- {item} Fix: set git user.name; do not use a speaker label or a placeholder."
                  if "added_by" in item else f"- {item}" for item in plan["blockers"]]
    return "\n".join(lines) + "\n"


def update_parts(note: dict) -> list[str]:
    """What the yes adds to a note already in the log (2.0.0-alpha.20)."""
    replaced = len(note.get("know_replaced") or [])
    added = len(note["know"]) - replaced
    copies = sum(len(row.get("copies") or []) for row in note["rows"])
    written = {copy for row in note["rows"] for copy in row.get("copies") or []}
    pointed = sum(1 for passage in note["passages"] if isinstance(passage, dict) and passage.get("copy") in written)
    parts = ([counted(replaced, "know block") + " replaced"] if replaced else []) + (
        [counted(added, "know block") + " added"] if added > 0 else []) + (
        [counted(copies, "stored copy").replace("copys", "copies")] if copies else []) + (
        [counted(pointed, "passage") + " now pointing at the copy"] if pointed else [])
    return parts or ["nothing new"]


def item_line(flag: dict, downgraded: list[str] = ()) -> str:
    """One item by number, kind and place, never the value."""
    if flag["kind"] == SECRET_ITEM:
        rec = "read the line: a credential or key that could work, or not"
    else:
        rec = f"Recommended: {flag['recommend']}" if flag["recommend"] else "no recommendation: place it"
    got = f"; answer: {flag['answer']}" if flag["answer"] else ""
    if not flag["answer"] and flag.get("source") in downgraded:
        got = "; no answer: the file is cited instead"
    return f"{flag['id']}. {flag['kind']} at {flag['where']} ({rec}){got}"


def row_text(row: dict) -> str:
    source = row["source"] if row["inside"] else row["name"]
    if row["outcome"] == "stored":
        # The full stored path, so a numbered name (02-README.md) shows its folder too (2.0.0-alpha.20).
        return f"{source}: stored as {(row.get('copies') or row.get('final') or [row['name']])[0]}"
    if row["outcome"] == "converted":
        return f"{source}: converted {row['note']}"
    if row["outcome"] == "cited":
        return f"{source}: cited in place" + (f", {row['note']}" if row.get("note") else "")
    return f"{source}: left out"


def public(plan: dict) -> dict:
    """The plan without the temp paths of converted text, the cached texts and the model's find values."""
    def clean(row: dict) -> dict:
        out = {key: value for key, value in row.items() if not key.startswith("_")
               and key not in ("texts", "people", "find", "rows", "files", "by", "cited", "candidates")}
        if row.get("files"):
            out["files"] = len(row["files"])
        return out

    return {"date": plan["date"], "commit": plan["commit"],
            "repos": [{key: value for key, value in item.items() if not key.startswith("_")}
                      for item in plan.get("repos") or []],
            "verdicts": verdict_lines(plan) if plan.get("decided") else [],
            "notes": [{"note": note.get("id") or f"{plan['date']}-{note['slug']}", "title": note["title"],
                       "passages": len(note["passages"]), "originals": [clean(row) for row in note["rows"]],
                       **({"in_log": True, "adds": update_parts(note)} if note.get("existing") else {})}
                      for note in plan["notes"]],
            "not_applied": plan.get("not_applied") or [],
            "rewrites": [{key: value for key, value in item.items() if not key.startswith("_")}
                         for item in plan.get("rewrites") or []],
            "logged_redact": plan.get("logged_redact") or [],
            "originals": [clean(row) for row in plan["originals"]],
            "flags": [clean(flag) for flag in plan["flags"]],
            "decisions": [{key: value for key, value in item.items() if key != "replaces_plan"}
                          for item in plan["decisions"]],
            "questions": plan["questions"], "unchanged": len(plan["unchanged"]), "gone": plan["gone"],
            "skipped": plan["skipped"], "blockers": plan["blockers"], "skipped_notes": plan["skipped_notes"],
            "removed": plan["removed"], "unread": plan["unread"], "changes": plan.get("changes") or [],
            "already": plan.get("already") or {},
            "untracked": plan["untracked"], "untracked_more": plan["untracked_more"],
            "addresses": plan["addresses"], "addresses_redacted": plan["listed_redact"]["places"],
            "stored": plan["stored"], "load": plan["load"]}


def two_pass_text(open_flags: list[dict], open_addresses: list[dict]) -> str:
    lines = ["# Starter questions", "", f"Answer each by number in answers.json: {ANSWER_WORDS}; a {SECRET_ITEM} "
             f"item: {SECRET_WORDS}. A {SECRET_ITEM} item left unanswered cites its file instead.", ""]
    lines += [item_line(flag) for flag in open_flags] or ["(none)"]
    if open_addresses:
        lines += ["", "Addresses to check, kept when left unanswered: keep once, allow address, allow range, redact.", ""]
        lines += [f"{item['id']}. {item['address']} at {', '.join(item['places'])} (allow range {item['range']})"
                  for item in open_addresses]
    return "\n".join(lines) + "\n"


def summary_text(plan: dict, note_ids: dict, written: list[str], redacted: dict, events: list[dict],
                 stored: list[tuple[str, str]] | None = None, added: list[tuple[str, str]] | None = None,
                 appended: int = 0) -> str:
    left = [row for row in plan["originals"] if row["outcome"] == "left-out"]
    made = sum(1 for event in events if event["type"] == "decision.made")
    opened = sum(1 for event in events if event["type"] == "question.opened")
    updated = {note["slug"] for note in plan["notes"] if note.get("existing")}
    new_ids = [note_id for slug, note_id in note_ids.items() if slug not in updated]
    names = f" ({', '.join(new_ids)})" if new_ids else ""
    lines = [f"Wrote {counted(len(new_ids), 'note')}{names}, {counted(len(written), 'file')} in the note folders "
             f"under {SOT_DIR}/, "
             f"{counted(made, 'decision')}."]
    if updated:
        lines.append("Added to the note in the log: " + ", ".join(
            f"{note['existing']} ({', '.join(update_parts(note))})" for note in plan["notes"] if note.get("existing")))
    # Each original by its final name and where it came from (2.0.0-alpha.17).
    stored = stored or []
    lines += [f"- {rel} from {source}" for rel, source in stored[:MAX_SUMMARY]]
    if len(stored) > MAX_SUMMARY:
        lines.append(f"... and {len(stored) - MAX_SUMMARY} more")
    lines.append("Result check: every original re-read and matches the plan.")
    lines += cited_lines(plan)
    if plan.get("records_written"):
        lines.append("Recorded: " + ", ".join(plan["records_written"]))
    if left:
        lines.append("Left out: " + "; ".join(f"{row['name']} ({row['description']})" for row in left))
    if redacted:
        lines.append("Redacted by kind: " + ", ".join(f"{kind} {count}" for kind, count in sorted(redacted.items())))
    for answer, words in (("not-personal", "Marked not personal"), ("not-secret", "Marked not secret")):
        marked = sum(1 for flag in plan["flags"] if flag["answer"] == answer)
        if marked:
            lines.append(f"{words}: {marked}")
    if plan["downgraded"]:
        lines.append(f"Cited instead, a secret? item had no answer: {', '.join(plan['downgraded'])}")
    # Addresses (2.0.0-alpha.17): what went to which list, as stored, and how many were kept or redacted.
    from crav1_2.ip_list import added_lines  # noqa: PLC0415

    lines += added_lines(added or [])
    gone = sum(1 for item in plan["addresses"] if item["answer"] == "redact") + plan["listed_redact"]["count"]
    kept = len(plan["addresses"]) - sum(1 for item in plan["addresses"] if item["answer"] == "redact")
    if kept or gone:
        lines.append(f"Addresses checked: {kept} kept, {gone} redacted.")
    rewritten = [event["data"]["copy"] for event in events if event["type"] == "copy.redacted"]
    if rewritten:
        lines.append(f"Rewrote for the redact list: {', '.join(rewritten)}")
    lines.append(f"Questions opened: {opened}")
    if any(event["type"] == "scan.done" for event in events):
        lines.append(f"Starting position recorded for {wt.built_to_final('import-source-changes')}.")
    lines.append(f"Events appended to the log: {appended}")
    lines.append("Nothing is committed.")
    return "\n".join(lines) + "\n"
