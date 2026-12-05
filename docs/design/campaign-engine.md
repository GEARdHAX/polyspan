# Dynamic campaign and template engine — implementation plan

Status: **proposal, awaiting approval of scope.** No code for this feature has been written. Facts below were
checked against the repository on 2026-12-01.

## 1. Where the code is today

The problem statement describes separate Python files per workflow. That is **not** how Polyspan works now:

- There is **one** sending engine, `OutreachService.process_tab` (`services/outreach_service.py`). No module is
  named after HR, CEO, speculative or follow-up outreach; a search of `services/`, `main.py` and `config.py` finds the
  category words only in help text and in one spot: `main.py` (`fix-headers`) looks up the tab whose template is
  literally `followup`.
- A "campaign type" today is one entry in `tab_mapping.json`: tab name → template file name → email-column header →
  attach-resume flag → optional `field_map`. Templates are text files in `TEMPLATES_DIR`.
- So the real gaps are different from the problem statement:

| Target | Today |
|---|---|
| Unlimited templates created in a UI, stored in the database | Text files you edit by hand; no UI; no database copy |
| Data sources: Google Sheets and CSV | Google Sheets only, one spreadsheet ID in `.env` |
| Pick spreadsheet and worksheet in the app | Tab names typed into `tab_mapping.json` |
| Column mapping with auto-match and a UI | Placeholder name must equal the header, or be mapped by hand in `field_map` |
| Campaign as a first-class object | `messages.campaign` is a plain text label; no campaign table |
| Configurable follow-up sequence | "Follow-up" is just another tab, written manually |
| Variable defaults / optional variables | `render_strict` rejects any blank value; no defaults |
| HTML templates with escaping | Plain-text templates; an HTML copy is generated only for tracking |
| Database migrations | None in the legacy sender (`CREATE TABLE IF NOT EXISTS`); framework now in `backend/` (task 1) |
| Replaceable provider interfaces | Concrete classes only; no abstract interfaces |
| Pause / cancel a run | A run is one synchronous command |
| Typed API/IPC for a UI, and the desktop UI | None; **no Electron code exists** |
| Progress and execution history | Events and messages exist; no per-campaign progress view |

## 2. Conflicts between the spec and the code (decisions needed)

1. **Layout.** The spec proposes `backend/{application,domain,integrations,infrastructure}`. The code is a flat
   `services/` package imported by `main.py` and 366 tests. Moving it would be a rewrite. **Proposal:** add the
   new layers as a new package `backend/` and wrap the existing, tested classes (Gmail, Sheets, tracking store, run lock)
   behind interfaces. `services/` keeps working untouched; code moves only when it is replaced and proven.
2. **Who decides "already contacted".** Today the sheet's `Merge status` cell is the first check and the database the
   second. A CSV source has no such cell, so for generic sources eligibility must come from the database
   (`CampaignRecipient.status`). Writing statuses back to a sheet becomes an **optional** feature of the Google Sheets
   source, not the engine.
3. **Duplicate-send keys.** Real keys are `tab|email` (and `tab|email|resendN`) and are `UNIQUE` in `messages.send_key`.
   Two keys for the same person and campaign would be a double send. New keys need a defined format
   (`c<campaign>|<email>|s<step>`) **and** legacy sends must keep blocking: each migrated campaign records the old
   key format so the old keys keep matching.
4. **Template syntax.** `{{name}}` already works and the four real templates use only letters, digits and `_` inside
   braces. A stricter grammar (`[A-Za-z_][A-Za-z0-9_]*`) is backward compatible and safer. Defaults and "optional"
   belong in `TemplateVariable` (per variable), **not** inline syntax, so template text stays exactly as written.
5. **OAuth scopes.** Today the app requests `gmail.send`, `gmail.readonly` and the full `spreadsheets` scope. "Select
   spreadsheet from a list" needs a Drive scope (sensitive) or the Google Picker. **Proposal:** the user pastes the
   spreadsheet URL, and the app asks only for `spreadsheets.readonly` unless "write status back" is turned on.
6. **Electron.** Nothing exists. The earlier project plan required the desktop architecture (process model, IPC
   contract, credential storage, packaging) to be reviewed before any desktop code. This feature's UI depends on that.
   The review is written ([desktop-architecture.md](desktop-architecture.md)) and awaits the maintainer's decisions.
7. **Existing history.** `messages` rows hold the only record of past sends. They must not be rewritten or deleted.

## 3. Proposed architecture (adapts the spec to the code)

```
backend/
  domain/          pure Python objects + validation (no Google, SQLite or UI imports)
  application/     use cases: templates, datasources, campaigns, preview, sending
  integrations/    datasources/{base,csv_source,google_sheets}.py   email/{base,gmail}.py
  infrastructure/  database (connection, migrations/), repositories/, workers/, logging
services/          unchanged legacy code, wrapped by the adapters above
```

- **Template engine** (`domain/template.py`): no `eval`/`exec`/expressions. Extract variables with one regex, substitute
  with a single regex pass (values are never re-scanned, so `{{x}}` inside a value cannot expand). HTML format escapes
  every substituted value with `html.escape`; subject and recipient reject CR/LF (header injection is already tested).
  Missing and null values: required → error, optional → default or empty, decided per variable.
