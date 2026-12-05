# Split `main.py` into command modules without changing the command line

**Difficulty:** Hard
**Labels:** `difficulty: hard`, `refactor`, `developer-experience`

## Prerequisites
Experience with large refactors and `argparse`; you must keep every existing test green.

## Problem
`main.py` is close to 500 lines and is mostly one `if/elif` chain over the mode, with printing, argument handling and business flow mixed together. It is hard to test one command in isolation and hard for a contributor to find where a command lives; adding a command means editing the central function.

## Context
Refactor. Do it after task H1 (which edits `main.py:15`) and coordinate with anyone working on 03, 05, 07, 08, 09, 11 or 12, which also edit `main.py`. The 39 % coverage figure for `main.py` was measured on 2026-12-01; `main.py` now resolves its paths through `services/paths.py`, and that behaviour must be kept.

## Expected outcome
Each command lives in its own module and is registered in one place; `python run.py <mode> ...` behaves exactly as before.

## Scope
- **In scope:** A `commands/` package and registry; identical CLI behaviour; several small pull requests.
- **Out of scope:** New commands or changed output.

## Acceptance criteria
- [ ] A `commands/` package with one module per mode (or per group such as `track`), each exposing a `run(args)` function, and a small registry used by `main()`.
- [ ] The CLI is unchanged: same modes, options, output text and exit codes (compare the output of `python run.py --help` before and after).
- [ ] The safety checks stay where the safety tests expect them, or the tests are updated in the same PR with an explanation: `tests/test_dry_run_safety.py` patches `main.DRY_RUN`, `main.ENABLE_EMAIL_SENDING` and `main.build_outreach`.
- [ ] New modules have type hints; Ruff finds no new issues.
- [ ] Test coverage of `main.py` and the new modules is not lower than today (39% for `main.py`).

## Relevant modules
- `main.py`
- `run.py`
- `tests/test_dry_run_safety.py`
- `tests/test_refresh_and_send.py` (reads the source of `main.py`)

## Implementation notes
- Do this in several pull requests: first extract one simple command (for example `tabs`) and prove the pattern, then the rest.
- One existing test reads the text of `main.py` to check that the send path uses `send_campaign`; update it deliberately when code moves.

## Testing requirements
- Run the whole suite after every step; no test may be deleted to make it pass.
- Add a test per extracted command for its argument handling.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
