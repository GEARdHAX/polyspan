# Polyspan — Architecture (as implemented)

Last verified against the code: 2026-12-01. Items that are not implemented are listed explicitly in
[Not implemented](#not-implemented).

> **Changes since 2026-12-01 (not yet worked into the sections below, task H13):**
> - Every file location is resolved against the Polyspan home (`POLYSPAN_HOME`, default: the project folder), not the
>   working directory: see `services/paths.py`. Paths such as `data/tracking.db` and `logs/` below are relative to it.
> - A versioned migration system exists (`backend/infrastructure/`, `python run.py db status|migrate`), so section 7's
>   "there is no migration system" is outdated. The legacy sender still does not run the migrations itself.
> - An untested draft of a campaign layer exists in `backend/application/`, `backend/integrations/` and `backend/jobs/`.
>   See [CONTRIBUTOR_HANDOFF.md](CONTRIBUTOR_HANDOFF.md).

## Repository layout

The repository holds one product with independently built applications. Nothing below was moved: the Python paths
are the same as before the website was added.

```text
polyspan/
├── run.py, main.py, config.py   command-line entry points and settings (Python 3.13)
├── services/                    the working engine (sections 1-9 below)
├── backend/                     migrations and template engine (tested) + application draft (untested)
├── tests/                       pytest suite for the Python code
├── scripts/                     Windows scheduled-task installers
├── apps/
│   └── web/                     project website: Next.js static export (Node.js only)
├── docs/                        authoritative documentation
└── assets/                      the logo (brand.png); personal files such as a resume stay git-ignored
```

- **Python tool:** installed with `pip install -r requirements-dev.txt`, tested with `python -m pytest`. It does not
  need Node.js.
- **Website (`apps/web`):** installed with `npm ci`, checked with `npm run check`, built to static files in
  `apps/web/out/`. It does not need Python, has no server code, and never talks to the Python tool or to Google. It
  is checked by `.github/workflows/web.yml`, which runs only when website files change. Details:
  [apps/web/README.md](../apps/web/README.md).
- **Desktop app:** not started. The proposal is in [design/desktop-architecture.md](design/desktop-architecture.md);
  it would become `apps/desktop/` when code exists.
- There is no root `package.json` and no workspace tool: with one JavaScript application there is nothing to
  coordinate.

## 1. Overview

Polyspan is a single-process Python 3 command-line application (about 3,800 lines of non-test
Python in `main.py`, `config.py` and `services/`). It reads recipients from one Google
Spreadsheet (four tabs), sends plain-text emails through the Gmail API using exact text templates,
and records every send, open, click, reply and bounce in a local SQLite database. It writes a
status (`Merge status`) back into the spreadsheet.

```mermaid
flowchart LR
    CLI["run.py → main.py<br/>(argparse modes)"] --> OUT[OutreachService<br/>render + send]
    CLI --> DAILY[daily.py<br/>master routine]
    CLI --> REFRESH[refresh.py<br/>ingest + sync]
    DAILY --> REFRESH
    DAILY --> OUT
    OUT --> TPL[EmailTemplateService<br/>templates/*.txt]
    OUT --> GM[GmailService<br/>Gmail API]
    OUT --> SH[GoogleSheetsService<br/>Sheets API]
    OUT --> STORE[(TrackingStore<br/>SQLite data/tracking.db)]
    OUT --> DUP[DuplicatePreventionService<br/>logs/tracking.json]
    REFRESH --> ING[event_ingest.py<br/>replies + bounces]
    ING --> GM
    ING --> STORE
    REFRESH --> SYNC[status_sync.py<br/>SheetStatusWriter]
    SYNC --> STORE
    SYNC --> SH
    LOCK[run_lock.py<br/>data/polyspan.lock] -. guards .- OUT
    LOCK -. guards .- REFRESH
    TRK[tracking_server.py<br/>HTTP :8787] --> STORE
    TASKS[Windows Task Scheduler<br/>scripts/*.ps1] --> CLI
    TASKS --> TRK
    NET["HTTPS tunnel or host<br/>(optional, your choice)"] --> TRK
```

## 2. Startup and commands

- Entry point: `run.py` adds the repo to `sys.path` and calls `main.main()`.
- `main.py` builds an `argparse` parser. Modes (the `choices` list): `preview`, `send`, `report`,
  `validate`, `tabs`, `fix-headers`, `replies`, `bounces`, `track`, `colors`, `refresh`, `daily`,
  `resend`, `clear-bounced`.
- `track` has sub-commands: `init`, `serve`, `ingest`, `sync`, `report`, `uncertain`, `resolve`,
  `test-email`.
- `report` is a **stub**: it prints a hard-coded `Outreach Report: 0 sent, 0 pending.` (`main.py`).
- `daily.cmd` is a Windows wrapper around `python run.py daily --send`.

## 3. Configuration

- `config.py` calls `python-dotenv` `load_dotenv()` and reads environment variables. Safe defaults:
  `DRY_RUN=true`, `ENABLE_EMAIL_SENDING=false`. `services/envfile.py` picks the env file: `.env` by default,
  or the file named by `POLYSPAN_ENV_FILE` (for example `.env.dev`).
- Tracking settings are read in `services/tracking_settings.py` (`TRACKING_ENABLED`, `TRACKING_CLICKS`,
  `TRACKING_BASE_URL`, port, rate limit, open-delay threshold).
- Your own templates are read from `TEMPLATES_DIR` (default `templates/`, git-ignored). Real sends refuse to
  start while a template still contains sample text such as `[Your Name]` (`main.guard_templates`).
- Tab behaviour is configured in `tab_mapping.json` (template per tab, email header, attach-resume flag,
  optional field map). `tab_mapping.example.json` is the tracked example.

## 4. Gmail authentication

`services/gmail_service.py`: OAuth "installed app" flow. The OAuth client stays in `credentials.json`.
`services/token_store.py` uses Windows Credential Manager for the refresh token, client ID, scopes and account.
The resolved token path identifies the credential without reading a file. Scopes are `SCOPES` (send + Sheets) or `SCOPES_WITH_READ`
(adds Gmail read-only, needed for replies and bounces). With `interactive=False` (scheduled jobs) a
missing or expired token raises `AuthRequired` instead of opening a browser. The Sheets client reuses the
same credentials object.

## 5. Sending workflow

1. `OutreachService.process_all()` lists tabs, reads every mapped tab, and scans which addresses are
   blocked (bounced/replied/unsubscribed/do-not-track/no-recipient) in any tab.
2. Per row: existing `Merge status` decides first (any non-blank value is respected); then address
   validation (`EMAIL_RE`), cross-tab suppression (sheet and tracking DB), the duplicate guard
   (`logs/tracking.json`), strict template rendering (`render_strict`, missing fields skip the row).
3. Before sending: `reserve_send()` writes a `sending` row in SQLite keyed `tab|email` (atomic). After Gmail
   accepts the message the row becomes `sent`. If the outcome is ambiguous it becomes `uncertain` and is
   **never retried automatically**.
4. The email is multipart: the exact template as plain text, plus (when tracking is on) an HTML copy with
   an open pixel and optional tracked links. The resume PDF is attached per tab config.
5. After sending, the status writer writes `EMAIL_SENT` to the sheet, verifying that the row still holds
   the same address first.
6. `send`/`daily --send` run under the OS file lock and refresh Gmail evidence first; the refresh must
   fully succeed or nothing is sent. Each recipient is re-validated against the live row right before
   sending. A per-run cap (`--limit`, default 100) applies.

`resend` re-emails earlier recipients using a separate key per round (`tab|email|resend<N>`) and leaves
`Merge status` unchanged.

## 6. Replies, bounces and status

- `event_ingest.py` finds replies by fetching each sent message's Gmail thread and classifies messages
  (`message_classifier.py`: human, out-of-office, automated, permanent/temporary bounce). It also searches
  mailer-daemon/postmaster notices (`find_bounces`) and attributes them to a sent message only when the
  send time is known.
- A "quick" scan skips messages already replied/bounced or older than 14 days and fetches only threads that
  received incoming mail; the background job runs a full scan every 24 hours.
- Events are stored idempotently (`dedupe_key`) in the `events` table.
- `status_sync.py` computes the desired status per message (`status_policy.py`: statuses never regress;
  contradictory evidence is flagged as a conflict, not written) and writes it with `SheetStatusWriter`
  (re-reads the row, verifies the email, retries 429/5xx and connection errors).

## 7. Database

SQLite file `data/tracking.db` (git-ignored). Tables (`services/tracking_store.py`): `meta`, `messages`
(state ∈ sending/sent/uncertain, `send_key` UNIQUE), `links`, `events` (type ∈ open/click/reply/bounce/
bounce_temp, `dedupe_key` UNIQUE). All queries use parameter binding. Schema is created with
`CREATE TABLE IF NOT EXISTS`; **there is no migration system**.

## 8. Tracking endpoint

`services/tracking_server.py` is a stdlib `ThreadingHTTPServer`: `GET /o/<id>.gif` (open pixel),
`GET /c/<id>` (click redirect, only to URLs registered for that message, so no open redirect),
`GET /healthz`. It has an in-memory rate limit and no authentication (it must be reachable by recipients).
Tracking is optional and off by default. When it is on, you publish the server at a public HTTPS address of your
choice. That can be a tunnel such as Tailscale Funnel or Cloudflare Tunnel, or your own reverse proxy. The server
itself binds locally. See [tracking-setup.md](tracking-setup.md).

## 9. Background processing

- No daemon or queue. Two Windows Task Scheduler tasks, installed by `scripts/install_refresh_task.ps1`
  (every 15 minutes, `python run.py refresh`, never sends) and `scripts/install_tracker_task.ps1` (at
  logon, `python run.py track serve`). Both scripts only print a plan unless `-Install` is passed.
- `services/run_lock.py` provides a cross-process file lock (`msvcrt`/`fcntl`) shared by send, resend,
  refresh, daily and clear-bounced.

## Not implemented

- A GUI/desktop app, REST API, multi-account support, scheduling of sends, CSV import/export, template
  preview command beyond `preview`, a database migration system, CI, type hints.
