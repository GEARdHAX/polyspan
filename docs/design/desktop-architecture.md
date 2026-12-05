# Desktop application — architecture review

Status: **review for approval. No desktop code exists and none is written by this document.** Facts about the current
code were checked against the repository on 2026-12-04. This review is the gate required before campaign-engine
tasks 12 (typed API/IPC) and 13 (Electron UI); see [campaign-engine.md](campaign-engine.md).

## 1. What the desktop app must respect (current code)

| Fact in the code | Consequence for the desktop app |
|---|---|
| All behaviour lives in Python (`main.py`, `services/`, `backend/`); 493 tests cover it | The UI is a **client** of the Python code. No business rule, safety check or SQL is reimplemented in JavaScript. |
| Safety locks `DRY_RUN` / `ENABLE_EMAIL_SENDING` are read from the env file (`config.py`), default closed | The UI can **show** them but cannot open them in the first version. Sending stays impossible unless the user edits the env file. |
| `RunLock` (`services/run_lock.py`) is an OS file lock, released automatically when the holder dies | The app and the scheduled tasks share it as is. The UI shows "busy: another Polyspan job is running" (it already records pid and start time). |
| Scheduled refresh (every 15 min) and the tracking server (at logon) run from Windows Task Scheduler (`scripts/*.ps1`) | They must keep working **when the app is closed**. The app does not replace them and does not host the tracking server. It shows their health only. |
| `GmailService` uses the OAuth installed-app flow with `run_local_server` (system browser) and writes `token.json` | Sign-in stays in the system browser (Google does not allow sign-in inside embedded web views). The token must be readable by headless Python jobs, so it is stored by Python, not by Electron (section 5). |
| `main.py` contains 75 `print()` calls; `services/logger.py` adds a stream handler (stderr) | stdout cannot carry a protocol unless the sidecar reserves it before importing anything (section 3.3). |
| Paths are mixed: lock and run logs use `BASE_DIR` (`main.py`), but `logs/execution.log`, `logs/tracking.json`, `data/tracking.db` are **relative to the working directory**, and importing `services/logger.py` creates `logs/` in it | A packaged app started from a shortcut would write into an arbitrary folder. A single data-folder setting is a prerequisite (section 6, step D1). |
| `daily.run_daily(..., say=print, ask=input)` takes injectable output and confirmation | Progress reporting for the UI can reuse this pattern instead of parsing text. |
| A send that is interrupted after reservation becomes `uncertain` and is never retried automatically | A run can be stopped (even killed) without risking a double send. Cancellation needs no new safety rule. |

## 2. Options considered

| Option | For | Against | Verdict |
|---|---|---|---|
| **Electron + React, Python sidecar over stdio** | Already on the roadmap; mature tooling for Windows installers; renderer can be fully sandboxed; no network port | Large download (~150 MB with the frozen Python); two languages and toolchains | **Recommended** |
| Tauri (Rust shell) + Python sidecar | Much smaller binary; strict permission model | Adds Rust to a Python project aimed at new contributors; fewer contributors can review it | Fallback if size matters more than contributor reach |
| Local web UI served by Python (browser tab, `localhost`) | No Node toolchain; smallest change | Opens a local HTTP port that any local process or web page can reach: needs auth tokens, CSRF and DNS-rebinding protection; weaker "app" feel | Not recommended |
| Python GUI toolkit (Qt, Tk) | One language | Harder to make modern UIs; packaging Qt is heavy; few contributors | Not recommended |

The rest of this document assumes the recommended option. Decision D-1 in section 8 asks the maintainer to confirm it.

## 3. Process model

```mermaid
flowchart LR
    R["Renderer (React)<br/>sandboxed, no Node"] -- "window.polyspan.*<br/>(preload, typed)" --> M["Electron main<br/>validates + forwards"]
    M -- "NDJSON over stdin/stdout" --> S["Python sidecar<br/>backend/ipc (one per app)"]
    S -- "spawns" --> W["Job worker process<br/>(send, refresh, migrate)"]
    S --> DB[(SQLite<br/>read-only connection)]
    W --> DB
    W --> G[Gmail / Sheets APIs]
    W -. "RunLock" .- T["Scheduled tasks<br/>(refresh, tracking server)"]
    S -- "stderr" --> L[Log file]
```

