import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import app


class AddTaskTests(unittest.TestCase):
    def test_create_task(self):
        tasks = []
        self.assertEqual(app.add_task(tasks, "  Buy milk  "), 1)
        self.assertEqual(tasks, [{"id": 1, "title": "Buy milk", "completed": False}])

    def test_blank_title(self):
        tasks = []
        with self.assertRaisesRegex(ValueError, "title must not be blank"):
            app.add_task(tasks, " \t ")
        self.assertEqual(tasks, [])


class StoredTaskTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "tasks.json"

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(Path(app.__file__).resolve()), *args],
            cwd=self.path.parent,
            capture_output=True,
            text=True,
        )

    def test_add_across_invocations(self):
        self.assertEqual(app.load_tasks(self.path), [])
        for task_id, title in enumerate(("Buy milk", "Read"), start=1):
            result = self.run_cli("add", title)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), f"Added task {task_id}.")
        self.assertEqual(json.loads(self.path.read_text()), [
            {"id": 1, "title": "Buy milk", "completed": False},
            {"id": 2, "title": "Read", "completed": False},
        ])

    def test_preserve_existing_tasks_and_upgrade_legacy_title(self):
        first = {"id": 2, "title": "Café", "completed": True}
        legacy = {"id": 7, "description": "Read", "completed": False}
        app.save_tasks(self.path, [first, legacy])
        result = self.run_cli("add", "Write")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.path.read_text()), [
            first,
            {"id": 7, "title": "Read", "completed": False},
            {"id": 8, "title": "Write", "completed": False},
        ])

    def test_invalid_arguments_leave_storage_untouched(self):
        self.path.write_text("[]\n")
        for args in (("add", ""), ("add", "  "), ("list",), ("done", "1"),
                     ("complete", "1"), ("delete", "1")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("error:", result.stderr)
                self.assertEqual(self.path.read_text(), "[]\n")

    def test_invalid_store_is_preserved(self):
        record = '{"id": 1, "title": "Read", "completed": false}'
        for contents in ("{", "[{}]", f"[{record}, {record}]"):
            with self.subTest(contents=contents):
                self.path.write_text(contents)
                result = self.run_cli("add", "Buy milk")
                self.assertEqual(result.returncode, 1)
                self.assertIn("Could not read tasks.json", result.stderr)
                self.assertEqual(self.path.read_text(), contents)

    def test_failed_replacement_keeps_original_file(self):
        self.path.write_text("[]\n")
        with patch("app.os.replace", side_effect=OSError("cannot replace")):
            with self.assertRaisesRegex(OSError, "cannot replace"):
                app.save_tasks(self.path, [])
        self.assertEqual(self.path.read_text(), "[]\n")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
