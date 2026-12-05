# MVP hand-off: what is done and what contributors should do next

Status on 2026-12-04. The maintainer stopped the MVP build partway through on purpose. The rest is left to contributors,
in the order below. Design references: [design/desktop-architecture.md](design/desktop-architecture.md) (process
model, IPC, safety) and [design/campaign-engine.md](design/campaign-engine.md) (data model, tasks).

## 1. Done and tested

| Area | What exists | Tests |
|---|---|---|
| Database migrations | `backend/infrastructure/` (versioned SQL, backup before upgrade, refuses newer/edited history). Migration 3 adds a `jobs` table and `send_log.job_id`. `python run.py db status\|migrate` | `tests/test_backend_migrations.py` |
| Template engine | `backend/domain/` (strict `{{ name }}` placeholders, defaults, escaping, legacy-compatible output) | `tests/test_backend_template_engine.py` |
| Data folder (`POLYSPAN_HOME`) | `services/paths.py`. Every file Polyspan writes (env file, credentials, token, templates, `tab_mapping.json`, `data/`, `logs/`, run lock) resolves against one home folder, never the working directory. Unset = the project folder, as before. The logger no longer creates `logs/` at import. | `tests/test_paths_home.py` |

Full suite: **499 passed, 0 failed**. The existing CLI and the existing sending engine (`services/outreach_service.py`)
are unchanged. The only edits to `services/` are path resolution.

**One behaviour change to know about:** a relative path in a setting (for example `TRACKING_DB_PATH=data/tracking.db`)
used to be relative to the folder you ran the command from. It is now relative to the Polyspan home. Running from
the project folder behaves exactly as before.

## 2. Written but NOT tested (needs tests before anything builds on it)

None of these modules has automated tests. Treat them as a draft to be reviewed. On 2026-12-04 the maintainer's side
ran them once by hand in a throwaway demo home (simulated Google, nothing could be sent): a template and a campaign
were saved; a dry run planned 3 ready rows and skipped 1 already-sent, 1 invalid-address and 1 missing-field row;
sending was refused with the safety locks closed and with a wrong confirmation count; with the locks open (in memory
only) 3 messages went to the demo outbox with `tab|email` keys and a `campaign_id`; a second dry run found nothing
ready. One problem was seen: in a demo home `app_status` reports "Google OAuth client found" and "Signed in", which is
misleading (task H6). The job worker path was **not** exercised. A single manual run is not a test.

| Module | Purpose |
|---|---|
| `backend/application/context.py` | Reads settings **fresh** on every call, so a safety lock closed while the app is open is respected. |
| `backend/application/templates.py` | Templates in SQLite: list, get, save (validated), delete (refused if used), preview, import `<name>.txt` + `<name>_subject.txt` (never overwrites). |
| `backend/application/campaigns.py` | Campaign = worksheet + template + column mapping. Compiles to the same `cfg` and template interface the CLI uses, so `OutreachService` runs unchanged and keys stay `tab\|email`. |
| `backend/application/runner.py` | Dry run (plan with a token; sheet writes suppressed). Send: locks check, plan token check, run lock, refresh-before-send, the plan re-checked under the lock, send limited to the confirmed count, cooperative cancel between emails. |
| `backend/application/history.py` | Records send runs into `contacts`, `campaign_recipients` and `send_log`; links `messages.campaign_id`; masked log tail. |
| `backend/application/setup.py` | Start-up status, prepare database, import Google OAuth client, sign-in, inspect sheet, explicit import of an old installation (never copies `.env`, never overwrites or deletes). |
| `backend/integrations/google.py`, `demo_google.py` | Real Google clients, or a simulated sheet + Gmail for "demo homes" (marker `.polyspan-demo`) that can only write to a local outbox and only accepts `example.*` addresses. |
| `backend/jobs/store.py`, `worker.py` | Job rows (one job at a time) and the worker process (`python -m backend.jobs.worker <id>`) with a per-job OS lock for liveness. |

## 3. Not started

- Job **manager** (spawns workers, polls progress, marks dead workers `interrupted`, shutdown).
- `contracts/` message schemas and validators (Python + JavaScript).
- The JSON Lines **sidecar** (`backend/ipc/`, with stdout reserved for the protocol).
- The **Electron + React** desktop app (`desktop/`).
- `python -m backend.demo create <folder>`. The docstrings mention it, but it does not exist yet.
- Packaging (PyInstaller, installer, signing). Out of MVP scope.

