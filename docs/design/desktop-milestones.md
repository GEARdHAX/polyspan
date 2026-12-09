# Desktop application: milestone specifications

Status: **proposal, written 2026-12-09. No desktop code exists.** Work happens on the `desktop-app` branch and is
merged into `main` after the MVP. This file turns the milestones of the tracking issue into guidance a contributor can
build from. Read [desktop-architecture.md](desktop-architecture.md) first: it decides the process model, the IPC
contract, credentials, packaging and the performance rules (section 11). Nothing here overrides it.

**How to use this file.** Every milestone has the same sections: goal, screens (UI), operations (logic), data and
safety, performance, tests, done when, and not included. A task issue links to the section it implements. Milestones
M1 and M2 are specified in full. M3 to M8 are outlined only; each is specified in detail, and reviewed, **before**
its first task issue is opened, because they depend on decisions that are not made yet.

## 0. Rules for every milestone

- **Python owns the rules.** A screen shows data and asks for operations. It never recomputes a count, a status, a
  skip reason or a send decision. If a number is needed, add it to the Python side and the contract.
- **Safety locks are read-only in the app.** `DRY_RUN` and `ENABLE_EMAIL_SENDING` are shown, never changed. The text
  that explains how to change them points to the env file.
- **No secrets in the renderer.** Tokens, client secrets, env values and full contents of `credentials.json` never cross
  the IPC boundary. Logs and error messages carry no full email addresses.
- **Every list is paginated** (`limit`, cursor; default 50, maximum 200) and every route and heavy component is
  lazy-loaded.
- **No polling, no idle timers.** Data loads when a screen opens, when the window gets focus, on an event, or on
  *Refresh*.
- **Every operation is either a query or a job.** A query is a read and answers directly. Anything that writes, takes
  the `RunLock` or calls Google is a job with progress events and a job id (design document, 4.4).
- **Every state is designed.** Each screen has: loading, empty, error, busy (another job holds the lock) and normal.
  Error text says what happened and what to do, in plain words.
- **Tests with fakes only.** No real email, no real Google, no real `.env`. The existing tests (518 at the time of
  writing) stay green. Each milestone adds tests and updates `docs/IMPLEMENTATION_STATUS.md`.
- **Numbers are measured, not promised.** A performance figure goes into documentation only after the benchmark
  harness (D5b) has produced it.

### UI conventions (all milestones)

- **Look.** Reuse the project's brand: paper `#F8F7F2`, ink `#171717`, lime `#C7F464`, lavender `#B9A5FF`. Lime and
  lavender are **fills behind ink text only**, never text on paper. Green `#4CAF50`, orange `#FF9800` and red
  `#FF5252` mark real states only, and always with a text label as well (never colour alone).
- **Layout.** A fixed left navigation (Status, Templates, then later items), a content area, and a status line that
  shows "busy" when a job holds the lock. Minimum window 900 x 600; no horizontal scrolling at that size.
- **Accessibility.** Everything works with the keyboard; focus is always visible; text meets WCAG 2.2 AA contrast;
  controls have labels; animation respects the system "reduce motion" setting; no information only in an icon.
- **Text.** Plain English, short sentences, no jargon (say "sign in", not "OAuth flow"). All text lives in one place so
  it can be reviewed and translated later.
- **No remote content.** No web fonts from the internet, no analytics, no external images. Bundle everything.

### Backend that already exists (draft, untested)

`backend/application/` contains early versions of `setup.py` (`app_status`, `prepare_database`, `import_client`,
`sign_in`, `inspect_sheet`, `import_installation`), `templates.py`, `campaigns.py`, `history.py` and `runner.py`, and
`backend/jobs/`. They are **not tested** and have no contract. Contributors treat them as a starting point: read
them, write tests for what you use (roadmap Phase 1), and change them where this file says so.

## M0. Foundations (tasks D1 to D5b)

