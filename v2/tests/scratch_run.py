"""Run the whole v2 test suite with a scratch project folder name (2.0.0-alpha.21).

    python v2/tests/scratch_run.py [.kit-scratch]

Sets the test-only ``CRAV1_2_PROJECT_DIR_FOR_TESTS`` before the engine is
imported, so every engine module and every test reads the scratch name from
``crav1_2.names``. It passes only when the suite is green and nothing made a
folder with today's name: ``os.mkdir`` refuses that name for this process,
and every temporary folder the run (and its child processes) made is
checked for it at the end. CI runs it as its own step after the normal run.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

OVERRIDE = "CRAV1_2_PROJECT_DIR_FOR_TESTS"
SCRATCH = ".kit-scratch"
TODAY = "." + "crav1-2"


def main(argv: list[str]) -> int:
    quiet = "-q" in argv
    words = [arg for arg in argv if arg != "-q"]
    name = words[0] if words else SCRATCH
    if name == TODAY:
        print(f"Refused: the scratch name must differ from {TODAY}.", file=sys.stderr)
        return 2
    os.environ[OVERRIDE] = name
    run_tmp = tempfile.mkdtemp(prefix="kit-scratch-run-")
    # Child processes (git, the engine CLI) inherit both: their temporary folders land here too.
    os.environ["TMPDIR"] = run_tmp
    tempfile.tempdir = None
    made: list[str] = []
    real_mkdir = os.mkdir

    def guarded_mkdir(path, *args, **kwargs):
        if TODAY in Path(os.fsdecode(path)).parts:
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
    try:
        suite = unittest.defaultTestLoader.discover(str(here), top_level_dir=str(here))
        result = unittest.TextTestRunner(verbosity=1 if quiet else 2).run(suite)
        left = sorted(str(path) for path in Path(run_tmp).rglob(TODAY))
    finally:
        os.mkdir = real_mkdir
        shutil.rmtree(run_tmp, ignore_errors=True)
    for path in made + left:
        print(f"FAIL  made {path}", file=sys.stderr)
    print(f"scratch run: folder name {name}, {result.testsRun} tests, "
          f"{'green' if result.wasSuccessful() else 'not green'}, {len(made) + len(left)} folder(s) named {TODAY}")
    return 0 if result.wasSuccessful() and not made and not left else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
