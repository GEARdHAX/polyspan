# Polyspan desktop shell

Run from a checkout of `desktop-app` with the repository's Python environment activated
(`python -m pip install -r requirements-dev.txt` from the repository root). Use Node 24 and npm.
The development shell starts Python from PATH with the checkout root as the working directory.
Set `POLYSPAN_HOME` to an isolated demo home if you want sample data. A missing database is
reported on Status and cannot be created through this shell.

From `apps/desktop` run:

```sh
npm ci
npm run typecheck
npm test
npm run test:renderer
npm run benchmark
npm start
```

If npm has skipped the Electron binary download, run `npx --no-install install-electron`
after installation. On a headless Linux worker, after building, use
`./node_modules/.bin/electron --ozone-platform=headless tests/renderer.cjs` and repeat
with `tests/benchmark.cjs`. Keep Chromium sandboxing enabled.

### Windows verification

From an interactive Windows session with the repository Python environment active, run
`npm run test:windows` after `npm ci`. The command checks types, builds the app, runs bridge
tests and verifies fuse values on a disposable copy of the Windows Electron executable.
It uses Electron's own sample archive for staging and never executes the modified copy.
It then runs the renderer and integration tests on the development runtime. The integration
test measures working sets in KiB, including Python via a read-only PowerShell process query.
It hides the window for six minutes before counting the remaining processes. Leave it running
until it exits. The sample archive does not establish integrity of a packaged Polyspan build.

On Linux, run the longer check with
`./node_modules/.bin/electron --ozone-platform=headless tests/benchmark.cjs --idle-sample`
after building. A null Python sample means memory was unavailable.

## Read boundary and life cycle

The UI uses a frozen bridge with two calls. The main process verifies the originating
window, main frame and exact page, validates each message and checks correlated replies.
The first request starts one hidden `python -B -m backend.ipc` child and waits for `hello`.
The UI still uses only the read-only `app.status` and `templates.list` methods. Reopening a
view or refreshing it retries a disconnected session.

The sidecar starts lazily. After a request finishes, one five-minute idle timer is armed and
is cleared when the next request starts. When the timer fires and `jobs.list` reports no
queued or running job, the main process sends `shutdown` and closes the sidecar. The next
request starts a new sidecar. An idle shutdown is intentional and does not increase the crash
restart back-off (1 s, 2 s, 4 s, with at most five tries). The timer and back-off are covered
by fake-clock tests in `tests/lifecycle.test.ts`.

Closing the window does not stop a running job or its detached worker. The app stays alive
while a job is active and exits after the job finishes. An explicit Quit with no active job
shuts the sidecar down cleanly. With an active job, Quit asks the user (D-7) to let the job
finish in the background or stop it at the next safe point. The worker keeps the existing
RunLock, safety locks, and duplicate-send rules; an interrupted send still becomes `uncertain`
and is never retried automatically. A restarted app can recover completed or active jobs
through `jobs.list`.

Status displays the settings file location and two lock flags. The desktop cannot modify them.
Templates uses a zero-based offset cursor, 50 rows per page and literal substring matching in
SQLite. SQLite's built-in lower function folds ASCII case. The list omits message bodies.
No external links are needed, so navigation and new windows are denied.

## Dependencies and release boundary

React renders the screens and React DOM mounts them. Electron supplies the desktop runtime and
isolated preload. esbuild produces the local main, preload and split UI bundles. TypeScript
checks the contract and application code with the Node, React and React DOM declaration packages.
Node's built-in test runner handles bridge tests. The renderer tests run in Electron itself.

The Windows staging command `npm run harden -- path/to/staged/Polyspan.exe` uses
`@electron/fuses` to set and verify the executable flags before signing. Run on a **staging copy**
after the packager has created resources/app.asar and embedded its integrity metadata.
The development runtime loads loose files. Packaging, producing integrity metadata and validating
a signed installation on Windows are separate tasks.

## Measurements

The benchmark creates a disposable migrated database containing 51 sample templates, exercises
the production bridge and checks the second page. The timer starts just before loading the main
bundle, after fixture creation. Status and Templates include two animation frames after the
expected data appears. Handshake timing runs from spawn to the first stdout chunk.

Three local headless Linux x64 runs with Electron 45.7.0 and Python 3.12.16, hardware acceleration
disabled, gave the following development measurements in milliseconds.

| Interval | Run 1 | Run 2 | Run 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| Python first reply | 109.1 | 62.6 | 61.3 | 62.6 |
| Main bundle to Status | 643.7 | 598.0 | 595.1 | 598.0 |
| Templates navigation to first page | 346.7 | 346.1 | 357.8 | 346.7 |

Electron working sets in KiB for run 2, captured open and 500 ms after hiding the window:

| Process | Open | Hidden |
| --- | ---: | ---: |
| Browser | 156460 | 156488 |
| GPU | 69728 | 69728 |
| Utility | 84028 | 84032 |
| Renderer | 121780 | 119652 |

A separate headless Linux idle run measured the Python sidecar at 14,564 KiB RSS with
the window open and hidden before the idle timer was added. The sidecar now has a
five-minute idle timer; after six idle minutes no Python sidecar should remain.
Windows timings and physical display paint remain unmeasured.

## Tray, single instance and Start with Windows

- **Single instance:** `app.requestSingleInstanceLock()` ensures only one Polyspan desktop
  instance runs. Launching a second instance opens/focuses the existing window and exits.
- **Hidden start:** launching with `--hidden` creates only the system tray icon — no
  `BrowserWindow` and no Python sidecar process are started until the user clicks
  *Open Polyspan*.
- **Close to tray:** closing the window hides it to the tray instead of exiting. Use *Quit*
  from the tray menu to exit (preserving the active-job quit prompt).
- **Start with Windows:** off by default and offered once after workspace set-up is ready.
  Stored in `preferences.json` inside Electron's `userData` folder (never touches `.env` or
  the safety locks). Uses Electron's per-user login item (`HKCU` Run key on Windows) with
  `--hidden` and requires no administrator rights or Windows service.
- **Uninstall cleanup:** installers should invoke `Polyspan.exe --uninstall` (or
  `--remove-login-item`) to remove the login item and `preferences.json` cleanly.
