"""`starter apply`: one preview, one yes (2.0.0-alpha.14; citation-first since 2.0.0-alpha.18).

Reads one JSON object: ``paths`` (what to scan) and what the model filled
in: ``verdicts``, ``notes``, ``outcomes``, ``decisions``, ``place``,
``flags``, ``answers``, ``questions``, ``policy``, ``date``. The script builds
the plan from a fresh scan.

Citation-first (2.0.0-alpha.18): every tracked file is cited in place, at the
commit read, unless a verdict (``starter_verdict``) says ``store``, ``convert``
or ``leave-out``. A ``store`` that fails the mechanical check is cited instead
and the preview says why; the yes runs the same check, so it never refuses for
a reason the preview did not show. A file with no commit to cite (outside the
repo, or untracked and named in paths) keeps the alpha.17 defaults: text
stored, a document binary converted, an image you cannot view left out.
``outcomes`` holds only the result of a convert.

- ``starter apply`` prints the full plan and writes nothing (as ``import-1x``).
- ``starter apply yes`` refuses while a flagged item has no answer. It writes
  each note through the add-to-sot write path, its stored copies into
  ``sot/originals/<note id>/`` (flat names, a numbered prefix on a clash, never
  a binary), one ``decision.made`` per confirmed decision, the questions and
  the policy, the client repo record (``sot/repos.json``) and the starter's
  own record (``sot/starter.json``), then the views. It then re-reads each
  copy and prints the summary. It never commits.
- Notes own no files (2.0.0-alpha.19). A note holds knowledge: passages, know
  blocks, decisions. A cited passage names its repo, path and lines; the engine
  copies the commit read from the repo record into the note's ``located``
  field. A stored copy is written with the note that quotes it, else with the
  run's first note; a document passage points at the copy and its lines.
- ``starter apply two-pass`` writes the plan and the question list to a new
  folder in the system temp folder and stops; ``starter apply yes from
  <folder>`` reads the answers there and finishes.
- A rerun scans against the starter's record (an alpha.18 project's manifests
  are read, never rewritten), reuses earlier verdicts, writes only new or
  changed copies, and skips a note whose cited files and copies are unchanged
  and whose passages are in the log already.
- In a git repo with commits, the first ``starter apply yes`` also writes the
  starting position (2.0.0-alpha.15): one ``scan.done`` with the visible
  branch tips, so the import-source-changes skill starts after it.

A question or a flag names a kind and a place, never the value.

IP addresses (2.0.0-alpha.17) follow ``redact``'s shared rule and the
project's lists: never redacted by default. A public address on neither list
is an address item (A1 upward), answered ``keep once``, ``allow address``,
``allow range`` or ``redact`` in the same reply as the yes. Only the yes
changes the lists, after every other check passed.
"""

from __future__ import annotations

import json
import re
import tempfile
from datetime import datetime
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.ip_list import address_items
from crav1_2.names import TEMP_PREFIX
from crav1_2.paths import EVENT_LOGS
from crav1_2.redact import IpLists, load_ip_lists, redact_text
from crav1_2.repos import REPOS, merged
from crav1_2.repos import read as read_repos
from crav1_2.repos import to_bytes as repos_bytes
from crav1_2.starter_record import STARTER, replace as replace_rows
from crav1_2.starter_record import empty as empty_record
from crav1_2.starter_record import read as read_record
from crav1_2.starter_record import to_bytes as record_bytes
from crav1_2.schema import KINDS
from crav1_2.starter_check import span_of
from crav1_2.starter_decisions import plan_decisions
from crav1_2.starter_items import Hidden, find_items, unanswered_secrets
from crav1_2.starter_preview import preview_text, public, summary_text, two_pass_text
from crav1_2.starter_scan import OUTSIDE, people_finds, scan
from crav1_2.starter_verdict import (
    WHY_BINARY,
    WHY_TEXT,
    apply_outcome,
    citable,
    convert_file,
    copy_name_ok,
    entry_for,
    parse_verdicts,
    safe_name,
    store_problem,
)

KEYS = ("paths", "date", "verdicts", "notes", "outcomes", "decisions", "place", "flags", "answers", "questions",
        "policy")


def apply_word(repo: Path, words: list[str], payload: dict | None) -> dict:
    if words[:2] == ["yes", "from"] and len(words) == 3:
        return _write(repo, _from_folder(Path(words[2])))
    if words not in ([], ["yes"], ["two-pass"]):
        raise EngineError("Refused: starter apply takes yes, two-pass, or yes from <folder>.")
    payload = _payload(payload)
    if words == ["two-pass"]:
        return _two_pass(repo, payload)
    if words == ["yes"]:
        return _write(repo, payload)
    plan = build_plan(repo, payload)
    staged_preview(repo, plan)
    return {"wrote": False, "plan": public(plan), "text": preview_text(plan), "load": plan["load"]}


def _payload(payload: dict | None) -> dict:
    if not isinstance(payload, dict):
        raise EngineError("Refused: starter apply reads one JSON object with paths.")
    extra = sorted(set(payload) - set(KEYS))
    if extra:
        raise EngineError(f"Refused: starter apply has no field {extra[0]}. Fields: {', '.join(KEYS)}.")
    paths = payload.get("paths")
    if not isinstance(paths, list) or not paths or any(not isinstance(item, str) for item in paths):
        raise EngineError("Refused: paths must list what to scan.")
    return payload


