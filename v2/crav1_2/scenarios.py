"""Acceptance checks as Given/When/Then scenarios.

A behaviour check is a scenario with a stable id::

    ### AC1: Person A signs in with a work account
    Given a work account for person A
    When person A signs in
    Then the sample-org portal shows the start page

Data variations use one scenario and an example table (Scenario Outline
style). A step names a column as ``<column>``::

    Examples:
    | account | message |
    | --- | --- |
    | locked | Your account is locked |

MUST rules and non-functional limits stay plain statements (bullets). The
keywords Given, When, Then, And, But, and Examples stay English, even when
the rest of the spec is in another language. Scenarios are plain spec text:
the kit does not assume a language or a test framework.

This module parses scenarios and their ids, lints them, and builds the card
that converts old 1.x acceptance checks into scenarios. The ready check calls
``scenarios_without_tests``, which reads the slice spec through
``ready_check_rows`` and lists each scenario whose ``test`` is empty.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2.errors import EngineError
from crav1_2.lines import line_has_mark
from crav1_2.names import SPECS_DIR
from crav1_2.refs import CODE, ref, short, spec_names
from crav1_2.schema import SPEC_SLUG

KEYWORDS = ("Given", "When", "Then", "And", "But")
EXAMPLES = "Examples:"
# First words that mean a step was written in another language's keywords.
FOREIGN = {
    "givet", "när", "då", "så", "och", "men", "exempel:",
    "angenommen", "gegeben", "wenn", "dann", "und", "aber", "beispiele:",
    "soit", "étant", "quand", "alors", "exemples:",
    "dado", "dada", "cuando", "entonces", "pero", "ejemplos:",
    "stel", "gegeven", "als", "dan", "voorbeelden:",
}
_HEADING = re.compile(r"^(#{3,4})\s+(?:Scenario(?: Outline)?:\s*)?(?:(AC\d+)\s*[:.]\s*)?(.*?)\s*$")
_SECTION = re.compile(r"^##\s+(.+?)\s*$")
_ACCEPT = re.compile(r"acceptan|godk[äa]nn|akzeptanz|aceptaci", re.IGNORECASE)
_BULLET = re.compile(r"^- (?:\[[ xX]\]\s*)?(?:(AC\d+)\s*[:.]\s*)?(.*)$")
_PLACEHOLDER = re.compile(r"<([^<>\s][^<>]*)>")
_RULE = re.compile(r"\b(?:MUST|SHALL|MUST NOT|SHALL NOT|SKA|FÅR INTE|MÅSTE)\b")
_LIMIT = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:ms|milliseconds?|s|secs?|seconds?|sekunder|minutes?|minuter|hours?|timmar|"
    r"%|percent|procent|KB|MB|GB|TB|rps|requests?|users?|anv[äa]ndare)\b"
    r"|\b(?:within|at most|at least|p95|p99|uptime|latency|throughput|inom|högst|minst)\b",
    re.IGNORECASE,
)
_SEPARATOR = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")
_SPEC_REF = re.compile(r"AC\d+|C\d+|Q\d+|S\d+")


@dataclass
class Scenario:
    id: str | None
    name: str
    line: int
    steps: list[tuple[str, str, int]] = field(default_factory=list)
    examples: dict | None = None
    # (code, message, line): each problem keeps the line it is on.
    problems: list[tuple[str, str, int]] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "line": self.line,
            "steps": [{"keyword": key, "text": text, "line": line} for key, text, line in self.steps],
            "examples": self.examples,
            # The parser does not look for a covering test. scenarios_without_tests
            # lists a scenario whose test is empty.
            "test": None,
        }


def parse_spec(text: str) -> dict:
    """Scenarios, plain statements, and loose steps in one spec.

    A scenario is a ``###`` or ``####`` heading followed by step lines, with
    an optional ``Examples:`` table. Inside an acceptance section (any ``##``
    heading that says acceptance, in English or Swedish) a ``###`` heading is
    always a scenario, so a heading with no AC id is a missing id. Outside it,
    a heading is a scenario only when it carries an AC id. A bullet in an
    acceptance section is a plain statement: a rule, a limit, or an old
    behaviour check that the conversion card can offer to turn into a scenario.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    scenarios: list[Scenario] = []
    statements: list[dict] = []
    loose: list[dict] = []
    section = ""
    in_accept = False
    accept_start: int | None = None
    accept_end: int | None = None
    current: Scenario | None = None
    in_examples = False
    fence: str | None = None
    index = 0
    while index < len(lines):
        raw = lines[index]
        number = index + 1
        stripped = raw.strip()
        # A fenced block is literal text: no scenario, step, or check inside it.
        if fence is not None:
            if stripped.startswith(fence):
                fence = None
            index += 1
            continue
        if stripped.startswith(("```", "~~~")):
            current = _close(current, scenarios)
            in_examples = False
            fence = stripped[:3]
            index += 1
            continue
        section_match = _SECTION.match(raw)
        if section_match:
            current = _close(current, scenarios)
            in_examples = False
            section = section_match.group(1)
            if accept_start is not None and accept_end is None:
                accept_end = index
            in_accept = bool(_ACCEPT.search(section))
            if in_accept and accept_start is None:
                accept_start = index
            index += 1
            continue
        heading = _HEADING.match(raw)
        if heading:
            current = _close(current, scenarios)
            in_examples = False
            code, name = heading.group(2), heading.group(3)
            if code or (in_accept and _steps_follow(lines, index)):
                current = Scenario(id=code, name=name.strip(), line=number)
            index += 1
            continue
        if current is not None:
            if stripped == "":
                nxt = _next_nonblank(lines, index)
                if nxt is not None and (lines[nxt].strip() == EXAMPLES or (in_examples and lines[nxt].strip().startswith("|"))):
                    index += 1
                    continue
                current = _close(current, scenarios)
                in_examples = False
                index += 1
                continue
            if stripped == EXAMPLES:
                in_examples = True
                current.examples = {"header": [], "rows": []}
                index += 1
                continue
            if in_examples:
                if stripped.startswith("|"):
                    if _SEPARATOR.match(stripped):
                        index += 1
                        continue
                    cells = [cell.strip() for cell in stripped.strip("|").split("|")]
                    if not current.examples["header"]:
                        current.examples["header"] = cells
                    else:
                        current.examples["rows"].append(cells)
                    index += 1
                    continue
                current.problems.append(("scenario-examples", "an example table has only table rows after Examples", number))
                index += 1
                continue
            keyword = _keyword(stripped)
            if keyword:
                step = stripped[len(keyword):].strip()
                current.steps.append((keyword, step, number))
                if not step:
                    current.problems.append(("scenario-keyword", f"line {number} has {keyword} and no step text", number))
            else:
                word = stripped.split(" ", 1)[0]
                first = word.casefold()
                near = _near_keyword(word)
                if first in FOREIGN:
                    current.problems.append(("scenario-keyword", f"line {number} starts with {word}. Keywords stay English: Given, When, Then, And, But", number))
                elif near:
                    current.problems.append(("scenario-keyword", f"line {number} starts with {word}. Write {near}, capitalised, with no colon", number))
                elif stripped.startswith("- "):
                    current = _close(current, scenarios)
                    continue
                else:
                    current.problems.append(("scenario-keyword", f"line {number} is not a Given, When, Then, And, or But step", number))
            index += 1
            continue
        if in_accept and _keyword(stripped) in {"Given", "When", "Then"}:
            loose.append({"line": number, "text": stripped, "section": section})
            index += 1
            continue
        if in_accept:
            bullet = _BULLET.match(raw)
            if bullet and bullet.group(2).strip():
                # Indented lines right under the bullet (a wrapped line, a sub-bullet) belong to it.
                indices = [index]
                probe = index + 1
                while probe < len(lines) and lines[probe].strip() and lines[probe][:1] in {" ", "\t"}:
                    indices.append(probe)
                    probe += 1
                parts = [bullet.group(2)] + [lines[i].strip() for i in indices[1:]]
                body = re.sub(r"\s*<!--.*?-->\s*", " ", " ".join(parts)).strip()
                statements.append({
                    "line": number,
                    "index": index,
                    "indices": indices,
                    "id": bullet.group(1),
                    "text": body,
                    "kind": classify(body),
                    "owned": any("crav1-2:item" in lines[i] for i in indices),
                })
                index = probe
                continue
        index += 1
    _close(current, scenarios)
    if accept_start is not None and accept_end is None:
        accept_end = len(lines)
    return {
        "scenarios": scenarios,
        "statements": statements,
        "loose": loose,
        "accept_span": (accept_start, accept_end) if accept_start is not None else None,
        "lines": lines,
    }


