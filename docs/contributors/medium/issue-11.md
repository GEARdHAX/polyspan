# Add a `followups` report: who has not answered after N days

**Difficulty:** Medium
**Labels:** `difficulty: medium`, `enhancement`

## Prerequisites
`TrackingStore` and its SQLite tables, `datetime`. No Google account needed.

## Problem
Follow-ups are manual: the user has to work out from the sheet who was emailed a week ago and has neither replied nor bounced. The local database already knows (`sent_at`, reply and bounce counts per message in `TrackingStore.message_rows`), but nothing reports it.

## Context
Command-line reporting. Independent; read-only.

## Expected outcome
`python run.py followups --days 7` lists recipients who were sent a message at least 7 days ago and have no reply and no permanent bounce.

## Scope
- **In scope:** A read-only `followups` command and its tests.
- **Out of scope:** Sending follow-ups automatically.

## Acceptance criteria
- [ ] Read-only: no Gmail or Sheets access and nothing written.
- [ ] Output columns: tab, row, recipient, days since sent, opened (yes/no). Sorted oldest first; `--tab` filters by tab.
- [ ] A recipient who already has a message in another tab (for example the Follow-up tab) is marked, not listed twice.
- [ ] Excludes addresses with a reply or permanent bounce anywhere (`blocked_reason`).
- [ ] `--days` must be a positive integer; clear error otherwise.

## Relevant modules
- `services/tracking_store.py` (`message_rows`, `blocked_reason`)
- `services/reports.py`
- `main.py`

## Implementation notes
- Compare timestamps with the store's clock function so tests can control time.
- Remember `sent_at` can be empty for old records; decide and document how those are treated.

## Testing requirements
- Tests with a store and a fake clock: sent 3 and 10 days ago, replied, bounced, opened, sent in two tabs, missing `sent_at`.
- A CLI test for the argument error.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
