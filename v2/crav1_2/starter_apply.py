"""`starter apply`: one preview, one yes (2.0.0-alpha.14; citation-first since 2.0.0-alpha.18).

Reads one JSON object: ``paths`` (what to scan) and what the model filled
in: ``verdicts``, ``notes``, ``outcomes``, ``decisions``, ``place``,
``flags``, ``answers``, ``questions``, ``policy``, ``date``. The script builds
the plan from a fresh scan.

Citation-first (2.0.0-alpha.18): every tracked file is cited by path, commit
and SHA-256 unless a verdict (``starter_verdict``) says ``store``, ``convert``
or ``leave-out``. A ``store`` that fails the mechanical check is cited instead
and the preview says why; the yes runs the same check, so it never refuses for
a reason the preview did not show. A file with no commit to cite (outside the
repo, or untracked and named in paths) keeps the alpha.17 defaults: text
stored, a document binary converted, an image you cannot view left out.
``outcomes`` holds only the result of a convert.

- ``starter apply`` prints the full plan and writes nothing (as ``import-1x``).
- ``starter apply yes`` refuses while a flagged item has no answer. It writes
  each note through the add-to-sot write path, its originals into
  ``sot/originals/<note id>/`` (flat names, a numbered prefix on a clash, never
  a binary), ``MANIFEST.tsv`` (source, sha256, outcome, note, verdict,
  reason), ``read_commit`` on a note that cites files, one ``decision.made``
  per confirmed decision, the questions and the policy, then the views. It
  then re-reads each original and prints the summary. It never commits.
- ``starter apply two-pass`` writes the plan and the question list to a new
  folder in the system temp folder and stops; ``starter apply yes from
  <folder>`` reads the answers there and finishes.
- A rerun scans against the manifests, reuses earlier verdicts, writes only
  new or changed sources, and skips a note whose sources are all unchanged.
- In a git repo with commits, the first ``starter apply yes`` also writes the
  starting position (2.0.0-alpha.15): one ``scan.done`` with the visible
  branch tips, so ``/crav1-2-import-source-changes`` starts after it.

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

from crav1_2 import event_types
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.ip_list import address_changes, address_items
from crav1_2.paths import EVENT_LOGS, STAMP
from crav1_2.redact import PERSONAL, IpLists, load_ip_lists, redact_addresses, redact_text, secret_finds
from crav1_2.schema import FILE_NAME, KINDS, now_utc
from crav1_2.starter_check import labels as labels_check
from crav1_2.starter_check import svg as svg_check
from crav1_2.starter_preview import ANSWER_WORDS, preview_text, public, summary_text, two_pass_text
from crav1_2.starter_scan import OUTSIDE, people_finds, scan
from crav1_2.starter_verdict import WHY_BINARY, WHY_TEXT, citable, entry_for, parse_verdicts, store_problem

KEYS = ("paths", "date", "verdicts", "notes", "outcomes", "decisions", "place", "flags", "answers", "questions",
        "policy")
# outcomes holds a convert's result only (2.0.0-alpha.18); cite and store are verdicts.
OUTCOME_KEYS = ("outcome", "text_file", "name", "description", "labels")
# not-personal (2.0.0-alpha.17): the find is not personal data; kept as written, needs no place, counted apart.
ANSWERS = ("keep", "redact", "leave-out", "not-personal")
# ID, bank, card and birth date: redact, with no keep recommendation. Email and phone follow the place.
# An IP address is never redacted by default (2.0.0-alpha.17): see the address items below.
ALWAYS_REDACT = ("iban", "card", "id-number", "birth-date", "special-category")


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
    return {"wrote": False, "plan": public(plan), "text": preview_text(plan)}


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
    verdicts = parse_verdicts(repo, payload.get("verdicts"))
    overrides = payload.get("outcomes") or {}
    if not isinstance(overrides, dict):
        raise EngineError("Refused: outcomes maps a path to a convert's result.")
    notes = _parse_notes(payload)
    rows, unchanged, decided, duplicates = [], [], [], []
    for row in found["files"]:
        if row.get("format") == "message":
            continue  # mail, chat and minutes go to add-to-sot
        verdict, reason, by = _resolve(row, verdicts)
        decided.append({"path": row["path"], "inside": row["inside"], "verdict": verdict, "reason": reason,
                        "by": by, "origin": row["origin"], "was": row.get("was")})
        if row.get("state") == "unchanged" and (not row.get("was") or row["was"]["verdict"] == verdict):
            unchanged.append(row["path"])
            continue
        if row.get("duplicate_of") and verdict in ("store", "convert"):
            duplicates.append((row["path"], row["duplicate_of"]))
            continue
        item = _original(repo, row, found["commit"], verdict, reason, by, overrides.get(row["path"]))
        decided[-1]["fallback"] = item.get("fallback")
        decided[-1]["outcome"] = item["outcome"]
        rows.append(item)
    unused = sorted(set(overrides) - {row["source"] for row in rows} - set(unchanged))
    if unused:
        raise EngineError(f"Refused: outcomes names {unused[0]}, which the plan does not convert.")
    rows = _group_cited(rows, found["commit"])
    notes = _assign(notes, rows)
    notes, skipped_notes = _drop_unchanged(repo, notes, found["files"], decided, found["rerun"])
    _final_names(notes)
    flags = _flags(payload, notes, rows)
    addresses, listed = _addresses(payload, notes, rows, lists)
    decisions, conflicts = _decisions(payload, notes, skipped_notes)
    questions = [{"text": _one_line(item.get("text"), "a question"), "where": str(item.get("where") or "")}
                 for item in payload.get("questions") or []] + conflicts
    if skipped_notes and not notes:
        questions = []
    return {
        "date": date, "commit": found["commit"], "notes": notes, "originals": rows, "flags": flags,
        "decisions": decisions, "questions": questions, "unchanged": unchanged, "gone": found["gone"],
        "skipped": found["skipped"], "policy": payload.get("policy"),
        "handed": found["to_add_to_sot"], "rerun": found["rerun"], "policy_now": _policy_now(repo),
        "duplicates": duplicates, "position": _first_position(repo), "blockers": _blockers(repo, notes),
        "untracked": found.get("untracked") or [], "untracked_more": found.get("untracked_more", 0),
        "secret_places": _secret_places(rows, notes),
        "addresses": addresses, "listed_redact": listed, "ip_lists": lists,
        "verdicts": verdicts, "decided": decided, "skipped_notes": skipped_notes,
    }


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


def _cited_note(row: dict, commit: str | None) -> str:
    if commit and row.get("committed"):
        return f"commit {commit}"
    if commit and row.get("origin") == "tracked":
        return f"read in place, changed since commit {commit}"
    return "read in place"


def _original(repo: Path, row: dict, commit: str | None, verdict: str, reason: str, by: str,
              override: object) -> dict:
    name = Path(row["path"]).name
    item = {"source": row["path"], "inside": row["inside"], "sha256": row["sha256"], "name": name, "note": "",
            "verdict": verdict, "reason": reason, "by": by, "binary": not row["text"], "format": row.get("format"),
            "committed": row.get("committed", False), "size": row["size"], "_abs": row["_abs"]}
    can_cite = citable(row)

    def cite(why: str | None = None) -> None:
        note = _cited_note(row, commit)
        item.update(outcome="cited", note=f"cited instead: {why}; {note}" if why else note)
        if why:
            item["fallback"] = why

    def fall(why: str) -> None:
        """A file with no commit to cite that a verdict could not take keeps the alpha.17 default."""
        item["fallback"] = why
        if row["text"]:
            item.update(outcome="stored", name=_safe_name(name))
        elif row.get("convertible"):
            item.update(_convert(repo, row))
        else:
            item.update(outcome="left-out", description=_image_default(item))

    if override is not None and verdict != "convert" and can_cite:
        raise EngineError(f"Refused: outcomes for {row['path']} hold a convert's result; give it the verdict convert.")
    if verdict == "cite":
        cite()
    elif verdict == "store":
        problem = store_problem(row)
        if problem is None:
            item.update(outcome="stored", name=name if can_cite else _safe_name(name))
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
            got = _convert(repo, row)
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
        _override(item, override)
    if item["outcome"] == "left-out":
        _description(item)
    return item


def _image_default(item: dict, other: str = "") -> str:
    if item.get("format") == "image":
        return f"[Image left out: {item['name']}, not viewed]"
    return other or f"a {item.get('format') or 'binary'} file with no faithful text form"


def _convert(repo: Path, row: dict) -> dict:
    from crav1_2.starter_convert import SUFFIX, convert  # noqa: PLC0415

    folder = Path(tempfile.mkdtemp(prefix="crav1-2-starter-"))
    result = convert(repo, row["_abs"], str(folder / (Path(row["path"]).stem + ".out")))
    if not result["converted"]:
        return {"outcome": "left-out", "reason": result.get("reason") or "not converted",
                "description": f"a {row.get('format')} file: {result.get('reason')}"}
    outputs = [Path(path) for path in result["outputs"]]
    suffix = SUFFIX[result["kind"]]
    names = [Path(row["path"]).stem + suffix] if len(outputs) == 1 else [path.name for path in outputs]
    names = [_safe_name(name) for name in names]
    note = {"word": "word-for-word check passed", "pdf": "PDF text, compare skipped"}.get(result["kind"], "")
    if result.get("tracked_changes"):
        note = (note + f"; {result['tracked_changes']} tracked changes accepted").lstrip("; ")
    if result.get("comments"):
        note = (note + f"; {len(result['comments'])} comments listed").lstrip("; ")
    return {"outcome": "converted", "texts": [str(path) for path in outputs], "names": names,
            "note": f"to {', '.join(names)}" + (f"; {note}" if note else "")}


def _copy_name_ok(name: str) -> bool:
    from crav1_2.add_to_sot import copy_name_ok  # noqa: PLC0415  the yes runs this same check

    return copy_name_ok(name)


def _safe_name(name: str) -> str:
    """A flat name the copy takes: other characters become -, leading dots and dashes go (2.0.0-alpha.17)."""
    if _copy_name_ok(name):
        return name
    clean = re.sub(r"[^A-Za-z0-9._-]", "-", name).lstrip(".-") or "original"
    if len(clean) > 121:
        stem, ext = (clean.rsplit(".", 1) + [""])[:2]
        clean = stem[: 120 - len(ext)] + "." + ext if ext and len(ext) < 20 else clean[:121]
    return clean if _copy_name_ok(clean) else "original-" + clean[:110]


def _override(item: dict, override: object) -> None:
    """A convert's result from ``outcomes``: the model's own text for an image or a PDF, or its call to leave the
    file out after viewing it."""
    if not isinstance(override, dict):
        raise EngineError("Refused: an outcome is an object.")
    extra = sorted(set(override) - set(OUTCOME_KEYS))
    if extra:
        raise EngineError(f"Refused: an outcome has no field {extra[0]}.")
    outcome = override.get("outcome")
    if outcome not in ("converted", "left-out"):
        raise EngineError("Refused: an outcome is converted or left-out, a convert's result. Cite and store are "
                          "verdicts.")
    item.pop("fallback", None)
    if outcome == "left-out":
        item.update(outcome="left-out", note="", description=override.get("description") or item.get("description")
                    or "")
        return
    if override.get("text_file"):
        text_file = Path(str(override["text_file"])).expanduser()
        name = str(override.get("name") or text_file.name)
        if not FILE_NAME.fullmatch(name) or name == "note.md":
            raise EngineError(f"Refused: {name} is not a flat file name.")
        item.update(outcome="converted", texts=[str(text_file)], names=[name], note=f"to {name}")
        problems = []
        if override.get("labels"):
            problems += labels_check(Path("/"), [{"diagram": str(text_file), "labels": override["labels"]}])
            if not problems:
                item["note"] += f"; all {len(override['labels'])} labels present"
        if name.lower().endswith(".svg"):
            problems += svg_check(Path("/"), [str(text_file)])
        if problems:
            item.update(outcome="left-out", description=f"a {item.get('format') or 'binary'} whose converted text "
                                                          f"failed the check ({problems[0]['what']})")
            return
    if item["outcome"] != "converted" or not item.get("texts"):
        raise EngineError(f"Refused: {item['source']} has no converted text; give text_file.")


def _description(item: dict) -> None:
    text = " ".join(str(item.get("description") or "").split())
    if not text:
        raise EngineError(f"Refused: {item['name']} is left out and needs a description.")
    if people_finds(text) or redact_text(text)[1]:
        raise EngineError(f"Refused: the description of {item['name']} carries personal data or a secret.")
    item["description"] = text
    item["note"] = (f"{OUTSIDE}; " if not item["inside"] else "") + text


def _group_cited(rows: list[dict], commit: str | None) -> list[dict]:
    """Cited files read at the commit share one manifest row: per folder verdict, else per top folder. A file with
    its own verdict, a fallback, or a change since the commit keeps its own row with its SHA-256."""
    out, groups = [], {}
    for row in rows:
        key = None
        if row["outcome"] == "cited" and row["inside"] and row["committed"] and commit and not row.get("fallback"):
            if row["by"].endswith("/"):
                key = row["by"]
            elif row["by"] in ("default", "was") and "/" in row["source"]:
                key = row["source"].split("/", 1)[0] + "/"
        if key is None:
            out.append(row)
            continue
        group = groups.get((key, row["by"]))
        if group is None:
            group = groups[(key, row["by"])] = {**row, "source": key, "sha256": "-", "name": key, "files": []}
            out.append(group)
        group["files"].append(row["source"])
    return out


def _parse_notes(payload: dict) -> list[dict]:
    notes = []
    for raw in payload.get("notes") or []:
        if not isinstance(raw, dict):
            raise EngineError("Refused: a note is an object.")
        extra = sorted(set(raw) - {"slug", "title", "kinds", "sources", "passages", "know", "code"})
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
        code = bool(raw.get("code")) or any(isinstance(item, dict) and item.get("path") for item in passages)
        notes.append({"slug": slug, "title": _one_line(raw.get("title") or slug, "a title"), "kinds": list(kinds),
                      "sources": [str(item) for item in raw.get("sources") or []], "passages": passages,
                      "know": list(raw.get("know") or []), "code": code, "rows": []})
    return notes


def _assign(notes: list[dict], rows: list[dict]) -> list[dict]:
    if rows and not notes:
        return []
    for row in rows:
        owner = _home(notes, row["source"])
        if owner is not None:
            owner["rows"].append(row)
            if row["outcome"] == "cited" and row["inside"] and row["committed"]:
                owner["code"] = True  # a note that cites files at the commit records read_commit
    return notes


def _home(notes: list[dict], source: str) -> dict | None:
    """The note that names the source, else the one that owns its folder (longest first), else the first note."""
    exact = next((note for note in notes if source in note["sources"]), None)
    if exact is not None:
        return exact
    folders = [(item, note) for note in notes for item in note["sources"]
               if item.endswith("/") and (item == "./" or source.startswith(item))]
    if folders:
        return max(folders, key=lambda pair: len(pair[0]))[1]
    return notes[0] if notes else None


def _drop_unchanged(repo: Path, notes: list[dict], files: list[dict], decided: list[dict],
                    rerun: bool) -> tuple[list, list]:
    """On a rerun, a note with nothing to write, whose sources are all unchanged (verdicts included) and whose
    passages are all in the log already, is skipped (2.0.0-alpha.18): the same plan run twice writes once."""
    if not rerun:
        return notes, []
    verdict = {item["path"]: item["verdict"] for item in decided}
    moved = {row["path"] for row in files if row.get("state") in ("new", "changed")
             or (row.get("was") and row["was"]["verdict"] != verdict.get(row["path"], row["was"]["verdict"]))}
    known = _logged_quotes(repo)
    kept, skipped = [], []
    for note in notes:
        sources = note["sources"]
        touched = any(path == source or (source.endswith("/") and (source == "./" or path.startswith(source)))
                      for path in moved for source in sources) if sources else bool(moved)
        quotes = {str(item.get("quote") or "") for item in note["passages"] if isinstance(item, dict)}
        (kept if note["rows"] or touched or not quotes <= known else skipped).append(note)
    return kept, [note["slug"] for note in skipped]


def _logged_quotes(repo: Path) -> set[str]:
    """Every passage quote already in the log, as written."""
    if not (repo / EVENT_LOGS[0]).is_file():
        return set()
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415

    notes = fold_events(read_events(repo)).get("notes") or {}
    return {str(item.get("quote") or "") for rec in notes.values() for item in rec.get("passage_list") or []}


def _final_names(notes: list[dict]) -> None:
    """The names the yes writes, numbered on a clash, one counter per note in write order (2.0.0-alpha.17). The
    preview, the manifest, the note's Originals line and the write all use these."""
    for note in notes:
        names: dict[str, int] = {}
        for row in note["rows"]:
            if row["outcome"] == "stored":
                row["final"] = [_flat(row["name"], names)]
            elif row["outcome"] == "converted":
                row["final"] = [_flat(name, names) for name in row["names"]]
                planned = "to " + ", ".join(row["names"])
                if row["note"].startswith(planned):
                    row["note"] = "to " + ", ".join(row["final"]) + row["note"][len(planned):]
            for name in row.get("final") or []:
                if not _copy_name_ok(name):
                    from crav1_2.add_to_sot import copy_name_refusal  # noqa: PLC0415

                    raise EngineError(copy_name_refusal(name))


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
        for number, passage in enumerate(note["passages"], 1):
            if isinstance(passage, dict):
                yield note, number, "passage", "\n".join(value for value in passage.values() if isinstance(value, str))
        for number, block in enumerate(note["know"], 1):
            if isinstance(block, dict):
                yield note, number, "know", "\n".join(value for value in block.values() if isinstance(value, str))


