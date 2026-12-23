"""Run the whole v2 test suite with a scratch project folder name and content root (2.0.0-alpha.21, alpha.25).

    python v2/tests/scratch_run.py [.kit-scratch] [-q] [test_module ...]

Sets the test-only ``CRAV1_2_PROJECT_DIR_FOR_TESTS`` and
``CRAV1_2_CONTENT_ROOT_FOR_TESTS`` before the engine is imported, so every
engine module and every test reads the scratch names from ``crav1_2.names``.
It passes only when the suite is green and nothing made a folder with
today's names: ``os.mkdir`` refuses the project folder name, and a content
root part (``sot``, ``specs``, ``views``, ``design``) under a folder with
today's content root name, for this process, and every temporary folder the
run (and its child processes) made is checked for both at the end. CI runs
it as its own step after the normal run.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

OVERRIDE = "CRAV1_2_PROJECT_DIR_FOR_TESTS"
CONTENT_OVERRIDE = "CRAV1_2_CONTENT_ROOT_FOR_TESTS"
DOWNLOADS_OVERRIDE = "CRAV1_2_DOWNLOADS_FOR_TESTS"
SCRATCH = ".kit-scratch"
SCRATCH_CONTENT = "kit-scratch-content"
TODAY = "." + "crav1-2"
TODAY_CONTENT = "crav1"
CONTENT_PARTS = {"sot", "specs", "views", "design"}


def _content_folder(path: Path) -> bool:
    """A content root part under a folder named like today's content root, as in ``<tmp>/crav1/sot``."""
    parts = path.parts
    return any(parts[index] == TODAY_CONTENT and parts[index + 1] in CONTENT_PARTS for index in range(len(parts) - 1))


def main(argv: list[str]) -> int:
    quiet = "-q" in argv
    # Test module names (2.0.0-alpha.46) run only those modules, so a parallel run can split the suite.
    modules = [arg for arg in argv if arg.startswith("test_")]
    words = [arg for arg in argv if arg != "-q" and arg not in modules]
    name = words[0] if words else SCRATCH
    if name == TODAY:
        print(f"Refused: the scratch name must differ from {TODAY}.", file=sys.stderr)
        return 2
    os.environ[OVERRIDE] = name
    os.environ[CONTENT_OVERRIDE] = SCRATCH_CONTENT
    run_tmp = tempfile.mkdtemp(prefix="kit-scratch-run-")
    # Child processes (git, the engine CLI) inherit both: their temporary folders land here too.
    os.environ["TMPDIR"] = run_tmp
    # An export's outside files (2.0.0-alpha.44) go to a scratch Downloads folder, never the one under your home.
    os.environ[DOWNLOADS_OVERRIDE] = os.path.join(run_tmp, "downloads")
    tempfile.tempdir = None
    made: list[str] = []
    real_mkdir = os.mkdir

    def guarded_mkdir(path, *args, **kwargs):
        target = Path(os.fsdecode(path))
        if TODAY in target.parts or _content_folder(target):
            made.append(os.fsdecode(path))
            raise PermissionError(f"scratch run: {path} uses today's folder name")
        return real_mkdir(path, *args, **kwargs)

    os.mkdir = guarded_mkdir
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parent)]
    from crav1_2 import names  # noqa: PLC0415  imported after the override is set

    if names.TEST_OVERRIDE != OVERRIDE or names.PROJECT_DIR != name:
        print(f"Refused: the engine did not take the scratch name ({names.PROJECT_DIR}).", file=sys.stderr)
        return 2
    if names.DOWNLOADS_OVERRIDE != DOWNLOADS_OVERRIDE:
        print("Refused: the engine did not take the scratch Downloads folder.", file=sys.stderr)
        return 2
    if names.CONTENT_ROOT_OVERRIDE != CONTENT_OVERRIDE or names.CONTENT_ROOT != SCRATCH_CONTENT:
        print(f"Refused: the engine did not take the scratch content root ({names.CONTENT_ROOT}).", file=sys.stderr)
        return 2
    try:
        suite = (unittest.defaultTestLoader.loadTestsFromNames([module.removesuffix(".py") for module in modules])
                 if modules else unittest.defaultTestLoader.discover(str(here), top_level_dir=str(here)))
        result = unittest.TextTestRunner(verbosity=1 if quiet else 2).run(suite)
        left = sorted(str(path) for path in Path(run_tmp).rglob(TODAY))
        left += sorted(str(path) for path in Path(run_tmp).rglob(TODAY_CONTENT)
                       if path.is_dir() and any((path / part).exists() for part in CONTENT_PARTS))
    finally:
        os.mkdir = real_mkdir
        shutil.rmtree(run_tmp, ignore_errors=True)
    for path in made + left:
        print(f"FAIL  made {path}", file=sys.stderr)
    print(f"scratch run: folder name {name}, content root {SCRATCH_CONTENT}, {result.testsRun} tests, "
          f"{'green' if result.wasSuccessful() else 'not green'}, {len(made) + len(left)} folder(s) named "
          f"{TODAY} or {TODAY_CONTENT}")
    return 0 if result.wasSuccessful() and not made and not left else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
