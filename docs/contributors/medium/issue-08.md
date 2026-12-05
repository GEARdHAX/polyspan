# Add an offline template preview (`render` command)

**Difficulty:** Medium
**Labels:** `difficulty: medium`, `enhancement`

## Prerequisites
Python and `argparse`; read `services/email_template_service.py` first. No Google account needed.

## Problem
Seeing what a template looks like today needs Google credentials and a spreadsheet (`preview --full`). Contributors and new users without credentials cannot check a template or the placeholder rules, and template authors cannot iterate quickly.

## Context
Command-line tool. Independent. Note: the untested draft `backend/application/templates.py` has its own preview for database templates; this task is about the existing text-file templates and must not depend on the draft.

## Expected outcome
`python run.py render --template founder --data row.json` prints the rendered subject and body using the template from `TEMPLATES_DIR`, with no network access.

## Scope
- **In scope:** A new `render` command for text-file templates, offline, with tests.
- **Out of scope:** Database templates and the desktop app.

## Acceptance criteria
- [ ] `--data` accepts a JSON object (and, optionally, a CSV file with one row) mapping placeholder names to values.
- [ ] Uses the same strict renderer as real sends (`EmailTemplateService.render_strict`), so a blank or missing value is reported exactly as a real run would skip the row.
- [ ] Lists missing placeholders and exits non-zero when any are missing.
- [ ] Makes no network calls, needs no credentials, and cannot send (it must not build a Gmail service).
- [ ] `--examples` renders the sample templates in `templates/examples/`.

## Relevant modules
- `main.py`
- `services/email_template_service.py`
- `templates/examples/`
- `docs/daily-routine.md`

## Implementation notes
- Do not import `GmailService` on this code path; the command should work on a machine with no Google libraries configured.
- Keep the rendering code in the service so the new command is a thin wrapper.

## Testing requirements
- Tests for a complete row, a row with a blank value, a row containing `{{...}}` text inside a value (rejected by `render_strict`), and a missing template.
- A test that asserts `build_outreach` is never called by this command.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
