"""Hook: scenarios without a test (phase 2 Given/When/Then ids).

The ready check calls scenarios_without_tests() for every slice. The phase-2
Given/When/Then parser is not on main yet, so the check is not built: the
hook says so and lists nothing. When phase 2 lands a module
`crav1_2.gwt` with `scenarios_without_tests(root) -> list[dict]` (each item
`{"id": "S-...", "title": "..."}`), this hook calls it and the ready check
shows the list. It stays read-only either way.
"""

from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path

PARSER = "crav1_2.gwt"
NOT_BUILT = ("Scenarios without a test (phase-2 Given/When/Then ids) are not checked yet: "
             "the phase-2 parser is not on main.")


def scenarios_without_tests(root: Path) -> dict:
    if importlib.util.find_spec(PARSER) is None:
        return {"checked": False, "reason": NOT_BUILT, "scenarios": []}
    module = importlib.import_module(PARSER)
    finder = getattr(module, "scenarios_without_tests", None)
    if not callable(finder):
        return {"checked": False, "reason": NOT_BUILT, "scenarios": []}
    return {"checked": True, "reason": "", "scenarios": list(finder(root))}
