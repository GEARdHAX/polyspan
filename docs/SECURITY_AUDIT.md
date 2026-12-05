# Polyspan — security review

Last reviewed: 2026-12-01, by reading the code, running the tests and small throw-away checks. No email was sent
and no real credentials were used. This is not a substitute for an independent audit.

**Update 2026-12-04 (pre-publication checks).** Results:
- `pip-audit` on `requirements-dev.txt` reported no known vulnerabilities. This was one manual run; no scanner runs
  automatically.
- `detect-secrets` over every file that would be published flagged one line: a fake token built inside a test
  (`tests/test_refresh_and_send.py`). That is a safe fixture.
- A manual search of the Git history (one commit) found only test fixtures with placeholder addresses.

New code since 2026-12-01 has had no security review beyond reading it: the untested drafts in
`backend/application`, `backend/integrations` and `backend/jobs` (see SEC-14).

Status: **Fixed** (with a test), **Mitigated**, **Open**, **No action** (verified fine).

| ID | Severity | Finding | Where | Status | Verification |
|---|---|---|---|---|---|
| SEC-01 | Medium | OAuth token is stored as a plain file (`token.json`, scopes: Gmail send, Gmail read-only, Sheets) | `services/gmail_service.py` | Mitigated: git-ignored; relies on OS account protection. Open: OS keychain storage (issue 14) | code review |
| SEC-02 | Medium | Recipient addresses appear in `logs/execution.log` and the file is not size-limited | `services/logger.py`, `outreach_service.py` | Open (issue 06); `logs/` is git-ignored | code review |
| SEC-03 | Medium | Full reply scans can hit Gmail rate limits, making a refresh fail (it fails closed, nothing is sent) | `services/event_ingest.py` | Mitigated by the quick scan and retries; full scan still sequential (issue 15) | tests; observed in real use |
| SEC-04 | Low | Recipient regex accepted a trailing newline | `services/outreach_service.py` | **Fixed** (`\Z` anchor) | `tests/test_security_headers.py` |
| SEC-05 | Medium | A header the MIME builder rejects (for example a line break from a cell) marked the recipient `uncertain` permanently | `definitely_not_sent` | **Fixed** (`MessageError` counts as "not sent") | end-to-end test fails without the fix |
| SEC-06 | - | Email header injection through subject or recipient | `GmailService.send_email` | No action: line breaks are rejected before anything reaches Gmail | 36 regression cases |
| SEC-07 | - | SQL injection | `services/tracking_store.py` | No action: no SQL is built from input; the dynamic `WHERE` joins fixed fragments and binds all values | code review |
| SEC-08 | - | Duplicate sends after a retry or restart | `outreach_service.py`, `tracking_store.py`, `run_lock.py` | No action: pre-send reservation, `uncertain` never retried, OS lock, last-moment re-check | many tests |
| SEC-09 | - | Real email sent by accident during development | `main.py`, `conftest.py` | **Fixed**: two safety locks default closed; tests cannot read `.env` or call the real send; dev config has sending and tracking off; real sends refuse while a template contains sample text | `tests/test_dry_run_safety.py`, `tests/test_templates_private.py` (mutation-checked) |
| SEC-10 | Info | Tracking endpoint is public by design | `services/tracking_server.py` | Random 16-byte IDs, no open redirect, rate limit in memory, no secrets served; off by default. Open data is approximate | tests |
| SEC-11 | Low | Tab names are used in backup file names; resume and template paths come from `.env` | `clear_bounced.py`, `config.py` | Operator-controlled, not remote input | code review |
| SEC-12 | Medium | No automated dependency vulnerability scan; versions are pinned only for direct dependencies | `requirements.txt` | Mitigated: manual `pip-audit` on 2026-12-04 found no known vulnerabilities. Open: run it in CI (issue 13) | `pip-audit` |
| SEC-13 | Medium | No CI to run tests on pull requests | repository | Open (issue 13) | - |
| SEC-14 | Medium | Untested draft code handles the OAuth client file, sign-in, import of an old installation and sending orchestration | `backend/application/setup.py`, `runner.py`, `backend/integrations/google.py` | Open: not used by the CLI; must not be relied on until tasks H5 and H6 test it. In demo folders, the status check wrongly reports a real client and sign-in (H6) | code reading; one manual demo run |

## Repository hygiene

- `.env`, `credentials.json`, `token.json`, `data/`, `logs/`, the user's templates and sheet mapping are git-ignored.
- `.env.example` and `.env.dev.example` contain placeholders only; a test checks they contain no secret-looking markers.
- The repository starts from a single clean commit.

## Reporting

See [SECURITY.md](../SECURITY.md).