def _steps_follow(lines: list[str], index: int) -> bool:
    """An id-less heading in an acceptance section is a scenario only when steps follow it."""
    nxt = _next_nonblank(lines, index)
    if nxt is None:
        return False
    first = lines[nxt].strip().split(" ", 1)[0]
    return _keyword(lines[nxt].strip()) is not None or first.casefold() in FOREIGN


def classify(text: str) -> str:
    """rule (MUST), limit (a non-functional number or bound), or behaviour."""
    if _RULE.search(text):
        return "rule"
    if _LIMIT.search(text):
        return "limit"
    return "behaviour"


def _keyword(stripped: str) -> str | None:
    for keyword in KEYWORDS:
        if stripped == keyword or stripped.startswith(keyword + " "):
            return keyword
    return None


def _near_keyword(word: str) -> str | None:
    """The keyword a malformed first word was meant to be: ``given``, ``Then:``, ``WHEN``."""
    bare = word.rstrip(":,.").casefold()
    for keyword in KEYWORDS:
        if bare == keyword.casefold() and word != keyword:
            return keyword
    return None


def _next_nonblank(lines: list[str], index: int) -> int | None:
    for probe in range(index + 1, len(lines)):
        if lines[probe].strip():
            return probe
    return None


def _close(current: Scenario | None, scenarios: list[Scenario]) -> None:
    if current is not None:
        scenarios.append(current)
    return None