### 3.1 Roles

- **Renderer**: screens only. `contextIsolation: true`, `sandbox: true`, `nodeIntegration: false`, strict Content
  Security Policy (`default-src 'self'`, no inline scripts, no remote origins). Loads only bundled files. Never sees
  tokens, env values or file paths beyond what a screen displays.
- **Preload**: exposes one frozen object, `window.polyspan`, with one function per allowed operation
  (`templates.list(...)`, `jobs.start(...)`). No generic `invoke(channel, payload)` passthrough.
- **Main process**: owns the window, the sidecar's life cycle and the menu. Validates every request against the
  schema (section 4), checks that it came from the app's own frame, and forwards it. Has no business logic.
- **Python sidecar** (`python -m backend.ipc` in development, a frozen executable when packaged): answers queries
  from a **read-only** SQLite connection (`connect(..., read_only=True)` already exists) and starts jobs. One per
  app instance (`app.requestSingleInstanceLock()`).
- **Job worker**: a separate Python process for anything that writes or talks to Google (send, refresh, migrate,
  template import). It takes the `RunLock`, reports progress to the sidecar, and exits when the job ends.

### 3.2 Why a separate worker process for jobs

- A hung Gmail call cannot be interrupted inside a thread; a process can be stopped. Stopping mid-send is safe
  (the reservation turns into `uncertain`, which is never retried automatically).
- The `RunLock` is released by the OS when the worker exits or crashes, exactly as for the scheduled tasks today.
- The sidecar stays responsive to the UI while a long send or a full scan runs.

### 3.3 Keeping stdout clean

At start-up, **before importing `main.py` or `services/`**, the sidecar duplicates file descriptor 1 for the protocol
and points fd 1 (and `sys.stdout`) at stderr. Any stray `print()` from legacy code then goes to the log and can never
corrupt a protocol line. A test starts the sidecar, triggers a legacy code path that prints, and checks that every
stdout line is valid protocol JSON.

### 3.4 Life cycle

- The sidecar exits when stdin reaches end of file, so it can never outlive a crashed Electron process.
- Main restarts a crashed sidecar with back-off (1 s, 2 s, 4 s, at most 5 tries) and shows the error after that.
  A running job worker is not restarted automatically.
- On quit: main sends `shutdown`; the sidecar asks running jobs to stop at the next safe point, waits up to 30 s,
  then exits. Main kills it after a further 5 s.
- Windows: spawn with `windowsHide: true`; arguments as an array, never through a shell.

## 4. IPC contract

Builds on starter issue 18 (`serve-stdio`), which should be implemented to this format.

### 4.1 Framing and messages

- One UTF-8 JSON object per line (`\n`). Maximum line length 1 MiB; a longer line is rejected with an error and
  skipped. No other output on stdout.
- Request: `{"v": 1, "id": "r-17", "method": "templates.list", "params": {}}`
- Response: `{"v": 1, "id": "r-17", "result": {...}}` or `{"v": 1, "id": "r-17", "error": {"code": "NOT_FOUND",
  "message": "template 4 does not exist", "data": {}}}`
- Event (sidecar to main, no `id`): `{"v": 1, "event": "job.progress", "job": "j-3", "seq": 12, "data": {...}}`
- The first exchange is `hello`: the sidecar returns protocol version, app version and database schema version.
  Main refuses to continue on a protocol mismatch (it shows "reinstall" rather than guessing).

### 4.2 Errors

A fixed list of codes, each with a human-readable message that never contains a token, an env value or a full
email address: `INVALID_REQUEST`, `UNKNOWN_METHOD`, `VALIDATION_FAILED`, `NOT_FOUND`, `CONFLICT`, `BUSY`
(the `RunLock` is held), `AUTH_REQUIRED` (maps the existing `AuthRequired`), `SENDING_LOCKED` (safety locks
closed), `TIMEOUT`, `INTERNAL`.

### 4.3 Schemas

