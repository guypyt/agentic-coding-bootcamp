"""Exercise the installed CLI with the Python interpreter from its environment."""

from importlib.metadata import distribution
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile
import unittest


class InstalledCLITests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workdir = Path(temporary.name)
        self.store = self.workdir / "tasks.json"
        launcher = "task-tracker.exe" if os.name == "nt" else "task-tracker"
        self.launcher = Path(sysconfig.get_path("scripts")) / launcher

    def run_cli(self, *arguments, exit_code=0):
        result = subprocess.run(
            [str(self.launcher), *arguments],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        return result.stdout

    def test_metadata_and_help(self):
        installed = distribution("task-tracker")
        expected_version = os.environ.get("TASK_TRACKER_EXPECTED_VERSION")
        if expected_version is not None:
            self.assertEqual(installed.version, expected_version)
        self.assertEqual(installed.metadata["Requires-Python"], ">=3.11")
        self.assertEqual(installed.requires or [], [])
        entry_point = installed.entry_points["task-tracker"]
        self.assertEqual(entry_point.group, "console_scripts")
        self.assertEqual(entry_point.value, "app:main")
        if os.environ.get("TASK_TRACKER_WHEEL") == "1":
            module_path = Path(entry_point.load().__code__.co_filename).resolve()
            checkout = Path(__file__).resolve().parents[1]
            self.assertTrue(module_path.is_relative_to(Path(sys.prefix).resolve()))
            self.assertFalse(module_path.is_relative_to(checkout))

        help_text = self.run_cli("--help")
        for command in ("add", "list", "done", "delete", "edit"):
            self.assertRegex(help_text, rf"(?m)^\s+{command}\s+")
        self.assertFalse(self.store.exists())

    def test_persistence_and_exit_codes(self):
        self.assertEqual(self.run_cli("list"), "No tasks.\n")
        self.assertFalse(self.store.exists())

        legacy = {"id": 8, "description": "Legacy", "completed": True}
        earlier = {"id": 2, "title": "Earlier", "completed": False}
        self.store.write_text(json.dumps([legacy, earlier]), encoding="utf-8")
        original = self.store.read_bytes()
        self.assertEqual(self.run_cli("list"), "8. [x] Legacy\n2. [ ] Earlier\n")
        self.assertEqual(self.store.read_bytes(), original)

        self.assertEqual(self.run_cli("add", "Learn Packaging"), "Added task 9.\n")
        self.assertIn("9. [ ] Learn Packaging\n", self.run_cli("list"))
        self.run_cli("edit", "9", "Verify the wheel")
        self.run_cli("done", "9")
        self.run_cli("delete", "2")
        self.assertEqual(self.run_cli("list"), "8. [x] Legacy\n9. [x] Verify the wheel\n")
        self.assertEqual(
            json.loads(self.store.read_bytes()),
            [
                {"id": 8, "title": "Legacy", "completed": True},
                {"id": 9, "title": "Verify the wheel", "completed": True},
            ],
        )

        saved = self.store.read_bytes()
        self.run_cli("done", "0", exit_code=2)
        self.assertEqual(self.store.read_bytes(), saved)
        self.run_cli("delete", "42", exit_code=1)
        self.assertEqual(self.store.read_bytes(), saved)


if __name__ == "__main__":
    unittest.main()