def scenario_ids(text: str) -> list[str]:
    return [item.id for item in parse_spec(text)["scenarios"] if item.id]


def ready_check_rows(text: str) -> list[dict]:
    """One row per scenario with an id. ``test`` stays None.

    ``scenarios_without_tests`` reads these rows. This parser does not look
    for a covering test, so ``test`` stays empty and the ready check lists
    the scenario.
    """
    return [item.as_dict() for item in parse_spec(text)["scenarios"] if item.id]


# Lint ---------------------------------------------------------------------


def lint_scenarios(text: str, spec: str | None = None, parsed: dict | None = None) -> list[dict]:
    """Scenario problems, each with its code, the scenario id when it has one, and its line.

    A scenario needs an AC id that no other scenario or check uses, a name,
    a Then step, and Given, When, and Then in that order. Every step starts
    with an English keyword, capitalised, with text after it. A step that
    names a spec id (AC, C, Q, or S) must name one the spec has.
    """
    parsed = parsed if parsed is not None else parse_spec(text)
    findings: list[dict] = []

    def add(code: str, message: str, ident: str | None, line: int) -> None:
        row = {"code": code, "message": message, "line": line}
        if ident:
            row["id"] = ident
        if spec:
            row["spec"] = spec
        findings.append(row)

    seen: dict[str, str] = {}
    for item in parsed["scenarios"]:
        label = short(item.name, item.id) if item.id else (item.name or "A scenario")
        if not item.id:
            add("scenario-id-missing", f"Scenario {item.name or 'with no name'} on line {item.line} has no AC id.", None, item.line)
        else:
            if item.id in seen:
                add("scenario-id-duplicate", f"{seen[item.id]} and {label} share one id.", item.id, item.line)
            else:
                seen[item.id] = label
        if not item.name:
            add("scenario-name", f"{label} has no name after its id.", item.id, item.line)
        order = [key for key, _text, _line in item.steps if key in {"Given", "When", "Then"}]
        first = item.steps[0][0] if item.steps else None
        if "Then" not in order:
            add("scenario-then-missing", f"{label} has no Then step.", item.id, item.line)
        elif first in {"And", "But"} or order != sorted(order, key=["Given", "When", "Then"].index) or set(order) != {"Given", "When", "Then"}:
            add("scenario-steps", f"{label} needs Given, When, and Then, in that order.", item.id, item.line)
        for code, problem, line in item.problems:
            add(code, f"{label}: {problem}.", item.id, line)
        for _key, step, _line in item.steps:
            if _RULE.search(step):
                add("scenario-rule", f"{label} says MUST. A MUST rule stays a plain statement, not a scenario.", item.id, item.line)
                break
        _lint_examples(item, label, add)
    for row in parsed["statements"]:
        if not row["id"]:
            continue
        label = short(row["text"], row["id"])
        if row["id"] in seen:
            add("scenario-id-duplicate", f"{seen[row['id']]} and {label} share one id.", row["id"], row["line"])
        else:
            seen[row["id"]] = label
    for row in parsed["loose"]:
        add("scenario-id-missing", f"Step on line {row['line']} is not under a scenario heading with an AC id.", None, row["line"])
    known = set(spec_names(text)) | set(seen)
    for item in parsed["scenarios"]:
        label = short(item.name, item.id) if item.id else (item.name or "A scenario")
        for _key, step, line in item.steps:
            for code in _step_refs(step):
                if code not in known:
                    add("scenario-ref-unknown", f"{label}: line {line} names {code}, which this spec does not have.", item.id, line)
    findings.sort(key=lambda row: row["line"])
    return findings


