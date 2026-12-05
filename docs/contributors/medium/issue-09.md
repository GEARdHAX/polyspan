# Import recipients from a CSV file into a tab (`import-csv`)

**Difficulty:** Medium
**Labels:** `difficulty: medium`, `enhancement`

## Prerequisites
Python; the Google Sheets API `values().append` call (tests use fakes, so no account is needed); read how `OutreachService` decides who is blocked.

## Problem
There is no way to add recipients except by typing or pasting rows into the sheet. Duplicate rows and invalid addresses are the most common data problems: `daily` already lists duplicates (`find_duplicates` in `services/daily.py`) but nothing prevents them from being added in the first place.

## Context
Command-line tool, data quality. Independent. Touches the sheet, so it gets extra review.

## Expected outcome
`python run.py import-csv --tab 02 --file people.csv` previews, and with `--apply` appends only valid, new recipients to the chosen tab.

## Scope
- **In scope:** An `import-csv` command with preview and `--apply`, an append method, tests.
- **Out of scope:** Editing or deleting existing rows; importing into a database.

## Acceptance criteria
- [ ] Default is a preview: counts of rows to add, and the reason for every row skipped (invalid address, duplicate in the CSV, already in the tab, address suppressed by a reply/bounce).
- [ ] CSV columns are matched to the tab's header row by name (case-insensitive); unknown columns are ignored and reported; the `Merge status` column is never written.
- [ ] `--apply` appends rows after the last used row in ONE API call and never overwrites an existing cell.
- [ ] Addresses are validated with `EMAIL_RE` and compared case-insensitively.
- [ ] A re-run of the same file adds nothing.

## Relevant modules
- `main.py`
- `services/google_sheets_service.py` (add an append method)
- `services/outreach_service.py` (`EMAIL_RE`, blocked-address scan)
- `services/tracking_store.py` (`blocked_reason`)
- new module e.g. `services/import_csv.py`

## Implementation notes
- Reuse the blocking logic in `OutreachService._scan_blocked` and `TrackingStore.blocked_reason` instead of re-implementing it.
- Use `values().append` with `insertDataOption=INSERT_ROWS`; keep the existing retry settings (`num_retries`).

## Testing requirements
- Tests with a fake Sheets service for: valid rows, bad address, duplicate inside the file, duplicate already in the sheet, suppressed address, unknown column, and an idempotent second run.
- Assert that preview mode makes no write calls.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
