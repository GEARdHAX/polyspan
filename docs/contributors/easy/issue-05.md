# Make `run.py validate` check templates, the tab mapping and tracking settings

**Difficulty:** Easy
**Labels:** `good first issue`, `difficulty: easy`, `enhancement`

## Prerequisites
Python, pytest fixtures (`tmp_path`, `monkeypatch`). No Google account needed.

## Problem
`validate_configs()` in `main.py` only checks four things: the sheet ID, the credentials file, the token file and the resume file. A missing template, a typo in `tab_mapping.json`, or an invalid tracking address is only discovered later, in the middle of a run.

## Context
Command-line tool. Independent. `validate` already runs without Google access (verified 2026-12-04).

## Expected outcome
`validate` also checks everything that can be checked without contacting Google, and lists every problem at once.

## Scope
- **In scope:** Extra offline checks in `validate_configs()` and their tests.
- **Out of scope:** Calls to Google APIs.

## Acceptance criteria
- [ ] Reports an error if `tab_mapping.json` is missing (point to `tab_mapping.example.json`) or has no tabs.
- [ ] For every tab in the mapping, checks that `<template>.txt` and `<template>_subject.txt` exist in `TEMPLATES_DIR`, and warns if one still contains the sample marker (`[Your `).
- [ ] Runs `services/tracking_settings.load_settings()` and reports its error message if tracking is enabled with an invalid base URL.
- [ ] Exit code is 1 if there is any error and 0 otherwise; warnings alone do not fail.

## Relevant modules
- `main.py` (`validate_configs`)
- `services/outreach_service.py` (`load_mapping`)
- `services/email_template_service.py` (`send_problems`, which already checks that every mapped template's body
  and subject exist and contain no sample text. Reuse it; do not write a second check.)
- `services/tracking_settings.py`

## Implementation notes
- Keep the function pure (return a list of errors and a list of warnings) so it is easy to test.
- Do not call the Google APIs from `validate`.

## Testing requirements
- Unit tests for each new check using temporary folders and a monkeypatched configuration.
- A test that a fully valid setup returns no errors.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