def _addresses(payload: dict, notes: list[dict], rows: list[dict], lists: IpLists) -> tuple[list[dict], dict]:
    """The address items (2.0.0-alpha.17), answered in ``answers`` by their A numbers, and where redact-list
    addresses are removed, in every text the yes writes. The rule and the answers are add-to-sot's too."""
    texts = [(label, _text_of(row, piece), True) for row, piece, label in _written(rows)]
    texts += [(f"note {note['slug']} {kind} {number}", text, False) for note, number, kind, text in _note_texts(notes)]
    return address_items(texts, lists, payload.get("answers") or {})


def _secret_places(rows: list[dict], notes: list[dict]) -> dict:
    """Where a secret is removed, by kind and place, never the value: stored text, converted text and note
    passages, as the yes reads them."""
    places: list[str] = []
    for row, piece, label in _written(rows):
        places += [f"{item['kind']} at {label} L{item['line']}" for item in secret_finds(_text_of(row, piece))]
    for note in notes:
        for number, passage in enumerate(note["passages"], 1):
            quote = str(passage.get("quote") or "") if isinstance(passage, dict) else ""
            places += [f"{item['kind']} at note {note['slug']} passage {number}" for item in secret_finds(quote)]
    return {"places": places, "more": 0}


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


def _flags(payload: dict, notes: list[dict], rows: list[dict]) -> list[dict]:
    place = {str(key): value for key, value in (payload.get("place") or {}).items()}
    answers = {str(key): value for key, value in (payload.get("answers") or {}).items()}
    policy = payload.get("policy") or {}
    flags = []

    def add(kind: str, where: str, **extra) -> None:
        number = str(len(flags) + 1)
        recommend = "redact" if kind in ALWAYS_REDACT else {"work": "keep", "private": "redact"}.get(place.get(number))
        answer = answers.get(number)
        if answer is not None and answer not in ANSWERS:
            raise EngineError(f"Refused: answer {number} is {ANSWER_WORDS}.")
        if answer == "leave-out" and not extra.get("source"):
            raise EngineError(f"Refused: item {number} is in a passage, not a file: answer keep or redact.")
        if answer is None and policy.get("mode") == "auto-accept" and recommend:
            answer = recommend
        flags.append({"id": number, "kind": kind, "where": where, "recommend": recommend,
                      "place": place.get(number), "answer": answer, **extra})

    for row, piece, label in _written(rows):
        for item in people_finds(_text_of(row, piece)):
            add(item["kind"], f"{label} L{item['line']}", source=row["source"], line=item["line"], piece=piece)
    for note in notes:
        for number, passage in enumerate(note["passages"], 1):
            for item in people_finds(str((passage or {}).get("quote") or "")):
                add(item["kind"], f"note {note['slug']} passage {number}", note=note["slug"], passage=number)
    for raw in payload.get("flags") or []:
        # What a pattern cannot find (special categories, free text), named by the model.
        add(str(raw.get("kind") or "special-category"), str(raw.get("where") or "?"), source=raw.get("source"),
            find=raw.get("find"))
    return flags


