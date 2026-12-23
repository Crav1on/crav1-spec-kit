"""``verify explore``: an exploratory pass of a built slice (2.0.0-alpha.38; C102).

A fresh worker uses the built slice the way a person would, beyond the scripted checks, and reports what it finds.
Each real bug becomes one ``nomination.recorded`` of kind bug for the spec, which goes to ``fix-bug`` (the shared
root-cause page, ``build cause``). Nothing else is written: no verify row, no tick, no task, no spec edit.

- ``verify explore <slug>`` (read-only): the packet for the worker: the built tasks, their proof lines, the
  acceptance items, and the rules of the pass.
- ``verify explore <slug> bug "<what goes wrong>" [where "<where>"] [yes]``: one real bug, nominated.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ids
from crav1_2 import words as wt
from crav1_2.claims import run_next
from crav1_2.errors import EngineError

USAGE = 'verify explore <slug> | verify explore <slug> bug "<what goes wrong>" [where "<where>"] [yes]'
RULES = ("use the built slice as a person would: odd inputs, an empty state, a second run, the edges of each "
         "acceptance item",
         "write nothing: no code, no test, no spec edit, no verify row",
         "report only a real bug, each with how to reproduce it; a wish or a style point is not a bug",
         "never touch a production system")


def explore_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2 import nominate as nm  # noqa: PLC0415
    from crav1_2 import verify as vf  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.verify_auto import proof_line  # noqa: PLC0415

    if not rest:
        raise EngineError(f"Refused: {USAGE}.")
    slug, words = rest[0], list(rest[1:])
    found = vf.read(project, slug, name)
    built = [row for row in found["rows"] if row["status"] in (vf.VERIFIED, vf.FAILED, vf.CLAIMED)]
    if not built:
        raise EngineError(f"Refused: nothing of {slug} is built yet, so there is nothing to explore. Build it first: "
                          f"`{wt.command('build', 'build-branch', slug)}`.")
    if not words:
        if yes:
            raise EngineError("Refused: verify explore only reads here; it takes no yes.")
        lines = [f"Explore {slug}: {len(built)} built task{'s' if len(built) != 1 else ''}."]
        lines += [f"- {row['handle']} {vf.cut(row['label'], 60)}: {row['text']}. "
                  f"{proof_line(project, found['state'], slug, row['task'])}" for row in built]
        lines += [f"- acceptance {item['id']}: {vf.cut(item['text'], 80)}" for item in (found["spec"] or {}).get(
            "items", [])]
        lines += ["Rules:", *(f"- {rule}" for rule in RULES)]
        return {"wrote": False, "slug": slug, "tasks": [row["handle"] for row in built],
                "text": "\n".join(lines) + "\n",
                "ending": run_next([("Nominate each real bug the pass finds, one at a time:",
                                     f"verify explore {slug} bug \"<what goes wrong>\"")])}
    where = nm._take(words, "where")
    if len(words) != 2 or words[0] != "bug":
        raise EngineError(f"Refused: {USAGE}.")
    text = " ".join(words[1].split())
    if not text:
        raise EngineError("Refused: say what goes wrong, in quotes.")
    data = {"kind": "bug", "text": text, "slice": found["slice"]}
    if where:
        data["ref"] = where
    new = nm.record(data)
    handle = ids.handle(new["data"]["nomination"])
    what = f"nominate the bug {handle} {nm.cut(text)}" + (f" ({where})" if where else "")
    if not yes:
        return {"wrote": False, "slug": slug, "text": f"Would {what}. Appends nomination.recorded (kind bug), nothing "
                "else. Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"verify explore {slug} bug \"...\"")])}
    append_events(project, [new])
    return {"wrote": True, "slug": slug, "nomination": new["data"]["nomination"], "handle": handle,
            "appended": ["nomination.recorded"],
            "text": f"Did {what}. Appended nomination.recorded. It goes to {wt.command('build', 'fix-bug')}: its "
                    "root-cause page comes first.\n",
            "ending": nm._cause_next(slug, handle)}


__all__ = ["explore_word"]