# The plan.
def build_plan(repo: Path, payload: dict) -> dict:
    found = scan(repo, payload["paths"], keep_abs=True)
    lists = load_ip_lists(repo)
    date = str(payload.get("date") or datetime.now().astimezone().date().isoformat())
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise EngineError("Refused: date must be YYYY-MM-DD.")
    verdicts = parse_verdicts(repo, payload.get("verdicts"),
                              {item["entry"]["repo"]: item.get("_root") for item in found["repos"]})
    overrides = payload.get("outcomes") or {}
    if not isinstance(overrides, dict):
        raise EngineError("Refused: outcomes maps a path to a convert's result.")
    notes = _parse_notes(payload)
    record_now = read_record(repo)
    # A file judged worth storing that has no stored copy yet (cited instead last time, say for a secret? item
    # with no answer) is planned again on a rerun, so its item is asked again and a late answer is written
    # (2.0.0-alpha.20).
    has_copy = {(item.get("repo"), item["path"]) for item in (record_now or {}).get("stored") or []}
    rows, unchanged, decided, duplicates = [], [], [], []
    for row in found["files"]:
        if row.get("format") == "message":
            continue  # mail, chat and minutes go to add-to-sot
        verdict, reason, by = _resolve(row, verdicts)
        decided.append({"path": row["path"], "inside": row["inside"], "verdict": verdict, "reason": reason,
                        "by": by, "origin": row["origin"], "was": row.get("was"), "repo": row.get("repo"),
                        "rel": row.get("rel"), "sha256": row["sha256"]})
        owed = (record_now is not None and verdict in ("store", "convert") and citable(row)
                and (row.get("repo"), row.get("rel")) not in has_copy)
        if row.get("state") == "unchanged" and not owed and (not row.get("was") or row["was"]["verdict"] == verdict):
            unchanged.append(row["path"])
            decided[-1]["outcome"] = "cited" if verdict == "cite" else "unchanged"
            continue
        if row.get("duplicate_of") and verdict in ("store", "convert"):
            duplicates.append((row["path"], row["duplicate_of"]))
            continue
        item = _original(repo, row, verdict, reason, by, overrides.get(row["path"]))
        decided[-1]["fallback"] = item.get("fallback")
        decided[-1]["outcome"] = item["outcome"]
        rows.append(item)
    unused = sorted(set(overrides) - {row["source"] for row in rows} - set(unchanged))
    if unused:
        raise EngineError(f"Refused: outcomes names {unused[0]}, which the plan does not convert.")
    # Candidates in files that stay cited are never looked at, only counted (2.0.0-alpha.18).
    unread = {row["source"]: row["candidates"] for row in rows if row["outcome"] == "cited" and row.get("candidates")}
    # A file with an unanswered secret? item is cited instead before any copy is placed (2.0.0-alpha.20), so no
    # note is kept, or planned again, for a copy that is not written. The items of files are numbered first, so
    # the numbers match the full list below; the model's own flags come last there.
    early = find_items({**payload, "flags": []}, _texts([], rows))
    downgraded = _downgrade(rows, decided, unanswered_secrets(early["items"]))
    _bind_repos(notes, found["repos"])
    # Notes own no files (2.0.0-alpha.19): a stored copy lives with the note that quotes it.
    _home(notes, rows)
    notes, skipped = _drop_unchanged(repo, notes, found["files"], decided, found["rerun"], len(found["repos"]) > 1)
    state = _folded(repo)
    # A note in the log is added to, never planned again (2.0.0-alpha.20): new or changed know blocks, and a copy
    # stored now of a file it cites (a verdict changed, or a late answer). A changed source still starts a new note.
    changed = {row["path"] for row in found["files"] if row.get("state") in ("new", "changed")}
    notes, skipped, updates = _updates(notes, skipped, state, changed, len(found["repos"]) > 1, found["rerun"])
    notes += updates
    skipped_notes = [note["slug"] for note in skipped]
    _note_ids(repo, notes, date)
    _final_names(notes, repo)
    found_items = find_items(payload, _texts(notes, rows))
    _left_by_answer(rows, decided, found_items["items"])
    _locate_documents(notes)
    _cite_instead(notes, rows)
    # Addresses are looked for in what was stored or quoted before too, so keep once is asked again on every
    # rerun and an answer for a note skipped as unchanged still reaches the lists (2.0.0-alpha.19).
    kept_texts = _kept_texts(repo, record_now, skipped + updates, state, rows)
    addresses, listed = _addresses(payload, notes, rows, lists, kept_texts)
    pieces = [(row, piece) for row, piece, _label in _written(rows)]
    stored = {"files": len(pieces), "bytes": sum(row["size"] if piece is None else len(_text_of(row, piece).encode())
                                                 for row, piece in pieces)}
    decisions, conflicts, already = plan_decisions(payload, [note for note in notes if not note.get("existing")],
                                                   skipped + updates, state)
    asked = [{"text": _one_line(item.get("text"), "a question"), "where": str(item.get("where") or "")}
             for item in payload.get("questions") or []] + conflicts
    # A question already open in the log is not opened twice; the preview says how many.
    open_now = {" ".join(str(rec.get("text")).split()).casefold() for rec in (state.get("questions") or {}).values()
                if rec.get("status") == "open"}
    questions = [item for item in asked if " ".join(item["text"].split()).casefold() not in open_now]
    plan = {
        "date": date, "commit": found["commit"], "notes": notes, "originals": rows,
        "repos": found["repos"], "record": merged(read_repos(repo), found["repos"]),
        "record_now": record_now, "cited_in_place": _cited_in_place(decided, found["repos"]),
        "flags": found_items["items"], "removed": found_items["removed"], "_sure": found_items["_sure"],
        # The dropped-finds line counts distinct files that hold a candidate (2.0.0-alpha.19).
        "downgraded": downgraded, "unread": {"secret": sum(item.get("secret", 0) for item in unread.values()),
                                             "personal": sum(item.get("personal", 0) for item in unread.values()),
                                             "files": len([path for path, item in unread.items()
                                                           if item.get("secret") or item.get("personal")])},
        "decisions": decisions, "questions": questions, "unchanged": unchanged, "gone": found["gone"],
        "skipped": found["skipped"], "policy": payload.get("policy"),
        "handed": found["to_add_to_sot"], "rerun": found["rerun"], "policy_now": _policy_now(repo),
        "duplicates": duplicates, "position": _first_position(repo), "blockers": _blockers(repo, notes),
        "untracked": found.get("untracked") or [], "untracked_more": found.get("untracked_more", 0),
        "addresses": addresses, "listed_redact": listed, "ip_lists": lists,
        "verdicts": verdicts, "decided": decided, "skipped_notes": skipped_notes, "stored": stored,
        "not_applied": _not_applied(payload, found_items["items"], addresses),
        "already": {"decisions": already, "questions": len(asked) - len(questions)},
        # The second stage: what the model reads to answer the items (2.0.0-alpha.18).
        "load": (["candidates.md"] if found_items["items"] else []) + (["addresses.md"] if addresses else []),
    }
    # A copy stored earlier that holds an address on the redact list, or one answered redact now, is rewritten
    # by the yes; a passage already in the log cannot be, and is listed (2.0.0-alpha.20).
    plan["rewrites"], plan["logged_redact"] = _rewrites(kept_texts, lists, addresses)
    plan["starter_record"] = _new_record(plan, found)
    plan["records"] = _records(repo, plan)
    plan["changes"] = _changes(plan)
    # The preview shows it before the yes; the yes refuses with the same words (2.0.0-alpha.19).
    if any(row["outcome"] in ("stored", "converted") and not row.get("home") for row in rows):
        plan["blockers"].append("A stored copy is written with a note: add a note that quotes it.")
    plan["blockers"] += _changed_quotes(repo, plan)
    return plan


def _rewrites(kept: list[tuple[str, str, bool]], lists: IpLists,
              addresses: list[dict]) -> tuple[list[dict], list[str]]:
    """The stored copies the yes rewrites for the redact list, each with its places and new bytes, and the
    passages in the log that hold such an address (they stay as written)."""
    from crav1_2.redact import address_finds, redact_addresses  # noqa: PLC0415

    also = frozenset(item["address"] for item in addresses if item["answer"] == "redact")
    copies, logged = [], []
    for label, text, has_lines in kept:
        finds = [find for find in address_finds(text, lists)
                 if find["verdict"] == "redact" or (find["verdict"] != "never" and find["address"] in also)]
        if not finds:
            continue
        if not has_lines:
            logged.append(label)
            continue
        new, count = redact_addresses(text, lists, also)
        lines = sorted({find["line"] for find in finds})
        copies.append({"copy": label, "count": count, "places": [f"{label} L{line}" for line in lines],
                       "_data": new.encode("utf-8")})
    return copies, logged


