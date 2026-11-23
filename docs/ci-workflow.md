# Python CI

Continuous integration (CI) runs automated checks when changes reach GitHub.
The **Python CI** workflow runs the full Task Tracker test suite on GitHub-hosted
Ubuntu runners with Python 3.11, 3.12, and 3.13. Each matrix entry has its own
check, and a failure leaves the other entries running. The Python 3.12 entry
installs coverage.py and runs the suite under coverage. Checkout uses GitHub's
built-in token with read-only access to repository contents and credential
persistence disabled.
[Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Checkout](https://github.com/actions/checkout) · [Setup Python](https://github.com/actions/setup-python)

See [Test coverage](test-coverage.md) for local commands and report interpretation.

## When CI runs

- A `push` to `main` or any branch under `bootcamp/` tests the pushed code.
  The `bootcamp/**` pattern includes nested names such as `bootcamp/phase-3/ci`.
- A `pull_request` targeting `main` runs when the pull request opens, reopens,
  or its source branch is updated. For a mergeable pull request, checkout tests
  GitHub's proposed merge with `main`.
- Pushing to a `bootcamp/` branch with an open pull request to `main` can
  produce two runs, one for the push and one for the pull request.
  [GitHub Actions events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)

## Logs and troubleshooting

In the repository's **Actions** tab, select **Python CI**, open the relevant
run, and select **Unit tests (Python …)** for the relevant version. Expand the
test step to see test names, assertion failures, and tracebacks. On Python 3.12,
expand **Report coverage** for the results. You can also open the job from the
pull request's **Checks** tab. [Workflow run logs](https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs)

- If a test fails, reproduce it from the repository root with the Python version
  shown in the failing check using `python -m unittest discover -s tests -v`.
- If checkout or Python setup fails, expand that step and read its error
  first. The test command runs after both steps succeed.
- If a run is missing, check whether the workflow file is present in the
  revision being tested, whether the push branch or pull request base matches
  the filters, and whether Actions is enabled. A conflicted pull request must
  be resolved before its workflow can run. Runs from some forks can require
  approval. [Pull request trigger behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)

## Local hooks and CI

The [Git pre-commit hook](quality-gates.md#git-pre-commit) runs before a commit
in clones where it is enabled. It checks staged whitespace and runs the test
suite against the local working tree. CI runs on GitHub after matching events,
uses the checked-out revision, and reports the result on GitHub even when a
contributor has skipped or has yet to enable the local hook.

## Required status checks

The workflow reports one **Unit tests (Python …)** check per matrix entry. To
make those checks a merge requirement for `main`, a repository administrator
can enable **Require status
checks to pass** in a ruleset or branch protection rule that targets `main`.
After the workflow has run and the checks appear in the settings, select
**Unit tests (Python 3.11)**, **Unit tests (Python 3.12)**, and
**Unit tests (Python 3.13)** as required checks. A failing or pending required
check blocks merging under that rule. Enforcement is configured in GitHub repository
settings. [Ruleset status checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-status-checks-to-pass)
