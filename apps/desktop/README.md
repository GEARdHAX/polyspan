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

## Read boundary

The UI uses a frozen bridge with two calls. The main process verifies the originating
window, main frame and exact page, validates each message and checks correlated replies.
The first request starts one hidden `python -B -m backend.ipc --read-only` child and waits for
`hello`. The child skips job management and accepts only the handshake, `app.status` and
`templates.list`. Reopening a view or refreshing it retries a disconnected session.
The existing CLI and job IPC mode remain available independently.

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
the window open, hidden and after six minutes hidden. Five processes remained in the
sample at six minutes: the Electron browser, GPU process, utility process, renderer and
Python sidecar. This sample predates the tray and does not measure a hidden launch. Windows timings and physical
display paint remain unmeasured.

## Tray and Windows login

Run `npm start -- --hidden` to start with just the tray icon. Double-click the
icon, choose **Open Polyspan**, or launch the app again to open the workspace.
Closing the window hides it. **Quit** in the tray stops the app and its sidecar.
The first read still starts Python. Hiding an already open workspace does not
stop Python (idle shutdown is separate).

On Windows, use **Settings → Start with Windows** in the window or the matching
tray checkbox. This is off by default. After the first ready workspace status,
Polyspan offers it once, with **No thanks** selected. The preference and prompt
state live in `startup.json` under Electron's per-user `userData` directory.
Electron manages the current user's `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`
value named `Polyspan`, launching with `--hidden`. No service or elevation is needed.

Uninstaller integration: Squirrel's `--squirrel-uninstall` event removes the
login item and preference. Other packagers must run `Polyspan.exe --remove-login-item`
as the installing user before deleting the executable. Both cleanup paths
bypass the instance lock and create no tray, window or sidecar.

The Windows verification command also launches the built app with an isolated
profile and checks for unexpected windows and child processes in hidden mode.
