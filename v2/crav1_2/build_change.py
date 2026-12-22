"""``build change <slug> "<change>" [yes]``: build a change (2.0.0-alpha.37; A6 D6 = A, C086).

A change is built under a spec. With a spec at the slug, the change becomes one task of it (``task-add``), built
by one fresh worker like any task. With no spec yet, a new one-sentence spec is written first through ``spec
new-spec`` (the change is the sentence; no questions), then the task is added. Without ``yes`` it prints what it
would do and writes nothing.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ship_git as sg
from crav1_2 import words as wt
from crav1_2.claims import run_next
from crav1_2.errors import EngineError
from crav1_2.paths import spec_rel

USAGE = 'build change <slug> "<change>" [repo <name>] [yes]'


def change_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2 import spec_new, task_add  # noqa: PLC0415
    from crav1_2.repo import append_events, require_init  # noqa: PLC0415

    if len(rest) != 2:
        raise EngineError(f"Refused: build change takes the slug, then the change in quotes. Words: `{USAGE}`.")
    slug, change = rest[0], " ".join(rest[1].split())
    if not change:
        raise EngineError("Refused: say the change in one sentence, in quotes.")
    from crav1_2.schema import SPEC_SLUG  # noqa: PLC0415

    if not SPEC_SLUG.fullmatch(slug):
        raise EngineError(f"Refused: {slug} is not a spec slug. A slug is lower-case words joined by -, like "
                          f"feed-intake. Words: `{USAGE}`.")
    require_init(project)
    if name:
        sg.code_root(project, name)
    has_spec = (project / spec_rel(slug)).is_file()
    payload = {"sentence": change}
    if not has_spec:
        spec_new.parse_payload(slug, payload)  # refuses a sentence the spec cannot hold, before anything
    if not yes:
        if has_spec:
            found = task_add.plan(project, [slug, change])
            what = f"add {found['handle']} {change} to the spec {slug}, then build it in one fresh worker"
        else:
            spec_new.new_spec(project, [slug], payload)  # refuses a slug that cannot take a new spec
            what = (f"write the one-sentence spec {spec_rel(slug)} first through spec new-spec (the sentence: "
                    f"{change}), then add T1 {change} and build it in one fresh worker")
        return {"wrote": False, "slug": slug, "spec": has_spec,
                "text": f"No spec at {spec_rel(slug)} yet.\n" * (not has_spec) + f"Would {what}. Wrote nothing.\n",
                "ending": run_next([("Say yes to do it; the skill adds yes to the same words:",
                                     f'build change {slug} "{change}" yes')])}
    lines = []
    if not has_spec:
        written = spec_new.new_spec(project, [slug, "yes"], payload)
        lines.append(f"Wrote the one-sentence spec {written['spec']} (note {written['note_id']}).")
    found = task_add.plan(project, [slug, change])
    append_events(project, found["events"])
    task_add._view(project, slug)
    task = found["events"][-1]["data"]["task"]
    lines.append(f"Added {found['handle']} {change} to {slug} ({task}).")
    ending = run_next([("Build it in one fresh worker:", wt.command("build", "build-task", slug, found["handle"]))])
    return {"wrote": True, "slug": slug, "spec_written": not has_spec, "task": task, "handle": found["handle"],
            "text": "\n".join(lines) + "\n", "ending": ending}
