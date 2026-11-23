# Task Tracker CLI

A local command-line app for adding, listing, completing, deleting, and editing tasks.
Use Python 3.11 or newer. The application uses only the standard library at runtime.

## Architecture

- `app.py` contains the `argparse` CLI, task operations, and JSON storage.
  `main(argv=None)` dispatches `add`, `list`, `done`, `delete`, and `edit`.
  `pyproject.toml` registers the installed `task-tracker` command with that entry point.
- `tasks.json` is stored in the current working directory and ignored by Git.
  It contains an array of records with a positive integer `id`, a `title`,
  and a Boolean `completed`. The loader accepts legacy `description` fields,
  treats a missing file as empty, and rejects invalid records and duplicate IDs.
- `tests/test_app.py` uses `unittest` for task operations and subprocess tests
  for CLI behavior and persistence. Storage tests use temporary directories.

## Development commands

```sh
python3 app.py --help
python3 -m unittest discover -s tests -v
git status -sb
git diff --check
```

## Coding conventions

- Follow the existing function-based design. Reuse the shared ID validator,
  loader, and saver when they fit the change.
- Preserve command names, exit codes, and compatibility with existing task
  records unless the requested change calls for a different behavior.
- Keep `list` read-only. Preserve surviving task IDs and order on updates.
  Use the existing atomic saver for writes. Report invalid storage without
  replacing it, and run only one write command at a time.

## Agent workflow and Git

- Use the OpenAI Developer Docs MCP server for questions about OpenAI APIs,
  Codex, Skills, Subagents, and MCP when it is available.
- Follow Explore → Plan → Code → Test → Review. Inspect the working
  tree and relevant code first, keep changes scoped, run the full suite, and
  report the actual results.
- Use temporary directories for CLI checks that modify tasks. Keep local
  task data, credentials, and generated files out of Git.
- Follow the existing `bootcamp/commit-N-topic` branch convention and use
  concise commit subjects such as `feat:`, `docs:`, or `chore:`. Review the
  staged diff before committing. Obtain explicit user approval before any
  commit, push, or merge.
