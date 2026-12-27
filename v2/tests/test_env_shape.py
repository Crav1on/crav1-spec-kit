"""Pre-prod, shared and prod-only resources (C125): shape and connections only.

The allow list lets the shape read ask a resource for its shape fields alone, and a secret store for names alone.
"""

from __future__ import annotations

import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import host_read
from crav1_2.errors import EngineError


class NamesOnly(unittest.TestCase):
    """The two secret-store listings the shape read may run are names-only; every other form stays refused."""

    def test_names_only_allowed_and_values_refused(self):
        vault = ["az", "keyvault", "secret", "list", "--vault-name", "sample-vault"]
        site = ["az", "webapp", "config", "appsettings", "list", "--ids", "/subscriptions/0/x"]
        refused = (vault, vault + ["--query", "[].value"], vault + ["--query", "[].name", "--query", "[]"],
                   vault + ["--query=[].name"], site, site + ["--query", "[]"],
                   ["az", "keyvault", "secret", "show", "--vault-name", "sample-vault", "--name", "a",
                    "--query", "[].name"],
                   ["az", "resource", "show", "--ids", "/subscriptions/0/x"],
                   ["az", "resource", "list", "--resource-group", "sample-app-prod"])
        with mock.patch.object(host_read.subprocess, "run") as run:
            for cmd in refused:
                with self.subTest(cmd=" ".join(cmd)):
                    with self.assertRaises(EngineError) as caught:
                        host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
                    self.assertTrue(caught.exception.message.startswith("Refused:"))
            run.assert_not_called()
            for cmd in (vault + ["--query", "[].name", "--output", "json"],
                        site + ["--query", "[].name", "--output", "json"],
                        ["az", "resource", "show", "--ids", "/subscriptions/0/x", "--query", "{type: type}"],
                        ["az", "resource", "list", "--resource-group", "g", "--query", "[].{name:name}"]):
                host_read.run_read_only(cmd, cwd=support.V2, timeout=5)
        self.assertEqual(run.call_count, 4)


if __name__ == "__main__":
    unittest.main()