## 4. What I want from contributors, in order

*Scope note (2026-12-04): H1 was widened to include the two Ruff findings introduced by the latest changes, found while verifying the documentation.*

Full specifications (problem, context, prerequisites, scope, acceptance criteria, modules, tests) are in
[contributors/application-tasks.md](contributors/application-tasks.md); the table below is the summary.
Each item should become one issue and one pull request. Rules for all
of them: no real email in tests (use fakes or a demo home); the existing suite stays green; never change the
`DRY_RUN` / `ENABLE_EMAIL_SENDING` defaults; don't change `services/outreach_service.py` behaviour.

| # | Task | Level | Acceptance |
|---|---|---|---|
| H1 | Fix the 9 lines over 120 characters in `backend/`, and the 2 findings added by the latest changes (E402 at `main.py:15`, E501 at `tests/test_backend_migrations.py:229`) | Easy | `ruff check backend` clean; total Ruff findings back to the legacy baseline |
| H2 | Tests for `templates.py` | Easy/Medium | save/validate/rename clash/delete-in-use refused/import skips existing and never edits files/preview missing values |
| H3 | Tests for `campaigns.py` | Medium | URL parsing (valid, invalid, bare id), validation errors, auto-map, `engine_config` produces the `tab_mapping.json` shape, delete refused with history |
| H4 | `python -m backend.demo create <folder>` + tests for `demo_google.py` | Medium | creates marker + fictional sheet; demo Gmail refuses non-`example.*` addresses; ranges read/write correctly |
| H5 | End-to-end tests for `runner.py` in a demo home | Hard | dry run writes nothing to the sheet; send refused with locks closed, with an expired/foreign/changed plan, with a wrong confirm count, and while the run lock is held; send uses `tab\|email` keys; an earlier CLI send to the same tab+address is never repeated; cancel stops before the next email; `uncertain` is never retried |
| H6 | Tests for `history.py` and `setup.py` | Medium | `sent`/`uncertain` not downgraded by a later skip; import never overwrites, never copies `.env`, sets aside only an EMPTY database; client file validation; status never returns secrets; status in a demo home says "demo" instead of claiming a real client and sign-in |
| H7 | Job manager + worker tests | Hard | one job at a time; worker crash → `failed`; dead worker after restart → `interrupted`; cancel of a send is cooperative; sign-in/inspect/plan can be stopped |
| H8 | `contracts/protocol.json` + validators in Python and JS with shared fixtures | Medium | both validators agree on every fixture; unknown fields rejected |
| H9 | JSON Lines sidecar (extends starter issue 18) | Hard | as in `desktop-architecture.md` §3.3 and §4: stdout guard tested with a printing legacy path; malformed/oversized lines answered with errors; time limits; exits on stdin EOF |
| H10 | Electron shell (read-only screens first: status, templates, campaigns, history) | Hard | `contextIsolation`, `sandbox`, no `nodeIntegration`, strict CSP, allowlisted IPC validated in main; restarts a crashed sidecar; a smoke test that talks to Python |
| H11 | Electron write screens: template editor, campaign builder, dry run, send with typed confirmation, progress, results | Hard | business rules stay in Python; sending only with a plan token |
| H12 | Scheduled-task scripts accept `-PolyspanHome` | Easy | the task runs with `POLYSPAN_HOME` set; still plan-only unless `-Install` |
| H13 | Docs: README desktop section with screenshots (from a demo home), ARCHITECTURE update for `POLYSPAN_HOME` | Easy | every command shown works on a fresh clone |

The existing 18 starter issues, now in `docs/contributors/`, remain valid. Issue 14 (keychain token storage) is **not** required by
the MVP: the token file lives in the home folder, which the scheduled refresh can read.

## 5. Known risks to review

- `runner.send_campaign` re-implements the orchestration of `services/refresh.send_campaign` (lock → tracking guard →
  refresh → send) with an extra plan check. A reviewer should compare the two line by line.
- Duplicate keys are `tab|email` regardless of spreadsheet: two spreadsheets with a tab of the same name share keys.
  That is conservative (it may skip someone; it never double-sends), but it is worth documenting in the UI.
- Using the CLI in one folder and the app in another means two databases. After importing, use one home only.
