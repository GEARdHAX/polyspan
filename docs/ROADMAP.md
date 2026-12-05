# Polyspan roadmap

This roadmap is based on the code in the repository and on the hand-off in
[CONTRIBUTOR_HANDOFF.md](CONTRIBUTOR_HANDOFF.md). It contains **no dates**: Polyspan is built by volunteers, and a
phase is finished when its acceptance criteria are met, not on a schedule.

Status words used below:

- **Done**: implemented and covered by tests.
- **Draft**: code exists but has no automated tests. Not usable yet.
- **Open**: not started.

Task numbers `H1`-`H13` are defined in [CONTRIBUTOR_HANDOFF.md](CONTRIBUTOR_HANDOFF.md). Numbers `01`-`18` are the
contributor tasks in [contributors/](contributors/README.md).

This roadmap covers the **community edition** (everything in this repository; see
[COMMUNITY_EDITION.md](COMMUNITY_EDITION.md)).

## Community direction

Two stages come before anything else. Every item below is community edition work.

### Stage A: Foundation

| Item | Priority | Value | Complexity | Depends on | Risk | Evidence needed before calling it done |
|---|---|---|---|---|---|---|
| CI on Linux and Windows (task 13) | Highest | Every contribution is tested automatically | Medium | Public repository | Linux-only failures appear | A green matrix on every pull request |
| Tests for the application draft (H2-H6) | High | Draft code can be trusted or fixed | Medium-High | H4 for H5 | Finds real bugs in the draft | Each task's acceptance criteria |
| Reproducible installation | High | New users and contributors succeed first time | Low | CI | Platform differences | A fresh clone installs and passes tests on each CI platform |
| Security and privacy follow-ups (tasks 06, 14) | Medium | Less personal data in logs; safer token storage | Medium | - | Keychain differences per OS | The findings in `SECURITY_AUDIT.md` closed |
| Contribution and conduct contacts, community channel | High | People know where to ask and report | Low (maintainer) | Publication | - | Contacts published in `SECURITY.md`, `CODE_OF_CONDUCT.md` and `CONTRIBUTING.md` |

### Stage B: Adoption

| Item | Priority | Value | Complexity | Depends on | Risk | Evidence needed before starting |
|---|---|---|---|---|---|---|
| Troubleshooting guide and a better `validate` (tasks 01, 05) | High | Fewer failed set-ups | Low | - | - | Issues and questions from new users |
| Demo folder with simulated Google (H4) | High | Try Polyspan without a Google account | Medium | - | A demo that drifts from real behaviour | H5 uses it in tests |
| Easier Google set-up guidance | High | Bring-your-own OAuth is the hardest step today | Low-Medium | - | Google changes its console | Set-up questions repeated in issues |
| Reporting improvements (tasks 03, 07, 11) | Medium | Clearer results | Low-Medium | - | - | Users asking for them |
| Desktop application, basic (Phases 3-4) | Medium | Usable without a terminal | High | Stage A, H5 | Large surface; security of the shell | Phase 1 done; demand from users |

## Phase 0: Existing foundation (Done)

| Item | Where | Evidence |
|---|---|---|
| Command-line sending engine: sheet rows → templates → Gmail → `Merge status` | `services/outreach_service.py`, `main.py` | `tests/test_outreach.py` and others |
| Gmail integration (send; read replies and bounces) | `services/gmail_service.py`, `services/event_ingest.py` | `tests/test_ingest_classification.py`, `tests/test_quick_scan.py` |
| Google Sheets integration (read rows, guarded status writes) | `services/google_sheets_service.py`, `services/status_sync.py` | `tests/test_tracking_integration.py` |
| Duplicate-send prevention: `tab\|email` keys, reservation before send, `uncertain` never retried, run lock, last-moment re-check | `services/tracking_store.py`, `services/run_lock.py` | `tests/test_refresh_and_send.py`, `tests/test_dry_run_safety.py` |
| SQLite tracking database | `services/tracking_store.py` | `tests/test_tracking_core.py` |
| Database upgrades (migrations 1-3, including the background-task table) | `backend/infrastructure/` | `tests/test_backend_migrations.py` |
| Template engine (strict `{{ name }}` placeholders) | `backend/domain/` | `tests/test_backend_template_engine.py` |
| One data folder (`POLYSPAN_HOME`) | `services/paths.py` | `tests/test_paths_home.py` |

Verified on 2026-12-04: **518 passed, 0 failed, 0 skipped**.