Goal: the pieces every screen needs. Not repeated here; see the task issues. Done when: `POLYSPAN_HOME` resolves all
paths, the read-only status service answers `hello`, `ping` and `status`, the job runner works with worker processes,
the contracts and generated types exist, and the benchmark harness records a Python-side baseline.

## M1. Shell: an app that opens and shows read-only data

**Goal.** A Windows application that starts to the tray, opens a window on request, and shows two read-only screens:
**Status** and **Templates**. It proves the whole chain (React, preload, main, sidecar, SQLite) and the performance
rules, with no write path at all.

### Screens

1. **Status** (home).
   - A list of checks with an icon, a short label and one line of explanation: database, Google client, Google sign-in,
     tracking. Data: the `checks` and `ready` fields of the status service.
   - A "Safety" card showing `DRY_RUN` and sending as *on* or *off*, with the sentence "These can only be changed in the
     settings file" and the path of that file. No toggle.
   - A "Busy" banner when another job holds the lock ("Another Polyspan job is running. This is normal during the
     scheduled refresh.").
   - States: loading (skeleton), error (sidecar not reachable, with a *Try again* button), ready.
2. **Templates** (read-only list).
   - Table: name, subject, number of variables, last changed. Paginated, 50 per page, with Previous / Next. A search
     box that filters in Python (not in the renderer).
   - Empty state: "No templates yet. Templates are added in a later version; for now they are read from your templates
     folder."
   - Selecting a row opens a read-only detail panel with the subject and the variable names. The body is shown as plain
     text inside a bounded, scrollable box (never as HTML).
3. **Tray menu** (no window needed): *Open Polyspan*, *Quit*. The *Start with Windows* item arrives in task D6b.

### Operations (contract methods)

| Method | Kind | Params | Result | Note |
|---|---|---|---|---|
| `hello` | query | none | protocol version, app version, schema version | First exchange; mismatch shows "reinstall". |
| `app.status` | query | none | the status structure (home, safety, database, google, checks, ready) | Already drafted as `app_status`. Never returns a secret or a setting's value other than the two safety flags. |
| `templates.list` | query | `limit`, `cursor`, `search` | `items`, `next_cursor`, `total` | The draft `list_templates` has no paging: **add it**. |
| `templates.get` | query | `id` | name, subject, body, variables | Read-only. |

New or changed Python code in this milestone: paging for `templates.list`, a `search` filter in SQL, and the contract
files and examples for the four methods above.

### Data and safety

- The renderer receives only what the screen shows. The `home` and `env_file` paths are shown on the Status screen
  and nowhere else.
- The sidecar opens SQLite **read-only**. M1 contains no job and no write.
- The window is created only when the user opens it (design document, 11.1). A start with `--hidden` shows nothing.

### Performance (what to build, what to record)

- First route contains only the shell; **Status** and **Templates** are separate lazy chunks.
- Templates are paged and searched in SQL: opening the screen never loads all templates.
- No timers. Status is read on open, on window focus and on *Refresh*.
- Record, with the benchmark harness (D5b): time from tray ready to first paint of Status, sidecar start time, memory of
  every Polyspan process with the window open and hidden, and the number of processes six minutes after the last
  request. Report the numbers; do not claim them.

### Tests

- Contract: JSON examples for each method validate in Python and TypeScript.
- Python: `app.status` with a demo home (no secrets in the result); `templates.list` paging, search and empty case;
  `templates.get` for a missing id returns `NOT_FOUND`.
- Renderer: each screen in each state (loading, error, empty, ready, busy) with a faked preload; keyboard path through
  the navigation; a test that mounts and unmounts each screen and checks the listener count returns to zero.
- Security: the preload exposes only the four methods; renderer cannot reach `require`, `process` or `fs`; the Content
  Security Policy blocks inline script and remote origins.
- Process: starting with `--hidden` creates no window and no Python process; after closing the window and waiting for
  the idle limit, no sidecar remains.

### Done when

- [ ] `npm run dev` (or the documented command) starts the app on Windows, and the Status and Templates screens work
      against a demo home.
- [ ] No window and no Python process exist after a `--hidden` start.
- [ ] All five states of each screen are implemented and tested.
- [ ] Contract files, generated types and examples are checked in; CI fails if they are stale.
- [ ] The renderer is sandboxed with a strict Content Security Policy, and the preload is a fixed list.
- [ ] Benchmark numbers for the items above are recorded in `docs/design/benchmarks.md`.
- [ ] 518 existing tests still pass, plus the new ones.

### Not included

Writing anything, sign-in, templates editing, start with Windows, packaging, any send.

## M2. Set-up: first run without a terminal

**Goal.** A new or existing user gets from "installed" to "ready" through a guided screen: choose or import the data,
prepare the database, add the Google client file, sign in, and see the health of the scheduled tasks. Nothing is sent.

### Screens

The **Set-up** screen is a short guided list. Each step shows its current state (*done*, *to do*, *blocked: why*) and
can be reopened later from Status. The steps are:

1. **Data folder.** Shows the folder in use. Two choices: *Start empty*, or *Import an existing Polyspan folder*
   (a folder picker; the main process opens the dialog and passes only the chosen path to Python). A result panel lists
   what was copied, what was skipped and why, and the notes, in the words the Python side returns. It states that the
   original folder was not changed and that the `.env` file is **not** copied.
2. **Prepare the database.** One button. Shows the schema version before and after, and the path of the backup if an
   existing database was upgraded.
3. **Google client file.** A *Choose credentials.json* button (file dialog). The file is checked in Python; the
   screen shows only "accepted" or the first problem ("This is not a usable OAuth client file: ..."). The contents are
   never displayed. A short help text explains where to get the file and links to the README section.
4. **Sign in to Google.** A *Sign in* button starts a job. The system browser opens (Google does not allow sign-in in an
   embedded window). The screen shows "Waiting for you in the browser", a *Cancel* button, and then "Signed in" or a
   plain error. If a permission is missing it says "Sign in again: a permission is missing".
5. **Scheduled tasks.** Read-only health of the two Windows scheduled tasks (refresh every 15 minutes and the
   tracking server): found or not found, last run and last result. A line says that these keep running when the app is
   closed and that Polyspan does not change them from here.
6. **Summary.** A checklist matching Status, and the safety card from M1. Text: "Sending is off until you change the
   settings file yourself."

### Operations (contract methods)

| Method | Kind | Params | Result | Note |
|---|---|---|---|---|
| `setup.prepare_database` | job | none | from/to version, applied, backup path | Takes the `RunLock`; backs up before upgrading. Draft: `prepare_database`. |
| `setup.import_installation` | job | `source` (folder) | copied, skipped, notes | Emits `job.progress` stages. Never deletes or changes the source, never overwrites, never copies `.env`. Draft: `import_installation`. |
| `setup.import_client` | query-with-write | `source` (file) | imported, unchanged, backup path | Small and quick; if it keeps a backup it is still a write, so run it as a job to keep one rule. Draft: `import_client`. |
| `setup.sign_in` | job | none | signed in, scopes ok | Opens the system browser. Cancellable. Draft: `sign_in`. |
| `schedule.status` | query | none | per task: found, last run, last result | **New.** Reads the Windows Task Scheduler (`schtasks /query`, read-only). It creates, changes and deletes nothing. |

Errors map to the fixed codes: `BUSY` when the lock is held, `AUTH_REQUIRED` when Google needs a sign-in,
`VALIDATION_FAILED` for a bad file, `NOT_FOUND` for a missing folder.

**Known mismatch to resolve.** The design document (section 6) says the import copies "the env file". The draft code
deliberately does **not** copy `.env`, so the user alone can open the safety locks. Keep the code's behaviour and update
the design document in the same pull request that adds the screen.

### Data and safety

- The renderer never receives the contents of `credentials.json`, the token, or any env value.
- `source` paths come from a dialog opened by the main process; the renderer cannot supply an arbitrary path.
- Import never overwrites: an existing file is skipped and reported. An empty database is set aside, not deleted.
- `schedule.status` is read-only. Creating or removing scheduled tasks stays in the PowerShell scripts.
- No step enables sending or opens a safety lock.

### Performance

- The Set-up screen is its own lazy chunk. Nothing runs until a button is pressed.
- Long steps (import, sign-in) are jobs with events, not polling. Closing the window does not stop a running import; the
  reopened window shows the job's current state.
- Record the memory and process count during an import of a large database, and confirm the worker process has exited
  afterwards.

### Tests

- Python: import of a demo folder (copied and skipped lists, `.env` not copied, source untouched, existing files not
  overwritten, empty database set aside); `import_client` with a valid, invalid, oversized and identical file;
  `prepare_database` on a new and an old database with a backup; `schedule.status` against a recorded `schtasks`
  output (no real task needed).
- Jobs: the `RunLock` is released after success, failure and cancel; `BUSY` is returned when the lock is held; no worker
  remains afterwards.
- Renderer: each step in each state; the sign-in waiting and cancel states; error texts are plain and contain no path
  other than the one the user chose; keyboard path through the whole guided list.
- Security: the contents of a test `credentials.json` never appear in any IPC message or log (assert on captured
  traffic).

### Done when

- [ ] A user with a new folder and a user with an existing folder can both reach "ready" using only the app.
- [ ] Import never changes or deletes the original and never copies `.env`.
- [ ] The Google client file and sign-in work against the real Google flow on the maintainer's machine, and against
      fakes in the tests.
- [ ] The scheduled-task health shows correctly when the tasks exist, are missing, or have failed.
- [ ] A running import survives closing the window.
- [ ] Documentation: README "set up the desktop app" section, and the design document corrected as noted above.
- [ ] 518 existing tests still pass, plus the new ones.

### Not included

Creating or editing scheduled tasks, editing the settings file, enabling sending, templates editing, campaigns, a shared
OAuth client, a Google-verified app.

## M3 to M8: outline (to be specified before each starts)

| Milestone | Goal | Existing draft code to start from | Questions to settle first |
|---|---|---|---|
| **M3 Templates** | Create, edit, validate, preview and delete templates with variables | `templates.py` (`save_template`, `validate`, `preview`, `delete_template`, `import_folder`), `backend/domain/` | Editor: plain text or rich? Show warnings from the existing send-time template check? Preview with sample data only. |
| **M4 Sources and campaigns** | Pick a Google Sheet (pasted URL, read-only scope) or CSV, map columns, save a campaign | `setup.inspect_sheet`, `campaigns.py` | Column mapping UI; how SQLite stays the source of truth for CSV contacts; the `tab\|email` duplicate keys. |
| **M5 Plan and send** | Plan, plan token, confirm the count, progress, cancel; dry run by default | `runner.py` (`plan_campaign`, `_check_plan`), `backend/jobs/` | Wording of the confirmation; what is shown when the safety locks are closed ("sending is off"); never retry an uncertain send. |
| **M6 History and tracking** | Paginated sent, opened, replied and bounced views; export | `history.py` (`send_log`, `summary`, `runs`, `tail_log`) | Which exports; privacy of addresses on screen. |
| **M7 Packaging** | Per-user installer with the packaged Python | none | Decisions D-4 (signing) and D-6 (data folder) must be settled. |
| **M8 Performance sign-off** | Targets measured and recorded, 8 to 12 hour soak | benchmark harness from D5b | Hardware used and reported. |

Each of these gets its own section in this file, written in the same format as M1 and M2 and reviewed by the
maintainer, before its first task issue is created.
