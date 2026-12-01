# Polyspan — codebase audit

Last measured: 2026-12-01 (Python 3.13.5, Windows 11).

## Size and layout

- About 3,800 lines of non-test Python: `main.py` (≈480 lines), `config.py`, 26 modules in `services/`.
- 19 test files with **366 tests**; `docs/`, `scripts/` (two Windows PowerShell installers), `templates/examples/`.

## Test results

| | |
|---|---|
| Passed | 366 |
| Failed / skipped / errors | 0 / 0 / 0 |
| Coverage (pytest-cov, `source = services, main, config`) | **83 %** (2,587 statements, 444 missed) |

Lowest coverage: `main.py` 40 %, `clear_bounced.py` 54 %, `gmail_service.py` 53 %, `google_sheets_service.py` 72 %.
The suite uses fakes only; `conftest.py` stops tests from reading `.env` or sending real email. 22 `ResourceWarning`s
come from unclosed SQLite connections in older tests.

## Lint

`python -m ruff check .`: 90 findings: 58 long lines, 11 unused imports, 8 lambda assignments, 8 statements joined
by `;`, 3 unused variables, 2 missing final newlines (issue 04).

## Findings

| ID | Finding | Where | Severity |
|---|---|---|---|
| CQ-01 | No type hints (0 of 195 functions) | `services/`, `main.py` | Medium |
| CQ-02 | `main.py` is one long `if/elif` chain; hard to test one command alone | `main.py` | Medium (issue 16) |
| CQ-03 | `report` mode prints a hard-coded placeholder | `main.py` | Low (issue 03) |
| CQ-04 | `validate` checks only sheet ID, credentials, token and resume | `main.py` | Low (issue 05) |
| CQ-05 | No schema versioning; the schema is created with `CREATE TABLE IF NOT EXISTS` | `tracking_store.py` | Medium (issue 14) |
| CQ-06 | Full reply scan fetches threads one at a time | `event_ingest.py` | Medium (issue 15) |
| CQ-07 | Plain log file with no rotation | `logger.py` | Low (issue 06) |
| CQ-08 | Test helpers are imported across test modules, coupling them | `tests/` | Low |
| CQ-09 | `services/test_email.py` is a normal module whose name looks like a test file | `services/` | Low |
| CQ-10 | Send, resend and daily repeat lock + refresh + error printing | `main.py` | Low |

No circular imports were observed at import time. No `shell=True`, `eval`, `exec`, `os.system` or bare `except:`.

## Performance

- A quick refresh takes about 90 seconds with several hundred sent messages; a full scan, about 8 minutes with ≈870
  (one Gmail thread request at a time).
- `find_bounces` fetches each notice message separately.
- Whole tabs are read on every run; fine at a few thousand rows.