def _decisions(payload: dict, notes: list[dict], skipped: list[str]) -> tuple[list[dict], list[dict]]:
    slugs = {note["slug"]: note for note in notes}
    out = []
    for raw in payload.get("decisions") or []:
        if str(raw.get("note")) in skipped:
            continue  # its note is unchanged since the last run, which imported it
        note = slugs.get(str(raw.get("note")))
        number = raw.get("passage")
        if note is None or type(number) is not int or not 1 <= number <= len(note["passages"]):
            raise EngineError("Refused: a decision names its note slug and passage number.")
        if not str(raw.get("why") or "").strip():
            raise EngineError("Refused: a passage with a pick and no recorded reason is a fact, not a decision.")
        options = list(raw.get("options") or [raw.get("chosen")])
        item = {"note": note["slug"], "passage": number, "question": raw.get("question"), "options": options,
                "chosen": raw.get("chosen"), "why": raw.get("why")}
        if len(options) < 2:
            item["no_alternative"] = event_types.NOT_RECORDED
        if raw.get("original_date"):
            item["original_date"] = raw["original_date"]
        # Shape check now, so the preview never offers a decision the log would refuse.
        trial = {**item, "decision": new_id("decision")}
        trial.pop("note")
        trial.pop("passage")
        event_types.validate("decision.made", trial, _refuse)
        out.append(item)
    kept, conflicts = [], []
    groups: dict[str, list[dict]] = {}
    for item in out:
        groups.setdefault(" ".join(str(item["question"]).split()).casefold(), []).append(item)
    for group in groups.values():
        picks = {str(item["chosen"]).strip().casefold() for item in group}
        dates = [item.get("original_date") for item in group]
        if len(group) > 1 and len(picks) > 1 and (None in dates or len(set(dates)) < len(dates)):
            # No date settles which is newest: a question opens and neither is written.
            conflicts.append({"text": f"Two sources decide \"{group[0]['question']}\" differently. Which one stands?",
                              "where": ", ".join(f"note {item['note']} passage {item['passage']}" for item in group)})
            continue
        group.sort(key=lambda item: item.get("original_date") or "")
        for older, newer in zip(group, group[1:]):
            newer["replaces_plan"] = older
        kept.extend(group)
    return kept, conflicts


