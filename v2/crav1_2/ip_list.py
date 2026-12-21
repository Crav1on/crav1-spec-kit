"""`ip-list`: the project's IP allow list and redact list (2.0.0-alpha.17).

The lists live in the settings file, ``settings.json`` in the 2.0 project
folder (2.0.0-alpha.26), committed and shared by everyone on the project.
Every read goes through ``settings.read`` and every write through
``guarded_write``; the file's other keys are kept as they are. The engine
never commits the file.

- ``ip-list list`` prints both lists, one entry per line, sorted. Reads only.
- ``ip-list add allow|redact <address>`` adds one address.
- ``ip-list add allow|redact range <address>`` adds the range the engine works
  out: the whole private block for a private, shared or unique-local address,
  else the surrounding /24 (IPv4) or /64 (IPv6).
- ``ip-list remove allow|redact <entry>`` removes one entry exactly as listed.

The starter and add-to-sot add entries through ``apply_changes`` after their
own write succeeded, so a run that stops leaves the file as it was.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.paths import SETTINGS, guarded_write
from crav1_2.redact import (
    LIST_NAMES,
    IpLists,
    address_finds,
    address_of,
    entry_text,
    parse_entry,
    range_for,
)
from crav1_2.settings import read as read_settings
from crav1_2.settings import to_bytes as settings_bytes

WORDS = ("list", "add", "remove")
# The four answers to a "check these" address item, shared by the starter and add-to-sot.
ANSWERS = ("keep once", "allow address", "allow range", "redact")
USAGE = ("Refused: ip-list takes list, add allow <address>, add redact <address>, add allow range <address>, "
         "add redact range <address>, remove allow <entry> or remove redact <entry>.")


def ip_list_word(repo: Path, args: list[str]) -> dict:
    word = args[0] if args else None
    if word == "list" and len(args) == 1:
        return {"wrote": False, "text": list_text(read_settings(repo))}
    if word == "add" and len(args) in (3, 4) and args[1] in LIST_NAMES:
        if len(args) == 4 and args[2] != "range":
            raise EngineError(USAGE)
        which, value = args[1], args[-1]
        entry, rule = planned_entry(value, ranged=len(args) == 4)
        added = apply_changes(repo, [(which, entry)])
        if not added:
            return {"wrote": False, "text": f"{entry} is already on the {which} list. Nothing written.\n"}
        how = f": {rule} that holds {address_of(value)}" if rule else ""
        return {"wrote": [SETTINGS], "text": f"Added {entry} to the {which} list{how}. Not committed.\n"}
    if word == "remove" and len(args) == 3 and args[1] in LIST_NAMES:
        which, value = args[1], args[2]
        stored = read_settings(repo)
        key = LIST_NAMES[which]
        network = parse_entry(value)
        entry = entry_text(network) if network is not None else value
        if entry not in stored[key]:
            raise EngineError(f"Refused: {value} is not on the {which} list. Run `ip-list list` to see it.")
        stored[key] = [item for item in stored[key] if item != entry]
        guarded_write(repo, SETTINGS, settings_bytes(stored))
        return {"wrote": [SETTINGS], "text": f"Removed {entry} from the {which} list. Not committed.\n"}
    raise EngineError(USAGE)


def planned_entry(value: str, *, ranged: bool) -> tuple[str, str | None]:
    """The entry an add stores, and the rule that made a range (None for one address)."""
    if "/" in value or address_of(value) is None:
        raise EngineError(f"Refused: {value} is not an IP address. Give one address; for a range, add range "
                          "<address> and the engine works out the range.")
    if ranged:
        return range_for(value)
    return entry_text(parse_entry(value)), None


def list_text(stored: dict[str, list[str]]) -> str:
    lines = []
    for which, key in LIST_NAMES.items():
        lines.append(f"{which.capitalize()} list ({SETTINGS}):")
        lines += [f"- {item}" for item in sorted(stored[key])] or ["(none)"]
    return "\n".join(lines) + "\n"


def apply_changes(repo: Path, changes: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Add each (list, entry) not already there, in one write. Returns what was added. Nothing to add writes
    nothing."""
    stored = read_settings(repo)
    added = []
    for which, entry in changes:
        key = LIST_NAMES[which]
        if entry not in stored[key] and (which, entry) not in added:
            stored[key].append(entry)
            added.append((which, entry))
    if added:
        guarded_write(repo, SETTINGS, settings_bytes(stored))
    return added


def address_items(texts: list[tuple[str, str, bool]], lists: IpLists, answers: dict) -> tuple[list[dict], dict]:
    """The "check these" items: one per public address on neither list, A1 upward, with its places, the range a
    range answer stores and the answer. ``texts`` are (place, text, has lines). Also where redact-list addresses
    are removed: ``{"places": [...], "count": distinct addresses}``."""
    answers = {str(key): value for key, value in (answers or {}).items()}
    items: dict[str, dict] = {}
    places: list[str] = []
    redacted: set[str] = set()
    for label, text, has_lines in texts:
        for find in address_finds(text, lists):
            where = f"{label} L{find['line']}" if has_lines else label
            if find["verdict"] == "redact":
                redacted.add(find["address"])
                if where not in places:
                    places.append(where)
            elif find["verdict"] == "public":
                item = items.get(find["address"])
                if item is None:
                    entry, rule = range_for(find["address"])
                    item = items[find["address"]] = {"id": f"A{len(items) + 1}", "address": find["address"],
                                                     "places": [], "range": entry, "rule": rule}
                if where not in item["places"]:
                    item["places"].append(where)
    for item in items.values():
        item["answer"] = address_answer(item, answers.get(item["id"]))
    return list(items.values()), {"places": places, "count": len(redacted)}


def address_answer(item: dict, raw: object) -> str | None:
    """One of the four answers; ``allow range`` may name the exact range the item shows."""
    if raw is None:
        return None
    words = " ".join(str(raw).split())
    if words == f"allow range {item['range']}":
        words = "allow range"
    if words not in ANSWERS:
        raise EngineError(f"Refused: answer {item['id']} is keep once, allow address, allow range {item['range']} "
                          "or redact.")
    return words


def address_changes(items: list[dict]) -> list[tuple[str, str]]:
    """What the answers add to the lists, as (list, entry as stored). Written only after the run's own write."""
    out = []
    for item in items:
        if item["answer"] == "allow address":
            out.append(("allow", item["address"]))
        elif item["answer"] == "allow range":
            out.append(("allow", item["range"]))
        elif item["answer"] == "redact":
            out.append(("redact", item["address"]))
    return out


def item_lines(items: list[dict], limit: int = 50) -> list[str]:
    """One line per item: the address, its places, and the four answers with the exact range."""
    lines = []
    for item in items[:limit]:
        places = ", ".join(item["places"][:3]) + (f" and {len(item['places']) - 3} more"
                                                   if len(item["places"]) > 3 else "")
        got = f"; answer: {item['answer']}" if item.get("answer") else ""
        lines.append(f"{item['id']}. {item['address']} at {places}: keep once, allow address, "
                     f"allow range {item['range']}, redact{got}")
    if len(items) > limit:
        lines.append(f"... and {len(items) - limit} more")
    return lines


def added_lines(added: list[tuple[str, str]]) -> list[str]:
    """Short summary lines: which entries went to which list, as stored."""
    lines = []
    for which in LIST_NAMES:
        entries = sorted(entry for name, entry in added if name == which)
        if entries:
            lines.append(f"Added to the {which} list: {', '.join(entries)}")
    return lines