## Phase 1: Stabilise the application draft (Open, highest priority)

Goal: the draft in `backend/application/`, `backend/integrations/` and `backend/jobs/` is either proven by tests or
corrected. Nothing may be built on it before this phase is done.

| Task | Acceptance (summary) | Depends on |
|---|---|---|
| H1 Fix line-length findings in `backend/` and the two new findings in `main.py` / one test | Ruff back to the legacy baseline | - |
| H2 Tests for database-stored templates | validation, name clash, delete-in-use refused, import never overwrites | - |
| H3 Tests for campaigns | URL parsing, validation, auto-mapping, `tab_mapping.json` shape, delete refused with history | - |
| H4 `python -m backend.demo create` + tests for the simulated Google | demo Gmail refuses non-`example.*` addresses | - |
| **H5 End-to-end send-safety tests in a demo folder** (do first among the hard ones) | dry run writes nothing; send refused with locks closed, stale/foreign/changed plan, wrong count, lock held; `tab\|email` keys; no repeat of an earlier CLI send; cancel between emails; `uncertain` never retried | H4 |
| H6 Tests for history and setup | no status downgrade; import never overwrites or copies `.env` | - |
| Review: `backend/application/runner.py` re-implements the steps of `services/refresh.py` `send_campaign` | a reviewer compares both line by line and records the result | - |

## Phase 2: Finish the backend application (Open)

| Task | Acceptance (summary) | Depends on |
|---|---|---|
| H7 Task manager + worker tests | one job at a time; crash → `failed`; dead worker → `interrupted`; a send is only stopped between emails | Phase 1 |
| Verify background-task execution end to end | a plan and a send run as worker processes in a demo folder | H7 |
| Keep the safeguards | run lock shared with the CLI and scheduled refresh; duplicate keys unchanged | all |

## Phase 3: Desktop communication layer (Open)

| Task | Acceptance (summary) | Depends on |
|---|---|---|
| Issue 18 Read-only JSON Lines status service | `ping`, `status`, `report`; errors for bad input; time limits | - |
| H8 Message schemas + validators (Python and JavaScript) | both agree on shared fixtures; unknown fields rejected | - |
| H9 Full JSON Lines sidecar | stdout reserved for the protocol (tested); exits when its input closes; shutdown stops sends only between emails | 18, H7, H8 |

Design: [design/desktop-architecture.md](design/desktop-architecture.md), sections 3 and 4.

## Phase 4: Desktop application (Open)

| Task | Acceptance (summary) | Depends on |
|---|---|---|
| H10 Electron + React shell, read-only screens | `contextIsolation`, `sandbox`, no `nodeIntegration`, strict CSP, allowlisted and validated IPC; restarts a crashed backend | H9 |
| H11 Editing and sending screens | business rules stay in Python; sending needs a confirmed dry-run plan | H10, H5 |
| Configuration and account screens | Google client import and sign-in in the system browser; safety switches shown but never changed by the app | H10 |

## Phase 5: Developer experience (Open)

| Task | Acceptance (summary) | Depends on |
|---|---|---|
| H12 Scheduled-task scripts accept `-PolyspanHome` | still plan-only unless `-Install` | - |
| H13 README desktop section and ARCHITECTURE update | every command shown works on a fresh clone | H10 for screenshots |
| Issue 13 CI on Linux and Windows | green test matrix on every pull request | - |
| Issues 01-06 (troubleshooting guide, Sheets tests, `report`, Ruff clean-up, `validate`, log privacy) | see each task | - |

The intermediate and experienced tasks 07-17 (CSV export, offline preview, CSV import, do-not-contact list,
follow-up report, sending window, keychain storage, Gmail batching, splitting `main.py`, profiles) improve the
command-line tool and can be done in parallel with any phase. Issue 14 (keychain) is not required for the MVP.

## Phase 6: Ideas (proposals, not commitments)

Ideas raised for the community edition that are **not** planned work. Open an issue or discussion first; any of them
needs real user demand before it is considered.

- More contact sources (CSV import is task 09).
- Other email providers besides Gmail.
- Better follow-up reporting (task 11 is a first, read-only step).

Every proposal must keep the safety rules: safety switches closed by default, no duplicate sends, no silent retries.
Optional paid offerings, if any are ever made, are outside this roadmap; see
[COMMUNITY_EDITION.md](COMMUNITY_EDITION.md#possible-future-paid-offerings).