def _refuse(message: str) -> None:
    raise EngineError(f"Refused: {message}")


def _one_line(value: object, what: str) -> str:
    text = str(value or "").strip()
    if not text or "\n" in text or "\r" in text:
        raise EngineError(f"Refused: {what} must be one line.")
    return text


# Two-pass mode.
def _two_pass(repo: Path, payload: dict) -> dict:
    plan = build_plan(repo, payload)
    folder = Path(tempfile.mkdtemp(prefix="crav1-2-starter-"))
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
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415  the existing note write path
    from crav1_2.paths import guarded_write  # noqa: PLC0415
    from crav1_2.repo import append_events, init_repo, read_events, rebuild_views  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415

    plan = build_plan(repo, payload)
    if not plan["notes"]:
        if not plan["originals"] and not plan["decisions"]:
            return {"wrote": False, "text": preview_text(plan)}
        raise EngineError("Refused: the starter writes at least one note; add one to the plan.")
    waiting = [flag["id"] for flag in plan["flags"] if not flag["answer"]]
    if waiting:
        raise EngineError(f"Refused: flagged item{'s' if len(waiting) > 1 else ''} {', '.join(waiting)} "
                          "have no answer yet. Answer them, then say yes.")
    if plan["blockers"]:
        raise EngineError("Refused: " + plan["blockers"][0])  # before anything is written, as the preview said
    if not (repo / STAMP).is_file():
        init_repo(repo)
    hidden = _hidden_values(plan)
    written, checks, note_ids, passages_by_note, sources = [], [], {}, {}, []
    renamed: list[str] = []
    redacted: dict[str, int] = {}
    for note in plan["notes"]:
        originals, manifest = _note_originals(plan, note, hidden, redacted)
        note_payload = {
            "title": note["title"], "date": plan["date"], "slug": note["slug"],
            "extractor": {"passages": [_hide_block(p, hidden) for p in note["passages"]],
                          "know": [_hide_block(block, hidden) for block in note["know"]]},
            "originals": [{"name": name, "text": text} for name, text, *_rest in originals],
        }
        if note["code"] and plan["commit"]:
            note_payload["read_commit"] = plan["commit"]
        # The plan already applied the address rules to these texts; add-to-sot does not ask again.
        result = add_to_sot(repo, list(note["kinds"]), note_payload, verified=_verified(repo, plan, note),
                            addresses_checked=True)
        note_id = result["note_id"]
        note_ids[note["slug"]] = note_id
        passages_by_note[note["slug"]] = result["events"][0]["data"].get("passage_list") or []
        folder = f"sot/originals/{note_id}"
        guarded_write(repo, f"{folder}/MANIFEST.tsv", _manifest(manifest).encode("utf-8"))
        planned_paths = [f"{folder}/{name}" for name, *_rest in originals]
        if sorted(result.get("paths") or []) != sorted(planned_paths):
            renamed += sorted(set(result.get("paths") or []) ^ set(planned_paths))
        written += planned_paths + [f"{folder}/MANIFEST.tsv"]
        for name, _text, planned, sha, source in originals:
            checks.append((f"{folder}/{name}", planned.encode("utf-8"), sha))
            sources.append((f"{folder}/{name}", source))
    events = _decision_events(plan, note_ids, passages_by_note, fold_events(read_events(repo)))
    events += [_event("question.opened", {"question": new_id("question"), "text": item["text"]})
               for item in plan["questions"]]
    policy = plan["policy"]
    if policy:
        wanted = {key: policy.get(key) for key in ("types", "mode", "hosted")}
        current = fold_events(read_events(repo)).get("policy") or {}
        # The latest policy wins; the same policy again is not a new line.
        if any(current.get(key) != value for key, value in wanted.items()):
            events.append(_event("policy.set", wanted))
    if plan["position"]:
        events.append(plan["position"])
    if events:
        append_events(repo, events)
    rebuild_views(repo)
    if renamed:
        raise EngineError("Refused: the result check found originals whose names differ from the plan: "
                          + ", ".join(renamed))
    problem = _result_problems(repo, checks)
    if problem:
        raise EngineError(problem)
    # The project's lists change last, after every other check passed: a yes that stops leaves them as they were.
    from crav1_2.ip_list import apply_changes  # noqa: PLC0415
    from crav1_2.paths import SETTINGS  # noqa: PLC0415

    added = apply_changes(repo, address_changes(plan["addresses"]))
    return {"wrote": True, "notes": list(note_ids.values()), "paths": written + ([SETTINGS] if added else []),
            "events": len(events), "text": summary_text(plan, note_ids, written, redacted, events, sources, added)}


