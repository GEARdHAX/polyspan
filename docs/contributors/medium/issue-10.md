# Add a local do-not-contact list that every send honours

**Difficulty:** Medium
**Labels:** `difficulty: medium`, `enhancement`, `security`

## Prerequisites
Good understanding of `OutreachService.process_tab` and `_revalidate` (the last check before a send); pytest. No Google account needed.

## Problem
Suppression today comes from the sheet (`UNSUBSCRIBED`, `DO_NOT_TRACK`, `NO_RECIPIENT`, bounced, replied) and from the tracking database. There is no way to say "never email this address or this whole domain" once and have it apply to every tab and every future import.

## Context
Sending safety. Independent, but it changes `services/outreach_service.py`, the core of the engine: expect a careful review and keep every existing test green.

## Expected outcome
A plain-text file lists addresses and domains to never contact; the sender skips them everywhere.

## Scope
- **In scope:** A suppression file, its parser, a new skip outcome in planning and in the last-moment check, `daily` summary, tests.
- **Out of scope:** A user interface for editing the list; writing the file.

## Acceptance criteria
- [ ] A new setting `SUPPRESSION_FILE` (default `suppression.txt`, git-ignored) lists one address or `@domain` per line; blank lines and `#` comments are ignored; matching is case-insensitive.
- [ ] A matching recipient gets a new outcome (for example `SKIP_SUPPRESSED_LOCAL`) in `process_tab` and in the final re-check right before sending (`_revalidate`).
- [ ] `daily` shows the new reason in its plan summary.
- [ ] A missing file means an empty list; a malformed line is reported, not silently ignored.
- [ ] The file is never written by the program.

## Relevant modules
- `services/outreach_service.py` (`STATUS_OUTCOMES`, `BLOCKING`, `_scan_blocked`, `_revalidate`)
- `services/daily.py` (skip reasons)
- `config.py`
- `.gitignore`
- `docs/`

## Implementation notes
- The final per-recipient check in `_revalidate` is what protects against stale data; the new rule must be applied there too, not only when the plan is built.
- Keep the parsing in its own small function so it can be tested alone.

## Testing requirements
- Unit tests for parsing (address, domain, comments, case, junk line).
- Outreach tests proving a suppressed address is not emailed, in the preview, in a real send, and in the last-moment check.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
