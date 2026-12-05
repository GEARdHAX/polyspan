# Add a sending window (only send during chosen hours)

**Difficulty:** Medium
**Labels:** `difficulty: medium`, `enhancement`, `reliability`

## Prerequisites
`datetime` and `zoneinfo`, `argparse`; read `tests/test_dry_run_safety.py` for the refusal pattern.

## Problem
`daily --send` and `send` will send at any time of day. Cold email is better received during the recipient's working hours, and a scheduled or forgotten run at night is easy to avoid with a simple guard.

## Context
Sending safety. Independent. Must never loosen the safety switches.

## Expected outcome
An optional setting restricts real sending to a time window; outside it, sending refuses with a clear message.

## Scope
- **In scope:** `SEND_WINDOW`/`SEND_TIMEZONE` settings, the refusal in `send`, `daily --send` and `resend --apply`, `--ignore-window`, tests.
- **Out of scope:** Scheduling sends for later.

## Acceptance criteria
- [ ] New settings `SEND_WINDOW` (for example `09:00-18:00`) and `SEND_TIMEZONE` (an IANA name such as `Europe/Berlin`); both unset means no restriction (today's behaviour).
- [ ] `daily --send`, `send` and `resend --apply` refuse outside the window and say when it next opens; previews and reports are never blocked.
- [ ] Windows that cross midnight (`22:00-06:00`) work; invalid values fail at start-up with a clear message.
- [ ] An explicit `--ignore-window` flag overrides the check for one run and is shown in the output.
- [ ] The check happens before the pre-send refresh, so nothing slow runs when sending is refused.

## Relevant modules
- `config.py`
- `main.py` (`send`, `daily`, `resend` branches)
- `services/daily.py`
- new small module for window parsing

## Implementation notes
- Use `zoneinfo`. Pass the current time into the function so tests need no real clock.
- Keep this separate from the safety locks (`DRY_RUN`, `ENABLE_EMAIL_SENDING`); it must never loosen them.

## Testing requirements
- Unit tests for parsing and for inside / outside / overnight / boundary times and a daylight-saving change.
- CLI tests that a refused send builds no sending outreach (see `tests/test_dry_run_safety.py` for the pattern).

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