- **Interfaces:** `DataSourceProvider` (`connect`, `get_resources`, `get_columns`, `fetch_records`) and `EmailProvider`
  (`send`, optional `find_replies`/`find_bounces`), as in the spec. Gmail and Sheets are the first implementations.
- **Execution:** a campaign run is a persisted job (`running / paused / cancelled / done`). The existing safety rules
  stay in force and are called by the engine: safety locks, refresh-before-send, reservation before send, `uncertain`
  never retried, last-moment re-check, suppression across campaigns. Dry-run builds messages and writes nothing.
- **Interface to a UI later:** typed operations (`templates.list`, `campaigns.start`, ...) over the NDJSON service in
  issue 18, with schema validation. Not part of the first slices.

## 4. Data model, adjusted to the existing database

Keep `meta`, `messages`, `links`, `events` as they are. Add (via migrations): `data_sources`, `data_source_resources`,
`templates`, `template_variables`, `campaigns`, `column_mappings`, `campaign_steps`, `contacts`, `campaign_recipients`,
`send_log`. Add **nullable** `campaign_id` and `step_id` columns to `messages` (existing rows stay valid). A
`send_log` row is an audit record; `messages` stays the idempotency/tracking record (no duplicate model).
OAuth secrets are never stored in these tables: a data source stores only a reference to the token file / OS keychain
entry. Indexes only for queries that exist: `campaign_recipients(campaign_id, status)`, `send_log(campaign_id,
created_at)`, `contacts(normalized_email)` unique.

## 5. Migration strategy and risks

| Risk | Mitigation |
|---|---|
| Losing or corrupting the only send history | versioned migrations in transactions; file backup before the first migration; additive changes only; refuse a newer schema |
| Double sending to people already contacted | legacy key format kept per migrated campaign; a test that every existing `messages.send_key` still blocks; dry-run comparison old vs new plan must match exactly |
| Behaviour change in the CLI | old commands untouched until the new path is verified; contract tests run both paths on the same fixtures |
| Moving real templates | an import command copies `TEMPLATES_DIR/*.txt` into database templates; originals are never deleted |
| Schema changes during a campaign | migrations run only at start-up, under the run lock |
| `row_no` semantics (sheet row) for non-sheet sources | `campaign_recipients` has no row number; legacy `messages.row_no` stays for old rows |

## 6. Reviewable tasks (each can be a PR)

**Progress:** tasks 1 and 2 are implemented (uncommitted); the rest are not started.

| # | Task | Depends on | Acceptance (summary) |
|---|---|---|---|
| 1 | Database migrations framework + new tables **(done)** | - | existing DB upgraded without data change; backup; idempotent; rollback on failure |
| 2 | Template rendering engine **(done)** | - | variables detected, strict grammar, defaults, escaping, Unicode, injection tests |
| 3 | Template CRUD service + repository | 1, 2 | create/update/duplicate/delete; variables synced from content |
| 4 | CSV provider | - | encoding/delimiter handling, header detection, row validation, preview |
| 5 | Google Sheets provider | - | spreadsheet by URL, worksheet list, columns, paging, rate-limit retry; mocked tests |
| 6 | Column mapping | 2, 4 or 5 | auto-match by normalised name, manual override, missing-required errors |
| 7 | Campaign configuration | 1, 3, 6 | draft/validate/save; dedupe and suppression summary |
| 8 | Campaign preview | 2, 6, 7 | personalised previews, missing variables, invalid/duplicate addresses; sends nothing |
| 9 | Campaign execution | 7, 8 | dry-run, locks, confirmation, reservation, pause/cancel, send log, no unsafe retry |
| 10 | Follow-up steps | 9 | per-step delay and condition; no recipient who replied or bounced is contacted |
| 11 | Legacy migration | 3, 7, 9 | four tab mappings become campaigns; plan parity with the old command; old keys block |
| 12 | Typed API/IPC contracts | 3, 7, 9, issue 18 | schema-validated operations listed in the spec |
| 13 | Electron UI (templates, sources, builder, details) | 12 + approved desktop architecture | screens in the spec; UI tests; no business logic in the renderer |
| 14 | Integration and regression tests | all | existing suite unchanged and green |

Tasks 1, 2, 4 and 5 are independent and can run in parallel.

## 7. Recommended first slice

**Tasks 1 and 2** (migrations and the template engine): foundational, independent of the UI, fully testable without
network access, and neither touches sending. Task 11 (parity with the existing behaviour) is the key safety gate and
should be designed in task 1 so no later task can bypass it.

## 8. Decisions needed from the maintainer

1. Approve the `backend/` package alongside `services/` (no move of existing code).
2. Spreadsheet selection by pasted URL (minimal scopes) vs. a Drive-based picker (extra sensitive scope).
3. Which slice to implement first (recommended: tasks 1 and 2).
4. When to review the desktop architecture (required before tasks 12–13).
5. Confirm that the interim default stays: sending disabled, tracking off, nothing is sent without explicit confirmation.
