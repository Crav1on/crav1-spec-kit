"""``env map`` (2.0.0-alpha.30, map-cicd): pipeline YAML to promotion lines and the environments rollup.

The YAML is read with the engine's own line parser; no host is read. Both setups: the kit inside the source repo,
and beside it (the lines then carry the repo name from the client repo record).
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import env, generated, pipeline_map
from crav1_2.errors import EngineError
from ship_support import CODE, ShipCase, write

WORKFLOW = """\
name: Deploy
on:
  push:
    branches: [develop, main]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "step: one" # kept, it is block text
  deploy-test:
    needs: build
    if: github.ref == 'refs/heads/develop'
    environment: sample-test
    runs-on: ubuntu-latest
  deploy-prod:
    needs: [deploy-test]
    if: github.ref == 'refs/heads/main'
    environment:
      name: sample-prod
      url: https://example.com
"""

AZURE = """\
trigger:
  branches:
    include:
    - main
stages:
- stage: Build
  jobs:
  - job: Build
    steps:
    - script: echo build
- template: templates/deploy.yml
- stage: Runtime
  jobs:
  - deployment: Deploy
    environment: $(targetEnvironment)
"""

TEMPLATE = """\
parameters:
- name: target
  type: string
stages:
- stage: Deploy
  jobs:
  - deployment: Deploy
    environment:
      name: ${{ parameters.target }}
"""


class MapInside(ShipCase):
    beside = False

    def map(self, *words):
        return env.env_word(self.project, ["map", *self.where, *words])

    def page(self) -> str:
        return (self.project / generated.ENV_VIEW).read_text(encoding="utf-8")

    def test_pipeline_with_two_environments_writes_two_lines(self):
        write(self.code, {".github/workflows/deploy.yml": WORKFLOW})
        before = self.log_bytes()
        out = self.map()
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        self.assertIn("Would append 2 promotion.lined", out["text"])
        self.assertFalse((self.project / generated.ENV_VIEW).exists())
        out = self.map("yes")
        self.assertEqual(out["appended"], ["promotion.lined", "promotion.lined"])
        lines = sorted(self.of("promotion.lined"), key=lambda data: data["order"])
        self.assertEqual([(data["pipeline"], data["env"], data["branch"], data["order"]) for data in lines],
                         [(".github/workflows/deploy.yml", "sample-test", "develop", 1),
                          (".github/workflows/deploy.yml", "sample-prod", "main", 2)])
        self.assertEqual({data.get("repo") for data in lines}, {CODE if self.beside else None})
        self.assertTrue(out["ending"].startswith("Run next:"))
        self.assertIn("release-pr", out["ending"])

    def test_environments_md_shows_them(self):
        write(self.code, {".github/workflows/deploy.yml": WORKFLOW})
        self.map("yes")
        text = self.page()
        self.assertTrue(generated.is_generated(text))
        pipeline = f"{CODE}: .github/workflows/deploy.yml" if self.beside else ".github/workflows/deploy.yml"
        self.assertIn("| Environment | Branch | Pipeline | Order | Production | Last seen |", text)
        self.assertRegex(text, rf"\| sample-test \| develop \| {pipeline} \| 1 \| not marked \| \d{{4}}-\d\d-\d\d \|")
        self.assertRegex(text, rf"\| sample-prod \| main \| {pipeline} \| 2 \| yes \(by name\) \| \d{{4}}-")
        self.assertNotIn("## Unresolved", text)
        # The same page comes from the fold through the views.
        from crav1_2.view_run import bodies, view_state  # noqa: PLC0415

        self.assertEqual(generated.split(text)[1], bodies(view_state(self.project))[generated.ENV_VIEW])

    def test_unresolved_template_listed_not_guessed(self):
        write(self.code, {"azure-pipelines.yml": AZURE, "templates/deploy.yml": TEMPLATE})
        out = self.map("yes")
        lines = {data["env"]: data for data in self.of("promotion.lined")}
        self.assertEqual(sorted(lines), ["$(targetEnvironment)", "${{ parameters.target }}"])
        template = lines["${{ parameters.target }}"]
        self.assertEqual((template["unresolved"], template["source"], template["branch"], template["order"]),
                         (["env"], "templates/deploy.yml", "main", 1))
        self.assertEqual(lines["$(targetEnvironment)"]["order"], 2)
        self.assertEqual(len(out["unresolved"]), 2)
        text = self.page()
        self.assertIn("## Unresolved", text)
        self.assertIn("env `${{ parameters.target }}` is unresolved", text)
        self.assertIn("env `$(targetEnvironment)` is unresolved", text)
        self.assertIn("| (none) | - | - | - | - | - |", text)
        # Passed by the pipeline, the same template resolves.
        write(self.code, {"azure-pipelines.yml": AZURE.replace(
            "- template: templates/deploy.yml\n", "- template: templates/deploy.yml\n  parameters:\n"
            "    target: sample-stage\n")})
        self.map("yes")
        resolved = [data for data in self.of("promotion.lined") if data["env"] == "sample-stage"]
        self.assertEqual(len(resolved), 1)
        self.assertNotIn("unresolved", resolved[0])

    def test_rerun_writes_nothing_new(self):
        write(self.code, {".github/workflows/deploy.yml": WORKFLOW})
        self.map("yes")
        before, page = self.log_bytes(), self.page()
        out = self.map("yes")
        self.assertEqual(out["appended"], [])
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.page(), page)
        preview = self.map()
        self.assertIn("would append nothing", preview["text"])
        # A new stage before prod moves its order: one new line, nothing else.
        write(self.code, {".github/workflows/deploy.yml": WORKFLOW.replace(
            "  deploy-prod:\n    needs: [deploy-test]",
            "  smoke:\n    needs: deploy-test\n    environment: sample-stage\n  deploy-prod:\n    needs: [smoke]")})
        out = self.map("yes")
        moved = [(data["env"], data["branch"], data["order"]) for data in out["new"]]
        self.assertIn(("sample-prod", "main", 3), moved)
        self.assertNotIn("sample-test", [env_name for env_name, _b, _o in moved])

    def test_refusals(self):
        with self.assertRaises(EngineError):
            self.map("now")
        out = self.map("yes")
        self.assertFalse(out["wrote"])
        self.assertIn("No pipeline here deploys to an environment", out["text"])


class MapBeside(MapInside):
    beside = True


class Parser(unittest.TestCase):
    def test_the_subset_pipelines_use(self):
        doc = pipeline_map.parse(
            "on: [push]\n"
            "jobs:\n"
            "  a:\n"
            "    steps:\n"
            "    - run: |\n"
            "        echo \"x: y\" # text\n"
            "    - name: 'it''s'\n"
            "      with: {path: dist, key: \"a, b\"}\n"
            "    environment: &env sample # an anchor\n")
        self.assertEqual(doc["on"], ["push"])
        steps = doc["jobs"]["a"]["steps"]
        self.assertEqual(steps[0]["run"], 'echo "x: y" # text')
        self.assertEqual(steps[1]["name"], "it's")
        self.assertEqual(steps[1]["with"], {"path": "dist", "key": "a, b"})
        self.assertEqual(doc["jobs"]["a"]["environment"], "sample")
        with self.assertRaises(pipeline_map.YamlError):
            pipeline_map.parse("a: 1\n    b: 2\n")


if __name__ == "__main__":
    unittest.main()
