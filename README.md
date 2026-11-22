# Task Tracker CLI

A Python task management application.

## Requirements
- Add, list, complete, and delete tasks
- Store tasks in JSON
- Use Python standard library only
- Include automated tests

## Task creation

Run with Python 3.8 or newer.

```sh
python3 app.py add "Task title"
```

The command appends a pending task to `tasks.json` in the current working
directory. IDs start at 1 and increase from the highest saved ID. Run one write
command at a time.

## Task listing

```sh
python3 app.py list
```

Tasks appear in saved order, for example `1. [ ] Buy milk`.
Incomplete tasks show `[ ]` and completed tasks show `[x]`. An empty or missing task file displays
`No tasks.`. Listing leaves the task file untouched.

## Task completion

```sh
python3 app.py done 2
```

Use the task ID from `list`. If the task is already complete, the command
reports that and leaves the task file untouched.

## Task deletion

```sh
python3 app.py delete 2
```

Use the task ID from `list`. Deletion takes effect immediately and surviving
tasks keep their IDs.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Workflow
Explore -> Plan -> Code -> Test -> Review -> Commit
