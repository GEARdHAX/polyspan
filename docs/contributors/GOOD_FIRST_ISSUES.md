# Good first issues (and what comes after)

A short, curated list taken from the full task specifications. Each one is checked against the current code, needs
**no Google account** (the tests use fake Gmail and Sheets services), and links to its full specification.

- Which tasks are free and in what order: [CONTRIBUTOR_READINESS.md](CONTRIBUTOR_READINESS.md).
- How to set up, test and submit: [CONTRIBUTING.md](../../CONTRIBUTING.md).

Until the tasks are published as GitHub issues, open an issue quoting the task and wait to be assigned.

## Beginner

### 1. Write a central troubleshooting guide (task 01)
- **Difficulty:** Beginner (documentation)
- **Problem:** The common errors are explained in scattered places, or only in the code's own messages:
  - expired Google sign-in;
  - Gmail rate limits;
  - the run lock;
  - an unreachable tracking address;
  - a missing or unedited template.
- **Expected result:** `docs/TROUBLESHOOTING.md` with at least 8 entries. Each entry gives the message, its cause and
  the fix.
- **Relevant files:**
  - `docs/daily-routine.md`;
  - `services/refresh.py`, `services/daily.py`, `services/run_lock.py`, `services/tracking_health.py`;
  - `services/email_template_service.py`;
  - `main.py` (`guard_templates`).
- **Acceptance criteria:** every quoted message appears verbatim in the code, and the README links to the guide.
- **Suggested tests:** optional. A test that extracts the quoted messages and asserts each one exists under
  `services/` or in `main.py`.
- Full specification: [easy/issue-01.md](easy/issue-01.md)

### 2. Unit tests for the Google Sheets helpers (task 02)
- **Difficulty:** Beginner (testing)
- **Problem:** `column_letter`, `quote_tab` and `update_cells` are only tested indirectly. A bug past column Z, or in
  quoting a tab name, would write to the wrong cell.
- **Expected result:** a new `tests/test_google_sheets_service.py`.
- **Relevant files:** `services/google_sheets_service.py`.
- **Acceptance criteria:**
  - columns A, Z, AA, AZ, BA, ZZ and AAA;
  - tab names with spaces and with quotes;
  - exactly one `batchUpdate` with `RAW` values;
  - no network access.
- **Suggested tests:** pure unit tests with a hand-written fake service. Show the coverage before and after.
- Full specification: [easy/issue-02.md](easy/issue-02.md)

### 3. Make `run.py report` print real totals (task 03)
- **Difficulty:** Beginner
- **Problem:** `report` prints a hard-coded placeholder, while `track report` already builds real totals.
- **Expected result:** `report` reuses `build_report` / `format_report` and prints the real totals.
- **Relevant files:** `main.py` (the `report` branch), `services/reports.py`, `README.md`.
- **Acceptance criteria:**
  - no duplicated counting logic;
  - an empty database prints zeros and a hint, and exits 0;
  - it never contacts Google and never writes anything.
- **Suggested tests:** a temporary database with a few messages and events; the empty-database case.
- Full specification: [easy/issue-03.md](easy/issue-03.md)

### 4. Make `run.py validate` check templates, the mapping and tracking settings (task 05)
- **Difficulty:** Beginner
- **Problem:** `validate` checks only four things. A missing template or a wrong tracking address shows up only when a
  run starts.
- **Expected result:** `validate` also checks `tab_mapping.json`, every mapped template (reusing
  `EmailTemplateService.send_problems`) and the tracking settings.
- **Relevant files:** `main.py` (`validate_configs`), `services/email_template_service.py`,
  `services/outreach_service.py` (`load_mapping`), `services/tracking_settings.py`.
- **Acceptance criteria:** clear messages; exit code 1 on any error, 0 otherwise; warnings alone do not fail.
- **Suggested tests:** one test per check, with temporary folders; a fully valid set-up gives no errors.
- Full specification: [easy/issue-05.md](easy/issue-05.md)

### 5. Clear the Ruff findings in the new code (task H1)
- **Difficulty:** Beginner
- **Problem:** 11 Ruff findings came with recent work:
  - 9 long lines in `backend/application/`;
  - E402 at `main.py:15`;
  - one long line in `tests/test_backend_migrations.py`.
