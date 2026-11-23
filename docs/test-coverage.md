# Test matrix and coverage

The [Python CI workflow](ci-workflow.md) uses one job definition to run the
full `unittest` suite on Ubuntu with Python 3.11, 3.12, and 3.13. With
`fail-fast: false`, a failure on one version leaves the other jobs running.
[GitHub Actions matrix documentation](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations)

The Python 3.12 job installs coverage.py from `requirements-dev.txt` and runs
the suite with it. The CLI itself uses only the standard library. `.coveragerc`
limits measurement to `app.py`, excluding tests and other scripts, and enables
branch coverage. It also enables measurement in the subprocesses used by the
CLI tests. The report combines data from the test runner and those processes.
[Coverage.py configuration](https://coverage.readthedocs.io/en/latest/config.html) · [Subprocess measurement](https://coverage.readthedocs.io/en/latest/subprocess.html)

## Run locally

From the repository root, use `python3 -m unittest discover -s tests -v` to
run the tests directly. To reproduce the CI coverage run with Python 3.12, use
these commands in a POSIX shell.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m coverage erase
python -m coverage run -m unittest discover -s tests -v
python -m coverage combine
python -m coverage report
```

`coverage erase` clears previous local measurement data before a fresh run.
For a browsable report, run `python -m coverage html` and open `htmlcov/index.html`.
In GitHub Actions, open the Python 3.12 job's **Report coverage** step for the
text report.

## Read the report

In the `Missing` column, line numbers identify executable statements the tests
didn't reach. An entry like `40->42` identifies an untested transition from line
40 to line 42. Use these gaps to find cases worth testing, such as an error
handler or the other outcome of a condition. High coverage does not prove
correctness. A test can execute a path without checking its output, and a
covered branch can still fail for an untested input.
[Coverage.py report documentation](https://coverage.readthedocs.io/en/latest/commands/cmd_report.html)

## Introduce a threshold later

Coverage is informational for now. Once the team has a stable baseline and
agrees on a minimum, set `fail_under` in the `[report]` section of `.coveragerc`.
Start from the measured baseline and raise the threshold as meaningful tests
are added. A report below the configured minimum exits with status 2 and
fails the Python 3.12 CI job.
[Coverage.py threshold configuration](https://coverage.readthedocs.io/en/latest/config.html#report-fail-under)
