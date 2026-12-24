"""Model use per run: the four counts the 2026-12-01 audit proposes.

A coarse estimate, not a tokenizer: one token per four characters of the
UTF-8 text, rounded up. Good enough to compare commands and runs.

- ``script_result``: the engine's JSON result (this field left out).
- ``raw_files``: files the reply asks the model or an agent to read
  (``finder_files`` before 2.0.0-alpha.9), by their size on disk.
- ``echo``: text the skill tells the model to print as it is (``ending``,
  ``card_text``, and on a dry run ``cards`` and ``proposed_items``).
- ``judgment``: what the model wrote that is not an echo and that reached
  the engine: the finder JSON and the card words.

The token baseline (2.0.0-alpha.46): per shipped skill, its ``SKILL.md`` and
the reference its common word loads, written to ``v2/docs/token-baseline.md``
by ``python -m crav1_2.measure baseline write`` (``baseline`` alone prints it).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ESTIMATE = "characters / 4, rounded up"
KEY = "model_use"


def tokens(text: str | None) -> int:
    return (len(text or "") + 3) // 4


def _dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _raw_files(result: dict) -> int:
    total = 0
    for path in (result.get("finder_files") or {}).values():
        try:
            total += tokens(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, TypeError):
            continue
    return total


def _echo(result: dict) -> int:
    count = tokens(result.get("ending") or "") + tokens(result.get("card_text") or "")
    if result.get("dry_run"):
        count += tokens(_dump(result.get("cards") or [])) + tokens(_dump(result.get("proposed_items") or []))
    return count


def judgment_of(answer: str | None, picks: list[int], payload: dict | None) -> int:
    """The model-written input of this call: the finder JSON, the card word, and any picks."""
    count = 0
    if isinstance(payload, dict) and "finder" in payload:
        count += tokens(_dump(payload["finder"]))
    count += tokens(" ".join([answer or "", *(str(pick) for pick in picks)]).strip())
    return count


_REFERENCE = re.compile(r"`(references/[A-Za-z0-9_.-]+\.md)`")
BASELINE_DOC = "docs/token-baseline.md"
BASELINE_COMMAND = "python -m crav1_2.measure baseline write"


def common_reference(skill_text: str) -> str | None:
    """The reference the common word loads: the ``references/<file>.md`` the skill's ``SKILL.md`` names most often in
    a code span, anywhere in the file (most of them sit in its word table), the first named on a tie. A skill that
    names none has none."""
    found = _REFERENCE.findall(skill_text)
    if not found:
        return None
    return max(dict.fromkeys(found), key=found.count)


def token_baseline(kit: Path) -> list[dict]:
    """The token baseline per shipped skill (2.0.0-alpha.46): its ``SKILL.md`` and the reference the common word
    loads, by the same estimate as ``model_use``."""
    from crav1_2 import names  # noqa: PLC0415

    rows = []
    for folder in sorted(path for path in (kit / "skills").iterdir()
                         if path.is_dir() and path.name.startswith(names.SKILL_PREFIX)):
        skill_text = (folder / "SKILL.md").read_text(encoding="utf-8")
        ref = common_reference(skill_text)
        ref_text = (folder / ref).read_text(encoding="utf-8") if ref and (folder / ref).is_file() else ""
        rows.append({"skill": folder.name[len(names.SKILL_PREFIX):], "skill_md": tokens(skill_text),
                     "reference": ref, "reference_tokens": tokens(ref_text),
                     "total": tokens(skill_text) + tokens(ref_text)})
    return rows


def baseline_text(rows: list[dict]) -> str:
    lines = [
        "# Token baseline",
        "",
        "The model's load per skill run, first recorded at 2.0.0-alpha.46 for the 2.0.0 release: the skill's "
        "`SKILL.md` plus the one reference its common word loads. The reference rule (`measure.common_reference`): "
        "the `references/<file>.md` that `SKILL.md` names most often in a code span, anywhere in the file, and the "
        f"first one named on a tie; a skill that names none has none. Tokens are estimated as {ESTIMATE}, the same estimate as `model_use`, on the skill "
        f"text before install fills its tokens. Rebuild it from `v2/` with `{BASELINE_COMMAND}`; a test checks it "
        "matches the skill text, so a change to a skill shows here as a diff.",
        "",
        "| Skill | SKILL.md | Common reference | Reference | Total |",
        "| --- | ---: | --- | ---: | ---: |",
    ]
    for row in rows:
        ref = f"`{row['reference']}`" if row["reference"] else "none"
        lines.append(f"| {row['skill']} | {row['skill_md']} | {ref} | {row['reference_tokens']} | {row['total']} |")
    total = sum(row["total"] for row in rows)
    lines += ["", f"All {len(rows)} skills: {total} tokens.", ""]
    return "\n".join(lines)


def _main(argv: list[str]) -> int:
    kit = Path(__file__).resolve().parent.parent
    if argv not in (["baseline"], ["baseline", "write"]):
        print("Refused: words are baseline, or baseline write.", file=sys.stderr)
        return 2
    text = baseline_text(token_baseline(kit))
    if argv[-1] == "write":
        (kit / BASELINE_DOC).write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {BASELINE_DOC}.")
    else:
        print(text, end="")
    return 0


def measured(result: dict, judgment: int | None = None) -> dict:
    """The result with ``model_use`` placed right after ``wrote``."""
    if judgment is None:
        judgment = (result.get(KEY) or {}).get("judgment", 0)
    body = {key: value for key, value in result.items() if key != KEY}
    use = {
        "script_result": tokens(_dump(body)),
        "raw_files": _raw_files(body),
        "echo": _echo(body),
        "judgment": judgment,
        "estimate": ESTIMATE,
    }
    out: dict = {}
    for key, value in body.items():
        out[key] = value
        if key == "wrote":
            out[KEY] = use
    if KEY not in out:
        out[KEY] = use
    return out


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
