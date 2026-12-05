# Contributor tasks

These are well-scoped tasks for anyone who wants to contribute to Polyspan, at every experience level. Every task
has a difficulty, prerequisites, a problem, context, an expected outcome, a scope (in and out), acceptance criteria,
the relevant modules and testing requirements.

**New here? Start with** [GOOD_FIRST_ISSUES.md](GOOD_FIRST_ISSUES.md), a curated list of 10 tasks by level.

**Which tasks can be picked up now, which are blocked and in what order:** [CONTRIBUTOR_READINESS.md](CONTRIBUTOR_READINESS.md).

**These are drafts.** They have not been published as GitHub issues yet. Until they are, open a discussion or an
issue that quotes the task you want to work on, and wait to be assigned.

Before you pick a task, read:

- [README](../../README.md): what works today and what does not.
- [CONTRIBUTING.md](../../CONTRIBUTING.md): set-up, workflow, tests and the policy on AI-assisted contributions.
- [docs/IMPLEMENTATION_STATUS.md](../IMPLEMENTATION_STATUS.md): the current status.
- [docs/CONTRIBUTOR_HANDOFF.md](../CONTRIBUTOR_HANDOFF.md): the detailed hand-off for the application draft.

You do **not** need Google credentials for most tasks. The tests use fake services and cannot send email.

## Difficulty levels

| Level | Label | What to expect |
|---|---|---|
| Beginner | `good first issue`, `difficulty: easy` | One or two files, a clear checklist, no design decisions. |
| Intermediate | `difficulty: medium` | A new command or behaviour across several modules. You make small design choices and write several tests. |
| Experienced | `difficulty: hard` | Cross-cutting or risky work (data safety, performance, refactors, architecture). Post your plan in the issue before you write code. |

## A. Tasks for the existing command-line tool (01-18)

| # | Level | Task | Prerequisites (short) | Category |
|---|---|---|---|---|
| 01 | Beginner | [Write a central troubleshooting guide for the most common errors](easy/issue-01.md) | reading Python | documentation |
| 02 | Beginner | [Add unit tests for the Google Sheets helper methods](easy/issue-02.md) | pytest | testing |
| 03 | Beginner | [Make `run.py report` print a real summary instead of a placeholder](easy/issue-03.md) | argparse, pytest | enhancement, bug |
| 04 | Beginner | [Clean up the Ruff findings that are not line length](easy/issue-04.md) | Ruff | refactor |
| 05 | Beginner | [Make `run.py validate` check templates, the tab mapping and tracking settings](easy/issue-05.md) | pytest fixtures | enhancement |
| 06 | Beginner | [Rotate `logs/execution.log` and stop logging full recipient addresses](easy/issue-06.md) | logging, caplog | security |
| 07 | Intermediate | [Export `track report` to CSV](medium/issue-07.md) | csv, argparse | enhancement |
| 08 | Intermediate | [Add an offline template preview (`render` command)](medium/issue-08.md) | templates service | enhancement |
| 09 | Intermediate | [Import recipients from a CSV file into a tab (`import-csv`)](medium/issue-09.md) | Sheets API (faked) | enhancement |
| 10 | Intermediate | [Add a local do-not-contact list that every send honours](medium/issue-10.md) | sending flow | enhancement, security |
| 11 | Intermediate | [Add a `followups` report: who has not answered after N days](medium/issue-11.md) | SQLite, datetime | enhancement |
| 12 | Intermediate | [Add a sending window (only send during chosen hours)](medium/issue-12.md) | zoneinfo | enhancement, reliability |
| 13 | Intermediate | [Add GitHub Actions CI and make the test suite pass on Linux and Windows](medium/issue-13.md) | GitHub Actions | testing |
| 14 | Experienced | [Store the Google sign-in token in the operating system keychain](hard/issue-14.md) | OAuth, keyring | security (not needed for the MVP) |
| 15 | Experienced | [Use Gmail batch requests for the full reply and bounce scan](hard/issue-15.md) | Gmail API batching | performance |
| 16 | Experienced | [Split `main.py` into command modules without changing the command line](hard/issue-16.md) | large refactors | refactor |
| 17 | Experienced | [Support several Gmail accounts through named profiles](hard/issue-17.md) | `POLYSPAN_HOME` | enhancement |
| 18 | Experienced | [Add a read-only JSON-lines status service](hard/issue-18.md) | stdin/stdout, JSON | architecture |

## B. Tasks for the application draft and the desktop app (H1-H13)

These tasks finish the campaign and desktop work. The code in `backend/application/`, `backend/integrations/` and
`backend/jobs/` is a **draft with no automated tests** (it was run once by hand in a demo folder, see
[CONTRIBUTOR_HANDOFF.md](../CONTRIBUTOR_HANDOFF.md)). Do not build on it before H2-H6 give it tests.
Full specifications: [application-tasks.md](application-tasks.md).

| # | Level | Task | Prerequisites | Relevant modules | Depends on |
|---|---|---|---|---|---|
| H1 | Beginner | Fix the line-length findings in `backend/` plus the two new findings (`main.py:15`, `tests/test_backend_migrations.py:229`) | Ruff | `backend/`, `main.py`, one test | - |
| H2 | Beginner/Intermediate | Tests for database-stored templates | pytest, SQLite | `backend/application/templates.py` | - |
| H3 | Intermediate | Tests for campaigns | pytest, SQLite | `backend/application/campaigns.py` | - |
| H4 | Intermediate | `python -m backend.demo create <folder>` + tests for the simulated Google | pytest | `backend/integrations/demo_google.py` (new `backend/demo.py`) | - |
| H5 | Experienced | End-to-end send-safety tests in a demo folder (**highest priority**) | sending engine, run lock | `backend/application/runner.py`, `services/outreach_service.py` | H4 |
| H6 | Intermediate | Tests for history and setup | pytest | `backend/application/history.py`, `setup.py` | - |
| H7 | Experienced | Task manager + worker tests | subprocesses, SQLite | `backend/jobs/` | H2-H6 |
| H8 | Intermediate | Message schemas with Python and JavaScript validators | JSON Schema | new `contracts/` | - |
| H9 | Experienced | JSON Lines sidecar (extends issue 18) | stdin/stdout, threads | new `backend/ipc/` | 18, H7, H8 |
| H10 | Experienced | Electron shell, read-only screens | Electron, React | new `desktop/` | H9 |
| H11 | Experienced | Electron editing and sending screens | Electron, React | `desktop/` | H10, H5 |
| H12 | Beginner | Scheduled-task scripts accept `-PolyspanHome` | PowerShell | `scripts/*.ps1` | - |
| H13 | Beginner | README desktop section and ARCHITECTURE update | writing | `README.md`, `docs/ARCHITECTURE.md` | H4; H10 for screenshots |

Overlaps to be aware of: H9 continues issue 18. H12 and issue 17 both change the scheduled-task scripts, so do them
one after the other, not at the same time.

## Rules for every task

- Every change comes with tests. A bug fix needs a test that fails without the fix.
- `python -m pytest` passes in full before you open the pull request.
- Tests use fakes: never send real email, never call real Google APIs, never use real recipients.
- Changes near sending, duplicate prevention or the tracking database get extra review.
- AI tools are allowed, but you are responsible for every line you submit (see [CONTRIBUTING.md](../../CONTRIBUTING.md)).

## Labels to create when publishing

`good first issue`, `difficulty: easy`, `difficulty: medium`, `difficulty: hard`, `bug`, `enhancement`,
`documentation`, `security`, `performance`, `testing`, `refactor`, `reliability`, `architecture`,
`developer-experience`.
