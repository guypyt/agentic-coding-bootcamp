# Task Tracker CLI implementation plan

## Architecture and file structure

Use one Python application module with separate functions for command parsing,
task operations, and JSON persistence. Use only the standard library.

| Path | Responsibility |
| --- | --- |
| `task_tracker.py` | CLI entry point, task operations, and JSON persistence |
| `tests/test_task_tracker.py` | Unit and command-line integration tests |
| `README.md` | Usage examples, storage location, and test command |
| `.gitignore` | Ignore local task data and Python-generated files |

- Parse `add DESCRIPTION`, `list`, `complete ID`, and `delete ID` with
  `argparse`. Dispatch from `main(argv=None)` and return an exit code.
- Represent a task as a dictionary with a positive integer `id`, a string
  `description`, and a Boolean `completed`. Assign the highest current ID
  plus one, starting at 1. Completing an already completed task succeeds.
- Store a JSON array in `tasks.json` in the current working directory. Pass
  the path into the storage functions so tests can use temporary files. Treat a
  missing file as an empty list. Reject malformed JSON and invalid records,
  including duplicate IDs. Write to a temporary file in the same directory and
  replace the destination with `os.replace`.

## Implementation order

1. Define the CLI commands and arguments.
2. Implement JSON loading and saving. Wire up `add` and `list` and verify
   persistence across invocations.
3. Implement `complete` and `delete` and handle unknown IDs and storage errors.
4. Run the automated tests and document the usage and test commands.

## Acceptance criteria

- `add "Buy milk"` saves a pending task and prints its ID. Blank descriptions
  are rejected.
- `list` shows ID, description, and completion status in insertion order. An
  empty store prints `No tasks.` without creating a file.
- `complete 1` marks task 1 complete and `delete 1` removes it. Both changes
  persist across invocations.
- Success exits with status 0. Invalid arguments exit with status 2. Unknown
  IDs and storage errors print to stderr and exit with status 1. A malformed
  store is preserved.

## Testing strategy

Use `unittest` for ID assignment, completion, repeated completion, deletion,
and unknown IDs. Use temporary directories for storage tests covering missing
files, JSON round trips, malformed JSON, and invalid records.

Use `subprocess` and `sys.executable` to run the CLI across separate processes
in a temporary working directory. Check output, exit codes, persistence, and
preservation of malformed task data.

```sh
python3 -m unittest discover -s tests -v
```

## Architecture tradeoffs

- A single module keeps navigation simple. Function boundaries allow the CLI
  and storage code to move into separate modules if the project grows.
- A JSON array is easy to inspect, but every change rewrites the array. Atomic
  replacement prevents partial reads. Concurrent writers can still overwrite
  each other's changes, so the initial version assumes one writer at a time.
- Deriving IDs from existing tasks keeps the format simple. Deleting the
  highest-numbered task makes that ID available for reuse.
