# Task Tracker CLI

A Python task management application.

## Requirements
- Add, list, complete, delete, and edit tasks
- Store tasks in JSON
- Use Python standard library only
- Include automated tests

## Installation

Task Tracker supports Python 3.11 or newer. CI verifies Python 3.11, 3.12,
and 3.13. From the repository root, create and activate a virtual environment
on macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
task-tracker --help
task-tracker add "Learn Packaging"
task-tracker list
```

On Windows PowerShell, activate the environment with
`.\.venv\Scripts\Activate.ps1` before running the install.
Run `task-tracker` from the directory where you want to keep `tasks.json`.
You can also run `python3 app.py` directly from the checkout.

## Diagnostic logging

Logging is off by default. Pass `--log-level` before the command to write one
JSON record per log line to stderr. Choose `DEBUG`, `INFO`, `WARNING`, or
`ERROR`. Each level includes records at that level and above.

```sh
task-tracker --log-level INFO list
```

```json
{"timestamp":"2026-11-23T08:00:00.000Z","level":"INFO","event":"command_succeeded","status":"ok","command":"list"}
```

Normal output stays on stdout. On failure, stderr can contain both existing
human-readable diagnostics and JSON records, so parse it one line at a time.
Help and argument errors use the usual CLI output. Structured records omit
task titles, IDs, file paths, and exception details.

## Task creation

```sh
task-tracker add "Task title"
```

The command appends a pending task to `tasks.json` in the current working
directory. IDs start at 1 and increase from the highest saved ID. Run one write
command at a time.

## Task listing

```sh
task-tracker list
```

Tasks appear in saved order, for example `1. [ ] Buy milk`.
Incomplete tasks show `[ ]` and completed tasks show `[x]`. An empty or missing task file displays
`No tasks.`. Listing leaves the task file untouched.

## Task completion

```sh
task-tracker done 2
```

Use the task ID from `list`. If the task is already complete, the command
reports that and leaves the task file untouched.

## Task deletion

```sh
task-tracker delete 2
```

Use the task ID from `list`. Deletion takes effect immediately and surviving
tasks keep their IDs.

## Task title editing

```sh
task-tracker edit 2 "New title"
```

Use the task ID from `list`. The title must contain non-whitespace text.
The task keeps its ID, completion status, and position in the list.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Releases

See the [release process](docs/releasing.md) for versioning and GitHub release steps.

## Workflow
Explore -> Plan -> Code -> Test -> Review -> Commit