def _verified(repo: Path, plan: dict, note: dict) -> list[int]:
    """The passages the engine finds word for word in their source (2.0.0-alpha.17): a code passage at its
    path and lines, a document passage in one of the note's stored or converted texts. Each becomes a fact. A
    passage that states a decision, an open point or a todo is not a fact, and neither is one no check finds."""
    from crav1_2.starter_check import quotes  # noqa: PLC0415  the same check `starter check` runs

    texts = None
    picks = {item["passage"] for item in plan["decisions"] if item["note"] == note["slug"]}
    out = []
    for index, passage in enumerate(note["passages"]):
        if not isinstance(passage, dict) or index + 1 in picks or passage.get("label") in ("decision", "open", "todo"):
            continue
        quote = str(passage.get("quote") or "")
        if not quote.strip():
            continue
        if passage.get("path"):
            found = not quotes(repo, [{"path": passage["path"], "lines": passage.get("lines"), "quote": quote}])
        else:
            if texts is None:
                texts = [_text_of(row, piece) for row, piece, _label in _written(note["rows"])]
            found = any(quote in text for text in texts)
        if found:
            out.append(index)
    return out


class _Hidden(dict):
    """Each value to redact (value -> kind), and the address rule: the project's lists and the addresses answered
    redact in this run (2.0.0-alpha.17)."""

    lists: IpLists = IpLists()
    also: frozenset = frozenset()