def _step_refs(step: str) -> list[str]:
    """Spec ids a step names: scenarios, constraints, questions, screens. Tasks live in tasks.md."""
    found = []
    for match in CODE.finditer(step):
        code = match.group(0)
        if _SPEC_REF.fullmatch(code) and code not in found:
            found.append(code)
    return found


def scenario_report(text: str, spec: str | None = None) -> dict:
    """The parser's plain data and its problems, as short JSON and text. Reads only ``text``."""
    parsed = parse_spec(text)
    problems = lint_scenarios(text, spec, parsed)
    rows = [item.as_dict() for item in parsed["scenarios"]]
    lines = [f"{len(rows)} scenario{'s' if len(rows) != 1 else ''}, "
             f"{len(problems)} problem{'s' if len(problems) != 1 else ''}."]
    lines.extend(f"- line {row['line']}: {row['message']} ({row['code']})" for row in problems)
    return {
        "ok": not problems,
        "scenarios": rows,
        "problems": problems,
        "text": "\n".join(lines) + "\n",
    }


def _lint_examples(item: Scenario, label: str, add) -> None:
    used = []
    for _key, step, _line in item.steps:
        for name in _PLACEHOLDER.findall(step):
            if name not in used:
                used.append(name)
    table = item.examples
    if used and not table:
        add("scenario-examples", f"{label} names <{used[0]}> but has no Examples table.", item.id, item.line)
        return
    if not table:
        return
    header = table.get("header") or []
    rows = table.get("rows") or []
    if not header or not rows:
        add("scenario-examples", f"{label} has an Examples table with no rows.", item.id, item.line)
        return
    for row in rows:
        if len(row) != len(header):
            add("scenario-examples", f"{label} has an example row with {len(row)} cells for {len(header)} columns.", item.id, item.line)
            break
    missing = [name for name in used if name not in header]
    if missing:
        add("scenario-examples", f"{label} names <{missing[0]}> but the table has no such column.", item.id, item.line)
    if not used:
        add("scenario-examples", f"{label} has an Examples table but no step names a <column>.", item.id, item.line)


