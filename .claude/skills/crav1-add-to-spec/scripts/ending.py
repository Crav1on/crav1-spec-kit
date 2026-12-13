#!/usr/bin/env python3
"""Endings for /crav1-add-to-spec, from the shared run-ending helper (1.200.0).

Run next comes first. A design branch that is checked out or owns the change
is a stay card, and the ending never tells you to switch to the default branch.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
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


def _helper():
    path = Path(__file__).resolve().parents[2] / "crav1-tasks-ready-to-build" / "scripts" / "run_ending.py"
    spec = importlib.util.spec_from_file_location("run_ending_add", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build(state: dict) -> dict:
    """state: root, slug, changed, reopened, uncommitted. Prints nothing."""
    helper = _helper()
    card = helper.design_branch_card(state["root"]) if state.get("root") else None
    slug = str(state.get("slug") or "").strip()
    count = state.get("uncommitted") or None
    if state.get("reopened") and slug:
        ending = helper.compose(
            "The new information reopened the walk.",
            [("Resume the spec walk:", f"/crav1-tighten-and-plan-ready-to-build {slug}")],
            uncommitted=count)
    elif state.get("changed") and slug:
        ending = helper.compose(
            "The new information is not tightened yet.",
            [("Tighten the spec:", f"/crav1-tighten-spec {slug}")],
            uncommitted=count)
    else:
        ending = helper.compose("nothing needed now.", [], uncommitted=count)
    out = {"ending": ending, "card": card, "switch_to_default": False}
    # 1.218.0: say plainly whether the new spec line creates work.
    covered = str(state.get("covered_by") or "").strip()
    if covered:
        out["work_line"] = f"No new work: {covered} already covers the new spec line."
    elif state.get("creates_work"):
        out["work_line"] = ("The new spec line creates work: no task covers it yet. "
                            "Add as work? (crav1-docs/reference/gap-path.md)")
    if out.get("work_line"):
        out["ending"] = out["work_line"] + "\n\n" + out["ending"]
    # 1.220.0: questions in the source addressed to you, after Run next.
    asked = [item for item in (state.get("asked_of_you") or []) if item.get("question")]
    if asked:
        lines = ["Asked of you:"]
        for i, item in enumerate(asked, 1):
            where = f" (line {item['line']})" if item.get("line") else ""
            lines.append(f"{i}. \"{item['question']}\"{where}")
        out["asked_of_you"] = asked
        out["cards"] = [item["card"] for item in asked if item.get("card")]
        out["ending"] = out["ending"].rstrip("\n") + "\n\n" + "\n".join(lines)
    # 1.220.0: every place the run wrote, in one line.
    if state.get("written") is not None:
        out["written_line"] = _destinations().written(
            [_destinations().parse_entry(entry) for entry in state.get("written") or []])
        out["ending"] = out["ending"].rstrip("\n") + "\n\n" + out["written_line"]
    return out


def _destinations():
    path = Path(__file__).resolve().parents[2] / "crav1-finalize-commit" / "scripts" / "destinations.py"
    spec = importlib.util.spec_from_file_location("destinations_add", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _bind_vendor(argv):
    """1.201.0: --vendor codex prints $crav1- commands. The default stays /."""
    source = sys.argv[1:] if argv is None else argv
    if "--vendor" not in source and not any(str(item).startswith("--vendor=") for item in source):
        return argv
    path = Path(__file__).resolve().parents[2] / "crav1-update-kit" / "scripts" / "vendor_prefix.py"
    if not path.is_file():
        print("Refused: --vendor needs the vendor table.", file=sys.stderr)
        raise SystemExit(2)
    import importlib.util
    spec = importlib.util.spec_from_file_location("crav1_vendor_prefix", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.install_from_argv(argv)


def main(argv=None) -> int:
    argv = _bind_vendor(argv)
    parser = argparse.ArgumentParser(description="Print the add-to-spec ending.")
    parser.add_argument("--root", default="")
    parser.add_argument("--slug", default="")
    parser.add_argument("--changed", action="store_true")
    parser.add_argument("--reopened", action="store_true")
    parser.add_argument("--uncommitted", type=int, default=0)
    parser.add_argument("--creates-work", action="store_true",
                        help="the new spec line has no task yet (gap_path.py check said real-gap, 1.218.0)")
    parser.add_argument("--covered-by", default="", help="the T# that already covers the new spec line (1.218.0)")
    parser.add_argument("--asked-of-you", default="", help="asked_of_you.py detect JSON file (1.220.0)")
    parser.add_argument("--written", action="append", default=None,
                        help="<kind>:<target> for each place written; repeatable (1.220.0)")
    args = parser.parse_args(argv)
    asked = []
    if args.asked_of_you:
        asked = (json.loads(Path(args.asked_of_you).read_text(encoding="utf-8")) or {}).get("asked") or []
    result = build({"root": args.root, "slug": args.slug, "changed": args.changed,
                    "reopened": args.reopened, "uncommitted": args.uncommitted or None,
                    "creates_work": args.creates_work, "covered_by": args.covered_by,
                    "asked_of_you": asked, "written": args.written})
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
