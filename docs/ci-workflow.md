# Python CI

Continuous integration (CI) runs automated checks when changes reach GitHub.
The **Python CI** workflow runs the Task Tracker test suite on a GitHub-hosted
Ubuntu runner with Python 3.12. The tests use the standard library, so there is
no dependency installation. If the test command exits with a nonzero status,
the **Unit tests** job fails. Checkout uses GitHub's built-in token with
read-only access to repository contents and credential persistence disabled.
[Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Checkout](https://github.com/actions/checkout) · [Setup Python](https://github.com/actions/setup-python)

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
run, and select **Unit tests**. Expand **Run unit tests** to see test names,
assertion failures, and tracebacks. You can also open the job from the pull
request's **Checks** tab. [Workflow run logs](https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs)

- If a test fails, reproduce it from the repository root with Python 3.12
  using `python -m unittest discover -s tests -v`.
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

The workflow reports the **Unit tests** check. To make that check a merge
requirement for `main`, a repository administrator can enable **Require status
checks to pass** in a ruleset or branch protection rule that targets `main`.
After the workflow has run and the check appears in the settings, select
**Unit tests** as a required check. A failing or pending required check blocks
merging under that rule. Enforcement is configured in GitHub repository
settings. [Ruleset status checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-status-checks-to-pass)
