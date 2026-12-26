import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("workflows", ROOT / "scripts/check-workflows.py")
workflows = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflows)


class WorkflowTests(unittest.TestCase):
    def test_actual_workflows_pass_contracts(self):
        self.assertEqual({path.name for path in workflows.validate()},
                         {"ci.yml", "organization.yml", "policy.yml", "result.yml",
                          "source-policy.yml", "terminal-demo.yml"})

    def test_duplicate_yaml_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "workflow.yml"
            file.write_text("jobs:\n  test: {}\n  test: {}\n")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                workflows.read(file)

    def test_unpinned_actions_are_rejected(self):
        for use in ("actions/checkout@main", "actions/checkout@v7", "actions/checkout@abcd"):
            with self.assertRaisesRegex(ValueError, "full SHA"):
                workflows.check_uses({"uses": use})

    def test_policy_declares_only_the_rules_revision(self):
        workflow = workflows.read(ROOT / ".github/workflows/policy.yml")
        self.assertEqual(set(workflow["on"]["workflow_call"]["inputs"]), {"declaration-revision"})
        step = workflow["jobs"]["policy"]["steps"][-1]
        self.assertIn('--declaration-revision "$DECLARATION_REVISION"', step["run"])

    def test_terminal_demo_interface_and_permissions(self):
        workflow = workflows.read(ROOT / ".github/workflows/terminal-demo.yml")
        call = workflow["on"]["workflow_call"]
        self.assertEqual(set(call["inputs"]), {"artifact", "archive", "executable", "assets", "runner"})
        self.assertNotIn("outputs", call)
        for name in ("artifact", "executable", "runner"):
            self.assertEqual(call["inputs"][name]["required"], "true")
            self.assertEqual(call["inputs"][name]["type"], "string")
        self.assertEqual(call["inputs"]["archive"]["default"], "")
        self.assertEqual(call["inputs"]["assets"]["default"], ".github/assets/terminal")
        self.assertEqual(set(workflow["jobs"]), {"demo"})
        job = workflow["jobs"]["demo"]
        self.assertEqual(workflow["permissions"], {})
        self.assertEqual(job["permissions"], {"contents": "read"})
        self.assertEqual(job["runs-on"], "${{ inputs.runner }}")
        self.assertGreater(int(job["timeout-minutes"]), 0)
        self.assertNotIn("outputs", job)
        self.assertNotIn("concurrency", workflow)
        self.assertNotIn("concurrency", job)
        for step in workflow["jobs"]["demo"]["steps"]:
            self.assertFalse(step.get("uses", "").startswith("actions/cache"))
            self.assertNotIn("cache", step.get("with", {}))

    def test_terminal_demo_uses_caller_source_and_pinned_recording_check(self):
        steps = workflows.read(ROOT / ".github/workflows/terminal-demo.yml")["jobs"]["demo"]["steps"]
        self.assertEqual(steps[0]["with"]["ref"], "${{ github.sha }}")
        for step in steps:
            if step.get("uses", "").startswith("actions/checkout@"):
                self.assertEqual(step["with"]["persist-credentials"], "false")
            if "run" in step:
                self.assertEqual(step["shell"], "bash")
                self.assertIn("set -euo pipefail", step["run"])
                self.assertNotIn("${{", step["run"])
        directory = next(step for step in steps if step.get("id") == "directory")
        self.assertIn('mktemp -d "$RUNNER_TEMP/', directory["run"])
        download = next(step for step in steps if step.get("uses", "").startswith("actions/download-artifact@"))
        self.assertEqual(download["with"], {"name": "${{ inputs.artifact }}",
                                            "path": "${{ steps.directory.outputs.path }}/artifact"})
        executable = next(step for step in steps if step.get("id") == "executable")
        self.assertEqual(executable["env"]["DEMO_ARCHIVE"], "${{ inputs.archive }}")
        self.assertEqual(executable["env"]["DEMO_EXECUTABLE"], "${{ inputs.executable }}")
        self.assertIn('--archive "$DEMO_ARCHIVE"', executable["run"])
        self.assertIn('--executable "$DEMO_EXECUTABLE"', executable["run"])
        checkout = next(step for step in steps
                        if step.get("with", {}).get("repository") == "swift-library/github-workflows")
        self.assertRegex(checkout["with"]["ref"], r"^[0-9a-f]{40}$")
        self.assertEqual(checkout["with"]["path"], ".recording-check")
        recorder = next(step for step in steps if step.get("name") == "Check the terminal recording")
        self.assertEqual(recorder["env"], {
            "DEMO_ASSETS": "${{ inputs.assets }}",
            "DEMO_EXECUTABLE": "${{ steps.executable.outputs.path }}",
            "DEMO_DIRECTORY": "${{ steps.directory.outputs.path }}",
        })
        self.assertIn(".recording-check/scripts/check-demo.py", recorder["run"])
        self.assertIn("--no-cache-dir", recorder["run"])
        self.assertIn('--assets "$DEMO_ASSETS" --executable "$DEMO_EXECUTABLE"', recorder["run"])
        self.assertEqual(steps[-1]["if"], "always()")


if __name__ == "__main__":
    unittest.main()
