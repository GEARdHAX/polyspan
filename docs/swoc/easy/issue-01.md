# Write a central troubleshooting guide for the most common errors

**Difficulty:** Easy
**Labels:** `good first issue`, `SWoC-Easy`, `documentation`

## Problem / Context
Users hit the same handful of errors (expired Google sign-in, Gmail rate limits, a second job holding the lock, an unreachable tracking address, a missing template). The explanations are scattered: one short list at the end of `docs/daily-routine.md`, a few lines in `docs/refresh-task.md`, and the rest only in the error text printed by the code. New users and contributors cannot find the fix quickly.

## Expected behavior
A single `docs/TROUBLESHOOTING.md` lists each error exactly as the program prints it, why it happens and how to fix it, and the README links to it.

## Acceptance criteria
- [ ] `docs/TROUBLESHOOTING.md` exists with at least 8 entries, including: `invalid_grant: Token has been expired or revoked`, `rateLimitExceeded` / `ingest incomplete: N Gmail lookup(s) failed`, the `another Polyspan job is running` message (the wording differs slightly between `services/daily.py`, `services/refresh.py`, `services/run_lock.py` and `main.py`; list the real variants), `NOT SENDING: the pre-send refresh could not complete`, `tracking address: NOT REACHABLE`, `Template not found`, and the sample-text guard (`NOT SENDING: these templates still contain sample text`).
- [ ] Every quoted message appears verbatim in the code (search for it before you quote it).
- [ ] Each entry has: what you see, why, what to do. No secrets, spreadsheet IDs or real addresses.
- [ ] The README links to the new page; the old list in `docs/daily-routine.md` links to it instead of duplicating it.

## Suggested modules
- `docs/daily-routine.md` (existing troubleshooting list)
- `services/refresh.py`
- `services/daily.py`
- `services/gmail_service.py` (`AuthRequired`)
- `services/tracking_health.py`
- `services/email_template_service.py`
- `main.py` (`guard_templates`)

## Implementation notes
- Run the failing scenario yourself where you can (for example run `python run.py preview` with no `credentials.json`) and copy the real output.
- Keep entries short. Link to the relevant guide (`docs/tracking-setup.md`, `docs/refresh-task.md`) rather than repeating it.

## Testing requirements
- Documentation only. Include in the PR a short list of the messages you checked and the file each one comes from.
- Optional bonus: a small test that reads `docs/TROUBLESHOOTING.md`, extracts the quoted messages and asserts each one occurs somewhere under `services/` or `main.py`.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
