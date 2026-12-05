# Application tasks H1-H13

These tasks continue the desktop application that the maintainer started and then stopped on 2026-12-04. What exists
and what does not is described in [CONTRIBUTOR_HANDOFF.md](../CONTRIBUTOR_HANDOFF.md); the design is in
[design/desktop-architecture.md](../design/desktop-architecture.md). Which tasks can be picked up now and in what
order: [CONTRIBUTOR_READINESS.md](CONTRIBUTOR_READINESS.md).

**Rules for every task:**
- No real email, ever: tests use fakes or a demo home.
- The existing test suite stays green.
- The `DRY_RUN=true` / `ENABLE_EMAIL_SENDING=false` defaults never change.
- `services/outreach_service.py` behaviour does not change.
- Duplicate-send keys stay `tab|email`.
- One task per pull request.
- Comment on the issue and wait to be assigned before you start.
- Read [CONTRIBUTING.md](../../CONTRIBUTING.md), including the policy on AI-assisted contributions.

---

## H1: Clear the Ruff findings added by the unfinished build

**Difficulty:** Easy

**Problem.** `python -m ruff check .` reports 99 findings. 88 are in older code (task 04 and others). 11 came with
the recent, unfinished work:
- 9 lines over 120 characters in `backend/application/`: `campaigns.py:81,83`, `history.py:62`, `runner.py:90,170,200`,
  `setup.py:61,172` and `templates.py:34`;
- E402 at `main.py:15`;
- E501 at `tests/test_backend_migrations.py:229`.

**Context.** It keeps new code from adding to the backlog. `main.py:15` is a path import placed after module-level code.
Moving it needs care, because the import order matters for the `POLYSPAN_HOME` setup.

**Prerequisites.** Python basics, Ruff.

**Expected outcome.** `ruff check backend` is clean, and the repository total is back to the 88 older findings.

**Scope.**
- In scope: the 11 findings above.
- Out of scope: the other `main.py` line-length findings, any behaviour change, reformatting whole files.

**Acceptance criteria.**
- [ ] `python -m ruff check backend tests/test_backend_migrations.py` reports nothing.
- [ ] No E402 at `main.py:15`.
- [ ] The total is 88 or fewer.
- [ ] The full test suite passes unchanged.

**Relevant modules.** `backend/application/*.py`, `main.py`, `tests/test_backend_migrations.py`.

**Testing requirements.** No new tests. Run `python -m pytest`, plus `python run.py --help` and `python run.py db status`
with a temporary `POLYSPAN_HOME` to show `main.py` still starts.

---

## H2: Tests for `backend/application/templates.py`

**Difficulty:** Easy/Medium

**Problem.** The template store (list, get, save, delete, preview, import from `.txt` files) has no tests.

**Context.** It is the first piece of the desktop app's business logic. The template engine underneath
(`backend/domain/`) is already well tested.

**Prerequisites.** pytest, SQLite basics. Read `backend/application/templates.py` and `backend/domain/`.

**Expected outcome.** A `tests/test_app_templates.py` covering normal and refusal paths. Any bug it finds is fixed in
the same pull request, or reported in the issue.

**Scope.**
- In scope: tests, plus small bug fixes in `templates.py`.
- Out of scope: new features, changes to `backend/domain/`.

**Acceptance criteria.**
- [ ] Save validates the template: a syntax error and an empty name are both refused.
- [ ] Renaming to an existing name is refused.
- [ ] Deleting a template that a campaign uses is refused.
- [ ] Import reads `<name>.txt` + `<name>_subject.txt`, skips names that already exist, and never modifies or deletes the
  source files (checked by comparing file hashes).
- [ ] Preview reports missing values instead of raising.
- [ ] Every test uses a temporary database (`POLYSPAN_HOME` in a temporary folder).

**Relevant modules.** `backend/application/templates.py`, `backend/application/db.py`, `backend/domain/`.

**Testing requirements.** At least one test per acceptance criterion. No network, no Google.

---

## H3: Tests for `backend/application/campaigns.py`

**Difficulty:** Medium

**Problem.** Campaigns (a worksheet, a template and a column mapping) and their compilation into the existing engine's
configuration have no tests.

**Context.** `engine_config` must produce exactly the shape of `tab_mapping.json`. That is what lets the unchanged
`OutreachService` send campaigns, with the same `tab|email` keys as the CLI.

