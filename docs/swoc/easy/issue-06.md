# Rotate `logs/execution.log` and stop logging full recipient addresses

**Difficulty:** Easy
**Labels:** `good first issue`, `SWoC-Easy`, `security`, `enhancement`

## Problem / Context
`services/logger.py` writes `logs/execution.log` with a plain `FileHandler`: the file grows without limit, and several WARNING lines in `services/outreach_service.py` contain complete recipient addresses (for example when a bounced address is skipped). Logs are routinely pasted into bug reports, so this leaks personal data. The refresh log (`services/refresh.py`) already uses a `RotatingFileHandler` and never logs addresses.

## Expected behavior
The execution log is size-limited and addresses in log lines are masked.

## Acceptance criteria
- [ ] `logs/execution.log` uses `RotatingFileHandler` (about 1 MB, 3 backups).
- [ ] A helper such as `mask_email('alex@example.com')` returns `a***@example.com`; log messages that currently print an address use it.
- [ ] Console output of the commands (which the user sees and may choose to paste) is unchanged.
- [ ] A test fails if a log record emitted by `process_tab` contains a full address.

## Suggested modules
- `services/logger.py`
- `services/outreach_service.py`
- `services/bounce_service.py`
- `services/reply_service.py`
- `tests/`

## Implementation notes
- `logging.basicConfig` is called at import time in `services/logger.py`; changing the handler there affects every module.
- Search for `logger.warning(` and `logger.error(` calls that interpolate `to`, `email` or `recipient`.

## Testing requirements
- Use `caplog` to capture the records and assert no `@`-containing full address appears for the masked messages.
- Test the rotation settings by inspecting the handler's `maxBytes` and `backupCount`.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