def _changed_quotes(repo: Path, plan: dict) -> list[str]:
    """A cited quote the yes would change, so it would no longer match its source, said in plain words before
    the yes (2.0.0-alpha.20): the note and passage, the file and lines, and why."""
    from crav1_2.redact import address_finds  # noqa: PLC0415

    hidden = Hidden(plan)
    out = []
    for note in plan["notes"]:
        facts = None
        for number, passage in enumerate(_own_passages(note), 1):
            if not isinstance(passage, dict) or not passage.get("path") or not isinstance(passage.get("quote"), str):
                continue
            quote = passage["quote"]
            key = (note["slug"], "passage", number, "quote")
            if hidden.text(key, quote) == quote:
                continue
            facts = _verified(repo, plan, note) if facts is None else facts
            if number - 1 not in facts:
                continue  # not a fact: nothing checks it against its source
            why = [f"address {item['id']} ({item['address']}), answered redact" for item in plan["addresses"]
                   if item["answer"] == "redact" and item["address"] in quote]
            why += [f"an address on the project's redact list ({find['address']})"
                    for find in address_finds(quote, plan["ip_lists"]) if find["verdict"] == "redact"]
            why += [f"item {flag['id']} ({flag['kind']}), answered {flag['answer']}" for flag in plan["flags"]
                    if flag.get("_key") == key and flag["answer"] in ("redact", "secret")]
            why += [f"a {item['kind']} that is always removed" for item in plan["_sure"].get(key) or []]
            out.append(f"Note {note['slug']} passage {number} quotes {passage['path']} {passage.get('lines') or ''}"
                       .rstrip() + ", and that line holds " + ("; ".join(why) or "something the yes removes")
                       + ". The yes would change the quote, so it would not match its source: quote around it, "
                       "or cite other lines.")
    return out


MAX_CHANGED = 20  # changed lines the preview shows, then "... and N more"
LINE_WIDTH = 120


def _changes(plan: dict) -> list[str]:
    """Each line the yes changes, as it will be written (2.0.0-alpha.19): an exact secret removed, a secret or a
    personal item answered to be removed, an address on the redact list or answered redact. The removed value
    never shows: its marker stands in its place, and whatever is kept on the line is shown by kind only."""
    from crav1_2.redact import secret_spans  # noqa: PLC0415
    from crav1_2.starter_scan import people_spans  # noqa: PLC0415

    hidden = Hidden(plan)
    texts = [(label, row["source"], piece, _text_of(row, piece), True) for row, piece, label in _written(plan["originals"])]
    for note in plan["notes"]:
        for number, passage in enumerate(_own_passages(note), 1):
            if isinstance(passage, dict) and isinstance(passage.get("quote"), str):
                texts.append((f"note {note['slug']} passage {number}", note["slug"], ("passage", number, "quote"),
                              passage["quote"], False))
        for number, block in enumerate(note["know"], 1):
            for field in ("heading", "body"):
                if isinstance(block, dict) and isinstance(block.get(field), str):
                    texts.append((f"note {note['slug']} know {number}", note["slug"], ("know", number, field),
                                  block[field], False))
    out = []
    for label, owner, piece, text, has_lines in texts:
        key = (owner, piece) if has_lines else (owner, *piece)
        clean = hidden.text(key, text)
        if clean == text:
            continue
        before, after = text.splitlines(), clean.splitlines()
        pairs = list(zip(before, after)) if len(before) == len(after) else [("", line) for line in after]
        for number, (old, new) in enumerate(pairs, 1):
            if old == new:
                continue
            spans = [(start, end, f"[{kind}]") for kind, start, end in people_spans(new)]
            spans += [(item["start"], item["end"], f"[{item['kind']}]") for item in secret_spans(new)]
            for start, end, marker in sorted(spans, reverse=True):
                new = new[:start] + marker + new[end:]
            where = f"{label} L{number}" if has_lines else label
            out.append(f"{where}: {clip(new)}")
    return out


_MARKER = re.compile(r"\[[^\[\]\n]{1,60}\]")


