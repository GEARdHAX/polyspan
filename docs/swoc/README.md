# Polyspan starter issues (SWoC drafts)

These are **drafts** of 18 well-scoped issues for contributors. Maintainers publish them on GitHub by copying
each file into a new issue and applying the labels shown inside it. Nothing here has been published yet.

## About the project

Polyspan sends personalised outreach email from a Google Sheet through your own Gmail account and keeps the sheet
up to date with sent, opened, replied and bounced statuses. Start with the [README](../../README.md) and
[docs/ARCHITECTURE.md](../ARCHITECTURE.md). You do **not** need Google credentials to contribute: the tests use
fake services and cannot send email.

## How to participate

1. Pick an issue that matches your experience (see difficulty below) and comment that you would like to work on it.
2. Wait until a maintainer assigns it to you.
3. Fork, create a branch (`feat/<issue>-short-name`), implement, add tests, run `python -m pytest`.
4. Open a pull request using the template and reference the issue.

Full instructions: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Difficulty

| Level | Label | What to expect |
|---|---|---|
| Easy | `SWoC-Easy`, `good first issue` | One or two files, a clear checklist, no design decisions. Good for a first contribution. |
| Medium | `SWoC-Medium` | A new command or behaviour touching several modules; you make small design choices and write several tests. |
| Hard | `SWoC-Hard` | Cross-cutting or risky work (data safety, performance, refactors, architecture). Discuss your plan in the issue before coding. |

## Issue index

| # | Difficulty | Title | Category |
|---|---|---|---|
| 01 | Easy | [Write a central troubleshooting guide for the most common errors](easy/issue-01.md) | documentation |
| 02 | Easy | [Add unit tests for the Google Sheets helper methods](easy/issue-02.md) | testing |
| 03 | Easy | [Make `run.py report` print a real summary instead of a placeholder](easy/issue-03.md) | enhancement, bug |
| 04 | Easy | [Clean up the Ruff findings that are not line length](easy/issue-04.md) | refactor, testing |
| 05 | Easy | [Make `run.py validate` check templates, the tab mapping and tracking settings](easy/issue-05.md) | enhancement |
| 06 | Easy | [Rotate `logs/execution.log` and stop logging full recipient addresses](easy/issue-06.md) | security, enhancement |
| 07 | Medium | [Export `track report` to CSV](medium/issue-07.md) | enhancement |
| 08 | Medium | [Add an offline template preview (`render` command)](medium/issue-08.md) | enhancement |
| 09 | Medium | [Import recipients from a CSV file into a tab (`import-csv`)](medium/issue-09.md) | enhancement |
| 10 | Medium | [Add a local do-not-contact list that every send honours](medium/issue-10.md) | enhancement, security |
| 11 | Medium | [Add a `followups` report: who has not answered after N days](medium/issue-11.md) | enhancement |
| 12 | Medium | [Add a sending window (only send during chosen hours)](medium/issue-12.md) | enhancement, reliability |
| 13 | Medium | [Add GitHub Actions CI and make the test suite pass on Linux and Windows](medium/issue-13.md) | testing, developer-experience |
| 14 | Hard | [Introduce versioned SQLite migrations for the tracking database](hard/issue-14.md) | enhancement, reliability |
| 15 | Hard | [Use Gmail batch requests for the full reply and bounce scan](hard/issue-15.md) | performance |
| 16 | Hard | [Split `main.py` into command modules without changing the command line](hard/issue-16.md) | refactor, developer-experience |
| 17 | Hard | [Support several Gmail accounts through named profiles](hard/issue-17.md) | enhancement |
| 18 | Hard | [Add a read-only JSON-lines status service (groundwork for a desktop interface)](hard/issue-18.md) | enhancement, architecture |

## AI contribution policy

AI tools are allowed, but you are personally responsible for every line you submit. Read, understand and test
all AI-assisted changes, and remove fabricated references, invented contact details and noise. Unreviewed AI
output will not be accepted. See the policy in [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Testing requirements

- Every change comes with tests; a bug fix needs a test that fails without the fix.
- `python -m pytest` passes in full before you open the pull request.
- Tests must use fakes: never send real email, call real Google APIs or use real recipients.
- Changes near sending, duplicate prevention or the tracking database get extra review.

## Labels to create

`good first issue`, `SWoC-Easy`, `SWoC-Medium`, `SWoC-Hard`, `bug`, `enhancement`, `documentation`, `security`,
`performance`, `testing`. (The files also use `refactor`, `reliability`, `architecture` and `developer-experience`
as secondary labels; create them or drop them when publishing.)