def _hidden_values(plan: dict) -> _Hidden:
    """Each value to redact, found again from its place (in memory only, never printed)."""
    from crav1_2.starter_scan import people_spans  # noqa: PLC0415

    values = _Hidden()
    values.lists = plan["ip_lists"]
    values.also = frozenset(item["address"] for item in plan["addresses"] if item["answer"] == "redact")
    rows = {row["source"]: row for row in plan["originals"]}
    notes = {note["slug"]: note for note in plan["notes"]}
    for flag in plan["flags"]:
        if flag["answer"] != "redact":
            continue
        if flag.get("find"):
            values[str(flag["find"])] = flag["kind"]
            continue
        if flag.get("note"):
            text = str(notes[flag["note"]]["passages"][flag["passage"] - 1].get("quote") or "")
            line = 1
        else:
            text = _text_of(rows[flag["source"]], flag.get("piece"))
            line = flag["line"]
        for kind, start, end in people_spans(text):
            if kind == flag["kind"] and text.count("\n", 0, start) + 1 == line:
                values[text[start:end]] = kind
    return values


def _hide(text: str, hidden: dict[str, str]) -> str:
    for value in sorted(hidden, key=len, reverse=True):
        text = text.replace(value, PERSONAL)
    if isinstance(hidden, _Hidden):
        # Whole tokens, prefix length included: a redact-list address, or one answered redact.
        text = redact_addresses(text, hidden.lists, hidden.also)[0]
    return text


