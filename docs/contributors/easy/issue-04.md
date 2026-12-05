# Clean up the Ruff findings that are not line length

**Difficulty:** Easy
**Labels:** `good first issue`, `difficulty: easy`, `refactor`, `testing`

## Prerequisites
Basic Python and the Ruff linter. No Google account needed.

## Problem
`python -m ruff check .` reports 90 findings: 58 are long lines, and the other 32 are real clutter: 11 unused imports (F401), 8 lambda assignments (E731), 8 statements joined with `;` (E702), 3 unused variables (F841) and 2 files without a final newline (W292). They make real problems harder to spot in review.

## Context
Code quality. Independent, but do not touch `backend/` or the two recent findings (they belong to task H1).

## Expected outcome
The 32 non-line-length findings are fixed in small, reviewable pull requests.

## Scope
- **In scope:** F401, E731, E702, F841 and W292 findings in `services/`, `tests/` and top-level files.
- **Out of scope:** Line-length (E501) findings, anything in `backend/`, and reformatting.

## Acceptance criteria
- [ ] `python -m ruff check . --statistics` no longer lists F401, E731, E702, F841 or W292.
- [ ] No behaviour changes; `python -m pytest` passes unchanged.
- [ ] Several test modules import helpers from each other (for example `from tests.test_refresh_and_send import CampaignGmail`): do not remove an import that another module relies on; move it or import from the real source instead.
- [ ] One pull request per directory (`services/`, `tests/`, top-level files) so each is easy to review. Do not reformat unrelated code.

## Relevant modules
- `services/*.py`
- `tests/*.py`
- `main.py`
- `pyproject.toml` (Ruff configuration)

## Implementation notes
- `ruff check . --select F401 --output-format concise` lists a single rule at a time.
- Safe automatic fixes exist for F401 and W292 (`--fix`); review the diff yourself and re-run the tests.

## Testing requirements
- Run the full suite before and after and paste both summaries in the PR.
- Paste the Ruff statistics before and after.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
