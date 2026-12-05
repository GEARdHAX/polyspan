# Add unit tests for the Google Sheets helper methods

**Difficulty:** Easy
**Labels:** `good first issue`, `difficulty: easy`, `testing`

## Prerequisites
Basic Python and pytest. No Google account needed (the tests use a hand-written fake service).

## Problem
`services/google_sheets_service.py` has 72% test coverage. Helpers that every write depends on (`quote_tab`, `column_letter`, `update_cells`) are only exercised indirectly through fakes. A mistake in `column_letter` (for example past column Z) or in tab-name quoting would write to the wrong cell.

## Context
Command-line tool, test coverage. Independent. A good way to learn how the tests fake Google services.

## Expected outcome
Direct tests pin down the behaviour of the pure helpers and of the request that `update_cells` builds.

## Scope
- **In scope:** New tests for `services/google_sheets_service.py`.
- **Out of scope:** Changing the service itself.

## Acceptance criteria
- [ ] `column_letter` is tested for indexes 0, 25, 26, 51, 52, 701 and 702 (A, Z, AA, AZ, BA, ZZ, AAA).
- [ ] `quote_tab` is tested for a plain name, a name with spaces, and a name containing a single quote (the quote is doubled).
- [ ] `update_cells` is tested to send exactly ONE `batchUpdate` with `valueInputOption` RAW and one range per cell, using the correctly quoted tab name.
- [ ] `update_cell` and `get_tab_values` are tested against a hand-written fake service object (no network, no credentials).

## Relevant modules
- `services/google_sheets_service.py`
- `tests/` (new file `tests/test_google_sheets_service.py`)

## Implementation notes
- Create the object without OAuth: `svc = GoogleSheetsService.__new__(GoogleSheetsService); svc.service = FakeService()`.
- Look at the fake services in `tests/test_outreach.py` for a style to follow.

## Testing requirements
- `python -m pytest tests/test_google_sheets_service.py` passes, and the whole suite still passes.
- Show the coverage of `services/google_sheets_service.py` before and after (`python -m pytest --cov`).

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