def lint_repo_specs(repo: Path) -> list[dict]:
    root = repo / SPECS_DIR
    if not root.is_dir():
        return []
    findings = []
    for path in sorted(root.glob("*/spec.md")):
        slug = path.parent.name
        if not SPEC_SLUG.fullmatch(slug):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        findings.extend(lint_scenarios(text, slug))
    return findings


# Rendering ----------------------------------------------------------------


def render_scenario(ident: str, name: str, given: list[str], when: list[str], then: list[str], examples: dict | None = None) -> list[str]:
    lines = [f"### {ident}: {name}"]
    for keyword, steps in (("Given", given), ("When", when), ("Then", then)):
        for number, step in enumerate(steps):
            lines.append(f"{keyword if number == 0 else 'And'} {step}")
    if examples:
        header = examples["header"]
        lines.append("")
        lines.append(EXAMPLES)
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "|".join(" --- " for _ in header) + "|")
        for row in examples["rows"]:
            lines.append("| " + " | ".join(row) + " |")
    return lines


# Conversion card ----------------------------------------------------------

# The option words come from the words table (2.0.0-alpha.31): dry-run, then the card words.
_OPTIONS = wt.word("spec", "add-scenarios").options
_WORDS = "Words: <spec-slug>, " + ", ".join(_OPTIONS) + "."
_CARD_WORDS = set(_OPTIONS) - {"dry-run"}
_PROPOSAL_KEYS = {"check", "name", "given", "when", "then", "examples"}


TEMPLATE = Path(__file__).resolve().parent / "templates" / "spec.md"


def spec_template() -> str:
    """The 2.0 spec template. Acceptance checks are scenarios in it."""
    return TEMPLATE.read_text(encoding="utf-8")


def spec_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def scenarios_command(repo: Path, words: list[str], payload: dict | None) -> dict:
    slug, dry_run, answer, picks = _parse_words(words)
    rel = f"{SPECS_DIR}/{slug}/spec.md"
    path = repo / rel
    if not path.is_file():
        raise EngineError(f"Refused: {rel} does not exist.")
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415  spec_new reads this module's template

    reason = not_2_0_reason(repo, slug)
    if reason:
        # A 1.x spec is refused (2.0.0-alpha.31): the kit writes only 2.0 specs.
        raise EngineError(f"Refused: {reason}. add-scenarios works only on a 2.0 spec; start one with "
                          f"`{wt.command('spec', 'new-spec', '<slug>')}`.")
    try:
        # Bytes: keep CRLF, so the spec hash and the write see the file as it is.
        text = path.read_bytes().decode("utf-8")
    except UnicodeError as exc:
        raise EngineError(f"Refused: {rel} is not UTF-8 text.") from exc
    parsed = parse_spec(text)
    payload = payload or {}
    extra = set(payload) - {"proposals", "spec_hash"}
    if extra:
        raise EngineError(f"Refused: unknown field {sorted(extra)[0]}.")
    old = _old_checks(parsed)
    listing = _listing(slug, parsed, text, old)
    # The kept test suggestions (2.0.0-alpha.38, C049): the same engine as suggest-tests and make-plan.
    listing["suggested_tests"] = _suggested(repo, slug)
    if listing["suggested_tests"]:
        listing["text"] += "Kept test suggestions (`verify suggest`):\n" + "".join(
            f"- {line}\n" for line in listing["suggested_tests"])
    if "proposals" not in payload:
        if answer:
            raise EngineError("Refused: a card word needs the proposals the card showed.")
        return listing
    proposals = _proposals(payload["proposals"], old, parsed)
    card = _card(slug, proposals)
    result = dict(listing)
    result.update({
        "needs_proposal": False,
        "card": card["card"],
        "card_text": card["text"],
        "proposed": [{"check": row["number"], "id": row["id"], "lines": row["block"]} for row in proposals],
        "spec_hash": spec_hash(text),
        "ending": None,
    })
    if dry_run:
        if answer:
            raise EngineError("Refused: dry-run writes nothing and takes no card word.")
        result["dry_run"] = True
        return result
    if not answer:
        return result
    if payload.get("spec_hash") != spec_hash(text):
        raise EngineError("Refused: the spec changed since the card was shown. Run scenarios again for a fresh card.")
    if answer == "skip":
        result.update({"wrote": False, "card_text": "", "ending": "Run next: nothing needed now.\n"})
        return result
    if answer == "pick-some":
        if not picks:
            raise EngineError("Refused: pick-some takes numbers, for example 1 3.")
        numbers = {row["number"] for row in proposals}
        for number in picks:
            if number not in numbers:
                raise EngineError(f"Refused: {number} is not one of the listed checks.")
        chosen = [row for row in proposals if row["number"] in picks]
    else:
        if picks:
            raise EngineError("Refused: a number needs pick-some.")
        chosen = proposals
    updated = _apply(repo, rel, text, parsed, chosen)
    after = lint_scenarios(updated, slug)
    shown = ", ".join(short(row["name"], row["id"]) for row in chosen)
    ending = "\n".join([
        "Run next:",
        "The acceptance checks are scenarios now. Read the spec through once:",
        f"`{wt.one_x('crav1-tighten-spec', slug)}`",
        "",
        f"Also recorded: scenarios {shown} on {slug}.",
    ]) + "\n"
    result.update({
        "wrote": True,
        "card_text": "",
        "ending": ending,
        "findings": after,
        "scenarios": [item.as_dict() for item in parse_spec(updated)["scenarios"]],
    })
    return result


