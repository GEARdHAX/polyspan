# Support several Gmail accounts through named profiles

**Difficulty:** Hard
**Labels:** `difficulty: hard`, `enhancement`

## Prerequisites
`services/paths.py` (`POLYSPAN_HOME`), the tracking database, the run lock and `scripts/*.ps1`. Discuss the design first.

## Problem
Everything assumes one Google account: one `token.json`, one tracking database (`data/tracking.db`), one lock file, one templates folder. People who send from more than one address have to keep separate copies of the project, and mixing databases would break duplicate protection.

## Context
Builds on `POLYSPAN_HOME` (`services/paths.py`). Coordinate with task H12, which also changes the scheduled-task scripts.

## Expected outcome
`--profile NAME` (or `POLYSPAN_PROFILE`) selects a self-contained set of files, so each account is fully separate.

## Scope
- **In scope:** `--profile` / `POLYSPAN_PROFILE` selecting separate files; per-profile scripts; docs; tests.
- **Out of scope:** Sharing data between profiles; any user interface.

## Acceptance criteria
- [ ] A profile has its own env file, token, tracking database, run-lock file, templates folder and log files, under a clear naming rule (for example `profiles/<name>/`); no profile means today's behaviour exactly.
- [ ] Two profiles can never share a database or lock by accident; mixing them is detected and refused.
- [ ] Safety locks (`DRY_RUN`, `ENABLE_EMAIL_SENDING`) are evaluated per profile and the active profile name is printed at the start of `daily`, `send` and `resend`.
- [ ] A new profile can be created with a documented command or copy step; the docs explain the layout.
- [ ] Scheduled-task scripts accept a profile name and use it in the task name.

## Relevant modules
- `services/envfile.py`
- `config.py`
- `services/tracking_settings.py` (`db_path`)
- `main.py` (`LOCK_PATH`, `REFRESH_LOG`, `DAILY_LOG`)
- `services/logger.py`
- `scripts/*.ps1`
- `docs/`

## Implementation notes
- File locations are now gathered under one home folder by `services/paths.py` (`POLYSPAN_HOME`). A profile can most likely be one home folder per account: build on that instead of adding a second mechanism.
- Think about what must NOT be shared: the duplicate guard `logs/tracking.json` is per-installation.

## Testing requirements
- Tests proving that two profiles use different files and that sending as profile A never writes to profile B's database.
- A test that the default (no profile) paths are unchanged.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
