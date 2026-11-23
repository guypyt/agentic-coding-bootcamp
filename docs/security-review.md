# Task Tracker security review

This review covers the CLI and JSON store, package metadata, GitHub workflows,
release process, and local agent tooling. Severity reflects the repository's
local, single-writer CLI and GitHub-hosted CI. Repository ruleset enforcement
and historical CI package resolutions were outside the verified evidence.

## Findings and recommendations

| Severity and type | Evidence and impact | Recommendation |
| --- | --- | --- |
| Medium · Dependency exposure | [`pyproject.toml`](../pyproject.toml#L1-L3) permits setuptools versions affected by [CVE-2025-47273](https://github.com/advisories/GHSA-5rjg-fvgr-3xxf), an unsafe write in the package download path fixed in 78.1.1. The permitted range establishes advisory overlap. The installed version and reachability of that code path in CI remain unverified. The [release workflow](../.github/workflows/release.yml#L82-L93) also resolves `build` and `twine` without version constraints. | Run the dependency audit and review a patched minimum and reproducible release tooling in a separate change. |
| Medium · Supply-chain control gap | The existing [Python CI](../.github/workflows/python-ci.yml#L24-L30) and [release build](../.github/workflows/release.yml#L76-L102) use mutable action tags. Changes to the upstream tags could change runner code and release artifacts. | Review and pin the existing actions to verified commits or adopt a workflow dependency lockfile. The standalone Security workflow pins its two actions. [GitHub Secure Use](https://docs.github.com/en/actions/reference/security/secure-use#using-third-party-actions) |
| Medium if controls are missing · Conditional release risk | The [tag-triggered workflow](../.github/workflows/release.yml#L3-L7) is loaded from the triggering ref. Its ancestry checks protect runs of the reviewed definition. The trust boundary also depends on who may change workflows or create and change release tags. | Verify enforcement and bypass permissions for protected `main` and the `v*` ruleset described in the [release runbook](releasing.md#L40-L47). [GitHub workflow triggers](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows#workflow-triggers) |
| Low · Conditional local file vulnerability | The [JSON loader](../app.py#L11-L16) follows symlinks and can block on a FIFO if someone controls the working directory. Disclosure additionally requires a readable target with valid task records and access to CLI output. [Atomic writes](../app.py#L41-L53) replace the symlink entry and preserve the target. | Define supported store types and, if rejecting links and special files, test that their targets and directory entries remain intact. [CWE-59](https://cwe.mitre.org/data/definitions/59.html) |
| Low · Conditional terminal output vulnerability | [List rendering](../app.py#L65-L77) prints stored titles directly. Titles from an untrusted store can add false rows or terminal control characters. | Escape control characters at display time and test safe Unicode rendering. [CWE-150](https://cwe.mitre.org/data/definitions/150.html) |
| Low · Availability defect | The [unbounded JSON load](../app.py#L11-L16) can consume memory on large inputs. Deep nesting can raise `RecursionError` past the [read error handler](../app.py#L134-L139), yielding a traceback with local source paths. | Handle excessive nesting as a concise read error and consider an input-size limit for untrusted stores. [Python JSON guidance](https://docs.python.org/3/library/json.html) |
| Low · Conditional agent trust risk | The [Git hook](../.githooks/pre-commit#L5-L11) runs working-tree tests, and the [Codex startup hook](../.codex/hooks.json#L3-L10) invokes a workspace script. The [current startup script](../.codex/hooks/session_start.py#L6-L20) emits fixed guidance. Reviews of hook declarations can miss changes in the code they invoke. | Review hook declarations and referenced code before running hooks on unreviewed revisions. Apply sandbox and approval permissions for enforcement. [OpenAI hook trust](https://developers.openai.com/codex/hooks#review-and-trust-hooks) |

## Existing safeguards

- The CLI uses the standard library at runtime and a fixed storage filename.
  It validates positive integer IDs and JSON record fields, preserves invalid
  stores, and keeps listing read-only. Writes create temporary files in the
  destination directory and replace the store atomically. Tests cover corrupt
  files and storage failures. [Application code](../app.py#L11-L53) ·
  [Persistence tests](../tests/test_app.py#L206-L218)
- PR CI uses `pull_request` on GitHub-hosted runners with `contents: read`,
  disabled checkout credential persistence, and no explicit secret references.
  Release shell steps use validated tag values and quote variable paths. Only
  the tag-triggered draft job receives `contents: write`. It checks the remote
  tag and downloads the same run's artifact with a SHA-pinned action that
  fails on digest mismatch. Publication requires review. [CI permissions](../.github/workflows/python-ci.yml#L3-L30) ·
  [Draft job](../.github/workflows/release.yml#L111-L158) ·
  [Pinned artifact action](https://raw.githubusercontent.com/actions/download-artifact/9000827ccba6bdab643e8b6fd33ac0654aef8333/action.yml)
- The [MCP setup](mcp-setup.md#L61-L69) specifies an official HTTPS endpoint
  and data minimization. Skills and subagent instructions provide review
  guidance. Treat tool results as data that may contain untrusted
  instructions, and keep credentials and private configuration out of tool
  queries and reports. [OpenAI MCP safety](https://developers.openai.com/api/docs/guides/tools-connectors-mcp#risks-and-safety)

The [audit runbook](security-audit.md) describes the new dependency checks and
their scope. Application remediation and release hardening remain follow-up
work.
