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

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Workflow
Explore -> Plan -> Code -> Test -> Review -> Commit
