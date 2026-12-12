"""Items to answer in what the starter writes (2.0.0-alpha.18, moved out of starter_apply).

Candidates are looked for only in text the yes writes or quotes: stored text, converted text, passages and
know blocks. Never to decide cite or store, and never in a cited file (the preview counts those in one line).

- An exact secret shape (a key, a token, a signature, a credential in a URL) is removed without a question and
  listed as ``Removed, always``.
- A heuristic hit (a word such as password or token before something that looks like a value) is a numbered
  item of kind ``secret?``, answered ``secret`` (removed at its exact place), ``not-secret`` (kept as written,
  counted apart) or ``leave-out`` (the whole file). A stored or converted file with an unanswered ``secret?``
  item is cited instead, and the preview says so.
- Personal data keeps the alpha.17 mechanism: an item per kind and line, answered ``keep``, ``redact``,
  ``leave-out`` or ``not-personal``; the yes refuses while one in written text has no answer.

Every item names a kind and a place, never the value. The places and values stay in memory, never printed.
"""

from __future__ import annotations

from crav1_2.errors import EngineError
from crav1_2.redact import PERSONAL, IpLists, redact_addresses, redact_spans, secret_spans
from crav1_2.starter_scan import people_spans

SECRET_ITEM = "secret?"
ANSWERS = ("keep", "redact", "leave-out", "not-personal")
SECRET_ANSWERS = ("secret", "not-secret", "leave-out")
ANSWER_WORDS = "keep, redact, leave-out or not-personal"
SECRET_WORDS = "secret, not-secret or leave-out"
# ID, bank, card and birth date: redact, with no keep recommendation. Email and phone follow the place.
# An IP address is never redacted by default (2.0.0-alpha.17): see the address items.
ALWAYS_REDACT = ("iban", "card", "id-number", "birth-date", "special-category")


def find_items(payload: dict, texts: list[dict]) -> dict:
    """The items, numbered 1 upward in text order, and the exact secrets removed without a question.

    ``texts`` are the written texts: ``{"key", "label", "text", "lines", "source"?, "note"?, "passage"?}``. A
    file text has ``source`` and lines; a note text (a passage quote or a know block) has ``note``."""
    place = {str(key): value for key, value in (payload.get("place") or {}).items()}
    answers = {str(key): value for key, value in (payload.get("answers") or {}).items()}
    policy = payload.get("policy") or {}
    items: list[dict] = []
    removed: list[str] = []
    sure: dict = {}

    def add(kind: str, where: str, **extra) -> None:
        number = str(len(items) + 1)
        secret = kind == SECRET_ITEM
        recommend = None if secret else "redact" if kind in ALWAYS_REDACT else {
            "work": "keep", "private": "redact"}.get(place.get(number))
        answer = answers.get(number)
        if answer is not None and answer not in (SECRET_ANSWERS if secret else ANSWERS):
            raise EngineError(f"Refused: answer {number} is {SECRET_WORDS if secret else ANSWER_WORDS}.")
        if answer == "leave-out" and not extra.get("source"):
            word = "secret or not-secret" if secret else "keep or redact"
            raise EngineError(f"Refused: item {number} is in a passage, not a file: answer {word}.")
        if answer is None and policy.get("mode") == "auto-accept" and recommend:
            answer = recommend
        items.append({"id": number, "kind": kind, "where": where, "recommend": recommend,
                      "place": place.get(number), "answer": answer, **extra})

    for entry in texts:
        text = entry["text"]
        at = (lambda line: f"{entry['label']} L{line}") if entry["lines"] else (lambda _line: entry["label"])
        where = {key: entry[key] for key in ("source", "piece", "note", "passage") if key in entry}
        finds = secret_spans(text)
        sure[entry["key"]] = [item for item in finds if item["sure"]]
        removed += [f"{item['kind']} at {at(item['line'])}" for item in sure[entry["key"]]]
        found = [(item["line"], SECRET_ITEM, [item]) for item in finds if not item["sure"]]
        if entry.get("people", True):
            lines: dict[tuple[int, str], list[dict]] = {}
            for kind, start, end in people_spans(text):
                line = text.count("\n", 0, start) + 1
                lines.setdefault((line, kind), []).append({"start": start, "end": end, "replacement": PERSONAL})
            found += [(line, kind, spans) for (line, kind), spans in lines.items()]
        for line, kind, spans in sorted(found, key=lambda item: (item[0], item[1] != SECRET_ITEM, item[1])):
            add(kind, at(line), line=line, _key=entry["key"], _values=[text[span["start"]:span["end"]]
                                                                         for span in spans],
                _spans=[{**span, "replacement": span.get("replacement") or f"[redacted: {span['kind']}]"}
                        for span in spans], **where)
    for raw in payload.get("flags") or []:
        # What a pattern cannot find (special categories, free text), named by the model.
        add(str(raw.get("kind") or "special-category"), str(raw.get("where") or "?"), source=raw.get("source"),
            _values=[str(raw["find"])] if raw.get("find") else [])
    return {"items": items, "removed": removed, "_sure": sure}


def unanswered_secrets(items: list[dict]) -> dict[str, int]:
    """Per file source, how many ``secret?`` items have no answer: that file is cited instead of written."""
    out: dict[str, int] = {}
    for item in items:
        if item["kind"] == SECRET_ITEM and item["answer"] is None and item.get("source"):
            out[item["source"]] = out.get(item["source"], 0) + 1
    return out


class Hidden:
    """What the yes removes: the exact places per written text, the confirmed values (replaced wherever they are
    written, a passage that quotes them too), and the address rule (2.0.0-alpha.17)."""

    def __init__(self, plan: dict):
        self.spans: dict = {key: list(spans) for key, spans in plan["_sure"].items()}
        self.values: dict[str, str] = {}
        self.lists: IpLists = plan["ip_lists"]
        self.also = frozenset(item["address"] for item in plan["addresses"] if item["answer"] == "redact")
        for item in plan["flags"]:
            if item["answer"] not in ("redact", "secret"):
                continue
            if item.get("_key") is not None:
                self.spans.setdefault(item["_key"], []).extend(item["_spans"])
            for value in item.get("_values") or []:
                self.values[value] = PERSONAL if item["answer"] == "redact" else "[redacted: secret]"

    def text(self, key: object, text: str) -> str:
        """A written text with its exact places removed, then the confirmed values and the addresses."""
        return self.value(redact_spans(text, self.spans.get(key) or []))

    def value(self, text: str) -> str:
        for value in sorted(self.values, key=len, reverse=True):
            text = text.replace(value, self.values[value])
        # Whole tokens, prefix length included: a redact-list address, or one answered redact.
        return redact_addresses(text, self.lists, self.also)[0]

    def block(self, block: object, keys: dict) -> object:
        """A passage or know block, each string field cleaned at its exact places (keyed by field)."""
        if not isinstance(block, dict):
            return block
        return {name: self.text(keys.get(name), value) if isinstance(value, str) else value
                for name, value in block.items()}

    def counts(self, key: object, text: str) -> dict[str, int]:
        """What the yes removes from one text, by kind: each exact secret, each confirmed secret, personal data."""
        out: dict[str, int] = {}
        for span in self.spans.get(key) or []:
            kind = "personal data" if span.get("replacement") == PERSONAL else span.get("kind") or "secret"
            out[kind] = out.get(kind, 0) + 1
        cleaned = self.text(key, text)
        extra = cleaned.count(PERSONAL) - text.count(PERSONAL) - out.get("personal data", 0)
        if extra > 0:
            out["personal data"] = out.get("personal data", 0) + extra
        return out