**Prerequisites.** H2 is helpful but not required. Read `tab_mapping.example.json` and `services/outreach_service.py`
(`load_mapping`).

**Expected outcome.** `tests/test_app_campaigns.py`.

**Scope.**
- In scope: tests, plus small fixes in `campaigns.py`.
- Out of scope: changes to `services/`.

**Acceptance criteria.**
- [ ] Spreadsheet URL parsing handles a full URL, a bare ID and invalid input.
- [ ] Validation errors are reported for a missing template, a missing email column and an unknown worksheet.
- [ ] Auto-mapping matches columns to template variables.
- [ ] `engine_config` output has the same keys as `tab_mapping.example.json` and is accepted by `load_mapping`
  (`services/outreach_service.py`).
- [ ] Deleting a campaign that has send history is refused.

**Relevant modules.** `backend/application/campaigns.py`, `services/outreach_service.py`, `tab_mapping.example.json`.

**Testing requirements.** Fakes only. Include one test that feeds `engine_config` output to the legacy loader.

---

## H4: `python -m backend.demo create <folder>` and tests for the demo Google services

**Difficulty:** Medium

**Problem.** Docstrings refer to `python -m backend.demo create`, but `backend/demo.py` does not exist.
`backend/integrations/demo_google.py` (a simulated sheet and Gmail) has no tests.

**Context.** Demo homes let contributors, tests and screenshots run the whole flow with no Google account and no way to
send real email. H5, H11 and H13 depend on this.

**Prerequisites.** Read `backend/integrations/demo_google.py` and `services/paths.py`.

**Expected outcome.**
- The command creates a folder with the `.polyspan-demo` marker and a fictional sheet.
- It refuses to touch a folder that is not empty, or that is a real home (one with a `.env`, a `token.json` or a
  database).

**Scope.**
- In scope: `backend/demo.py`, tests for it and for `demo_google.py`.
- Out of scope: real Google code.

**Acceptance criteria.**
- [ ] `create` writes the marker and fictional data, and fails safely on a non-empty folder.
- [ ] Demo Gmail refuses any address that is not under an `example.*` domain.
- [ ] Demo Gmail only appends to `demo/outbox.jsonl`.
- [ ] Demo Sheets range reads and writes behave as the real API does for the ranges the engine uses.
- [ ] All demo data uses reserved example domains.

**Relevant modules.** `backend/integrations/demo_google.py`, new `backend/demo.py`, `services/paths.py`.

**Testing requirements.** Temporary folders only. Assert that no network module is called (for example by patching
`googleapiclient` to raise).

---

## H5: End-to-end tests for `runner.py` in a demo home

**Difficulty:** Hard

**Problem.** The dry run and send path of the desktop app (`backend/application/runner.py`) has only been run once by
hand. It re-implements the order used by `services/refresh.send_campaign`, with an extra plan check:
1. run lock;
2. tracking guard;
3. refresh;
4. send.

**Context.** This is the most safety-critical draft. It decides whether an email is sent.

**Prerequisites.** H4. Read `services/refresh.py`, `services/outreach_service.py`, `services/run_lock.py` and section 5
of `design/desktop-architecture.md`.

**Expected outcome.** `tests/test_app_runner.py`, plus a written line-by-line comparison with
`services/refresh.send_campaign` in the pull request description.

**Scope.**
- In scope: tests, plus fixes in `runner.py`.
- Out of scope: changing `services/` behaviour.

**Acceptance criteria.**
- [ ] A dry run writes nothing to the sheet.
- [ ] Sending is refused:
  - with the locks closed;
  - with an expired, foreign or out-of-date plan token;
  - with a wrong confirmation count;
  - while the run lock is held.
- [ ] Sends use `tab|email` keys, and an address sent earlier by the CLI to the same tab is never sent again.
- [ ] Cancel stops before the next email.
- [ ] An `uncertain` send is never retried.

**Relevant modules.** `backend/application/runner.py`, `backend/application/context.py`, `services/refresh.py`,
`services/run_lock.py`.

**Testing requirements.** Demo home only. For the lock test, hold the lock in a second process.

---

## H6: Tests for `history.py` and `setup.py`; honest status in demo homes

**Difficulty:** Medium

**Problem.** Send history recording and start-up/setup functions have no tests. In a demo home, `app_status` says
"Google OAuth client found" and "Signed in", which is not true.