- One JSON Schema file per method in `contracts/` (request params, result, events). This is the single source.
- TypeScript types are generated from it for the renderer and the preload; a check fails if the generated files are
  out of date.
- Python validates every request against the same files before calling a handler (defence in depth: main
  validates too). A small validator for the subset of JSON Schema in use avoids a new dependency; if the subset grows,
  `jsonschema` is the fallback (pinned and justified).
- Shared example fixtures in `contracts/examples/` are checked by tests in both languages.

### 4.4 Jobs

- Queries (lists, previews, status) answer directly. Anything that writes or calls Google is a **job**:
  `jobs.start` returns a job id at once; progress arrives as `job.progress` events; the end is a `job.finished`
  event with the result. `jobs.list` and `jobs.get` let a reopened window catch up. Job state is stored in SQLite in a
  new `jobs` table (a new numbered migration, additive only), so it survives a restart. Per-recipient results keep
  going to `send_log` and `messages` as planned.
- `jobs.cancel` is cooperative: the worker stops at the next recipient boundary, never between reservation and
  the Gmail call. If the worker does not stop within the time limit, main may stop the process (see 3.2).
- Each query has a time limit (default 10 s). A job has none, but it must report progress at least every 30 s or the
  UI shows "not responding" with a stop button.

### 4.5 Sending: two steps, decided in Python

1. `campaigns.plan` (a job) returns what a send would do now (recipients, skips, attention items) and a
   **plan token**: a hash of the plan contents plus an expiry (10 minutes).
2. `campaigns.send` requires that token and the number of emails the user confirmed. The worker recomputes the plan
   under the `RunLock`; if the hash differs or the token has expired it refuses (`CONFLICT`) and nothing is sent.
3. The existing rules still apply inside the worker: safety locks, refresh-before-send (fails closed), reservation,
   last-moment re-check, per-run limit, `uncertain` never retried.

The renderer never sends a recipient list to Python to be emailed. It only names a campaign and confirms a plan
that Python computed.

## 5. Credentials and secrets

- **Where the token lives.** Starter issue 14 (OS keychain via the `keyring` library) is a **prerequisite**. Electron's
  `safeStorage` is not used for the Google token, because scheduled Python jobs must read it while the app is closed.
- **Size check for Windows.** Windows Credential Manager stores at most 2,560 bytes per secret, and `keyring` stores
  text as UTF-16 there. Store only what is needed to refresh (refresh token, client id, scopes, account), not the
  short-lived access token, and add a test with a token of realistic size.
- **Sign-in.** Started by a job (`auth.sign_in`); Python opens the **system browser** with the existing
  `run_local_server` loopback flow. The renderer only sees "signed in as …" or `AUTH_REQUIRED`.
- **OAuth client.** Today every user creates their own Google Cloud OAuth client (`credentials.json`). A single
  shared client inside the installer would need Google verification: `gmail.readonly` is a restricted scope and
  needs a security assessment, while `gmail.send` and `spreadsheets` are sensitive scopes. Also, an app left in Google's
  "Testing" status issues refresh tokens that expire after 7 days. **Recommendation: keep "bring your own OAuth
  client" for the first desktop version**, with a guided import of `credentials.json`. Re-check Google's policy
  before deciding otherwise (decision D-2).
- **Scopes** stay as decided for the campaign engine: Sheets read-only by pasted URL; write-back and Gmail read-only
  are requested only when the feature that needs them is turned on.
- **Never across IPC:** tokens, client secrets, env values, full file contents of `credentials.json`. Logs mask email
  addresses (starter issue 06 should land first).

## 6. Data location, configuration and migration

- **One data folder.** Add `POLYSPAN_HOME`: in a source checkout it defaults to the repository folder (today's
  behaviour, so tests and current users see no change). In the packaged app it is the per-user app-data folder
  (`%APPDATA%\Polyspan` on Windows). All relative paths (`logs/`, `data/`, templates, env file, lock) are resolved
  against it, never against the working directory. `services/logger.py` must stop creating `logs/` at import.
- **Configuration.** The env file stays the source for the safety locks. Other settings (tracking options, limits)
  can later move to a settings table, and are changed only through validated operations.
