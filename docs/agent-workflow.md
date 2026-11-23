# Multi-agent engineering workflow

The main agent owns implementation and verifies reviewer findings against
the checkout. Reviewers work independently and read-only. CLI tests use
temporary directories to protect local task data.

## Commit 23 walkthrough

1. **Explore and plan.** The architecture reviewer traced the CLI and
   storage boundaries. The test reviewer defined acceptance cases. The
   code-quality reviewer checked data integrity, CLI compatibility, and
   privacy. All three worked in parallel. The main agent consolidated
   their findings and confirmed that the baseline lacked `stats` and
   passed 44 tests.
2. **Implement after approval.** The main agent added a read-only `stats`
   command using the existing loader and early return before the write
   path. Tests cover counts, mutation sequences, corrupt storage, file
   preservation, and the structured log fields.
3. **Verify and review.** All 49 tests passed on Python 3.11, 3.12, and
   3.13. Subprocess coverage reported 100% of statements and branches in
   `app.py`. The installed-wheel check verified exact stdout, a
   structured log on stderr, and no store creation. All three reviewers
   independently checked the feature and reported no blockers.
4. **Report and stop.** Record actual results, distinguish local tests from
   hosted CI, and surface remaining limits. Commit 23 was verified on base
   `714f6f9`. The separate Commit 22 fix is outside this change.

## Human approval gates

- Obtain approval for the proposed scope and acceptance criteria before
  editing.
- Resolve confirmed blockers and repeat the affected checks and reviews.
  Stop for human review before changing Git history or publishing work.
- Review the staged diff and obtain explicit approval for commit, push,
  PR creation, and merge. Verify PR checks before requesting merge approval.

Follow the repository [agent instructions](../AGENTS.md) and
[quality gates](quality-gates.md). Keep task data, credentials, and generated
artifacts out of Git.
