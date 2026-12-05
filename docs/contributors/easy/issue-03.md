# Make `run.py report` print a real summary instead of a placeholder

**Difficulty:** Easy
**Labels:** `good first issue`, `difficulty: easy`, `enhancement`, `bug`

## Prerequisites
Basic Python, `argparse` and pytest. Some SQLite knowledge helps. No Google account needed.

## Problem
`python run.py report` is listed in the help but prints the hard-coded text `Outreach Report: 0 sent, 0 pending.` whatever the data says (`main.py`, the `report` branch). Meanwhile `python run.py track report` already builds a proper table from the local tracking database (`services/reports.py`).

## Context
Command-line tool. `report` is the only command that still prints a placeholder. Independent.

## Expected outcome
`report` prints totals for sent, opened, replied and bounced messages read from the tracking database, and says so clearly when the database is empty.

## Scope
- **In scope:** The `report` branch in `main.py`, reusing `services/reports.py`; README table.
- **Out of scope:** New report formats (see task 07) or new statistics.

## Acceptance criteria
- [ ] `report` calls `build_report` / `format_report` from `services/reports.py`; no new counting logic is duplicated.
- [ ] With an empty database it prints zeros and a one-line hint, and exits 0.
- [ ] It never contacts Gmail or Google Sheets and never writes anything.
- [ ] The README command table no longer says `report` is a placeholder.

## Relevant modules
- `main.py`
- `services/reports.py`
- `services/tracking_store.py`
- `README.md`

## Implementation notes
- Look at how `handle_track` implements `track report` and reuse it.
- Keep the output readable in a narrow terminal.

## Testing requirements
- Add tests that run the command with a temporary database containing a few messages and events and assert the printed totals.
- Add a test for the empty-database case.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
