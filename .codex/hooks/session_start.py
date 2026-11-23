"""Emit read-only project guidance for Codex SessionStart."""

import json


def main():
    guidance = (
        "Task Tracker quality checks: run python3 -m unittest discover -s tests -v "
        "from the repository root to run the full suite. "
        "Check git status -sb and git diff --check, then review the staged diff "
        "before committing. Keep local task data, credentials, and generated files "
        "out of Git. Get explicit approval before any commit, push, or merge."
    )
    print(json.dumps({
        "systemMessage": guidance,
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": guidance,
        },
    }))


if __name__ == "__main__":
    main()