def clip(line: str, width: int = LINE_WIDTH) -> str:
    """A long changed line cut to about ``width`` around its first marker, never inside one (2.0.0-alpha.20)."""
    if len(line) <= width:
        return line
    markers = [match.span() for match in _MARKER.finditer(line)]
    first = markers[0] if markers else (0, 0)
    start = 0 if first[1] <= width - 3 else max(0, first[0] - width // 3)
    end = start + width - (3 if start == 0 else 6)
    for left, right in markers:
        if left < end < right:
            end = right  # the marker is shown whole
    return ("..." if start else "") + line[start:end] + ("..." if end < len(line) else "")


def _not_applied(payload: dict, items: list[dict], addresses: list[dict]) -> list[str]:
    """An answer the plan has no item for is said, never dropped in silence (2.0.0-alpha.20)."""
    known = {item["id"] for item in items} | {item["id"] for item in addresses}
    given = sorted({str(key) for key in payload.get("answers") or {}} - known,
                   key=lambda key: (key[:1].isalpha(), int(re.sub(r"\D", "", key) or 0), key))
    return [f"answer {key}: no item {key} in this plan; nothing is done with it" for key in given]


def _cited_in_place(decided: list[dict], planned: list[dict]) -> list[dict]:
    """Per repo: how many files stay cited in place and the commit they are read at (2.0.0-alpha.19)."""
    out = []
    for item in planned:
        name = item["entry"]["repo"]
        count = sum(1 for row in decided if row.get("repo") == name and row.get("outcome") == "cited")
        out.append({"repo": name, "files": count, "commit": item["entry"].get("commit")})
    return out


def _new_record(plan: dict, found: dict) -> dict:
    """The starter's record the yes writes (2.0.0-alpha.19): the verdicts as given, each stored copy with its
    source and hash, and, for a repo with no git, every listed file's hash. Earlier entries stay unless replaced."""
    now = plan["record_now"] or empty_record()
    given = [{"repo": item["repo"], "path": item["rel"], "verdict": item["verdict"], "reason": item["reason"]}
             for item in plan["verdicts"]]
    if plan["record_now"] is None:
        # An alpha.18 project: a verdict its manifests kept, other than cite, becomes the file's own entry.
        given += [{"repo": item["repo"], "path": item["rel"], "verdict": item["verdict"], "reason": item["reason"]}
                  for item in plan["decided"] if item["by"] == "was" and item["verdict"] != "cite" and item["rel"]]
    stored = [{"repo": row.get("repo"), "path": row.get("rel") or row["name"], "sha256": row["sha256"],
               "copy": copy} for note in plan["notes"] for row in note["rows"] for copy in row.get("copies") or []]
    again = {(item["repo"], item["path"]) for item in stored}
    kept = [item for item in now["stored"] if (item.get("repo"), item["path"]) not in again]
    no_git = {item["entry"]["repo"] for item in found["repos"] if not item["entry"].get("commit")}
    files = [{"repo": row["repo"], "path": row["rel"], "sha256": row["sha256"]}
             for row in plan["decided"] if row.get("repo") in no_git and row.get("rel")]
    return {"verdicts": replace_rows(now["verdicts"], given), "stored": replace_rows(kept, stored),
            "files": replace_rows(now["files"], files, key=lambda item: (item["repo"], item["path"]))}


def _resolve(row: dict, verdicts: list[dict]) -> tuple[str, str, str]:
    """The verdict, its reason, and what decided it: an entry's path, ``was`` (the last run's verdict),
    ``default`` (cite), or ``as-asked`` (a file with no commit to cite, which keeps the alpha.17 defaults)."""
    if not citable(row):
        entry = entry_for(row["path"], verdicts, files_only=True)
        if entry is None:
            word = "store" if row["text"] else "convert" if row.get("convertible") else "leave-out"
            return word, "", "as-asked"
        if entry["verdict"] == "cite":
            raise EngineError(f"Refused: {row['path']} has no commit to cite (outside the repo, or not tracked): "
                              "store, convert or leave it out.")
        return entry["verdict"], entry["reason"], entry["path"]
    entry = entry_for(row["path"], verdicts)
    if entry is not None:
        return entry["verdict"], entry["reason"], entry["path"]
    if row.get("was") and row["was"]["verdict"] != "cite":
        return row["was"]["verdict"], row["was"]["reason"], "was"
    # An earlier cite is the default again: the table reads the same on every run.
    return "cite", (row.get("was") or {}).get("reason", ""), "default"


def _bind_repos(notes: list[dict], planned: list[dict]) -> None:
    """Each cited passage names the scanned repo it points into (2.0.0-alpha.19): ``repo`` may be left out when
    one repo is scanned. The script copies the commit read from the entry; the model never types one."""
    by_name = {item["entry"]["repo"]: item for item in planned}
    for note in notes:
        for number, passage in enumerate(note["passages"], 1):
            if not isinstance(passage, dict) or not passage.get("path"):
                continue
            name = passage.get("repo")
            if name is None and len(by_name) == 1:
                name = next(iter(by_name))
            if name not in by_name:
                known = ", ".join(sorted(by_name)) or "none was scanned"
                raise EngineError(f"Refused: passage {number} in note {note['slug']} cites a path; name its repo "
                                  f"({known}).")
            entry = by_name[name]["entry"]
            passage["repo"] = name
            passage.pop("commit", None)
            if entry.get("commit"):
                passage["commit"] = entry["commit"]
            note["roots"] = {**note.get("roots", {}), name: by_name[name].get("_root")}


def _original(repo: Path, row: dict, verdict: str, reason: str, by: str, override: object) -> dict:
    name = Path(row["path"]).name
    item = {"source": row["path"], "inside": row["inside"], "sha256": row["sha256"], "name": name, "note": "",
            "verdict": verdict, "reason": reason, "by": by, "binary": not row["text"], "format": row.get("format"),
            "committed": row.get("committed", False), "size": row["size"], "_abs": row["_abs"],
            "repo": row.get("repo"), "rel": row.get("rel"), "commit": row.get("commit"),
            "citable": citable(row), "text": row["text"], "_root": row.get("_root"), "state": row.get("state")}
    if row.get("candidates"):
        item["candidates"] = row["candidates"]
    can_cite = item["citable"]

    def cite(why: str | None = None) -> None:
        item.update(outcome="cited", note=f"cited instead: {why}" if why else "")
        if why:
            item["fallback"] = why

    def fall(why: str) -> None:
        """A file with no commit to cite that a verdict could not take keeps the alpha.17 default."""
        item["fallback"] = why
        if row["text"]:
            item.update(outcome="stored", name=safe_name(name))
        elif row.get("convertible"):
            item.update(convert_file(repo, row))
        else:
            item.update(outcome="left-out", description=_image_default(item))

    if override is not None and verdict != "convert" and can_cite:
        raise EngineError(f"Refused: outcomes for {row['path']} hold a convert's result; give it the verdict convert.")
    if verdict == "cite":
        cite()
    elif verdict == "store":
        problem = store_problem(row)
        if problem is None:
            item.update(outcome="stored", name=name if can_cite else safe_name(name))
        elif can_cite:
            cite(problem)
        elif problem == WHY_BINARY:
            fall(problem)
        else:
            item.update(outcome="left-out", fallback=problem, description=f"a text file {problem}, not copied")
    elif verdict == "convert":
        if row["text"]:
            cite(WHY_TEXT) if can_cite else fall(WHY_TEXT)
        elif isinstance(override, dict) and (override.get("text_file") or override.get("outcome") == "left-out"):
            item["outcome"] = "left-out"  # the model's own text, or its own call after viewing: set below
        elif row.get("convertible"):
            got = convert_file(repo, row)
            if got["outcome"] == "converted":
                item.update(got)
            elif can_cite:
                cite(got["reason"])
            else:
                item.update(outcome="left-out", description=got["description"])
        elif can_cite:
            cite(f"no converter for a {row.get('format') or 'binary'} file; give text_file in outcomes")
        else:
            item.update(outcome="left-out", description=_image_default(item))
    else:
        item.update(outcome="left-out", description=reason or _image_default(item, "left out at your verdict"))
    if override is not None:
        apply_outcome(item, override)
    if item["outcome"] == "left-out":
        _description(item)
    return item


def _image_default(item: dict, other: str = "") -> str:
    if item.get("format") == "image":
        return f"[Image left out: {item['name']}, not viewed]"
    return other or f"a {item.get('format') or 'binary'} file with no faithful text form"


def _description(item: dict) -> None:
    text = " ".join(str(item.get("description") or "").split())
    if not text:
        raise EngineError(f"Refused: {item['name']} is left out and needs a description.")
    if people_finds(text) or redact_text(text)[1]:
        raise EngineError(f"Refused: the description of {item['name']} carries personal data or a secret.")
    item["description"] = text
    item["note"] = (f"{OUTSIDE}; " if not item["inside"] else "") + text


def _parse_notes(payload: dict) -> list[dict]:
    notes = []
    for raw in payload.get("notes") or []:
        if not isinstance(raw, dict):
            raise EngineError("Refused: a note is an object.")
        if "sources" in raw:
            raise EngineError("Refused: notes own no files (2.0.0-alpha.19): drop sources. Verdicts say what is "
                              "stored; a stored copy lives with the note that quotes it.")
        extra = sorted(set(raw) - {"slug", "title", "kinds", "passages", "know"})
        if extra:
            raise EngineError(f"Refused: a note has no field {extra[0]}.")
        slug = str(raw.get("slug") or "")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise EngineError("Refused: a note needs a hyphen-only slug.")
        kinds = raw.get("kinds") or ["document"]
        if not isinstance(kinds, list) or any(kind not in KINDS for kind in kinds):
            raise EngineError("Refused: note kinds are " + ", ".join(KINDS) + ".")
        passages = raw.get("passages")
        if not isinstance(passages, list) or not passages:
            raise EngineError(f"Refused: note {slug} needs at least one passage.")
        # A code passage on one line may say L58; the log keeps the span form, L58-L58 (2.0.0-alpha.18).
        passages = [{**item, "lines": span_of(item["lines"]) or item["lines"]}
                    if isinstance(item, dict) and isinstance(item.get("lines"), str) else item for item in passages]
        notes.append({"slug": slug, "title": _one_line(raw.get("title") or slug, "a title"), "kinds": list(kinds),
                      "passages": passages, "know": list(raw.get("know") or []), "rows": []})
    return notes


def _home(notes: list[dict], rows: list[dict]) -> None:
    """Where each stored or converted copy is written (2.0.0-alpha.19): with the first note that has a document
    passage quoting it, else with the run's first note. Notes own no files: this only places the copy."""
    for row in rows:
        if row["outcome"] not in ("stored", "converted"):
            continue
        texts = [_text_of(row, piece) for _row, piece, _label in _written([row])]
        owner = next((note for note in notes for passage in note["passages"]
                      if isinstance(passage, dict) and not passage.get("path") and isinstance(passage.get("quote"), str)
                      and passage["quote"].strip() and any(passage["quote"] in text for text in texts)), None)
        # Else the note that cites the file in place (2.0.0-alpha.20): a verdict changed from cite to store.
        owner = owner or next((note for note in notes for passage in note["passages"]
                               if isinstance(passage, dict) and passage.get("path") == row.get("rel")
                               and passage.get("repo", row.get("repo")) == row.get("repo")), None)
        # No passage quotes or cites it: it goes with the first note, and the preview says so (2.0.0-alpha.20).
        row["unquoted"] = owner is None
        owner = owner or (notes[0] if notes else None)
        if owner is not None:
            owner["rows"].append(row)
            row["home"] = owner["slug"]


def _drop_unchanged(repo: Path, notes: list[dict], files: list[dict], decided: list[dict],
                    rerun: bool, many: bool) -> tuple[list, list]:
    """On a rerun, a note is skipped when it has no copy to write, the files its passages cite are unchanged
    (verdicts included) and its passages are all in the log already: the same plan run twice writes once."""
    if not rerun:
        return notes, []
    verdict = {item["path"]: item["verdict"] for item in decided}
    moved = {row["path"] for row in files if row.get("state") in ("new", "changed")
             or (row.get("was") and row["was"]["verdict"] != verdict.get(row["path"], row["was"]["verdict"]))}
    known = _logged_quotes(repo)
    kept, skipped = [], []
    for note in notes:
        cited = {f"{item['repo']}:{item['path']}" if many else item["path"]
                 for item in note["passages"] if isinstance(item, dict) and item.get("path")}
        quotes = {str(item.get("quote") or "") for item in note["passages"] if isinstance(item, dict)}
        (kept if note["rows"] or cited & moved or not quotes <= known else skipped).append(note)
    return kept, skipped


def _note_ids(repo: Path, notes: list[dict], date: str) -> None:
    """Each note's id, as add-to-sot will give it: the date and slug, numbered when taken (2.0.0-alpha.19). The
    stored copies' paths and the document passages' pointers use it."""
    from crav1_2.add_to_sot import fresh_note_id  # noqa: PLC0415

    taken = set(_folded(repo).get("notes") or {})
    for note in notes:
        if note.get("existing"):
            note["id"] = note["existing"]  # a note in the log keeps its id and folder (2.0.0-alpha.20)
            continue
        note["id"] = fresh_note_id(repo, taken, date, note["slug"])
        taken.add(note["id"])


def _folded(repo: Path) -> dict:
    if not (repo / EVENT_LOGS[0]).is_file():
        return {"notes": {}, "decisions": {}}
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415

    return fold_events(read_events(repo))


def _locate_documents(notes: list[dict]) -> None:
    """A document passage points at the stored copy that holds its quote, and the lines (2.0.0-alpha.19)."""
    copies = [(copy, _text_of(row, piece)) for note in notes for row in note["rows"]
              for (_row, piece, _label), copy in zip(_written([row]), row.get("copies") or [])]
    for note in notes:
        for passage in note["passages"]:
            # A note in the log has a cited passage found in a copy stored now too (2.0.0-alpha.20).
            if (not isinstance(passage, dict) or (passage.get("path") and not note.get("existing"))
                    or not isinstance(passage.get("quote"), str)):
                continue
            passage.pop("copy", None)
            passage.pop("copy_lines", None)
            quote = passage["quote"]
            for copy, text in copies:
                if quote.strip() and "\n" not in quote and quote in text:
                    line = text.count("\n", 0, text.index(quote)) + 1
                    passage.update(copy=copy, copy_lines=f"L{line}-L{line}")
                    break


def _cite_instead(notes: list[dict], rows: list[dict]) -> None:
    """A document passage whose file ends up cited instead (2.0.0-alpha.20) keeps its location like any cited
    passage: the repo, the path, the line and the commit read, so it links and gets its fact. Only a file meant
    to be stored is looked in: one cited by its verdict was never quoted as a document."""
    instead = [row for row in rows if row["outcome"] == "cited" and row.get("fallback") and row.get("text")
               and row.get("citable") and row.get("rel")]
    if not instead:
        return
    for note in notes:
        for number, passage in enumerate(note["passages"]):
            if not isinstance(passage, dict) or passage.get("path") or passage.get("copy"):
                continue
            quote = passage.get("quote")
            if not isinstance(quote, str) or not quote.strip() or "\n" in quote:
                continue
            for row in instead:
                try:
                    text = _text_of(row)
                except (OSError, UnicodeError):
                    continue
                if quote not in text:
                    continue
                line = text.count("\n", 0, text.index(quote)) + 1
                cited = {"repo": row["repo"], "path": row["rel"], "lines": f"L{line}-L{line}", "quote": quote}
                if row.get("commit"):
                    cited["commit"] = row["commit"]
                if passage.get("label"):
                    cited["label"] = passage["label"]  # read by the plan only: a decision or open point is no fact
                note["passages"][number] = cited
                note["roots"] = {**note.get("roots", {}), row["repo"]: row.get("_root")}
                break


def _logged_quotes(repo: Path) -> set[str]:
    """Every passage quote already in the log, as written."""
    if not (repo / EVENT_LOGS[0]).is_file():
        return set()
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415

    notes = fold_events(read_events(repo)).get("notes") or {}
    return {str(item.get("quote") or "") for rec in notes.values() for item in rec.get("passage_list") or []}


def _final_names(notes: list[dict], repo: Path | None = None) -> None:
    """The names the yes writes, numbered on a clash, one counter per note in write order (2.0.0-alpha.17). The
    preview, the manifest, the note's Originals line and the write all use these."""
    for note in notes:
        names: dict[str, int] = {}
        if note.get("existing") and repo is not None:
            # A copy added to a note in the log never takes the name of one already in its folder (2.0.0-alpha.20).
            folder = repo / "sot" / "originals" / note["existing"]
            names = {path.name: 1 for path in folder.iterdir() if path.is_file()} if folder.is_dir() else {}
        for row in note["rows"]:
            if row["outcome"] == "stored":
                row["final"] = [_flat(row["name"], names)]
            elif row["outcome"] == "converted":
                row["final"] = [_flat(name, names) for name in row["names"]]
                planned = "to " + ", ".join(row["names"])
                if row["note"].startswith(planned):
                    row["note"] = "to " + ", ".join(row["final"]) + row["note"][len(planned):]
            for name in row.get("final") or []:
                if not copy_name_ok(name):
                    from crav1_2.add_to_sot import copy_name_refusal  # noqa: PLC0415

                    raise EngineError(copy_name_refusal(name))
            row["copies"] = [f"sot/originals/{note['id']}/{name}" for name in row.get("final") or []]


def _flat(name: str, names: dict[str, int]) -> str:
    """A flat file name; a second source with the same name gets a numbered prefix."""
    count = names.get(name, 0) + 1
    names[name] = count
    return name if count == 1 else f"{count:02d}-{name}"


def _text_of(row: dict, piece: int | None = None) -> str:
    """A written text, read once and kept: a stored original as its bytes decode (a byte-order mark and CRLF
    stay), or one converted piece."""
    cache = row.setdefault("_text", {})
    if piece not in cache:
        path = row["_abs"] if piece is None else row["texts"][piece]
        cache[piece] = Path(path).read_bytes().decode("utf-8")
    return cache[piece]


def _written(rows: list[dict]):
    """Each text the yes writes from a file, as (row, piece, label): None for a stored original, the index of a
    converted piece."""
    for row in rows:
        if row["outcome"] == "stored":
            yield row, None, row["source"] if row["inside"] else row["name"]
        elif row["outcome"] == "converted":
            for index, name in enumerate(row.get("final") or row["names"]):
                yield row, index, name


def _note_texts(notes: list[dict]):
    """Each note's passages and know blocks as (note, number, kind, text)."""
    for note in notes:
        for number, passage in enumerate(_own_passages(note), 1):
            if isinstance(passage, dict):
                yield note, number, "passage", "\n".join(str(passage[key]) for key in ("who", "quote", "answers")
                                                         if isinstance(passage.get(key), str))
        for number, block in enumerate(note["know"], 1):
            if isinstance(block, dict):
                yield note, number, "know", "\n".join(str(block[key]) for key in ("heading", "body")
                                                      if isinstance(block.get(key), str))


def _own_passages(note: dict) -> list:
    """The passages the yes writes for a note: none for a note already in the log, which keeps its own."""
    return [] if note.get("existing") else note["passages"]


def _updates(kept: list[dict], skipped: list[dict], state: dict, changed: set[str], many: bool,
             rerun: bool) -> tuple[list[dict], list[dict], list[dict]]:
    """On a rerun (2.0.0-alpha.20) a plan note resolves to the note in the log of the same slug that holds all
    its passages. Its know blocks are checked as a new note's are, so a malformed one is refused, never dropped.
    A new or changed block is added to that note (a changed one, same heading, replaces the earlier block), and
    so is a copy stored now of a file it quotes or cites. A note whose cited or stored file changed is a new
    note, as before. Returns the new notes, the notes skipped and the notes to add to."""
    from crav1_2.add_to_sot import know_blocks  # noqa: PLC0415  the one know check
    from crav1_2.starter_decisions import existing_note  # noqa: PLC0415

    if not rerun:
        return kept, skipped, []
    fresh_notes, still, updates = [], [], []
    for note in skipped + kept:
        is_kept = any(note is item for item in kept)
        blocks = know_blocks(note["know"], len(note["passages"]), where=f" in note {note['slug']}")
        rec = existing_note(state, note)
        cited = {f"{item['repo']}:{item['path']}" if many else item["path"]
                 for item in note["passages"] if isinstance(item, dict) and item.get("path")}
        if rec is None or (is_kept and (cited & changed or any(row.get("state") in ("new", "changed")
                                                               for row in note["rows"]))):
            (fresh_notes if is_kept else still).append(note)
            continue
        logged = {(_folded_words(block["heading"]), block["body"]) for block in rec.get("know") or []}
        fresh = [(raw, block) for raw, block in zip(note["know"], blocks)
                 if (_folded_words(block["heading"]), block["body"]) not in logged]
        if not fresh and not note["rows"]:
            still.append(note)
            continue
        headings = {_folded_words(block["heading"]) for _raw, block in fresh}
        replaced = []
        for block in rec.get("know") or []:
            if _folded_words(block["heading"]) in headings and block["heading"] not in replaced:
                replaced.append(block["heading"])
        note.update(existing=rec["note"], know=[raw for raw, _block in fresh], know_replaced=replaced)
        updates.append(note)
    return fresh_notes, still, updates


def _folded_words(text: object) -> str:
    return " ".join(str(text).split()).casefold()


def _addresses(payload: dict, notes: list[dict], rows: list[dict], lists: IpLists,
               kept: list[tuple[str, str, bool]]) -> tuple[list[dict], dict]:
    """The address items (2.0.0-alpha.17), answered in ``answers`` by their A numbers, and where redact-list
    addresses are removed, in every text the yes writes. ``kept`` is text stored or quoted by an earlier yes: its
    addresses are items too, though nothing there is rewritten. The rule and the answers are add-to-sot's too."""
    texts = [(label, _text_of(row, piece), True) for row, piece, label in _written(rows)]
    texts += [(f"note {note['slug']} {kind} {number}", text, False) for note, number, kind, text in _note_texts(notes)]
    items, _listed = address_items(texts + kept, lists, payload.get("answers") or {})
    return items, address_items(texts, lists, {})[1]


def _kept_texts(repo: Path, record: dict | None, skipped: list[dict], state: dict,
                rows: list[dict]) -> list[tuple[str, str, bool]]:
    """What an earlier yes stored or quoted and this one does not write again: each stored copy (from the
    starter's record, or every copy beside an alpha.18 manifest) and the passages of each note skipped as
    unchanged, read from the log."""
    from crav1_2.starter_decisions import existing_note  # noqa: PLC0415

    again = {copy for row in rows for copy in row.get("copies") or []}
    if record is not None:
        copies = sorted({item["copy"] for item in record["stored"]})
    else:
        base = repo / "sot" / "originals"
        copies = sorted(path.relative_to(repo).as_posix() for path in base.glob("*/*")
                        if path.is_file() and path.name != "MANIFEST.tsv"
                        and (path.parent / "MANIFEST.tsv").is_file()) if base.is_dir() else []
    out = []
    for rel in copies:
        path = repo / rel
        if rel not in again and path.is_file():
            out.append((rel, path.read_bytes().decode("utf-8", errors="replace"), True))
    for note in skipped:
        rec = existing_note(state, note)
        for number, passage in enumerate((rec or {}).get("passage_list") or [], 1):
            out.append((f"note {rec['note']} passage {number}", str(passage.get("quote") or ""), False))
        for number, block in enumerate((rec or {}).get("know") or [], 1):
            out.append((f"note {rec['note']} know {number}", f"{block['heading']}\n{block['body']}", False))
    return out


def _texts(notes: list[dict], rows: list[dict]) -> list[dict]:
    """Every text the yes writes or quotes, where candidates are looked for: stored and converted originals,
    then each passage quote and know block. A file cited instead for an unanswered item is still read here, so
    the item keeps its number and is asked again (2.0.0-alpha.20); a note in the log adds only its know blocks."""
    shown = [{**row, "outcome": row["downgraded"]} if row.get("downgraded") else row for row in rows]
    out = [{"key": (row["source"], piece), "label": label, "text": _text_of(row, piece), "lines": True,
            "source": row["source"], "piece": piece} for row, piece, label in _written(shown)]
    for note in notes:
        for number, passage in enumerate(_own_passages(note), 1):
            if isinstance(passage, dict) and isinstance(passage.get("quote"), str):
                out.append({"key": (note["slug"], "passage", number, "quote"), "text": passage["quote"],
                            "label": f"note {note['slug']} passage {number}", "lines": False, "note": note["slug"],
                            "passage": number})
        for number, block in enumerate(note["know"], 1):
            for field in ("heading", "body"):
                if isinstance(block, dict) and isinstance(block.get(field), str):
                    out.append({"key": (note["slug"], "know", number, field), "text": block[field],
                                "label": f"note {note['slug']} know {number}", "lines": False, "note": note["slug"],
                                "people": False})
    return out


def _downgrade(rows: list[dict], decided: list[dict], waiting: dict[str, int]) -> list[str]:
    """A stored or converted file with a secret? item that has no answer is cited instead (2.0.0-alpha.18):
    nothing is rewritten on a guess. A file with no commit to cite stays, and the yes waits for the answer."""
    out = []
    for row in rows:
        count = waiting.get(row["source"])
        if count and row["outcome"] in ("stored", "converted") and row["citable"]:
            why = f"{count} secret? item{'s' if count != 1 else ''} with no answer"
            # ``downgraded`` keeps what it would have been, so its items keep their numbers.
            row.update(outcome="cited", note=f"cited instead: {why}", fallback=why, final=[], copies=[],
                       downgraded=row["outcome"])
            for item in decided:
                if item["path"] == row["source"]:
                    item.update(fallback=why, outcome="cited")
            out.append(row["source"])
    return out


def _left_by_answer(rows: list[dict], decided: list[dict], items: list[dict]) -> None:
    """A file with an item answered ``leave-out`` is left out whole, in the plan, so the preview, the record and
    the yes agree. The names the others got stay: a left-out file does not renumber them."""
    left = {item["source"] for item in items if item["answer"] == "leave-out" and item.get("source")}
    for row in rows:
        if row["source"] in left and row["outcome"] in ("stored", "converted"):
            row.update(outcome="left-out", verdict="leave-out", reason="left out at your answer", final=[], copies=[],
                       description=f"a {row.get('format') or 'text'} file left out at your answer")
            _description(row)
            for item in decided:
                if item["path"] == row["source"]:
                    item["outcome"] = "left-out"


def _blockers(repo: Path, notes: list[dict]) -> list[str]:
    """What the yes would refuse for, found now (2.0.0-alpha.17): the added_by check add-to-sot runs per note."""
    from crav1_2.add_to_sot import added_by_problem  # noqa: PLC0415  the one check, not a copy

    found: list[str] = []
    for note in notes:
        problem = added_by_problem(repo, [item for item in note["passages"] if isinstance(item, dict)])
        if problem and problem.removeprefix("Refused: ") not in found:
            found.append(problem.removeprefix("Refused: "))
    return found


def _first_position(repo: Path) -> dict | None:
    """The first scan.done (2.0.0-alpha.15): later imports of source changes start after it."""
    from crav1_2.source_apply import first_position  # noqa: PLC0415

    return first_position(repo)


def _policy_now(repo: Path) -> dict | None:
    """The latest policy.set in the log, or None. The log keeps the history."""
    if not (repo / EVENT_LOGS[0]).is_file():
        return None
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415

    return fold_events(read_events(repo)).get("policy")


def _one_line(value: object, what: str) -> str:
    text = str(value or "").strip()
    if not text or "\n" in text or "\r" in text:
        raise EngineError(f"Refused: {what} must be one line.")
    return text


# Two-pass mode.
def _two_pass(repo: Path, payload: dict) -> dict:
    plan = build_plan(repo, payload)
    staged_preview(repo, plan)
    folder = Path(tempfile.mkdtemp(prefix=f"{TEMP_PREFIX}starter-"))
    (folder / "plan.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    open_flags = [flag for flag in plan["flags"] if not flag["answer"]]
    open_addresses = [item for item in plan["addresses"] if not item["answer"]]
    (folder / "questions.md").write_text(two_pass_text(open_flags, open_addresses), encoding="utf-8")
    blank = {flag["id"]: None for flag in open_flags} | {item["id"]: None for item in open_addresses}
    (folder / "answers.json").write_text(json.dumps({"answers": blank}, indent=2) + "\n", encoding="utf-8")
    text = (preview_text(plan) + f"\nPass 1 wrote the plan and {len(open_flags)} questions to {folder}. "
            f"Answer them in answers.json there, then run `python -m crav1_2 starter apply yes from {folder}`.\n")
    return {"wrote": False, "folder": str(folder), "questions": len(open_flags), "text": text}


def _from_folder(folder: Path) -> dict:
    plan_file = folder.expanduser() / "plan.json"
    if not plan_file.is_file():
        raise EngineError(f"Refused: the plan in {folder} is gone. Ask the questions again: "
                          "run `starter apply two-pass`.")
    payload = _payload(json.loads(plan_file.read_text(encoding="utf-8")))
    answers_file = folder.expanduser() / "answers.json"
    if answers_file.is_file():
        given = json.loads(answers_file.read_text(encoding="utf-8")).get("answers") or {}
        payload["answers"] = {**(payload.get("answers") or {}),
                              **{key: value for key, value in given.items() if value is not None}}
    return payload


# The write.
def _write(repo: Path, payload: dict) -> dict:
    from crav1_2.starter_write import place, stage  # noqa: PLC0415

    plan = build_plan(repo, payload)
    from crav1_2.ip_list import address_changes  # noqa: PLC0415

    if not (plan["notes"] or plan["questions"] or plan["records"] or plan["decisions"] or plan["rewrites"]
            or address_changes(plan["addresses"])):
        return {"wrote": False, "text": preview_text(plan)}
    # An item in a file cited instead is not written, so it does not wait.
    waiting = [flag["id"] for flag in plan["flags"] if not flag["answer"] and flag.get("source") not in
               plan["downgraded"]]
    if waiting:
        raise EngineError(f"Refused: flagged item{'s' if len(waiting) > 1 else ''} {', '.join(waiting)} "
                          "have no answer yet. Answer them, then say yes.")
    if plan["blockers"]:
        raise EngineError("Refused: " + plan["blockers"][0])  # before anything is written, as the preview said
    # Everything is built and checked in memory first, then put in place with the log append last; a failure
    # while placing undoes all of it (2.0.0-alpha.19).
    staged = stage(repo, plan, notes_text=lambda plan, note, hidden, redacted:
                   _note_payload(repo, plan, note, hidden, redacted), update_text=_update_built)
    placed = place(repo, staged)
    appended = placed["lines_after"] - placed["lines_before"]
    written = [rel for rel, _data in staged["files"]]
    records = [rel for rel, _data in staged["records"]]
    from crav1_2.paths import SETTINGS  # noqa: PLC0415

    return {"wrote": True, "notes": list(staged["note_ids"].values()), "paths": written + records,
            "events": appended,
            "text": summary_text({**plan, "records_written": [rel for rel in records if rel != SETTINGS]},
                                 staged["note_ids"], written, staged["redacted"], staged["events"],
                                 staged["sources"], staged["added"], appended)}


def _note_payload(repo: Path, plan: dict, note: dict, hidden: Hidden, redacted: dict) -> tuple[dict, list, list]:
    """One planned note as the add-to-sot payload, its originals as written, and the passages verified."""
    originals = _note_originals(note, hidden, redacted)
    payload = {
        "title": note["title"], "date": plan["date"], "slug": note["slug"],
        "extractor": {"passages": _clean_passages(note, hidden),
                      "know": [hidden.block(block, {field: (note["slug"], "know", number, field)
                                                    for field in ("heading", "body")})
                               for number, block in enumerate(note["know"], 1)]},
        "originals": [{"name": name, "text": text} for name, text, *_rest in originals],
    }
    # The plan already applied the address rules and removed the secrets by place; add-to-sot does neither
    # again, so a find answered not-secret stays as written.
    return payload, originals, _verified(repo, plan, note)


def staged_preview(repo: Path, plan: dict) -> None:
    """The preview stages what the yes would write and drops it: the same checks, the same refusals
    (2.0.0-alpha.19). A plan the yes would refuse for a blocker shows the blocker instead."""
    if plan["blockers"]:
        return
    from crav1_2.starter_write import stage  # noqa: PLC0415

    stage(repo, plan, notes_text=lambda plan, note, hidden, redacted: _note_payload(repo, plan, note, hidden,
                                                                                     redacted),
          update_text=_update_built)


def _update_built(plan: dict, note: dict, hidden: Hidden, redacted: dict, state: dict) -> dict:
    """A note already in the log, added to (2.0.0-alpha.20): one ``note.extended`` with its new know blocks (a
    changed one replaces the block of the same heading) and the stored copies written into its folder. Its
    passages stay as they are; a know block cites them by quote."""
    from crav1_2.starter_decisions import event  # noqa: PLC0415

    rec = state["notes"][note["existing"]]
    by_quote = {item.get("quote"): item["id"] for item in rec.get("passage_list") or []}
    know = []
    for number, block in enumerate(note["know"], 1):
        clean = hidden.block(block, {field: (note["slug"], "know", number, field) for field in ("heading", "body")})
        cites = []
        for index in block.get("cites") or []:
            pid = by_quote.get(str(note["passages"][index].get("quote") or ""))
            if pid and pid not in cites:
                cites.append(pid)
        know.append({"heading": clean["heading"].strip(), "body": clean["body"], "cites": cites,
                     "inferred": not cites})
    originals = _note_originals(note, hidden, redacted)
    written = {f"sot/originals/{rec['note']}/{name}" for name, *_rest in originals}
    located, facts = {}, []
    has_fact = {fact.get("passage") for fact in (state.get("facts") or {}).values() if fact.get("note") == rec["note"]}
    logged = {item["id"]: item for item in rec.get("passage_list") or []}
    for passage in note["passages"]:
        pid = by_quote.get(passage.get("quote")) if isinstance(passage, dict) else None
        if pid is None or passage.get("copy") not in written or logged[pid].get("copy") == passage["copy"]:
            continue
        located[pid] = {"copy": passage["copy"], "lines": passage["copy_lines"]}
        if pid not in has_fact and logged[pid].get("label") not in ("decision", "open", "todo"):
            facts.append(pid)  # found word for word in the copy: a passage with no fact yet gets one
    data: dict = {"note": rec["note"], "passages": 0, "passage_list": []}
    if originals:
        data["files"] = [name for name, *_rest in originals]
    if know:
        data["know"] = know
    if note.get("know_replaced"):
        data["know_replaced"] = list(note["know_replaced"])
    if located:
        data["located"] = located
    events = [event("note.extended", data)]
    from crav1_2.add_to_sot import next_facts  # noqa: PLC0415

    for fact_id, pid in zip(next_facts(state, len(facts)), facts):
        events.append(event("fact.cited", {"fact": fact_id, "note": rec["note"], "passage": pid,
                                           "quote": logged[pid]["quote"], "weak": logged[pid].get("weak")}))
    return {"events": events, "note_id": rec["note"],
            "originals": [(name, text.encode("utf-8")) for name, text, *_rest in originals],
            "planned": originals, "passage_list": rec.get("passage_list") or []}


def _records(repo: Path, plan: dict) -> list[tuple[str, bytes]]:
    """The two script-owned records the yes writes, each only when its bytes change."""
    out = []
    for rel, data in ((REPOS, repos_bytes(plan["record"])), (STARTER, record_bytes(plan["starter_record"]))):
        if not (repo / rel).is_file() or (repo / rel).read_bytes() != data:
            out.append((rel, data))
    return out


def _verified(repo: Path, plan: dict, note: dict) -> list[int]:
    """The passages the engine finds word for word in their source (2.0.0-alpha.17): a code passage at its
    path and lines, a document passage in one of the note's stored or converted texts. Each becomes a fact. A
    passage that states a decision, an open point or a todo is not a fact, and neither is one no check finds."""
    from crav1_2.starter_check import quotes  # noqa: PLC0415  the same check `starter check` runs

    picks = {item["passage"] for item in plan["decisions"] if item["note"] == note["slug"]}
    out = []
    for index, passage in enumerate(note["passages"]):
        if not isinstance(passage, dict) or index + 1 in picks or passage.get("label") in ("decision", "open", "todo"):
            continue
        quote = str(passage.get("quote") or "")
        if not quote.strip():
            continue
        if passage.get("path"):
            # Read from the passage's own repo root, wherever it is (2.0.0-alpha.19).
            root = (note.get("roots") or {}).get(passage.get("repo"))
            path = str(Path(root) / passage["path"]) if root else passage["path"]
            found = not quotes(repo, [{"path": path, "lines": passage.get("lines"), "quote": quote}])
        else:
            found = bool(passage.get("copy"))  # found word for word in a stored copy (_locate_documents)
        if found:
            out.append(index)
    return out


def _clean_passages(note: dict, hidden: Hidden) -> list:
    return [hidden.block(passage, {"quote": (note["slug"], "passage", number, "quote")})
            for number, passage in enumerate(note["passages"], 1)]


def _note_originals(note: dict, hidden: Hidden, redacted: dict) -> list:
    originals = []
    for row in note["rows"]:
        row = dict(row)
        shown = row["source"] if row["inside"] else row["name"]
        stored = []
        places: dict[str, int] = {}
        # The final names the preview showed (2.0.0-alpha.17); a left-out file does not renumber the others.
        for (_row, piece, _label), name in zip(_written([row]), row.get("final") or []):
            text, key = _text_of(row, piece), (row["source"], piece)
            clean = hidden.text(key, text)
            if clean != text and name.lower().endswith(".svg") and not _well_formed(clean):
                row.update(outcome="left-out", description="a diagram that could not be redacted without breaking it")
                _description(row)
                stored = []
                break
            for kind, count in hidden.counts(key, text).items():
                places[kind] = places.get(kind, 0) + count
            # Unredacted, the stored bytes are the source's own; the result check compares them with its SHA-256.
            same = row["outcome"] == "stored" and clean == text
            stored.append((name, clean, clean, row["sha256"] if same else None, shown))
        originals += stored
        if row["outcome"] in ("stored", "converted") and stored:
            row["note"] = row["note"] if row["outcome"] == "converted" else ""
            for kind, count in places.items():
                redacted[kind] = redacted.get(kind, 0) + count
            if places:
                said = "redacted: " + ", ".join(f"{kind} {count}" for kind, count in sorted(
                    places.items(), key=lambda pair: (pair[0] != "personal data", pair[0])))
                row["note"] = f"{row['note']}; {said}" if row["note"] else said
    return originals


def _well_formed(text: str) -> bool:
    from xml.etree import ElementTree as ET  # noqa: PLC0415

    try:
        ET.fromstring(text)
    except ET.ParseError:
        return False
    return True