def _suggested(repo: Path, slug: str) -> list[str]:
    """The spec's kept test suggestions, or none when the log cannot be read."""
    from crav1_2.repo import show_state  # noqa: PLC0415
    from crav1_2.tests_suggest import kept, line  # noqa: PLC0415

    try:
        return [line(rec) for rec in kept(show_state(repo), slug)]
    except (EngineError, OSError, ValueError):
        return []


def _parse_words(words: list[str]) -> tuple[str, bool, str | None, list[int]]:
    slug = None
    dry_run = False
    answer = None
    picks: list[int] = []
    for word in words:
        if word == "dry-run":
            dry_run = True
        elif word in _CARD_WORDS:
            if answer and answer != word:
                raise EngineError("Refused: the card word is given twice and they differ.")
            answer = word
        elif re.fullmatch(r"\d+", word):
            picks.append(int(word))
        elif SPEC_SLUG.fullmatch(word) and slug is None:
            slug = word
        else:
            raise EngineError(f"Refused: unknown word {word}. {_WORDS}")
    if not slug:
        raise EngineError(f"Refused: a spec slug is missing. {_WORDS}")
    if picks and answer != "pick-some":
        raise EngineError("Refused: a number needs pick-some.")
    return slug, dry_run, answer, picks


def _old_checks(parsed: dict) -> list[dict]:
    rows = []
    span = parsed["accept_span"]
    for row in parsed["statements"]:
        if row["owned"]:
            continue
        # Conversion writes into the first acceptance section only, so only its checks are offered.
        if span is None or not span[0] < row["index"] < span[1]:
            continue
        rows.append(dict(row))
    for number, row in enumerate(rows, 1):
        row["number"] = number
    return rows


