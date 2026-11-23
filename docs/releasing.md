# Releasing Task Tracker

Task Tracker uses [Semantic Versioning](https://semver.org/) for its public CLI
commands, arguments, exit codes, and JSON task-file compatibility. During
initial development (`0.x`), increment the patch version for fixes and the
minor version for features or breaking changes. Describe breaking changes
in the release notes. Follow the standard major, minor, and patch rules
starting at `1.0.0`.

The package version in `pyproject.toml` is the source of truth. A release uses
a tag of the form `vMAJOR.MINOR.PATCH` and a corresponding Markdown file in
`docs/releases/`. The first release is `0.1.0`, with notes in
[v0.1.0.md](releases/v0.1.0.md).

## Verify the release candidate

1. Update the package version and release notes, then merge the reviewed
   changes to `main`.
2. Run the **GitHub Release** workflow manually from `main`. It runs the
   Python 3.11–3.13 CI matrix, builds the source distribution and wheel, and
   checks the wheel in a clean environment. Download `release-distributions`
   from the successful run to review its contents. A manual run ends after
   artifact upload.

To build locally with Python 3.11 or newer, first activate a clean virtual
environment and run these commands from the repository root.

```sh
python -m unittest discover -s tests -v
python -m pip install build twine
(
  set -e
  dist_dir=$(mktemp -d)
  trap 'rm -rf "$dist_dir"' EXIT
  python -m build --outdir "$dist_dir"
  python -m twine check --strict "$dist_dir"/*.whl "$dist_dir"/*.tar.gz
)
```

## Create and review the draft

Restrict creation of `v*` tags to authorized maintainers using a GitHub tag
ruleset. Also block updates and deletion of release tags. The workflow checks
that the tagged commit is on `origin/main` and that the tag matches the
package version. Before creating the draft it re-fetches the tag and `main`
to verify that the tag still points to the tested commit and that the commit
is still on remote `main`.

After explicit approval, fetch remote `main` and confirm that its tip matches
the approved release commit.

```sh
git fetch origin refs/heads/main:refs/remotes/origin/main
release_commit=$(git rev-parse --verify origin/main)
git show --no-patch "$release_commit"
```

Once you've confirmed the displayed commit, run these commands in the same shell.

```sh
git tag -a v0.1.0 "$release_commit" -m "Task Tracker 0.1.0"
git push origin refs/tags/v0.1.0
```

After validation, the tag workflow creates a GitHub Release draft with the
reviewed notes, wheel, and source distribution. Verify the draft before
publishing it in GitHub. To try the wheel, download it, activate a clean
virtual environment, and run the following from the download directory.

```sh
python -m pip install ./task_tracker-0.1.0-py3-none-any.whl
task-tracker --help
```

If a run fails before draft creation, inspect the workflow logs before
retrying. If a draft already exists, the workflow stops without replacing it
or its assets. Inspect the draft and the successful run's artifact before
recovering any missing assets in GitHub. Keep published tags and assets fixed,
and use a new version for any later changes. Distributions are published
through GitHub Releases only.

## Verify uploaded release assets

Run **Verify GitHub Release** from `main` in Actions with the exact release
tag. For a draft, also supply its numeric release ID. Draft visibility
depends on the authenticated principal. If the workflow's read-only token
cannot see the draft, run locally with an authorized maintainer credential
that has Contents read access.

From a trusted checkout, use Python 3.11 or newer. Set `GH_TOKEN` securely
in the calling shell for private or draft releases. Use a new output
directory inside a temporary directory. Add `--draft-id ID` to the download
command when selecting a draft.

```sh
work_dir=$(mktemp -d)
python3 scripts/verify_release.py download --repo guypyt/agentic-coding-bootcamp \
  --tag v0.1.0 --output-dir "$work_dir/assets"
env -u GH_TOKEN -u GITHUB_TOKEN python3 scripts/verify_release.py verify \
  --tag v0.1.0 --assets-dir "$work_dir/assets"
```

For offline verification, provide a directory with the exact wheel and
sdist names and add `--wheelhouse DIR` to `verify`. The wheelhouse must
contain the sdist's build backend and all its build dependencies as wheels.
The verifier uses the wheelhouse without contacting a package index.
Locally built artifacts test the verification path. Record live GitHub
verification only after downloading and testing the selected release assets.

An HTTP 403 or 404 can indicate insufficient access or an unavailable
release. Confirm the tag, draft ID, and credential visibility. A size,
digest, or metadata mismatch stops installation. Installation or CLI failures
are reported for each format, and any failure exits nonzero. A missing
GitHub digest is reported as a limitation. Without a wheelhouse, isolated
sdist builds may fetch build dependencies from PyPI. Only use trusted assets.
A virtual environment isolates package installations but does not sandbox
build code.
