# Quality gates

The Codex SessionStart hook displays project guidance. The Git pre-commit hook
checks staged whitespace and runs the full Python test suite. Each is enabled
independently. Run the commands below from the repository root with Git and
Python 3.8 or newer on your PATH.

## Codex SessionStart

Use a local Codex CLI that supports hooks. Review `.codex/hooks.json` and
`.codex/hooks/session_start.py`, open the project as trusted in Codex, and use
`/hooks` to review and trust the project SessionStart hook. Restart Codex in
the repository and look for the Task Tracker quality-check message. Codex also
passes that guidance to the model. The hook runs on fresh startup, reads no
task data, executes no tests, and writes no files.
[Official Codex Hooks documentation](https://learn.chatgpt.com/docs/hooks)

Verify the files directly before trusting the hook.

```sh
python3 -m json.tool .codex/hooks.json
python3 .codex/hooks/session_start.py
```

If guidance is missing, check that you started a new session, that the project
is trusted, and that `/hooks` lists the hook as enabled and trusted. Codex may
require another review after the hook definition changes. If the command fails,
run it directly and check that `git rev-parse --show-toplevel` points to this
checkout and `python3 --version` reports a supported version. The command uses
POSIX shell syntax.

To disable the project hook, disable it in `/hooks`. SessionStart provides
advice and does not enforce the Git approval rules.

## Git pre-commit

Review `.githooks/pre-commit` and the test code before enabling the hook. Check
for an existing hooks path and record any previous local value so you can
restore it.

```sh
git config --show-origin --get core.hooksPath
git config --local --get core.hooksPath
```

Git prints nothing when the requested setting is absent. Setting the local
path makes Git look in `.githooks` for this repository's hooks, so check whether
you rely on any hooks in the previous directory before switching.

```sh
git config --local core.hooksPath .githooks
```

Verify the setting and run the hook directly without creating a commit.

```sh
git config --local --get core.hooksPath
test -x .githooks/pre-commit
sh -n .githooks/pre-commit
.githooks/pre-commit
```

On a whitespace failure, inspect `git diff --cached --check`, fix the lines
it reports, and stage those fixes. On a test failure, run
`python3 -m unittest discover -s tests -v` and inspect the reported failure.
If Git skips the hook, check the effective hooks path and executable bit. If
a Git client cannot find Python, check the client's PATH.

To disable this setup, restore the previous local hooks path if you had one.
If you added the only local value, remove it with
`git config --local --unset core.hooksPath`. Git will then use any inherited
hooks path or fall back to its default hooks directory.
[Git hook documentation](https://git-scm.com/docs/githooks)

The whitespace check examines the index. The tests run against the working
tree, so unstaged changes can affect the result. The gate applies only where
the hook is installed and can be bypassed with Git's `--no-verify` option.
It provides no enforcement on a remote repository.
