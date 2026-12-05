# Add GitHub Actions CI and make the test suite pass on Linux and Windows

**Difficulty:** Medium
**Labels:** `difficulty: medium`, `testing`, `developer-experience`

## Prerequisites
GitHub Actions basics, pytest; awareness of Windows/Linux differences (paths, file locks).

## Problem
There is no continuous integration, so a pull request can break the tests unnoticed. The suite was developed on Windows: `tests/test_refresh_and_send.py` and `tests/test_tracker_task.py` start PowerShell, and it is unknown whether everything else passes on Linux (the run lock supports both: `msvcrt` on Windows, `fcntl` elsewhere).

## Context
Developer experience. Needs the repository to be public on GitHub (Actions run there). It should land early: every other pull request benefits from it.

## Expected outcome
Every pull request automatically runs the tests and the linter on Linux and Windows.

## Scope
- **In scope:** A GitHub Actions workflow (Linux + Windows), skips for PowerShell-only tests, fixes for genuine cross-platform bugs.
- **Out of scope:** Release automation, publishing packages, secrets in workflows.

## Acceptance criteria
- [ ] `.github/workflows/tests.yml` runs on pull requests and pushes: set up Python 3.13, `pip install -r requirements-dev.txt`, `python -m pytest`, and `python -m ruff check .` (allowed to report the existing findings at first, but must not get worse).
- [ ] Matrix: `ubuntu-latest` and `windows-latest`.
- [ ] Tests that need PowerShell are skipped on non-Windows runners with `pytest.mark.skipif`, with a reason; every other test passes on both.
- [ ] Any genuine cross-platform bug found (paths, line endings, locking) is fixed or reported as its own issue.
- [ ] A README badge is added only after the workflow has run successfully.

## Relevant modules
- `.github/workflows/` (new)
- `tests/test_refresh_and_send.py`
- `tests/test_tracker_task.py`
- `services/run_lock.py`
- `requirements-dev.txt`
- `pyproject.toml`

## Implementation notes
- Do not use any repository secrets in the workflow; the tests need none (`conftest.py` blocks real network sends).
- Pin actions by major version and justify any extra action in the PR.

## Testing requirements
- Link the passing workflow run in the PR description.
- Show the list of tests skipped on Linux and why.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