- **Moving an existing installation.** An explicit "import existing data" job copies the env file, database,
  templates and `tab_mapping.json` into the data folder, runs `db migrate` (which backs up first) and **never deletes
  the originals**. Without it the app starts empty.
- **Scheduled tasks** (`scripts/install_*.ps1`) gain a parameter for the packaged executable and keep their
  "plan only unless `-Install`" behaviour.

## 7. Packaging and updates

- **Python:** PyInstaller in one-folder mode (one-file mode unpacks into a temporary folder on every start, which is
  slower and more often flagged by antivirus software). Shipped with Electron as an extra resource.
- **Installer:** electron-builder, NSIS, per-user install (no administrator rights). Windows first; macOS and Linux
  are not planned until there is demand.
- **Hardening:** Electron fuses (disable `RunAsNode` and `NODE_OPTIONS`, enable ASAR integrity checks),
  navigation and new windows blocked, `shell.openExternal` only for `https:` links the app created.
- **Signing:** unsigned builds trigger SmartScreen warnings. A code-signing certificate costs money and is the
  maintainer's decision (D-4); until then, builds are for local testing only.
- **Updates:** no auto-update in the first version (it requires signed builds and an update feed). The app checks
  the database schema version on start and refuses to open a newer database, as `db migrate` already does.

## 8. Decisions needed from the maintainer

1. **D-1** Confirm Electron + React with a Python sidecar over stdio (section 2).
2. **D-2** OAuth client: bring-your-own (recommended) vs. a shared, Google-verified client.
3. **D-3** Windows-only for the first desktop version.
4. **D-4** Code signing: buy a certificate later, or stay with local unsigned builds for now.
5. **D-5** Safety locks stay editable only in the env file (recommended for the first version).
6. **D-6** Packaged data folder under `%APPDATA%\Polyspan`, with an explicit import that never deletes originals.

## 9. Order of work (each step reviewable on its own)

| Step | Work | Depends on | Writes desktop code? |
|---|---|---|---|
| D1 | `POLYSPAN_HOME` path layer; no cwd-relative paths; logger does not create folders at import | - | no |
| D2 | Issue 18 sidecar to this contract: `hello`, `ping`, `status`, read-only, stdout guard (3.3) | D1 | no |
| D3 | Issue 14 keychain token storage, including the size check (section 5) | - | no |
| D4 | Job runner: worker process, progress events, cancel, job state in SQLite | D2, campaign task 1 | no |
| D5 | `contracts/` schemas + TypeScript generation + shared fixtures (campaign task 12) | D2, campaign tasks 3, 7, 9 | no |
| D6 | Electron shell, read-only screens (status, templates list) | D5, D-1 | **yes, first** |
| D7 | Packaging spike: PyInstaller + electron-builder, unsigned, local only | D6 | yes |
| D8 | Write screens (templates, sources, campaign builder, send with plan token) | D6, campaign tasks 3-10 | yes |

D1, D3 and campaign tasks 3, 4, 5 are independent of each other and of any Electron work.

## 10. Threats and mitigations

| Threat | Mitigation |
|---|---|
| Script injection in the renderer (e.g. a template or a contact name containing HTML) | React escapes text by default; strict CSP; no `dangerouslySetInnerHTML` (lint rule); sandboxed renderer without Node |
| A compromised renderer sends arbitrary IPC | Fixed operation list in preload; schema validation in main **and** Python; sending needs a Python-computed plan token; safety locks not settable over IPC |
| Another local program talks to the backend | No network port; stdio pipes belong to the app's own child process |
| Token theft from disk | OS keychain (issue 14); never sent to the renderer; never logged |
| Double send after a crash, kill or restart | Existing reservation and `uncertain` rules; one `RunLock` shared with scheduled jobs; plan re-checked under the lock |
| Corrupting stdout framing | fd-level stdout guard before legacy imports (3.3), with a test |
| Opening a database from a newer version | Existing refusal in `migrations.py`; `hello` reports the schema version |
| Tampered packaged app | Electron fuses + ASAR integrity; code signing once D-4 is decided |
