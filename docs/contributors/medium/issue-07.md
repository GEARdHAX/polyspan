# Export `track report` to CSV

**Difficulty:** Medium
**Labels:** `difficulty: medium`, `enhancement`

## Prerequisites
Python's `csv` module, `argparse`, pytest. No Google account needed.

## Problem
`python run.py track report --by campaign|tab|day|recipient` prints a text table only (`services/reports.py`, `format_report`). Users who want to chart results or share them have to copy text out of the terminal.

## Context
Command-line reporting. Independent. Builds on `services/reports.py`, which is tested.

## Expected outcome
`track report ... --csv PATH` writes the same table to a CSV file.

## Scope
- **In scope:** `--csv PATH` (and `--force`) for `track report`, a `to_csv_rows` helper, tests.
- **Out of scope:** Other export formats or changes to the printed table.

## Acceptance criteria
- [ ] `--csv PATH` writes a header row and one row per group with the same columns and the same numbers as the printed table.
- [ ] The command refuses to overwrite an existing file unless `--force` is given.
- [ ] Rates that cannot be computed (division by zero) are written as an empty cell, not `nan` or an exception.
- [ ] Values that start with `=`, `+`, `-` or `@` are escaped so spreadsheet programs do not run them as formulas.
- [ ] The printed table is unchanged when `--csv` is not used.

## Relevant modules
- `services/reports.py`
- `main.py` (`handle_track`)
- `docs/daily-routine.md`

## Implementation notes
- `build_report` returns the table data; `format_report` only formats it. Add a `to_csv_rows` function next to `format_report` and test it directly.
- Use the `csv` module with `newline=''`.

## Testing requirements
- Unit tests for `to_csv_rows` (normal, empty group, formula-like value).
- A CLI-level test with a temporary database and output path, including the refuse-to-overwrite case.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