def _listing(slug: str, parsed: dict, text: str, old: list[dict]) -> dict:
    behaviour = [row for row in old if row["kind"] == "behaviour"]
    lines = []
    if parsed["scenarios"]:
        lines.append("Scenarios:")
        for item in parsed["scenarios"]:
            lines.append(f"- {ref(item.name, item.id) if item.id else (item.name or 'A scenario') + ' (no id)'}")
    plain = [row for row in old if row["kind"] != "behaviour"]
    if plain:
        lines.append("Plain statements that stay as they are:")
        for row in plain:
            shown = ref(row["text"], row["id"]) if row["id"] else row["text"]
            lines.append(f"- {shown} · {row['kind']}")
    if behaviour:
        lines.append("Old behaviour checks that can become scenarios:")
        for row in behaviour:
            shown = ref(row["text"], row["id"]) if row["id"] else row["text"]
            lines.append(f"{row['number']}. {shown}")
    findings = lint_scenarios(text, slug)
    if findings:
        lines.append("Lint:")
        lines.extend(f"- {row['message']}" for row in findings)
    return {
        "wrote": False,
        "dry_run": False,
        "spec": slug,
        "scenarios": [item.as_dict() for item in parsed["scenarios"]],
        "statements": [
            {"check": row["number"], "id": row["id"], "text": row["text"], "kind": row["kind"]} for row in old
        ],
        "findings": findings,
        "needs_proposal": bool(behaviour),
        "text": "\n".join(lines) + "\n" if lines else "No acceptance checks in this spec.\n",
        "card": None,
        "card_text": "",
        "ending": None if behaviour else "Run next: nothing needed now.\n",
    }


def _proposals(raw: object, old: list[dict], parsed: dict) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise EngineError("Refused: proposals must be a non-empty list.")
    by_number = {row["number"]: row for row in old}
    taken = {item.id for item in parsed["scenarios"] if item.id}
    # Every statement id counts, including a 2.0-owned line the card does not offer.
    taken.update(row["id"] for row in parsed["statements"] if row["id"])
    next_number = max((int(code[2:]) for code in taken), default=0)
    seen = set()
    rows = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise EngineError("Refused: a proposal must be an object.")
        extra = set(entry) - _PROPOSAL_KEYS
        if extra:
            raise EngineError(f"Refused: unknown proposal field {sorted(extra)[0]}.")
        number = entry.get("check")
        if number not in by_number:
            raise EngineError(f"Refused: check {number} is not one of the listed checks.")
        if number in seen:
            raise EngineError(f"Refused: check {number} has two proposals.")
        seen.add(number)
        check = by_number[number]
        if check["kind"] != "behaviour":
            raise EngineError(
                f"Refused: check {number} is a {check['kind']}. MUST rules and limits stay plain statements."
            )
        name = _one_line(entry.get("name"), "name")
        steps = {}
        for key in ("given", "when", "then"):
            value = entry.get(key)
            if isinstance(value, str):
                value = [value]
            if not isinstance(value, list) or not value:
                raise EngineError(f"Refused: a scenario needs {key} steps.")
            cleaned = []
            for step in value:
                step = _one_line(step, key)
                keyword = _keyword(step)
                if keyword:
                    step = step[len(keyword):].strip()
                cleaned.append(step)
            steps[key] = cleaned
        examples = _examples(entry.get("examples"))
        if check["id"]:
            ident = check["id"]
        else:
            next_number += 1
            ident = f"AC{next_number}"
        block = render_scenario(ident, name, steps["given"], steps["when"], steps["then"], examples)
        problems = lint_scenarios("## Acceptance checks\n\n" + "\n".join(block) + "\n")
        if problems:
            raise EngineError("Refused: " + problems[0]["message"])
        for line in block:
            if line_has_mark(line):
                raise EngineError("Refused: a scenario would write a 1.x mark.")
        rows.append({
            "number": number,
            "id": ident,
            "name": name,
            "old": check,
            "block": block,
        })
    rows.sort(key=lambda row: row["number"])
    return rows


def _examples(value: object) -> dict | None:
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) - {"header", "rows"}:
        raise EngineError("Refused: examples is an object with header and rows.")
    header = value.get("header")
    rows = value.get("rows")
    if not isinstance(header, list) or not header or not isinstance(rows, list) or not rows:
        raise EngineError("Refused: examples needs a header and at least one row.")
    clean_header = [_cell(cell) for cell in header]
    clean_rows = []
    for row in rows:
        if not isinstance(row, list) or len(row) != len(clean_header):
            raise EngineError("Refused: every example row has one cell per column.")
        clean_rows.append([_cell(cell) for cell in row])
    return {"header": clean_header, "rows": clean_rows}