- **Expected result:** `ruff check backend` is clean, and the total is down to the 88 older findings.
- **Relevant files:** `backend/application/*.py`, `main.py`, `tests/test_backend_migrations.py`.
- **Acceptance criteria:** no behaviour change, and the full test suite passes.
- **Suggested tests:** none new. Run `python run.py --help` and `db status` with a temporary `POLYSPAN_HOME`.
- Full specification: [application-tasks.md](application-tasks.md#h1-clear-the-ruff-findings-added-by-the-unfinished-build)

## Intermediate

### 6. Export `track report` to CSV (task 07)
- **Problem:** reports exist only as a text table.
- **Expected result:** `--csv PATH`, plus `--force` to overwrite.
- **Relevant files:** `services/reports.py`, `main.py` (`handle_track`).
- **Acceptance criteria:**
  - the same numbers as the printed table;
  - refuses to overwrite without `--force`;
  - empty cells instead of `nan`;
  - formula-like values (`=`, `+`, `-`, `@`) are escaped.
- **Suggested tests:** `to_csv_rows` unit tests; a CLI test with a temporary database.
- Full specification: [medium/issue-07.md](medium/issue-07.md)

### 7. A read-only `followups` report (task 11)
- **Problem:** working out who has not answered after N days is manual.
- **Expected result:** a read-only command, oldest first, that excludes addresses which replied or bounced anywhere.
- **Relevant files:** `services/tracking_store.py` (`message_rows`, `blocked_reason`), `services/reports.py`,
  `main.py`.
- **Acceptance criteria:**
  - no Google access and nothing written;
  - `--tab` filter;
  - `--days` must be positive.
- **Suggested tests:** a store with a fake clock: sent 3 and 10 days ago, replied, bounced, opened, sent in two tabs.
- Full specification: [medium/issue-11.md](medium/issue-11.md)

### 8. Sending window (task 12)
- **Problem:** sends can start at any hour.
- **Expected result:** the `SEND_WINDOW` and `SEND_TIMEZONE` settings. Sending outside the window is refused, and
  `--ignore-window` overrides it for one run.
- **Relevant files:** `config.py`, `main.py`, `services/daily.py`, a small new parsing module.
- **Acceptance criteria:**
  - both settings unset means today's behaviour;
  - windows that cross midnight work;
  - the check runs before the refresh;
  - previews are never blocked.
- **Suggested tests:** parsing, boundary and daylight-saving cases. A CLI test that a refused send builds nothing (the
  pattern is in `tests/test_dry_run_safety.py`).
- Full specification: [medium/issue-12.md](medium/issue-12.md)

## Advanced

### 9. Gmail batch requests for the full reply and bounce scan (task 15)
- **Problem:** the full scan fetches threads one at a time, which is slow and can hit rate limits.
- **Expected result:** batched fetches with per-item retry, and results identical to today's.
- **Relevant files:** `services/gmail_service.py`, `services/event_ingest.py`, `services/refresh.py`.
- **Acceptance criteria:**
  - a failing item still counts as `thread_error`, so the refresh still refuses to send;
  - a documented measurement.
- **Suggested tests:** an equivalence test (sequential and batched on the same fake data); a rate-limit retry test.
- Full specification: [hard/issue-15.md](hard/issue-15.md)

### 10. End-to-end send-safety tests for the campaign runner (task H5)
- **Problem:** the draft `backend/application/runner.py` decides whether email is sent, and it has no automated tests.
- **Expected result:** `tests/test_app_runner.py` in a demo folder, and a line-by-line comparison with
  `services/refresh.send_campaign`.
- **Relevant files:** `backend/application/runner.py`, `services/refresh.py`, `services/run_lock.py`.
- **Acceptance criteria:**
  - sending is refused with the locks closed, with a stale plan, with a wrong count, and while the lock is held;
  - `tab|email` keys;
  - an `uncertain` send is never retried.
- **Suggested tests:** demo home only; hold the lock from a second process. Depends on task H4 (demo folders).
- Full specification: [application-tasks.md](application-tasks.md#h5-end-to-end-tests-for-runnerpy-in-a-demo-home)
