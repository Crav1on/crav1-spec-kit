"""The parity ledger (2.0.0-alpha.49, 1.1): its derived parts follow its rows.

The capability statuses and function counts, the summary line and Appendix A are worked out from the function rows
(the ledger's rule "change the rows, then the capability line"). No row is `carried`, the `kit2` rows are dropped by
decision 26, and every `ported` row names a test that exists here. Reads the ledger only; writes nothing.
"""

from __future__ import annotations

import ast
import collections
import re
import unittest

from support import V2

LEDGER = V2 / "docs" / "parity-ledger.md"
TESTS = V2 / "tests"
SPLIT = re.compile(r"(?<!\\)\|")
WEAKEST = ("not yet", "later", "superseded", "folded")  # weakest first
ROW_KINDS = ("ported", "folded", "superseded", "dropped", "later", "kit tooling", "not yet")
CAP_KINDS = ("not yet", "partial", "ported", "folded", "superseded", "later", "kit tooling", "dropped")
KIT2 = re.compile(r"`kit2`|`(?:install|uninstall)-kit2|`flags-on kit2`|`kit2_line`|kit 2\.0 line")


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in SPLIT.split(line)[1:-1]]


def kind(status: str) -> str:
    for name in (*ROW_KINDS, "carried"):
        if status.startswith(name):
            return name
    return status


class Ledger:
    def __init__(self) -> None:
        self.lines = LEDGER.read_text(encoding="utf-8").split("\n")
        self.rows: list[dict] = []
        self.caps: dict[str, dict] = {}
        self.headings: dict[str, str] = {}
        cap, header, table = None, None, None
        for lineno, line in enumerate(self.lines, 1):
            heading = re.match(r"^### (C\d{3}):", line)
            if heading:
                cap, header = heading.group(1), None
                continue
            row = cells(line)
            if row[:2] == ["ID", "Area"]:
                table = row
            elif table and row and re.fullmatch(r"C\d{3}", row[0]):
                self.caps[row[0]] = dict(zip(table, row))
            elif table and not row:
                table = None
            if cap and line.startswith("1.x skills: "):
                self.headings[cap] = line
            if row[:1] == ["Function"] and "Status" in row:
                header = row
            elif cap and header and len(row) == len(header) and not set(row[0]) <= set("-: "):
                self.rows.append({"cap": cap, "line": lineno, **dict(zip(header, row))})
            elif not row:
                header = None

    def by_cap(self) -> dict[str, list[dict]]:
        out = collections.defaultdict(list)
        for row in self.rows:
            out[row["cap"]].append(row)
        return out


def cap_status(rows: list[dict]) -> str:
    """The ledger's rule: ported when every counted row is; partial when some are ported, or a `not yet` row's Note
    starts `partial:` (2.0.0-alpha.49), and some are not; else the weakest. Dropped and kit tooling rows are left out."""
    kinds = [kind(row["Status"]) for row in rows]
    counted = [name for name in kinds if name not in ("dropped", "kit tooling")]
    if not counted:
        return "kit tooling" if kinds and all(name == "kit tooling" for name in kinds) else "dropped"
    if all(name == "ported" for name in counted):
        return "ported"
    if "ported" in counted or any(kind(row["Status"]) == "not yet" and row["Note"].startswith("partial:")
                                  for row in rows):
        return "partial"
    return min(counted, key=WEAKEST.index)


class LedgerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ledger = Ledger()

    def test_capability_status_follows_rows(self):
        by_cap = self.ledger.by_cap()
        self.assertEqual(sorted(by_cap), sorted(self.ledger.caps), "every capability has rows and a table line")
        for cap, rows in by_cap.items():
            want = cap_status(rows)
            line = self.ledger.caps[cap]
            self.assertEqual(line["Status"], f"`{want}`", cap)
            self.assertEqual(int(line["Functions"]), len(rows), cap)
            self.assertTrue(self.ledger.headings[cap].endswith(f"Status: `{want}`. {len(rows)} functions."), cap)
        counts = collections.Counter(cap_status(rows) for rows in by_cap.values())
        kinds = collections.Counter(kind(row["Status"]) for row in self.ledger.rows)
        summary = next(line for line in self.ledger.lines if re.match(r"^\d+ capabilities over ", line))
        self.assertTrue(summary.startswith(f"{len(by_cap)} capabilities over {len(self.ledger.rows):,} function rows"))
        self.assertIn("By capability status: " + ", ".join(f"{name} {counts[name]}" for name in CAP_KINDS) + ".",
                      summary)
        self.assertIn("By row status: " + ", ".join(
            f"{name} {kinds[name]:,}" for name in ("ported", "folded", "superseded", "later", "kit tooling",
                                                    "dropped", "not yet")) + ".", summary)

    def test_appendix_a_counts_match_rows(self):
        by_skill = collections.defaultdict(collections.Counter)
        for row in self.ledger.rows:
            by_skill[row["1.x skill"].strip("`")][kind(row["Status"])] += 1
        start = next(i for i, line in enumerate(self.ledger.lines) if line.startswith("## Appendix A"))
        header, seen, total = None, set(), collections.Counter()
        for line in self.ledger.lines[start:]:
            row = cells(line)
            if row[:1] == ["1.x skill"]:
                header = row
                continue
            if header is None or not row or set(row[0]) <= set("-: "):
                if header and not row:
                    break
                continue
            named = re.match(r"^\[([\w-]+)\]", row[0])
            if named:
                skill = named.group(1)
            elif row[0].startswith("New by owner decision"):
                skill = "none (new)"
            elif row[0].startswith("Total, 1.x"):
                want = sum((by_skill[name] for name in by_skill if name != "none (new)"), collections.Counter())
                self.assertEqual({name: int(row[header.index(name)]) for name in ROW_KINDS},
                                 {name: want[name] for name in ROW_KINDS}, row[0])
                continue
            elif row[0].startswith("Total, all"):
                self.assertEqual(int(row[header.index("Functions")]), len(self.ledger.rows))
                for name in ROW_KINDS:
                    self.assertEqual(int(row[header.index(name)]), total[name], name)
                continue
            else:
                continue
            seen.add(skill)
            want = by_skill[skill]
            self.assertEqual(int(row[header.index("Functions")]), sum(want.values()), skill)
            for name in ROW_KINDS:
                self.assertEqual(int(row[header.index(name)]), want[name], f"{skill} {name}")
            total.update(want)
        self.assertEqual(seen, set(by_skill), "every 1.x skill of the rows has one Appendix A line")

    def test_no_carried_rows(self):
        # `carried` was retired on 2026-12-20: no row, capability or Part uses it.
        self.assertEqual([row["line"] for row in self.ledger.rows if kind(row["Status"]) == "carried"], [])
        for cap, line in self.ledger.caps.items():
            self.assertNotEqual(line["Status"].strip("`"), "carried", cap)
            self.assertNotEqual(line["Part"].strip("`"), "carried", cap)

    def test_kit2_rows_dropped(self):
        # Decision 26: the `kit2` flag and the install-kit2 and uninstall-kit2 cards go at 2.0.0.
        kit2 = [row for row in self.ledger.rows if KIT2.search(row["Function"])]
        self.assertEqual({row["cap"] for row in kit2}, {"C146", "C147"})
        for row in kit2:
            self.assertTrue(row["Status"].startswith("dropped (decision 26, "), row["line"])
        # C147 also drops the 1.x update's kit2 fetch, its fallback and its endings, which do not spell the flag;
        # its rows for the 2.0 installer itself stay.
        dropped = [row for row in self.ledger.rows if row["cap"] == "C147" and row["Status"].startswith("dropped")]
        self.assertEqual(len(dropped), 11)
        self.assertTrue({row["line"] for row in kit2 if row["cap"] == "C147"} <= {row["line"] for row in dropped})
        self.assertTrue(all(row["Status"].startswith("dropped (decision 26, ") for row in dropped))
        kept = [row for row in self.ledger.rows if row["cap"] == "C147" and row not in dropped]
        self.assertTrue(kept and all("install" in row["Function"].lower() or "update" in row["Function"].lower()
                                     for row in kept))
        # C146's general flag rows stay: the flag mechanism is kept in 2.0.
        general = [row for row in self.ledger.rows if row["cap"] == "C146" and not KIT2.search(row["Function"])]
        self.assertTrue(general)
        self.assertFalse([row["line"] for row in general if kind(row["Status"]) == "dropped"])

    def test_every_ported_row_names_a_real_test(self):
        # The ledger's rule "ported needs proof"; kit-lint checks it too (ledger_problems).
        methods: dict[str, dict[str, set[str]]] = {}
        for row in self.ledger.rows:
            if kind(row["Status"]) != "ported":
                continue
            ref = re.fullmatch(r"ported \(([\w.-]+\.py)::(\w+)::(\w+)\)", row["Status"])
            self.assertIsNotNone(ref, row["line"])
            name, cls, test = ref.groups()
            if name not in methods:
                path = TESTS / name
                tree = ast.parse(path.read_text(encoding="utf-8")) if path.is_file() else ast.Module(body=[])
                methods[name] = {node.name: {item.name for item in node.body if isinstance(item, ast.FunctionDef)}
                                 for node in tree.body if isinstance(node, ast.ClassDef)}
            self.assertIn(test, methods[name].get(cls, set()), f"line {row['line']}: {name}::{cls}::{test}")


if __name__ == "__main__":
    unittest.main()
