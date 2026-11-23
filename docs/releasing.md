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
