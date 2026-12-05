# Polyspan — codebase audit

Last measured: 2026-12-01 (Python 3.13.5, Windows 11). Re-measured on 2026-12-04; see the next section. The
sections after it are the 2026-12-01 audit, kept as written.

## Re-measurement on 2026-12-04

| | |
|---|---|
| Tests | **499 passed**, 0 failed, 0 skipped in the Git checkout (366 legacy, 127 backend, 6 data folder). A fresh install from the publishable files in a clean virtual environment gave 498 passed and 1 skipped: the skipped test needs a `.git` folder. |
| Coverage | **61 %** (4,184 statements, 1,632 missed). The fall from 84 % is the untested drafts in `backend/application`, `backend/integrations` and `backend/jobs`, which are at 0 %. `main.py` 41 %. |
| Ruff | **100 findings**: 89 in older code, 9 line-length in `backend/application`, E402 at `main.py:15`, E501 at `tests/test_backend_migrations.py:229` (the last 11 are task H1). |
| Dependencies | `pip-audit` on `requirements-dev.txt`: no known vulnerabilities (manual run; not in CI). |

Later the same day, a send-time template check was added (see `IMPLEMENTATION_STATUS.md`). After it: **518 passed**,
and Ruff **99** findings. Coverage was not re-measured.

A test failure found by the clean install was fixed. The run-lock test compared `Popen.pid` with the lock holder's
PID. In a Windows virtual environment, `python.exe` is a launcher that starts the real interpreter as a child process,
so the two PIDs differ. The test now starts the base interpreter. The product code was correct.

## Size and layout

- About 3,800 lines of non-test Python: `main.py` (≈480 lines), `config.py`, 26 modules in `services/`.
- 21 test files with **493 tests** (366 for the legacy engine, 127 for the new `backend/` package); `docs/`, `scripts/` (two Windows PowerShell installers), `templates/examples/`.

## Test results

| | |
|---|---|
| Passed | 493 |
| Failed / skipped / errors | 0 / 0 / 0 |
| Coverage (pytest-cov, `source = services, main, config, backend`) | **84 %** (2,977 statements, 463 missed); `backend/` 90-100 % |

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
| CQ-05 | Schema versioning now exists (`backend/infrastructure/database/migrations.py`) but the legacy sender does not call it yet | `tracking_store.py` | Low |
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
