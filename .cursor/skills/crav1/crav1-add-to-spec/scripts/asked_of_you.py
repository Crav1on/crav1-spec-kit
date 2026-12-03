#!/usr/bin/env python3
"""Questions in a source that are addressed to you (1.220.0). Read-only.

    asked_of_you.py detect --source <file> [--user "<your name>"]

A question is a sentence that ends with `?`. It is asked of you when it names
you (any part of --user, or `@name`), or speaks to the reader in the second
person (you, du, Sie, je, u, vous, tu, usted, ...), and does not name someone
else with `@`. Quoted lines (`>`) are earlier mail and are skipped. Each hit
carries the source's language, so the reply draft is written in it, and one
card with two options: draft a reply from the specs and notes (never sent),
or skip it. The rules are `references/asked-of-you.md`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (AttributeError, OSError, ValueError):
                pass


_utf8_stdout()

SECOND_PERSON = {
    "en": r"\b(?:you|your|yours)\b",
    "de": r"\b(?:du|dir|dich|dein\w*|Sie|Ihnen|Ihr\w*|kannst|könnten Sie|können Sie)\b",
    "nl": r"\b(?:je|jij|jou|jouw|u|uw|kun je|kunt u)\b",
    "fr": r"\b(?:vous|tu|toi|ton|ta|tes|votre|vos|pouvez|peux)\b",
    "es": r"\b(?:usted|ustedes|tú|tu|puedes|podrías|podría)\b",
}
STOPWORDS = {
    "en": {"the", "and", "is", "are", "to", "of", "we", "it", "that", "can", "what", "when"},
    "de": {"der", "die", "das", "und", "ist", "nicht", "wir", "ich", "mit", "auch", "wann", "kannst"},
    "nl": {"de", "het", "een", "en", "is", "niet", "wij", "we", "ik", "met", "ook", "wanneer"},
    "fr": {"le", "la", "les", "et", "est", "pas", "nous", "je", "avec", "aussi", "quand", "une"},
    "es": {"el", "la", "los", "y", "es", "no", "nosotros", "yo", "con", "también", "cuándo", "una"},
}
NAMES = {"en": "English", "de": "German", "nl": "Dutch", "fr": "French", "es": "Spanish"}
SENTENCE = re.compile(r"[^.!?\n]*[?？]")
MENTION = re.compile(r"@([A-Za-z][\w.-]*(?:\s[A-Z][\w.-]*)?)")


def language(text: str) -> str:
    """The most likely language code by stopword count; `en` when unsure."""
    words = re.findall(r"[a-zà-ÿ]+", (text or "").lower())
    best, score = "en", 0
    for code, stops in STOPWORDS.items():
        count = sum(1 for word in words if word in stops)
        if count > score:
            best, score = code, count
    return best


def _names(user: str | None) -> list[str]:
    return [part for part in re.split(r"[\s,]+", user or "") if len(part) > 1]


def asked(question: str, user: str | None, lang: str) -> bool:
    names = _names(user)
    mentions = [m.group(1) for m in MENTION.finditer(question)]
    if mentions:
        # The whole name must match: `@person B` is not `person A`.
        full = " ".join((user or "").split()).lower()
        return bool(full) and any(full in m.lower() or m.lower() in full for m in mentions)
    if names and any(re.search(rf"\b{re.escape(n)}\b", question, re.I) for n in names):
        return True
    for code in (lang, "en"):
        if re.search(SECOND_PERSON[code], question, 0 if code == "de" else re.I):
            return True
    return False


def detect(text: str, user: str | None = None) -> dict:
    lang = language(text)
    hits = []
    for lineno, line in enumerate((text or "").splitlines(), 1):
        if line.lstrip().startswith(">"):
            continue
        for match in SENTENCE.finditer(line):
            question = " ".join(match.group(0).split()).lstrip("-*• ").strip()
            if len(question) < 6 or not asked(question, user, lang):
                continue
            if any(h["question"] == question for h in hits):
                continue
            hits.append({"n": len(hits) + 1, "question": question, "line": lineno, "language": lang,
                         "card": card(question, lang)})
    count = len(hits)
    line = None
    if count:
        line = f"Asked of you: {count} question{'s' if count != 1 else ''} in the source."
    return {"ok": True, "count": count, "language": lang, "language_name": NAMES.get(lang, lang),
            "asked": hits, "line": line}


def card(question: str, lang: str) -> dict:
    """One card per question: at least two options, the recommended one first."""
    plain = question.rstrip("?？ ")
    short = plain if len(plain) <= 80 else plain[:77].rsplit(" ", 1)[0] + "…"
    return {
        "question": f"Draft a reply to “{short}”?",
        "options": [
            f"Draft a reply from the specs (Recommended): answer from the specs and notes with their sources, "
            f"drafted in {NAMES.get(lang, lang)}; shown here only, never sent",
            "Skip it: draft nothing; the question stays in the Asked of you list",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("detect")
    d.add_argument("--source", required=True, help="the source file (a mail, a meeting note, a chat export)")
    d.add_argument("--user", default=None, help="your name, so a question that names you counts")
    args = parser.parse_args(argv)
    path = Path(args.source)
    if not path.is_file():
        sys.stdout.write(json.dumps({"ok": False, "code": "source", "line": f"no file: {path}"}) + "\n")
        return 2
    out = detect(path.read_text(encoding="utf-8", errors="replace"), args.user)
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
