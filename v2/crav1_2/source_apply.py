"""The source-change words that write (2.0.0-alpha.15). They ask nothing; the skill asks.

- ``source apply`` reads an optional JSON object (``branches``, ``links``,
  ``disagreements``, ``skip``, ``summaries``), runs the scan and prints the
  plan. It writes nothing.
- ``source apply yes`` refuses while a guess has no answer. Each imported
  manual change becomes one SoT note through the add-to-sot write path (kind
  ``fact``, ``read_commit`` the commit): the commit, author, date, branch and
  files changed. No source file is copied; the note points at the commit.
  Then one ``change.imported`` per change, one ``change.linked`` per link,
  one ``question.opened`` per disagreement (and ``question.answered`` when it
  was answered), and ``scan.done`` with the visible tips. It never edits a
  spec and never commits.
- ``source start [yes]`` records the starting position when the starter did
  not. ``source include <path> [yes]`` adds a committed path to the include
  list (``source.included``). ``source signal [yes]`` writes ``repo.changed``
  when commits the log does not name exist past the position.
- ``source commit-created [<commit>] [tasks <ref>...]`` records a commit the
  kit made. A commit cannot hold its own hash, so the line is written after
  the commit and goes in with a later one. The engine's own commit words
  (``design commit``, ``import-1x yes``) record their commit and commit that
  one log line right away, in a record commit that holds only the events log.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import event_types
from crav1_2 import source_scan as ss
from crav1_2.errors import EngineError
from crav1_2.names import PLUGIN_ID, PROJECT_DIR, SOT_DIR
from crav1_2.redact import redact_addresses
from crav1_2.settings import load_ip_lists

KEYS = ("branches", "links", "disagreements", "skip", "summaries")
ANSWERS = ("implementation", "spec", "open")
PERSONAL = "[redacted: personal data]"
RECOMMENDED = "Recommended: the implementation takes precedence."
WARNING = ("Warning: if the implementation takes precedence, the spec is out of date until you change it "
           f"({wt.one_x('crav1-add-to-spec', '<slug>')}); if the spec takes precedence, the code must change. "
           "This import edits neither.")
EVENTS = f"{PROJECT_DIR}/events.jsonl"


def _event(kind: str, data: dict) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def _refuse(message: str) -> None:
    raise EngineError(f"Refused: {message}")


def _yes(words: list[str], name: str) -> bool:
    if words not in ([], ["yes"]):
        raise EngineError(f"Refused: {name} takes yes or nothing.")
    return words == ["yes"]


# apply
def apply_word(repo: Path, words: list[str], payload: dict | None) -> dict:
    write = _yes(words, "source apply")
    plan = build_plan(repo, _payload(payload))
    if not write:
        return {"wrote": False, "plan": _public(plan), "text": preview_text(plan)}
    return _write(plan["repo_root"], plan)


def _payload(payload: dict | None) -> dict:
    payload = payload or {}
    if not isinstance(payload, dict):
        raise EngineError("Refused: source apply reads one JSON object.")
    extra = sorted(set(payload) - set(KEYS))
    if extra:
        raise EngineError(f"Refused: source apply has no field {extra[0]}. Fields: {', '.join(KEYS)}.")
    return payload


def _find(changes: list[dict], commit: object) -> dict:
    text = str(commit or "").strip().lower()
    hits = [change for change in changes if len(text) >= 7 and change["full"].startswith(text)]
    if len(hits) != 1:
        raise EngineError(f"Refused: {commit} is not one of the changes in this plan.")
    return hits[0]


def _target(value: object) -> str:
    event_types.validate("change.linked", {"branch": "x", "to": value}, _refuse)
    return str(value)


def build_plan(repo: Path, payload: dict) -> dict:
    root = ss.top(repo)
    found = ss.scan(root)
    plan = {**found, "repo_root": root, "skipped": [], "branch_links": [], "disagreements": [], "waiting": []}
    if not found["position"]:
        return plan
    changes = found["changes"]
    for commit in payload.get("skip") or []:
        change = _find(changes, commit)
        plan["skipped"].append(change["commit"])
    changes = [change for change in changes if change["commit"] not in plan["skipped"]]
    raw_branches, links = payload.get("branches") or {}, payload.get("links") or {}
    summaries = payload.get("summaries") or {}
    if not all(isinstance(item, dict) for item in (raw_branches, links, summaries)):
        raise EngineError("Refused: branches, links and summaries are objects.")
    if not isinstance(payload.get("skip") or [], list):
        raise EngineError("Refused: skip is a list of commits.")
    branches = {str(key): value for key, value in raw_branches.items()}
    for name, value in branches.items():
        event_types.validate("change.linked", {"branch": name, "to": _target(value)}, _refuse)
        plan["branch_links"].append({"branch": name, "to": value})
    by_commit = {}
    for commit, value in links.items():
        change = _find(changes, commit)
        targets = value if isinstance(value, list) else [value]
        by_commit[change["commit"]] = [_target(item) for item in targets if item != "none"]
    for change in changes:
        _settle(change, branches, by_commit)
    answered = {item["key"] for item in found["questions"]
                if (item["answer_in"] == "branches" and item["key"] in branches)
                or (item["answer_in"] == "links" and all(c in by_commit for c in item["commits"]))}
    plan["waiting"] = [item for item in found["questions"]
                       if item["key"] not in answered and any(c not in plan["skipped"] for c in item["commits"])]
    plan["disagreements"] = _disagreements(payload.get("disagreements") or [], changes)
    for commit, text in summaries.items():
        _find(changes, commit)["summary"] = _one_line(text, "a summary")
    # IP addresses follow the project's lists (2.0.0-alpha.17): a redact-list address is removed from the
    # subject; any other is kept, as this script asks nothing.
    lists = load_ip_lists(repo)
    for change in changes:
        change["subject"] = redact_addresses(change["subject"], lists)[0]
    plan["changes"] = changes
    return plan


def _settle(change: dict, branches: dict, by_commit: dict) -> None:
    """Apply the answers: links given for the commit win, then the answer for its branch."""
    if change["commit"] in by_commit:
        given = by_commit[change["commit"]]
        change["links"] = [{"to": to, "role": "main" if index == 0 else "extra", "why": "your answer"}
                           for index, to in enumerate(given)]
        change["main"] = given[0].split(":", 1)[1].split("/", 1)[0] if given and given[0] != "none" else None
        change["guess"] = False
        return
    answer = branches.get(change["branch"])
    if answer is None or change["how"] in ("kit branch", "branch name"):
        return
    old = change["main"]
    change["links"] = [link for link in change["links"]
                       if link["role"] != "main" and not (old and link["to"].startswith(f"task:{old}/"))
                       and link["to"] != f"spec:{answer.split(':', 1)[-1]}"]
    change["guess"] = False
    if answer == "none":
        change["main"], change["how"] = None, "your answer: no spec yet"
        change.setdefault("no_spec", {"branch": change["branch"], "suggested": None, "governing": []})
        return
    change["main"] = answer.split(":", 1)[1].split("/", 1)[0]
    change["how"] = "you confirmed" if old == change["main"] else "your answer"
    change["links"].insert(0, {"to": answer, "role": "main", "why": change["how"]})
    change.pop("no_spec", None)


def _disagreements(raw: list, changes: list[dict]) -> list[dict]:
    out = []
    if not isinstance(raw, list):
        raise EngineError("Refused: disagreements is a list.")
    for item in raw:
        if not isinstance(item, dict) or sorted(set(item) - {"commit", "spec", "text", "answer"}):
            raise EngineError("Refused: a disagreement has commit, spec, text and an optional answer.")
        change = _find(changes, item.get("commit"))
        spec = str(item.get("spec") or "")
        if not any(link["to"] == f"spec:{spec}" for link in change["links"]):
            raise EngineError(f"Refused: commit {change['commit']} is not linked to spec {spec}; "
                              "a disagreement is checked per linked spec.")
        answer = item.get("answer") or "open"
        if answer not in ANSWERS:
            raise EngineError("Refused: a disagreement answer is implementation, spec or open.")
        out.append({"id": str(len(out) + 1), "commit": change["commit"], "spec": spec,
                    "text": _one_line(item.get("text"), "a disagreement"), "answer": answer,
                    "note": _note_id(change)})
    return out


def _one_line(value: object, what: str) -> str:
    text = str(value or "").strip()
    if not text or "\n" in text or "\r" in text or len(text) > 2000:
        raise EngineError(f"Refused: {what} must be one line.")
    return text


def _note_id(change: dict) -> str:
    return f"{change['date']}-manual-{change['commit']}"


def _subject(text: str) -> tuple[str, list[str]]:
    """The commit subject with personal-data shapes removed; the kinds removed, never the values."""
    from crav1_2.starter_scan import people_spans  # noqa: PLC0415

    kinds = []
    for kind, start, end in sorted(people_spans(text), key=lambda span: -span[1]):
        if text[start:end] != PERSONAL:
            text = text[:start] + PERSONAL + text[end:]
            kinds.append(kind)
    return text.strip() or "(no message)", sorted(set(kinds))


# The preview.
def preview_text(plan: dict) -> str:
    if not plan["position"]:
        return (f"No starting position yet, so nothing can be compared. Run {wt.built_to_final('starter')}, or record the "
                "position now with `source start yes` (it imports nothing).\n")
    changes = plan["changes"]
    lines = ["Import of source changes. Nothing is written until you say yes.", ""]
    new = len(changes) + len(plan["kit"]) + len(plan["merges"]) + len(plan["no_source"]) + len(plan["rewritten"])
    new += len(plan["skipped"])
    if not new:
        lines.append("Nothing new since the last scan.")
        return "\n".join(lines) + "\n"
    lines.append(f"Repo {plan['repo']}: {new} new commit{'s' if new != 1 else ''} since the last scan; "
                 f"{len(changes)} manual change{'s' if len(changes) != 1 else ''} to import.")
    for number, change in enumerate(changes, 1):
        lines += [""] + _change_lines(number, change)
    if plan["waiting"] or plan["questions"]:
        lines += ["", "Questions (answer each; the yes waits for them):"]
        for item in plan["questions"]:
            state = "waiting" if item in plan["waiting"] else "answered"
            where = "branches" if item["answer_in"] == "branches" else "links"
            lines.append(f"{item['id']}. {'Branch ' + item['key'] if where == 'branches' else 'Commit ' + item['key']}: "
                         f"which spec? Best guess: {item['guess']} (answer in {where}; {state})")
    if plan["disagreements"]:
        lines += ["", "Disagreements (each opens a question; the spec is not edited):"]
        for item in plan["disagreements"]:
            lines.append(f"{item['id']}. Commit {item['commit']} and spec {item['spec']}: {item['text']} "
                         f"{RECOMMENDED} Answer: {item['answer']}")
        lines.append(WARNING)
    if plan["kit"]:
        lines += ["", "Kit commits skipped (named by commit.created): " + ", ".join(plan["kit"])]
    if plan["merges"]:
        lines += ["", "Merge commits, not imported (their commits are scanned one by one): " + ", ".join(plan["merges"])]
    if plan["no_source"]:
        lines += ["", "No source change (only kit or ignored files): "
                  + ", ".join(item["commit"] for item in plan["no_source"])]
    if plan["rewritten"]:
        lines += ["", "History was rewritten. Same content as recorded work, not imported again:"]
        lines += [f"- {item['commit']} = {item['same_as']} ({item['was']})" for item in plan["rewritten"]]
    elif plan["gone"]:
        lines += ["", f"Recorded commits no longer on a visible branch: {len(plan['gone'])} (a deleted branch, or "
                  "rewritten history). No new commit has the same content."]
    if plan["skipped"]:
        lines += ["", "Left out at your answer (covered, not imported): " + ", ".join(plan["skipped"])]
    if plan["included"]:
        lines += ["", "Include list: " + ", ".join(plan["included"])]
    lines += ["", f"After yes the position covers {len(plan['tips'])} visible branch tip"
                  f"{'s' if len(plan['tips']) != 1 else ''}. No spec is edited and nothing is committed."]
    return "\n".join(lines) + "\n"


def _change_lines(number: int, change: dict) -> list[str]:
    subject, _kinds = _subject(change["subject"])
    files = change["files"]
    shown = ", ".join(ss.file_quote(row) for row in files[:10])
    more = len(files) - 10 + change["more_files"]
    lines = [f"{number}. {change['commit']} {change['date']} by {change['author']} on {change['branch']}: {subject}",
             f"   Files ({len(files) + change['more_files']}): {shown}" + (f", and {more} more" if more > 0 else "")]
    if change["left_out"]:
        lines.append("   Left out: " + ", ".join(f"{row['path']} ({row['why']})" for row in change["left_out"][:10]))
    if change["links"]:
        parts = [f"{link['to']} ({link['role']}, {link['why']})" for link in change["links"]]
        lines.append("   Links: " + "; ".join(parts))
    for note in change["notes"]:
        lines.append(f"   Note: {note}")
    if not change["main"] and change.get("no_spec"):
        info = change["no_spec"]
        suggested = f" (a spec named {info['suggested']}?)" if info.get("suggested") else ""
        lines.append(f"   No spec yet for branch {info['branch']}{suggested}.")
        if info["governing"]:
            lines.append("   SoT that probably governs it: " + "; ".join(
                f"{item['label']} ({item['ref']})" for item in info["governing"]))
        lines.append(f"   Suggest: create a feature or spec from that SoT, with links ({wt.command('spec', 'new-spec', info.get('suggested') or '<slug>')}).")
    if change.get("summary"):
        lines.append(f"   Summary (inferred): {change['summary']}")
    lines.append(f"   SoT entry: {SOT_DIR}/{_note_id(change)}/note.md, pointing at commit {change['commit']}; "
                 "no file is copied.")
    return lines


def _public(plan: dict) -> dict:
    keep = ("repo", "tips", "head", "included", "position", "kit", "merges", "no_source", "rewritten", "gone",
            "questions", "load", "skipped", "disagreements")
    out = {key: plan[key] for key in keep if key in plan}
    out["changes"] = [{key: value for key, value in change.items() if key != "full"} for change in plan["changes"]]
    out["waiting"] = [item["id"] for item in plan["waiting"]]
    return out


# The write.
def _write(repo: Path, plan: dict) -> dict:
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415  the existing note write path
    from crav1_2.repo import append_events, rebuild_views, require_init  # noqa: PLC0415

    if not plan["position"]:
        raise EngineError(f"Refused: no starting position yet. Run {wt.built_to_final('starter')}, or `source start yes`.")
    require_init(repo)
    if plan["waiting"]:
        ids = ", ".join(item["id"] for item in plan["waiting"])
        raise EngineError(f"Refused: question{'s' if len(plan['waiting']) > 1 else ''} {ids} "
                          "have no answer yet. Answer them, then say yes.")
    rec = ss.recorded(ss._events(repo))
    if not plan["changes"] and set(plan["tips"]) <= set(rec["covered"]) and not plan["branch_links"]:
        return {"wrote": False, "text": "Nothing new since the last scan. Nothing written.\n"}
    keys = ss.patch_ids(repo, [change["full"] for change in plan["changes"]])
    notes, events = {}, []
    for change in plan["changes"]:
        # headless: nobody answers an address card here; a public address is kept (2.0.0-alpha.17).
        result = add_to_sot(repo, ["add-fact", "headless"], _note_payload(change))
        note = result["note_id"]
        notes[change["commit"]] = note
        data = {"commit": change["commit"], "note": note, "branch": change["branch"]}
        if keys.get(change["full"]):
            data["content"] = keys[change["full"]]
        events.append(_event("change.imported", data))
        for link in change["links"]:
            events.append(_event("change.linked", {"commit": change["commit"], "to": link["to"], "note": note,
                                                   "role": link["role"]}))
    for item in plan["branch_links"]:
        if rec["branch_links"].get(item["branch"]) != item["to"] and not ss.is_base(item["branch"]):
            events.append(_event("change.linked", {"branch": item["branch"], "to": item["to"]}))
    slices = {slug: sid for sid, slug in rec["slices"].items()}
    opened = 0
    for item in plan["disagreements"]:
        note = notes[item["commit"]]
        question = _event("question.opened", {"question": _new_question(), "text": (
            f"Commit {item['commit']} (note {note}) disagrees with spec {item['spec']}: {item['text']} {RECOMMENDED}")})
        if item["spec"] in slices:
            question["data"]["slice"] = slices[item["spec"]]
        events.append(question)
        opened += 1
        if item["answer"] != "open":
            answer = ("The implementation takes precedence; the spec is to be updated later, after confirmation."
                      if item["answer"] == "implementation" else
                      "The spec takes precedence; the code is to be changed to match it.")
            events.append(_event("question.answered", {"question": question["data"]["question"], "answer": answer}))
        if item["answer"] == "spec":
            # The spec wins (A6 D10, 2.0.0-alpha.37): the code must change, so the change is nominated for fix-item.
            from crav1_2.nominate import record, spec_ref  # noqa: PLC0415

            data = {"kind": "change", "text": f"Change the code to match spec {item['spec']}: {item['text']}",
                    "ref": spec_ref(item["spec"], f"commit {item['commit']} (note {note})")}
            if item["spec"] in slices:
                data["slice"] = slices[item["spec"]]
            events.append(record(data))
    if plan["tips"]:
        events.append(_event("scan.done", {"repo": plan["repo"], "covered": plan["tips"],
                                           "imported": len(plan["changes"])}))
    if events:
        append_events(repo, events)
    rebuild_views(repo)
    lines = [f"Imported {len(notes)} manual change{'s' if len(notes) != 1 else ''} as SoT entries"
             + (f" ({', '.join(notes.values())})" if notes else "") + ".",
             f"Links: {sum(1 for e in events if e['type'] == 'change.linked')}. Questions opened: {opened}.",
             f"Position: {len(plan['tips'])} visible branch tips covered."]
    lines.append("No spec was edited. Nothing is committed.")
    out = {"wrote": True, "notes": list(notes.values()), "events": len(events), "text": "\n".join(lines) + "\n"}
    # The spec takes precedence (2.0.0-alpha.29): the code must change, so the ending names the build fix word.
    # Each such change is a nomination.recorded (2.0.0-alpha.37), and the ending carries the nominations line.
    code = [item["spec"] for item in plan["disagreements"] if item["answer"] == "spec"]
    if code:
        from crav1_2.nominate import with_line  # noqa: PLC0415
        from crav1_2.repo import show_state  # noqa: PLC0415

        why = "The spec takes precedence, so the code must change to match it"
        more = sorted(set(code) - {code[0]})
        why += f" (also: {', '.join(more)})." if more else "."
        out["ending"] = with_line(wt.run_next(why, "build", "fix-item", code[0]), show_state(repo), code[0])
        out["nominated"] = sum(1 for event in events if event["type"] == "nomination.recorded")
    return out


def _new_question() -> str:
    from crav1_2.ids import new_id  # noqa: PLC0415

    return new_id("question")


def _note_payload(change: dict) -> dict:
    subject, _kinds = _subject(change["subject"])
    first = {"kind": "fact", "who": "git",
             "quote": f"Commit {change['commit']} by {change['author'] or 'an unnamed author'} on branch "
                      f"{change['branch']}: {subject}"}
    if change["when"]:
        first["when"] = change["when"]
    passages = [first] + [{"kind": "fact", "who": "git", "quote": ss.file_quote(row)} for row in change["files"]]
    if change["more_files"]:
        passages.append({"kind": "fact", "who": "git",
                         "quote": f"and {change['more_files']} more files changed in this commit"})
    count = len(change["files"]) + change["more_files"]
    know = [{"heading": "Commit", "body": (f"{change['commit']} on {change['branch']}, {change['date']}, {count} "
                                           f"file{'s' if count != 1 else ''} changed. The files are read at this "
                                           "commit in the repo, not copied."),
             "cites": [0]}]
    if change.get("summary"):
        know.append({"heading": "What the change does", "body": change["summary"]})
    return {"title": f"Manual change {change['commit']}: {subject}"[:200], "date": change["date"],
            "slug": f"manual-{change['commit']}", "read_commit": change["commit"],
            "extractor": {"passages": passages, "know": know}}


# start, include, signal
def first_position(repo: Path) -> dict | None:
    """The starting position (one scan.done, imported 0) when git has commits and the log has none yet."""
    try:
        root = ss.top(repo)
    except EngineError:
        return None
    if ss.recorded(ss._events(root))["scans"]:
        return None
    now = ss.tips(root)
    if not now:
        return None
    return _event("scan.done", {"repo": ss.repo_name(root), "covered": now, "imported": 0})


def start_word(repo: Path, words: list[str]) -> dict:
    from crav1_2.repo import append_events, require_init  # noqa: PLC0415

    write = _yes(words, "source start")
    root = ss.top(repo)
    require_init(root)
    event = first_position(root)
    if event is None:
        return {"wrote": False, "text": "The starting position is already recorded, or git has no commits yet. "
                                        "`source apply` imports what came after it.\n"}
    count = len(event["data"]["covered"])
    if not write:
        return {"wrote": False, "text": f"Would record the starting position: {count} visible branch tip"
                                        f"{'s' if count != 1 else ''}. Commits up to here are not imported; later "
                                        "imports start after it. Say yes to write it.\n"}
    append_events(root, [event])
    return {"wrote": True, "text": f"Recorded the starting position: {count} visible branch tip"
                                   f"{'s' if count != 1 else ''}. Nothing is committed.\n"}


def include_word(repo: Path, words: list[str]) -> dict:
    from crav1_2.repo import append_events, require_init  # noqa: PLC0415

    if not words or len(words) > 2 or (len(words) == 2 and words[1] != "yes"):
        raise EngineError("Refused: source include takes one path, then yes.")
    root = ss.top(repo)
    require_init(root)
    path = words[0].replace("\\", "/").removeprefix("./")
    event_types.validate("source.included", {"path": path}, _refuse)
    if ss.kit_path(path):
        raise EngineError(f"Refused: {path} is a kit folder or file, never a source change.")
    found = ss.git(root, "log", "-1", "--format=%H", "--branches", "--remotes", "HEAD", "--", path.rstrip("/"))
    if not (found or "").strip():
        raise EngineError(f"Refused: nothing at {path} is committed. The include list adds committed files only.")
    if path in ss.recorded(ss._events(root))["included"]:
        return {"wrote": False, "text": f"{path} is already on the include list.\n"}
    if len(words) == 1:
        return {"wrote": False, "text": f"Would add {path} to the include list (source.included). Later scans "
                                        "import committed changes under it, even where an ignore rule matches. "
                                        "Say yes to write it.\n"}
    append_events(root, [_event("source.included", {"path": path})])
    return {"wrote": True, "text": f"Added {path} to the include list. Later scans use it; push the log so others "
                                   "do too. Nothing is committed.\n"}


def signal_word(repo: Path, words: list[str]) -> dict:
    from crav1_2.repo import append_events, require_init  # noqa: PLC0415

    write = _yes(words, "source signal")
    root = ss.top(repo)
    require_init(root)
    found = ss.scan(root)
    if not found["position"]:
        return {"wrote": False, "text": preview_text({**found, "skipped": []})}
    changes = found["changes"]
    if not changes:
        return {"wrote": False, "text": "No commits outside the kit since the last scan. Nothing to signal.\n"}
    data = {"repo": found["repo"], "branches": sorted({change["branch"] for change in changes}),
            "head": (found["head"] or changes[-1]["full"])[:ss.SHORT], "unnamed": len(changes)}
    last = ss.recorded(ss._events(root))["signal"]
    if last and last.get("head") == data["head"] and last.get("unnamed") == data["unnamed"]:
        return {"wrote": False, "text": "Already signalled: the last repo.changed says the same.\n"}
    text = (f"{len(changes)} commit{'s' if len(changes) != 1 else ''} the log does not name, on "
            f"{', '.join(data['branches'])}. repo.changed imports nothing.")
    if not write:
        return {"wrote": False, "text": f"Would write repo.changed: {text} Say yes to write it.\n"}
    append_events(root, [_event("repo.changed", data)])
    return {"wrote": True, "text": f"Wrote repo.changed: {text} Nothing is committed.\n"}


# Kit commits.
def record_commit(repo: Path, commit: str = "HEAD", tasks: list[str] | None = None,
                  source: Path | None = None, handover: str | None = None) -> dict:
    """One commit.created for a commit the kit made. A commit already recorded is not recorded again.

    ``source`` is the git work tree that holds the commit when it is not the kit's own repo (a client repo
    beside the kit, ``commit ... repo <name>``, 2.0.0-alpha.22); the line still goes into the kit's log.
    ``handover`` is a build task's checked five-field block (``commit ... handover-file``, 2.0.0-alpha.23).
    """
    from crav1_2.repo import append_events, require_init  # noqa: PLC0415

    require_init(repo)
    where = source or repo
    full = ss.resolve(where, [commit]).get(commit)
    if not full:
        raise EngineError(f"Refused: {commit} is not a commit here.")
    if ss._match(full, ss.recorded(ss._events(repo))["kit"]):
        return {"wrote": False, "commit": full[:ss.SHORT], "text": f"Commit {full[:ss.SHORT]} is already recorded.\n"}
    data = {"commit": full[:ss.SHORT], "branch": ss.current_branch(where), "tasks": list(tasks or [])}
    content = ss.patch_ids(where, [full]).get(full)
    if content:
        data["content"] = content
    if handover:
        data["handover"] = handover
    append_events(repo, [_event("commit.created", data)])
    return {"wrote": True, "commit": data["commit"],
            "text": f"Recorded kit commit {data['commit']} on {data['branch']}. The line goes in with a later "
                    "commit.\n"}


def commit_created_word(repo: Path, words: list[str]) -> dict:
    commit, tasks = "HEAD", []
    rest = list(words)
    if rest and rest[0] != "tasks":
        commit = rest.pop(0)
    if rest:
        if rest[0] != "tasks" or len(rest) < 2:
            raise EngineError("Refused: source commit-created takes an optional commit, then tasks <ref>...")
        tasks = [item for word in rest[1:] for item in word.split(",") if item]
    if not re.fullmatch(r"HEAD|[0-9a-f]{7,40}", commit):
        raise EngineError("Refused: the commit is HEAD or a commit hash.")
    root = ss.top(repo)
    event_types.validate("commit.created", {"commit": "0" * 12, "branch": "x", "tasks": tasks}, _refuse)
    return record_commit(root, commit, tasks)


def commit_record(repo: Path) -> str | None:
    """After an engine commit: record it, and commit that one log line on its own (the record commit).

    A commit cannot hold its own hash, so the record needs a commit of its own. The record commit holds
    only the events log, a kit file, so it is never a source change and is not recorded again.
    """
    from crav1_2.import_1x import _git  # noqa: PLC0415

    made = record_commit(repo, "HEAD")
    if not made["wrote"]:
        return None
    message = f"{PLUGIN_ID}: record kit commit {made['commit']}"
    done = _git(repo, "commit", "-q", "-m", message, "--", EVENTS)
    if done.returncode != 0:
        raise EngineError(f"Refused: git commit failed: {done.stderr.strip() or done.stdout.strip()}")
    return _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
