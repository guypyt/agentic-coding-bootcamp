# Dependency security audits

The [Security workflow](../.github/workflows/security.yml) audits dependencies
on pull requests targeting `main`, pushes to `main` and `bootcamp/**`, and
manual runs. It is scheduled for Mondays at 04:23 UTC on the default branch.
Its **Dependency audit** job uses Python 3.12, a read-only repository token,
and a separate environment for the scanner. It fails if it finds a known
vulnerability or the audit cannot complete. The job logs the package versions
it scanned. [GitHub Actions events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)

## Run locally

From a trusted checkout at the repository root, run the following with
Python 3.12 and access to PyPI. The first audit checks the project's declared
runtime dependencies, which are currently empty. The second checks the
development dependencies. The subshell removes the temporary scanner
environment and preserves the commands' exit status.

```sh
(
  set -e
  audit_dir=$(mktemp -d)
  trap 'rm -rf "$audit_dir"' EXIT
  python3.12 -m venv "$audit_dir"
  "$audit_dir/bin/python" -m pip install --only-binary=:all: 'pip-audit==2.10.1'
  "$audit_dir/bin/python" -m pip_audit --strict .
  "$audit_dir/bin/python" -m pip_audit --strict -r requirements-dev.txt
)
```

For the full CI scope, run the **Audit Python dependencies** Bash block
from the workflow with Python 3.12 active. It also resolves the backend
requirements from `pyproject.toml` and the `build` and `twine` tools used by
the release workflow. It audits the resulting installed package inventory,
including transitive dependencies. Use a disposable environment for
untrusted changes. Resolving and installing dependencies crosses a code
trust boundary. [pip-audit security model](https://github.com/pypa/pip-audit#security-model)

## Review Dependabot updates

Dependabot checks pip and GitHub Actions weekly after
`.github/dependabot.yml` reaches the default branch. Each ecosystem may have
up to five open version-update PRs. Dependabot alerts and security updates
have separate GitHub controls. For each PR, review the advisory or changelog,
the dependency and transitive changes, and the CI and Security results before
merging. For an action update, verify the new revision against the official
upstream repository. Update the workflow's pip-audit pin through a reviewed PR
when the scanner needs an update.
[Dependabot options](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference)

## Respond to a failed audit

1. Record the package, installed version, advisory ID, and available fixed
   versions. Confirm the dependency path and whether the affected feature is
   used at runtime, in tests, or during packaging.
2. Prepare a reviewed upgrade, replacement, or removal. If no fix is
   available, keep the failing check visible and record the impact and
   proposed mitigation for the maintainer.
3. Run the full tests and rerun the audit. If the failure was a network or
   installation error, resolve that error and rerun the check. Use sanitized
   logs when reporting findings.

## Limits

The audit checks known advisories for packages resolved on Python 3.12.
Resolution can vary across platforms, Python versions, and time, including
in the separate release workflow. A passing result covers the versions shown
in the log. The audit does not inspect application source, CPython, runner
images, or GitHub Actions, and it does not establish release artifact
provenance. Repository rulesets determine whether the check is required for
merge. [pip-audit scope](https://github.com/pypa/pip-audit#security-model)
