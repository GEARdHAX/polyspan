# Polyspan — implementation status

Last updated: 2026-12-05.

## Completed

- Tab-aware sending, tracking database, reply/bounce ingestion, status sync, refresh-before-send, daily routine,
  `resend`, `clear-bounced`, quick scan, scheduled-task scripts.
- Security and quality work: header-injection and address-validation regression tests, dry-run safety tests, test
  isolation from `.env`, a development configuration with sending and tracking off, sample-template guard.
- Open-source preparation: MIT licence, README, CONTRIBUTING (with a policy on AI-assisted contributions), Code of
  Conduct (Contributor Covenant 2.1), SECURITY policy, issue and pull-request templates, architecture / audit /
  roadmap documents, and 18 drafted contributor tasks in `docs/contributors/` (reorganised on 2026-12-04 into a
  platform-neutral collection).

## Existing capabilities

See [ROADMAP.md](ROADMAP.md#phase-0-existing-foundation-done).

## Known bugs and gaps

- `run.py report` prints a placeholder (issue 03).
- No CI for the Python code (issue 13), no type hints. Schema versioning now exists (task 1). A dependency
  vulnerability scan has been run only once by hand (2026-12-04, no known vulnerabilities).
- In a demo folder, the draft `app_status` reports a real OAuth client and sign-in (task H6).
- Open-tracking figures are approximate by nature.

## Security findings

See [SECURITY_AUDIT.md](SECURITY_AUDIT.md). Open: token stored as a plain file, recipient addresses in local logs,
sequential full scans can hit rate limits, no automated vulnerability scan, no CI, untested draft code (SEC-14).

## Test status

518 passed, 0 failed, 0 skipped (re-run 2026-12-05). Ruff: 99 findings (88 in older code plus the 11 of task H1); no
new finding is allowed. Coverage on 2026-12-04: 61 %. The untested drafts count as 0 %; it was 84 % on 2026-12-01,
before they were added. In a fresh install in a clean virtual environment, the test that needs a `.git` folder is
skipped. A run-lock test that failed only inside Windows virtual environments was fixed in the test.

## Pending (needs the maintainer)

- Choose how private vulnerability reports are received (see `SECURITY.md`) and add the contact method to
  `CODE_OF_CONDUCT.md`.
- Publish the starter issues and create their labels.
- Enable CI (issue 13) once the repository is published.

## Planned: dynamic campaign and template engine

A plan exists in [design/campaign-engine.md](design/campaign-engine.md): current-state analysis, conflicts with the
proposed design, migration risks and 14 reviewable tasks. **No code written; scope awaiting approval.**

## Campaign engine progress (scope approved 2026-12-01: tasks 1 and 2 only)

Constraints: `backend/` is added next to `services/` (nothing moved or rewritten); the existing sending engine is not
modified; existing `tab|email` duplicate-send keys are preserved; SQLite stays the source of truth; nothing is
committed or pushed without approval.

### Task 1 - database migrations: **done** (uncommitted)
- `backend/infrastructure/database/migrations.py`: numbered SQL files, each applied in its own transaction and recorded in
  `schema_migrations` (version, name, checksum, time); consistent backup (`<db>.bak-v<version>-<time>`) before the first
  pending migration on an existing database, and no migration if the backup fails; refuses a database newer than the code,
  an edited already-applied migration, or a gap in the history; concurrent starts apply each migration once.
- Migration 1 is a frozen copy of the legacy schema (a test fails if `TrackingStore`'s schema ever drifts from it).
  Migration 2 adds the campaign tables (`data_sources`, `data_source_resources`, `templates`, `template_variables`,
  `campaigns`, `column_mappings`, `campaign_steps`, `contacts`, `campaign_recipients`, `send_log`) and two NULLABLE columns on
  `messages` (`campaign_id`, `step_id`). Existing rows, tables and the unique `send_key` rule are untouched. `contacts` and
  `campaign_recipients` keep recipient and sending status in SQLite, so CSV campaigns need no spreadsheet.
- `python run.py db status` (read-only) and `python run.py db migrate [--apply]` (preview unless `--apply`).
- **Not wired into the sender**: `TrackingStore.init()` is unchanged, so normal runs do not migrate the database yet.
- Bug found by the tests and fixed: starting several processes together on a new database failed with "database is
  locked", because switching to WAL mode does not wait for a competing writer; the connection helper now retries it.
- Tests: `tests/test_backend_migrations.py` (23). Full suite: **389 passed** (366 existing + 23), 0 failed. Ruff: no
  findings in the new files.
- Starter issue 14 (which asked for this feature) was replaced by "OS keychain token storage".

### Task 2 - template rendering engine: **done** (uncommitted)
- `backend/domain/template_engine.py`, `template_variable.py`, `template.py` (pure Python, no I/O, imports nothing that can send).
- `{{ name }}` placeholders only (letters, digits, underscores, up to 128 characters). Anything else in double braces is a
  syntax error and is never evaluated; there is no `eval`, `exec`, `str.format` or expression syntax (a test checks the source).
- Variables are detected from subject, body and signature in order of appearance. Required / optional / default are set per
  variable, never inside the template text. A default satisfies a required variable.
- Values: one-pass substitution (never re-scanned); None, empty, whitespace and NaN are "missing"; values that look like a
  placeholder or contain NUL are refused; HTML bodies escape every value; subject values with a line break are refused;
  Unicode is preserved exactly. Plain text and HTML formats; signature appended after the body.
- Backward compatibility: byte-for-byte the same output as the legacy `EmailTemplateService.render_strict` on all four sample
  templates, and on the maintainer's four real templates (checked locally, nothing printed or committed).
- Bug found by the tests and fixed: the first draft capped variable names at 64 characters, but two existing placeholders are
  71 and 88 characters long; the limit is now 128.
- Known limits (documented in `backend/README.md`): a literal `{{` or `}}` cannot be written yet, so avoid adjacent `}}` in
  inline CSS of HTML templates.
- Tests: `tests/test_backend_template_engine.py` (104). Full suite: **493 passed** (366 existing + 23 + 104), 0 failed.
  Ruff: no findings in new files; repository total unchanged at 90. `services/` is unchanged.

### Slice 1 summary
Tasks 1 and 2 are complete and **not committed**. Nothing is wired into the sender: no behaviour of `send`, `daily`,
`resend` or tracking changed.

## Desktop architecture review: **written, awaiting decisions** (2026-12-04, uncommitted)

[design/desktop-architecture.md](design/desktop-architecture.md). Document only; no code changed, 493 tests still pass.
- Recommends Electron + React with one Python sidecar over NDJSON stdin/stdout (no network port), a separate worker
  process per job (send, refresh, migrate) holding the existing `RunLock`, and a two-step send (a Python-computed plan
  token, re-checked under the lock). Safety locks stay in the env file and cannot be changed over IPC.
- Problems found in the current code that block packaging: `logs/`, `data/tracking.db` and `logs/tracking.json` are
  relative to the working directory, and `services/logger.py` creates `logs/` at import; `main.py` prints to stdout in 75
  places (the sidecar must reserve stdout first).
- Prerequisites before any Electron code: a `POLYSPAN_HOME` path layer (D1), issue 18 to this contract (D2), issue 14
  keychain storage with a Windows size check (D3), a job runner (D4), contract schemas (D5).
- Six decisions for the maintainer (section 8): confirm Electron, bring-your-own OAuth client vs. a Google-verified one,
  Windows-only, code signing, safety locks in the env file only, `%APPDATA%\Polyspan` data folder.

Decisions taken by the maintainer on 2026-12-04: Electron + React, bring-your-own OAuth client, `%APPDATA%\Polyspan`
data folder, safety locks only in the env file, import only by explicit action.

## MVP build: **stopped by the maintainer on 2026-12-04** (uncommitted)

- Done and tested: the `POLYSPAN_HOME` data folder (`services/paths.py`, 6 tests) and migration 3 (`jobs` table).
  Full suite: **499 passed, 0 failed**. `services/` changed only to resolve paths against the home.
- Written but **untested**: `backend/application/` (templates, campaigns, runner, history, setup), `backend/integrations/`
  (real and demo Google), `backend/jobs/` (store, worker). Run once by hand in a demo folder on 2026-12-04, without the
  job worker. Results are in [CONTRIBUTOR_HANDOFF.md](CONTRIBUTOR_HANDOFF.md).
- Not started: job manager, message schemas, JSON Lines sidecar, Electron app.
- What happens next, as contributor tasks H1-H13: [CONTRIBUTOR_HANDOFF.md](CONTRIBUTOR_HANDOFF.md).

## Pre-publication corrections (2026-12-04, uncommitted)

- **Send-time template check.**
  - Before: `daily --send` skipped the sample-text check, because it builds a non-sending outreach for its plan and
    switches sending on later. Separately, in `send` and `resend --apply`, a missing template for a later tab only
    failed when that tab was reached, after earlier tabs had been sent.
  - Now: `EmailTemplateService.send_problems()` checks every mapped template's body and subject file, plus sample
    text. `main.guard_templates` uses it for `send`, `resend --apply` and, when the locks are open, `daily --send`.
    It runs before sign-in, the database or any Google call.
  - Previews and runs with the locks closed are unchanged. The sending engine (`services/outreach_service.py`) is
    unchanged.
  - Tests: `tests/test_send_template_guard.py` (19). With the fix removed, 8 of them fail.
- **Tracking is documented as optional, and not tied to Tailscale.**
  - `docs/tracking-setup.md` was rewritten.
  - The `daily` and tracking-health messages now talk about "the tracking address" rather than Tailscale.
  - `daily-routine.md` and `ARCHITECTURE.md` were aligned.
- **README OAuth section.** Spells out that you bring your own client, that `credentials.json` is supplied by the user,
  that `token.json` is created automatically, the 7-day expiry in Testing mode, and that contributors need no Google
  account.
- **Figures.** 518 tests pass. Ruff 99 findings (88 older plus the 11 of task H1); the edit removed one long line.

## Community edition documentation (2026-12-05, uncommitted)

- New: `docs/COMMUNITY_EDITION.md` (what the community edition includes, and its principles) and
  `docs/contributors/GOOD_FIRST_ISSUES.md` (10 curated tasks).
- Changed:
  - `ROADMAP.md`: community-direction stages; Phase 6 is now neutral community ideas.
  - `CONTRIBUTING.md`: feature proposals, licence of contributions, contributor growth.
  - `README.md`: community edition section; link to the good first issues.
  - The feature-request template: a safety checklist.
- No code changed; 518 tests pass, Ruff 99.

## Project website: **built, not published** (2026-12-05, uncommitted)

- New application in `apps/web/`: Next.js 16.5 (App Router), React 19, TypeScript 6 (strict), Tailwind CSS 4. Fully
  static export to `apps/web/out/`: no server, API, database, accounts, cookies, analytics, forms or third-party scripts.
- Pages: home, `/docs` (an index that links to the Markdown files on GitHub), `/docs/getting-started` (adapted from the
  README), `/contributing`, `/roadmap` (community priorities only), `/security`, plus `sitemap.xml`, `robots.txt` and a
  404 page. Product facts are kept in `apps/web/src/lib/content.ts` and were checked against the code.
- `NEXT_PUBLIC_SITE_URL` sets the public address at build time. Unset: no canonical URLs and an empty sitemap. No domain,
  hosting or deployment has been chosen.
- Brand: the logo copies in `apps/web/public/brand/` are resized from `assets/brand.png` (`npm run logo`). The fonts
  (Geist, Geist Mono, Space Grotesk) are self-hosted under the SIL Open Font License; see
  `apps/web/THIRD_PARTY_NOTICES.md`.
- CI: `.github/workflows/web.yml` runs install, type check, lint and build only when website files change. Read-only
  permissions, no secrets, actions pinned to commit SHAs, no deployment. Python CI is still issue 13.
- The website is maintained by the maintainers. It is **not** a contributor task: contributors need neither the website
  nor Node.js.
- Known workaround: `apps/web/scripts/fix-windows-export.mjs` corrects a Next.js 16.5 export bug that misnames
  prefetch files on Windows. It does nothing on Linux or macOS.
- The Python tool is unchanged: no file in `services/`, `backend/`, `tests/`, `scripts/` or the entry points was
  touched, and nothing was moved.

## Open-source readiness review (2026-12-04)

A pre-publication review was done: a secret scan, a dependency audit, a clean install and documentation fixes. Its
maintainer-only checklists are kept outside this repository. For contributors, the result is
[contributors/CONTRIBUTOR_READINESS.md](contributors/CONTRIBUTOR_READINESS.md).

## Next recommended task

Issue 13 (CI), so every contribution is tested automatically, then issue 06 (log privacy).