def _hide_block(block: object, hidden: dict[str, str]) -> object:
    if not isinstance(block, dict):
        return block
    return {key: _hide(value, hidden) if isinstance(value, str) else value for key, value in block.items()}


def _note_originals(plan: dict, note: dict, hidden: dict, redacted: dict) -> tuple[list, list]:
    originals, manifest = [], []
    left_by_answer = {flag["source"] for flag in plan["flags"] if flag["answer"] == "leave-out" and flag.get("source")}
    for row in note["rows"]:
        row = dict(row)
        if row["source"] in left_by_answer:
            row.update(outcome="left-out", verdict="leave-out", reason="left out at your answer",
                       description=f"a {row.get('format') or 'text'} file left out at your answer")
            _description(row)
        # The final names the preview showed (2.0.0-alpha.17); a left-out file does not renumber the others.
        texts = [(name, _text_of(row, piece)) for (_row, piece, _label), name in zip(_written([row]), row.get("final")
                                                                                     or [])]
        shown = row["source"] if row["inside"] else row["name"]
        stored = []
        places: dict[str, int] = {}
        for name, text in texts:
            clean = _hide(text, hidden)
            if clean != text:
                redacted["personal data"] = redacted.get("personal data", 0) + 1
                places["personal data"] = places.get("personal data", 0) + clean.count(PERSONAL) - text.count(PERSONAL)
                if name.lower().endswith(".svg") and not _well_formed(clean):
                    row.update(outcome="left-out", description="a diagram that could not be redacted without breaking it")
                    _description(row)
                    stored = []
                    break
            for kind in redact_text(clean)[1]:
                redacted[kind] = redacted.get(kind, 0) + 1
            for item in secret_finds(clean):
                places[item["kind"]] = places.get(item["kind"], 0) + 1
            planned = redact_text(clean)[0]
            # Unredacted, the stored bytes are the source's own; the result check compares them with its SHA-256.
            same = row["outcome"] == "stored" and planned == text
            stored.append((name, clean, planned, row["sha256"] if same else None, shown))
        originals += stored
        if row["outcome"] in ("stored", "converted") and stored:
            row["note"] = row["note"] if row["outcome"] == "converted" else ""
            if places:
                said = "redacted: " + ", ".join(f"{kind} {count}" for kind, count in sorted(
                    places.items(), key=lambda pair: (pair[0] != "personal data", pair[0])))
                row["note"] = f"{row['note']}; {said}" if row["note"] else said
        manifest.append(row)
    return originals, manifest