**Context.** The setup functions handle the OAuth client file and the import of an old installation. Mistakes there can
leak secrets or overwrite data.

**Prerequisites.** Read `backend/application/history.py` and `setup.py`.

**Expected outcome.** Tests, plus a fix so that status in a demo home clearly says "demo".

**Scope.**
- In scope: tests, the demo status fix, small bug fixes.
- Out of scope: the real OAuth flow (never call Google in tests).

**Acceptance criteria.**
- [ ] A later skip never downgrades `sent` or `uncertain`.
- [ ] Importing an old installation never overwrites, never copies `.env`, and sets aside only an empty database.
- [ ] Client-file validation rejects malformed files.
- [ ] Status output never contains secret values. Assert this with fake secrets.
- [ ] Demo status is labelled as demo.

**Relevant modules.** `backend/application/history.py`, `backend/application/setup.py`.

**Testing requirements.** Temporary folders, fake client files, no network.

---

## H7: Job manager and worker tests

**Difficulty:** Hard

**Problem.** `backend/jobs/store.py` and `worker.py` exist, but nothing starts or watches workers, and none of it is
tested. The worker path was not exercised in the manual run.

**Context.** Long jobs (sending, refresh, migrate) run in a separate process, so the app stays responsive and a crash
does not lose state. See section 3 of `design/desktop-architecture.md`.

**Prerequisites.** H2-H6. Experience with `subprocess` and process lifetimes on Windows.

**Expected outcome.** A job manager module, plus tests for the manager, the store and the worker.

**Scope.**
- In scope: the manager, tests and worker fixes.
- Out of scope: the sidecar and the user interface.

**Acceptance criteria.**
- [ ] Only one job runs at a time.
- [ ] A worker crash marks the job `failed`.
- [ ] After an app restart, a dead worker's job is `interrupted`.
- [ ] Cancelling a send is cooperative, between emails.
- [ ] Sign-in, inspect and plan jobs can be stopped.

**Relevant modules.** `backend/jobs/`, `services/run_lock.py`, `backend/infrastructure/migrations/0003_jobs.sql`.

**Testing requirements.**
- Real subprocesses with a demo home.
- Start child interpreters with `sys._base_executable` when it exists, because a Windows venv `python.exe` is a launcher
  (see `tests/test_refresh_and_send.py`).
- Generous timeouts.

---

## H8: Message schemas (`contracts/`)

**Difficulty:** Medium

**Problem.** There is no machine-readable definition of the messages between the desktop app and Python.

**Context.** Both sides must reject unknown or malformed messages identically. The format is in section 4 of
`design/desktop-architecture.md`.

**Prerequisites.** JSON Schema, a little JavaScript.

**Expected outcome.**
- `contracts/protocol.json`.
- A Python validator and a JavaScript validator.
- A shared folder of valid and invalid fixtures.

**Scope.**
- In scope: schemas, validators, fixtures, tests in both languages.
- Out of scope: the sidecar itself.

**Acceptance criteria.**
- [ ] Both validators agree on every fixture.
- [ ] Unknown fields are rejected.
- [ ] Every method in the design document has a schema.

**Relevant modules.** New `contracts/`, `design/desktop-architecture.md`.

**Testing requirements.**
- A pytest test and a Node test over the same fixtures.
- Pin and justify any new dependency.

---

## H9: JSON Lines sidecar

**Difficulty:** Hard

**Problem.** The desktop app needs one long-running Python process that it talks to over stdin and stdout, with no
network port.

**Context.** Extends starter issue 18, which covers the read-only first step. `main.py` prints to stdout in many places,
so stdout must be reserved for the protocol.

**Prerequisites.** Issue 18, H7 and H8.

**Expected outcome.** `backend/ipc/` implementing sections 3.3 and 4 of `design/desktop-architecture.md`.

**Scope.**
- In scope: the sidecar, its methods (calling `backend/application`) and tests.
- Out of scope: any way to change the safety locks over IPC.

**Acceptance criteria.**
- [ ] A test shows that a legacy code path that prints cannot corrupt the protocol stream.
- [ ] Malformed or oversized lines get error replies.
- [ ] Per-request time limits apply.
- [ ] The process exits on stdin EOF.

