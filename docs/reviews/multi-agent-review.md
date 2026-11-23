# Task Tracker CLI multi-agent review

## Executive Summary

Fix the two medium-severity JSON integrity issues first. The CLI can silently discard values from records with repeated JSON keys and can write an invalid JSON number during a successful update. All 18 existing tests passed on Python 3.9.6. Temporary-directory CLI checks reproduced both integrity issues and the two lower-severity runtime defects below.

All three requested reviewers independently inspected the repository in parallel and submitted final reports. The test reviewer's turn was interrupted after it reported its findings and was resumed to collect its final report. The consolidated review checked the findings against source and merged overlapping reports.

## Architecture Review

The `architecture_reviewer` traced parsing, task operations, and persistence. The single standard-library module suits a local, single-writer CLI. Task mutations are independently testable, storage functions accept a path, and write commands share an atomic saver that replaces the destination from the same directory. The one-writer constraint is documented. [app.py:41](../../app.py#L41) · [app.py:56](../../app.py#L56) · [app.py:106](../../app.py#L106) · [README.md:20](../../README.md#L20)

The reviewer identified a dependency between command dispatch and legacy normalization, along with stale names in the architecture plan. The verified findings below record both observations.

## Testing Review

The `test_reviewer` checked coverage against documented behavior and ran the full suite. The suite covers read-only listing, missing and empty stores, duplicate task IDs, legacy migration on `add`, persistence across processes, and failed replacement for `done` and `delete`. [tests/test_app.py:66](../../tests/test_app.py#L66) · [tests/test_app.py:97](../../tests/test_app.py#L97) · [tests/test_app.py:135](../../tests/test_app.py#L135) · [tests/test_app.py:179](../../tests/test_app.py#L179)

The remaining coverage gaps are listed under Recommended Improvements. The consolidated review also ran the full suite and recorded 18 passing tests.

## Code Quality & Security Review

The `code_quality_reviewer` traced input handling, record validation, atomic replacement, and terminal output. Temporary-store checks confirmed the two JSON integrity issues, the unhandled decoder exception, and the misleading output from multiline titles. Impact and source references appear in the table below.

## Verified Findings

Severity uses three levels: **High** for severe impact on ordinary workflows, **Medium** for silent integrity failures under specific input, and **Low** for limited runtime, presentation, or maintenance impact. The review found zero high-severity issues.

| Severity | Confirmed finding | Evidence |
| --- | --- | --- |
| Medium | **Repeated JSON object keys are silently collapsed.** A task record with repeated `completed` fields was accepted, and `add` rewrote it using only the last value. This can silently change how ambiguous stored data is interpreted and discard the earlier value. | The decoder builds dictionaries before the app validates task fields. The duplicate-ID test exercises separate records. [app.py:14](../../app.py#L14) · [app.py:24](../../app.py#L24) · [tests/test_app.py:135](../../tests/test_app.py#L135) |
| Medium | **A successful write can produce invalid JSON.** A record with an extra numeric field of `1e999` loaded successfully. Running `add` rewrote the number as `Infinity`, which strict JSON readers reject. | The loader decodes the number as a non-finite float and the saver uses the default permissive encoder. [app.py:14](../../app.py#L14) · [app.py:48](../../app.py#L48) |
| Low | **Deeply nested JSON produces a traceback.** Listing a 2,000-level JSON array exited with status 1 and printed a `RecursionError`. The input bytes were preserved. | The read handler catches `OSError` and `ValueError`. [app.py:14](../../app.py#L14) · [app.py:123](../../app.py#L123) |
| Low | **Multiline titles can imitate extra task rows.** A single title with a newline and task-like text printed two apparent task rows. | Listing interpolates the title directly into the row and prints it. [app.py:65](../../app.py#L65) · [app.py:72](../../app.py#L72) |
| Low | **Legacy normalization depends on command dispatch.** `main` asks the loader to normalize for `add` and `list`. The listing function assumes a `title` field. Future caller changes must preserve that dependency and the tested on-disk behavior. | [app.py:36](../../app.py#L36) · [app.py:72](../../app.py#L72) · [app.py:123](../../app.py#L123) |
| Low | **The architecture plan uses outdated names.** It lists `task_tracker.py`, `complete`, and `description`. The current entry point is `app.py`, the command is `done`, and the canonical field is `title`. | [docs/architecture-plan.md:8](../architecture-plan.md#L8) · [app.py:61](../../app.py#L61) · [app.py:106](../../app.py#L106) |

## Recommended Improvements

1. Reject repeated object keys and non-finite decoded values before mutation. Configure the saver to emit strict JSON and handle serialization failures through the existing CLI error path. Add tests that verify a diagnostic, no success output, and byte-for-byte preservation.
2. Translate excessive nesting into the standard read error. Test wrong root and record types, invalid IDs, non-Boolean completion, invalid titles, invalid UTF-8, and excessive nesting across the CLI commands. [tests/test_app.py:135](../../tests/test_app.py#L135)
3. Add a failed `add` test with an existing store and a missing store. Simulate a failure after partial serialization and before replacement. Check the diagnostic, absence of success output, preservation of the destination state, and temporary-file cleanup. Add a `done` test that targets a legacy record and verifies only `completed` changes. [tests/test_app.py:147](../../tests/test_app.py#L147) · [tests/test_app.py:179](../../tests/test_app.py#L179)
4. Escape line breaks and terminal control characters in displayed titles. Document the legacy normalization choice and label the architecture plan as historical or update its names. [app.py:72](../../app.py#L72) · [app.py:123](../../app.py#L123) · [docs/architecture-plan.md:8](../architecture-plan.md#L8)

## Next Steps

Start with a focused JSON validation change and regression tests that show malformed or ambiguous stores survive failed commands intact. Follow with the remaining error-handling and test coverage work, then address display and documentation. Keep the current module boundaries and documented single-writer design.