def _result_problems(repo: Path, checks: list[tuple[str, bytes, str | None]]) -> str | None:
    """Every original re-read (2.0.0-alpha.17): unredacted, its SHA-256 is the source's; redacted, it is the plan's
    text. None when all match, else the refusal naming the cause."""
    import hashlib  # noqa: PLC0415

    source, plan = [], []
    for rel, want, sha in checks:
        data = (repo / rel).read_bytes()
        if sha is not None and hashlib.sha256(data).hexdigest() != sha:
            source.append(rel)
        elif sha is None and data != want:
            plan.append(rel)
    parts = ([f"from its source: {', '.join(source)}"] if source else []) + (
        [f"from the plan: {', '.join(plan)}"] if plan else [])
    return "Refused: the result check found an original that differs " + "; differs ".join(parts) if parts else None


def _well_formed(text: str) -> bool:
    from xml.etree import ElementTree as ET  # noqa: PLC0415

    try:
        ET.fromstring(text)
    except ET.ParseError:
        return False
    return True


MANIFEST_HEAD = "source\tsha256\toutcome\tnote\tverdict\treason"


def _manifest(rows: list[dict]) -> str:
    """One row per original or cited folder. The verdict and reason columns (2.0.0-alpha.18) are appended, so an
    alpha.17 reader still finds the first four where it expects them."""
    lines = [MANIFEST_HEAD]
    for row in rows:
        source = row["source"] if row["inside"] else row["name"]
        note = row.get("note") or ""
        if not row["inside"] and not note.startswith(OUTSIDE):
            note = f"{OUTSIDE}; {note}".rstrip("; ")
        cells = [source, row["sha256"], row["outcome"], note, row.get("verdict") or "", row.get("reason") or ""]
        lines.append("\t".join(" ".join(str(cell).split()) for cell in cells))
    return "\n".join(lines) + "\n"


def _event(kind: str, data: dict) -> dict:
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def _decision_events(plan: dict, note_ids: dict, passages: dict, state: dict) -> list[dict]:
    """One decision.made per confirmed decision; an older one on the same question is replaced."""
    live = {" ".join(str(rec.get("question")).split()).casefold(): did for did, rec in state["decisions"].items()
            if rec.get("made") and not rec.get("design") and not rec.get("replaced_by")}
    minted: dict[int, str] = {}
    events = []
    for item in plan["decisions"]:
        pid = _passage_id(passages[item["note"]], plan, item)
        data = {key: item[key] for key in ("question", "options", "chosen", "why", "no_alternative", "original_date")
                if key in item}
        data["decision"] = new_id("decision")
        data["source"] = f"{note_ids[item['note']]}#{pid}"
        minted[id(item)] = data["decision"]
        older = minted.get(id(item.get("replaces_plan"))) if item.get("replaces_plan") else None
        older = older or live.get(" ".join(str(item["question"]).split()).casefold())
        if older:
            data["replaces"] = older
        events.append(_event("decision.made", data))
        if older:
            events.append(_event("decision.superseded", {"decision": older, "by": data["decision"]}))
    return events


def _passage_id(written: list[dict], plan: dict, item: dict) -> str:
    note = next(note for note in plan["notes"] if note["slug"] == item["note"])
    quote = str(note["passages"][item["passage"] - 1].get("quote") or "")
    for passage in written:
        if passage.get("quote") == quote or redact_text(quote)[0] == passage.get("quote"):
            return passage["id"]
    if item["passage"] <= len(written):
        return written[item["passage"] - 1]["id"]
    raise EngineError("Refused: a decision's passage was dropped from its note.")