def _cell(value: object) -> str:
    text = _one_line(value, "an example cell")
    if "|" in text:
        raise EngineError("Refused: an example cell cannot hold |.")
    return text


def _one_line(value: object, what: str) -> str:
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise EngineError(f"Refused: {what} must be text on one line.")
    text = str(value).strip()
    if not text or "\n" in text or "\r" in text:
        raise EngineError(f"Refused: {what} must be text on one line.")
    return text


def _card(slug: str, proposals: list[dict]) -> dict:
    count = len(proposals)
    noun = "check" if count == 1 else "checks"
    card = {
        "question": f"Turn {count} old acceptance {noun} on {slug} into scenarios?",
        "options": [
            {
                "word": "convert-all",
                "impact": "Replace each listed check with its scenario. An id the check had stays.",
                "undo": "Restore spec.md from git before you commit.",
            },
            {
                "word": "pick-some",
                "impact": "Replace only the numbered checks.",
                "undo": "Run scenarios again for a check you left out.",
            },
            {
                "word": "skip",
                "impact": "Leave the old checks as they are and write nothing.",
                "undo": "Run scenarios again.",
            },
        ],
        "recommended": None,
        "missing_fact": "Whether each scenario says what the old check meant. The spec owner can say.",
    }
    lines = []
    for row in proposals:
        old = row["old"]
        shown = ref(old["text"], old["id"]) if old["id"] else old["text"]
        lines.append(f"{row['number']}. Now: {shown}")
        lines.append(f"   Becomes {short(row['name'], row['id'])}:")
        lines.append("```text")
        lines.extend(row["block"])
        lines.append("```")
    lines.append("")
    lines.append(f"Card: {card['question']}")
    for option in card["options"]:
        label = " ".join(part.capitalize() for part in option["word"].split("-"))
        hint = " Type the numbers, e.g. 1 3." if option["word"] == "pick-some" else ""
        lines.append(f"- **{label}** (`{option['word']}`): {option['impact']}{hint} Undo: {option['undo']}")
    lines.append("Missing fact: " + card["missing_fact"])
    return {"card": card, "text": "\n".join(lines) + "\n"}


def _apply(repo: Path, rel: str, text: str, parsed: dict, chosen: list[dict]) -> str:
    from crav1_2.paths import guarded_convert

    span = parsed["accept_span"]
    if span is None:
        raise EngineError("Refused: the spec has no acceptance section.")
    lines = parsed["lines"]
    end = span[1]
    while end - 1 > span[0] and lines[end - 1].strip() == "":
        end -= 1
    block: list[str] = []
    for row in chosen:
        block.append("")
        block.extend(row["block"])
    removed = [index for row in chosen for index in row["old"]["indices"]]
    expected = {index: lines[index] for index in removed}
    return guarded_convert(repo, rel, text, removed=removed, expected=expected, insert_at=end, block=block, span=span)


def scenarios_without_tests(root: Path) -> dict:
    """Scenarios in this slice's spec that have no covering test.

    Reads ``spec.md`` through ``ready_check_rows``. A row whose ``test`` is
    empty is a scenario without a test. This build does not search the repo
    for a test, so every parsed scenario is listed. ``problems`` are the
    scenario lint findings for this spec (code, id, line, message). It
    writes nothing.
    """
    spec = Path(root) / "spec.md"
    if not spec.is_file():
        return {"checked": True, "reason": "", "scenarios": [], "problems": []}
    try:
        text = spec.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return {"checked": False, "reason": "spec.md is not UTF-8, so scenarios were not checked.",
                "scenarios": [], "problems": []}
    missing = []
    for row in ready_check_rows(text):
        if row.get("test"):
            continue
        missing.append({"id": row["id"], "title": (row.get("name") or "").strip()})
    problems = [
        {key: row[key] for key in ("code", "id", "line", "message") if key in row}
        for row in lint_scenarios(text, Path(root).name)
    ]
    return {"checked": True, "reason": "", "scenarios": missing, "problems": problems}
