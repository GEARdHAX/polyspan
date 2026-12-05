# Rotate `logs/execution.log` and stop logging full recipient addresses

**Difficulty:** Easy
**Labels:** `good first issue`, `difficulty: easy`, `security`, `enhancement`

## Prerequisites
Python's `logging` module and pytest's `caplog`. No Google account needed.

## Problem
`services/logger.py` writes `<POLYSPAN_HOME>/logs/execution.log` with a plain `FileHandler`: the file grows without limit, and several WARNING lines in `services/outreach_service.py` contain complete recipient addresses (for example when a bounced address is skipped). Logs are routinely pasted into bug reports, so this leaks personal data. The refresh log (`services/refresh.py`) already uses a `RotatingFileHandler` and never logs addresses.

## Context
Privacy of local logs (finding SEC-02 in `docs/SECURITY_AUDIT.md`). Independent.

## Expected outcome
The execution log is size-limited and addresses in log lines are masked.

## Scope
- **In scope:** Rotation of `execution.log`, an address-masking helper, masked log lines, tests.
- **Out of scope:** Changing what commands print on screen.

## Acceptance criteria
- [ ] `logs/execution.log` uses `RotatingFileHandler` (about 1 MB, 3 backups).
- [ ] A helper such as `mask_email('alex@example.com')` returns `a***@example.com`; log messages that currently print an address use it.
- [ ] Console output of the commands (which the user sees and may choose to paste) is unchanged.
- [ ] A test fails if a log record emitted by `process_tab` contains a full address.

## Relevant modules
- `services/logger.py`
- `services/outreach_service.py`
- `services/bounce_service.py`
- `services/reply_service.py`
- `tests/`

## Implementation notes
- `services/logger.py` configures logging once, on the first `get_logger()` call, and writes to `<POLYSPAN_HOME>/logs/execution.log` (see `services/paths.py`); changing the handler there affects every module.
- Search for `logger.warning(` and `logger.error(` calls that interpolate `to`, `email` or `recipient`.

## Testing requirements
- Use `caplog` to capture the records and assert no `@`-containing full address appears for the masked messages.
- Test the rotation settings by inspecting the handler's `maxBytes` and `backupCount`.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