**Relevant modules.** New `backend/ipc/`, `contracts/`, `backend/application/`, `backend/jobs/`.

**Testing requirements.** Spawn the sidecar as a subprocess in a demo home, and drive it with the shared fixtures.

---

## H10: Electron shell, read-only screens

**Difficulty:** Hard

**Problem.** There is no desktop app.

**Context.** The maintainer chose Electron + React. Read-only screens come first (status, templates, campaigns,
history), so the security setup can be reviewed before any screen can send.

**Prerequisites.** H9. Electron security practice.

**Expected outcome.** `desktop/`, an Electron + React app that starts the sidecar and shows the read-only screens.

**Scope.**
- In scope: the shell, IPC bridge and read-only screens.
- Out of scope: write actions, packaging, signing.

**Acceptance criteria.**
- [ ] `contextIsolation` and `sandbox` are on.
- [ ] `nodeIntegration` is off.
- [ ] A strict CSP is set.
- [ ] Only allowlisted IPC channels exist, and main validates every message.
- [ ] A crashed sidecar is restarted.
- [ ] A smoke test talks to the real Python sidecar in a demo home.

**Relevant modules.** New `desktop/`, `backend/ipc/`, `contracts/`.

**Testing requirements.**
- A smoke test in CI-friendly form.
- Pin and justify dependencies.
- Review `npm audit` output in the pull request.

---

## H11: Electron write screens

**Difficulty:** Hard

**Problem.** Users cannot yet edit templates, build campaigns, dry-run or send from the app.

**Context.** Every business rule stays in Python; the UI only displays and confirms.

**Prerequisites.** H10 and H5.

**Expected outcome.** Screens for:
- the template editor;
- the campaign builder;
- dry run;
- send with typed confirmation;
- progress;
- results.

**Scope.**
- In scope: those screens.
- Out of scope: changing locks from the UI, scheduling.

**Acceptance criteria.**
- [ ] Sending is possible only with a valid plan token, and with a typed confirmation of the count.
- [ ] Closed locks are shown and explained, never bypassed.
- [ ] Cancel works mid-send.
- [ ] No validation logic is duplicated in JavaScript.

**Relevant modules.** `desktop/`, `backend/application/runner.py`.

**Testing requirements.** UI tests against a demo home. No real Google account.

---

## H12: Scheduled-task scripts accept `-PolyspanHome`

**Difficulty:** Easy

**Problem.** `scripts/install_refresh_task.ps1` and `install_tracker_task.ps1` run `python run.py ...` in the project
folder without `POLYSPAN_HOME`, so a user with a separate data folder gets the wrong files.

**Context.** `POLYSPAN_HOME` (`services/paths.py`) is new. Coordinate with issue 17 (profiles), which also changes these
scripts; do them one after the other.

**Prerequisites.** PowerShell basics.

**Expected outcome.** An optional `-PolyspanHome <folder>` parameter. The scheduled task then runs with that variable
set.

**Scope.**
- In scope: both scripts, their tests and docs.
- Out of scope: installing tasks during tests.

**Acceptance criteria.**
- [ ] Without the parameter, behaviour is unchanged.
- [ ] With it, the generated task sets `POLYSPAN_HOME`.
- [ ] The scripts still only print the plan unless `-Install` is given.

**Relevant modules.** `scripts/*.ps1`, existing script tests in `tests/`, `docs/daily-routine.md`.

**Testing requirements.** Extend the existing plan-only tests. Never register a real scheduled task.

---

## H13: Documentation for the desktop app and `POLYSPAN_HOME`

**Difficulty:** Easy

**Problem.** `docs/ARCHITECTURE.md` predates `POLYSPAN_HOME`. The README has no desktop section.

**Context.** This is the last step. Screenshots must come from a demo home, never a real account.

**Prerequisites.** H4 (and H10 for screenshots).

**Expected outcome.** Updated `ARCHITECTURE.md` and a README desktop section.

**Scope.**
- In scope: documentation.
- Out of scope: code.

**Acceptance criteria.**
- [ ] Every command shown works on a fresh clone.
- [ ] Screenshots contain only example data.
- [ ] All links resolve.

**Relevant modules.** `README.md`, `docs/ARCHITECTURE.md`, `docs/design/desktop-architecture.md`.

**Testing requirements.** Run every documented command on a fresh clone with a temporary `POLYSPAN_HOME`.
