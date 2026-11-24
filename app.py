"""Manage tasks in a local JSON task file."""

import argparse
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import sys
import tempfile


class _JsonLogFormatter(logging.Formatter):
    def format(self, record):
        timestamp = datetime.fromtimestamp(record.created, timezone.utc)
        event, status, command = record.msg
        return json.dumps({
            "timestamp": timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "event": event,
            "status": status,
            "command": command,
        })


class _DiagnosticHandler(logging.StreamHandler):
    def handleError(self, record):
        # Diagnostics are best effort. The default handler can print a traceback.
        pass


def load_tasks(path, *, normalize_legacy=True):
    try:
        with path.open(encoding="utf-8") as source:
            tasks = json.load(source)
    except FileNotFoundError:
        return []

    if not isinstance(tasks, list):
        raise ValueError("expected a JSON array of tasks")
    seen_ids = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("expected a task object")
        task_id = task.get("id")
        title = task.get("title", task.get("description"))
        if (
            type(task_id) is not int
            or task_id < 1
            or task_id in seen_ids
            or not isinstance(title, str)
            or not title.strip()
            or type(task.get("completed")) is not bool
        ):
            raise ValueError("invalid task record or duplicate task ID")
        seen_ids.add(task_id)
        if normalize_legacy and "title" not in task:
            task["title"] = task.pop("description")
    return tasks


def save_tasks(path, tasks):
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as target:
            temporary_path = Path(target.name)
            json.dump(tasks, target, indent=2, allow_nan=False)
            target.write("\n")
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def add_task(tasks, title):
    title = title.strip()
    if not title:
        raise ValueError("title must not be blank")
    task_id = max((task["id"] for task in tasks), default=0) + 1
    tasks.append({"id": task_id, "title": title, "completed": False})
    return task_id


def list_tasks(tasks):
    if not tasks:
        print("No tasks.")
        return

    for task in tasks:
        status = "x" if task["completed"] else " "
        row = f'{task["id"]}. [{status}] {task["title"]}'
        try:
            print(row)
        except UnicodeEncodeError as error:
            encoding = error.encoding
            print(row.encode(encoding, errors="backslashreplace").decode(encoding))


def _find_task_index(tasks, task_id):
    for index, task in enumerate(tasks):
        if task["id"] == task_id:
            return index
    raise ValueError(f"No task with ID {task_id}.")


def complete_task(tasks, task_id):
    task = tasks[_find_task_index(tasks, task_id)]
    if task["completed"]:
        return False
    task["completed"] = True
    return True


def delete_task(tasks, task_id):
    del tasks[_find_task_index(tasks, task_id)]


def edit_task(tasks, task_id, title):
    title = title.strip()
    if not title:
        raise ValueError("title must not be blank")
    task = tasks[_find_task_index(tasks, task_id)]
    title_field = "title" if "title" in task else "description"
    task[title_field] = title


def positive_task_id(value):
    if value.isascii() and value.isdecimal():
        task_id = int(value)
        if task_id > 0:
            return task_id
    raise argparse.ArgumentTypeError("task ID must be a positive integer")


def _calculate_stats(tasks) -> dict[str, int]:
    total = len(tasks)
    completed = sum(task["completed"] for task in tasks)
    return {"total": total, "completed": completed, "pending": total - completed}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--log-level", choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        help="emit JSON diagnostics to stderr at this level or higher",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add", help="add a pending task").add_argument("title")
    commands.add_parser("list", help="list saved tasks")
    stats_parser = commands.add_parser("stats", help="show total, completed, and pending task counts")
    stats_parser.add_argument("--json", action="store_true", help="output counts as JSON")
    commands.add_parser("done", help="mark a task complete").add_argument(
        "task_id", type=positive_task_id
    )
    commands.add_parser("delete", help="delete a saved task").add_argument(
        "task_id", type=positive_task_id
    )
    edit_parser = commands.add_parser("edit", help="edit a task title")
    edit_parser.add_argument("task_id", type=positive_task_id)
    edit_parser.add_argument("title")
    args = parser.parse_args(argv)
    if args.command in ("add", "edit") and not args.title.strip():
        parser.error("title must not be blank")

    if args.log_level is None:
        return _run_command(args)

    # Keep this invocation independent of handlers installed by an embedding app.
    logger = logging.Logger("task_tracker.cli", level=args.log_level)
    logger.propagate = False
    handler = _DiagnosticHandler(sys.stderr)
    handler.setFormatter(_JsonLogFormatter())
    logger.addHandler(handler)
    try:
        return _run_command(args, logger)
    finally:
        logger.removeHandler(handler)
        handler.close()


def _run_command(args, logger=None):
    def log_event(level, event, status):
        if logger is not None:
            logger.log(level, (event, status, args.command))

    log_event(logging.DEBUG, "command_started", "started")
    path = Path("tasks.json")
    try:
        tasks = load_tasks(path, normalize_legacy=args.command in ("add", "list"))
    except (OSError, ValueError) as error:
        print(f"Could not read {path}: {error}", file=sys.stderr)
        log_event(logging.ERROR, "storage_read_failed", "error")
        return 1

    log_event(logging.DEBUG, "storage_loaded", "ok")
    if args.command == "list":
        list_tasks(tasks)
        log_event(logging.INFO, "command_succeeded", "ok")
        return 0

    if args.command == "stats":
        counts = _calculate_stats(tasks)
        if args.json:
            print(json.dumps(counts))
        else:
            print("Total: {total}\nCompleted: {completed}\nPending: {pending}".format(**counts))
        log_event(logging.INFO, "command_succeeded", "ok")
        return 0

    if args.command == "done":
        try:
            changed = complete_task(tasks, args.task_id)
        except ValueError as error:
            print(error, file=sys.stderr)
            log_event(logging.WARNING, "task_not_found", "rejected")
            return 1
        if not changed:
            print(f"Task {args.task_id} is already completed.")
            log_event(logging.INFO, "command_noop", "noop")
            return 0
        message = f"Completed task {args.task_id}."
    elif args.command == "delete":
        try:
            delete_task(tasks, args.task_id)
        except ValueError as error:
            print(error, file=sys.stderr)
            log_event(logging.WARNING, "task_not_found", "rejected")
            return 1
        message = f"Deleted task {args.task_id}."
    elif args.command == "edit":
        try:
            edit_task(tasks, args.task_id, args.title)
        except ValueError as error:
            print(error, file=sys.stderr)
            log_event(logging.WARNING, "task_not_found", "rejected")
            return 1
        message = f"Edited task {args.task_id}."
    else:
        task_id = add_task(tasks, args.title)
        message = f"Added task {task_id}."

    try:
        save_tasks(path, tasks)
    except (OSError, ValueError) as error:
        print(f"Could not save {path}: {error}", file=sys.stderr)
        log_event(logging.ERROR, "storage_write_failed", "error")
        return 1

    print(message)
    log_event(logging.INFO, "command_succeeded", "ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
