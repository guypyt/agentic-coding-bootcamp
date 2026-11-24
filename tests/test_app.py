import io
from datetime import datetime, timezone
import json
import os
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


class CompleteTaskTests(unittest.TestCase):
    def test_completion_is_idempotent(self):
        tasks = [{"id": 2, "title": "Read", "completed": False}]
        self.assertTrue(app.complete_task(tasks, 2))
        self.assertEqual(tasks, [{"id": 2, "title": "Read", "completed": True}])
        self.assertFalse(app.complete_task(tasks, 2))

    def test_unknown_id(self):
        with self.assertRaisesRegex(ValueError, "No task with ID 2"):
            app.complete_task([], 2)


class DeleteTaskTests(unittest.TestCase):
    def test_delete_preserves_surviving_records(self):
        first = {"id": 7, "description": "Read", "completed": False}
        last = {"id": 3, "title": "Write", "completed": True}
        tasks = [first, {"id": 1, "title": "Review", "completed": False}, last]
        app.delete_task(tasks, 1)
        self.assertEqual(tasks, [first, last])
        with self.assertRaisesRegex(ValueError, "No task with ID 1"):
            app.delete_task(tasks, 1)
        self.assertEqual(tasks, [first, last])


class EditTaskTests(unittest.TestCase):
    def test_edit_trims_title_and_preserves_other_fields(self):
        sibling = {"id": 7, "description": "Read", "completed": False}
        target = {"id": 2, "title": "Write", "completed": True, "tag": "work"}
        tasks = [sibling.copy(), target.copy()]
        app.edit_task(tasks, 2, "  Review draft  ")
        self.assertEqual(tasks, [sibling, dict(target, title="Review draft")])

    def test_rejected_edits_leave_tasks_unchanged(self):
        task = {"id": 1, "title": "Read", "completed": False}
        tasks = [task.copy()]
        with self.assertRaisesRegex(ValueError, "title must not be blank"):
            app.edit_task(tasks, 1, " \t ")
        self.assertEqual(tasks, [task])
        with self.assertRaisesRegex(ValueError, "No task with ID 2"):
            app.edit_task(tasks, 2, "Write")
        self.assertEqual(tasks, [task])


class CalculateStatsTests(unittest.TestCase):
    def test_counts_without_mutating_tasks(self):
        pending = {"id": 1, "title": "First", "completed": False}
        completed = {"id": 2, "description": "Second", "completed": True}
        for records, expected in [
            ([], (0, 0, 0)),
            ([pending], (1, 0, 1)),
            ([completed], (1, 1, 0)),
            ([pending, completed], (2, 1, 1)),
        ]:
            with self.subTest(expected=expected):
                tasks = [record.copy() for record in records]
                self.assertEqual(
                    app._calculate_stats(tasks),
                    dict(zip(("total", "completed", "pending"), expected)),
                )
                self.assertEqual(tasks, records)


class StoredTaskTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "tasks.json"

    def run_cli(self, *args, env=None):
        return subprocess.run(
            [sys.executable, str(Path(app.__file__).resolve()), *args],
            cwd=self.path.parent,
            capture_output=True,
            text=True,
            env=env,
        )

    def test_stats_missing_and_empty_stores(self):
        for contents in (None, b" [ ]\n"):
            with self.subTest(contents=contents):
                if contents is not None:
                    self.path.write_bytes(contents)
                self.assert_stats(0, 0)
                if contents is None:
                    self.assertFalse(self.path.exists())
                else:
                    self.assertEqual(self.path.read_bytes(), contents)

    def assert_stats(self, total, completed):
        result = self.run_cli("stats")
        expected = f"Total: {total}\nCompleted: {completed}\nPending: {total - completed}\n"
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, ""))

    def test_stats_after_mutations(self):
        self.path.write_bytes(b'[{"id":7,"description":"Legacy","completed":false}]\n')
        self.assert_stats(1, 0)
        for args, total, completed in [
            (("add", "Second"), 2, 0),
            (("edit", "7", "Edited"), 2, 0),
            (("done", "7"), 2, 1),
            (("delete", "8"), 1, 1),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args).returncode, 0)
                before = self.path.read_bytes()
                self.assert_stats(total, completed)
                self.assertEqual(self.path.read_bytes(), before)

    def test_stats_never_calls_saver(self):
        with patch("app.load_tasks", return_value=[]), patch("app.save_tasks") as save:
            with patch("sys.stdout"):
                self.assertEqual(app.main(["stats"]), 0)
                self.assertEqual(app.main(["stats", "--json"]), 0)
        save.assert_not_called()

    def test_json_stats_counts_and_preserves_storage(self):
        pending = b'{"id":1,"title":"First","completed":false}'
        completed = b'{"id":2,"description":"Second","completed":true}'
        other_completed = b'{"id":3,"title":"Third","completed":true}'
        for contents, total, done in [
            (None, 0, 0),
            (b" [ ]\n", 0, 0),
            (b"[" + pending + b"]", 1, 0),
            (b"[" + completed + b"]", 1, 1),
            (b"[" + b",".join((pending, completed, other_completed)) + b"]\n", 3, 2),
        ]:
            with self.subTest(contents=contents):
                if contents is not None:
                    self.path.write_bytes(contents)
                self.assert_stats(total, done)
                result = self.run_cli("stats", "--json")
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assert_json_counts(result.stdout, total, done)
                if contents is None:
                    self.assertFalse(self.path.exists())
                else:
                    self.assertEqual(self.path.read_bytes(), contents)

    def assert_json_counts(self, output, total, completed):
        counts = json.loads(output)
        self.assertEqual(counts, {
            "total": total, "completed": completed, "pending": total - completed,
        })
        for value in counts.values():
            self.assertIs(type(value), int)

    def test_json_stats_logging_stays_on_stderr(self):
        result = self.run_cli("--log-level", "INFO", "stats", "--json")
        self.assertEqual(result.returncode, 0)
        self.assert_json_counts(result.stdout, 0, 0)
        record, = result.stderr.splitlines()
        self.assert_log(record, "INFO", "command_succeeded", "ok", "stats")

    def test_stats_cannot_read_storage_directory(self):
        self.path.mkdir()
        for args in (("stats",), ("stats", "--json")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertTrue(result.stderr.startswith("Could not read tasks.json:"))
                self.assertTrue(self.path.is_dir())
                self.assertEqual(list(self.path.iterdir()), [])

    def test_stats_json_flag_scope(self):
        help_result = self.run_cli("stats", "--help")
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("--json", help_result.stdout)
        for args in (("list", "--json"), ("stats", "--json", "extra")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("unrecognized arguments", result.stderr)

    def test_stats_rejects_extra_arguments(self):
        result = self.run_cli("stats", "extra")
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertIn("unrecognized arguments", result.stderr)
        self.assertFalse(self.path.exists())

    def test_stats_logging_and_legacy_records(self):
        valid = (b'[{"id":7,"description":"Private title","completed":true},'
                 b'{"id":2,"title":"Other title","completed":false}]\n')
        for contents in (valid, b'{"title":"Private title"'):
            with self.subTest(contents=contents):
                self.path.write_bytes(contents)
                result = self.run_cli("--log-level", "INFO", "stats")
                if contents == valid:
                    self.assertEqual((result.returncode, result.stdout),
                                     (0, "Total: 2\nCompleted: 1\nPending: 1\n"))
                    record, = result.stderr.splitlines()
                    self.assert_log(record, "INFO", "command_succeeded", "ok", "stats")
                else:
                    self.assertEqual((result.returncode, result.stdout), (1, ""))
                    message, record = result.stderr.splitlines()
                    self.assertTrue(message.startswith("Could not read tasks.json:"))
                    self.assert_log(record, "ERROR", "storage_read_failed", "error", "stats")
                    json_result = self.run_cli("--log-level", "INFO", "stats", "--json")
                    self.assertEqual((json_result.returncode, json_result.stdout), (1, ""))
                    message, record = json_result.stderr.splitlines()
                    self.assertTrue(message.startswith("Could not read tasks.json:"))
                    self.assert_log(record, "ERROR", "storage_read_failed", "error", "stats")
                self.assertEqual(self.path.read_bytes(), contents)

    def test_list_does_not_save(self):
        with patch("app.load_tasks", return_value=[]), patch("app.save_tasks") as save:
            with patch("sys.stdout"):
                self.assertEqual(app.main(["list"]), 0)
        save.assert_not_called()

    def assert_log(self, line, level, event, status, command):
        record = json.loads(line)
        timestamp = record.pop("timestamp")
        self.assertRegex(timestamp, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
        self.assertEqual(datetime.fromisoformat(timestamp).tzinfo, timezone.utc)
        self.assertEqual(record, {
            "level": level, "event": event, "status": status, "command": command,
        })

    def test_logging_preserves_all_command_outputs_and_hides_titles(self):
        title = "synthetic-secret\n\x1b[31m"
        commands = [
            (("add", title), "Added task 1.\n", "command_succeeded", "ok"),
            (("list",), f"1. [ ] {title}\n", "command_succeeded", "ok"),
            (("edit", "1", "other-secret"), "Edited task 1.\n", "command_succeeded", "ok"),
            (("done", "1"), "Completed task 1.\n", "command_succeeded", "ok"),
            (("done", "1"), "Task 1 is already completed.\n", "command_noop", "noop"),
            (("delete", "1"), "Deleted task 1.\n", "command_succeeded", "ok"),
        ]
        for prefix in ((), ("--log-level", "INFO")):
            for args, stdout, event, status in commands:
                with self.subTest(prefix=prefix, args=args):
                    result = self.run_cli(*prefix, *args)
                    self.assertEqual((result.returncode, result.stdout), (0, stdout))
                    if prefix:
                        lines = result.stderr.splitlines()
                        self.assertEqual(len(lines), 1)
                        self.assert_log(lines[0], "INFO", event, status, args[0])
                    else:
                        self.assertEqual(result.stderr, "")

    def test_logging_thresholds(self):
        result = self.run_cli("--log-level", "DEBUG", "list")
        self.assertEqual((result.returncode, result.stdout), (0, "No tasks.\n"))
        start, load, success = result.stderr.splitlines()
        self.assert_log(start, "DEBUG", "command_started", "started", "list")
        self.assert_log(load, "DEBUG", "storage_loaded", "ok", "list")
        self.assert_log(success, "INFO", "command_succeeded", "ok", "list")

        result = self.run_cli("--log-level", "WARNING", "list")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "No tasks.\n", ""))
        result = self.run_cli("--log-level", "WARNING", "done", "89217")
        message, warning = result.stderr.splitlines()
        self.assertEqual((result.returncode, result.stdout, message), (1, "", "No task with ID 89217."))
        self.assert_log(warning, "WARNING", "task_not_found", "rejected", "done")
        result = self.run_cli("--log-level", "ERROR", "done", "89217")
        self.assertEqual((result.returncode, result.stderr), (1, "No task with ID 89217.\n"))

    def test_logging_invalid_store_preserves_bytes(self):
        contents = b'{"private-text"'
        self.path.write_bytes(contents)
        result = self.run_cli("--log-level", "ERROR", "add", "other-secret")
        message, error = result.stderr.splitlines()
        self.assertTrue(message.startswith("Could not read tasks.json:"))
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assert_log(error, "ERROR", "storage_read_failed", "error", "add")
        self.assertEqual(self.path.read_bytes(), contents)

    def test_logging_preserves_argparse_errors(self):
        for args in (("--log-level", "INVALID", "list"), ("--log-level", "INFO", "add", "")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("error:", result.stderr)
                self.assertFalse(any(line.startswith("{") for line in result.stderr.splitlines()))
                self.assertFalse(self.path.exists())

    def test_logging_list_preserves_legacy_store(self):
        contents = b'[{"id": 7, "description": "synthetic-legacy", "completed": false}]'
        self.path.write_bytes(contents)
        result = self.run_cli("--log-level", "INFO", "list")
        self.assertEqual((result.returncode, result.stdout), (0, "7. [ ] synthetic-legacy\n"))
        self.assert_log(result.stderr, "INFO", "command_succeeded", "ok", "list")
        self.assertEqual(self.path.read_bytes(), contents)

    def test_logging_failed_save_omits_exception_details(self):
        self.path.write_bytes(b"[]")
        private_path = "/synthetic-private-path"
        with patch("app.Path", side_effect=lambda name: self.path if name == "tasks.json" else Path(name)):
            with patch("app.os.replace", side_effect=OSError(private_path)):
                with patch("sys.stderr", new_callable=io.StringIO) as stderr, patch("sys.stdout") as stdout:
                    self.assertEqual(app.main(["--log-level", "INFO", "add", "synthetic-secret"]), 1)
                stdout.write.assert_not_called()
        message, error = stderr.getvalue().splitlines()
        self.assertIn(private_path, message)
        self.assert_log(error, "ERROR", "storage_write_failed", "error", "add")
        self.assertEqual(self.path.read_bytes(), b"[]")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_logging_is_scoped_to_each_invocation(self):
        with patch("app.load_tasks", return_value=[]), patch("sys.stdout"):
            for level in ("INFO", "INFO", None):
                options = ["--log-level", level] if level else []
                with patch("sys.stderr", new_callable=io.StringIO) as stderr:
                    self.assertEqual(app.main([*options, "list"]), 0)
                if level:
                    self.assert_log(stderr.getvalue(), "INFO", "command_succeeded", "ok", "list")
                else:
                    self.assertEqual(stderr.getvalue(), "")

    def test_logging_stream_failure_preserves_exit_status(self):
        with patch("app.load_tasks", return_value=[]), patch("sys.stdout") as stdout:
            with patch("sys.stderr") as stderr:
                stderr.write.side_effect = OSError("synthetic-private-path")
                self.assertEqual(app.main(["--log-level", "INFO", "list"]), 0)
            stdout.write.assert_any_call("No tasks.")
            self.assertEqual(stderr.write.call_count, 1)

    def test_list_missing_or_empty_store(self):
        result = self.run_cli("list")
        self.assertEqual((result.returncode, result.stdout), (0, "No tasks.\n"))
        self.assertFalse(self.path.exists())

        self.path.write_bytes(b"[ ]\n")
        result = self.run_cli("list")
        self.assertEqual((result.returncode, result.stdout), (0, "No tasks.\n"))
        self.assertEqual(self.path.read_bytes(), b"[ ]\n")

    def test_list_preserves_order_and_legacy_storage(self):
        app.save_tasks(self.path, [
            {"id": 7, "title": "Café", "completed": False},
            {"id": 2, "description": "Read chapter", "completed": True},
        ])
        original = self.path.read_bytes()
        for encoding, title in (("utf-8", "Café"), ("ascii", r"Caf\xe9")):
            with self.subTest(encoding=encoding):
                result = self.run_cli("list", env={**os.environ, "PYTHONIOENCODING": encoding})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    result.stdout, f"7. [ ] {title}\n2. [x] Read chapter\n"
                )
                self.assertEqual(self.path.read_bytes(), original)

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
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "1. [ ] Buy milk\n2. [ ] Read\n")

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
        original = b"{\n"
        self.path.write_bytes(original)
        invalid_args = [(), ("add", ""), ("add", "  "), ("list", "extra"), ("complete", "1")]
        invalid_args.extend([("edit",), ("edit", "1"), ("edit", "1", ""),
                             ("edit", "1", " \t "), ("edit", "1", "New", "extra")])
        invalid_args.extend(
            ("edit", value, "New") for value in ("0", "-1", "1.5", "abc", "+1", "١")
        )
        for command in ("done", "delete"):
            invalid_args.append((command,))
            invalid_args.extend(
                (command, value) for value in ("0", "-1", "1.5", "abc", "+1", "١")
            )
        for args in invalid_args:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("error:", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(self.path.read_bytes(), original)

    def test_add_allocates_after_maximum_id_in_unsorted_store(self):
        existing = [
            {"id": 7, "title": "Read", "completed": True},
            {"id": 2, "title": "Write", "completed": False},
        ]
        app.save_tasks(self.path, existing)
        result = self.run_cli("add", "Review")
        self.assertEqual((result.returncode, result.stdout), (0, "Added task 8.\n"))
        self.assertEqual(json.loads(self.path.read_bytes()), [
            *existing, {"id": 8, "title": "Review", "completed": False},
        ])

    def test_add_rejects_invalid_store_shapes_and_values_without_rewriting(self):
        valid = {"id": 1, "title": "Read", "completed": False}
        invalid_records = (
            {"id": True}, {"id": 0}, {"id": "1"}, {"title": " \t"},
            {"title": 1}, {"completed": 0},
        )
        fixtures = [b"{}", b"[1]", b'[{"id":1,"title":"\xff","completed":false}]']
        fixtures.extend(json.dumps([{**valid, **fields}]).encode() for fields in invalid_records)
        fixtures.append(b'[{"id":1,"title":"Read"}]')
        for original in fixtures:
            with self.subTest(original=original):
                self.path.write_bytes(original)
                result = self.run_cli("add", "Write")
                self.assertEqual(result.returncode, 1)
                self.assertIn("Could not read tasks.json", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(self.path.read_bytes(), original)

    def test_done_preserves_legacy_fields_on_target_record(self):
        legacy = {"id": 7, "description": "Read", "completed": False}
        other = {"id": 2, "title": "Write", "completed": False}
        app.save_tasks(self.path, [legacy, other])
        result = self.run_cli("done", "7")
        self.assertEqual((result.returncode, result.stdout), (0, "Completed task 7.\n"))
        self.assertEqual(json.loads(self.path.read_bytes()), [
            {**legacy, "completed": True}, other,
        ])
        listing = self.run_cli("list")
        self.assertEqual((listing.returncode, listing.stdout), (0, "7. [x] Read\n2. [ ] Write\n"))

    def test_invalid_store_is_preserved(self):
        record = '{"id": 1, "title": "Read", "completed": false}'
        commands = (
            ("add", "Buy milk"), ("list",), ("stats",), ("stats", "--json"),
            ("done", "1"), ("delete", "1"), ("edit", "1", "New"),
        )
        for contents in (b"{", b"[{}]", f"[{record}, {record}]".encode("utf-8")):
            for args in commands:
                with self.subTest(contents=contents, args=args):
                    self.path.write_bytes(contents)
                    result = self.run_cli(*args)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("Could not read tasks.json", result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(self.path.read_bytes(), contents)

    def test_done_persists_across_invocations_and_preserves_other_tasks(self):
        legacy = {"id": 7, "description": "Read", "completed": False}
        added = self.run_cli("add", "Write")
        self.assertEqual(added.returncode, 0, added.stderr)
        app.save_tasks(self.path, [legacy, *app.load_tasks(self.path)])

        result = self.run_cli("done", "01")
        self.assertEqual((result.returncode, result.stdout), (0, "Completed task 1.\n"))
        self.assertEqual(json.loads(self.path.read_text()), [
            legacy,
            {"id": 1, "title": "Write", "completed": True},
        ])
        listing = self.run_cli("list")
        self.assertEqual((listing.returncode, listing.stdout), (0, "7. [ ] Read\n1. [x] Write\n"))

        original = self.path.read_bytes()
        repeated = self.run_cli("done", "1")
        self.assertEqual((repeated.returncode, repeated.stdout), (0, "Task 1 is already completed.\n"))
        self.assertEqual(self.path.read_bytes(), original)

    def test_done_unknown_id_preserves_storage(self):
        for contents in (None, b"[ ]\n", b'[{"id": 1, "title": "Read", "completed": false}]'):
            with self.subTest(contents=contents):
                if contents is not None:
                    self.path.write_bytes(contents)
                result = self.run_cli("done", "2")
                self.assertEqual((result.returncode, result.stderr), (1, "No task with ID 2.\n"))
                if contents is None:
                    self.assertFalse(self.path.exists())
                else:
                    self.assertEqual(self.path.read_bytes(), contents)

    def test_edit_persists_and_preserves_record_shapes(self):
        legacy = {"id": 7, "description": "Read", "completed": False}
        current = {"id": 2, "title": "Write", "description": "Old", "completed": True,
                   "tag": "work"}
        sibling = {"id": 4, "description": "Proofread", "completed": False}
        app.save_tasks(self.path, [legacy, current, sibling])
        for task_id, title in (("02", "  Review draft  "), ("7", "Read chapter")):
            result = self.run_cli("edit", task_id, title)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, f"Edited task {int(task_id)}.\n")
            self.assertEqual(result.stderr, "")

        self.assertEqual(json.loads(self.path.read_bytes()), [
            dict(legacy, description="Read chapter"),
            dict(current, title="Review draft"),
            sibling,
        ])
        listing = self.run_cli("list")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout, "7. [ ] Read chapter\n2. [x] Review draft\n4. [ ] Proofread\n")

    def test_edit_unknown_id_preserves_storage(self):
        for contents in (None, b"[ ]\n", b'[{"id": 1, "title": "Read", "completed": false}]'):
            with self.subTest(contents=contents):
                if contents is not None:
                    self.path.write_bytes(contents)
                result = self.run_cli("edit", "2", "Write")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, "No task with ID 2.\n")
                self.assertEqual(result.stdout, "")
                if contents is None:
                    self.assertFalse(self.path.exists())
                else:
                    self.assertEqual(self.path.read_bytes(), contents)

    def test_write_commands_handle_save_failure(self):
        original = b'[{"id": 1, "title": "Read", "completed": false}]'
        self.path.write_bytes(original)

        def local_path(name):
            return self.path if name == "tasks.json" else Path(name)

        for args in (["done", "1"], ["delete", "1"], ["edit", "1", "New"]):
            with self.subTest(args=args):
                with patch("app.Path", side_effect=local_path), patch(
                    "app.os.replace", side_effect=OSError("cannot replace")
                ), patch("sys.stderr", new_callable=io.StringIO) as stderr, patch(
                    "sys.stdout", new_callable=io.StringIO
                ) as stdout:
                    self.assertEqual(app.main(args), 1)
                self.assertIn("Could not save", stderr.getvalue())
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(self.path.read_bytes(), original)
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_add_rejects_nonfinite_serialization_without_rewriting(self):
        original = b'[{"id":1,"title":"Example","completed":false,"estimate":1e999}]\n'
        self.path.write_bytes(original)

        result = self.run_cli("--log-level", "INFO", "add", "Second task")

        self.assertEqual((result.returncode, result.stdout), (1, ""))
        message, record = result.stderr.splitlines()
        self.assertTrue(message.startswith("Could not save tasks.json:"))
        self.assert_log(record, "ERROR", "storage_write_failed", "error", "add")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_failed_replacement_keeps_original_file(self):
        self.path.write_text("[]\n")
        with patch("app.os.replace", side_effect=OSError("cannot replace")):
            with self.assertRaisesRegex(OSError, "cannot replace"):
                app.save_tasks(self.path, [])
        self.assertEqual(self.path.read_text(), "[]\n")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_add_save_failures_before_replacement_preserve_destination(self):
        def local_path(name):
            return self.path if name == "tasks.json" else Path(name)

        def fail_after_partial_write(tasks, target, **kwargs):
            target.write("[")
            raise OSError("cannot finish writing")

        original = b'[{"id":1,"title":"Read","completed":false}]\n'
        cases = (
            (None, patch("app.tempfile.NamedTemporaryFile", side_effect=OSError("cannot create"))),
            (original, patch("app.json.dump", side_effect=fail_after_partial_write)),
        )
        for contents, failure in cases:
            with self.subTest(existing_store=contents is not None):
                if contents is not None:
                    self.path.write_bytes(contents)
                with patch("app.Path", side_effect=local_path), failure, patch(
                    "sys.stderr", new_callable=io.StringIO
                ) as stderr, patch("sys.stdout", new_callable=io.StringIO) as stdout:
                    self.assertEqual(app.main(["add", "Write"]), 1)
                self.assertIn(f"Could not save {self.path}:", stderr.getvalue())
                self.assertEqual(stdout.getvalue(), "")
                if contents is None:
                    self.assertFalse(self.path.exists())
                    self.assertEqual(list(self.path.parent.iterdir()), [])
                else:
                    self.assertEqual(self.path.read_bytes(), contents)
                    self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_delete_persists_without_renumbering_and_can_empty_store(self):
        legacy = {"id": 7, "description": "Read", "completed": True}
        app.save_tasks(self.path, [legacy, {"id": 2, "title": "Write", "completed": False}])

        result = self.run_cli("delete", "2")
        self.assertEqual((result.returncode, result.stdout), (0, "Deleted task 2.\n"))
        self.assertEqual(json.loads(self.path.read_bytes()), [legacy])
        listing = self.run_cli("list")
        self.assertEqual((listing.returncode, listing.stdout), (0, "7. [x] Read\n"))
        original = self.path.read_bytes()
        repeated = self.run_cli("delete", "2")
        self.assertEqual((repeated.returncode, repeated.stderr), (1, "No task with ID 2.\n"))
        self.assertEqual(self.path.read_bytes(), original)

        result = self.run_cli("delete", "7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.path.read_bytes()), [])
        listing = self.run_cli("list")
        self.assertEqual((listing.returncode, listing.stdout), (0, "No tasks.\n"))

    def test_delete_from_missing_store_does_not_create_it(self):
        result = self.run_cli("delete", "2")
        self.assertEqual((result.returncode, result.stderr), (1, "No task with ID 2.\n"))
        self.assertFalse(self.path.exists())
